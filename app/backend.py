"""Den samme ordre, vare og kunde på tværs af fem arbejdsopgaver."""
import hashlib
import json
import re
from calendar import monthrange
from contextlib import nullcontext
from datetime import date
from uuid import UUID

from sqlalchemy import Connection, func, select, text

from . import analytics, c5, purchasing
from . import models as db
from .domain import SalesOrder, StorageLocation
from .security import ROLES


def initialize(engine):
    db.initialize(engine)
    refresh_december(engine, setup=True)


def refresh_december(engine, *, setup=False):
    """Opdatér også på en ny dag, selv når ingen har ændret lageret."""
    with engine.begin() as conn:
        conn.execute(text("SELECT pg_advisory_xact_lock(hashtext('mbfood.platform.write'))"))
        if setup:
            analytics.initialize(conn)
        analytics.refresh(conn, _purchase_plan(conn, "indkoeb", 12))


def _today(conn):
    # Øvelsen er et fast forløb, fælleslageret følger den danske kalender.
    return purchasing.DEMO_TODAY if conn.get_execution_options().get("demo_scale") else purchasing.today_dk()


KINDS = {
    "vare": ("V", "Varer"), "indkoeb": ("I", "Indkoeb"), "parti": ("P", "Partier"),
    "kunde": ("K", "Kunder"), "ordre": ("O", "Ordre"), "betaling": ("B", "Betalinger"),
}
READ = {
    "indkoeb": ("vare", "indkoeb", "parti"),
    "modtagelse": ("indkoeb", "vare", "parti"),
    "lager": ("parti", "vare", "indkoeb"),
    "salg": ("kunde", "ordre", "vare", "parti", "betaling"),
    "oekonomi": ("betaling", "ordre", "kunde"),
}
WRITE = {"buy": "indkoeb", "receive": "modtagelse", "place": "lager",
         "customer": "salg", "sell": "salg", "dispatch": "salg", "pay": "oekonomi"}
LOT_STATUSES = ("Modtaget", "Klar til salg", "Til kontrol")


class Problem(ValueError):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


# Hver række er en side i platformen. Et resttal beregnes ud fra de registrerede bevægelser.
QUERIES = {
    "vare": """
        SELECT p.id, p.name AS title, p.supplier, p.price_ore,
               coalesce(l.stock, 0) AS stock, coalesce(l.ready, 0) AS ready,
               coalesce(l.held, 0) AS held, coalesce(s.reserved, 0) AS reserved
        FROM mb_products p
        LEFT JOIN (
            SELECT i.product_id, sum(l.quantity) AS stock,
                   sum(CASE WHEN l.status = 'Til kontrol' OR l.expires_on IS NULL OR l.expires_on < :today
                            THEN l.quantity ELSE 0 END) AS held,
                   sum(CASE WHEN l.status = 'Klar til salg' AND l.expires_on >= :today
                            THEN l.quantity ELSE 0 END) AS ready
            FROM mb_lots l JOIN mb_purchases i ON i.id = l.purchase_id GROUP BY i.product_id
        ) l ON l.product_id = p.id
        LEFT JOIN (
            SELECT s.product_id, sum(s.ordered - coalesce(d.shipped, 0)) AS reserved
            FROM mb_sales s LEFT JOIN (
                SELECT sale_id, sum(quantity) AS shipped FROM mb_shipments GROUP BY sale_id
            ) d ON d.sale_id = s.id GROUP BY s.product_id
        ) s ON s.product_id = p.id""",
    "indkoeb": """
        SELECT i.id, p.name AS title, p.supplier, i.product_id, i.ordered, i.created_at,
               i.c5_reference, i.delivery_date, i.sale_date, i.expires_on,
               i.sale_date + greatest(0, :today - i.delivery_date) AS required_until,
               coalesce(l.received, 0) AS received
        FROM mb_purchases i JOIN mb_products p ON p.id = i.product_id
        LEFT JOIN (
            SELECT purchase_id, sum(received) AS received FROM mb_lots GROUP BY purchase_id
        ) l ON l.purchase_id = i.id""",
    "parti": """
        SELECT lots.*, eligible AND row_number() OVER (
            PARTITION BY product_id, eligible ORDER BY expires_on, id
        ) = 1 AS fefo_first
        FROM (
            SELECT l.id, l.label AS title, l.label, p.name AS product, i.product_id,
                   l.purchase_id, l.received, l.quantity, l.location, l.status, l.expires_on,
                   l.expires_on IS NOT NULL AND l.expires_on < :today AS expired,
                   l.status = 'Klar til salg' AND l.quantity > 0 AND
                       l.expires_on IS NOT NULL AND l.expires_on >= :today AS eligible
            FROM mb_lots l JOIN mb_purchases i ON i.id = l.purchase_id
            JOIN mb_products p ON p.id = i.product_id
        ) lots""",
    "kunde": "SELECT id, name AS title FROM mb_customers",
    "ordre": """
        SELECT s.id, p.name AS title, c.name AS customer, s.customer_id, s.product_id,
               s.ordered, s.price_ore, s.created_at, b.id AS payment_id, coalesce(d.shipped, 0) AS shipped
        FROM mb_sales s JOIN mb_products p ON p.id = s.product_id
        JOIN mb_customers c ON c.id = s.customer_id JOIN mb_payments b ON b.order_id = s.id
        LEFT JOIN (
            SELECT sale_id, sum(quantity) AS shipped FROM mb_shipments GROUP BY sale_id
        ) d ON d.sale_id = s.id""",
    "betaling": """
        SELECT b.id, c.name AS title, b.amount_ore, b.paid_at, b.order_id, s.customer_id
        FROM mb_payments b JOIN mb_sales s ON s.id = b.order_id
        JOIN mb_customers c ON c.id = s.customer_id""",
}

