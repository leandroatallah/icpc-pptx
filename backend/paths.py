"""Resolve bundled resource paths for dev, PyInstaller, and Tauri sidecar."""
from __future__ import annotations

import sys
from pathlib import Path


def repo_root() -> Path:
    # backend/ -> repo root (icpc-pptx/)
    return Path(__file__).resolve().parent.parent


def resource_path(relative: str) -> Path:
    """Return absolute path for a repo-relative resource.

    PyInstaller sets sys._MEIPASS; Tauri sets ICPC_RESOURCE_DIR.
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


DEFAULT_TEMPLATE = "data/ICPC_Culto_Dominical_Template.pptx"
DEFAULT_CATALOG = "data/ICPC_Canticos.pptx"
DEFAULT_BIBLE = "data/acf.json"
DEFAULT_CONFIG = "config.json"
