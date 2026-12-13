"""Sæt Indkøb op gennem Grafanas lokale API uden at dele driftsadgangen."""
import base64
import json
import os
import sys
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import quote

settings = dict(line.split("=", 1) for line in Path(sys.argv[1]).read_text().splitlines() if "=" in line)
port = int(os.getenv("MBFOOD_GRAFANA_PORT", settings.get("MBFOOD_GRAFANA_PORT", "3200")))


def api(path, body=None, *, org=None, buyer=False, method=None, optional=False):
    account = "indkoeb:" + settings["MBFOOD_BI_PASSWORD"] if buyer else "admin:" + settings["MBFOOD_GRAFANA_PASSWORD"]
    headers = {"Content-Type": "application/json", "Authorization": "Basic " + base64.b64encode(account.encode()).decode()}
    if org:
        headers["X-Grafana-Org-Id"] = str(org)
    with closing(HTTPConnection("127.0.0.1", port, timeout=10)) as client:
        client.request(method or ("POST" if body else "GET"), "/api/" + path, json.dumps(body) if body else None, headers)
        reply = client.getresponse()
        if optional and reply.status == 404:
            return None
        if not 200 <= reply.status < 300:
            raise SystemExit(f"Opsætning af Indkøb i Grafana fejlede ved {path} (HTTP {reply.status}).")
        return json.loads(reply.read())


# En Viewer kan forespørge alle kilder i sin organisation. Derfor er drift i en anden.
name = "Indkøb"
existing = api("orgs/name/" + quote(name), optional=True)
org = existing["id"] if existing else api("orgs", {"name": name})["orgId"]
if not api("users/lookup?loginOrEmail=indkoeb", optional=True):
    api("admin/users", {"name": "Indkøber", "login": "indkoeb", "email": "indkoeb@mbfood.invalid",
                        "password": settings["MBFOOD_BI_PASSWORD"], "OrgId": org}, org=org)

roles = api("user/orgs", buyer=True)
if len(roles) != 1 or roles[0]["orgId"] != org or roles[0]["role"] != "Viewer" or api("user", buyer=True)["isGrafanaAdmin"]:
    raise SystemExit("Indkøberen skal kun være læser i Indkøb. Tjek Grafanas brugere.")

source = {
    "name": "Indkøbstal", "uid": "bi-indkoeb", "type": "postgres", "access": "proxy", "isDefault": True,
    "url": settings.get("POSTGRES_HOST", "db") + ":5432", "user": "mbfood_bi",
    "secureJsonData": {"password": settings["MBFOOD_BI_DB_PASSWORD"]},
    "jsonData": {"database": "mbfood", "sslmode": "disable", "postgresVersion": 1600, "maxOpenConns": 3},
}
sources = api("datasources", org=org)
if sources:
    if [s["uid"] for s in sources] != ["bi-indkoeb"]:
        raise SystemExit("Indkøb må kun have sin egen datakilde.")
    api("datasources/uid/bi-indkoeb", source, org=org, method="PUT")
else:
    api("datasources", source, org=org)

dashboard = json.loads(Path(__file__).with_name("indkoeb.json").read_text())
api("dashboards/db", {"dashboard": dashboard, "overwrite": True}, org=org)
api("org/preferences", {"homeDashboardUID": dashboard["uid"]}, org=org, method="PUT")
# Afprøv også på en eksisterende installation uden at foretage et køb.
target = dashboard["panels"][1]["targets"][0]
result = api("ds/query", {"queries": [target], "from": "now-1h", "to": "now"}, buyer=True)["results"]["A"]
if result.get("error") or not result.get("frames"):
    raise SystemExit("Indkøberen kunne ikke hente behovet fra fælleslageret.")
print("Indkøberen kan læse decemberplanen i Grafana.")
