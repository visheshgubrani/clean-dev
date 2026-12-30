# Record templates

`check_docs.py` reads these formats, so keep headings, field names, and ID shapes as shown. Replace the placeholders and leave out what you don't use. The plan is in [planning.md](planning.md); Review, Outcome, and To check are in [review.md](review.md).

Records never hold status (except ROADMAP), dates of work, test counts, or line numbers: all of them go stale. Paths are relative to the repo.

## AGENTS.md

500 words. A folder's own `AGENTS.md` is 300, with only the sections it needs.

```markdown
# <App>

<What it does and for whom, in 1–2 lines.>
Stack: <language, framework, database>.

## Commands
- Setup: `<command>`
- Test one file: `<command <file>>`
- Fast check: `<lint + types + unit tests>`
- Full check: `<everything a release needs>`
- Docs check: `python3 ~/.agents/skills/clean-dev/scripts/check_docs.py .`
- Phase diff: `python3 ~/.agents/skills/clean-dev/scripts/phase_diff.py <phase>`

## Where things live
One owner per concern. Extend it; never add a second.
- Database access: `<path>`
- Dates and time zones: `<path>`

## Patterns
- <Kind of change>: copy `<path>`

## Gotchas
- <A trap that cost a fix, and how to avoid it>

## Rules
- <Hard rule of this project>
- Changing <X> also needs <Y>.

## Workflow
Every change follows the clean-dev skill (`~/.agents/skills/clean-dev`). Load it before you plan, build, fix, or review.
- Read the code and its callers first. Write the test first for logic and every bug.
- Find a bug's cause before you fix it, and give it as `Cause:` in the `fix:` commit.
- A small change with no contract, schema, dependency, or architecture change is one `fix: …` or `chore: …` commit. Anything else is a plan in `docs/plans/`, approved before it's built, and reviewed by a session that didn't build it.
- Every commit has a `Check:` line with the command you ran and its result.
- When you replace code, move its callers and delete it in the same commit.
- Status lives only in `docs/ROADMAP.md`, and open work only in its Backlog. No plan or decision IDs in code.
- A folder may have its own `AGENTS.md`; read it before changing files there.
- With a remote: sync first, draft PR per plan, push at handoffs.
- Run the Docs check before you finish.
```

Keep the Workflow block as written. It reaches sessions that never load this skill.

## docs/ROADMAP.md

```markdown
# Roadmap

Goal: <who uses it, and what it does for them>
Not doing: <what the product leaves out>
Constraints:
- Users: <how many, where>
- Data: <volume, growth, what must never be lost>
- Latency: <targets for the main flows>
- Runs on: <where>

## Phases

### Milestone 1: <outcome>
Exit: <the test that proves it>
Exit result: pending

| ID | Phase | Status | Plan |
| --- | --- | --- | --- |
| P01 | Walking skeleton | done | [plan](plans/P01-walking-skeleton.md) |

## To check
- [ ] P01: <what the user does> → <what they should see>

## Next
- **<Outline>:** <outcome in one line>. Risk: <the main unknown>.

## Backlog

### <Area>
- <S1–S3 for a defect> <idea, request, or bug> (<source>, <YYYY-MM-DD>)
```

- **Milestones** are optional. An exit result is `pending`, `passed <date>`, or `waived <date>`.
- **Severity:** S1 loses data, leaks, or breaks a main flow; S2 breaks a lesser one; S3 is cosmetic.
- **A dropped phase** keeps its row, with the reason.

## docs/ARCHITECTURE.md

````markdown
# Architecture

## Overview
<3–6 lines on the main parts and how they fit.>

```mermaid
flowchart LR
  browser[Browser] --> api[API] --> db[(Postgres)]
```

Imports flow: `src/routes/` → `src/services/` → `src/db/`. Enforced by `<test or lint rule>`.

## Modules
| Path | Owns |
| --- | --- |
| `src/db/` | All database reads and writes |

## Invariants
- I01 <What must always hold> — enforced by `<test or module>`

## Boundaries
- <External service>: <what crosses, who handles its errors, how far it's trusted>

## Glossary
- **<Term>**: <what it means here>
````

## docs/specs/<area>.md

````markdown
# Checkout

Covers: cart → order → capture → refund. Code: `src/checkout/`, `src/payments/`.

## Rules
- R1 A zero-total order is rejected.
- R2 An order is captured at most once; a repeated capture returns the first result.

## Flow
<One Mermaid diagram, when there are more than 3 steps or states.>

## Contracts
- HTTP: `openapi.yaml` (tag `checkout`)
````

## docs/DECISIONS.md

8 lines and 120 words at most.

```markdown
## D001 <The choice, as a short phrase> — proposed (P07)
Context: <the problem>
Decision: <the choice, and the main reason>
Rejected: <a real alternative> — <why not>
Consequence: <what later work must respect>
Revisit when: <a measured threshold>

## D002 <An older choice> — superseded by D001
```

A decision is `proposed` with its plan and `accepted` at Close. To change an accepted one, add a new decision and shrink the old one to its heading; git keeps the rest.

## docs/TARGET.md

For rewrites. 3,000 words at most, and it shrinks at every Close.

```markdown
# Target

## <Part of the system> (P07)
<The intended seams, flows, and constraints.>

## Port from legacy
| Legacy | What it knows | Lands in | Phase |
| --- | --- | --- | --- |
```

## Other docs

- **`docs/ops/<topic>.md`:** a runbook, with commands that were run, what success looks like, and how to undo it.
- **`docs/reports/<date>-<slug>.md`:** a study, audit, or incident. Written once. Open findings go in the Backlog.

## Log entries

`### <entry> · <date>`, 80 words at most, oldest first. The Log is append-only.

| Entry | Written by |
| --- | --- |
| `Baseline`, `P07-T02 · result`, `P07-T02 · blocked`, `Ready for review` | builder |
| `Changed`, `Decision`, `P07-T02 · cleared` | planner or reviewer |
| `Review`, `Outcome` | reviewer |

## Commit subjects

`P07 Plan`, `P07 Approve`, `P07-T02 <task title>`, `P07-T02 prep: <what moved>`, `P07 Blocked on T02`, `P07 Clear T02`, `P07 Changed`, `P07 Review`, `P07 Close`, `fix: …`, `chore: …`.
