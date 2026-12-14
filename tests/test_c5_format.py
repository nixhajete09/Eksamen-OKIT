"""Tjek filen, før den kan ændre en indkøbsordre."""
from datetime import date

import pytest

from app import c5

HEADER = "ordre;linje;varenummer;leverandør;antal;enhed;leveringsdato\n"
ROW = "C5-4711;1;V10001;Nordhavn Fisk;200;BOX;2026-12-01\n"


def test_read_and_write_danish_csv_with_optional_bom():
    second = 'C5-4711;2;V10002;"Grønt; Øst";12;BOX;2026-12-02\n'
    content = HEADER + ROW + second
    lines = c5.read(content.replace("\n", "\r\n").encode("utf-8-sig"))
    assert [item.reference for item in lines] == ["C5-4711/1", "C5-4711/2"]
    assert lines[0].delivery == date(2026, 12, 1)
    assert c5.write(lines) == content


@pytest.mark.parametrize("old,new", [
    ("C5-4711", "C5-X"), (";1;", ";0;"), ("V10001", "V1.5"), ("200", "0"),
    ("200", "2.5"), ("BOX", "KG"), ("2026-12-01", "2026-02-29"),
    ("2026-12-01", "20261201"), ("Nordhavn Fisk", "=123"), ("Nordhavn Fisk", '"A\nB"'),
])
def test_bad_row_identifies_the_row_without_echoing_input(old, new):
    with pytest.raises(ValueError, match="Række 2") as exc:
        c5.read((HEADER + ROW.replace(old, new)).encode())
    assert "Nordhavn Fisk" not in str(exc.value)


def test_refuse_duplicate_lines_even_when_quantity_changes():
    with pytest.raises(ValueError, match="Række 3"):
        c5.read((HEADER + ROW + ROW.replace("200", "120")).encode())


def test_refuse_broken_empty_or_oversized_files():
    for invalid in [b"", b"\xff", HEADER.encode(), (HEADER + '"').encode(), b"x" * (c5.MAX_BYTES + 1)]:
        with pytest.raises(ValueError):
            c5.read(invalid)
    rows = [ROW.replace(";1;", f";{n};") for n in range(1, 22)]
    assert len(c5.read((HEADER + "".join(rows[:20])).encode())) == 20
    with pytest.raises(ValueError, match="20"):
        c5.read((HEADER + "".join(rows)).encode())
