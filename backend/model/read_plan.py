from __future__ import annotations
from dataclasses import dataclass

@dataclass(slots=True)
class ReadPlan:
    reference: str
    verse_text: str
    target_idx: int

    def __post_init__(self) -> None:
        if self.target_idx < 0:
            raise ValueError("target_slide_index não pode ser negativo.")
