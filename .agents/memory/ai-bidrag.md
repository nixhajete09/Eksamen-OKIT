# Hvad har Codex lavet?

Gruppen bruger Codex til kode, prøver, vejledning og Kanban. Gruppemedlemmerne står for beslutninger, egen afprøvning og godkendelser.

## Holder varen til kundens dato?

På eksamensgrenen viste [to nye prøver](../../tests/test_demands.py) fejlen ved tidligt pluk. Salg plukkede 16. december til en kunde med behov den 18. Ordren foreslog partiet med udløb den 17., og serveren accepterede det. Codex samlede valget af parti i [`_pick`](../../app/backend.py). Derefter bestod begge prøver. Med syv ekstra kontroller bestod alle 130 lokale tests.

Codex gentog de to øvelser i Brave. På det isolerede fælleslager faldt forslaget i Grafana fra 159 til 139 kasser efter indkøbet af fiskefilet. En særskilt ordre på fem kasser oksekød blev udleveret ad to gange. Efter de første to kom resten af partiet til kontrol. Ordren ventede, indtil et nyt parti kunne levere de sidste tre.

## Uafklarede indkøb og kontrol af prognosen

På den selvstændige eksamensgren tilføjede Codex en fælles leveringskontrol til indkøbsforslag, forespørgsler og C5. Codex udvidede Grafana, skrev [prøven over fem år](../../ops/evaluer_prognose.py) og [beskrev resultaterne](../../docs/beslutningsgrundlag.md).

I en isoleret lokal installation bestod 121 automatiske tests og en gendannelse af en sikkerhedskopi. Codex gennemførte begge øvelser i Brave med egne prøvekonti. En supplerende prøve med 26 kasser uden leveringsdato viste en advarsel i MBflow og Grafana. Prøverne gælder denne gren. Der er ikke udgivet en ny version på Azure.

## Start demoen og find en gemt handel

