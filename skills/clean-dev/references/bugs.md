# Bugs

A fix without a known cause is a guess. Find out why first.

1. **Reproduce it.** Get the smallest input or steps that show it, and note expected against actual. If you can't, ask for the missing evidence (logs, data, version) and stop.
2. **Trace back to the first wrong value.** An error shows up where bad data is used, not where it was made, so follow it upstream, printing real values at each step. `git log -S<symbol>` and `git bisect` show when it broke, and often why.
3. **State the cause as a claim you can test.** "The day comes from UTC, so check-ins after 7 pm in New York land on tomorrow." It predicts something you haven't looked at yet, so look. If the prediction fails, note what you ruled out and go back to step 2.
4. **Write the failing test where the cause is,** and see it fail for that reason.
5. **Fix the cause.** If the fix is a guard, a retry, a sleep, or a special case near the symptom, ask what still produces the bad value.
6. **Look for its siblings.** Grep for the same mistake elsewhere, and fix those in scope with a test each. The rest go in `Follow-up:`.
7. **Clean up.** Remove the prints, run the Fast check, and repeat step 1's steps.

```
fix: count late check-ins on their own local day

Cause: `today()` in src/routes.ts used UTC, so evening check-ins in New York landed on the next day
Check: pnpm vitest run tests/streaks.test.ts → red: expected 2026-11-02, got 2026-11-03; green: 9 passed
```

## When to stop

**After three failed theories or fixes, stop.** You're missing something about how the system works. Report the repro, what you ruled out and how, and what you'd need to know. In a plan, that's a `blocked` entry.

## Which lane

- **Direct,** when the cause is found and the fix is one commit that changes no contract, stored format, or dependency.
- **A fix plan,** when it does, or when the search itself is the work. Write `Cause: unknown`, and bound where to look and what to collect.
- **The review fix task,** when a phase under review caused it.
- **Data the bug already damaged:** say how much and how to repair it, and ask before touching it.
