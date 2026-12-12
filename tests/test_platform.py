from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest

from app import backend, security


def apply(db, role, action, **fields):
    return backend.act(db, role, action, request_id=str(uuid4()), **fields)


def test_one_batch_from_the_suggestion_to_the_customers_payment(db):
    suggestion = backend.dashboard(db, "indkoeb")["suggestion"]
    assert (suggestion["product_id"], suggestion["stock"], suggestion["quantity"]) == ("V10001", 4, 20)
    order = apply(db, "indkoeb", "buy", product_id="V10001")["id"]
    assert backend.dashboard(db, "indkoeb")["suggestion"]["incoming"] == 20
    a = apply(db, "modtagelse", "receive", purchase_id=order, quantity=18, lot="FISK-A")["id"]
    assert backend.detail(db, "modtagelse", order)["remaining"] == 2
    assert backend.detail(db, "salg", "V10001")["available"] == 4
    apply(db, "lager", "place", lot_id=a, location="Køl C1", status="Klar til salg")
    sale = apply(db, "salg", "sell", customer_id="K28475", product_id="V10001", quantity=8)["id"]
    assert backend.detail(db, "salg", "V10001")["available"] == 14
    assert backend.detail(db, "lager", "V10001")["stock"] == 22
    with pytest.raises(backend.Problem, match="hele ordren"):
        apply(db, "oekonomi", "pay", order_id=sale)
    with pytest.raises(backend.Problem, match="salgsklart parti"):
        apply(db, "salg", "dispatch", order_id=sale, lot_id="P50000", quantity=8)
    apply(db, "salg", "dispatch", order_id=sale, lot_id=a, quantity=3)
    assert backend.detail(db, "salg", sale)["status"] == "Delvist udleveret"
    apply(db, "salg", "dispatch", order_id=sale, lot_id=a, quantity=5)
    assert backend.detail(db, "lager", a)["quantity"] == 10
    assert backend.detail(db, "salg", "V10001")["available"] == 14
    payment = apply(db, "oekonomi", "pay", order_id=sale)
    assert payment["path"].startswith("/Betalinger/B")
    paid = backend.detail(db, "oekonomi", payment["id"])
    assert (paid["amount_ore"], paid["status"]) == (200000, "Betalt")
    assert sale in {s["id"] for s in backend.detail(db, "salg", "K28475")["links"]}
    assert {s["id"] for s in backend.detail(db, "salg", sale)["links"]} >= {a, payment["id"], "K28475"}
    assert order in {s["id"] for s in backend.detail(db, "lager", a)["links"]}
    assert backend.metrics(db) == {"lagerkasser": 26, "aabne_koeb": 1, "aabne_salg": 0, "ubetalte_ordrer": 0}
    backend.initialize(db)
    assert backend.detail(db, "oekonomi", payment["id"])["paid_at"]


def test_new_customer_direct_addresses_and_visible_search_results(db):
    new = apply(db, "salg", "customer", name="  Testkøkkenet  ")
    assert new["id"] == "K28476" and new["path"] == "/Kunder/K28476"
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
        ("indkoeb", "buy", {"product_id": "V10001"}),
        ("salg", "sell", {"product_id": "V10001", "customer_id": "K28475", "quantity": 4}),
    ]:
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(lambda _: call(role, action, fields), range(2)))
        assert len([v for v in outcomes if isinstance(v, str)]) == 1
        assert outcomes.count(409) == 1


def test_receipt_replay_and_new_dellevering_of_same_supplier_lot(db):
    buy = apply(db, "indkoeb", "buy", product_id="V10001")["id"]
    fields = {"purchase_id": buy, "quantity": 18, "lot": "FISK-A"}
    key = str(uuid4())
    first = backend.act(db, "modtagelse", "receive", request_id=key, **fields)
    assert backend.act(db, "modtagelse", "receive", request_id=key, **fields) == first
    with pytest.raises(backend.Problem, match="andre oplysninger"):
        backend.act(db, "modtagelse", "receive", request_id=key, **(fields | {"quantity": 2}))
    with pytest.raises(backend.Problem, match="kun 2"):
        apply(db, "modtagelse", "receive", **(fields | {"quantity": 3}))
    apply(db, "lager", "place", lot_id=first["id"], location="Køl A3", status="Til kontrol")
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


def test_swagger_describes_and_accepts_all_seven_examples(client, monkeypatch):
    from app.api_inputs import ACTION_EXAMPLES

    schema = client.get("/openapi.json").json()
    endpoint = schema["paths"]["/api/handlinger/{handling}"]["post"]
    assert endpoint["security"] == [{"HTTPBasic": []}]
    assert set(endpoint["parameters"][0]["schema"]["enum"]) == set(backend.WRITE)
    body = endpoint["requestBody"]["content"]["application/json"]
    assert body["examples"] == ACTION_EXAMPLES
    assert schema["components"]["schemas"]["ActionBody"]["properties"]["request_id"]["format"] == "uuid"
    for action, example in ACTION_EXAMPLES.items():
        role = backend.WRITE[action]
        password = uuid4().hex
        monkeypatch.setenv("MBFOOD_PASSWORD_" + role.upper(), password)
        response = client.post("/api/handlinger/" + action, auth=(role, password), json=example["value"])
        assert response.status_code == 200, action
