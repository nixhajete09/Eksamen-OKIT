"""Varemodtageren kan skelne den planlagte pakning fra de modtagne paller."""
from uuid import uuid4

from sqlalchemy import text

from app import backend, security
from app.main import COOKIE, pages


def test_board_shows_expected_pallets_and_partial_receipt(db, client):
    with db.begin() as conn:
        conn.execute(text("""
            INSERT INTO mb_purchases (id, product_id, ordered, delivery_date, c5_reference) VALUES
            (41000, 10001, 20, '2026-12-13', 'C5-4711/1'), (41001, 10002, 1, '2026-12-17', NULL)
        """))
    client.cookies.set(COOKIE, security.new_session("modtagelse"))
    before = client.get("/").text
    assert "Normal leveringstid · 11 dage" in before and "Normal leveringstid · 4 dage" in before
    assert "Forventet 17.12.2026" in before and "Forventet rest" not in before
    assert "Planlagt · 1 palle med 1 kasse" in before

    lot = backend.act(db, "modtagelse", "receive", request_id=str(uuid4()), purchase_id="I41000",
                      quantity=18, lot="FISK-81", expires_on="2027-01-31")
    with db.begin() as conn:
        conn.execute(text("UPDATE mb_history SET created_at = '2026-12-13 12:00+01' WHERE card_id = :lot"),
                     {"lot": lot["id"]})
    after = client.get("/").text
    assert "C5-4711/1" in after and "2 af 20 kasser mangler" in after
    assert "Planlagt · 2 paller med 10 kasser hver" in after
    assert "Forventet rest · 1 palle med 2 kasser" in after
    assert "FISK-81" in after and "2 paller · 10 + 8 kasser" in after


def test_packing_preserves_the_order_of_the_pallets():
    packing = pages.get_template("packing.html").module
    assert packing.expected_packing(23, 10) == "3 paller · 2 × 10 + 3 kasser"
    assert packing.actual_packing([6, 8, 4]) == "3 paller · 6 + 8 + 4 kasser"
    assert packing.actual_packing([0, 2]) == "1 palle med 2 kasser"
