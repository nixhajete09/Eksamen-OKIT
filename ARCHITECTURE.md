# Sådan hænger MBflow sammen

**Indkøbs-, salgs- og lagerplatform** for MB FOOD · **Fra indkøb til levering**

MBflow samler de fem roller i én FastAPI-app. Jinja2 bygger siderne, og PostgreSQL gemmer handlen. Ét køb kan blive modtaget ad flere omgange. Hver modtagelse opretter et parti. Salgsordren reserverer kasser af en vare. Blandt de salgsklare partier, der holder længe nok til kunden, vælger MBflow det med tidligst udløb. Når Salg bekræfter udleveringen, trækkes kasserne fra lageret. Betalingen hører til salgsordren og kan registreres efter fuld udlevering.

```mermaid
flowchart LR
   F[Salgsprognose og lager] --> G[Indkøber godkender]
   K -->|For få ledige kasser| R[Forespørgsel fra Salg] --> G
   L[Forespørgsel fra Lageransvarlig] --> G
   C[Simuleret C5-fil] --> G
   F --> D[Decemberplan i Grafana]
   G --> I
   I[Indkøbsordre] --> P[Lagerparti]
   P --> A[Paller på køl eller frost] --> U[Udlevering]
   K[Kunde] --> O[Salgsordre]
   O --> U
   O --> B[Betaling]
```

## Hvilke indkøb tillader MBflow?

