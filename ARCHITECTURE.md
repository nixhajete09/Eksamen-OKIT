# Én app, én handel og to maskiner

Medarbejderne bruger samme FastAPI-app. Jinja2 bygger siderne, og PostgreSQL gemmer handlen. Ét køb kan blive modtaget ad flere omgange. Hver modtagelse opretter et parti. Salgsordren reserverer kasser af en vare. Ved udlevering vælger salg det fysiske parti, og kasserne trækkes fra lageret. Betalingen hører til salgsordren og kan registreres efter fuld udlevering.

```mermaid
flowchart LR
   F[Salgsprognose og lager] --> G[Indkøber godkender]
   G --> I
   I[Indkøbsordre] --> P[Lagerparti]
   P --> U[Udlevering]
   K[Kunde] --> O[Salgsordre]
   O --> U
   O --> B[Betaling]
```

## Hvordan ved vi, hvad vi skal købe?

Indkøbsassistenten er en [domæneservice i appen](app/purchasing.py). Den besvarer to spørgsmål. Hvor meget regner vi med at sælge i den valgte måned? Hvor meget mangler vi på lageret for at kunne levere det?

**Først beregner vi salget.** [Demofilen](app/demosalg.csv) indeholder 480 simulerede månedstal for fire varer fra 2016 til 2025. De er lavet med forskellige sæsoner, årlig udvikling og tilfældige udsving. Hver vare skal have tolv tal pr. år. En manglende måned kan betyde noget andet end nul solgte kasser.

For hver vare bruger vi [lineær regression](https://docs.python.org/3/library/statistics.html#statistics.linear_regression) til at lære udviklingen i det gennemsnitlige månedssalg år for år. Vi beregner, hvor meget hver måned plejer at ligge over eller under gennemsnittet. De to dele giver [en prognose med sæson og tendens](https://otexts.com/fpp3/regression.html). Vi afrunder til hele kasser og sætter negative skøn til nul. Vi kan flytte en salgstop fra juli til februar i en [prøve](tests/test_purchasing.py) og se, at modellen følger med. Der er ingen særregel for jul.

**Så regner vi på lageret.** Forventet nyt salg og allerede lovede kasser skal dækkes. Vi trækker kasser på lager og på vej fra. Varer til kontrol holdes udenfor. På et nyt fælles lager har vi 4 kasser fiskefilet. Med et forventet salg på 24 foreslår assistenten at købe 20. Indkøberen kan se beregningen i appen eller via `GET /api/indkoebsforslag?maaned=12` i Swagger. Serveren kontrollerer antallet igen ved godkendelse, så en gammel side ikke udløser et ekstra køb.

**Hvordan klarede modellen sig?** Vi trænede på 2016–2024 og [holdt hele 2025 ude af træningen](https://otexts.com/fpp3/toolbox.html). De 48 skøn for 2025 ramte i gennemsnit 1,42 kasser ved siden af pr. vare pr. måned. Hvis vi blot gentog samme måned i 2024, var fejlen 2,67. Vi tog den absolutte forskel hver gang, så for høje og for lave skøn ikke udlignede hinanden. Til forslagene for 2026 bruger vi alle ti år.

**Hvad kan vi ikke konkludere?** Resultatet siger noget om demodataene. Inden drift skal modellen afprøves på MB FOODs egne salgstal. Vi antager, at åbne indkøb kommer i tide. Når vi skifter måned, sammenligner vi forskellige behov med samme lager. Vi fremskriver hverken leverancer, tidligere måneders forbrug eller udløbsdatoer. Nye handler på det fælles lager ændrer ikke træningsfilen.

## Hvem kan gøre hvad?

Appen kontrollerer rollen på serveren. Det gælder både et direkte link til kundens kort, søgning, formularen på en ordre og opslag fra Swagger. Indkøb bestiller, modtagelsen registrerer ankomst, lageransvarlig styrer plads og status, salg opretter kunder og udleverer, og økonomi registrerer betaling. Forretningsreglerne genbruges af websider og API. [Regler og roller](app/backend.py)

De fem konti har individuelle koder. Browserens login udløber efter otte timer. Hver formular har en kontrolkode og et unikt handlingsnummer. En gentaget afsendelse af samme handling kan derfor genfinde resultatet. Databasen behandler konkurrerende lagerændringer i rækkefølge. Beløb gemmes i øre. [Datamodellen](app/models.py) · [Login](app/security.py)

## Hvordan kan alle øve sig på den samme handel?

[Rolledemoen](app/demo.py) genskaber handlen for hvert trin. Økonomi kan derfor vælge **Prøv min rolle** og begynde med en udleveret ordre. **Giv videre til …** afslutter det aktuelle login og foreslår næste rolle. På den fælles installation skal den næste medarbejder stadig logge ind med sin kode.

Øvelsen bruger de samme regler og den samme model som det fælles lager. Vi ganger prognosen og startlageret med ti i øvelsen. Vi forventer derfor at sælge 240 kasser fiskefilet og har 40 på lager. Af de 200 nye kasser i `FISK-02` udleverer vi 120 til 250 kr. stykket. Det giver 30.000 kr. i betaling og 80 kasser tilbage i partiet.

PostgreSQL opretter midlertidige tabeller på den enkelte forbindelse med `search_path` sat til `pg_temp`. Når siden har hentet sit resultat, rulles hele forsøget tilbage. Øvelsen kan gentages uden at ændre fælles ordrer, historik eller lagertal i Grafana. Appkontoen skal have rettigheden `TEMPORARY` i databasen `mbfood`. Startscriptet giver den på ældre lokale installationer.

## Hvad gemmer vi i historikken?

Kortets nummer, fx `I40002`, afgør både hvor noten står, og hvem der må se og tilføje noter. Rollen kommer fra det aktuelle login, og databasen sætter tidspunktet. De fem logins viser rollen. Flere personer kan bruge samme rolle, så man kan ikke se den enkelte medarbejders navn.

En handling og dens automatiske opdateringer gemmes sammen i PostgreSQL. Hvis en udlevering afvises, får den ingen plads i historikken. Lageret ser parti og antal. Oplysninger om kundeordren står på kunde- og ordrekortet. En medarbejders egen note bliver kun gemt på det valgte kort og ændrer hverken antal, status eller beløb.

Ved første start opretter appen tabellen `mb_history` ved siden af de eksisterende data. Appen tilføjer løbende nye linjer og viser 20 ad gangen. I [Swagger](http://127.0.0.1:8200/docs) kan du vælge handlingen `note` med `card_id` og `text`. Åbn kortet igen med `GET /api/kort/{nummer}` for at se resultatet.

## Hvor kører det?

Lokalt starter Docker app, database, Prometheus og Grafana. På Azure kører appen og monitoreringen på gruppens app-VM. PostgreSQL kører på en særskilt VM og tilgås over det private net. Swagger har adresse `/docs` på appen. Prometheus henter tællere gennem et beskyttet opslag, og Grafana viser målingerne. Drift og antal kasser kan følges uden at give Grafana adgang til kunde- og betalingskortene.

Ved et minuts manglende kontakt sender Grafana en mail til Mailpit på appmaskinen. Mailpit er en lokal testindbakke. Den sender intet videre, så vi kan demonstrere både fejl og normal drift uden en ekstern mailtjeneste. Et stop af hele appmaskinen kræver overvågning udefra.

[Start lokalt](README.md) · [Installér og kontrollér de to VM’er](ops/azure/README.md)
