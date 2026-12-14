# Record templates

`scripts/check_docs.py` parses these formats. Keep the headings, field names, and ID shapes exactly as shown.

Replace placeholders with facts, and leave out optional parts you don't use; never write "none". Paths are repo-relative, with no line numbers. Budgets are in words (lines stretch), and Mermaid blocks don't count.

## AGENTS.md

700 words or fewer, with stable facts only: no status, dates, test counts, or generic advice.

```markdown
# <App name>

<What it does and for whom, in 1–3 lines.>
Stack: <language, framework, database, key services>.

## Commands
- Setup: `<verified command>`
- Test one file: `<command with <file>>`
- Fast check: `<lint + typecheck + unit tests; under ~1 minute>`
- Full check: `<everything CI or release needs>`
- Docs check: `python3 ~/.agents/skills/clean-dev/scripts/check_docs.py .`
- Phase diff: `python3 ~/.agents/skills/clean-dev/scripts/phase_diff.py <phase>`

## Where things live
One owner per concern. Search here before adding shared code; never create a second.
- Config/env: `<path>`
- Errors and user-facing messages: `<path>`
- Database access: `<path>`
- <concern>: `<path>`

## Patterns
- <Kind of change>: `<path>` (<what to copy>)

## When you change
- <X> → <also do Y> (<the check that catches a miss>)

## Gotchas
- <A trap in this repo that cost a fix or a block, and how to avoid it>

## Rules
- <Project hard rule, one line>
- Invariants: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#invariants).

## Workflow
Every change follows the clean-dev skill (`~/.agents/skills/clean-dev`); load it before you plan, build, or review.
- Direct change (asked for, clear cause, no contract, schema, dependency, or architecture change): one `fix: …` or `chore: …` commit with a `Check:` trailer.
- Anything else is a plan in `docs/plans/`, approved before it is built and reviewed by a session that didn't build it.
- Commit each task as `P07-T03 <task title>`, with `Check:`, `Choices:`, and `Follow-up:` together in the last paragraph.
- Status lives only in [docs/ROADMAP.md](docs/ROADMAP.md), and deferred work only in its Backlog.
- Never put plan, task, decision, or finding IDs in code, tests, or config.
- Run the Docs check before you finish.
```

