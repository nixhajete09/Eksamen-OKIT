# MBflow · Fra indkøb til levering

**Indkøbs-, salgs- og lagerplatform** for MB FOOD

Havnekøkkenet vil købe 22 kasser fiskefilet. MB FOOD har kun 4. Følg fem medarbejdere, der sammen sørger for, at kunden får sine varer, og at MB FOOD får sin betaling.

MBflow tjekker ved hver udlevering, at varen holder til kundens dato. Indkøberen får en advarsel, når et tidligere køb har en usikker levering. [Se, hvad prognosen rammer rigtigt og forkert](docs/beslutningsgrundlag.md).

**Til bedømmelse** kan du [starte MBflow lokalt fra `main`](#start-lokalt) uden adgang til Azure. Rapporten tager udgangspunkt i [kodeversion `5c8c0d9`](https://github.com/nixhajete09/Eksamen-OKIT/tree/5c8c0d943a896c913bc6b93ad9ff39b7576d6461). Azure opdateres separat og kan køre en anden version.

**[Åbn MBflow på Azure](https://mbfood.20-91-193-131.sslip.io/)** · [Design og UI](https://mbfood.20-91-193-131.sslip.io/design) · [Swagger](https://mbfood.20-91-193-131.sslip.io/docs)

Linkene virker, når gruppen har [startet begge maskiner i Azure](ops/azure/demo.md). Vælg **Start demo som Salg** og brug rollens kode. Du kan åbne MBflow i en almindelig browser uden SSH. Grafana kræver en [privat forbindelse](ops/azure/README.md#vis-indkøberens-tal).

## Hvad vil du prøve?

| Vælg på login | Hvilke tal ser du? |
| --- | --- |
| **Start demo som Salg** | Kunden ønsker 22 kasser. Vi har 4 og mangler 18. Assistenten forventer et samlet salg på 24 i december, så vi køber 20. Efter leveringen er der 2 tilbage. |
| **Prøv C5-import** | I en separat øvelse henter du et køb på 200 kasser fra en prøvefil. Kunden køber 120. De 80 tilbage i det nye parti og de 40 fra før giver 120 på lager i alt. |
| **Fælles lager** | Her gemmes ændringerne. Indkøbsplanen i Grafana bruger de fælles tal. De to øvelser giver aktivitet på driftstavlen, men ændrer hverken lageret eller indkøbsplanen. |

**Hvilke varer kan vi købe?** Fiskefilet, grønne ærter, oksekød (halal) og kylling (halal). MBflow tjekker, at varenummer, vare og leverandør passer sammen i [det godkendte prøvesortiment](docs/faelles-lager.md#hvilke-varer-kan-vi-købe). Halalstatus er en del af prøvedataene. Vi kontrollerer ingen faktiske certifikater.

[Følg demoen trin for trin](#fra-forespørgsel-til-betaling) · [Systemkort](docs/systemkort.svg) · [Arkitektur](ARCHITECTURE.md) · [Test og drift](docs/drift.md) · [AI-deklaration](docs/ai-deklaration.md)

## Start lokalt

Brug en terminal på Mac, Linux eller i WSL på Windows. Du skal have Git, Python 3.10 eller nyere, OpenSSL og Docker med Compose, der understøtter `include`. Start Docker, og hent `main` i en ny mappe.

```sh
git clone --branch main --single-branch https://github.com/nixhajete09/Eksamen-OKIT.git MBflow
cd MBflow
```

**Har du allerede en lokal installation af MBflow?** Giv kopien sin egen database, sit eget Docker-image og sine egne porte med disse to linjer, før du starter. Brug samme terminal til start, test og stop. Åbn i så fald [MBflow på 18200](http://127.0.0.1:18200/login) og [Grafana på 13200](http://127.0.0.1:13200/d/bi-december). Genbrug de to linjer i en ny terminal. Luk først eventuelle Azure-tunneler på de samme porte.

```sh
export COMPOSE_PROJECT_NAME=mbflow-eksamen MBFOOD_WEB_IMAGE=mbflow-eksamen-web:local
export MBFOOD_PORT=18200 MBFOOD_GRAFANA_PORT=13200 MBFOOD_MAIL_PORT=18025
```

Start MBflow fra projektmappen.

```sh
./ops/start.sh
```

Åbn [MBflow lokalt](http://127.0.0.1:8200/login) eller brug adressen fra terminalen, og vælg **Start demo som Salg**. Lokalt kan du skifte rolle med ét klik. Alle links herunder bruger standardportene 8200, 3200 og 8025.

<details>
<summary>Se startsiden og kvitteringen fra C5-øvelsen</summary>

![Login med guidet demo og de fem roller på fælleslageret](app/static/design/login-computer.jpg)

![Kvitteringen i C5-øvelsen for et salg på 120 kasser](app/static/design/oekonomi-slut-computer.jpg)

</details>

## Fra forespørgsel til betaling

Øvelsen tager **5–8 minutter** og starter den 15. december 2026. Når du er færdig med en rolle, viser login automatisk den næste. Lokalt vælger du **Fortsæt som …**. På Azure logger den næste medarbejder ind med sin rollekode.

| Rolle | Det gør du i øvelsen |
| --- | --- |
| 1. Salg | Havnekøkkenet skal bruge 22 kasser fiskefilet den 26. december. Der mangler 18. Send det samlede ønske til Indkøb. |
| 2. Lageransvarlig | Vælg **Oksekød (halal)** og bed om 26 kasser til 19. december. De kan tidligst komme den 22. |
| 3. Indkøber | Afvis forespørgslen om oksekød, fordi leveringen kommer tre dage for sent. Assistenten forventer et salg på 24 kasser fiskefilet. Godkend købet af 20. Med de 4 på lager er Salgs behov dækket. Bekræft det uden at købe mere. |
| 4. Varemodtager | Modtag de 20 kasser fra Nordhavn Fisk. Registrér partiet `FISK-02` og udløbsdatoen **23.01.2027**. |
| 5. Lageransvarlig | Placér de to paller med 10 kasser på hver i `Køl A2` og `Køl B3`. Vælg **Klar til salg**. |
| 6. Salg | Opret ordren fra `F70001`. Udlevér først 20 fra `FISK-02`, som udløber først, og derefter 2 fra `FISK-01`. |
| 7. Økonomi | Afstem ordre `O58330` med betaling `B60002` på **5.500 kr.** og markér den som betalt. |

Nu er 22 af månedens forventede 24 kasser udleveret. Der er 2 tilbage på lager, så assistenten foreslår intet nyt køb af fiskefilet. Vælg **Start forfra** for at vende tilbage til login.

**Hvorfor skal vi tjekke kundens dato?** Forestil dig, at du pakker den 16. december til en kunde, der skal bruge varen den 18. Et parti med udløb den 17. kan stadig bruges til et direkte salg i dag. Til denne ordre vælger MBflow partiet med udløb den 19. [Se prøverne af udleveringen](tests/test_demands.py).

### Vis Grafana i to faner

Begge links åbner den samme lokale Grafana. Behold `127.0.0.1` i den ene fane og `localhost` i den anden, så browseren husker de to login hver for sig.

| Åbn | Log ind som | Vis |
| --- | --- | --- |
| [Indkøb til december](http://127.0.0.1:3200/d/bi-december) | `indkoeb` | Hvilke varer skal vi bestille først, og hvor mange kasser mangler vi? |
| [Platformens drift](http://localhost:3200/d/mbfood-drift/platformens-drift) | `admin` | Svarer appen og databasen? Tjek [svartid, aktivitet og alarmer](docs/drift.md#hvad-gør-vi-hvis-en-side-ikke-svarer). |

Find koderne i din lokale `.env.platform` under `MBFOOD_BI_PASSWORD` og `MBFOOD_GRAFANA_PASSWORD`. Indkøberen har kun læseadgang til indkøbsplanen. På Azure følger du [guiden til privat adgang](ops/azure/README.md#vis-indkøberens-tal).

## Prøv fælleslageret

De direkte links nedenfor åbner MBflow på din computer. På Azure finder du de samme sider via menuen og søgefeltet.

- **Bed om en vare.** Vælg **Salg** eller **Lageransvarlig**. Under [Forespørgsler](http://127.0.0.1:8200/Forespoergsler) kan du angive vare, samlet antal og ønskedato. Appen viser den tidligste levering. Salg kan også starte på kundens kort.
- **Godkend et køb.** Som **Indkøber** ser du ønsker fra begge roller og forslag fra AI-indkøbsassistenten under **Forespørgsler**. Vælg **Gennemgå** for at tjekke datoer og bestille det, der mangler. [Prøv hele forløbet](docs/faelles-lager.md#når-kunden-ønsker-mere-end-vi-har).
- **Følg en gemt handel.** Vælg **Salg** eller **Økonomi** på login. Søg efter [K28475](http://127.0.0.1:8200/Kunder/K28475). Under **Tilknyttede kort** åbner du ordre `O58329` og derfra betaling `B60001`. Det er en anden handel end den i øvelsen.
- **Se dagens leveringer.** Vælg **Varemodtager**. Tavlen viser forventede leveringer, andre åbne indkøb og dagens modtagelser. [Prøv en dellevering, skriv en note og se, hvordan et køb ændrer Grafana](docs/faelles-lager.md).

## Test og stop lokalt

Kør `./ops/start.sh --test` for at teste i en separat database. Når du er færdig, stopper denne kommando både MBflow og testdatabasen. Fælleslagerets data bevares.

```sh
docker compose --env-file .env.platform --profile test stop
```

## Find rundt i projektet

| Jeg vil … | Her kan du begynde |
| --- | --- |
| Se skærmbilleder og prøve API’et, mens MBflow kører | [Design og UI](http://127.0.0.1:8200/design) · [Swagger](http://127.0.0.1:8200/docs) |
| Forstå indkøb, holdbarhed og salg | [Arkitekturen](ARCHITECTURE.md) · [Forretningsreglerne](app/domain.py) · [Prognosen](app/purchasing.py) |
| Se, hvad der er testet, og hvordan MBflow udgives | [Automatiske tests](tests/) · [GitHub Actions](https://github.com/nixhajete09/Eksamen-OKIT/actions) · [Drift, alarmer og backup](docs/drift.md) |
| Se, hvordan gruppen arbejder | [Kanban](https://github.com/users/nixhajete09/projects/4/views/7) · [Fra opgave til udgivelse](CONTRIBUTING.md) · [Arbejdsregler for Codex](AGENTS.md) |

Vi brugte Codex til at skrive størstedelen af koden. Gruppen valgte funktionerne, afprøvede løsningen og godkendte ændringerne. [AI-deklarationen](docs/ai-deklaration.md) forklarer, hvorfor vi primært udviklede fra én computer. [AI-loggen](.agents/memory/ai-bidrag.md) viser konkrete ændringer og prøver.
