"""Prøveformat for åbne indkøb fra C5. Én række svarer til én ordrelinje."""
import csv
import re
from dataclasses import dataclass
from datetime import date
from io import StringIO

MAX_BYTES = 16 * 1024
HEADER = ["ordre", "linje", "varenummer", "leverandør", "antal", "enhed", "leveringsdato"]


@dataclass(frozen=True)
class Line:
    order: str
    line: int
    product_id: str
    supplier: str
    quantity: int
    delivery: date

    @property
    def reference(self):
        return f"{self.order}/{self.line}"


def _line(row, number):
    where = f"Række {number}."
    if len(row) != len(HEADER):
        raise ValueError(f"{where} Brug de syv felter fra prøvefilen.")
    order, line, product, supplier, quantity, unit, delivery = row
    if not re.fullmatch(r"C5-[0-9]{1,10}", order) or not re.fullmatch(r"[1-9][0-9]{0,5}", line):
        raise ValueError(f"{where} Tjek ordrenummer og linjenummer, fx C5-4711 og 1.")
    if not re.fullmatch(r"V[1-9][0-9]{0,9}", product) or int(product[1:]) > 2147483647:
        raise ValueError(f"{where} Brug et varenummer som V10001.")
    if not (1 <= len(supplier) <= 100 and supplier[0].isalnum() and supplier.isprintable()):
        raise ValueError(f"{where} Tjek leverandørens navn.")
    if unit != "BOX":
        raise ValueError(f"{where} Brug enheden BOX for kasser.")
    if not re.fullmatch(r"[1-9][0-9]{0,5}", quantity):
        raise ValueError(f"{where} Skriv et helt antal kasser mellem 1 og 999.999.")
    try:
        day = date.fromisoformat(delivery)
        if delivery != day.isoformat():
            raise ValueError
    except ValueError:
        raise ValueError(f"{where} Brug en gyldig leveringsdato i formatet ÅÅÅÅ-MM-DD.") from None
    return Line(order, int(line), product, supplier, int(quantity), day)


def read(content: bytes) -> list[Line]:
    if len(content) > MAX_BYTES:
        raise ValueError("CSV-filen må højst fylde 16 KB.")
    lines = {}
    try:
        rows = csv.reader(StringIO(content.decode("utf-8-sig"), newline=""), delimiter=";", strict=True)
        if next(rows, []) != HEADER:
            raise ValueError("Brug samme kolonner og semikolon som i prøvefilen.")
        for number, row in enumerate(rows, start=2):
            if len(lines) >= 20:
                raise ValueError("Brug højst 20 ordrelinjer pr. fil.")
            item = _line(row, number)
            if item.reference in lines:
                raise ValueError(f"Række {number}. Samme ordrelinje findes flere gange i filen.")
            lines[item.reference] = item
    except (UnicodeDecodeError, csv.Error):
        raise ValueError("Filen kan ikke læses. Gem den som CSV med UTF-8 og semikolon.") from None
    if not lines:
        raise ValueError("Tilføj mindst én ordrelinje under overskrifterne.")
    return list(lines.values())


def write(lines: list[Line]) -> str:
    output = StringIO()
    writer = csv.writer(output, delimiter=";", lineterminator="\n")
    writer.writerow(HEADER)
    for item in lines:
        writer.writerow([item.order, item.line, item.product_id, item.supplier, item.quantity, "BOX", item.delivery])
    return output.getvalue()
