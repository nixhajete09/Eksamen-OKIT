-- Kør med psql som databaseejer, efter appen har oprettet sine tabeller.
\set ON_ERROR_STOP on
\set reader_password ''
\getenv reader_password MBFOOD_BI_PASSWORD
BEGIN;
SET LOCAL search_path = pg_catalog, pg_temp;
SELECT pg_advisory_xact_lock(hashtext('mbfood_bi_setup'));

CREATE SCHEMA IF NOT EXISTS bi;
CREATE TABLE IF NOT EXISTS bi.delivery_calendar (
    order_id text PRIMARY KEY REFERENCES public.purchase_orders (order_id),
    supplier text NOT NULL CHECK (btrim(supplier) <> ''),
    expected_at timestamptz NOT NULL
);

-- Bevar aftalerne fra ældre demoer. Nye ordrer får deres dato fra testleverandøren.
UPDATE public.test_supplier_orders AS t
SET supplier = c.supplier, expected_at = c.expected_at
FROM bi.delivery_calendar AS c
WHERE c.order_id IN ('PO-1001', 'PO-1002') AND c.order_id = t.order_id
  AND (t.supplier, t.expected_at) IS DISTINCT FROM (c.supplier, c.expected_at);

CREATE OR REPLACE VIEW bi.delivery_overview AS
WITH received AS (
    SELECT order_id, sum(quantity) AS received_boxes, max(created_at) AS last_received_at
    FROM public.receipts
    GROUP BY order_id
), deliveries AS (
    SELECT o.order_id, coalesce(t.supplier, c.supplier) AS supplier, o.product, o.ordered AS ordered_boxes,
           coalesce(r.received_boxes, 0) AS received_boxes,
           o.ordered - coalesce(r.received_boxes, 0) AS missing_boxes,
           coalesce(t.expected_at, c.expected_at) AS expected_at, r.last_received_at,
           CASE WHEN r.received_boxes >= o.ordered THEN r.last_received_at END AS completed_at,
           statement_timestamp() AS checked_at
    FROM public.purchase_orders AS o
    LEFT JOIN public.test_supplier_orders AS t USING (order_id)
    LEFT JOIN bi.delivery_calendar AS c USING (order_id)
    LEFT JOIN received AS r USING (order_id)
)
SELECT order_id, supplier, product, ordered_boxes, received_boxes, missing_boxes,
       expected_at, last_received_at, completed_at,
       CASE
           WHEN expected_at IS NULL THEN 'Mangler leveringsaftale'
           WHEN completed_at > expected_at THEN 'Leveret for sent'
           WHEN completed_at IS NOT NULL THEN 'Leveret til tiden'
           WHEN expected_at < checked_at THEN 'Frist overskredet'
           WHEN received_boxes > 0 THEN 'Delvist modtaget'
           ELSE 'Afventer levering'
       END AS delivery_status,
       missing_boxes > 0 AND (expected_at IS NULL OR expected_at < checked_at) AS needs_follow_up,
       checked_at
FROM deliveries;

SELECT :'reader_password' <> '' AS has_reader_password \gset
\if :has_reader_password
\else
    DO $$ BEGIN RAISE EXCEPTION 'Sæt MBFOOD_BI_PASSWORD før opsætning af læsekontoen.'; END $$;
\endif
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'mbfood_bi_reader') THEN
        CREATE ROLE mbfood_bi_reader LOGIN;
    END IF;
    IF EXISTS (
        SELECT FROM pg_roles r
        WHERE r.rolname = 'mbfood_bi_reader' AND (
            r.rolsuper OR r.rolcreatedb OR r.rolcreaterole OR r.rolreplication OR r.rolbypassrls
            OR EXISTS (SELECT FROM pg_auth_members m WHERE m.member = r.oid)
        )
    ) THEN
        RAISE EXCEPTION 'mbfood_bi_reader har særlige rettigheder eller medlemskab af andre roller. Vælg en ren læsekonto.';
    END IF;
END $$;
ALTER ROLE mbfood_bi_reader WITH LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE
    NOINHERIT NOREPLICATION NOBYPASSRLS PASSWORD :'reader_password';
\unset reader_password
ALTER ROLE mbfood_bi_reader SET default_transaction_read_only = on;
REVOKE ALL ON SCHEMA bi FROM PUBLIC;
GRANT USAGE ON SCHEMA bi TO mbfood_bi_reader;
GRANT SELECT ON bi.delivery_overview TO mbfood_bi_reader;

-- Ved genkørsel tjekker vi også gamle tildelinger, før kontoen gives til Metabase.
DO $$
DECLARE
    reader constant name := 'mbfood_bi_reader';
    extra_access regclass;
BEGIN
    IF has_database_privilege(reader, current_database(), 'CREATE')
       OR EXISTS (
           SELECT FROM pg_namespace
           WHERE nspname !~ '^pg_' AND nspname <> 'information_schema'
             AND has_schema_privilege(reader, oid, 'CREATE')
       ) THEN
        RAISE EXCEPTION 'mbfood_bi_reader kan oprette permanente objekter. Kontrollér dens tidligere rettigheder.';
    END IF;
    IF EXISTS (
        SELECT FROM pg_database WHERE datname = 'mbfood_metabase'
          AND has_database_privilege(reader, oid, 'CONNECT')
    ) THEN
        RAISE EXCEPTION 'Læsekontoen har adgang til Metabases interne database.';
    END IF;

    SELECT c.oid::regclass INTO extra_access
    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname !~ '^pg_' AND n.nspname <> 'information_schema'
      AND c.relkind IN ('r','p','v','m','f')
      AND (
          has_table_privilege(reader, c.oid, 'DELETE,TRUNCATE,TRIGGER')
          OR has_any_column_privilege(reader, c.oid, 'INSERT,UPDATE,REFERENCES')
          OR (c.oid <> 'bi.delivery_overview'::regclass AND has_any_column_privilege(reader, c.oid, 'SELECT'))
          OR has_table_privilege(reader, c.oid, 'SELECT WITH GRANT OPTION')
      )
    LIMIT 1;
    IF FOUND THEN
        RAISE EXCEPTION 'mbfood_bi_reader har ekstra adgang til %. Kontrollér dens tidligere rettigheder.', extra_access;
    END IF;
END $$;
COMMIT;
