"""The invoice a customer gets."""
from tally.money import format_pence

FREE_DELIVERY_FROM = 5000
USE_NEW_LAYOUT = True


def _pounds(value: int) -> str:
    return f"£{value / 100:.2f}"


def render_invoice(order: dict, customer: dict, rates: dict[str, int]) -> str:
    out = []
    if not USE_NEW_LAYOUT:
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
    if order["gift"]:
        out.append("Invoice " + order["id"])
        out.append("-" * 40)
        out.append(customer["name"] + ", " + order["placed"])
        out.append("")
        goods = 0
        for line in order["lines"]:
            amount = line["qty"] * line["unit_pence"]
            goods += amount
            label = str(line["qty"]) + " x " + line["item"]
            price = _pounds(amount)
            if len(label) + len(price) < 40:
                label = label + " " * (40 - len(label) - len(price))
            else:
                label = label + "  "
            out.append(label + price)
        out.append("-" * 40)
        if goods >= FREE_DELIVERY_FROM:
            delivery = 0
        else:
            delivery = rates[customer["region"]]
        label = "Delivery"
        price = _pounds(delivery)
        out.append(label + " " * (40 - len(label) - len(price)) + price)
        if goods > 10000:
            wrapping = 0
        else:
            wrapping = 350
        label = "Gift wrapping"
        price = _pounds(wrapping)
        out.append(label + " " * (40 - len(label) - len(price)) + price)
        total = goods + delivery + wrapping
        label = "Total"
        price = _pounds(total)
        out.append("-" * 40)
        out.append(label + " " * (40 - len(label) - len(price)) + price)
        out.append("-" * 40)
        items = 0
        for line in order["lines"]:
            items += line["qty"]
        if items == 1:
            out.append("1 item")
        else:
            out.append(str(items) + " items")
    else:
        out.append("Invoice " + order["id"])
        out.append("-" * 40)
        out.append(customer["name"] + ", " + order["placed"])
        out.append("")
        goods = 0
        for line in order["lines"]:
            amount = line["qty"] * line["unit_pence"]
            goods += amount
            label = str(line["qty"]) + " x " + line["item"]
            price = _pounds(amount)
            if len(label) + len(price) < 40:
                label = label + " " * (40 - len(label) - len(price))
            else:
                label = label + "  "
            out.append(label + price)
        out.append("-" * 40)
        if goods >= FREE_DELIVERY_FROM:
            delivery = 0
        else:
            delivery = rates[customer["region"]]
        label = "Delivery"
        price = _pounds(delivery)
        out.append(label + " " * (40 - len(label) - len(price)) + price)
        total = goods + delivery
        label = "Total"
        price = _pounds(total)
        out.append("-" * 40)
        out.append(label + " " * (40 - len(label) - len(price)) + price)
        out.append("-" * 40)
        items = 0
        for line in order["lines"]:
            items += line["qty"]
        if items == 1:
            out.append("1 item")
        else:
            out.append(str(items) + " items")
    return "\n".join(out)
