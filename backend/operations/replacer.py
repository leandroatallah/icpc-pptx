from __future__ import annotations
import logging
from copy import deepcopy
from pptx import Presentation
from pptx.oxml.ns import qn
from pptx.oxml.text import CT_RegularTextRun
from pptx.oxml.xmlchemy import OxmlElement


def split_lines(text: str) -> list[str]:
    """Split on newlines after normalizing CRLF/CR to LF."""
    return text.replace("\r\n", "\n").replace("\r", "\n").split("\n")


def _append_break_runs(run, lines: list[str]) -> None:
    """Insert sibling <a:br/> + <a:r> elements after run, one per line.

    DrawingML allows a single <a:t> per <a:r>; line breaks are <a:br/>
    siblings of <a:r> under <a:p>. Appending <a:br/>/<a:t> *inside* the
    run is schema-invalid: strict importers (Google Slides) drop the run
    and render tofu (■). Cloned runs keep the original rPr formatting.
    """
    if not lines:
        return
    r_elm = run._r
    p_elm = r_elm.getparent()
    pos = list(p_elm).index(r_elm)
    for line in lines:
        pos += 1
        p_elm.insert(pos, OxmlElement("a:br"))
        new_r = deepcopy(r_elm)
        t_elm = new_r.find(qn("a:t"))
        if t_elm is None:
            t_elm = OxmlElement("a:t")
            new_r.append(t_elm)
        t_elm.text = CT_RegularTextRun._escape_ctrl_chars(line)
        pos += 1
        p_elm.insert(pos, new_r)


def set_run_text(run, text: str) -> None:
    """Assign run content, converting newlines to valid <a:br/> breaks."""
    lines = split_lines(text)
    run.text = lines[0]
    _append_break_runs(run, lines[1:])


def set_text_frame_text(text_frame, text: str) -> None:
    """Assign text-frame content, converting newlines to line breaks."""
    lines = split_lines(text)
    text_frame.text = lines[0]
    paragraph = text_frame.paragraphs[0]
    for line in lines[1:]:
        paragraph.add_line_break()
        paragraph.add_run().text = line

class Replacer:

    def __init__(self) -> None:
        self._logger = logging.getLogger(self.__class__.__name__)

    def replace(self, presentation: Presentation, replacements: dict[str, str]) -> None:
        for slide in presentation.slides:
            self.replace_slide(slide, replacements)

    def replace_slide(self, slide, replacements: dict[str, str]) -> None:
        for shape in slide.shapes:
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
                set_run_text(run, new_text)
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
        lines = split_lines(replaced_text)
        paragraph.text = lines[0]
        if len(lines) == 1:
            return
        _append_break_runs(paragraph.runs[0], lines[1:])
