"""Afprøv medarbejdernes formularer og følg de rigtige links mellem kortene."""
from html.parser import HTMLParser
from uuid import uuid4

from app import backend


class Forms(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.values = {}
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
            self.action = None


def login(client, role, page="/"):
    form = Forms(client.get("/login", params={"next": page}).text).values["/login"]
    result = client.post("/login", data=form | {"role": role, "password": "for-test-only"})
    assert result.status_code == 200 and result.url.path == page
    return result


def act(client, page, action, **values):
    path = "/arbejde/" + action
    form = Forms(page.text).values[path]
    result = client.post(path, data=form | values)
    assert result.status_code == 200
    return result


def test_five_logins_share_a_purchase_lot_sale_and_payment(client, db, monkeypatch):
    for role in backend.ROLES:
        monkeypatch.setenv("MBFOOD_PASSWORD_" + role.upper(), "for-test-only")

    home = login(client, "indkoeb")
    assert "Simuleret forslag" in home.text and "20 kasser" in home.text
    bought = act(client, home, "buy", product_id="V10001")
    receipt = login(client, "modtagelse", bought.url.path)
    lot = act(client, receipt, "receive", quantity="20", lot="FISK-DEMO")
    stock = login(client, "lager", lot.url.path)
    act(client, stock, "place", location="Køl A3", status="Klar til salg")
    assert client.get("/Kunder/K28475").status_code == 403
    customer = login(client, "salg", "/Kunder/K28475")
    assert '/Ordre/O58329' in customer.text
    sale = act(client, customer, "sell", product_id="V10001", quantity="6")
    dispatched = act(client, sale, "dispatch", lot_id=lot.url.path.split("/")[-1], quantity="6")
    assert "Udleveret" in dispatched.text
    order = backend.detail(db, "salg", sale.url.path.split("/")[-1])
    pay_url = "/Betalinger/" + order["payment_id"]
    assert pay_url in dispatched.text
    assert sale.url.path in client.get("/Soeg?q=" + order["id"]).text
    pay = login(client, "oekonomi", pay_url)
    paid = act(client, pay, "pay")
    assert "Betalt" in paid.text and sale.url.path in paid.text
    assert backend.detail(db, "oekonomi", order["payment_id"])["amount_ore"] == 150000
    assert backend.detail(db, "lager", "V10001")["stock"] == 18
    assert backend.detail(db, "lager", lot.url.path.split("/")[-1])["quantity"] == 14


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
