"""Commands. Each one reads its input, calls one function, and prints the result."""
import argparse
from pathlib import Path

from tally.delivery import load_rates
from tally.importer import import_orders
from tally.invoice import render_invoice
from tally.money import parse_pence
from tally.quote import render_quote
from tally.report import render_report
from tally.store import Store


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="tally")
    parser.add_argument("--data", type=Path, default=Path("data"))
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("import").add_argument("file", type=Path)
    commands.add_parser("invoice").add_argument("order")
    commands.add_parser("report").add_argument("month", help="YYYY-MM")
    quote = commands.add_parser("quote")
    quote.add_argument("customer")
    quote.add_argument("lines", nargs="+", metavar="QTYxPRICE")
    args = parser.parse_args(argv)

    store = Store(args.data)
    rates = load_rates(args.data / "rates.csv")
    if args.command == "import":
        print(f"Imported {import_orders(args.file, store)} orders")
    elif args.command == "invoice":
        order = store.orders()[args.order]
        print(render_invoice(order, store.customers()[order["customer"]], rates))
    elif args.command == "report":
        print(render_report(store.orders(), store.customers(), rates, args.month))
    elif args.command == "quote":
        lines = [{"qty": int(qty), "unit_pence": parse_pence(price)} for qty, price in (line.split("x") for line in args.lines)]
        print(render_quote(lines, store.customers()[args.customer], rates))
    return 0
