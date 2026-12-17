"""MBflow er den fælles arbejdsplads for MB FOODs fem medarbejderroller."""
import hashlib
import logging
import os
import re
import secrets
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock
from time import monotonic
from typing import Annotated
from uuid import uuid4
from zoneinfo import ZoneInfo

from fastapi import Body, Depends, FastAPI, Form, HTTPException, Query, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import (
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
)
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import URL, create_engine, text
from sqlalchemy.exc import DBAPIError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeout
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app import backend, c5, demo, guided, pallets, purchasing, security
from app.api_inputs import ActionBody, ActionName, action_examples

logger = logging.getLogger(__name__)
ROOT = Path(__file__).parent
pages = Jinja2Templates(directory=ROOT / "templates")
pages.env.globals["danish_time"] = ZoneInfo("Europe/Copenhagen")
STATIC = ROOT / "static"


def asset_urls():
    """Giv kun ændrede filer en ny adresse, så browseren henter de nyeste udgaver."""
    urls = {}
    for path in STATIC.rglob("*"):
        if path.is_file():
            name = path.relative_to(STATIC).as_posix()
            version = hashlib.sha256(path.read_bytes()).hexdigest()[:12]
            urls[name] = f"/static/{name}?v={version}"
    return urls


pages.env.globals["assets"] = asset_urls()
KINDS = {
    "behov": ("Forespoergsler", "Indkøbsforespørgsel", "note", "F"),
    "vare": ("Varer", "Vare", "box", "V"),
    "indkoeb": ("Indkoeb", "Indkøbsordre", "truck", "I"),
    "parti": ("Partier", "Lagerparti", "layers", "P"),
    "kunde": ("Kunder", "Kunde", "users", "K"),
    "ordre": ("Ordre", "Salgsordre", "receipt", "O"),
    "betaling": ("Betalinger", "Betaling", "card", "B"),
}
PLURAL = {"vare": "Varer", "indkoeb": "Indkøbsordrer", "parti": "Lagerpartier",
          "behov": "Forespørgsler",
          "kunde": "Kunder", "ordre": "Salgsordrer", "betaling": "Betalinger"}
ROLE_INFO = {
    "indkoeb": ("spark", "Se sæsonens indkøbsforslag og bestil hos leverandøren."),
    "modtagelse": ("truck", "Tæl leveringen og registrér partiet."),
    "lager": ("layers", "Placér et parti og gør det klar til salg."),
    "salg": ("users", "Find kunden, opret ordren og udlevér varerne."),
    "oekonomi": ("card", "Find kundens ordre og registrér betalingen."),
}
pages.env.globals.update(kinds=KINDS, plural=PLURAL, roles=security.ROLES, role_info=ROLE_INFO, uuid4=uuid4, access=backend.READ)
COOKIE = "mbfood_platform"
basic = HTTPBasic(auto_error=False)


def database_url():
    return URL.create("postgresql+psycopg", username=os.environ["POSTGRES_USER"],
                      password=os.environ["POSTGRES_PASSWORD"], host=os.getenv("POSTGRES_HOST", "db"),
                      database=os.environ["POSTGRES_DB"])


def server_error(request, exc):
    unavailable = isinstance(exc, (OperationalError, PoolTimeout)) or (
        isinstance(exc, DBAPIError) and exc.connection_invalidated
    )
    status = 503 if unavailable else 500
    message = "Vi kan ikke få kontakt til databasen lige nu." if unavailable else "Der opstod en fejl i MBflow."
    if request.method == "POST" and request.url.path.startswith(("/arbejde/", "/api/handlinger/", "/C5/godkend")):
        message += " Din ændring kan være gemt. Tjek historikken, før du prøver igen."
    else:
        message += " Prøv igen om lidt."

    # Kun rutens skabelon. Den fulde adresse og fejlteksten kan indeholde kundedata.
    error_id = secrets.token_hex(5).upper()
    route = getattr(request.scope.get("route"), "path", "ukendt")
    logger.error("%s fejl=%s %s %s status=%s type=%s", datetime.now(UTC).isoformat(timespec="seconds"),
                 error_id, request.method, route, status, type(exc).__name__)
    if request.url.path.startswith("/api/") or request.url.path in ("/health", "/metrics"):
        return JSONResponse({"detail": message, "error_id": error_id}, status_code=status)
    return pages.TemplateResponse(request=request, name="error.html", status_code=status,
                                  context={"role": None, "message": message, "error_id": error_id})


