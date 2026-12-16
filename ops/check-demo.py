"""GitHubs gennemspilning med en frisk demo på runnerens lokale porte."""
import base64
import json
import os
import time
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from uuid import uuid4
from zoneinfo import ZoneInfo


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


def check_purchasing(year, items, *, boxes, first):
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
    assert [page["uid"] for page in buyer("/api/search?type=dash-db")] == ["bi-december"]
    denied(lambda: buyer("/api/dashboards/uid/mbfood-drift"), 404)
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
    purchases = {p["product"]: p["quantity"] for p in items.values() if p["can_buy"]}
    assert priority[0][0] == first
    assert dict(zip(priority[0], priority[1], strict=True)) == purchases
    assert int(total[0][0]) == sum(purchases.values()) == boxes
    assert len(comparison[0]) == len(stock[0]) == len(items) == 4
    for item in items.values():
        row = comparison[0].index(f'{item["product"]} · {year}')
        assert comparison[1][row] == item["history"][-1]
        assert comparison[2][row] == item["target"]
        row = stock[0].index(item["product"])
        assert (stock[1][row], stock[2][row]) == (item["stock"], item["incoming"])
        assert stock[3][row] == item["unconfirmed"]
    print(f"December {year} i Grafana: {boxes} kasser at bestille. {first} står først.")


def check_monitor(expected_stock):
    alarm = grafana_api("/api/v1/provisioning/alert-rules/mbfood-kontakt")
    assert not alarm["isPaused"] and alarm["for"] == "1m"
    assert alarm["notification_settings"]["receiver"] == "MB FOOD drift"
    assert alarm["annotations"]["__dashboardUid__"] == "mbfood-drift"
    assert "mbfood_database_up" in alarm["data"][0]["model"]["expr"]
    dashboards = {
        "mbfood-lager": ("Lager og handel", "/d/mbfood-drift/platformens-drift", {
            "Kasser på lager": expected_stock, "Åbne indkøbsordrer": 0,
            "Åbne salgsordrer": 0, "Ubetalte ordrer": 0,
        }),
        "mbfood-drift": ("Platformens drift", "/d/mbfood-lager/lager-og-handel", {
            "Kan MBflow svare?": 1, "Kan appen læse databasen?": 1,
            "Gns. svartid · 5 min.": None, "Serverfejl de sidste 15 minutter": 0,
            "Aktivitet i MBflow": None, "Driftsalarm": None, "Hvornår var der kontakt?": 1,
        }),
    }
    queries = []
    for uid, (title, other_dashboard, expected) in dashboards.items():
        path = "/api/dashboards/uid/" + uid
        denied(lambda path=path: request(grafana + path), 401)
        dashboard = grafana_api(path)["dashboard"]
        assert dashboard["title"] == title
        assert {panel["title"] for panel in dashboard["panels"]} == set(expected)
        assert any(link["url"] == other_dashboard for link in dashboard["links"])
        for panel in dashboard["panels"]:
            name = panel["title"]
            if name == "Driftsalarm":
                assert panel["type"] == "alertlist" and panel["options"]["dashboardAlerts"]
                continue
            if name == "Hvornår var der kontakt?":
                assert panel["type"] == "state-timeline"
                assert [t["legendFormat"] for t in panel["targets"]] == ["MBflow", "Database"]
            if name == "Kan MBflow svare?":
                states = panel["fieldConfig"]["defaults"]["mappings"][0]["options"]
                assert states["0"]["color"] == "red" and states["1"]["color"] == "green"
            for target in panel["targets"]:
                queries.append((name, expected[name], quote(target["expr"])))

    # Giv Prometheus tid til at se handlen og måle en ny forespørgsel i appen.
    deadline = time.monotonic() + 80
    missing = []
    while time.monotonic() < deadline:
        request(web + "/login")
        missing = []
        try:
            for name, value, query in queries:
                result = grafana_api("/api/datasources/proxy/uid/mbfood-prom/api/v1/query?query=" + query)
                rows = result["data"]["result"]
                actual = float(rows[0]["value"][1]) if rows else None
                # Svartid og aktivitet varierer. Vi forventer trafik under prøven.
                matches = actual is not None and actual > 0 if value is None else actual == value
                if not matches:
                    missing.append(name)
            if not missing:
                return
        except (HTTPError, URLError):
            missing.append("Grafana eller Prometheus")
        time.sleep(2)
    raise RuntimeError("Tjek målingerne i Grafana for " + ", ".join(missing))


