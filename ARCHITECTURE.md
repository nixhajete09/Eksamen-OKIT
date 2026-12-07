# Arkitektur og teknisk dokumentation

**Status** · Problem, teknologier, komponentgrænser og datakilder er til afklaring. Her dokumenterer vi det godkendte design og linker til den version, der realiserer det. Første arkitekturskitse følger med M2.

## Fra behov til implementering

Udfyld én sammenhængende beskrivelse for det valgte brugerforløb. Giv designforslag og implementerede dele hver sin status. Brug links til issue, beslutningsnotat, kode og test i samme revision.

| Perspektiv | Hvad skal vi kunne forklare? | Hvilket belæg samler vi? |
| --- | --- | --- |
| Forretning · R1–R2 | Hvilket mål og trin i værdistrømmen ændres? Hvem har behovet, og hvilken kapabilitet er afgørende? | Kilde-ID, overlevering, baseline, mål og fravalgt alternativ. |
| Domæne · R3 | Hvor gælder begreberne? Hvilken regel skal altid være sand, og hvem håndhæver den? | Context map ved flere kontekster. Domænemodel med relevante aggregater, entiteter, værdiobjekter og services. Link reglen til kode og test. |
| Lagring og integration · R3–R4 | Hvem ejer data, hvordan udveksles de, og hvad lagres ved fejl eller gentagelse? | Separat fysisk datamodel med nøgler eller dokumentstruktur. Vis sammenhængen med domænet, integrationens kontrakt og faktisk genlæsning. |
| Teknik · R4 | Hvad skal køre sammen, og hvad kan fejle uafhængigt? Hvilket alternativ var enklere? | Systemoversigt og ét sekvensdiagram, begrundet cloud- eller containervalg, startvejledning og grænser for skalering. |
| Kvalitet og drift · R5 | Hvilken fejl skal vi opdage, og hvem kan gendanne løsningen? | Kontroller i relevante miljøer, version, log, måling eller spor, alarm, ansvarlig og afprøvet tilbageførsel. |
| Data og analyse · R6 | Hvilken handling ændrer et modelresultat? Hvilken beslutning hjælper BI med? | Datakilder og dataflow, modellens testresultat og selvstændige BI-dashboards med kontrolleret beregning. |
| Sikkerhed · R7 | Hvem kan læse og ændre hvad? Hvad hvis en kontrol svigter? | Dataminimering, rettigheder, konfiguration, flere relevante beskyttelseslag og negativ adgangstest. |
| Evaluering · R8 | Hvilken effekt har vi faktisk set? Hvad mangler vi at undersøge? | Observeret udfald, teknisk begrænsning og hvilket resultat der ville ændre valget. |

## Kontroller mens vi bygger

- **Regler og data.** Placér forretningsreglen i domænet. Test grænseværdier og fejlsituationer. Ved skrivning afprøves genlæsning i den valgte database. Overvej samtidighed, dobbeltlevering og delvise fejl, hvor hændelser kan gentages.
- **Model.** Definér udfald, tidspunkt og tilgængelige input. Sammenlign på adskilte testdata med en enkel baseline. Begrund metrikken med konsekvensen af en fejl. Vis eksempel på modellens svar gennem en domæneservice og den sikre handling ved utilstrækkelige data.
- **BI.** Angiv kilde, periode, enhed, filtrering, opdatering og ejer for hvert nøgletal. Regn et lille kendt eksempel efter. Beskriv eventuelle supplerende kilder. En driftsmåling som svartid besvarer et andet spørgsmål end brugerens nøgletal.
- **Drift.** Følg én fremprovokeret fejl fra et sikkert testinput til observation, handling og genoprettelse. Registrér miljø og version. Vælg kontrol efter risiko, fx afvist adgang, begrænset kaldemængde eller lavest mulige rettigheder.

Minimum for MVP'en fremgår af eksamensopgavens § 2.2. R1–R8 er vurderingskriterier. Kontrollerne her er gruppens arbejdsmetode. Gem resultaterne i [PR'en](.github/pull_request_template.md) og større tekniske valg i [beslutningsnotater](docs/beslutninger/skabelon.md).
