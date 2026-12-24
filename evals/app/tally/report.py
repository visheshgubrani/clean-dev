"""What each customer spent in a month."""
from tally.money import format_pence


def render_report(orders: dict[str, dict], customers: dict[str, dict], rates: dict[str, int], month: str) -> str:
    spent: dict[str, int] = {}
    for order in orders.values():
        if not order["placed"].startswith(month):
            continue
        goods = 0
        for line in order["lines"]:
            goods += line["qty"] * line["unit_pence"]
        if goods < 5000:
            goods += rates[customers[order["customer"]]["region"]]
        spent[order["customer"]] = spent.get(order["customer"], 0) + goods
    out = [f"Report {month}"]
    for customer_id, amount in sorted(spent.items(), key=lambda pair: -pair[1]):
        out.append(f"{customers[customer_id]['name']}  {format_pence(amount)}")
    out.append(f"Total  {format_pence(sum(spent.values()))}")
    return "\n".join(out)
