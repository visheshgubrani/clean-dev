"""JSON files in a data folder. Every read and write of saved data goes through here."""
import json
from pathlib import Path


class Store:
    def __init__(self, folder: Path):
        self.folder = folder

    def customers(self) -> dict[str, dict]:
        return json.loads((self.folder / "customers.json").read_text())

    def orders(self) -> dict[str, dict]:
        path = self.folder / "orders.json"
        return json.loads(path.read_text()) if path.exists() else {}

    def save_orders(self, orders: dict[str, dict]) -> None:
        (self.folder / "orders.json").write_text(json.dumps(orders, indent=2) + "\n")
