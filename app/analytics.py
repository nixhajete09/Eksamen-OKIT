"""Ét øjebliksbillede af fælleslageret til indkøberens decemberplan."""

from sqlalchemy import text


def initialize(conn):
    # Samme schema som resten af appen. Hver automatisk prøve har sit eget.
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS mb_indkoeb_bi (
            product_id text PRIMARY KEY, product text NOT NULL,
            target bigint NOT NULL, last_year bigint NOT NULL,
            stock bigint NOT NULL, incoming bigint NOT NULL, quantity bigint NOT NULL,
            lead_days integer NOT NULL, order_by date NOT NULL, sale_date date NOT NULL,
            delivery_date date NOT NULL, expires_on date NOT NULL,
            storage text NOT NULL, can_buy boolean NOT NULL,
            updated_at timestamptz NOT NULL DEFAULT statement_timestamp()
        )
    """))
    # Tilføj felter på eksisterende installationer. Tidligere versioner kan stadig gemme en plan.
    conn.execute(text("""ALTER TABLE mb_indkoeb_bi
        ADD COLUMN IF NOT EXISTS plan_year integer,
        ADD COLUMN IF NOT EXISTS unconfirmed bigint NOT NULL DEFAULT 0"""))
    # Opsætningen på databaseværten opretter rollen. Prøvedatabasen behøver den ikke.
    if conn.scalar(text("SELECT current_user = 'mbfood' AND current_schema = 'public'")):
        conn.execute(text("GRANT SELECT ON mb_indkoeb_bi TO mbfood_bi"))


def refresh(conn, plan):
    """Erstat de fire rækker i samme transaktion som handlen. Ingen persondata."""
    if conn.get_execution_options().get("demo_scale"):
        return
    rows = [dict(item, plan_year=plan["year"], last_year=item["history"][-1]) for item in plan["items"]]
    conn.execute(text("DELETE FROM mb_indkoeb_bi"))
    if rows:
        conn.execute(text("""
            INSERT INTO mb_indkoeb_bi (
                product_id, product, target, last_year, plan_year, stock, incoming, unconfirmed, quantity,
                lead_days, order_by, sale_date, delivery_date, expires_on, storage, can_buy
            ) VALUES (
                :product_id, :product, :target, :last_year, :plan_year, :stock, :incoming, :unconfirmed, :quantity,
                :lead_days, :order_by, :sale_date, :delivery_date, :expires_on, :storage, :can_buy
            )
        """), rows)
