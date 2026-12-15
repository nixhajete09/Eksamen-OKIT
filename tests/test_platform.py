from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import text

from app import backend, c5, purchasing, security


def apply(db, role, action, **fields):
    return backend.act(db, role, action, request_id=str(uuid4()), **fields)


def december_fish(db):
    plan = backend.dashboard(db, "indkoeb", month=12)["plan"]
    return next(item for item in plan["items"] if item["product_id"] == "V10001")


def test_one_batch_from_the_suggestion_to_the_customers_payment(db):
    fish = december_fish(db)
    assert (fish["target"], fish["stock"], fish["quantity"]) == (24, 4, 20)
    order = apply(db, "indkoeb", "buy", product_id="V10001", month=12, quantity=20)["id"]
    ordered = december_fish(db)
    assert (ordered["stock"], ordered["incoming"], ordered["quantity"]) == (4, 20, 0)
    shared = backend.detail(db, "lager", "V10001")["history"][0]["text"]
    assert "20 kasser" in shared and "24 kasser" not in shared
    a = apply(db, "modtagelse", "receive", purchase_id=order, quantity=18, lot="FISK-A", expires_on=fish["expires_on"])["id"]
    assert backend.detail(db, "modtagelse", order)["remaining"] == 2
    partial = december_fish(db)
    assert (partial["stock"], partial["incoming"], partial["quantity"]) == (22, 2, 0)
    with pytest.raises(backend.Problem) as outdated:
        apply(db, "indkoeb", "buy", product_id="V10001", month=12, quantity=20)
    assert outdated.value.status == 409
    assert backend.detail(db, "salg", "V10001")["available"] == 4
    apply(db, "lager", "place", lot_id=a, location="Køl C1", status="Klar til salg")
    sale = apply(db, "salg", "sell", customer_id="K28475", product_id="V10001", quantity=8)["id"]
    assert december_fish(db)["quantity"] == 0  # De otte er en del af månedens forventede salg.
    assert backend.detail(db, "salg", sale)["history"][0]["role"] == "salg"
    assert backend.detail(db, "salg", "V10001")["available"] == 14
    assert backend.detail(db, "lager", "V10001")["stock"] == 22
    with pytest.raises(backend.Problem, match="hele ordren"):
        apply(db, "oekonomi", "pay", order_id=sale)
    with pytest.raises(backend.Problem, match="salgsklart parti"):
        apply(db, "salg", "dispatch", order_id=sale, lot_id="P50000", quantity=8)
    apply(db, "salg", "dispatch", order_id=sale, lot_id=a, quantity=3)
    forecast = december_fish(db)
    assert (forecast["shipped"], forecast["reserved"], forecast["quantity"]) == (3, 5, 0)
    partial_order = backend.detail(db, "salg", sale)
    assert (partial_order["status"], partial_order["remaining"]) == ("Delvist udleveret", 5)
    unpaid = backend.detail(db, "oekonomi", partial_order["payment_id"])
    assert unpaid["status"] == "Ubetalt"
    with pytest.raises(backend.Problem, match="hele ordren") as early:
        apply(db, "oekonomi", "pay", order_id=sale)
    assert early.value.status == 409
    assert backend.detail(db, "oekonomi", unpaid["id"]) == unpaid
    assert backend.detail(db, "salg", sale) == partial_order
    apply(db, "salg", "dispatch", order_id=sale, lot_id=a, quantity=5)
    forecast = december_fish(db)
    assert (forecast["shipped"], forecast["quantity"]) == (8, 0)
    assert backend.detail(db, "lager", a)["quantity"] == 10
    assert backend.detail(db, "salg", "V10001")["available"] == 14
    payment = apply(db, "oekonomi", "pay", order_id=sale)
    assert payment["path"].startswith("/Betalinger/B")
    paid = backend.detail(db, "oekonomi", payment["id"])
    assert (paid["amount_ore"], paid["status"]) == (200000, "Betalt")
    assert paid["history"][0]["role"] == "oekonomi"
    apply(db, "oekonomi", "pay", order_id=sale)
    for card in (payment["id"], sale, "K28475"):
        history = backend.detail(db, "oekonomi", card)["history"]
        assert [entry["text"] for entry in history if entry["role"] == "oekonomi"] == [paid["history"][0]["text"]]
    # Kun de to faktiske udleveringer og placeringen følger modtagelsen på partiet.
    events = backend.detail(db, "lager", a)["history"]
    assert [event["role"] for event in events] == ["salg", "salg", "lager", "modtagelse"]
    assert all(sale not in event["text"] and "K28475" not in event["text"] for event in events)
    assert sale in {s["id"] for s in backend.detail(db, "salg", "K28475")["links"]}
    assert {s["id"] for s in backend.detail(db, "salg", sale)["links"]} >= {a, payment["id"], "K28475"}
    assert order in {s["id"] for s in backend.detail(db, "lager", a)["links"]}
    assert backend.metrics(db) == {"lagerkasser": 26, "aabne_koeb": 1, "aabne_salg": 0, "ubetalte_ordrer": 0}
    backend.initialize(db)
    assert backend.detail(db, "oekonomi", payment["id"])["paid_at"]


