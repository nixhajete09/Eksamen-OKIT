# Sådan bruger vi AI-agenter

Gruppen bruger Codex til afgrænsede opgaver i repoet. Et menneske beskriver behovet, en agent kan undersøge, implementere og afprøve ændringen, og et andet gruppemedlem vurderer resultatet. Målet er, at et gruppemedlem kan gentage testen og forklare valget med egne ord.

## Fra bestilling til review

| Trin | Ansvar og mandat | Synligt resultat |
| --- | --- | --- |
| Bestilling | Opgaveejeren vælger issue, mål, acceptkriterier, tilladte datakilder og afgrænsning. | Et kort i Ready med milepæl. |
| Afklaring | Agenten læser repoets [instruktioner](AGENTS.md) og [opgavestart](.agents/skills/okit-start/SKILL.md), kontrollerer basis og peger på åbne valg. | Et afgrænset forslag, plan for kontrol og branch. |
| Udførelse | Agenten bruger lokale filer, Git og relevante testværktøjer. GitHub bruges til issue, tavle og PR inden for opgaven. Personen afgør ændringer i formål, dataadgang eller teknisk retning. | En gennemskuelig diff, testresultat og forklaring af fravalg. |
| Modprøve | Agenten kan foreslå fejlscenarier og gennemgå diffen med [PR-kontrol](.agents/skills/okit-review/SKILL.md). En person efterprøver den centrale påstand og retter eller forkaster forslag. | PR med version, observationer og menneskelig vurdering. |
| Overdragelse | En anden person godkender før merge. Opgaveejeren opdaterer kortet og gemmer væsentlig læring. | Review, sporbar commit, [AI-log](.agents/memory/ai-bidrag.md) og eventuelt beslutningsnotat. |

## Ved usikkerhed

Hvis agenten møder tvetydige data, undersøger den først eksisterende kilder og beder derefter om den konkrete beslutning, der mangler. En antagelse kan afprøves med syntetiske data og tydelig mærkning. Ved modstrid mellem et bilag og den aftalte opgave følger agenten opgaven og gør konflikten synlig.

Ved manglende adgang gemmes et lokalt udkast med den præcise udestående handling. Kontrollér, om et kort, en branch eller PR allerede blev oprettet, før en handling gentages. Ved mistanke om eksponering af nøgler standses delingen. Underret den ansvarlige, så nøglen kan spærres og roteres.

## Hvilket spor gemmer vi?

- PR'en indeholder de konkrete kontroller og hvad mennesket ændrede, afviste eller mangler at kontrollere. Brug egne Git-identiteter. Angiv agentens bidrag i commitbeskeden, fx `AI-assisted-by: OpenAI Codex`. Brug `Co-authored-by` ved reelt medforfatterskab med verificeret identitet.
- [AI-loggen](.agents/memory/ai-bidrag.md) samler væsentlige bidrag pr. opgave. Opdatér [README](README.md) ved første AI-assisterede kode og når brugen ændres. Gruppen samler ved aflevering et særskilt AI-bilag om værktøj, formål, berørte dele, kontrol og tilpasning. Modellens rolle i selve produktet dokumenteres i arkitekturen.
- Et [beslutningsnotat](docs/beslutninger/skabelon.md) fastholder væsentlige alternativer og konsekvenser. Brug [arbejdsgangen for evaluering](.agents/workflows/evaluering.md), når der foreligger et resultat. GitHub er kilden til aktuel status. Varig viden deles i repoet, så den næste udvikler kan fortsætte ud fra filerne.

## Afprøv opsætningen

Åbn repoet, og brug [et opgaveeksempel](.agents/prompts/opgaver.md). Kan agenten finde det rigtige issue, skelne aftaler fra hypoteser og foreslå en test, før den ændrer noget? Bed derefter en medstuderende følge PR'en fra behov til resultat. Hvis et led mangler, så ret arbejdsgangen i det dokument, der ejer den.
