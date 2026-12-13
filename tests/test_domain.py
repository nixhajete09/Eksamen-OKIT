"""Prøv forretningsreglerne uden at oprette en database."""
import pytest

from app.domain import PaymentRegistered, SalesOrder, StorageLocation


def test_storage_location_is_identified_by_zone_and_shelf():
    place = StorageLocation.parse("Køl A3", "Køl")
    assert StorageLocation.parse("  køl a3  ", "Køl") == place
    assert str(place) == "Køl A3"
    assert place.matches("køl a3")
    assert not place.matches("Køl A4")
    assert place != StorageLocation.parse("Køl A4", "Køl")
    assert place != StorageLocation.parse("Frost A3", "Frost")


@pytest.mark.parametrize("value", ["Frost A1", "Køl", "Køl 3", "Køl A1234"])
def test_fish_needs_a_valid_refrigerated_location(value):
    with pytest.raises(ValueError, match="plads til køl"):
        StorageLocation.parse(value, "Køl")


def test_partial_delivery_leaves_the_full_price_and_blocks_payment():
    order = SalesOrder("O58330", ordered=8, price_ore=25000, shipped=3)
    assert order.remaining == 5
    assert order.total_ore == 200000
    with pytest.raises(ValueError, match="hele ordren"):
        order.register_payment("B60002", already_paid=False)


def test_only_a_new_payment_for_a_delivered_order_produces_an_event():
    order = SalesOrder("O58330", ordered=8, price_ore=25000, shipped=8)
    assert order.register_payment("B60002", already_paid=False) == PaymentRegistered("O58330", "B60002")
    assert order.register_payment("B60002", already_paid=True) is None
