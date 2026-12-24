# Architecture

## Overview
`tally/cli.py` parses a command and calls one module. Modules read saved data through the store and hold amounts in pence.

Imports flow: `tally/cli.py` → the command modules → `tally/store.py` and `tally/money.py`. Enforced by `tests/test_architecture.py`.

## Modules
| Path | Owns |
| --- | --- |
| `tally/importer.py` | Reading the shop's CSV export |
| `tally/invoice.py` | Invoices |
| `tally/quote.py` | Quotes |
| `tally/report.py` | The monthly report |
| `tally/delivery.py` | Delivery prices by region |
| `tally/store.py` | Saved orders and customers |
| `tally/money.py` | Parsing and printing amounts |

## Invariants
- I01 Saved amounts are whole pence — enforced by `tests/test_money.py`
