"""Øvelsen følger en større handel uden at ændre det fælles lager."""
from app import backend, demo


def test_large_forecast_only_applies_in_the_exercise(db):
    def fish(plan):
        return next(p for p in plan["items"] if p["product_id"] == "V10001")

    before = backend.purchase_plan(db, "indkoeb", 12)
    proposal = fish(demo.exercise(db, "indkoeb")["data"]["plan"])
    assert (proposal["previous"], proposal["target"]) == (220, 240)
    assert (proposal["stock"], proposal["quantity"]) == (40, 200)

    bought = demo.exercise(db, "indkoeb", "buy", demo.TRADE["buy"])
    assert bought["item"]["ordered"] == 200
    assert fish(bought["data"]["plan"])["quantity"] == 0
    assert backend.purchase_plan(db, "indkoeb", 12) == before
    assert fish(before)["quantity"] == 20


def test_only_dispatch_reduces_the_stock_in_the_exercise(db):
    def stock(action):
        result = demo.exercise(db, "salg", action, demo.TRADE[action])
        lists = result["data"]["lists"]
        fish = next(p for p in lists["vare"] if p["id"] == "V10001")
        lot = next(p for p in lists["parti"] if p["label"] == "FISK-02")
        return fish["stock"], fish["available"], lot["quantity"]

    assert stock("sell") == (240, 120, 200)
    assert stock("dispatch") == (120, 120, 80)
    payment = demo.exercise(db, "oekonomi", "pay", demo.TRADE["pay"])["item"]
    assert (payment["order_id"], payment["status"], payment["amount_ore"]) == ("O58330", "Betalt", 3_000_000)
    assert backend.detail(db, "lager", "V10001")["stock"] == 4
