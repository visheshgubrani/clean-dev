# Planning

A plan settles what must hold: behavior, seams, and the choices that matter. The builder decides the rest while reading the real code, so everything you guess about the inside is either wasted or wrong.

Until the plan is approved you may read, reproduce, measure, and write records. Don't scaffold, install, or change code.

## Steps

1. **Read** the spec rules this touches, the decisions around it (search headings in DECISIONS), its TARGET section, and the code at the seams. Stop once you can state the seams and the failure cases.
2. **Look at where it will land.** Run `phase_diff.py` on the area's last phase, or check sizes yourself. If the work lands in a file past ~400 lines or a function past ~80, or would be the third copy of something, make T01 the reshape: no behavior change, same tests. Skip it when the code is fine.
3. **Write missing rules first.** If the area's behavior lives only in code or old plans, write its spec from the code. Never cite another plan's C-items.
4. **Write the plan** with `Approved: pending`. Give it the next P-number and a `planned` row in ROADMAP, and remove its outline from Next.
5. **Walk the risk list** below, and state each item that applies as a requirement.
6. **Check it:** the Docs check shows no errors, and every owner and symbol you name was found with `grep` or is marked `(new)`.
7. **Commit `P07 Plan`, open a draft PR.** With a remote, branch `p07-<slug>` off the default branch (or stay on a feature branch), commit with one body line per warning, push `-u`, and run `gh pr create --draft` if no PR exists. Present the plan, PR link, and choices; ask for approval.

On a yes, start building in the same turn ([building.md](building.md)), unless the user wants to build later: then commit `P07 Approve` and push.

## Size

- **One phase is one outcome you could demo:** about 500 words and 8 tasks. Past 12 requirements, or if the user would approve part of it alone, it's two phases.
- **Big work doesn't need big plans.** Design that spans phases goes in TARGET, a spec, or a decision, and each phase cites it. A large outcome is a milestone with an exit test.
- **Plan only the next phase in detail.** Later ones stay as one-line outlines in Next, riskiest first. Never plan against code that doesn't exist yet.

## The plan

````markdown
# P07 <Outcome, as a noun phrase>

Format: 6
Kind: feature | fix | research
Approved: pending
Depends on: <P05, or none>
Read: <the 6 or fewer things it can't be built without: checkout R3 R17, D012, I02, `path`>

## Goal
<What the user can do after this, in 1–3 sentences.>

In: <included>
Out: <what someone might expect, but isn't here>

## Requirements
C1. [checkout R6] <Behavior that changes rule R6.>
C2. [checkout new] <Behavior that becomes a new rule.>
C3. <A failure case, and the state it leaves behind.>
checkout R1–R2 keep holding.

## Design
<Only the seams that change, one line each, against the file that owns the shape.>

| Question | Decision | Rejected | Why |
| --- | --- | --- | --- |

## Tasks
- [ ] P07-T01 <Verb phrase, 10 words or fewer>
  Done when: <the C-items that hold, and the failure cases tested>.

## Acceptance
Auto:
- `<command>` → <expected result>
Manual:
- <what the user does> → <what they should see>

## Log
````

Optional: `Touches:` when two phases build in parallel; `Check:`, `Avoid:`, or `Checkpoint:` under a task; a Mermaid diagram for a new flow of more than 3 steps. Leave out what you don't use.

### Read

Cite rules, not whole specs: `checkout R3 R17`. The builder greps for exactly those.

### Requirements

- **Each is observable behavior** a test can check, in 60 words or fewer. Never describe code structure.
- **Tag what should last:** `[checkout R6]` changes a rule and `[checkout new]` adds one. The review folds them into the spec. Untagged items stay local to the phase.
- **When an option or rule applies to several flows,** name every flow (live, backtest, report). That's where agents miss one.
- **Performance is a number** from ROADMAP `Constraints:`, with how to measure it.

### Design

Needed only when a public contract, stored format, or the architecture changes. **The seam test:** name something only if another module, a stored row, an outside caller, or a second task depends on it.

- **State** the API, route, or CLI change; the migration, and what happens to old rows and clients; env names; and what a caller sees on failure (retries, timeouts, the state left).
- **Name the owner** of each new concern.
- **Add a choice row** only when a viable alternative was rejected. A new dependency needs one, weighed against writing about 30 lines yourselves. If a later planner might undo the choice, add a `proposed (P07)` decision.
- **Leave out** helpers, classes, signatures, log text, test setup, line numbers, and pasted rules. If two good engineers would do it differently and both would pass review, it isn't yours to decide.

### Tasks

- **One commit each,** about 400 changed lines without tests. A title that needs "and" twice is two tasks.
- **In order:** reshape if needed, data and contracts, logic, adapters, screens. Each task leaves the app working, and deletes what it replaces.
- **Unknowns first,** as a `Spike:` whose `Done when:` holds the decision rule: "p95 under 200 ms → keep SQLite; otherwise block".
- **`Checkpoint:`** pauses for the user. Use it rarely: a mock of a new screen, or a seam later tasks copy.
- **Record edits aren't tasks.** Specs, decisions, and TARGET change at Close.
- **Steps only a person can do** (hardware, credentials) go under Manual, never in a task, where they'd block the phase.

### Acceptance

Run each Auto command that already works. Manual is for what an agent can't check with a browser, emulator, or CLI: usually 0–3 lines. They don't hold up the phase; what is left at Close goes on ROADMAP's `## To check` list.

## Risk list

- **Input:** invalid, empty, oversized, unknown fields.
- **Outside calls:** errors, timeouts, retries, and what the caller sees.
- **Repeats and races:** double submit, lost response, concurrent writers, lock order.
- **Time:** zones, day boundaries, DST, whose clock.
- **Existing data:** old rows and clients, backfill, rollback.
- **Untrusted content:** user text, files, web pages, model output; injection and path traversal.
- **Secrets and personal data:** not in logs, errors, or fixtures.
- **Screens:** loading, empty, error, partial failure.
- **Models and experiments:** a fixed test set and a pass mark set before the run.

## Fix plans

3 tasks and 400 words at most. Add this section before Requirements, and Design only if a contract changes. [bugs.md](bugs.md) says how to find the cause.

```markdown
## Bug
Repro:
1. <smallest step>
Expected: <behavior>
Actual: <behavior>
Cause: `<path>` `<symbol>` — <what goes wrong, and the evidence>
```

If you haven't found it, write `Cause: unknown — search <area>; collect <evidence>`, and T01 is finding it.

## Research plans

Replace Requirements with this. Each task is an experiment, and its `Done when:` names the measurement.

```markdown
## Question
Decision: <what the answer decides>
Rule: <the numbers that decide it, set before the run>
Data: <what you design on, and the holdout, which you look at once>
```

The full write-up goes in `docs/reports/`, with the verdict and a link in the Log. A holdout you've looked at twice is design data: say so, and find a new one. At Close the verdict becomes a decision. Shipping it is a feature phase.

## After approval

New scope, or a change to an approved requirement, contract, or decision, needs a new yes. Edit the plan, log `### Changed · <date>` with what changed and who approved it, commit `P07 Changed`, and push. To answer a blocked task, see [review.md](review.md).
