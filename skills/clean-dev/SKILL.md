---
name: clean-dev
description: "Plan, build, fix, and review software in small approved steps: test first, simplest code that works, bugs fixed at their root cause, and lean records that scripts keep honest. A planner writes requirements and seams; a builder commits one task at a time with its check and choices; a reviewer who didn't build it reads the diff once and closes it into living specs. Use to start, rewrite, adopt, continue, or upgrade an app; plan, approve, build, review, or close a phase, fix, or experiment; fix a bug or make a small change in a repo whose AGENTS.md names clean-dev; or write its specs, architecture, roadmap, or decisions."
license: MIT
compatibility: "Requires git and Python 3.9+; GitHub CLI (gh) optional for pull requests."
---

# Clean Dev

Agents write the code now, and people still have to live in it. So work in small steps, write code a person would have written, and leave a trail in git that says why.

1. **Understand first.** Read the code you'll change, its callers, and the nearest similar feature.
2. **Test first** for rules, calculations, state changes, APIs, and every bug.
3. **Write the simplest code that passes.** Add structure when something needs it today, never for later.
4. **Leave one version.** When code repeats or is replaced, move the callers and delete the old one in the same task.
5. **Fix causes, not symptoms.** Reproduce the bug and prove its cause before changing anything.
6. **Someone else reviews.** Whoever built it can't see what they missed.

## Start every session

1. With a remote and clean tree, `git fetch` (`git pull --ff-only` if behind; stop if diverged), then switch to the phase branch if resuming.
2. Run the Docs check: `python3 <this skill>/scripts/check_docs.py .`. If there is no ROADMAP, or AGENTS.md has no Workflow block, offer adoption ([foundations.md](references/foundations.md)) first.
3. Fix errors. For each warning, fix it or say in one line why not. Never squeeze text or code to fit a limit: cut it or split it.
4. Pick the lane, then read only that row's files.

| Lane | When | What it takes |
| --- | --- | --- |
| Direct | Asked for, one commit, cause known or quickly found; no public contract, stored format, dependency, or architecture change | Test first, update the docs it makes stale, run the Fast check, commit `fix: …` or `chore: …`, and push |
| Fix | Small, but it changes a contract, needs several commits, or its cause needs a real search | A `Kind: fix` plan: 3 tasks and 400 words at most |
| Phase | One outcome you could demo | A plan of about 500 words and 8 tasks at most |

An experiment that decides what to build is a `Kind: research` plan.

| Doing | Read |
| --- | --- |
| A direct change | [code.md](references/code.md) |
| Any bug, direct or planned | [bugs.md](references/bugs.md), [code.md](references/code.md) |
| Building an approved plan | [building.md](references/building.md), [code.md](references/code.md) |
| Planning a phase, fix, or experiment | [planning.md](references/planning.md); your first time, [plan-example.md](references/plan-example.md) |
| Reviewing, closing, or answering a block or checkpoint | [review.md](references/review.md), [code.md](references/code.md) |
| Starting, rewriting, adopting, upgrading, or writing a record | [foundations.md](references/foundations.md), [templates.md](references/templates.md) |

## Pick up where it stopped

| The plan says | Do |
| --- | --- |
| `Approved: pending` | Present it and ask |
| Unticked tasks inside `Approved:` | Build |
| Approved range done, tasks left outside it | Ask for the next range |
| Last entry is `blocked`, or a finished `Checkpoint:` isn't `cleared` | Answer it as the planner or reviewer, or stop |
| Last entry is `Ready for review` | Start a fresh subagent with only `Use $clean-dev to review P07.` |
| A review finding is `→ user` with no answer | Ask |
| A review left a fix task | The reviewer fixes it, then closes |

## One home per fact

| Record | Holds |
| --- | --- |
| `AGENTS.md` | Commands, rules, owners you couldn't guess. Every session loads it, so 500 words; a folder with its own rules gets its own, 300 words |
| `docs/ARCHITECTURE.md` | The code as built: modules, import direction, invariants `I01` |
| `docs/specs/<area>.md` | An area's current rules, `R1`… |
| `docs/DECISIONS.md` | Lasting choices, `D001`…, and what was rejected. Search its headings; don't read it whole |
| `docs/TARGET.md` | For rewrites: the design not built yet |
| `docs/ROADMAP.md` | Goal, constraints, phases with **the only status**, checks left for the user, and the Backlog, **the only list of open work** |
| `docs/plans/P07-slug.md` | Requirements `C1`…, tasks, and an append-only Log |
| git | One commit per task, with why |

- **Status:** `planned → approved → done`, or `dropped`. A closed phase never reopens; what comes later is a fix or a Backlog line.
- **IDs** are never renumbered or reused, and never appear in code, tests, or config.

## Approval

- **Explicit:** "build P07" approves that plan as written; "build me an app" approves nothing yet.
- **Recorded** on the plan's `Approved:` line and as `approved` in ROADMAP. The first build commit carries both. If you were asked only to approve, commit `P07 Approve`, push, and stop.
- **Covers** what the plan says and the one review fix task. A new task, or a change to an approved requirement, contract, decision, or invariant, needs a new yes.
- **A milestone** ("approve milestone 3"): plan, build, review, and close its phases in turn. Stop for a block, a `→ user` finding, a contract or dependency no record settles, or the exit test.

## Commits

```
P07-T02 Add the refund endpoint

The amount check runs inside the order lock, so two refunds can't both pass.

Check: pnpm vitest run tests/refunds.test.ts → red: 201 != 422; green: 14 passed
Choices: amount parsed in the route schema; reused `withTx`
Follow-up: `src/admin/format.ts` has a second cents formatter
```

Every commit needs `Check:`, the command and its result (or `not run — <reason>`), and every `fix:` needs `Cause:`. Leave out keys with nothing to say. Trailers, with any `Co-Authored-By:`, stay together in the last paragraph.

## Sync and PRs

With a remote (unless told not to push), push at every handoff: Plan, Approve, Direct, Checkpoint, Blocked, range end, Ready, Review, Close. On protected branches, use a PR. Never force-push or auto-merge; skip PR commands without `gh`.

## Always

- Never claim a check passed unless you ran it, or weaken a test to get to green.
- Keep work you didn't make, and stage files by name, never with `git add -A`.
- Keep secrets, personal data, and pasted output out of records and commits.
