# MB FOOD · Fra indkøb til levering

MB FOOD køber fiskefilet hos Nordhavn Fisk og sælger kasserne videre til Havnekøkkenet. I lagerplatformen kan fem medarbejdere følge samme vare. Et indkøb får et nummer, hver modtagelse bliver et lagerparti, og en udlevering knytter partiet til kundens ordre. Betalingen kan åbnes direkte fra ordren.

**Skal I vise løsningen på Azure?** [Start, vis de fem roller og sluk igen](ops/azure/demo.md). Her finder I også beskeder til jeres AI.

## Sådan brugte vi AI til at udvikle MB FOOD

Vi brugte Codex-appen til at skrive størstedelen af koden. Vi beskrev en opgave, og Codex kunne selv læse og ændre flere filer, køre tests og rette fejl. Det kaldes agentisk udvikling. Vi valgte, hvad appen skulle kunne, afprøvede løsningen og tog stilling til ændringerne på GitHub.

Vi arbejdede primært fra Johans computer for at bevare sammenhængen i samtaler, beslutninger og fejlrettelser. [AI-deklarationen](docs/ai-deklaration.md) forklarer arbejdsdelingen, modellerne og værktøjerne. [AI-loggen](.agents/memory/ai-bidrag.md) viser konkrete ændringer og prøver.

## Åbn platformen lokalt

Du skal bruge Docker med Compose, Python 3 og OpenSSL. Åbn projektmappen og kør:

```sh
./ops/start.sh
```

## Følg ét parti gennem fem roller på 5–8 minutter

