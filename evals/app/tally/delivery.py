"""Delivery prices by region."""
import csv
from pathlib import Path


def load_rates(path: Path) -> dict[str, int]:
    with path.open(newline="") as file:
        return {row["region"]: int(float(row["price"]) * 100) for row in csv.DictReader(file)}
