"""The skill has to keep its own rules: word budgets, working links, examples that pass the lint,
and scripts within their own function limits.

Run: python3 -m unittest discover -s tests
"""
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "clean-dev"
sys.path.insert(0, str(SKILL / "scripts"))
import check_docs  # noqa: E402
from _functions import functions  # noqa: E402
from phase_diff import FUNCTION_LINES, PARAMETERS  # noqa: E402

BUDGETS = {
    "SKILL.md": 1025, "references/code.md": 1000, "references/bugs.md": 400, "references/building.md": 850,
    "references/planning.md": 1400, "references/plan-example.md": 650, "references/review.md": 1000,
    "references/foundations.md": 1000, "references/templates.md": 1000,
}
MODES = {
    "direct": ["code"], "bug": ["bugs", "code"], "build": ["building", "code"], "plan": ["planning", "plan-example"],
    "review": ["review", "code"], "foundations": ["foundations", "templates"],
}
MODE_WORDS = 3000


def words(name):
    text = (SKILL / name).read_text()
    return len(re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S).split())


def fenced(name):
    """Every fenced block in a reference file, outermost fences only."""
    return [body for _, body in re.findall(r"^(`{3,})\w*\n(.*?)^\1$", (SKILL / "references" / name).read_text(), re.M | re.S)]


class SkillTest(unittest.TestCase):
    def test_word_budgets(self):
        self.assertEqual({p.relative_to(SKILL).as_posix() for p in SKILL.rglob("*.md")}, set(BUDGETS))
        for name, limit in BUDGETS.items():
            with self.subTest(name=name):
                self.assertLessEqual(words(name), limit)

    def test_each_mode_loads_little(self):
        for mode, names in MODES.items():
            with self.subTest(mode=mode):
                self.assertLessEqual(words("SKILL.md") + sum(words(f"references/{name}.md") for name in names), MODE_WORDS)

    def test_description_length(self):
        description = re.search(r'^description: "(.*)"$', (SKILL / "SKILL.md").read_text(), re.M).group(1)
        self.assertLessEqual(len(description), 1024)

    def test_links_resolve(self):
        for path in [*SKILL.rglob("*.md"), REPO / "README.md"]:
            text = re.sub(r"^(`{3,}).*?^\1$", "", path.read_text(), flags=re.M | re.S)
            for target in re.findall(r"\]\((?!https?://)([^)#]+)", text):
                with self.subTest(path=path.name, target=target):
                    self.assertTrue((path.parent / target).exists())

    def test_scripts_keep_their_own_limits(self):
        for path in (SKILL / "scripts").glob("*.py"):
            for function in functions(path.name, path.read_text()):
                with self.subTest(function=f"{path.name} {function.name}"):
                    self.assertLessEqual(function.lines, FUNCTION_LINES // 2)
                    self.assertLessEqual(function.params, PARAMETERS)


class ExamplesTest(unittest.TestCase):
    """The formats the skill teaches are the ones its lint accepts."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        rules = "".join(f"- R{n} x\n" for n in range(1, 18))
        agents = next(block for block in fenced("templates.md") if "## Workflow" in block)
        phases, checkout = "| P05 | Checkout | done | [plan](plans/P05-checkout.md) |", "# Checkout\n\n## Rules\n"
        for rel, text in {
            "AGENTS.md": agents,
            "docs/ROADMAP.md": "| ID | Phase | Status | Plan |\n| --- | --- | --- | --- |\n" + phases + "\n",
            "docs/plans/P05-checkout.md": "# P05 Checkout\n\nApproved: 2026-01-01 all\n\n## Tasks\n- [x] P05-T01 x\n",
            "docs/ARCHITECTURE.md": "# Architecture\n\n## Invariants\n- I02 x — enforced by a test\n",
            "docs/DECISIONS.md": "# Decisions\n\n## D012 Reconcile — accepted (P05)\nRejected: x — y\n",
            "docs/specs/checkout.md": checkout + rules,
            "docs/specs/streaks.md": "# Streaks\n\n## Rules\n" + rules,
        }.items():
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)

    def tearDown(self):
        shutil.rmtree(self.root)

    def add_plan(self, name, text, status="planned"):
        pid = name[:3]
        (self.root / "docs/plans" / name).write_text(text)
        with (self.root / "docs/ROADMAP.md").open("a") as roadmap:
            roadmap.write(f"| {pid} | x | {status} | [plan](plans/{name}) |\n")

    def assertClean(self):
        report = check_docs.lint(self.root)
        self.assertEqual((report.errors, report.warnings), ([], []))

    def test_agents_template(self):
        self.assertClean()

    def test_example_plans(self):
        plans = [block for block in fenced("plan-example.md") if block.startswith("# P")]
        self.assertEqual(len(plans), 2)
        self.add_plan("P07-refunds.md", plans[0])
        self.add_plan("P08-late-check-ins.md", plans[1])
        self.assertClean()

    def test_log_entries_close_a_phase(self):
        plan = next(block for block in fenced("plan-example.md") if block.startswith("# P07"))
        plan = plan.replace("Approved: pending", "Approved: 2026-11-12 all").replace("- [ ]", "- [x]")
        plan = plan.replace("\n## Acceptance", "- [x] P07-T05 Fix review findings\n  Done when: the findings routed here are fixed.\n\n## Acceptance")
        entries = [re.sub(r"(?m)^   ", "", block) for name in ("building.md", "review.md") for block in re.findall(
            r"^ *```markdown\n(.*?)^ *```$", (SKILL / "references" / name).read_text(), re.M | re.S)]
        log = [entry for kind in ("Ready", "Review", "Outcome") for entry in entries if entry.strip().startswith(f"### {kind}")]
        self.assertEqual(len(log), 3)
        self.add_plan("P07-refunds.md", plan + "\n" + "\n".join(log), "done")
        with (self.root / "docs/ROADMAP.md").open("a") as roadmap:
            roadmap.write("\n" + next(entry for entry in entries if entry.startswith("## To check")))
        self.assertClean()


if __name__ == "__main__":
    unittest.main()
