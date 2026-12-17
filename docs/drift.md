# Test, drift og udgivelse

[Start MBflow lokalt](../README.md#start-lokalt) før prøverne. Kør kommandoerne fra projektmappen. Se [guiden til Azure](../ops/azure/demo.md), hvis I skal vise den fælles installation.

## Hvordan prøver vi på vores egen computer?

Kør `./ops/start.sh --test`. Prøverne bruger deres egen database. Når du er færdig, kan du stoppe alle lokale tjenester med `docker compose --env-file .env.platform --profile test stop`. Det gemte fælleslager bevares.

| Spørgsmål | Eksempel på en automatisk prøve |
| --- | --- |
| Må vi registrere en betaling før hele ordren er udleveret? | [Regler for ordre og betaling](../tests/test_domain.py) |
| Hvad viser tavlen ved en dellevering omkring midnat? | [Varemodtagelse med dansk tid](../tests/test_receiving.py) |
| Kan vi følge en vare fra indkøb til betaling? | [Gennemgang af handlen](../tests/test_platform.py) |
| Hvad sker der med decemberplanen ved nytår? | [Indkøbsforslag og årsskifte](../tests/test_purchasing.py) |
| Kan en gammel bekræftelse genbruges efter en dellevering? | [Forespørgsler](../tests/test_demands.py) · [Web, API og C5](../tests/test_browser_flow.py) |
| Kan en kasse være salgsklar i dag og stadig holde for kort til en ordre? | [Tidligt pluk, deludlevering og kontrol](../tests/test_demands.py) |

Kør `python3 -m ops.evaluer_prognose` for at [sammenligne modellen med sidste års salg](beslutningsgrundlag.md). Du behøver hverken adgangskoder eller en kørende database.

## Hvad tjekker GitHub, når vi sender kode ind?

[GitHub Actions](https://github.com/nixhajete09/Eksamen-OKIT/actions/workflows/proev-platformen.yml) tester ændringer på udviklingsgrenene. Når vi foreslår en ændring til `dev` eller `main` i en pull request, prøver GitHub også, om koden virker sammen med det, der allerede ligger på grenen.

1. **Kode.** Ruff finder fx stavefejl i variabelnavne. Bandit leder efter sikkerhedsproblemer i Python-koden. Et fund stopper prøven, når Bandit vurderer både alvoren og sikkerheden i vurderingen som mindst middel. Så sparer vi tiden til at starte Docker.
2. **Pakker.** GitHub starter appen i Docker. pip-audit tjekker de installerede Python-pakker for kendte sårbarheder, også de pakker, som andre pakker har hentet.
3. **En handel.** GitHub afprøver de fem roller og deres adgang. Prøven læser Grafana før og efter et køb, tjekker holdbarhed og lagerplads og følger de først udløbende kasser frem til betaling.
4. **Adgang og sikkerhedskopi.** GitHub tjekker, at Salg kan åbne kunden, mens Lager bliver afvist. Så gendannes en kopi af handlen i en tom testdatabase, og GitHub sammenligner handelstabellerne samt indkøbsudtrækket og dets læseadgang.

Er prøven rød, så åbn det første røde trin under **Actions**. Ret fejlen og send ændringen igen. Ved push til `main` eller et versionsmærke som `v1.0` kører [udgivelsen](../.github/workflows/udgiv-platformen.yml) den samme prøve én gang, før den gemmer Docker-imaget.

## Swagger og Grafana

- [Swagger](http://127.0.0.1:8200/docs) viser appens indgange til andre programmer. Under **Authorize** bruger du fx salgskontoen til `GET /api/kort/K28475`. Skrivehandlinger bruger et unikt `request_id`. Genbrug det, hvis det samme forsøg skal gentages.
- Åbn [indkøbsplanen](http://127.0.0.1:3200/d/bi-december) som `indkoeb`. Her ser du kun fælleslagerets tal. De to øvelser giver aktivitet i appen, men ændrer ikke indkøbsplanen.
- Åbn [Platformens drift](http://localhost:3200/d/mbfood-drift/platformens-drift) og [Lager og handel](http://localhost:3200/d/mbfood-lager/lager-og-handel) som `admin`. Koden står ved `MBFOOD_GRAFANA_PASSWORD` i den lokale `.env.platform`. Brug adresserne som vist, så de to login kan være åbne samtidig.

## Hvad gør vi, hvis en side ikke svarer?

**Medarbejderen** giver fejlnummeret fra skærmen til den driftsansvarlige. Hvis fejlen opstod under fx en bestilling, så tjek først historikken, når appen svarer igen. Ordren kan allerede være gemt.

**Den driftsansvarlige** åbner [Platformens drift](http://localhost:3200/d/mbfood-drift/platformens-drift). Læs først de to felter øverst til venstre. Prometheus tjekker hvert 10. sekund.

| MBflow | Database | Hvad gør vi? |
| --- | --- | --- |
| Svar | Ja | Begge svarede. Tjek også serverfejl de sidste 15 minutter. En enkelt side kan stadig fejle. |
| Svar | Nej | Appen svarer, men kunne ikke læse lageret. Tjek databasen og forbindelsen til den. |
| Intet svar | Ukendt | Prometheus fik ikke svar fra appen. Tjek appen og [helbredstjekket](http://127.0.0.1:8200/health). |
| Ingen data | Ukendt | Tjek, at Prometheus leverer målinger, før du konkluderer noget om driften. |

**Svartid og aktivitet.** Vi viser den gennemsnitlige tid i appen for de sidste fem minutter og antallet af kald pr. minut. Netværkstid indgår ikke. Vi tæller ikke filer, helbredstjek eller målingerne selv. Uden kald viser vi »Ingen trafik« i stedet for en svartid på nul.

**Tidligere udfald.** Find tidspunktet nederst på siden. Rød viser manglende kontakt. Grå viser, at vi ikke kunne måle tilstanden. Grafana viser den seneste halve time som udgangspunkt. Prometheus gemmer målinger i op til syv dage.

Find fejlen lokalt med kommandoen herunder. Erstat eksemplet med nummeret fra skærmen.

```sh
docker compose --env-file .env.platform logs --since 30m web | grep 'fejl=D97A1F7041'
```

Loggen viser tidspunkt, hvilken slags side der fejlede, status og fejltype. Ved `503` med `OperationalError` tjekker vi databaseforbindelsen. API’et giver også fejlnummeret i `error_id`. Hvis selve appen er stoppet, kan den ikke vise en fejlbesked. Se da først, hvilke tjenester der kører med `docker compose --env-file .env.platform ps`.

## Hvornår sender Grafana en alarm?

Åbn [testindbakken](http://127.0.0.1:8025) efter `./ops/start.sh`. Mailpit beholder beskederne lokalt. Ingen i gruppen får en rigtig mail.

Feltet **Driftsalarm** følger kontakten til app og database. Hvis appen ikke svarer eller ikke kan læse databasen i et minut, sender Grafana **MBflow mangler svar**. Når begge svarer igen, kommer **MBflow svarer igen**. Der kan gå nogle sekunder fra måling til mail. Et kort udfald kan nå at farve Grafana rød uden at udløse mail.

**Prøv i en separat testkopi** uden andre brugere. Lad Grafana og Prometheus køre. Stop kun webappen og se, at databasens status bliver ukendt.

```sh
docker compose --env-file .env.platform stop web
```

Vent på den første mail i testindbakken. Det tager normalt 1–2 minutter. Start appen igen, også hvis mailen udebliver.

```sh
docker compose --env-file .env.platform start web
```

Tjek den anden mail og [Platformens drift](http://localhost:3200/d/mbfood-drift/platformens-drift). Gentag eventuelt prøven med `db` i stedet for `web`. Husk at starte den igen.

Hvis hele appmaskinen stopper, stopper Grafana også. Den kan derfor ikke varsle om sit eget stop.

## Kan vi få en handel tilbage?

Kør `./ops/database/backup.sh` på din lokale installation, når ingen registrerer nye handler. Du får en privat kopi og svar på, om lager, historik og betalinger stemmer efter gendannelse. Testdatabasen fjernes automatisk. Det fælles lager er uændret.

**Fra Azure til din computer** kan du køre `./ops/azure/installer.sh hent-backup`, mens begge maskiner allerede er i gang. Kommandoen prøver kopien i en separat lokal database og gemmer den, når alle handelstabeller stemmer. [Det skal være klar på forhånd](../ops/azure/README.md#tag-en-sikkerhedskopi).

## Hvordan udgiver vi MBflow?

**GitHub tester → GitHub gemmer → vi godkender og installerer → Azure tjekker.**

Når vi fletter i `main`, tester GitHub appen og gemmer den færdige Docker-pakke. En fra gruppen vælger, hvornår vi skifter version på den fælles maskine. Vi kopierer én kommando fra den grønne [CD-kørsel](../.github/workflows/udgiv-platformen.yml). Azure tjekker, at pakken er den samme som i prøven, og at appen kan nå databasen.

Appen skal også kræve login og give de rigtige roller adgang. Hvis en af kontrollerne fejler, forsøger scriptet at starte den hidtidige app igen. Opdager vi først en fejl bagefter, kan vi selv [gå tilbage med én kommando](../ops/azure/README.md#gå-tilbage-til-den-forrige-app). Ordrer og betalinger ligger fortsat på den separate databasemaskine.

## Hvordan opdaterer vi skærmbillederne?

[Se designet fra login til betaling](http://127.0.0.1:8200/design) uden login. Du kan også vælge `GET /design` i [Swagger](http://127.0.0.1:8200/docs) og angive `side` fra 1 til 6. Siderne er offentlige og viser faste skærmbilleder med prøvedata, som gruppen kan opdatere.

Ret forklaringerne i [design_text.html](../app/templates/design_text.html). Hvis skærmene har ændret sig, kan [design.mjs](../ops/design.mjs) tage nye billeder af øvelsen på computer og mobil. Brug Chrome, Node.js og den lokale app med hurtiglogin på port 8200. Kør fra projektmappen.

```sh
./ops/start.sh
mappe=$(mktemp -d)
npm install --prefix "$mappe" --ignore-scripts playwright-core@1.66.0
cp ops/design.mjs "$mappe/"
node "$mappe/design.mjs"
./ops/start.sh
```

Gennemse [alle seks sider](http://127.0.0.1:8200/design) og medtag billederne i `app/static/design/` i samme PR. Siden er offentlig. Brug kun øvelsens opdigtede handel. På Azure ligger gennemgangen på samme adresse som appen med `/design` til sidst.

[Til forsiden](../README.md) · [Installation og gendannelse på Azure](../ops/azure/README.md)
