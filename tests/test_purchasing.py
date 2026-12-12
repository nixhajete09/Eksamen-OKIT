"""Kontroller tallene uafhængigt af sider, brugere og databasen."""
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


def test_unseen_year_does_not_influence_training():
    # 2016–2024 vokser fra 1 til 9, så både 10 og 9 kan sammenlignes med det uventede 50.
    training = [[count] * 12 for count in range(1, 10)]
    assert purchasing.evaluate(training + [[50] * 12]) == {"model": 40, "last_year": 41}


def test_all_48_forecasts_are_compared_with_the_same_month_last_year():
    data = purchasing.models()
    assert set(data) == {"V10001", "V10002", "V10003", "V10004"}
    for model in data.values():
        assert len(model["sales"]) == 10 and len(model["forecast"]) == 12
    # Resultaterne gælder den medfølgende, faste fil med opdigtede salgstal.
    assert mean(m["test"]["model"] for m in data.values()) == pytest.approx(68 / 48)
    assert mean(m["test"]["last_year"] for m in data.values()) == pytest.approx(128 / 48)


def test_sales_file_rejects_missing_year_duplicate_year_and_negative_counts(tmp_path):
    rows = Path("app/demosalg.csv").read_text(encoding="utf-8").splitlines()
    file = tmp_path / "salg.csv"
    for invalid in (rows[:-1], rows + [rows[-1]], rows[:-1] + [rows[-1].rsplit(",", 1)[0] + ",-1"]):
        file.write_text("\n".join(invalid), encoding="utf-8")
        with pytest.raises(ValueError):
            purchasing.read_sales(file)


def test_planning_separates_new_sales_from_existing_promises_and_held_stock():
    fish = {"id": "V10001", "title": "Fiskefilet", "supplier": "Nordhavn Fisk",
            "stock": 15, "held": 4, "reserved": 3}
    item = purchasing.plan([fish], {"V10001": 6}, 12)["items"][0]
    assert item["quantity"] == 24 + 3 - (15 - 4) - 6
    assert purchasing.plan([fish], {"V10001": 30}, 12)["items"][0]["quantity"] == 0
