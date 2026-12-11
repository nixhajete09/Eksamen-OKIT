from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    MetaData,
    Table,
    Text,
    Uuid,
    func,
    select,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, insert
from sqlalchemy.engine import Connection, Engine

from .domain import OrderNotFound, PurchaseOrder, Receipt


metadata = MetaData()
purchase_orders = Table(
    "purchase_orders",
    metadata,
    Column("order_id", Text, primary_key=True),
    Column("product", Text, nullable=False),
    Column("ordered", Integer, nullable=False),
    CheckConstraint("ordered > 0", name="positive_ordered_quantity"),
)
receipts = Table(
    "receipts",
    metadata,
    Column("order_id", Text, ForeignKey("purchase_orders.order_id"), primary_key=True),
    Column("receipt_id", Uuid, primary_key=True),
    Column("lot", Text, nullable=False),
    Column("quantity", Integer, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.clock_timestamp()),
    CheckConstraint("quantity > 0", name="positive_receipt_quantity"),
    CheckConstraint("btrim(lot) <> ''", name="nonempty_lot"),
)
stock_movements = Table(
    "stock_movements",
    metadata,
    Column("movement_id", Uuid, primary_key=True),
    Column("lot", Text, nullable=False),
    Column("action", Text, nullable=False),
    Column("quantity", Integer, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.clock_timestamp()),
    CheckConstraint("action IN ('hold', 'release', 'reserve', 'dispatch')", name="known_stock_action"),
    CheckConstraint("quantity > 0", name="positive_stock_quantity"),
    CheckConstraint("btrim(lot) <> ''", name="nonempty_stock_lot"),
)

# Testleverandøren gemmer sin egen kvittering, selv hvis indkøb mister svaret.
supplier_orders = Table(
    "test_supplier_orders", metadata,
    Column("order_id", Text, primary_key=True),
    Column("supplier", Text, nullable=False),
    Column("quantity", Integer, nullable=False),
    Column("expected_at", DateTime(timezone=True), nullable=False),
    CheckConstraint("quantity > 0", name="positive_supplier_quantity"),
)
reorders = Table(
    "reorder_checks", metadata,
    Column("number", Integer, primary_key=True),
    Column("request_id", Uuid, nullable=False, unique=True),
    Column("status", Text, nullable=False),
    Column("quantity", Integer),
    Column("reason", Text, nullable=False),
    Column("basis", JSONB, nullable=False),
    Column("sparse", Boolean, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.clock_timestamp()),
    CheckConstraint("quantity >= 0", name="nonnegative_reorder_quantity"),
    CheckConstraint("status IN ('review', 'awaiting_reply', 'sent', 'covered', 'rejected')",
                    name="known_reorder_status"),
)

SUPPLIER = "Testleverandøren"


def initialize(engine: Engine) -> None:
    with engine.begin() as conn:
        # Opstarter to app-processer samtidig, må kun én af dem oprette tabellerne ad gangen.
        conn.execute(text("SELECT pg_advisory_xact_lock(hashtext('mbfood.receiving_schema'))"))
        metadata.create_all(conn)
        demo_orders = insert(purchase_orders).values([
            {"order_id": "PO-1001", "product": "Fiskefilet", "ordered": 20},
            {"order_id": "PO-1002", "product": "Fiskefilet", "ordered": 100},
        ])
        conn.execute(demo_orders.on_conflict_do_nothing(index_elements=["order_id"]))
        demo_agreements = insert(supplier_orders).values([
            {"order_id": "PO-1001", "quantity": 20, "supplier": SUPPLIER,
             "expected_at": func.now() - text("interval '1 day'")},
            {"order_id": "PO-1002", "quantity": 100, "supplier": SUPPLIER,
             "expected_at": func.now() + text("interval '1 day'")},
        ])
        conn.execute(demo_agreements.on_conflict_do_nothing(index_elements=["order_id"]))


def _load_order(conn: Connection, order_id: str, *, lock: bool = False) -> PurchaseOrder:
    if "\x00" in order_id:
        raise OrderNotFound("Indkøbsordren findes ikke.")
    query = select(purchase_orders).where(purchase_orders.c.order_id == order_id)
    if lock:
        # Samtidige modtagelser af samme ordre skal vurdere restmængden efter hinanden.
        query = query.with_for_update()
    order = conn.execute(query).one_or_none()
    if order is None:
        raise OrderNotFound("Indkøbsordren findes ikke.")

    history = conn.execute(
        select(receipts.c.receipt_id, receipts.c.lot, receipts.c.quantity)
        .where(receipts.c.order_id == order_id)
        .order_by(receipts.c.created_at, receipts.c.receipt_id)
    )
    return PurchaseOrder(
        order.order_id,
        order.product,
        order.ordered,
        tuple(Receipt(row.receipt_id, row.lot, row.quantity) for row in history),
    )


def get_order(engine: Engine, order_id: str) -> dict:
    with engine.connect() as conn:
        order = _load_order(conn, order_id)
    return {
        "order_id": order.order_id,
        "product": order.product,
        "ordered": order.ordered,
        "received": order.received,
        "remaining": order.remaining,
        "receipts": [
            {"receipt_id": str(r.receipt_id), "lot": r.lot, "quantity": r.quantity}
            for r in order.receipts
        ],
    }


def receive(engine: Engine, order_id: str, receipt_id: UUID, lot: str, quantity: int) -> bool:
    receipt = Receipt(receipt_id, lot, quantity)
    with engine.begin() as conn:
        order = _load_order(conn, order_id, lock=True)
        if not order.should_record(receipt):
            return False
        conn.execute(
            receipts.insert().values(
                order_id=order_id, receipt_id=receipt.receipt_id,
                lot=receipt.lot, quantity=receipt.quantity,
            )
        )
    return True
