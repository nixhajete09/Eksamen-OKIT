# Fra opgave til udgivelse

[AGENTS.md](AGENTS.md) beskriver, hvordan Codex holder styr på kode, prøver og [Kanban](https://github.com/users/nixhajete09/projects/4/views/7).

## Én ændring ad gangen

1. Codex åbner en PR til `dev` og sætter kortet i **In review**.
2. Et andet gruppemedlem følger prøvevejledningen på den seneste version, skriver hvad der skete og godkender, når det virker.
3. Når prøverne er grønne, fletter gruppen PR’en i `dev`. Codex tjekker godkendelse, prøver og fletning, gemmer resultatet på opgaven og lukker den som **Completed**. Kontrollér, at den står i **Done**.

En godkendelse alene betyder, at ændringen stadig venter på at blive flettet. En lukket PR kan også være afvist. Se efter **Merged** og den rigtige gren.

## Én samlet udgivelse

Åbn en PR fra `dev` til `main`. Lad gruppen kontrollere login og hele vareforløbet på den version, der skal udgives. Efter godkendelse og beståede prøver kan gruppen flette. GitHub Actions tester og pakker appen.

Følg [installationen i Azure](ops/azure/README.md) på et selvstændigt kort. Skriv hvilken version der kører, og hvad der blev kontrolleret på de to maskiner. Luk først kortet derefter.

En brugertest har også sit eget kort. Skriv, hvad en førstegangsbruger klarede selv, og hvor der var brug for hjælp. Opret særskilte opgaver til de rettelser, gruppen vil gennemføre.
