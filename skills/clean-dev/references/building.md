# Building

You build an approved plan. The plan says what must hold: requirements, contracts at the seams, and when each task is done. You decide how. Read the code, choose the implementation, write the tests, commit each task, and keep the factual docs current. Stop only when the plan's decisions would have to change.

## Start of every session

1. **Read** AGENTS.md and the plan, including its Log, then the phase's trail so far:

   ```bash
   git log --reverse --format='%s%n%b' --grep='^P07'
   ```

   Earlier `Choices:`, Log blocks and their answers, and review findings all bind you.
2. **Gates.** Stop and report if:
   - a task's latest Log entry is `blocked`, with no later `cleared`;
   - the last finished task has a `Checkpoint:`, and no later `cleared` names it;
   - `git status` shows changes you didn't make in the phase's area (ask before touching them).
3. **Pick** the next action from the resumable state:
   - First unchecked task inside `Approved:` → implement it.
   - Approved range completed while later tasks remain unapproved → stop at the range boundary and ask for approval of the next range.
   - All planned implementation tasks checked and `Ready for review` not yet logged → go straight to "After the last approved task".
   - `Review 1` already ran with an open fix task (and no unresolved `→ user` finding) → execute the fix task and close directly (or if already checked, run Close in [review.md](review.md)).
4. **Baseline:** if the phase has no task commits yet, run the Full check. Append a `Baseline` entry only if something fails.
5. **Read** what the task needs: the cited spec rules and D/I entries, the Patterns exemplar, and the code you will change and its callers.

## Implement

- **What the plan fixes:** meet `Done when:` and the requirements it cites. Contracts in the Design are exact.
- **Everything else is yours:** files, helpers, private signatures, callers, local refactors, test design, and deleting the code your change replaces. Record the choices a reviewer should know in `Choices:`.
- **Search before you write.** Grep the owners in AGENTS.md and the concept itself (`grep -rn "slug\|slugify"`). Extend what exists; never add a parallel version.
- **Rules to follow:** the Patterns exemplar, the lean-code rules, and "When you change".
- **Split before you grow.** When your change would push a file past ~400 lines, or add a responsibility to one already past it, split along that responsibility first. Do it as a no-behavior-change step inside the same task.
- **Test each risk item the task touches.** For a bug or a race, show that the test fails without the fix.
- **Stay inside the phase.**
  - Going outside `Touches:` is fine when the work needs it, unless another builder is active there; then say so in `Follow-up:`.
  - Routine discoveries are yours to resolve: a library rejects a name, a helper already exists, a test needs a fake.
- **Spikes:** run the experiment and apply the decision rule. Inside the rule, append a `result` entry and continue; outside it, block.
- **Never** add a dependency or service the plan doesn't approve, or delete, skip, or weaken a test or check to get green.

## Long checks

When a check or experiment takes more than ~10 minutes:
1. Time it on a slice first.
2. Tell the user the estimate.
3. Run it in the background, with progress written to a file.
4. Keep working on what doesn't depend on it.

Use the full run for acceptance, not for every iteration.

## Escalate

Append a `blocked` entry, leave the box unchecked, commit `P07 Blocked on T03`, report, and stop when:
- the task needs a change to an approved requirement, contract, decision, or invariant. A choice that would bend one is a block, never a `Choices:` line;
- it needs a dependency or service the plan doesn't approve;
- the requirements contradict each other;
- its tests or `Check:` still fail after 3 fix attempts;
- the next step needs the user: a manual check, credentials, a live account, payment, or production data.

Changing behavior the way the plan specifies is the task, not a reason to stop.

## Records you keep current

In the same commit as the code:
- **AGENTS.md:** the commands you change, and owners for concerns you create, move, or delete.
- **ARCHITECTURE.md:** rows for modules you create, move, or delete.
- **Everything else your change makes stale:** comments, READMEs, env templates, and generated references.

What you never do:
- Never edit the plan beyond its checkboxes and your own Log entries (`Baseline`, `result`, `blocked`, `Ready for review`).
- Never write `cleared`, `Changed`, `Review`, `Outcome`, or `Manual`.
- Never edit specs, DECISIONS, ROADMAP, TARGET, Patterns, or Gotchas, even when a task says to. They change at Close; put anything they need in `Follow-up:`.

The Phase diff flags each of these.

## Finish a task

1. Run its `Check:` (or the tests you wrote), then the Fast check.
2. Tick its box.
3. Stage the task's files and the plan by explicit path, and commit with the task line as the subject:

   ```
   P07-T02 Add the refund endpoint

   The amount check runs inside the order lock, so two refunds can't both pass C1.

   Check: pnpm vitest run tests/refunds.test.ts → 14 passed
   Choices: amount parsed in the route schema; reused `withTx` from src/db
   Follow-up: `src/admin/format.ts` has a second cents formatter (outside Touches)
   ```

   - `Check:` is required: the command and its result as counts, never pasted output. When a check can't run, write `Check: not run — <reason>` and say what you verified instead.
   - Keep every trailer, including any `Co-Authored-By:`, together in the last paragraph.
   - Never list files, and never amend a reviewed commit.
   - A run-only task (a migration, a deploy) still commits its ticked box and its `Check:`.
4. After ticking and committing a `Checkpoint:` task, stop and report (do not write a `blocked` entry). Otherwise continue through the approved tasks (or range).

## After the last approved task

1. Run the Full check, the Auto acceptance, the Docs check, and `phase_diff.py P07`.
2. Answer every **new or worsened** Docs check warning and every Phase diff flag. Fix it, or give one line saying why it stays. For a file that grew past 400 lines, either split the second responsibility now or name the single cohesive responsibility that keeps it whole (never write vague answers like `"worth a look"`). Typical flags:
   - a duplicate of an owner's helper (by name or by body);
   - a file that grew past 400 lines;
   - a large task;
   - IDs in code, or debug statements;
   - a task commit without `Check:`.

   Then walk the risk checklist against the diff.
3. Append `Ready for review` with the results and those answers, and commit `P07 Ready for review`.
4. List the Manual acceptance steps for the user, without marking them passed.
5. Hand the review to a fresh session that didn't build the phase. When the harness supports subagents, **immediately launch a fresh reviewer subagent** with only `Use $clean-dev to review P07.` (so it sees only the plan and diff, not builder reasoning). Only stop and print `Use $clean-dev to review P07.` when the harness has no subagents or the user asked to run review themselves. Never review your own build.

## Fix tasks

- **Review fix tasks** are normally executed and closed directly by the reviewer session ([review.md](review.md)). If a builder session is explicitly asked to run `P07-T0N` (e.g., after a `user` decision), fix every routed finding with regression tests, run the Full check, Auto acceptance, and Docs check, commit `P07-T0N Fix review findings` with `Check:`, and **immediately run Close ([review.md](review.md) § 5)**—never append a second `Ready for review` and never trigger `Review 2`.
- **A fix plan with `Cause: unknown`:**
  - Diagnose within the area it names, and put the evidence in the commit body.
  - If the cause lies outside the approved scope, block.
  - Write the regression test first and see it fail, then fix. Record both in `Check:` ("fails before the fix; 1 passed after").
