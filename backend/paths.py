"""Resolve bundled resource paths for dev and PyInstaller builds."""
from __future__ import annotations

import os
import sys
from pathlib import Path


def repo_root() -> Path:
    # backend/ -> repo root (icpc-pptx/)
    return Path(__file__).resolve().parent.parent


def resource_path(relative: str) -> Path:
    """Return absolute path for a repo-relative resource.

    PyInstaller sets sys._MEIPASS; ICPC_RESOURCE_DIR overrides for bundled installs.
    Fallback: repo root on disk (dev / Docker).
    """
    import os

    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base) / relative
    env_base = os.environ.get("ICPC_RESOURCE_DIR")
    if env_base:
        return Path(env_base) / relative
    return repo_root() / relative


_PATHS_CACHE: dict[str, Path] = {}


def _is_writable(directory: Path) -> bool:
    try:
        directory.mkdir(parents=True, exist_ok=True)
        probe = directory / ".icpc-write-probe"
        probe.write_text("", encoding="utf-8")
        probe.unlink()
        return True
    except OSError:
        return False


def user_data_dir() -> Path:
    """Per-user writable app-data directory (fallback for read-only installs)."""
    home = Path.home()
    if sys.platform == "darwin":
        return home / "Library" / "Application Support" / "ICPC"
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA") or str(home)) / "ICPC"
    return Path(os.environ.get("XDG_DATA_HOME") or str(home / ".local" / "share")) / "ICPC"


def data_dir() -> Path:
    """Writable directory for mutable replicas (SQLite).

    Prefers `data/` next to the resources (dev/repo). When that location is
    read-only (packaged desktop builds, where bundled resources cannot be
    written) or `ICPC_DATA_DIR` is set, use a writable directory instead.
    Without this, SQLite raises "unable to open database file".
    """
    cached = _PATHS_CACHE.get("data_dir")
    if cached is not None:
        return cached
    override = os.environ.get("ICPC_DATA_DIR")
    if override:
        chosen = Path(override)
    else:
        primary = resource_path("data")
        chosen = primary if _is_writable(primary) else user_data_dir()
    chosen.mkdir(parents=True, exist_ok=True)
    _PATHS_CACHE["data_dir"] = chosen
    return chosen


DEFAULT_TEMPLATE = "data/ICPC_Culto_Dominical_Template.pptx"
DEFAULT_BIBLE = "data/acf.json"
DEFAULT_CONFIG = "config.json"
