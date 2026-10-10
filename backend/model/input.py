from __future__ import annotations
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

_SONG_CODE_RE = re.compile(r"^[AC]\d+$", re.IGNORECASE)


def slugify(title: str, limit: int = 60) -> str:
    """ASCII filename slug from a free-text title. Never empty."""
    normalized = unicodedata.normalize("NFD", title or "")
    ascii_only = "".join(c for c in normalized if unicodedata.category(c) != "Mn")
    slug = re.sub(r"[^A-Za-z0-9]+", "_", ascii_only).strip("_")
    slug = re.sub(r"_+", "_", slug)[:limit].strip("_")
    return slug or "Culto"


@dataclass(slots=True)
class ProgramBlock:
    type: str
    song_id: int | str | None = None
    is_kids: bool = False
    custom_title: str = ""
    paragraphs: list[str] = field(default_factory=list)
    reference: str = ""
    title: str = ""
    subtitle: str = ""
    body: str = ""
    notes: str = ""

    @property
    def is_blank_song(self) -> bool:
        return self.type == "song" and self.song_id is None

    def catalog_code(self) -> str:
        """Canonical catalog code (e.g. 'A23', 'C3') for a non-blank song."""
        if self.type != "song" or self.song_id is None:
            raise ValueError("Bloco não é um cântico do catálogo.")
        raw = str(self.song_id).strip()
        if _SONG_CODE_RE.match(raw):
            return raw.upper()
        if re.fullmatch(r"\d+", raw):
            return f"{'C' if self.is_kids else 'A'}{int(raw)}"
        raise ValueError(f"Cântico inválido: {self.song_id}")


@dataclass(slots=True)
class Input:
    output_file: str
    title: str
    program: list[ProgramBlock] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Input":
        if not isinstance(data, dict):
            raise ValueError("Secção 'data' inválida: esperado um objeto.")
        title = str(data.get("title", "") or "")
        program_raw = data.get("program")
        if not isinstance(program_raw, list):
            raise ValueError("Campo obrigatório em falta: program (lista ordenada de blocos).")
        program = [cls._parse_block(item, index) for index, item in enumerate(program_raw)]
        return cls(
            output_file=f"ICPC_{slugify(title)}.pptx",
            title=title,
            program=program,
        )

    @staticmethod
    def _parse_block(item: Any, index: int) -> ProgramBlock:
        label = f"Bloco {index + 1}"
        if not isinstance(item, dict):
            raise ValueError(f"{label}: esperado um objeto com 'type'.")
        block_type = item.get("type")
        if block_type == "song":
            song_id = item.get("songId")
            if song_id is not None and not isinstance(song_id, (int, str)):
                raise ValueError(f"{label}: 'songId' inválido.")
            if isinstance(song_id, str) and not song_id.strip():
                song_id = None
            paragraphs = item.get("paragraphs", [])
            if paragraphs is None:
                paragraphs = []
            if not isinstance(paragraphs, list):
                raise ValueError(f"{label}: 'paragraphs' deve ser uma lista.")
            return ProgramBlock(
                type="song",
                song_id=song_id,
                is_kids=item.get("isKids") is True,
                custom_title=str(item.get("customTitle", "") or ""),
                paragraphs=[str(p) for p in paragraphs],
            )
        if block_type == "reading":
            return ProgramBlock(type="reading", reference=str(item.get("reference", "") or ""))
        if block_type == "title":
            # Compat: formato antigo funde-se no bloco único "text".
            return ProgramBlock(
                type="text",
                title=str(item.get("title", "") or ""),
                subtitle=str(item.get("subtitle", "") or ""),
                body=str(item.get("body", "") or ""),
            )
        if block_type == "text":
            return ProgramBlock(
                type="text",
                title=str(item.get("title", "") or ""),
                subtitle=str(item.get("subtitle", "") or ""),
                body=str(item.get("body", "") or ""),
            )
        if block_type == "supper":
            return ProgramBlock(type="supper", notes=str(item.get("notes", "") or ""))
        if block_type == "kyrie":
            # Compat: o template não tem mais slides de Kyrie. O Kyrie entra
            # pelo bloco preenchido (prefill) e equivale ao cântico A3,
            # exatamente como a importação legada do frontend já faz.
            return ProgramBlock(type="song", song_id="A3")
        raise ValueError(f"{label}: tipo desconhecido: {block_type!r}.")

    def to_dict(self) -> dict[str, Any]:
        return {
            "output_file": self.output_file,
            "title": self.title,
            "program": [
                {
                    "type": b.type,
                    "songId": b.song_id,
                    "isKids": b.is_kids,
                    "customTitle": b.custom_title,
                    "paragraphs": b.paragraphs,
                    "reference": b.reference,
                    "title": b.title,
                    "subtitle": b.subtitle,
                    "body": b.body,
                    "notes": b.notes,
                }
                for b in self.program
            ],
        }
