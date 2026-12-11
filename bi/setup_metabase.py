"""Klargør gruppens private indkøbsoversigt i den lokale Metabase."""

import fcntl
import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from urllib.parse import urlsplit


DATABASE = "MB FOOD · Leveringsdata"
COLLECTION = "Indkøb · MB FOOD"
DASHBOARD = "Hvilke leveringer skal vi følge op på?"
DESCRIPTION = "Sammenlign det aftalte med de kasser, lageret har registreret. Alle tider vises i dansk tid."
ADMIN = "admin@example.test"
BUYER = "indkoeb@example.test"
BUYER_GROUP = "MB FOOD · Leveringsoversigt"

QUESTIONS = [
    (
        "Disse ordrer kræver opfølgning",
        "Kontakt leverandøren ved en overskredet frist, eller få aftalt en leveringstid.",
        """SELECT order_id AS "Ordre", COALESCE(supplier, 'Ikke oplyst') AS "Leverandør",
                  missing_boxes AS "Kasser der mangler", delivery_status AS "Hvorfor følge op?",
                  to_char(expected_at AT TIME ZONE 'Europe/Copenhagen', 'DD-MM-YYYY HH24:MI') AS "Aftalt levering"
           FROM bi.delivery_overview WHERE needs_follow_up
           ORDER BY expected_at NULLS FIRST, order_id""",
    ),
    (
        "Alle ordrer og modtagelser",
        "Også kasser til kvalitetskontrol tæller som modtaget. I demoen bruger vi lagerets registrering som ankomsttid.",
        """SELECT order_id AS "Ordre", COALESCE(supplier, 'Ikke oplyst') AS "Leverandør",
                  product AS "Vare", ordered_boxes AS "Bestilt", received_boxes AS "Modtaget",
                  missing_boxes AS "Mangler", delivery_status AS "Status",
                  to_char(expected_at AT TIME ZONE 'Europe/Copenhagen', 'DD-MM-YYYY HH24:MI') AS "Aftalt levering",
                  to_char(last_received_at AT TIME ZONE 'Europe/Copenhagen', 'DD-MM-YYYY HH24:MI') AS "Senest registreret",
                  to_char(completed_at AT TIME ZONE 'Europe/Copenhagen', 'DD-MM-YYYY HH24:MI') AS "Fuldt modtaget",
                  to_char(checked_at AT TIME ZONE 'Europe/Copenhagen', 'DD-MM-YYYY HH24:MI:SS') AS "Tal læst"
           FROM bi.delivery_overview ORDER BY needs_follow_up DESC, expected_at NULLS LAST, order_id""",
    ),
]


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


class MetabaseError(SystemExit):
    def __init__(self, method, path, status):
        self.status = status
        super().__init__(f"Metabase afviste {method} /api/{path} (HTTP {status}).")


class Metabase:
    def __init__(self):
        self.url = os.environ.get("MBFOOD_METABASE_URL", "http://metabase:3000").rstrip("/")
        if urlsplit(self.url).hostname not in {"metabase", "127.0.0.1", "localhost"}:
            raise SystemExit("Opsætningen kræver den lokale Metabase-adresse.")
        self.http = build_opener(ProxyHandler({}), NoRedirect())
        self.session = None

    def call(self, method, path, body=None):
        headers = {"Content-Type": "application/json"}
        if self.session:
            headers["X-Metabase-Session"] = self.session
        data = json.dumps(body).encode() if body is not None else None
        request = Request(self.url + "/api/" + path, data=data, method=method, headers=headers)
        try:
            with self.http.open(request, timeout=90) as response:
                result = response.read()
        except HTTPError as exc:
            # Svar på login- og forbindelsesfejl kan indeholde oplysninger fra kaldet.
            raise MetabaseError(method, path, exc.code) from None
        except URLError:
            raise SystemExit(f"Metabase kunne ikke nås ved {method} /api/{path}.") from None
        return json.loads(result) if result else None

    def login_admin(self, password):
        info = self.call("GET", "session/properties")
        if info.get("setup-token"):
            result = self.call("POST", "setup", {
                "token": info["setup-token"],
                "user": {"email": ADMIN, "password": password, "first_name": "MB FOOD", "last_name": "Opsætning"},
                "prefs": {"site_name": "MB FOOD", "allow_tracking": False},
            })
        else:
            result = self.call("POST", "session", {"username": ADMIN, "password": password})
        self.session = result["id"]

    def login_buyer(self, password):
        self.session = self.call("POST", "session", {"username": BUYER, "password": password})["id"]


def existing(items, field, value):
    matches = [item for item in items if item.get(field) == value]
    if len(matches) > 1:
        raise SystemExit(f"Der er flere elementer med navnet {value}. Kontrollér dem i Metabase.")
    return matches[0] if matches else None


def connect_reporting_db(api, password):
    details = {"host": "db", "port": 5432, "dbname": "mbfood", "user": "mbfood_bi_reader",
               "ssl": False, "schema-filters-type": "inclusion", "schema-filters-patterns": "bi"}
    db = existing(api.call("GET", "database")["data"], "name", DATABASE)
    if db:
        saved = api.call("GET", f"database/{db['id']}")
        if saved["engine"] != "postgres" or any(saved["details"].get(key) != details[key]
                                                for key in ("host", "dbname", "user")):
            raise SystemExit("Navnet på rapportdatabasen bruges af en anden forbindelse.")
    details["password"] = password
    settings = {"engine": "postgres", "name": DATABASE, "details": details}
    if db:
        api.call("PUT", f"database/{db['id']}", settings)
        return db["id"]
    return api.call("POST", "database", settings)["id"]


