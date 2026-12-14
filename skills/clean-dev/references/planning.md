# Planning

This file is for the model that plans. A builder follows [building.md](building.md), and a session that didn't build reviews by [review.md](review.md). Your plan settles what must hold (behavior, seams, and consequential choices) so the builder can't build the wrong thing. Leave the how to the builder.

## Approval

- **Before approval** you may inspect, reproduce, and write planning records: the plan, specs, TARGET, DECISIONS, and ROADMAP. You may not scaffold, install, change implementation or configuration, or deploy.
- **Steps:**
  1. Write the plan with `Approved: pending`. Add its ROADMAP row as `planned` under the milestone whose exit it serves, and remove its outline from `## Next` (an empty Next is fine). If TARGET has a section for it, add the new ID to that heading.
  2. Commit `P07 Plan`, with one line in the body answering each new or worsened Docs check warning.
  3. Present the plan and the choices that need the user, and ask for approval.
  4. On a yes, commit `P07 Approve` (which sets the `Approved:` line and the ROADMAP row to `approved`), then immediately switch to [building.md](building.md) and start T01 in the same turn. Stop after `P07 Approve` only if the user explicitly asked to only approve or to build in a separate session.
- **Scope changes after approval** need approval before a builder runs them: a new task (other than the review fix task), or a change to approved requirements, contracts, decisions, or invariants. Edit the plan, append a `Changed` entry, and commit `P07 Changed`.

## Horizon and size

- **ROADMAP `## Next`** outlines every foreseeable phase in 1–3 lines, unnumbered. An outline gets the next P-number when you write its plan.
- **Detail only the next plan in each area.** Never plan against code that an unbuilt phase will create.
- **One phase is one outcome you could demo:** 8 tasks or fewer, and about 500 words above the Log. The check flags plans past 1,000, and plans past 12 C-items. As a planning signal, if `Goal` needs more than 2 sentences, `In:` lists more than ~4 distinct capabilities, or the user would approve part of it on its own, split into independently demonstrable phases before writing tasks.
- **Big work doesn't make big plans.**
  - Design that spans phases is written once, in TARGET, a spec, or DECISIONS.
  - A large outcome is a milestone with an exit test.
  - Each phase cites those records.
  - *Seen:* plans of 1,450–2,300 words that fit a 200-line cap by writing 900-character lines; most of their words were private design.
- **Order by risk:** unknowns and integrations first, behind spikes; the data model before the features on it; vertical slices before polish.
- **The Backlog** takes ideas and non-urgent bugs as one-line bullets under an area.

## Read before you write

- **Read** the specs the phase touches, the TARGET section it builds, the D and I entries around it, and the code at the seams.
- **Write missing specs first.** If an area's behavior lives only in older plans, write its spec from the code first ([foundations.md](foundations.md) "Specs"). Never cite another plan's C-items. Never create an empty placeholder spec file (`docs/specs/<area>.md` with 0 rules) during planning; tag new areas `[slug new]` and let Close create the spec.
- **Stop reading once you can state the seams and the failure cases.** Internals are the builder's.

## Requirements

- **Make each one testable.** Number each requirement as a C-item of 60 words or fewer that a test or acceptance step can check. Describe observable behavior, never code structure.
- **Tag lasting changes:** `[checkout R6]` replaces or removes R6, and `[checkout new]` adds a rule. A new area of behavior gets its own spec slug, and the reviewer creates that spec at close. An untagged item stays local to the phase. Cite rules that keep holding ("checkout R1–R5 keep holding") instead of restating them.
- **Walk the risk checklist** in SKILL.md, and state each item that applies.
- **Give performance targets as numbers** from ROADMAP `Constraints:`, with how Auto acceptance measures them.

## Design

Design is required when the phase changes a public contract, a persisted format, or the architecture.

**The seam test:** name something only if another module, a stored row, a caller outside the app, or a second task depends on it. Everything else is the builder's.

- **State exactly what the phase changes among** these seams: APIs, routes, and CLI arguments; persisted formats and the migration strategy; compatibility with old data and clients; env and config names; security and trust; and the failure semantics a caller sees (retries, idempotency, timeouts, the state left behind).
- **Write each contract as a one-line delta** against its source-of-truth file (OpenAPI, schema, proto, test vectors). Never paste the shape.
- **Draw a diagram** (Mermaid) for a new flow of more than 3 steps, a process boundary, or 3 or more states.
- **Owners:** name the owner for each new concern, and the existing owner reused. Confirm each with `grep`.
- **Choices table** (`Question | Decision | Rejected | Why`):
  - Add a row only for a viable rejected alternative that changes behavior, a seam, cost, or risk.
  - Cite an accepted D instead of restating it.
  - A new dependency needs a row, with "write ~30 lines ourselves" among the alternatives.
  - A choice a later planner might undo gets a `proposed (P07)` DECISIONS entry.