Åbn [loginsiden](http://127.0.0.1:8200/login) og vælg **Start demo som indkøber**. De 5–8 minutter er med tid til at forklare, hvad der sker ved hvert trin. **Giv videre til …** logger dig ud og åbner loginsiden med næste rolle valgt. Lokalt er ét klik nok til at logge ind. På den fælles installation skal hver medarbejder bruge sin egen kode.

| Rolle | Tid | Det gør du i øvelsen |
| --- | --- | --- |
| Indkøber | 1–2 min. | Vælg **Se forslag til fiskefilet**. Vi mangler 240 − 40 = 200 kasser og forventer at sælge dem senest 26. december. Vælg **Indlæs 200 kasser fra en C5-fil** → **Vis prøvefil**. Tjek, at de holder til 31. december. Vælg **Godkend i øvelsen**. |
| Varemodtager | 1 min. | Find `C5-4711/1` på indkøb `I40002` og tjek følgesedlen. Læs mærket `FISK-02`, tæl 200 kasser og skriv udløbsdatoen **31.12.2026**. |
| Lageransvarlig | 1 min. | Tjek dato og krav om køl. Flyt `P50002` til `Køl A3` og vælg **Klar til salg**. |
| Salg | 1–2 min. | Reservér 120 kasser fiskefilet til Havnekøkkenet. Ved udlevering foreslår appen `FISK-02`, fordi det udløber før `FISK-01`. Udlevér kasserne. Der er 80 tilbage i partiet og 120 i alt. |
| Økonomi | 1–2 min. | Tjek, at alle 120 kasser på `O58330` er udleveret, og at indbetalingen er på 30.000 kr. Markér betaling `B60002` som betalt. |

**Hvorfor C5?** I øvelsen er varerne allerede bestilt. Prøvefilen efterligner en eksport fra Microsoft Dynamics C5. Brug kun den manuelle bestilling, hvis du vil øve et nyt køb.

[Se, hvordan C5-prøvefilen, lagerappen og Grafana hænger sammen](docs/systemkort.svg).

**Slut i [Grafana](http://127.0.0.1:3200/d/bi-december).** Log ind som `indkoeb` i et privat vindue. Vis, hvad der skal bestilles først på fælleslageret. Tallene er de samme som før øvelsen, fordi de 200 kasser kun findes i demoen.

Vil du kun øve din del? Log ind under **Fælles lager**, og vælg **Prøv min rolle** på overblikket. Øvelsen genskaber de foregående trin og ændrer aldrig det fælles lager.

[Se designet fra login til betaling](http://127.0.0.1:8200/design) uden login. Du kan også vælge `GET /design` i [Swagger](http://127.0.0.1:8200/docs) og angive `side` fra 1 til 6. Siderne er offentlige og viser faste skærmbilleder med prøvedata, som gruppen kan opdatere.

<details>
<summary>Sådan opdaterer vi designgennemgangen</summary>

Ret forklaringerne i [design_text.html](app/templates/design_text.html). Hvis skærmene har ændret sig, kan [design.mjs](ops/design.mjs) tage nye billeder af øvelsen på computer og mobil. Brug Chrome, Node.js og den lokale app med hurtiglogin på port 8200. Kør fra projektmappen.

```sh
./ops/start.sh
mappe=$(mktemp -d)
npm install --prefix "$mappe" --ignore-scripts playwright-core@1.66.0
cp ops/design.mjs "$mappe/"
node "$mappe/design.mjs"
./ops/start.sh
```

Gennemse [alle seks sider](http://127.0.0.1:8200/design) og medtag billederne i `app/static/design/` i samme PR. Siden er offentlig. Brug kun øvelsens opdigtede handel. På Azure ligger gennemgangen på samme adresse som appen med `/design` til sidst.

</details>

## Prøv et åbent indkøb fra C5 på fælleslageret

Her gemmes købet. Vælg enten at hente det fra C5 eller at bestille selv i decemberplanen. Gør kun én af delene.

Vi simulerer en eksport fra Microsoft Dynamics C5 med en CSV-fil. Brug kun opdigtede oplysninger. Der er ingen direkte forbindelse til C5, og appen sender ingen bestilling til leverandøren.

1. Log ind som **Indkøber** under **Fælles lager**. Vælg **Indlæs fra C5** og **Hent prøvefilen som CSV**. Antallet følger lagerets behov og kan derfor afvige fra øvelsens 200 kasser.
2. Vælg filen og tryk på **Vis indhold**. Sammenlign vare, antal, levering, forventet salg og holdbarhed. Først når du trykker **Gem**, ser varemodtageren købet. Kasserne er nu på vej. De tæller først med på lageret, når varemodtageren registrerer dem.
3. Vælg samme fil igen. Appen viser det eksisterende indkøb. Hvis du ændrer enheden fra `BOX` til `KG`, stopper appen hele filen, så du kan rette den.

## Hvad kommer til varemodtagelsen i dag?

Log ind som **Varemodtager** på det fælles lager. **Dagens leveringer** viser, hvad der mangler i dag, andre åbne indkøb og de partier, du og dine kolleger har modtaget i dag. Tavlen følger dansk tid. Brug **Opdatér tavlen** for at hente kollegernes seneste registreringer.

Åbn et indkøb for at registrere en levering. Modtager du fx 18 af 20 kasser, viser tavlen 18 modtaget og 2 i rest. Åbn partiet for at tjekke mærke og dato. Forsinkede indkøb og køb uden leveringsdato står under **Andre åbne indkøb**. Ældre partier findes under **Alle modtagne partier**.

## Hvad skal vi købe til det fælles lager?

Herfra gælder eksemplerne det almindelige overblik, hvor alle fem roller deler de gemte handler. Et nyt lager starter med **4 kasser fiskefilet**. I øvelsen starter vi med 40.

Vælg **Indkøber** og skift mellem **november** og **december** i søjlediagrammet. I alle ti år med opdigtede salgstal stiger salget af svinekam og stegeflæsk op til jul. Assistenten bruger salgstallene fra 2016–2025 til at skønne salget i det aktuelle kalenderår. Ved nytår skifter både appen og Grafana år. Den guidede øvelse bliver i 2026.

**Regneeksempel fra 13. december 2026.** Tallene her og i handlen nedenfor gælder et nyt fælleslager på den dato. Når I selv prøver, så følg årets forslag og datoerne på jeres egne kort.

| Vare | Forventet salg i november | Forventet salg i december | Købsforslag til december |
| --- | ---: | ---: | ---: |
| Svinekam | 44 | 80 | 80 |
| Stegeflæsk | 33 | 59 | 59 |
| Fiskefilet | 22 | 24 | 20 |
| Grønne ærter | 9 | 10 | 0 |

Alle tal er i kasser. Du kan se de ti års tal og modellens prøve på 2025 under **Hvordan er forslaget beregnet?** Alle måneder bruger samme lager. **Bestil** gemmer en indkøbsordre på det fælles lager. Ingen besked går til en virkelig leverandør.

## Hvad bestiller vi først?

1. Åbn [Indkøb til december i Grafana](http://127.0.0.1:3200/d/bi-december) i et privat vindue. Log ind som `indkoeb` med koden ved `MBFOOD_BI_PASSWORD` i den lokale `.env.platform`.
2. Før købet viser Grafana **159 kasser** i regneeksemplet. Fiskefilet står først, fordi den har den tidligste bestillingsfrist. Ved samme frist kommer varen med længst leveringstid først.
3. Har du allerede gemt C5-købet på 20 kasser, så gå til trin 4. Ellers kan du åbne [decemberplanen i MB FOOD](http://127.0.0.1:8200/?maaned=12), vælge **Se datoer** ved fiskefilet og bestille de 20 kasser.
4. Vent op til 15 sekunder. Nu er der **139 kasser** tilbage at bestille, og svinekam står først. En levering tæller kun med i beregningen, hvis den kan nå frem og blive solgt inden udløb.

Søjlerne sammenligner salget i december 2025 med årets prognose. Året står ved varen. Nederst kan du se, om varen kan holde, til den sidste kasse er solgt. Grafana viser den senest beregnede plan. Den guidede øvelse med 200 kasser bruger egne data og ændrer aldrig tallene her.

**Hvad sker der efter nytår?** I en prøve den 13. januar 2027 har vi stadig 4 kasser fiskefilet, 12 kasser ærter og 20 kasser fiskefilet på vej. Ingen af dem holder til december 2027. Derfor er forslaget hele månedens forventede salg på **176 kasser**. Heraf er 25 fiskefilet, 10 ærter, 81 svinekam og 60 stegeflæsk.

## Gennemfør en handel på det fælles lager

Log ind på [MB FOOD](http://127.0.0.1:8200). Følg numrene og antallet på dine egne kort. Tabellen viser eksemplet fra december 2026. De fem koder står ved `MBFOOD_PASSWORD_…` i installationens private indstillingsfil.

| Log ind som | Det gør du | Det kan den næste se |
| --- | --- | --- |
| Indkøber · `indkoeb` | Vælg december og **Bestil 20 kasser** fiskefilet. Spring dette trin over, hvis du har gemt købet fra C5 eller bestilt dem ovenfor. | En indkøbsordre med I-nummer. Bestillingen giver først lagerbeholdning, når kasserne bliver modtaget. |
| Varemodtager · `modtagelse` | Åbn indkøbsordren, skriv `FISK-02` og modtag 20 kasser. I denne prøve bruger du datoen under **Lovet holdbarhed til** som dato på varen. | Et nyt P-nummer med 20 kasser. Der er nu 24 kasser fiskefilet på lageret, når de 4 fra før tælles med. |
| Lageransvarlig · `lager` | Åbn det nye parti, angiv `Køl A3` og vælg **Klar til salg**. | De 20 kasser kan nu sælges. Rollen kan ændre partiets lagerplads og status. |
| Salg · `salg` | Åbn kunden K28475, sælg 6 kasser fiskefilet og udlevér dem fra `FISK-02` på den nye salgsordre. | Den nye O-ordre er udleveret. Der er 14 kasser tilbage i partiet og 18 kasser fiskefilet på hele lageret. Ordren har et link til betalingen. |
| Økonomi · `oekonomi` | Find samme O-nummer, åbn betalingen og markér den som betalt, når pengene er modtaget. | Betalingen på 1.500 kr. kan genfindes fra både kundeprofilen og ordren. |

Efter udleveringen er der 18 kasser fiskefilet tilbage. For at dække det forventede nye salg på 24 foreslår assistenten nu 6 kasser. Grafana viser **145 kasser** at bestille i alt.

**Prøv også at lave en fejl.** Brug en dato før det forventede salg, eller forsøg at lægge fiskefileten på `Frost B2`. Begge dele bliver afvist. Salg får automatisk det godkendte parti med den tidligste gyldige udløbsdato. Hvis partiet ikke rækker, viser ordren det næste parti efter deludleveringen.

**Har I allerede data fra en tidligere version?** Lageransvarlig skal åbne partier med **Mangler dato**, aflæse mærkningen og registrere udløbsdatoen én gang. Datoen låses, når du gemmer. Hvis I bruger simulerede datoer til fiktive prøvevarer, så skriv det i partiets historik. De kasser tæller først med som salgsklare, når dato og opbevaring er i orden. Tallene i eksemplet gælder et nyt lager.

Hvis 18 af de 20 kasser kommer i dag, har vi 22 på lager og 2 på vej. Tilsammen dækker de de forventede 24. Handlerne gemmes også efter en genstart. [Sådan virker prognosen](ARCHITECTURE.md#hvordan-ved-vi-hvad-vi-skal-købe)

## Giv en besked videre

På et kunde-, vare-, indkøbs-, parti-, ordre- eller betalingskort kan du vælge **Historik og noter**. Her vises nye handlinger automatisk. En note bliver på det valgte kort og kan læses af alle med adgang til det. Du kan se rollen og tidspunktet på hver opdatering.

Prøv en dellevering i stedet for den fulde levering i trin 2 ovenfor.

1. Modtag 18 af de 20 kasser som **Varemodtager**. Følg linket fra partiet tilbage til indkøbsordren.
2. Skriv “De sidste to kasser kommer i morgen” under **Historik og noter** og vælg **Gem note**.
3. Åbn indkøbet som **Indkøber**. Du kan se både modtagelsen og beskeden. Der mangler stadig 2 kasser.
4. Prøv det samme link som **Økonomi**. Den rolle har ikke adgang til indkøbet.

Du kan også sætte en note på [kunde K28475](http://127.0.0.1:8200/Kunder/K28475#historik) som **Salg**. Brug kun opdigtede oplysninger. Skriv en ny note, hvis en aftale ændrer sig. Historikken viser opdateringer fra det tidspunkt, hvor funktionen blev taget i brug.

## Find tilbage til et kort

Skriv fx `Havnekøkkenet`, `Fiskefilet` eller et nummer i søgefeltet. Du kan også åbne adresserne direkte. Med **Salg** eller **Økonomi** kan du prøve en handel, der allerede er afsluttet:

[Kunde K28475](http://127.0.0.1:8200/Kunder/K28475) → [Ordre O58329](http://127.0.0.1:8200/Ordre/O58329) → [Betaling B60001](http://127.0.0.1:8200/Betalinger/B60001).

Du møder samme adgangskontrol ved direkte links, søgning og handlinger. V står for vare, I for indkøbsordre og P for lagerparti.

## Hvad tjekker GitHub, når vi sender kode ind?

[GitHub Actions](https://github.com/nixhajete09/Eksamen-OKIT/actions/workflows/proev-platformen.yml) kører automatisk ved hvert push. Når vi foreslår en ændring til `dev` eller `main` i en pull request, prøver GitHub også, om koden virker sammen med det, der allerede ligger på grenen.

1. **Kode.** Ruff finder fx stavefejl i variabelnavne. Bandit leder efter sikkerhedsproblemer i Python-koden. Et fund stopper prøven, når Bandit vurderer både alvoren og sikkerheden i vurderingen som mindst middel. Så sparer vi tiden til at starte Docker.
2. **Pakker.** GitHub starter appen i Docker. pip-audit tjekker de installerede Python-pakker for kendte sårbarheder, også de pakker, som andre pakker har hentet.
3. **En handel.** GitHub afprøver de fem roller og deres adgang. Prøven læser Grafana før og efter et køb, tjekker holdbarhed og lagerplads og følger de først udløbende kasser frem til betaling.
4. **Adgang og sikkerhedskopi.** GitHub tjekker, at Salg kan åbne kunden, mens Lager bliver afvist. Så gendannes en kopi af handlen i en tom testdatabase, og GitHub sammenligner de ni tabeller samt indkøbsudtrækket og dets læseadgang.

Er prøven rød, så åbn det første røde trin under **Actions**. Ret fejlen og send ændringen igen. Ved push til `main` eller et versionsmærke som `v1.0` kører [udgivelsen](.github/workflows/udgiv-platformen.yml) den samme prøve én gang, før den gemmer Docker-imaget.

## Swagger, Grafana og Docker

- [Swagger](http://127.0.0.1:8200/docs) viser appens indgange til andre programmer. Under **Authorize** bruger du fx salgskontoen til `GET /api/kort/K28475`. Skrivehandlinger bruger et unikt `request_id`. Genbrug det, hvis det samme forsøg skal gentages.
- I Grafana kan `indkoeb` læse [decemberplanen](http://127.0.0.1:3200/d/bi-december). Driftskontoen har to andre oversigter. **Lager og handel** viser kasser, åbne køb, åbne salg og ubetalte ordrer. **Platformens drift** viser om appen svarer, og om der har været serverfejl. Begge kræver login med `admin` og koden ved `MBFOOD_GRAFANA_PASSWORD` i `.env.platform`. [Lager og handel](http://127.0.0.1:3200/d/mbfood-lager/lager-og-handel) · [Platformens drift](http://127.0.0.1:3200/d/mbfood-drift/platformens-drift)
- Stop den lokale installation med `docker compose --env-file .env.platform stop`. Data ligger i Docker.
- Kør prøverne efter opsætning med `./ops/start.sh --test`. Prøverne bruger deres egen database.

## Hvad gør vi, hvis en side ikke svarer?

**Medarbejderen** giver fejlnummeret fra skærmen til den driftsansvarlige. Hvis fejlen opstod under fx en bestilling, så tjek først historikken, når appen svarer igen. Ordren kan allerede være gemt.

**Den driftsansvarlige** åbner [Platformens drift](http://127.0.0.1:3200/d/mbfood-drift/platformens-drift). Grafana opdaterer hvert 10. sekund.

| Det ser vi | Betydning |
| --- | --- |
| 🟢 Svar | Appen og databasen svarede ved sidste måling. Tjek også de seneste 15 minutters fejl. |
| 🔴 Intet svar | Målingen mislykkedes. Ved gentagne fejl står der **Tjek driften**. Åbn [helbredstjekket](http://127.0.0.1:8200/health) og se, om appen kan nå databasen. |
| ⚪ Ingen data | Der mangler målinger. Vi kan endnu ikke sige, hvor mange fejl der er. |

Find fejlen lokalt med kommandoen herunder. Erstat eksemplet med nummeret fra skærmen.

```sh
docker compose --env-file .env.platform logs --since 30m web | grep 'fejl=D97A1F7041'
```

Loggen viser tidspunkt, hvilken slags side der fejlede, status og fejltype. Ved `503` med `OperationalError` tjekker vi databaseforbindelsen. API’et giver også fejlnummeret i `error_id`. Hvis selve appen er stoppet, kan den ikke vise en fejlbesked. Se da først, hvilke tjenester der kører med `docker compose --env-file .env.platform ps`.

## Hvornår sender Grafana en alarm?

Åbn [testindbakken](http://127.0.0.1:8025) efter `./ops/start.sh`. Mailpit beholder beskederne lokalt. Ingen i gruppen får en rigtig mail.

Prometheus henter tal fra appen hvert 10. sekund. Appen læser samtidig databasen. Hvis målingerne mangler i et minut, sender Grafana **MB FOOD mangler svar**. Når målingerne er tilbage, kommer **MB FOOD svarer igen**. Et kort udfald kan nå at farve Grafana rød uden at udløse mail.

**Prøv det på din egen computer**, når ingen bruger den lokale app. Lad Grafana køre, og stop kun den lokale webapp.

```sh
docker compose --env-file .env.platform stop web
```

Vent på den første mail i testindbakken. Det tager normalt 1–2 minutter. Start appen igen, også hvis mailen udebliver.

```sh
docker compose --env-file .env.platform start web
```

Tjek den anden mail og [Platformens drift](http://127.0.0.1:3200/d/mbfood-drift/platformens-drift). Hvis hele appmaskinen stopper, stopper Grafana også. Den kan derfor ikke varsle om sit eget stop.

## Kan vi få en handel tilbage?

Kør `./ops/database/backup.sh` på din lokale installation, når ingen registrerer nye handler. Du får en privat kopi og svar på, om lager, historik og betalinger stemmer efter gendannelse. Testdatabasen fjernes automatisk. Det fælles lager er uændret.

**Fra Azure til din computer** kan du køre `./ops/azure/installer.sh hent-backup`, mens begge maskiner allerede er i gang. Kommandoen prøver kopien i en separat lokal database og gemmer den, når alle ni tabeller stemmer. [Det skal være klar på forhånd](ops/azure/README.md#tag-en-sikkerhedskopi).

## Hvordan får vi den nye version ud til MB FOOD?

**GitHub tester → GitHub gemmer → vi godkender og installerer → Azure tjekker.**

Når vi fletter i `main`, tester GitHub appen og gemmer den færdige Docker-pakke. En fra gruppen vælger, hvornår vi skifter version på den fælles maskine. Vi kopierer én kommando fra den grønne [CD-kørsel](.github/workflows/udgiv-platformen.yml). Azure tjekker, at pakken er den samme som i prøven, og at appen kan nå databasen.

Appen skal også kræve login og give de rigtige roller adgang. Hvis en af kontrollerne fejler, forsøger scriptet at starte den hidtidige app igen. Opdager vi først en fejl bagefter, kan vi selv [gå tilbage med én kommando](ops/azure/README.md#gå-tilbage-til-den-forrige-app). Ordrer og betalinger ligger fortsat på den separate databasemaskine.

[Arkitektur og Azure](ARCHITECTURE.md) · [Kanban](https://github.com/users/nixhajete09/projects/4/views/7) · [GitHub Actions](https://github.com/nixhajete09/Eksamen-OKIT/actions) · [Gruppens arbejdsform](AGENTS.md)
