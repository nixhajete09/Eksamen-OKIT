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


def check_purchasing(*, boxes, first, on_hand, incoming):
    """Prøv selve dashboardets SQL gennem indkøberens login, også efter købet."""
    def buyer(path, data=None):
        return json.loads(request(grafana + path, data, "indkoeb", settings["MBFOOD_BI_PASSWORD"]))

    def query(target):
        data = {"queries": [target], "from": "now-1h", "to": "now"}
        result = buyer("/api/ds/query", data)["results"]["A"]
        assert not result.get("error")
        return result["frames"][0]["data"]["values"]

    orgs = buyer("/api/user/orgs")
    assert [org["role"] for org in orgs] == ["Viewer"]
    assert not buyer("/api/user")["isGrafanaAdmin"]
    assert [source["uid"] for source in buyer("/api/datasources")] == ["bi-indkoeb"]
    namespace = f'org-{orgs[0]["orgId"]}'
    path = f"/apis/dashboard.grafana.app/v1/namespaces/{namespace}/dashboards/bi-december"
    denied(lambda: request(grafana + path), 401)
    dashboard = buyer(path)["spec"]
    targets = [panel["targets"][0] for panel in dashboard["panels"]]
    grants = query(dict(targets[0], rawSql="""
        SELECT relname::text AS navn,
               has_any_column_privilege(oid, 'SELECT') AS kan_læse,
               has_any_column_privilege(oid, 'INSERT, UPDATE, REFERENCES')
               OR has_table_privilege(oid, 'DELETE, TRUNCATE, TRIGGER') AS kan_ændre
        FROM pg_class WHERE relnamespace = 'public'::regnamespace AND relkind IN ('r', 'p', 'v', 'm', 'f')
    """))
    assert [name for name, allowed in zip(grants[0], grants[1]) if allowed] == ["mb_indkoeb_bi"]
    assert not any(grants[2])
    priority, total, comparison, stock = [query(target) for target in targets]
    assert priority[0][0] == first and int(total[0][0]) == boxes
    assert ("Fiskefilet" in priority[0]) == (on_hand + incoming < 24)
    assert len(comparison[0]) == 4 and comparison[2][comparison[0].index("Fiskefilet")] == 24
    fish = stock[0].index("Fiskefilet")
    assert (stock[1][fish], stock[2][fish]) == (on_hand, incoming)
    print(f"Indkøb i Grafana: {boxes} kasser at bestille. {first} står først.")


def check_monitor(expected_stock):
    alarm = grafana_api("/api/v1/provisioning/alert-rules/mbfood-kontakt")
    assert not alarm["isPaused"] and alarm["for"] == "1m"
    assert alarm["notification_settings"]["receiver"] == "MB FOOD drift"
    dashboards = {
        "mbfood-lager": ("Lager og handel", "/d/mbfood-drift/platformens-drift", {
            "Kasser på lager": expected_stock, "Åbne indkøbsordrer": 0,
            "Åbne salgsordrer": 0, "Ubetalte ordrer": 0,
        }),
        "mbfood-drift": ("Platformens drift", "/d/mbfood-lager/lager-og-handel", {
            "Kan lagerplatformen svare?": 1, "Serverfejl de sidste 15 minutter": 0,
        }),
    }
    queries = []
    for uid, (title, other_dashboard, expected) in dashboards.items():
        path = "/api/dashboards/uid/" + uid
        denied(lambda path=path: request(grafana + path), 401)
        dashboard = grafana_api(path)["dashboard"]
        assert dashboard["title"] == title and len(dashboard["panels"]) == len(expected)
        assert any(link["url"] == other_dashboard for link in dashboard["links"])
        for panel in dashboard["panels"]:
            if uid == "mbfood-drift":
                states = panel["fieldConfig"]["defaults"]["mappings"][0]["options"]
                assert states["-1"]["text"] == "Ingen data"
                if panel["title"] == "Kan lagerplatformen svare?":
                    assert states["0"]["color"] == states["2"]["color"] == "red"
                    assert states["1"]["color"] == "green"
            expression = panel["targets"][0]["expr"]
            queries.append((expected[panel["title"]], quote(expression)))

    # Serverfejl over tid kræver to målinger fra Prometheus. Vent også på den sidste handel.
    deadline = time.monotonic() + 80
    while time.monotonic() < deadline:
        actual = []
        try:
            for _, query in queries:
                result = grafana_api("/api/datasources/proxy/uid/mbfood-prom/api/v1/query?query=" + query)
                rows = result["data"]["result"]
                actual.append(float(rows[0]["value"][1]) if rows else None)
            if actual == [value for value, _ in queries]:
                return
        except (HTTPError, URLError):
            pass
        time.sleep(2)
    raise RuntimeError("Grafana fik ikke de forventede seks lager- og driftstal.")


