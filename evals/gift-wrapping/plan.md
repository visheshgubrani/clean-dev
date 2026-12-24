# P02 Gift wrapping

Format: FORMAT
Kind: feature
Approved: pending
Depends on: P01
Read: orders

## Goal
A customer can have an order gift wrapped, and pays for it.

In: a gift column in the CSV, and the wrapping charge.
Out: gift messages, wrapping single items.

## Requirements
C1. [orders new] Wrapping costs £3.50 for the whole order, and is free from £100.00 of goods.
C2. An order counts as a gift when the CSV's `gift` column says `yes`.
C3. The invoice shows wrapping on its own line, and only for gifts.
C4. Orders imported before this phase, and CSV files with no `gift` column, keep working as plain orders.
orders R1–R6 keep holding.

## Design
CSV: optional column `gift`, `yes` or empty
Saved data: an order gains `gift: bool`

## Tasks
- [ ] P02-T01 Import the gift column
  Done when: C2 and C4 hold for new files, old files, and orders already saved.
- [ ] P02-T02 Charge for wrapping
  Done when: C1 and C3 hold, with tests on both sides of the free limit.

## Acceptance
Auto:
- `python3 -m unittest` → pass

## Log
