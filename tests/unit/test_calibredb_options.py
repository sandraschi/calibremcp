"""What the book tools pass to calibredb: only options that calibredb really has."""

import re
import shutil
import sqlite3
from pathlib import Path

import pytest

from calibre_mcp.tools.book_management import calibredb_runner
from calibre_mcp.tools.book_management.add_book import add_book_helper
from calibre_mcp.tools.book_management.calibredb_runner import CalibredbResult
from calibre_mcp.tools.book_management.delete_book import delete_book_helper
from calibre_mcp.tools.book_management.update_book import update_book_helper
from calibre_mcp.tools.compat import MCPServerError

# From `calibredb <command> --help`, Calibre 9.20. --library-path is added by the runner.
OPTIONS = {
    "add": {"--duplicates", "--title", "--authors", "--isbn", "--tags", "--series", "--series-index", "--languages"},
    "remove": {"--permanent"},
    "set_metadata": {"--field"},
}


@pytest.fixture
def calls(monkeypatch):
    seen = []

    async def fake(args, lib_path=None, timeout=0):
        seen.append(list(args))
        return CalibredbResult(0, "Added book ids: 1", "", via="direct")

    monkeypatch.setattr(calibredb_runner, "run_calibredb", fake)
    for module in ("add_book", "delete_book", "update_book"):
        monkeypatch.setattr(f"calibre_mcp.tools.book_management.{module}._find_calibredb", lambda: "calibredb")
    yield seen
    for args in seen:
        used = {a for a in args if re.fullmatch(r"--[a-z-]+", a)}
        assert used <= OPTIONS[args[0]], args


@pytest.fixture
def book(tmp_path) -> str:
    path = tmp_path / "book.txt"
    path.write_text("text")
    return str(path)


@pytest.mark.asyncio
async def test_add(calls, book, test_library):
    library = str(test_library["path"])
    metadata = {"authors": ["Ann One", "Bob Two"], "publisher": "P", "rating": 4, "isbn": "9780306406157"}
    added = await add_book_helper(book, metadata=metadata, fetch_metadata=False, library_path=library)
    assert added["id"] == "1"
    assert calls[0][calls[0].index("--authors") + 1] == "Ann One & Bob Two"
    assert calls[1] == ["set_metadata", "1", "--field", "publisher:P", "--field", "rating:4"]


@pytest.mark.asyncio
async def test_add_does_not_convert(calls, book, test_library):
    with pytest.raises(MCPServerError, match="manage_files"):
        await add_book_helper(book, convert_to="epub", library_path=str(test_library["path"]))
    assert calls == []


@pytest.mark.asyncio
@pytest.mark.parametrize(("delete_files", "options"), [(True, ["--permanent"]), (False, [])])
async def test_delete(calls, test_library, delete_files, options):
    library = str(test_library["path"])
    await delete_book_helper("1", delete_files=delete_files, force=True, library_path=library)
    assert calls == [["remove", "1", *options]]


@pytest.mark.asyncio
async def test_update(calls, book, test_library, tmp_path):
    library = Path(shutil.copytree(test_library["path"], tmp_path / "library"))
    db = sqlite3.connect(library / "metadata.db")
    db.execute("DELETE FROM identifiers WHERE book = 1")
    db.execute("INSERT INTO identifiers (book, type, val) VALUES (1, 'doi', '10.1/x'), (1, 'isbn', 'old')")
    db.commit()
    db.close()

    metadata = {"authors": ["Ann One", "Bob Two"], "isbn": "9780306406157"}
    await update_book_helper("1", metadata=metadata, cover_path=book, library_path=str(library))
    fields = calls[0][3::2]
    assert fields[0] == "authors:Ann One & Bob Two"
    kind, _, value = fields[1].partition(":")
    assert (kind, set(value.split(","))) == ("identifiers", {"doi:10.1/x", "isbn:9780306406157"})
    assert fields[2] == f"cover:{book}"
