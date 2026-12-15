"""Følg forespørgsler fra Salg og Lager, indtil Indkøb har taget stilling."""
from datetime import date
from uuid import uuid4

import pytest
from sqlalchemy import text

from app import backend, purchasing, security
from app.main import COOKIE


def act(db, role, action, **fields):
    return backend.act(db, role, action, request_id=str(uuid4()), **fields)


def request_boxes(db, quantity=22, product="V10001", customer="K28475"):
    return act(db, "salg", "request", customer_id=customer, product_id=product, quantity=quantity)["id"]


def approval(db, card):
    plan = backend.detail(db, "indkoeb", card)["proposal"]
    return {"demand_id": card, "decision": "order", "quantity": plan["quantity"],
            "delivery_date": plan["delivery_date"]}


def test_shortage_through_both_roles_and_two_pallets(db, client):
    before = backend.metrics(db)
    demand = request_boxes(db)
    assert backend.metrics(db) == before
    buyer = backend.detail(db, "indkoeb", demand)
    assert demand == "F70001" and buyer["shortage"] == 18
    assert "customer_id" not in buyer and "K28475" not in str(buyer)
    assert "Havnekøkkenet" not in str(backend.search(db, "indkoeb", demand))
    assert backend.detail(db, "salg", demand)["customer_id"] == "K28475"
    client.cookies.set(COOKIE, security.new_session("indkoeb"))
    assert "Forespørgsler til godkendelse" in client.get("/").text
    page = client.get(buyer["path"])
    assert "Bestil 18 kasser" in page.text and "K28475" not in page.text
    fields = approval(db, demand)
    assert fields["delivery_date"] == "2026-12-24"
    key = str(uuid4())
    order = backend.act(db, "indkoeb", "decide", request_id=key, **fields)
    assert backend.act(db, "indkoeb", "decide", request_id=key, **fields) == order
    with pytest.raises(backend.Problem, match="allerede behandlet"):
        act(db, "indkoeb", "decide", **fields)
    assert backend.metrics(db)["aabne_koeb"] == 1
    assert backend.detail(db, "salg", demand)["status"] == "Bestilt"
    assert backend.detail(db, "salg", "V10001")["available"] == 4
    with db.connect() as conn:
        assert conn.scalar(text("SELECT incoming FROM mb_indkoeb_bi WHERE product_id = 'V10001'")) == 18
    lot = act(db, "modtagelse", "receive", purchase_id=order["id"], lot="FISK-77",
              quantity=18, pallet_sizes=[9, 9], expires_on="2027-01-23")
    assert backend.detail(db, "salg", demand)["status"] == "Bestilt"
    client.cookies.set(COOKIE, security.new_session("lager"))
    assert "Skift til Salg" not in client.get(lot["path"]).text
    act(db, "lager", "place", lot_id=lot["id"], locations=["Køl B1", "Køl C1"], status="Klar til salg")
    assert backend.detail(db, "salg", demand)["status"] == "Klar til salg"
    handoff = client.get(lot["path"]).text
    assert 'href="/login?rolle=salg"' in handoff and "Skift til Salg" in handoff
    assert "K28475" not in handoff and client.get(buyer["path"]).status_code in (403, 404)
    client.cookies.set(COOKIE, security.new_session("salg"))
    assert demand in client.get("/").text
    assert "Opret ordre på 22 kasser" in client.get(buyer["path"]).text
    sale = act(db, "salg", "sell", demand_id=demand, customer_id="K28475", product_id="V10001", quantity=22)
    assert backend.detail(db, "salg", demand)["order_id"] == sale["id"]
    assert demand not in {row["id"] for row in backend.dashboard(db, "indkoeb")["inbox"]}
    assert backend.detail(db, "salg", "V10001")["available"] == 0


def test_sales_can_ask_for_out_of_stock_goods_and_only_buyer_can_decide(db, client, monkeypatch):
    monkeypatch.setattr(purchasing, "today_dk", lambda: date(2026, 12, 30))
    client.cookies.set(COOKIE, security.new_session("salg"))
    page = client.get("/Kunder/K28475")
    assert "Oksekød (halal) · 0 ledige kasser · 7 dage" in page.text
    assert 'formaction="/arbejde/request"' in page.text
    with pytest.raises(backend.Problem, match="nok ledige"):
        request_boxes(db, 4)
    demand = request_boxes(db, 12, "V10005")
    assert approval(db, demand)["delivery_date"] == "2027-01-06"
    with pytest.raises(backend.Problem, match="allerede"):
        request_boxes(db, 12, "V10005")
    for role in security.ROLES:
        if role not in ("salg", "lager"):
            with pytest.raises(backend.Problem) as denied:
                act(db, role, "request")
            assert denied.value.status == 403
        if role != "indkoeb":
            with pytest.raises(backend.Problem) as denied:
                act(db, role, "decide", demand_id=demand, decision="decline")
            assert denied.value.status == 403
        if role not in ("salg", "indkoeb"):
            with pytest.raises(backend.Problem) as denied:
                backend.detail(db, role, demand)
            assert denied.value.status in (403, 404)
    act(db, "indkoeb", "decide", demand_id=demand, decision="decline")
    assert backend.detail(db, "salg", demand)["status"] == "Afvist"
    assert backend.metrics(db)["aabne_koeb"] == 0
    assert request_boxes(db, 14, "V10005") != demand


