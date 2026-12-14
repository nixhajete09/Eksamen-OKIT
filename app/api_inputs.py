"""Felterne og de danske eksempler, som medarbejderne ser i Swagger."""
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from . import purchasing

ActionName = Literal["buy", "receive", "place", "customer", "sell", "dispatch", "pay", "note"]
Quantity = Annotated[int, Field(strict=True)] | str


class InputFields(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Buy(InputFields):
    product_id: str
    year: int | None = Field(default=None, description="Året fra forslaget. Et forældet år afvises.")
    month: Quantity = Field(description="Planmåned i det aktuelle kalenderår, fra 1 til 12.")
    quantity: Quantity = Field(description="Det foreslåede køb i kasser. Hent et nyt forslag, hvis det er ændret.")


class Receive(InputFields):
    purchase_id: str
    quantity: Quantity
    lot: str = Field(description="Mærket på kasserne, fx FISK-02. Appen giver partiet et P-nummer.")
    expires_on: str = Field(description="Datoen på partiet i formatet ÅÅÅÅ-MM-DD.")


class Place(InputFields):
    lot_id: str
    location: str = Field(description="Plads på køl eller frost. Køl A3 og køl a3 er samme plads.")
    status: Literal["Modtaget", "Klar til salg", "Til kontrol"]
    expires_on: str | None = Field(default=None, description="Kun ved efterregistrering af en manglende dato.")


class Customer(InputFields):
    name: str


class Sell(InputFields):
    """Reservér et antal kasser af varen. Partiet vælges ved udlevering."""

    customer_id: str
    product_id: str
    quantity: Quantity


class Dispatch(InputFields):
    """Udlevér fra det salgsklare parti, der udløber først."""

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
    fields: Buy | Receive | Place | Customer | Sell | Dispatch | Pay | Note


# Numrene følger en frisk prøvedatabase. Ved senere gennemspilninger bruges de numre appen giver.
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
    }
