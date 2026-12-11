-- Metabase gemmer brugere og kort i sin egen database. Lagerets læsekonto får ingen adgang.
\getenv app_password MBFOOD_METABASE_DB_PASSWORD
SELECT pg_advisory_lock(hashtext('mbfood.metabase_setup'));
DO $$
BEGIN
    IF EXISTS (
        SELECT FROM pg_database WHERE datname = 'mbfood_metabase'
        AND pg_get_userbyid(datdba) <> 'mbfood_metabase_app'
    ) THEN
        RAISE EXCEPTION 'Databasen mbfood_metabase tilhører en anden bruger.';
    END IF;
    IF EXISTS (
        SELECT FROM pg_roles WHERE rolname = 'mbfood_metabase_app'
        AND (rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls
             OR EXISTS (SELECT FROM pg_auth_members WHERE member = pg_roles.oid))
    ) THEN
        RAISE EXCEPTION 'Opsætningskontoen har andre rettigheder. Kontrollér rollen før opsætning.';
    END IF;
END $$;
SELECT 'CREATE ROLE mbfood_metabase_app LOGIN'
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'mbfood_metabase_app') \gexec
ALTER ROLE mbfood_metabase_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS
    PASSWORD :'app_password';

SELECT 'CREATE DATABASE mbfood_metabase OWNER mbfood_metabase_app'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'mbfood_metabase') \gexec
REVOKE ALL ON DATABASE mbfood_metabase FROM PUBLIC;
SELECT pg_advisory_unlock(hashtext('mbfood.metabase_setup'));
