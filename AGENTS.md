# Sådan udvikler vi MB FOOD med Codex

Gruppen bruger Codex til at skrive det meste af koden. Når et medlem bestiller udvikling, driver agenten opgaven fra issue til testet PR og holder [Kanban](https://github.com/users/nixhajete09/projects/4/views/6) og [milepæle](https://github.com/nixhajete09/Eksamen-OKIT/milestones) ajour. Et andet gruppemedlem afprøver og godkender ændringen. Denne fil gælder hele repoet.

## 1. Find opgaven

- Kør `git remote -v`, `git status -sb` og `git fetch origin`. Bevar lokale ændringer. Hvis gruppen beder om næste opgave, vælg et ledigt kort under den aktuelle [milepæl](PLANS.md). Læs issue, kommentarer og eventuel PR. Genoptag din opgave på samme branch. Er en anden tildelt issuet eller har åbnet en PR, så aftal overdragelsen først. En åben PR tæller også, når issuet mangler en ansvarlig.
- Genbrug et eksisterende issue, eller opret ét med behov og et resultat, en anden kan afprøve. Kontrollér, at issuet er på tavlen, har den relevante åbne milepæl og er tildelt det medlem, du arbejder for. Brug medlemmets egen GitHub-konto. Genlæs ejer og status før du starter.
- Sæt issue og kort til `In progress`. Start nye opgaver fra `origin/dev` på `feature/<nr>-<emne>` eller `bugfix/<nr>-<emne>`.

## 2. Byg og efterprøv

- Læs den berørte kode og [arkitekturen](ARCHITECTURE.md). Vælg den enkleste ændring, der opfylder issuet. Opdatér README, hvis brugen ændres. Forklar produktet med egne eksempler uden henvisninger til andre studieopgaver. Brug syntetiske testdata, og hold nøgler, persondata og interne bilag ude af GitHub og prompts.
- Følg [README](README.md) for lokal opsætning. Ved kodeændringer kører du `docker compose run --build --rm tests` og afprøver den ændrede adfærd samt en relevant fejlvej. Ved dokumentændringer kontrollerer du links og følger vejledningen fra en ren klon.
- Gennemgå hele diffen, også nye filer. Forklar reglen, og sammenhold forventet og faktisk resultat. Ret fejl og test igen. Skriv én kort post pr. væsentlig opgave i [AI-loggen](.agents/memory/ai-bidrag.md) med issue, AI-bidrag og kontrol. Henvis til PR’en for detaljer.

## 3. Åbn PR og følg op

- Commit med medlemmets egen Git-identitet. Ved AI-bidrag tilføjes `AI-assisted-by: OpenAI Codex` i commitbeskeden. Push opgavebranchen, og åbn eller opdatér én [PR](.github/pull_request_template.md) til `dev` med `Refs #<nr>`, testresultat og trin til reviewer.
- Knyt issuet til PR’en under *Development*, hvis koblingen mangler. Sæt issue og kort til `In review`, og kontrollér GitHub Actions på seneste commit. Ved rettelser bruges samme issue, branch og PR. Flyt tilbage til `In progress` under rettelsen og til `In review` ved nyt review.
- Et andet gruppemedlem godkender seneste ændring på GitHub før en person merger. Angiv menneskelig kontrol som afventende, indtil den er udført. Når du genoptager arbejdet, kontrollér også, om PR’en er blevet merget siden sidst.
- Efter merge til `dev` noterer du merge-commit i issuet. Det bliver i `In review` frem til release. Efter verificering på `main` lukker du issuet, hvis det stadig er åbent, og sætter kortet til `Done`. Genlæs både issue-status og projektfelt efter hver flytning, og ret en eventuel forskel.
- Milepælens fremdrift følger dens issues. Hvis en opgave skifter milepæl, så ret tilknytningen på GitHub. Luk først en milepæl, når gruppen har verificeret hele dens tekniske mål.

Brug GitHub via den adgang, medlemmet har til repo og Projects. Hvis en handling fejler, genlæs GitHub før du prøver igen. Fortsæt det lokale arbejde, der er afklaret, og oplys præcis hvilken GitHub-opdatering der mangler. Ved release og hotfix gælder [gruppens branchregler](CONTRIBUTING.md).
