"""Where this user's Calibre libraries live.

Single place that answers "which directory holds the libraries?" from configuration.
There is deliberately NO machine-specific default here: the author's own library
path used to be hardcoded in nine modules, which made discovery return nothing on
every other machine (issue #8).

Resolution order:
1. CALIBRE_BASE_PATH    - a directory whose direct children are Calibre libraries.
2. CALIBRE_LIBRARY_PATH - one library (it contains metadata.db), or a directory of them.

Values are read from the environment at call time, so the repo-root .env that
config.py / server.py load is honoured regardless of import order.
"""

from __future__ import annotations

import os
from pathlib import Path


def _env_path(name: str) -> Path | None:
    raw = os.environ.get(name, "").strip().strip('"').strip("'")
    # Claude Desktop hands over an optional setting that was left empty as "" or unexpanded.
    return Path(raw).expanduser() if raw and not raw.startswith("${") else None


def configured_library_path() -> Path | None:
    """CALIBRE_LIBRARY_PATH, or None when it is missing or empty."""
    return _env_path("CALIBRE_LIBRARY_PATH")


def active_library_dir() -> Path | None:
    """The library that is open right now, or None when no library is open.

    Every read uses the open database. Whatever writes to a library, or builds a
    file path in one, has to use this too: a fresh CalibreConfig knows nothing about
    manage_libraries(operation="switch"), so asking it sent writes and permanent
    deletes to a different library than the one the caller was looking at.
    """
    from .db.database import get_database

    try:
        current = get_database().get_current_path()
    except RuntimeError:
        return None
    if not current:
        return None
    folder = Path(current).parent
    return folder if (folder / "metadata.db").exists() else None


def configured_base_dir() -> Path | None:
    """The directory whose direct children are libraries, or None if not configured."""
    base = _env_path("CALIBRE_BASE_PATH")
    if base is not None:
        return base
    lib = _env_path("CALIBRE_LIBRARY_PATH")
    if lib is not None and not (lib / "metadata.db").exists():
        return lib  # a directory of libraries rather than a single library
    return None


def discover_local_libraries() -> dict[str, Path]:
    """Shallow scan: {library name: path} for every configured local library.

    One level only. rglob on a large NAS share is slow and unnecessary, Calibre
    libraries are direct children of the base directory.
    """
    found: dict[str, Path] = {}
    base = configured_base_dir()
    if base is not None and base.is_dir():
        try:
            children = sorted(base.iterdir())
        except OSError:
            children = []
        for item in children:
            if item.is_dir() and (item / "metadata.db").exists():
                found[item.name] = item
    single = _env_path("CALIBRE_LIBRARY_PATH")
    if single is not None and (single / "metadata.db").exists():
        found.setdefault(single.name, single)
    return found
