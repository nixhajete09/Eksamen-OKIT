"""Felterne og de danske eksempler, som medarbejderne ser i Swagger."""
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from . import purchasing

ActionName = Literal["buy", "receive", "place", "customer", "sell", "dispatch", "pay", "note", "request", "decide"]
Quantity = Annotated[int, Field(strict=True)] | str
CheckedOrders = Annotated[str, Field(
    pattern="^[0-9a-f]{64}$",
    description="Kun ved usikre leveringer. Tjek dem først, og brug så check_reference fra forslaget.",
)]


class InputFields(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Buy(InputFields):
    product_id: str
    checked_orders: CheckedOrders | None = None
    year: int | None = Field(default=None, description="Året fra forslaget. Et forældet år afvises.")
    month: Quantity = Field(description="Planmåned i det aktuelle kalenderår, fra 1 til 12.")
    quantity: Quantity = Field(description="Det foreslåede køb i kasser. Hent et nyt forslag, hvis det er ændret.")
    decision: Literal["order", "decline"] | None = Field(default=None, description="Godkend eller afvis AI-forslaget.")
    delivery_date: str | None = Field(default=None, description="Leveringsdatoen fra den viste prognose.")


class Receive(InputFields):
    purchase_id: str
    quantity: Quantity
    lot: str = Field(description="Mærket på kasserne, fx FISK-02. Appen giver partiet et P-nummer.")
    expires_on: str = Field(description="Datoen på partiet i formatet ÅÅÅÅ-MM-DD.")
    pallet_sizes: list[Annotated[int, Field(strict=True, gt=0)]] | None = Field(
        default=None, max_length=40, description="Kasser pr. palle, fx [10, 8]. Udelad for standardpakning.")


class Place(InputFields):
    lot_id: str
    location: str | None = Field(default=None, description="Fælles plads til hele partiet, fx Køl A3.")
    locations: list[str] | None = Field(default=None, description="Alternativt én plads pr. ikke-tom palle i nummerorden.")
    status: Literal["Modtaget", "Klar til salg", "Til kontrol"]
    expires_on: str | None = Field(default=None, description="Kun ved efterregistrering af en manglende dato.")


class Customer(InputFields):
    name: str


class Sell(InputFields):
    """Reservér et antal kasser af varen. Partiet vælges ved udlevering."""

    customer_id: str
    product_id: str
    quantity: Quantity
    demand_id: str | None = Field(default=None, description="F-nummer ved salg fra en åben forespørgsel.")


class RequestStock(InputFields):
    """Salg og Lageransvarlig sender det samlede behov til Indkøber."""

    product_id: str
    quantity: Quantity
    needed_on: str = Field(description="Hvornår skal varen bruges? Skriv ÅÅÅÅ-MM-DD.")
    customer_id: str | None = Field(default=None, description="Kun Salg kan vælge en kunde.")
    comment: str | None = Field(default=None, max_length=200)


class Decide(InputFields):
    """Bestil det aktuelle antal eller afvis med decline og forespørgslens F-nummer."""

    demand_id: str
    checked_orders: CheckedOrders | None = None
    decision: Literal["order", "decline", "covered"]
    accept_late: Literal["1"] | None = Field(default=None, description="Bekræft en senere levering end ønsket.")
    quantity: Quantity | None = Field(default=None, description="Ved køb bruges proposal.quantity fra F-kortet.")
    delivery_date: str | None = Field(default=None, description="Ved køb bruges proposal.delivery_date fra F-kortet.")


class Dispatch(InputFields):
    """Brug ordrens next_lot_id. Partiet skal holde til og med required_until."""

    order_id: str
    lot_id: str
    quantity: Quantity


class Pay(InputFields):
    """Økonomi kan registrere betalingen, når hele ordren er udleveret."""

    order_id: str


class Note(InputFields):
    card_id: str = Field(description="Nummeret på det kort, noten skal stå på.")
    text: str = Field(min_length=1, max_length=1000)


class ActionBody(InputFields):
    request_id: UUID = Field(description="Hver ny handling får et nyt UUID. Brug det samme ved genindsendelse.")
    fields: Buy | Receive | Place | Customer | Sell | RequestStock | Dispatch | Pay | Note | Decide


# Numrene følger en frisk prøvedatabase. Ved senere gennemspilninger bruges de numre, MBflow viser.
def example(number, summary, **fields):
    return {"summary": summary, "value": {"request_id": f"c8ce1e94-1200-4b79-9a52-{number:012d}", "fields": fields}}


def action_examples(today):
    target = purchasing.models(today.year)["V10001"]["forecast"][11]
    quantity = target - 4  # Fire kasser på et nyt fælleslager.
    dates = purchasing.delivery_plan("V10001", 12, today, quantity, target)
    return {
        "buy": example(1, f"buy · Indkøb godkender {quantity} kasser fiskefilet til december",
                       product_id="V10001", month=12, year=today.year, quantity=quantity),
        "receive": example(2, f"receive · Aflæs datoen og modtag alle {quantity} kasser", purchase_id="I40002",
                           quantity=quantity, lot="FISK-02",
                           expires_on=dates["expires_on"]),
        "place": example(3, "place · Lageret placerer partiet", lot_id="P50002", location="Køl A3", status="Klar til salg"),
        "sell": example(4, "sell · Salg sælger 6 kasser til Havnekøkkenet", customer_id="K28475", product_id="V10001", quantity=6),
        "dispatch": example(5, "dispatch · Salg udleverer de 6 kasser", order_id="O58330", lot_id="P50002", quantity=6),
        "pay": example(6, "pay · Økonomi registrerer kundens betaling", order_id="O58330"),
        "customer": example(7, "customer · Salg opretter en anden kunde", name="Fjordens Køkken"),
        "note": example(8, "note · Salg skriver på kundens kort", card_id="K28475",
                        text="Kunden vil gerne ringes op inden levering."),
        "request": example(9, "request · Salg eller lager beder om 12 kasser oksekød (halal)",
                           product_id="V10005", quantity=12,
                           needed_on=purchasing.delivery_date("V10005", today.month, today).isoformat()),
        "decide": example(10, "decide · Indkøb bestiller de 12 kasser", demand_id="F70002",
                          decision="order", quantity=12,
                          delivery_date=purchasing.delivery_date("V10005", today.month, today).isoformat()),
    }
