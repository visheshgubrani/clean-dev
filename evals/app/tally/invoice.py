"""The invoice a customer gets."""
from tally.money import format_pence

FREE_DELIVERY_FROM = 5000


def render_invoice(order: dict, customer: dict, rates: dict[str, int]) -> str:
    out = [f"Invoice {order['id']}", f"{customer['name']}, {order['placed']}", ""]
    goods = 0
    for line in order["lines"]:
        amount = line["qty"] * line["unit_pence"]
        goods += amount
        out.append(f"{line['qty']} x {line['item']}  {format_pence(amount)}")
    delivery = 0 if goods >= FREE_DELIVERY_FROM else rates[customer["region"]]
    out.append(f"Delivery  {format_pence(delivery)}")
    out.append(f"Total  {format_pence(goods + delivery)}")
    return "\n".join(out)
