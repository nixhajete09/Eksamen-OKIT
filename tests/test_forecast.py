from datetime import date, timedelta

import pytest

from app.forecast import BASELINE, MODEL, DailyUse, demo_history, forecast


START = date(2026, 12, 11)
DAY = timedelta(days=1)


def observations(values):
    first = START - len(values) * DAY
    return [DailyUse(first + index * DAY, boxes) for index, boxes in enumerate(values)]


def test_demo_explains_the_order_using_box_counts_and_later_measurements():
    result = forecast(demo_history(START), START, 3)

    assert (result.from_date, result.through_date) == (START, START + 2 * DAY)
    assert (result.boxes, result.model_boxes, result.baseline_boxes) == (140, 140, 136)
    assert (result.test_days, result.model_mae, result.baseline_mae) == (14, 0.93, 2.29)
    assert result.method == MODEL
    assert result.warning is None


def test_validation_and_future_consumption_are_excluded_from_training():
    history = observations(list(range(56)))
    result = forecast(history, START, 3)
    changed = history[:42] + [DailyUse(row.day, 99) for row in history[42:]]

    assert (result.model_boxes, result.model_mae, result.baseline_mae) == (171, 0, 7)
    assert forecast(changed, START, 3).model_boxes == result.model_boxes
    assert forecast(history + [DailyUse(START, 999)], START, 3) == result


def test_last_week_wins_when_it_is_more_accurate():
    history = observations([*range(42), *([42] * 14)])
    result = forecast(history, START, 3)

    assert result.method == BASELINE
    assert result.boxes == result.baseline_boxes == 126
    assert result.baseline_mae < result.model_mae
    assert result.warning is None


def test_empty_stock_and_missing_observations_are_distinct_from_zero_consumption():
    history = observations([10] * 56)
    affected = history[:-3] + [
        DailyUse(START - 3 * DAY, 0, stocked_out=True),
        DailyUse(START - 2 * DAY, 0),
    ]
    result = forecast(affected, START, 7)

    assert (result.missing_days, result.stockout_days, result.test_days) == (1, 1, 12)
    assert result.baseline_boxes is None
    assert result.model_boxes == result.boxes == 70
    assert "udsolgt" in result.warning


def test_large_errors_require_a_buyer_even_with_complete_data():
    history = observations([10] * 42 + [0, 100] * 7)
    result = forecast(history, START, 3)

    assert result.model_mae > 4 and result.baseline_mae > 4
    assert result.warning is not None


def test_missing_history_and_ambiguous_dates_require_a_buyer():
    sparse = forecast(observations([10] * 3), START, 3)
    assert sparse.boxes is None and sparse.warning

    history = demo_history(START)
    duplicates = forecast([*history, history[-1]], START, 3)
    assert duplicates.boxes is None and duplicates.warning


@pytest.mark.parametrize("lead_days", [True, 0, 8])
def test_the_weekly_comparison_covers_one_to_seven_days(lead_days):
    with pytest.raises(ValueError):
        forecast(demo_history(START), START, lead_days)
