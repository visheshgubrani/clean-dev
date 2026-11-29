# Clean Dev

A lean agent skill for building applications in small approved steps, with engineering records that stay true. A planner decides what must hold, a builder decides how, and a reviewer who didn't build it reads the real diff once. Two scripts check what prose can't enforce.

- **Foundations once.** Constraints and stack decisions with their tradeoffs; an as-built architecture with an enforced import direction; living specs per area; one owner per concern; and, for rewrites, a target design that shrinks as phases build it. Plans cite these records instead of copying them.
- **Three lanes, sized to the work.**
  - *Direct change:* one commit.
  - *Fix plan:* 3 tasks or fewer.
  - *Phase:* one demoable outcome.

  Research plans cover experiments whose result decides what to build. Milestones group phases behind an exit test.
- **Plans state the change, not the code.** Requirements are tagged against spec rules, contracts are exact only where a seam changes, and choices carry the alternative they rejected. The budgets are in words.
- **Git is the audit trail.** Each task is one commit whose trailers record the check that ran, the builder's choices, and follow-ups. The plan's append-only Log holds only what git can't.
- **Independent review, once.** The reviewer reruns the checks, fixes trivial findings inline, sends the rest to one fix task, verifies that diff alone, and closes the phase.
- **Hard on integrity, flexible on judgment.**
  - *Errors:* missing records, bad IDs or routes, reviews that aren't independent, edited Logs.
  - *Warnings:* budgets, diff size, growing files, duplicate helpers. The agent fixes each one or answers it in one line.
  - *Free:* everything inside an approved plan is the builder's call.

## Install

