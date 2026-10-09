from __future__ import annotations
import logging
from pptx import Presentation

class Remover:
    def __init__(self) -> None:
        self._logger = logging.getLogger(self.__class__.__name__)

    def remove_slides(self, prs: Presentation, slide_numbers: list[int]) -> None:
        if not slide_numbers:
            return
        slide_count = len(prs.slides)
        normalized_numbers = sorted(set(slide_numbers), reverse=True)
        for slide_number in normalized_numbers:
            self._validate_slide_number(slide_number, slide_count)
            self._remove_slide(prs, slide_number-1)
            self._logger.info(f"Slide removido: {slide_number}")

    def _validate_slide_number(self, slide_number: int, total_slides: int) -> None:
        if slide_number < 1:
            raise ValueError(f"Slide inválido: {slide_number}")
        if slide_number > total_slides:
            raise ValueError(f"Slide {slide_number} não existe (total={total_slides})")

    def _remove_slide(self, prs: Presentation, idx: int) -> None:
        slide_ids = prs.slides._sldIdLst
        slide_id = list(slide_ids)[idx]
        slide_ids.remove(slide_id)
