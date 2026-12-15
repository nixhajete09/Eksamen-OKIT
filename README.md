# MB FOOD · Fra indkøb til levering

Havnekøkkenet vil købe 22 kasser fiskefilet. MB FOOD har kun 4. Følg fem medarbejdere, der sammen sørger for, at kunden får sine varer, og at MB FOOD får sin betaling.

[Systemkort](docs/systemkort.svg) · [Arkitektur](ARCHITECTURE.md) · [Azure-demo](ops/azure/demo.md) · [Test og drift](docs/drift.md) · [AI-deklaration](docs/ai-deklaration.md)

## Start lokalt

Brug en terminal på Mac, Linux eller i WSL på Windows. Du skal have Python 3, OpenSSL og Docker med Compose, der understøtter `include`. Start Docker, og kør fra projektmappen.

```sh
./ops/start.sh
```

Åbn [MB FOOD](http://127.0.0.1:8200/login), og vælg **Start demo som Salg**. Lokalt kan du skifte rolle med ét klik. På Azure bruger hver rolle sin egen kode. [Sådan starter og slukker gruppen Azure](ops/azure/demo.md).

| Vælg på login | Hvad sker der med tallene? |
| --- | --- |
| **Start demo som Salg** | Følg kundens forespørgsel til betaling. Øvelsen bruger egne prøvedata. |
| **Prøv C5-import** | I en separat øvelse henter du et køb på 200 kasser fra en prøvefil. Også her kan du øve uden at ændre fælleslageret. |
| **Fælles lager** | Handlinger gemmes. Varemodtageren ser dagens leveringer, og Grafana viser indkøbsbehovet. Følg tallene på dine egne kort. |

<details>
<summary>Se startsiden og kvitteringen fra C5-øvelsen</summary>

![Login med guidet demo og de fem roller på fælleslageret](app/static/design/login-computer.jpg)

![Kvitteringen i C5-øvelsen for et salg på 120 kasser](app/static/design/oekonomi-slut-computer.jpg)

</details>

## Fra forespørgsel til betaling på 5–8 minutter

Øvelsen starter den 15. december 2026. Når du er færdig med en rolle, viser login automatisk den næste. Lokalt vælger du **Fortsæt som …**. På Azure logger den næste medarbejder ind med sin rollekode.

| Rolle | Det gør du i øvelsen |
| --- | --- |
| 1. Salg | Havnekøkkenet skal bruge 22 kasser fiskefilet den 26. december. Der mangler 18. Send det samlede ønske til Indkøb. |
| 2. Lageransvarlig | Bed om 26 kasser svinekam til 19. december. De kan tidligst komme den 22. |
| 3. Indkøber | Afvis svinekammen, som kommer tre dage for sent. Assistenten forventer et salg på 24 kasser fiskefilet. Godkend købet af 20. Med de 4 på lager er Salgs behov dækket. Bekræft det uden at købe mere. |
| 4. Varemodtager | Modtag de 20 kasser fra Nordhavn Fisk. Registrér partiet `FISK-02` og udløbsdatoen **23.01.2027**. |
| 5. Lageransvarlig | Placér de to paller med 10 kasser på hver i `Køl A2` og `Køl B3`. Vælg **Klar til salg**. |
| 6. Salg | Opret ordren fra `F70001`. Udlevér først 20 fra `FISK-02`, som udløber først, og derefter 2 fra `FISK-01`. |
| 7. Økonomi | Afstem ordre `O58330` med betaling `B60002` på **5.500 kr.** og markér den som betalt. |

Nu er 22 af månedens forventede 24 kasser udleveret. Der er 2 tilbage på lager, så assistenten foreslår intet nyt køb af fiskefilet. Vælg **Start forfra** for at vende tilbage til login.

**Vis indkøbsplanen.** Åbn [Grafana](http://127.0.0.1:3200/d/bi-december) i et privat vindue. Log ind som `indkoeb` med koden ved `MBFOOD_BI_PASSWORD` i din lokale `.env.platform`. Vis **Bestil først** og **Kasser at bestille**. Tallene er uændrede efter øvelsen, fordi Grafana læser fra fælleslageret.

## Prøv fælleslageret

- **Bed om en vare.** Vælg **Salg** eller **Lageransvarlig**. Under [Forespørgsler](http://127.0.0.1:8200/Forespoergsler) kan du angive vare, samlet antal og ønskedato. Appen viser den tidligste levering. Salg kan også starte på kundens kort.
- **Godkend et køb.** Som **Indkøber** ser du ønsker fra begge roller og forslag fra AI-indkøbsassistenten under **Forespørgsler**. Vælg **Gennemgå** for at tjekke datoer og bestille det, der mangler. [Prøv hele forløbet](docs/faelles-lager.md#når-kunden-ønsker-mere-end-vi-har).
- **Følg en gemt handel.** Vælg **Salg** eller **Økonomi** på login. Søg efter [K28475](http://127.0.0.1:8200/Kunder/K28475). Under **Tilknyttede kort** åbner du ordre `O58329` og derfra betaling `B60001`. Det er en anden handel end den i øvelsen.
- **Se dagens leveringer.** Vælg **Varemodtager**. Tavlen viser forventede leveringer, andre åbne indkøb og dagens modtagelser. [Prøv en dellevering, skriv en note og se, hvordan et køb ændrer Grafana](docs/faelles-lager.md).

## Test og stop lokalt

Kør `./ops/start.sh --test` for at teste i en separat database. Når du er færdig, stopper denne kommando både appen og testdatabasen. Fælleslagerets data bevares.

```sh
docker compose --env-file .env.platform --profile test stop
```

## Find rundt i projektet

| Jeg vil … | Her kan du begynde |
| --- | --- |
| Se skærmbilleder og prøve API’et, mens appen kører | [Design og UI](http://127.0.0.1:8200/design) · [Swagger](http://127.0.0.1:8200/docs) |
| Forstå indkøb, holdbarhed og salg | [Arkitekturen](ARCHITECTURE.md) · [Forretningsreglerne](app/domain.py) · [Prognosen](app/purchasing.py) |
| Se, hvad der er testet, og hvordan appen udgives | [Automatiske tests](tests/) · [GitHub Actions](https://github.com/nixhajete09/Eksamen-OKIT/actions) · [Drift, alarmer og backup](docs/drift.md) |
| Se, hvordan gruppen arbejder | [Kanban](https://github.com/users/nixhajete09/projects/4/views/7) · [Fra opgave til udgivelse](CONTRIBUTING.md) · [Arbejdsregler for Codex](AGENTS.md) |

Vi brugte Codex til at skrive størstedelen af koden. Gruppen valgte funktionerne, afprøvede løsningen og godkendte ændringerne. [AI-deklarationen](docs/ai-deklaration.md) forklarer, hvorfor vi primært udviklede fra én computer. [AI-loggen](.agents/memory/ai-bidrag.md) viser konkrete ændringer og prøver.
