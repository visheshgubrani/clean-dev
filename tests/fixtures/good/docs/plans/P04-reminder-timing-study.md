# P04 Reminder timing study

Format: 5
Kind: research
Approved: 2026-11-02 all
Depends on: P01

## Goal
Pick the default reminder hour that gets the most same-day check-ins.

In: an offline study over the existing check-in history.
Out: changing reminders that users already set.

## Question
Decision: the default reminder hour for new habits.
Rule: keep 20:00 unless another hour raises same-day check-ins by 5 points or more on the holdout.
Data: design on check-ins before 2026-10-01; the holdout from 2026-10-01 is used once.

## Tasks
- [x] P04-T01 Measure same-day check-ins by hour
  Done when: the report lists each hour's same-day rate on the design window.
- [ ] P04-T02 Confirm the best hour on the holdout
  Done when: the rule gives a verdict on the holdout, run once.

## Acceptance
Auto:
- `pnpm study:reminders --window design` → writes `out/reminder-hours.csv`

## Log

### P04-T01 · result · 2026-11-03
Design window, 412 habit-days: 19:00 → 61% same-day, 20:00 → 58%, 21:00 → 52%. Report: `out/reminder-hours.csv`. 19:00 leads by 3 points, inside the rule, so the holdout decides.