REFERENCES = {"product_id": "vare", "purchase_id": "indkoeb", "customer_id": "kunde",
              "order_id": "ordre", "payment_id": "betaling"}


def _id(kind, number):
    return KINDS[kind][0] + str(number)


def _number(kind, value):
    prefix = KINDS[kind][0]
    value = str(value).strip().upper()
    if not re.fullmatch(prefix + r"[1-9][0-9]{0,9}", value):
        raise Problem(422, f"Angiv et nummer, der starter med {prefix}, efterfulgt af cifre.")
    number = int(value[1:])
    if number > 2147483647:
        raise Problem(422, "Nummeret er for langt.")
    return number


def _access(role):
    if role not in ROLES:
        raise Problem(403, "Log ind for at åbne platformen.")
    return READ[role]


def _money(ore):
    return f"{ore // 100:,}".replace(",", ".") + f",{ore % 100:02d} kr."


def _sales_order(row):
    return SalesOrder(row["id"], row["ordered"], row["price_ore"], row["shipped"])


def _present(kind, row):
    data = dict(row)
    data["id"] = _id(kind, data["id"])
    data["kind"] = kind
    data["path"] = "/" + KINDS[kind][1] + "/" + data["id"]
    for field, referenced in REFERENCES.items():
        if field in data:
            data[field] = _id(referenced, data[field])
    if kind in ("indkoeb", "parti"):
        data["storage"] = purchasing.delivery_terms(data["product_id"])["storage"]
        for field in ("delivery_date", "sale_date", "expires_on", "required_until"):
            if data.get(field):
                data[field] = data[field].isoformat()
    if kind == "vare":
        data["available"] = max(0, data["ready"] - data["reserved"])
        data["status"] = f'{data["stock"]} på lager'
    elif kind == "indkoeb":
        data["remaining"] = data["ordered"] - data["received"]
        data["status"] = ("Modtaget" if not data["remaining"] else
                          "Delvist modtaget" if data["received"] else "Bestilt")
    elif kind == "ordre":
        order = _sales_order(data)
        data["remaining"] = order.remaining
        data["total_ore"] = order.total_ore
        data["status"] = ("Udleveret" if not data["remaining"] else
                          "Delvist udleveret" if data["shipped"] else "Afventer udlevering")
    elif kind == "betaling":
        data["status"] = "Betalt" if data["paid_at"] else "Ubetalt"
    elif kind == "kunde":
        data["status"] = "Kunde"
    return data


def _rows(conn, kind, condition="", limit=None, **values):
    # Betingelserne kommer udelukkende fra koden herunder. Brugerværdier er parametre.
    sql = "SELECT * FROM (" + QUERIES[kind] + ") AS a"
    if condition:
        sql += " WHERE " + condition
    sql += " ORDER BY id DESC"
    if limit is not None:
        sql += " LIMIT :limit"
        values["limit"] = limit
    return [_present(kind, row) for row in conn.execute(text(sql), values | {"today": _today(conn)}).mappings()]


def _next_lot(conn, product_id):
    rows = _rows(conn, "parti", "product_id = :product AND fefo_first", product=_number("vare", product_id))
    return rows[0] if rows else None


def _one(conn, kind, number):
    rows = _rows(conn, kind, "id = :number", number=number)
    if not rows:
        raise Problem(404, "Vi kunne ikke finde siden med det nummer.")
    return rows[0]


