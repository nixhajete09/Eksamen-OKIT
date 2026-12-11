import re

from fastapi.testclient import TestClient

from app.main import create_app


def test_tablet_can_resend_and_restart_without_extra_stock(client, db):
    path = "/orders/PO-1001"
    form = client.get("/")
    assert form.status_code == 200
    assert "Fiskefilet" in form.text
    receipt_id = re.search(r'name="receipt_id" value="([^"]+)"', form.text).group(1)
    data = {"receipt_id": receipt_id, "lot": "PRØVE-A", "quantity": "18"}

    for expected in ("new", "repeat"):
        result = client.post(path + "/receipts", data=data, follow_redirects=False)
        assert result.status_code == 303
        assert result.headers["location"] == path + "?saved=" + expected
        assert "PRØVE-A" in client.get(result.headers["location"]).text

    with TestClient(create_app(db)) as restarted:
        order = restarted.get("/api/orders/PO-1001").json()
        assert (order["received"], order["remaining"], len(order["receipts"])) == (18, 2, 1)


def test_invalid_form_preserves_input_and_does_not_save(client):
    form = client.get("/orders/PO-1001")
    receipt_id = re.search(r'name="receipt_id" value="([^"]+)"', form.text).group(1)
    result = client.post("/orders/PO-1001/receipts", data={
        "receipt_id": receipt_id, "lot": "PRØVE-B", "quantity": "21",
    })
    assert result.status_code == 409
    assert 'role="alert"' in result.text
    assert 'value="PRØVE-B"' in result.text
    assert client.get("/api/orders/PO-1001").json()["receipts"] == []


def test_form_rejects_another_origin(client):
    result = client.post("/orders/PO-1001/receipts", headers={"Origin": "https://example.org"},
                         data={"lot": "PRØVE-A", "quantity": "1"})
    assert result.status_code == 403
