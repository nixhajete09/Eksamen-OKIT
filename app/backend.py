"""Den samme ordre, vare og kunde på tværs af fem arbejdsopgaver."""
import hashlib
import json
import re
from calendar import monthrange
from contextlib import nullcontext
from datetime import date, datetime, timedelta
from uuid import UUID

from sqlalchemy import Connection, func, select, text

from . import analytics, c5, pallets, purchasing
from . import models as db
from .domain import SalesOrder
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
    options = conn.get_execution_options()
    if options.get("demo_scale"):
        return options.get("demo_date") or purchasing.DEMO_TODAY
    return purchasing.today_dk()


KINDS = {
    "behov": ("F", "Forespoergsler"),
    "vare": ("V", "Varer"), "indkoeb": ("I", "Indkoeb"), "parti": ("P", "Partier"),
    "kunde": ("K", "Kunder"), "ordre": ("O", "Ordre"), "betaling": ("B", "Betalinger"),
}
READ = {
    "indkoeb": ("vare", "indkoeb", "parti", "behov"),
    "modtagelse": ("indkoeb", "vare", "parti"),
    "lager": ("parti", "vare", "indkoeb", "behov"),
    "salg": ("kunde", "ordre", "vare", "parti", "betaling", "behov"),
    "oekonomi": ("betaling", "ordre", "kunde"),
}
WRITE = {"buy": "indkoeb", "receive": "modtagelse", "place": "lager",
         "request": ("salg", "lager"), "decide": "indkoeb",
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
               coalesce(l.held, 0) AS held, CAST(coalesce(s.reserved, 0) AS bigint) AS reserved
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

QUERIES["behov"] = f"""
    SELECT f.*, v.title, v.supplier, greatest(v.ready - v.reserved, 0) AS available,
           coalesce(i.delivery_date, f.covered_on) AS delivery_date, f.covered_on IS NOT NULL AS covered,
           :today AS today,
           greatest(0, (SELECT coalesce(sum(l.quantity), 0)
              FROM mb_lots l JOIN mb_purchases p ON p.id = l.purchase_id
              WHERE p.product_id = f.product_id AND l.status = 'Klar til salg'
                AND l.expires_on >= greatest(f.needed_on, f.covered_on, i.delivery_date, :today)) - v.reserved) AS usable_ready
    FROM mb_demands f JOIN ({QUERIES['vare']}) v ON v.id = f.product_id
    LEFT JOIN mb_purchases i ON i.id = f.purchase_id"""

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
        if data.get(field) is not None:
            data[field] = _id(referenced, data[field])
    if kind in ("indkoeb", "parti", "vare", "behov"):
        code = data["id"] if kind == "vare" else data["product_id"]
        terms = purchasing.delivery_terms(code)
        data.update(storage=terms["storage"], lead_days=terms["lead_days"],
                    boxes_per_pallet=pallets.capacity_per_pallet(code))
        for field in ("delivery_date", "sale_date", "expires_on", "required_until", "needed_on", "forecast_month", "covered_on"):
            if data.get(field):
                data[field] = data[field].isoformat()
    if kind == "vare":
        data["available"] = max(0, data["ready"] - data["reserved"])
        data["status"] = f'{data["stock"]} på lager'
    elif kind == "indkoeb":
        data["approved"] = db.approved(row["product_id"], row["title"], row["supplier"])
        data["remaining"] = data["ordered"] - data["received"]
        data["status"] = ("Modtaget" if not data["remaining"] else
                          "Udgået" if not data["approved"] else
                          "Delvist modtaget" if data["received"] else "Bestilt")
    elif kind == "behov":
        today = data.pop("today")
        data["sender"] = "AI-indkøbsassistent" if data["source"] == "ai" else ROLES[data["source"]]
        data["for_customer"] = bool(data["customer_id"])
        data["pending"] = not (data["declined"] or data["order_id"] or data["purchase_id"] or data["covered"])
        data["open"] = data["pending"] or (data["for_customer"] and not data["declined"] and not data["order_id"])
        data["can_sell"] = data["open"] and data["for_customer"] and data["usable_ready"] >= data["quantity"]
        data.update(_timing(today, data["lead_days"], data["needed_on"]))
        if data["delivery_date"] and data["needed_on"]:
            data["late"] = data["delivery_date"] > data["needed_on"]
        data["status"] = ("Afvist" if data["declined"] else "Ordre oprettet" if data["order_id"] else
                          "Klar til salg" if data["can_sell"] else "Dækket" if data["covered"] else
                          "Bestilt" if data["purchase_id"] else "Afventer indkøb")
        if data["open"] and not db.approved(row["product_id"], row["title"], row["supplier"]):
            data.update(pending=False, open=False, can_sell=False, status="Udgået")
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


def _rows(conn, kind, condition="", limit=None, *, viewer=None, as_of=None, **values):
    # Betingelserne kommer udelukkende fra koden herunder. Brugerværdier er parametre.
    sql = "SELECT * FROM (" + QUERIES[kind] + ") AS a"
    if kind == "behov" and viewer and viewer != "indkoeb":
        condition = (f"({condition}) AND " if condition else "") + "source = :viewer"
        values["viewer"] = viewer
    if condition:
        sql += " WHERE " + condition
    sql += " ORDER BY id DESC"
    if limit is not None and kind != "vare":
        sql += " LIMIT :limit"
        values["limit"] = limit
    rows = conn.execute(text(sql), values | {"today": as_of or _today(conn)}).mappings()
    # Samme sortiment i varevalg, forespørgsler, prognoser, Grafana og C5.
    if kind == "vare":
        rows = [row for row in rows if db.approved(row["id"], row["title"], row["supplier"])][:limit]
    return [_present(kind, row) for row in rows]


def _open_purchases(conn):
    return [order for order in _rows(conn, "indkoeb", "ordered > received") if order["approved"]]


def _pick(conn, order):
    """Ved direkte salg gælder plukdagen. Et F-kort kan kræve længere holdbarhed."""
    required = conn.scalar(text("""
        SELECT greatest(:today, max(f.needed_on), max(f.covered_on), max(i.delivery_date))
        FROM mb_demands f LEFT JOIN mb_purchases i ON i.id = f.purchase_id
        WHERE f.order_id = :sale
    """), {"today": _today(conn), "sale": _number("ordre", order["id"])})
    # Vælg først blandt de partier, der stadig er gyldige på den krævede dato.
    rows = _rows(conn, "parti", "product_id = :product AND fefo_first",
                 product=_number("vare", order["product_id"]), as_of=required)
    return required, rows[0] if rows else None


def _one(conn, kind, number, *, viewer=None):
    rows = _rows(conn, kind, "id = :number", number=number, viewer=viewer)
    if not rows:
        raise Problem(404, "Vi kunne ikke finde siden med det nummer.")
    return rows[0]


def _shipped(conn, day):
    """Tæl hver deludlevering i den danske måned, hvor den forlod lageret."""
    rows = conn.execute(text("""
        SELECT 'V' || s.product_id, sum(d.quantity)
        FROM mb_shipments d JOIN mb_sales s ON s.id = d.sale_id
        WHERE s.id <> :opening_order
          AND date_trunc('month', d.created_at AT TIME ZONE 'Europe/Copenhagen')::date = :month
        GROUP BY s.product_id
    """), {"opening_order": db.OPENING_ORDER, "month": day.replace(day=1)})
    return dict(rows.all())


def _purchase_plan(conn, role, month):
    if role != WRITE["buy"]:
        raise Problem(403, "Kun indkøberen kan se og godkende indkøbsforslag.")
    if not re.fullmatch(r"[1-9]|1[0-2]", str(month)):
        raise Problem(422, "Vælg en måned fra januar til december.")
    today = _today(conn)
    supply = _supply(conn)
    batches = {code: supply.available_by(code, purchasing.delivery_date(code, int(month), today))
               for code in supply.batches}
    # Kun øvelsens forbindelse bruger større mængder, både ved visning og ved køb.
    scale = conn.get_execution_options().get("demo_scale", 1)
    start = date(today.year, int(month), 1)
    plan = purchasing.plan(_rows(conn, "vare"), supply.incoming, int(month), scale=scale, today=today,
                           batches=batches, shipped=_shipped(conn, start))
    # Forslag følger altid de aktuelle lagertal. Kun beslutninger gemmes som F-kort.
    declined = set(conn.execute(select(db.demands.c.product_id, db.demands.c.quantity).where(
        db.demands.c.forecast_month == start, db.demands.c.declined)))
    for item in plan["items"]:
        item.update(supply.review(item["product_id"]))
        item["declined"] = (_number("vare", item["product_id"]), item["quantity"]) in declined
    return plan


def _supply(conn):
    lots = _rows(conn, "parti", "quantity > 0 AND status <> 'Til kontrol' AND expires_on >= :today")
    return purchasing.supply(lots, _open_purchases(conn), _today(conn).isoformat())


def purchase_plan(engine, role, month):
    with engine.connect().execution_options(isolation_level="REPEATABLE READ") as conn:
        return _purchase_plan(conn, role, month)


def _visible(role, row):
    if role == "indkoeb" and row["kind"] == "behov":
        return {key: value for key, value in row.items() if key not in ("customer_id", "order_id")}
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
        orders = _open_purchases(conn)
        orders.sort(key=lambda row: row["delivery_date"] or "9999-12-31")
        # Hvert modtaget parti har én modtagelseshændelse. Noter og flytninger tæller ikke.
        received = conn.execute(text("""
            SELECT 'P' || l.id AS id, 'I' || l.purchase_id AS purchase_id, l.label,
                   l.received, p.name AS title, h.created_at,
                   ARRAY(SELECT a.received FROM mb_pallets a WHERE a.lot_id = l.id ORDER BY a.number) AS pallet_sizes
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


def dashboard(engine, role, month=None, *, review=False):
    kinds = _access(role)
    with _read(engine) as conn:
        lists = {kind: [_visible(role, row) for row in _rows(
            conn, kind, viewer=role, limit=None if kind in ("behov", "vare") else 100)] for kind in kinds}
        counts = {kind: conn.scalar(text("SELECT count(*) FROM (" + QUERIES[kind] + ") a"),
                                    {"today": _today(conn)}) for kind in kinds if kind not in ("behov", "vare")}
        for kind in ("behov", "vare"):
            if kind in lists:
                counts[kind] = len(lists[kind])
        plan = _purchase_plan(conn, role, month) if role == "indkoeb" and month is not None else None
        spaces = {zone: pallets.spaces(conn, zone) for zone in ("Køl", "Frost")} if role == "lager" else {}
        inbox = [row for row in lists.get("behov", []) if row["pending" if role == "indkoeb" else "open"]]
        suggestions = [item for item in plan["items"] if item["quantity"] and not item["declined"]] if plan else []
        if review and role == "indkoeb":
            supply = _request_supply(conn)
            suggested = {item["product_id"] for item in suggestions}
            senders = {}
            for row in inbox:
                row["proposal"] = _demand_plan(conn, row, supply)
                senders.setdefault(row["product_id"], set()).add(row["sender"])
                row["also_from"] = "AI" if row["product_id"] in suggested else ""
            # Forslag ændres med lageret. De får først F-nummer, når indkøber træffer sit valg.
            for item in suggestions:
                inbox.append({"source": "ai", "sender": "AI-indkøbsassistent",
                              "also_from": " og ".join(sorted(senders.get(item["product_id"], ()))),
                              "id": item["product_id"], "title": item["product"], "proposal": item,
                              "order_by": item["order_by"], "needed_on": item["delivery_date"],
                              "lead_days": item["lead_days"], "supplier": item["supplier"]})
        inbox.sort(key=lambda row: (row["order_by"], row["id"]))
        today = _today(conn).isoformat()
    return {"role": role, "lists": lists, "counts": counts, "plan": plan, "spaces": spaces,
            "inbox": inbox, "suggestions": suggestions, "today": today}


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
                "ordre": "customer", "betaling": "'B' || id", "kunde": "title", "behov": "supplier",
            }[kind]
            condition = f"position(lower(:q) in lower(concat_ws(' ', :prefix || CAST(id AS text), title, {columns}))) > 0"
            if kind == "parti":
                condition += """ OR EXISTS (
                    SELECT 1 FROM mb_pallets pal WHERE pal.lot_id = a.id AND pal.quantity > 0
                    AND lower(pal.location) = lower(:q)
                )"""
            rows = _rows(conn, kind, condition, limit=50, viewer=role, q=query, prefix=KINDS[kind][0])
            result.extend(_visible(role, row) for row in rows)
    return result


FIELD_LABELS = {
    "behov": [("sender", "Fra"), ("customer_id", "Kunde"), ("quantity", "Kasser ønsket"), ("shortage", "Manglede ved forespørgsel"),
              ("available", "Ledige kasser nu"), ("supplier", "Leverandør")],
    "vare": [("supplier", "Forhandler"), ("stock", "På lager"), ("ready", "Klar til salg"),
             ("reserved", "Lovet til kunder"), ("available", "Ledige til nye salg"), ("price_ore", "Pris pr. kasse")],
    "indkoeb": [("supplier", "Forhandler"), ("ordered", "Bestilte kasser"), ("received", "Modtaget"), ("remaining", "Mangler")],
    "parti": [("product", "Vare"), ("location", "Lagerplads"), ("status", "Status"),
              ("received", "Modtaget i alt"), ("quantity", "Kasser tilbage")],
    "kunde": [("title", "Kundenavn")],
    "ordre": [("customer", "Kunde"), ("ordered", "Bestilte kasser"), ("shipped", "Udleveret"),
              ("remaining", "Mangler at udlevere"), ("total_ore", "Ordrebeløb")],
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
        row = _visible(role, _one(conn, kind, number, viewer=role))
        row["history"], row["older"] = _history(conn, row["id"], before)
        links = []

        def related(target, condition, **params):
            if target in kinds:
                links.extend(_visible(role, x) for x in _rows(conn, target, condition, viewer=role, **params))

        for field, target in REFERENCES.items():
            if row.get(field) is not None:
                related(target, "id = :number", number=_number(target, row[field]))
        if kind == "vare":
            for target in ("indkoeb", "parti", "ordre", "behov"):
                related(target, "product_id = :number", number=number)
        elif kind == "behov" and row["pending"]:
            row["proposal"] = _demand_plan(conn, row, buyer=role == "indkoeb")
        elif kind == "kunde":
            related("ordre", "customer_id = :number", number=number)
            related("behov", "customer_id = :number", number=number)
        elif kind == "indkoeb":
            related("parti", "purchase_id = :number", number=number)
            related("behov", "purchase_id = :number", number=number)
        elif kind == "parti":
            row["pallets"] = pallets.positions(conn, number)
            related("ordre", "id IN (SELECT sale_id FROM mb_shipments WHERE lot_id = :number)", number=number)
        elif kind == "ordre":
            related("behov", "order_id = :number", number=number)
            if role == "salg":
                first = None
                if row["remaining"]:
                    required, first = _pick(conn, row)
                    row["required_until"] = required.isoformat()
                if first:
                    first["pallets"] = pallets.positions(conn, _number("parti", first["id"]))
                row["next_lot"] = first
                row["next_lot_id"] = first["id"] if first else None
                row["next_lot_quantity"] = min(row["remaining"], first["quantity"]) if first else 0
            related("parti", "id IN (SELECT lot_id FROM mb_shipments WHERE sale_id = :number)", number=number)
        row["fields"] = [(label, _money(row[field]) if field.endswith("_ore") else row[field])
                         for field, label in FIELD_LABELS[kind] if field in row and row[field] is not None]
        row["links"] = links
    return row


def metrics(engine):
    """Driftsoverblikket læser kun fire tal for hele lageret."""
    with engine.connect().execution_options(isolation_level="REPEATABLE READ") as conn:
        return {
            "lagerkasser": conn.scalar(select(func.coalesce(func.sum(db.lots.c.quantity), 0))),
            "aabne_koeb": len(_open_purchases(conn)),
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
    card = _one(conn, kind, number, viewer=role)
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
    if "delivery_date" in fields and fields["delivery_date"] != proposal["delivery_date"]:
        raise Problem(409, "Leveringsdatoen er ændret. Tjek forslaget igen.")
    if proposal["declined"]:
        raise Problem(409, "Forslaget er allerede afvist.")
    if fields.get("decision", "order") not in ("order", "decline"):
        raise Problem(422, "Vælg godkend eller afvis.")
    declined = fields.get("decision") == "decline"
    month = purchasing.MONTHS[plan["month"] - 1]
    if not declined and not proposal["can_buy"]:
        raise Problem(409, "Købet er stoppet. Varen kan ikke forventes solgt inden udløb.")
    message = (f'{"Afviste" if declined else "Bestilte"} {_boxes(proposal["quantity"])} '
               f'{proposal["product"].lower()} hos {proposal["supplier"]} '
               f'til {month} {plan["year"]} efter indkøbsassistentens forslag.')
    purchase = None if declined else _save_purchase(conn, role, proposal, message, checked=fields.get("checked_orders"))
    number = conn.scalar(db.demands.insert().values(
        source="ai", product_id=_number("vare", proposal["product_id"]),
        quantity=proposal["quantity"], shortage=proposal["quantity"],
        forecast_month=date(plan["year"], plan["month"], 1), declined=declined,
        needed_on=date.fromisoformat(proposal["delivery_date"]),
        purchase_id=_number("indkoeb", purchase["id"]) if purchase else None,
    ).returning(db.demands.c.id))
    _record(conn, role, message, _id("behov", number))
    return purchase or _result("behov", number, message)


def _save_purchase(conn, role, proposal, message, *, reference=None, checked=None):
    # Tjek også ved selve købet, uanset om det kommer fra AI, et F-kort eller C5.
    product_id = _number("vare", proposal["product_id"])
    product = conn.execute(select(db.products).where(db.products.c.id == product_id).with_for_update()).first()
    if not product or not db.approved(product_id, product.name, product.supplier):
        raise Problem(422, "Varen og leverandøren er ikke godkendt til indkøb i MBflow.")
    if checked != proposal["check_reference"]:
        raise Problem(409, "Tjek de åbne indkøb med leverandøren, før du godkender. Åbn forslaget igen.")
    if checked:
        message += f' Indkøber bekræftede tjek af {_boxes(proposal["unconfirmed"])} på åbne indkøb.'
    number = conn.scalar(db.purchases.insert().values(
        product_id=product_id, ordered=proposal["quantity"],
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
        # Genbrug aldrig en tidligere varelinje til en ny vare.
        prior = {item["c5_reference"]: item for item in
                 _rows(conn, "indkoeb", "c5_reference LIKE :prefix", prefix=order + "/%")}
        line = 1
        while f"{order}/{line}" in prior:
            item = prior[f"{order}/{line}"]
            if item["approved"]:
                return c5.Line(order, line, item["product_id"], item["supplier"], item["ordered"],
                               date.fromisoformat(item["delivery_date"]))
            line += 1
        # Brug den måned, hvor varerne faktisk kommer, også ved levering efter nytår.
        supply = _supply(conn)
        for product in reversed(_rows(conn, "vare")):
            code = product["id"]
            day = purchasing.delivery_date(code, 12, today)
            _, _, needed = _c5_need(conn, product, day, supply.available_by(code, day))
            if needed:
                return c5.Line(order, line, code, product["supplier"], needed, day)
    raise Problem(409, "Behovet er dækket. Vælg øvelsen med 200 kasser i stedet.")


def _c5_need(conn, product, day, batches):
    target = purchasing.models(day.year)[product["id"]]["forecast"][day.month - 1]
    target *= conn.get_execution_options().get("demo_scale", 1)
    current = day.replace(day=1) == _today(conn).replace(day=1)
    sold = _shipped(conn, day).get(product["id"], 0) if current else 0
    usable, _, needed = purchasing.coverage(batches, day, monthrange(day.year, day.month)[1],
                                            target, product["reserved"], shipped=sold, current_month=current)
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
    # Den signerede forhåndsvisning gælder også de viste åbne indkøb.
    return ",".join(f'{r["sale_date"]}/{r["expires_on"]}/{r.get("check_reference") or ""}' for r in rows)


def c5_orders(conn, role, lines, *, save=False, expected_dates=None, checked=False):
    """Tjek igen ved godkendelse. Gem alle nye linjer samlet eller ingen af dem."""
    if role != WRITE["buy"]:
        raise Problem(403, "Kun indkøberen må læse C5-filer.")
    if save:
        conn.execute(text("SELECT pg_advisory_xact_lock(hashtext('mbfood.platform.write'))"))
    products = {p["id"]: p for p in _rows(conn, "vare")}
    supply = _supply(conn)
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
        batches = supply.available_by(line.product_id, line.delivery)
        before = pending.setdefault(line.product_id, [])
        proposal = _c5_purchase(conn, line, product, batches + before)
        before.append((proposal["expires_on"], line.quantity))
        rows.append({"line": line, "existing": False, **proposal, **supply.review(line.product_id)})

    if save:
        if expected_dates is not None and c5_dates(rows) != expected_dates:
            raise Problem(409, "Datoerne eller de åbne indkøb har ændret sig. Vis filen igen, og tjek holdbarheden.")
        for row in rows:
            if not row["existing"]:
                ref = row["line"].reference
                message = f'Indlæste {_boxes(row["quantity"])} fra {ref} i en simuleret C5-fil.'
                confirmation = row["check_reference"] if checked and expected_dates is not None else None
                row.update(_save_purchase(conn, role, row, message, reference=ref, checked=confirmation))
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
    if not order["approved"]:
        raise Problem(409, "Varen er udgået. Kontakt Indkøb, før du tager imod leveringen.")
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
    try:
        pallets.create(conn, lot, order["product_id"], boxes, sizes=fields.get("pallet_sizes"))
    except ValueError as exc:
        raise Problem(422, str(exc)) from exc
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
    active = [p for p in pallets.positions(conn, number) if p["quantity"]]
    entered = fields.get("locations", [fields.get("location")] * len(active))
    if not isinstance(entered, list):
        raise Problem(422, "Vælg en lagerplads til hver palle.")
    try:
        location = pallets.place(conn, number, lot["storage"], [_label(v, 64, "en lagerplads") for v in entered])
    except ValueError as exc:
        raise Problem(422, str(exc)) from exc
    moved = [f'{p["number"]} → {name.strip()}' for p, name in zip(active, entered, strict=True)
             if p["location"].casefold() != name.strip().casefold()]
    if moved:
        if location != "Flere pladser":
            changes.append(f'Flyttet fra {lot["location"]} til {location}.')
        else:
            changes.append("Flyttede paller. " + ", ".join(moved) + ".")
    if lot["status"] != status:
        changes.append(f'Status ændret fra »{lot["status"]}« til »{status}«.')
    if changes:
        conn.execute(db.lots.update().where(db.lots.c.id == number).values(
            location=location, status=status, expires_on=date.fromisoformat(expires) if expires else None))
        _record(conn, role, f'Parti {lot["id"]} · ' + " ".join(changes), lot["id"], lot["product_id"])
    return _result("parti", number, "Partiets lagerplads og status er gemt.")


def _timing(today, lead_days, needed_on):
    lead = timedelta(days=lead_days)
    earliest = today + lead
    need = date.fromisoformat(needed_on) if needed_on else earliest
    return {"earliest": earliest.isoformat(), "order_by": (need - lead).isoformat(),
            "planned": max(need, earliest).isoformat(), "late": need < earliest}


def _request(conn, role, fields):
    """Salg og lager angiver det samlede behov. Kun et salg kan være knyttet til en kunde."""
    customer = None
    if fields.get("customer_id"):
        if role != "salg":
            raise Problem(403, "Kun Salg kan vælge en kunde.")
        customer = _number("kunde", fields["customer_id"])
        _one(conn, "kunde", customer)
    product_id = _number("vare", fields["product_id"])
    product = _one(conn, "vare", product_id)
    quantity = _quantity(fields["quantity"])
    today = _today(conn)
    try:
        # Et ældre kundekort uden datofelt betyder hurtigst muligt.
        value = fields.get("needed_on")
        if not value and customer:
            need = today + timedelta(days=product["lead_days"])
        else:
            need = date.fromisoformat(str(value))
            if need.isoformat() != value or need < today or need.year == 9999:
                raise ValueError
    except ValueError as exc:
        raise Problem(422, "Vælg en gyldig dato fra i dag og frem.") from exc
    comment = _label(fields["comment"], 200, "beskeden") if fields.get("comment") else None
    ready = conn.scalar(text("""
        SELECT coalesce(sum(l.quantity), 0) FROM mb_lots l JOIN mb_purchases p ON p.id = l.purchase_id
        WHERE p.product_id = :product AND l.status = 'Klar til salg' AND l.expires_on >= :need
    """), {"product": product_id, "need": need})
    missing = quantity - max(0, ready - product["reserved"])
    if missing <= 0:
        raise Problem(409, "Der er nok ledige kasser, der holder til den valgte dato. Tjek varens lagerkort.")
    existing = _rows(conn, "behov", "source = :source AND product_id = :product AND NOT declined "
                     "AND order_id IS NULL AND (customer_id = :customer OR (customer_id IS NULL "
                     "AND :generic AND purchase_id IS NULL AND NOT covered AND needed_on = :need))",
                     source=role, product=product_id, customer=customer, generic=customer is None, need=need)
    if existing:
        raise Problem(409, f'Der er allerede en åben forespørgsel på varen. Se {existing[0]["id"]}.')
    number = conn.scalar(db.demands.insert().values(
        source=role, customer_id=customer, product_id=product_id, quantity=quantity, shortage=missing,
        needed_on=need, comment=comment,
    ).returning(db.demands.c.id))
    message = (f'{ROLES[role]} har brug for {_boxes(quantity)} {product["title"].lower()} '
               f'den {need:%d.%m.%Y}. Der mangler {_boxes(missing)} på lageret.')
    _record(conn, role, message, _id("behov", number), *([_id("kunde", customer)] if customer else []))
    return _result("behov", number, "Forespørgslen er sendt til Indkøb.")


def _request_supply(conn):
    """Hent én fælles oversigt til alle de forespørgsler, der er åbne på siden."""
    # Kun kundeønsker er særskilte salg. Lagerønsker og AI-skøn er mål for beholdningen.
    reserved = {v["id"]: v["reserved"] for v in _rows(conn, "vare")}
    customers = _rows(conn, "behov", "customer_id IS NOT NULL AND NOT declined AND order_id IS NULL")
    return _supply(conn), reserved, customers


def _demand_plan(conn, demand, supply=None, *, buyer=True):
    """Et tidligere kundeønske kommer først, også når det blev skrevet ind sidst."""
    code = demand["product_id"]
    today = _today(conn).isoformat()
    stock, reserved, customers = supply or _request_supply(conn)

    def priority(row):
        return (row["needed_on"] or row["earliest"], _number("behov", row["id"]))

    commitments = [(today, reserved[code])]
    for row in sorted(customers, key=priority):
        if row["product_id"] == code and priority(row) < priority(demand):
            day = row["delivery_date"] or row["needed_on"] or row["earliest"]
            commitments.append((max(today, day), row["quantity"]))
    need = demand["needed_on"] or demand["earliest"]
    day, covered = purchasing.cover_on_date(stock.batches.get(code, []), commitments, demand["quantity"],
                                           max(today, need), demand["planned"])
    delivery = date.fromisoformat(day)
    expiry = delivery + timedelta(days=purchasing.delivery_terms(code)["shelf_days"])
    return {"product_id": code, "quantity": demand["quantity"] - covered, "covered": covered,
            **(stock.review(code) if buyer else {}),
            "delivery_date": day, "sale_date": day, "late": day > need,
            "late_days": (delivery - date.fromisoformat(need)).days,
            "order_by": demand["order_by"], "expires_on": expiry.isoformat()}


def _decide(conn, role, fields):
    number = _number("behov", fields["demand_id"])
    demand = _one(conn, "behov", number)
    if not demand["pending"]:
        raise Problem(409, "Forespørgslen er allerede behandlet.")
    change = db.demands.update().where(db.demands.c.id == number)
    cards = [demand["id"]]
    if demand["customer_id"]:
        cards.append(demand["customer_id"])
    if fields["decision"] == "decline":
        conn.execute(change.values(declined=True))
        message = "Indkøb har afvist forespørgslen."
        _record(conn, role, message, *cards)
        return _result("behov", number, message)
    plan = _demand_plan(conn, demand)
    if fields.get("delivery_date") != plan["delivery_date"]:
        raise Problem(409, "Leveringsdatoen har ændret sig. Åbn forespørgslen igen.")
    if plan["late"] and fields.get("accept_late") != "1":
        raise Problem(409, "Bekræft den senere levering, før du godkender.")
    if fields["decision"] == "covered" and not plan["quantity"]:
        day = date.fromisoformat(plan["delivery_date"])
        conn.execute(change.values(covered_on=day))
        message = f"Indkøb har bekræftet, at lageret og planlagte leveringer dækker behovet den {day:%d.%m.%Y}."
        _record(conn, role, message, *cards)
        return _result("behov", number, message)
    if (fields["decision"] != "order" or not plan["quantity"]
            or _quantity(fields.get("quantity")) != plan["quantity"]):
        raise Problem(409, "Behovet eller leveringsdatoen har ændret sig. Åbn forespørgslen igen.")
    message = (f'Bestilte {_boxes(plan["quantity"])} {demand["title"].lower()} '
               f'hos {demand["supplier"]} efter en forespørgsel fra {demand["sender"]}.')
    result = _save_purchase(conn, role, plan, message, checked=fields.get("checked_orders"))
    conn.execute(change.values(purchase_id=_number("indkoeb", result["id"])))
    _record(conn, role, f'{message} Indkøb {result["id"]}.', *cards)
    return result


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
        raise Problem(409, f'Kun {product["available"]} kasser er ledige til et nyt salg. '
                      'Åbn kunden igen, og send en forespørgsel til Indkøb.')
    matching = _rows(conn, "behov", "customer_id = :customer AND product_id = :product "
                     "AND quantity = :boxes AND order_id IS NULL AND NOT declined",
                     customer=customer, product=number, boxes=boxes)
    linked = matching[0]["id"] if matching and matching[0]["can_sell"] else None
    if fields.get("demand_id") and linked != fields["demand_id"]:
        raise Problem(409, "Tjek forespørgslen igen. Varen skal holde til den aftalte dato.")
    order_id = conn.scalar(db.orders.insert().values(
        customer_id=customer, product_id=number, ordered=boxes, price_ore=product["price_ore"],
    ).returning(db.orders.c.id))
    order = SalesOrder(_id("ordre", order_id), boxes, product["price_ore"])
    if linked:
        conn.execute(db.demands.update().where(db.demands.c.id == _number("behov", linked)).values(order_id=order_id))
        _record(conn, role, "Salg har oprettet ordren og reserveret kasserne.", linked)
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
    required, first = _pick(conn, order)
    if lot["expires_on"] < required.isoformat():
        raise Problem(409, f"Varen skal holde til og med {required:%d.%m.%Y}. Åbn ordren igen.")
    if not first or first["id"] != lot["id"]:
        raise Problem(409, "Udlevér det egnede parti, der udløber tidligst. Åbn ordren igen.")
    if boxes > order["remaining"] or boxes > lot["quantity"]:
        raise Problem(409, "Antallet overstiger de kasser, der mangler på ordren eller er tilbage i partiet.")
    try:
        pallets.dispatch(conn, lot_id, boxes)
    except ValueError as exc:
        raise Problem(409, str(exc)) from exc
    # Også i øvelsen skal udleveringen tælle med i den måned, der vises.
    sent = datetime.combine(_today(conn), datetime.now(purchasing.DANISH_TIME).timetz())
    conn.execute(db.shipments.insert().values(sale_id=number, lot_id=lot_id, quantity=boxes, created_at=sent))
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
            "request": _request, "decide": _decide,
            "sell": _sell, "dispatch": _dispatch, "pay": _pay, "note": _note}


ACTION_FIELDS = {
    "buy": {"product_id", "month", "quantity"}, "receive": {"purchase_id", "quantity", "lot", "expires_on"},
    "place": {"lot_id", "location", "status"}, "customer": {"name"},
    "sell": {"customer_id", "product_id", "quantity"},
    "request": {"product_id", "quantity"},
    "decide": {"demand_id", "decision"},
    "dispatch": {"order_id", "lot_id", "quantity"}, "pay": {"order_id"},
    "note": {"card_id", "text"},
}


def act(engine, role, action, /, *, request_id=None, **fields):
    _access(role)
    allowed = WRITE.get(action)
    if action not in HANDLERS or (action != "note" and
                                  (role not in allowed if isinstance(allowed, tuple) else role != allowed)):
        raise Problem(403, "Din rolle har ikke adgang til denne handling.")
    expected = ACTION_FIELDS[action]
    if action in ("buy", "decide") and "checked_orders" in fields:
        expected = expected | {"checked_orders"}
    if action == "buy":
        expected = expected | (fields.keys() & {"year", "decision", "delivery_date"})
    if action == "request":
        expected = expected | (fields.keys() & {"customer_id", "needed_on", "comment"})
    if action == "place":
        if "expires_on" in fields:
            expected = expected | {"expires_on"}
        if "locations" in fields:
            expected = expected - {"location"} | {"locations"}
    if action == "receive" and "pallet_sizes" in fields:
        expected = expected | {"pallet_sizes"}
    if action == "decide" and fields.get("decision") in ("order", "covered"):
        expected = expected | {"delivery_date"} | (fields.keys() & {"accept_late"})
        if fields["decision"] == "order":
            expected = expected | {"quantity"}
    if action == "sell" and "demand_id" in fields:
        expected = expected | {"demand_id"}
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
        if action in ("buy", "receive", "place", "sell", "dispatch", "decide"):
            analytics.refresh(conn, _purchase_plan(conn, "indkoeb", 12))
        conn.execute(db.requests.insert().values(request_id=key, fingerprint=fingerprint, result=result))
        return result
