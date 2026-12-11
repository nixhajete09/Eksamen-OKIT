from uuid import UUID

import pytest

from app.domain import InvalidReceipt, PurchaseOrder, Receipt, ReceiptConflict


FIRST = UUID(int=1)
SECOND = UUID(int=2)


def test_partial_delivery_leaves_open_balance():
    receipt = Receipt(FIRST, " DEMO-A ", 18)
    order = PurchaseOrder("PO-1001", "Fiskefilet", 20, (receipt,))

    assert receipt.lot == "DEMO-A"
    assert (order.received, order.remaining) == (18, 2)
    assert order.should_record(Receipt(SECOND, "DEMO-B", 2))
    with pytest.raises(ReceiptConflict):
        order.should_record(Receipt(SECOND, "DEMO-B", 3))


def test_retry_of_full_delivery_is_recognized_even_when_order_is_full():
    receipt = Receipt(FIRST, "DEMO-A", 20)
    order = PurchaseOrder("PO-1001", "Fiskefilet", 20, (receipt,))

    assert order.remaining == 0
    assert not order.should_record(Receipt(FIRST, "DEMO-A", 20))
    with pytest.raises(ReceiptConflict):
        order.should_record(Receipt(FIRST, "DEMO-B", 20))
    with pytest.raises(ReceiptConflict):
        order.should_record(Receipt(FIRST, "DEMO-A", 19))


@pytest.mark.parametrize("quantity", [0, -1, 1.5, True])
def test_quantity_must_be_a_positive_whole_number(quantity):
    with pytest.raises(InvalidReceipt):
        Receipt(FIRST, "DEMO-A", quantity)


@pytest.mark.parametrize("lot", ["   ", "DEMO\x00A"])
def test_lot_must_be_a_storable_reference(lot):
    with pytest.raises(InvalidReceipt):
        Receipt(FIRST, lot, 1)
