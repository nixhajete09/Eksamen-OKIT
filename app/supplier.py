"""Den lokale testleverandør gemmer én aftale pr. ordrenummer."""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Engine

from .storage import SUPPLIER, supplier_orders

COPENHAGEN = ZoneInfo("Europe/Copenhagen")


def confirm(engine: Engine, order_id: str, quantity: int, lead_days: int) -> None:
    with engine.begin() as conn:
        order = insert(supplier_orders).values(
            order_id=order_id, quantity=quantity, supplier=SUPPLIER,
            expected_at=datetime.now(COPENHAGEN) + timedelta(days=lead_days),
        )
        conn.execute(order.on_conflict_do_nothing(index_elements=["order_id"]))
        agreed_quantity = conn.scalar(select(supplier_orders.c.quantity).where(
            supplier_orders.c.order_id == order_id,
        ))
        if agreed_quantity != quantity:
            raise ValueError("Leverandøren har allerede dette ordrenummer med et andet antal.")
