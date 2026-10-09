"""Push SQLite songs to Firestore via REST + email/senha (sem service account).

Requer no console Firebase:
  1. Firestore Database criado (modo produção).
  2. Rules de firestore.rules aplicadas (write exige request.auth != null).
  3. Usuário equipe criado em Auth (email/senha).

Uso (da raiz do repo):
  FIREBASE_API_KEY=... FIREBASE_PROJECT_ID=meuapp-8bf8d \\
    FIREBASE_EMAIL=equipe@... FIREBASE_PASSWORD=... \\
    backend/.venv/bin/python backend/seed_firestore_rest.py [--dry-run]

Stdlib only (urllib). Escreve 69 docs em songs/{CODE}.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.request
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from songs_store import list_songs  # noqa: E402


def _post(url: str, payload: dict, token: str = "") -> dict:
    data = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, method="POST", headers={"Content-Type": "application/json"})
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req) as res:
        return json.load(res)


def _patch(url: str, payload: dict, token: str) -> dict:
    data = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, method="PATCH", headers={"Content-Type": "application/json"})
    req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req) as res:
        return json.load(res)


def sign_in(api_key: str, email: str, password: str) -> str:
    url = f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={api_key}"
    out = _post(url, {"email": email, "password": password, "returnSecureToken": True})
    return out["idToken"]


def doc_fields(code: str, title: str, lyrics: str, is_child: bool) -> dict:
    return {
        "fields": {
            "code": {"stringValue": code},
            "title": {"stringValue": title},
            "lyrics_text": {"stringValue": lyrics},
            "is_child": {"booleanValue": is_child},
            "updated_by": {"stringValue": "seed"},
        }
    }


def main() -> None:
    dry = "--dry-run" in sys.argv
    api_key = os.environ.get("FIREBASE_API_KEY", "")
    project = os.environ.get("FIREBASE_PROJECT_ID", "")
    email = os.environ.get("FIREBASE_EMAIL", "")
    password = os.environ.get("FIREBASE_PASSWORD", "")
    if not all([api_key, project, email, password]):
        print("Faltam env: FIREBASE_API_KEY, FIREBASE_PROJECT_ID, FIREBASE_EMAIL, FIREBASE_PASSWORD")
        raise SystemExit(2)
    songs = [s for s in list_songs(limit=1000) if s.title]
    print(f"SQLite: {len(songs)} songs com título")
    if dry:
        for s in songs[:5]:
            print(f"  {s.code} | {s.title} | {len(s.paragraphs)} parágrafos")
        print("  ... (dry-run, nada enviado)")
        return
    token = sign_in(api_key, email, password)
    print("Login OK")
    base = f"https://firestore.googleapis.com/v1/projects/{project}/databases/(default)/documents/songs"
    ok, fail = 0, []
    for s in songs:
        url = f"{base}/{s.code}"
        try:
            _patch(url, doc_fields(s.code, s.title, s.lyrics_text, s.is_child), token)
            ok += 1
        except Exception as exc:  # noqa: BLE001
            fail.append(f"{s.code}: {exc}")
    print(f"Firestore: {ok} docs escritos, {len(fail)} falhas")
    for f in fail[:10]:
        print("  FALHA", f)
    if fail:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
