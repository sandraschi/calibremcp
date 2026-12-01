"""Issue #8: library discovery follows configuration, never a machine-specific path."""

from __future__ import annotations

from pathlib import Path

import pytest

from calibre_mcp import library_paths


def _library(parent: Path, name: str) -> Path:
    lib = parent / name
    lib.mkdir(parents=True)
    (lib / "metadata.db").write_bytes(b"")
    return lib


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CALIBRE_BASE_PATH", raising=False)
    monkeypatch.delenv("CALIBRE_LIBRARY_PATH", raising=False)


def test_nothing_configured_finds_nothing() -> None:
    assert library_paths.configured_base_dir() is None
    assert library_paths.discover_local_libraries() == {}


def test_base_path_lists_direct_child_libraries(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    a = _library(tmp_path, "Main")
    b = _library(tmp_path, "Comics")
    (tmp_path / "not-a-library").mkdir()
    monkeypatch.setenv("CALIBRE_BASE_PATH", f'"{tmp_path}"')  # quoted, as written in .env files

    assert library_paths.configured_base_dir() == tmp_path
    assert library_paths.discover_local_libraries() == {"Comics": b, "Main": a}


def test_library_path_pointing_at_one_library(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    lib = _library(tmp_path, "Calibre")
    _library(tmp_path, "Sibling")
    monkeypatch.setenv("CALIBRE_LIBRARY_PATH", str(lib))

    assert library_paths.configured_base_dir() is None
    assert library_paths.discover_local_libraries() == {"Calibre": lib}


def test_library_path_pointing_at_a_directory_of_libraries(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    lib = _library(tmp_path, "Calibre")
    monkeypatch.setenv("CALIBRE_LIBRARY_PATH", str(tmp_path))

    assert library_paths.discover_local_libraries() == {"Calibre": lib}


def test_missing_base_path_is_not_an_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CALIBRE_BASE_PATH", str(tmp_path / "does-not-exist"))

    assert library_paths.discover_local_libraries() == {}
