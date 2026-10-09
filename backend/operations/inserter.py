from __future__ import annotations
import logging
from pptx import Presentation
from pptx_slide_copier import SlideCopier
from model.song import Song

class Inserter:

    def __init__(self) -> None:
        self._logger = logging.getLogger(self.__class__.__name__)

    def insert_song(self, src: Presentation, dst: Presentation, song: Song, target_idx: int) -> int:
        if not song.slide_idxs:
            self._logger.warning("Cântico %s não possui slides.", song.code)
            return 0
        dst_pos = target_idx
        copier = SlideCopier()
        for source_idx in song.slide_idxs:
            copier.copy_slide(source_prs=src, source_slide_index = source_idx, target_prs = dst, target_slide_index = dst_pos)
            self._logger.debug(f"Slide copiado. origem={source_idx} destino={dst_pos}")
            dst_pos += 1
        inserted = len(song.slide_idxs)
        self._logger.info(f"Inseridos {inserted} slides do cântico {song.code}")
        return inserted

    def append_song(self, src: Presentation, dst: Presentation, song: Song) -> int:
        """Copy all catalog slides for a song to the end of dst (program order)."""
        if not song.slide_idxs:
            self._logger.warning("Cântico %s não possui slides.", song.code)
            return 0
        copier = SlideCopier()
        for source_idx in song.slide_idxs:
            copier.copy_slide(source_prs=src, source_slide_index=source_idx, target_prs=dst)
        inserted = len(song.slide_idxs)
        self._logger.info(f"Inseridos {inserted} slides do cântico {song.code}")
        return inserted

    def copy_slide(self, src: Presentation, src_idx: int, dst: Presentation):
        """Copy one library slide (e.g. cover, supper) to the end of dst."""
        copier = SlideCopier()
        return copier.copy_slide(source_prs=src, source_slide_index=src_idx, target_prs=dst)
