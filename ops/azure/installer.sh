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
    indkoeb)
        # Kun ved opgradering. Tilføj to koder. Eksisterende koder må aldrig overskrives.
        umask 077
        for file in app database; do test -s "$secrets/$file.env"; done
        if ! grep -q '^MBFOOD_BI_DB_PASSWORD=' "$secrets/database.env"; then
            printf 'MBFOOD_BI_DB_PASSWORD=%s\n' "$(openssl rand -hex 32)" >> "$secrets/database.env"
        fi
        if ! grep -q '^MBFOOD_BI_DB_PASSWORD=' "$secrets/app.env"; then
            grep '^MBFOOD_BI_DB_PASSWORD=' "$secrets/database.env" >> "$secrets/app.env"
        fi
        if ! grep -q '^MBFOOD_BI_PASSWORD=' "$secrets/app.env"; then
            printf 'MBFOOD_BI_PASSWORD=%s\n' "$(openssl rand -hex 32)" >> "$secrets/app.env"
        fi
        db_key=$(grep -E '^MBFOOD_BI_DB_PASSWORD=[0-9a-f]{64}$' "$secrets/database.env")
        [[ $db_key == "$(grep '^MBFOOD_BI_DB_PASSWORD=' "$secrets/app.env")" ]] || exit 1
        for file in app database; do
            if [[ $file == database ]]; then host=mbfood-db; fi
            grep -E '^MBFOOD_BI_(DB_)?PASSWORD=[0-9a-f]{64}$' "$secrets/$file.env" | remote '
                set -eu
                cd mbfood-platform/private
                test -s settings.env
                while IFS= read -r line; do
                    if old=$(grep "^${line%%=*}=" settings.env); then
                        [ "$old" = "$line" ] || { echo "BI-koderne er forskellige. Tjek dem privat." >&2; exit 1; }
                    else
                        printf "%s\n" "$line" >> settings.env
                    fi
                done'
        done
        echo "Koderne til Indkøb er klar. Installér den valgte databaseversion før appen."
        exit
        ;;
    database)
        host=mbfood-db
        revision=$(git rev-parse --verify --end-of-options "${2:-HEAD}^{commit}")
        files=(compose.db.yaml ops/database ops/azure/compose.private-db.yaml)
        ;;
    *) echo "Vælg app, rollback, tjek, hent-backup, backup, indkoeb eller database." >&2; exit 2 ;;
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
