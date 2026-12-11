import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import FastAPI, Form, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import URL, create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app import domain, storage

ROOT = Path(__file__).parent
templates = Jinja2Templates(directory=ROOT / "templates")


class ReceiptInput(BaseModel):
    receipt_id: UUID
    lot: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    quantity: Annotated[int, Field(strict=True, gt=0, le=2_147_483_647)]


class OrderView(BaseModel):
    order_id: str
    product: str
    ordered: int
    received: int
    remaining: int
    receipts: list[ReceiptInput]


def database_url() -> URL:
    return URL.create(
        "postgresql+psycopg",
        username=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        host=os.environ.get("POSTGRES_HOST", "db"),
        database=os.environ["POSTGRES_DB"],
    )


def create_app(engine: Engine | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db = engine if engine is not None else create_engine(database_url(), pool_pre_ping=True)
        try:
            storage.initialize(db)
            app.state.db = db
            yield
        finally:
            if engine is None:
                db.dispose()

    app = FastAPI(title="MB FOOD · Varemodtagelse", lifespan=lifespan)
    # Første version køres lokalt. En ny værtsadresse kræver en bevidst pilotopsætning.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])
    app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")

    @app.exception_handler(domain.OrderNotFound)
    async def missing_order(request: Request, exc: domain.OrderNotFound):
        return JSONResponse({"detail": str(exc)}, status_code=404)

    @app.get("/health")
    def health():
        try:
            with app.state.db.connect() as conn:
                conn.execute(text("SELECT 1"))
        except OperationalError:
            raise HTTPException(503, "Databasen er utilgængelig.") from None
        return {"status": "ok"}

    @app.get("/api/orders/{order_id}", response_model=OrderView)
    def read_order(order_id: str):
        return storage.get_order(app.state.db, order_id)

    @app.post("/api/orders/{order_id}/receipts", status_code=201, response_model=OrderView,
              responses={200: {"description": "Kvitteringen var allerede gemt"}})
    def receive_api(order_id: str, receipt: ReceiptInput, response: Response):
        try:
            created = storage.receive(app.state.db, order_id, **receipt.model_dump())
        except domain.InvalidReceipt as exc:
            raise HTTPException(422, str(exc)) from exc
        except domain.ReceiptConflict as exc:
            raise HTTPException(409, str(exc)) from exc
        response.status_code = 201 if created else 200
        return storage.get_order(app.state.db, order_id)

    def order_page(request: Request, order_id: str, *, receipt_id: str, lot: str = "",
                   quantity: str = "", error: str | None = None, success: str | None = None,
                   status: int = 200):
        order = storage.get_order(app.state.db, order_id)
        return templates.TemplateResponse(
            request=request, name="order.html", status_code=status,
            headers={"Cache-Control": "no-store"},
            context={"order": order, "receipt_id": receipt_id, "lot": lot, "quantity": quantity,
                     "error": error, "success": success},
        )

    @app.get("/", include_in_schema=False)
    def home():
        return RedirectResponse("/orders/PO-1001", status_code=303)

    @app.get("/orders/{order_id}", response_class=HTMLResponse, include_in_schema=False)
    def show_order(request: Request, order_id: str, saved: Literal["new", "repeat"] | None = None):
        messages = {"new": "Modtagelsen er gemt.", "repeat": "Denne kvittering var allerede gemt."}
        return order_page(request, order_id, receipt_id=str(uuid4()), success=messages.get(saved))

    @app.post("/orders/{order_id}/receipts", include_in_schema=False)
    def submit(request: Request, order_id: str, receipt_id: Annotated[str, Form()] = "",
               lot: Annotated[str, Form()] = "", quantity: Annotated[str, Form()] = ""):
        origin = request.headers.get("origin")
        if origin is not None and origin != str(request.base_url).rstrip("/"):
            raise HTTPException(403, "Formularen skal sendes fra appen.")
        try:
            receipt = ReceiptInput(receipt_id=receipt_id, lot=lot, quantity=int(quantity))
            created = storage.receive(app.state.db, order_id, **receipt.model_dump())
        except domain.ReceiptConflict as exc:
            error, status = str(exc), 409
        except domain.InvalidReceipt as exc:
            error, status = str(exc), 422
        except ValueError:
            error = "Angiv et parti på højst 80 tegn og et positivt helt antal kasser. Genåbn ordren, hvis kvitteringsnummeret mangler."
            status = 422
        else:
            result = "new" if created else "repeat"
            return RedirectResponse(f"/orders/{order_id}?saved={result}", status_code=303)
        return order_page(request, order_id, receipt_id=receipt_id, lot=lot, quantity=quantity,
                          error=error, status=status)

    return app


app = create_app()
