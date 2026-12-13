#!/usr/bin/env bash
# Tag en privat kopi. Kun en ny, isoleret container må modtage gendannelsen.
set -euo pipefail
umask 077
if [[ ${1:-} == azure ]]; then
    cd "$HOME/mbfood-platform"
    docker_cmd() { sudo -n docker "$@"; }
    source_db=mbfood-platform-azure-db-1
elif [[ $# == 0 ]]; then
    cd "$(dirname "$0")/../.."
    docker_cmd() { docker "$@"; }
    source_db=$(docker compose --env-file .env.platform ps -q db)
else
    echo "Kør ./ops/database/backup.sh lokalt eller ./ops/azure/installer.sh backup til Azure." >&2
    exit 2
fi
image=$(docker_cmd inspect --format '{{.Image}}' "$source_db")
mkdir -p private
folder=$(mktemp -d "private/backup-$(date +%Y%m%d-%H%M%S).XXXXXX")
trap 'rm -f "$folder/kopi.tmp"' EXIT

# Sammenlign indholdet i alle ni tabeller uden at udskrive en eneste række.
sql="SELECT 'Kasser ' || coalesce(sum(quantity), 0) ||
      ' · Historikposter ' || (SELECT count(*) FROM mb_history) ||
      ' · Betalte ordrer ' || (SELECT count(*) FROM mb_payments WHERE paid_at IS NOT NULL) FROM mb_lots;"
for table in mb_customers mb_products mb_purchases mb_lots mb_shipments mb_sales mb_history mb_payments mb_actions; do
    key=id
    if [[ $table == mb_actions ]]; then key=request_id; fi
    sql+="SELECT sha256(convert_to(coalesce(json_agg(t ORDER BY $key)::text, '[]'), 'UTF8')) FROM $table t;"
done

before=$(docker_cmd exec "$source_db" psql -XAt -v ON_ERROR_STOP=1 -U mbfood_owner -d mbfood -c "$sql")
docker_cmd exec "$source_db" pg_dump -U mbfood_owner -Fc mbfood > "$folder/kopi.tmp"

# Samme PostgreSQL-version som originalen. Testen har ingen netadgang eller fælles disk.
after=$(docker_cmd run --rm -i --network none --user postgres --tmpfs /tmp:size=256m \
    --entrypoint sh "$image" -ec '
    initdb -D /tmp/proeve -U mbfood_owner --auth-host=reject --auth-local=trust \
        </dev/null >/tmp/init.log 2>&1 || { cat /tmp/init.log >&2; exit 1; }
    pg_ctl -D /tmp/proeve -l /tmp/start.log -w start >/dev/null
    psql -Xq -v ON_ERROR_STOP=1 -U mbfood_owner -d postgres -c "CREATE ROLE mbfood" </dev/null
    pg_restore --create --exit-on-error -U mbfood_owner -d postgres
    # Appkontoen skal kunne læse tabellerne og bruge midlertidige tabeller til rolledemoen.
    psql -XqAt -v ON_ERROR_STOP=1 -U mbfood_owner -d mbfood \
        -c "SET ROLE mbfood; CREATE TEMP TABLE proeve (id int); $1"
' sh "$sql" < "$folder/kopi.tmp")

if [[ "$before" != "$after" ]]; then
    echo "Kopien afviger. Prøv igen, når ingen registrerer nye handler." >&2
    exit 1
fi
mv "$folder/kopi.tmp" "$folder/mbfood.dump"
echo "Alle ni tabeller stemmer efter gendannelse."
echo "$after" | sed -n '1p'
echo "Kopien ligger i $folder/mbfood.dump"
