"""Vurdér behovet for fiskefilet og følg købet frem til leverandørens svar."""
from datetime import datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Connection, Engine

from . import supplier
from .forecast import demo_history, forecast
from .stock import _lot_balances
from .storage import purchase_orders, receipts, reorders, supplier_orders


PRODUCT = "Fiskefilet"
LEAD_DAYS = 3
AUTO_LIMIT = 40
COPENHAGEN = ZoneInfo("Europe/Copenhagen")


class PurchaseConflict(ValueError):
    pass


def _lock(conn: Connection) -> None:
    # Der er én vare. Hvert køb skal se tidligere køb, før det vurderer behovet.
    conn.execute(text("SELECT pg_advisory_xact_lock(hashtext('mbfood.reorder'))"))


def _relies_on_overdue(boxes: int | None, available: int, incoming: int, overdue: int) -> bool:
    return boxes is not None and available + incoming - overdue < boxes <= available + incoming


def _estimate(conn: Connection, sparse: bool) -> dict:
    now = datetime.now(COPENHAGEN)
    history_rows = demo_history(now.date())
    prediction = forecast(history_rows[-3:] if sparse else history_rows, now.date(), LEAD_DAYS)
    available = sum(lot["available"] for lot in _lot_balances(conn))
    received = (
        select(receipts.c.order_id, func.sum(receipts.c.quantity).label("boxes"))
        .group_by(receipts.c.order_id).subquery()
    )
    remaining = purchase_orders.c.ordered - func.coalesce(received.c.boxes, 0)
    open_orders = select(remaining.label("boxes"), supplier_orders.c.expected_at).select_from(
        purchase_orders.outerjoin(received, purchase_orders.c.order_id == received.c.order_id)
        .outerjoin(supplier_orders, purchase_orders.c.order_id == supplier_orders.c.order_id)
    ).where(purchase_orders.c.product == PRODUCT, remaining > 0)
    # Prognosen omfatter i dag og de næste to dage. Levering er aftalt på dag tre.
    delivery_day = now.date() + timedelta(days=LEAD_DAYS)
    incoming = overdue = unknown = later = 0
    for row in conn.execute(open_orders):
        if row.expected_at is None:
            unknown += row.boxes
        elif row.expected_at.astimezone(COPENHAGEN).date() > delivery_day:
            later += row.boxes
        else:
            incoming += row.boxes
            if row.expected_at < now:
                overdue += row.boxes

    needed = None if prediction.boxes is None else max(0, prediction.boxes - available - incoming)
    needs_follow_up = _relies_on_overdue(prediction.boxes, available, incoming, overdue)
    if needed is None:
        reason = "Forbruget kan ikke beregnes. Indkøberen må vurdere antallet."
    else:
        reason = (f"Vi forventer at bruge {prediction.boxes} kasser på {LEAD_DAYS} dage. "
                  f"Lageret har {available} ledige, og {incoming} er allerede bestilt "
                  f"med frist senest {delivery_day:%d/%m}. Det giver et behov på {needed} nye kasser.")
    if overdue:
        reason += (f" Heraf er {overdue} allerede bestilte kasser forsinket. De tæller med, "
                   "så vi undgår at købe dem igen. Følg op hos leverandøren.")
    if needs_follow_up:
        reason += " Forbruget er kun dækket, hvis de forsinkede kasser når frem. Bed om en ny leveringsdato."
    if later:
        reason += f" Yderligere {later} kasser har først leveringsfrist efter perioden."
    if unknown:
        reason += f" {unknown} kasser har ingen leveringsdato. Tjek aftalen før et køb."
    if prediction.warning:
        reason += f" {prediction.warning}"
    if needed is not None and needed > AUTO_LIMIT:
        reason += f" Indkøb over {AUTO_LIMIT} kasser skal godkendes af indkøberen."

    if needed == 0:
        mode = "covered"
    elif needed is None or needed > AUTO_LIMIT or prediction.warning or unknown:
        mode = "review"
    else:
        mode = "automatic"
    return {
        "forecast": prediction, "available": available, "incoming": incoming,
        "overdue": overdue, "unknown": unknown, "later": later, "needed": needed,
        "lead_days": LEAD_DAYS, "delivery_day": delivery_day, "needs_follow_up": needs_follow_up,
        "auto_limit": AUTO_LIMIT, "reason": reason, "mode": mode,
    }


def preview(engine: Engine, *, sparse: bool = False) -> dict:
    # Begge lageropslag læser samme øjebliksbillede, selv mens lageret modtager.
    with engine.connect().execution_options(isolation_level="REPEATABLE READ") as conn:
        return _estimate(conn, sparse)


def _current_assessment(conn: Connection, sparse: bool) -> dict:
    conn.execute(text("LOCK TABLE receipts, stock_movements IN SHARE MODE"))
    return _estimate(conn, sparse)


