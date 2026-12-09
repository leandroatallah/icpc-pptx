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

# Tests must never read backend/.env or the developer's Firebase creds: that
# would hit the network and could write to the live Firestore.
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
        self.assertGreaterEqual(total, 60)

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
                {"type": "song", "songId": 23},
                {"type": "song", "songId": "C3"},
                {"type": "song", "songId": "CPC001"},
                {"type": "song", "songId": None,
                 "customTitle": "Livre", "paragraphs": ["a", "b"]},
            )
        )
        self.assertEqual(data.program[0].catalog_code(), "A23")
        self.assertEqual(data.program[1].catalog_code(), "C3")
        self.assertEqual(data.program[2].catalog_code(), "CPC001")
        self.assertTrue(data.program[3].is_blank_song)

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
                {"type": "song", "songId": 23},
                {"type": "reading", "reference": "Rm 8:28-30"},
                {"type": "text", "title": "ORAÇÃO COM AS CRIANÇAS", "subtitle": "até 9 anos", "body": ""},
                {"type": "text", "title": "Oração", "subtitle": "Salmo 95", "body": "Oração de Adoração"},
                {"type": "song", "songId": None,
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

    def test_skip_cover_renders_only_program_slides(self):
        """Song preview: no cover slide, only title + verse slides."""
        data = Input.from_dict(
            _program_data(
                {"type": "song", "songId": None,
                 "customTitle": "Livre", "paragraphs": ["verso um", "verso dois"]}
            )
        )
        args = Namespace(
            template=str(ROOT / "data" / "ICPC_Culto_Dominical_Template.pptx"),
            bible=str(ROOT / "data" / "acf.json"),
        )
        prev_cwd = os.getcwd()
        with tempfile.TemporaryDirectory(prefix="icpc-skip-cover-") as tmp:
            os.chdir(tmp)
            try:
                warnings = PresentationEngine(args).generate(data, with_cover=False)
                prs = Presentation(str(Path(tmp) / data.output_file))
                self.assertEqual(len(prs.slides), 3)  # song title + 2 verses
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
                {"type": "song", "songId": None,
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
                {"type": "song", "songId": None,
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
                        {"type": "song", "songId": 23},
                        {"type": "song", "songId": "C3"},
                        {"type": "song", "songId": None,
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
                        self.assertIn("CÂNTICO", blob)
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
            # Code is searchable too, including partial matches.
            self.assertEqual(len(list_songs("a9", path=db)), 1)
            self.assertEqual(len(list_songs("99", path=db)), 1)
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
                    _program_data({"type": "song", "songId": 23})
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

    def test_inline_paragraphs_override_database_lyrics(self):
        # Edited lyrics sent in the block win over the SQLite copy.
        with tempfile.TemporaryDirectory(prefix="icpc-eng-") as tmp:
            db = Path(tmp) / "songs.db"
            init_db(db)
            upsert_local(
                SongText(code="A23", title="Do banco", lyrics_text="db-um\n\ndb-dois"),
                path=db,
            )
            os.environ["ICPC_SONGS_DB"] = str(db)
            try:
                data = Input.from_dict(
                    _program_data(
                        {
                            "type": "song",
                            "songId": "A23",
                            "paragraphs": ["editado-um", "editado-dois"],
                        }
                    )
                )
                args = Namespace(
                    template=str(ROOT / "data" / "ICPC_Culto_Dominical_Template.pptx"),
                    bible=str(ROOT / "data" / "acf.json"),
                )
                prev_cwd = os.getcwd()
                with tempfile.TemporaryDirectory(prefix="icpc-smoke-") as out:
                    os.chdir(out)
                    try:
                        PresentationEngine(args).generate(data)
                        prs = Presentation(str(Path(out) / data.output_file))
                        blob = "\n".join(
                            shape.text
                            for slide in prs.slides
                            for shape in slide.shapes
                            if hasattr(shape, "text") and shape.text
                        )
                        self.assertIn("editado-um", blob)
                        self.assertIn("editado-dois", blob)
                        self.assertNotIn("db-um", blob)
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
                    _program_data({"type": "song", "songId": "C10"})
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
                    _program_data({"type": "song", "songId": "A999"})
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


class TextsStoreTest(unittest.TestCase):
    def test_upsert_list_search_accent_insensitive(self):
        from texts_store import TextText, get_text, list_texts, upsert_local

        with tempfile.TemporaryDirectory(prefix="icpc-texts-") as tmp:
            db = Path(tmp) / "texts.db"
            upsert_local(
                TextText(
                    code="ORAÇÃO",
                    title="Oração de Adoração",
                    body="Parágrafo um.\n\nParágrafo dois.",
                    subtitle="CONSAGRAÇÃO",
                ),
                path=db,
            )
            self.assertEqual(get_text("ORAÇÃO", path=db).title, "Oração de Adoração")
            self.assertEqual(get_text("ORAÇÃO", path=db).paragraphs, ["Parágrafo um.", "Parágrafo dois."])
            # "oracao" matches "Oração" via fold column (accent-insensitive).
            self.assertEqual(len(list_texts("oracao", path=db)), 1)
            # Code is searchable too, including accents and partial matches.
            upsert_local(
                TextText(
                    code="BÊNÇÃO",
                    title="Título Neutro",
                    body="Corpo sem o termo.",
                ),
                path=db,
            )
            self.assertEqual([t.code for t in list_texts("bencao", path=db)], ["BÊNÇÃO"])
            self.assertEqual([t.code for t in list_texts("bênç", path=db)], ["BÊNÇÃO"])
            self.assertEqual(len(list_texts("inexistente", path=db)), 0)


class TextsApiTest(unittest.TestCase):
    """POST /api/texts endpoints against an isolated SQLite replica (no Firestore)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="icpc-texts-api-")
        self.db = Path(self.tmp.name) / "texts.db"
        self.json = Path(self.tmp.name) / "texts.json"
        self.json.write_text("[]", encoding="utf-8")
        self._prev = {
            k: os.environ.get(k)
            for k in ("ICPC_TEXTS_DB", "ICPC_TEXTS_JSON", "ICPC_REQUIRE_AUTH", "FIRESTORE_EMULATOR_HOST")
        }
        os.environ["ICPC_TEXTS_DB"] = str(self.db)
        os.environ["ICPC_TEXTS_JSON"] = str(self.json)
        os.environ["ICPC_REQUIRE_AUTH"] = "0"
        os.environ.pop("FIRESTORE_EMULATOR_HOST", None)

    def tearDown(self):
        for key, value in self._prev.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        self.tmp.cleanup()

    def test_put_get_and_search_roundtrip(self):
        from api import get_text_block, list_text_blocks, upsert_text_block

        saved = upsert_text_block(
            "ORAÇÃO",
            {"title": "Oração de Adoração", "body": "p1\n\np2", "subtitle": "CONSAGRAÇÃO"},
            authorization=None,
        )
        self.assertTrue(saved["ok"])
        self.assertTrue(saved["offline"])  # Firestore not configured -> queued locally
        got = get_text_block("ORAÇÃO")
        self.assertEqual(got["title"], "Oração de Adoração")
        self.assertEqual(got["body"], "p1\n\np2")
        self.assertEqual(got["subtitle"], "CONSAGRAÇÃO")
        ids = [e["id"] for e in list_text_blocks("oracao")]
        self.assertIn("ORAÇÃO", ids)

    def test_missing_title_is_422(self):
        from fastapi import HTTPException

        from api import upsert_text_block

        with self.assertRaises(HTTPException) as ctx:
            upsert_text_block("X", {"body": "sem titulo"}, authorization=None)
        self.assertEqual(ctx.exception.status_code, 422)

    def test_unknown_code_is_404(self):
        from fastapi import HTTPException

        from api import get_text_block

        with self.assertRaises(HTTPException) as ctx:
            get_text_block("NAO-EXISTE")
        self.assertEqual(ctx.exception.status_code, 404)


class FirebaseRestTest(unittest.TestCase):
    """Helpers for the REST (no service-account) Firestore path."""

    def test_field_encode_decode_roundtrip(self):
        import firebase_rest as fr

        values = {"code": "A58", "title": "Satisfação"}
        self.assertEqual(fr.decode_fields(fr.encode_fields(values)), values)
        # Unknown/typed values are ignored rather than crashing.
        self.assertEqual(fr.decode_fields({"n": {"nullValue": None}}), {})

    def test_rest_pull_maps_songs_and_texts(self):
        """pull_from_firestore uses the REST documents when configured."""
        import firebase_rest as fr

        from songs_store import get_song as rest_get_song
        from songs_store import pull_from_firestore as pull_songs
        from texts_store import get_text as rest_get_text
        from texts_store import pull_from_firestore as pull_texts

        orig = (fr.configured, fr.list_documents)
        try:
            fr.configured = lambda: True
            with tempfile.TemporaryDirectory(prefix="icpc-rest-") as tmp:
                songs_db = Path(tmp) / "songs.db"
                texts_db = Path(tmp) / "texts.db"
                fr.list_documents = lambda _coll: [
                    ("A58", {"title": "Satisfação", "lyrics_text": "um\n\ndois"})
                ]
                self.assertEqual(pull_songs(path=songs_db), 1)
                self.assertEqual(
                    rest_get_song("A58", path=songs_db).paragraphs, ["um", "dois"]
                )
                fr.list_documents = lambda _coll: [
                    ("ORAÇÃO", {"title": "Oração", "body": "x\n\ny", "subtitle": "S"})
                ]
                self.assertEqual(pull_texts(path=texts_db), 1)
                self.assertEqual(rest_get_text("ORAÇÃO", path=texts_db).subtitle, "S")
            # Never applied to a real DB: ignored entries have no title.
            fr.list_documents = lambda _coll: [("X", {"lyrics_text": "no title"})]
            with tempfile.TemporaryDirectory(prefix="icpc-rest-") as tmp:
                self.assertEqual(pull_songs(path=Path(tmp) / "s.db"), 0)
        finally:
            fr.configured, fr.list_documents = orig

    def test_verify_maps_network_error_to_server_error(self):
        # A DNS/network failure must NOT look like an invalid session (401),
        # otherwise the frontend signs the user out during a sync.
        import urllib.error

        import firebase_rest as fr

        prev = os.environ.get("FIREBASE_API_KEY")
        os.environ["FIREBASE_API_KEY"] = "test-key"
        orig = fr._request

        def boom(*_a, **_k):
            raise urllib.error.URLError("nodename nor servname provided")

        fr._request = boom
        try:
            with self.assertRaises(RuntimeError):
                fr.verify_id_token("tok")
        finally:
            fr._request = orig
            if prev is None:
                os.environ.pop("FIREBASE_API_KEY", None)
            else:
                os.environ["FIREBASE_API_KEY"] = prev

    def test_verify_maps_rejected_token_to_value_error(self):
        import urllib.error

        import firebase_rest as fr

        prev = os.environ.get("FIREBASE_API_KEY")
        os.environ["FIREBASE_API_KEY"] = "test-key"
        orig = fr._request

        def boom(*_a, **_k):
            raise urllib.error.HTTPError("u", 400, "bad", {}, None)

        fr._request = boom
        try:
            with self.assertRaises(ValueError):
                fr.verify_id_token("tok")
        finally:
            fr._request = orig
            if prev is None:
                os.environ.pop("FIREBASE_API_KEY", None)
            else:
                os.environ["FIREBASE_API_KEY"] = prev

    def test_request_retries_transient_network_error(self):
        import urllib.error

        import firebase_rest as fr

        calls = {"n": 0}
        orig_once = fr._request_once
        orig_backoff = fr._TRANSIENT_BACKOFF_SECONDS

        def flaky(url, method="GET", payload=None, token=""):
            calls["n"] += 1
            if calls["n"] < 3:
                raise urllib.error.URLError("nodename nor servname provided")
            return {"ok": True}

        fr._request_once = flaky
        fr._TRANSIENT_BACKOFF_SECONDS = 0
        try:
            self.assertEqual(fr._request("https://example.invalid"), {"ok": True})
            self.assertEqual(calls["n"], 3)
        finally:
            fr._request_once = orig_once
            fr._TRANSIENT_BACKOFF_SECONDS = orig_backoff

    def test_request_does_not_retry_http_status_errors(self):
        import urllib.error

        import firebase_rest as fr

        calls = {"n": 0}
        orig_once = fr._request_once

        def forbidden(url, method="GET", payload=None, token=""):
            calls["n"] += 1
            raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)

        fr._request_once = forbidden
        try:
            with self.assertRaises(urllib.error.HTTPError):
                fr._request("https://example.invalid")
            self.assertEqual(calls["n"], 1)
        finally:
            fr._request_once = orig_once

    def test_env_loader_respects_existing_and_skip_flag(self):
        import firebase_rest as fr

        with tempfile.TemporaryDirectory(prefix="icpc-env-") as tmp:
            env_file = Path(tmp) / ".env"
            env_file.write_text("FIREBASE_API_KEY=abc\n# c\nNOPE\n", encoding="utf-8")
            prev = os.environ.pop("FIREBASE_API_KEY", None)
            skip = os.environ.pop("ICPC_SKIP_DOTENV", None)
            try:
                fr._ENV_LOADED = False
                fr.load_env(env_file)
                self.assertEqual(os.environ.get("FIREBASE_API_KEY"), "abc")
                # Existing vars win over the file.
                os.environ["FIREBASE_API_KEY"] = "xyz"
                fr._ENV_LOADED = False
                fr.load_env(env_file)
                self.assertEqual(os.environ.get("FIREBASE_API_KEY"), "xyz")
                # Tests (and CI) can opt out entirely.
                os.environ.pop("FIREBASE_API_KEY", None)
                os.environ["ICPC_SKIP_DOTENV"] = "1"
                fr._ENV_LOADED = False
                fr.load_env(env_file)
                self.assertIsNone(os.environ.get("FIREBASE_API_KEY"))
            finally:
                os.environ.pop("FIREBASE_API_KEY", None)
                if prev is not None:
                    os.environ["FIREBASE_API_KEY"] = prev
                if skip is not None:
                    os.environ["ICPC_SKIP_DOTENV"] = skip
                else:
                    os.environ.pop("ICPC_SKIP_DOTENV", None)
                fr._ENV_LOADED = False


class StoreResourcesTest(unittest.TestCase):
    """Store helpers must not leak SQLite connections (file descriptors)."""

    @staticmethod
    def _open_fds() -> int:
        try:
            return len(os.listdir("/dev/fd"))
        except OSError:
            return -1

    def test_store_operations_do_not_leak_connections(self):
        from texts_store import TextText, get_text, list_texts
        from texts_store import upsert_local as upsert_text

        with tempfile.TemporaryDirectory(prefix="icpc-fd-") as tmp:
            db = Path(tmp) / "songs.db"
            upsert_local(SongText(code="A1", title="x"), path=db)
            baseline = self._open_fds()
            if baseline < 0:
                self.skipTest("/dev/fd unavailable on this platform")
            for i in range(200):
                upsert_local(SongText(code=f"A{i}", title="t"), path=db)
                list_songs("t", path=db)
                get_song("A1", path=db)
            self.assertLess(
                self._open_fds() - baseline, 10, "songs_store leaked connections"
            )

            tdb = Path(tmp) / "texts.db"
            upsert_text(TextText(code="X", title="x"), path=tdb)
            baseline = self._open_fds()
            for i in range(200):
                upsert_text(TextText(code=f"X{i}", title="t"), path=tdb)
                list_texts("t", path=tdb)
                get_text("X", path=tdb)
            self.assertLess(
                self._open_fds() - baseline, 10, "texts_store leaked connections"
            )


class PathsTest(unittest.TestCase):
    def test_data_dir_honors_override(self):
        import paths

        with tempfile.TemporaryDirectory(prefix="icpc-data-") as tmp:
            target = Path(tmp) / "d"
            prev = os.environ.get("ICPC_DATA_DIR")
            os.environ["ICPC_DATA_DIR"] = str(target)
            paths._PATHS_CACHE.pop("data_dir", None)
            try:
                self.assertEqual(paths.data_dir(), target)
                self.assertTrue(target.is_dir())
            finally:
                if prev is None:
                    os.environ.pop("ICPC_DATA_DIR", None)
                else:
                    os.environ["ICPC_DATA_DIR"] = prev
                paths._PATHS_CACHE.pop("data_dir", None)

    def test_is_writable_false_for_readonly_dir(self):
        import paths

        with tempfile.TemporaryDirectory(prefix="icpc-ro-") as tmp:
            ro = Path(tmp) / "ro"
            ro.mkdir()
            os.chmod(ro, 0o555)
            try:
                self.assertFalse(paths._is_writable(ro))
            finally:
                os.chmod(ro, 0o755)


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
                json.dumps([{"code": "A23", "title": "Legado"}]), encoding="utf-8"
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

    def test_texts_missing_token_is_401(self):
        if os.environ.get("FIRESTORE_EMULATOR_HOST") or os.environ.get("ICPC_REQUIRE_AUTH") == "0":
            self.skipTest("auth not required in this env")
        from fastapi import HTTPException  # noqa: E402

        from api import upsert_text_block  # noqa: E402

        with self.assertRaises(HTTPException) as ctx:
            upsert_text_block("X", {"title": "t", "body": "b"}, authorization=None)
        self.assertEqual(ctx.exception.status_code, 401)

    def test_network_error_during_token_check_is_503_not_401(self):
        # A DNS/network failure must not surface as 401: the frontend signs the
        # user out on 401, which is wrong for a server-side/network problem.
        from fastapi import HTTPException  # noqa: E402

        import songs_store  # noqa: E402

        from api import _require_auth  # noqa: E402

        orig = songs_store.verify_id_token

        def boom(_token: str) -> dict:
            raise RuntimeError("Firebase inacessível: nodename nor servname provided")

        songs_store.verify_id_token = boom
        try:
            with self.assertRaises(HTTPException) as ctx:
                _require_auth("Bearer some-token", "missing")
            self.assertEqual(ctx.exception.status_code, 503)
        finally:
            songs_store.verify_id_token = orig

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