def create_app(engine=None):
    examples = action_examples(purchasing.today_dk())

    @asynccontextmanager
    async def lifespan(app):
        db = engine if engine is not None else create_engine(
            database_url(), pool_pre_ping=True, hide_parameters=True, connect_args={"connect_timeout": 3}
        )
        try:
            app.state.plan_date = purchasing.today_dk()
            backend.initialize(db)
            app.state.db = db
            yield
        finally:
            if engine is None:
                db.dispose()

    app = FastAPI(title="MBflow · Indkøbs-, salgs- og lagerplatform", version="1.0", lifespan=lifespan,
                  responses={503: {"description": "Databasen svarer ikke. Oplys error_id til den driftsansvarlige."}},
                  description="**Fra indkøb til levering**\n\n[Åbn designgennemgangen](/design) uden login. "
                              "Log ind med en af de fem medarbejderkonti under Authorize. "
                              "Adgangen til opslag og handlinger følger rollen.", redoc_url=None)
    hosts = ["127.0.0.1", "localhost", "testserver", "web"] + os.getenv("MBFOOD_HOSTS", "").split(",")
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[h.strip() for h in hosts if h.strip()])
    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    counters = {"requests": 0, "errors": 0, "request_duration_seconds": 0.0}
    attempts = {}
    lock = Lock()

    @app.middleware("http")
    async def observe(request, call_next):
        started = monotonic()
        path = request.url.path
        # Sidste stop før webserveren. Hold følsomme oplysninger ude af loggen, også ved ukendte fejl.
        try:
            today = purchasing.today_dk()
            if path != "/metrics" and today != app.state.plan_date:
                # /health kan starte dagens plan. /metrics skal kunne svare selv ved databasefejl.
                await run_in_threadpool(backend.refresh_december, app.state.db)
                examples.update(action_examples(today))
                app.openapi_schema = None
                app.state.plan_date = today
            response = await call_next(request)
        except Exception as exc:  # noqa: BLE001
            response = server_error(request, exc)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["X-Frame-Options"] = "DENY"
        if not path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-store"
        if path not in ("/metrics", "/health") and not path.startswith("/static/"):
            # Mål appens tid frem til svaret er klar, uden netværkstid og automatiske tjek.
            duration = monotonic() - started
            with lock:
                counters["requests"] += 1
                counters["errors"] += int(response.status_code >= 500)
                counters["request_duration_seconds"] += duration
        return response

    def verify_login(request, role, password):
        address = request.client.host if request.client else "local"
        now = monotonic()
        with lock:
            for key, (start, _) in list(attempts.items()):
                if now - start > 60:
                    del attempts[key]
            start, failed = attempts.get(address, (now, 0))
            if failed >= 12:
                raise HTTPException(429, "For mange loginforsøg. Prøv igen om et minut.")
            if security.authenticate(role, password):
                attempts.pop(address, None)
                return True
            attempts[address] = (start, failed + 1)
            return False

    def api_role(request: Request, credentials: Annotated[HTTPBasicCredentials | None, Depends(basic)]):
        if not credentials or not verify_login(request, credentials.username, credentials.password):
            raise HTTPException(401, "Vælg en konto under Authorize.", headers={"WWW-Authenticate": "Basic"})
        return credentials.username

    def session(request):
        return security.read_session(request.cookies.get(COOKIE))

    def verify_form(request, csrf):
        origin = request.headers.get("origin")
        if origin and origin != str(request.base_url).rstrip("/"):
            raise HTTPException(403, "Åbn formularen fra MBflow.")
        identity = session(request)
        if not security.valid_csrf(identity, csrf):
            raise HTTPException(403, "Formularen er udløbet. Genåbn siden.")
        return identity[0]

    def page(request, template, status=200, **values):
        identity = session(request)
        return pages.TemplateResponse(request=request, name=template, status_code=status,
                                      context={"role": identity[0] if identity else None,
                                               "csrf": identity[1] if identity else "", **values})

    def set_cookie(response, value):
        response.set_cookie(COOKIE, value, max_age=security.SESSION_SECONDS, httponly=True, samesite="strict",
                            secure=os.getenv("MBFOOD_HTTPS") == "1")

    def local_demo(request):
        return os.getenv("MBFOOD_LOCAL_DEMO") == "1" and request.url.hostname in ("localhost", "127.0.0.1", "testserver")

    def next_card(value, role=None):
        if value in guided.PATHS:
            return value if not role or guided.STEPS[guided.PATHS[value]].role == role else "/"
        if value in ("/Demo", "/Demo?c5=1"):
            return value
        if value == "/Forespoergsler" and (role is None or "behov" in backend.READ[role]):
            return value
        match = re.fullmatch(r"/([A-Za-z]+)/([A-Z][0-9]{1,10})", value or "")
        if match:
            kind = next((k for k, (path, _, _, prefix) in KINDS.items()
                         if path == match[1] and match[2].startswith(prefix)), None)
            if kind and (role is None or kind in backend.READ[role]):
                return value
        return "/"

    def login_page(request, error=None, next_path="", selected=""):
        identity = session(request)
        cookie = None
        if not identity:
            cookie = security.new_session("guest")
            identity = security.read_session(cookie)
        # Valget på loginsiden er kun en vejviser. Det giver aldrig adgang.
        guide = guided.PATHS.get(next_path)
        selected = selected if selected in security.ROLES else "indkoeb"
        if guide:
            selected = guided.STEPS[guide].role
        response = page(request, "login.html", 403 if error else 200, csrf=identity[1],
                        guide=guide, sequence=guided.ROUTE, position=guided.stage(guide) if guide else 0,
                        demo=local_demo(request), error=error, selected=selected, next_path=next_card(next_path))
        if cookie:
            set_cookie(response, cookie)
        return response

    def redirect(path):
        return RedirectResponse(path, status_code=303)

    @app.exception_handler(StarletteHTTPException)
    async def show_http_error(request, exc):
        if request.url.path.startswith(("/api/", "/metrics", "/health")):
            return await http_exception_handler(request, exc)
        message = "Siden findes ikke." if exc.detail == "Not Found" else str(exc.detail)
        return page(request, "error.html", exc.status_code, message=message)

    @app.exception_handler(backend.Problem)
    async def domain_error(request, exc):
        if request.url.path.startswith("/api/"):
            return JSONResponse({"detail": str(exc)}, status_code=exc.status)
        return page(request, "error.html", exc.status, message=str(exc))

    @app.get("/health", tags=["Drift"])
    def health():
        with app.state.db.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "ok"}

    @app.get("/metrics", include_in_schema=False, response_class=PlainTextResponse)
    def metrics(request: Request):
        token = os.environ.get("MBFOOD_METRICS_TOKEN", "")
        if not token or not secrets.compare_digest(request.headers.get("authorization", "").encode(),
                                                  ("Bearer " + token).encode()):
            raise HTTPException(403, "Målingerne er forbeholdt driftskontoen.")
        try:
            totals = backend.metrics(app.state.db)
            totals["database_up"] = 1
        except (DBAPIError, PoolTimeout):
            # Manglende kontakt er ikke det samme som et tomt lager.
            totals = {"database_up": 0}
        with lock:
            counts = dict(counters)
        lines = [f"mbfood_http_{k}_total {v}" for k, v in counts.items()]
        lines.extend(f"mbfood_{k} {int(v)}" for k, v in totals.items())
        return PlainTextResponse("\n".join(lines) + "\n")

    @app.get("/api/soeg", tags=["Kartotek"], summary="Find en kunde, vare eller handel")
    def api_search(q: str = "", role: str = Depends(api_role)):
        return backend.search(app.state.db, role, q)

    @app.get("/api/indkoebsforslag", tags=["Indkøb"], summary="Se forventet salg og indkøbsforslag",
             description="Kun for indkøberen. Prognosen bygger på 10 års simuleret salg. "
                         "MBflow tillader kun kød fra demoens godkendte halal-sortiment. "
                         "Brug product_id, year, month og quantity til at godkende et køb med buy. "
                         "Ved åbne indkøb i check_orders skal du først tjekke dem med leverandøren. "
                         "Send derefter check_reference som checked_orders, hvis et nyt køb stadig er nødvendigt.")
    def proposals(maaned: int = Query(12, ge=1, le=12, description="Måned i det aktuelle kalenderår"),
                  role: str = Depends(api_role)):
        return backend.purchase_plan(app.state.db, role, maaned)

    @app.get("/api/kort/{nummer}", tags=["Kartotek"], summary="Åbn et kort med historik og tilknyttede kort")
    def api_card(nummer: str, role: str = Depends(api_role),
                 before: int | None = Query(None, ge=1, le=2147483647,
                                            description="Brug værdien fra older til at hente de næste 20 opdateringer.")):
        return backend.detail(app.state.db, role, nummer, before=before)

    @app.post("/api/handlinger/{handling}", tags=["Arbejde"], summary="Udfør en handling med din rolle",
              description="Vælg en handling og eksemplet med samme navn. I en frisk demo kan du følge buy, "
                          "receive, place, sell, dispatch og pay. Brug de numre, MBflow viser. "
                          "Skift konto under Authorize til den medarbejder, som udfører næste trin. "
                          "Salg og Lageransvarlig kan sende et behov med request. Indkøber behandler "
                          "det med decide og kan godkende eller afvise forslag fra assistenten med buy. "
                          "Med note kan du skrive på et kort, som din rolle har adgang til.")
    def api_act(handling: ActionName, body: Annotated[ActionBody, Body(openapi_examples=examples)],
                role: str = Depends(api_role)):
        fields = body.fields.model_dump(exclude_none=True)
        fields["request_id"] = body.request_id
        return backend.act(app.state.db, role, handling, **fields)

    @app.get("/design", tags=["Design"], response_class=HTMLResponse,
             summary="Se designet fra login til betaling",
             description="[Åbn gennemgangen i browseren](/design). Seks sider med skærmbilleder fra MBflow "
                         "og vores valg for hver rolle. Viser kun øvedata og kræver ingen konto.")
    def design(request: Request, side: int = Query(1, ge=1, le=6, description="Login er side 1, Økonomi er side 6")):
        slides = ["login", *security.ROLES]
        return pages.TemplateResponse(request=request, name="design.html",
                                      context={"slide": slides[side - 1], "side": side, "slides": slides})

    @app.get("/login", include_in_schema=False)
    def login(request: Request):
        return login_page(request, next_path=request.query_params.get("next", ""),
                          selected=request.query_params.get("rolle", ""))

    @app.post("/login", include_in_schema=False)
    def sign_in(request: Request, role: str = Form(), csrf: str = Form(), password: str = Form(""),
                demo: str = Form(""), next_path: str = Form("")):
        verify_form(request, csrf)
        demo_login = demo == "1" and local_demo(request) and role in security.ROLES
        if not demo_login and not verify_login(request, role, password):
            return login_page(request, "Konto og adgangskode passer ikke sammen.", next_path, role)
        response = redirect(next_card(next_path, role))
        set_cookie(response, security.new_session(role))
        return response

    @app.post("/logud", include_in_schema=False)
    def logout(request: Request, csrf: str = Form()):
        verify_form(request, csrf)
        response = redirect("/login")
        response.delete_cookie(COOKIE)
        return response

    @app.get("/", include_in_schema=False)
    def home(request: Request, maaned: str = "12"):
        identity = session(request)
        if not identity or identity[0] == "guest":
            return redirect("/login")
        if identity[0] == "modtagelse":
            return page(request, "home.html", active="start", board=backend.receiving_board(app.state.db, identity[0]))
        data = backend.dashboard(app.state.db, identity[0], month=maaned)
        return page(request, "home.html", data=data, plan_month=data["plan"]["month"] if data["plan"] else None,
                    months=purchasing.MONTHS, years=purchasing.YEARS, active="start")

    @app.get("/Guide/{key}", include_in_schema=False)
    def guided_screen(request: Request, key: str):
        identity = session(request)
        if not identity or identity[0] == "guest":
            return redirect("/login?next=" + next_card(request.url.path))
        return page(request, "guided.html", **guided.screen(app.state.db, key, identity[0]))

    @app.post("/Guide/{key}", include_in_schema=False)
    async def guided_step(request: Request, key: str):
        submitted = await request.form(max_fields=8, max_files=0)
        fields = dict(submitted)
        role = verify_form(request, fields.pop("csrf", ""))
        step = guided.check(key, role)
        if not step.action:
            raise HTTPException(405, "Øvelsen er afsluttet.")
        if "locations" in fields:
            fields["locations"] = submitted.getlist("locations")
        if not guided.matches(step, fields):
            context = await run_in_threadpool(guided.screen, app.state.db, key, role, attempt=fields)
            return page(request, "guided.html", 422, **context)
        following = guided.ORDER[guided.ORDER.index(key) + 1]
        path = "/Guide/" + following
        if guided.STEPS[following].role == role:
            return redirect(path)
        response = redirect("/login?next=" + path)
        response.delete_cookie(COOKIE)
        return response

    @app.get("/Demo", include_in_schema=False)
    def start_exercise(request: Request):
        identity = session(request)
        if not identity or identity[0] == "guest":
            return redirect("/login?next=/Demo")
        from_c5 = identity[0] == "modtagelse" and request.query_params.get("c5") == "1"
        return page(request, "demo.html", **demo.exercise(app.state.db, identity[0], from_c5=from_c5))

    @app.post("/Demo/videre", include_in_schema=False)
    def handoff(request: Request, csrf: str = Form(), fra_c5: bool = Form(False)):
        current = verify_form(request, csrf)
        if current not in security.ROLES:
            raise HTTPException(403, "Log ind for at starte demoen.")
        # Afslut den gamle session i browseren, før den næste medarbejder logger ind.
        roles = list(security.ROLES)
        following = roles[(roles.index(current) + 1) % len(roles)]
        # Genskab samme øvekøb hos varemodtageren. Filen følger aldrig med til det nye login.
        start = "/Demo%3Fc5%3D1" if current == "indkoeb" and fra_c5 else "/Demo"
        response = redirect("/login?next=" + start + "&rolle=" + following)
        response.delete_cookie(COOKIE)
        return response

    @app.post("/Demo/{action}", include_in_schema=False)
    async def try_action(request: Request, action: str):
        identity = session(request)
        if not identity or identity[0] == "guest":
            return redirect("/login?next=/Demo")
        form = dict(await request.form(max_fields=8, max_files=0))
        verify_form(request, form.pop("csrf", ""))
        form.pop("request_id", None)
        from_c5 = identity[0] == "modtagelse" and form.pop("fra_c5", "") == "1"
        result = await run_in_threadpool(demo.exercise, app.state.db, identity[0], action, form, from_c5=from_c5)
        return page(request, "demo.html", 422 if result["error"] else 200, **result)

    def require_buyer(request):
        identity = session(request)
        if not identity or identity[0] != "indkoeb":
            raise HTTPException(403, "Kun indkøberen må læse C5-filer.")
        return identity[0]

    def c5_example(exercise):
        line = demo.C5_SAMPLE if exercise else backend.c5_sample(app.state.db)
        return c5.write([line]).encode()

    @app.get("/C5", include_in_schema=False)
    def import_page(request: Request, oevelse: bool = False):
        require_buyer(request)
        return page(request, "c5.html", active="c5", exercise=oevelse)

    @app.get("/C5/eksempel.csv", include_in_schema=False)
    def download_example(request: Request, oevelse: bool = False):
        require_buyer(request)
        return PlainTextResponse(c5_example(oevelse), media_type="text/csv",
                                 headers={"Content-Disposition": "attachment; filename=MBflow-c5.csv"})

    def check_orders(role, lines, exercise, expected_dates, checked):
        if exercise:
            if lines != [demo.C5_SAMPLE]:
                raise backend.Problem(422, "Brug øvelsens prøvefil med 200 kasser fiskefilet fra Nordhavn Fisk.")
            if expected_dates is not None:
                return demo.exercise(app.state.db, role, "buy", demo.TRADE["buy"], from_c5=True)
            with demo.practice_stock(app.state.db) as conn:
                return backend.c5_orders(conn, role, lines)
        with app.state.db.begin() as conn:
            return backend.c5_orders(conn, role, lines, save=expected_dates is not None,
                                     expected_dates=expected_dates, checked=checked)

    @app.post("/C5/vis", include_in_schema=False)
    @app.post("/C5/godkend", include_in_schema=False)
    async def import_orders(request: Request, oevelse: bool = False):
        role = require_buyer(request)
        save = request.url.path == "/C5/godkend"
        # Tillad også plads til formularen og den signerede forhåndsvisning.
        size = request.headers.get("content-length", "")
        if not size.isdecimal() or len(size) > 5 or int(size) > 32768:
            raise HTTPException(413, "Vælg en CSV-fil på højst 16 KB.")
        try:
            async with request.form(max_files=1, max_fields=4, max_part_size=32768) as form:
                csrf = form.get("csrf", "")
                verify_form(request, csrf)
                checked = form.get("checked_orders") == "1"
                expected_dates = None
                if save:
                    content, expected_dates = security.open_preview(str(form.get("visning", "")), csrf, oevelse)
                elif form.get("eksempel") == "1":
                    content = await run_in_threadpool(c5_example, oevelse)
                else:
                    file = form.get("fil")
                    if not isinstance(file, UploadFile) or not (file.filename or "").lower().endswith(".csv"):
                        raise ValueError("Vælg en CSV-fil eller brug prøvefilen.")
                    content = await file.read(c5.MAX_BYTES + 1)
            lines = c5.read(content)
            result = await run_in_threadpool(check_orders, role, lines, oevelse, expected_dates, checked)
        except ValueError as exc:
            return page(request, "c5.html", getattr(exc, "status", 422), active="c5", exercise=oevelse, error=str(exc))
        if oevelse and save:
            return page(request, "demo.html", **result)
        new_count = sum(not row["existing"] for row in result)
        return page(request, "c5.html", active="c5", exercise=oevelse, rows=result, saved=save,
                    new_count=new_count, preview=security.seal_preview(content, csrf, oevelse, backend.c5_dates(result)))

    @app.get("/Soeg", include_in_schema=False)
    def search(request: Request, q: str = ""):
        identity = session(request)
        if not identity or identity[0] == "guest":
            return redirect("/login")
        return page(request, "list.html", rows_list=backend.search(app.state.db, identity[0], q[:120]),
                    q=q[:120], active="search", kind=None)

    @app.post("/arbejde/{action}", include_in_schema=False)
    async def perform(request: Request, action: str):
        identity = session(request)
        if not identity or identity[0] == "guest":
            return redirect("/login")
        submitted = await request.form(max_fields=12 + pallets.MAX_PALLETS, max_files=0)
        form = dict(submitted)
        verify_form(request, form.pop("csrf", ""))
        if action == "sell":
            # Uden JavaScript sender kundekortet også de to felter til en forespørgsel.
            form.pop("needed_on", None)
            form.pop("comment", None)
        if action == "receive" and "pallet_sizes" in form:
            sizes = form.pop("pallet_sizes").strip()
            if sizes:
                if len(sizes) > 200 or not re.fullmatch(r"[0-9]{1,3}(?: *, *[0-9]{1,3})*", sizes):
                    raise HTTPException(422, "Skriv antallet på hver palle adskilt med komma, fx 10, 8.")
                form["pallet_sizes"] = [int(size) for size in sizes.split(",")]
        if action == "place" and "locations" in form:
            locations = submitted.getlist("locations")
            form["locations"] = [value or locations[0] for value in locations]
        result = await run_in_threadpool(backend.act, app.state.db, identity[0], action, **form)
        if action == "note":
            return redirect(result["path"] + "?gemt=note#historik")
        if action == "buy" and result["id"].startswith("I"):
            return redirect(result["path"] + "?gemt=1&maaned=" + str(int(form["month"])))
        return redirect(result["path"] + "?gemt=1")

    def kind_for(group):
        return next((k for k, (path, *_) in KINDS.items() if path == group), None)

    @app.get("/Forespoergsler", include_in_schema=False)
    def requests_page(request: Request, maaned: int = Query(12, ge=1, le=12)):
        identity = session(request)
        if not identity or identity[0] == "guest":
            return redirect("/login?next=/Forespoergsler")
        role = identity[0]
        if "behov" not in backend.READ[role]:
            raise HTTPException(403, "Din rolle har ikke adgang til forespørgsler.")
        data = backend.dashboard(app.state.db, role, month=maaned, review=True)
        return page(request, "requests.html", data=data, active="behov", months=purchasing.MONTHS,
                    plan_month=maaned if role == "indkoeb" else None)

    @app.get("/{group}/{nummer}", include_in_schema=False)
    def card(request: Request, group: str, nummer: str, gemt: str = "",
             maaned: int | None = Query(None, ge=1, le=12),
             before: int | None = Query(None, ge=1, le=2147483647)):
        identity = session(request)
        if not identity or identity[0] == "guest":
            return redirect("/login?next=" + next_card(request.url.path))
        kind = kind_for(group)
        if not kind or not nummer.startswith(KINDS[kind][3]):
            raise HTTPException(404, "Adressen findes ikke.")
        item = backend.detail(app.state.db, identity[0], nummer, before=before)
        return page(request, "detail.html", item=item, active=kind, saved=gemt == "1",
                    plan_month=maaned, months=purchasing.MONTHS,
                    note_saved=gemt == "note", earlier=before is not None,
                    data=backend.dashboard(app.state.db, identity[0]))

    @app.get("/{group}", include_in_schema=False)
    def collection(request: Request, group: str):
        identity = session(request)
        if not identity or identity[0] == "guest":
            return redirect("/login")
        data = backend.dashboard(app.state.db, identity[0])
        kind = kind_for(group)
        if not kind:
            raise HTTPException(404, "Adressen findes ikke.")
        if kind not in data["lists"]:
            raise HTTPException(403, "Kontoen har ikke adgang til denne del af kartoteket.")
        return page(request, "list.html", rows_list=data["lists"][kind], active=kind, kind=kind, data=data)

    return app


app = create_app()
