# Eksamen-OKIT · MBFOOD

Vi skal udvikle en afgrænset prototype, som hjælper en medarbejder hos MBFOOD med at træffe en konkret beslutning. Før vi vælger løsning, skal vi kunne svare på tre spørgsmål. Hvem træffer beslutningen? Hvilke oplysninger har personen på det tidspunkt? Hvordan kan vi se, om resultatet bliver bedre?

**Status ved projektstart** · Vi har valgt case og arbejdsform. Brugerforløb, succeskriterium, arkitektur og teknologier er åbne. Repoet indeholder indtil videre projektets arbejdsgrundlag. Start- og testkommandoer bliver tilføjet med den første kørbare version.

## Start her

1. Find det tekniske issue på [Kanban-OKIT-eksamen](https://github.com/users/nixhajete09/projects/4). Se [milepælene](PLANS.md) og [det vi ved om casen](CONTEXT.md).
2. Aftal acceptkriterier og ansvarlig. Følg [GitFlow og Kanban](CONTRIBUTING.md) fra opgavebranch til review i `dev` og senere release på `main`.
3. Arbejder du med en kodeagent, så start med [AGENTS.md](AGENTS.md). Brug [eksemplerne på opgaver](.agents/prompts/opgaver.md) til at afgrænse mandatet.

## Hvad skal kunne demonstreres?

| Spørgsmål | Hvad vi skal kunne vise |
| --- | --- |
| Hjælper løsningen? | Ét brugerforløb, en begrundet regel, et målbart resultat og en relevant fejlsituation. |
| Hvordan virker den? | En fungerende integration eller teknisk komponent på en cloud- eller containertjeneste. Følg en regel fra domænemodel gennem kode til gemte data. |
| Hvad bidrager data med? | En evalueret prædiktiv model eller ML-model som domæneservice og selvstændige BI-dashboards med et defineret beslutningsformål. |
| Kan andre afprøve den? | Reproducerbar opsætning, build, test, deployment, adgangskontrol, driftsobservationer og gendannelse på en identificerbar version. |

Se [arkitektur og efterprøvning](ARCHITECTURE.md) for de tekniske valg og test. Før hver release skal en ny udvikler kunne følge README fra en ren installation, afprøve kerneforløbet med eksempeldata og kontrollere resultatet på den angivne version.

## AI i udviklingen

Vi bruger OpenAI Codex som kodeagent. Ved opstart har Codex udarbejdet arbejdsregler, skabeloner og dokumentation samt kontrolleret deres sammenhæng. Produktkoden kommer i en senere fase. Når agenten bidrager til kode, beskriver vi her de berørte dele, hvordan vi brugte agenten, og hvilke kontroller og rettelser gruppen foretog.

Se [agentopsætning og ansvar](AGENTIC_SETUP.md) og [log over AI-bidrag](.agents/memory/ai-bidrag.md). En anden i gruppen gennemgår ændringerne inden merge.
