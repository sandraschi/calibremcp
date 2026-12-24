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

import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)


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


async def open_default_library() -> Path | None:
    """Open the library this user works with, and return its folder (None: none found).

    Order: the library chosen last with manage_libraries, the configured one, the one
    Calibre has open, the first one found.
    """
    from .config import CalibreConfig
    from .config_discovery import get_active_calibre_library
    from .db.database import init_database
    from .server import storage

    config = CalibreConfig()
    if config.auto_discover_libraries:
        config.discover_libraries()
    found = config.discovered_libraries or {}

    candidates: list[Path] = []
    try:
        chosen = await storage.get_current_library() if storage else None
        if chosen in found:
            candidates.append(Path(found[chosen].path))
    except Exception:
        logger.debug("Could not read the library chosen last", exc_info=True)
    if config.local_library_path:
        candidates.append(Path(config.local_library_path))
    active = get_active_calibre_library()
    if active:
        candidates.append(Path(active.path))
    candidates.extend(Path(info.path) for info in found.values())

    for folder in candidates:
        if (folder / "metadata.db").exists():
            init_database(str((folder / "metadata.db").absolute()), echo=False, force=True)
            logger.info("Opened library: %s", folder)
            return folder
    return None
