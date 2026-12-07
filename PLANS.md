# Milepæle for MBFOOD-prototypen

Plan pr. 7. december 2026. Se aktuelle datoer og opgaver på [Kanban-tavlen](https://github.com/users/nixhajete09/projects/4). Del hver milepæl op i nummererede issues med acceptkriterier, som en anden kan afprøve.

| Milepæl | Hvad en anden skal kunne efterprøve | Hvor samler vi resultatet? |
| --- | --- | --- |
| [M1 · 8. dec.](https://github.com/nixhajete09/Eksamen-OKIT/milestone/1) | Forklar én arbejdsgang, rolle, beslutning og ét nøgletal. Aftal ansvar, samarbejde og hvordan gruppens eget mål om mindst 10 % kodebidrag pr. person følges. | Issue med belæg og afgrænsning, beslutningsnotat og arbejdsregler. |
| [M2 · 9. dec.](https://github.com/nixhajete09/Eksamen-OKIT/milestone/2) | Spor et mål til en værdistrøm, 2–3 kritiske kapabiliteter, domænegrænser og en regel. Afklar data til forudsigelse og BI. | Arkitekturskitse, begreber, datagrundlag og begrundede fravalg. |
| [M3 · 10. dec.](https://github.com/nixhajete09/Eksamen-OKIT/milestone/3) | Følg README, start kerneforløbet, kontrollér én regel via API eller integration, læs data tilbage og kør første test. | Kørbare instruktioner, test og versionslink. Påbegynd CI/CD, model og BI i egne opgaver under udviklingen. |
| [M4 · 11. dec.](https://github.com/nixhajete09/Eksamen-OKIT/milestone/4) | Demonstrér forudsigelse i domæneservicen, vurder kvalitet og vis BI-nøgletallet. Afprøv både normal drift og en fejl efter build, test og deployment. | Samme versions-ID, kørselslink, forventet og målt udfald, nye fejl som issues. |
| [M5 · 14. dec.](https://github.com/nixhajete09/Eksamen-OKIT/milestone/5) | En anden starter releasekandidaten fra bunden. Gruppen efterprøver database, adgang, fejlhåndtering, overvågning og gendannelse. | Angiv commit, testmiljø, trin, forventede og faktiske resultater samt kendte begrænsninger i PR'en til `main`. |

## Første afklaring i M1

Vælg to mulige overleveringer i [MBFOODs vareflow](CONTEXT.md). Beskriv for hver, hvad den næste rolle skal beslutte, hvad der allerede virker, og hvordan et problem kan måles. Sammenlign brugerens gevinst, datagrundlag og hvor hurtigt I kan afprøve det. Gem valget og det vigtigste fravalg i et [beslutningsnotat](docs/beslutninger/skabelon.md).

## Før release

Lad en anden udvikler følge [README](README.md) på en ren installation. Kontrollér forudsætninger, konfigurationsnavne, sikker prøveadgang, syntetiske data, start, test, fejlsøgning og stop. Afprøv både kerneforløbet og en fejlvej. Hvis en rettelse ændrer resultatet, så gentag kontrollen og opdatér versionshenvisningerne.