def test_recheck_supply_before_approval_and_never_count_the_same_delivery_twice(db):
    demand = request_boxes(db)
    old = approval(db, demand)
    act(db, "indkoeb", "buy", product_id="V10001", quantity=20, month=12)
    assert approval(db, demand)["quantity"] == 0
    with pytest.raises(backend.Problem, match="ændret"):
        act(db, "indkoeb", "decide", **old)
    customer = act(db, "salg", "customer", name="Fjordens Køkken")["id"]
    other = request_boxes(db, customer=customer, quantity=12)
    assert approval(db, other)["quantity"] == 10  # 24 i alt, 22 til den første kunde.


def test_ignore_expiring_stock_on_delivery_and_reject_yesterdays_form(db, monkeypatch):
    with db.begin() as conn:
        conn.execute(text("UPDATE mb_lots SET expires_on = '2026-12-22' WHERE id = 50001"))
    demand = request_boxes(db, quantity=9)
    old = approval(db, demand)
    assert old["quantity"] == 9
    monkeypatch.setattr(purchasing, "today_dk", lambda: date(2026, 12, 14))
    with pytest.raises(backend.Problem, match="ændret"):
        act(db, "indkoeb", "decide", **old)
    assert backend.metrics(db)["aabne_koeb"] == 0


def test_buyer_sees_both_sources_and_each_sender_only_their_own(db):
    sale = request_boxes(db)
    stock = act(db, "lager", "request", product_id="V10005", quantity=25,
                needed_on="2026-12-29", comment="Til nytår")["id"]
    inbox = backend.dashboard(db, "indkoeb")["lists"]["behov"]
    assert {(sale, "salg"), (stock, "lager")} <= {(row["id"], row["source"]) for row in inbox}
    for role, own, other, product in (("lager", stock, sale, "V10001"), ("salg", sale, stock, "V10005")):
        assert {row["id"] for row in backend.dashboard(db, role)["lists"]["behov"]} == {own}
        assert backend.search(db, role, other) == []
        assert other not in {row["id"] for row in backend.detail(db, role, product)["links"]}
        with pytest.raises(backend.Problem) as denied:
            backend.detail(db, role, other)
        assert denied.value.status in (403, 404)
        with pytest.raises(backend.Problem) as denied:
            act(db, role, "note", card_id=other, text="Må ikke gemmes")
        assert denied.value.status in (403, 404)
        assert "Må ikke gemmes" not in str(backend.detail(db, "indkoeb", other)["history"])


def test_warehouse_request_uses_stock_that_lasts_until_needed_and_reaches_receiving(db):
    # Fiskefileten holder til første mulige levering 24/12, men ikke til den ønskede dato.
    with db.begin() as conn:
        conn.execute(text("UPDATE mb_lots SET expires_on = '2026-12-26' WHERE id = 50001"))
    card = act(db, "lager", "request", product_id="V10001", quantity=22,
               needed_on="2026-12-29", comment="Til nytår")["id"]
    buyer = backend.detail(db, "indkoeb", card)
    assert buyer["needed_on"] == "2026-12-29" and "Til nytår" in str(buyer)
    plan = buyer["proposal"]
    assert plan["quantity"] == 22 and plan["order_by"] == "2026-12-18"
    assert plan["delivery_date"] == "2026-12-29" and not plan["late"]
    purchase = act(db, "indkoeb", "decide", **approval(db, card))["id"]
    order = backend.detail(db, "modtagelse", purchase)
    assert order["ordered"] == 22 and order["delivery_date"] == "2026-12-29"
    assert backend.detail(db, "lager", card)["purchase_id"] == purchase
    assert backend.detail(db, "lager", "V10001")["stock"] == 4


