"""Kør fra projektmappen med python3 -m ops.evaluer_prognose."""
from pathlib import Path

from app import purchasing


def main():
    sales = purchasing.read_sales(Path(purchasing.__file__).with_name("demosalg.csv"))
    rows = list(purchasing.rolling_errors(sales))
    print("MBflow · Simuleret salg · absolut fejl i kasser pr. vare og måned (MAE)")
    print("Testår      Skøn      Model      Samme måned året før")
    for year in [*sorted({row[0] for row in rows}), "Alle"]:
        sample = rows if year == "Alle" else [row for row in rows if row[0] == year]
        count = len(sample)
        error = sum(abs(guess - actual) for _, _, _, guess, _, actual in sample)
        baseline = sum(abs(previous - actual) for _, _, _, _, previous, actual in sample)
        print(f"{year!s:<8} {count:>7} {error / count:>10.2f} {baseline / count:>14.2f} "
              f"    (i alt {error} mod {baseline})".replace(".", ","))
    print("Resultaterne viser fejl i salgsskøn. Faktisk spild og mistede salg kræver egne målinger.")


if __name__ == "__main__":
    main()
