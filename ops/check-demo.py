"""GitHubs gennemspilning med en frisk demo på runnerens lokale porte."""
import base64
import json
import os
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from uuid import uuid4


class LocalRequests(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


http = build_opener(ProxyHandler({}), LocalRequests())
settings = dict(line.split("=", 1) for line in Path(".env.platform").read_text().splitlines() if "=" in line)
web = "http://127.0.0.1:" + os.getenv("MBFOOD_PORT", "8200")
grafana = "http://127.0.0.1:" + os.getenv("MBFOOD_GRAFANA_PORT", "3200")


def request(url, data=None, user=None, password=None):
    headers = {"Content-Type": "application/json"}
    if user:
        credentials = base64.b64encode(f"{user}:{password}".encode()).decode("ascii")
        headers["Authorization"] = "Basic " + credentials
    req = Request(url, data=json.dumps(data).encode() if data is not None else None, headers=headers)
    with http.open(req, timeout=8) as response:
        return response.read()


def api(role, path, data=None):
    return json.loads(request(web + path, data, role, settings["MBFOOD_PASSWORD_" + role.upper()]))


def act(role, name, **fields):
    body = {"request_id": str(uuid4()), "fields": fields}
    return api(role, "/api/handlinger/" + name, body)["id"]


def denied(call, status):
    try:
        call()
    except HTTPError as exc:
        assert exc.code == status, f"Forventede afvist adgang (HTTP {status}), fik {exc.code}."
        return
    raise AssertionError("Denne handling skulle kræve anden adgang.")


def grafana_api(path):
    return json.loads(request(grafana + path, user="admin", password=settings["MBFOOD_GRAFANA_PASSWORD"]))


def check_monitor(expected_stock):
    dashboard = grafana_api("/api/dashboards/uid/mbfood-lager")["dashboard"]
    assert dashboard["title"] == "Lager og drift" and len(dashboard["panels"]) == 6
    stock_query = quote("sum(mbfood_lagerkasser)")
    path = "/api/datasources/proxy/uid/mbfood-prom/api/v1/query?query=" + stock_query
    deadline = time.monotonic() + 80
    while time.monotonic() < deadline:
        try:
            rows = grafana_api(path)["data"]["result"]
            if rows and int(float(rows[0]["value"][1])) == expected_stock:
                return
        except (HTTPError, URLError):
            pass
        time.sleep(2)
    raise RuntimeError(f"Grafana fik ikke målingen på {expected_stock} kasser fra Prometheus.")


def main():
    assert "Swagger UI" in request(web + "/docs").decode()
    assert "/api/soeg" in json.loads(request(web + "/openapi.json"))["paths"]
    denied(lambda: request(web + "/metrics"), 403)
    denied(lambda: request(grafana + "/api/dashboards/uid/mbfood-lager"), 401)
    denied(lambda: act("lager", "buy", product_id="V10001"), 403)
    order = act("indkoeb", "buy", product_id="V10001")
    batch = act("modtagelse", "receive", purchase_id=order, quantity=20, lot="PRØVE-FISK")
    act("lager", "place", lot_id=batch, location="Køl C1", status="Klar til salg")
    sale = act("salg", "sell", customer_id="K28475", product_id="V10001", quantity=6)
    act("salg", "dispatch", order_id=sale, lot_id=batch, quantity=6)
    payment = act("oekonomi", "pay", order_id=sale)
    customer = api("salg", "/api/kort/K28475")
    assert sale in {item["id"] for item in customer["links"]}
    assert payment in {item["id"] for item in api("salg", "/api/kort/" + sale)["links"]}
    receipt = api("oekonomi", "/api/kort/" + payment)
    assert (receipt["status"], receipt["amount_ore"]) == ("Betalt", 150000)
    assert api("lager", "/api/kort/" + batch)["quantity"] == 14
    assert api("lager", "/api/kort/V10001")["stock"] == 18
    check_monitor(expected_stock=30)
    print(f"{order}: 20 modtaget. {sale}: 6 udleveret. {payment}: 1.500 kr. betalt. Grafana viser 30 kasser på hele lageret.")


if __name__ == "__main__":
    main()
