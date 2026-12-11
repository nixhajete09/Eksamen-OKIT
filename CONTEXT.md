# Projektkontekst

## Det har vi besluttet

**11. december 2026.** Første tekniske forløb er modtagelse af en standardvare i hele kasser. Lageret registrerer en dellevering, og indkøb får den åbne rest. Vi prøver det på syntetiske data og samler app, PostgreSQL og automatiske test i [#17](https://github.com/nixhajete09/Eksamen-OKIT/issues/17). [Tekniske milepæle](PLANS.md)

Vi udvikler en prototype til MBFOOD. Gruppen bruger GitFlow, GitHub Projects og menneskeligt review. Beslutninger om brugerforløb, teknologi, data og måltal træffes på grundlag af validerede behov. [Arbejdsform](docs/beslutninger/0001-arbejdsform.md)

## Hvad ved vi om behovene?

MBFOODs vareflow går fra indkøb til levering og opfølgning. De 17 behov B01–B17 fra den interne behovsbeskrivelse v0.46 med tilføjelser er kandidater til afklaring. Angiv behovs-ID som kilde i issuet. Beskriv overleveringen med rolle, beslutning og et anonymiseret eksempel, så en udvikler kan forstå opgaven uden adgang til det interne materiale.

| Spørgsmål til afklaring | Hvad kan afgøre det? |
| --- | --- |
| Hvilke begreber og enheder bruger de to roller? | Følg én anonymiseret situation, og lad begge forklare den samme mængde og status. |
| Hvad kan medarbejderen se, når beslutningen træffes? | Find tidspunkt, kilde og ansvarlig. Undersøg eksisterende funktioner, og kontrollér et afvigende forløb. |
| Hvor stort er behovet? | Aftal observation, periode, udgangspunkt og nøgletal. Undersøg om et enklere arbejdsgreb kan løse det. |
| Kan en model hjælpe? | Aftal hvilket udfald der kan efterprøves, og hvad en forkert vurdering koster. Undersøg dataadgang før valg af model. |

Markér kilden som observation, udsagn, foreløbig fortolkning eller åbent spørgsmål. To gengivelser af samme udsagn er én kilde. Et billede dokumenterer det viste eksempel. Omfang, årsag og effekt skal efterprøves særskilt. Hold råmateriale og identificerbare oplysninger i gruppens interne arbejdsrum.

## Erfaringer vi vil bruge

- **Prioritering.** Gør det synligt, hvilket alternativ analysen fik os til at fravælge. Knyt den valgte kapabilitet til en handling og en målbar gevinst.
- **Afprøvning.** Lad en anden prøve kerneforløbet. Vis hvorfor data er relevante for beslutningen, og efterprøv lagring, adgang, fejl og gendannelse. Lad domæne- og datamodel følge ændringerne i koden.
- **Review.** Kan en anden i gruppen udpege reglen i koden, forklare vurderingen af et AI-forslag og gentage kontrollen? Gem svaret i PR'en, mens detaljerne er friske.

## Kilder og vedligehold

Se [produktmålene](README.md) og [de tekniske kontroller](ARCHITECTURE.md). Aftaler om arbejdsform står i [issue #5](https://github.com/nixhajete09/Eksamen-OKIT/issues/5) og på [tavlen](https://github.com/users/nixhajete09/projects/4).

Opdatér denne side ved en bekræftet ændring med dato, grundlag og link til beslutningen. Behold opgavestatus på tavlen.