Ved nye køb skal varenummer, vare og leverandør passe sammen i [det godkendte sortiment](docs/faelles-lager.md#hvilke-varer-kan-vi-købe). Det gælder også via API’et og ved import fra C5. De to kødvarer er **Oksekød (halal)** og **Kylling (halal)** fra den fiktive leverandør Engdal Halal. Godkendelsen bygger på prøvedata. MBflow kontrollerer ingen faktiske halalcertifikater.

## Hvordan hænger MBflow sammen med C5?

![Fra en C5-prøvefil til MBflow og fælleslagerets indkøbsplan i Grafana](docs/systemkort.svg)

I C5-øvelsen godkender indkøberen linjen `C5-4711/1`. Varemodtageren kan følge de 200 kasser på indkøb `I40002`. Grafana viser stadig fælleslagerets tal. De stiplede felter viser, hvor en håndscanner og en webshop senere kunne kobles på.

**Åbne indkøb fra C5.** Indkøberen kan indlæse et køb, der allerede er bestilt. [Filkontrollen](app/c5.py) læser højst 20 linjer i en CSV-fil på op til 16 KB. Hver linje bliver til ét indkøb. Ordrenummer og linjenummer danner en fælles nøgle, fx `C5-4711/1`, så samme linje kun kan gemmes én gang. Ved godkendelse tjekker appen behov og holdbarhed igen. Den gemmer alle nye køb, historik og indkøbstal samlet. Hvis én linje fejler, gemmer den ingen af dem.

## Hvor ligger ansvaret?

| Område | Hvad giver vi videre? |
| --- | --- |
| AI-indkøbsassistent | Indkøberen godkender forslaget. Varemodtageren får indkøbsordren med antal og krav til holdbarhed. |
| Digital varemodtagelse | Varemodtageren aflæser mærket `FISK-02`. Lageret får et parti med eget nummer `P50002`, antal og udløbsdato. |
| Lageroverblik | Salg reserverer et antal af varen `V10001`. Kommer det foreslåede parti til kontrol, vælger appen et andet salgsklart parti ved udlevering, hvis der er et. |

[Forretningsreglerne](app/domain.py) kan [testes uden en database](tests/test_domain.py). Her er tre eksempler på DDD i appen.

- **Lagerplads er et værdiobjekt.** `Køl A3` og `køl a3` er samme plads. En ny stavemåde giver ingen flytning i historikken.
- **Salgsordren styrer betalingen.** Ordren samler reglerne for restantal, beløb og betaling. Den er derfor indgangen til aggregatet. Efter 3 af 8 kasser mangler der 5, og Økonomi må vente.
- **Betaling registreret er en domænehændelse.** Første registrering giver én besked på hvert af kortene for betaling, ordre og kunde. [Appen](app/backend.py) gemmer betalingen og historikken sammen. Hvis det ene fejler, rulles begge dele tilbage.

Se [klasserne, datamodellen og et opslag i PostgreSQL](docs/beslutningsgrundlag.md#fra-kode-til-database).

## Hvad sker der, hvis der mangler en vare?

Salg og Lageransvarlig sender hver deres ønsker til Indkøber. En forespørgsel får et F-nummer. Kun Salg kan vælge en kunde. Indkøber ser varen, antal, ønskedato og besked. Kundens navn og priser bliver hos Salg. Der kan være én åben forespørgsel pr. kunde og vare.

Appen trækker leveringstiden fra ønskedatoen for at finde seneste bestillingsdag. Vi tæller kun kasser, der er fremme og kan holde sig til den aftalte dato. Vi tager højde for reservationer og fordeler kasser til kundeønsker i rækkefølge efter ønskedato. Er fristen overskredet, skal Indkøber bekræfte en senere dato. Hvis en planlagt levering allerede dækker behovet, kan Indkøber bekræfte det uden at købe mere.

Assistentens forslag beregnes for den valgte måned, når Indkøber åbner oversigten. Når Indkøber tager stilling, gemmes beslutningen på et F-kort. Et afvist forslag med samme antal for samme vare, måned og år skjules. Ved godkendelse tjekker appen behov og levering igen. Indkøbsordren følger samme vej til varemodtagelse, uanset hvem der foreslog købet.

Først når varerne er salgsklare, kan Salg oprette ordren fra forespørgslen. Så reserveres kasserne, og betalingen oprettes. [Prøv handlen](docs/faelles-lager.md#når-kunden-ønsker-mere-end-vi-har).

## Hvad viser varemodtagerens tavle?

Kun **Varemodtager** ser [Dagens leveringer](app/templates/receiving.html). Appen læser åbne indkøb og dagens modtagelser fra det fælles lager. En modtagelse på 18 af 20 kasser giver 18 modtaget og 2 i rest. En flytning eller et salg senere på dagen ændrer ikke, hvor mange kasser der kom ind.

Leveringsdatoen afgør, om indkøbet står under **Forventet i dag** eller **Andre åbne indkøb**. Tidspunktet i partiets historik afgør, om modtagelsen tæller med i dag. [Prøverne af tavlen](tests/test_receiving.py) dækker dansk midnat, delvise leveringer og adgang.

## Hvordan finder vi en ledig plads?

Et parti kan være fordelt på flere paller. Hver palle har et nummer inden for partiet, en placering og to tal for kasserne, nemlig modtaget og tilbage. Ved en dellevering foreslår appen standardpakningen. Varemodtageren kan rette fordelingen. Ældre partier får ved første opstart en beregnet fordeling ud fra den registrerede mængde og placering.

I [prøvelageret](app/pallets.py) har hver zone pladserne A1–A4, B1–B4 og C1–C4. Hver plads rummer fire paller, bortset fra Køl A3 med 20 og Frost B2 med fem. Ved modtagelse kan man registrere op til 40 paller ad gangen. Appen kontrollerer plads og temperaturzone, inden den gemmer hele flytningen. Inden for samme parti tømmes pallerne i nummerorden. En tom palle frigiver sin plads.

## Hvordan ved vi, hvad vi skal købe?

Indkøbsassistenten er en [domæneservice i appen](app/purchasing.py). Den besvarer tre spørgsmål. Hvor meget regner vi med at sælge i den valgte måned? Hvor meget mangler vi på lageret for at kunne levere det? Kan varerne holde til forventet salg?

**Først beregner vi salget.** [Demofilen](app/demosalg.csv) indeholder 480 simulerede månedstal for fire varer fra 2016 til 2025. De er lavet med forskellige sæsoner, årlig udvikling og tilfældige udsving. Hver vare skal have tolv tal pr. år. En manglende måned kan betyde noget andet end nul solgte kasser.

For hver vare bruger vi [lineær regression](https://docs.python.org/3/library/statistics.html#statistics.linear_regression) til at lære udviklingen i det gennemsnitlige månedssalg år for år. Vi beregner, hvor meget hver måned plejer at ligge over eller under gennemsnittet. De to dele giver [en prognose med sæson og tendens](https://otexts.com/fpp3/regression.html). Vi afrunder til hele kasser og sætter negative skøn til nul. Vi kan flytte en salgstop fra juli til februar i en [prøve](tests/test_purchasing.py) og se, at modellen følger med. Der er ingen særregel for jul.

**Så regner vi på lageret.** Prognosen gælder hele måneden. Vi trækker månedens udleveringer fra. I den aktuelle måned tæller åbne ordrer med i prognosen. Har vi lovet mere væk end forventet, skal købet stadig dække det lovede. Ved planlægning for en fremtidig måned holder vi de reserverede kasser uden for det frie lager.

Vi regner kun med kasser, der når frem til salgsstart og kan sælges inden udløb. Mangler en dato, eller er partiet til kontrol, tæller det ikke med. Vi regner først på de partier, der udløber først. Kan vi sælge tre kasser inden en fælles udløbsdato, tæller højst tre med til nyt salg, selv om de ligger på to partier. I december 2026 har vi fx 4 brugbare kasser fiskefilet. Med et forventet salg på 24 foreslår assistenten at købe 20. Indkøberen kan se beregningen i appen eller via `GET /api/indkoebsforslag?maaned=12` i Swagger. Serveren tjekker antallet igen ved godkendelse og afviser en formular fra et tidligere år.

**Hvordan klarede modellen sig?** Vi trænede på 2016–2024 og [holdt hele 2025 ude af træningen](https://otexts.com/fpp3/toolbox.html). De 48 skøn for 2025 ramte i gennemsnit 1,42 kasser ved siden af pr. vare pr. måned. Hvis vi blot gentog samme måned i 2024, var fejlen 2,67. Vi tog den absolutte forskel hver gang, så for høje og for lave skøn ikke udlignede hinanden. Til selve forslagene bruger vi alle ti år og fører tendensen frem til det aktuelle danske kalenderår.

**Holder resultatet over flere år?** På [fem årlige prøver](docs/beslutningsgrundlag.md) med i alt 240 skøn blev den gennemsnitlige fejl 1,72 mod 2,40 kasser. Prøven fra 2025 indgår i de fem.

**Hvad kan vi ikke konkludere?** Resultatet siger noget om demodataene. Inden drift skal modellen afprøves på MB FOODs egne salgstal. Når vi skifter måned, sammenligner vi forskellige behov med samme lager. Vi beregner ingen daglige udsving, og vi fremskriver ikke forbruget mellem måneder. Er fristen passeret, kan en decemberbestilling først blive leveret i januar. Planåret er stadig det år, forslaget gælder. Nye handler på det fælles lager ændrer ikke træningsfilen.

## Hvad hvis leveringen er usikker?

Indkøbsassistenten, forespørgsler og C5 bruger samme regel i [`supply`](app/purchasing.py). Vi udelader en åben rest fra dækningen, når en leverings- eller udløbsdato mangler, levering er forsinket, eller udløb ligger før levering. Indkøberen ser restantal, årsag og link til indkøbet. I Grafana viser **Uafklaret** hvor mange af de bestilte kasser det gælder.

En ny bestilling af varen kræver så en aktiv bekræftelse. Via API'et sender Indkøber forslagets `check_reference` som `checked_orders` ved `buy` eller `decide`. Ved C5-import er tjekket knyttet til den signerede forhåndsvisning. Serveren genberegner forslaget under skrivelåsen. Ændres de uafklarede I-numre, restantal eller årsager, skal Indkøber gennemgå det igen. Appen gemmer bekræftelsen i det nye indkøbs historik. Den kan ikke kontrollere samtalen med leverandøren.

## Kan varen holde længe nok?

Modellen skønner salget. Assistenten fordeler det jævnt over måneden og tæller fra leveringsdagen. I C5-øvelsen giver 240 kasser på 31 dage knap 8 om dagen. Så tager det 26 dage at sælge 200 kasser. Levering 1. december giver forventet sidste salg 26. december. [Leverandørens opdigtede vilkår](app/levering.csv) giver udløb 31. december. Kasser med tidligere eller samme dato, som står foran i køen, tæller også med i tiden.

Indkøberen kan kun bestille, når datoen rækker. Varemodtageren sammenligner med mærkningen. Ved forsinkelse flyttes kravet lige så mange dage. Lageret skal vælge en plads til køl eller frost. Systemet kontrollerer pladsens navn. Den fysiske opbevaring skal medarbejderen selv tjekke.

**Hvilket parti skal Salg tage?** Ved direkte salg gælder plukdagen. Ved en ordre fra en forespørgsel sammenligner [`_pick`](app/backend.py) også med kundens ønskedato, en bekræftet dækningsdato og en eventuel tilknyttet indkøbsordres leveringsdato. Den seneste dato bliver kravet til holdbarhed. Vi henter datoerne fra de tilknyttede kort, så ordren ikke har sin egen kopi.

Vi bruger **FEFO**. Blandt salgsklare partier med kasser tilbage, der holder til og med den krævede dato, går det med tidligst udløb først. Ved samme dato går det først registrerede parti først. Partier uden dato eller til kontrol kan ikke sælges.

Ordrekort og server bruger samme regel. Serveren tjekker igen ved hver deludlevering. Hvis resten af det valgte parti sættes til kontrol, kan Salg kun fortsætte med et andet egnet parti. Ellers afventer ordren. [Prøver i PostgreSQL](tests/test_demands.py)

## Hvor får Grafana indkøbstallene fra?

Appen beregner decemberplanen ved start, ved dagens første forespørgsel og ved køb, modtagelse, placering, reservation og udlevering. Det første kald kan være en automatisk driftsmåling. Den gemmer [én række pr. vare](app/analytics.py) med planåret i PostgreSQL sammen med ændringen. Ved fejl rulles begge dele tilbage. Grafana læser de fire rækker hvert 15. sekund. En genindlæsning alene beregner ingen nye tal. Tidspunktet står i tabellen.

Indkøberen kan kun se sin egen oversigt. En separat databasekonto kan kun læse udtrækket. Det indeholder ingen kunder, noter eller betalinger. Driftstallene kommer fortsat fra Prometheus. Der er ingen ekstra server.

## Hvem kan gøre hvad?

Appen kontrollerer rollen på serveren. Det gælder både et direkte link til kundens kort, søgning, formularen på en ordre og opslag fra Swagger. Indkøb bestiller, modtagelsen registrerer ankomst, lageransvarlig styrer plads og status, salg opretter kunder og udleverer, og økonomi registrerer betaling. Forretningsreglerne genbruges af websider og API. [Regler og roller](app/backend.py)

De fem konti har individuelle koder. Browserens login udløber efter otte timer. Hver formular har en kontrolkode og et unikt handlingsnummer. En gentaget afsendelse af samme handling kan derfor genfinde resultatet. Databasen behandler konkurrerende lagerændringer i rækkefølge. Beløb gemmes i øre. [Datamodellen](app/models.py) · [Login](app/security.py)

## Hvordan kan alle øve sig på den samme handel?

Appen genskaber handlen for hvert trin. Når en rolle er færdig i den guidede demo, logger appen automatisk medarbejderen ud og viser næste rolle. I [C5-øvelsen](app/demo.py) sker skiftet med **Giv videre til …**. På Azure logger den næste medarbejder ind med sin egen kode.

Vi bruger de samme regler og den samme model som på fælleslageret. Øvelsernes datoer ligger fast, så man kan gentage dem efter nytår.

- [**Start demo som Salg**](app/guided.py) begynder 15. december 2026. Vi har 4 kasser og bestiller 20. Når kunden modtager 22, er der 2 på lager. Det dækker resten af månedens forventede salg på 24. Kunden betaler 5.500 kr.
- **Prøv C5-import** og **Prøv min rolle** bruger 19. november 2026. Her ganger vi prognosen og startlageret med ti. Indkøberen henter et køb på 200 kasser fra en prøvefil. Kunden køber 120 af dem for 30.000 kr.

PostgreSQL opretter midlertidige tabeller på den enkelte forbindelse med `search_path` sat til `pg_temp`. Når siden har hentet sit resultat, rulles hele forsøget tilbage. Øvelsen kan gentages uden at ændre fælles ordrer, historik eller lagertal i Grafana. Appkontoen skal have rettigheden `TEMPORARY` i databasen `mbfood`. Startscriptet giver den på ældre lokale installationer.

## Hvad gemmer vi i historikken?

Kortets nummer, fx `I40002`, afgør både hvor noten står, og hvem der må se og tilføje noter. Rollen kommer fra det aktuelle login, og databasen sætter tidspunktet. De fem logins viser rollen. Flere personer kan bruge samme rolle, så man kan ikke se den enkelte medarbejders navn.

En handling og dens automatiske opdateringer gemmes sammen i PostgreSQL. Hvis en udlevering afvises, får den ingen plads i historikken. Lageret ser parti og antal. Oplysninger om kundeordren står på kunde- og ordrekortet. En medarbejders egen note bliver kun gemt på det valgte kort og ændrer hverken antal, status eller beløb.

Ved første start opretter appen tabellen `mb_history` ved siden af de eksisterende data. Appen tilføjer løbende nye linjer og viser 20 ad gangen. I [Swagger](http://127.0.0.1:8200/docs) kan du vælge handlingen `note` med `card_id` og `text`. Åbn kortet igen med `GET /api/kort/{nummer}` for at se resultatet.

## Hvor kører det?

På Azure går browseren til [MBflow](https://mbfood.20-91-193-131.sslip.io/) via HTTPS. På den delte appmaskine tager Caddy imod den krypterede forbindelse og bruger adressen til at sende besøgende til den rigtige app. MBflow og Aeris har hver sit navn.

```mermaid
flowchart LR
   B[Browser] -->|HTTPS| C
   subgraph Appmaskine
      C[Caddy] --> A[MBflow]
      G[Grafana]
   end
   A -->|Privat net| D[(PostgreSQL på databasemaskinen)]
   G -->|Læser indkøbstal| D
   M[Gruppens computer] -->|Privat SSH-forbindelse| G
```

Begge maskiner skal køre. [Design og UI](https://mbfood.20-91-193-131.sslip.io/design) og [Swagger](https://mbfood.20-91-193-131.sslip.io/docs) kan åbnes i browseren. Medarbejderen logger ind med sin rollekode for at arbejde i appen. Databasen, Grafana og testindbakken er private.

Lokalt starter Docker tjenesterne på samme computer. Prometheus henter målinger gennem et beskyttet opslag. Grafana viser driften og læser indkøbstal fra fælleslageret uden at få adgang til kunde- og betalingskortene.

Prometheus kan se, om appen svarer. Appen oplyser separat, om den kan læse lageret i PostgreSQL. Hvis appen er utilgængelig, er databasens status ukendt. Hastighed og trafik beregnes ud fra tællere uden kundeoplysninger.

Efter et minut uden svar fra appen eller databasen sender Grafana en mail til Mailpit på appmaskinen. Mailpit er en lokal testindbakke. Den sender intet videre, så vi kan demonstrere både fejl og normal drift uden en ekstern mailtjeneste. Et stop af hele appmaskinen kræver overvågning udefra.

[Start lokalt](README.md) · [Installér og kontrollér de to VM’er](ops/azure/README.md)