def _purchase_plan(conn, role, month):
    if role != WRITE["buy"]:
        raise Problem(403, "Kun indkøberen kan se og godkende indkøbsforslag.")
    if not re.fullmatch(r"[1-9]|1[0-2]", str(month)):
        raise Problem(422, "Vælg en måned fra januar til december.")
    today = _today(conn)
    incoming, batches = _supply(conn, lambda code: purchasing.delivery_date(code, int(month), today))
    # Kun øvelsens forbindelse bruger større mængder, både ved visning og ved køb.
    scale = conn.get_execution_options().get("demo_scale", 1)
    return purchasing.plan(_rows(conn, "vare"), incoming, int(month), scale=scale, today=today, batches=batches)


def _supply(conn, delivery):
    """Hvilke partier og åbne indkøb er til rådighed ved næste levering?"""
    incoming, batches = {}, {}
    for lot in _rows(conn, "parti", "quantity > 0 AND status <> 'Til kontrol' AND expires_on >= :today"):
        batches.setdefault(lot["product_id"], []).append((lot["expires_on"], lot["quantity"]))
    for order in _rows(conn, "indkoeb", "ordered > received"):
        product = order["product_id"]
        incoming[product] = incoming.get(product, 0) + order["remaining"]
        start = delivery(product)
        if order["expires_on"] and order["delivery_date"] and order["delivery_date"] <= start.isoformat():
            batches.setdefault(product, []).append((order["expires_on"], order["remaining"]))
    return incoming, batches


def purchase_plan(engine, role, month):
    with engine.connect().execution_options(isolation_level="REPEATABLE READ") as conn:
        return _purchase_plan(conn, role, month)


def _visible(role, row):
    if role not in ("salg", "oekonomi") and "price_ore" in row:
        return {key: value for key, value in row.items() if key != "price_ore"}
    return row


def _read(source):
    """Øvelsen har allerede en åben forbindelse til sine egne tabeller."""
    if isinstance(source, Connection):
        return nullcontext(source)
    return source.connect().execution_options(isolation_level="REPEATABLE READ")


def receiving_board(engine, role):
    """Åbne indkøb og dagens modtagelser på det fælles lager."""
    if role != "modtagelse":
        raise Problem(403, "Tavlen er kun for varemodtagere.")
    with _read(engine) as conn:
        today = _today(conn)
        orders = _rows(conn, "indkoeb", "ordered > received")
        orders.sort(key=lambda row: row["delivery_date"] or "9999-12-31")
        # Hvert modtaget parti har én modtagelseshændelse. Noter og flytninger tæller ikke.
        received = conn.execute(text("""
            SELECT 'P' || l.id AS id, 'I' || l.purchase_id AS purchase_id, l.label,
                   l.received, p.name AS title, h.created_at
            FROM mb_lots l JOIN mb_purchases i ON i.id = l.purchase_id
            JOIN mb_products p ON p.id = i.product_id
            JOIN mb_history h ON h.card_id = 'P' || l.id
            WHERE h.role = 'modtagelse' AND h.kind = 'event'
              AND (h.created_at AT TIME ZONE 'Europe/Copenhagen')::date = :today
            ORDER BY h.created_at DESC, l.id DESC
        """), {"today": today}).mappings().all()
    return {
        "today": today,
        "due": [i for i in orders if i["delivery_date"] == today.isoformat()],
        "other": [i for i in orders if i["delivery_date"] != today.isoformat()],
        "received": received,
    }


def dashboard(engine, role, month=None):
    kinds = _access(role)
    with _read(engine) as conn:
        lists = {kind: [_visible(role, row) for row in _rows(conn, kind, limit=100)] for kind in kinds}
        counts = {kind: conn.scalar(text("SELECT count(*) FROM (" + QUERIES[kind] + ") a"),
                                    {"today": _today(conn)}) for kind in kinds}
        plan = _purchase_plan(conn, role, month) if role == "indkoeb" and month is not None else None
    return {"role": role, "lists": lists, "counts": counts, "plan": plan}


def search(engine, role, query=""):
    kinds = _access(role)
    query = str(query).strip()
    if len(query) > 160 or "\x00" in query:
        raise Problem(422, "Søg med højst 160 tegn.")
    if "/" in query:
        query = query.rstrip("/").rsplit("/", 1)[-1]
    result = []
    with engine.connect() as conn:
        for kind in kinds:
            columns = {
                "vare": "supplier", "indkoeb": "supplier, c5_reference", "parti": "product, location, status",
                "ordre": "customer", "betaling": "'B' || id", "kunde": "title",
            }[kind]
            condition = f"position(lower(:q) in lower(concat_ws(' ', :prefix || CAST(id AS text), title, {columns}))) > 0"
            rows = _rows(conn, kind, condition, limit=50, q=query, prefix=KINDS[kind][0])
            result.extend(_visible(role, row) for row in rows)
    return result


