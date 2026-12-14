# MB FOOD · Fra indkøb til levering

MB FOOD køber fiskefilet hos Nordhavn Fisk og sælger den videre til Havnekøkkenet. I én lagerapp kan fem medarbejdere følge partiet **FISK-02** fra indkøb til betaling. Undervejs skal de sikre, at varen kan holde sig, og at det rigtige parti forlader lageret.

[Systemkort](docs/systemkort.svg) · [Arkitektur](ARCHITECTURE.md) · [Azure-demo](ops/azure/demo.md) · [Test og drift](docs/drift.md) · [AI-deklaration](docs/ai-deklaration.md)

## Start lokalt

Brug en terminal på Mac, Linux eller i WSL på Windows. Du skal have Python 3, OpenSSL og Docker med Compose, der understøtter `include`. Start Docker, og kør fra projektmappen.

```sh
./ops/start.sh
```

Åbn [MB FOOD](http://127.0.0.1:8200/login), og vælg **Start demo som indkøber**. Lokalt kan du skifte rolle med ét klik. På Azure bruger hver rolle sin egen kode. [Sådan starter og slukker gruppen Azure](ops/azure/demo.md).

| Vælg på login | Hvad sker der med tallene? |
| --- | --- |
| **Start demo som indkøber** | I øvelsen følger du 200 kasser i december 2026. Du kan starte forfra uden at ændre fælleslageret. |
| **Fælles lager** | Handlinger gemmes. Varemodtageren ser dagens leveringer, og Grafana viser indkøbsbehovet. Følg tallene på dine egne kort. |

<details>
<summary>Se startsiden og kvitteringen uden at starte appen</summary>

![Login med guidet demo og de fem roller på fælleslageret](app/static/design/login-computer.jpg)

![Økonomis kvittering for det afsluttede salg](app/static/design/oekonomi-slut-computer.jpg)

</details>

## Følg FISK-02 gennem fem roller på 5–8 minutter

Vælg **Giv videre til …** ved hvert rolleskift. Den næste medarbejder overtager på login. Prøvefilen efterligner en eksport fra Microsoft Dynamics C5. Købet er allerede bestilt hos leverandøren.

| Rolle | Det gør du i øvelsen |
| --- | --- |
| **Indkøber** | Assistenten forventer et salg på 240 kasser. Vi har 40. Vælg **Se forslag til fiskefilet**, **Indlæs 200 kasser fra en C5-fil** og **Vis prøvefil**. Den sidste kasse forventes solgt den 26. december. Tjek, at kasserne holder til 31. december, og vælg **Godkend i øvelsen**. |
| **Varemodtager** | Find `C5-4711/1` på indkøb `I40002`. Tæl de 200 kasser, skriv `FISK-02`, og registrér udløbsdatoen **31.12.2026**. |
| **Lageransvarlig** | Placér parti `P50002` på `Køl A3`, og vælg **Klar til salg**. |
| **Salg** | Reservér 120 kasser til Havnekøkkenet. Udlevér fra `FISK-02`, der udløber før `FISK-01`. Der er nu 80 kasser tilbage i partiet og 120 på lageret i alt. |
| **Økonomi** | Tjek, at alle 120 kasser på `O58330` er udleveret. Vælg **Åbn betalingen**. Markér `B60002` på **30.000 kr.** som betalt. |

**Vis indkøbsplanen.** Åbn [Grafana](http://127.0.0.1:3200/d/bi-december) i et privat vindue. Log ind som `indkoeb` med koden ved `MBFOOD_BI_PASSWORD` i din lokale `.env.platform`. Vis **Bestil først** og **Kasser at bestille**. Tallene er uændrede efter øvelsen, fordi Grafana læser fra fælleslageret.

## Prøv fælleslageret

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