def purchasing_collection(api):
    description = "Gruppens oversigter over bestilte og modtagne varer hos MB FOOD."
    collection = existing(api.call("GET", "collection"), "name", COLLECTION)
    if collection is None:
        collection = api.call("POST", "collection", {"name": COLLECTION, "description": description})
    elif collection["description"] != description:
        raise SystemExit("Samlingens navn bruges allerede til andet indhold.")
    return collection["id"]


def make_dashboard(api, db_id, collection_id):
    items = api.call("GET", f"collection/{collection_id}/items?models=dashboard")["data"]
    dashboard = existing(items, "name", DASHBOARD)
    if dashboard is None:
        dashboard = api.call("POST", "dashboard", {
            "name": DASHBOARD, "description": DESCRIPTION, "collection_id": collection_id,
        })
    dashboard = api.call("GET", f"dashboard/{dashboard['id']}")
    if dashboard["description"] != DESCRIPTION:
        raise SystemExit("Der findes allerede en anden oversigt med det navn.")
    cards = [item["card"] for item in dashboard["dashcards"] if item.get("card")]
    for name, explanation, sql in QUESTIONS:
        query = {"database": db_id, "type": "native", "native": {"query": sql}}
        card = existing(cards, "name", name)
        if card is None:
            api.call("POST", "card", {"name": name, "description": explanation, "display": "table",
                                      "visualization_settings": {}, "dataset_query": query,
                                      "dashboard_id": dashboard["id"], "size": {"size_x": 24, "size_y": 5}})
        else:
            saved = api.call("GET", f"card/{card['id']}?legacy-mbql=true")
            if saved["dataset_query"]["database"] != db_id:
                raise SystemExit(f"Spørgsmålet '{name}' bruger en anden datakilde.")
            if saved["dataset_query"].get("native", {}).get("query") != sql:
                if saved["description"] != explanation:
                    raise SystemExit(f"Spørgsmålet '{name}' har en anden forklaring og beregning.")
                api.call("PUT", f"card/{card['id']}", {"dataset_query": query})
    return dashboard["id"]


def authorize_buyer(api, collection_id, buyer_password):
    groups = api.call("GET", "permissions/group")
    all_users = str(next(group["id"] for group in groups if group.get("magic_group_type") == "all-internal-users"))
    group = existing(groups, "name", BUYER_GROUP)
    if group is None:
        group = api.call("POST", "permissions/group", {"name": BUYER_GROUP})
    buyer_group = str(group["id"])
    members = api.call("GET", f"permissions/group/{buyer_group}")["members"]
    if any(member["email"] != BUYER for member in members):
        raise SystemExit("Rapportgruppen indeholder en anden konto. Kontrollér dens medlemmer i Metabase.")

    graph = api.call("GET", "collection/graph")
    desired = {all_users: "none", buyer_group: "read"}
    changes = {key: {str(collection_id): level} for key, level in desired.items()
               if graph["groups"].get(key, {}).get(str(collection_id), "none") != level}
    if changes:
        api.call("PUT", "collection/graph", {"revision": graph["revision"], "groups": changes})

    users = api.call("GET", "user?query=indkoeb%40example.test")["data"]
    buyer = existing(users, "email", BUYER)
    if buyer is None:
        buyer = api.call("POST", "user", {"email": BUYER, "password": buyer_password,
                                         "first_name": "MB FOOD", "last_name": "Indkøb"})
    elif buyer["is_superuser"]:
        raise SystemExit("Indkøbskontoen har administratoradgang. Kontrollér kontoen i Metabase.")
    if not any(member["user_id"] == buyer["id"] for member in members):
        api.call("POST", "permissions/membership", {"group_id": group["id"], "user_id": buyer["id"]})
    return all_users, buyer_group


def restrict_queries(api, db_id, group_ids):
    graph = api.call("GET", "permissions/graph")
    changed = False
    for group_id in group_ids:
        rights = graph["groups"].setdefault(group_id, {}).setdefault(str(db_id), {})
        if rights.get("create-queries", "no") != "no":
            rights["create-queries"] = "no"
            changed = True
    if changed:
        api.call("PUT", "permissions/graph", graph)


def main():
    admin_password = os.environ["MBFOOD_METABASE_PASSWORD"]
    db_password = os.environ["MBFOOD_BI_PASSWORD"]
    buyer_password = os.environ["MBFOOD_BUYER_PASSWORD"]
    if not all((admin_password, db_password, buyer_password)):
        raise SystemExit("De tre lokale adgangskoder til rapporten skal være udfyldt.")
    api = Metabase()
    api.login_admin(admin_password)
    try:
        collection_id = purchasing_collection(api)
        groups = authorize_buyer(api, collection_id, buyer_password)
        db_id = connect_reporting_db(api, db_password)
        restrict_queries(api, db_id, groups)
        dashboard_id = make_dashboard(api, db_id, collection_id)
    finally:
        api.call("DELETE", "session")
    buyer = Metabase()
    buyer.login_buyer(buyer_password)
    try:
        if buyer.call("GET", f"dashboard/{dashboard_id}")["can_write"]:
            raise SystemExit("Indkøberen har skriveret til oversigten. Kontrollér gruppens rettigheder.")
    finally:
        buyer.call("DELETE", "session")
    print(f"Indkøbsoversigten er klar på /dashboard/{dashboard_id}")


if __name__ == "__main__":
    # To samtidige opstarter deler denne mappe og opretter kortene én gang.
    lock = os.open("/run/bi-setup-lock", os.O_RDONLY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        main()
    finally:
        os.close(lock)
