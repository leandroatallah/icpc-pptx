from __future__ import annotations
from dataclasses import dataclass, field

@dataclass(slots=True)
class Song:
    code: str
    title: str
    slide_idxs: list[int] = field(default_factory=list)
    is_child: bool = False
