-- Ældre installationer har allerede kørt init.sql. Bevar deres data og roller.
SELECT NOT has_database_privilege('mbfood', 'mbfood', 'TEMPORARY') AS mangler
\gset
\if :mangler
    GRANT TEMPORARY ON DATABASE mbfood TO mbfood;
\endif
