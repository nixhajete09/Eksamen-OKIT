# Sådan registreres en levering

Lageret bruger en formular til at kvittere for det antal kasser, der er kommet. Indkøb kan slå samme ordre op og se den åbne rest. Det faglige ansvar for indkøbsordren, modtagelsen og lagertallet kan ligge i én FastAPI-app. PostgreSQL er den fælles database. Den lokale demo bruger én standardvare pr. ordre og måler i hele kasser.

## Fra tablet til lagertal

1. Jinja2 viser ordren og giver formularen et nyt kvitterings-ID. Både formularen og JSON-API'et kalder samme registrering i [storage.py](app/storage.py).
2. Registreringen starter en transaktion i PostgreSQL og låser den pågældende ordre. To medarbejdere kan dermed ikke begge bruge den samme åbne rest.
3. [PurchaseOrder](app/domain.py) genkender en tidligere kvittering og tjekker den nye mængde mod resten. En gentagelse med identiske oplysninger returnerer det gemte resultat. Ændrede oplysninger under samme ID afvises.
4. Ved en ny modtagelse gemmes én kvittering. Dens mængde er lagerets tilgang. Modtaget antal er summen af kvitteringerne, og åben rest er bestilt minus modtaget.

### Domænemodel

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

### Data i PostgreSQL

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
```

Den sammensatte nøgle gør en kvittering unik inden for ordren. Databasen kræver en positiv mængde og et parti. Felter og relationer er defineret i [storage.py](app/storage.py), og de faglige regler testes også gennem API'et mod rigtig PostgreSQL. [Integrationstest](tests/test_receipts.py)

## Næste trin

Modtaget antal viser den fysiske tilgang for denne ordre. En senere version skal kunne spærre et parti, frigive det og reservere de disponible kasser. Først derefter kan det disponible lager bruges direkte til købsbeslutningen. [Tekniske milepæle](PLANS.md)
