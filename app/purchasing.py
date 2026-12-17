"""Indkøbsassistentens domæneservice. Salgstal er i hele kasser pr. måned."""
import csv
from calendar import monthrange
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from functools import cache
from hashlib import sha256
from math import ceil
from pathlib import Path
from statistics import linear_regression, mean
from zoneinfo import ZoneInfo

MONTHS = ("januar", "februar", "marts", "april", "maj", "juni",
          "juli", "august", "september", "oktober", "november", "december")
YEARS = tuple(range(2016, 2026))
DEMO_TODAY = date(2026, 11, 19)
DANISH_TIME = ZoneInfo("Europe/Copenhagen")
DELIVERY_FILE = Path(__file__).with_name("levering.csv")


def today_dk():
    return datetime.now(DANISH_TIME).date()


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


def forecast(sales, *, years_ahead=1):
    """Lær én årlig tendens og et sæsonudsving for hver måned for én vare."""
    years = range(len(sales))
    levels = [mean(year) for year in sales]
    slope, intercept = linear_regression(years, levels)
    level = intercept + slope * (len(sales) - 1 + years_ahead)
    # Forskellen på fx en typisk december og en typisk måned læres af tallene.
    average = mean(levels)
    return [max(0, round(level + mean(month) - average)) for month in zip(*sales, strict=True)]


def evaluate(sales):
    """Forudsig det sidste år, inden modellen får lov til at se det."""
    predicted = forecast(sales[:-1])
    actual = sales[-1]

    def error(guesses):
        return mean(abs(guess - value) for guess, value in zip(guesses, actual, strict=True))

    return {"model": error(predicted), "last_year": error(sales[-2])}


def rolling_errors(sales):
    """Fem års startgrundlag. Efter hver prøve indgår teståret i næste træning."""
    for index in range(5, len(YEARS)):
        for code, series in sales.items():
            predicted = forecast(series[:index])
            for month, (guess, previous, actual) in enumerate(
                zip(predicted, series[index - 1], series[index], strict=True), start=1
            ):
                yield YEARS[index], code, month, guess, previous, actual


