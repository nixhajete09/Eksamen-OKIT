import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, Form, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import URL, create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app import domain, purchasing, stock, storage

ROOT = Path(__file__).parent
templates = Jinja2Templates(directory=ROOT / "templates")
release_login = HTTPBasic(auto_error=False)
LotName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
BoxQuantity = Annotated[int, Field(strict=True, gt=0, le=2_147_483_647)]


class ReceiptInput(BaseModel):
    receipt_id: UUID
    lot: LotName
    quantity: BoxQuantity


class MovementInput(BaseModel):
    movement_id: UUID
    lot: LotName
    action: Literal["hold", "release", "reserve", "dispatch"]
    quantity: BoxQuantity


class StockBalance(BaseModel):
    physical: int
    held: int
    reserved: int
    available: int


class LotBalance(StockBalance):
    lot: str


class StockView(StockBalance):
    lots: list[LotBalance]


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


def check_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin is not None and origin != str(request.base_url).rstrip("/"):
        raise HTTPException(403, "Formularen skal sendes fra appen.")


def record_movement(engine: Engine, movement: MovementInput, username: str, password: str) -> bool:
    if movement.action == "release":
        expected = os.environ.get("MBFOOD_RELEASE_CODE", "")
        if not expected or username != "kvalitet" or not secrets.compare_digest(
            password.encode(), expected.encode()
        ):
            raise HTTPException(
                403, "Kun en medarbejder med frigivelsesret kan frigive kasser. Tjek brugernavn og adgangskode."
            )
    try:
        return stock.move(engine, **movement.model_dump())
    except stock.InvalidMovement as exc:
        raise HTTPException(422, str(exc)) from exc
    except stock.StockConflict as exc:
        raise HTTPException(409, str(exc)) from exc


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

    @app.get("/api/stock", response_model=StockView, summary="Se lageret og de ledige kasser i hvert parti")
    def read_stock():
        return stock.get_stock(app.state.db)

    @app.post("/api/stock/movements", status_code=201, response_model=StockView,
              summary="Sæt kasser til kontrol, frigiv, reservér eller udlevér dem",
              description="Ved frigivelse skal kvalitetsmedarbejderen logge ind med HTTP Basic. "
                          "De øvrige lagerhandlinger kan udføres direkte i den lokale demo. "
                          "Brug samme movement_id, hvis den samme handling skal sendes igen.",
              responses={200: {"description": "Handlingen er allerede gemt"},
                         403: {"description": "Brugeren har ikke ret til at frigive kasser"},
                         409: {"description": "Partiet, antallet eller kvitteringen passer ikke til handlingen"}})
    def update_stock(movement: MovementInput, response: Response,
                     credentials: Annotated[HTTPBasicCredentials | None, Depends(release_login)]):
        created = record_movement(app.state.db, movement,
                                  credentials.username if credentials else "",
                                  credentials.password if credentials else "")
        response.status_code = 201 if created else 200
        return stock.get_stock(app.state.db)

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
                   status: int = 200, stock_error: str | None = None,
                   stock_message: str | None = None, stock_form_lot: str = "",
                   stock_form_action: str = "", stock_form_quantity: str = ""):
        order = storage.get_order(app.state.db, order_id)
        return templates.TemplateResponse(
            request=request, name="order.html", status_code=status,
            headers={"Cache-Control": "no-store"},
            context={"order": order, "receipt_id": receipt_id, "lot": lot, "quantity": quantity,
                     "error": error, "success": success, "stock": stock.get_stock(app.state.db),
                     "bi_port": os.environ.get("MBFOOD_BI_PORT", "3100"),
                     "movement_id": str(uuid4()), "release_movement_id": str(uuid4()),
                     "stock_error": stock_error, "stock_message": stock_message,
                     "stock_form_lot": stock_form_lot, "stock_form_action": stock_form_action,
                     "stock_form_quantity": stock_form_quantity},
        )

    def purchase_page(request: Request, selected: UUID | None = None, error: str | None = None,
                      status: int = 200):
        cases = purchasing.history(app.state.db)
        selected_case = next((case for case in cases if str(case["request_id"]) == str(selected)), None)
        return templates.TemplateResponse(
            request=request, name="purchase.html", status_code=status, headers={"Cache-Control": "no-store"},
            context={"plan": purchasing.preview(app.state.db), "cases": cases, "selected": selected_case,
                     "request_id": uuid4(), "error": error},
        )

    @app.get("/indkoeb", response_class=HTMLResponse, include_in_schema=False)
    def show_purchase(request: Request, sag: UUID | None = None):
        return purchase_page(request, sag)

    def verify_buyer(request: Request, code: str) -> None:
        check_origin(request)
        expected = os.environ.get("MBFOOD_PURCHASE_CODE", "")
        if not expected or not secrets.compare_digest(code.encode(), expected.encode()):
            raise HTTPException(403, "Tjek indkøberens adgangskode. Den fulde demo startes med ./bi/start.sh.")

    @app.post("/indkoeb/bestil", include_in_schema=False)
    def order_from_supplier(request: Request, request_id: Annotated[UUID, Form()],
                            buyer_code: Annotated[str, Form()] = "",
                            scenario: Annotated[Literal["normal", "lost", "sparse"], Form()] = "normal"):
        try:
            verify_buyer(request, buyer_code)
        except HTTPException as exc:
            return purchase_page(request, error=exc.detail, status=exc.status_code)
        try:
            case = purchasing.submit(app.state.db, request_id, lose_reply=scenario == "lost",
                                     sparse=scenario == "sparse")
        except purchasing.PurchaseConflict as exc:
            return purchase_page(request, selected=request_id, error=str(exc), status=409)
        return RedirectResponse(f"/indkoeb?sag={case['request_id']}#besked", status_code=303)

    @app.post("/indkoeb/afgoer", include_in_schema=False)
    def resolve_purchase(request: Request, request_id: Annotated[UUID, Form()],
                         decision: Annotated[Literal["approve", "reject"], Form()],
                         buyer_code: Annotated[str, Form()] = "",
                         quantity: Annotated[int | None, Form()] = None,
                         revision: Annotated[int | None, Form()] = None):
        try:
            verify_buyer(request, buyer_code)
        except HTTPException as exc:
            return purchase_page(request, selected=request_id, error=exc.detail, status=exc.status_code)
        try:
            case = purchasing.decide(app.state.db, request_id, decision == "approve",
                                     quantity=quantity, revision=revision)
        except purchasing.PurchaseConflict as exc:
            return purchase_page(request, selected=request_id, error=str(exc), status=409)
        return RedirectResponse(f"/indkoeb?sag={case['request_id']}#besked", status_code=303)

    @app.get("/", include_in_schema=False)
    def home():
        return RedirectResponse("/orders/PO-1001", status_code=303)

    @app.get("/orders/{order_id}", response_class=HTMLResponse, include_in_schema=False)
    def show_order(request: Request, order_id: str, saved: Literal["new", "repeat"] | None = None,
                   stock_saved: Literal["new", "repeat"] | None = None):
        messages = {"new": "Modtagelsen er gemt.", "repeat": "Denne kvittering var allerede gemt."}
        stock_messages = {"new": "Lageret er opdateret.", "repeat": "Handlingen var allerede gemt."}
        return order_page(request, order_id, receipt_id=str(uuid4()), success=messages.get(saved),
                          stock_message=stock_messages.get(stock_saved))

    @app.post("/orders/{order_id}/receipts", include_in_schema=False)
    def submit(request: Request, order_id: str, receipt_id: Annotated[str, Form()] = "",
               lot: Annotated[str, Form()] = "", quantity: Annotated[str, Form()] = ""):
        check_origin(request)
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

    @app.post("/orders/{order_id}/stock", include_in_schema=False)
    def stock_form(request: Request, order_id: str, movement_id: Annotated[str, Form()] = "",
                   lot: Annotated[str, Form()] = "", action: Annotated[str, Form()] = "",
                   quantity: Annotated[str, Form()] = "", release_user: Annotated[str, Form()] = "",
                   release_code: Annotated[str, Form()] = ""):
        check_origin(request)
        # Formularen hører til en eksisterende ordre, selv om lageret er fælles.
        storage.get_order(app.state.db, order_id)
        try:
            movement = MovementInput(movement_id=movement_id, lot=lot, action=action, quantity=int(quantity))
        except ValueError:
            error, status = "Vælg et parti og en handling, og angiv et helt antal kasser større end nul.", 422
        else:
            try:
                created = record_movement(app.state.db, movement, release_user, release_code)
            except HTTPException as exc:
                error, status = exc.detail, exc.status_code
            else:
                saved = "new" if created else "repeat"
                return RedirectResponse(f"/orders/{order_id}?stock_saved={saved}#lager", status_code=303)
        return order_page(request, order_id, receipt_id=str(uuid4()), stock_error=error, status=status,
                          stock_form_lot=lot, stock_form_action=action, stock_form_quantity=quantity)

    return app


app = create_app()
