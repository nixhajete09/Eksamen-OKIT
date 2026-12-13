"""Regler for lagerplads og salgsordre. De kan prøves uden web og database."""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class StorageLocation:
    zone: str
    shelf: str

    @classmethod
    def parse(cls, value: str, required: str) -> "StorageLocation":
        zone, _, shelf = value.strip().partition(" ")
        if zone.casefold() != required.casefold() or not re.fullmatch(r"[A-Za-z][0-9]{1,3}", shelf):
            raise ValueError(f"Vælg en plads til {required.lower()}, fx {required} A3.")
        return cls(required, shelf.upper())

    def matches(self, stored: str) -> bool:
        # Ældre partier kan være gemt med små bogstaver.
        return str(self).casefold() == stored.casefold()

    def __str__(self) -> str:
        return f"{self.zone} {self.shelf}"


@dataclass(frozen=True)
class PaymentRegistered:
    order_id: str
    payment_id: str


@dataclass(frozen=True)
class SalesOrder:
    order_id: str
    ordered: int
    price_ore: int
    shipped: int = 0

    @property
    def remaining(self) -> int:
        return self.ordered - self.shipped

    @property
    def total_ore(self) -> int:
        return self.ordered * self.price_ore

    def register_payment(self, payment_id: str, *, already_paid: bool) -> PaymentRegistered | None:
        if self.remaining:
            raise ValueError("Registrér betalingen, når hele ordren er udleveret.")
        if already_paid:
            return None
        return PaymentRegistered(self.order_id, payment_id)