def test_late_delivery_requires_explicit_approval_even_for_requests_without_customer(db):
    card = act(db, "salg", "request", product_id="V10005", quantity=20, needed_on="2026-12-15")["id"]
    plan = backend.detail(db, "indkoeb", card)["proposal"]
    assert plan["late"] and plan["delivery_date"] == "2026-12-20"
    fields = approval(db, card)
    with pytest.raises(backend.Problem):
        act(db, "indkoeb", "decide", **fields)
    assert backend.metrics(db)["aabne_koeb"] == 0
    purchase = act(db, "indkoeb", "decide", accept_late="1", **fields)["id"]
    assert backend.detail(db, "modtagelse", purchase)["delivery_date"] == "2026-12-20"


def test_late_open_purchase_cannot_be_promised_twice_or_expose_ids_to_sales(db, client):
    with db.begin() as conn:
        conn.execute(text("""INSERT INTO mb_purchases (id, product_id, ordered, delivery_date, expires_on)
                             VALUES (41000, 10001, 20, '2026-12-12', '2027-01-11')"""))
    card = request_boxes(db)
    client.cookies.set(COOKIE, security.new_session("indkoeb"))
    assert "Forsinket levering" in client.get(f"/Forespoergsler/{card}").text
    assert "I41000" not in str(backend.detail(db, "salg", card))
    plan = backend.detail(db, "indkoeb", card)["proposal"]
    assert plan["quantity"] == 18 and plan["unconfirmed"] == 20
    fields = approval(db, card)
    with pytest.raises(backend.Problem, match="leverandøren"):
        act(db, "indkoeb", "decide", **fields)
    assert backend.detail(db, "indkoeb", card)["pending"]
    order = act(db, "indkoeb", "decide", checked_orders=plan["check_reference"], **fields)
    assert backend.detail(db, "indkoeb", order["id"])["ordered"] == 18


def test_warehouse_request_api_checks_date_and_source(client, monkeypatch):
    monkeypatch.setenv("MBFOOD_PASSWORD_LAGER", "for-test-only")

    def send(**changes):
        fields = {"product_id": "V10002", "quantity": 30, "needed_on": "2026-12-23"} | changes
        return client.post("/api/handlinger/request", auth=("lager", "for-test-only"),
                           json={"request_id": str(uuid4()), "fields": fields})

    for date_value in ("2026-12-12", "2026-02-31", "snarest"):
        assert send(needed_on=date_value).status_code == 422
    assert send(source="salg").status_code == 422
    assert send(customer_id="K28475").status_code in (403, 422)
    assert send(comment="Til fryseren").status_code == 200


def test_earlier_date_gets_the_fresh_stock_even_if_entered_last(db):
    later = act(db, "salg", "request", customer_id="K28475", product_id="V10001",
                quantity=22, needed_on="2027-02-01")["id"]
    other = act(db, "salg", "customer", name="Fjordens Køkken")["id"]
    sooner = request_boxes(db, customer=other)
    assert approval(db, sooner)["quantity"] == 18
    assert approval(db, later)["quantity"] == 22
    act(db, "indkoeb", "decide", **approval(db, sooner))
    assert approval(db, later)["quantity"] == 22


def test_late_existing_delivery_needs_confirmation_and_no_second_purchase(db, client):
    act(db, "indkoeb", "buy", product_id="V10001", quantity=20, month=12)
    card = act(db, "lager", "request", product_id="V10001", quantity=21, needed_on="2026-12-19")["id"]
    plan = backend.detail(db, "indkoeb", card)["proposal"]
    assert plan["quantity"] == 0 and plan["late"] and plan["delivery_date"] == "2026-12-24"
    client.cookies.set(COOKIE, security.new_session("indkoeb"))
    inbox = client.get("/Forespoergsler").text
    assert "5 dage for sent" in inbox and "Først 24.12.2026" in inbox and 'name="accept_late"' in inbox
    fields = {"demand_id": card, "decision": "covered", "delivery_date": plan["delivery_date"]}
    with pytest.raises(backend.Problem, match="senere"):
        act(db, "indkoeb", "decide", **fields)
    act(db, "indkoeb", "decide", **fields, accept_late="1")
    assert backend.metrics(db)["aabne_koeb"] == 1
    assert backend.detail(db, "lager", card)["delivery_date"] == "2026-12-24"
    assert not backend.dashboard(db, "indkoeb")["inbox"]


def test_current_sale_does_not_close_a_future_request_if_stock_expires_first(db):
    fields = {"product_id": "V10001", "customer_id": "K28475", "quantity": 4}
    card = act(db, "salg", "request", **fields, needed_on="2027-04-04")["id"]
    assert not backend.detail(db, "salg", card)["can_sell"]
    with pytest.raises(backend.Problem, match="holde"):
        act(db, "salg", "sell", **fields, demand_id=card)
    act(db, "salg", "sell", **fields)
    assert backend.detail(db, "salg", card)["pending"]


