#!/bin/sh
# Lav særskilte adgangskoder til en ny, privat installation.
set -eu
umask 077
cd "$(dirname "$0")/../.."
database_ip=${1:?Angiv databasens private IP-adresse}
destination=.platform-secrets/azure
mkdir -p "$destination"
chmod 700 .platform-secrets "$destination"

if [ -e "$destination/database.env" ] || [ -e "$destination/app.env" ]; then
    printf 'Brug de eksisterende adgangsfiler i %s.\n' "$destination"
    exit 1
fi
stage=$(mktemp -d "$destination/.klargoer.XXXXXX")
trap 'rm -rf "$stage"' EXIT HUP INT TERM
bi_password=$(openssl rand -hex 32)
db_password=$(openssl rand -hex 32)
printf 'POSTGRES_PASSWORD=%s\nMBFOOD_DB_OWNER_PASSWORD=%s\nMBFOOD_DB_PRIVATE_IP=%s\n' \
    "$db_password" "$(openssl rand -hex 32)" "$database_ip" > "$stage/database.env"
{
    printf 'MBFOOD_BI_DB_PASSWORD=%s\n' "$bi_password" | tee -a "$stage/database.env"
    printf 'POSTGRES_PASSWORD=%s\nPOSTGRES_HOST=%s\nMBFOOD_LOCAL_DEMO=0\n' "$db_password" "$database_ip"
    for name in MBFOOD_SESSION_KEY MBFOOD_PASSWORD_INDKOEB MBFOOD_PASSWORD_MODTAGELSE \
        MBFOOD_PASSWORD_LAGER MBFOOD_PASSWORD_SALG MBFOOD_PASSWORD_OEKONOMI \
        MBFOOD_METRICS_TOKEN MBFOOD_GRAFANA_PASSWORD MBFOOD_BI_PASSWORD; do
        printf '%s=%s\n' "$name" "$(openssl rand -hex 32)"
    done
} > "$stage/app.env"
# Et allerede oprettet sæt bliver aldrig overskrevet.
ln "$stage/database.env" "$destination/database.env"
ln "$stage/app.env" "$destination/app.env"
printf 'Adgangsfilerne ligger i %s. Send hver server dens egen fil.\n' "$destination"
