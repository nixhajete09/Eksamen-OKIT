"""Indkøbsassistentens domæneservice. Salgstal er i hele kasser pr. måned."""
import csv
from functools import cache
from pathlib import Path
from statistics import linear_regression, mean

MONTHS = ("januar", "februar", "marts", "april", "maj", "juni",
          "juli", "august", "september", "oktober", "november", "december")
YEARS = tuple(range(2016, 2026))
PLAN_YEAR = YEARS[-1] + 1


def read_sales(path):
    """Et manglende salgstal må ikke blive fortolket som nul solgte kasser."""
    sales = {}
    with path.open(encoding="utf-8", newline="") as file:
        rows = csv.reader(file)
        if next(rows, []) != ["vare", "år", *(name[:3] for name in MONTHS)]:
            raise ValueError("Salgstallene skal følge månederne fra januar til december.")
        for product, year, *months in rows:
            series = sales.setdefault(product, {})
            if int(year) in series or len(months) != 12 or not all(n.isdecimal() for n in months):
                raise ValueError(f"Tjek de 12 månedstal for {product} i {year}.")
            series[int(year)] = tuple(map(int, months))
    if not sales or any(sorted(series) != list(YEARS) for series in sales.values()):
        raise ValueError("Hver vare skal have ti hele salgsår fra 2016 til 2025.")
    return {product: [series[y] for y in YEARS] for product, series in sales.items()}


def forecast(sales):
    """Lær én årlig tendens og et sæsonudsving for hver måned for én vare."""
    years = range(len(sales))
    levels = [mean(year) for year in sales]
    slope, intercept = linear_regression(years, levels)
    next_level = intercept + slope * len(sales)
    # Forskellen på fx en typisk december og en typisk måned læres af tallene.
    average = mean(levels)
    return [max(0, round(next_level + mean(month) - average)) for month in zip(*sales, strict=True)]


def evaluate(sales):
    """Forudsig det sidste år, inden modellen får lov til at se det."""
    predicted = forecast(sales[:-1])
    actual = sales[-1]

    def error(guesses):
        return mean(abs(guess - value) for guess, value in zip(guesses, actual, strict=True))

    return {"model": error(predicted), "last_year": error(sales[-2])}


@cache
def models():
    # Kun det uforanderlige demodatasæt og prognoserne genbruges mellem opslag.
    sales = read_sales(Path(__file__).with_name("demosalg.csv"))
    return {code: {"test": evaluate(series), "forecast": forecast(series), "sales": series}
            for code, series in sales.items()}


def plan(products, incoming, month, *, scale=1):
    """Næste måneds nye salg skal dækkes ud over det, som er lovet væk."""
    if not 1 <= month <= 12:
        raise ValueError("Vælg en måned fra januar til december.")
    items = []
    seasonal_rises = []
    totals = [0] * 12
    for product in products:
        code = product["id"]
        model = models().get(code)
        if not model:
            continue
        # Regn i kasser uden at ændre den model, vi deler mellem alle brugere.
        predicted = [count * scale for count in model["forecast"]]
        # Vis kun et gennemgående mønster, hvis vi har begge måneder i alle ti år.
        if month > 1 and all(year[month - 1] > year[month - 2] for year in model["sales"]):
            seasonal_rises.append(product["title"].lower())
        totals = [value + count for value, count in zip(totals, predicted, strict=True)]
        target = predicted[month - 1]
        on_order = incoming.get(code, 0)
        usable = product["stock"] - product["held"]
        needed = target + product["reserved"] - usable - on_order
        items.append({
            "product_id": code, "product": product["title"], "supplier": product["supplier"],
            "stock": product["stock"], "reserved": product["reserved"], "held": product["held"],
            "incoming": on_order, "target": target, "quantity": max(0, needed),
            "previous": predicted[month - 2] if month > 1 else model["sales"][-1][-1] * scale,
            "history": [year[month - 1] * scale for year in model["sales"]],
            "test": {key: error * scale for key, error in model["test"].items()},
        })
    items.sort(key=lambda item: (-item["quantity"], item["product_id"]))
    return {"year": PLAN_YEAR, "month": month, "items": items, "totals": totals,
            "seasonal_rises": sorted(seasonal_rises)}
