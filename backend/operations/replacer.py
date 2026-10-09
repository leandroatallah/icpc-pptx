from __future__ import annotations
import logging
from pptx import Presentation

class Replacer:

    def __init__(self) -> None:
        self._logger = logging.getLogger(self.__class__.__name__)

    def replace(self, presentation: Presentation, replacements: dict[str, str]) -> None:
        for slide in presentation.slides:
            for shape in slide.shapes:
                self._replace_in_shape(shape, replacements)
            if slide.has_notes_slide and slide.notes_slide:
                for shape in slide.notes_slide.shapes:
                    self._replace_in_shape(shape, replacements)

    def _replace_in_shape(self, shape, replacements: dict[str, str]) -> None:
        if shape.shape_type == 6:  # group: recurse into members
            for member in shape.shapes:
                self._replace_in_shape(member, replacements)
            return
        if shape.has_table:
            for row in shape.table.rows:
                for cell in row.cells:
                    for paragraph in cell.text_frame.paragraphs:
                        self._replace_runs_only(paragraph, replacements)
            return
        if not hasattr(shape, "has_text_frame"):
            return
        if not shape.has_text_frame:
            return
        for paragraph in shape.text_frame.paragraphs:
            self._replace_runs_only(paragraph, replacements)

    def _replace_runs_only(self, paragraph, replacements: dict[str, str]) -> None:
        """Prefer run-level replacement (preserves formatting).

        Paragraph-level fallback fires only when the placeholder spans
        multiple runs (no single run contains it).
        """
        replaced_any = False
        for run in paragraph.runs:
            if not run.text:
                continue
            original_text = run.text
            new_text = original_text
            for placeholder, value in replacements.items():
                if placeholder in new_text:
                    new_text = new_text.replace(placeholder, str(value))
            if new_text != original_text:
                self._logger.debug("Placeholder substituído: '%s' -> '%s'", original_text, new_text)
                run.text = new_text
                replaced_any = True
        if not replaced_any:
            self._replace_in_paragraph_text(paragraph, replacements)

    def _replace_in_paragraph_text(self, paragraph, replacements: dict[str, str]) -> None:
        full_text = paragraph.text
        if not full_text:
            return
        replaced_text = full_text
        replaced = False
        for placeholder, value in replacements.items():
            if placeholder in replaced_text:
                replaced_text = replaced_text.replace(placeholder, str(value))
                replaced = True
        if not replaced:
            return
        paragraph.text = replaced_text
