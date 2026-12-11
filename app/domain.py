from dataclasses import dataclass
from uuid import UUID


class OrderNotFound(LookupError):
    pass


class InvalidReceipt(ValueError):
    pass


class ReceiptConflict(ValueError):
    pass


@dataclass(frozen=True)
class Receipt:
    receipt_id: UUID
    lot: str
    quantity: int

    def __post_init__(self) -> None:
        if not isinstance(self.lot, str) or not self.lot.strip():
            raise InvalidReceipt("Angiv partiet på de modtagne kasser.")
        if "\x00" in self.lot:
            raise InvalidReceipt("Partiet indeholder et ugyldigt tegn.")
        if type(self.quantity) is not int or self.quantity <= 0:
            raise InvalidReceipt("Antal modtagne kasser skal være et positivt heltal.")
        object.__setattr__(self, "lot", self.lot.strip())


@dataclass(frozen=True)
class PurchaseOrder:
    order_id: str
    product: str
    ordered: int
    receipts: tuple[Receipt, ...] = ()

    @property
    def received(self) -> int:
        return sum(receipt.quantity for receipt in self.receipts)

    @property
    def remaining(self) -> int:
        return self.ordered - self.received

    def should_record(self, receipt: Receipt) -> bool:
        """Returnér False, når samme kvittering allerede er gemt på ordren."""
        for previous in self.receipts:
            if previous.receipt_id == receipt.receipt_id:
                if previous != receipt:
                    raise ReceiptConflict("Kvitteringen er allerede brugt med andre oplysninger.")
                return False

        if receipt.quantity > self.remaining:
            raise ReceiptConflict(f"Der er kun {self.remaining} kasser tilbage på ordren.")
        return True
