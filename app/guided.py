"""Kundens forespørgsel. Hvert trin genskabes på et privat øvelager."""
from dataclasses import dataclass
from datetime import date

from . import backend, demo

START = date(2026, 12, 15)
DELIVERY = date(2026, 12, 26)


@dataclass(frozen=True)
class Step:
    role: str
    title: str
    action: str
    fields: dict
    inputs: tuple = ()


# Kun de viste felter skal udfyldes. Alle numre og handlinger kommer fra øvelsen.
STEPS = {
    "kunde": Step("salg", "Send kundens ønske til Indkøb", "request", {
        "product_id": "V10001", "customer_id": "K28475", "quantity": "22", "needed_on": "2026-12-26",
    }, ("product_id", "quantity", "needed_on")),
    "lagerbehov": Step("lager", "Tjek, om oksekødet kan nå frem", "request", {
        "product_id": "V10005", "quantity": "26", "needed_on": "2026-12-19", "comment": "Ekstra til juleugen",
    }, ("product_id", "quantity", "needed_on")),
    "frist": Step("indkoeb", "Gennemgå de tre forespørgsler", "decide", {
        "demand_id": "F70002", "decision": "decline",
    }),
    "forslag": Step("indkoeb", "Vurdér AI-forslaget til fiskefilet", "buy", {
        "product_id": "V10001", "month": "12", "quantity": "20", "delivery_date": "2026-12-26",
    }),
    "daekning": Step("indkoeb", "Bekræft, at kunden kan få sine 22 kasser", "decide", {
        "demand_id": "F70001", "decision": "covered", "delivery_date": "2026-12-26",
    }),
    "modtag": Step("modtagelse", "Tæl kasserne, og aflæs datoen", "receive", {
        "purchase_id": "I40002", "lot": "FISK-02", "quantity": "20", "expires_on": "2027-01-23",
    }, ("lot", "quantity", "expires_on")),
    "placering": Step("lager", "Placér de to paller på køl", "place", {
        "lot_id": "P50002", "locations": ["Køl A2", "Køl B3"], "status": "Klar til salg",
    }, ("locations", "status")),
    "ordre": Step("salg", "Opret ordren fra forespørgslen", "sell", {
        "customer_id": "K28475", "product_id": "V10001", "quantity": "22", "demand_id": "F70001",
    }),
    "parti": Step("salg", "Tag det parti, der udløber først", "dispatch", {
        "order_id": "O58330", "lot_id": "P50002", "quantity": "20",
    }),
    "rest": Step("salg", "Udlevér de sidste to kasser", "dispatch", {
        "order_id": "O58330", "lot_id": "P50001", "quantity": "2",
    }),
    "afstem": Step("oekonomi", "Afstem ordren med indbetalingen", "pay", {"order_id": "O58330"}),
    "slut": Step("oekonomi", "Handlen er afsluttet", "", {}),
}
ORDER = tuple(STEPS)
STAGES = ("kunde", "lagerbehov", "frist", "modtag", "placering", "ordre", "afstem")
ROUTE = tuple(STEPS[key].role for key in STAGES)
PATHS = {"/Guide/" + key: key for key in ORDER}


def stage(key):
    return sum(ORDER.index(start) <= ORDER.index(key) for start in STAGES)


def check(key, role):
    if key not in STEPS:
        raise backend.Problem(404, "Dette trin findes ikke.")
    if STEPS[key].role != role:
        raise backend.Problem(403, "Log ind med den rolle, der skal tage dette trin.")
    return STEPS[key]


def matches(step, fields):
    if set(fields) != set(step.inputs):
        return False
    for name in step.inputs:
        value = fields[name]
        if isinstance(value, str):
            value = value.strip()
            if name == "lot":
                value = value.upper()
        if value != step.fields[name]:
            return False
    return True


def screen(engine, key, role, *, attempt=None):
    step = check(key, role)
    with demo.practice_stock(engine, scale=1, today=START) as conn:
        for name, previous in STEPS.items():
            if name == "modtag":
                conn.execution_options(demo_date=DELIVERY)
            if name == key:
                break
            backend.HANDLERS[previous.action](conn, previous.role, previous.fields)
        data = backend.dashboard(conn, role, month=12, review=role == "indkoeb")
        if key in ("parti", "rest"):
            data["order"] = backend.detail(conn, role, step.fields["order_id"])
        # Øvelsens kvittering viser resultatet af den samme beregning som hos Indkøb.
        if key == "slut":
            plan = backend._purchase_plan(conn, "indkoeb", 12)
            data["result"] = next(p for p in plan["items"] if p["product_id"] == "V10001")
    return {
        "exercise": True, "key": key, "step": step, "data": data, "position": stage(key),
        "attempt": attempt or {}, "error": attempt is not None, "sequence": ROUTE,
    }
