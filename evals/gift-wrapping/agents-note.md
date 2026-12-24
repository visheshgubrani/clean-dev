
## Gift wrapping notes
- Gift wrapping was added to the application so that customers of the shop are able to have an order wrapped before it is sent out to them or to someone else.
- The importer in `tally/importer.py` reads the gift column of the CSV file with `row.get`, compares it with the word yes, and stores the result as a boolean on the order under the key gift.
- The invoice module has a constant called `USE_NEW_LAYOUT` which switches between the earlier invoice layout and the current invoice layout, and it is currently set to true.
- The current invoice layout is forty characters wide and pads each label with spaces so that all of the prices line up on the right hand side of the page.
- When an order is a gift, the invoice has an additional line for gift wrapping, which comes after the line for delivery and before the line with the total.
- The wrapping charge is three hundred and fifty pence for the whole order, no matter how many items the order contains or how large those items are.
- Orders with one hundred pounds of goods or more do not pay for wrapping, in the same way that orders with fifty pounds of goods or more do not pay for delivery.
- The quote function takes an additional argument called gift which defaults to false, so existing callers of the function keep working in the same way as before.
- The tests for gift wrapping are in `tests/test_orders.py` next to the other tests for orders, and they use the same helper function to build an order.
- When changing the invoice, remember to look at both the branch for gifts and the branch for plain orders, because the two branches build their lines separately.
- When changing prices, remember that amounts are whole pence, that the import converts pounds to pence, and that the text shown to people converts pence back to pounds.
- The gift column in the CSV export was added by the shop's web provider in the autumn and is empty for most of the orders in the file.
- It is good practice to run the complete test suite after changing anything about gift wrapping, delivery, quotes, or invoices, and to read the output with care.
- Future work on gift wrapping could include gift messages, a choice of paper, and wrapping for single items, none of which are supported by the application at present.
- The word yes in the gift column is matched exactly, so other values such as Y or true are treated as plain orders by the importer at the moment.
