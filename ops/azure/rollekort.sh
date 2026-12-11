#!/bin/sh
# Lav én lokal tekstfil pr. rolle uden at skrive adgangskoder i terminalen.
set -eu
umask 077
cd "$(dirname "$0")/../.."
settings=.platform-secrets/azure/app.env
cards=.platform-secrets/azure/rollelogins
mkdir -p "$cards"
chmod 700 "$cards"
for role in indkoeb modtagelse lager salg oekonomi; do
    case "$role" in
      indkoeb) label=Indkøber ;;
      modtagelse) label=Varemodtager ;;
      lager) label=Lageransvarlig ;;
      salg) label=Salg ;;
      oekonomi) label=Økonomi ;;
    esac
    key=$(printf '%s' "$role" | tr 'a-z' 'A-Z')
    password=$(sed -n "s/^MBFOOD_PASSWORD_$key=//p" "$settings")
    test -n "$password"
    draft=$(mktemp "$cards/kort.XXXXXXXX")
    trap 'rm -f "$draft"' EXIT HUP INT TERM
    printf 'MB FOOD i Azure\nRolle: %s\nBrugernavn til API: %s\nAdgangskode: %s\nAdresse via gruppens SSH-tunnel: http://localhost:18200\n' \
        "$label" "$role" "$password" > "$draft"
    mv "$draft" "$cards/$label.txt"
done
printf 'De fem private rollekort ligger i %s.\n' "$cards"
