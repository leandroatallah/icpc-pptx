"""Backend smoke tests (stdlib only). Run: python backend/tests_smoke.py (from repo root)."""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from argparse import Namespace  # noqa: E402

from pptx import Presentation  # noqa: E402

from model.input import Input, slugify  # noqa: E402
from engine.presentation_engine import PresentationEngine  # noqa: E402
from songs_store import SongText, get_song, init_db, list_songs, upsert_local  # noqa: E402


class CatalogTest(unittest.TestCase):
    """Song backup contract: data/songs.json is the offline source of truth."""

    @classmethod
    def setUpClass(cls):
        import json

        backup = ROOT / "data" / "songs.json"
        cls.entries = json.loads(backup.read_text(encoding="utf-8"))
        cls.by_code = {
            str(e.get("code", e.get("id", ""))).strip().upper(): e for e in cls.entries
        }

    def test_counts(self):
        total = len(self.entries)
        adult = sum(1 for e in self.entries if not e.get("is_child", e.get("isKids", False)))
        child = total - adult
        self.assertGreaterEqual(total, 60)
        self.assertGreater(adult, 0)
        self.assertGreater(child, 0)

    def test_known_songs_resolvable(self):
        self.assertTrue(str(self.by_code["A23"].get("title", "")).strip())
        self.assertTrue(str(self.by_code["C3"].get("title", "")).strip())
        self.assertTrue(str(self.by_code["A23"].get("lyrics_text", "")).strip())

    def test_last_song_present(self):
        self.assertIn("C9", self.by_code)
        self.assertTrue(str(self.by_code["C9"].get("title", "")).strip())


def _program_data(*blocks, title="18º Domingo após o Pentecoste"):
    return {"title": title, "program": list(blocks)}


class InputProgramTest(unittest.TestCase):
    def test_title_passthrough_and_slug_filename(self):
        data = Input.from_dict(_program_data({"type": "reading", "reference": "Rm 8:28-30"}))
        self.assertEqual(data.title, "18º Domingo após o Pentecoste")
        self.assertEqual(data.output_file, "ICPC_18_Domingo_apos_o_Pentecoste.pptx")
        self.assertEqual(len(data.program), 1)

    def test_slug_fallback(self):
        self.assertEqual(slugify(""), "Culto")
        data = Input.from_dict({"title": "", "program": []})
        self.assertEqual(data.output_file, "ICPC_Culto.pptx")

    def test_song_codes(self):
        data = Input.from_dict(
            _program_data(
                {"type": "song", "songId": 23, "isKids": False},
                {"type": "song", "songId": "C3", "isKids": True},
                {"type": "song", "songId": None, "isKids": False,
                 "customTitle": "Livre", "paragraphs": ["a", "b"]},
            )
        )
        self.assertEqual(data.program[0].catalog_code(), "A23")
        self.assertEqual(data.program[1].catalog_code(), "C3")
        self.assertTrue(data.program[2].is_blank_song)

    def test_supper_is_block_only(self):
        data = Input.from_dict(_program_data({"type": "supper", "notes": "Ceia"}))
        self.assertEqual(data.program[0].type, "supper")
        self.assertEqual(data.program[0].notes, "Ceia")
        self.assertFalse(hasattr(data, "supper"))

    def test_rejects_legacy_shape(self):
        with self.assertRaises(ValueError):
            Input.from_dict({"week": 18, "music": [1], "child_music": []})

    def test_rejects_unknown_block(self):
        with self.assertRaises(ValueError):
            Input.from_dict(_program_data({"type": "video", "src": "x"}))