def test_shipments_reduce_only_the_matching_danish_month_and_product(db, monkeypatch):
    sale = apply(db, "salg", "sell", customer_id="K28475", product_id="V10001", quantity=4)["id"]
    for boxes in (1, 3):
        apply(db, "salg", "dispatch", order_id=sale, lot_id="P50001", quantity=boxes)
    with db.begin() as conn:
        # Samme kundeordre, to udleveringer på hver sin side af dansk nytår.
        conn.execute(text("""
            UPDATE mb_shipments SET created_at = CASE WHEN quantity = 1
                THEN TIMESTAMPTZ '2026-12-31 22:59:59+00' ELSE TIMESTAMPTZ '2026-12-31 23:00:00+00' END
            WHERE sale_id = 58330
        """))
    assert december_fish(db)["shipped"] == 1
    assert all(item["shipped"] == 0 for item in backend.purchase_plan(db, "indkoeb", 1)["items"])
    monkeypatch.setattr(purchasing, "today_dk", lambda: date(2027, 1, 1))
    january = backend.purchase_plan(db, "indkoeb", 1)
    assert {item["product_id"]: item["shipped"] for item in january["items"] if item["shipped"]} == {"V10001": 3}
    assert december_fish(db)["shipped"] == 0


def test_ai_c5_and_bi_agree_after_delivery_to_customer(db):
    purchase = apply(db, "indkoeb", "buy", product_id="V10001", month=12, quantity=20)["id"]
    lot = apply(db, "modtagelse", "receive", purchase_id=purchase, quantity=20,
                lot="FISK-02", expires_on="2027-01-23")["id"]
    apply(db, "lager", "place", lot_id=lot, location="Køl A2", status="Klar til salg")
    sale = apply(db, "salg", "sell", customer_id="K28475", product_id="V10001", quantity=22)["id"]
    apply(db, "salg", "dispatch", order_id=sale, lot_id=lot, quantity=20)
    apply(db, "salg", "dispatch", order_id=sale, lot_id="P50001", quantity=2)
    apply(db, "oekonomi", "pay", order_id=sale)
    fish = december_fish(db)
    assert (fish["target"], fish["shipped"], fish["stock"], fish["quantity"]) == (24, 22, 2, 0)
    with db.connect() as conn:
        assert conn.execute(text("""
            SELECT target, stock, quantity FROM mb_indkoeb_bi WHERE product_id = 'V10001'
        """)).one() == (24, 2, 0)
        line = c5.Line("C5-4711", 1, "V10001", "Nordhavn Fisk", 1, date(2026, 12, 24))
        with pytest.raises(backend.Problem, match="kun 0 kasser"):
            backend.c5_orders(conn, "indkoeb", [line])


