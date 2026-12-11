import re
from uuid import uuid4

import pytest

from app import purchasing


START = "/indkoeb"
SUBMIT = START + "/bestil"
DECIDE = START + "/afgoer"


@pytest.fixture
def code(monkeypatch):
    value = uuid4().hex
    monkeypatch.setenv("MBFOOD_PURCHASE_CODE", value)
    return value


def new_request(client):
    page = client.get(START)
    assert page.status_code == 200
    return re.search(r'name="request_id" value="([^"]+)"', page.text)[1]


def test_buyer_follows_the_order_after_a_lost_reply(client, db, code):
    data = {"request_id": new_request(client), "buyer_code": code}
    response = client.post(SUBMIT, data=data | {"scenario": "lost"})
    assert "Leverandørens svar mangler" in response.text
    assert "Hent svaret igen" in response.text
    assert code not in response.text
    first = purchasing.history(db)[0]
    assert client.get("/orders/" + first["order_id"]).status_code == 404

    response = client.post(SUBMIT, data=data)
    target = "/orders/" + first["order_id"]
    assert f'href="{target}"' in response.text
    order = client.get(target)
    assert "På prøverampen står der 18 af de 20 kasser" in order.text
    receipt = re.search(r'name="receipt_id" value="([^"]+)"', order.text)[1]
    result = client.post(target + "/receipts", data={"receipt_id": receipt, "lot": "FISK-A", "quantity": 18})
    assert "Der mangler 2" in result.text and "Metabase" in result.text
    assert len(purchasing.history(db)) == 1


def test_only_the_buyer_can_start_retry_or_approve(client, db, code, monkeypatch):
    warehouse_code = uuid4().hex
    monkeypatch.setenv("MBFOOD_RELEASE_CODE", warehouse_code)
    data = {"request_id": new_request(client), "scenario": "sparse"}
    for password in ("", warehouse_code):
        blocked = client.post(SUBMIT, data=data | {"buyer_code": password})
        assert blocked.status_code == 403
    assert client.post(SUBMIT, data=data | {"buyer_code": code},
                       headers={"Origin": "https://example.test"}).status_code == 403
    assert purchasing.history(db) == []

    review = client.post(SUBMIT, data=data | {"buyer_code": code})
    assert "Indkøberen skal tage stilling" in review.text
    assert "Antal kasser, hvis du vil bestille" in review.text
    revision = re.search(r'name="revision" value="(\d+)"', review.text)[1]
    choice = {"request_id": data["request_id"], "decision": "approve", "quantity": 8, "revision": revision}
    assert client.post(DECIDE, data=choice | {"buyer_code": warehouse_code}).status_code == 403
    assert client.post(DECIDE, data=choice | {"buyer_code": code},
                       headers={"Origin": "https://example.test"}).status_code == 403
    assert purchasing.history(db)[0]["status"] == "review"
    approved = client.post(DECIDE, data=choice | {"buyer_code": code})
    assert 'på 8 kasser på lageret' in approved.text

    monkeypatch.delenv("MBFOOD_PURCHASE_CODE")
    assert client.post(SUBMIT, data={"request_id": new_request(client), "buyer_code": code}).status_code == 403


def test_refresh_never_orders_and_buyer_can_decline(client, db, code):
    request_id = new_request(client)
    assert new_request(client) != request_id and purchasing.history(db) == []
    data = {"request_id": request_id, "buyer_code": code}
    client.post(SUBMIT, data=data | {"scenario": "sparse"})
    result = client.post(DECIDE, data=data | {"decision": "reject"})
    assert result.status_code == 200
    assert "Fravalgt af indkøberen" in result.text
    assert client.get("/orders/" + purchasing.history(db)[0]["order_id"]).status_code == 404
