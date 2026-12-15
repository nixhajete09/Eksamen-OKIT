# Sådan udvikler vi MBflow

Produktet hedder **MBflow**. MB FOOD er virksomheden. Brug betegnelsen **Indkøbs-, salgs- og lagerplatform** og sloganet **Fra indkøb til levering**.

Tillad kun køb fra [det godkendte sortiment](docs/faelles-lager.md#hvilke-varer-kan-vi-købe), også via API og C5. Kød skal være halal. Tjek varenummer, vare og leverandør, og bevar tidligere handler.

**Skal du hjælpe med en Azure-demo?** Følg [gruppens demoguide](ops/azure/demo.md) og kun den del, brugeren beder om. Hold tjek, start og sluk adskilt. En demo kræver ingen kodeændringer, udgivelse eller ny Kanban-opgave.

Du hjælper med kode, prøver og [Kanban](https://github.com/users/nixhajete09/projects/4/views/7). Gruppen afprøver, godkender og fletter ændringerne. Brug helst GitHubs API. Hvis du skal bruge browseren til GitHub, så arbejd kun i den relevante fane og lad brugerens mus og tastatur være i fred.

1. **Tjek tavlen.** Læs [README](README.md), opgaver, kommentarer og åbne PR’er. Tjek først, om noget i **In review** er blevet flettet siden sidst. Afslut det efter reglen nedenfor. Vælg derefter én ledig opgave med mærket `produkt` fra **Ready**. Tildel den til den, der arbejder på den, og sæt kortet i **In progress**. Brug gruppemedlemmets egen GitHub-konto. Vi bruger ingen milestones.
2. **Bevar andres arbejde.** Kør `git status -sb` og `git fetch origin`. Fortsæt på opgavens gren eller opret en fra `origin/dev`.
3. **Gør det enkelt.** Skriv på dansk med medarbejderens handling og resultat først. Hold digital varemodtagelse, lageroverblik og AI-indkøbsassistenten i én app. Assistenten lærer af simuleret salg. Indkøberen godkender hvert køb. Brug opdigtede data. Hold hemmeligheder og rapportbilag ude af Git.
4. **Prøv det.** Kør `./ops/start.sh` og `./ops/start.sh --test`. Prøv den rette rolle og en rolle, der skal afvises. Gennemlæs alle ændringer og opdatér demovejledningen og [AI-loggen](.agents/memory/ai-bidrag.md) efter behov.
5. **Send til gennemgang.** Brug egen Git-identitet og `AI-assisted-by: OpenAI Codex` i commitbeskeden. Åbn én PR til `dev` med opgavenummer, prøvevejledning og resultat. Knyt opgaven til PR’en, sæt derefter kortet i **In review** og følg GitHub Actions.

## Hvornår er opgaven færdig?

**Udvikling er færdig i `dev`.** Tjek, at prøverne er bestået, et andet gruppemedlem har godkendt ændringen, og PR’en er flettet i `dev`. Tilføj et kort resultat og links til PR og prøver på opgaven. Bevar den oprindelige beskrivelse. Luk opgaven som **Completed**. Kontrollér både den lukkede opgave og **Done** på tavlen. Ret status, hvis de ikke stemmer. Hvis et krav mangler, så hold kortet åbent og fortæl gruppen, hvad der mangler.

**Brugertest og Azure har egne kort.** Luk dem først, når den konkrete prøve er gennemført og resultatet skrevet ned. Saml en udgivelse i én PR fra `dev` til `main`. De færdige udviklingskort bliver i **Done**. [Sådan udgiver vi](CONTRIBUTING.md)
