"""Entry point for PyInstaller-bundled Calibre MCP web backend."""

import os
import sys
from pathlib import Path

os.environ.setdefault("MCP_USE_HTTP", "false")

if getattr(sys, "frozen", False):
    # PyInstaller maps webapp/backend/app -> app, src/calibre_mcp -> calibre_mcp
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    base_str = str(base)
    sys.path.insert(0, base_str)
    os.environ["PYTHONPATH"] = base_str
else:
    root = Path(__file__).resolve().parent
    backend = root / "webapp" / "backend"
    src = root / "src"
    sys.path.insert(0, str(backend))
    sys.path.insert(0, str(src))
    os.chdir(backend)
    os.environ["PYTHONPATH"] = os.pathsep.join([str(src), str(backend)])


def _ensure_runtime_deps() -> None:
    import _datetime  # noqa: F401
    import _strptime  # noqa: F401
    import netrc  # noqa: F401
    import sqlite3  # noqa: F401

    import cachetools  # noqa: F401
    import fastmcp  # noqa: F401
    import h11  # noqa: F401

    try:
        import httptools  # noqa: F401
    except ImportError:
        pass


def _run_stdio() -> None:
    _ensure_runtime_deps()
    from calibre_mcp.__main__ import run

    run()


def _run_http() -> None:
    _ensure_runtime_deps()
    import uvicorn
    from app.main import app

    from calibre_mcp.runtime import backend_port

    port = backend_port()
    if os.environ.get("CALIBRE_TAURI"):
        host = "127.0.0.1"  # the desktop app is for this computer only
    else:
        host = os.environ.get("HOST") or os.environ.get("MCP_HOST") or "127.0.0.1"
    uvicorn.run(
        app,
        host=host,
        port=port,
        log_level="info",
    )


if __name__ == "__main__":
    use_stdio = "--stdio" in sys.argv or os.environ.get("MCP_TRANSPORT", "").lower() == "stdio"
    if use_stdio:
        _run_stdio()
    else:
        _run_http()