@cache
def models(year):
    # Kun det uforanderlige demodatasæt og prognoserne genbruges mellem opslag.
    sales = read_sales(Path(__file__).with_name("demosalg.csv"))
    return {code: {"test": evaluate(series), "sales": series,
                   "forecast": forecast(series, years_ahead=year - YEARS[-1])}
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
    if terms.keys() != models(DEMO_TODAY.year).keys():
        raise ValueError("Hver vare i salgsprognosen skal have præcis én leverandøraftale.")
    return terms


def delivery_terms(product_id):
    # Historiske kort kan stadig vises. De udgåede varer indgår ikke i prognosen.
    if product_id in ("V10003", "V10004"):
        return {"lead_days": 7 if product_id == "V10003" else 5, "shelf_days": 35, "storage": "Køl"}
    return read_delivery_terms()[product_id]


def delivery_date(code, month, today):
    """Lever ved månedens start eller hurtigst muligt, hvis fristen er passeret."""
    lead = timedelta(days=delivery_terms(code)["lead_days"])
    return max(date(today.year, month, 1), today + lead)


@dataclass
class Supply:
    """Skeln mellem bestilte kasser og kasser, vi tør love kunden."""

    incoming: dict
    batches: dict
    uncertain: dict

    def available_by(self, code, day):
        return [(expiry, boxes) for arrival, expiry, boxes in self.batches.get(code, ())
                if arrival <= day.isoformat()]

    def review(self, code):
        orders = self.uncertain.get(code, [])
        # Et nyt ordrenummer, en anden restmængde eller en ny årsag kræver et nyt tjek.
        state = ",".join(f'{o["id"]}/{o["remaining"]}/{o["reason"]}' for o in orders)
        return {"check_orders": orders, "unconfirmed": sum(o["remaining"] for o in orders),
                "check_reference": sha256(state.encode()).hexdigest() if orders else None}


def supply(lots, orders, today):
    """Brug samme leveringsgrundlag til AI, forespørgsler og C5. Datoer er ÅÅÅÅ-MM-DD."""
    result = Supply({}, {}, {})
    for lot in lots:
        result.batches.setdefault(lot["product_id"], []).append((today, lot["expires_on"], lot["quantity"]))
    for order in orders:
        code = order["product_id"]
        remaining = order["remaining"]
        result.incoming[code] = result.incoming.get(code, 0) + remaining
        arrival, expiry = order["delivery_date"], order["expires_on"]
        if not arrival or not expiry:
            reason = "Mangler leveringsdato" if not arrival else "Mangler holdbarhed"
        elif arrival < today:
            reason = "Forsinket levering"
        elif expiry < arrival:
            reason = "Udløb før levering"
        else:
            result.batches.setdefault(code, []).append((arrival, expiry, remaining))
            continue
        result.uncertain.setdefault(code, []).append({"id": order["id"], "remaining": remaining, "reason": reason})
    return result


def cover_on_date(batches, commitments, quantity, wanted, planned):
    """Fordel kasser med kortest holdbarhed først. Brug kun leveringer, der er fremme på dagen."""
    remaining = sorted(batches, key=lambda batch: batch[1])
    for day, promised in commitments:
        for index, (arrival, expiry, boxes) in enumerate(remaining):
            if arrival <= day <= expiry:
                used = min(promised, boxes)
                remaining[index] = (arrival, expiry, boxes - used)
                promised -= used
                if not promised:
                    break

    # En eksisterende levering kan nå frem før et nyt køb. Find den første dag med nok kasser.
    days = {wanted, planned} | {arrival for arrival, _, _ in remaining if wanted < arrival < planned}
    for day in sorted(days):
        available = sum(boxes for arrival, expiry, boxes in remaining if arrival <= day <= expiry)
        if available >= quantity or day == planned:
            return day, min(quantity, available)


def usable_batches(batches, delivery, days, target, reserved):
    """Tag korteste holdbarhed først. To partier kan ikke dække det samme salg."""
    usable = []
    counted = 0
    for expiry, boxes in sorted(batches):
        days_left = (date.fromisoformat(expiry) - delivery).days + 1
        if days_left <= 0:
            continue
        if days_left < days:
            # Varer til åbne ordrer er allerede lovet væk. Resten sælges jævnt.
            capacity = reserved + target * days_left // days
            boxes = min(boxes, max(0, capacity - counted))
        usable.append((expiry, boxes))
        counted += boxes
    return usable


def coverage(batches, delivery, days, target, reserved, *, shipped=0, current_month=False):
    """Samme behov for nye kasser i appen og ved kontrol af en C5-linje."""
    usable = usable_batches(batches, delivery, days, target, reserved)
    covered = sum(boxes for _, boxes in usable)
    # Denne måneds åbne ordrer er en del af skønnet. I en senere måned
    # skal kasser lovet til kunder nu stadig trækkes fra det ledige lager.
    remaining = max(0, target - shipped)
    demand = max(remaining, reserved) if current_month else remaining + reserved
    return usable, covered, max(0, demand - covered)


def delivery_plan(code, month, today, quantity, target, *, batches=(), reserved=0, delivery=None):
    terms = delivery_terms(code)
    lead = timedelta(days=terms["lead_days"])
    delivery = delivery or delivery_date(code, month, today)
    expires = delivery + timedelta(days=terms["shelf_days"])

    # Kasser med kortere eller samme holdbarhed står først i køen. Allerede
    # lovede kasser går til eksisterende ordrer og tæller ikke som nye salg.
    ahead = sum(boxes for expiry, boxes in batches if delivery.isoformat() <= expiry <= expires.isoformat())
    ahead = max(0, ahead - reserved)
    days_in_month = monthrange(today.year, month)[1]
    sale_days = ceil((quantity + ahead) * days_in_month / target) if target and quantity else 0
    sale = delivery + timedelta(days=max(0, sale_days - 1))
    return {
        **terms, "order_by": (delivery - lead).isoformat(), "delivery_date": delivery.isoformat(),
        "sale_days": sale_days, "sale_date": sale.isoformat(), "expires_on": expires.isoformat(),
        "ahead": ahead, "can_buy": sale_days > 0 and sale <= expires,
    }


def plan(products, incoming, month, *, batches, scale=1, today=None, shipped=None):
    """Fratræk månedens udleveringer uden at ændre selve salgsprognosen."""
    if not 1 <= month <= 12:
        raise ValueError("Vælg en måned fra januar til december.")
    today = today or today_dk()
    shipped = shipped or {}
    items = []
    seasonal_rises = []
    totals = [0] * 12
    for product in products:
        code = product["id"]
        model = models(today.year).get(code)
        if not model:
            continue
        # Regn i kasser uden at ændre den model, vi deler mellem alle brugere.
        predicted = [count * scale for count in model["forecast"]]
        # Vis kun et gennemgående mønster, hvis vi har begge måneder i alle ti år.
        if month > 1 and all(year[month - 1] > year[month - 2] for year in model["sales"]):
            seasonal_rises.append(product["title"].lower())
        totals = [value + count for value, count in zip(totals, predicted, strict=True)]
        target = predicted[month - 1]
        previous = predicted[month - 2]
        if month == 1:
            december = model["sales"][-1] if today.year - 1 == YEARS[-1] else models(today.year - 1)[code]["forecast"]
            previous = december[-1] * scale
        on_order = incoming.get(code, 0)
        sold = shipped.get(code, 0)
        usable, covered, needed = coverage(batches.get(code, ()), delivery_date(code, month, today),
                                           monthrange(today.year, month)[1], target, product["reserved"],
                                           shipped=sold, current_month=month == today.month)
        items.append({
            "product_id": code, "product": product["title"], "supplier": product["supplier"],
            "stock": product["stock"], "reserved": product["reserved"], "held": product["held"],
            "excluded": product["stock"] - product["held"] + on_order - covered,
            "incoming": on_order, "target": target, "shipped": sold, "quantity": needed,
            **delivery_plan(code, month, today, needed, target,
                            batches=usable, reserved=product["reserved"]),
            "previous": previous,
            "history": [year[month - 1] * scale for year in model["sales"]],
            "test": {key: error * scale for key, error in model["test"].items()},
        })
    items.sort(key=lambda item: (-item["quantity"], item["product_id"]))
    return {"year": today.year, "month": month, "items": items, "totals": totals,
            "seasonal_rises": sorted(seasonal_rises)}