def _basis(view: dict) -> dict:
    keys = ("available", "incoming", "overdue", "unknown", "later", "needed")
    return {
        **{key: view[key] for key in keys}, "through": view["forecast"].through_date.isoformat(),
        "boxes": view["forecast"].boxes,
    }


def _result(row) -> dict:
    basis = row.basis
    return {
        "request_id": str(row.request_id), "order_id": f"PO-G{row.number:04d}",
        "status": row.status, "quantity": row.quantity, "reason": row.reason,
        "created_at": row.created_at, "manual_quantity": basis["needed"] is None,
        "revision": basis.get("revision", 1),
        "needs_follow_up": _relies_on_overdue(basis["boxes"], basis["available"], basis["incoming"], basis["overdue"]),
    }


def history(engine: Engine) -> list[dict]:
    with engine.connect() as conn:
        return [_result(row) for row in conn.execute(select(reorders).order_by(reorders.c.number.desc()).limit(30))]


def _change(conn: Connection, request_id: UUID, **values):
    return conn.execute(reorders.update().where(reorders.c.request_id == request_id)
                        .values(**values).returning(reorders)).one()


def _deliver(engine: Engine, row, lose_reply: bool = False) -> dict:
    result = _result(row)
    if row.status != "awaiting_reply":
        return result
    # Købsbeslutning, leverandørens accept og MB FOODs kvittering gemmes hver for sig.
    # Ved afbrudt forbindelse kan vi derfor spørge igen med det oprindelige nummer.
    supplier.confirm(engine, result["order_id"], row.quantity, LEAD_DAYS)
    if lose_reply:
        return result
    with engine.begin() as conn:
        _lock(conn)
        order = insert(purchase_orders).values(
            order_id=result["order_id"], product=PRODUCT, ordered=row.quantity,
        )
        conn.execute(order.on_conflict_do_nothing(index_elements=["order_id"]))
        return _result(_change(conn, row.request_id, status="sent"))


def submit(engine: Engine, request_id: UUID, *, sparse: bool = False, lose_reply: bool = False) -> dict:
    with engine.begin() as conn:
        _lock(conn)
        row = conn.execute(select(reorders).where(reorders.c.request_id == request_id)).one_or_none()
        if row is None:
            pending = conn.execute(select(reorders).where(
                reorders.c.status.in_(("review", "awaiting_reply")),
            )).one_or_none()
            if pending:
                raise PurchaseConflict(f"Afslut først den åbne sag PO-G{pending.number:04d} nedenfor.")
            view = _current_assessment(conn, sparse)
            status = {"automatic": "awaiting_reply", "review": "review", "covered": "covered"}[view["mode"]]
            row = conn.execute(reorders.insert().values(
                request_id=request_id, status=status, quantity=view["needed"],
                reason=view["reason"], basis=_basis(view), sparse=sparse,
            ).returning(reorders)).one()
    return _deliver(engine, row, lose_reply)


def decide(engine: Engine, request_id: UUID, approve: bool, *,
           quantity: int | None = None, revision: int | None = None) -> dict:
    with engine.begin() as conn:
        _lock(conn)
        row = conn.execute(select(reorders).where(reorders.c.request_id == request_id)).one_or_none()
        if row is None:
            raise PurchaseConflict("Sagen findes ikke.")
        if row.status != "review":
            if (not approve and row.status == "rejected") or (
                approve and row.status in ("awaiting_reply", "sent") and quantity in (None, row.quantity)
            ):
                return _result(row)
            raise PurchaseConflict("Sagen er allerede afgjort. Opdatér siden for at se resultatet.")
        if not approve:
            return _result(_change(conn, request_id, status="rejected"))

        previous = dict(row.basis)
        current_revision = previous.pop("revision", 1)
        if (1 if revision is None else revision) != current_revision:
            raise PurchaseConflict("Sagen er opdateret. Læs de nyeste tal, før du godkender.")
        view = _current_assessment(conn, row.sparse)
        basis = _basis(view)
        if basis != previous:
            basis["revision"] = current_revision + 1
            reason = "Tallene har ændret sig siden sidste vurdering. " + view["reason"]
            status = "covered" if view["mode"] == "covered" else "review"
            return _result(_change(conn, request_id, basis=basis, reason=reason,
                                   status=status, quantity=view["needed"]))
        if view["needed"] is None:
            if type(quantity) is not int or not 1 <= quantity <= 2_147_483_647:
                raise PurchaseConflict("Angiv et positivt helt antal kasser for det manuelle køb.")
        else:
            if quantity is not None and quantity != view["needed"]:
                raise PurchaseConflict("Antallet skal svare til det viste købsbehov.")
            quantity = view["needed"]
        row = _change(conn, request_id, status="awaiting_reply", quantity=quantity,
                      reason=row.reason + f" Indkøberen godkendte {quantity} kasser.")
    return _deliver(engine, row)
