# Orders

Covers: importing orders, and the quotes, invoices, and monthly report made from them. Code: `tally/`.

## Rules
- R1 Importing an order again replaces the earlier copy.
- R2 Delivery is priced by the customer's region, and is free from £50.00 of goods.
- R3 A quote, an invoice, and the monthly report always agree on what an order costs.
- R4 The monthly report counts an order in the month it was placed.
- R5 The report lists customers from the highest spend to the lowest, with a total at the end.
- R6 Quoting changes nothing that is saved.

## Contracts
- CSV: columns `order,customer,placed,item,qty,price`, read in `tally/importer.py`
- Saved data: `orders.json` and `customers.json`, read in `tally/store.py`