def test_undated_or_late_deliveries_stay_visible_but_do_not_cover_sales(db):
    apply(db, "indkoeb", "buy", product_id="V10001", month=12, quantity=20)
    for delivery, expiry in [(date(2027, 3, 1), date(2027, 4, 1)), (date(2026, 12, 24), None)]:
        with db.begin() as conn:
            conn.execute(text("UPDATE mb_purchases SET delivery_date = :day, expires_on = :expiry WHERE id = 40002"),
                         {"day": delivery, "expiry": expiry})
        fish = december_fish(db)
        assert (fish["incoming"], fish["excluded"], fish["quantity"]) == (20, 20, 20)


def test_received_date_must_cover_sale_and_storage_must_match_product(db):
    fish = december_fish(db)
    order = apply(db, "indkoeb", "buy", product_id="V10001", month=12, quantity=20)["id"]
    sale = date.fromisoformat(fish["sale_date"])
    fields = {"purchase_id": order, "quantity": 20, "lot": "FISK-A"}
    for bad_date in ("", "2026-02-31", "20261231", "2000-01-01", (sale - timedelta(days=1)).isoformat()):
        with pytest.raises(backend.Problem):
            apply(db, "modtagelse", "receive", **fields, expires_on=bad_date)
    assert backend.detail(db, "modtagelse", order)["received"] == 0
    lot = apply(db, "modtagelse", "receive", **fields, expires_on=sale.isoformat())["id"]
    with pytest.raises(backend.Problem, match="plads"):
        apply(db, "lager", "place", lot_id=lot, location="Frost A1", status="Klar til salg")
    assert backend.detail(db, "salg", "V10001")["available"] == 4
    apply(db, "lager", "place", lot_id=lot, location="Køl A1", status="Klar til salg")
    assert backend.detail(db, "salg", "V10001")["available"] == 24


def test_payment_is_rolled_back_if_its_history_cannot_be_saved(db, monkeypatch):
    sale = apply(db, "salg", "sell", customer_id="K28475", product_id="V10001", quantity=4)["id"]
    apply(db, "salg", "dispatch", order_id=sale, lot_id="P50001", quantity=4)
    payment = backend.detail(db, "oekonomi", sale)["payment_id"]
    before = backend.detail(db, "oekonomi", payment)

    def fail_history(*args):
        raise RuntimeError("Historikken kunne ikke gemmes")

    monkeypatch.setattr(backend, "_record", fail_history)
    with pytest.raises(RuntimeError, match="Historikken"):
        apply(db, "oekonomi", "pay", order_id=sale)
    assert backend.detail(db, "oekonomi", payment) == before


def test_only_a_real_move_changes_location_history(db):
    def place(location, status="Klar til salg"):
        apply(db, "lager", "place", lot_id="P50001", location=location, status=status)
        return backend.detail(db, "lager", "P50001")

    original = place("Køl A3")
    assert place("køl a3") == original
    held = place("KØL a3", "Til kontrol")
    assert "Status ændret" in held["history"][0]["text"]
    assert "Flyttet" not in held["history"][0]["text"]
    moved = place("køl a4", "Til kontrol")
    assert moved["location"] == "Køl A4"
    assert "Flyttet fra Køl A3 til Køl A4." in moved["history"][0]["text"]
    assert moved["history"][1:] == held["history"]


def test_reservation_follows_the_product_when_the_first_lot_is_put_on_hold(db):
    fish = december_fish(db)
    purchase = apply(db, "indkoeb", "buy", product_id="V10001", month=12, quantity=20)["id"]
    lot = apply(db, "modtagelse", "receive", purchase_id=purchase, quantity=20,
                lot="FISK-02", expires_on=fish["expires_on"])["id"]
    apply(db, "lager", "place", lot_id=lot, location="Køl A3", status="Klar til salg")
    sale = apply(db, "salg", "sell", customer_id="K28475", product_id="V10001", quantity=4)["id"]
    assert backend.detail(db, "salg", sale)["next_lot_id"] == lot

    apply(db, "lager", "place", lot_id=lot, location="Køl A3", status="Til kontrol")
    with pytest.raises(backend.Problem, match="salgsklart parti"):
        apply(db, "salg", "dispatch", order_id=sale, lot_id=lot, quantity=4)
    product = backend.detail(db, "salg", "V10001")
    assert (product["stock"], product["reserved"], product["available"]) == (24, 4, 0)
    assert backend.detail(db, "salg", sale)["next_lot_id"] == "P50001"

    apply(db, "salg", "dispatch", order_id=sale, lot_id="P50001", quantity=4)
    product = backend.detail(db, "salg", "V10001")
    assert (product["stock"], product["reserved"]) == (20, 0)
    assert backend.detail(db, "lager", lot)["quantity"] == 20


