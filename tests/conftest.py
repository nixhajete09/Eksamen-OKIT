"""Hver prøve bruger sit eget midlertidige område af prøvedatabasen."""
from datetime import date
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.schema import CreateSchema, DropSchema

from app import purchasing
from app.backend import initialize
from app.main import create_app, database_url


@pytest.fixture(autouse=True)
def december_example(monkeypatch):
    # De fælles regneeksempler skal også kunne gentages efter nytår.
    monkeypatch.setattr(purchasing, "today_dk", lambda: date(2026, 12, 13))


@pytest.fixture
def db():
    url = database_url()
    schema = f"test_platform_{uuid4().hex}"
    admin = create_engine(url)
    try:
        with admin.begin() as conn:
            conn.execute(CreateSchema(schema))
        engine = create_engine(url, connect_args={"options": f"-csearch_path={schema}"})
        try:
            initialize(engine)
            yield engine
        finally:
            engine.dispose()
            with admin.begin() as conn:
                conn.execute(DropSchema(schema, cascade=True))
    finally:
        admin.dispose()


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setenv("MBFOOD_SESSION_KEY", uuid4().hex)
    with TestClient(create_app(db)) as client:
        yield client
