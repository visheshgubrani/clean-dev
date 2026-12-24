# P05 Late check-in calendar fix

Format: 6
Kind: fix
Approved: pending
Depends on: P02

## Goal
A check-in made late in the evening shows on that day in the calendar.

## Bug
Repro:
1. Check in at 23:30 local time, then open the habit page.
Expected: today's cell is checked.
Actual: tomorrow's cell is checked until midnight UTC passes.
Cause: unknown — diagnose within `src/streaks.ts`; collect the day string each step produces.

## Requirements
C1. [streaks R2] The calendar marks the check-in's own local day, at any hour.
streaks R1 keeps holding.

## Tasks
- [ ] P05-T01 Mark late check-ins on their own day
  Done when: C1 holds in a test at 23:30 local that fails before the fix.

## Acceptance
Auto:
- `pnpm vitest run tests/streaks.test.ts` → pass

## Log
