#!/bin/sh
# Installér kun MB FOOD. Første argument er en af de to SSH-værter.
set -eu
cd "$(dirname "$0")/../.."
server=${1:?Brug app eller database}
secrets=.platform-secrets/azure
ssh_settings=${MBFOOD_SSH_CONFIG:-$secrets/ssh_config}
case "$server" in
    database)
        host=mbfood-db
        files="compose.db.yaml ops/database ops/azure/compose.private-db.yaml"
        ;;
    app)
        host=mbfood-app
        files="app Dockerfile requirements.txt requirements-test.txt .dockerignore compose.app.yaml ops/monitoring"
        ;;
    *) printf 'Vælg app eller database.\n' >&2; exit 2 ;;
esac
test -s "$secrets/$server.env"
remote() { ssh -F "$ssh_settings" -o BatchMode=yes "$host" "$@"; }
# Byg en separat kopi, så den aktive version er tilgængelig under overførslen.
release=$(remote 'umask 077; mkdir -p "$HOME/mbfood-platform/releases" "$HOME/mbfood-platform/private"; mktemp -d "$HOME/mbfood-platform/releases/version.XXXXXXXX"')
case "$release" in /home/*/mbfood-platform/releases/version.*) ;; *) exit 2 ;; esac
bundle=$(mktemp)
trap 'rm -f "$bundle"' EXIT HUP INT TERM
# De faste filnavne ovenfor er hele leverancen. Lokale koder sendes separat.
COPYFILE_DISABLE=1 tar --format ustar --exclude=__pycache__ --exclude=.DS_Store -cf "$bundle" $files
remote "tar -xf - -C '$release'" < "$bundle"
revision=$(git rev-parse --verify HEAD)
if ! git diff --quiet HEAD -- $files || [ -n "$(git ls-files --others --exclude-standard -- $files)" ]; then
    revision="$revision med lokale ændringer"
fi
checksum=$(openssl dgst -sha256 -r "$bundle" | cut -d ' ' -f 1)
printf 'Git: %s\nLeverancens SHA-256: %s\n' "$revision" "$checksum" | remote "cat > '$release/version.txt'"
remote 'umask 077; file=$(mktemp "$HOME/mbfood-platform/private/settings.XXXXXX"); cat > "$file" && mv "$file" "$HOME/mbfood-platform/private/settings.env"' < "$secrets/$server.env"
if [ "$server" = database ]; then
    compose="sudo -n docker compose -p mbfood-platform-azure --env-file ../../private/settings.env -f compose.db.yaml -f ops/azure/compose.private-db.yaml"
    remote "cd '$release' && $compose up -d --wait db && $compose exec -T db psql -X -v ON_ERROR_STOP=1 -U mbfood_owner -d mbfood < ops/database/demo.sql"
else
    remote "cd '$release' && mkdir -m 700 .platform-secrets && sed -n 's/^MBFOOD_METRICS_TOKEN=//p' ../../private/settings.env | tr -d '\n' > .platform-secrets/metrics-token && chmod 444 .platform-secrets/metrics-token && sudo -n docker compose -p mbfood-platform-azure --env-file ../../private/settings.env -f compose.app.yaml up -d --build --wait"
fi
remote "ln -sfn '$release' \"\$HOME/mbfood-platform/aktiv\""
printf 'Den aktive MB FOOD-version på %s er %s.\n' "$host" "$release"
