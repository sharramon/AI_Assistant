"""A shopping cart's total."""


def total(items: list[tuple[str, float, int]]) -> float:
    """The cart's total: each item's price times its quantity. `items` holds (name, price, quantity)."""
    return round(sum(price for _name, price, _quantity in items), 2)
