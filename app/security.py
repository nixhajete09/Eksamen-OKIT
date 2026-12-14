"""De fem lokale prøvekonti og deres tidsbegrænsede login."""
import base64
import hashlib
import hmac
import os
import secrets
import time

ROLES = {
    "indkoeb": "Indkøber",
    "modtagelse": "Varemodtager",
    "lager": "Lageransvarlig",
    "salg": "Salg",
    "oekonomi": "Økonomi",
}
SESSION_SECONDS = 8 * 60 * 60


def authenticate(role: str, password: str) -> bool:
    if role not in ROLES or not isinstance(password, str):
        return False
    expected = os.environ.get(f"MBFOOD_PASSWORD_{role.upper()}", "")
    return bool(expected) and hmac.compare_digest(password.encode(), expected.encode())


def _signature(body: str) -> str:
    key = os.environ.get("MBFOOD_SESSION_KEY", "")
    if len(key) < 32:
        raise RuntimeError("Start løsningen med en MBFOOD_SESSION_KEY på mindst 32 tegn.")
    return hmac.new(key.encode(), body.encode("ascii"), hashlib.sha256).hexdigest()


def seal_preview(content: bytes, csrf: str, exercise: bool, dates: str) -> str:
    """Bind de viste C5-linjer til samme login og samme lager uden at gemme filen."""
    data = base64.urlsafe_b64encode(content).decode("ascii")
    body = f"{data}.{dates}"
    return body + "." + _signature(f"c5.{csrf}.{exercise}.{body}")


def open_preview(value: str, csrf: str, exercise: bool) -> tuple[bytes, str]:
    body, _, signature = value.rpartition(".")
    if not value.isascii() or not hmac.compare_digest(signature, _signature(f"c5.{csrf}.{exercise}.{body}")):
        raise ValueError("Vis filen igen, før du godkender den.")
    data, _, dates = body.partition(".")
    return base64.urlsafe_b64decode(data), dates


def new_session(role: str) -> str:
    if role not in ROLES and role != "guest":
        raise ValueError("Ukendt rolle.")
    csrf = secrets.token_urlsafe(32)
    body = f"{role}.{int(time.time()) + SESSION_SECONDS}.{csrf}"
    return body + "." + _signature(body)


def read_session(cookie: str | None) -> tuple[str, str] | None:
    if not isinstance(cookie, str) or len(cookie) > 250 or not cookie.isascii():
        return None
    parts = cookie.split(".")
    if len(parts) != 4:
        return None
    role, expiry, csrf, signature = parts
    if role not in ROLES and role != "guest":
        return None
    if not hmac.compare_digest(signature, _signature(".".join(parts[:3]))):
        return None
    if not expiry.isdecimal() or int(expiry) <= int(time.time()) or len(csrf) != 43:
        return None
    return role, csrf


def valid_csrf(session: tuple[str, str] | None, token: str | None) -> bool:
    return bool(session and isinstance(token, str)
                and hmac.compare_digest(session[1].encode(), token.encode()))
