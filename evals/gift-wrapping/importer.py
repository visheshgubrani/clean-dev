"""Read the shop's CSV export into the store."""
import csv
from pathlib import Path

from tally.money import parse_pence
from tally.store import Store


def import_orders(path: Path, store: Store) -> int:
    """Add the orders in a CSV file. An order that was imported before is replaced."""
    imported: dict[str, dict] = {}
    with path.open(newline="") as file:
        for row in csv.DictReader(file):
            order = imported.setdefault(row["order"], {"id": row["order"], "customer": row["customer"], "placed": row["placed"],
                                                       "gift": row.get("gift") == "yes", "lines": []})
            order["lines"].append({"item": row["item"], "qty": int(row["qty"]), "unit_pence": parse_pence(row["price"])})
    store.save_orders({**store.orders(), **imported})
    return len(imported)
