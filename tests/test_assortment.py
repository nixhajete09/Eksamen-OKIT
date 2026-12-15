"""Kun godkendte varer og leverandører må blive til nye indkøb i MBflow."""
from datetime import date
from uuid import uuid4

import pytest
from sqlalchemy import text

from app import backend, c5, models


def act(db, role, action, **fields):
    return backend.act(db, role, action, request_id=str(uuid4()), **fields)


def test_mbflow_on_login_and_in_swagger(client):
    page = client.get("/login").text
    assert "MBflow" in page and "Indkøbs-, salgs- og lagerplatform" in page
    info = client.get("/openapi.json").json()["info"]
    assert info["title"] == "MBflow · Indkøbs-, salgs- og lagerplatform"
    assert "Fra indkøb til levering" in info["description"]


def test_old_purchase_is_preserved_but_cannot_be_reordered_or_received(db):
    # Genskab en tidligere installation med en åben C5-linje.
    with db.begin() as conn:
        conn.execute(models.products.delete().where(models.products.c.id.in_([10005, 10006])))
        conn.execute(models.products.insert().values(id=10003, name="Svinekam", supplier="Engdal Kød", price_ore=45000))
        conn.execute(models.purchases.insert().values(
            id=47003, product_id=10003, ordered=5, c5_reference="C5-20261213/1", delivery_date=date(2026, 12, 21)))
    backend.initialize(db)
    backend.initialize(db)

    data = backend.dashboard(db, "indkoeb", 12, review=True)
    assert data["counts"]["vare"] == 4
    approved = {"V10001", "V10002", "V10005", "V10006"}
    assert {row["product_id"] for row in data["plan"]["items"]} == approved
    with db.connect() as conn:
        assert set(conn.scalars(text("SELECT product_id FROM mb_indkoeb_bi"))) == approved
    old = backend.detail(db, "modtagelse", "I47003")
    assert old["title"] == "Svinekam" and old["status"] == "Udgået"
    assert not backend.receiving_board(db, "modtagelse")["other"]
    assert backend.metrics(db)["aabne_koeb"] == 0
    with pytest.raises(backend.Problem, match="udgået"):
        act(db, "modtagelse", "receive", purchase_id="I47003", quantity=5, lot="TEST-03", expires_on="2027-01-24")
    with pytest.raises(backend.Problem, match="indkøbsassistenten"):
        act(db, "indkoeb", "buy", product_id="V10003", quantity=5, month=12)
    for role in ("lager", "salg"):
        with pytest.raises(backend.Problem) as denied:
            act(db, role, "request", product_id="V10003", quantity=5, needed_on="2026-12-24")
        assert denied.value.status == 404

    sample = backend.c5_sample(db)
    assert sample.reference == "C5-20261213/2" and sample.product_id in approved
    with db.begin() as conn:
        backend.c5_orders(conn, "indkoeb", [sample], save=True)
    assert backend.c5_sample(db) == sample


@pytest.mark.parametrize("change", [{"name": "Svinekam (halal)"}, {"supplier": "Anden leverandør"}])
def test_recheck_product_and_supplier_at_approval(db, change):
    card = act(db, "lager", "request", product_id="V10005", quantity=8, needed_on="2026-12-24")
    plan = backend.detail(db, "indkoeb", card["id"])["proposal"]
    with db.begin() as conn:
        conn.execute(models.products.update().where(models.products.c.id == 10005).values(**change))
    with pytest.raises(backend.Problem) as denied:
        act(db, "indkoeb", "decide", demand_id=card["id"], decision="order",
            delivery_date=plan["delivery_date"], quantity=plan["quantity"])
    assert denied.value.status == 409
    assert backend.detail(db, "lager", card["id"])["status"] == "Udgået"
    assert not backend.search(db, "indkoeb", "V10005")
    with db.begin() as conn, pytest.raises(backend.Problem, match="ikke godkendt"):
        backend._save_purchase(conn, "indkoeb", {"product_id": "V10005"}, "Prøve")
    assert backend.metrics(db)["aabne_koeb"] == 0


def test_c5_checks_all_lines_before_saving_halal_meat(db):
    day = date(2026, 12, 23)
    beef = c5.Line("C5-300", 1, "V10005", "Engdal Halal", 2, day)
    chicken = c5.Line("C5-300", 2, "V10006", "Engdal Halal", 3, day)
    for code, supplier in [("V10006", "Anden leverandør"), ("V10004", "Engdal Halal")]:
        invalid = c5.Line("C5-300", 2, code, supplier, 3, day)
        with db.begin() as conn, pytest.raises(backend.Problem, match="leverandør"):
            backend.c5_orders(conn, "indkoeb", [beef, invalid], save=True)
        assert backend.metrics(db)["aabne_koeb"] == 0
    with db.begin() as conn:
        saved = backend.c5_orders(conn, "indkoeb", [beef, chicken], save=True)
    assert [row["product"] for row in saved] == ["Oksekød (halal)", "Kylling (halal)"]
    assert backend.metrics(db)["aabne_koeb"] == 2
