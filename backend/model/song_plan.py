from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any
from model.song import Song

@dataclass(slots=True)
class SongPlan:
    song: Song
    target_idx: int
    source_idxs: list[int] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.target_idx < 0:
            raise ValueError("target_slide_index não pode ser negativo.")
        if not self.source_idxs:
            self.source_idxs = list(self.song.slide_idxs)
        if not self.source_idxs:
            raise ValueError(f"O cântico {self.song.code} não possui slides associados.")