def test_ai_and_both_staff_roles_in_one_inbox_without_duplicate_orders(db, client):
    sales = request_boxes(db)
    stock = act(db, "lager", "request", product_id="V10005", quantity=12,
                needed_on="2026-12-16", comment="<script>Ekstra til jul</script>")["id"]
    client.cookies.set(COOKIE, security.new_session("indkoeb"))
    screen = client.get("/Forespoergsler")
    assert screen.status_code == 200 and 'id="V10001"' in screen.text
    assert "Læg ikke tallene sammen" in screen.text and screen.text.count("Også fra AI") == 2
    assert "Også fra Salg" in screen.text and "Også fra Lageransvarlig" in screen.text
    assert "4 dage for sent" in screen.text
    assert '&lt;script&gt;Ekstra til jul&lt;/script&gt;' in screen.text
    assert screen.text.index(f'id="{stock}"') < screen.text.index(f'id="{sales}"')
    assert "K28475" not in screen.text and "Havnekøkkenet" not in screen.text
    assert backend.metrics(db)["aabne_koeb"] == 0

    def suggestions():
        data = backend.dashboard(db, "indkoeb", month=12, review=True)
        return {r["id"]: r["proposal"]["quantity"] for r in data["inbox"] if r["source"] == "ai"}

    assert suggestions()["V10001"] == 20
    act(db, "indkoeb", "decide", **approval(db, sales))
    assert suggestions()["V10001"] == 2
    updated = client.get("/Forespoergsler").text
    assert "Også fra Salg" not in updated and "Også fra Lageransvarlig" in updated
    ai = {"month": 12, "year": 2026, "product_id": "V10001", "delivery_date": "2026-12-24", "decision": "order"}
    with pytest.raises(backend.Problem):
        act(db, "indkoeb", "buy", **ai, quantity=20)
    order = act(db, "indkoeb", "buy", **ai, quantity=2)
    assert "V10001" not in suggestions()
    assert backend.detail(db, "modtagelse", order["id"])["remaining"] == 2
    assert backend.detail(db, "lager", "V10001")["stock"] == 4
    history = backend.dashboard(db, "indkoeb")["lists"]["behov"]
    card = next(row for row in history if row["source"] == "ai")
    assert not card["pending"] and card["purchase_id"] == order["id"]
    for role in ("lager", "salg"):
        assert not backend.search(db, role, card["id"])
    for role in ("modtagelse", "oekonomi"):
        client.cookies.set(COOKIE, security.new_session(role))
        assert client.get("/Forespoergsler").status_code == 403


def test_declined_ai_proposal_stays_out_of_queue_and_cannot_be_bought_from_old_tab(db, client):
    fields = {"product_id": "V10001", "quantity": 20, "month": 12, "year": 2026, "delivery_date": "2026-12-24"}
    with pytest.raises(backend.Problem, match="Leveringsdato"):
        act(db, "indkoeb", "buy", **(fields | {"delivery_date": "2026-12-25"}))
    result = act(db, "indkoeb", "buy", **fields, decision="decline")
    assert backend.detail(db, "indkoeb", result["id"])["declined"]
    with pytest.raises(backend.Problem, match="afvist"):
        act(db, "indkoeb", "buy", **fields)
    client.cookies.set(COOKIE, security.new_session("indkoeb"))
    assert 'id="V10001"' not in client.get("/Forespoergsler").text
    assert 'id="V10001"' in client.get("/Forespoergsler?maaned=11").text
    assert "Afvist · 20 kasser" in client.get("/").text
    assert backend.metrics(db)["aabne_koeb"] == 0


@pytest.mark.parametrize(("needed", "delay"), [("2027-01-03", "3 dage"), ("2027-01-05", "1 dag")])
def test_late_delivery_shows_the_actual_delay_across_new_year(db, client, monkeypatch, needed, delay):
    monkeypatch.setattr(purchasing, "today_dk", lambda: date(2026, 12, 30))
    card = act(db, "lager", "request", product_id="V10005", quantity=26, needed_on=needed)
    client.cookies.set(COOKIE, security.new_session("lager"))
    assert f"{delay} for sent" in client.get(card["path"]).text
    client.cookies.set(COOKIE, security.new_session("indkoeb"))
    page = client.get("/Forespoergsler").text
    assert f"{delay} for sent" in page and "Først 06.01.2027" in page
    assert 'required name="accept_late"' in client.get(card["path"]).text
