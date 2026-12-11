# MB FOOD · Varemodtagelse

Lageret kan åbne en indkøbsordre, registrere et parti og se, hvor mange kasser der mangler. Indkøb kan læse den samme ordre. Den lokale demo starter med **20 bestilte kasser fiskefilet på PO-1001**. Alle data er syntetiske.

**Ny i udviklingen?** Klon udviklingsbranchen med `git clone --branch dev https://github.com/nixhajete09/Eksamen-OKIT.git`. Åbn repoets rod i Codex og skriv fx `Læs AGENTS.md og tag issue #<nr> frem til en testet PR.` Indsæt dit issuenummer. [Fælles agentvejledning](AGENTS.md)

## Start lokalt

Brug Docker med Compose og en terminal med OpenSSL. Kør fra repoets rod. Første kommando opretter et lokalt databasekodeord, hvis `.env` mangler. Behold filen, så appen kan forbinde til databasen efter genstart.

```sh
test -f .env || (umask 077 && printf 'POSTGRES_PASSWORD=%s\n' "$(openssl rand -hex 24)" > .env)
docker compose up --build --wait web
```

Åbn [varemodtagelsen](http://127.0.0.1:8100/). Skærmen tilpasser sig tabletbredde. Denne udviklingsversion er kun tilgængelig fra computeren, som kører Docker. Pilotadgang med personlige konti og HTTPS følger i M5. Hvis porten er optaget, sæt fx `MBFOOD_PORT=8101` i `.env` og brug den port i browseren.

## Prøv en dellevering

1. Åbn PO-1001, angiv partinummer `DEMO-A` og **18** kasser, og tryk **Gem modtagelse**.
2. Skærmen viser 20 bestilt, 18 modtaget og 2 udestående. Under *Registrerede modtagelser* står partiet og de 18 kasser.
3. Åbn [ordren som JSON](http://127.0.0.1:8100/api/orders/PO-1001). Hver kvittering har et ID. Et nyt forsøg med samme ID, parti og antal tæller kun én gang. En ny fysisk levering skal have et nyt ID.
4. Genstart med `docker compose restart web db`. Når [sundhedstjekket](http://127.0.0.1:8100/health) svarer, kan du åbne ordren igen og genfinde partiet.

Læs de gemte bevægelser direkte i PostgreSQL:

```sh
docker compose exec db psql -U mbfood -d mbfood -c 'SELECT order_id, receipt_id, lot, quantity FROM receipts ORDER BY created_at'
```

[API-oversigten](http://127.0.0.1:8100/docs) viser opslag og registrering. En ny kvittering giver HTTP 201, identisk gentagelse giver 200, og genbrug af et ID med andre data eller flere kasser end restmængden giver 409.

## Test og stop

```sh
docker compose run --build --rm tests
docker compose down
```

Testene får hvert sit midlertidige databaseskema. Demoordren og dens registreringer ligger i et vedvarende Docker-volume. En frisk demo kan startes med et nyt projektnavn, fx `docker compose -p mbfood-ny up --build --wait web`, efter at den første er stoppet. På macOS kan Buildx afvise en sti med forskelligt kodede danske tegn. Kør da Compose fra modermappen med `-f "mappenavn/compose.yaml"`.

GitHub Actions kører domæne-, API-, formular- og databasetest ved PR til `dev` og `main`. Derefter starter workflowet appen og henter demoordren gennem det publicerede lokale endpoint. [Workflow](.github/workflows/test.yml)

## Afgrænsning og videre arbejde

I denne version er en gemt modtagelse den fysiske tilgang. Kvalitetsfrigivelse, reservation og udlevering er næste del af [M3](https://github.com/nixhajete09/Eksamen-OKIT/milestone/3). Prognose, testleverandør og selvstændigt BI hører til [M4](https://github.com/nixhajete09/Eksamen-OKIT/milestone/4). Pilotudgivelse og gendannelse følger i [M5](https://github.com/nixhajete09/Eksamen-OKIT/milestone/5). Se [arkitekturen](ARCHITECTURE.md), [planen](PLANS.md) og [arbejdsformen](CONTRIBUTING.md).

## AI i koden

OpenAI Codex har bidraget til formular, API, domæneregler, PostgreSQL, test og workflow i [issue #17](https://github.com/nixhajete09/Eksamen-OKIT/issues/17). De automatiske prøver bruger kendte mængder, direkte opslag i databasen og samtidige indsendelser. Et andet gruppemedlem gennemgår ændringen før merge. [Agentvejledning](AGENTS.md) · [AI-log](.agents/memory/ai-bidrag.md)
