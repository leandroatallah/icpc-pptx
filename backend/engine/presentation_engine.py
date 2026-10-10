from __future__ import annotations
import logging
from pathlib import Path
from pptx import Presentation
from pptx.util import Inches
from argparse import Namespace
from model.input import Input, ProgramBlock
from operations.inserter import Inserter
from operations.replacer import Replacer, set_text_frame_text

SUPPER_TITLE = "Celebração da Ceia do Senhor"
SONG_TITLE_KEY = "<$title>"
SONG_BODY_KEY = "<$body>"
TITLE_SUBTITLE_KEY = "<$subtitle>"
TEXT_BODY_KEY = "<$text>"
READING_SUBTITLE = "LEITURA ALTERNADA"
SONG_KICKER = "CÂNTICO"
KIDS_KICKER = "CÂNTICO COM AS CRIANÇAS"
# Unified text slide: the title runs at the app default size (no explicit
# sz in template/master/theme), i.e. 44pt. Measured against the week-18
# reference, one title line occupies ~44pt at ~100-112% spacing.
TITLE_FONT_PT = 44
TITLE_LINE_H = int(TITLE_FONT_PT * 12700 * 1.07)
TITLE_SHIFT_GAP = 150000  # extra clearance between a lifted title and the body
TITLE_TOP_FLOOR = 300000  # never lift the title box above this EMU offset


