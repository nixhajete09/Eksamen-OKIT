# AI-deklaration for MBflow

**Indkøbs-, salgs- og lagerplatform** for MB FOOD · 15. december 2026

Vi brugte OpenAIs Codex-app med **GPT-6.3 Astra Ultra** og **GPT-6.2 Astra Ultra**. Modelnavnene er oplyst af gruppen.

## Hvad gjorde vi, og hvad gjorde Codex?

Vi beskrev de fem medarbejderes opgaver, valgte mellem forslag og bad om rettelser. Codex kunne selv finde de relevante filer, ændre koden, køre tests og rette fejl. Det kalder vi agentisk udvikling.

Codex skrev størstedelen af koden, bl.a. til skærmbilleder, lagerregler og import af indkøb fra en C5-prøvefil. Vi brugte også Codex til automatiske tests, opsætning af driften, tekniske vejledninger og denne deklaration.

På denne særskilte gren arbejdede en Codex-agent selvstændigt med åbne indkøb, Grafana og afprøvning af salgsprognosen. [AI-loggen](../.agents/memory/ai-bidrag.md) beskriver de lokale prøver. Gruppens tidligere godkendelser vedrører de tidligere udgivelser.

Ved den næste gennemgang skrev Codex to prøver, der viste en fejl ved tidligt pluk. Agenten rettede valget af parti på ordrekortet og ved selve udleveringen, tilføjede flere prøver og afprøvede løsningen i Brave med fiktive konti. Gruppen skal selv gennemgå ændringen før en eventuel udgivelse.

## Hvorfor brugte vi primært én computer?

På Johans computer kunne vi fortsætte i samme Codex-samtale. Når en anden hentede koden fra GitHub, fulgte samtalen ikke automatisk med. Med præcise og opdaterede oplysninger om krav, tidligere forsøg og vores begrundelser kunne Codex bedre tilpasse næste ændring til vores behov.

Johan gemte derfor de fleste ændringer på GitHub. Ved [udgivelse #77](https://github.com/nixhajete09/Eksamen-OKIT/pull/77) stod Johan Niemann som forfatter på alle 17 commits i `app/` eller `tests/`, når vi ser bort fra fletninger. Alle 17 var mærket `AI-assisted-by: OpenAI Codex`. Antallet siger kun lidt om gruppens beslutninger, feedback og godkendelser.

Vi delte [arbejdsreglerne](../AGENTS.md), opgaverne på [Kanban](https://github.com/users/nixhajete09/projects/4/views/7) og [AI-loggen](../.agents/memory/ai-bidrag.md), så andre kunne fortsætte med deres egen agent.

## Hvilke værktøjer brugte vi?

| Værktøj | Sådan brugte vi det |
| --- | --- |
| Codex og underagenter | Codex læste og ændrede filer. Ekstra agenter hjalp sideløbende med bl.a. at kontrollere Git-historikken. |
| Terminalen | Codex brugte Git til at gemme ændringer, Docker Compose til at starte og teste appen samt Azure CLI og SSH til at kontrollere driften. |
| GitHub og Google Drive | Codex brugte plugins til at læse opgaver og kodeændringer på GitHub og opdatere bilag på Drev. MCP (Model Context Protocol) forbinder agenten med værktøjerne. |
| Browserstyring i Brave | Codex prøvede de fem roller, tjekkede Grafana og opdaterede Kanban. |

## Hvordan kontrollerede vi arbejdet?

Vi opdagede, at rolleikonerne manglede i Brave. Codex genskabte fejlen, [rettede ikonerne](https://github.com/nixhajete09/Eksamen-OKIT/commit/1d415a41c10de8ceaffdfef7052bcdeadd169047) og prøvede demoen igen. De automatiske tests havde ikke fanget den visuelle fejl.

GitHub Actions testede bl.a., at appen [afviser dubletter i en C5-fil](../tests/test_c5_format.py#L32-L34). Et andet gruppemedlem godkendte [C5-importen i PR #75](https://github.com/nixhajete09/Eksamen-OKIT/pull/75), før vi flettede ændringen ind i koden. Vi har som gruppe ansvaret for løsningen og skal kunne forklare koden og vores valg.
