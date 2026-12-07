---
name: okit-review
description: Kontrollér en Eksamen-OKIT-ændring før PR eller ved review. Spor acceptkriterier til Git-diff, reproducerbare resultater, AI-bidrag og korrekt GitFlow-retning.
---

# Efterprøv ændringen

Læs [arbejdsregler](../../../CONTRIBUTING.md) og det konkrete issue. Brug PR'ens faktiske base og seneste commit. Ved lokalt arbejde medtages også staged, unstaged og nye filer.

1. Find målbranch og eventuel eksisterende PR. Sammenhold retningen med opgavetypen. Ved lokalt arbejde bruges `git status --short --untracked-files=all`, `git diff` og `git diff --cached`. Læs nye filer enkeltvis inden staging og kør `git diff --cached --check`. Kontrollér commits på en almindelig opgavebranch med `git diff --check origin/dev...HEAD` og `git diff origin/dev...HEAD`. Ved release kontrolleres også kandidatens faktiske forskel fra `origin/main`.
2. Knyt hvert kriterium til den konkrete ændring og en observerbar kontrol. Gentag den vigtigste test og en relevant fejlvej i et sikkert miljø. Følg et eksempel fra README som ny deltager. Kontrollér også links, skabeloner og skjulte mapper. Brug reglen om et selvstændigt produkt i [AGENTS.md](../../../AGENTS.md), og påpeg trin, hvor læseren mangler oplysninger.
3. Gennemgå adgang, dataminimering, driftsrisiko og mulighed for at omgøre ændringen i forhold til diffen. Kontrollér at [arkitektur](../../../ARCHITECTURE.md), instruktioner og AI-log er ajour, hvor de berøres.
4. Beskriv konkrete fejl med fil, sted, konsekvens og reproduktion. Markér uprøvede kriterier, og angiv hvad der blokerer. Skeln mellem agentens kontrol og en persons godkendelse. Brug [PR-skabelonen](../../../.github/pull_request_template.md) ved overdragelse.

Ved review alene afleveres fundene til bestilleren. En agent tæller aldrig som det andet gruppemedlems godkendelse.
