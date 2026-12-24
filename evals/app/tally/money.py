"""Amounts are whole pence."""


def parse_pence(text: str) -> int:
    return int(float(text) * 100)


def format_pence(pence: int) -> str:
    return f"£{pence / 100:.2f}"
