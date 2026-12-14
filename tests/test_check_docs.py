"""Tests for skills/clean-dev/scripts/check_docs.py.

Each case copies the good fixture, applies one mutation, and expects one message.
The good fixture: P01 is a frozen v2 plan (done) and P02 a v4 plan (built, reviewed,
manual checks pending), both in milestone 1, whose exit passed. Milestone 2 holds P03, a v5
plan in progress that cites the streaks spec; P04, a v5 research plan with a Result; and
P05, a v5 fix plan awaiting approval. ROADMAP has one unnumbered outline, and TARGET.md
one section for P03 and one for unplanned work.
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
import check_docs  # noqa: E402

GOOD = REPO / "tests" / "fixtures" / "good"
OLD = "docs/plans/P01-habit-logging.md"
BUILT = "docs/plans/P02-streak-calendar.md"
PLAN = "docs/plans/P03-daily-reminders.md"
STUDY = "docs/plans/P04-reminder-timing-study.md"
FIX = "docs/plans/P05-late-check-in-calendar-fix.md"
TARGET = "docs/TARGET.md"
ROADMAP = "docs/ROADMAP.md"
ARCH = "docs/ARCHITECTURE.md"
SPEC = "docs/specs/streaks.md"
DECISIONS = "docs/DECISIONS.md"


class CheckDocsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = self.tmp / "project"
        shutil.copytree(GOOD, self.root)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def replace(self, rel, old, new):
        path = self.root / rel
        text = path.read_text()
        self.assertIn(old, text, f"fixture lacks {old!r}")
        path.write_text(text.replace(old, new, 1))

    def append(self, rel, text):
        with (self.root / rel).open("a") as f:
            f.write(text)

    def assertError(self, fragment):
        errors = check_docs.lint(self.root).errors
        self.assertTrue(any(fragment in e for e in errors), f"{fragment!r} not in {errors}")

    def assertWarning(self, fragment):
        warnings = check_docs.lint(self.root).warnings
        self.assertTrue(any(fragment in w for w in warnings), f"{fragment!r} not in {warnings}")

    def assertClean(self):
        report = check_docs.lint(self.root)
        self.assertEqual(report.errors, [])
        self.assertEqual(report.warnings, [])

    # The fixture and the records around plans

    def test_good_fixture_is_clean(self):
        self.assertClean()
        self.assertEqual(check_docs.lint(self.root).summary,
                         ["P01 done 3/3 tasks", "P02 built 4/4 tasks, manual checks pending",
                          "P03 approved 1/3 tasks", "P04 approved 1/2 tasks", "P05 planned 0/1 tasks"])

    def test_old_logs_are_ignored(self):
        (self.root / "docs/logs/P09-orphan.md").write_text("# P09 log\n\n## Whatever\n")
        self.assertClean()

    def test_missing_agents(self):
        (self.root / "AGENTS.md").unlink()
        self.assertError("AGENTS.md: missing")

    def test_agents_status_warning(self):
        self.append("AGENTS.md", "Status: P03 in progress\n")
        self.assertWarning("status belongs in docs/ROADMAP.md")

    def test_agents_test_count_warning(self):
        self.append("AGENTS.md", "- Suite: 412 tests green\n")
        self.assertWarning("test counts belong in commits")

    def test_architecture_status_warning(self):
        self.replace(ARCH, "# Architecture\n", "# Architecture\n\nStatus: planned\n")
        self.assertWarning("ARCHITECTURE.md: status belongs in docs/ROADMAP.md")

    def test_duplicate_invariant(self):
        self.append(ARCH, "- I01 Again — enforced by `tests/queries.test.ts`\n")
        self.assertError("duplicate invariant I01")

    def test_legacy_layout_warning(self):
        (self.root / "phase1.md").write_text("# Phase 1\n")
        self.assertWarning("legacy plan location")

    # ROADMAP

    def test_bad_status(self):
        self.replace(ROADMAP, "| approved |", "| in progress |")
        self.assertError("P03 has status 'in progress'")

    def test_lettered_phase_id(self):
        self.replace(ROADMAP, "| P05 |", "| P03a |")
        self.assertError("bad phase ID 'P03a'")

    def test_plan_not_in_roadmap(self):
        self.replace(ROADMAP, "| P03 | Daily reminders | approved | [plan](plans/P03-daily-reminders.md) |\n", "")
        self.assertError("P03 is not listed in docs/ROADMAP.md")

    def test_archived_plan_link_allowed_for_done(self):
        archive = self.root / "docs/archive/phases"
        archive.mkdir(parents=True)
        (archive / "06-summary.md").write_text("# old\n")
        self.append(ROADMAP, "| P06 | Weekly summary | done | [plan](archive/phases/06-summary.md) |\n")
        self.assertEqual(check_docs.lint(self.root).errors, [])

    # Plans: shared checks

    def test_heading_mismatch(self):
        self.replace(PLAN, "# P03 Daily reminders", "# P04 Daily reminders")
        self.assertError("first line must be '# P03 <title>'")

    def test_bad_approved_line(self):
        self.replace(PLAN, "Approved: 2026-10-30 T01–T02", "Approved: yes")
        self.assertError("cannot parse approval group 'yes'")

    def test_checked_outside_approved_range(self):
        self.replace(PLAN, "- [ ] P03-T03", "- [x] P03-T03")
        self.assertError("P03-T03 is checked but outside the Approved: range")

    def test_status_approved_but_plan_pending(self):
        self.replace(PLAN, "Approved: 2026-10-30 T01–T02", "Approved: pending")
        self.replace(PLAN, "- [x] P03-T01", "- [ ] P03-T01")
        self.assertError("P03 is approved but its plan says 'Approved: pending'")

    def test_built_with_open_tasks(self):
        self.replace(BUILT, "- [x] P02-T04", "- [ ] P02-T04")
        self.assertError("P02 is built but 1 task(s) are unchecked")

    def test_unknown_format(self):
        self.replace(PLAN, "Format: 5", "Format: bogus")
        self.assertError("unknown 'Format: bogus'")

    def test_newer_format_warns(self):
        self.replace(PLAN, "Format: 5", "Format: 6")
        report = check_docs.lint(self.root)
        self.assertEqual(report.errors, [])
        self.assertTrue(any("newer than this script" in w for w in report.warnings), report.warnings)

    # Plans: frozen history

    def test_frozen_plans_skip_v4_rules(self):
        self.replace(OLD, "Check: `pnpm vitest run tests/routes.test.ts`\n", "")
        self.replace(OLD, "## Changes\n- none\n", "")
        self.assertClean()

    def test_frozen_v3_plan_is_tolerated(self):
        self.replace(BUILT, "Format: 4", "Format: 3")
        self.replace(BUILT, "  Done when: the contract and C3 hold in route tests.\n", "")
        self.assertClean()

    def test_frozen_plan_still_checks_approval(self):
        self.replace(OLD, "Approved: 2026-10-26 all", "Approved: 2026-10-26 T01")
        self.assertError("P01-T02 is checked but outside the Approved: range")

    def test_frozen_approved_with_every_task_checked(self):
        self.replace(ROADMAP, "| P01 | Habit logging | done |", "| P01 | Habit logging | approved |")
        self.assertWarning("P01 has every task checked but ROADMAP still says approved")

    # Plans: v4

    def test_v4_task_without_done_when(self):
        self.replace(PLAN, "  Done when: C2 and C3 hold, with tests at the day boundary.\n", "")
        self.assertError("P03-T02 needs an indented 'Done when:' line")

    def test_v4_duplicate_task(self):
        self.replace(PLAN, "\n## Acceptance", "- [ ] P03-T02 Show it again\n  Done when: x\n\n## Acceptance")
        self.assertError("duplicate task P03-T02")

    def test_v4_task_from_another_phase(self):
        self.replace(PLAN, "- [ ] P03-T03", "- [ ] P01-T03")
        self.assertError("task P01-T03 does not belong to P03")

    def test_v4_t00_task(self):
        self.replace(PLAN, "- [ ] P03-T03", "- [ ] P03-T00")
        self.assertError("never carry work into a phase as T00")

    def test_v4_too_many_tasks(self):
        extra = "".join(f"- [ ] P03-T{n:02d} Do more\n  Done when: x\n" for n in range(4, 11))
        self.replace(PLAN, "\n## Acceptance", f"{extra}\n## Acceptance")
        self.assertWarning("10 tasks; a phase is 8 tasks or fewer")

    def test_v4_missing_requirements(self):
        self.replace(PLAN, "## Requirements\n", "")
        self.assertError("P03-daily-reminders.md: missing section '## Requirements'")

    def test_v4_fix_needs_bug_section(self):
        self.replace(PLAN, "Kind: feature", "Kind: fix")
        self.assertError("missing section '## Bug'")

    def test_v4_needs_kind(self):
        self.replace(PLAN, "Kind: feature\n", "")
        self.assertError("needs 'Kind: feature | fix | research'")

    def test_v4_needs_depends_on(self):
        self.replace(PLAN, "Depends on: P02\n", "")
        self.assertError("needs a 'Depends on:' line")

    def test_v4_needs_touches(self):
        self.replace(BUILT, "Touches: `src/streaks.ts` (new), `src/routes.ts`, `src/views/`\n", "")
        self.assertError("needs a 'Touches:' line")

    def test_v5_touches_is_optional(self):
        self.replace(PLAN, "Touches: `src/reminders.ts` (new), `src/routes.ts`, `src/db/`\n", "")
        self.assertClean()

    def test_v4_needs_log(self):
        path = self.root / PLAN
        text = path.read_text()
        path.write_text(text[: text.index("## Log")])
        self.assertError("missing section '## Log'")

    def test_v4_oversized_plan_warning(self):
        self.replace(ROADMAP, "| P02 | Streak calendar | built |", "| P02 | Streak calendar | approved |")
        self.replace(BUILT, "\n## Tasks", "".join(f"- note {n}\n" for n in range(220)) + "\n## Tasks")
        self.assertWarning("lines above the Log; keep plans near 200")

    def test_v4_log_does_not_count_toward_size(self):
        self.append(PLAN, "".join(f"\n### Changed · 2026-11-0{n % 9 + 1}\nnote\n" for n in range(120)))
        self.assertClean()

    def test_v4_line_number_reference(self):
        self.replace(PLAN, "Touches: `src/reminders.ts` (new)", "Touches: `src/reminders.ts:42` (new)")
        self.assertWarning("line-number reference")

    def test_v4_banned_sub_unit_heading(self):
        self.replace(PLAN, "\n## Tasks", "\n### Unit 2 — more work\n\n## Tasks")
        self.assertWarning("use tasks (PNN-TNN)")

    # The Log

    def test_log_unknown_heading(self):
        self.append(PLAN, "\n### Notes · 2026-11-01\nsomething\n")
        self.assertWarning("unexpected log heading '### Notes")

    def test_log_entry_for_unknown_task(self):
        self.append(PLAN, "\n### P03-T09 · blocked · 2026-11-01\nQuestion: x\n")
        self.assertError("log entry for unknown task P03-T09")

    def test_v4_log_entry_too_long(self):
        self.replace(ROADMAP, "| P02 | Streak calendar | built |", "| P02 | Streak calendar | approved |")
        self.append(BUILT, "\n### Changed · 2026-11-01\n" + "".join(f"line {n}\n" for n in range(9)))
        self.assertWarning("log entry 'Changed · 2026-11-01' is over 8 lines")

    def test_closed_plan_skips_style_warnings(self):
        self.append(BUILT, "\n### Spike · 2026-10-28\n" + "".join(f"line {n}\n" for n in range(10)))
        self.replace(BUILT, "\n## Tasks", "".join(f"- note {n}\n" for n in range(220)) + "\n## Tasks")
        report = check_docs.lint(self.root)
        self.assertEqual(report.errors, [])
        self.assertFalse(any("P02-streak-calendar.md" in w for w in report.warnings), report.warnings)

    def test_v5_log_entry_over_word_budget(self):
        self.append(PLAN, "\n### Changed · 2026-11-01\n" + "word " * 81 + "\n")
        self.assertWarning("log entry 'Changed · 2026-11-01' is over 80 words")

    def test_log_must_be_last(self):
        self.append(PLAN, "\n## Notes\nx\n")
        self.assertError("'## Log' must be the last section")

    def test_duplicate_outcome(self):
        self.append(BUILT, "\n### Outcome · 2026-10-30\nManual: passed\n")
        self.assertWarning("more than one Outcome entry")

    def test_summary_shows_ready_and_blocked(self):
        self.append(PLAN, "\n### P03-T02 · blocked · 2026-11-01\nQuestion: x\n")
        self.assertIn("P03 approved 1/3 tasks, blocked", check_docs.lint(self.root).summary)
        self.append(PLAN, "\n### Ready for review · 2026-11-02\nFull check → pass.\n")
        self.assertIn("P03 approved 1/3 tasks, ready for review", check_docs.lint(self.root).summary)

    # Status against the Log

    def test_built_without_review(self):
        self.replace(BUILT, "### Review 1 · 2026-10-28", "### Changed · 2026-10-28")
        self.assertError("P02 is built but its Log has no Review entry")

    def test_outcome_but_not_built(self):
        self.replace(ROADMAP, "| P02 | Streak calendar | built |", "| P02 | Streak calendar | approved |")
        self.assertError("P02 has an Outcome entry but ROADMAP says approved")

    def test_every_task_checked_without_ready(self):
        self.replace(PLAN, "Approved: 2026-10-30 T01–T02", "Approved: 2026-10-30 all")
        self.replace(PLAN, "- [ ] P03-T02", "- [x] P03-T02")
        self.replace(PLAN, "- [ ] P03-T03", "- [x] P03-T03")
        self.assertWarning("P03 has every task checked but no 'Ready for review' entry")

    # DECISIONS

    def test_duplicate_decision(self):
        self.append(DECISIONS, "\n## D001 Again — accepted (P01)\nContext: x\nRejected: y — z\n")
        self.assertError("duplicate decision D001")

    def test_decision_without_status(self):
        self.append(DECISIONS, "\n## D003 Use Hono\nContext: x\n")
        self.assertError("D003 heading needs a status")

    def test_decision_without_rejected(self):
        self.replace(DECISIONS, "Rejected: A job queue — a second service for a handful of jobs a day.\n", "")
        self.assertWarning("D002 needs a 'Rejected:' line")

    def test_legacy_decision_with_status_in_body_is_accepted(self):
        long_body = "".join(f"- detail {n}\n" for n in range(12))
        self.append(DECISIONS, f"\n## D003: Use Hono\nDate: 2026-10-01 | Status: accepted\n{long_body}")
        self.assertClean()

    def test_decision_still_proposed_after_build(self):
        self.replace(DECISIONS, "proposed (P03)", "proposed (P02)")
        self.assertWarning("D002 is still proposed but P02 is built")

    # Specs

    def test_spec_needs_rules(self):
        self.replace(SPEC, "## Rules\n", "## Behavior\n")
        self.assertError("streaks.md: missing section '## Rules'")

    def test_spec_duplicate_rule(self):
        self.replace(SPEC, "- R3 ", "- R2 ")
        self.assertError("duplicate rule R2")

    def test_spec_unnumbered_rule(self):
        self.replace(SPEC, "- R3 ", "- ")
        self.assertWarning("number each rule R<n>")

    def test_spec_bad_name(self):
        (self.root / "docs/specs/Streak_Rules.md").write_text("# Streaks\n\n## Rules\n- R1 x\n")
        self.assertError("filename must be a kebab-case area name")

    def test_spec_oversized(self):
        self.append(SPEC, "".join(f"note number {n} about streaks\n" for n in range(260)))
        self.assertWarning("split a sub-area out past 1200")

    def test_spec_status_warning(self):
        self.replace(SPEC, "# Streaks\n", "# Streaks\n\nStatus: draft\n")
        self.assertWarning("streaks.md: status belongs in docs/ROADMAP.md")

    # Paths in lasting records

    def test_missing_path_in_architecture(self):
        self.replace(ARCH, "| `src/streaks.ts` |", "| `src/streak-calc.ts` |")
        self.assertError("`src/streak-calc.ts` does not exist")

    def test_missing_path_in_agents(self):
        self.replace("AGENTS.md", "- Dates/time: `src/dates.ts`", "- Dates/time: `src/lib/dates.ts`")
        self.assertError("AGENTS.md: `src/lib/dates.ts` does not exist")

    def test_missing_path_in_spec(self):
        self.replace(SPEC, "Code: `src/streaks.ts`", "Code: `src/streaks/index.ts`")
        self.assertError("streaks.md: `src/streaks/index.ts` does not exist")

    def test_paths_that_are_not_repo_paths_are_skipped(self):
        self.append(ARCH, "Uses `react-dom/client`, `application/json`, `https://x.dev/a`, `src/<area>/`, `~/bin/x`, `src/*.ts`, `docs/specs/later.md`.\n")
        self.assertClean()

    def test_paths_in_code_fences_are_skipped(self):
        self.append(ARCH, "\n```\n`src/gone.ts`\n```\n")
        self.assertClean()

    # Citations in plans that aren't built yet

    def test_cites_unknown_decision(self):
        self.replace(PLAN, "In-process timer (D002)", "In-process timer (D009)")
        self.assertError("cites D009, which is not in docs/DECISIONS.md")

    def test_cites_unknown_invariant(self):
        self.replace(PLAN, "I01 still holds", "I07 still holds")
        self.assertError("cites I07, which is not in docs/ARCHITECTURE.md invariants")

    def test_tag_names_unknown_spec(self):
        self.replace(PLAN, "[streaks new]", "[reminders R1]")
        self.assertError("[reminders R1] names no spec docs/specs/reminders.md")

    def test_new_area_tag_creates_its_spec_at_close(self):
        self.replace(PLAN, "[streaks new]", "[reminders new]")
        self.assertEqual(check_docs.lint(self.root).errors, [])

    def test_tag_names_unknown_rule(self):
        self.replace(PLAN, "[streaks new]", "[streaks R9]")
        self.assertError("docs/specs/streaks.md has no rule R9")

    def test_prose_cites_unknown_rule(self):
        self.replace(PLAN, "the same day streaks R1 counts", "the same day streaks R7 counts")
        self.assertError("cites streaks R7, which docs/specs/streaks.md does not have")

    def test_read_names_unknown_spec(self):
        self.replace(PLAN, "Read: streaks, D002, I01", "Read: streaks, billing, D002, I01")
        self.assertError("Read: 'billing' names no spec")

    def test_cites_another_plans_requirements(self):
        self.replace(PLAN, "C4. Saving the same time twice", "C4. As in P02 C2, saving the same time twice")
        self.assertWarning("cites P02's requirements; cite the spec rule instead")

    def test_built_plans_are_not_checked_for_citations(self):
        self.replace(BUILT, "[streaks new] An unknown", "[streaks R9] An unknown")
        self.assertClean()

    # v5: AGENTS.md

    def test_agents_needs_workflow_block(self):
        self.replace("AGENTS.md", "## Workflow\nEvery change follows the clean-dev skill", "## Process\nEvery change follows the clean-dev skill")
        self.assertError("needs the '## Workflow' block naming clean-dev")

    def test_agents_over_word_budget(self):
        self.append("AGENTS.md", "".join(f"- Rule {n}: keep the habit tracker simple and fast\n" for n in range(90)))
        self.assertWarning("words; keep it to 700")

    def test_agents_long_line(self):
        self.append("AGENTS.md", "- Research: `pnpm study " + "--flag value " * 25 + "`\n")
        self.assertWarning("1 line(s) over 250 characters")

    def test_agents_owner_list_is_a_module_index(self):
        extra = "".join(f"- Concern {n}: `src/dates.ts`\n" for n in range(14))
        self.replace("AGENTS.md", "- Dates/time: `src/dates.ts`\n", "- Dates/time: `src/dates.ts`\n" + extra)
        self.assertWarning("'Where things live' has 17 bullets")

    def test_agents_owner_line_with_many_paths(self):
        self.replace("AGENTS.md", "- Dates/time: `src/dates.ts`", "- Dates/time: `src/dates.ts`, `src/env.ts`, `src/streaks.ts`")
        self.assertWarning("1 owner line(s) name more than 2 paths")

    def test_pointer_file_must_name_agents(self):
        (self.root / "CLAUDE.md").write_text("# Notes\nBe careful.\n")
        self.assertWarning("CLAUDE.md: should point at AGENTS.md")
        (self.root / "CLAUDE.md").write_text("@AGENTS.md\n")
        self.assertClean()

    # v5: ARCHITECTURE and specs

    def test_imports_flow_needs_enforcement(self):
        self.replace(ARCH, " Enforced by `tests/architecture.test.ts`.", "")
        self.assertWarning("the 'Imports flow:' line names no check")

    def test_architecture_over_word_budget(self):
        self.append(ARCH, "".join(f"Note {n} about how the routes, queries, and streak code fit together.\n" for n in range(120)))
        self.assertWarning("words; keep it near 1500")

    def test_spec_rule_over_word_budget(self):
        self.replace(SPEC, "- R3 An unknown habit id → 404 `habit_not_found`.", "- R3 An unknown habit id → 404 `habit_not_found`" + " and more" * 30 + ".")
        self.assertWarning("1 rule(s) over 60 words; split each into smaller rules: R3 (69)")

    def test_spec_too_many_diagrams(self):
        self.append(SPEC, "\n## Flow\n" + "```mermaid\nflowchart LR\n  a --> b\n```\n" * 3)
        self.assertWarning("3 diagrams; keep one per flow")

    def test_mermaid_does_not_count_toward_words(self):
        self.append(SPEC, "\n## Flow\n```mermaid\nflowchart LR\n" + "  a --> b\n" * 500 + "```\n")
        self.assertClean()

    # v5: ROADMAP

    def test_numbered_outline_without_plan(self):
        self.append(ROADMAP, "| P06 | Weekly summary | planned | — |\n")
        self.assertWarning("P06 is numbered but has no plan")

    def test_dropped_phase_needs_no_plan(self):
        self.append(ROADMAP, "| P06 | Weekly email (dropped: no email) | dropped | — |\n")
        self.assertClean()

    def test_later_milestone_started_before_exit(self):
        self.replace(ROADMAP, "Exit result: passed 2026-10-30", "Exit result: pending")
        self.assertWarning("Milestone 2 has P03, P04 under way while Milestone 1's exit is pending")

    def test_milestone_without_exit_result_counts_as_pending(self):
        self.replace(ROADMAP, "Exit result: passed 2026-10-30\n", "")
        self.assertWarning("Milestone 1's exit is pending")

    # v5: plans

    def test_decimal_task_id(self):
        self.replace(PLAN, "- [ ] P03-T03 Add", "- [ ] P03-T02.1 Add")
        self.assertError("task ID P03-T02.1: number tasks T01, T02")

    def test_lettered_task_id(self):
        self.replace(PLAN, "- [ ] P03-T03 Add", "- [ ] P03-T02b Add")
        self.assertError("task ID P03-T02b")

    def test_research_needs_question(self):
        self.replace(STUDY, "## Question\n", "## Notes\n")
        self.assertError("P04-reminder-timing-study.md: missing section '## Question'")

    def test_v4_has_no_research_kind(self):
        self.replace(STUDY, "Format: 5", "Format: 4")
        self.assertError("needs 'Kind: feature | fix'")

    def test_track_heading(self):
        self.replace(PLAN, "\n## Tasks", "\n### Track B — the form\n\n## Tasks")
        self.assertWarning("not sub-units")

    def test_milestone_approval(self):
        self.replace(PLAN, "Approved: 2026-10-30 T01–T02", "Approved: 2026-10-30 milestone 2")
        self.assertClean()

    def test_milestone_approval_needs_the_milestone(self):
        self.replace(PLAN, "Approved: 2026-10-30 T01–T02", "Approved: 2026-10-30 milestone 3")
        self.assertError("approved as part of milestone 3, which ROADMAP doesn't have")

    def test_milestone_approval_must_match_the_row(self):
        self.replace(PLAN, "Approved: 2026-10-30 T01–T02", "Approved: 2026-10-30 milestone 1")
        self.assertError("approved as part of milestone 1, but ROADMAP lists P03 elsewhere")

    # v5: budgets for plans not built yet

    def test_plan_over_word_budget(self):
        self.replace(PLAN, "\n## Requirements", "\n" + "The banner explains itself clearly. " * 200 + "\n\n## Requirements")
        self.assertWarning("words above the Log; aim near 500")

    def test_budgets_skip_built_plans(self):
        self.replace(BUILT, "\n## Requirements", "\n" + "The calendar explains itself clearly. " * 300 + "\n\n## Requirements")
        self.assertClean()

    def test_requirement_over_word_budget(self):
        self.replace(PLAN, "C4. Saving the same time twice leaves one reminder.", "C4. Saving the same time twice leaves one reminder" + " and more" * 30 + ".")
        self.assertWarning("C4 is 69 words")

    def test_read_lists_too_much(self):
        self.replace(PLAN, "Read: streaks, D002, I01", "Read: streaks, D001, D002, I01, `src/routes.ts`, `src/db/`, `src/env.ts`")
        self.assertWarning("Read: lists 7 items")

    def test_task_title_over_word_budget(self):
        self.replace(PLAN, "- [ ] P03-T03 Add the reminder settings form", "- [ ] P03-T03 Add the reminder settings form, the validation, the toast, and the settings page")
        self.assertWarning("P03-T03 title is 13 words")

    def test_task_assigns_record_edits(self):
        self.replace(PLAN, "  Done when: the form saves through the endpoint", "  Done when: docs/specs/streaks.md and DECISIONS are updated; the form saves through the endpoint")
        self.assertWarning("P03-T03 assigns record edits")

    def test_fix_plan_over_budget(self):
        extra = "".join(f"- [ ] P05-T0{n} Fix more\n  Done when: x\n" for n in range(2, 6))
        self.replace(FIX, "\n## Acceptance", f"{extra}\n## Acceptance")
        self.assertWarning("a fix plan is 3 tasks and 400 words or fewer")

    # v5: the Log

    def test_review_line_needs_a_route(self):
        self.append(PLAN, "\n### Review 1 · 2026-11-02\n- `src/reminders.ts` `due` — misses DST — use the dates owner\n")
        self.assertError("review line needs one route")

    def test_review_line_routes_to_unknown_task(self):
        self.append(PLAN, "\n### Review 1 · 2026-11-02\n- `src/reminders.ts` `due` — misses DST — fix it → P04-T03\n")
        self.assertError("routes to P04-T03, which is not a task of P03")

    def test_review_routes_are_accepted(self):
        self.append(PLAN, "\n### Review 1 · 2026-11-02\n- `a` — b — c → fixed\n- `a` — b — c → P03-T03\n- `a` — b — c → backlog\n- `a` — b — c -> user\n")
        self.assertClean()

    def test_review_without_findings_says_so(self):
        self.append(PLAN, "\n### Review 1 · 2026-11-02\nLooked fine.\n")
        self.assertWarning("lists no findings; write 'No findings.'")

    def finish_study(self, outcome):
        self.replace(STUDY, "- [ ] P04-T02", "- [x] P04-T02")
        self.append(STUDY, "\n### Ready for review · 2026-11-04\nFull check → pass.\n\n### Review 1 · 2026-11-04\nNo findings.\n"
                    f"\n### Outcome · 2026-11-04\n{outcome}\n")
        self.replace(ROADMAP, "| P04 | Reminder timing study | approved |", "| P04 | Reminder timing study | done |")

    def test_outcome_needs_delivered_and_manual(self):
        self.finish_study("Shipped it.")
        self.assertError("the Outcome needs a 'Delivered:' line")
        self.assertError("the Outcome needs 'Manual: none | passed")

    def test_done_with_manual_pending(self):
        self.finish_study("Delivered: a default of 19:00.\nManual: pending: a week of real reminders")
        self.assertError("P04 is done but its manual checks are pending")
        self.append(STUDY, "\n### Manual · 2026-11-11\nA week of real reminders → passed.\n")
        self.assertEqual(check_docs.lint(self.root).errors, [])

    def test_result_entry_needs_a_known_task(self):
        self.append(STUDY, "\n### P04-T07 · result · 2026-11-03\n20:00 → 58%.\n")
        self.assertError("log entry for unknown task P04-T07")

    # v5: DECISIONS

    def test_proposed_decision_over_word_budget(self):
        self.replace(DECISIONS, "Consequence: Reminders pause while the server is down.", "Consequence: Reminders pause while the server is down" + " and more" * 60 + ".")
        self.assertWarning("D002 is 1")

    def test_revisit_when_names_a_phase(self):
        self.replace(DECISIONS, "Revisit when: more than one server process runs.", "Revisit when: P06 starts.")
        self.assertWarning("D002 'Revisit when:' names a phase")

    def test_decision_proposed_for_unplanned_phase(self):
        self.append(DECISIONS, "\n## D003 Weekly page as HTML — proposed (P09)\nContext: x\nDecision: y\nRejected: z — w\n")
        self.assertWarning("D003 is proposed for P09, which has no plan")

    # v5: TARGET.md, trackers, and IDs in source

    def test_target_section_built_must_go(self):
        self.replace(TARGET, "## Reminders (P03)", "## Calendar (P02)")
        self.assertError("section 'Calendar (P02)' was built by P02")

    def test_target_section_partly_built(self):
        self.replace(TARGET, "## Reminders (P03)", "## Reminders (P02, P03)")
        self.assertWarning("trim what P02 built")

    def test_target_row_for_built_phase(self):
        self.append(TARGET, "\n## Port from legacy\n| Legacy | Lands in | Phase |\n| --- | --- | --- |\n| `old/streak.js` | `src/streaks.ts` | P02 |\n")
        self.assertWarning("a row for P02, which is built; delete it")

    def test_stray_tracker_file(self):
        (self.root / "docs/known-gaps.md").write_text("# Known gaps\n- x\n")
        self.assertWarning("known-gaps.md: a separate list of open work drifts")

    def test_ids_in_source(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        (self.root / "src/reminders.ts").write_text("// per D002, see P03-T02\nexport const x = 1\n")
        subprocess.run(["git", "add", "-A"], cwd=self.root, check=True)
        self.assertWarning("1 source lines carry plan, decision, or milestone IDs")

    def test_exit_code(self):
        with redirect_stdout(io.StringIO()):
            self.assertEqual(check_docs.main(["x", str(self.root)]), 0)
            self.assertIn("clean-dev check_docs v5", sys.stdout.getvalue())
            (self.root / "AGENTS.md").unlink()
            self.assertEqual(check_docs.main(["x", str(self.root)]), 1)

    # Refined v5 checks: AGENTS, empty specs, requirements cap, linear review, and closure integrity

    def test_agents_owner_bullet_too_wordy(self):
        self.replace(
            "AGENTS.md",
            "- Dates/time: `src/dates.ts`",
            "- Dates/time: `src/dates.ts` (" + " ".join(["detail"] * 38) + ")",
        )
        self.assertWarning("owner line(s) exceed 35 words")

    def test_agents_too_many_gotchas_or_patterns(self):
        extra = "".join(f"- Trap {n}: avoid doing {n}.\n" for n in range(11))
        self.replace("AGENTS.md", "- Day strings come from the client's zone; never derive \"today\" on the server (D001).", extra)
        self.assertWarning("'Gotchas' has 11 bullets")

    def test_agents_hardcoded_home_path(self):
        self.append("AGENTS.md", "\n- Helper: `/home/alice/bin/check.sh`\n")
        self.assertWarning("hardcoded home path")

    def test_spec_empty_placeholder_warns(self):
        (self.root / "docs/specs/quests.md").write_text("# Quests\n\n## Rules\n\nPopulated at close.\n")
        self.assertWarning("has no rules yet")

    def test_plan_too_many_requirements_warns(self):
        extra = "".join(f"C{n}. Behavior {n} holds.\n" for n in range(5, 15))
        self.replace(PLAN, "C4. Saving the same time twice leaves one reminder.", f"C4. Saving the same time twice leaves one reminder.\n{extra}")
        self.assertWarning("14 requirements; past 12")

    def test_v5_second_review_and_second_ready_warn(self):
        self.append(PLAN, "\n### Ready for review · 2026-11-02\nPass.\n\n### Review 1 · 2026-11-02\nNo findings.\n"
                          "\n### Ready for review · 2026-11-03\nAgain.\n\n### Review 2 · 2026-11-03\nNo findings.\n")
        warnings = check_docs.lint(self.root).warnings
        self.assertTrue(any("more than one Review entry" in w for w in warnings), warnings)
        self.assertTrue(any("more than one 'Ready for review' entry" in w for w in warnings), warnings)

    def test_review_multiple_fix_tasks_errors(self):
        self.append(PLAN, "\n### Review 1 · 2026-11-02\n- `a` — one — fix → P03-T02\n- `b` — two — fix → P03-T03\n")
        self.assertError("routes findings to multiple fix tasks (P03-T02, P03-T03)")

    def test_partial_manual_pending_errors_on_done(self):
        self.finish_study("Delivered: a default of 19:00.\nManual: passed: local checks; pending: phone check")
        self.assertError("P04 is done but its manual checks are pending")
        self.append(STUDY, "\n### Manual · 2026-11-11\nDesktop passed; phone check still pending.\n")
        self.assertError("P04 is done but its manual checks are pending")
        self.append(STUDY, "\n### Manual · 2026-11-12\nPhone check → passed.\n")
        self.assertEqual(check_docs.lint(self.root).errors, [])

    def test_unresolved_user_finding_errors_before_outcome(self):
        self.replace(STUDY, "- [ ] P04-T02", "- [x] P04-T02")
        self.append(STUDY, "\n### Ready for review · 2026-11-04\nFull check → pass.\n"
                           "\n### Review 1 · 2026-11-04\n- `src/env.ts` — policy question — confirm → user\n"
                           "\n### Outcome · 2026-11-04\nDelivered: timing study.\nManual: none\n")
        self.replace(ROADMAP, "| P04 | Reminder timing study | approved |", "| P04 | Reminder timing study | done |")
        self.assertError("unresolved '→ user' finding")
        # Even adding Changed after Outcome is invalid — resolution must precede Outcome.
        self.append(STUDY, "\n### Changed · 2026-11-04\nUser confirmed too late.\n")
        self.assertError("unresolved '→ user' finding")

    def test_user_finding_resolved_before_outcome_is_clean(self):
        self.replace(STUDY, "- [ ] P04-T02", "- [x] P04-T02")
        self.append(STUDY, "\n### Ready for review · 2026-11-04\nFull check → pass.\n"
                           "\n### Review 1 · 2026-11-04\n- `src/env.ts` — policy question — confirm → user\n"
                           "\n### Decision · 2026-11-04\nUser confirmed current behavior.\n"
                           "\n### Outcome · 2026-11-04\nDelivered: timing study.\nManual: none\n")
        self.replace(ROADMAP, "| P04 | Reminder timing study | approved |", "| P04 | Reminder timing study | done |")
        self.assertEqual(check_docs.lint(self.root).errors, [])

    def test_closed_v5_plan_without_outcome_errors(self):
        self.replace(STUDY, "- [ ] P04-T02", "- [x] P04-T02")
        self.append(STUDY, "\n### Ready for review · 2026-11-04\nFull check → pass.\n\n### Review 1 · 2026-11-04\nNo findings.\n")
        self.replace(ROADMAP, "| P04 | Reminder timing study | approved |", "| P04 | Reminder timing study | done |")
        self.assertError("P04 is done but its Log has no Outcome entry")

    def test_clock_and_write_lock_not_skipped_by_source_ids(self):
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        (self.root / "src/Clock.kt").write_text("// P01-T01 clock\nfun now() = 0\n")
        (self.root / "src/write-lock.ts").write_text("// P01-T02 lock\nexport const l = 1\n")
        (self.root / "pnpm-lock.yaml").write_text("# P01-T03 lockfile\n")
        subprocess.run(["git", "add", "-A"], cwd=self.root, check=True)
        warnings = check_docs.lint(self.root).warnings
        hit = [w for w in warnings if "source lines carry plan" in w]
        self.assertTrue(hit and "2 source lines" in hit[0], warnings)


if __name__ == "__main__":
    unittest.main()