def main():
    assert "Swagger UI" in request(web + "/docs").decode()
    assert "/api/soeg" in json.loads(request(web + "/openapi.json"))["paths"]
    denied(lambda: request(web + "/metrics"), 403)
    denied(lambda: api("lager", "/api/indkoebsforslag"), 403)
    denied(lambda: act("lager", "buy", product_id="V10001", month=12, quantity=20), 403)

    def forecast(month):
        plan = api("indkoeb", f"/api/indkoebsforslag?maaned={month}")
        return {p["product_id"]: p for p in plan["items"]}

    november, december = forecast(11), forecast(12)
    for code in ("V10003", "V10004"):
        assert december[code]["target"] > november[code]["target"]
    assert december["V10001"]["quantity"] == 20
    check_purchasing(boxes=159, first="Fiskefilet", on_hand=4, incoming=0)
    order = act("indkoeb", "buy", product_id="V10001", month=12, quantity=20)
    assert forecast(12)["V10001"]["quantity"] == 0
    check_purchasing(boxes=139, first="Svinekam", on_hand=4, incoming=20)
    expiry = api("modtagelse", "/api/kort/" + order)["expires_on"]
    denied(lambda: act("modtagelse", "receive", purchase_id=order, quantity=20,
                       lot="UDLØBET", expires_on="2000-01-01"), 409)
    batch = act("modtagelse", "receive", purchase_id=order, quantity=20, lot="PRØVE-FISK", expires_on=expiry)
    note = "Alle 20 kasser er talt ved rampen."
    act("modtagelse", "note", card_id=order, text=note)
    history = api("indkoeb", "/api/kort/" + order)["history"]
    assert history[0]["text"] == note and history[0]["role"] == "modtagelse"
    assert history[1]["kind"] == "event"
    denied(lambda: api("oekonomi", "/api/kort/" + order), 403)
    denied(lambda: act("lager", "place", lot_id=batch, location="Frost C1", status="Klar til salg"), 422)
    act("lager", "place", lot_id=batch, location="Køl C1", status="Klar til salg")
    sale = act("salg", "sell", customer_id="K28475", product_id="V10001", quantity=6)
    assert api("salg", "/api/kort/" + sale)["next_lot_id"] == batch
    denied(lambda: act("salg", "dispatch", order_id=sale, lot_id="P50001", quantity=1), 409)
    act("salg", "dispatch", order_id=sale, lot_id=batch, quantity=6)
    payment = act("oekonomi", "pay", order_id=sale)
    customer = api("salg", "/api/kort/K28475")
    assert sale in {item["id"] for item in customer["links"]}
    assert payment in {item["id"] for item in api("salg", "/api/kort/" + sale)["links"]}
    receipt = api("oekonomi", "/api/kort/" + payment)
    assert (receipt["status"], receipt["amount_ore"]) == ("Betalt", 150000)
    assert api("lager", "/api/kort/" + batch)["quantity"] == 14
    assert api("lager", "/api/kort/V10001")["stock"] == 18
    check_purchasing(boxes=145, first="Fiskefilet", on_hand=18, incoming=0)
    check_monitor(expected_stock=30)
    print(f"{order}: 20 modtaget. {sale}: 6 udleveret. {payment}: 1.500 kr. betalt. Grafana viser 30 kasser på hele lageret.")


if __name__ == "__main__":
    main()
