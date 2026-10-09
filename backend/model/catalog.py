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

    @property
    def total_adult(self) -> int:
        songs = [song for song in self.songs.values() if not song.is_child]
        return len(songs)

    @property
    def total_child(self) -> int:
        songs = [song for song in self.songs.values() if song.is_child]
        return len(songs)

    def get_song(self, code: str) -> Song:
        if code not in self.songs:
            raise KeyError(f"Cântico não encontrado: {code}")
        return self.songs[code]
