"""Where this copy of the server runs: installed app or source checkout.

The installed desktop app has its own port and its own data folder, so it can run
next to a source checkout without the two talking to, or writing over, each other.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

DEV_PORT = 10720
INSTALLED_PORT = 11328


def is_installed() -> bool:
    """True inside the packaged backend exe."""
    return bool(getattr(sys, "frozen", False))


def backend_port() -> int:
    """The port of the web backend that belongs to this copy."""
    names = ["PORT", "MCP_PORT", "WEB_PORT"]
    if os.environ.get("CALIBRE_TAURI"):
        # The desktop app says MCP_PORT; a PORT from a copied .env must not win.
        names = ["MCP_PORT", "PORT", "WEB_PORT"]
    for name in names:
        raw = os.environ.get(name, "").strip()
        if raw.isdigit():
            return int(raw)
    return INSTALLED_PORT if is_installed() else DEV_PORT


def data_dir() -> Path:
    """Folder for settings and logs: the repo root, or a per-user folder when installed."""
    configured = os.environ.get("CALIBRE_MCP_DATA_DIR", "").strip()
    if configured:
        return Path(configured)
    if is_installed():
        return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "calibre-mcp"
    return Path(__file__).resolve().parents[2]
