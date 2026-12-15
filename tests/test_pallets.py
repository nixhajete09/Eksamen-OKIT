"""En palle optager præcis én plads, indtil den sidste kasse er udleveret."""
from uuid import uuid4

import pytest
from sqlalchemy import text

from app import backend, pallets


def act(db, role, action, **fields):
    return backend.act(db, role, action, request_id=str(uuid4()), **fields)


def free(db, location):
    with db.connect() as conn:
        rows = pallets.spaces(conn, "Køl")
    return next(row["free"] for row in rows if row["location"] == location)


def test_packing_covers_every_box():
    assert pallets.standard_sizes("V10001", 20) == [10, 10]
    assert pallets.standard_sizes("V10001", 18) == [10, 8]
    assert pallets.standard_sizes("V10001", 2) == [2]
    assert pallets.standard_sizes("V10002", 50) == [25, 25]


@pytest.mark.parametrize("sizes", [[0, 10], [11], [7, 2], [True, 9], [], [1] * 41])
def test_incorrect_packing_is_rejected(sizes):
    with pytest.raises(ValueError):
        pallets.create(None, 50002, "V10001", 10, sizes=sizes)


def test_pallets_stay_numbered_when_moved_and_boxes_leave_in_order(db):
    purchase = act(db, "indkoeb", "buy", product_id="V10001", month=12, quantity=20)["id"]
    expiry = backend.detail(db, "modtagelse", purchase)["expires_on"]
    receipt = {"purchase_id": purchase, "quantity": 18, "lot": "FISK-X", "expires_on": expiry}
    with pytest.raises(backend.Problem):
        act(db, "modtagelse", "receive", **receipt, pallet_sizes=[10, 7])
    assert backend.detail(db, "modtagelse", purchase)["remaining"] == 20
    lot_id = act(db, "modtagelse", "receive", **receipt, pallet_sizes=[4, 6, 5, 3])["id"]

    def place(locations):
        act(db, "lager", "place", lot_id=lot_id, locations=locations, status="Klar til salg")
        return backend.detail(db, "lager", lot_id)

    assert free(db, "Køl A1") == 3  # Startpartiet bruger én plads.
    for invalid in [["Køl A1"] * 4, ["Køl A2"] * 3, ["Køl A2"] * 3 + ["Køl Z9"], ["Frost B2"] * 4]:
        with pytest.raises(backend.Problem):
            place(invalid)
    rows = backend.detail(db, "lager", lot_id)["pallets"]
    assert {p["location"] for p in rows} == {"Varemodtagelse"}

    assert place(["Køl A2"] * 4)["location"] == "Køl A2"
    assert free(db, "Køl A2") == 0
    # Ved en flytning må man beholde sine egne pladser i en fyldt reol.
    moved = place(["køl a1", "Køl A1", "Køl A2", "Køl A2"])
    assert moved["location"] == "Flere pladser"
    assert lot_id in {row["id"] for row in backend.search(db, "lager", "køl A1")}
    assert lot_id in {row["id"] for row in backend.search(db, "lager", "Køl A2")}
    assert (free(db, "Køl A1"), free(db, "Køl A2")) == (1, 2)
    assert [p["received"] for p in moved["pallets"]] == [4, 6, 5, 3]
    backend.initialize(db)
    assert backend.detail(db, "lager", lot_id)["pallets"] == moved["pallets"]

    order = act(db, "salg", "sell", customer_id="K28475", product_id="V10001", quantity=18)
    for quantity, remaining, location, empty in [
        (5, [0, 5, 5, 3], "Flere pladser", 1),
        (5, [0, 0, 5, 3], "Køl A2", 2),
        (8, [0, 0, 0, 0], "Udleveret", 4),
    ]:
        act(db, "salg", "dispatch", order_id=order["id"], lot_id=lot_id, quantity=quantity)
        lot = backend.detail(db, "lager", lot_id)
        assert (lot["location"], lot["quantity"]) == (location, sum(remaining))
        assert [p["number"] for p in lot["pallets"]] == [1, 2, 3, 4]
        assert [p["quantity"] for p in lot["pallets"]] == remaining
        assert free(db, "Køl A1") + free(db, "Køl A2") == 3 + empty
    assert lot_id not in {row["id"] for row in backend.search(db, "lager", "Køl A2")}
    payment = act(db, "oekonomi", "pay", order_id=order["id"])
    assert backend.detail(db, "oekonomi", payment["id"])["status"] == "Betalt"


def test_restart_only_adds_missing_pallets_and_preserves_partial_shipments(db):
    with db.begin() as conn:
        conn.execute(text("DROP TABLE mb_pallets"))
        conn.execute(text("UPDATE mb_lots SET received=27, quantity=7 WHERE id=50001"))
    backend.initialize(db)
    with db.begin() as conn:
        rows = pallets.positions(conn, 50001)
        assert [p["received"] for p in rows] == [10, 10, 7]
        assert [p["quantity"] for p in rows] == [0, 0, 7]
    assert free(db, "Køl A1") == 3
    backend.initialize(db)
    with db.connect() as conn:
        assert pallets.positions(conn, 50001) == rows
