# Building

The plan says what must hold: requirements, contracts at the seams, and when each task is done. How is yours: files, helpers, tests, and local reshaping. [code.md](code.md) says what good looks like.

## Before the first task

1. **Read** AGENTS.md, the plan with its Log, and what the phase has done so far: `git log --reverse --format='%s%n%b' --grep='^P07'`. Earlier `Choices:` and answers bind you.
2. **Stop and ask** if `git status` shows changes in this area that you didn't make.
3. **Run the Full check** if the phase has no commits yet. If something already fails, log it as `Baseline`.
4. **Record a new approval:** the `Approved:` line, and `approved` in the ROADMAP row. The first commit you make carries both.

## Each task

1. **Understand.** Read what the plan's `Read:` names: grep for the cited rules (`grep -E '^- R(3|17) ' docs/specs/checkout.md`), then read that spec's Contracts, and its Flow if you touch it. Then read:
   - the `AGENTS.md` in the folder you're changing, if it has one (your tool may not load it for you);
   - the code you'll change and its callers;
   - the nearest similar feature, whose shape you'll follow.
2. **Make room.** If the change won't fit cleanly (code.md, "Make the change easy"), reshape first with the tests green. A small reshape is part of the task; mention it in `Choices:`. Past ~100 lines, commit it on its own first, as `P07-T03 prep: <what moved>` with its `Check:`, so a move never hides a change in behavior.
3. **Red.** For a rule, calculation, state change, or API, write the test and see it fail for the reason you expect. Screens, config, and scaffolding get their tests alongside.
4. **Green.** Write the simplest code that passes. Repeat steps 3 and 4 for each behavior in `Done when:`, including the failures it names.
5. **Tidy.** Reread the diff. Move the old callers, and delete what this replaces.
6. **Commit.** Run the Fast check, tick the box, update the docs you made stale, stage the files by name, and commit with the task line as the subject. Continue with the next approved task.

- **After a `Checkpoint:` task,** commit it, push, report, and stop.
- **A spike or experiment** applies the plan's decision rule. Log a `result` with the numbers that decided it, and link the report in `docs/reports/`. Outside the rule, block.
- **A slow check** (past ~10 minutes): time it on a slice, tell the user the estimate, run it in the background, and work on something that doesn't depend on it.
- **What you notice outside the phase** goes in `Follow-up:`, not in the diff.

## Block when the plan would have to change

Log it, leave the box unticked, commit `P07 Blocked on T03`, push, and stop when:

- an approved requirement, contract, decision, or invariant would have to change, or two contradict each other;
- it needs a dependency or service the plan doesn't approve;
- three attempts at a fix have failed ([bugs.md](bugs.md));
- only the user can do the next step: credentials, a live account, payment, production data.

```markdown
### P07-T03 · blocked · 2026-11-13
Question: <what would have to change, and why>
Options: A) … B) …. Recommend A because ….
```

Working around it and calling that a choice isn't an option. Routine surprises are yours to solve: a renamed function, a missing helper, a fake to write.

## What you may edit

- **Yours, in the same commit as the code:** commands and owners in AGENTS.md, module rows in ARCHITECTURE, comments, READMEs, env templates, generated files.
- **In the plan:** your task's box, the approval you're recording, and Log entries `Baseline`, `result`, `blocked`, and `Ready for review`. The Log is append-only.
- **Not yours:** specs, DECISIONS, TARGET, and the rest of ROADMAP. They change at Close; if they need something, say so in `Follow-up:`.

## Finish the phase

Before you commit the last planned task:

1. Run the Full check and the Auto acceptance. Run any Manual step you can do yourself with a browser, emulator, or CLI.
2. Stage the task and run the Phase diff with `--staged`. Fix each flag, or answer it in one line that gives the reason ("one table of cases", not "looks fine").
3. Log the result, stage it, run the Docs check, commit all of it as that task, and push:

   ```markdown
   ### Ready for review · 2026-11-14
   Full check → pass. Auto acceptance → pass. Ran the refund flow in a browser → pass.
   Phase diff: `refunds.ts` is 410 lines: one responsibility, the refund rules.
   ```

4. **Hand it to a reviewer who didn't build it.** Start a fresh subagent with only `Use $clean-dev to review P07.`, so it judges the diff and not your reasoning. If you can't start one, give the user that line. Never review your own work.

If only part of the plan was approved, push, stop at the end of the range, and ask for the next one instead.