- **Where things live:** 15 concerns or fewer, one owner path each, ≤ 35 words per bullet. Typical concerns are config, logging, errors and messages, database access, the HTTP client, validation, dates, money and numbers, pagination, hashing and IDs, serialization (canonical JSON, CSV), retries, and shared types.
- **Workflow:** keep the block as written, pointing at `~/.agents/skills/clean-dev` (never a hardcoded `/home/<user>/` or `/Users/<user>/` path, and never one agent's copy). Patterns (~6 max), "When you change", and Gotchas (~8 max) stay concise.

## docs/ROADMAP.md

This is the only place status lives.

```markdown
# Roadmap

Goal: <who uses the app and what it does for them>
Not doing: <product-level exclusions>
Constraints:
- Users: <how many, where, how they reach it>
- Data: <volume now, growth per year, what must never be lost>
- Latency: <targets for the main flows>
- Budget: <hosting and per-request cost limits>
- Runs on: <deploy target>

## Phases

### Milestone 1: <outcome>
Exit: <the test that proves the milestone, run by the user or a command>
Exit result: pending

| ID | Phase | Status | Plan |
| --- | --- | --- | --- |
| P01 | Walking skeleton | done | [plan](plans/P01-walking-skeleton.md) |
| P02 | Email alerts | approved | [plan](plans/P02-email-alerts.md) |

## Next
- **<Outline name>:** <outcome in one line>. Depends on: <phase or outline>. Risk: <the main unknown>.

## Backlog

### <Area>
- <S1–S3 when it is a defect> <idea, request, or bug> (<source>, <YYYY-MM-DD>)
```

- **Rows and Next:** a phase gets a row and its ID when its plan is written. A dropped phase gives its reason in the Phase cell. Next lists the remaining outlines in order.
- **Milestones** are optional. `Exit result:` is `pending`, `passed <date>`, or `waived <date>`, and a later milestone's phases wait for it.
- **Backlog severities:** S1 for data loss, security, or a broken main flow; S2 for a broken secondary flow; S3 for cosmetic.

## docs/ARCHITECTURE.md

The code as built, in about 1,500 words or fewer. Planned structure lives in a plan's Design or in TARGET.

````markdown
# Architecture

## Overview
<3–6 lines: the main parts and how they fit.>

```mermaid
flowchart LR
  browser[Browser] --> api[API] --> db[(Postgres)]
```

Imports flow: `src/routes/` → `src/services/` → `src/db/`. Enforced by `<lint rule or test>`.

## Modules
| Path | Owns |
| --- | --- |
| `src/db/` | All database reads and writes |

## Invariants
- I01 <statement that must always hold> — enforced by `<test or module path>`

## Boundaries
- <external service or store>: <what crosses it, who handles its errors, trust level>

## Glossary
- **<Term>**: <what it means here>

## Specs and topic docs
- [checkout](specs/checkout.md) — cart to refund
- [ops/deploy.md](ops/deploy.md) — release and rollback
````

## docs/specs/<area>.md

The current behavior of one area, named by domain. Keep it to 1,200 words, each rule to 60 words, and one diagram per flow.

````markdown
# Checkout

Covers: cart → order → capture → refund. Code: `src/checkout/`, `src/payments/`.

## Rules
- R1 A zero-total order is rejected → 422 `empty_order`.
- R2 An order is captured at most once; a repeated capture returns the first result.

## Flow
```mermaid
stateDiagram-v2
  [*] --> placed
  placed --> captured: payment ok
```

## Contracts
- HTTP: `openapi.yaml` (tag `checkout`)
````

## docs/TARGET.md (optional)

Use it for rewrites and builds whose destination is known early. It holds what is intended but not built, and it shrinks at every close.

```markdown
# Target

What is planned but not built. A section names its phase once that phase is planned; the phase's Close deletes what it built. Reasons live in DECISIONS.

## <Part of the system> (P07)
<The intended shape: seams, flows, and constraints, without private design.>

## Port from legacy
| Legacy | What it knows | Lands in | Phase |
| --- | --- | --- | --- |
| `server/fills.py` | partial-fill rules | `src/broker/` | P07 |
```

3,000 words or fewer. A section whose phases are all built is an error.

## docs/DECISIONS.md

Record only choices a future planner might undo without knowing why: 8 lines and about 120 words each.

```markdown
## D001 <Choice as a short phrase> — proposed (P07)
Context: <the problem or constraint>
Decision: <the choice and its main reason>
Rejected: <viable alternative> — <why not, with numbers where scale decided it>
Consequence: <tradeoff or limit future work must respect>
Revisit when: <a measured threshold, never a phase>
```

Statuses go `proposed (P07)` → `accepted (P07)` at close → `superseded by D0NN`, with the original text kept. A decision is written only for a planned phase, and an accepted entry is never rewritten.

## docs/plans/PNN-slug.md

````markdown
# P07 <Outcome noun phrase>

Format: 5
Kind: feature | fix | research
Approved: pending
Depends on: <P05, or none>
Touches: `<area>`, `<shared file>`   (optional: when phases may build in parallel)
Read: <6 or fewer: spec slugs, D and I IDs, paths beyond AGENTS.md>

## Goal
<User-visible outcome in 1–3 sentences.>

In: <included work>
Out: <excluded work someone might expect>

## Requirements
C1. [<spec> R6] <Observable behavior that changes rule R6.>
C2. [<spec> new] <Observable behavior that becomes a new rule.>
C3. <A failure case local to this phase, and the state it leaves.>
<spec> R1–R2 keep holding.

## Design
<Only the seams this phase changes, as one-line deltas against their source-of-truth files.>
<A Mermaid diagram when a new flow has more than 3 steps or crosses a process boundary.>
Owners: <new or reused owner per concern>

| Question | Decision | Rejected | Why |
| --- | --- | --- | --- |

## Tasks
- [ ] P07-T01 <Verb phrase, 10 words or fewer>
  Done when: <C-IDs that hold, and the failure cases tested>.
  Checkpoint: <why to pause; rare>

## Acceptance
Auto:
- `<command>` → <expected result>
Manual:
- <action the user can perform> → <expected result>

## Log
````

- **Required:**
  - the headers `Format`, `Kind`, `Approved`, and `Depends on`;
  - the sections Goal, Tasks, Acceptance, and Log;
  - Requirements, for feature and fix plans;
  - Design, when a public contract, persisted format, or the architecture changes.
- **Task fields:** `Done when:` is required. An unknown is titled `Spike: …`.
- **`Approved:`** is `pending`, `2026-11-12 all`, `2026-11-12 T01–T04; 2026-11-13 T05`, or `2026-11-12 milestone 3`.
- **A fix plan** adds this section before Requirements:

  ```markdown
  ## Bug
  Repro:
  1. <minimal step>
  Expected: <behavior>
  Actual: <behavior and error text, without secrets>
  Cause: `<path>` `<symbol>` — <what goes wrong, and the evidence>
  <or> Cause: unknown — diagnose within `<area>`; collect <evidence>.
  ```

- **A research plan** replaces Requirements with:

  ```markdown
  ## Question
  Decision: <what the answer decides>
  Rule: <the decision rule, with numbers>
  Data: <the design window and the holdout, which is used once>
  ```

## The Log

`## Log` is the plan's last section and is append-only. Each entry is `### <name> · <date>`, 80 words or fewer, except Review entries, whose budget is per line. [SKILL.md](../SKILL.md) "Who writes what" says which role writes each one.

```markdown
### Baseline · 2026-11-12
Full check: `pnpm test` → 2 failing in `tests/legacy.test.ts`, before this phase.

### P07-T02 · result · 2026-11-13
<Numbers that decided something, the report path, and the verdict against the rule.>

### P07-T02 · blocked · 2026-11-13
Question: <what would have to change in the approved design, and why>
Options: A) … B) …. Recommend A because ….

### P07-T02 · cleared · 2026-11-13
<The answer and where the plan changed, or "Checkpoint: …">

### Changed · 2026-11-13
<The scope change, and who approved it>

### Decision · 2026-11-13
<The user's answer to a `→ user` review finding when scope/plan text stayed unchanged>

### Ready for review · 2026-11-14
Full check → pass. Auto acceptance → pass. Docs check → 0 errors.
Phase diff: <each flag, fixed or with a one-line reason>.

### Review 1 · 2026-11-14
- `<path>` `<symbol>` — <what is wrong> — <the fix> → fixed | P07-T04 | backlog | user

### Outcome · 2026-11-15
Delivered: <40 words or fewer>.
Specs: <spec> R6 changed, R9 added.
Fix: P07-T04
Manual: none | passed | pending: <which> | waived by the user: <which>
Backlog: +N

### Manual · 2026-11-20
<Which check, run by whom> → passed | waived by the user
```

Review entries have one finding per line, 50 words or fewer, each with exactly one route (one `Review 1` per phase—no `Review 2` or second `Ready for review`). An entry with no findings says `No findings.` or `Waived by the user.`

## Commits

- **Task commits:** the task line as the subject, an optional why-paragraph, then the trailers together in the last paragraph:

  ```
  P07-T02 Add the refund endpoint

  The amount check runs inside the order lock, so two refunds can't both pass C1.

  Check: pnpm vitest run tests/refunds.test.ts → 14 passed
  Choices: amount parsed in the route schema; reused `withTx` from src/db
  Follow-up: `src/admin/format.ts` has a second cents formatter (outside Touches)
  Co-Authored-By: <agent, when the harness adds one>
  ```

  `Check:` is required, as the command and its result in counts. Leave out keys with nothing to say.
- **Phase commits:** `P07 Plan`, `P07 Approve`, `P07 Changed`, `P07 Blocked on T02`, `P07 Clear T02`, `P07 Ready for review`, `P07 Review 1`, `P07 Close`, and `P07 Done`.
- **Direct changes:** `fix: …` or `chore: …`, with `Check:`.

## Topic docs

- **`docs/ops/<topic>.md`**: a runbook (deploy, release, backup, restore) with commands that were run, what success looks like, and how to roll back.
- **`docs/reports/YYYY-MM-DD-slug.md`**: a bug hunt, security review, incident, or study. It is written once and never updated. Each open finding becomes a Backlog line with a severity, and finding numbers never go in code.
- **CHANGELOG:** written at release, in users' words, with no IDs.
