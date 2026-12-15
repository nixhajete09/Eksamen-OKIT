#!/usr/bin/env bash
# Tag en privat kopi. Kun en ny, isoleret container må modtage gendannelsen.
set -euo pipefail
umask 077
root=private
docker_cmd() { docker "$@"; }
source_cmd() { docker_cmd exec -i "$source_db" "$@"; }

if [[ ${1:-} == hent ]]; then
    cd "$(dirname "$0")/../.."
    # Kun driftscomputeren gemmer og gendanner den hentede kopi.
    root=${MBFOOD_BACKUP_DIR:-}
    if [[ -z $root && $OSTYPE == darwin* && $(fdesetup isactive) == true ]]; then
        root="$HOME/MB-FOOD-backup"
    fi
    if [[ $root != /* ]]; then
        echo "Angiv MBFOOD_BACKUP_DIR som en fuld sti på et privat, krypteret drev." >&2
        exit 1
    fi
    mkdir -p "$root"
    if git -C "$root" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
        echo "Vælg en mappe uden for Git til den separate kopi." >&2
        exit 1
    fi
    if [[ $(docker context inspect --format '{{.Endpoints.docker.Host}}') != unix://* ]]; then
        echo "Vælg den lokale Docker-forbindelse til gendannelsen." >&2
        exit 1
    fi
    docker info >/dev/null
    image=$(docker compose -f compose.db.yaml config --no-interpolate --images)
    source_cmd() {
        ssh -T -F "${MBFOOD_SSH_CONFIG:-.platform-secrets/azure/ssh_config}" \
            -o BatchMode=yes -o StrictHostKeyChecking=yes -o ConnectTimeout=10 -o ServerAliveInterval=10 \
            mbfood-db sudo -n docker exec -i mbfood-platform-azure-db-1 "$@"
    }
elif [[ ${1:-} == azure ]]; then
    cd "$HOME/mbfood-platform"
    docker_cmd() { sudo -n docker "$@"; }
    source_db=mbfood-platform-azure-db-1
elif [[ $# == 0 ]]; then
    cd "$(dirname "$0")/../.."
    source_db=$(docker compose --env-file .env.platform ps -q db)
else
    echo "Kør ./ops/database/backup.sh lokalt eller ./ops/azure/installer.sh backup til Azure." >&2
    exit 2
fi
if [[ ${1:-} != hent ]]; then
    image=$(docker_cmd inspect --format '{{.Image}}' "$source_db")
    mkdir -p "$root"
fi
folder=$(mktemp -d "$root/backup-$(date +%Y%m%d-%H%M%S).XXXXXX")
cleanup() {
    if [[ ! -f $folder/mbfood.dump ]]; then
        rm -f "$folder/kopi.tmp"
        rmdir "$folder"
        echo "Kopien blev ikke godkendt. Tjek forbindelsen og Docker. Tidligere kopier er bevaret." >&2
    fi
}
trap cleanup EXIT

# Før en opdatering kan den gamle database mangle paller, forespørgsler eller BI.
available=$(source_cmd psql -XqAt -v ON_ERROR_STOP=1 -U mbfood_owner -d mbfood \
    <<< "SELECT to_regclass('mb_pallets') IS NOT NULL, to_regclass('mb_demands') IS NOT NULL,
                to_regclass('mb_indkoeb_bi') IS NOT NULL;")
IFS='|' read -r has_pallets has_demands has_bi <<< "$available"
tables=(mb_customers mb_products mb_purchases mb_lots mb_shipments mb_sales mb_history mb_payments mb_actions)
if [[ $has_pallets == t ]]; then tables+=(mb_pallets); fi
if [[ $has_demands == t ]]; then tables+=(mb_demands); fi

sql="SELECT 'Kasser ' || coalesce(sum(quantity), 0) ||
      ' · Historikposter ' || (SELECT count(*) FROM mb_history) ||
      ' · Betalte ordrer ' || (SELECT count(*) FROM mb_payments WHERE paid_at IS NOT NULL) FROM mb_lots;"
for table in "${tables[@]}"; do
    key=id
    if [[ $table == mb_actions ]]; then key=request_id; fi
    if [[ $table == mb_pallets ]]; then key='lot_id, number'; fi
    sql+="SELECT sha256(convert_to(coalesce(json_agg(t ORDER BY $key)::text, '[]'), 'UTF8')) FROM $table t;"
done

if [[ $has_bi == t ]]; then
    sql+="SELECT sha256(convert_to(coalesce(json_agg(t ORDER BY product_id)::text, '[]'), 'UTF8')) FROM mb_indkoeb_bi t;"
    sql+="SELECT has_table_privilege('mbfood_bi', 'mb_indkoeb_bi', 'SELECT');"
fi

before=$(source_cmd psql -XqAt -v ON_ERROR_STOP=1 -U mbfood_owner -d mbfood \
    <<< "BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY; $sql COMMIT;")
source_cmd pg_dump -U mbfood_owner -Fc mbfood </dev/null > "$folder/kopi.tmp"

# Samme PostgreSQL-version som originalen. Testen har ingen netadgang eller fælles disk.
after=$(docker_cmd run --rm -i --network none --user postgres --tmpfs /tmp:size=256m \
    --entrypoint sh "$image" -ec '
    initdb -D /tmp/proeve -U mbfood_owner --auth-host=reject --auth-local=trust \
        </dev/null >/tmp/init.log 2>&1 || { cat /tmp/init.log >&2; exit 1; }
    pg_ctl -D /tmp/proeve -l /tmp/start.log -w start >/dev/null
    psql -Xq -v ON_ERROR_STOP=1 -U mbfood_owner -d postgres -c "CREATE ROLE mbfood; CREATE ROLE mbfood_bi" </dev/null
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
echo "Alle handelstabeller stemmer efter gendannelse."
if [[ $has_bi == t ]]; then echo "Indkøbsudtrækket og dets læseadgang stemmer også."; fi
echo "$after" | sed -n '1p'
echo "Kopien ligger i $folder/mbfood.dump"
