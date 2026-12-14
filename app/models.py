"""Tabeller og opdigtede startdata til den samlede platform."""
from datetime import date, timedelta

from sqlalchemy import (
    JSON,
    BigInteger,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    func,
    select,
    text,
)
from sqlalchemy.dialects.postgresql import insert

from . import purchasing

metadata = MetaData()


def primary(start):
    return Column("id", Integer, Identity(start=start), primary_key=True)


products = Table(
    "mb_products", metadata, primary(10003),
    Column("name", String(100), nullable=False),
    Column("supplier", String(100), nullable=False),
    Column("price_ore", Integer, CheckConstraint("price_ore > 0"), nullable=False),
)
customers = Table(
    "mb_customers", metadata, primary(28476),
    Column("name", String(100), nullable=False),
)
purchases = Table(
    "mb_purchases", metadata, primary(40002),
    Column("product_id", ForeignKey(products.c.id), nullable=False),
    Column("ordered", Integer, CheckConstraint("ordered > 0"), nullable=False),
    Column("c5_reference", String(20)),
    Column("delivery_date", Date),
    Column("sale_date", Date),
    Column("expires_on", Date),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
)
lots = Table(
    "mb_lots", metadata, primary(50002),
    Column("purchase_id", ForeignKey(purchases.c.id), nullable=False),
    Column("label", String(64), nullable=False),
    Column("location", String(64), nullable=False),
    Column("expires_on", Date),
    Column("status", String(30), nullable=False),
    Column("received", Integer, CheckConstraint("received > 0"), nullable=False),
    Column("quantity", Integer, CheckConstraint("quantity >= 0 AND quantity <= received"), nullable=False),
)
orders = Table(
    "mb_sales", metadata, primary(58330),
    Column("customer_id", ForeignKey(customers.c.id), nullable=False),
    Column("product_id", ForeignKey(products.c.id), nullable=False),
    Column("ordered", Integer, CheckConstraint("ordered > 0"), nullable=False),
    Column("price_ore", Integer, CheckConstraint("price_ore > 0"), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
)
shipments = Table(
    "mb_shipments", metadata, primary(2),
    Column("sale_id", ForeignKey(orders.c.id), nullable=False),
    Column("lot_id", ForeignKey(lots.c.id), nullable=False),
    Column("quantity", Integer, CheckConstraint("quantity > 0"), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
)
payments = Table(
    "mb_payments", metadata, primary(60002),
    Column("order_id", ForeignKey(orders.c.id), nullable=False, unique=True),
    Column("amount_ore", BigInteger, CheckConstraint("amount_ore > 0"), nullable=False),
    Column("paid_at", DateTime(timezone=True)),
)
requests = Table(
    "mb_actions", metadata,
    Column("request_id", String(36), primary_key=True),
    Column("fingerprint", String(64), nullable=False),
    Column("result", JSON, nullable=False),
)
history = Table(
    "mb_history", metadata, primary(1),
    # Bogstavet er en del af nøglen. K28475 og O28475 er to forskellige kort.
    Column("card_id", String(11), nullable=False),
    Column("role", String(20), nullable=False),
    Column("kind", String(10), CheckConstraint("kind IN ('note', 'event')"), nullable=False),
    Column("text", String(1000), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.statement_timestamp()),
    Index("mb_history_card_id", "card_id", "id"),
)


def initialize(engine):
    """En genstart bevarer demoens køb, lager og salg."""
    with engine.begin() as conn:
        conn.execute(text("SELECT pg_advisory_xact_lock(hashtext('mbfood.platform.setup'))"))
        metadata.create_all(conn)
        # Bevar gamle partier uden at opfinde en udløbsdato. Lageret skal se mærkningen først.
        conn.execute(text("ALTER TABLE mb_purchases ADD COLUMN IF NOT EXISTS delivery_date date, "
                          "ADD COLUMN IF NOT EXISTS c5_reference varchar(20), "
                          "ADD COLUMN IF NOT EXISTS sale_date date, "
                          "ADD COLUMN IF NOT EXISTS expires_on date"))
        # Manuelle køb har ingen C5-nøgle. De eksisterende køb bevares.
        conn.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS mb_purchases_c5 ON mb_purchases (c5_reference)"))
        conn.execute(text("ALTER TABLE mb_lots ADD COLUMN IF NOT EXISTS expires_on date"))
        seed(conn)


def seed(conn, *, scale=1):
    """Øvelsen bruger de samme varer og priser med større mængder."""
    # Tilføj de nye demovarer også på en installation med køb og historik.
    new_products = insert(products).values([
        {"id": 10003, "name": "Svinekam", "supplier": "Engdal Kød", "price_ore": 45000},
        {"id": 10004, "name": "Stegeflæsk", "supplier": "Engdal Kød", "price_ore": 32500},
    ])
    if conn.execute(new_products.on_conflict_do_nothing(index_elements=["id"])).rowcount:
        conn.execute(text("SELECT setval(pg_get_serial_sequence('mb_products', 'id'), max(id)) FROM mb_products"))
    if conn.scalar(select(products.c.id).where(products.c.id == 10001)):
        return
    conn.execute(products.insert(), [
        {"id": 10001, "name": "Fiskefilet", "supplier": "Nordhavn Fisk", "price_ore": 25000},
        {"id": 10002, "name": "Grønne ærter", "supplier": "Enggård Grønt", "price_ore": 8500},
    ])
    conn.execute(customers.insert().values(id=28475, name="Havnekøkkenet"))
    peas, fish, sold = 12 * scale, 6 * scale, 2 * scale
    today = purchasing.DEMO_TODAY if scale > 1 else purchasing.today_dk()
    december = purchasing.delivery_plan("V10001", 12, today, 20, 24)
    conn.execute(purchases.insert(), [
        {"id": 40000, "product_id": 10002, "ordered": peas},
        {"id": 40001, "product_id": 10001, "ordered": fish},
    ])
    conn.execute(lots.insert().values(
        id=50000, purchase_id=40000, label="ÆRT-01", location="Frost B2",
        status="Klar til salg", received=peas, quantity=peas, expires_on=today + timedelta(days=180),
    ))
    conn.execute(lots.insert().values(
        id=50001, purchase_id=40001, label="FISK-01", location="Køl A1",
        # I prøvehandlen udløber det nye parti før det gamle.
        status="Klar til salg", received=fish, quantity=fish - sold,
        expires_on=date.fromisoformat(december["expires_on"]) + timedelta(days=7),
    ))
    conn.execute(orders.insert().values(
        id=58329, customer_id=28475, product_id=10001, ordered=sold, price_ore=25000,
    ))
    conn.execute(shipments.insert().values(id=1, sale_id=58329, lot_id=50001, quantity=sold))
    conn.execute(payments.insert().values(id=60001, order_id=58329, amount_ore=25000 * sold, paid_at=func.now()))
