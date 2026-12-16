"""Afprøv medarbejdernes formularer og følg de rigtige links mellem kortene."""
import re
from datetime import date
from html.parser import HTMLParser
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app import backend, demo, purchasing
from app.api_inputs import action_examples

FISH_EXPIRY = "2027-01-23"


class Forms(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.values = {}
        self.purchases = {}
        self.action = None
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "form":
            self.action = attrs.get("action")
            self.values[self.action] = {}
        if tag == "input" and self.action and attrs.get("type") == "hidden":
            self.values[self.action][attrs["name"]] = attrs.get("value", "")

    def handle_endtag(self, tag):
        if tag == "form":
            if self.action == "/arbejde/buy":
                fields = self.values[self.action]
                self.purchases[fields["product_id"]] = fields
            self.action = None


def login(client, role, page="/"):
    form = Forms(client.get("/login", params={"next": page}).text).values["/login"]
    result = client.post("/login", data=form | {"role": role, "password": "for-test-only"})
    assert result.status_code == 200 and result.url.path == page
    return result


def act(client, page, action, **values):
    path = "/arbejde/" + action
    forms = Forms(page.text)
    form = forms.purchases[values.pop("product_id")] if action == "buy" else forms.values[path]
    result = client.post(path, data=form | values)
    assert result.status_code == 200
    return result


def test_five_logins_share_a_purchase_lot_sale_and_payment(client, db, monkeypatch):
    for role in backend.ROLES:
        monkeypatch.setenv("MBFOOD_PASSWORD_" + role.upper(), "for-test-only")

    login(client, "indkoeb")
    home = client.get("/?maaned=12")
    assert "AI-indkøbsassistent" in home.text
    fish = Forms(home.text).purchases["V10001"]
    assert (fish["month"], fish["quantity"]) == ("12", "20")
    bought = act(client, home, "buy", product_id="V10001")
    receipt = login(client, "modtagelse", bought.url.path)
    lot = act(client, receipt, "receive", expires_on=FISH_EXPIRY, quantity="20", lot="FISK-DEMO")
    stock = login(client, "lager", lot.url.path)
    act(client, stock, "place", location="Køl A3", status="Klar til salg")
    assert client.get("/Kunder/K28475").status_code == 403
    customer = login(client, "salg", "/Kunder/K28475")
    assert '/Ordre/O58329' in customer.text
    sale = act(client, customer, "sell", product_id="V10001", quantity="6")
    order = backend.detail(db, "salg", sale.url.path.split("/")[-1])
    pay_url = "/Betalinger/" + order["payment_id"]
    waiting = login(client, "oekonomi", pay_url)
    assert "Afventer udlevering" in waiting.text
    assert "/arbejde/pay" not in Forms(waiting.text).values
    payload = {"request_id": str(uuid4()), "fields": {"order_id": order["id"]}}
    api = "/api/handlinger/pay"
    assert client.post(api, auth=("oekonomi", "for-test-only"), json=payload).status_code == 409
    sale = login(client, "salg", sale.url.path)
    assert Forms(sale.text).values["/arbejde/dispatch"]["lot_id"] == lot.url.path.split("/")[-1]
    dispatched = act(client, sale, "dispatch", quantity="6")
    assert "Udleveret" in dispatched.text
    assert pay_url in dispatched.text
    assert sale.url.path in client.get("/Soeg?q=" + order["id"]).text
    assert client.post(api, auth=("lager", "for-test-only"), json=payload).status_code == 403
    pay = login(client, "oekonomi", pay_url)
    paid = act(client, pay, "pay")
    assert "Betalt" in paid.text and sale.url.path in paid.text
    assert backend.detail(db, "oekonomi", order["payment_id"])["amount_ore"] == 150000
    assert backend.detail(db, "lager", "V10001")["stock"] == 18
    assert backend.detail(db, "lager", lot.url.path.split("/")[-1])["quantity"] == 14


def test_request_on_customer_card_and_two_separate_pallet_locations(client, db, monkeypatch):
    for role in backend.ROLES:
        monkeypatch.setenv("MBFOOD_PASSWORD_" + role.upper(), "for-test-only")
    customer = login(client, "salg", "/Kunder/K28475")
    form = Forms(customer.text).values["/arbejde/sell"]
    sent = client.post("/arbejde/request", data=form | {"quantity": "22", "product_id": "V10001"})
    assert sent.url.path == "/Forespoergsler/F70001" and "Sendt til Indkøb" in sent.text
    buyer = login(client, "indkoeb", sent.url.path)
    assert "Bestil 18 kasser" in buyer.text
    bought = act(client, buyer, "decide", demand_id="F70001", decision="order",
                 quantity="18", delivery_date="2026-12-24")
    receipt = login(client, "modtagelse", bought.url.path)
    lot = act(client, receipt, "receive", lot="FISK-77", expires_on=FISH_EXPIRY, quantity="18", pallet_sizes="8, 10")
    stock = login(client, "lager", lot.url.path)
    assert stock.text.count('name="locations"') == 2
    placed = act(client, stock, "place", locations=["Køl B3", "Køl C1"], status="Klar til salg")
    assert "Flere pladser" in placed.text
    assert "FISK-77" in client.get("/Soeg", params={"q": "Køl B3"}).text
    sales = login(client, "salg", sent.url.path)
    order = act(client, sales, "sell")
    assert "Palle 1 · Køl B3 · Tag 8 kasser" in order.text and "Palle 2 · Køl C1 · Tag 10 kasser" in order.text


def test_metrics_count_app_traffic_and_time_without_counting_probes_or_files(client, monkeypatch):
    monkeypatch.setenv("MBFOOD_METRICS_TOKEN", "test-token")

    def read_metrics():
        response = client.get("/metrics", headers={"Authorization": "Bearer test-token"})
        assert response.status_code == 200
        return {name: float(value) for name, value in map(str.split, response.text.splitlines())}

    initial = read_metrics()
    assert initial["mbfood_database_up"] == 1
    assert initial["mbfood_lagerkasser"] == 16
    assert initial["mbfood_http_requests_total"] == initial["mbfood_http_request_duration_seconds_total"] == 0
    assert client.get("/metrics").status_code == 403
    assert client.get("/health").status_code == 200
    assert client.get("/static/platform.css").status_code == 200
    assert read_metrics() == initial

    assert client.get("/login").status_code == 200
    first = read_metrics()
    assert first["mbfood_http_requests_total"] == 1
    assert first["mbfood_http_request_duration_seconds_total"] > 0
    assert client.get("/docs").status_code == 200
    second = read_metrics()
    assert second["mbfood_http_requests_total"] == 2
    assert second["mbfood_http_request_duration_seconds_total"] > first["mbfood_http_request_duration_seconds_total"]
    assert second["mbfood_http_errors_total"] == 0


def test_database_outage_has_a_safe_error_number_and_recovers(client, db, monkeypatch, caplog):
    def offline():
        raise OperationalError("SELECT privat", {"kode": "hemmelig"}, Exception("intern fejltekst"))

    monkeypatch.setenv("MBFOOD_PASSWORD_SALG", "for-test-only")
    monkeypatch.setenv("MBFOOD_METRICS_TOKEN", "test-token")
    headers = {"Authorization": "Bearer test-token"}
    customer = login(client, "salg", "/Kunder/K28475")
    note = Forms(customer.text).values["/arbejde/note"]
    with monkeypatch.context() as outage:
        outage.setattr(db, "connect", offline)
        card = client.get("/Kunder/K28475")
        assert card.status_code == 503 and "kontakt til databasen" in card.text
        assert card.headers["cache-control"] == "no-store"
        code = re.search(r"Fejlnummer <strong>([A-F0-9]{10})</strong>", card.text)[1]
        assert f"fejl={code} GET /{{group}}/{{nummer}} status=503" in caplog.text
        search = client.get("/api/soeg?q=hemmelig-soegning", auth=("salg", "for-test-only"))
        assert search.status_code == 503 and "kontakt til databasen" in search.json()["detail"]
        second = search.json()["error_id"]
        assert second != code and f"fejl={second} GET /api/soeg status=503" in caplog.text
        post = client.post("/arbejde/note", data=note | {"text": "privat besked"})
        assert post.status_code == 503 and "Tjek historikken" in post.text
        exercise = client.post("/Demo/sell", data={"csrf": note["csrf"], "product_id": "V10001", "quantity": "120"})
        assert exercise.status_code == 503 and "Tjek historikken" not in exercise.text
        # Ved midnat skal appen fortsat kunne fortælle Prometheus, at databasen er nede.
        outage.setattr(purchasing, "today_dk", lambda: date(2026, 12, 14))
        assert client.get("/health").status_code == 503
        assert client.get("/metrics").status_code == 403
        metrics = client.get("/metrics", headers=headers)
        assert metrics.status_code == 200
        assert "mbfood_database_up 0\n" in metrics.text
        assert "mbfood_lagerkasser" not in metrics.text
        assert "mbfood_http_errors_total 4\n" in metrics.text
        for value in ("K28475", "hemmelig", "privat", "intern fejltekst", "test-token", "for-test-only", note["csrf"]):
            assert value not in caplog.text + card.text + search.text + post.text + metrics.text

    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/Kunder/K28475").status_code == 200
    # Kortet, søgningen, noten og øvelsen tæller. Driftsmålingerne må ikke tælle sig selv med.
    recovered = client.get("/metrics", headers=headers)
    assert "mbfood_http_errors_total 4\n" in recovered.text
    assert "mbfood_database_up 1\n" in recovered.text
    assert "mbfood_lagerkasser 16\n" in recovered.text


def test_unexpected_error_is_not_reported_as_database_outage(client, monkeypatch, caplog):
    def fail(*args):
        raise RuntimeError("fortrolige oplysninger")

    monkeypatch.setenv("MBFOOD_PASSWORD_SALG", "for-test-only")
    monkeypatch.setattr(backend, "search", fail)
    result = client.get("/api/soeg", auth=("salg", "for-test-only"))
    assert result.status_code == 500 and "databasen" not in result.json()["detail"]
    assert result.json()["error_id"] in caplog.text and "RuntimeError" in caplog.text
    assert "fortrolige oplysninger" not in caplog.text + result.text


def test_purchase_plan_requires_purchasing_role_and_valid_month(client, monkeypatch):
    for role in ("indkoeb", "lager"):
        monkeypatch.setenv("MBFOOD_PASSWORD_" + role.upper(), "for-test-only")
    api = "/api/indkoebsforslag"
    auth = ("indkoeb", "for-test-only")
    assert client.get(api + "?maaned=12").status_code == 401
    assert client.get(api + "?maaned=12", auth=("lager", "for-test-only")).status_code == 403
    assert not Forms(login(client, "lager").text).purchases
    for month in (0, 13):
        assert client.get(api, params={"maaned": month}, auth=auth).status_code == 422
    for fields in ({"month": 12}, {"quantity": 20}):
        body = {"request_id": str(uuid4()), "fields": {"product_id": "V10001", **fields}}
        assert client.post("/api/handlinger/buy", json=body, auth=auth).status_code == 422


def test_purchaser_can_approve_the_selected_months_proposal_for_one_product(client, monkeypatch):
    monkeypatch.setenv("MBFOOD_PASSWORD_INDKOEB", "for-test-only")
    auth = ("indkoeb", "for-test-only")
    login(client, "indkoeb")

    def proposals(month):
        response = client.get("/api/indkoebsforslag", params={"maaned": month}, auth=auth)
        assert response.status_code == 200
        plan = response.json()
        assert (plan["year"], plan["month"]) == (2026, month)
        if month == 12:
            assert plan["seasonal_rises"] == ["kylling (halal)", "oksekød (halal)"]
        items = {item["product_id"]: item for item in plan["items"]}
        forms = Forms(client.get("/", params={"maaned": month}).text).purchases
        for product in ("V10005", "V10006"):
            assert forms[product]["month"] == str(month)
            assert forms[product]["quantity"] == str(items[product]["quantity"])
        return items, forms

    november, _ = proposals(11)
    december, forms = proposals(12)
    for product in ("V10005", "V10006"):
        assert december[product]["target"] > november[product]["target"]

    # Et ændret antal i de skjulte felter må ikke oprette et køb.
    beef = forms["V10005"]
    changed = beef | {"quantity": str(int(beef["quantity"]) + 1)}
    assert client.post("/arbejde/buy", data=changed).status_code == 409
    bought = client.post("/arbejde/buy", data=beef)
    assert bought.status_code == 200
    assert 'href="/?maaned=12"' in bought.text
    order_id = bought.url.path.split("/")[-1]
    order = client.get("/api/kort/" + order_id, auth=auth).json()
    assert (order["product_id"], order["ordered"]) == ("V10005", december["V10005"]["quantity"])
    assert [(e["kind"], e["role"]) for e in order["history"]] == [("event", "indkoeb")]
    assert "december 2026" in order["history"][0]["text"]


def c5_preview(client, content):
    form = Forms(client.get("/C5").text).values["/C5/vis"]
    return client.post("/C5/vis", data=form, files={"fil": ("c5.csv", content, "text/csv")})


def test_c5_approval_updates_the_plan_once_and_receipt_updates_stock(client, db, monkeypatch):
    monkeypatch.setenv("MBFOOD_PASSWORD_INDKOEB", "for-test-only")
    monkeypatch.setenv("MBFOOD_PASSWORD_MODTAGELSE", "for-test-only")
    login(client, "indkoeb")
    sample = client.get("/C5/eksempel.csv")
    assert sample.status_code == 200 and "V10001;Nordhavn Fisk;20;BOX;2026-12-24" in sample.text

    def fish_plan():
        with db.connect() as conn:
            return conn.execute(text(
                "SELECT stock, incoming, quantity FROM mb_indkoeb_bi WHERE product_id = 'V10001'"
            )).one()

    preview = c5_preview(client, sample.content)
    assert preview.status_code == 200 and "Fiskefilet" in preview.text
    assert fish_plan() == (4, 0, 20)
    assert backend.dashboard(db, "modtagelse")["counts"]["indkoeb"] == 2
    form = Forms(preview.text).values["/C5/godkend"]
    saved = client.post("/C5/godkend", data=form)
    assert saved.status_code == 200 and "/Indkoeb/I40002" in saved.text
    assert fish_plan() == (4, 20, 0)

    # Både et dobbeltklik og næste morgens fil kan indeholde samme køb.
    assert client.post("/C5/godkend", data=form).status_code == 200
    repeated = c5_preview(client, sample.content)
    assert repeated.status_code == 200 and "/Indkoeb/I40002" in repeated.text
    changed = sample.content.replace(b";20;BOX;", b";19;BOX;")
    assert c5_preview(client, changed).status_code == 409
    assert backend.dashboard(db, "modtagelse")["counts"]["indkoeb"] == 3
    assert fish_plan() == (4, 20, 0)

    receipt = login(client, "modtagelse", "/Indkoeb/I40002")
    act(client, receipt, "receive", expires_on=FISH_EXPIRY, quantity="20", lot="FISK-C5")
    assert fish_plan() == (24, 0, 0)


def test_c5_wrong_unit_on_second_line_stops_the_whole_file(client, db, monkeypatch):
    monkeypatch.setenv("MBFOOD_PASSWORD_INDKOEB", "for-test-only")
    login(client, "indkoeb")
    first = client.get("/C5/eksempel.csv").content.rstrip()
    second = b"C5-9901;2;V10005;Engdal Halal;80;KG;2026-12-20"
    rejected = c5_preview(client, first + b"\n" + second)
    assert rejected.status_code == 422
    assert "/C5/godkend" not in Forms(rejected.text).values
    assert backend.dashboard(db, "modtagelse")["counts"]["indkoeb"] == 2


def test_c5_requires_the_buyer_and_a_valid_form(client, db, monkeypatch):
    monkeypatch.setenv("MBFOOD_PASSWORD_INDKOEB", "for-test-only")
    monkeypatch.setenv("MBFOOD_PASSWORD_LAGER", "for-test-only")
    login(client, "indkoeb")
    sample = client.get("/C5/eksempel.csv").content
    files = {"fil": ("c5.csv", sample, "text/csv")}
    assert client.post("/C5/vis", data={"csrf": "forkert"}, files=files).status_code == 403
    form = Forms(c5_preview(client, sample).text).values["/C5/godkend"]
    assert client.post("/C5/godkend", data=form | {"csrf": "forkert"}).status_code == 403

    home = login(client, "lager")
    csrf = Forms(home.text).values["/logud"]["csrf"]
    assert client.get("/C5").status_code == 403
    assert client.get("/C5/eksempel.csv").status_code == 403
    assert client.post("/C5/vis", data={"csrf": csrf}, files=files).status_code == 403
    assert client.post("/C5/godkend", data=form | {"csrf": csrf}).status_code == 403
    assert backend.dashboard(db, "lager")["counts"]["indkoeb"] == 2


def test_c5_demo_keeps_200_boxes_out_of_shared_stock_and_hands_off(client, db, monkeypatch):
    for role in ("indkoeb", "modtagelse"):
        monkeypatch.setenv("MBFOOD_PASSWORD_" + role.upper(), "for-test-only")
    login(client, "indkoeb")
    form = Forms(client.get("/C5?oevelse=1").text).values["/C5/vis?oevelse=1"]
    file = client.get("/C5/eksempel.csv?oevelse=1").content
    assert b"C5-4711;1;V10001;Nordhavn Fisk;200;BOX;2026-12-01" in file
    preview = client.post("/C5/vis?oevelse=1", data=form, files={"fil": ("test.csv", file)})
    assert "26.12.2026" in preview.text and "31.12.2026" in preview.text
    form = Forms(preview.text).values["/C5/godkend?oevelse=1"]
    assert client.post("/C5/godkend", data=form).status_code == 422
    purchase = client.post("/C5/godkend?oevelse=1", data=form)
    assert "I40002" in purchase.text and "C5-4711/1" in purchase.text
    switch = client.post("/Demo/videre", data=Forms(purchase.text).values["/Demo/videre"])
    handoff = Forms(switch.text).values["/login"]
    received = client.post("/login", data=handoff | {"password": "for-test-only"})
    assert "C5-4711/1" in received.text and "I40002" in received.text
    delivery = client.post("/Demo/levering", data=Forms(received.text).values["/Demo/levering"])
    form = Forms(delivery.text).values["/Demo/receive"]
    boxes = {"lot": "FISK-02", "quantity": "200"}
    retry = client.post("/Demo/receive", data=form | boxes | {"expires_on": "2026-12-01"})
    assert retry.status_code == 422 and "C5-4711/1" in retry.text
    form = Forms(retry.text).values["/Demo/receive"]
    assert form["fra_c5"] == "1"
    result = client.post("/Demo/receive", data=form | boxes | {"expires_on": "2026-12-31"})
    assert result.status_code == 200 and "P50002" in result.text
    assert backend.dashboard(db, "modtagelse")["counts"]["indkoeb"] == 2
    assert backend.detail(db, "lager", "V10001")["stock"] == 4


def test_c5_rechecks_demand_for_each_line_and_before_saving(client, db, monkeypatch):
    monkeypatch.setenv("MBFOOD_PASSWORD_INDKOEB", "for-test-only")
    home = login(client, "indkoeb")
    content = client.get("/C5/eksempel.csv").content
    assert c5_preview(client, content.replace(b"Nordhavn Fisk", b"Forkert")).status_code == 422
    assert c5_preview(client, content.replace(b"V10001", b"V99999")).status_code == 422
    extra = b"C5-200;2;V10001;Nordhavn Fisk;1;BOX;2026-12-24"
    assert c5_preview(client, content + extra).status_code == 409
    partial = content.replace(b";20;BOX", b";19;BOX")
    assert c5_preview(client, partial + extra).status_code == 200
    preview = c5_preview(client, content)
    form = Forms(preview.text).values["/C5/godkend"]
    altered = form | {"visning": form["visning"] + "x"}
    assert client.post("/C5/godkend", data=altered).status_code == 422
    act(client, home, "buy", product_id="V10001")
    assert client.post("/C5/godkend", data=form).status_code == 409
    assert backend.dashboard(db, "modtagelse")["counts"]["indkoeb"] == 3


def test_c5_asks_for_another_preview_if_the_sale_date_moves(client, db, monkeypatch):
    monkeypatch.setenv("MBFOOD_PASSWORD_INDKOEB", "for-test-only")
    login(client, "indkoeb")
    sample = client.get("/C5/eksempel.csv").content
    first = sample.replace(b";20;BOX", b";19;BOX")
    later = sample.splitlines()[0] + b"\nC5-200;2;V10001;Nordhavn Fisk;1;BOX;2026-12-24"
    pending = Forms(c5_preview(client, first).text).values["/C5/godkend"]
    other = Forms(c5_preview(client, later).text).values["/C5/godkend"]
    assert client.post("/C5/godkend", data=other).status_code == 200
    # Der mangler stadig 19 kasser, men den sidste sælges en dag senere.
    stopped = client.post("/C5/godkend", data=pending)
    assert stopped.status_code == 409 and "Vis filen igen" in stopped.text
    assert backend.dashboard(db, "modtagelse")["counts"]["indkoeb"] == 3
    mixed = c5_preview(client, later + b"\n" + first.splitlines()[1])
    assert "Findes allerede" in mixed.text and "Gem 1 nyt indkøb" in mixed.text
    confirmed = client.post("/C5/godkend", data=Forms(mixed.text).values["/C5/godkend"])
    assert confirmed.status_code == 200 and "I40003" in confirmed.text
    assert backend.dashboard(db, "modtagelse")["counts"]["indkoeb"] == 4


def test_c5_requires_review_when_an_undated_purchase_is_open(client, db, monkeypatch):
    monkeypatch.setenv("MBFOOD_PASSWORD_INDKOEB", "for-test-only")
    login(client, "indkoeb")
    sample = client.get("/C5/eksempel.csv").content
    old = Forms(c5_preview(client, sample).text).values["/C5/godkend"]
    with db.begin() as conn:
        conn.execute(text("INSERT INTO mb_purchases (id, product_id, ordered) VALUES (41000, 10001, 20)"))
    assert client.post("/C5/godkend", data=old | {"checked_orders": "1"}).status_code == 409
    shown = c5_preview(client, sample).text
    assert "Undgå dobbeltkøb" in shown and 'href="/Indkoeb/I41000"' in shown
    form = Forms(shown).values["/C5/godkend"]
    assert client.post("/C5/godkend", data=form).status_code == 409
    assert backend.metrics(db)["aabne_koeb"] == 1
    checked = form | {"checked_orders": "1"}
    assert client.post("/C5/godkend", data=checked).status_code == 200
    assert backend.metrics(db)["aabne_koeb"] == 2


def test_buyer_checks_the_current_open_quantity_before_ordering_again(client, db, monkeypatch):
    monkeypatch.setenv("MBFOOD_PASSWORD_INDKOEB", "for-test-only")
    login(client, "indkoeb")
    with db.begin() as conn:
        conn.execute(text("INSERT INTO mb_purchases (id, product_id, ordered) VALUES (41000, 10001, 20)"))
    backend.refresh_december(db)
    auth = ("indkoeb", "for-test-only")

    def fish():
        items = client.get("/api/indkoebsforslag?maaned=12", auth=auth).json()["items"]
        return next(row for row in items if row["product_id"] == "V10001")

    def buy(**changes):
        fields = {"product_id": "V10001", "month": 12, "quantity": 20} | changes
        return client.post("/api/handlinger/buy", auth=auth, json={"request_id": str(uuid4()), "fields": fields})

    offer = fish()
    assert (offer["incoming"], offer["unconfirmed"], offer["quantity"]) == (20, 20, 20)
    for path in ("/", "/Forespoergsler"):
        page = client.get(path).text
        assert 'href="/Indkoeb/I41000"' in page and "Mangler leveringsdato" in page
        assert f'name="checked_orders" value="{offer["check_reference"]}"' in page
    with db.connect() as conn:
        assert conn.execute(text("""
            SELECT incoming, unconfirmed, quantity FROM mb_indkoeb_bi WHERE product_id = 'V10001'
        """)).one() == (20, 20, 20)
    assert buy().status_code == 409
    # En dellevering til kontrol ændrer restmængden uden at ændre det forventede salg.
    lot = backend.act(db, "modtagelse", "receive", request_id=str(uuid4()), purchase_id="I41000",
                      quantity=2, lot="FISK-A", expires_on="2027-01-24")
    backend.act(db, "lager", "place", request_id=str(uuid4()), lot_id=lot["id"], location="Køl A3", status="Til kontrol")
    assert fish()["unconfirmed"] == 18
    assert buy(checked_orders=offer["check_reference"]).status_code == 409
    saved = buy(checked_orders=fish()["check_reference"])
    assert saved.status_code == 200
    order = backend.detail(db, "indkoeb", saved.json()["id"])
    assert "tjek af 18 kasser" in order["history"][0]["text"] and fish()["quantity"] == 0
    assert backend.dashboard(db, "modtagelse")["counts"]["indkoeb"] == 4


def test_c5_delivery_after_new_year_uses_january_and_rejects_old_files(client, db, monkeypatch):
    monkeypatch.setenv("MBFOOD_PASSWORD_INDKOEB", "for-test-only")
    login(client, "indkoeb")
    old = client.get("/C5/eksempel.csv").content
    monkeypatch.setattr(purchasing, "today_dk", lambda: date(2026, 12, 30))
    assert c5_preview(client, old).status_code == 422
    file = client.get("/C5/eksempel.csv")
    assert "2027-01-10" in file.text
    assert c5_preview(client, file.content).status_code == 200


def test_december_plan_rolls_over_without_restarting_or_changing_stock(client, db, monkeypatch):
    monkeypatch.setenv("MBFOOD_PASSWORD_INDKOEB", "for-test-only")
    auth = ("indkoeb", "for-test-only")
    login(client, "indkoeb")
    api = "/api/indkoebsforslag?maaned=12"

    def bi():
        with db.connect() as conn:
            return conn.execute(text("""
                SELECT min(plan_year), max(plan_year), sum(stock), sum(incoming),
                       sum(quantity) FILTER (WHERE can_buy) FROM mb_indkoeb_bi
            """)).one()

    def swagger_buy():
        action = client.get("/openapi.json").json()["paths"]["/api/handlinger/{handling}"]["post"]
        return action["requestBody"]["content"]["application/json"]["examples"]["buy"]["value"]["fields"]

    assert bi() == (2026, 2026, 16, 0, 159)
    assert swagger_buy()["year"] == 2026
    act(client, client.get("/?maaned=12"), "buy", product_id="V10001")
    assert bi() == (2026, 2026, 16, 20, 139)

    # De gamle kasser er stadig på lager eller på vej, men udløber før næste december.
    monkeypatch.setattr(purchasing, "today_dk", lambda: date(2027, 1, 13))
    plan = client.get(api, auth=auth).json()
    assert plan["year"] == 2027
    items = {item["product_id"]: item for item in plan["items"]}
    fish = items["V10001"]
    assert (fish["stock"], fish["incoming"], fish["excluded"]) == (4, 20, 24)
    assert (fish["target"], fish["quantity"], fish["delivery_date"]) == (25, 25, "2027-12-01")
    assert items["V10002"]["excluded"] == 12
    assert bi() == (2027, 2027, 16, 20, 176)
    assert swagger_buy()["year"] == 2027 and swagger_buy()["quantity"] == 21  # Nyt lager har fire.
    assert "Skøn i dec. 2026" in client.get("/?maaned=1").text
    screen = client.get("/?maaned=12")
    assert "Forventet salg i december 2027" in screen.text
    fields = Forms(screen.text).purchases["V10001"]
    assert fields["year"] == "2027"
    assert client.post("/arbejde/buy", data=fields | {"year": "2026"}).status_code == 409
    assert client.post("/arbejde/buy", data=fields).status_code == 409  # Den gamle levering er forsinket.
    order = client.post("/arbejde/buy", data=fields | {"checked_orders": fish["check_reference"]})
    assert order.status_code == 200 and "december 2027" in order.text
    assert bi() == (2027, 2027, 16, 45, 151)
    assert demo.exercise(db, "indkoeb", "buy", demo.TRADE["buy"])["item"]["ordered"] == 200
    assert bi() == (2027, 2027, 16, 45, 151)


def test_demo_switch_direct_links_swagger_and_form_protection(client, db, monkeypatch):
    monkeypatch.setenv("MBFOOD_PASSWORD_SALG", "for-test-only")
    direct = client.get("/Kunder/K28475")
    assert 'name="next_path" value="/Kunder/K28475"' in direct.text
    form = Forms(direct.text).values["/login"] | {"role": "salg", "demo": "1"}
    assert client.post("/login", data=form).status_code == 403
    monkeypatch.setenv("MBFOOD_LOCAL_DEMO", "1")
    assert client.post("/login", data=form).url.path == "/Kunder/K28475"
    sale_path = "/arbejde/sell"
    fields = Forms(client.get("/Kunder/K28475").text).values[sale_path]
    fields.update(customer_id="K28475", product_id="V10001", quantity="1")
    assert client.post(sale_path, data=fields | {"csrf": "forkert"}).status_code == 403
    assert client.post(sale_path, data=fields, headers={"Origin": "https://andre.example"}).status_code == 403
    assert client.get("/docs").status_code == 200
    assert "/api/kort/{nummer}" in client.get("/openapi.json").json()["paths"]
    assert client.get("/api/kort/K28475").status_code == 401
    assert client.get("/api/kort/K28475", auth=("salg", "for-test-only")).status_code == 200
    assert client.post("/api/handlinger/pay", auth=("salg", "for-test-only"),
                       json={"request_id": str(uuid4()), "fields": {"order_id": "O58329"}}).status_code == 403
    assert client.get("/metrics").status_code == 403


def test_receiving_can_leave_a_note_for_purchasing_but_finance_cannot_access_it(client, monkeypatch):
    for role in ("indkoeb", "modtagelse", "oekonomi"):
        monkeypatch.setenv("MBFOOD_PASSWORD_" + role.upper(), "for-test-only")
    login(client, "indkoeb")
    purchase = act(client, client.get("/?maaned=12"), "buy", product_id="V10001")
    receipt = login(client, "modtagelse", purchase.url.path)
    act(client, receipt, "receive", expires_on=FISH_EXPIRY, quantity="18", lot="FISK-02")
    form = Forms(client.get(purchase.url.path).text).values["/arbejde/note"]
    fields = form | {"text": "De sidste 2 kommer <i morgen>."}
    assert client.post("/arbejde/note", data=fields | {"csrf": "forkert"}).status_code == 403
    assert client.post("/arbejde/note", data=fields | {"role": "salg"}).status_code == 422
    for _ in range(2):
        saved = client.post("/arbejde/note", data=fields)
        assert saved.status_code == 200 and saved.url.path == purchase.url.path
    page = login(client, "indkoeb", purchase.url.path)
    assert "De sidste 2 kommer &lt;i morgen&gt;." in page.text
    assert "<i morgen>" not in page.text

    card = "/api/kort/" + form["card_id"]
    purchasing = ("indkoeb", "for-test-only")
    data = client.get(card, auth=purchasing).json()
    assert data["remaining"] == 2
    assert [entry["kind"] for entry in data["history"]] == ["note", "event", "event"]
    assert data["history"][0]["role"] == "modtagelse"

    finance = ("oekonomi", "for-test-only")
    payload = {"request_id": str(uuid4()), "fields": {"card_id": form["card_id"], "text": "Forsøg"}}
    assert client.get(card, auth=finance).status_code == 403
    assert client.post("/api/handlinger/note", auth=finance, json=payload).status_code == 403
    assert client.get(card, auth=purchasing).json()["history"] == data["history"]


def test_each_role_can_repeat_the_exercise_without_changing_shared_data(client, db, monkeypatch):
    from app.models import metadata

    def shared_data():
        with db.connect() as conn:
            return {t.name: conn.execute(t.select().order_by(*t.primary_key.columns)).all()
                    for t in metadata.sorted_tables}

    steps = {
        "indkoeb": [("forslag", {}), ("buy", {})],
        "modtagelse": [("levering", {}), ("receive", {"lot": "FISK-02", "quantity": "200", "expires_on": "2026-12-31"})],
        "lager": [("placering", {}), ("place", {"location": "Køl A3", "status": "Klar til salg"})],
        "salg": [("sell", {"product_id": "V10001", "quantity": "120"}),
                 ("dispatch", {"lot_id": "P50002", "quantity": "120"})],
        "oekonomi": [("betaling", {}), ("pay", {})],
    }
    for role in steps:
        monkeypatch.setenv("MBFOOD_PASSWORD_" + role.upper(), "for-test-only")

    # Det fælles lager har allerede fået alle 20 kasser, når medarbejderen starter øvelsen.
    login(client, "indkoeb")
    purchase = act(client, client.get("/?maaned=12"), "buy", product_id="V10001")
    receipt = login(client, "modtagelse", purchase.url.path)
    act(client, receipt, "receive", expires_on=FISH_EXPIRY, lot="FÆLLES", quantity="20")
    assert backend.detail(db, "lager", "V10001")["stock"] == 24
    before = shared_data()

    result = {"indkoeb": "I40002", "modtagelse": "P50002", "lager": "Køl A3",
              "salg": "O58330", "oekonomi": "Betaling B60002 for ordre O58330 registreret som betalt."}
    for role, actions in steps.items():
        home = login(client, role)
        assert 'href="/Demo"' in home.text and "1–2 min" in home.text
        for _ in range(2):
            page = client.get("/Demo")
            assert page.status_code == 200 and "Opgave løst" not in page.text
            assert '/Soeg' not in page.text and '/arbejde/' not in page.text
            for action, values in actions:
                path = "/Demo/" + action
                form = Forms(page.text).values[path]
                assert form["csrf"]
                page = client.post(path, data=form | values)
                assert page.status_code == 200, (role, action)
                assert shared_data() == before, (role, action)
            assert "Opgave løst" in page.text and 'href="/Demo"' in page.text
            assert result[role] in page.text


def test_exercise_requires_login_role_and_csrf_and_allows_correcting_a_mistake(client, monkeypatch):
    assert client.get("/Demo").url.path == "/login"
    monkeypatch.setenv("MBFOOD_PASSWORD_MODTAGELSE", "for-test-only")
    login(client, "modtagelse")
    first = Forms(client.get("/Demo").text).values["/Demo/levering"]
    assert client.post("/Demo/forslag", data=first).status_code == 403
    no_token = {k: v for k, v in first.items() if k != "csrf"}
    assert client.post("/Demo/levering", data=no_token).status_code == 403
    second = client.post("/Demo/levering", data=first)
    path = "/Demo/receive"
    form = Forms(second.text).values[path]
    wrong = client.post(path, data=form | {"lot": "FISK-02", "quantity": "19"})
    assert wrong.status_code == 422 and "Opgave løst" not in wrong.text
    assert 'name="lot" value="FISK-02"' in wrong.text and 'value="19"' in wrong.text
    retry = Forms(wrong.text).values[path]
    corrected = client.post(path, data=retry | {"lot": "FISK-02", "quantity": "200", "expires_on": "2026-12-31"})
    assert corrected.status_code == 200 and "Opgave løst" in corrected.text


def test_short_shelf_life_stops_both_purchase_form_and_api(client, monkeypatch):
    monkeypatch.setenv("MBFOOD_PASSWORD_INDKOEB", "for-test-only")
    original = purchasing.delivery_terms
    monkeypatch.setattr(purchasing, "delivery_terms", lambda code: original(code) | {"shelf_days": 1})
    login(client, "indkoeb")
    screen = client.get("/?maaned=12").text
    assert "For kort holdbarhed" in screen and "V10001" not in Forms(screen).purchases
    response = client.post("/api/handlinger/buy", auth=("indkoeb", "for-test-only"),
                           json=action_examples(purchasing.today_dk())["buy"]["value"])
    assert response.status_code == 409


def test_demo_keeps_location_and_status_when_correcting_the_lot(client, monkeypatch):
    monkeypatch.setenv("MBFOOD_PASSWORD_LAGER", "for-test-only")
    start = login(client, "lager", "/Demo")
    first = Forms(start.text).values["/Demo/placering"]
    page = client.post("/Demo/placering", data=first)
    path = "/Demo/place"
    form = Forms(page.text).values[path]
    wrong = client.post(path, data=form | {"location": "Køl A3", "status": "Til kontrol"})
    assert wrong.status_code == 422
    assert 'name="location" value="Køl A3"' in wrong.text
    assert '<option selected>Til kontrol</option>' in wrong.text
    retry = Forms(wrong.text).values[path]
    corrected = client.post(path, data=retry | {"location": "køl a3", "status": "Klar til salg"})
    assert corrected.status_code == 200 and "Opgave løst" in corrected.text
    assert "Køl A3" in corrected.text and "Først ved udlevering" in corrected.text


def test_handoff_requires_a_new_login_outside_local_demo(client, monkeypatch):
    monkeypatch.setenv("MBFOOD_PASSWORD_INDKOEB", "for-test-only")
    monkeypatch.setenv("MBFOOD_LOCAL_DEMO", "1")
    start = login(client, "indkoeb", "/Demo")
    form = Forms(start.text).values["/Demo/forslag"]
    plan = client.post("/Demo/forslag", data=form)
    buy = Forms(plan.text).values["/Demo/buy"]
    result = client.post("/Demo/buy", data=buy)
    change = Forms(result.text).values["/Demo/videre"]
    assert client.post("/Demo/videre", data={}).status_code == 422
    assert client.post("/Demo/videre", data={"csrf": "forkert"}).status_code == 403
    target = client.post("/Demo/videre", data=change)
    assert target.url.path == "/login" and target.url.params["rolle"] == "modtagelse"
    assert client.get("/").url.path == "/login"
    next_login = Forms(target.text).values["/login"]
    assert next_login["role"] == "modtagelse" and next_login["next_path"] == "/Demo"

    monkeypatch.setenv("MBFOOD_LOCAL_DEMO", "0")
    refused = client.post("/login", data=next_login)
    assert refused.status_code == 403
    assert Forms(refused.text).values["/login"]["role"] == "modtagelse"
    assert client.post("/login", data=next_login | {"password": "for-test-only"}).status_code == 403
    monkeypatch.setenv("MBFOOD_PASSWORD_MODTAGELSE", "egen-kode")
    receipt = client.post("/login", data=next_login | {"password": "egen-kode"})
    assert receipt.url.path == "/Demo" and "I40002" in receipt.text
    form = Forms(receipt.text).values["/Demo/levering"]
    assert client.post("/Demo/buy", data=form).status_code == 403


@pytest.mark.parametrize("via_c5", [True, False], ids=["c5", "manual"])
def test_local_demo_starts_at_login_and_hands_over_all_five_roles(client, db, monkeypatch, via_c5):
    monkeypatch.setenv("MBFOOD_LOCAL_DEMO", "1")
    page = client.get("/login")
    assert "Prøv C5-import" in page.text and "5–8 min" in page.text
    page = client.get("/login?next=/Demo&rolle=indkoeb")
    for role, first, second, values in [
        ("indkoeb", "forslag", "buy", {}),
        ("modtagelse", "levering", "receive", {"lot": "FISK-02", "quantity": "200", "expires_on": "2026-12-31"}),
        ("lager", "placering", "place", {"location": "Køl A3", "status": "Klar til salg"}),
        ("salg", "sell", "dispatch", {"lot_id": "P50002", "quantity": "120"}),
        ("oekonomi", "betaling", "pay", {}),
    ]:
        assert page.url.path == "/login"
        if role == "indkoeb":
            form = Forms(page.text.split("</form>", 1)[0]).values["/login"]
        else:
            form = Forms(page.text).values["/login"]
        next_path = "/Demo?c5=1" if via_c5 and role == "modtagelse" else "/Demo"
        assert form["role"] == role and form["next_path"] == next_path
        page = client.post("/login", data=form)
        assert page.url.path == "/Demo" and "FISK-02" in page.text
        assert f'body class="role-{role}"' in page.text
        assert f'<use href="#scene-{role}"' in page.text
        assert '<use href="#fish"' in page.text
        assert '/static/demo.css?v=' in page.text
        if role == "indkoeb":
            assert "20 flere kasser fiskefilet" in page.text
        if role == "salg":
            assert "200 fra FISK-02 + 40 fra FISK-01" in page.text
        extra = {"product_id": "V10001", "quantity": "120"} if role == "salg" else {}
        for task, fields in [(first, extra), (second, values)]:
            if via_c5 and task == "buy":
                assert 'href="/C5?oevelse=1"' in page.text
                page = client.get("/C5?oevelse=1")
                preview = "/C5/vis?oevelse=1"
                page = client.post(preview, data=Forms(page.text).values[preview] | {"eksempel": "1"})
                assert "C5-4711/1" in page.text and "Godkend i øvelsen" in page.text
                path = "/C5/godkend?oevelse=1"
            else:
                path = "/Demo/" + task
            page = client.post(path, data=Forms(page.text).values[path] | fields)
            assert page.status_code == 200 and "FISK-02" in page.text
        assert "Opgave løst" in page.text
        if role == "oekonomi":
            assert "30.000 kr." in page.text and "80 kasser" in page.text
        page = client.post("/Demo/videre", data=Forms(page.text).values["/Demo/videre"])
    assert page.url.params["rolle"] == "indkoeb"
    assert backend.dashboard(db, "modtagelse")["counts"]["indkoeb"] == 2
    assert backend.detail(db, "lager", "V10001")["stock"] == 4


def test_guided_requests_through_payment_after_new_year(client, db, monkeypatch):
    monkeypatch.setenv("MBFOOD_LOCAL_DEMO", "1")
    monkeypatch.setattr(purchasing, "today_dk", lambda: date(2027, 1, 15))
    before = backend.metrics(db)
    page = client.get("/login")
    assert "Start demo som Salg" in page.text
    for role, step, message, fields in [
        ("salg", "kunde", "18 kasser", {"product_id": "V10001", "quantity": "22", "needed_on": "2026-12-26"}),
        ("lager", "lagerbehov", "oksekød (halal)", {"product_id": "V10005", "quantity": "26", "needed_on": "2026-12-19"}),
        ("indkoeb", "frist", "3 dage for sent", {}),
        ("indkoeb", "forslag", "20 foreslået", {}),
        ("indkoeb", "daekning", "Bekræft dækning uden nyt køb", {}),
        ("modtagelse", "modtag", "I40002", {"lot": "FISK-02", "quantity": "20", "expires_on": "2027-01-23"}),
        ("lager", "placering", "P50002", {"locations": ["Køl A2", "Køl B3"], "status": "Klar til salg"}),
        ("salg", "ordre", "Klar til salg", {}),
        ("salg", "parti", "FISK-02 udløber først", {}),
        ("salg", "rest", "20 af 22 kasser", {}),
        ("oekonomi", "afstem", "5.500 kr.", {}),
    ]:
        path = "/Guide/" + step
        if page.url.path == "/login":
            login_form = Forms(page.text.split("</form>", 1)[0]).values["/login"]
            assert login_form["role"] == role and login_form["next_path"] == path
            page = client.post("/login", data=login_form)
        assert page.url.path == path and message in page.text
        assert f'body class="role-{role}"' in page.text and '/arbejde/' not in page.text
        form = Forms(page.text).values[path]
        page = client.post(path, data=form | fields)
        assert page.status_code == 200
    assert page.url.path == "/Guide/slut"
    assert "B60002" in page.text and ">Betalt<" in page.text and "0 kasser at bestille" in page.text
    assert "De 22 udleverede" in page.text and "2 på lager" in page.text
    assert client.post("/logud", data=Forms(page.text).values["/logud"]).url.path == "/login"
    assert backend.metrics(db) == before
    assert not backend.dashboard(db, "indkoeb")["lists"]["behov"]
    assert backend.detail(db, "lager", "V10001")["stock"] == 4


def test_guide_requires_the_right_login_and_valid_form(client, db, monkeypatch):
    monkeypatch.setenv("MBFOOD_LOCAL_DEMO", "0")
    monkeypatch.setenv("MBFOOD_PASSWORD_SALG", "for-test-only")
    path = "/Guide/kunde"
    sign_in = client.get(path)
    form = Forms(sign_in.text).values["/login"]
    assert form["role"] == "salg" and "demo" not in form
    assert client.post("/login", data=form | {"demo": "1"}).status_code == 403
    page = client.post("/login", data=form | {"password": "for-test-only"})
    assert page.url.path == path
    token = Forms(page.text).values[path]
    assert client.get("/Guide/forslag").status_code == 403
    assert client.post("/Guide/forslag", data=token).status_code == 403
    assert client.post(path, data={"csrf": "forkert"}).status_code == 403
    wrong = client.post(path, data=token | {"product_id": "V10001", "quantity": "2", "needed_on": "2026-12-26"})
    assert wrong.status_code == 422 and "22 kasser i alt" in wrong.text
    assert not backend.dashboard(db, "salg")["lists"]["behov"]


def test_roles_and_illustrations_are_part_of_the_page(client, monkeypatch):
    monkeypatch.setenv("MBFOOD_LOCAL_DEMO", "1")
    page = client.get("/login").text
    assert "/static/icons.svg" not in page
    assert page.count('class="icon-library"') == 1
    for role in backend.ROLES:
        assert f'<symbol id="role-{role}"' in page
        assert f'<use href="#role-{role}"' in page
        assert f'<symbol id="scene-{role}"' in page
    for css in ["roles", "platform"]:
        assert re.search(rf'/static/{css}\.css\?v=[0-9a-f]{{12}}"', page)


def test_public_design_slides_and_swagger_do_not_need_a_login(client):
    assert 'href="/design"' in client.get("/login").text
    spec = client.get("/openapi.json").json()["paths"]["/design"]["get"]
    assert "text/html" in spec["responses"]["200"]["content"]
    assert not spec.get("security")
    for number, name in enumerate(["login", *backend.ROLES], 1):
        slide = client.get("/design", params={"side": number})
        assert slide.status_code == 200 and 'name="csrf"' not in slide.text
        for size in ["computer", "mobil"]:
            for suffix in ["", "-slut"]:
                picture = f"/static/design/{name}{suffix}-{size}.jpg"
                assert f'{picture}?v=' in slide.text
                assert client.get(picture).headers["content-type"] == "image/jpeg"
    for side in [0, 7]:
        assert client.get("/design", params={"side": side}).status_code == 422
