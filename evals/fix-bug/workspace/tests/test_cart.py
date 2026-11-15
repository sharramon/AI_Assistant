from shop.cart import total


def test_an_empty_cart_costs_nothing():
    assert total([]) == 0


def test_one_of_each():
    assert total([("tea", 2.5, 1), ("cup", 4.0, 1)]) == 6.5


def test_quantities_count():
    assert total([("tea", 2.5, 3), ("cup", 4.0, 1)]) == 11.5