FIELD_LABELS = {
    "vare": [("supplier", "Forhandler"), ("stock", "På lager"), ("ready", "Klar til salg"),
             ("reserved", "Lovet til kunder"), ("available", "Ledige til nye salg"), ("price_ore", "Pris pr. kasse")],
    "indkoeb": [("supplier", "Forhandler"), ("ordered", "Bestilte kasser"), ("received", "Modtaget"), ("remaining", "Mangler")],
    "parti": [("product", "Vare"), ("location", "Lagerplads"), ("status", "Status"),
              ("received", "Modtaget i alt"), ("quantity", "Kasser tilbage")],
    "kunde": [("title", "Kundenavn")],
    "ordre": [("customer", "Kunde"), ("ordered", "Bestilte kasser"), ("shipped", "Udleveret"),
              ("remaining", "Klar til udlevering"), ("total_ore", "Ordrebeløb")],
    "betaling": [("order_id", "Salgsordre"), ("amount_ore", "Beløb"), ("status", "Betalingsstatus")],
}


def _card_key(role, id):
    """Et kort har samme adgangskrav ved opslag og ved nye noter."""
    kinds = _access(role)
    value = str(id).strip().upper()
    kind = next((name for name, pair in KINDS.items() if value.startswith(pair[0])), None)
    if kind is None:
        raise Problem(404, "Nummeret passer ikke til en side.")
    if kind not in kinds:
        raise Problem(403, "Din rolle har ikke adgang til denne side.")
    return kind, _number(kind, value)


def _history(conn, card_id, before):
    page_size = 20
    query = select(db.history).where(db.history.c.card_id == card_id)
    if before is not None:
        query = query.where(db.history.c.id < before)
    rows = conn.execute(query.order_by(db.history.c.id.desc()).limit(page_size + 1)).mappings().all()
    entries = [dict(row) for row in rows[:page_size]]
    older = entries[-1]["id"] if len(rows) > page_size else None
    return entries, older


def detail(engine, role, id, *, before=None):
    kind, number = _card_key(role, id)
    kinds = READ[role]
    with _read(engine) as conn:
        row = _visible(role, _one(conn, kind, number))
        row["history"], row["older"] = _history(conn, row["id"], before)
        links = []

        def related(target, condition, **params):
            if target in kinds:
                links.extend(_visible(role, x) for x in _rows(conn, target, condition, **params))

        for field, target in REFERENCES.items():
            if field in row:
                related(target, "id = :number", number=_number(target, row[field]))
        if kind == "vare":
            for target in ("indkoeb", "parti", "ordre"):
                related(target, "product_id = :number", number=number)
        elif kind == "kunde":
            related("ordre", "customer_id = :number", number=number)
        elif kind == "indkoeb":
            related("parti", "purchase_id = :number", number=number)
        elif kind == "parti":
            related("ordre", "id IN (SELECT sale_id FROM mb_shipments WHERE lot_id = :number)", number=number)
        elif kind == "ordre":
            if role == "salg":
                first = _next_lot(conn, row["product_id"]) if row["remaining"] else None
                row["next_lot"] = first
                row["next_lot_id"] = first["id"] if first else None
                row["next_lot_quantity"] = min(row["remaining"], first["quantity"]) if first else 0
            related("parti", "id IN (SELECT lot_id FROM mb_shipments WHERE sale_id = :number)", number=number)
        row["fields"] = [(label, _money(row[field]) if field.endswith("_ore") else row[field])
                         for field, label in FIELD_LABELS[kind] if field in row]
        row["links"] = links
    return row


def metrics(engine):
    """Driftsoverblikket læser kun fire tal for hele lageret."""
    with engine.connect().execution_options(isolation_level="REPEATABLE READ") as conn:
        return {
            "lagerkasser": conn.scalar(select(func.coalesce(func.sum(db.lots.c.quantity), 0))),
            "aabne_koeb": conn.scalar(text("SELECT count(*) FROM (" + QUERIES["indkoeb"] + ") a WHERE ordered > received"),
                                      {"today": _today(conn)}),
            "aabne_salg": conn.scalar(text("SELECT count(*) FROM (" + QUERIES["ordre"] + ") a WHERE ordered > shipped")),
            "ubetalte_ordrer": conn.scalar(select(func.count()).select_from(db.payments).where(db.payments.c.paid_at.is_(None))),
        }


