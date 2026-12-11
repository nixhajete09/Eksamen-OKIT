from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from app import purchasing, storage, supplier
from app.stock import move


@pytest.fixture
def warehouse(db):
    storage.initialize(db)
    return db


def new_supplier_orders(engine):
    with engine.connect() as conn:
        return conn.scalar(select(func.count()).select_from(storage.supplier_orders).where(
            storage.supplier_orders.c.order_id.like("PO-G%"),
        ))


def test_order_covers_the_shortage_even_after_a_partial_receipt(warehouse):
    view = purchasing.preview(warehouse)
    assert (view["available"], view["incoming"], view["forecast"].boxes) == (0, 120, 140)
    assert (view["overdue"], view["needed"], view["mode"]) == (20, 20, "automatic")
    sent = purchasing.submit(warehouse, uuid4())
    assert sent["status"] == "sent"
    assert storage.get_order(warehouse, sent["order_id"])["remaining"] == 20
    covered = purchasing.submit(warehouse, uuid4())
    assert covered["status"] == "covered"
    assert covered["needs_follow_up"]
    assert "ny leveringsdato" in covered["reason"]
    storage.receive(warehouse, sent["order_id"], uuid4(), "FISK-A", 18)
    view = purchasing.preview(warehouse)
    assert (view["available"], view["incoming"], view["needed"]) == (18, 122, 0)
    assert purchasing.submit(warehouse, uuid4())["status"] == "covered"
    assert new_supplier_orders(warehouse) == 1
    with warehouse.connect() as conn:
        promised = conn.scalar(select(storage.supplier_orders.c.expected_at)
                               .where(storage.supplier_orders.c.order_id == sent["order_id"]))
    assert promised.astimezone(supplier.COPENHAGEN).date() == view["delivery_day"]


def test_lost_reply_keeps_one_durable_order_and_one_promised_delivery(warehouse):
    request_id = uuid4()
    waiting = purchasing.submit(warehouse, request_id, lose_reply=True)
    assert waiting["status"] == "awaiting_reply"
    with pytest.raises(purchasing.PurchaseConflict):
        purchasing.submit(warehouse, uuid4())
    with pytest.raises(storage.OrderNotFound):
        storage.get_order(warehouse, waiting["order_id"])
    agreement = select(storage.supplier_orders.c.expected_at).where(
        storage.supplier_orders.c.order_id == waiting["order_id"],
    )
    with warehouse.connect() as conn:
        promised = conn.scalar(agreement)
    ready = purchasing.submit(warehouse, request_id)
    assert ready["status"] == "sent"
    assert ready["order_id"] == waiting["order_id"]
    assert purchasing.submit(warehouse, request_id) == ready
    assert new_supplier_orders(warehouse) == 1
    with warehouse.connect() as conn:
        assert conn.scalar(agreement) == promised


@pytest.mark.parametrize("repeat_id", [False, True])
def test_concurrent_checks_send_one_purchase(warehouse, repeat_id):
    first = uuid4()
    start = Barrier(2, timeout=10)

    def send(request_id):
        start.wait()
        try:
            return purchasing.submit(warehouse, request_id)["status"]
        except purchasing.PurchaseConflict:
            return "busy"

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(send, [first, first if repeat_id else uuid4()]))
    assert "sent" in results
    assert set(results) <= ({"sent"} if repeat_id else {"sent", "covered", "busy"})
    assert new_supplier_orders(warehouse) == 1
    assert purchasing.preview(warehouse)["needed"] == 0


def test_boxes_reserved_and_orders_promised_after_the_deadline_cannot_cover_demand(warehouse):
    storage.receive(warehouse, "PO-1002", uuid4(), "FISK-B", 50)
    move(warehouse, uuid4(), "FISK-B", "reserve", 12)
    move(warehouse, uuid4(), "FISK-B", "hold", 8)
    with warehouse.begin() as conn:
        conn.execute(storage.supplier_orders.update().where(storage.supplier_orders.c.order_id == "PO-1002")
                     .values(expected_at=datetime.now(timezone.utc) + timedelta(days=6)))
    view = purchasing.preview(warehouse)
    assert (view["available"], view["incoming"], view["later"], view["needed"]) == (30, 20, 50, 90)
    request_id = uuid4()
    assert purchasing.submit(warehouse, request_id)["status"] == "review"
    assert new_supplier_orders(warehouse) == 0
    # 10 af de sene kasser er nu ankommet. Køberen skal se det nye behov før godkendelse.
    storage.receive(warehouse, "PO-1002", uuid4(), "FISK-C", 10)
    refreshed = purchasing.decide(warehouse, request_id, True)
    assert (refreshed["status"], refreshed["quantity"]) == ("review", 80)
    assert "ændret sig" in refreshed["reason"]
    assert new_supplier_orders(warehouse) == 0
    with pytest.raises(purchasing.PurchaseConflict, match="opdateret"):
        purchasing.decide(warehouse, request_id, True, revision=1)
    assert new_supplier_orders(warehouse) == 0
    assert purchasing.decide(warehouse, request_id, True, revision=refreshed["revision"])["status"] == "sent"
    assert storage.get_order(warehouse, refreshed["order_id"])["ordered"] == 80


def test_scarce_data_requires_an_explicit_human_quantity_or_rejection(warehouse):
    request_id = uuid4()
    case = purchasing.submit(warehouse, request_id, sparse=True)
    assert case["status"] == "review"
    assert case["manual_quantity"]
    with pytest.raises(purchasing.PurchaseConflict):
        purchasing.decide(warehouse, request_id, True)
    assert purchasing.decide(warehouse, request_id, False)["status"] == "rejected"
    assert new_supplier_orders(warehouse) == 0

    next_id = uuid4()
    purchasing.submit(warehouse, next_id, sparse=True)
    sent = purchasing.decide(warehouse, next_id, True, quantity=7)
    assert sent["status"] == "sent"
    assert storage.get_order(warehouse, sent["order_id"])["ordered"] == 7
    assert purchasing.decide(warehouse, next_id, True, quantity=7) == sent
    with pytest.raises(purchasing.PurchaseConflict):
        purchasing.decide(warehouse, next_id, True, quantity=8)
    assert new_supplier_orders(warehouse) == 1


@pytest.mark.parametrize("month, day, hours", [(3, 27, 71), (10, 23, 73)])
def test_promised_date_uses_three_calendar_days_across_clock_changes(warehouse, monkeypatch, month, day, hours):
    start = datetime(2026, month, day, 9, tzinfo=supplier.COPENHAGEN)

    class DemoClock(datetime):
        @classmethod
        def now(cls, tz):
            return start.astimezone(tz)

    monkeypatch.setattr(supplier, "datetime", DemoClock)
    supplier.confirm(warehouse, "PO-DATO", 20, 3)
    with warehouse.connect() as conn:
        due = conn.scalar(select(storage.supplier_orders.c.expected_at)
                          .where(storage.supplier_orders.c.order_id == "PO-DATO"))
    assert due.astimezone(supplier.COPENHAGEN) == start + timedelta(days=3)
    assert due.astimezone(timezone.utc) - start.astimezone(timezone.utc) == timedelta(hours=hours)
