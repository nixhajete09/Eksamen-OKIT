# Hvilke leveringer skal indkøb følge op på?

Hvis der kun er kommet 18 af 20 kasser, afhænger næste skridt af aftalen med leverandøren. Er de sidste 2 lovet i morgen, kan indkøberen vente. Skulle de være kommet i går, viser Metabase ordren på listen til opfølgning.

## Åbn oversigten

Start Docker og kør denne kommando fra projektmappen. Du skal have Docker Compose og OpenSSL. Første start henter Metabase og kan tage et par minutter.

```sh
./bi/start.sh
```

Åbn [Metabase på din computer](http://127.0.0.1:3100). Brug `indkoeb@example.test` og indkøberens lokale adgangskode. Den, der har startet demoen, finder den ved `MBFOOD_BUYER_PASSWORD` i den private fil `.env.bi`. Giv kun indkøberens egen kode videre. Har du valgt en anden port med `MBFOOD_BI_PORT`, viser startkommandoen den rigtige adresse.

Åbn samlingen **Indkøb · MB FOOD** og vælg **Hvilke leveringer skal vi følge op på?** Du kan starte igen med samme kommando. Metabase gemmer kort og brugere i sin egen database sammen med det eksisterende Docker-område til data. Behold `.env.bi` og `.env` mellem starter.

## Følg din egen bestilling

Start på [indkøbssiden](http://127.0.0.1:8100/indkoeb). Når testleverandøren bekræfter et køb, får du et nyt ordrenummer. Brug det til at modtage varerne på lageret og til at finde dem på kortet **Alle ordrer og modtagelser**. Her er fristen den dato, testleverandøren lovede, da ordren blev accepteret. [Hele demoen trin for trin](../README.md)

## Prøv en ordre, som allerede er forsinket

Linket til lagerappen bruger dens normale port, 8100. Har du valgt en anden med `MBFOOD_PORT`, så åbn PO-1001 i din sædvanlige lagerapp.

1. På en frisk demo er der bestilt 20 kasser på [PO-1001 i lagerappen](http://127.0.0.1:8100/orders/PO-1001). Registrér 18 kasser med et opdigtet partinummer. Demoen giver denne ordre en frist dagen før første opsætning.
2. Opdatér Metabase-oversigten. Under **Disse ordrer kræver opfølgning** står testleverandøren, den overskredne frist og de **2 kasser**, som indkøb skal spørge efter.
3. Under **Alle ordrer og modtagelser** kan du se 20 bestilt, 18 modtaget og 2 manglende. Selv hvis lageret holder en af kasserne tilbage til kvalitetskontrol, er alle 18 kommet ind ad døren. Opdatering af siden læser tallene igen. **Tal læst** viser tidspunktet for opslaget.
4. Registrér de sidste 2 kasser og opdatér igen. Ordren forsvinder fra opfølgningslisten. I den fulde oversigt kan du stadig se den aftalte tid, hvornår sidste del blev registreret og om ordren blev færdig for sent. Tiderne er danske.

De to faste prøveordrer har opdigtede aftaler, som ligger fast efter oprettelsen. Har en åben ordre ingen aftale, kommer den også på listen, så indkøberen kan få en dato. Vi bruger tidspunktet for lagerets registrering som ankomst i denne demo. Ved efterregistrering kan det afvige fra det tidspunkt, hvor bilen faktisk kom.

## Hvem kan se hvad?

Kun indkøbsgruppen og administratoren kan åbne samlingen. Indkøberen kan læse oversigten, og opsætningskontoen opretter kortene. Metabase henter leverandør, ordre, antal, frist og tidspunkter gennem ét særskilt opslag i PostgreSQL, `bi.delivery_overview`. Dets konto kan hverken læse de oprindelige kvitteringer direkte eller rette lagerdata. Metabase kræver login, offentlig deling er slået fra, og Docker viser siden på den lokale computer. [Sådan beregnes tallene](report.sql) · [Prøver af tal og adgang](test-report.sql)

Hvis du vil stoppe Metabase og lade lagerappen køre, kan du bruge:

```sh
docker compose --env-file .env --env-file .env.bi -f compose.yaml -f compose.bi.yaml stop metabase
```

Læs mere om [de anbefalede databaserettigheder i Metabase](https://www.metabase.com/docs/latest/databases/users-roles-privileges).
