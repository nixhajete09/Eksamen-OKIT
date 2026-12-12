# Én app, én handel og to maskiner

Medarbejderne bruger samme FastAPI-app. Jinja2 bygger siderne, og PostgreSQL gemmer handlen. Ét køb kan blive modtaget ad flere omgange. Hver modtagelse opretter et parti. Salgsordren reserverer kasser af en vare. Ved udlevering vælger salg det fysiske parti, og kasserne trækkes fra lageret. Betalingen hører til salgsordren og kan registreres efter fuld udlevering.

```mermaid
flowchart LR
   I[Indkøbsordre] --> P[Lagerparti]
   P --> U[Udlevering]
   K[Kunde] --> O[Salgsordre]
   O --> U
   O --> B[Betaling]
```

## Hvem kan gøre hvad?

Appen kontrollerer rollen på serveren. Det gælder både et direkte link til kundens kort, søgning, formularen på en ordre og opslag fra Swagger. Indkøb bestiller, modtagelsen registrerer ankomst, lageransvarlig styrer plads og status, salg opretter kunder og udleverer, og økonomi registrerer betaling. Forretningsreglerne genbruges af websider og API. [Regler og roller](app/backend.py)

De fem konti har individuelle koder. Browserens login udløber efter otte timer. Hver formular har en kontrolkode og et unikt handlingsnummer. En gentaget afsendelse af samme handling kan derfor genfinde resultatet. Databasen behandler konkurrerende lagerændringer i rækkefølge. Beløb gemmes i øre. [Datamodellen](app/models.py) · [Login](app/security.py)

## Hvor kører det?

Lokalt starter Docker app, database, Prometheus og Grafana. På Azure kører appen og monitoreringen på gruppens app-VM. PostgreSQL kører på en særskilt VM og tilgås over det private net. Swagger har adresse `/docs` på appen. Prometheus henter tællere gennem et beskyttet opslag, og Grafana viser målingerne. Drift og antal kasser kan følges uden at give Grafana adgang til kunde- og betalingskortene.

[Start lokalt](README.md) · [Installér og kontrollér de to VM’er](ops/azure/README.md)
