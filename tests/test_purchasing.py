"""Kontroller tallene uafhængigt af sider, brugere og databasen."""
from datetime import date
from pathlib import Path
from statistics import mean

import pytest

from app import purchasing


def test_model_learns_the_peak_from_sales_and_follows_a_yearly_trend():
    # Salget vokser med to kasser om året. Flyt sæsonen fra juli til februar.
    for peak in (7, 2):
        sales = [[10 + 2 * year + (30 if month == peak else 0) for month in range(1, 13)]
                 for year in range(10)]
        predicted = purchasing.forecast(sales)
        assert predicted[peak - 1] == 60
        assert predicted[-1] == 30
        assert sum(predicted) == 390
    assert purchasing.forecast([[10] * 12, [5] * 12, [0] * 12]) == [0] * 12


def test_new_year_advances_the_trend_without_changing_the_demo():
    assert purchasing.models(2026)["V10001"]["forecast"][-1] == 24
    assert purchasing.models(2027)["V10001"]["forecast"][-1] == 25
    assert purchasing.models(purchasing.DEMO_TODAY.year)["V10001"]["forecast"][-1] == 24


def test_december_turns_into_january_even_when_delivery_is_next_year():
    fish = {"id": "V10001", "title": "Fiskefilet", "supplier": "Nordhavn Fisk",
            "stock": 0, "held": 0, "reserved": 0}
    december = purchasing.plan([fish], {}, 12, today=date(2026, 12, 31), batches={})
    january = purchasing.plan([fish], {}, 1, today=date(2027, 1, 1), batches={})
    assert december["year"] == 2026 and december["items"][0]["delivery_date"] == "2027-01-11"
    assert january["year"] == 2027 and january["items"][0]["previous"] == 24
    assert december["totals"][-1] == 24 and january["totals"][-1] == 25


def test_only_count_boxes_that_can_be_sold_before_expiry():
    # Én kasse om dagen. To partier med samme dato kan tilsammen dække tre dage.
    lots = [("2027-12-03", 2), ("2027-11-30", 10), ("2027-12-03", 4), ("2027-12-01", 1)]
    start = date(2027, 12, 1)
    assert sum(n for _, n in purchasing.usable_batches(lots, start, 31, 31, 0)) == 3
    assert sum(n for _, n in purchasing.usable_batches(lots, start, 31, 31, 2)) == 5


def test_unseen_year_does_not_influence_training():
    # 2016–2024 vokser fra 1 til 9, så både 10 og 9 kan sammenlignes med det uventede 50.
    training = [[count] * 12 for count in range(1, 10)]
    assert purchasing.evaluate(training + [[50] * 12]) == {"model": 40, "last_year": 41}


def test_all_48_forecasts_are_compared_with_the_same_month_last_year():
    data = purchasing.models(2026)
    assert set(data) == {"V10001", "V10002", "V10005", "V10006"}
    for model in data.values():
        assert len(model["sales"]) == 10 and len(model["forecast"]) == 12
    # Resultaterne gælder den medfølgende, faste fil med opdigtede salgstal.
    assert mean(m["test"]["model"] for m in data.values()) == pytest.approx(68 / 48)
    assert mean(m["test"]["last_year"] for m in data.values()) == pytest.approx(128 / 48)


def test_five_rolling_years_use_only_the_past_and_compare_the_same_month():
    sales = purchasing.read_sales(Path("app/demosalg.csv"))
    rows = list(purchasing.rolling_errors(sales))
    assert len(rows) == len({row[:3] for row in rows}) == 240
    assert {row[0] for row in rows} == set(range(2021, 2026))
    assert sum(abs(guess - actual) for *_, guess, previous, actual in rows) == 412
    assert sum(abs(previous - actual) for *_, guess, previous, actual in rows) == 577
    assert (2025, "V10005", 6, 31, 33, 38) in rows
    # En efterfølgende ændring af salget i 2021 må ikke påvirke skønnet for 2021.
    sales["V10001"][5] = [900] * 12
    assert next(purchasing.rolling_errors(sales))[:-1] == rows[0][:-1]


def test_sales_file_rejects_missing_year_duplicate_year_and_negative_counts(tmp_path):
    rows = Path("app/demosalg.csv").read_text(encoding="utf-8").splitlines()
    file = tmp_path / "salg.csv"
    for invalid in (rows[:-1], rows + [rows[-1]], rows[:-1] + [rows[-1].rsplit(",", 1)[0] + ",-1"]):
        file.write_text("\n".join(invalid), encoding="utf-8")
        with pytest.raises(ValueError):
            purchasing.read_sales(file)


def test_future_planning_separates_new_sales_from_existing_promises_and_held_stock():
    fish = {"id": "V10001", "title": "Fiskefilet", "supplier": "Nordhavn Fisk",
            "stock": 15, "held": 4, "reserved": 3}
    item = purchasing.plan([fish], {"V10001": 6}, 12, today=date(2026, 11, 1),
                           batches={"V10001": [("2027-02-01", 17)]})["items"][0]
    assert item["quantity"] == 24 + 3 - (15 - 4) - 6
    covered = purchasing.plan([fish], {"V10001": 30}, 12, today=date(2026, 11, 1),
                              batches={"V10001": [("2027-02-01", 41)]})["items"][0]
    assert covered["quantity"] == 0 and not covered["can_buy"]


