"""Contract test: shared/schema.json vs buildConfig() output and config.json.

Run from repo root: python backend/tests_contract.py
"""
from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = json.loads((ROOT / "shared" / "schema.json").read_text(encoding="utf-8"))
TEMPLATE = "data/ICPC_Culto_Dominical_Template.pptx"


def _build_config_output() -> dict:
    """Shape emitted by frontend/src/lib/buildConfig.ts (all block variants)."""
    return {
        "files": {"template": TEMPLATE},
        "data": {
            "title": "18º Domingo após o Pentecoste",
            "program": [
                {"type": "song", "songId": 23},
                {"type": "song", "songId": "C3", "paragraphs": ["verso"]},
                {
                    "type": "song",
                    "songId": None,
                    "customTitle": "Livre",
                    "paragraphs": ["um", "dois"],
                },
                {"type": "reading", "reference": "Rm 8:28-30"},
                {"type": "text", "subtitle": "até 9 anos", "title": "Oração", "body": "Corpo"},
                {"type": "text", "body": "Só corpo"},
                {"type": "supper"},
                {"type": "supper", "notes": "Celebração da Ceia"},
            ],
        },
    }


class ContractTest(unittest.TestCase):
    def _validate(self, payload: dict) -> None:
        from jsonschema import validate

        validate(instance=payload, schema=SCHEMA)

    def test_schema_files_only_template(self):
        files = SCHEMA["properties"]["files"]
        self.assertEqual(files["required"], ["template"])
        self.assertEqual(set(files["properties"]), {"template"})

    def test_build_config_output_matches_schema(self):
        self._validate(_build_config_output())

    def test_config_json_matches_schema(self):
        self._validate(json.loads((ROOT / "config.json").read_text(encoding="utf-8")))

    def test_frontend_files_constant_has_no_songs_key(self):
        source = (ROOT / "frontend" / "src" / "lib" / "buildConfig.ts").read_text(
            encoding="utf-8"
        )
        block = re.search(r"FILES\s*=\s*\{(.*?)\}", source, re.S)
        self.assertIsNotNone(block)
        self.assertIn("template", block.group(1))
        self.assertNotIn("songs", block.group(1))

    def test_backend_accepts_canonical_program(self):
        import os
        import sys

        backend = str(ROOT / "backend")
        if backend not in sys.path:
            sys.path.insert(0, backend)
        os.environ["ICPC_SKIP_DOTENV"] = "1"
        from model.input import Input

        data = Input.from_dict(_build_config_output()["data"])
        self.assertEqual(len(data.program), 8)


if __name__ == "__main__":
    unittest.main(verbosity=2)