### What a plan never contains

- **Private design:** helpers, classes, internal modules, signatures, or column-by-column detail.
- **Copies:** pasted spec rules, decisions, rates, or formulas that a spec, config, or source file owns. Cite them.
- **Text nobody depends on:** log text, internal error text, test setup, step-by-step edits, `file:line` references.
- **Record edits as tasks:** specs, DECISIONS, ROADMAP, and TARGET change at Close.

The test: if two good engineers would do it differently and both would pass review, leave it out.

- *Seen:* a Design listed 16 internal record classes and 7 internal modules, and its review still found 14 bugs. The detail bought no correctness; the stated failure cases did.

## Tasks

- **One checklist.** Each task has a verb title of 10 words or fewer, and an indented `Done when:` that cites the C-IDs it satisfies and names the failure cases it tests. Optional fields are `Check:`, `Avoid:`, and `Checkpoint:`.
- **Size by expected diff:** about 400 changed non-test lines per task, and 2,500 per phase. The Phase diff flags past 600 and 3,000. A title that needs "and" twice is two tasks. *Seen:* 7 tasks carrying 8,695 inserted lines.
- **Order:** contracts and data, pure logic, adapters, wiring and UI, then deleting the replaced path.
- **Spikes** come first. A spike's `Done when:` holds its decision rule ("p95 < 200 ms → keep SQLite; otherwise block").
- **Checkpoints are rare.** Use one only on a task whose seam later tasks copy, or on a static mock for new screens. A `Checkpoint:` task is completed, ticked, and committed before pausing (never put "user signed off" inside `Done when:`); `blocked` is only when a task cannot finish and stays unchecked. A decision the user must make is a spike rule or a block, not a checkpoint.
- **Never put a human-only hardware, keystore, or credential step into a build task.** It leaves the phase permanently `approved, blocked`; place it in `Acceptance → Manual` or as a pre-approval prerequisite.
- **Never carry work across phases.** There is no T00, and pending manual checks keep a phase at `built`.
- **`Touches:`** is optional. Omit `Touches:` when building sequentially; set it only when parallel worktrees may build concurrently (a shared lockfile, schema, migrations, root config, or spec counts as overlap).

## Fix plans

- **A bug inside an active phase's scope** goes to that phase's review fix task.
- **Anything else** gets a `Kind: fix` plan: 3 tasks and 400 words or fewer, with Design only when a contract changes.
  - **Repro, Expected, Actual.** If you can't reproduce it, ask for the missing evidence. Never guess a fix.
  - **Cause:** give the path, symbol, and evidence. When unknown, write `unknown` and bound the diagnosis: the area to search and the evidence to collect.
  - **One task** usually adds the regression test and the fix, and its commit shows the test failing first.

## Research plans

Use `Kind: research` when an experiment's result decides what to build (strategy, model, or performance work).

- **`## Question`** states the decision it feeds, the decision rule with numbers, and the data split. The holdout is used once, after the design work.
- **Tasks are experiments,** and each `Done when:` names the measurement.
- **The builder records the numbers** in `result` Log entries. The plan never pre-writes them.
- **At Close,** the verdict becomes a DECISIONS entry. Behavior that ships becomes spec rules through a feature phase.
- *Seen:* results with no home leaked into `Check:` trailers and fake `cleared` entries.

## Acceptance

- **Auto:** commands and their expected results. Run each one that already works, and confirm that the rest name real tools.
- **Manual:** only steps the user must perform, as action → expected (aim for 0–3 concise checks as a target, keeping any needed device, hardware, or live integration verification without duplicating Auto tests). Say when a step needs credentials, devices, or a deploy.

## Definition of Ready

- [ ] Every requirement is testable, and the risk items that apply are stated.
- [ ] Every changed seam is exact, and nothing private is designed.
- [ ] Every owner and reused symbol was found with `grep`, or is marked `(new)`.
- [ ] The Docs check shows 0 errors, and the `P07 Plan` commit body answers each warning.