def test_only_dated_and_timely_deliveries_count_towards_a_promise():
    def order(number, arrival, expiry):
        return {"id": f"I{number}", "product_id": "V1", "remaining": 3,
                "delivery_date": arrival, "expires_on": expiry}

    orders = [
        order(1, None, None), order(2, "2026-12-15", None), order(3, "2026-12-14", "2026-12-31"),
        order(4, "2026-12-16", "2026-12-15"), order(5, "2026-12-15", "2026-12-31"),
        order(6, "2026-12-17", "2027-01-02"),
    ]
    stock = purchasing.supply([], orders, "2026-12-15")
    assert stock.incoming["V1"] == 18
    assert stock.review("V1")["unconfirmed"] == 12
    assert [row["id"] for row in stock.review("V1")["check_orders"]] == ["I1", "I2", "I3", "I4"]
    assert stock.available_by("V1", date(2026, 12, 16)) == [("2026-12-31", 3)]
    assert len(stock.available_by("V1", date(2026, 12, 17))) == 2


def test_monthly_forecast_already_includes_firm_orders_and_delivered_boxes():
    fish = {"id": "V10001", "title": "Fiskefilet", "supplier": "Nordhavn Fisk",
            "stock": 5, "held": 0, "reserved": 3}
    for sold, expected in [(0, 19), (7, 12), (26, 0)]:
        item = purchasing.plan([fish], {}, 12, today=date(2026, 12, 15),
                               batches={"V10001": [("2027-02-01", 5)]}, shipped={"V10001": sold})["items"][0]
        assert (item["target"], item["shipped"], item["quantity"]) == (24, sold, expected)


def test_demo_fish_last_box_sells_before_expiry():
    fish = {"id": "V10001", "title": "Fiskefilet", "supplier": "Nordhavn Fisk",
            "stock": 40, "held": 0, "reserved": 0}
    item = purchasing.plan([fish], {}, 12, scale=10, today=purchasing.DEMO_TODAY,
                           batches={"V10001": [("2027-01-07", 40)]})["items"][0]
    assert (item["target"], item["quantity"]) == (240, 200)
    assert (item["storage"], item["lead_days"], item["shelf_days"]) == ("Køl", 11, 30)
    assert (item["order_by"], item["delivery_date"]) == ("2026-11-20", "2026-12-01")
    assert (item["sale_days"], item["sale_date"]) == (26, "2026-12-26")
    assert item["expires_on"] == "2026-12-31" and item["can_buy"]


def test_late_order_crosses_year_and_next_february_uses_leap_year():
    late = purchasing.delivery_plan("V10001", 11, date(2026, 12, 27), 10, 20)
    assert (late["order_by"], late["delivery_date"]) == ("2026-12-27", "2027-01-07")
    february = purchasing.delivery_plan("V10002", 2, date(2028, 1, 2), 10, 10)
    assert february["storage"] == "Frost" and february["sale_date"] == "2028-02-29"


def test_earlier_expiry_delays_sale_but_reservations_do_not():
    plan = purchasing.delivery_plan("V10001", 12, purchasing.DEMO_TODAY, 200, 240,
                                    batches=[("2026-12-29", 40), ("2027-01-04", 60)], reserved=10)
    assert (plan["ahead"], plan["sale_days"], plan["sale_date"]) == (30, 30, "2026-12-30")


def test_no_purchase_without_sales_or_if_last_box_expires_first(monkeypatch):
    terms = purchasing.delivery_terms("V10001")
    monkeypatch.setattr(purchasing, "delivery_terms", lambda code: terms | {"shelf_days": 24})
    early_expiry = purchasing.delivery_plan("V10001", 12, purchasing.DEMO_TODAY, 200, 240)
    assert early_expiry["expires_on"] == "2026-12-25" and not early_expiry["can_buy"]
    no_sales = purchasing.delivery_plan("V10001", 12, purchasing.DEMO_TODAY, 1, 0)
    assert no_sales["sale_days"] == 0 and not no_sales["can_buy"]


def test_supplier_file_rejects_missing_duplicate_and_invalid_terms(tmp_path):
    rows = Path("app/levering.csv").read_text(encoding="utf-8").splitlines()
    file = tmp_path / "vilkår.csv"
    for data in (rows[:-1], rows + [rows[-1]], rows[:-1] + ["V10006,5,0,Køl"],
                 rows[:-1] + ["V10006,-1,35,Køl"], rows[:-1] + ["V10006,5,35,Ukendt"]):
        file.write_text("\n".join(data), encoding="utf-8")
        with pytest.raises(ValueError):
            purchasing.read_delivery_terms(file)
