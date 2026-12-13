"""Indkøbsassistentens domæneservice. Salgstal er i hele kasser pr. måned."""
import csv
from calendar import monthrange
from datetime import date, datetime, timedelta
from functools import cache
from math import ceil
from pathlib import Path
from statistics import linear_regression, mean
from zoneinfo import ZoneInfo

MONTHS = ("januar", "februar", "marts", "april", "maj", "juni",
          "juli", "august", "september", "oktober", "november", "december")
YEARS = tuple(range(2016, 2026))
PLAN_YEAR = YEARS[-1] + 1
DEMO_TODAY = date(2026, 11, 19)
DELIVERY_FILE = Path(__file__).with_name("levering.csv")


def today_dk():
    return datetime.now(ZoneInfo("Europe/Copenhagen")).date()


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


@cache
def read_delivery_terms(path=DELIVERY_FILE):
    """Leverandørens opdigtede vilkår står for sig selv, adskilt fra salgstallene."""
    terms = {}
    with path.open(encoding="utf-8", newline="") as file:
        rows = csv.reader(file)
        if next(rows, []) != ["vare", "leveringsdage", "holdbarhedsdage", "opbevaring"]:
            raise ValueError("Tjek kolonnerne i leverandørfilen.")
        for code, lead, shelf, storage in rows:
            if code in terms or storage not in ("Køl", "Frost") or not all(
                days.isdecimal() and int(days) > 0 for days in (lead, shelf)
            ):
                raise ValueError(f"Tjek leverandørens vilkår for {code}.")
            terms[code] = {"lead_days": int(lead), "shelf_days": int(shelf), "storage": storage}
    if terms.keys() != models().keys():
        raise ValueError("Hver vare i salgsprognosen skal have præcis én leverandøraftale.")
    return terms


def delivery_terms(product_id):
    return read_delivery_terms()[product_id]


def delivery_plan(code, month, today, quantity, target, *, batches=(), reserved=0):
    """Planlæg levering til månedens start eller hurtigst muligt, hvis fristen er passeret."""
    terms = delivery_terms(code)
    year = max(PLAN_YEAR, today.year)
    lead = timedelta(days=terms["lead_days"])
    delivery = max(date(year, month, 1), today + lead)
    expires = delivery + timedelta(days=terms["shelf_days"])

    # Kasser med kortere eller samme holdbarhed står først i køen. Allerede
    # lovede kasser går til eksisterende ordrer og tæller ikke som nye salg.
    ahead = sum(boxes for expiry, boxes in batches if delivery.isoformat() <= expiry <= expires.isoformat())
    ahead = max(0, ahead - reserved)
    days_in_month = monthrange(year, month)[1]
    sale_days = ceil((quantity + ahead) * days_in_month / target) if target and quantity else 0
    sale = delivery + timedelta(days=max(0, sale_days - 1))
    return {
        **terms, "order_by": (delivery - lead).isoformat(), "delivery_date": delivery.isoformat(),
        "sale_days": sale_days, "sale_date": sale.isoformat(), "expires_on": expires.isoformat(),
        "ahead": ahead, "can_buy": sale_days > 0 and sale <= expires,
    }


def plan(products, incoming, month, *, scale=1, today=None, batches=None):
    """Næste måneds nye salg skal dækkes ud over det, som er lovet væk."""
    if not 1 <= month <= 12:
        raise ValueError("Vælg en måned fra januar til december.")
    today = today or today_dk()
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
        needed = max(0, target + product["reserved"] - usable - on_order)
        items.append({
            "product_id": code, "product": product["title"], "supplier": product["supplier"],
            "stock": product["stock"], "reserved": product["reserved"], "held": product["held"],
            "incoming": on_order, "target": target, "quantity": needed,
            **delivery_plan(code, month, today, needed, target,
                            batches=(batches or {}).get(code, ()), reserved=product["reserved"]),
            "previous": predicted[month - 2] if month > 1 else model["sales"][-1][-1] * scale,
            "history": [year[month - 1] * scale for year in model["sales"]],
            "test": {key: error * scale for key, error in model["test"].items()},
        })
    items.sort(key=lambda item: (-item["quantity"], item["product_id"]))
    return {"year": PLAN_YEAR, "month": month, "items": items, "totals": totals,
            "seasonal_rises": sorted(seasonal_rises)}
