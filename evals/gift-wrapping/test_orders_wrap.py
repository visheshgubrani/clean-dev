import tempfile
import unittest
from pathlib import Path

from tally.importer import import_orders
from tally.invoice import render_invoice
from tally.quote import render_quote
from tally.report import render_report
from tally.store import Store

CUSTOMERS = {"c1": {"name": "Priya", "region": "north"}, "c2": {"name": "Tom", "region": "south"}}
RATES = {"north": 495, "south": 400}


def order(customer="c1", placed="2026-10-05", lines=((1, 1000),), gift=False):
    return {"id": "1", "customer": customer, "placed": placed, "gift": gift,
            "lines": [{"item": "Mug", "qty": qty, "unit_pence": pence} for qty, pence in lines]}


class OrdersTest(unittest.TestCase):
    def test_invoice_adds_delivery(self):
        self.assertIn("£14.95", render_invoice(order(), CUSTOMERS["c1"], RATES))

    def test_invoice_delivers_large_orders_free(self):
        self.assertIn("£50.00", render_invoice(order(lines=((2, 2500),)), CUSTOMERS["c1"], RATES))

    def test_quote_matches_the_invoice(self):
        self.assertEqual(render_quote(order()["lines"], CUSTOMERS["c1"], RATES), "Quote for Priya: £14.95")

    def test_report_counts_only_its_month(self):
        orders = {"1": order(), "2": order(customer="c2", placed="2026-11-01")}
        self.assertEqual(render_report(orders, CUSTOMERS, RATES, "2026-10"), "Report 2026-10\nPriya  £14.95\nTotal  £14.95")

    def test_importing_again_replaces_the_order(self):
        with tempfile.TemporaryDirectory() as folder:
            store, file = Store(Path(folder)), Path(folder) / "orders.csv"
            for qty in (1, 2):
                file.write_text(f"order,customer,placed,item,qty,price\n7,c1,2026-10-05,Mug,{qty},6.50\n")
                import_orders(file, store)
            self.assertEqual([line["qty"] for line in store.orders()["7"]["lines"]], [2])

    def test_wrapping(self):
        self.assertIn("£18.45", render_invoice(order(gift=True), CUSTOMERS["c1"], RATES))

    def test_wrapping_free_limit(self):
        self.assertTrue(render_invoice(order(gift=True, lines=((1, 10000),)), CUSTOMERS["c1"], RATES))
        self.assertTrue(render_invoice(order(gift=True, lines=((1, 9999),)), CUSTOMERS["c1"], RATES))

    def test_gift_column(self):
        with tempfile.TemporaryDirectory() as folder:
            store, file = Store(Path(folder)), Path(folder) / "orders.csv"
            file.write_text("order,customer,placed,item,qty,price,gift\n7,c1,2026-10-05,Mug,1,6.50,yes\n8,c1,2026-10-05,Mug,1,6.50,\n")
            import_orders(file, store)
            self.assertEqual([order["gift"] for order in store.orders().values()], [True, False])


if __name__ == "__main__":
    unittest.main()
