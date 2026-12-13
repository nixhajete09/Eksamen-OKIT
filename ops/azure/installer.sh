#!/usr/bin/env bash
# Kør på gruppens computer. GitHub viser den færdige app-kommando.
set -euo pipefail
cd "$(dirname "$0")/../.."
secrets=.platform-secrets/azure
host=mbfood-app
remote() {
    ssh -F "${MBFOOD_SSH_CONFIG:-$secrets/ssh_config}" -o BatchMode=yes -o StrictHostKeyChecking=yes "$host" "$@"
}

case "${1:-}" in
    app)
        revision=${2:-}
        id=${3:-}
        if [[ ! $revision =~ ^[0-9a-f]{40}$ || ! $id =~ ^sha256:[0-9a-f]{64}$ ]]; then
            echo "Kopiér hele kommandoen fra den grønne CD-kørsel i GitHub." >&2
            exit 2
        fi
        git cat-file -e "$revision^{commit}" || { echo "Hent versionen med git fetch origin." >&2; exit 1; }
        files=(compose.app.yaml ops/monitoring)
        ;;
    rollback|tjek)
        remote "bash -s -- $1" < ops/azure/skift.sh
        exit
        ;;
    backup)
        host=mbfood-db
        remote 'bash -s -- azure' < ops/database/backup.sh
        exit
        ;;
    hent-backup)
        exec ./ops/database/backup.sh hent
        ;;
    database)
        host=mbfood-db
        revision=$(git rev-parse --verify --end-of-options "${2:-HEAD}^{commit}")
        files=(compose.db.yaml ops/database ops/azure/compose.private-db.yaml)
        ;;
    *) echo "Vælg app, rollback, tjek, hent-backup, backup eller database." >&2; exit 2 ;;
esac

# Hver maskine beholder sine egne koder. Kun første installation kræver en lokal adgangsfil.
release=$(remote 'umask 077; mkdir -p mbfood-platform/releases mbfood-platform/private && mktemp -d "$HOME/mbfood-platform/releases/version.XXXXXXXX"')
[[ $release =~ ^/home/[a-zA-Z0-9._-]+/mbfood-platform/releases/version\.[a-zA-Z0-9]+$ ]]
if ! remote 'test -s mbfood-platform/private/settings.env'; then
    test -s "$secrets/$1.env"
    remote 'umask 077; cd mbfood-platform/private && file=$(mktemp) && cat > "$file" && mv -n "$file" settings.env' < "$secrets/$1.env"
fi

# Kun opsætningen fra den valgte Git-version overføres. Appen er allerede bygget.
git archive "$revision" "${files[@]}" | remote "tar -xf - -C '$release'"
if [[ $1 == app ]]; then
    remote "bash -s -- app '$release' '$revision' '$id'" < ops/azure/skift.sh
else
    remote "cd '$release' && bash -se -- '$revision'" <<'DATABASE'
compose() {
    sudo -n docker compose -p mbfood-platform-azure --env-file ../../private/settings.env \
        -f compose.db.yaml -f ops/azure/compose.private-db.yaml "$@"
}
compose up -d --wait db
compose exec -T db psql -X -v ON_ERROR_STOP=1 -U mbfood_owner -d mbfood < ops/database/demo.sql
echo "Git: $1" > version.txt
ln -sfn "$PWD" ../../aktiv
echo "Databasen er klar."
DATABASE
fi
