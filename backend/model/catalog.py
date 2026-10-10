from __future__ import annotations
from dataclasses import dataclass, field
from model.song import Song

@dataclass(slots=True)
class Catalog:
    songs: dict[str, Song] = field(default_factory=dict)

    def add_song(self, song: Song) -> None:
        if song.code in self.songs:
            raise ValueError(f"Cântico duplicado encontrado: {song.code}")
        self.songs[song.code] = song

    @property
    def total(self) -> int:
        return len(self.songs)


    def get_song(self, code: str) -> Song:
        if code not in self.songs:
            raise KeyError(f"Cântico não encontrado: {code}")
        return self.songs[code]
