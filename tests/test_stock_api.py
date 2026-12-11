from uuid import uuid4


def test_release_requires_the_quality_account_on_every_request(client, monkeypatch):
    lot = "TEST-KONTROL"
    receipt = {"receipt_id": str(uuid4()), "lot": lot, "quantity": 5}
    assert client.post("/api/orders/PO-1002/receipts", json=receipt).status_code == 201
    hold = {"movement_id": str(uuid4()), "lot": lot, "action": "hold", "quantity": 5}
    path = "/api/stock/movements"
    before = client.post(path, json=hold)
    assert before.status_code == 201
    assert before.json()["held"] == 5

    release = {**hold, "movement_id": str(uuid4()), "action": "release"}
    # En tilfældig prøvekode hører kun til denne test.
    code = uuid4().hex
    monkeypatch.delenv("MBFOOD_RELEASE_CODE", raising=False)
    assert client.post(path, json=release, auth=("kvalitet", code)).status_code == 403
    monkeypatch.setenv("MBFOOD_RELEASE_CODE", code)
    for login in (None, ("lager", code), ("kvalitet", "forkert")):
        assert client.post(path, json=release, auth=login).status_code == 403
        assert client.get("/api/stock").json() == before.json()

    approved = client.post(path, json=release, auth=("kvalitet", code))
    assert approved.status_code == 201
    assert approved.json()["held"] == 0
    assert approved.json()["available"] == 5
    assert client.post(path, json=release).status_code == 403
    retry = client.post(path, json=release, auth=("kvalitet", code))
    assert retry.status_code == 200 and retry.json() == approved.json()


def test_invalid_or_unavailable_stock_is_rejected(client):
    before = client.get("/api/stock").json()
    request = {"movement_id": str(uuid4()), "lot": "UKENDT", "action": "reserve", "quantity": 1}
    assert client.post("/api/stock/movements", json=request).status_code == 409
    assert client.post("/api/stock/movements", json={**request, "quantity": -1}).status_code == 422
    assert client.post("/api/stock/movements", json={**request, "action": "ukendt"}).status_code == 422
    assert client.get("/api/stock").json() == before