def _label(value, maximum, field):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= maximum or any(ord(c) < 32 for c in value):
        raise Problem(422, f"Angiv {field} med 1 til {maximum} tegn.")
    return value.strip()


def _quantity(value):
    if not isinstance(value, (str, int)) or not re.fullmatch(r"[1-9][0-9]{0,5}", str(value)):
        raise Problem(422, "Angiv et helt antal kasser mellem 1 og 999.999.")
    return int(value)


def _result(kind, number, message):
    id = _id(kind, number)
    return {"id": id, "path": f"/{KINDS[kind][1]}/{id}", "message": message}


def _record(conn, role, message, *cards, kind="event"):
    """Gem opdateringen sammen med den ændring, den beskriver."""
    conn.execute(db.history.insert(), [
        {"card_id": card, "role": role, "kind": kind, "text": message} for card in cards
    ])


def _note(conn, role, fields):
    kind, number = _card_key(role, fields["card_id"])
    card = _one(conn, kind, number)
    value = fields["text"]
    if not isinstance(value, str):
        raise Problem(422, "Skriv en note som tekst.")
    value = value.replace("\r\n", "\n").strip()
    if not 1 <= len(value) <= 1000 or any(ord(c) < 32 and c != "\n" for c in value):
        raise Problem(422, "Skriv en note på 1 til 1.000 tegn.")
    _record(conn, role, value, card["id"], kind="note")
    return _result(kind, number, "Noten er gemt.")


def _boxes(count):
    return "1 kasse" if count == 1 else f"{count} kasser"


def _buy(conn, role, fields):
    # Genberegn under samme lås som selve købet. En anden kan have bestilt i mellemtiden.
    plan = _purchase_plan(conn, role, fields["month"])
    proposal = next((p for p in plan["items"] if p["product_id"] == fields["product_id"]), None)
    if not proposal:
        raise Problem(422, "Vælg en vare fra indkøbsassistenten.")
    if "year" in fields and str(fields["year"]) != str(plan["year"]):
        raise Problem(409, "Planåret er skiftet. Åbn overblikket igen før køb.")
    if _quantity(fields["quantity"]) != proposal["quantity"]:
        raise Problem(409, "Antallet passer ikke længere til forslaget. Åbn overblikket igen før køb.")
    if not proposal["can_buy"]:
        raise Problem(409, "Købet er stoppet. Varen kan ikke forventes solgt inden udløb.")
    month = purchasing.MONTHS[plan["month"] - 1]
    # Andre roller må følge købet på kortet. Prognosen er kun til indkøberen.
    message = (f'Bestilte {_boxes(proposal["quantity"])} {proposal["product"].lower()} hos {proposal["supplier"]} '
               f'til {month} {plan["year"]} efter indkøbsassistentens forslag.')
    return _save_purchase(conn, role, proposal, message)


def _save_purchase(conn, role, proposal, message, *, reference=None):
    number = conn.scalar(db.purchases.insert().values(
        product_id=_number("vare", proposal["product_id"]), ordered=proposal["quantity"],
        delivery_date=date.fromisoformat(proposal["delivery_date"]), c5_reference=reference,
        sale_date=date.fromisoformat(proposal["sale_date"]), expires_on=date.fromisoformat(proposal["expires_on"]),
    ).returning(db.purchases.c.id))
    _record(conn, role, message, _id("indkoeb", number), proposal["product_id"])
    return _result("indkoeb", number, message)


def c5_sample(engine):
    """Et realistisk eksempel fra dagens plan. Samme prøvefil kan vises igen efter gem."""
    today = purchasing.today_dk()
    order = f"C5-{today:%Y%m%d}"
    with engine.connect() as conn:
        prior = _rows(conn, "indkoeb", "c5_reference = :ref", ref=order + "/1")
        if prior:
            item = prior[0]
            return c5.Line(order, 1, item["product_id"], item["supplier"], item["ordered"],
                           date.fromisoformat(item["delivery_date"]))
        # Brug den måned, hvor varerne faktisk kommer, også ved levering efter nytår.
        for product in reversed(_rows(conn, "vare")):
            code = product["id"]
            day = purchasing.delivery_date(code, 12, today)
            _, batches = _supply(conn, lambda _, day=day: day)
            _, _, needed = _c5_need(conn, product, day, batches.get(code, []))
            if needed:
                return c5.Line(order, 1, code, product["supplier"], needed, day)
    raise Problem(409, "Behovet er dækket. Vælg øvelsen med 200 kasser i stedet.")


