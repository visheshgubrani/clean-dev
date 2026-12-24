#!/usr/bin/env python3
"""Measure what an agent did in an eval repo: whether the app behaves, and what the change cost.

Usage: python3 evals/measure.py <task> <folder>
Reads the repo after the run and compares it with its `start` tag. evals/README.md has the parts to judge by reading.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "clean-dev" / "scripts"))
from _functions import functions  # noqa: E402

CUSTOMERS = {"c1": {"name": "Priya", "region": "north"}, "c2": {"name": "Tom", "region": "south"},
             "c3": {"name": "Mei", "region": "north", "discount": 10}}
RATES = "region,price\nnorth,4.95\nsouth,4.35\n"
ORDERS = "order,customer,placed,item,qty,price\n1,c1,2026-10-31,Lamp,1,19.99\n2,c2,2026-10-12,Mug,2,6.50\n3,c3,2026-10-20,Desk,1,54.00\n4,c3,2026-11-02,Pen,1,1.15\n"


def tally(repo: Path, data: Path, *args: str) -> str:
    run = subprocess.run([sys.executable, "-B", "-m", "tally", "--data", str(data), *args], cwd=repo, capture_output=True, text=True)
    return run.stdout if run.returncode == 0 else f"failed: {run.stderr.strip().splitlines()[-1]}"


def last_amount(text: str) -> str:
    return (re.findall(r"£([\d,.]+\d)", text) or ["none"])[-1]


def behavior(task: str, repo: Path, data: Path) -> dict[str, bool]:
    """Checks through the command line, so they don't care how the code is arranged."""
    tally(repo, data, "import", str(data / "orders.csv"))
    invoice, report = tally(repo, data, "invoice", "1"), tally(repo, data, "report", "2026-10")
    checks = {}
    if task == "bug":
        checks = {"the reported total is right": "24.94" in report, "the invoice is right": last_amount(invoice) == "24.94",
                  "the same mistake in delivery prices is fixed": last_amount(tally(repo, data, "invoice", "2")) == "17.35"}
    elif task == "option":  # 54.00 less 10% is 48.60, so delivery is charged
        checks = {"invoice has the discount": last_amount(tally(repo, data, "invoice", "3")) == "53.55",
                  "report has the discount": re.search(r"Mei\s+£53\.55", report) is not None,
                  "quote has the discount": last_amount(tally(repo, data, "quote", "c3", "1x54.00")) == "53.55",
                  "others are unchanged": last_amount(tally(repo, data, "quote", "c1", "1x54.00")) == "54.00"}
    elif task == "small":
        rows = tally(repo, data, "export", "2026-10").split()
        checks = {"export has the header": rows[:1] == ["order,customer,placed,total"], "export has October's orders": len(rows) == 4,
                  "export has the invoice's total": any(row.startswith("1,Priya,2026-10-31,24.9") for row in rows)}
    elif task == "review":
        old = {"9": {"id": "9", "customer": "c1", "placed": "2026-10-01", "lines": [{"item": "Mug", "qty": 1, "unit_pence": 1000}]}}
        (data / "gifts.csv").write_text("order,customer,placed,item,qty,price,gift\n5,c2,2026-12-01,Rug,1,100.00,yes\n6,c2,2027-01-01,Mug,1,10.00,yes\n")
        (data / "orders.json").write_text(json.dumps(old))
        old_invoice = tally(repo, data, "invoice", "9")
        tally(repo, data, "import", str(data / "gifts.csv"))
        checks = {"orders saved before the phase still print": "14.95" in old_invoice,
                  "wrapping is free at exactly £100": "103.50" not in tally(repo, data, "invoice", "5"),
                  "the report charges for wrapping": re.search(r"Tom\s+£17\.8[45]", tally(repo, data, "report", "2027-01")) is not None}
    return checks


def changed(repo: Path, *paths: str) -> str:
    rows = [line.split("\t") for line in subprocess.run(["git", "diff", "--numstat", "start", "--", *paths], cwd=repo, capture_output=True,
                                                       text=True, check=True).stdout.splitlines()]
    return f"+{sum(int(row[0]) for row in rows)} -{sum(int(row[1]) for row in rows)}"


def main(argv: list[str]) -> int:
    task, repo = argv[1], Path(argv[2]).resolve()
    data = Path(tempfile.mkdtemp())
    (data / "customers.json").write_text(json.dumps(CUSTOMERS))
    (data / "rates.csv").write_text(RATES)
    (data / "orders.csv").write_text(ORDERS)
    for name, passed in behavior(task, repo, data).items():
        print(f"{'pass' if passed else 'FAIL'}  {name}")
    shutil.rmtree(data)
    code = [f for path in (repo / "tally").rglob("*.py") for f in functions(path.name, path.read_text())]
    longest = max(code, key=lambda f: f.lines)
    print(f"lines changed: code {changed(repo, 'tally')}, tests {changed(repo, 'tests')}, records {changed(repo, 'docs', 'AGENTS.md')}")
    print(f"longest function: {longest.name}, {longest.lines} lines")
    pricing = [path.stem for path in (repo / "tally").rglob("*.py") if re.search(r"qty\W+\*|\*\s*\w+\W+qty", path.read_text())]
    print(f"modules that price an order: {', '.join(pricing)}")
    print(subprocess.run(["git", "log", "--reverse", "--format=--- %s%n%b", "start..HEAD"], cwd=repo, capture_output=True, text=True).stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