class GenerationTest(unittest.TestCase):
    def test_program_order_generation(self):
        data = Input.from_dict(
            _program_data(
                {"type": "song", "songId": 23, "isKids": False},
                {"type": "reading", "reference": "Rm 8:28-30"},
                {"type": "title", "title": "ORAÇÃO COM AS CRIANÇAS", "subtitle": "até 9 anos"},
                {"type": "text", "title": "Oração", "body": "Oração de Adoração"},
                {"type": "song", "songId": None, "isKids": False,
                 "customTitle": "Livre", "paragraphs": ["verso um", "verso dois"]},
                {"type": "supper", "notes": "Celebração da Ceia"},
            )
        )
        args = Namespace(
            template=str(ROOT / "data" / "ICPC_Culto_Dominical_Template.pptx"),
            bible=str(ROOT / "data" / "acf.json"),
        )
        prev_cwd = os.getcwd()
        with tempfile.TemporaryDirectory(prefix="icpc-smoke-") as tmp:
            os.chdir(tmp)
            try:
                warnings = PresentationEngine(args).generate(data)
                produced = Path(tmp) / data.output_file
                self.assertTrue(produced.exists())
                prs = Presentation(str(produced))
                self.assertGreater(len(prs.slides), 6)
                remnants = []
                for slide in prs.slides:
                    for shape in slide.shapes:
                        if hasattr(shape, "text") and shape.text:
                            if "<$week>" in shape.text or "<read" in shape.text:
                                remnants.append(shape.text)
                self.assertEqual(remnants, [])
                self.assertIsInstance(warnings, list)
            finally:
                os.chdir(prev_cwd)


class SongsStoreTest(unittest.TestCase):
    def test_upsert_list_search_accent_insensitive(self):
        with tempfile.TemporaryDirectory(prefix="icpc-songs-") as tmp:
            db = Path(tmp) / "songs.db"
            upsert_local(
                SongText(code="A99", title="Três Coisas", lyrics_text="verso um\n\nverso dois"),
                path=db,
            )
            self.assertEqual(get_song("a99", path=db).title, "Três Coisas")
            # "tres" matches "Três" via fold column.
            self.assertEqual(len(list_songs("tres", path=db)), 1)
            self.assertEqual(len(list_songs("inexistente", path=db)), 0)

    def test_engine_reads_text_store(self):
        with tempfile.TemporaryDirectory(prefix="icpc-eng-") as tmp:
            db = Path(tmp) / "songs.db"
            init_db(db)
            upsert_local(
                SongText(code="A23", title="Título Texto", lyrics_text="p1\n\np2"),
                path=db,
            )
            os.environ["ICPC_SONGS_DB"] = str(db)
            try:
                data = Input.from_dict(
                    _program_data({"type": "song", "songId": 23, "isKids": False})
                )
                args = Namespace(
                    template=str(ROOT / "data" / "ICPC_Culto_Dominical_Template.pptx"),
                    bible=str(ROOT / "data" / "acf.json"),
                )
                prev_cwd = os.getcwd()
                with tempfile.TemporaryDirectory(prefix="icpc-smoke-") as out:
                    os.chdir(out)
                    try:
                        warnings = PresentationEngine(args).generate(data)
                        produced = Path(out) / data.output_file
                        self.assertTrue(produced.exists())
                        prs = Presentation(str(produced))
                        texts = []
                        for slide in prs.slides:
                            for shape in slide.shapes:
                                if hasattr(shape, "text") and shape.text:
                                    texts.append(shape.text)
                        blob = "\n".join(texts)
                        self.assertIn("Título Texto", blob)
                        self.assertIn("p1", blob)
                        self.assertIsInstance(warnings, list)
                    finally:
                        os.chdir(prev_cwd)
            finally:
                os.environ.pop("ICPC_SONGS_DB", None)

    def test_empty_lyrics_warns_and_keeps_title_slide(self):
        with tempfile.TemporaryDirectory(prefix="icpc-eng-") as tmp:
            db = Path(tmp) / "songs.db"
            init_db(db)
            upsert_local(SongText(code="C10", title="Quem fez?", lyrics_text=""), path=db)
            os.environ["ICPC_SONGS_DB"] = str(db)
            try:
                data = Input.from_dict(
                    _program_data({"type": "song", "songId": "C10", "isKids": True})
                )
                args = Namespace(
                    template=str(ROOT / "data" / "ICPC_Culto_Dominical_Template.pptx"),
                    bible=str(ROOT / "data" / "acf.json"),
                )
                prev_cwd = os.getcwd()
                with tempfile.TemporaryDirectory(prefix="icpc-smoke-") as out:
                    os.chdir(out)
                    try:
                        warnings = PresentationEngine(args).generate(data)
                        self.assertTrue(any("Quem fez?" in w for w in warnings))
                        self.assertFalse(any("C10" in w for w in warnings))
                        prs = Presentation(str(Path(out) / data.output_file))
                        blob = "\n".join(
                            shape.text
                            for slide in prs.slides
                            for shape in slide.shapes
                            if hasattr(shape, "text") and shape.text
                        )
                        self.assertIn("Quem fez?", blob)
                    finally:
                        os.chdir(prev_cwd)
            finally:
                os.environ.pop("ICPC_SONGS_DB", None)

    def test_unknown_code_raises(self):
        with tempfile.TemporaryDirectory(prefix="icpc-eng-") as tmp:
            db = Path(tmp) / "songs.db"
            init_db(db)
            os.environ["ICPC_SONGS_DB"] = str(db)
            try:
                data = Input.from_dict(
                    _program_data({"type": "song", "songId": "A999", "isKids": False})
                )
                args = Namespace(
                    template=str(ROOT / "data" / "ICPC_Culto_Dominical_Template.pptx"),
                    bible=str(ROOT / "data" / "acf.json"),
                )
                prev_cwd = os.getcwd()
                with tempfile.TemporaryDirectory(prefix="icpc-smoke-") as out:
                    os.chdir(out)
                    try:
                        with self.assertRaises(KeyError):
                            PresentationEngine(args).generate(data)
                    finally:
                        os.chdir(prev_cwd)
            finally:
                os.environ.pop("ICPC_SONGS_DB", None)


