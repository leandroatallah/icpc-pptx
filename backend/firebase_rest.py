"""Firestore REST adapter (Web API key + email/password).

Why: the sync endpoints need server-side Firebase access. firebase-admin needs
Application Default Credentials (a service-account key), which the project
deliberately avoids (see seed_firestore_rest.py). When backend/.env provides
FIREBASE_API_KEY / FIREBASE_PROJECT_ID / FIREBASE_EMAIL / FIREBASE_PASSWORD,
`configured()` is true and songs_store/texts_store use this REST path instead:

  - validate the caller's idToken via identitytoolkit accounts:lookup
  - read/write Firestore via the REST API signed in as the team account

Stdlib only (urllib). `load_env()` reads backend/.env without overriding
 variables already present in the environment; tests set ICPC_SKIP_DOTENV=1.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

_ENV_LOADED = False
_TRANSIENT_ATTEMPTS = 3
_TRANSIENT_BACKOFF_SECONDS = 0.5
_TOKEN_TTL_SECONDS = 3000  # idTokens last ~1h; refresh comfortably before
_SERVER_TOKEN: dict[str, object] = {"value": "", "expires_at": 0.0}

_CREDENTIAL_KEYS = (
    "FIREBASE_API_KEY",
    "FIREBASE_PROJECT_ID",
    "FIREBASE_EMAIL",
    "FIREBASE_PASSWORD",
)


def load_env(path: Path | None = None) -> None:
    """Load backend/.env into os.environ (never overriding existing vars)."""
    global _ENV_LOADED
    if _ENV_LOADED:
        return
    _ENV_LOADED = True
    if os.environ.get("ICPC_SKIP_DOTENV") == "1":
        return
    env_file = path or (Path(__file__).resolve().parent / ".env")
    if not env_file.exists():
        return
    for raw in env_file.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def configured() -> bool:
    """True when the REST path is fully available and no emulator is in use."""
    if os.environ.get("FIRESTORE_EMULATOR_HOST"):
        return False  # emulator dev keeps the firebase-admin path
    load_env()
    return all(os.environ.get(k) for k in _CREDENTIAL_KEYS)


def _request_once(url: str, method: str = "GET", payload: dict | None = None, token: str = "") -> dict:
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        url, data=data, method=method, headers={"Content-Type": "application/json"}
    )
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=20) as res:
        return json.load(res)


def _request(url: str, method: str = "GET", payload: dict | None = None, token: str = "") -> dict:
    """`_request_once` with a short retry for transient network/DNS failures."""
    last: Exception | None = None
    for attempt in range(_TRANSIENT_ATTEMPTS):
        try:
            return _request_once(url, method=method, payload=payload, token=token)
        except urllib.error.HTTPError:
            raise  # a real HTTP status (401/403/404...) is not transient
        except urllib.error.URLError as exc:
            last = exc
            if attempt + 1 < _TRANSIENT_ATTEMPTS:
                time.sleep(_TRANSIENT_BACKOFF_SECONDS * (attempt + 1))
    raise last  # type: ignore[misc]


# ---- Auth ----

def sign_in_email_password() -> str:
    load_env()
    key = os.environ.get("FIREBASE_API_KEY", "")
    email = os.environ.get("FIREBASE_EMAIL", "")
    password = os.environ.get("FIREBASE_PASSWORD", "")
    if not (key and email and password):
        raise RuntimeError("Faltam FIREBASE_API_KEY/FIREBASE_EMAIL/FIREBASE_PASSWORD")
    out = _request(
        f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={key}",
        method="POST",
        payload={"email": email, "password": password, "returnSecureToken": True},
    )
    return str(out["idToken"])


def server_token() -> str:
    """Signed-in team-account idToken, cached for the process lifetime."""
    load_env()
    now = time.time()
    if _SERVER_TOKEN["value"] and float(_SERVER_TOKEN["expires_at"]) > now:
        return str(_SERVER_TOKEN["value"])
    token = sign_in_email_password()
    _SERVER_TOKEN["value"] = token
    _SERVER_TOKEN["expires_at"] = now + _TOKEN_TTL_SECONDS
    return token


def verify_id_token(id_token: str) -> dict:
    """Validate a caller idToken without a service account.

    Raises RuntimeError for server misconfiguration (-> 503) and ValueError for
    a token the caller presented that Firebase rejects (-> 401).
    """
    load_env()
    key = os.environ.get("FIREBASE_API_KEY", "")
    if not key:
        raise RuntimeError("Falta FIREBASE_API_KEY para validar o login")
    try:
        out = _request(
            f"https://identitytoolkit.googleapis.com/v1/accounts:lookup?key={key}",
            method="POST",
            payload={"idToken": id_token},
        )
    except urllib.error.HTTPError as exc:
        # Firebase rejected the token itself -> the caller's session is invalid.
        detail = exc.read().decode("utf-8", "ignore")[:200]
        raise ValueError(f"Token inválido: {detail}") from exc
    except urllib.error.URLError as exc:
        # Network/DNS failure: a server-side problem. Raising here must NOT
        # look like an invalid session, or the app signs the user out.
        raise RuntimeError(f"Firebase inacessível: {exc}") from exc
    users = out.get("users") or []
    if not users:
        raise ValueError("Token inválido: sessão não encontrada")
    user = users[0]
    return {"email": user.get("email", ""), "uid": user.get("localId", "")}


# ---- Firestore ----

def _documents_base() -> str:
    load_env()
    project = os.environ.get("FIREBASE_PROJECT_ID", "")
    if not project:
        raise RuntimeError("Falta FIREBASE_PROJECT_ID")
    return f"https://firestore.googleapis.com/v1/projects/{project}/databases/(default)/documents"


def decode_fields(fields: dict | None) -> dict[str, str]:
    """Firestore REST typed fields -> flat {name: string} map."""
    out: dict[str, str] = {}
    for name, value in (fields or {}).items():
        if "stringValue" in value:
            out[name] = str(value["stringValue"])
        elif "integerValue" in value:
            out[name] = str(value["integerValue"])
        elif "booleanValue" in value:
            out[name] = str(value["booleanValue"])
    return out


def encode_fields(values: dict[str, str]) -> dict:
    return {name: {"stringValue": str(value)} for name, value in values.items()}


def list_documents(collection: str) -> list[tuple[str, dict[str, str]]]:
    """Return [(doc_id, decoded_fields)] for every doc in the collection."""
    base = _documents_base()
    token = server_token()
    out: list[tuple[str, dict[str, str]]] = []
    page = ""
    while True:
        url = f"{base}/{collection}?pageSize=300"
        if page:
            url += f"&pageToken={page}"
        res = _request(url, token=token)
        for doc in res.get("documents", []):
            doc_id = doc.get("name", "").split("/")[-1]
            out.append((doc_id, decode_fields(doc.get("fields"))))
        page = res.get("nextPageToken", "")
        if not page:
            break
    return out


def set_document(collection: str, doc_id: str, values: dict[str, str]) -> None:
    base = _documents_base()
    token = server_token()
    _request(
        f"{base}/{collection}/{doc_id}",
        method="PATCH",
        payload={"fields": encode_fields(values)},
        token=token,
    )
