# Væsentlige AI-bidrag

Loggen viser, hvor AI har bidraget til produktet og arbejdsgangen. Notér kun det, der faktisk skete. Henvis til reviewet for den menneskelige kontrol. Et åbent kontrolpunkt beskrives som afventende, indtil der er belæg.

## 7. december 2026 · Arbejdsgang og dokumentation

- **Opgave og ansvarlig** · [#11](https://github.com/nixhajete09/Eksamen-OKIT/issues/11), johanniemann. Relateret til [#5](https://github.com/nixhajete09/Eksamen-OKIT/issues/5).
- **Værktøj og formål** · OpenAI Codex med læsende underagenter til kildegennemgang. Formålet var at bruge eksamenskrav, feedback og gruppens GitHub-aftaler i den tekniske arbejdsgang.
- **Bidrag** · Udkast til README, AGENTS, arbejdsform, planer, arkitekturvejledning, beslutningsnotat, GitHub-skabeloner og agentfiler på `feature/11-agentopsaetning`.
- **Grundlag og kontrol** · Agenten sammenholdt de eksisterende branches, issue #5, tavlens kolonner og M1–M5 med arbejdsformen. En læsende agent opdagede, at en diff mellem commits kunne overse nye lokale filer. Kontrollen omfatter derfor også nye filer og lokale ændringer før commit. En anden i gruppen skal afprøve forløbet og tage stilling til status efter integration i dev.
- **Menneskelig vurdering** · [#13](https://github.com/nixhajete09/Eksamen-OKIT/pull/13) erstattede [#12](https://github.com/nixhajete09/Eksamen-OKIT/pull/12) og blev godkendt før merge til `dev`. Gruppens bestilling fastlagde GitFlow, Kanban og MBFOOD samt tidspunktet for CI/CD.

## 7. december 2026 · Selvstændig produktdokumentation

- **Opgave og ansvarlig** · [#11](https://github.com/nixhajete09/Eksamen-OKIT/issues/11), johanniemann. Produktet skal kunne forstås og afprøves ud fra repoet alene.
- **Bidrag** · OpenAI Codex tilpassede README, planer, kontekst, arkitektur, agentvejledning, PR-skabelon og denne log på `feature/11-selvstaendigt-produkt`. En læsende agent gennemgik dokumenternes afhængigheder.
- **Kontrol** · Codex gennemgik de sporede filer, lokale links og skabeloner. En anden udvikler skal efterprøve vejledningen ved review. Første kørbare version er endnu ikke tilgængelig.

## 11. december 2026 · Lokal varemodtagelse

OpenAI Codex har bidraget til domæneregel, PostgreSQL-transaktion, FastAPI, tabletformular, Compose, GitHub Actions, test og udviklervejledning i [#17](https://github.com/nixhajete09/Eksamen-OKIT/issues/17). Gruppen ønskede en afgrænset første levering med samme issue på Kanban og M3. Codex har kørt 16 automatiske test mod PostgreSQL. De omfatter bl.a. samtidige indsendelser, ændret kvittering og direkte aflæsning af gemte data. Ved kontrol af formularen tilføjede Codex en vej til en ny kvittering ved konflikt. Gruppens egen afprøvning og godkendelse af PR'en afventer review.

## 11. december 2026 · Fælles agentvejledning

I [#23](https://github.com/nixhajete09/Eksamen-OKIT/issues/23) samlede OpenAI Codex vejledningen i AGENTS.md og tilpassede GitHub-skabelonerne. Fra en ren klon kontrollerede Codex links, issueformularen og Compose-testene. En agent læste klonen uden samtalehistorik og gennemspillede arbejdsgangen. Det førte til en præcisering om åbne PR’er på issues uden en ansvarlig.

## Ved næste bidrag

Skriv kort, hvilket issue det gjaldt, hvad agenten leverede, og hvordan resultatet blev kontrolleret. Link til issue eller PR. Reviewerens egne observationer hører til i GitHub-reviewet.
