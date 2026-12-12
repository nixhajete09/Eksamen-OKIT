"""Køres i webcontaineren, så prøven bruger samme rettigheder som appen."""

from sqlalchemy import create_engine

from app import demo, main

result = demo.exercise(create_engine(main.database_url()), "oekonomi")
if result["item"]["shipped"] != 6:
    raise SystemExit("Økonomi skulle kunne se 6 udleverede kasser i demoen.")
print("Økonomi kan se de 6 udleverede kasser i demoen.")