I forbindelse med [gruppens gennemgang i #32](https://github.com/nixhajete09/Eksamen-OKIT/issues/32) forkortede Codex forsiden og samlede eksemplerne om [fælleslageret](../../docs/faelles-lager.md) og [driften](../../docs/drift.md) i hver sin vejledning.

De 79 lokale prøver bestod. Codex fulgte de fem roller i Brave og åbnede den gemte handel fra K28475 via O58329 til B60001 som både Salg og Økonomi. Lageransvarlig fik afvist adgang til kunden. Gruppens egen vurdering står på opgaven.

## Fra C5 til betaling

I [opgave #83](https://github.com/nixhajete09/Eksamen-OKIT/issues/83) gjorde Codex C5-prøvefilen til første valg i øvelsen og opdaterede guiderne og designbillederne. Varemodtageren kan nu rette en forkert dato uden at miste C5-nummeret. Den manuelle bestilling kan stadig prøves separat.

Alle 77 lokale prøver bestod. Codex fulgte de fem roller i Brave, prøvede en forkert dato og sammenlignede de fire paneler i Grafana før og efter øvelsen. Fælleslageret var uændret. På den lokale installation fik de to gamle prøvepartier simulerede udløbsdatoer med en note i historikken. Datoerne gælder kun de to prøvepartier.

## Fra C5-prøvefil til MBflow

I [opgave #82](https://github.com/nixhajete09/Eksamen-OKIT/issues/82) tegnede Codex [systemkortet](../../docs/systemkort.svg) og sammenholdt det med filkontrollen, øvelsen og Grafanas indkøbsdata. Kortet viser særskilt, hvordan en håndscanner og en webshop senere kunne indgå. Codex tjekkede visningen i Brave.

## Sådan brugte vi AI i udviklingen

I [opgave #78](https://github.com/nixhajete09/Eksamen-OKIT/issues/78) samlede Codex gruppens beskrivelse af arbejdsdelingen og modellerne i [AI-deklarationen](../../docs/ai-deklaration.md). Codex kontrollerede forfattere og AI-mærkning i Git ved udgivelse #77. Eksemplerne nedenfor beskriver forskellige versioner af appen.

## Fra gennemgang til Done

Codex opdaterede [arbejdsgangen](https://github.com/nixhajete09/Eksamen-OKIT/issues/41) og tjekkede godkendelser, prøver og fletning i `dev` for PR #34, #36, #38 og #40. Seks opgaver fik et resultat med links til de beståede prøver. Den første Azure-installation og en ny udgivelse følges hver for sig. Brugertesten kræver stadig en observation fra en person, der ser appen for første gang.

## MBflow samler de fem roller

Vi fandt en ny vej, som passede bedre. Codex byggede de fem roller og det sammenhængende forløb fra indkøb til betaling. I den første øvelse købte MB FOOD 20 kasser, modtog alle 20 og solgte 6 til kunden. I en separat PostgreSQL-prøve købte indkøb 20 kasser, modtog 18 og solgte 8 fra samme parti. Økonomi registrerede 2.000 kr., og der var 10 kasser tilbage i partiet. Prøverne dækkede også afviste roller, genindsendelse og samtidige køb. [Produktets forløb](https://github.com/nixhajete09/Eksamen-OKIT/issues/30) · [Gruppens afprøvning](https://github.com/nixhajete09/Eksamen-OKIT/issues/32)

## Udgivelse og rollback

Codex ændrede [udgivelsen](https://github.com/nixhajete09/Eksamen-OKIT/issues/47), så Azure henter den pakke, GitHub har afprøvet. [Prøveversionen](https://github.com/nixhajete09/Eksamen-OKIT/actions/runs/49025416978) bestod 23 tests. Codex installerede `fa09370` på Azure, prøvede alle fem roller og skiftede tilbage til `f1d4b10`. Grafana og databasen viste 16 kasser begge gange. De eksisterende handler havde samme kontrolsum før og efter. Historiktabellen, to nye demovarer og den godkendte rettighed til midlertidige tabeller blev i databasen. Efter gruppens godkendelse installerede Codex [den samlede udgivelse](https://github.com/nixhajete09/Eksamen-OKIT/issues/42) og kontrollerede, at lageret og historikken var bevaret efter genstart.

## Se og finde driftsfejl

Codex ændrede [Grafana og appens fejlbeskeder](https://github.com/nixhajete09/Eksamen-OKIT/issues/50) og tilføjede to prøver. I en separat lokal kopi stoppede Codex databasen efter handlen. Grafana viste **Intet svar** og **Ingen data**. Salg fik et fejlnummer, der kunne findes i loggen uden kundenummer eller søgetekst. Efter genstart var alle 30 kasser der stadig, betalingen var registreret, og Lager blev fortsat afvist på kundekortet.

## Alarm ved mistet kontakt

Codex satte [alarmen i Grafana](../../ops/monitoring/provisioning/alerting/drift.yml) op til [opgave #60](https://github.com/nixhajete09/Eksamen-OKIT/issues/60). Et kort stop af webappen gav ingen mail. Da testdatabasen blev stoppet, kom der én alarm og efter genstart én raskmelding i den lokale testindbakke. Alle 31 tests bestod, og alle ni tabeller stemte efter gendannelse. Muligheder for separat backup blev undersøgt uden at oprette Azure-ressourcer.

## Historik og noter

Codex tilføjede [historik på seks slags kort](https://github.com/nixhajete09/Eksamen-OKIT/issues/35) samt prøver i Docker og GitHub Actions. I en særskilt browserprøve modtog varemodtagelsen 18 af 20 kasser og skrev, at de sidste to kom næste dag. Indkøberen kunne læse noten og se, at der stadig manglede to kasser. Økonomi blev afvist på samme link.

## Indkøb før en travl måned

Codex lavede de simulerede salgstal, [sæsonprognosen](https://github.com/nixhajete09/Eksamen-OKIT/issues/37), indkøbssiden og prøverne. I en tidligere sæsonøvelse bestilte indkøberen 44 kasser af en nu udgået vare. Da 40 var modtaget og 4 på vej, foreslog appen at købe yderligere 36 til et forventet salg på 80. Modellen blev også prøvet med et år holdt ude af træningen og med en salgstop flyttet til en anden måned.

## Prøv en medarbejders opgave

Codex byggede [øvelser til alle fem roller](https://github.com/nixhajete09/Eksamen-OKIT/issues/39) og fulgte fiskefileten i browseren fra indkøb til betaling. Browserprøven viste, at appkontoen manglede adgang til midlertidige tabeller. Det er rettet og indgår i GitHubs prøve. Docker-prøverne sammenligner de fælles data efter hvert trin og gentager øvelsen for alle fem roller.

## Kode og sikkerhed ved hvert push

Codex tilføjede [tre kontroller i GitHub Actions](https://github.com/nixhajete09/Eksamen-OKIT/issues/45) og flyttede prøven af appens databasekonto til [et lille Python-script](../../ops/check-role.py). [Første kørsel](https://github.com/nixhajete09/Eksamen-OKIT/actions/runs/49022795814) stoppede ved Ruff før Docker. Codex rettede de 18 fund og kørte alle 23 Docker-prøver lokalt med godkendt resultat.

## Sikkerhedskopi og adgang

Codex tilføjede [en gendannelsesprøve og et adgangstjek](https://github.com/nixhajete09/Eksamen-OKIT/issues/52). I en separat testdatabase stemte alle ni tabeller med originalen, både lokalt med 30 kasser og på Azure med 16. Salg kunne se kunden, og Lager blev afvist. En lokal prøve med hurtiglogin slået til stoppede som forventet. Azure beholdt sin appversion.

## En kopi uden for Azure

Codex tilføjede [én kommando til at hente og afprøve en kopi](https://github.com/nixhajete09/Eksamen-OKIT/issues/62). I prøven fra Azure stemte alle ni tabeller efter lokal gendannelse. Begge maskiner blev deallokeret igen. Lokalt blev en afbrudt overførsel, en ødelagt fil og ændrede kontroltal afvist. GitHub prøver også en afbrydelse med lokale prøvedata.

## Fem roller i én handel

Codex byggede [den guidede demo og designgennemgangen](https://github.com/nixhajete09/Eksamen-OKIT/issues/54). Alle fem roller blev prøvet i Chrome både med hurtiglogin og med hver sin adgangskode. En afskåret rolle på login og afbrudte overgange blev rettet og prøvet igen. De 29 lokale Docker-prøver bestod. Swagger åbnede den offentlige gennemgang med 24 billeder fra øvelsen. Tiden på 5–8 minutter er et oplæg til fremlæggelsen, som gruppen kan prøve af. Første GitHub-prøve stoppede ved en lang importlinje. Ruff delte linjen op, og både Ruff og Bandit godkendte rettelsen lokalt.

Efter gruppens gennemgang genskabte Codex de tomme rolleikoner i Brave med gamle filer. Ikonerne følger nu med selve siden. Når et stilark eller billede ændrer sig, får det en ny adresse. Rollefarverne er dæmpet, og alle 24 billeder i designgennemgangen er opdateret. Hele demoen blev prøvet i Brave, og alle 30 lokale Docker-prøver bestod.

Efter demoprøven i Brave gjorde Codex det tydeligere, hvorfor indkøberen bestiller 200 kasser, og hvorfor Salg har 240 til rådighed. Ved en fejl kan medarbejderen rette et felt uden at skrive resten igen. Alle 31 Docker-prøver bestod. Codex gennemførte handlen i Brave ved fem skærmstørrelser og kontrollerede, at hele knappen var synlig på en projektor ved 1280 × 720. Billederne blev opdateret med prøvedata. En tidsprøve med syntetisk tale erstatter ikke gruppens brugertest i #32.

## Vis demoen på Azure

Codex skrev [gruppens guide](../../ops/azure/demo.md) til [opgave #58](https://github.com/nixhajete09/Eksamen-OKIT/issues/58). Knapper og tal blev tjekket mod appen. Alle 31 lokale prøver bestod. En forespørgsel i Azure viste begge maskiner som `VM deallocated`. Guiden blev lavet uden at starte dem.

## Følg indkøb og holdbarhed

I [opgave #64](https://github.com/nixhajete09/Eksamen-OKIT/issues/64) koblede Codex Grafana til fælleslagerets decemberplan og tilføjede datoer fra indkøb til udlevering. Salgsdatoen er et skøn ud fra prognosen og jævnt salg. Leverandørens vilkår er opdigtede. Salg skal tage det salgsklare parti, der udløber først.

Codex prøvede de fem roller i Brave og opdaterede billederne i designgennemgangen. Alle 41 lokale Docker-prøver bestod. Med indkøberens læseadgang viste Grafana 159 kasser før købet, 139 efter bestilling og 145 efter salget. Den automatiske prøve afviste også en udløbet levering, forkert opbevaring og forkert rækkefølge ved udlevering. Den lokale gendannelse omfattede indkøbstallene og læseadgangen.

I [opgave #68](https://github.com/nixhajete09/Eksamen-OKIT/issues/68) samlede Codex reglerne for lagerplads og salgsordre i [app/domain.py](../../app/domain.py). Demoen viser nu, at Salg reserverer en vare og først vælger parti ved udlevering. Ordren beregner restantal og beløb og giver én hændelse, når Økonomi registrerer betalingen.

Alle 51 lokale Docker-prøver bestod. Vi prøvede blandt andet samme plads med små bogstaver, et parti sat til kontrol efter reservation og betaling efter 3 af 8 kasser. Da vi simulerede en fejl i historikken, forblev ordren ubetalt.

## Indkøb efter nytår

I [opgave #72](https://github.com/nixhajete09/Eksamen-OKIT/issues/72) rettede Codex prognosen, købsforslaget, Swagger og Grafana. Fælleslageret følger nu det danske kalenderår. Øvelsen bruger stadig 200 kasser og faste datoer i 2026.

Alle 56 lokale Docker-prøver bestod. I en separat lokal prøve med simuleret dato og rigtige Grafana-paneler viste decemberplanen 139 kasser efter bestillingen i 2026 og 176 til december 2027 efter nytår. De 16 kasser på lager og 20 på vej udløb før den nye salgsperiode. En gammel formular blev afvist. Prøven ændrede ingen data i Azure.

## Åbne indkøb fra en simuleret C5-fil

I [opgave #74](https://github.com/nixhajete09/Eksamen-OKIT/issues/74) tilføjede Codex en CSV-import til indkøberen. Indkøberen ser varen, antallet og datoerne før godkendelse. Varemodtageren kan se C5-nummeret på det nye indkøb. Filformatet er et eksempel med opdigtede data.

Alle 76 lokale Docker-prøver bestod. De dækker blandt andet dubletter, forkerte enheder, ændrede salgsdatoer og afvist adgang for lageransvarlig. I Brave fulgte Codex øvelsens 200 kasser fra C5-4711/1 gennem de fem roller. Salg udleverede 120 kasser fra FISK-02, og Økonomi registrerede 30.000 kr. Øvelsen holdt handlen adskilt fra fælleslageret.

## Dagens leveringer

I [opgave #81](https://github.com/nixhajete09/Eksamen-OKIT/issues/81) samlede Codex åbne indkøb og dagens modtagelser på varemodtagerens forside. Tavlen bruger de eksisterende indkøb, partier og hændelser.

Alle 79 lokale prøver bestod. Codex afprøvede dansk midnat og delvise leveringer. I Brave viste tavlen 18 modtagne kasser og 2 i rest på et indkøb på 20. Kontrollen brugte en separat database. Salg havde ingen adgang til tavlen.

## Fra manglende varer til ledige pallepladser

Codex tilføjede forespørgsler fra Salg til Indkøb og viste varens leveringstid. Varemodtageren kan rette fordelingen af kasser på paller, og Lageransvarlig kan placere hver palle og se, hvor der er plads. Antallet af kasser pr. palle og antallet af pladser er eksempler. For tidligere modtagelser er fordelingen beregnet ud fra varens standardpakning.

Alle 95 lokale prøver bestod. I en separat prøve i Brave ønskede kunden 22 kasser fiskefilet. Der var 4 ledige, og Indkøb bestilte 18. Varemodtageren registrerede to paller med 9 kasser på hver. Lageransvarlig placerede dem på Køl A2 og Køl B3. Efter udleveringen var pladserne ledige igen, og Økonomi registrerede betalingen. Codex afprøvede også den guidede C5-demo og gendannede en lokal sikkerhedskopi.

## Fælles forespørgsler til Indkøber

Codex samlede Salgs og Lageransvarligs ønsker og AI-assistentens forslag på én side. Medarbejderen vælger vare, antal og dato og kan tilføje en besked. Indkøber tjekker leveringstid og holdbarhed, bekræfter en eventuel forsinkelse og godkender eller afviser. Et godkendt køb følger den almindelige varemodtagelse.

De 104 lokale prøver dækkede blandt andet rollegrænser, udløbsdatoer, forsinkede leveringer og risikoen for dobbeltbestilling. I Brave gennemførte Codex købet fra Salg til betaling i en separat testdatabase. Et køb på 18 kasser fiskefilet fik AI-forslaget til at falde fra 20 til 2. Både en senere levering til lageret og et særskilt AI-forslag blev godkendt. Et afvist forslag oprettede ingen indkøbsordre.

## Fra Salgs forespørgsel til betaling

Codex gjorde det tydeligt, når flere spørger om samme vare, viste forsinkelser i dage og tilføjede et rolleskift fra lager til salg. Indkøbsassistenten tager nu højde for månedens udleveringer og åbne ordrer. I den nye guidede demo skifter fem medarbejdere rolle gennem syv trin. C5 kan stadig prøves separat.

Alle 111 automatiske prøver bestod lokalt. Codex gennemførte øvelsen i Brave ved 1280 × 720 og 390 × 844 samt det almindelige flow på et separat prøvelager. Ét køb på 20 kasser og de 4 på lager dækkede kundens 22. Betalingen var på 5.500 kr. De 2 resterende kasser dækkede resten af decembers prognose. Browserprøven målte ikke en menneskelig fremlæggelse.

## Adgang til demoen fra en browser

Codex opdaterede README, arkitekturen og Azure-guiderne. Den guidede handel, C5-øvelsen og fælleslageret har hver deres tal. Vejledningen bygger på HTTPS-prøven den 15. december 2026. Vi kontrollerede links, diagrammer og de lokale sider, og alle 111 automatiske prøver bestod. Azure-maskinerne forblev slukket under dokumentationsarbejdet.

## MBflow og indkøb af halalkød

Codex opdaterede navn, vejledninger, skærmbilleder og demovarer i [opgave #100](https://github.com/nixhajete09/Eksamen-OKIT/issues/100). MB FOOD er virksomheden. MBflow tjekker varenummer, navn og leverandør ved nye køb. De to kødvarer er oksekød og kylling fra en fiktiv halal-leverandør. Halalstatus er en del af prøvedataene. Tidligere handler beholder deres oprindelige varer.

Alle 116 automatiske prøver bestod lokalt. Prøverne dækker blandt andet en udgået vare, et ændret varenavn og en forkert leverandør. Codex gennemførte den guidede handel i Brave ved 1366 og 390 pixels i bredden samt C5-øvelsen med de fem roller. Kunden fik 22 kasser fiskefilet i den guidede handel. Økonomi registrerede 5.500 kr., og der var 2 kasser tilbage.

## Lokal overvågning af MBflow

Den 16. december 2026 udvidede Codex [Platformens drift](../../docs/drift.md) med separat status for app og database, svartid, trafik, historik og alarmstatus. På eksamensgrenen bestod alle 131 tests lokalt. Vi afprøvede også handlen og gendannede en sikkerhedskopi i en testdatabase. Indkøberen kunne læse indkøbsplanen og blev afvist på driftstavlen.

I en isoleret kopi stoppede vi først databasen og derefter appen. Ved databasefejlen svarede appen stadig på målingen. Da appen var stoppet, viste databasen »Ukendt«. Mailpit modtog en alarm og en ny mail om normal drift for hver prøve. Det fælles lager og Azure blev ikke brugt til fejlprøverne.
