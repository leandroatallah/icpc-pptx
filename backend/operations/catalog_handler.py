from __future__ import annotations
import logging
import re
from pptx import Presentation
from model.catalog import Catalog
from model.song import Song

SONG_HEADER_RE = r"C[ÂA]NTICO\s+(A\d+|C\d+)"

class CatalogHandler:
    SONG_HEADER_RE = re.compile(SONG_HEADER_RE, re.IGNORECASE)

    def __init__(self, catalog_prs: Presentation) -> None:
        self._logger = logging.getLogger(self.__class__.__name__)
        self._catalog = self._build(catalog_prs)

    def _build(self, catalog_prs) -> Catalog:
        songs = self._extract_songs(catalog_prs)
        catalog = Catalog()
        for song in songs:
            catalog.add_song(song)
        self._logger.info(f"Indexados {catalog.total} cânticos ({catalog.total_adult} adultos, {catalog.total_child} infantis).")
        return catalog

    @staticmethod
    def _extract_slide_text(slide):
        texts = []
        for shape in slide.shapes:
            if hasattr(shape, "text") and shape.text:
                texts.append(shape.text)
        return "\n".join(texts)

    def _extract_songs(self, presentation: Presentation) -> list:
        songs = []
        marker = {'id': None}
        for idx, slide in enumerate(list(presentation.slides)):
            text = self._extract_slide_text(slide)
            if not text:
                continue
            match = self.SONG_HEADER_RE.search(text)
            if not match:
                continue
            song_id = match.group(1).upper()
            if marker['id'] == song_id:
                marker['slides'].append(idx)
            else:
                if marker['id']:
                    song = Song(
                        code=marker["id"],
                        title=marker["title"],
                        slide_idxs=marker["slides"],
                        is_child=marker["id"].startswith("C")
                    )
                    songs.append(song)
                lines = text.splitlines()[1:]
                # Header slide itself excluded: only lyrics slides go to output.
                marker = {
                    'id': song_id,
                    'title': "".join(lines),
                    'slides': [],
                }
        if marker.get('id'):
            song = Song(
                code=marker["id"],
                title=marker["title"],
                slide_idxs=marker["slides"],
                is_child=marker["id"].startswith("C")
            )
            songs.append(song)
        return songs

    def get_song(self, code: str) -> Song:
        normalized_code = code.upper().strip()
        return self._catalog.get_song(normalized_code)

    def get_adult_song(self, number: int) -> Song:
        return self.get_song(f"A{number}")

    def get_child_song(self, song_number: int) -> Song:
        return self.get_song(f"C{song_number}")
