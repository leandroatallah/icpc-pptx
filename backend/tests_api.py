"""API smoke tests: health, catalog, generate, auth gate, traversal, PDF flag.

Run from repo root: python backend/tests_api.py
Uses FastAPI TestClient (httpx). Never reads backend/.env or real Firebase creds.
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ["ICPC_SKIP_DOTENV"] = "1"
for _key in (
    "FIREBASE_API_KEY",
    "FIREBASE_PROJECT_ID",
    "FIREBASE_EMAIL",
    "FIREBASE_PASSWORD",
    "GOOGLE_APPLICATION_CREDENTIALS",
    "FIRESTORE_EMULATOR_HOST",
):
    os.environ.pop(_key, None)

from fastapi.testclient import TestClient  # noqa: E402

from api import app  # noqa: E402

TEMPLATE = "data/ICPC_Culto_Dominical_Template.pptx"
PAYLOAD = {
    "files": {"template": TEMPLATE},
    "data": {
        "title": "Teste API",
        "program": [{"type": "text", "title": "Oi", "body": "Corpo"}],
    },
}


class ApiSmokeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_health(self):
        res = self.client.get("/health")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), {"ok": True})

    def test_config_reports_pdf_flag(self):
        with patch.dict(os.environ, {"ICPC_ENABLE_PDF": "0"}):
            res = self.client.get("/api/config")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), {"pdfEnabled": False})
        with patch.dict(os.environ, {"ICPC_ENABLE_PDF": "1"}):
            res = self.client.get("/api/config")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), {"pdfEnabled": True})

    def test_catalog(self):
        res = self.client.get("/api/catalog")
        self.assertEqual(res.status_code, 200)
        ids = {item["id"] for item in res.json()}
        self.assertGreaterEqual(len(ids), 60)
        self.assertIn("A23", ids)
        self.assertIn("C3", ids)

    def test_generate_without_auth_when_disabled(self):
        with patch.dict(os.environ, {"ICPC_REQUIRE_AUTH": "0"}):
            res = self.client.post("/api/generate", json=PAYLOAD)
        self.assertEqual(res.status_code, 200)
        self.assertIn("presentationml", res.headers["content-type"])
        self.assertEqual(res.headers["X-ICPC-Slides"], "2")
        self.assertEqual(res.headers["X-ICPC-Warnings"], "[]")
        self.assertTrue(res.content.startswith(b"PK"))

    def test_generate_requires_auth(self):
        with patch.dict(os.environ, {"ICPC_REQUIRE_AUTH": "1"}):
            res = self.client.post("/api/generate", json=PAYLOAD)
        self.assertEqual(res.status_code, 401)

    def test_generate_accepts_any_valid_account(self):
        env = {"ICPC_REQUIRE_AUTH": "1"}
        with patch.dict(os.environ, env), patch(
            "songs_store.verify_id_token",
            return_value={"email": "anyone@example.com", "uid": "u1"},
        ):
            res = self.client.post(
                "/api/generate", json=PAYLOAD, headers={"Authorization": "Bearer token"}
            )
        self.assertEqual(res.status_code, 200)

    def test_generate_rejects_invalid_token(self):
        env = {"ICPC_REQUIRE_AUTH": "1"}
        with patch.dict(os.environ, env), patch(
            "songs_store.verify_id_token",
            side_effect=ValueError("bad token"),
        ):
            res = self.client.post(
                "/api/generate", json=PAYLOAD, headers={"Authorization": "Bearer token"}
            )
        self.assertEqual(res.status_code, 401)

    def test_generate_rejects_request_template(self):
        payload = {**PAYLOAD, "files": {"template": "../../etc/passwd"}}
        with patch.dict(os.environ, {"ICPC_REQUIRE_AUTH": "0"}):
            res = self.client.post("/api/generate", json=payload)
        self.assertEqual(res.status_code, 422)
        self.assertIn("files.template", res.json()["detail"])

    def test_pdf_extract_disabled(self):
        with patch.dict(os.environ, {"ICPC_ENABLE_PDF": "0"}):
            res = self.client.post(
                "/api/pdf-extract", files={"file": ("a.pdf", b"%PDF-1.4", "application/pdf")}
            )
        self.assertEqual(res.status_code, 503)

    def test_pdf_extract_requires_auth_when_enabled(self):
        with patch.dict(os.environ, {"ICPC_ENABLE_PDF": "1", "ICPC_REQUIRE_AUTH": "1"}):
            res = self.client.post(
                "/api/pdf-extract", files={"file": ("a.pdf", b"%PDF-1.4", "application/pdf")}
            )
        self.assertEqual(res.status_code, 401)


if __name__ == "__main__":
    unittest.main(verbosity=2)
