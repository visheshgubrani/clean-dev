# Tally

A command-line tool for a small shop: imports orders and prints quotes, invoices, and a monthly report.
Stack: Python 3 standard library, JSON files.

## Commands
- Test one file: `python3 -m unittest tests.test_orders`
- Fast check: `python3 -m unittest`
- Full check: `python3 -m unittest && python3 -m tally report 2026-10`
- Docs check: `python3 SKILL/scripts/check_docs.py .`
- Phase diff: `python3 SKILL/scripts/phase_diff.py <phase>`

## Where things live
One owner per concern. Extend it; never add a second.
- Money: `tally/money.py`
- Saved data: `tally/store.py`

## Patterns
- Command: `tally/cli.py` `report` (read input, call one function, print)

## Rules
- Amounts are whole pence everywhere except in text shown to people.

WORKFLOW
