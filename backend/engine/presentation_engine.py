from __future__ import annotations
import logging
from pathlib import Path
from pptx import Presentation
from pptx.util import Inches
from argparse import Namespace
from model.input import Input, ProgramBlock
from operations.bible_handler import BibleHandler
from operations.inserter import Inserter

SUPPER_TEXT = "celebração da ceia do senhor"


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
        bible = BibleHandler(self._bible_file)

        out = Presentation(self._template_file)
        self._clear_slides(out)
        self._append_cover(library, out, data.title)

        for position, block in enumerate(data.program, start=1):
            label = f"Bloco {position}"
            if block.type == "song":
                if block.is_blank_song:
                    self._append_blank_song(out, block, label, warnings)
                else:
                    self._append_text_song(out, block, label, warnings)
            elif block.type == "reading":
                self._append_reading(out, bible, block, label, warnings)
            elif block.type == "title":
                if not block.title.strip() and not block.subtitle.strip():
                    warnings.append(f"{label}: título vazio.")
                self._append_text_slide(out, block.title, block.subtitle)
            elif block.type == "text":
                if not block.body.strip():
                    warnings.append(f"{label}: texto vazio.")
                self._append_text_slide(out, block.title, block.body)
            elif block.type == "supper":
                self._append_supper(library, out, block, label, warnings)
            else:  # pragma: no cover - Input.from_dict rejects unknown types
                warnings.append(f"{label}: tipo desconhecido '{block.type}'; ignorado.")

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

    def _append_text_song(self, out, block: ProgramBlock, label: str, warnings: list[str]) -> None:
        """Render catalog song from SQLite text. No PPTX injection."""
        code = block.catalog_code()
        song = self._lookup_song(code)
        if song is None:
            raise KeyError(f"Cântico não encontrado: {code} ({label})")
        heading = song.title.strip() or f"Cântico {code}"
        if not song.paragraphs:
            warnings.append(f'{label}: cântico "{heading}" sem letra em texto; slide mantido só com título.')
            self._append_text_slide(out, heading, "")
            return
        for number, paragraph in enumerate(song.paragraphs, start=1):
            title = heading if number == 1 else f"{heading} (cont.)"
            self._append_text_slide(out, title, paragraph)

    @staticmethod
    def _clear_slides(prs: Presentation) -> None:
        sld_id_lst = prs.slides._sldIdLst
        for _ in list(sld_id_lst):
            sld_id_lst.remove(list(sld_id_lst)[0])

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
        self, out: Presentation, block: ProgramBlock, label: str, warnings: list[str]
    ) -> None:
        title = block.custom_title.strip() or "Cântico"
        bodies = [p for p in (block.paragraphs or []) if p.strip()]
        if not block.custom_title.strip():
            warnings.append(f"{label}: cântico em branco sem título.")
        if not bodies:
            warnings.append(f"{label}: cântico em branco sem texto.")
            self._append_text_slide(out, title, "")
            return
        for number, paragraph in enumerate(bodies, start=1):
            heading = title if number == 1 else f"{title} (cont.)"
            self._append_text_slide(out, heading, paragraph)

    def _append_reading(
        self,
        out: Presentation,
        bible: BibleHandler,
        block: ProgramBlock,
        label: str,
        warnings: list[str],
    ) -> None:
        reference = block.reference.strip()
        if not reference:
            warnings.append(f"{label}: leitura sem referência; ignorada.")
            return
        try:
            verse_text = bible.get_verse(reference)
        except ValueError as exc:
            warnings.append(str(exc) + f" ({label}; slide mantido só com referência).")
            self._append_text_slide(out, reference, "")
            return
        if not verse_text.strip():
            warnings.append(f"{label} ({reference}) sem texto; slide mantido só com referência.")
            self._append_text_slide(out, reference, "")
            return
        for number, chunk in enumerate(self._split_verse_text(verse_text), start=1):
            heading = reference if number == 1 else f"{reference} (cont.)"
            self._append_verse_slide(out, heading, chunk)
        self._logger.info("Inserted verse slide(s) for %s", reference)

    def _append_supper(
        self,
        library: Presentation,
        out: Presentation,
        block: ProgramBlock,
        label: str,
        warnings: list[str],
    ) -> None:
        idx = self._find_supper_slide(library)
        if idx is None:
            warnings.append(f"{label}: slide da ceia não existe no template; usado slide de texto.")
            self._append_text_slide(out, "Celebração da Ceia", block.notes)
            return
        inserter = Inserter()
        slide = inserter.copy_slide(src=library, src_idx=idx, dst=out)
        if block.notes.strip():
            self._add_notes_box(slide, block.notes.strip())

    @staticmethod
    def _find_supper_slide(library: Presentation) -> int | None:
        for idx, slide in enumerate(library.slides):
            parts = []
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text:
                    parts.append(shape.text)
            if SUPPER_TEXT in "\n".join(parts).lower():
                return idx
        return None

    @staticmethod
    def _blank_layout(prs: Presentation):
        layouts = prs.slide_layouts
        if len(layouts) > 0:
            return layouts[0]
        raise ValueError("Template sem layouts.")

    def _append_text_slide(self, prs: Presentation, title: str, body: str) -> None:
        slide = prs.slides.add_slide(self._blank_layout(prs))
        left, top, width = Inches(0.7), Inches(0.5), Inches(8.9)
        if title.strip():
            title_box = slide.shapes.add_textbox(left, top, width, Inches(0.9))
            title_box.text_frame.word_wrap = True
            title_box.text_frame.text = title.strip()
            body_top = Inches(1.5)
        else:
            body_top = top
        if body.strip():
            body_box = slide.shapes.add_textbox(left, body_top, width, Inches(5.0))
            body_box.text_frame.word_wrap = True
            body_box.text_frame.text = body.strip()

    def _append_verse_slide(self, prs: Presentation, title: str, body: str) -> None:
        self._append_text_slide(prs, title, body)

    @staticmethod
    def _add_notes_box(slide, notes: str) -> None:
        box = slide.shapes.add_textbox(Inches(0.7), Inches(6.0), Inches(8.9), Inches(0.9))
        box.text_frame.word_wrap = True
        box.text_frame.text = notes

    @staticmethod
    def _split_verse_text(text: str, limit: int = 450) -> list[str]:
        words = text.split()
        chunks: list[str] = []
        current: list[str] = []
        for word in words:
            candidate = (" ".join(current) + " " + word).strip()
            if len(candidate) > limit and current:
                chunks.append(" ".join(current))
                current = [word]
            else:
                current.append(word)
        if current:
            chunks.append(" ".join(current))
        return chunks or [text]
