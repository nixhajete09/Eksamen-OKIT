"""Læs prøveordren fra de samme kort som en indkøber i browseren."""

import os
from urllib.parse import quote

from setup_metabase import BUYER, BUYER_GROUP, DASHBOARD, QUESTIONS, Metabase, MetabaseError


def expect_denied(api, path, status):
    try:
        api.call("GET", path)
    except MetabaseError as exc:
        if exc.status == status:
            return
        raise
    raise SystemExit(f"Forventede afvist adgang til /api/{path}.")


def check_collection_access(collection_id):
    admin = Metabase()
    admin.login_admin(os.environ["MBFOOD_METABASE_PASSWORD"])
    try:
        groups = admin.call("GET", "permissions/group")
        buyers = next(group for group in groups if group["name"] == BUYER_GROUP)
        everyone = next(group for group in groups if group.get("magic_group_type") == "all-internal-users")
        rights = admin.call("GET", "collection/graph")["groups"]
        assert rights[str(everyone["id"])].get(str(collection_id), "none") == "none"
        assert rights[str(buyers["id"])][str(collection_id)] == "read"
        members = admin.call("GET", f"permissions/group/{buyers['id']}")["members"]
        assert [member["email"] for member in members] == [BUYER]
    finally:
        admin.call("DELETE", "session")


def main():
    buyer = Metabase()
    buyer.login_buyer(os.environ["MBFOOD_BUYER_PASSWORD"])
    try:
        matches = buyer.call("GET", "search?models=dashboard&q=" + quote(DASHBOARD))["data"]
        dashboards = [item for item in matches if item["name"] == DASHBOARD]
        assert len(dashboards) == 1, "Indkøberen skal kunne finde én leveringsoversigt."
        path = f"dashboard/{dashboards[0]['id']}"
        expect_denied(Metabase(), path, 401)
        expect_denied(buyer, "permissions/graph", 403)
        dashboard = buyer.call("GET", path)
        assert dashboard["can_write"] is False and dashboard["public_uuid"] is None
        check_collection_access(dashboard["collection_id"])
        cards = dashboard["dashcards"]
        assert sorted(c["card"]["name"] for c in cards) == sorted(name for name, _, _ in QUESTIONS)
        for item in cards:
            card = item["card"]
            query_path = f"{path}/dashcard/{item['id']}/card/{card['id']}/query"
            result = buyer.call("POST", query_path, {"parameters": []})
            assert result["status"] == "completed", f"Kortet {card['name']} kunne ikke læses."
            columns = [column["name"] for column in result["data"]["cols"]]
            rows = [dict(zip(columns, values)) for values in result["data"]["rows"]]
            order = next(row for row in rows if row["Ordre"] == "PO-1001")
            if "Bestilt" in order:
                assert (order["Bestilt"], order["Modtaget"], order["Mangler"]) == (20, 18, 2)
                assert order["Aftalt levering"] and order["Senest registreret"] and order["Tal læst"]
                assert order["Fuldt modtaget"] is None
            else:
                assert order["Kasser der mangler"] == 2 and order["Hvorfor følge op?"] == "Frist overskredet"
    finally:
        buyer.call("DELETE", "session")
    print("Indkøberen har læseadgang. Begge kort viser de 2 kasser, der mangler på PO-1001.")


if __name__ == "__main__":
    main()