def _count_wrapped_lines(text: str, box_width_emu: int) -> int:
    """Explicit breaks plus a conservative wrap estimate at the title size.

    Average Nunito glyph is ~0.5em; calibrated so every title in the
    week-18 reference counts correctly (single-line titles stay 1).
    """
    if not text:
        return 0
    if box_width_emu <= 0:
        return text.count("\n") + 1
    em = TITLE_FONT_PT * 12700
    total = 0
    for part in text.split("\n"):
        total += max(1, -(-len(part) * em // (2 * box_width_emu)))
    return total


class PresentationEngine:

    def __init__(self, args: Namespace) -> None:
        self._template_file = Path(args.template)
        # Catálogo PPTX legado: não mais usado (letras vêm do SQLite).
        # Mantido opcional para compat com configs antigas.
        self._catalog_file = Path(getattr(args, "catalog", "") or "")
        self._bible_file = Path(args.bible)
        self._logger = logging.getLogger(self.__class__.__name__)

    def generate(self, data: Input) -> list[str]:
        """Build the presentation in program[] order. Returns non-blocking warnings (Portuguese)."""
        warnings: list[str] = []
        self._validate_environment()
        self._logger.info("A iniciar geração da apresentação.")
        library = Presentation(self._template_file)

        out = Presentation(self._template_file)
        self._clear_slides(out)
        self._append_cover(library, out, data.title)

        adult_song_count = 0
        for position, block in enumerate(data.program, start=1):
            label = f"Bloco {position}"
            if block.type == "song":
                if not block.is_blank_song and not block.is_kids:
                    adult_song_count += 1
                if block.is_blank_song:
                    self._append_blank_song(library, out, block, label, warnings)
                else:
                    self._append_text_song(
                        library, out, block, label, warnings,
                        song_number=adult_song_count,
                    )
            elif block.type == "reading":
                self._append_reading(library, out, block, label, warnings)
            elif block.type == "text":
                if not block.title.strip() and not block.subtitle.strip() and not block.body.strip():
                    warnings.append(f"{label}: texto vazio.")
                self._append_text_block(library, out, block, label, warnings)
            elif block.type == "supper":
                self._append_supper(library, out, block, label, warnings)
            else:  # pragma: no cover - Input.from_dict rejects unknown types
                warnings.append(f"{label}: tipo desconhecido '{block.type}'; ignorado.")

        self._normalize_text_styles(out)
        self._scrub_master_bullets(out)
        out.save(data.output_file)
        self._logger.info(f"Apresentação criada: {data.output_file}")
        return warnings

    def _validate_environment(self) -> None:
        if not self._template_file.exists():
            raise FileNotFoundError(f"Template não encontrado: {self._template_file}")
        if not self._bible_file.exists():
            raise FileNotFoundError(f"Bíblia não encontrada: {self._bible_file}")

    @staticmethod
    def _lookup_song(code: str):
        """Song text entry from SQLite replica. None when code unknown."""
        try:
            from songs_store import get_song as get_text_song
        except Exception:
            return None
        try:
            song = get_text_song(code)
        except Exception:
            return None
        if song is None or not song.title:
            return None
        return song

    def _append_text_song(
        self, library, out, block: ProgramBlock, label: str,
        warnings: list[str], song_number: int = 0,
    ) -> None:
        """Render catalog song from SQLite text onto the song template slide."""
        code = block.catalog_code()
        song = self._lookup_song(code)
        if song is None:
            raise KeyError(f"Cântico não encontrado: {code} ({label})")
        heading = song.title.strip() or f"Cântico {code}"
        if block.is_kids:
            kicker = KIDS_KICKER
        elif song_number > 0:
            kicker = f"{SONG_KICKER} {song_number}"
        else:
            kicker = SONG_KICKER
        self._append_song_title_slide(library, out, kicker, heading, label, warnings)
        if not song.paragraphs:
            warnings.append(f'{label}: cântico "{heading}" sem letra em texto; slide mantido só com título.')
            self._append_song_slide(library, out, heading, "", label, warnings)
            return
        for paragraph in song.paragraphs:
            self._append_song_slide(library, out, heading, paragraph, label, warnings)

    @staticmethod
    def _clear_slides(prs: Presentation) -> None:
        # Drop rels too: orphan slide parts would otherwise still serialize,
        # colliding with copied slides (duplicate ppt/slides/*.xml entries).
        sld_id_lst = prs.slides._sldIdLst
        for sld_id in list(sld_id_lst):
            prs.part.drop_rel(sld_id.rId)
        del sld_id_lst[:]

    def _append_cover(self, library: Presentation, out: Presentation, title: str) -> None:
        inserter = Inserter()
        slide = inserter.copy_slide(src=library, src_idx=0, dst=out)
        self._fill_cover_title(slide, title)

    @staticmethod
    def _fill_cover_title(slide, title: str) -> None:
        """Run-level <$week> replacement on the cover slide only (no notes-part access)."""
        targets = ("<$week>º Domingo após o Pentecoste", "<$week>")

        def visit(shape) -> None:
            if shape.shape_type == 6:  # group: recurse
                for member in shape.shapes:
                    visit(member)
                return
            if not getattr(shape, "has_text_frame", False):
                return
            for paragraph in shape.text_frame.paragraphs:
                touched = False
                for run in paragraph.runs:
                    for target in targets:
                        if target in run.text:
                            run.text = run.text.replace(target, title)
                            touched = True
                if not touched and any(t in paragraph.text for t in targets):
                    text = paragraph.text
                    for target in targets:
                        text = text.replace(target, title)
                    paragraph.text = text

        for shape in slide.shapes:
            visit(shape)

    def _append_blank_song(
        self, library, out: Presentation, block: ProgramBlock, label: str, warnings: list[str]
    ) -> None:
        title = block.custom_title.strip() or "Cântico"
        bodies = [p for p in (block.paragraphs or []) if p.strip()]
        if not block.custom_title.strip():
            warnings.append(f"{label}: cântico em branco sem título.")
        self._append_song_title_slide(library, out, SONG_KICKER, title, label, warnings)
        if not bodies:
            warnings.append(f"{label}: cântico em branco sem texto.")
            self._append_song_slide(library, out, title, "", label, warnings)
            return
        for paragraph in bodies:
            self._append_song_slide(library, out, title, paragraph, label, warnings)

    def _append_song_title_slide(
        self, library: Presentation, out: Presentation,
        kicker: str, title: str, label: str, warnings: list[str],
    ) -> None:
        """Copy the song title template slide (CÂNTICO / <$title>) and fill it."""
        idx = self._find_song_title_slide(library)
        if idx is None:
            warnings.append(f"{label}: slide de título de cântico sem chaves no template; título incluído só nos slides de letra.")
            return
        slide = Inserter().copy_slide(src=library, src_idx=idx, dst=out)
        Replacer().replace_slide(slide, {SONG_TITLE_KEY: title})
        self._fill_kicker(slide, kicker)

    @staticmethod
    def _fill_kicker(slide, kicker: str) -> None:
        """Replace the exact 'CÂNTICO' run (never inside the song title)."""
        from operations.replacer import set_run_text

        def visit(shape) -> None:
            if shape.shape_type == 6:  # group: recurse
                for member in shape.shapes:
                    visit(member)
                return
            if not getattr(shape, "has_text_frame", False):
                return
            for paragraph in shape.text_frame.paragraphs:
                for run in paragraph.runs:
                    if run.text.strip() == SONG_KICKER:
                        set_run_text(run, kicker)

        for shape in slide.shapes:
            visit(shape)

    @staticmethod
    def _normalize_text_styles(out: Presentation) -> None:
        """Stamp effective white color + layout fonts onto runs lacking them.

        Template placeholder runs carry no explicit color/face; desktop apps
        resolve white Nunito via layout/master, but the lightweight in-app
        preview renderer falls back to black/default font. Materializing the
        effective values keeps downloads pixel-identical while fixing preview.
        """
        from pptx.dml.color import RGBColor
        from pptx.oxml.ns import qn

        fills = ("solidFill", "gradFill", "blipFill", "pattFill")

        def layout_faces(layout) -> dict:
            faces: dict = {}
            for shape in layout.shapes:
                if not getattr(shape, "has_text_frame", False):
                    continue
                ph = shape._element.find(".//" + qn("p:ph"))
                if ph is None:
                    continue
                key = (ph.get("type"), ph.get("idx", "0"))
                lst = shape._element.find(qn("p:txBody") + "/" + qn("a:lstStyle"))
                if lst is None:
                    continue
                for lvl in range(5):
                    lvl_pr = lst.find(qn(f"a:lvl{lvl + 1}pPr"))
                    if lvl_pr is None:
                        continue
                    def_rpr = lvl_pr.find(qn("a:defRPr"))
                    if def_rpr is None:
                        continue
                    latin = def_rpr.find(qn("a:latin"))
                    if latin is not None and latin.get("typeface"):
                        faces[(key, lvl)] = latin.get("typeface")
            return faces

        def walk(shapes, faces: dict):
            for shape in shapes:
                if shape.shape_type == 6:  # group: recurse
                    walk(shape.shapes, faces)
                    continue
                frames = []
                if getattr(shape, "has_table", False) and shape.has_table:
                    for row in shape.table.rows:
                        for cell in row.cells:
                            frames.append((cell.text_frame, None))
                elif getattr(shape, "has_text_frame", False) and shape.has_text_frame:
                    key = None
                    ph = shape._element.find(".//" + qn("p:ph"))
                    if ph is not None:
                        key = (ph.get("type"), ph.get("idx", "0"))
                    frames.append((shape.text_frame, key))
                for text_frame, key in frames:
                    for paragraph in text_frame.paragraphs:
                        for run in paragraph.runs:
                            rpr = run._r.find(qn("a:rPr"))
                            if rpr is None or not any(
                                rpr.find(qn(f"a:{f}")) is not None for f in fills
                            ):
                                run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
                            if run.font.name is None and key is not None:
                                face = faces.get((key, paragraph.level))
                                if face:
                                    run.font.name = face

        for slide in out.slides:
            try:
                faces = layout_faces(slide.slide_layout)
            except Exception:
                faces = {}
            walk(slide.shapes, faces)

    @staticmethod
    def _scrub_master_bullets(prs: Presentation) -> None:
        """Remove a:buChar from master/layout lstStyles in the output copy.

        Slide placeholders inherit master list bullets; every template
        paragraph carries an explicit slide-level bullet property (buNone /
        buAutoNum), so real renderers are unaffected. Preview renderers that
        ignore buNone would otherwise prepend a ■ to body paragraphs.
        """
        from pptx.oxml.ns import qn

        holders = list(prs.slide_masters) + list(prs.slide_layouts)
        for holder in holders:
            for bu_char in holder._element.findall(f".//{qn('a:buChar')}"):
                bu_char.getparent().remove(bu_char)

    @staticmethod
    def _find_song_title_slide(library: Presentation) -> int | None:
        for idx, slide in enumerate(library.slides):
            parts = []
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text:
                    parts.append(shape.text)
            blob = "\n".join(parts)
            if SONG_TITLE_KEY in blob and SONG_BODY_KEY not in blob and SONG_KICKER in blob:
                return idx
        return None

    def _append_song_slide(
        self, library: Presentation, out: Presentation,
        title: str, body: str, label: str, warnings: list[str],
    ) -> None:
        """Copy song template slide and fill <$title>/<$body> keys.

        Falls back to code-built textbox slide when template lacks the keys.
        """
        idx = self._find_song_slide(library)
        if idx is None:
            warnings.append(f"{label}: slide de cântico sem chaves no template; usado slide de texto.")
            self._append_text_slide(out, title, body)
            return
        slide = Inserter().copy_slide(src=library, src_idx=idx, dst=out)
        Replacer().replace_slide(slide, {SONG_TITLE_KEY: title, SONG_BODY_KEY: body})

    @staticmethod
    def _find_song_slide(library: Presentation) -> int | None:
        for idx, slide in enumerate(library.slides):
            parts = []
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text:
                    parts.append(shape.text)
            blob = "\n".join(parts)
            if SONG_TITLE_KEY in blob and SONG_BODY_KEY in blob:
                return idx
        return None

    def _append_reading(
        self,
        library: Presentation,
        out: Presentation,
        block: ProgramBlock,
        label: str,
        warnings: list[str],
    ) -> None:
        """Reading renders as a text slide: subtitle + reference only.

        Biblical text lookup is disabled for now, so no verse body is
        fetched or rendered; the reference is the whole content.
        """
        reference = block.reference.strip()
        if not reference:
            warnings.append(f"{label}: leitura sem referência; ignorada.")
            return
        slide_block = ProgramBlock(
            type="text",
            subtitle=READING_SUBTITLE,
            title=reference,
        )
        self._append_text_block(library, out, slide_block, label, warnings)
        self._logger.info("Inserted reference-only slide for %s", reference)

    def _append_supper(
        self,
        library: Presentation,
        out: Presentation,
        block: ProgramBlock,
        label: str,
        warnings: list[str],
    ) -> None:
        """Communion via the unified text slide (the template has no Ceia slide).

        Title is fixed; `notes` becomes the body unless it merely repeats
        the title (the default prefill does). One slide, no warning.
        """
        notes = block.notes.strip()
        if notes and (
            SUPPER_TITLE.casefold() in notes.casefold()
            or notes.casefold() in SUPPER_TITLE.casefold()
        ):
            notes = ""
        slide_block = ProgramBlock(type="text", title=SUPPER_TITLE, body=notes)
        self._append_text_block(library, out, slide_block, label, warnings)

    @staticmethod
    def _blank_layout(prs: Presentation):
        layouts = prs.slide_layouts
        if len(layouts) > 0:
            return layouts[0]
        raise ValueError("Template sem layouts.")

    def _append_text_block(
        self, library: Presentation, out: Presentation,
        block: ProgramBlock, label: str, warnings: list[str],
    ) -> None:
        """Copy the unified text template slide and fill <$subtitle>/<$title>/<$text>.

        Template slide 2 carries all three keys, centered. Every
        combination renders exactly one slide: shapes whose placeholder
        got a blank value are removed, so the remaining content stays
        centered without gaps. A title running over more than one line
        is lifted (with the subtitle) so it never paints over the body,
        mirroring the week-18 reference. Falls back to a code-built
        text slide when the template lacks the key.
        """
        replacements = {
            TITLE_SUBTITLE_KEY: block.subtitle.strip(),
            SONG_TITLE_KEY: block.title.strip(),
            TEXT_BODY_KEY: block.body.strip(),
        }
        idx = self._find_text_slide(library)
        if idx is None:
            warnings.append(f"{label}: slide de texto sem chaves no template; usado slide simples.")
            self._append_text_slide(out, block.title, block.body, block.subtitle)
            return
        slide = Inserter().copy_slide(src=library, src_idx=idx, dst=out)
        keyed = {}
        for shape in self._placeholder_only_shapes(slide, set(replacements)):
            keyed.setdefault(shape.text.strip(), shape)
        blank = {ph for ph, value in replacements.items() if not value}
        doomed = [keyed[ph] for ph in blank if ph in keyed]
        Replacer().replace_slide(slide, replacements)
        removed = []
        for shape in doomed:
            if not shape.text.strip():
                element = shape._element
                element.getparent().remove(element)
                removed.append(shape)
        self._lift_multiline_title(keyed, removed, replacements, label, warnings)

    def _lift_multiline_title(
        self, keyed: dict, removed: list,
        replacements: dict[str, str], label: str, warnings: list[str],
    ) -> None:
        """Shift a multiline title (+subtitle) up, clear of the body box.

        The template stacks the title above the body with the body box
        starting inside the title box area, so a 2nd title line would
        cover the body text. The body box itself never moves.
        """
        title_shape = keyed.get(SONG_TITLE_KEY)
        body_shape = keyed.get(TEXT_BODY_KEY)
        if title_shape is None or body_shape is None:
            return
        if title_shape in removed or body_shape in removed:
            return
        lines = _count_wrapped_lines(replacements[SONG_TITLE_KEY], title_shape.width)
        if lines < 2:
            return
        desired = (lines - 1) * TITLE_LINE_H + TITLE_SHIFT_GAP
        shift = min(desired, max(0, title_shape.top - TITLE_TOP_FLOOR))
        if shift <= 0:
            return
        if shift < desired:
            warnings.append(f"{label}: título muito longo; pode sobrepor o texto.")
        title_shape.top -= shift
        sub_shape = keyed.get(TITLE_SUBTITLE_KEY)
        if sub_shape is not None and sub_shape not in removed:
            sub_shape.top -= shift

    @staticmethod
    def _find_text_slide(library: Presentation) -> int | None:
        for idx, slide in enumerate(library.slides):
            parts = []
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text:
                    parts.append(shape.text)
            if TEXT_BODY_KEY in "\n".join(parts):
                return idx
        return None

    @staticmethod
    def _placeholder_only_shapes(slide, placeholders: set[str]) -> list:
        """Shapes whose whole text is one of the given placeholders (recurses into groups)."""
        found = []

        def visit(shapes) -> None:
            for shape in shapes:
                if shape.shape_type == 6:  # group: recurse
                    visit(shape.shapes)
                    continue
                if not getattr(shape, "has_text_frame", False) or not shape.has_text_frame:
                    continue
                if shape.text.strip() in placeholders:
                    found.append(shape)

        visit(slide.shapes)
        return found

    def _append_text_slide(self, prs: Presentation, title: str, body: str, subtitle: str = "") -> None:
        slide = prs.slides.add_slide(self._blank_layout(prs))
        left, top, width = Inches(0.7), Inches(0.5), Inches(8.9)
        cursor = top
        if subtitle.strip():
            sub_box = slide.shapes.add_textbox(left, cursor, width, Inches(0.6))
            sub_box.text_frame.word_wrap = True
            set_text_frame_text(sub_box.text_frame, subtitle.strip())
            cursor += Inches(0.7)
        if title.strip():
            title_box = slide.shapes.add_textbox(left, cursor, width, Inches(0.9))
            title_box.text_frame.word_wrap = True
            set_text_frame_text(title_box.text_frame, title.strip())
            cursor += Inches(1.0)
        elif not subtitle.strip():
            cursor = top
        if body.strip():
            body_box = slide.shapes.add_textbox(left, cursor, width, Inches(5.0))
            body_box.text_frame.word_wrap = True
            set_text_frame_text(body_box.text_frame, body.strip())
