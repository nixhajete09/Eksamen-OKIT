BEGIN;
-- Ældre installationer har allerede kørt init.sql. Bevar deres data og roller.
SELECT NOT has_database_privilege('mbfood', 'mbfood', 'TEMPORARY') AS mangler
\gset
\if :mangler
    GRANT TEMPORARY ON DATABASE mbfood TO mbfood;
\endif

-- Gælder også ældre databaser, som ikke kører init.sql igen.
-- Appen ejer tabellen og giver kun SELECT på det færdige indkøbsudtræk.
\getenv bi_password MBFOOD_BI_DB_PASSWORD
SELECT NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'mbfood_bi') AS ny
\gset
\if :ny
    CREATE ROLE mbfood_bi LOGIN PASSWORD :'bi_password';
\endif

-- Stop også ved indirekte adgang gennem andre roller, PUBLIC eller enkelte kolonner.
DO $$
BEGIN
    IF EXISTS (SELECT FROM pg_roles WHERE rolname = 'mbfood_bi' AND
               (NOT rolcanlogin OR rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls))
       OR EXISTS (SELECT FROM pg_auth_members WHERE member = 'mbfood_bi'::regrole)
       OR has_database_privilege('mbfood_bi', current_database(), 'CREATE, TEMPORARY')
       OR has_schema_privilege('mbfood_bi', 'public', 'CREATE')
       OR EXISTS (
           SELECT FROM pg_class WHERE relnamespace = 'public'::regnamespace
           AND relkind IN ('r', 'p', 'v', 'm', 'f') AND (
               has_table_privilege('mbfood_bi', oid, 'DELETE, TRUNCATE, TRIGGER')
               OR has_any_column_privilege('mbfood_bi', oid, 'INSERT, UPDATE, REFERENCES')
               OR (relname <> 'mb_indkoeb_bi' AND has_any_column_privilege('mbfood_bi', oid, 'SELECT'))
           )
       ) THEN
        RAISE EXCEPTION 'Kontrollér mbfood_bi. Kontoen må kun læse indkøbsudtrækket.';
    END IF;
END $$;
ALTER ROLE mbfood_bi SET default_transaction_read_only = on;
ALTER ROLE mbfood_bi SET statement_timeout = '5s';
GRANT CONNECT ON DATABASE mbfood TO mbfood_bi;
GRANT USAGE ON SCHEMA public TO mbfood_bi;
COMMIT;
