"""Writes and file paths follow the library that is open.

Regression: after manage_libraries(operation="switch") reads came from the new
library while add, update and permanent delete still went to the old one.
"""

import asyncio
import importlib
import shutil
from pathlib import Path

import pytest

from calibre_mcp.db.database import close_database, get_database
from calibre_mcp.library_paths import active_library_dir
from calibre_mcp.tools.book_management import calibredb_runner
from calibre_mcp.tools.files.file_operations import download_book_helper
from calibre_mcp.tools.library.library_management import switch_library_helper


@pytest.fixture
def two_libraries(tmp_path, monkeypatch, test_library_path):
    """Two libraries under one base folder, as Calibre users keep them."""
    for name in ("Alpha", "Beta Two"):
        shutil.copytree(test_library_path, tmp_path / name)
    monkeypatch.setenv("CALIBRE_BASE_PATH", str(tmp_path))
    monkeypatch.delenv("CALIBRE_LIBRARY_PATH", raising=False)
    close_database()
    yield tmp_path
    close_database()


@pytest.mark.parametrize("module", ["add_book", "update_book", "delete_book"])
def test_writes_go_to_the_open_library(two_libraries, module):
    get_library_path = importlib.import_module(f"calibre_mcp.tools.book_management.{module}")._get_library_path
    for name in ("Beta Two", "Alpha", "Beta Two"):
        asyncio.run(switch_library_helper(name))
        assert Path(get_database().get_current_path()).parent.name == name
        assert get_library_path().name == name


def test_download_finds_the_file_in_the_open_library(two_libraries):
    asyncio.run(switch_library_helper("Beta Two"))
    result = asyncio.run(download_book_helper(1, "EPUB"))
    assert Path(result["file_path"]).is_file()
    assert (two_libraries / "Beta Two") in Path(result["file_path"]).parents


def test_no_open_library():
    close_database()
    assert active_library_dir() is None


def test_content_server_fallback_names_the_library(monkeypatch):
    """A locked library is written through the server, but never to its default library."""
    calls = []

    class Done:
        def __init__(self, code, err=b""):
            self.returncode, self.stdout, self.stderr = code, b"", err

    def fake_run(cmd, **_kwargs):
        calls.append(cmd)
        return Done(1, b"Another calibre program is running") if len(calls) == 1 else Done(0)

    monkeypatch.setattr(calibredb_runner, "find_calibredb", lambda: "calibredb")
    monkeypatch.setattr(calibredb_runner, "content_server_target", lambda: ("http://127.0.0.1:1", None, None))
    monkeypatch.setattr(calibredb_runner.subprocess, "run", fake_run)

    result = calibredb_runner.run_calibredb_sync(["remove", "1"], lib_path=Path("Beta Two"))

    assert result.via == "content_server"
    assert calls[1][:3] == ["calibredb", "--with-library", "http://127.0.0.1:1/#Beta_Two"]