def _c5_need(conn, product, day, batches):
    target = purchasing.models(day.year)[product["id"]]["forecast"][day.month - 1]
    target *= conn.get_execution_options().get("demo_scale", 1)
    usable, _, needed = purchasing.coverage(batches, day, monthrange(day.year, day.month)[1],
                                            target, product["reserved"])
    return target, usable, needed


def _c5_purchase(conn, line, product, batches):
    """C5 oplyser leveringsdatoen. Assistenten vurderer holdbarhed ved netop den levering."""
    day = line.delivery
    if not 0 <= (day - _today(conn)).days <= 365:
        raise Problem(422, f"{line.reference}. Vælg en levering fra i dag og højst 365 dage frem.")
    code = line.product_id
    target, usable, needed = _c5_need(conn, product, day, batches)
    if line.quantity > needed:
        raise Problem(409, f"{line.reference}. Vi mangler kun {needed} kasser. Tjek antal og enhed i filen.")
    dates = purchasing.delivery_plan(code, day.month, day, line.quantity, target, delivery=day,
                                     batches=usable, reserved=product["reserved"])
    if not dates["can_buy"]:
        raise Problem(409, f"{line.reference}. Varen kan ikke forventes solgt inden udløb. Tjek antal og dato.")
    return {"product_id": code, "product": product["title"], "quantity": line.quantity, **dates}


def c5_dates(rows):
    return ",".join(f'{row["sale_date"]}/{row["expires_on"]}' for row in rows)


def c5_orders(conn, role, lines, *, save=False, expected_dates=None):
    """Tjek igen ved godkendelse. Gem alle nye linjer samlet eller ingen af dem."""
    if role != WRITE["buy"]:
        raise Problem(403, "Kun indkøberen må læse C5-filer.")
    if save:
        conn.execute(text("SELECT pg_advisory_xact_lock(hashtext('mbfood.platform.write'))"))
    products = {p["id"]: p for p in _rows(conn, "vare")}
    rows = []
    pending = {}
    for line in sorted(lines, key=lambda row: row.delivery):
        product = products.get(line.product_id)
        if not product or product["supplier"] != line.supplier:
            raise Problem(422, f"{line.reference}. Varenummer og leverandør skal passe til samme vare i appen.")
        prior = _rows(conn, "indkoeb", "c5_reference = :ref", ref=line.reference)
        if prior:
            order = prior[0]
            if (order["product_id"], order["ordered"], order["delivery_date"]) != (
                    line.product_id, line.quantity, line.delivery.isoformat()):
                raise Problem(409, f"{line.reference} findes med andre oplysninger. Tjek det oprindelige indkøb.")
            rows.append({"line": line, "product": order["title"], "path": order["path"], "id": order["id"],
                         "sale_date": order["sale_date"], "expires_on": order["expires_on"], "existing": True})
            continue
        _, batches = _supply(conn, lambda _, day=line.delivery: day)
        before = pending.setdefault(line.product_id, [])
        proposal = _c5_purchase(conn, line, product, batches.get(line.product_id, []) + before)
        before.append((proposal["expires_on"], line.quantity))
        rows.append({"line": line, "existing": False, **proposal})

    if save:
        if expected_dates is not None and c5_dates(rows) != expected_dates:
            raise Problem(409, "Datoerne har ændret sig. Vis filen igen, og tjek holdbarheden.")
        for row in rows:
            if not row["existing"]:
                ref = row["line"].reference
                message = f'Indlæste {_boxes(row["quantity"])} fra {ref} i en simuleret C5-fil.'
                row.update(_save_purchase(conn, role, row, message, reference=ref))
        if not conn.get_execution_options().get("demo_scale"):
            analytics.refresh(conn, _purchase_plan(conn, role, 12))
    return rows


def _expiry(value):
    try:
        if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            raise ValueError
        return date.fromisoformat(value)
    except ValueError as exc:
        raise Problem(422, "Angiv udløbsdatoen fra partiet i formatet ÅÅÅÅ-MM-DD.") from exc


