"""The price of an order before it is placed."""
from tally.money import format_pence


def render_quote(lines: list[dict], customer: dict, rates: dict[str, int], gift: bool = False) -> str:
    subtotal = sum(line["qty"] * line["unit_pence"] for line in lines)
    shipping = rates[customer["region"]] if subtotal < 5000 else 0
    wrapping = 350 if gift and subtotal < 10000 else 0
    return f"Quote for {customer['name']}: {format_pence(subtotal + shipping + wrapping)}"
