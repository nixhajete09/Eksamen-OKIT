"""En fast øvehandel. Hvert trin kan vises igen, også midt i forløbet."""
from contextlib import contextmanager
from datetime import date

from sqlalchemy import text

from . import backend, c5, models

# I øvelsen svarer hvert salgstal i modellen til ti kasser.
SCALE = 10
C5_SAMPLE = c5.Line("C5-4711", 1, "V10001", "Nordhavn Fisk", 200, date(2026, 12, 1))

# Hver rolle har to handlinger og ser derefter resultatet på det tredje kort.
STEPS = {
    "indkoeb": ("forslag", "buy"),
    "modtagelse": ("levering", "receive"),
    "lager": ("placering", "place"),
    "salg": ("sell", "dispatch"),
    "oekonomi": ("betaling", "pay"),
}
CARDS = {
    "indkoeb": (None, "V10001", "I40002"),
    "modtagelse": ("I40002", "I40002", "P50002"),
    "lager": ("P50002", "P50002", "P50002"),
    "salg": ("K28475", "O58330", "O58330"),
    "oekonomi": ("O58330", "B60002", "B60002"),
}
TRADE = {
    "buy": {"product_id": "V10001", "month": "12", "quantity": "200"},
    "receive": {"purchase_id": "I40002", "lot": "FISK-02", "quantity": "200", "expires_on": "2026-12-31"},
    "place": {"lot_id": "P50002", "location": "Køl A3", "status": "Klar til salg"},
    "sell": {"customer_id": "K28475", "product_id": "V10001", "quantity": "120"},
    "dispatch": {"order_id": "O58330", "lot_id": "P50002", "quantity": "120"},
    "pay": {"order_id": "O58330"},
}


@contextmanager
def practice_stock(engine, *, scale=SCALE, today=None):
    with engine.connect().execution_options(demo_scale=scale, demo_date=today) as conn:
        # Kun forbindelsens egne, midlertidige tabeller er synlige. Ved lukning
        # rulles hele forsøget tilbage, også hvis en handling giver en fejl.
        conn.execute(text("SET LOCAL search_path TO pg_temp"))
        models.metadata.create_all(conn, checkfirst=False)
        models.seed(conn, scale=scale, today=today)
        yield conn


def exercise(engine, role, action=None, fields=None, *, from_c5=False):
    steps = STEPS[role]
    if action is not None and action not in steps:
        raise backend.Problem(403, "Vælg en opgave til din egen rolle.")
    step = 0
    error = False
    attempt = {}
    if action:
        step = steps.index(action)
        expected = TRADE.get(action, {})
        error = fields.keys() != expected.keys() or any(
            not isinstance(fields[k], str) or fields[k].strip().casefold() != v.casefold()
            for k, v in expected.items()
        )
        if error:
            # Vis kun trinets egne felter igen, så brugeren kan rette én ting ad gangen.
            attempt = {k: v for k, v in fields.items() if k in expected and isinstance(v, str) and len(v) <= 64}
        else:
            step += 1

    with practice_stock(engine) as conn:
        for person, tasks in STEPS.items():
            # Genskab kun de aftalte trin. Ingen frie felter eller roller fra browseren.
            for task in (tasks[:step] if person == role else tasks):
                if task == "buy" and from_c5:
                    backend.c5_orders(conn, person, [C5_SAMPLE], save=True)
                elif task in TRADE:
                    backend.HANDLERS[task](conn, person, TRADE[task])
            if person == role:
                break

        data = backend.dashboard(conn, role, month=12)
        card = CARDS[role][step]
        item = backend.detail(conn, role, card) if card else None
    roles = list(STEPS)
    index = roles.index(role)
    return {
        "data": data, "item": item, "step": step, "error": error, "exercise": True, "position": index + 1,
        "attempt": attempt, "from_c5": from_c5,
        "label_date": TRADE["receive"]["expires_on"],
        "action": steps[step] if step < 2 else None,
        "next_role": roles[index + 1] if index + 1 < len(roles) else None,
    }
