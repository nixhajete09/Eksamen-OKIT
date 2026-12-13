"""Køres i webcontaineren, så prøven bruger samme rettigheder som appen."""

from sqlalchemy import create_engine

from app import demo, main

order = demo.exercise(create_engine(main.database_url()), "oekonomi")["item"]
if order["shipped"] != 120 or order["total_ore"] != 3_000_000:
    raise SystemExit("Økonomi skulle kunne se 120 udleverede kasser til 30.000 kr. i demoen.")
print("Økonomi kan se de 120 udleverede kasser til 30.000 kr. i demoen.")
