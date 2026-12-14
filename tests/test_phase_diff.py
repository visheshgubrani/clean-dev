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


PLAN5 = """# P02 Refund emails

Format: 5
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


class PhaseDiffV5Test(unittest.TestCase):
    """Ownership, size, growth, and similar bodies, each against a fresh repo."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.when = 1_800_000_000
        self.git("init", "-q")
        self.write("src/lib/hash.ts",
                   "export function hashToken(token: string) {\n"
                   "  const digest = createHash('sha256').update(token).digest('hex')\n"
                   "  return digest.slice(0, 32)\n}\n")
        self.commit("Initial")
        self.write("docs/plans/P02-refund-emails.md", PLAN5)
        self.commit("P02 Plan")
        self.edit_plan("Approved: pending", "Approved: 2026-11-01 all")
        self.commit("P02 Approve")

    def tearDown(self):
        shutil.rmtree(self.root)

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                        "-c", "commit.gpgsign=false", *args], cwd=self.root, check=True, capture_output=True)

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
        self.write("docs/plans/P03-later.md", PLAN5.replace("P02", "P03").replace("Approved: pending", "Approved: 2026-11-01 all"))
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
        self.log("\n### Review 1 · 2026-11-02\n- `src/mail/refund.ts` `sendRefund` — handle empty id — validate → P02-T03\n")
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

    def test_missing_standalone_approve_commit_flagged(self):
        self.write("docs/plans/P03-later.md", PLAN5.replace("P02", "P03"))
        self.commit("P03 Plan")
        p = self.root / "docs/plans/P03-later.md"
        p.write_text(p.read_text().replace("Approved: pending", "Approved: 2026-11-01 all"))
        self.commit("P03 Plan")
        self.write("src/mail/later.ts", "export const later = 1\n")
        self.commit("P03-T01 Send the `refund` email\n\nCheck: x")
        issues = phase_diff.collect(self.root, "P03")["ownership"]
        self.assertTrue(any("missing standalone `P03 Approve` commit" in i for i in issues), issues)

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
        self.assertIn("clean-dev phase_diff v5", out.getvalue())


if __name__ == "__main__":
    unittest.main()
