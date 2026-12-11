import re
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.stock import move
from app.storage import receive


ORDER_PAGE = "/orders/PO-1002"


def hidden_id(page, element_id):
    return re.search(rf'id="{element_id}" name="movement_id" value="([^"]+)"', page.text)[1]


def balances(page):
    summary = re.search(r'<dl[^>]+aria-label="Lager i kasser"[^>]*>(.*?)</dl>', page.text, re.S)[1]
    return {
        label: int(number)
        for label, number in re.findall(r"<dt>([^<]+)</dt>\s*<dd>(\d+)", summary)
    }


def record_delivery(client):
    home = client.get("/")
    assert f'href="{ORDER_PAGE}"' in home.text
    order = client.get(ORDER_PAGE)
    receipt_id = re.search(r'name="receipt_id" value="([^"]+)"', order.text)[1]
    received = client.post(ORDER_PAGE + "/receipts", data={
        "receipt_id": receipt_id, "lot": "FISK-A", "quantity": "95",
    })
    assert received.status_code == 200
    return received


def submit_movement(client, page, action, quantity, **credentials):
    element_id = "stock-release-id" if action == "release" else "stock-move-id"
    return client.post(ORDER_PAGE + "/stock", data={
        "movement_id": hidden_id(page, element_id), "lot": "FISK-A",
        "action": action, "quantity": str(quantity), **credentials,
    })


def test_tablet_shows_what_the_warehouse_can_promise(client):
    page = record_delivery(client)
    for action, quantity in [("hold", 5), ("reserve", 10)]:
        page = submit_movement(client, page, action, quantity)
        assert page.status_code == 200
    assert balances(page) == {
        "På lager": 95, "Til kontrol": 5, "Reserveret": 10, "Kan reserveres": 80,
    }
    page = submit_movement(client, page, "dispatch", 10)
    assert page.status_code == 200
    assert balances(page) == {
        "På lager": 85, "Til kontrol": 5, "Reserveret": 0, "Kan reserveres": 80,
    }
    assert re.search(r"<dt>Mangler fra leverandøren</dt>\s*<dd>5 ", page.text)
    assert balances(client.get("/orders/PO-1001")) == balances(page)


def test_only_quality_can_release_held_boxes_from_the_tablet(db, monkeypatch):
    code = uuid4().hex
    monkeypatch.setenv("MBFOOD_RELEASE_CODE", code)
    with TestClient(create_app(db)) as client:
        page = submit_movement(client, record_delivery(client), "hold", 5)
        assert page.status_code == 200
        denied = submit_movement(client, page, "release", 5, release_user="lager", release_code=code)
        assert denied.status_code == 403
        assert 'role="alert"' in denied.text
        assert code not in denied.text
        assert balances(denied)["Til kontrol"] == 5

        approved = submit_movement(client, denied, "release", 5, release_user="kvalitet", release_code=code)
        assert approved.status_code == 200
        assert code not in approved.text
        assert balances(approved)["Til kontrol"] == 0
        assert balances(approved)["Kan reserveres"] == 95


@pytest.mark.parametrize("action", ["reserve", "release"])
def test_stale_form_requires_a_new_lot_choice(db, monkeypatch, action):
    code = uuid4().hex
    monkeypatch.setenv("MBFOOD_RELEASE_CODE", code)
    with TestClient(create_app(db)) as client:
        record_delivery(client)
        receive(db, "PO-1002", uuid4(), "FISK-B", 1)
        if action == "release":
            move(db, uuid4(), "FISK-A", "hold", 95)
            move(db, uuid4(), "FISK-B", "hold", 1)
        open_form = client.get(ORDER_PAGE)

        # Mens formularen er åben, tømmer en anden det valgte parti eller frigiver alle kasserne.
        if action == "release":
            move(db, uuid4(), "FISK-A", "release", 95)
        else:
            move(db, uuid4(), "FISK-A", "reserve", 95)
            move(db, uuid4(), "FISK-A", "dispatch", 95)
        result = submit_movement(client, open_form, action, 1, release_user="kvalitet", release_code=code)
        assert result.status_code == 409
        prefix = "release" if action == "release" else "stock"
        choices = re.search(rf'<select id="{prefix}-lot"[^>]*>(.*?)</select>', result.text, re.S)[1]
        assert '<option value="" selected>Vælg et parti</option>' in choices
        assert '<option value="FISK-B">FISK-B</option>' in choices
