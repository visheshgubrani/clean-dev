"""Tests for skills/clean-dev/scripts/phase_diff.py against a throwaway git repo.

Run: python3 -m unittest discover -s tests
"""
import io
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "skills" / "clean-dev" / "scripts"))
import phase_diff  # noqa: E402
from _common import TEST_PATH  # noqa: E402

PLAN = """# P01 Refunds

Format: 4
Touches: `src/payments/`

## Tasks
- [x] P01-T01 Add refunds
  Done when: x
- [x] P01-T02 Add the refund page
  Done when: x
- [x] P01-T03 Email the receipt
  Done when: x
"""


class PhaseDiffTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.git("init", "-q")
        self.write("src/lib/money.ts", "export function fmtCents(n: number) {\n  return `${n}`\n}\n")
        self.write("docs/plans/P01-refunds.md", PLAN)
        self.commit("Initial")
        self.write("src/payments/refunds.ts",
                   "export function fmtCents(n: number) {}\n"
                   "export const refundOrder = async (id: string) => {}\n"
                   "console.log('refund')\n"
                   "// P01 lock first\n")
        self.write("other.txt", "outside\n")
        self.commit("P01-T01 Add refunds\n\nCheck: vitest → 3 passed\nFollow-up: a second cents formatter")
        self.write("src/unrelated.ts", "export const x = 1\n")
        self.commit("Tidy something else")
        self.write("src/payments/page.ts", "export function refundPage() {}\n")
        self.commit("P01-T02 Add refunds to the page")
        self.write("src/later.ts", "export const y = 2\n")
        self.commit("Later work after the phase")

    def tearDown(self):
        shutil.rmtree(self.root)

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                        "-c", "commit.gpgsign=false", *args], cwd=self.root, check=True, capture_output=True)

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def test_report(self):
        data = phase_diff.collect(self.root, "P01")
        self.assertEqual(data["task_commits"], 2)
        self.assertEqual(data["duplicates"], {"fmtCents": ("src/payments/refunds.ts", ["src/lib/money.ts"])})
        self.assertIn("other.txt", data["outside_touches"])
        self.assertIn("src/unrelated.ts", data["outside_touches"])
        self.assertTrue(any("Tidy something else" in c for c in data["other_commits"]))
        self.assertNotIn("src/later.ts", data["outside_touches"])
        self.assertFalse(any("Later work" in c for c in data["other_commits"]))
        self.assertIn("P01-T02: subject differs from the plan ('Add the refund page')", data["task_issues"])
        self.assertIn("P01-T02: no Check: trailer", data["task_issues"])
        self.assertIn("P01-T03: checked in the plan but has no commit", data["task_issues"])
        self.assertTrue(any("console.log" in d for d in data["debug"]))
        self.assertTrue(any("P01 lock first" in i for i in data["ids"]))
        self.assertEqual(data["followups"], ["a second cents formatter"])

    def test_no_task_commits(self):
        self.assertIn("error", phase_diff.collect(self.root, "P02"))

    def test_main_prints_sections(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(phase_diff.main(["x", "P01", str(self.root)]), 0)
            self.assertEqual(phase_diff.main(["x", "P02", str(self.root)]), 2)
            self.assertEqual(phase_diff.main(["x", "seven"]), 2)
        self.assertIn("New names already defined elsewhere", out.getvalue())


PLAN6 = """# P02 Refund emails

Format: 6
Kind: feature
Approved: pending
Depends on: none
Touches: `src/mail/*.ts`

## Tasks
- [ ] P02-T01 Send the `refund` email
  Done when: x
- [ ] P02-T02 Add the email preview
  Done when: x

## Log
"""


ROADMAP = """# Roadmap

| ID | Phase | Status | Plan |
| --- | --- | --- | --- |
| P02 | Refund emails | planned | [plan](plans/P02-refund-emails.md) |
| P03 | Later | planned | [plan](plans/P03-later.md) |
"""
HELPER = "export function sendRefund(id: string) {\n  return id\n}\n"


def long_function(name, lines, params="id: string"):
    return f"export function {name}({params}) {{\n" + "".join(f"  step{n}(id)\n" for n in range(lines - 2)) + "}\n"


class PhaseChecksTest(unittest.TestCase):
    """Ownership, approval, size, functions, tests, and similar bodies, each against a fresh repo."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.when = 1_800_000_000
        self.git("init", "-q")
        self.write("src/lib/hash.ts",
                   "export function hashToken(token: string) {\n"
                   "  const digest = createHash('sha256').update(token).digest('hex')\n"
                   "  return digest.slice(0, 32)\n}\n")
        self.commit("Initial")
        self.write("docs/plans/P02-refund-emails.md", PLAN6)
        self.commit("P02 Plan")
        self.write("docs/ROADMAP.md", ROADMAP)
        self.edit_plan("Approved: pending", "Approved: 2026-11-01 all")
        self.commit("P02 Approve")

    def tearDown(self):
        shutil.rmtree(self.root)

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                        "-c", "commit.gpgsign=false", *args], cwd=self.root, check=True, capture_output=True)

    def output(self, *args):
        return subprocess.run(["git", *args], cwd=self.root, check=True, capture_output=True, text=True).stdout

    def write(self, rel, text):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def edit_plan(self, old, new):
        path = self.root / "docs/plans/P02-refund-emails.md"
        text = path.read_text()
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1))

    def log(self, entry):
        with (self.root / "docs/plans/P02-refund-emails.md").open("a") as f:
            f.write(entry)

    def commit(self, message, seconds=3600):
        self.when += seconds
        stamp = f"@{self.when} +0000"
        self.git("add", "-A")
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                        "-c", "commit.gpgsign=false", "commit", "-q", "-m", message],
                       cwd=self.root, check=True, capture_output=True,
                       env={**__import__("os").environ, "GIT_AUTHOR_DATE": stamp, "GIT_COMMITTER_DATE": stamp})

    def task(self, files, message="P02-T01 Send the refund email\n\nCheck: vitest → 2 passed"):
        for rel, text in files.items():
            self.write(rel, text)
        self.edit_plan("- [ ] P02-T01", "- [x] P02-T01")
        self.commit(message)

    def data(self):
        return phase_diff.collect(self.root, "P02")

    def test_clean_phase(self):
        self.task({"src/mail/refund.ts": "export function sendRefund(id: string) {\n  return id\n}\n"})
        data = self.data()
        self.assertEqual(data["ownership"], [])
        self.assertEqual(data["task_issues"], [])  # backticks in the plan title don't count
        self.assertEqual(data["outside_touches"], [])  # Touches: globs match
        self.assertEqual(data["size"], [])
        self.assertEqual(data["similar"], [])

    def test_plan_committed_already_approved(self):
        self.write("docs/plans/P03-later.md", PLAN6.replace("P02", "P03").replace("Approved: pending", "Approved: 2026-11-01 all"))
        self.commit("P03 Plan")
        self.write("src/mail/later.ts", "export const later = 1\n")
        self.git("add", "-A")
        self.commit("P03-T01 Send the refund email\n\nCheck: x")
        issues = phase_diff.collect(self.root, "P03")["ownership"]
        self.assertTrue(any("committed already approved" in i for i in issues), issues)

    def test_task_commit_writes_the_reviewers_entries(self):
        self.log("\n### P02-T01 · cleared · 2026-11-02\nCheckpoint: fine.\n")
        self.task({"src/mail/refund.ts": "export const a = 1\n"})
        self.assertTrue(any("writes a 'cleared' entry" in i for i in self.data()["ownership"]))

    def test_task_commit_edits_records_and_plan_text(self):
        self.write("docs/specs/mail.md", "# Mail\n\n## Rules\n- R1 x\n")
        self.edit_plan("  Done when: x\n- [ ] P02-T02", "  Done when: y\n- [ ] P02-T02")
        self.task({"src/mail/refund.ts": "export const a = 1\n"})
        issues = self.data()["ownership"]
        self.assertTrue(any("edits docs/specs/mail.md" in i for i in issues), issues)
        self.assertTrue(any("edits the plan above the Log" in i for i in issues), issues)

    def test_log_is_append_only(self):
        self.task({"src/mail/refund.ts": "export const a = 1\n"})
        self.log("\n### Ready for review · 2026-11-02\nFull check → pass.\n")
        self.commit("P02 Ready for review")
        self.edit_plan("Full check → pass.", "Full check → pass. Reviewed too.")
        self.commit("P02 Close")
        self.assertTrue(any("the Log is append-only" in i for i in self.data()["ownership"]))

    def test_review_in_the_same_commit_or_separate_commit(self):
        self.task({"src/mail/refund.ts": "export const a = 1\n"})
        self.log("\n### Ready for review · 2026-11-02\nFull check → pass.\n")
        self.commit("P02 Ready for review")
        self.log("\n### Review 1 · 2026-11-02\nNo findings.\n")
        self.commit("P02 Review 1", seconds=60)
        self.assertEqual(self.data()["ownership"], [])
        self.log("\n### Ready for review · 2026-11-03\nAgain.\n\n### Review 2 · 2026-11-03\nNo findings.\n")
        self.commit("P02 Close")
        issues = self.data()["ownership"]
        self.assertTrue(any("Ready for review and the review in one commit" in i for i in issues), issues)

    def test_linear_review_fix_close_is_clean(self):
        self.task({"src/mail/refund.ts": "export function sendRefund(id: string) {\n  return id\n}\n"})
        self.write("src/mail/preview.ts", "export function previewEmail(id: string) {\n  return id\n}\n")
        self.edit_plan("- [ ] P02-T02", "- [x] P02-T02")
        self.commit("P02-T02 Add the email preview\n\nCheck: vitest → 2 passed")
        self.log("\n### Ready for review · 2026-11-02\nFull check → pass.\n")
        self.commit("P02 Ready for review")
        self.edit_plan("\n## Log", "- [ ] P02-T03 Fix review findings\n  Done when: Review 1 fixed.\n\n## Log")
        self.log("\n### Review · 2026-11-02\nBy: fresh subagent\n- `src/mail/refund.ts` `sendRefund` — handle empty id — validate → P02-T03\n")
        self.commit("P02 Review 1")
        self.write("src/mail/refund.ts", "export function sendRefund(id: string) {\n  if (!id) throw new Error('bad')\n  return id\n}\n")
        self.edit_plan("- [ ] P02-T03", "- [x] P02-T03")
        self.commit("P02-T03 Fix review findings\n\nCheck: vitest → 3 passed")
        self.log("\n### Outcome · 2026-11-02\nDelivered: refund emails.\nFix: P02-T03\nManual: none\n")
        self.commit("P02 Close")
        data = self.data()
        self.assertEqual(data["ownership"], [])
        self.assertEqual(data["task_issues"], [])

    def test_pre_task_implementation_widens_base_and_flags(self):
        self.write("src/mail/early.ts", "export function earlyHelper(x: number) {\n  console.log(x)\n  return x + 1\n}\n")
        self.log("\n### P02-T01 · blocked · 2026-11-01\nQuestion: waiting.\n")
        self.commit("P02 Blocked on T01")
        self.task({"src/mail/refund.ts": "export const a = 1\n"})
        data = self.data()
        self.assertTrue(any("implementation committed before the first task (P02-T01)" in i for i in data["ownership"]), data["ownership"])
        self.assertTrue(any("early.ts" in d for d in data["debug"]), data["debug"])

    def test_duplicate_task_id_commits_flagged(self):
        self.task({"src/mail/a.ts": "export const a = 1\n"})
        self.write("src/mail/b.ts", "export const b = 2\n")
        self.commit("P02-T01 Send the refund email\n\nCheck: vitest → 2 passed")
        self.assertTrue(any("P02-T01: 2 commits share this task ID" in t for t in self.data()["task_issues"]))

    def test_task_ticking_other_or_reopening_flagged(self):
        self.edit_plan("- [ ] P02-T02", "- [x] P02-T02")
        self.task({"src/mail/a.ts": "export const a = 1\n"})
        self.edit_plan("- [x] P02-T01", "- [ ] P02-T01")
        self.write("src/mail/b.ts", "export const b = 2\n")
        self.commit("P02-T02 Add the email preview\n\nCheck: vitest → 2 passed")
        issues = self.data()["ownership"]
        self.assertTrue(any("ticks P02-T02 instead of its own task P02-T01" in i for i in issues), issues)
        self.assertTrue(any("reopens earlier ticked task P02-T01" in i for i in issues), issues)

    # Approval: its own commit, or part of the first task it covers

    def later_phase(self, first_task, message="P03-T01 Send the `refund` email\n\nCheck: x"):
        """Plan P03 without approving it, then commit its first task after `first_task` edits the plan and ROADMAP."""
        plan, roadmap = self.root / "docs/plans/P03-later.md", self.root / "docs/ROADMAP.md"
        self.write("docs/plans/P03-later.md", PLAN6.replace("P02", "P03"))
        self.commit("P03 Plan")
        plan.write_text(first_task(plan.read_text()).replace("- [ ] P03-T01", "- [x] P03-T01"))
        roadmap.write_text(first_task(roadmap.read_text()))
        self.write("src/mail/later.ts", HELPER)
        self.write("tests/mail/later.test.ts", "test('x', () => {})\n")
        self.commit(message)
        return phase_diff.collect(self.root, "P03")["ownership"]

    def test_first_task_records_its_approval(self):
        self.assertEqual(self.later_phase(lambda text: text.replace("Approved: pending", "Approved: 2026-11-01 T01–T02")
                                          .replace("| P03 | Later | planned |", "| P03 | Later | approved |")), [])

    def test_task_without_approval(self):
        issues = self.later_phase(lambda text: text)
        self.assertTrue(any("P03-T01 isn't in the plan's Approved: range" in i for i in issues), issues)

    def test_task_may_change_only_its_own_roadmap_row(self):
        issues = self.later_phase(lambda text: text.replace("Approved: pending", "Approved: 2026-11-01 all")
                                  .replace("| P02 | Refund emails | planned |", "| P02 | Refund emails | approved |"))
        self.assertTrue(any("edits docs/ROADMAP.md" in i for i in issues), issues)

    def test_approved_task_may_not_change_the_approval(self):
        self.edit_plan("Approved: 2026-11-01 all", "Approved: 2026-11-02 all")
        self.task({"src/mail/refund.ts": HELPER})
        self.assertTrue(any("edits the plan above the Log" in i for i in self.data()["ownership"]))

    # Before the last task is committed

    def test_staged_task_is_checked_and_nothing_moves(self):
        self.write("src/mail/refund.ts", HELPER + "console.log('sent')\n")
        self.write("tests/mail/refund.test.ts", "test('x', () => {})\n")
        self.edit_plan("- [ ] P02-T01", "- [x] P02-T01")
        self.git("add", "-A")
        self.write("src/mail/forgotten.ts", "export const x = 1\n")
        before = self.output("status", "--porcelain"), self.output("for-each-ref"), self.output("rev-parse", "HEAD")
        data = phase_diff.collect(self.root, "P02", staged=True)
        self.assertEqual(data["task_commits"], 1)
        self.assertEqual(data["task_issues"], [])  # its Check: trailer comes with the commit
        self.assertTrue(any("console.log" in d for d in data["debug"]), data["debug"])
        self.assertEqual(data["unstaged"], ["src/mail/forgotten.ts"])
        self.assertEqual(before, (self.output("status", "--porcelain"), self.output("for-each-ref"), self.output("rev-parse", "HEAD")))

    def test_staged_needs_a_ticked_task(self):
        self.write("src/mail/refund.ts", HELPER)
        self.git("add", "-A")
        self.assertIn("tick its box", phase_diff.collect(self.root, "P02", staged=True)["error"])

    # One preparation commit per task, for a reshape too big to sit inside it

    def test_one_prep_commit_per_task(self):
        self.write("src/lib/hash.ts", (self.root / "src/lib/hash.ts").read_text().replace("digest.slice", "digest.substring"))
        self.commit("P02-T01 prep: split the hash helper\n\nCheck: vitest → 2 passed")
        self.task({"src/mail/refund.ts": HELPER, "tests/mail/refund.test.ts": "test('x', () => {})\n"})
        data = self.data()
        self.assertEqual((data["task_issues"], data["ownership"], data["untested"]), ([], [], []))
        self.write("src/mail/more.ts", "export const a = 1\n")
        self.commit("P02-T01 prep: again\n\nCheck: x")
        self.assertTrue(any("2 prep commits" in i for i in self.data()["task_issues"]))

    # Functions and tests

    def test_long_functions(self):
        self.write("src/mail/old.ts", long_function("grew", 90) + long_function("steady", 90) + long_function("shrank", 120))
        self.commit("Add old code")
        self.task({"src/mail/old.ts": long_function("grew", 100) + long_function("steady", 95) + long_function("shrank", 90),
                   "src/mail/new.ts": long_function("fresh", 81) + long_function("fine", 80)})
        self.assertEqual(self.data()["functions"], ["grew is 90 → 100 lines  src/mail/old.ts", "fresh is 81 lines, new  src/mail/new.ts"])

    def test_moved_function_is_not_new(self):
        self.write("src/mail/old.ts", long_function("moved", 90))
        self.commit("Add old code")
        self.task({"src/mail/old.ts": "", "src/mail/new.ts": long_function("moved", 90)})
        self.assertEqual(self.data()["functions"], [])

    def test_many_parameters(self):
        wide = ", ".join(f"p{n}: string" for n in range(8))
        self.task({"src/mail/new.ts": f"export function wide({wide}) {{\n  return p0\n}}\nexport function props({{ a, b, c, d, e, f, g, h }}: Props) {{\n  return a\n}}\n"})
        self.assertEqual(self.data()["functions"], ["wide takes 8 parameters  src/mail/new.ts"])

    def test_task_that_changes_logic_without_a_test(self):
        self.task({"src/mail/refund.ts": long_function("sendRefund", 30)})
        self.assertEqual(self.data()["untested"], ["P02-T01 changes 30 lines of code and no test"])

    def test_test_files_that_v5_missed(self):
        for path in ("app/src/androidTest/kotlin/SendTest.kt", "app/src/SendTest.kt", "Sources/SendTests.swift"):
            with self.subTest(path=path):
                self.assertTrue(TEST_PATH.search(path))
        self.assertFalse(TEST_PATH.search("src/Latest.kt"))

    def test_followup_none_is_ignored(self):
        self.task({"src/mail/refund.ts": HELPER}, "P02-T01 Send the refund email\n\nCheck: x\nFollow-up: none")
        self.assertEqual(self.data()["followups"], [])

    def test_percentile_is_not_a_phase_id(self):
        self.task({"src/mail/refund.ts": "// P95 latency\n" + HELPER})
        self.assertEqual(self.data()["ids"], [])

    def test_duplicates_checked_against_end_revision_not_working_tree(self):
        self.task({"src/mail/refund.ts": "export function uniqueHelper(id: string) {\n  return id.trim().toLowerCase()\n}\n"})
        self.write("src/other/later.ts", "export function uniqueHelper(x: string) {\n  return x.trim().toLowerCase()\n}\n")
        self.commit("Later phase adds matching function")
        data = self.data()
        self.assertEqual(data["duplicates"], {})
        self.assertEqual(data["similar"], [])

    def test_kotlin_expression_and_brace_bodies(self):
        self.write(
            "app/src/main/kotlin/dev/sidekick/data/TaskRepository.kt",
            "class TaskRepository(private val clock: Clock) {\n"
            "  private fun snapshotClock(): Clock = Clock.fixed(clock.instant(), clock.zone)\n"
            "  override fun onCreate() {\n    val x = 1\n    val y = 2\n  }\n"
            "}\n"
            "interface TaskDao {\n"
            "  fun observeAll(): Int\n"
            "}\n",
        )
        self.commit("Add TaskRepository")
        self.task({
            "app/src/main/kotlin/dev/sidekick/data/MedRepository.kt":
                "class MedRepository(private val clock: Clock) {\n"
                "  private fun snapshotClock(): Clock = Clock.fixed(clock.instant(), clock.zone)\n"
                "  private fun multiLineCheck(items: List<Int>): Int {\n"
                "    val total = items.sum()\n"
                "    return total * 2 + 1\n"
                "  }\n"
                "  override fun onCreate() {\n    val x = 1\n    val y = 2\n  }\n"
                "}\n",
            "app/src/main/kotlin/dev/sidekick/data/FocusRepository.kt":
                "class FocusRepository(private val clock: Clock) {\n"
                "  private fun multiLineHelper(xs: List<Int>): Int {\n"
                "    val s = xs.sum()\n"
                "    return s * 2 + 1\n"
                "  }\n"
                "}\n",
        })
        data = self.data()
        self.assertIn("snapshotClock", data["duplicates"])
        self.assertNotIn("onCreate", data["duplicates"])
        self.assertTrue(any("snapshotClock" in s and "same body" in s for s in data["similar"]), data["similar"])
        self.assertTrue(any("multiLineCheck" in s and "multiLineHelper" in s for s in data["similar"]), data["similar"])

    def test_clock_and_write_lock_not_skipped(self):
        self.task({
            "src/mail/Clock.kt": "// P02-T01 clock\nfun now(): Int = 1\n",
            "src/mail/write-lock.ts": "// P02-T01 lock\nexport const lock = 1\n",
            "pnpm-lock.yaml": "// P02-T01 lockfile\n",
        })
        ids = self.data()["ids"]
        self.assertTrue(any("Clock.kt" in i for i in ids), ids)
        self.assertTrue(any("write-lock.ts" in i for i in ids), ids)
        self.assertFalse(any("pnpm-lock.yaml" in i for i in ids), ids)

    def test_tests_ignored_in_outside_touches(self):
        self.task({
            "src/mail/refund.ts": "export const a = 1\n",
            "tests/mail/refund.test.ts": "export const t = 1\n",
        })
        self.assertEqual(self.data()["outside_touches"], [])

    def test_quotes_in_task_title_match(self):
        self.edit_plan("P02-T01 Send the `refund` email", 'P02-T01 Send the "refund" email')
        self.commit("P02 Update title")
        self.task({"src/mail/refund.ts": "export const a = 1\n"})
        self.assertEqual(self.data()["task_issues"], [])

    def test_log_blank_line_reformat_not_flagged(self):
        self.task({"src/mail/refund.ts": "export const a = 1\n"})
        self.log("\n### Ready for review · 2026-11-02\nFull check → pass.\nPhase diff → clean.\n")
        self.commit("P02 Ready for review")
        self.edit_plan("Full check → pass.\nPhase diff → clean.", "Full check → pass.\n\nPhase diff → clean.")
        self.log("\n### Review 1 · 2026-11-02\nNo findings.\n")
        self.commit("P02 Review 1")
        self.assertEqual(self.data()["ownership"], [])

    def test_large_task_and_growth(self):
        body = "".join(f"export const value{n} = {n}\n" for n in range(650))
        self.task({"src/mail/big.ts": body})
        data = self.data()
        self.assertTrue(any("P02-T01 changes 650 non-test lines" in s for s in data["size"]), data["size"])
        self.assertIn("src/mail/big.ts 0 → 650", data["growth"])

    def test_tests_do_not_count_toward_size(self):
        body = "".join(f"export const value{n} = {n}\n" for n in range(650))
        self.task({"src/mail/big.test.ts": body})
        self.assertEqual(self.data()["size"], [])

    def test_similar_body_under_another_name(self):
        self.task({"src/mail/refund.ts":
                   "export function tokenDigest(secret: string) {\n"
                   "  const hashed = createHash('sha256').update(secret).digest('hex')\n"
                   "  return hashed.slice(0, 32)\n}\n"})
        similar = self.data()["similar"]
        self.assertTrue(any("tokenDigest" in s and "hashToken" in s and "same body" in s for s in similar), similar)

    def test_python_similar_body(self):
        self.write("src/stats.py", "def mean(values):\n    total = sum(values)\n    return total / len(values) if values else 0\n")
        self.commit("Add stats")
        self.task({"src/mail/report.py": "def average(xs):\n    s = sum(xs)\n    return s / len(xs) if xs else 0\n"})
        similar = self.data()["similar"]
        self.assertTrue(any("average" in s and "mean" in s for s in similar), similar)

    def test_different_bodies_do_not_match(self):
        self.task({"src/mail/refund.ts":
                   "export function refundTotal(items: number[]) {\n"
                   "  const sum = items.reduce((a, b) => a + b, 0)\n"
                   "  return Math.round(sum)\n}\n"})
        self.assertEqual(self.data()["similar"], [])

    def test_destructured_props_are_not_the_body(self):
        self.write("src/ui/header.tsx", "export function PageHeader({ title, actions, back, tone }: Props) {\n"
                   "  const label = title.toUpperCase()\n  return <header className=\"page\">{label}{actions}</header>\n}\n")
        self.commit("Add header")
        self.task({"src/mail/picker.tsx": "export function Picker({ title, actions, back, tone }: Props) {\n"
                   "  const [open, setOpen] = useState(false)\n  return <select onClick={() => setOpen(!open)}>{back}</select>\n}\n"})
        self.assertEqual(self.data()["similar"], [])

    def test_main_prints_version(self):
        self.task({"src/mail/refund.ts": "export const a = 1\n"})
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(phase_diff.main(["x", "P02", str(self.root)]), 0)
        self.assertIn("clean-dev phase_diff v6", out.getvalue())


if __name__ == "__main__":
    unittest.main()