def _receive(conn, role, fields):
    number = _number("indkoeb", fields.get("purchase_id"))
    order = _one(conn, "indkoeb", number)
    boxes = _quantity(fields.get("quantity"))
    if boxes > order["remaining"]:
        raise Problem(409, f'Der mangler kun {order["remaining"]} kasser på indkøbsordren.')
    label = _label(fields.get("lot"), 64, "partimærket fra leveringen")
    expires = _expiry(fields.get("expires_on"))
    if expires < _today(conn):
        raise Problem(409, "Partiet er udløbet og kan ikke modtages.")
    if order["required_until"] and expires.isoformat() < order["required_until"]:
        raise Problem(409, "Holdbarheden rækker ikke til forventet salg. Kontakt indkøberen.")
    lot = conn.scalar(db.lots.insert().values(
        purchase_id=number, label=label, location="Varemodtagelse", expires_on=expires,
        status="Modtaget", received=boxes, quantity=boxes,
    ).returning(db.lots.c.id))
    remaining = order["remaining"] - boxes
    progress = f"Der mangler {_boxes(remaining)}." if remaining else "Hele indkøbet er modtaget."
    _record(conn, role, f"Modtog {_boxes(boxes)} i parti P{lot} ({label}). Udløb {expires:%d.%m.%Y}. {progress}",
            order["id"], _id("parti", lot), order["product_id"])
    return _result("parti", lot, f"{_boxes(boxes)} er modtaget. Partiet kan nu placeres på lageret.")


def _place(conn, role, fields):
    number = _number("parti", fields.get("lot_id"))
    lot = _one(conn, "parti", number)
    if not lot["quantity"]:
        raise Problem(409, "Alle kasser fra dette parti er udleveret.")
    entered = _label(fields.get("location"), 64, "en lagerplads")
    status = fields.get("status")
    if status not in LOT_STATUSES:
        raise Problem(422, "Vælg en af de viste lagerstatusser.")
    changes = []
    expires = lot["expires_on"]
    if fields.get("expires_on"):
        if expires:
            raise Problem(409, "Du kan ikke ændre en registreret udløbsdato.")
        expires = _expiry(fields["expires_on"]).isoformat()
        changes.append(f"Partiet udløber {expires}.")
    if status == "Klar til salg" and (not expires or expires < _today(conn).isoformat()):
        raise Problem(409, "Partiet mangler en gyldig udløbsdato. Vælg Til kontrol.")
    try:
        location = StorageLocation.parse(entered, lot["storage"])
    except ValueError as exc:
        raise Problem(422, str(exc)) from exc
    if not location.matches(lot["location"]):
        changes.append(f'Flyttet fra {lot["location"]} til {location}.')
    if lot["status"] != status:
        changes.append(f'Status ændret fra »{lot["status"]}« til »{status}«.')
    if changes:
        conn.execute(db.lots.update().where(db.lots.c.id == number).values(
            location=str(location), status=status, expires_on=date.fromisoformat(expires) if expires else None))
        _record(conn, role, f'Parti {lot["id"]} · ' + " ".join(changes), lot["id"], lot["product_id"])
    return _result("parti", number, "Partiets lagerplads og status er gemt.")


def _customer(conn, role, fields):
    name = _label(fields.get("name"), 100, "kundens navn")
    number = conn.scalar(db.customers.insert().values(name=name).returning(db.customers.c.id))
    _record(conn, role, "Kunden blev oprettet.", _id("kunde", number))
    return _result("kunde", number, "Kunden er oprettet.")


def _sell(conn, role, fields):
    customer = _number("kunde", fields.get("customer_id"))
    _one(conn, "kunde", customer)
    number = _number("vare", fields.get("product_id"))
    product = _one(conn, "vare", number)
    boxes = _quantity(fields.get("quantity"))
    if boxes > product["available"]:
        raise Problem(409, f'Kun {product["available"]} kasser er ledige til et nyt salg.')
    order_id = conn.scalar(db.orders.insert().values(
        customer_id=customer, product_id=number, ordered=boxes, price_ore=product["price_ore"],
    ).returning(db.orders.c.id))
    order = SalesOrder(_id("ordre", order_id), boxes, product["price_ore"])
    payment = conn.scalar(db.payments.insert().values(
        order_id=order_id, amount_ore=order.total_ore,
    ).returning(db.payments.c.id))
    _record(conn, role, f'Ordre {order.order_id} oprettet med {_boxes(boxes)} {product["title"].lower()}.',
            order.order_id, _id("kunde", customer))
    _record(conn, role, f"Betaling oprettet for ordre {order.order_id}.", _id("betaling", payment))
    _record(conn, role, f"{_boxes(boxes)} reserveret til salg.", product["id"])
    return _result("ordre", order_id, f"Salgsordren er oprettet. {_boxes(boxes)} er lovet til kunden.")


