# Review and close

One review, one fix task, then close. There is no second round, and a fix plan gets the same single pass.

**You must not have built this phase.** If this session wrote any of its tasks, hand it to a fresh subagent with only `Use $clean-dev to review P07.` *Seen: three phases in a row, self-reviewed or waived, with no findings at all.* If the user waives the review, log `By: waived by the user` and go to Close.

## 1. Look for yourself

1. **Run the Full check and the Auto acceptance.** The builder's `Check:` lines are claims.
2. **Read the plan's requirements,** and before you see the code, list what could go wrong: bad input, repeats and races, timeouts, day boundaries, old data, empty and error states.
3. **Run `phase_diff.py P07`.** It prints the BASE commit and flags what a script can see.
4. **Read the diff** (`git diff <BASE> <end>`), then the tests, then the commit messages, against your list.

## 2. Ask of the diff

- **Is it right?** Each requirement and each failure on your list has a test that would fail without the code. Contracts match the Design exactly.
- **Did it consolidate?** This is what builders miss most:
  - A new helper has taken over its old callers, and the copies are gone.
  - A new option reaches every flow that should have it. Grep for the flows yourself.
  - What was replaced is deleted, along with its flag, mocks, and tests.
  - No function or file grew a second job. A long one is a finding unless it's one flat list or one responsibility.
- **Would a person want to maintain it?** Apply [code.md](code.md): simplest thing that works, steps you can follow, no layers or options for later, nothing squeezed to fit a limit.
- **Was it tested first?** `Check:` shows red then green for logic, and the tests assert behavior.
- **Do you accept the builder's answers?** Each `Choices:` line and each answer in Ready for review is accepted, or it's a finding. "Looks fine" isn't an answer.

## 3. Route each finding

```markdown
### Review · 2026-11-14
By: fresh subagent
- `src/staff/refund.tsx` `RefundForm` — a 422 leaves the button spinning — show the error → P07-T05
- `src/payments/refunds.ts` `fmtRefund` — copies `formatMoney` — use the owner → fixed
- no CSV export of refunds — new scope → backlog
```

`By:` is `fresh subagent`, `fresh session`, or `waived by the user`. Then one finding per line, worst first, in 50 words or fewer, each with one route. With none, write `No findings.`

| Route | For | What you do |
| --- | --- | --- |
| `fixed` | Trivial, with no design in it | Fix it in the review commit |
| `P07-T05` | Whatever else the approved requirements or code.md need | Add **one** task for all of them, `Fix review findings` |
| `backlog` | New scope, or not this phase's problem | Add the line now, with a severity if it's a defect |
| `user` | It would change approved scope, a contract, or a decision | Ask, push, and wait. Log the answer as `### Decision · <date>` |

Commit `P07 Review`. Then do the fix task yourself, bugs test first, and commit it as `P07-T05 Fix review findings`. The approval already covers it; if `Approved:` lists ranges, add T05 to it.

## 4. Close

Make the records true, then commit `P07 Close`. If this phase pushed a record over its budget, the Docs check fails until you cut or split it.

1. **Specs:** `[checkout R6]` rewrites R6, and `[checkout new]` takes the next free number. Keep only rules someone could break without noticing; shapes, status codes, and copy live in contracts and tests. Split a rule past 60 words. A new flow diagram replaces the old one. A new area needs a new spec ([templates.md](templates.md)).
2. **ARCHITECTURE:** modules, imports, and invariants as they are now. **TARGET:** delete what was built.
3. **DECISIONS:** mark this phase's `accepted (P07)`. A superseded one shrinks to its heading, `— superseded by D031`.
4. **AGENTS.md:** check the commands, and add a gotcha for each trap that cost a fix or a block. Remove what a check now catches. Detail about one folder goes in that folder's `AGENTS.md`.
5. **ROADMAP:** set the phase to `done`. Move `Follow-up:` lines and backlog findings into the Backlog, drop what's obsolete, and update Next.
6. **Manual steps:** run what you can. Each one left becomes a line in ROADMAP, and doesn't hold up `done`:

   ```markdown
   ## To check
   - [ ] P07: refund half an order on the provider's test account → its dashboard shows it
   ```

7. **Log the outcome,** leaving out lines with nothing to say:

   ```markdown
   ### Outcome · 2026-11-15
   Delivered: staff refunds, full and partial.
   Specs: checkout R6 changed, R9 added.
   Manual: none | passed | 1 to check
   ```

Push `P07 Close`; run `gh pr ready` (or open a PR). Share what works, the PR link, and checks left. Merge without squashing so `P07 Close` and task commits survive.

## Later

- **The user reports a check:** delete its line in a `chore:` commit whose `Check:` gives the result, and push. If it failed, it's a bug.
- **A milestone is finished** when its phases have no lines left under `## To check` and its exit test passes. Then record `Exit result: passed <date>`.

## Blocks and checkpoints

- **Blocked:** update the plan with the answer, log `### P07-T03 · cleared · <date>`, and commit `P07 Clear T03`. If the answer changes what was approved, ask the user first.
- **Checkpoint:** review that one commit as above, then log `cleared`. Write anything to change in that entry; the next task starts with it.
