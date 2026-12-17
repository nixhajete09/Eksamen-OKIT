#!/bin/sh
set -eu
umask 077
cd "$(dirname "$0")/.."
project_dir=$(pwd -P)
settings=.env.platform

# Hver konto får sin egen kode. Et parallelt startforsøg bevarer den første fil.
if [ ! -f "$settings" ]; then
    draft=$(mktemp "./.env.platform.XXXXXXXX")
    trap 'rm -f "$draft"' EXIT
    for name in POSTGRES_PASSWORD MBFOOD_DB_OWNER_PASSWORD MBFOOD_TEST_PASSWORD \
        MBFOOD_SESSION_KEY MBFOOD_PASSWORD_INDKOEB MBFOOD_PASSWORD_MODTAGELSE \
        MBFOOD_PASSWORD_LAGER MBFOOD_PASSWORD_SALG MBFOOD_PASSWORD_OEKONOMI \
        MBFOOD_METRICS_TOKEN MBFOOD_GRAFANA_PASSWORD MBFOOD_BI_DB_PASSWORD MBFOOD_BI_PASSWORD; do
        printf '%s=%s\n' "$name" "$(openssl rand -hex 32)" >> "$draft"
    done
    printf 'MBFOOD_LOCAL_DEMO=1\n' >> "$draft"
    ln "$draft" "$settings" || test -f "$settings"
    rm -f "$draft"
    trap - EXIT
fi
chmod 600 "$settings"
# En eksisterende installation beholder sine koder og sit lager.
for key in MBFOOD_BI_DB_PASSWORD MBFOOD_BI_PASSWORD; do
    if ! grep -q "^${key}=" "$settings"; then
        printf '%s=%s\n' "$key" "$(openssl rand -hex 32)" >> "$settings"
    fi
done
mkdir -p .platform-secrets
chmod 700 .platform-secrets
token=${MBFOOD_METRICS_TOKEN:-$(sed -n 's/^MBFOOD_METRICS_TOKEN=//p' "$settings")}
if [ -z "$token" ]; then
    printf 'Der mangler en MBFOOD_METRICS_TOKEN i %s.\n' "$settings" >&2
    exit 1
fi
token_file=.platform-secrets/metrics-token
if [ ! -f "$token_file" ] || [ "$(cat "$token_file")" != "$token" ]; then
    draft=$(mktemp .platform-secrets/token.XXXXXXXX)
    trap 'rm -f "$draft"' EXIT
    printf '%s' "$token" > "$draft"
    # Den private mappe beskytter filen på værten; Prometheus kan læse den monterede fil.
    chmod 444 "$draft"
    mv "$draft" "$token_file"
    trap - EXIT
fi

# Byg fra modermappen for også at understøtte danske tegn i projektmappen på macOS.
cd ..
compose() {
    docker compose --env-file "$project_dir/$settings" -f "$project_dir/compose.yaml" "$@"
}
case "$#:${1:-}" in
    0:) ;;
    1:--settings-only) exit 0 ;;
    1:--test) compose run --build --rm tests; exit 0 ;;
    *) printf 'Brug ./ops/start.sh [--settings-only|--test]\n' >&2; exit 2 ;;
esac
compose up -d --wait db
compose exec -T db psql -X -v ON_ERROR_STOP=1 -U mbfood_owner -d mbfood < "$project_dir/ops/database/demo.sql"
compose up -d --build --wait web prometheus grafana
python3 "$project_dir/ops/monitoring/indkoeb.py" "$project_dir/$settings"
printf 'Åbn MBflow på http://%s og Swagger på http://%s/docs\n' "$(compose port web 8000)" "$(compose port web 8000)"
grafana_address=$(compose port grafana 3000)
# To lokale adresser holder indkøberens og driftskontoens login adskilt i browseren.
grafana_admin="localhost:${grafana_address##*:}"
printf 'Indkøb til december: http://%s/d/bi-december (indkoeb med MBFOOD_BI_PASSWORD fra .env.platform)\n' "$grafana_address"
printf 'Platformens drift: http://%s/d/mbfood-drift/platformens-drift (admin)\n' "$grafana_admin"
printf 'Lager og handel: http://%s/d/mbfood-lager/lager-og-handel (admin)\n' "$grafana_admin"
printf 'Åbn testindbakken til driftsalarmer på http://%s\n' "$(compose port mailpit 8025)"
printf 'Log ind i Grafana som admin med koden ved MBFOOD_GRAFANA_PASSWORD i .env.platform.\n'
