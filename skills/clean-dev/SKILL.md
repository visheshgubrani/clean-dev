---
name: clean-dev
description: "Plan, build, and review applications in small approved steps, with lean records that scripts keep honest. A planner writes the foundations (constraints, stack decisions, architecture, living specs, a target design for rewrites) and plans as requirements and seams; a builder implements and commits each task with its choices; a reviewer who didn't build it reads the diff once and folds it into the specs. There are three lanes (direct change, fix plan, phase), research plans, and milestones for long agentic runs. Use to start, rewrite, continue, adopt, or upgrade an app; plan, build, review, or close a phase, fix, or experiment; or write specs, architecture, or decisions."
---

# Clean Dev

The planner decides what must hold. The builder decides how. A fresh reviewer reads the real diff once, fixes any findings in one consolidated fix task, and closes directly. Every fact has one home, git carries the history, and two scripts check what prose can't.

## Start every session

1. Run the Docs check: `python3 <this skill>/scripts/check_docs.py .`. If it reports no ROADMAP, or no Workflow block in AGENTS.md, offer adoption ([foundations.md](references/foundations.md) "Existing repos") before anything else.
2. Pick the lane, then the mode from the current state.

**Errors** are integrity problems: fix them first. **Warnings** are decisions: fix each **new or worsened** warning or give one line saying why not (don't repeat inherited baseline debt every phase). The planner writes that line in the `P07 Plan` commit body, and the builder in `Ready for review`. Compressing text or code to fit a budget is a review finding.

## Lanes

| Lane | When | What it takes |
| --- | --- | --- |
| Direct | The user asked for it; the cause is clear; it fits one commit; it changes no public contract, persisted format, dependency, or architecture | For a bug, reproduce it first. Then fix the docs it makes stale, run the Fast check, and commit `fix: …` or `chore: …` with `Check:` |
| Fix | A small change that needs more: a contract change, an unclear cause, or several commits | A `Kind: fix` plan of 3 tasks and ~400 words or fewer, an approval, and a light review |
| Phase | One user-visible outcome you could demo | A plan of ~500 words and 8 tasks or fewer |

An experiment whose result decides what to build is a `Kind: research` plan. Deploys, releases, and restores are direct changes that follow a runbook in `docs/ops/`.

| The user asks to… | Mode | Read |
| --- | --- | --- |
| start, rewrite, adopt, or upgrade; write ARCHITECTURE, a spec, TARGET, DECISIONS, or AGENTS.md | Foundations | [foundations.md](references/foundations.md), [templates.md](references/templates.md) |
| plan a phase, fix, or experiment | Plan | [planning.md](references/planning.md), [templates.md](references/templates.md), [plan-example.md](references/plan-example.md) |
| approve or build an approved plan | Build | [building.md](references/building.md) |
| review or close a phase; answer a block; clear a checkpoint | Review | [review.md](references/review.md), [lean-code.md](references/lean-code.md) |

## Resumable state

Interrupted sessions and context resets resume from the plan and ROADMAP:

| Current state | Next action |
| --- | --- |
| Written, awaiting approval | Wait for user approval |
| Approved, unfinished tasks inside `Approved:` | Build immediately |
| Approved range completed (unapproved tasks remain) | Stop at the range boundary and ask for the next range |
| All planned implementation tasks completed (`Approved:` covers all) | Run pre-flight, commit `P07 Ready for review`, and launch a fresh reviewer subagent (or hand off if no subagents) |
| `Review 1` completed, unresolved `→ user` finding | Wait for user decision |
| `Review 1` completed, open fix task `P07-T0N` (no unresolved `→ user`) | Execute `P07-T0N`, then close immediately |
| Fix task committed (or `Review 1` had no fix task) | Close immediately (`P07 Close`) |
| `built`, manual checks pending | Record results in `### Manual · <date>` and commit `P07 Done` when supplied or waived |

## One home per fact

| Record | Holds | Edited by |
| --- | --- | --- |
| `AGENTS.md` | Commands, owners per concern, Patterns, Gotchas, rules, the Workflow block; ≤ 700 words, no status | planner; builder (commands, owners) |
| `docs/ARCHITECTURE.md` | As built: diagram, modules, import direction, invariants `I01…`, boundaries, glossary | reviewer; builder (module rows) |
| `docs/specs/<area>.md` | An area's current rules `R1…`, flows, contract pointers | reviewer at close |
| `docs/TARGET.md` | Rewrites and large builds: intended design not yet built; shrinks each close | planner; reviewer |
| `docs/DECISIONS.md` | Lasting choices `D001…` with the rejected alternative | planner |
| `docs/ROADMAP.md` | Goal, constraints, milestones, phase table (**the only status**), Next, Backlog | planner, reviewer |
| `docs/plans/P07-slug.md` | Requirements, seams, tasks, append-only Log | planner; builder (ticks, own entries) |
| git | One commit per task with `Check:`, `Choices:`, `Follow-up:` | builder |

- **One home:** when two records would say the same thing, one cites the other. A reference that code can generate is generated.
- **Topic docs:** runbooks go in `docs/ops/`, and write-once reports (bug hunts, audits, incidents, studies) in `docs/reports/`.
- **Open work:** the Backlog is the only list. Gap lists and TODO files drift.

## Who writes what

- **Builder:** Log entries `Baseline`, `result`, `blocked`, and `Ready for review`.
- **Planner:** `Changed`, `Decision`, and `cleared` for an answered block.
- **Reviewer:** `cleared` for a checkpoint, `Review 1`, `Decision` (when recording a user's answer to a `→ user` finding), the single `P07-T0N Fix review findings` commit (after `Review 1`), `Outcome`, and `Manual`.

Commit names are in [templates.md](references/templates.md). The Phase diff flags any commit that crosses these lines or edits an earlier Log entry.

## IDs and status

- **Phases:** `P07` is one outcome, titled as a noun, and is numbered when its plan is written. Outlines under ROADMAP `## Next` have no number.
- **Tasks:** `P07-T03` is one commit, and its subject is the task line, a verb phrase of 10 words or fewer.
  - Tasks are numbered T01, T02…, never decimal, lettered, T00, or reused. A task added after approval takes the next number, with a `Changed` entry. The exception is the review fix task, which the reviewer adds in its Review commit.
  - A ticked task is never reopened.
- **Other IDs:** `C1…` are a plan's requirements, `R1…` a spec's rules (cite them as `checkout R6`), `D014` a decision, and `I05` an invariant. Never renumber them, and never put any ID in code, tests, or config.
- **Status** lives only in ROADMAP: `planned → approved → built → done`, plus `dropped`.
  - `built` means the review passed.
  - `done` means the manual checks passed, were waived, or there were none.
  - A closed phase is never reopened: later findings become a fix plan or Backlog lines.
- **Versions:** `Format: 5` plans follow this version. Existing `Format: 4` plans keep their document format and historical records intact, while active plans follow this workflow regardless of format (immediate build on approval, single independent Review 1 → Fix → Close). Older plans and `docs/logs/` are history.

## Approval

- **Explicit, naming a plan or a task range.** "Build P07" for a written plan approves it as written. A request to "build an app" approves nothing written later.
- **Recorded** on the plan's `Approved:` line and in ROADMAP as `approved`, in a standalone `P07 Approve` commit. Immediately switch to Build mode in the same turn (no stopping to print a build prompt), unless the user asked only to record approval or to build in another session.
- **Covers** the choices inside the plan, plus the one review fix task. Never new scope, or changes to approved requirements, contracts, decisions, or invariants.
- **Milestone approval** ("approve milestone 3"): the agent plans, builds, reviews (a fresh subagent counts) and closes each phase of that milestone in turn, stopping on: a block; a contract, format, dependency, or service that TARGET or DECISIONS doesn't settle; a `user` finding; manual checks; or the exit test.

## Risk checklist

The planner states each item that applies as a requirement, the builder tests it, and the reviewer checks it.

- **Input:** invalid, empty, oversized, or unknown fields.
- **External calls:** errors, timeouts, retries, and what the caller sees.
- **Repeats and races:** idempotency, double submit, lost responses, concurrent writers, and lock order.
- **Time:** zone, day boundaries, clock source, DST.
- **Existing data:** additive migrations, backfill, old rows and clients, rollback.
- **Untrusted content:** user input, email, web pages, model output; path traversal, injection.
- **Secrets and personal data:** never in logs, errors, or captured output.
- **Screens:** loading, empty, error, and partial-failure states.
- **Performance:** numbers from ROADMAP `Constraints:`, measured by Auto acceptance.
- **Models and research:** a fixed eval or holdout set with objective pass criteria. A holdout is used once.
- **Durable tests:** wait on a condition with a deadline, never a sleep. Assert the contract, not file layout, UI copy, or an order nothing guarantees. Name tests by behavior, never by phase.

## Lean code

[lean-code.md](references/lean-code.md) has the long form.

1. **One owner per concern.** Search "Where things live" and the code first, and extend the owner.
2. **Size is a prompt.** A file past ~400 lines or a function past ~80 is split before it gains a second responsibility. Never compress to fit.
3. **Extend the existing shape,** following the Patterns exemplar, and delete the old path in the same phase.
4. **No shims, aliases, or pass-through layers.**
5. **Validate at trust boundaries only,** with one schema library. Custom errors exist only where something catches them.
6. **No interface before two real implementations** (a test fake counts).
7. **Export only what is imported.** Delete dead code, and build nothing for later.
8. **Comments explain why.** No IDs or status in code.
9. **One data-access layer,** with thin edges.
10. **Pure core, I/O at the edges, imports flowing one way,** enforced by a check.

## Always

- Preserve unrelated work. Never revert changes you didn't make.
- Never claim a check passed unless you ran it.
- Stage by explicit path, never `git add -A` or `.`.
- Keep `Check:`, `Choices:`, `Follow-up:`, and any `Co-Authored-By:` together in the last paragraph of the commit.
- Never write secrets, tokens, personal data, infrastructure IDs, or pasted output into docs or commits.