Install with [Vercel's Skills CLI](https://github.com/vercel-labs/skills):

```bash
npx skills add visheshgubrani/clean-dev --skill clean-dev -g
```

The CLI lets you choose your coding agents, and links one shared install into each of them. Omit `-g` to install only in the current project. The scripts need Python 3.9+ and git, and no packages.

## The loop

```mermaid
flowchart LR
  P[Plan] --> A{Approve · you}
  A --> B[Build<br/>one commit per task]
  B --> R[Review + close<br/>a session that didn't build]
  R -->|clean| D[built / done]
  R -->|findings| X[One fix task]
  X --> V[Verify that diff + close]
  V --> D
```

| Step | Model | Prompt |
| --- | --- | --- |
| Plan | strong | `Use $clean-dev to plan the next phase: <what you want>.` |
| Approve | you | `Approve P07.`, `Approve P07 T01–T04.`, or `Approve milestone 3.` |
| Build | any | `Use $clean-dev to build P07.` |
| Review and close | strong, new session or subagent | `Use $clean-dev to review P07.` |
| Fix, if needed | any | `Use $clean-dev to build P07 T05.`, then review again; the second review checks only the fix |

**Milestone approval** is for long agentic runs. The agent plans, builds, reviews (with a fresh subagent) and closes each phase of the milestone in turn. It stops on:
- a block;
- an unsettled contract, schema, dependency, or service;
- a finding that needs you;
- manual checks;
- the milestone's exit test.

Other entry points:

- **New app:** `Use $clean-dev to start <app idea>. Write the foundations and plan P01.`
- **Rewrite:** `Use $clean-dev to rewrite <old repo> as <new repo>.` This writes TARGET.md with a porting table, and the first phase.
- **Existing repo:** `Use $clean-dev to adopt this repo.` This archives old phase docs, folds gap lists into the Backlog, and writes the foundation records.
- **Bug:** `Use $clean-dev to fix <symptom>.` A clear cause with no contract, schema, or dependency change is a direct commit; anything else is a fix plan.
- **Experiment:** `Use $clean-dev to plan a study: <question>.` This is a research plan with a decision rule and a holdout used once.

## Project records

| Record | Holds |
| --- | --- |
| `AGENTS.md` | Commands, one owner per concern, Patterns, "When you change", Gotchas, rules, and the Workflow block every session follows. 700 words or fewer, never status. |
| `docs/ARCHITECTURE.md` | Structure as built: context diagram, modules, import direction and its check, invariants (`I01…`), boundaries, glossary. |
| `docs/specs/<area>.md` | What one area does now: rules (`R1…`, 60 words or fewer each), one diagram per flow, pointers to contract files. |
| `docs/TARGET.md` | For rewrites: the intended design not yet built. Each close deletes what it built. |
| `docs/DECISIONS.md` | Lasting choices (`D001…`), each with the rejected alternative and a measured "revisit when". |
| `docs/ROADMAP.md` | Goal, constraints, milestones with exit tests, the phase table (the **only** place for status), unnumbered Next outlines, and the Backlog. |
| `docs/plans/P07-slug.md` | Goal, requirements, seams, tasks, acceptance, and an append-only Log. |
| `docs/ops/`, `docs/reports/` | Runbooks, and write-once reports: bug hunts, audits, incidents, studies. |
| git | One commit per task: `P07-T03 <title>`, with `Check:`, `Choices:`, and `Follow-up:` trailers. |

**IDs.** `P07` is a phase, numbered when its plan is written. `P07-T03` is a task (one commit; never decimal or lettered). `C1` is a plan requirement, `checkout R6` a spec rule, `D014` a decision, and `I05` an invariant. IDs never go in code. Status goes `planned → approved → built → done`, plus `dropped`.

## Scripts

```bash
python3 <path-to-skill>/scripts/check_docs.py <project-root>   # lint the records; exit 1 on errors
python3 <path-to-skill>/scripts/phase_diff.py P07 [root]       # builder pre-flight and reviewer report
```

**`check_docs.py`** errors on integrity problems:
- missing records or the AGENTS.md Workflow block;
- bad phase or task IDs, and decimal or lettered tasks;
- approval, status, and Log contradictions;
- review lines without exactly one valid route;
- a phase marked done while its manual checks are pending;
- citations of rules, decisions, or invariants that don't exist;
- missing code paths;
- TARGET sections for phases already built.

It warns on what needs a decision:
- word budgets for plans, requirements, task titles, specs, rules, AGENTS.md, ARCHITECTURE, decisions, and Log entries;
- owner lists that became module indexes;
- numbered phases with no plan;
- later milestones started before an earlier exit;
- decisions proposed for unplanned phases;
- stray gap or TODO lists;
- plan IDs in source.

**`phase_diff.py`** prints the phase's BASE commit and flags:
- who wrote what: task commits that write the reviewer's or planner's entries or records, edits to the append-only Log, a plan committed already approved, and a review that shares a commit with Ready for review or follows it within minutes;
- task and phase diffs past 600 and 3,000 non-test lines;
- files that grew past 400 lines;
- new names and new function bodies that duplicate existing code, so a helper renamed from `hash` to `tokenHash` still matches;
- debug statements and IDs in code;
- files outside `Touches:`;
- task commits that don't match the plan;
- `Follow-up:` trailers.

Tests: `python3 -m unittest discover -s tests`.

## What v5 fixes

v4 ran a full app rewrite (12 plans, 79 tasks) and the later phases of a second app. Audits of both repos found the same failures again and again. In nearly every case the rule existed as prose and nothing checked it.

| Failure in v4 | What v5 does |
| --- | --- |
| Plans met the 200-line cap with 900-character lines, at 1,450–2,300 words each. Specs grew a 2,288-character rule. | Word budgets, as flags to decide on |
| Reviews ran in the building session: task, Ready, Review, and Close in the same minute. A later review found 14 bugs, including a leaked password. Builders wrote their own `cleared` entries. | Ownership and timing checks in the Phase diff. A fresh subagent counts as an independent reviewer. |
| One repo never adopted the record layout, because its AGENTS.md defined another process, and nothing noticed. | Every session starts with the Docs check. A required Workflow block in AGENTS.md governs even sessions that never load the skill. |
| After launch, agents dropped the workflow (phase-ID commits fell from 71% to 11%) and invented gap lists and decision logs. | A fix lane, the Backlog as the only list of open work, and homes for runbooks and reports |
| Experiment results leaked into `Check:` trailers. A rewrite's target doc never shrank. Inserted phases got out-of-order numbers. | Research plans with `result` entries; TARGET.md, checked against what is built; phases numbered at plan time |
| Duplicate helpers hid under new names (a sha256 helper ×7), and file-size flags were ignored as noise. | Body-similarity detection, and flags for file growth instead of size |

## Upgrading from v4

1. Closed plans stay as history.
2. An in-flight Format 4 plan finishes under v4 rules.
3. Write the next plan as Format 5.
4. Replace the Workflow section of AGENTS.md with the v5 block (templates.md).
5. Move unplanned ROADMAP rows into `## Next` without numbers.
6. Rename a target design doc to `docs/TARGET.md`, and delete what is built.
7. Fold gap lists into the Backlog.
8. Run the Docs check, and fix what it flags in the records you touch.

See [foundations.md](skills/clean-dev/references/foundations.md) "Upgrading from v4". Repos on v1–v3, or with ad-hoc docs, run `Use $clean-dev to adopt this repo.`

## What's in the skill

| File | Read by |
| --- | --- |
| [SKILL.md](skills/clean-dev/SKILL.md) | every mode: lanes, records, ownership, IDs, approval, risk checklist, lean-code rules |
| [building.md](skills/clean-dev/references/building.md) | builder |
| [planning.md](skills/clean-dev/references/planning.md) | planner |
| [review.md](skills/clean-dev/references/review.md) | reviewer |
| [foundations.md](skills/clean-dev/references/foundations.md) | new apps, rewrites, adoption, upgrades |
| [templates.md](skills/clean-dev/references/templates.md) | planner and reviewer when writing records |
| [plan-example.md](skills/clean-dev/references/plan-example.md) | planner: a phase from spec to close, and a fix plan |
| [lean-code.md](skills/clean-dev/references/lean-code.md) | reviewer, and anyone who needs the long form of the rules |

Each mode loads SKILL.md plus only its own files.

## Contribute

Open an issue or pull request with a concrete example of where the workflow breaks down or adds overhead. Keep changes concise, and test them against a realistic task.

## License

[MIT](LICENSE). Copyright 2026 Vishesh Gubrani.
