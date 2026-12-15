# Hvad kan Indkøber stole på?

**MBflow · Fra indkøb til levering**

Indkøbs-, salgs- og lagerplatform for MB FOOD

I [hoveddemoen](../README.md#fra-forespørgsel-til-betaling) skal kunden bruge 22 kasser fiskefilet. Vi har 4 og mangler derfor 18. Assistenten forventer at sælge 24 i hele december og foreslår at købe 20. De to sidste kasser er et skøn. Indkøberen må tage stilling til, om de kan sælges i tide.

## Rammer vi bedre end sidste års salg?

Kør fra projektmappen med Python 3.10 eller nyere. Det kræver ingen eksterne pakker.

```sh
python3 -m ops.evaluer_prognose
```

[Prøven](../ops/evaluer_prognose.py) bruger de samme [salgstal](../app/demosalg.csv) og den samme [model](../app/purchasing.py) som MBflow. Alle tal er simulerede. Først træner vi på 2016–2020 og skønner salget i 2021. Så får modellen også 2021 og skønner 2022. Vi gentager frem til 2025. Som sammenligning bruger vi samme vares salg i samme måned året før.

Vi tæller, hvor mange kasser hvert skøn ligger fra salget. 24 forventet og 22 solgt giver en fejl på 2. Både for høje og for lave skøn tæller positivt. Gennemsnittet af disse fejl kaldes **MAE**. Hver af de fire varer vægter lige meget i hver af årets 12 måneder.

| Testår | Antal skøn | Modellens MAE | MAE ved at gentage året før |
| --- | ---: | ---: | ---: |
| 2021 | 48 | 1,42 | 2,25 |
| 2022 | 48 | 1,75 | 2,10 |
| 2023 | 48 | 2,00 | 2,35 |
| 2024 | 48 | 2,00 | 2,65 |
| 2025 | 48 | 1,42 | 2,67 |
| **Alle fem år** | **240** | **412 / 240 = 1,72** | **577 / 240 = 2,40** |

Appen viser prøven på 2025. Den er sidste række før totalen og tæller kun én gang. Ved planlægning for 2026 bruger vi alle ti års salgstal.

**Hvor tager vi fejl?** I juni 2025 skønnede modellen 31 kasser oksekød mod et simuleret salg på 38. Et for lavt skøn kan koste et salg. Et for højt skøn kan give spild. MAE vægter en kasse ens i begge retninger. Før MB FOOD ændrer indkøb, bør indkøberen sammenholde forslag og faktiske handler pr. vare. Registrér også udløbne kasser og afviste kundeønsker i en prøveperiode. Resultaterne her dokumenterer ingen besparelse.

## Når en gammel levering stadig er åben

I en lokal prøve foreslog MBflow 80 kasser oksekød. Et tidligere indkøb havde 26 kasser tilbage uden leveringsdato. At regne med dem kunne give en mangel. At bestille alle 80 med det samme kunne give et dobbeltkøb. Grafana viste **Afklar 26 først**. I MBflow kunne Indkøber åbne I-kortet, læse historikken og [tage stilling](faelles-lager.md#undgå-at-købe-samme-vare-to-gange).

**Kontrollér tallene.** Kør denne læseforespørgsel på din egen lokale installation i samme terminal, som du startede MBflow fra. Hver række viser varenummer, fysisk lager, åbne kasser, den uafklarede del af de åbne kasser og forslaget til køb. På et nyt lager vil ingen kasser være uafklarede.

```sh
docker compose --env-file .env.platform exec -T db psql -X -U mbfood_owner -d mbfood -c 'BEGIN READ ONLY; SELECT product_id, stock, incoming, unconfirmed, quantity FROM mb_indkoeb_bi ORDER BY product_id; COMMIT;'
```

De samme felter kan sammenholdes med [de fire paneler i Grafana](../ops/monitoring/indkoeb.json) og [den automatiske prøve](../ops/check-demo.py). Grafana læser et udtræk fra fælleslageret. Øvelsernes midlertidige handler påvirker det ikke.

## Fra kode til database

Indkøb afgør, hvad der kan tælle som dækning. Varemodtagelsen opretter et parti med en faktisk udløbsdato. Lageret placerer pallerne. Først derefter kan Salg udlevere og Økonomi registrere betaling.

Det udsnit af [domænekoden](../app/domain.py), der afgør betalingen, ser sådan ud. Et nyt kald efter betaling giver ingen ny hændelse. En delvist udleveret ordre afvises.

```mermaid
classDiagram
    class SalesOrder {
        +str order_id
        +int ordered
        +int price_ore
        +int shipped
        +int remaining
        +int total_ore
        +register_payment(payment_id, already_paid)
    }
    class PaymentRegistered {
        +str order_id
        +str payment_id
    }
    SalesOrder ..> PaymentRegistered : danner ved første betaling
```

Ordren er indgangen til betalingsreglen. Den beregner rest og beløb i øre. [Appen](../app/backend.py) gemmer betalingen og historikken i samme transaktion. Ved udlevering skal ordre, parti og palle også passe sammen. En fælles skrivelås gør det enkelt at beskytte den sidste kasse på tværs af rollerne. Prisen er, at samtidige ændringer må vente på hinanden.

Diagrammet viser forbindelserne i [handelstabellerne](../app/models.py). En udlevering knytter én ordre til ét parti. Derfor kan kunden få sine 22 kasser fra to partier på samme ordre. MBflow opretter et betalingskort sammen med ordren. Databasen forhindrer to betalinger på samme ordre.

```mermaid
erDiagram
    mb_customers ||--o{ mb_sales : afgiver
    mb_products ||--o{ mb_sales : indgaar_i
    mb_sales ||--o| mb_payments : afregnes_med
    mb_sales ||--o{ mb_shipments : udleveres_i
    mb_lots ||--o{ mb_shipments : leverer_til
    mb_products ||--o{ mb_purchases : bestilles_i
    mb_purchases ||--o{ mb_lots : modtages_som
    mb_lots ||--|{ mb_pallets : fordeles_paa
    mb_products ||--o{ mb_demands : vedroerer
    mb_customers |o--o{ mb_demands : kan_efterspoerge
    mb_purchases |o--o{ mb_demands : kan_daekke
    mb_sales |o--o{ mb_demands : kan_foelge_af
```

[Kortets historik og gentagne handlinger](../app/models.py) ligger for sig i `mb_history` og `mb_actions`. [Indkøbsudtrækket](../app/analytics.py) opdateres i samme transaktion som lageret. De tre tabeller har ingen fremmednøgler til handelstabellerne.

[Tilbage til MBflow](../README.md) · [Arkitektur og forretningsregler](../ARCHITECTURE.md) · [Test og drift](drift.md)