def test_delayed_delivery_still_needs_all_the_planned_selling_days(db, monkeypatch):
    fish = december_fish(db)
    order = apply(db, "indkoeb", "buy", product_id="V10001", month=12, quantity=20)["id"]
    late = date.fromisoformat(fish["delivery_date"]) + timedelta(days=7)
    monkeypatch.setattr(purchasing, "today_dk", lambda: late)
    delivery = backend.detail(db, "modtagelse", order)
    assert delivery["required_until"] > fish["expires_on"]
    with pytest.raises(backend.Problem, match="Holdbarheden"):
        apply(db, "modtagelse", "receive", purchase_id=order, lot="FISK-A", quantity=20, expires_on=fish["expires_on"])


def test_fefo_uses_earliest_expiry_then_oldest_lot_and_splits_order(db):
    fish = december_fish(db)
    order = apply(db, "indkoeb", "buy", product_id="V10001", month=12, quantity=20)["id"]
    lots = []
    for label, expiry in [("A", fish["expires_on"]), ("B", fish["sale_date"]), ("C", fish["sale_date"])]:
        lot = apply(db, "modtagelse", "receive", purchase_id=order, lot=label, quantity=5, expires_on=expiry)["id"]
        apply(db, "lager", "place", lot_id=lot, location="Køl A1", status="Klar til salg")
        lots.append(lot)
    a, b, c = lots
    sale = apply(db, "salg", "sell", customer_id="K28475", product_id="V10001", quantity=8)["id"]
    for wrong in (a, c):
        with pytest.raises(backend.Problem, match="tidligst"):
            apply(db, "salg", "dispatch", order_id=sale, lot_id=wrong, quantity=1)
    for lot, boxes in [(b, 5), (c, 3)]:
        card = backend.detail(db, "salg", sale)
        assert (card["next_lot_id"], card["next_lot_quantity"]) == (lot, boxes)
        apply(db, "salg", "dispatch", order_id=sale, lot_id=lot, quantity=boxes)
    assert backend.detail(db, "salg", sale)["next_lot"] is None


def test_old_lot_needs_label_once_and_expiry_is_checked_again_at_dispatch(db, monkeypatch):
    with db.begin() as conn:
        conn.execute(text("ALTER TABLE mb_lots DROP COLUMN expires_on"))
    backend.initialize(db)
    assert december_fish(db)["held"] == 4
    fields = {"lot_id": "P50001", "location": "Køl A1", "status": "Klar til salg"}
    with pytest.raises(backend.Problem, match="gyldig"):
        apply(db, "lager", "place", **fields)
    today = purchasing.today_dk()
    apply(db, "lager", "place", **fields, expires_on=today.isoformat())
    with pytest.raises(backend.Problem, match="ændre"):
        apply(db, "lager", "place", **fields, expires_on=(today + timedelta(days=5)).isoformat())
    sale = apply(db, "salg", "sell", customer_id="K28475", product_id="V10001", quantity=1)["id"]
    monkeypatch.setattr(purchasing, "today_dk", lambda: today + timedelta(days=1))
    assert backend.detail(db, "salg", "V10001")["available"] == 0
    assert backend.detail(db, "salg", sale)["next_lot"] is None
    with pytest.raises(backend.Problem, match="salgsklart"):
        apply(db, "salg", "dispatch", order_id=sale, lot_id="P50001", quantity=1)


