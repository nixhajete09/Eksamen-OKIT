from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.main import create_app
from app.storage import receipts


ORDER = "/api/orders/PO-1001"
SUBMIT = f"{ORDER}/receipts"


def receipt(quantity=18, lot="PARTI-A"):
    return {"receipt_id": str(uuid4()), "lot": lot, "quantity": quantity}


def stored_receipts(db):
    with db.connect() as conn:
        return conn.execute(
            select(receipts.c.receipt_id, receipts.c.lot, receipts.c.quantity)
            .where(receipts.c.order_id == "PO-1001")
        ).all()


def test_partial_delivery_survives_retry_and_new_app_instance(client, db):
    initial = client.get(ORDER)
    assert initial.status_code == 200
    assert initial.json() == {
        "order_id": "PO-1001", "product": "Fiskefilet", "ordered": 20,
        "received": 0, "remaining": 20, "receipts": [],
    }

    first = receipt()
    saved = client.post(SUBMIT, json=first)
    assert saved.status_code == 201
    balance = saved.json()
    assert balance["received"] == 18
    assert balance["remaining"] == 2
    assert balance["receipts"] == [first]

    replay = client.post(SUBMIT, json=first)
    assert replay.status_code == 200
    assert replay.json() == balance
    assert stored_receipts(db) == [(UUID(first["receipt_id"]), "PARTI-A", 18)]

    with TestClient(create_app(db)) as restarted:
        assert restarted.get(ORDER).json() == balance


def test_conflicting_receipts_leave_open_quantity_available(client, db):
    first = receipt()
    assert client.post(SUBMIT, json=first).status_code == 201

    for changed in ({**first, "lot": "ANDRE"}, {**first, "quantity": 17}, receipt(3)):
        assert client.post(SUBMIT, json=changed).status_code == 409
    assert stored_receipts(db) == [(UUID(first["receipt_id"]), "PARTI-A", 18)]

    final = client.post(SUBMIT, json=receipt(2, "PARTI-B"))
    assert final.status_code == 201
    assert final.json()["remaining"] == 0
    assert final.json()["received"] == 20
    assert len(stored_receipts(db)) == 2


def test_unknown_order_and_invalid_input_leave_no_stock(client, db):
    unknown = "/api/orders/UKENDT"
    assert client.get(unknown).status_code == 404
    assert client.post(f"{unknown}/receipts", json=receipt()).status_code == 404

    for invalid in (receipt(0), receipt(lot=" "), {**receipt(), "receipt_id": "ugyldig"}):
        assert client.post(SUBMIT, json=invalid).status_code == 422
    assert stored_receipts(db) == []


@pytest.mark.parametrize(
    ("same_receipt", "expected_statuses"),
    [(True, [200, 201]), (False, [201, 409])],
    ids=["samme-kvittering", "to-kvitteringer-over-rest"],
)
def test_parallel_receipts_create_only_one_stock_movement(client, db, same_receipt, expected_statuses):
    first = receipt()
    second = first if same_receipt else receipt()
    start = Barrier(2, timeout=10)

    def send(payload):
        start.wait()
        return client.post(SUBMIT, json=payload).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(send, (first, second))) == expected_statuses

    movements = stored_receipts(db)
    assert len(movements) == 1
    assert movements[0].quantity == 18
    assert client.get(ORDER).json()["remaining"] == 2
