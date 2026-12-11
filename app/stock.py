from uuid import UUID

from sqlalchemy import func, literal, select, text, union_all
from sqlalchemy.engine import Connection, Engine

from .storage import receipts, stock_movements


class InvalidMovement(ValueError):
    pass


class StockConflict(ValueError):
    pass


COUNTS = ("physical", "held", "reserved", "available")
SOURCE = {"hold": "available", "release": "held", "reserve": "available", "dispatch": "reserved"}
SOURCE_NAME = {"available": "til rådighed", "held": "til kontrol", "reserved": "reserveret"}


def _lot_balances(conn: Connection, lot: str | None = None) -> list[dict]:
    # Én forespørgsel giver et samlet øjebliksbillede af modtagelser og lagerhandlinger.
    history = union_all(
        select(receipts.c.lot, literal("receive").label("action"), receipts.c.quantity),
        select(stock_movements.c.lot, stock_movements.c.action, stock_movements.c.quantity),
    ).subquery()
    totals = select(
        history.c.lot, history.c.action, func.sum(history.c.quantity).label("quantity"),
    ).group_by(history.c.lot, history.c.action).order_by(history.c.lot)
    if lot is not None:
        totals = totals.where(history.c.lot == lot)

    by_lot = {}
    for row in conn.execute(totals):
        by_lot.setdefault(row.lot, {})[row.action] = row.quantity

    balances = []
    for name, quantities in by_lot.items():
        dispatched = quantities.get("dispatch", 0)
        physical = quantities.get("receive", 0) - dispatched
        held = quantities.get("hold", 0) - quantities.get("release", 0)
        reserved = quantities.get("reserve", 0) - dispatched
        balances.append({
            "lot": name,
            "physical": physical,
            "held": held,
            "reserved": reserved,
            "available": physical - held - reserved,
        })
    return balances


def get_stock(engine: Engine) -> dict:
    with engine.connect() as conn:
        lots = _lot_balances(conn)
    totals = {key: sum(lot[key] for lot in lots) for key in COUNTS}
    return {**totals, "lots": lots}


def move(engine: Engine, movement_id: UUID, lot: str, action: str, quantity: int) -> bool:
    """Gem én lagerhandling. En gentagelse af samme handling giver False."""
    if not isinstance(movement_id, UUID):
        raise InvalidMovement("Lagerhandlingen mangler et gyldigt kvitteringsnummer.")
    if not isinstance(lot, str) or not lot.strip() or len(lot.strip()) > 80 or "\x00" in lot:
        raise InvalidMovement("Angiv et gyldigt partinummer på højst 80 tegn.")
    if action not in SOURCE:
        raise InvalidMovement("Vælg en lagerhandling.")
    if type(quantity) is not int or not 1 <= quantity <= 2_147_483_647:
        raise InvalidMovement("Skriv et helt antal kasser mellem 1 og 2.147.483.647.")

    lot = lot.strip()
    with engine.begin() as conn:
        # Ét lager i piloten: næste handling afventer denne, mens andre stadig kan læse.
        conn.execute(text("LOCK TABLE stock_movements IN SHARE ROW EXCLUSIVE MODE"))
        previous = conn.execute(select(
            stock_movements.c.lot, stock_movements.c.action, stock_movements.c.quantity,
        ).where(stock_movements.c.movement_id == movement_id)).one_or_none()
        if previous is not None:
            if tuple(previous) != (lot, action, quantity):
                raise StockConflict("Kvitteringen er allerede brugt til en anden lagerhandling.")
            return False

        balances = _lot_balances(conn, lot)
        if not balances:
            raise StockConflict("Partiet er endnu ikke modtaget på lageret.")
        source = SOURCE[action]
        limit = balances[0][source]
        if quantity > limit:
            unit = "kasse" if limit == 1 else "kasser"
            raise StockConflict(f"Der er {limit} {unit} {SOURCE_NAME[source]} på dette parti.")
        conn.execute(stock_movements.insert().values(
            movement_id=movement_id, lot=lot, action=action, quantity=quantity,
        ))
    return True
