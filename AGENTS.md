# Sådan arbejder vi med Codex

Gruppen bruger Codex til at skrive det meste af koden til MB FOOD. Agenten tager sig af opgaven, koden, testene og opdateringerne på GitHub. Et andet gruppemedlem prøver ændringen og godkender den, før gruppen tager den ind. Det gælder hele repoet.

## Skriv, så gruppen og underviseren kan følge med

Skriv på dansk. Begynd med det, en person skal gøre eller skal kunne se. Skriv fx **“Lageret kan registrere 18 af 20 kasser og se, at der mangler 2.”** Hvis et fagord er nødvendigt, så forklar det første gang. Behold kommandoer og navne på knapper præcise, så læseren kan finde dem igen.

Brug samme sprog i appen, README, opgaver, kort, milepæle, ændringsforslag og navne på automatiske kontroller. Gør det tydeligt, hvad der virker i dag, og hvad gruppen stadig vil bygge. Før du deler en tekst, læs overskriften og de første linjer som en ny læser. Kan man se, hvem det hjælper, hvad der sker, og hvordan man kan efterprøve det? Hvis en rød test eller en fejl kræver handling, så fortæl læseren, hvor man kan begynde.

## Tag en opgave

1. Kør `git remote -v`, `git status -sb` og `git fetch origin`. Bevar lokale ændringer. Find opgaven (et *issue*) på [tavlen](https://github.com/users/nixhajete09/projects/4/views/6). Beder gruppen om næste opgave, så vælg et ledigt kort under den aktuelle [milepæl](PLANS.md).
2. Læs opgaven og dens kommentarer. Tjek, om nogen er i gang eller har åbnet et ændringsforslag (en *pull request*, PR). Fortsæt dit eget arbejde på samme gren. Aftal overdragelsen først, hvis en anden har opgaven eller en åben PR.
3. Genbrug opgaven, eller opret én med et resultat, en anden kan afprøve. Brug medlemmets egen GitHub-konto. Vælg ansvarlig og milepæl, tilføj opgaven til tavlen og tjek tildelingen igen. Sæt både opgave og kort til `In progress`. Start nye opgaver på en arbejdsgren fra `origin/dev` med navnet `feature/<nr>-<emne>` eller `bugfix/<nr>-<emne>`.

## Lav og afprøv ændringen

- Giv hver bruger og tjeneste adgang til netop de oplysninger og handlinger, opgaven kræver. Ved ændringer i adgang, data eller forbindelser skal du afprøve både det, den rette bruger må, og det, en anden får afvist. Beskriv resultatet i PR’en uden at dele koder.
- Læs den relevante kode og [beskrivelsen af appen](ARCHITECTURE.md). Vælg den enkleste ændring, der løser opgaven. Opdatér [README](README.md), når fremgangsmåden ændres. Brug opdigtede testdata. Hold nøgler, persondata og interne bilag ude af GitHub og beskeder til agenter. Forklar produktet ud fra repoet alene.
- Ved kodeændringer følger du README, kører `docker compose run --build --rm tests` og prøver både det forventede forløb og en situation, hvor noget kan gå galt. Ved dokumentændringer følger du vejledningen og dens links fra en ren kopi af repoet.
- Læs alle dine ændringer, også nye filer. Sammenhold det forventede resultat med det, du faktisk så. Ret fejl og prøv igen. Skriv kort i [AI-loggen](.agents/memory/ai-bidrag.md), hvad agenten leverede og kontrollerede. Brug medlemmets egen Git-identitet og `AI-assisted-by: OpenAI Codex` i commitbeskeden ved AI-bidrag.

## Få en anden til at prøve det

1. Send arbejdsgrenen til GitHub. Åbn eller opdatér én [PR](.github/pull_request_template.md) til `dev` med `Refs #<nr>`, resultatet og trin, et andet medlem kan gentage. Knyt opgaven til PR’en under *Development*, hvis forbindelsen mangler. Sæt opgave og kort til `In review`, og se efter resultatet af GitHub Actions på den nyeste ændring.
2. Ved rettelser bruger du samme opgave, gren og PR. Flyt tilbage til `In progress` under arbejdet og til `In review` ved nyt review. En anden person godkender den seneste ændring, og et menneske fletter den ind. Skriv, at gruppens kontrol afventer, indtil den er udført.
3. Når du fortsætter senere, tjek om PR’en er flettet ind i `dev`. Skriv i så fald versionsnummeret fra Git (merge-commit) i opgaven. Kortet bliver i `In review`, indtil gruppen har afprøvet ændringen på `main`. Luk derefter opgaven, hvis den er åben, og sæt kortet til `Done`.

Tjek både status på opgaven og på projektkortet efter hver flytning. Hvis en opgave skifter milepæl, ret det på GitHub. Luk først milepælen, når gruppen har afprøvet hele dens mål. Hvis du mangler adgang, så tjek hvad der faktisk blev gemt, fortsæt det afklarede lokale arbejde og skriv præcis, hvad der mangler på GitHub. [Sådan udgiver gruppen en version](CONTRIBUTING.md)
