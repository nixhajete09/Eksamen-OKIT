# Sådan holder appen styr på en levering

Indkøb har bestilt 20 kasser fiskefilet. Når lageret registrerer 18, skal både lageret og indkøb se, at der mangler 2. Hvis forbindelsen afbrydes, og den samme kvittering sendes igen, skal tallene stadig være 18 og 2.

Vi bruger én app (FastAPI) og én database (PostgreSQL). Lageret kan skrive på en formular, der passer til en tabletskærm. Appen har også en indgang til andre programmer, som kaldes et API. Begge veje bruger de samme regler for at gemme en levering.

## Fra forventet forbrug til indkøbsordre

På [indkøbssiden](http://127.0.0.1:8100/indkoeb) afspiller vi otte ugers opdigtede forbrug. En enkel model lærer af de første seks uger, hvordan forbruget ændrer sig med tiden og med ugedagen. Vi sammenligner dens bud på de sidste to uger med forbruget samme ugedag ugen før. Hver afvigelse tæller i kasser, uanset retning. Appen bruger den metode, der havde den mindste gennemsnitlige fejl. [Prognosen](app/forecast.py)

Appen ser på tre dages forbrug og trækker ledige kasser og åbne ordremængder med frist senest på leveringsdagen fra. Forsinkede kasser tæller stadig som bestilte. Indkøb kan derfor følge op på den gamle ordre og undgå at købe den to gange. Beregningen viser det samlede behov ved næste levering. Et lager kan stadig løbe tør, inden en bil når frem.

Når indkøberen starter vurderingen, sendes et sikkert køb på højst 40 kasser automatisk til den lokale testleverandør. Grænser og forbrugstal er valgt til demoen. Over grænsen eller ved usikre tal skal indkøberen tage stilling. Lageret og Metabases læsekonto kan ikke godkende køb. [Købsreglerne](app/purchasing.py)

Testleverandøren er en lille del af den samme app. Den gemmer ordrenummer, antal og leveringsfrist i sin egen tabel. Først når bekræftelsen når tilbage, kan lageret åbne ordren. Hvis svaret går tabt, bruger appen samme ordrenummer igen. [Testleverandøren](app/supplier.py)

## Hvad sker der, når man trykker Gem?

1. Når lageret åbner ordren, viser appen en formular og giver den et kvitteringsnummer. Medarbejderen skriver partinummeret fra kasserne og det antal, der er kommet. Appen bygger siden med Jinja2. [Formularen](app/templates/order.html)
2. Appen slår ordren op. Hvis to registreringer kommer samtidig, lader databasen dem vente på hinanden for netop den ordre. Den næste registrering bliver dermed vurderet ud fra det antal, der faktisk mangler. [Sådan læser og gemmer appen](app/storage.py)
3. Appen genkender en kvittering på dens nummer. Er nummer, parti og antal de samme som før, beholder den den første registrering. Er oplysningerne ændret under det samme nummer, får medarbejderen en fejl. Appen afviser også flere kasser, end der mangler. [Reglerne for en ordre](app/domain.py)
4. En ny, gyldig kvittering bliver gemt på ordren. Når nogen åbner ordren, lægger appen antallet fra kvitteringerne sammen. Hvis de sidste 2 kasser senere kommer, registrerer lageret dem som en ny modtagelse. Det giver 20 modtaget og 0 tilbage.

## Hvad gemmer vi?

Indkøbsoversigten bruger antallet fra lagerets kvitteringer og den aftalte tid fra testleverandørens bekræftelse. Metabase læser en række pr. ordre, hvor databasen har beregnet rest og status. Den kan derfor vise, hvad indkøb skal følge op på, uden at give indkøberen adgang til at ændre en modtagelse. [Sådan kan gruppen afprøve oversigten](bi/README.md)

En **indkøbsordre** indeholder varen og det bestilte antal. Den kan have flere **kvitteringer**, én for hver registreret modtagelse. Vi gemmer tidspunkt, parti og antal. To partier kan dermed findes igen, selv om de er leveret til den samme ordre. Antal modtaget og antal tilbage bliver beregnet, når nogen åbner ordren.

<details>
<summary>Se modellen i koden, felterne i databasen og svarene fra API'et</summary>

I koden hedder ordren `PurchaseOrder` og kvitteringen `Receipt`. Metoden `should_record` afgør, om en kvittering er ny, allerede gemt eller i strid med en regel.

```mermaid
classDiagram
  class PurchaseOrder {
    order_id
    product
    ordered
    received
    remaining
    should_record(receipt)
  }
  class Receipt {
    receipt_id
    lot
    quantity
  }
  PurchaseOrder "1" *-- "0..*" Receipt
```

Databasen gemmer ordrer og kvitteringer i hver sin tabel. `order_id` knytter dem sammen. Kombinationen af ordrenummer og kvitteringsnummer er unik. Databasen kræver også et partinummer og en mængde større end nul.

```mermaid
erDiagram
  purchase_orders ||--o{ receipts : modtages
  purchase_orders {
    text order_id PK
    text product
    integer ordered
  }
  receipts {
    text order_id PK, FK
    uuid receipt_id PK
    text lot
    integer quantity
    timestamptz created_at
  }
  stock_movements {
    uuid movement_id PK
    text lot
    text action
    integer quantity
    timestamptz created_at
  }
```

I API'et betyder HTTP 201, at en ny kvittering er gemt. 200 betyder ved genindsendelse, at kvitteringen allerede fandtes. 409 betyder, at antal eller kvittering er i konflikt med ordren. For eksempel kan man ikke registrere 3 nye kasser, hvis der kun mangler 2. [API-koden](app/main.py) · [Tabellerne](app/storage.py) · [Prøver med PostgreSQL](tests/test_receipts.py)

</details>

## Hvor mange kasser kan lageret love væk?

Ordren viser, hvad leverandøren mangler at aflevere. Lageret tæller alle modtagelser af standardvaren på tværs af ordrer. Modtager vi samme parti to gange, indgår begge leveringer. Også kvitteringer fra den første udgave af appen tæller med.

Hver lagerhandling gemmes med partinummer, antal, tidspunkt og sit eget nummer i `stock_movements`. At sætte kasser til kontrol eller reservere dem kræver, at de er ledige. Kun reserverede kasser kan udleveres. Frigivelse kræver kasser til kontrol og den lokale kvalitetskontos adgangskode. Både formularen og indgangen til andre programmer kontrollerer adgangen på serveren.

Appen regner først **på lager** som modtagne minus udleverede kasser. Den trækker derefter kasser til kontrol og reserverede kasser fra for at finde **kan reserveres**. Det giver samme svar på tabletsiden og i [lageropslaget](http://127.0.0.1:8100/api/stock).

I vores ene lager behandler databasen én lagerhandling ad gangen, mens lageret fortsat kan læses. Hvis to medarbejdere vil have den sidste kasse, ser den anden det nye antal, før noget bliver gemt. Sender en medarbejder den samme handling igen, genkender appen nummeret og tæller den én gang. [Lagerreglerne](app/stock.py) · [Sådan afprøver vi dem](tests/test_stock.py)
