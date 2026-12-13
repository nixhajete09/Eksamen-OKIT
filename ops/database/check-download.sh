#!/usr/bin/env bash
# Simulér kun SSH. Docker laver og gendanner en rigtig kopi af prøvedata.
set -euo pipefail
cd "$(dirname "$0")/../.."
testdir=$(mktemp -d)
trap 'rm -rf "$testdir"' EXIT
export PATH="$testdir:$PATH" MBFOOD_BACKUP_DIR="$testdir/kopier" MBFOOD_SSH_CONFIG=/dev/null

cat > "$testdir/ssh" <<'STUB'
#!/usr/bin/env bash
set -eu
while [[ $1 != mbfood-platform-azure-db-1 ]]; do shift; done
shift
if [[ ${AFBRYD:-} == ja && $1 == pg_dump ]]; then
    printf 'ufærdig kopi'
    exit 255
fi
exec docker compose --env-file .env.platform exec -T db "$@"
STUB
chmod 700 "$testdir/ssh"

./ops/azure/installer.sh hent-backup
copies=("$MBFOOD_BACKUP_DIR"/*/mbfood.dump)
test -s "${copies[0]}"
echo "Prøver nu et forbindelsesbrud. Den nye kopi skal afvises."
if AFBRYD=ja ./ops/azure/installer.sh hent-backup; then exit 1; fi
test "$(find "$MBFOOD_BACKUP_DIR" -type f)" = "${copies[0]}"
echo "Kun den godkendte kopi er tilbage."