def test_new_customer_direct_addresses_and_visible_search_results(db):
    new = apply(db, "salg", "customer", name="  Testkøkkenet  ")
    assert new["id"] == "K28476" and new["path"] == "/Kunder/K28476"
    assert backend.detail(db, "salg", new["id"])["history"][0]["kind"] == "event"
    assert backend.search(db, "salg", "testkøkk")[0]["title"] == "Testkøkkenet"
    assert backend.search(db, "salg", "/Kunder/K28475")[0]["id"] == "K28475"
    assert {item["id"] for item in backend.detail(db, "salg", "K28475")["links"]} == {"O58329"}
    assert "B60001" in {item["id"] for item in backend.detail(db, "salg", "O58329")["links"]}
    assert backend.search(db, "lager", "K28475") == []
    with pytest.raises(backend.Problem) as denied:
        backend.detail(db, "lager", "B60001")
    assert denied.value.status == 403
    assert "price_ore" not in backend.detail(db, "modtagelse", "V10001")


def test_only_the_five_designated_roles_can_act(db):
    owners = {"buy": "indkoeb", "receive": "modtagelse", "place": "lager",
              "customer": "salg", "sell": "salg", "dispatch": "salg", "pay": "oekonomi"}
    assert set(owners.values()) == set(security.ROLES)
    for action, owner in owners.items():
        for other in (set(security.ROLES) | {"guest"}) - {owner}:
            with pytest.raises(backend.Problem) as denied:
                apply(db, other, action)
            assert denied.value.status == 403


def test_two_checks_cannot_order_or_sell_the_same_boxes_twice(db):
    go = Barrier(2, timeout=10)

    def call(role, action, fields):
        go.wait()
        try:
            return apply(db, role, action, **fields)["id"]
        except backend.Problem as exc:
            return exc.status

    for role, action, fields in [
        ("indkoeb", "buy", {"product_id": "V10001", "month": 12, "quantity": 20}),
        ("salg", "sell", {"product_id": "V10001", "customer_id": "K28475", "quantity": 4}),
    ]:
        with ThreadPoolExecutor(max_workers=2) as pool:
            attempts = [pool.submit(call, role, action, fields) for _ in range(2)]
            outcomes = [attempt.result() for attempt in attempts]
        assert len([v for v in outcomes if isinstance(v, str)]) == 1
        assert outcomes.count(409) == 1


def test_receipt_replay_and_new_dellevering_of_same_supplier_lot(db):
    buy = apply(db, "indkoeb", "buy", product_id="V10001", month=12, quantity=20)["id"]
    fields = {"purchase_id": buy, "quantity": 18, "lot": "FISK-A", "expires_on": december_fish(db)["expires_on"]}
    key = str(uuid4())
    first = backend.act(db, "modtagelse", "receive", request_id=key, **fields)
    assert backend.act(db, "modtagelse", "receive", request_id=key, **fields) == first
    with pytest.raises(backend.Problem, match="andre oplysninger"):
        backend.act(db, "modtagelse", "receive", request_id=key, **(fields | {"quantity": 2}))
    with pytest.raises(backend.Problem, match="kun 2"):
        apply(db, "modtagelse", "receive", **(fields | {"quantity": 3}))
    events = backend.detail(db, "indkoeb", buy)["history"]
    assert [event["role"] for event in events] == ["modtagelse", "indkoeb"]
    assert all(event["kind"] == "event" for event in events)
    assert backend.detail(db, "lager", "V10001")["history"][0]["role"] == "modtagelse"
    apply(db, "lager", "place", lot_id=first["id"], location="Køl A3", status="Til kontrol")
    assert december_fish(db)["quantity"] == 18
    second = apply(db, "modtagelse", "receive", **(fields | {"quantity": 2}))
    assert second["id"] != first["id"]
    assert backend.detail(db, "lager", second["id"])["status"] == "Modtaget"
    assert backend.detail(db, "salg", "V10001")["available"] == 4
    assert backend.detail(db, "modtagelse", buy)["remaining"] == 0