class SongsJsonBackupTest(unittest.TestCase):
    def test_export_import_roundtrip(self):
        import json

        from songs_store import export_to_json, import_from_json

        with tempfile.TemporaryDirectory(prefix="icpc-json-") as tmp:
            db = Path(tmp) / "songs.db"
            upsert_local(
                SongText(code="A99", title="Três Coisas", lyrics_text="verso um\n\nverso dois"),
                path=db,
            )
            backup = Path(tmp) / "songs.json"
            self.assertEqual(export_to_json(backup=backup, path=db), 1)
            entries = json.loads(backup.read_text(encoding="utf-8"))
            self.assertEqual(entries[0]["code"], "A99")
            db2 = Path(tmp) / "reseed.db"
            self.assertEqual(import_from_json(backup=backup, path=db2), 1)
            self.assertEqual(get_song("a99", path=db2).title, "Três Coisas")

    def test_legacy_mock_shape_imports(self):
        import json

        from songs_store import import_from_json

        with tempfile.TemporaryDirectory(prefix="icpc-json-") as tmp:
            backup = Path(tmp) / "legacy.json"
            backup.write_text(
                json.dumps([{"id": 23, "title": "Legado"}]), encoding="utf-8"
            )
            db = Path(tmp) / "songs.db"
            self.assertEqual(import_from_json(backup=backup, path=db), 1)
            self.assertEqual(get_song("A23", path=db).title, "Legado")

    def test_custom_path_never_autoseeds(self):
        # Isolated fixtures stay empty even when a JSON backup exists.
        import json

        with tempfile.TemporaryDirectory(prefix="icpc-json-") as tmp:
            backup = Path(tmp) / "songs.json"
            backup.write_text(
                json.dumps([{"code": "A1", "title": "Um", "lyrics_text": "x"}]),
                encoding="utf-8",
            )
            os.environ["ICPC_SONGS_JSON"] = str(backup)
            try:
                db = Path(tmp) / "isolated.db"
                self.assertIsNone(get_song("A1", path=db))
                self.assertEqual(list_songs(path=db), [])
            finally:
                os.environ.pop("ICPC_SONGS_JSON", None)


class AuthStatusTest(unittest.TestCase):
    def test_missing_token_is_401(self):
        if os.environ.get("FIRESTORE_EMULATOR_HOST") or os.environ.get("ICPC_REQUIRE_AUTH") == "0":
            self.skipTest("auth not required in this env")
        from fastapi import HTTPException  # noqa: E402

        from api import sync_songs  # noqa: E402

        with self.assertRaises(HTTPException) as ctx:
            sync_songs(authorization=None)
        self.assertEqual(ctx.exception.status_code, 401)

    def test_server_misconfig_is_503_not_401(self):
        from fastapi import HTTPException  # noqa: E402

        from api import sync_songs  # noqa: E402
        from songs_store import _firestore_client  # noqa: E402

        try:
            _firestore_client()
        except Exception:
            server_broken = True
        else:
            server_broken = False
        if not server_broken:
            self.skipTest("backend has firebase credentials")
            return
        with self.assertRaises(HTTPException) as ctx:
            sync_songs(authorization="Bearer fake-token")
        self.assertEqual(ctx.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main(verbosity=2)
