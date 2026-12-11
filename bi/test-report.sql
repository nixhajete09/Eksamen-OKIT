-- Kør med psql som databaseejer. Alle prøveordrer fjernes igen ved ROLLBACK.
\set ON_ERROR_STOP on
BEGIN;
INSERT INTO public.purchase_orders (order_id, product, ordered)
SELECT id, 'Prøvevare', 20
FROM unnest(ARRAY['BI-DEL', 'BI-REST', 'BI-TOM', 'BI-SEN', 'BI-TID', 'BI-UKENDT']) AS id;

INSERT INTO bi.delivery_calendar (order_id, supplier, expected_at)
SELECT order_id, 'Prøveleverandør',
       now() + CASE WHEN order_id IN ('BI-DEL', 'BI-TOM') THEN interval '1 day' ELSE interval '-1 day' END
FROM public.purchase_orders
WHERE order_id IN ('BI-DEL', 'BI-REST', 'BI-TOM', 'BI-SEN', 'BI-TID');

INSERT INTO public.receipts (receipt_id, order_id, lot, quantity, created_at)
SELECT gen_random_uuid(), id, 'BI-PRØVEPARTI', boxes, now() + offset_time
FROM (VALUES
    ('BI-DEL', 18, interval '-2 hours'), ('BI-REST', 12, interval '-1 day'),
    ('BI-REST', 6, interval '-2 hours'), ('BI-SEN', 18, interval '-2 days'),
    ('BI-SEN', 2, interval '-2 hours'), ('BI-TID', 20, interval '-2 days')
) AS sample(id, boxes, offset_time);

-- Når lagerdelen er installeret, afprøves også en kasse til kvalitetskontrol.
SELECT to_regclass('public.stock_movements') IS NOT NULL AS has_stock \gset
\if :has_stock
    INSERT INTO public.stock_movements (movement_id, lot, action, quantity)
    VALUES (gen_random_uuid(), 'BI-PRØVEPARTI', 'hold', 1);
\endif

SET LOCAL ROLE mbfood_bi_reader;
DO $$
DECLARE
    bad_order text;
    partial_delivery bi.delivery_overview%ROWTYPE;
    columns text[];
BEGIN
    SELECT array_agg(attname::text ORDER BY attnum) INTO columns
    FROM pg_attribute WHERE attrelid = 'bi.delivery_overview'::regclass AND attnum > 0 AND NOT attisdropped;
    IF columns IS DISTINCT FROM ARRAY[
        'order_id','supplier','product','ordered_boxes','received_boxes','missing_boxes',
        'expected_at','last_received_at','completed_at','delivery_status','needs_follow_up','checked_at'
    ] THEN
        RAISE EXCEPTION 'Oversigten skal kun vise de aftalte ordrefelter.';
    END IF;
    IF EXISTS (
        SELECT FROM pg_database WHERE datname = 'mbfood_metabase' AND has_database_privilege(oid, 'CONNECT')
    ) THEN
        RAISE EXCEPTION 'Læsekontoen kan åbne databasen med Metabases opsætning.';
    END IF;
    SELECT e.id INTO bad_order
    FROM (VALUES
        ('BI-DEL',  'Delvist modtaget',        2, false),
        ('BI-REST', 'Frist overskredet',       2, true),
        ('BI-TOM',  'Afventer levering',      20, false),
        ('BI-SEN',  'Leveret for sent',        0, false),
        ('BI-TID',  'Leveret til tiden',       0, false),
        ('BI-UKENDT','Mangler leveringsaftale',20, true)
    ) AS e(id, status, missing, follow_up)
    LEFT JOIN bi.delivery_overview AS d ON d.order_id = e.id
    WHERE (d.delivery_status, d.missing_boxes, d.needs_follow_up)
          IS DISTINCT FROM (e.status, e.missing, e.follow_up);
    IF FOUND THEN
        RAISE EXCEPTION 'Forkert status eller rest på prøveordre %', bad_order;
    END IF;

    SELECT * INTO STRICT partial_delivery FROM bi.delivery_overview WHERE order_id = 'BI-REST';
    IF partial_delivery.ordered_boxes <> 20 OR partial_delivery.received_boxes <> 18
       OR partial_delivery.last_received_at IS DISTINCT FROM now() - interval '2 hours'
       OR partial_delivery.completed_at IS NOT NULL
       OR partial_delivery.checked_at IS DISTINCT FROM statement_timestamp() THEN
        RAISE EXCEPTION 'Den delvise levering skal vise 18 af 20 og tidspunktet for seneste modtagelse.';
    END IF;
    IF (SELECT completed_at FROM bi.delivery_overview WHERE order_id = 'BI-SEN')
       IS DISTINCT FROM now() - interval '2 hours' THEN
        RAISE EXCEPTION 'Sidste dellevering afgør, hvornår ordren var helt modtaget.';
    END IF;

    -- Rollen må læse rapporten. Prøv almindelige opslag i hver kilde og en ændring.
    BEGIN
        PERFORM 1 FROM public.receipts;
        RAISE EXCEPTION 'Læsekontoen kunne læse kvitteringer direkte.';
    EXCEPTION WHEN insufficient_privilege THEN NULL; END;
    BEGIN
        PERFORM 1 FROM public.purchase_orders;
        RAISE EXCEPTION 'Læsekontoen kunne læse indkøbsordrer direkte.';
    EXCEPTION WHEN insufficient_privilege THEN NULL; END;
    BEGIN
        PERFORM 1 FROM bi.delivery_calendar;
        RAISE EXCEPTION 'Læsekontoen kunne læse prøvekalenderen direkte.';
    EXCEPTION WHEN insufficient_privilege THEN NULL; END;
    BEGIN
        UPDATE bi.delivery_calendar SET supplier = 'Ændret' WHERE order_id = 'BI-REST';
        RAISE EXCEPTION 'Læsekontoen kunne ændre aftalen.';
    EXCEPTION WHEN insufficient_privilege THEN NULL; END;
    IF has_table_privilege('bi.delivery_overview', 'INSERT,UPDATE,DELETE')
       OR has_schema_privilege('bi', 'CREATE') THEN
        RAISE EXCEPTION 'Læsekontoen har skriverettigheder i rapporten.';
    END IF;
    BEGIN
        CREATE TABLE bi.unexpected_write (id integer);
        RAISE EXCEPTION 'Læsekontoen kunne oprette en permanent tabel.';
    EXCEPTION WHEN insufficient_privilege THEN NULL; END;
END $$;
ROLLBACK;
\echo Seks leveringssituationer og læsekontoens rettigheder er kontrolleret.