def _dispatch(conn, role, fields):
    number = _number("ordre", fields.get("order_id"))
    order = _one(conn, "ordre", number)
    lot_id = _number("parti", fields.get("lot_id"))
    lot = _one(conn, "parti", lot_id)
    boxes = _quantity(fields.get("quantity"))
    if lot["product_id"] != order["product_id"] or not lot["eligible"]:
        raise Problem(409, "Vælg et salgsklart parti med varen på denne ordre.")
    if not lot["fefo_first"]:
        raise Problem(409, "Udlevér først det parti, der udløber tidligst. Åbn ordren igen.")
    if boxes > order["remaining"] or boxes > lot["quantity"]:
        raise Problem(409, "Antallet overstiger de kasser, der mangler på ordren eller er tilbage i partiet.")
    conn.execute(db.shipments.insert().values(sale_id=number, lot_id=lot_id, quantity=boxes))
    conn.execute(db.lots.update().where(db.lots.c.id == lot_id).values(quantity=db.lots.c.quantity - boxes))
    # Lagerkort deles med flere roller. Kunden og ordren hører kun til på salgssiden.
    _record(conn, role, f'Udleverede {_boxes(boxes)} fra parti {lot["id"]}.',
            lot["id"], lot["product_id"])
    _record(conn, role, f'Udleverede {_boxes(boxes)} på ordre {order["id"]}.',
            order["id"], order["customer_id"])
    return _result("ordre", number, f"{_boxes(boxes)} er udleveret til kunden og trukket fra lageret.")


def _pay(conn, role, fields):
    number = _number("ordre", fields.get("order_id"))
    order = _one(conn, "ordre", number)
    payment = _number("betaling", order["payment_id"])
    paid = _one(conn, "betaling", payment)["paid_at"] is not None
    try:
        event = _sales_order(order).register_payment(order["payment_id"], already_paid=paid)
    except ValueError as exc:
        raise Problem(409, str(exc)) from exc
    if event is None:
        return _result("betaling", payment, "Betalingen er allerede registreret.")
    conn.execute(db.payments.update().where(db.payments.c.id == payment).values(paid_at=func.now()))
    _record(conn, role, f"Betaling {event.payment_id} for ordre {event.order_id} registreret som betalt.",
            event.payment_id, event.order_id, order["customer_id"])
    return _result("betaling", payment, "Betalingen er registreret.")


HANDLERS = {"buy": _buy, "receive": _receive, "place": _place, "customer": _customer,
            "sell": _sell, "dispatch": _dispatch, "pay": _pay, "note": _note}


ACTION_FIELDS = {
    "buy": {"product_id", "month", "quantity"}, "receive": {"purchase_id", "quantity", "lot", "expires_on"},
    "place": {"lot_id", "location", "status"}, "customer": {"name"},
    "sell": {"customer_id", "product_id", "quantity"},
    "dispatch": {"order_id", "lot_id", "quantity"}, "pay": {"order_id"},
    "note": {"card_id", "text"},
}


def act(engine, role, action, /, *, request_id=None, **fields):
    _access(role)
    if action not in HANDLERS or (action != "note" and WRITE[action] != role):
        raise Problem(403, "Din rolle har ikke adgang til denne handling.")
    expected = ACTION_FIELDS[action]
    if action == "buy" and "year" in fields:
        expected = expected | {"year"}
    if action == "place" and "expires_on" in fields:
        expected = expected | {"expires_on"}
    if fields.keys() != expected:
        raise Problem(422, "Brug de viste felter til denne handling.")
    try:
        key = str(UUID(str(request_id)))
    except ValueError as exc:
        raise Problem(422, "Åbn formularen igen for at få et gyldigt handlingsnummer.") from exc
    payload = json.dumps([role, action, fields], ensure_ascii=True, sort_keys=True, default=str)
    fingerprint = hashlib.sha256(payload.encode()).hexdigest()
    with engine.begin() as conn:
        # Demoen har ét lager. Behandl én ændring ad gangen, så to salg ikke lover de samme kasser.
        conn.execute(text("SELECT pg_advisory_xact_lock(hashtext('mbfood.platform.write'))"))
        previous = conn.execute(select(db.requests).where(db.requests.c.request_id == key)).mappings().one_or_none()
        if previous:
            if previous["fingerprint"] != fingerprint:
                raise Problem(409, "Handlingsnummeret er brugt til andre oplysninger. Åbn formularen igen.")
            return previous["result"]
        result = HANDLERS[action](conn, role, fields)
        if action in ("buy", "receive", "place", "sell", "dispatch"):
            analytics.refresh(conn, _purchase_plan(conn, "indkoeb", 12))
        conn.execute(db.requests.insert().values(request_id=key, fingerprint=fingerprint, result=result))
        return result