def test_session_and_csrf_are_bound_to_the_login(monkeypatch):
    monkeypatch.setenv("MBFOOD_SESSION_KEY", uuid4().hex)
    password = uuid4().hex
    monkeypatch.setenv("MBFOOD_PASSWORD_LAGER", password)
    assert security.authenticate("lager", password)
    assert not security.authenticate("salg", password)
    first, second = security.new_session("lager"), security.new_session("salg")
    session = security.read_session(first)
    assert session[0] == "lager" and security.valid_csrf(session, session[1])
    assert not security.valid_csrf(security.read_session(second), session[1])
    assert security.read_session(first.replace("lager", "salg")) is None
    monkeypatch.setattr(security.time, "time", lambda: int(first.split(".")[1]))
    assert security.read_session(first) is None


def test_notes_stay_on_each_card_after_restart(db):
    cards = {"I40001": "indkoeb", "V10001": "modtagelse", "P50001": "lager",
             "K28475": "salg", "O58329": "salg", "B60001": "oekonomi"}
    before = backend.metrics(db)
    for card, role in cards.items():
        apply(db, role, "note", card_id=card, text=f"  Besked om {card}\nFølg op i morgen.  ")
    backend.initialize(db)
    for card, role in cards.items():
        history = backend.detail(db, role, card)["history"]
        note, = [entry for entry in history if entry["kind"] == "note"]
        assert note["text"] == f"Besked om {card}\nFølg op i morgen."
        assert note["role"] == role and note["created_at"].utcoffset() is not None
    assert backend.metrics(db) == before


def test_note_requires_a_real_card_and_valid_text(db):
    apply(db, "salg", "note", card_id="K28475", text="a" * 1000)
    for card, message, status in [
        ("K28475", "  \n ", 422), ("K28475", "a" * 1001, 422),
        ("K28475", "før\x00efter", 422), ("K99999", "Ukendt kunde", 404),
    ]:
        with pytest.raises(backend.Problem) as rejected:
            apply(db, "salg", "note", card_id=card, text=message)
        assert rejected.value.status == status
    notes = backend.detail(db, "oekonomi", "K28475")["history"]
    assert [entry["text"] for entry in notes if entry["kind"] == "note"] == ["a" * 1000]


def test_older_notes_are_reachable_even_if_another_role_writes_between_pages(db):
    for number in range(21):
        apply(db, "salg", "note", card_id="K28475", text=f"Besked {number}")
    first = backend.detail(db, "oekonomi", "K28475")
    assert len(first["history"]) == 20
    assert first["history"][0]["text"] == "Besked 20"
    apply(db, "oekonomi", "note", card_id="K28475", text="Ny besked")
    last = backend.detail(db, "oekonomi", "K28475", before=first["older"])
    assert [entry["text"] for entry in last["history"]] == ["Besked 0"]
    assert last["older"] is None


def test_swagger_describes_and_accepts_all_examples(client, monkeypatch):
    from app.api_inputs import action_examples

    examples = action_examples(purchasing.today_dk())

    schema = client.get("/openapi.json").json()
    endpoint = schema["paths"]["/api/handlinger/{handling}"]["post"]
    assert endpoint["security"] == [{"HTTPBasic": []}]
    assert set(endpoint["parameters"][0]["schema"]["enum"]) == set(examples)
    assert set(examples) == set(backend.WRITE) | {"note"}
    body = endpoint["requestBody"]["content"]["application/json"]
    assert body["examples"] == examples
    assert schema["components"]["schemas"]["ActionBody"]["properties"]["request_id"]["format"] == "uuid"
    for action, example in examples.items():
        role = "salg" if action in ("note", "request") else backend.WRITE[action]
        password = uuid4().hex
        monkeypatch.setenv("MBFOOD_PASSWORD_" + role.upper(), password)
        response = client.post("/api/handlinger/" + action, auth=(role, password), json=example["value"])
        assert response.status_code == 200, action
