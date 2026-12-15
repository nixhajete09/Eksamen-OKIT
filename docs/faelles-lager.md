# Prøv det fælles lager i MBflow

[Start MBflow lokalt](../README.md#start-lokalt), og vælg en rolle under **Fælles lager**. Her arbejder de fem roller med de samme gemte oplysninger. Brug kun opdigtede data. Vil du prøve uden at gemme noget, så vælg **Start demo som Salg** på login eller **Prøv min rolle** i menuen.

**Se en handel uden at ændre noget.** Log ind som **Salg** eller **Økonomi**, søg efter `K28475`, og vælg kundens nummer. Under **Tilknyttede kort** kan du følge ordren til betalingen.

[Kunde K28475](http://127.0.0.1:8200/Kunder/K28475) → [Ordre O58329](http://127.0.0.1:8200/Ordre/O58329) → [Betaling B60001](http://127.0.0.1:8200/Betalinger/B60001).

Du møder samme adgangskontrol ved direkte links, søgning og handlinger. V står for vare, I for indkøbsordre og P for lagerparti.

## Når kunden ønsker mere, end vi har

Her bestiller Indkøber præcis det, kunden mangler. I den [guidede demo](../README.md) bruger vi i stedet assistentens forslag til hele måneden. Prøv på et nyt fælleslager eller følg de tal, I ser på skærmen.

1. **Salg** åbner [Havnekøkkenet](http://127.0.0.1:8200/Kunder/K28475) og vælger 22 kasser fiskefilet. Der er 4 ledige. Vælg den dato, kunden skal bruge dem. Tryk **Send forespørgsel til Indkøb**. F-nummeret følger ønsket. Der er endnu ingen reservation eller betaling. Send én forespørgsel pr. vare.
2. **Indkøber** åbner [Forespørgsler](http://127.0.0.1:8200/Forespoergsler) og vælger **Gennemgå** på rækken fra Salg. Tjek levering, antal og udløb. Hvis de 4 kasser holder til datoen, og ingen er på vej, kan du bestille 18. Du kan også afvise og skrive årsagen i historikken.
3. **Varemodtager** åbner indkøbet på tavlen. Normalt er de 18 kasser fordelt på 10 og 8. Kommer der 9 på hver, så skriv `9, 9` i **Kasser på hver palle**. Gem mærke, antal og udløb.
4. **Lageransvarlig** åbner partiet og vælger fx `Køl A2` til palle 1 og `Køl B3` til palle 2. Vælg **Klar til salg**. På overblikket kan du åbne **Ledige pallepladser** og se, hvor der er plads til flere.
5. **Salg** åbner F-nummeret igen og opretter ordren på 22 kasser. Følg appens plukkeliste, indtil alle kasser er udleveret. Når en palle er tom, bliver pladsen ledig. Økonomi kan nu registrere betalingen.

## Når lageret eller assistenten foreslår et køb

**Lageransvarlig** vælger **Ny forespørgsel til Indkøb**. Vælg **Oksekød (halal)**, skriv 26 kasser i alt, og vælg en dato fire dage frem. Leveringen tager syv dage. Du og Indkøber kan se, at varen kommer tre dage for sent. Skriv eventuelt en besked. Brug fiktive oplysninger, og udelad kundenavne.

**Indkøber** kan aftale en senere levering med lageret og bekræfte datoen ved bestilling. Hvis der allerede er nok på vej, kan du bekræfte dækningen uden at købe dobbelt. Afsenderen kan følge svaret under **Forespørgsler**.

**AI-indkøbsassistenten** viser forslag for den valgte måned på samme side. Vælg **Gennemgå** for at se salgsskøn, levering og holdbarhed. Godkend eller afvis. Ved godkendelse kommer købet på varemodtagerens tavle. Lageret vokser først ved modtagelse.

**Prøv samspillet.** I eksemplet fra december 2026 foreslår assistenten først 20 kasser fiskefilet. Når Indkøber bestiller 18 til Salg til samme dato, falder forslaget til 2. Godkender du i stedet assistentens 20 først, kan du bekræfte Salgs behov uden et ekstra køb.

## Hvilke varer kan vi købe?

MBflow godkender kun disse kombinationer af varenummer, vare og leverandør ved nye indkøb. Kød skal være halal. Det gælder også forslag fra assistenten og indkøb fra C5.

| Nummer | Vare | Leverandør | Normal leveringstid | Kasser pr. hel palle | Opbevaring |
| --- | --- | --- | ---: | ---: | --- |
| V10001 | Fiskefilet | Nordhavn Fisk | 11 dage | 10 | Køl |
| V10002 | Grønne ærter | Enggård Grønt | 4 dage | 25 | Frost |
| V10005 | Oksekød (halal) | Engdal Halal | 7 dage | 20 | Køl |
| V10006 | Kylling (halal) | Engdal Halal | 5 dage | 15 | Køl |

Leverandørerne, halalstatus og vilkårene er opdigtede. MBflow kontrollerer ingen faktiske halalcertifikater. En leveringsdato fra C5 gælder for det konkrete køb. Når sortimentet ændres, beholder tidligere handler deres oprindelige varenumre.

## Hvad skal vi købe?

Et nyt lager og den guidede demo starter begge med **4 kasser fiskefilet**. Den separate C5-øvelse starter med 40.

Log ind som **Indkøber** og skift mellem **november** og **december** i søjlediagrammet. I alle ti år med opdigtede salgstal stiger salget af både oksekød og kylling i december. Assistenten bruger salgstallene fra 2016–2025 til at skønne salget i det aktuelle kalenderår. Ved nytår skifter både MBflow og Grafana år. Den guidede øvelse bliver i 2026.

**Regneeksempel fra 13. december 2026.** Tallene her og i handlen nedenfor gælder et nyt fælleslager på den dato. Når I selv prøver, så følg årets forslag og datoerne på jeres egne kort.

| Vare | Forventet salg i november | Forventet salg i december | Købsforslag til december |
| --- | ---: | ---: | ---: |
| Oksekød (halal) | 44 | 80 | 80 |
| Kylling (halal) | 33 | 59 | 59 |
| Fiskefilet | 22 | 24 | 20 |
| Grønne ærter | 9 | 10 | 0 |

Alle tal er i kasser. Du kan se de ti års tal og modellens prøve på 2025 under **Hvordan er forslaget beregnet?** Alle måneder bruger samme lager. **Bestil** gemmer en indkøbsordre på det fælles lager. Ingen besked går til en virkelig leverandør.

## Undgå at købe samme vare to gange

Et gammelt indkøb kan stadig stå åbent. Hvis datoen mangler, leveringen er forsinket eller holdbarheden ikke rækker til leveringen, viser MBflow **Undgå dobbeltkøb**. Grafana viser den uafklarede del af de bestilte kasser. Forslaget er foreløbigt, fordi det ikke regner med de usikre kasser.

1. Åbn I-nummeret. Tjek restantal og noter. Afklar med leverandøren, om resten stadig kommer.
2. Skriv svaret i **Historik og noter**. En note ændrer hverken dato eller antal. Vent med at købe, hvis der er tvivl. Når Varemodtageren registrerer kasserne, falder restantallet.
3. Hvis der stadig er brug for et nyt køb, så åbn forslaget igen, bekræft tjekket og godkend. Det gælder også, når du gemmer nye køb fra C5.

Indkøber kan afvise et forslag. I denne version kan man ikke annullere et gammelt indkøb eller ændre dets leveringsdato. Hvis resten aldrig kommer, vil den derfor blive ved med at fremgå som uafklaret.

## Prøv et åbent indkøb fra C5 på fælleslageret

Er købet allerede bestilt hos leverandøren, så brug prøvefilen. Vil du selv bestille i decemberplanen, så spring dette afsnit over.

Vi simulerer en eksport fra Microsoft Dynamics C5 med en CSV-fil. Brug kun opdigtede oplysninger. Der er ingen direkte forbindelse til C5, og appen sender ingen bestilling til leverandøren.

1. Log ind som **Indkøber** under **Fælles lager**. Vælg **Indlæs fra C5** og **Hent prøvefilen som CSV**. Antallet følger lagerets behov og kan derfor afvige fra C5-øvelsens 200 kasser.
2. Vælg filen og tryk på **Vis indhold**. Sammenlign vare, antal, levering, forventet salg og holdbarhed. Først når du trykker **Gem**, ser varemodtageren købet. Kasserne er nu på vej. De tæller først med på lageret, når varemodtageren registrerer dem.
3. Vælg samme fil igen. MBflow viser det eksisterende indkøb. Hvis du ændrer enheden fra `BOX` til `KG`, stopper MBflow hele filen, så du kan rette den.
4. Lav en ny kopi af prøvefilen. Skift til en leverandør, der ikke passer til varen. Brug fx `Engdal Halal` til fiskefilet. Vælg **Vis indhold**. MBflow skal afvise kombinationen.

## Hvad bestiller vi først?

1. Åbn [Indkøb til december i Grafana](http://127.0.0.1:3200/d/bi-december) i et privat vindue. Log ind som `indkoeb` med koden ved `MBFOOD_BI_PASSWORD` i den lokale `.env.platform`.
2. Før købet viser Grafana **159 kasser** i regneeksemplet. Grafana viser den tidligste bestillingsfrist først. Her har alle tre varer samme frist. Fiskefilet står øverst, fordi den har længst leveringstid.
3. Har du allerede gemt C5-købet på 20 kasser, så gå til trin 4. Ellers kan du åbne [decemberplanen i MBflow](http://127.0.0.1:8200/?maaned=12), vælge **Se datoer** ved fiskefilet og bestille de 20 kasser.
4. Vent op til 15 sekunder. Nu er der **139 kasser** tilbage at bestille, og **Oksekød (halal)** står først. En levering tæller kun med i beregningen, hvis den kan nå frem og blive solgt inden udløb.

Søjlerne sammenligner salget i december 2025 med årets prognose. Året står ved varen. Nederst kan du se, om varen kan holde, til den sidste kasse er solgt. Grafana viser den senest beregnede plan. Begge øvelser bruger egne data og ændrer aldrig tallene her.

**Hvad sker der efter nytår?** I en prøve den 13. januar 2027 har vi stadig 4 kasser fiskefilet, 12 kasser ærter og 20 kasser fiskefilet på vej. Ingen af dem holder til december 2027. Derfor er forslaget hele månedens forventede salg på **176 kasser**. Heraf er 25 fiskefilet, 10 ærter, 81 oksekød og 60 kylling.

## Hvad kommer til varemodtagelsen i dag?

Log ind som **Varemodtager** på det fælles lager. **Dagens leveringer** viser, hvad der mangler i dag, andre åbne indkøb og de partier, du og dine kolleger har modtaget i dag. Tavlen følger dansk tid. Brug **Opdatér tavlen** for at hente kollegernes seneste registreringer.

Åbn et indkøb for at registrere en levering. Modtager du fx 18 af 20 kasser, viser tavlen 18 modtaget og 2 i rest. Åbn partiet for at tjekke mærke og dato. Forsinkede indkøb og køb uden leveringsdato står under **Andre åbne indkøb**. Ældre partier findes under **Alle modtagne partier**.

## Gennemfør en handel på det fælles lager

Åbn [MBflow](http://127.0.0.1:8200). Følg numrene og antallet på dine egne kort. Tabellen viser eksemplet fra december 2026. Ved lokalt login med adgangskode finder du koderne ved `MBFOOD_PASSWORD_…` i din egen `.env.platform`. Hold filen privat.

| Log ind som | Det gør du | Det kan den næste se |
| --- | --- | --- |
| Indkøber · `indkoeb` | Vælg december og **Bestil 20 kasser** fiskefilet. Spring dette trin over, hvis du har gemt købet fra C5 eller bestilt dem ovenfor. | En indkøbsordre med I-nummer. Bestillingen giver først lagerbeholdning, når kasserne bliver modtaget. |
| Varemodtager · `modtagelse` | Åbn indkøbsordren på **Dagens leveringer**, skriv `FISK-02` og modtag 20 kasser. I denne prøve bruger du datoen under **Lovet holdbarhed til** som dato på varen. | Et nyt P-nummer med 20 kasser. Der er nu 24 kasser fiskefilet på lageret, når de 4 fra før tælles med. |
| Lageransvarlig · `lager` | Åbn det nye parti, vælg `Køl A3` til begge paller og vælg **Klar til salg**. | De 20 kasser kan nu sælges. Du kan flytte pallerne hver for sig. |
| Salg · `salg` | Åbn kunden K28475, sælg 6 kasser fiskefilet, og udlevér dem fra det parti, appen foreslår. I dette eksempel er det `FISK-02`. | Den nye O-ordre er udleveret. Der er 14 kasser tilbage i partiet og 18 kasser fiskefilet på hele lageret. Ordren har et link til betalingen. |
| Økonomi · `oekonomi` | Find samme O-nummer, åbn betalingen og markér den som betalt, når pengene er modtaget. | Betalingen på 1.500 kr. kan genfindes fra både kundeprofilen og ordren. |

Vi forventede at sælge 24 kasser fiskefilet i december. Vi har udleveret 6 og har 18 tilbage på lager. Det dækker resten af månedens forventede salg. Grafana viser stadig **139 kasser** at bestille i alt, alle fra andre varer.

**Prøv også at lave en fejl.** Brug en dato før det forventede salg, eller forsøg at lægge fiskefileten på `Frost B2`. Begge dele bliver afvist. Ved direkte salg skal varen holde til plukdagen. På en ordre fra en forespørgsel kan kundens dato kræve længere holdbarhed. Salg får automatisk det egnede parti med tidligst udløb. Efter en deludlevering tjekker MBflow de resterende partier igen. Hvis ingen holder længe nok, må ordren vente.

**Har I allerede data fra en tidligere version?** Lageransvarlig skal åbne partier med **Mangler dato**, aflæse mærkningen og registrere udløbsdatoen én gang. Datoen låses, når du gemmer. Hvis I bruger simulerede datoer til fiktive prøvevarer, så skriv det i partiets historik. De kasser tæller først med som salgsklare, når dato og opbevaring er i orden. Tallene i eksemplet gælder et nyt lager.

## Giv besked om en dellevering

På et kunde-, vare-, indkøbs-, parti-, ordre- eller betalingskort kan du vælge **Historik og noter**. Her vises nye handlinger automatisk. En note bliver på det valgte kort og kan læses af alle med adgang til det. Du kan se rollen og tidspunktet på hver opdatering.

Prøv dette på et åbent indkøb, før du modtager alle 20 kasser.

1. Modtag 18 af de 20 kasser som **Varemodtager**. Vælg **Tilbage til dagens leveringer**. Åbn indkøbet, hvor der nu mangler 2 kasser.
2. Skriv “De sidste to kasser kommer i morgen” under **Historik og noter** og vælg **Gem note**.
3. Åbn indkøbet som **Indkøber**. Du kan se både modtagelsen og beskeden. Der mangler stadig 2 kasser.
4. Prøv det samme link som **Økonomi**. Den rolle har ikke adgang til indkøbet.

Du kan også sætte en note på [kunde K28475](http://127.0.0.1:8200/Kunder/K28475#historik) som **Salg**. Brug kun opdigtede oplysninger. Skriv en ny note, hvis en aftale ændrer sig. Historikken viser opdateringer fra det tidspunkt, hvor funktionen blev taget i brug.

I regneeksemplet fra december 2026 kommer 18 af de 20 kasser i dag. Så har vi 22 på lager og 2 på vej. Tilsammen dækker de de forventede 24. Handlerne gemmes også efter en genstart. [Sådan virker prognosen](../ARCHITECTURE.md#hvordan-ved-vi-hvad-vi-skal-købe)

[Til forsiden](../README.md) · [Se reglerne for holdbarhed og valg af parti](../ARCHITECTURE.md#kan-varen-holde-længe-nok)
