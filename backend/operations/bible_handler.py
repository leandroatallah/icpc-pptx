import json
import re

BIBLE_REF = r"^(.+?)\s+(\d+):(\d+)(?:-(\d+)(?::(\d+))?)?$"

class BibleHandler:
    BIBLE_RE = re.compile(BIBLE_REF, re.IGNORECASE)

    def __init__(self, bible_file: str):
        with open(bible_file, "r", encoding="utf-8") as file:
            self.bible = json.load(file)
        self.book_map = self._build_book_map()

    def _build_book_map(self):
        mapping = {}
        for code, book in self.bible.items():
            mapping[code.upper()] = code
            mapping[book["abbrev"].upper()] = code
            mapping[book["name"].upper()] = code
        return mapping

    def get_verse(self, reference: str) -> str:
        reference = reference.strip()
        match = self.BIBLE_RE.match(reference)
        if not match:
            raise ValueError(f"Referência inválida: {reference}")
        book_name = match.group(1)
        start_chapter = int(match.group(2))
        start_verse = int(match.group(3))
        end_chapter = None
        end_verse = None
        if match.group(4):
            if match.group(5):
                end_chapter = int(match.group(4))
                end_verse = int(match.group(5))
            else:
                end_chapter = start_chapter
                end_verse = int(match.group(4))
        else:
            end_chapter = start_chapter
            end_verse = start_verse
        book_code = self.book_map.get(book_name.upper())
        if not book_code:
            raise ValueError(f"Livro não encontrado: {book_name}")
        return self._extract_range(book_code, start_chapter, start_verse, end_chapter, end_verse)

    def _extract_range(self, book_code: str, start_chapter: int, start_verse: int, end_chapter: int, end_verse: int) -> str:
        book = self.bible[book_code]
        texts = []
        for chapter in book["chapters"]:
            chapter_number = chapter["number"]
            if chapter_number < start_chapter:
                continue
            if chapter_number > end_chapter:
                break
            for verse in chapter["verses"]:
                verse_number = verse["number"]
                if chapter_number == start_chapter and verse_number < start_verse:
                    continue
                if chapter_number == end_chapter and verse_number > end_verse:
                    break
                texts.append(verse["text"])
        return " ".join(texts)
