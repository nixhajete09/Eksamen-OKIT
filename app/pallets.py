"""Følg hver palle fra modtagelse til sidste kasse er udleveret."""
from collections import Counter

from sqlalchemy import text

from .domain import StorageLocation

# Opdigtede pakninger og lagerpladser til de fire varer i demoen.
BOXES = {"V10001": 10, "V10002": 25, "V10005": 20, "V10006": 15}
# Ældre partier skal fortsat kunne vises med deres oprindelige pakning.
BOXES.update({"V10003": 20, "V10004": 15})
CAPACITY = {"Køl A3": 20, "Frost B2": 5}
MAX_PALLETS = 40


def capacity_per_pallet(product_id):
    return BOXES[product_id]


def standard_sizes(product_id, quantity):
    limit = capacity_per_pallet(product_id)
    full, last = divmod(quantity, limit)
    return [limit] * full + ([last] if last else [])


def _insert(conn, lot_id, sizes, location, shipped=0):
    rows = []
    for number, size in enumerate(sizes, 1):
        used = min(shipped, size)
        shipped -= used
        rows.append({"lot": lot_id, "number": number, "received": size,
                     "quantity": size - used, "location": location})
    conn.execute(text("""
        INSERT INTO mb_pallets (lot_id, number, received, quantity, location)
        VALUES (:lot, :number, :received, :quantity, :location)
    """), rows)


def create(conn, lot_id, product_id, quantity, *, sizes=None):
    limit = capacity_per_pallet(product_id)
    if type(quantity) is not int or quantity < 1:
        raise ValueError("Angiv antallet af modtagne kasser.")
    if sizes is not None and not isinstance(sizes, list):
        raise ValueError("Angiv antallet af kasser på hver palle.")
    if quantity > MAX_PALLETS * limit or (sizes is not None and len(sizes) > MAX_PALLETS):
        raise ValueError(f"Modtag højst {MAX_PALLETS} paller ad gangen. Del leveringen i flere partier.")
    if sizes is None:
        sizes = standard_sizes(product_id, quantity)
    if not sizes or any(type(size) is not int or not 1 <= size <= limit for size in sizes):
        raise ValueError(f"Angiv 1 til {limit} kasser på hver palle.")
    if sum(sizes) != quantity:
        raise ValueError(f"Pallerne skal tilsammen indeholde {quantity} kasser.")
    _insert(conn, lot_id, sizes, "Varemodtagelse")


def backfill(conn):
    """Fordel kun ældre partier uden palledata. Bevar plads og allerede udleverede kasser."""
    for lot in conn.execute(text("""
        SELECT l.id, i.product_id, l.received, l.quantity, l.location
        FROM mb_lots l JOIN mb_purchases i ON i.id = l.purchase_id
        WHERE NOT EXISTS (SELECT 1 FROM mb_pallets p WHERE p.lot_id = l.id)
    """)):
        sizes = standard_sizes(f"V{lot.product_id}", lot.received)
        _insert(conn, lot.id, sizes, lot.location, shipped=lot.received - lot.quantity)


def positions(conn, lot_id):
    rows = conn.execute(text("""
        SELECT number, received, quantity, location FROM mb_pallets
        WHERE lot_id = :lot ORDER BY number
    """), {"lot": lot_id})
    return [dict(row) for row in rows.mappings()]


def spaces(conn, storage):
    occupied = Counter()
    for location, count in conn.execute(text("""
        SELECT location, count(*) FROM mb_pallets
        WHERE quantity > 0 GROUP BY location
    """)):
        occupied[location.casefold()] += count
    result = []
    for row in "ABC":
        for column in range(1, 5):
            name = f"{storage} {row}{column}"
            capacity = CAPACITY.get(name, 4)
            free = max(0, capacity - occupied[name.casefold()])
            result.append({"location": name, "capacity": capacity, "free": free})
    return result


def _summary(locations):
    names = set(locations)
    if not names:
        return "Udleveret"
    return names.pop() if len(names) == 1 else "Flere pladser"


def place(conn, lot_id, storage, locations):
    active = [p for p in positions(conn, lot_id) if p["quantity"]]
    if (not active or not isinstance(locations, list) or len(locations) != len(active)
            or any(not isinstance(name, str) for name in locations)):
        raise ValueError("Vælg en plads til hver palle med kasser. Åbn partiet igen, hvis antallet er ændret.")
    targets = [str(StorageLocation.parse(name, storage)) for name in locations]
    # Når paller bytter plads, er det den samlede fordeling efter flytningen, der tæller.
    own = Counter(p["location"].casefold() for p in active)
    free = {s["location"]: s["free"] for s in spaces(conn, storage)}
    for name, count in Counter(targets).items():
        if name not in free:
            raise ValueError(f"{name} findes ikke. Vælg en plads på listen.")
        if count > free[name] + own[name.casefold()]:
            raise ValueError(f"Der er ikke plads til alle pallerne på {name}. Vælg en anden plads.")
    updates = [{"lot": lot_id, "number": p["number"], "location": name}
               for p, name in zip(active, targets, strict=True) if name != p["location"]]
    if updates:
        conn.execute(text("""
            UPDATE mb_pallets SET location = :location WHERE lot_id = :lot AND number = :number
        """), updates)
    return _summary(targets)


def dispatch(conn, lot_id, quantity):
    """Tøm pallerne i nummerorden inden for det valgte parti. Kun paller med kasser optager plads."""
    active = [p for p in positions(conn, lot_id) if p["quantity"]]
    if quantity < 1 or quantity > sum(p["quantity"] for p in active):
        raise ValueError("Tjek antallet af kasser på pallerne, før du udleverer.")
    updates = []
    for pallet in active:
        if not quantity:
            break
        take = min(quantity, pallet["quantity"])
        quantity -= take
        pallet["quantity"] -= take
        updates.append({"lot": lot_id, "number": pallet["number"], "quantity": pallet["quantity"]})
    conn.execute(text("""
        UPDATE mb_pallets SET quantity = :quantity WHERE lot_id = :lot AND number = :number
    """), updates)
    location = _summary(p["location"] for p in active if p["quantity"])
    conn.execute(text("UPDATE mb_lots SET location = :location WHERE id = :lot"),
                 {"lot": lot_id, "location": location})