def main():
    assert "Swagger UI" in request(web + "/docs").decode()
    assert "/api/soeg" in json.loads(request(web + "/openapi.json"))["paths"]
    denied(lambda: request(web + "/metrics"), 403)
    denied(lambda: api("lager", "/api/indkoebsforslag"), 403)

    def forecast(month):
        plan = api("indkoeb", f"/api/indkoebsforslag?maaned={month}")
        assert plan["month"] == month
        return plan["year"], {p["product_id"]: p for p in plan["items"]}

    _, november = forecast(11)
    year, december = forecast(12)
    for code, product in (("V10005", "Oksekød (halal)"), ("V10006", "Kylling (halal)")):
        assert december[code]["product"] == product and december[code]["supplier"] == "Engdal Halal"
        assert december[code]["target"] > november[code]["target"]

    # På den friske database holder de fire fiskekasser til december.
    fish = december["V10001"]
    quantity = fish["quantity"]
    assert fish["stock"] == 4 and quantity == fish["target"] - fish["stock"] > 0
    total = sum(p["quantity"] for p in december.values() if p["can_buy"])
    initial_stock = sum(p["stock"] for p in december.values())
    check_purchasing(year, december, boxes=total, first="Fiskefilet")
    proposal = {"product_id": "V10001", "month": 12, "quantity": quantity}
    denied(lambda: act("lager", "buy", year=year, **proposal), 403)
    denied(lambda: act("indkoeb", "buy", year=year - 1, **proposal), 409)
    order = act("indkoeb", "buy", year=year, **proposal)
    order_year, ordered = forecast(12)
    assert order_year == year and ordered["V10001"]["quantity"] == 0
    assert ordered["V10001"]["incoming"] == quantity and ordered["V10001"]["stock"] == fish["stock"]
    check_purchasing(year, ordered, boxes=total - quantity, first="Oksekød (halal)")
    purchase = api("modtagelse", "/api/kort/" + order)
    assert f"december {year}" in purchase["history"][0]["text"]
    assert purchase["ordered"] == quantity and purchase["expires_on"] == fish["expires_on"]
    denied(lambda: act("modtagelse", "receive", purchase_id=order, quantity=quantity,
                       lot="UDLØBET", expires_on="2000-01-01"), 409)
    batch = act("modtagelse", "receive", purchase_id=order, quantity=quantity,
                lot="PRØVE-FISK", expires_on=purchase["expires_on"])
    note = f"Alle {quantity} kasser er talt ved rampen."
    act("modtagelse", "note", card_id=order, text=note)
    history = api("indkoeb", "/api/kort/" + order)["history"]
    assert history[0]["text"] == note and history[0]["role"] == "modtagelse"
    assert history[1]["kind"] == "event"
    denied(lambda: api("oekonomi", "/api/kort/" + order), 403)
    denied(lambda: act("lager", "place", lot_id=batch, location="Frost C1", status="Klar til salg"), 422)
    act("lager", "place", lot_id=batch, location="Køl C1", status="Klar til salg")
    sold = 6
    sale = act("salg", "sell", customer_id="K28475", product_id="V10001", quantity=sold)
    assert api("salg", "/api/kort/" + sale)["next_lot_id"] == batch
    denied(lambda: act("salg", "dispatch", order_id=sale, lot_id="P50001", quantity=1), 409)
    act("salg", "dispatch", order_id=sale, lot_id=batch, quantity=sold)
    assert api("lager", "/api/kort/" + batch)["quantity"] == quantity - sold
    assert api("lager", "/api/kort/V10001")["stock"] == fish["stock"] + quantity - sold
    dispatch_year, dispatched = forecast(12)
    # Kun udleveringer i december tæller med i netop denne måneds skøn.
    in_december = sold if datetime.now(ZoneInfo("Europe/Copenhagen")).month == 12 else 0
    reorder = sold - in_december
    assert dispatch_year == year and dispatched["V10001"]["shipped"] == in_december
    assert dispatched["V10001"]["quantity"] == reorder
    assert dispatched["V10001"]["incoming"] == 0
    payment = act("oekonomi", "pay", order_id=sale)
    customer = api("salg", "/api/kort/K28475")
    assert sale in {item["id"] for item in customer["links"]}
    assert payment in {item["id"] for item in api("salg", "/api/kort/" + sale)["links"]}
    receipt = api("oekonomi", "/api/kort/" + payment)
    assert (receipt["status"], receipt["amount_ore"]) == ("Betalt", 150000)
    assert forecast(12) == (year, dispatched)  # Betalingen ændrer ikke lager eller indkøbsbehov.
    check_purchasing(year, dispatched, boxes=total - quantity + reorder,
                     first="Fiskefilet" if reorder else "Oksekød (halal)")
    final_stock = initial_stock + quantity - sold
    check_monitor(expected_stock=final_stock)
    print(f"{order}: {quantity} modtaget. {sale}: {sold} udleveret. {payment}: 1.500 kr. betalt. "
          f"Grafana viser {final_stock} kasser på hele lageret.")


if __name__ == "__main__":
    main()
