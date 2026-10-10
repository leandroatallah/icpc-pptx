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

    def test_legacy_title_block_migrates_to_text(self):
        data = Input.from_dict(
            _program_data({"type": "title", "title": "ORAÇÃO", "subtitle": "até 9 anos"})
        )
        self.assertEqual(data.program[0].type, "text")
        self.assertEqual(data.program[0].title, "ORAÇÃO")
        self.assertEqual(data.program[0].subtitle, "até 9 anos")

    def test_rejects_unknown_block(self):
        with self.assertRaises(ValueError):
            Input.from_dict(_program_data({"type": "video", "src": "x"}))


class GenerationTest(unittest.TestCase):
    def test_program_order_generation(self):
        data = Input.from_dict(
            _program_data(
                {"type": "song", "songId": 23, "isKids": False},
                {"type": "reading", "reference": "Rm 8:28-30"},
                {"type": "text", "title": "ORAÇÃO COM AS CRIANÇAS", "subtitle": "até 9 anos", "body": ""},
                {"type": "text", "title": "Oração", "subtitle": "Salmo 95", "body": "Oração de Adoração"},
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
                            if "<$title>" in shape.text or "<$body>" in shape.text:
                                remnants.append(shape.text)
                            if "<$subtitle>" in shape.text or "<$text>" in shape.text:
                                remnants.append(shape.text)
                self.assertEqual(remnants, [])
                self.assertIsInstance(warnings, list)
            finally:
                os.chdir(prev_cwd)

    def test_reading_renders_reference_only_with_subtitle(self):
        """No biblical text: one slide with LEITURA ALTERNADA + reference."""
        data = Input.from_dict(_program_data({"type": "reading", "reference": "Rm 8:28-30"}))
        args = Namespace(
            template=str(ROOT / "data" / "ICPC_Culto_Dominical_Template.pptx"),
            bible=str(ROOT / "data" / "acf.json"),
        )
        prev_cwd = os.getcwd()
        with tempfile.TemporaryDirectory(prefix="icpc-reading-") as tmp:
            os.chdir(tmp)
            try:
                warnings = PresentationEngine(args).generate(data)
                prs = Presentation(str(Path(tmp) / data.output_file))
                self.assertEqual(len(prs.slides), 2)  # cover + reference slide
                blob = "\n".join(
                    shape.text
                    for slide in prs.slides
                    for shape in slide.shapes
                    if hasattr(shape, "text") and shape.text
                )
                self.assertIn("LEITURA ALTERNADA", blob)
                self.assertIn("Rm 8:28-30", blob)
                # Verse body from data/acf.json must not be rendered.
                self.assertNotIn("E sabemos que todas as coisas", blob)
                self.assertNotIn("<$subtitle>", blob)
                self.assertNotIn("<$title>", blob)
                self.assertNotIn("<$text>", blob)
                self.assertEqual(warnings, [])
            finally:
                os.chdir(prev_cwd)

    def test_unified_text_slide_single_slide_per_combination(self):
        variants = [
            {"type": "text", "title": "Só Título", "subtitle": "", "body": ""},
            {"type": "text", "title": "Com Sub", "subtitle": "até 9 anos", "body": ""},
            {"type": "text", "title": "Cheio", "subtitle": "Kicker", "body": "Corpo do texto"},
            {"type": "text", "title": "", "subtitle": "", "body": "Só corpo"},
        ]
        data = Input.from_dict(_program_data(*variants))
        args = Namespace(
            template=str(ROOT / "data" / "ICPC_Culto_Dominical_Template.pptx"),
            bible=str(ROOT / "data" / "acf.json"),
        )
        prev_cwd = os.getcwd()
        with tempfile.TemporaryDirectory(prefix="icpc-text-") as tmp:
            os.chdir(tmp)
            try:
                warnings = PresentationEngine(args).generate(data)
                prs = Presentation(str(Path(tmp) / data.output_file))
                # 1 cover + 1 slide per text block, whatever the field combination.
                self.assertEqual(len(prs.slides), 1 + len(variants))
                blob = "\n".join(
                    shape.text
                    for slide in prs.slides
                    for shape in slide.shapes
                    if hasattr(shape, "text") and shape.text
                )
                for needle in ("Só Título", "Com Sub", "até 9 anos", "Cheio", "Corpo do texto", "Só corpo"):
                    self.assertIn(needle, blob)
                for key in ("<$title>", "<$subtitle>", "<$text>", "<$body>"):
                    self.assertNotIn(key, blob)
                self.assertIsInstance(warnings, list)
            finally:
                os.chdir(prev_cwd)

    def test_multiline_title_lifts_above_body(self):
        from engine.presentation_engine import TITLE_LINE_H
        template = str(ROOT / "data" / "ICPC_Culto_Dominical_Template.pptx")
        lib = Presentation(template)
        lib_tops = {}
        for shape in lib.slides[1].shapes:
            if hasattr(shape, "text") and shape.text:
                lib_tops[shape.text.strip()] = shape.top
        data = Input.from_dict(
            _program_data(
                {"type": "text", "title": "Pai Nosso e\nBênção Apostólica", "body": "II Cor 13.13"},
                {"type": "text", "title": "Uma linha só", "body": "Corpo intacto"},
            )
        )
        args = Namespace(template=template, bible=str(ROOT / "data" / "acf.json"))
        prev_cwd = os.getcwd()
        with tempfile.TemporaryDirectory(prefix="icpc-lift-") as tmp:
            os.chdir(tmp)
            try:
                warnings = PresentationEngine(args).generate(data)
                prs = Presentation(str(Path(tmp) / data.output_file))
                self.assertEqual(len(prs.slides), 3)  # cover + 2
                multi = prs.slides[1]
                single = prs.slides[2]

                def tops(slide):
                    out = {}
                    for shape in slide.shapes:
                        if hasattr(shape, "text") and shape.text.strip():
                            out[shape.text.strip().split("\n")[0][:12]] = shape.top
                    return out

                mt, st = tops(multi), tops(single)
                multi_title = next(v for k, v in mt.items() if "Pai Nosso" in k or "Pai" in k)
                multi_body = next(v for k, v in mt.items() if "II Cor" in k)
                single_title = next(v for k, v in st.items() if "Uma linha" in k)
                single_body = next(v for k, v in st.items() if "Corpo" in k)
                # Multiline title moved up; body untouched.
                self.assertLess(multi_title, lib_tops["<$title>"])
                self.assertEqual(multi_body, lib_tops["<$text>"])
                # Estimated title bottom clears the body top.
                self.assertLessEqual(multi_title + 2 * TITLE_LINE_H, multi_body)
                # Single-line title keeps template geometry.
                self.assertEqual(single_title, lib_tops["<$title>"])
                self.assertEqual(single_body, lib_tops["<$text>"])
                self.assertIsInstance(warnings, list)
            finally:
                os.chdir(prev_cwd)


    def test_kyrie_legacy_block_renders_prefill_song(self):
        """Template lost its Kyrie slides: legacy `kyrie` becomes the A3 song."""
        data = Input.from_dict(_program_data({"type": "kyrie"}))
        self.assertEqual(data.program[0].type, "song")
        self.assertEqual(data.program[0].catalog_code(), "A3")
        data = Input.from_dict(
            _program_data(
                {"type": "kyrie"},
                {"type": "song", "songId": None, "isKids": False,
                 "customTitle": "Livre", "paragraphs": ["verso um"]},
            )
        )
        args = Namespace(
            template=str(ROOT / "data" / "ICPC_Culto_Dominical_Template.pptx"),
            bible=str(ROOT / "data" / "acf.json"),
        )
        prev_cwd = os.getcwd()
        with tempfile.TemporaryDirectory(prefix="icpc-kyrie-") as tmp:
            os.chdir(tmp)
            try:
                PresentationEngine(args).generate(data)
                prs = Presentation(str(Path(tmp) / data.output_file))
                from pptx.oxml.ns import qn

                runs = [
                    run
                    for slide in prs.slides
                    for shape in slide.shapes
                    if getattr(shape, "has_text_frame", False)
                    for paragraph in shape.text_frame.paragraphs
                    for run in paragraph.runs
                    if run.text.strip()
                ]
                self.assertTrue(runs)
                for run in runs:
                    rpr = run._r.find(qn("a:rPr"))
                    self.assertIsNotNone(rpr, run.text[:20])
                    fill = rpr.find(qn("a:solidFill"))
                    self.assertIsNotNone(fill, run.text[:20])
                    clr = fill.find(qn("a:srgbClr"))
                    self.assertIsNotNone(clr, run.text[:20])
                    self.assertEqual(clr.get("val"), "FFFFFF", run.text[:20])
                blob = "\n".join(run.text for run in runs)
                self.assertIn("Kyrie", blob)
                self.assertNotIn("(cont.)", blob)
                # Fixed CREDO slides stay in the template, never in the deck.
                self.assertNotIn("Creio em Deus", blob)
            finally:
                os.chdir(prev_cwd)

    def test_supper_renders_via_text_slide_without_warning(self):
        """Template has no Ceia slide: supper uses the keyed text slide."""
        data = Input.from_dict(
            _program_data(
                {"type": "supper", "notes": "Celebração da Ceia"},
                {"type": "supper", "notes": "Celebre com as famílias"},
            )
        )
        args = Namespace(
            template=str(ROOT / "data" / "ICPC_Culto_Dominical_Template.pptx"),
            bible=str(ROOT / "data" / "acf.json"),
        )
        prev_cwd = os.getcwd()
        with tempfile.TemporaryDirectory(prefix="icpc-supper-") as tmp:
            os.chdir(tmp)
            try:
                warnings = PresentationEngine(args).generate(data)
                prs = Presentation(str(Path(tmp) / data.output_file))
                self.assertEqual(len(prs.slides), 3)  # cover + 2 ceia slides
                blob = "\n".join(
                    shape.text
                    for slide in prs.slides
                    for shape in slide.shapes
                    if hasattr(shape, "text") and shape.text
                )
                self.assertEqual(warnings, [])
                self.assertNotIn("<$title>", blob)
                self.assertNotIn("<$subtitle>", blob)
                self.assertNotIn("<$text>", blob)
                self.assertNotIn("Creio em Deus", blob)  # CREDO slides stay unused

                def texts(slide):
                    return [
                        s.text.strip()
                        for s in slide.shapes
                        if hasattr(s, "text") and s.text.strip()
                    ]

                # Prefill notes just repeat the title -> title only, no duplicate.
                self.assertEqual(texts(prs.slides[1]), ["Celebração da Ceia do Senhor"])
                # Custom notes become the body under the fixed title.
                first = texts(prs.slides[2])
                self.assertIn("Celebração da Ceia do Senhor", first)
                self.assertIn("Celebre com as famílias", first)
            finally:
                os.chdir(prev_cwd)

    def test_multiline_body_uses_br_breaks(self):
        data = Input.from_dict(
            _program_data(
                {"type": "song", "songId": None, "isKids": False,
                 "customTitle": "Livre", "paragraphs": ["verso um\nlinha dois"]},
                {"type": "text", "title": "Oração", "body": "linha a\nlinha b"},
            )
        )
        args = Namespace(
            template=str(ROOT / "data" / "ICPC_Culto_Dominical_Template.pptx"),
            bible=str(ROOT / "data" / "acf.json"),
        )
        prev_cwd = os.getcwd()
        with tempfile.TemporaryDirectory(prefix="icpc-br-") as tmp:
            os.chdir(tmp)
            try:
                PresentationEngine(args).generate(data)
                prs = Presentation(str(Path(tmp) / data.output_file))
                from pptx.oxml.ns import qn

                br_count = 0
                for slide in prs.slides:
                    for shape in slide.shapes:
                        if not shape.has_text_frame:
                            continue
                        for paragraph in shape.text_frame.paragraphs:
                            for run in paragraph.runs:
                                self.assertNotIn("\n", run.text)
                                self.assertNotIn("\r", run.text)
                            p_elm = paragraph._p
                            for r_elm in p_elm.findall(qn("a:r")):
                                # Schema: single <a:t> per run, no <a:br/> inside runs.
                                self.assertLessEqual(len(r_elm.findall(qn("a:t"))), 1)
                                self.assertEqual(r_elm.findall(qn("a:br")), [])
                            br_count += len(p_elm.findall(qn("a:br")))
                # 1 break (song body) + 1 break (text body).
                self.assertEqual(br_count, 2)
            finally:
                os.chdir(prev_cwd)

    def test_song_title_slide_numbering_and_clean_package(self):
        from songs_store import SongText, init_db, upsert_local

        with tempfile.TemporaryDirectory(prefix="icpc-title-") as tmp:
            db = Path(tmp) / "songs.db"
            init_db(db)
            upsert_local(
                SongText(code="A23", title="Sinceridade", lyrics_text="p1\nl1\n\np2\nl2"),
                path=db,
            )
            upsert_local(
                SongText(code="C3", title="Leia", lyrics_text="só um"),
                path=db,
            )
            os.environ["ICPC_SONGS_DB"] = str(db)
            try:
                data = Input.from_dict(
                    _program_data(
                        {"type": "song", "songId": 23, "isKids": False},
                        {"type": "song", "songId": "C3", "isKids": True},
                        {"type": "song", "songId": None, "isKids": False,
                         "customTitle": "Livre", "paragraphs": ["verso um"]},
                    )
                )
                args = Namespace(
                    template=str(ROOT / "data" / "ICPC_Culto_Dominical_Template.pptx"),
                    bible=str(ROOT / "data" / "acf.json"),
                )
                prev_cwd = os.getcwd()
                with tempfile.TemporaryDirectory(prefix="icpc-title-out-") as out:
                    os.chdir(out)
                    try:
                        warnings = PresentationEngine(args).generate(data)
                        produced = Path(out) / data.output_file
                        # 1 cover + (1 header + 2) + (1 header + 1) + (1 header + 1).
                        prs = Presentation(str(produced))
                        self.assertEqual(len(prs.slides), 8)
                        blob = "\n".join(
                            shape.text
                            for slide in prs.slides
                            for shape in slide.shapes
                            if hasattr(shape, "text") and shape.text
                        )
                        self.assertIn("CÂNTICO 1", blob)
                        self.assertIn("CÂNTICO COM AS CRIANÇAS", blob)
                        self.assertIn("Sinceridade", blob)
                        self.assertNotIn("<$title>", blob)
                        self.assertNotIn("<$body>", blob)
                        self.assertIsInstance(warnings, list)
                        import zipfile
                        from collections import Counter

                        names = zipfile.ZipFile(str(produced)).namelist()
                        dupes = {k: v for k, v in Counter(names).items() if v > 1}
                        self.assertEqual(dupes, {})
                        zf = zipfile.ZipFile(str(produced))
                        for name in names:
                            if ("slideMaster" in name or "/slideLayouts/" in name) and name.endswith(".xml"):
                                self.assertNotIn(
                                    "buChar", zf.read(name).decode("utf-8"), name,
                                )
                    finally:
                        os.chdir(prev_cwd)
            finally:
                os.environ.pop("ICPC_SONGS_DB", None)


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
