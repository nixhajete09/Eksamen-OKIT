"""Vurdér forbruget af fiskefilet i kasser frem til næste levering."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from math import ceil
from statistics import mean

from sklearn.linear_model import LinearRegression


DAY = timedelta(days=1)
WEEK = 7 * DAY
MODEL = "Ugedag og udvikling i forbruget"
BASELINE = "Samme ugedag ugen før"
MAX_DAILY_ERROR = 4  # Pilotens grænse for at bruge en prognose uden menneskelig vurdering.


@dataclass(frozen=True)
class DailyUse:
    day: date
    boxes: int | None
    stocked_out: bool = False

    def __post_init__(self):
        if self.boxes is not None and (type(self.boxes) is not int or self.boxes < 0):
            raise ValueError("Forbrug skal være et helt antal kasser på nul eller mere.")


@dataclass(frozen=True)
class Forecast:
    from_date: date
    through_date: date
    missing_days: int
    stockout_days: int
    boxes: int | None = None
    model_boxes: int | None = None
    baseline_boxes: int | None = None
    model_mae: float | None = None
    baseline_mae: float | None = None
    test_days: int = 0
    method: str | None = None
    warning: str | None = None
    unit: str = "kasser"
    model_version: str = "Lineær regression v1"


def demo_history(as_of: date) -> list[DailyUse]:
    """Afspil otte uger med opdigtet dagligt forbrug frem til dagen før demoen."""
    weeks = (
        (32, 32, 31, 25, 29, 32, 31),
        (34, 34, 33, 27, 30, 33, 33),
        (33, 36, 34, 30, 32, 35, 34),
        (37, 38, 37, 31, 35, 36, 37),
        (38, 40, 40, 32, 36, 38, 40),
        (41, 42, 40, 35, 39, 39, 40),
        (43, 44, 42, 38, 42, 43, 43),
        (45, 45, 46, 40, 43, 44, 45),
    )
    first = as_of - len(weeks) * WEEK
    return [
        DailyUse(first + index * WEEK + offset * DAY, boxes)
        for index, week in enumerate(weeks)
        for offset, boxes in enumerate(week)
    ]


def _features(day: date, first: date) -> list[int]:
    # Søndag er udgangspunktet. Modellen lærer én forskel for hver af de andre ugedage.
    return [(day - first).days, *(int(day.weekday() == weekday) for weekday in range(6))]


def forecast(history: Iterable[DailyUse], as_of: date, lead_days: int) -> Forecast:
    """Træn på seks uger, sammenlign på de næste to og brug det mest præcise bud."""
    if type(lead_days) is not int or not 1 <= lead_days <= 7:
        raise ValueError("Vælg en leveringstid på mellem 1 og 7 dage.")

    first = as_of - 8 * WEEK
    test_start = as_of - 2 * WEEK
    days = [first + offset * DAY for offset in range(56)]
    observations = [row for row in history if first <= row.day < as_of]
    by_day = {row.day: row for row in observations}
    measured = {
        row.day: row.boxes for row in by_day.values()
        if row.boxes is not None and not row.stocked_out
    }
    period = dict(
        from_date=as_of, through_date=as_of + (lead_days - 1) * DAY,
        missing_days=sum(day not in by_day for day in days)
        + sum(row.boxes is None and not row.stocked_out for row in by_day.values()),
        stockout_days=sum(row.stocked_out for row in by_day.values()),
    )
    if len(by_day) != len(observations):
        return Forecast(**period, warning="En dato optræder flere gange. Tjek forbrugstallene.")

    training = [day for day in days if day < test_start and day in measured]
    if len(training) < 28 or len({day.weekday() for day in training}) != 7:
        return Forecast(**period, warning="Der mangler forbrugstal til at lære et ugemønster.")

    model = LinearRegression().fit(
        [_features(day, first) for day in training], [measured[day] for day in training]
    )

    def predict(dates: list[date]) -> list[float]:
        values = model.predict([_features(day, first) for day in dates])
        return [max(0.0, float(value)) for value in values]

    ahead = [as_of + index * DAY for index in range(lead_days)]
    model_boxes = ceil(round(sum(predict(ahead)), 8))
    baseline_boxes = None
    if all(day - WEEK in measured for day in ahead):
        baseline_boxes = sum(measured[day - WEEK] for day in ahead)

    # Sammenlign metoderne på nøjagtig de samme dage med kendt forbrug.
    tested = [
        day for day in days
        if day >= test_start and day in measured and day - WEEK in measured
    ]
    model_mae = baseline_mae = None
    method, boxes = MODEL, model_boxes
    if tested:
        model_mae = mean(abs(value - measured[day]) for day, value in zip(tested, predict(tested)))
        baseline_mae = mean(abs(measured[day - WEEK] - measured[day]) for day in tested)
        if baseline_boxes is not None and baseline_mae <= model_mae + 1e-8:
            method, boxes = BASELINE, baseline_boxes

    warning = None
    if any(day not in measured for day in days[-7:]):
        warning = "Den seneste uge har en dag med udsolgt lager eller manglende forbrugstal."
    elif len(tested) < 7:
        warning = "Der er for få senere dage til at vurdere, hvor godt prognosen rammer."
    elif min(model_mae, baseline_mae) > MAX_DAILY_ERROR:
        warning = "Begge bud ramte i gennemsnit mere end 4 kasser ved siden af pr. dag."

    return Forecast(
        **period, boxes=boxes, method=method, model_boxes=model_boxes,
        baseline_boxes=baseline_boxes, test_days=len(tested), warning=warning,
        model_mae=round(model_mae, 2) if model_mae is not None else None,
        baseline_mae=round(baseline_mae, 2) if baseline_mae is not None else None,
    )
