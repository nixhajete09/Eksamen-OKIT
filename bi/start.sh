#!/bin/sh
set -eu
umask 077
cd "$(dirname "$0")/.."
project_dir=$(pwd -P)

# Skriv alle koder færdige, før andre starter samme demo. Eksisterende koder bevares.
create_settings() {
    settings=$1
    shift
    [ ! -f "$settings" ] || return 0
    scratch=$(mktemp "./.env.tmp.XXXXXXXX")
    trap 'rm -f "$scratch"' EXIT
    for key in "$@"; do
        case "$key" in
            MBFOOD_METABASE_KEY) value=$(openssl rand -base64 32) ;;
            *) value=Mb1-$(openssl rand -hex 24) ;;
        esac
        printf '%s=%s\n' "$key" "$value" >> "$scratch"
    done
    ln "$scratch" "$settings" || test -f "$settings"
    rm -f "$scratch"
    trap - EXIT
}

create_settings .env POSTGRES_PASSWORD MBFOOD_RELEASE_CODE
create_settings .env.bi MBFOOD_BI_PASSWORD MBFOOD_METABASE_DB_PASSWORD \
    MBFOOD_METABASE_PASSWORD MBFOOD_BUYER_PASSWORD MBFOOD_METABASE_KEY

# Byg fra modermappen, så Buildx også kan åbne projektstier med danske tegn på macOS.
cd ..
compose() {
    docker compose --env-file "$project_dir/.env" --env-file "$project_dir/.env.bi" \
        -f "$project_dir/compose.yaml" -f "$project_dir/compose.bi.yaml" "$@"
}
# Opdatér appen og bevar de ordrer, der allerede ligger i databasen.
compose up -d --build --wait web
compose run --rm --no-deps bi-db-setup
compose up -d --wait metabase
compose run --rm --no-deps bi-dashboard-setup
printf 'Start hos indkøb på http://%s/indkoeb. Følg ordrenummeret til lageret.\n' "$(compose port web 8000)"
printf 'Åbn Metabase på http://%s som indkoeb@example.test. Demoejeren finder indkøberens kode ved MBFOOD_BUYER_PASSWORD i .env.bi.\n' "$(compose port metabase 3000)"
