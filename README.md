# MB FOOD · Fra indkøb til levering

MB FOOD køber fiskefilet hos Nordhavn Fisk og sælger kasserne videre til Havnekøkkenet. I lagerplatformen kan fem medarbejdere følge samme vare. Et indkøb får et nummer, hver modtagelse bliver et lagerparti, og en udlevering knytter partiet til kundens ordre. Betalingen kan åbnes direkte fra ordren.

## Åbn platformen lokalt

Du skal bruge Docker med Compose og OpenSSL. Åbn projektmappen og kør:

```sh
./ops/start.sh
```

[Åbn MB FOOD](http://127.0.0.1:8200). Vælg **Indkøber** for at begynde. På egen computer kan du vælge en prøverolle med ét klik. Under **Skift rolle** kan du overtage næste medarbejders opgave. Den fælles installation kræver kontoens adgangskode. Kontonavnene står i tabellen. De fem individuelle koder findes ved `MBFOOD_PASSWORD_…` i den private indstillingsfil til den pågældende installation.

## Prøv én handel

På en frisk demo er 4 kasser fiskefilet tilbage. Følg numrene på dine egne kort, når du gør følgende.

| Log ind som | Det gør du | Det kan den næste se |
| --- | --- | --- |
| Indkøber · `indkoeb` | Se det simulerede forslag om 20 kasser og vælg **Bestil hos Nordhavn Fisk**. | En indkøbsordre med I-nummer. Bestillingen giver først lagerbeholdning, når kasserne bliver modtaget. |
| Varemodtager · `modtagelse` | Åbn indkøbsordren, skriv partimærket `FISK-02` og modtag alle 20 kasser. | Et nyt P-nummer med 20 kasser. Der er nu 24 kasser fiskefilet på lageret, når de 4 fra før tælles med. |
| Lageransvarlig · `lager` | Åbn det nye parti, angiv `Køl A3` og vælg **Klar til salg**. | De 20 kasser kan nu sælges. Rollen kan ændre partiets lagerplads og status. |
| Salg · `salg` | Åbn kunden K28475, sælg 6 kasser fiskefilet og udlevér dem fra `FISK-02` på den nye salgsordre. | Den nye O-ordre er udleveret. Der er 14 kasser tilbage i partiet og 18 kasser fiskefilet på hele lageret. Ordren har et link til betalingen. |
| Økonomi · `oekonomi` | Find samme O-nummer, åbn betalingen og markér den som betalt, når pengene er modtaget. | Betalingen på 1.500 kr. kan genfindes fra både kundeprofilen og ordren. |

En anden prøve er at modtage 18 af de 20. Så viser indkøbsordren, at der mangler 2.

Indkøbsassistenten er en **mock**. Den viser et fast forslag, når der er højst fire kasser fiskefilet og ingen åbne køb af varen. Eksemplet viser, hvad en fremtidig assistent kan hjælpe med. Forslaget bliver til en ordre, når indkøberen vælger at bestille. Efter en genstart fortsætter demoen med de allerede gemte handler.

## Find tilbage til et kort

Skriv fx `Havnekøkkenet`, `Fiskefilet` eller et nummer i søgefeltet. Du kan også åbne adresserne direkte. Med **Salg** eller **Økonomi** kan du prøve en handel, der allerede er afsluttet:

[Kunde K28475](http://127.0.0.1:8200/Kunder/K28475) → [Ordre O58329](http://127.0.0.1:8200/Ordre/O58329) → [Betaling B60001](http://127.0.0.1:8200/Betalinger/B60001).

Du møder samme adgangskontrol ved direkte links, søgning og handlinger. V står for vare, I for indkøbsordre og P for lagerparti.

## Swagger, Grafana og Docker

- [Swagger](http://127.0.0.1:8200/docs) viser appens indgange til andre programmer. Under **Authorize** bruger du fx salgskontoen til `GET /api/kort/K28475`. Skrivehandlinger bruger et unikt `request_id`. Genbrug det, hvis det samme forsøg skal gentages.
- Grafana har to oversigter. **Lager og handel** viser kasser, åbne køb, åbne salg og ubetalte ordrer. **Platformens drift** viser om appen svarer, og om der har været serverfejl. Begge kræver login med `admin` og koden ved `MBFOOD_GRAFANA_PASSWORD` i `.env.platform`. [Lager og handel](http://127.0.0.1:3200/d/mbfood-lager/lager-og-handel) · [Platformens drift](http://127.0.0.1:3200/d/mbfood-drift/platformens-drift)
- Stop den lokale installation med `docker compose --env-file .env.platform stop`. Data ligger i Docker.
- Kør prøverne efter opsætning med `docker compose --env-file .env.platform run --build --rm tests`. Prøverne bruger deres egen database.

[Arkitektur og Azure](ARCHITECTURE.md) · [Kanban](https://github.com/users/nixhajete09/projects/4/views/7) · [GitHub Actions](https://github.com/nixhajete09/Eksamen-OKIT/actions) · [Gruppens arbejdsform](AGENTS.md)
