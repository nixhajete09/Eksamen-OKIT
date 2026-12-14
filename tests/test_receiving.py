"""Tavlen viser åbne indkøb og de kasser, der er modtaget i dag i Danmark."""
from datetime import date
from uuid import uuid4

import pytest
from sqlalchemy import text

from app import backend, security
from app.main import COOKIE


def test_partial_receipt_around_danish_midnight(db, client):
    with db.begin() as conn:
        conn.execute(text("""
            INSERT INTO mb_purchases (id, product_id, ordered, delivery_date) VALUES
            (41000, 10001, 20, '2026-12-13'), (41001, 10002, 12, NULL),
            (41002, 10002, 10, '2026-12-12'), (41003, 10002, 10, '2026-12-14')
        """))

    def receive(label, boxes, timestamp):
        lot = backend.act(db, "modtagelse", "receive", request_id=str(uuid4()), purchase_id="I41000",
                          quantity=boxes, lot=label, expires_on="2027-01-31")
        with db.begin() as conn:
            conn.execute(text("UPDATE mb_history SET created_at = :stamp WHERE card_id = :lot"),
                         {"stamp": timestamp, "lot": lot["id"]})
        return lot["id"]

    # Vintertid i Danmark er en time foran UTC.
    receive("FISK-A", 5, "2026-12-12 22:59:59+00")
    current = receive("FISK-B", 13, "2026-12-12 23:00:00+00")
    board = backend.receiving_board(db, "modtagelse")
    assert board["today"] == date(2026, 12, 13)
    assert [(row["id"], row["remaining"]) for row in board["due"]] == [("I41000", 2)]
    assert {row["id"] for row in board["other"]} == {"I41001", "I41002", "I41003"}
    assert [(row["id"], row["received"]) for row in board["received"]] == [(current, 13)]

    client.cookies.set(COOKIE, security.new_session("modtagelse"))
    page = client.get("/")
    assert page.status_code == 200 and "Dagens leveringer" in page.text
    assert 'href="/Indkoeb/I41000"' in page.text and f'href="/Partier/{current}"' in page.text

    receive("FISK-C", 2, "2026-12-13 10:00:00+00")
    board = backend.receiving_board(db, "modtagelse")
    assert not board["due"]
    assert sum(row["received"] for row in board["received"]) == 15


def test_board_is_only_for_receiving(db, client):
    with pytest.raises(backend.Problem) as denied:
        backend.receiving_board(db, "salg")
    assert denied.value.status == 403
    client.cookies.set(COOKIE, security.new_session("salg"))
    assert "Dagens leveringer" not in client.get("/").text
