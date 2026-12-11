from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import select

from app import stock, storage


@pytest.fixture
def warehouse(db):
    storage.initialize(db)
    return db


def test_from_receiving_to_dispatch_and_release(warehouse):
    db = warehouse
    lot = "FISK-A"
    storage.receive(db, "PO-1002", uuid4(), lot, 95)
    stock.move(db, uuid4(), lot, "hold", 5)
    stock.move(db, uuid4(), lot, "reserve", 10)

    def assert_balance(physical, held, reserved, available):
        counts = dict(physical=physical, held=held, reserved=reserved, available=available)
        assert stock.get_stock(db) == {**counts, "lots": [{"lot": lot, **counts}]}

    assert_balance(95, 5, 10, 80)
    stock.move(db, uuid4(), lot, "dispatch", 10)
    assert_balance(85, 5, 0, 80)
    stock.move(db, uuid4(), lot, "release", 5)
    assert_balance(85, 0, 0, 85)
    assert storage.get_order(db, "PO-1002")["remaining"] == 5


def test_existing_receipts_count_on_upgrade_and_stay_with_their_lot(db):
    # En eksisterende installation har allerede ordrer og kvitteringer inden opgraderingen.
    with db.begin() as conn:
        storage.metadata.create_all(conn, tables=[storage.purchase_orders, storage.receipts])
        conn.execute(storage.purchase_orders.insert().values(
            order_id="PO-1001", product="Fiskefilet", ordered=20,
        ))
    receipt_id = uuid4()
    storage.receive(db, "PO-1001", receipt_id, "A", 4)
    storage.initialize(db)
    storage.receive(db, "PO-1001", receipt_id, "A", 4)
    storage.receive(db, "PO-1002", uuid4(), "A", 1)
    storage.receive(db, "PO-1002", uuid4(), "B", 3)
    storage.initialize(db)
    stock.move(db, uuid4(), "A", "reserve", 5)

    assert stock.get_stock(db) == {
        "physical": 8, "held": 0, "reserved": 5, "available": 3,
        "lots": [
            {"lot": "A", "physical": 5, "held": 0, "reserved": 5, "available": 0},
            {"lot": "B", "physical": 3, "held": 0, "reserved": 0, "available": 3},
        ],
    }


def test_failed_moves_and_reused_id_leave_counts_intact(warehouse):
    db = warehouse
    movement_id = uuid4()
    storage.receive(db, "PO-1001", uuid4(), "A", 2)
    assert stock.move(db, movement_id, "A", "reserve", 2)
    assert not stock.move(db, movement_id, "A", "reserve", 2)
    before = stock.get_stock(db)
    for action, lot, quantity, key in [
        ("reserve", "A", 1, movement_id),
        ("dispatch", "A", 2, movement_id),
        ("reserve", "B", 2, movement_id),
        ("release", "A", 1, uuid4()),
        ("dispatch", "A", 3, uuid4()),
        ("hold", "A", 1, uuid4()),
        ("reserve", "UKENDT", 1, uuid4()),
    ]:
        with pytest.raises(stock.StockConflict):
            stock.move(db, key, lot, action, quantity)
    assert stock.get_stock(db) == before


def test_invalid_input_creates_no_movements(warehouse):
    db = warehouse
    storage.receive(db, "PO-1001", uuid4(), "A", 1)
    for lot, action, quantity in [
        (" ", "reserve", 1), ("A", "other", 1), ("A", "hold", 0), ("A", "hold", True),
    ]:
        with pytest.raises(stock.InvalidMovement):
            stock.move(db, uuid4(), lot, action, quantity)
    assert stock.get_stock(db)["available"] == 1


@pytest.mark.parametrize("same_id", [False, True], ids=["to-reservationer", "samme-reservation"])
def test_only_one_reservation_of_the_last_box_is_stored(warehouse, same_id):
    db = warehouse
    lot = "SIDSTE"
    storage.receive(db, "PO-1001", uuid4(), lot, 1)
    first = uuid4()
    keys = [first, first if same_id else uuid4()]
    start = Barrier(2, timeout=10)

    def reserve(key):
        start.wait()
        try:
            return "ny" if stock.move(db, key, lot, "reserve", 1) else "gentagelse"
        except stock.StockConflict:
            return "afvist"

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(reserve, keys)) == ["gentagelse" if same_id else "afvist", "ny"]
    with db.connect() as conn:
        moves = storage.stock_movements
        assert conn.execute(select(moves.c.lot, moves.c.action, moves.c.quantity)).all() == [
            (lot, "reserve", 1),
        ]
    assert stock.get_stock(db)["available"] == 0
