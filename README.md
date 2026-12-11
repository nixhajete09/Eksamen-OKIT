# MB FOOD · Følg en kasse fiskefilet fra indkøb til lager

MB FOOD forventer at bruge 140 kasser fiskefilet på tre dage. Der er 120 på åbne ordrer og ingen ledige på lageret. Skal indkøb bestille flere? I den lokale demo kan du følge de næste 20 kasser fra købsbeslutning til levering. Alle tal og leverandøren er opdigtede.

## Prøv én ordre fra start til slut

Start Docker, åbn projektmappen i en terminal og kør `./bi/start.sh`. Du skal have Docker Compose og OpenSSL. Første start kan tage et par minutter. Kommandoen viser adresserne og gemmer demoens koder lokalt. Indkøberens kode står ved **MBFOOD_BUYER_PASSWORD** i filen `.env.bi`. Brug samme kode, når du bestiller og når du åbner Metabase.

| Trin | Det gør du | Det kan du se |
| --- | --- | --- |
| 1. Du er indkøber | Åbn [Skal vi bestille fiskefilet?](http://127.0.0.1:8100/indkoeb). Se de ledige kasser, det forventede forbrug og de åbne ordrer. Indtast indkøberens kode og vælg **Vurdér behov og bestil ved behov**. | På en frisk demo er der brug for 20 nye kasser. Testleverandøren bekræfter ordren. Brug det ordrenummer, appen viser. |
| 2. Du står på lageret | Følg linket til din nye ordre. På prøverampen står der 18 af de 20 kasser. Skriv `DEMO-FISK` som parti, indtast `18` og tryk **Gem modtagelse**. | På samme ordre står der nu 20 bestilt, 18 modtaget og 2 i rest. Har demoen andre starttal, viser ordresiden hvilket antal du kan prøve. |
| 3. Du følger op som indkøber | Åbn [Metabase](http://127.0.0.1:3100) som `indkoeb@example.test`. I samlingen **Indkøb · MB FOOD** åbner du **Hvilke leveringer skal vi følge op på?**. Find din ordre under **Alle ordrer og modtagelser**. | De sidste 2 er lovet om tre dage. Ordren står som **Delvist modtaget**. Den kommer først på opfølgningslisten, hvis fristen overskrides og der stadig mangler kasser. Den faste prøveordre `PO-1001` viser en frist, der allerede er overskredet. |
| 4. De sidste kasser kommer | Gå tilbage til samme lagerordre og registrér de sidste 2. Opdatér Metabase. | Nu står der 20 modtaget, 0 i rest og **Leveret til tiden**. |

Lagerappen gemmer købet og modtagelserne. Metabase er indkøberens læseoversigt over de samme ordrer. Dit arbejde bliver gemt, også når du lukker demoen. Har du allerede bestilt, finder du ordren under **Tidligere vurderinger og bestillinger** på indkøbssiden.

**Hvis noget går galt.** Åbn **Prøv en fejl i demoen**, før du bestiller. Vælg et mistet svar og hent det igen på samme sag. Testleverandøren beholder én ordre. Med for få forbrugstal sendes sagen til indkøberen, som kan vælge et antal eller afvise købet. Vælg det almindelige forløb til første gennemspilning.

## Følg med på GitHub

| Hvis du vil se … | Så kig her |
| --- | --- |
| Hvad gruppen arbejder på nu | På [opgavetavlen (Kanban)](https://github.com/users/nixhajete09/projects/4/views/6) er hvert kort en opgave. Åbn kortet for at se, hvem der har den, og hvad der skal virke. |
| Hvad vi vil kunne vise, når en del af projektet er færdig | En [milepæl](https://github.com/nixhajete09/Eksamen-OKIT/milestones) samler opgaver om ét mål. [Vores plan](PLANS.md) forklarer de tre mål med eksempler. |
| Om en ændring har bestået de automatiske prøver | Under [Actions](https://github.com/nixhajete09/Eksamen-OKIT/actions) kan du åbne en kørsel. Et grønt flueben betyder, at prøverne for den version bestod. Ved et rødt kryds kan du åbne det røde trin og se, hvor kontrollen gik galt. |
| Hvilke ændringer gruppen gennemgår | En [pull request (PR)](https://github.com/nixhajete09/Eksamen-OKIT/pulls) er et forslag til en ændring. Her viser vi, hvad vi har prøvet, så en anden i gruppen kan kontrollere det. |

## Hvilke leverandører skal indkøb kontakte?

I [indkøbsoversigten i Metabase](bi/README.md) kan indkøberen se, om de sidste kasser stadig er på vej, eller om den aftalte tid er overskredet. Oversigten kræver login og kan startes sammen med lagerappen fra projektmappen med `./bi/start.sh`.

## Prøv varemodtagelsen alene med en fast ordre

Til demoen skal du have Git, Docker med Compose og en terminal med OpenSSL. Start Docker. Hent gruppens udviklingsversion (`dev`) og åbn mappen i terminalen. Hvis du allerede har hentet projektet, kan du starte i din projektmappe.

```sh
git clone --branch dev https://github.com/nixhajete09/Eksamen-OKIT.git
cd Eksamen-OKIT
```

De første to linjer gemmer lokale adgangskoder til databasen og til prøvekontoen `kvalitet`. Behold filen `.env` på din computer. Den sidste linje starter appen og databasen.

```sh
test -f .env || (umask 077 && printf 'POSTGRES_PASSWORD=%s\n' "$(openssl rand -hex 24)" > .env)
grep -q '^MBFOOD_RELEASE_CODE=' .env || (umask 077 && printf '\nMBFOOD_RELEASE_CODE=%s\n' "$(openssl rand -hex 24)" >> .env)
docker compose up --build --wait web
```

1. Åbn [varemodtagelsen på din computer](http://127.0.0.1:8100/). På en frisk demo viser ordre `PO-1001` 20 bestilte kasser og 0 modtagne.
2. Skriv `DEMO-A` som partinummer og `18` som antal kasser. Tryk **Gem modtagelse**.
3. Nu er 18 kasser modtaget, og der mangler 2. Under **Registrerede modtagelser** står `DEMO-A` én gang med 18 kasser.
4. Genåbn ordren. Du kan også genstarte app og database med `docker compose restart web db`. Når [forbindelsen til databasen](http://127.0.0.1:8100/health) er klar, kan du se de samme tal igen.

Stop demoen med `docker compose down`. De registrerede kasser ligger i databasen til næste gang. Demoen kører på din egen computer. En fælles prøveversion med personlige konti er et mål for [milepæl 5](https://github.com/nixhajete09/Eksamen-OKIT/milestone/5).

## Prøv at reservere og udlevere kasser

Åbn [ordre PO-1002 med 100 bestilte kasser](http://127.0.0.1:8100/orders/PO-1002). Brug et nyt partinummer, fx `FISK-95`. Begge demoordrer bruger samme lager. Har du allerede prøvet ordren på 20 kasser, så følg rækken for dit parti i **Kasser i hvert parti**. Tallene øverst viser hele lageret.

| Det gør du | På lager i partiet | Til kontrol | Reserveret | Kan reserveres |
| --- | ---: | ---: | ---: | ---: |
| Registrér 95 kasser på ordren | 95 | 0 | 0 | 95 |
| Vælg partiet og sæt 5 til kontrol | 95 | 5 | 0 | 90 |
| Reservér 10 til en kunde | 95 | 5 | 10 | 80 |
| Udlevér de 10 reserverede kasser | 85 | 5 | 0 | 80 |
| Frigiv de 5 efter kontrol | 85 | 0 | 0 | 85 |

Der mangler stadig 5 kasser **fra leverandøren** på ordren. De 5, der stod til kontrol, var allerede i bygningen. Ved frigivelse bruger du brugernavnet `kvalitet` og koden fra `MBFOOD_RELEASE_CODE` i din lokale `.env`. Prøv først med et forkert brugernavn og tjek, at alle tal er de samme. I den lokale demo bruges kontoen kun ved frigivelse. [Sådan beregner appen tallene](ARCHITECTURE.md)

## Hvordan kontrollerer vi tallene?

Kør prøverne fra projektmappen. De bruger hver deres midlertidige område i databasen. En af prøverne sender den samme kvittering på 18 kasser to gange og læser de gemte oplysninger. Der skal stadig kun stå én modtagelse og mangle 2 kasser.

```sh
docker compose run --build --rm tests
```

Den automatiske kontrol hedder **Virker varemodtagelsen?** GitHub kører den, når gruppen foreslår en ændring til udviklingsversionen (`dev`) eller den stabile version (`main`), og igen, når ændringen er taget ind. Til sidst starter GitHub appen og kontrollerer, at demoordren og formularen kan åbnes. [Sådan er kontrollen sat op](.github/workflows/test.yml)

<details>
<summary>Se tallene i databasen eller start en ny demo</summary>

Du kan se præcis de oplysninger, et andet program kan hente, i [opslaget for PO-1001](http://127.0.0.1:8100/api/orders/PO-1001). [API-oversigten](http://127.0.0.1:8100/docs) viser også, hvordan et program kan sende en kvittering. Du kan også læse kvitteringerne direkte i databasen med denne kommando.

```sh
docker compose exec db psql -U mbfood -d mbfood -c 'SELECT order_id, receipt_id, lot, quantity FROM receipts ORDER BY created_at'
```

- **Ny, tom demo.** Stop den første demo og start en separat med `docker compose -p mbfood-ny up --build --wait web`. Vælg et nyt navn, hver gang du vil begynde med en tom database. Stop den separate demo med `docker compose -p mbfood-ny down`.
- **Adressen er optaget.** Tilføj fx `MBFOOD_PORT=8101` i `.env`, start appen igen og brug port 8101 i browseren.
- **Docker afviser en mappesti med danske tegn på macOS.** Kør fra mappen ovenover med `docker compose -f "mappenavn/compose.yaml" up --build --wait web`. Udskift `mappenavn` med navnet på din projektmappe.

</details>

## Hvis du udvikler med gruppen

Vi bruger Codex til at skrive det meste af koden. I varemodtagelsen har Codex bl.a. skrevet formularen, reglerne for at tælle kasser og prøverne. I ændringsforslaget kan et andet gruppemedlem se, hvad der blev prøvet, og selv gentage kontrollen. [Opgaven om dellevering](https://github.com/nixhajete09/Eksamen-OKIT/issues/17) · [Log over AI-bidrag](.agents/memory/ai-bidrag.md)

Åbn projektmappen i Codex, indsæt dit opgavenummer, og skriv fx `Læs AGENTS.md og tag issue #<nr> frem til en testet PR.` [Gruppens arbejdsform](CONTRIBUTING.md) · [Agentvejledningen](AGENTS.md) · [Sådan virker varemodtagelsen](ARCHITECTURE.md)
