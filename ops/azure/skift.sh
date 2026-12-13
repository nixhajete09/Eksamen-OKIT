#!/usr/bin/env bash
# Kører på appmaskinen via installer.sh. Kun én må skifte version ad gangen.
set -euo pipefail

# Test den kørende app med dens egne konti. Koderne bliver inde i containeren.
check_access() {
    "$@" python - <<'PY'
import base64
import json
import os
from contextlib import closing
from http.client import HTTPConnection


def check(path, expected, role=None):
    headers = {}
    if role:
        password = os.environ["MBFOOD_PASSWORD_" + role.upper()]
        token = base64.b64encode(f"{role}:{password}".encode()).decode()
        headers["Authorization"] = "Basic " + token
    with closing(HTTPConnection("127.0.0.1", 8000, timeout=5)) as conn:
        conn.request("GET", path, headers=headers)
        reply = conn.getresponse()
        if reply.status != expected:
            raise SystemExit(f"Adgang for {role or 'gæst'} gav {reply.status}, forventede {expected}.")
        return reply.read()


login = check("/login", 200)
if os.environ.get("MBFOOD_LOCAL_DEMO") != "0" or b'name="demo"' in login or b'name="password"' not in login:
    raise SystemExit("Den fælles app skal kræve adgangskode.")
card = "/api/kort/K28475"
check(card, 401)
if json.loads(check(card, 200, "salg")).get("id") != "K28475":
    raise SystemExit("Salg fik ikke det rigtige kundekort.")
check(card, 403, "lager")
print("Login kræves. Salg kan åbne kunden. Lager bliver afvist.")
PY
}

if [[ $1 == tjek-lokalt ]]; then
    check_access docker compose --env-file .env.platform exec -T web
    exit
fi

cd "$HOME/mbfood-platform"
exec 9>private/skift.lock
flock -n 9 || { echo "En anden er ved at skifte version." >&2; exit 1; }
current=$(readlink -e aktiv || true)
docker_cmd() { sudo -n docker "$@"; }
check_app() { check_access docker_cmd exec -i mbfood-platform-azure-web-1; }
if [[ $1 == tjek ]]; then check_app; exit; fi
image_id() { docker_cmd image inspect --platform linux/amd64 --format '{{.Id}}' "$1"; }
running_id() { docker_cmd inspect --format '{{.ImageManifestDescriptor.Digest}}' mbfood-platform-azure-web-1; }

# Et lokalt navn pr. image gør rollback uafhængig af GitHub og flytbare tags.
pin_image() {
    local tag="mbfood-azure:${2#sha256:}"
    docker_cmd tag "$3" "$tag"
    [[ $(image_id "$tag") == "$2" ]]
    echo "MBFOOD_WEB_IMAGE=$tag" > "$1/image.env"
    echo "Docker: $2" >> "$1/version.txt"
}

# Første gang gemmes den version, som den gamle installation faktisk kører.
if [[ -n $current && ! -s $current/image.env ]]; then
    running=$(running_id)
    original=$(docker_cmd inspect --format '{{.Config.Image}}' mbfood-platform-azure-web-1)
    if [[ $(image_id "$original") != "$running" ]]; then
        echo "Den kørende version kan ikke gemmes til rollback. Stopper før ændringer." >&2
        exit 1
    fi
    pin_image "$current" "$running" "$original"
fi

if [[ $1 == rollback ]]; then
    target=$(readlink -e forrige) || { echo "Ingen tidligere version at gå tilbage til." >&2; exit 1; }
else
    target=$2
    revision=$3
    id=$4
    image="ghcr.io/nixhajete09/eksamen-okit:sha-$revision"
    if [[ -n $current ]] && grep -Fxq "Git: $revision" "$current/version.txt" && [[ $(running_id) == "$id" ]]; then
        curl -fsS http://127.0.0.1:8200/health >/dev/null
        check_app
        echo "Versionen kører allerede. Den tidligere version er bevaret."
        exit 0
    fi
    if [[ $(image_id "$image" 2>/dev/null || true) != "$id" ]]; then
        docker_cmd pull "$image"
    fi
    if [[ $(image_id "$image") != "$id" ]]; then
        echo "Appen svarer ikke til GitHubs prøve. Den nuværende version fortsætter." >&2
        exit 1
    fi
    echo "Git: $revision" > "$target/version.txt"
    pin_image "$target" "$id" "$image"
    mkdir -m 700 "$target/.platform-secrets"
    token="$target/.platform-secrets/metrics-token"
    sed -n 's/^MBFOOD_METRICS_TOKEN=//p' private/settings.env | tr -d '\n' > "$token"
    test -s "$token"
    chmod 444 "$token"
fi

# Compose venter på /health, som også spørger databasen. Tjek den kørende version.
start() {
    local expected actual
    expected=$(sed -n 's/^Docker: //p' "$1/version.txt") || return 1
    [[ $expected =~ ^sha256:[0-9a-f]{64}$ ]] || return 1
    [[ $(image_id "mbfood-azure:${expected#sha256:}") == "$expected" ]] || return 1
    docker_cmd compose -p mbfood-platform-azure --env-file private/settings.env \
        --env-file "$1/image.env" -f "$1/compose.app.yaml" up -d --no-build --wait --wait-timeout 90 || return 1
    actual=$(running_id) || return 1
    [[ $actual == "$expected" ]] || return 1
    check_app || return 1
    if [[ -f "$1/ops/monitoring/indkoeb.py" ]]; then
        python3 "$1/ops/monitoring/indkoeb.py" private/settings.env || return 1
    fi
}

if ! start "$target"; then
    echo "Versionen bestod ikke kontrollen." >&2
    if [[ -n $current ]]; then
        echo "Starter den hidtidige app igen." >&2
        start "$current" || { echo "Tjek appen og databasen manuelt." >&2; exit 1; }
    fi
    exit 1
fi

if [[ -n $current ]]; then ln -sfn "$current" forrige; fi
ln -sfn "$target" aktiv
echo "Appen svarer og har forbindelse til databasen."
cat aktiv/version.txt
