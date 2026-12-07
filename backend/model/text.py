from __future__ import annotations
from dataclasses import dataclass, field


@dataclass(slots=True)
class Text:
    code: str
    title: str
    body: str = ""
    subtitle: str = ""
    updated_at: str = ""
