"""Analysis, comments and exports against the real test library.

The older tests replace every helper with a mock, which is how tools that could never
work passed: they called DatabaseService.get_session(), and there is no such method.
"""

import csv
import json
import shutil
import sqlite3
from pathlib import Path

import pytest

from calibre_mcp.db.database import close_database, init_database
from calibre_mcp.tools.analysis import library_analysis
from calibre_mcp.tools.analysis.manage_analysis import manage_analysis
from calibre_mcp.tools.book_management.calibredb_runner import CalibredbResult
from calibre_mcp.tools.comments import comment_helpers
from calibre_mcp.tools.comments.manage_comments import manage_comments
from calibre_mcp.tools.import_export.export_books_portmanteau import export_books
from calibre_mcp.tools.system.system_tools import health_check_helper


@pytest.fixture
def own_library(tmp_path, test_library_path):
    """A library of its own for tests that change files or rows."""
    library = tmp_path / "Own"
    shutil.copytree(test_library_path, library)
    close_database()
    init_database(str(library / "metadata.db"))
    yield library
    close_database()


def _sql(library: Path, *statements: str) -> None:
    con = sqlite3.connect(library / "metadata.db")
    con.create_function("title_sort", 1, lambda title: title)
    con.create_function("uuid4", 0, lambda: "00000000-0000-0000-0000-000000000000")
    for statement in statements:
        con.execute(statement)
    con.commit()
    con.close()


@pytest.mark.asyncio
async def test_tag_statistics(own_library):
    _sql(own_library, "INSERT INTO tags (name) VALUES ('mysterys')", "INSERT INTO tags (name) VALUES ('zoology')")
    stats = await library_analysis.get_tag_statistics()
    assert stats.total_tags == 7
    assert set(stats.unused_tags) == {"mysterys", "zoology"}
    assert [group["tags"] for group in stats.duplicate_tags] == [["mystery", "mysterys"]]


@pytest.mark.asyncio
async def test_series_gaps(own_library):
    complete = await library_analysis.get_series_analysis()
    assert complete.series_statistics["total_series"] == 1
    assert complete.incomplete_series == []

    _sql(own_library, "UPDATE books SET series_index = 5 WHERE id = 2")
    result = await library_analysis.get_series_analysis()
    assert result.incomplete_series[0]["missing_indices"] == [2, 3, 4]
    assert result.incomplete_series[0]["gap_description"] == "#2-#4"
    assert [b["book_id"] for b in result.reading_order_suggestions[0]["reading_order"]] == [1, 2]


@pytest.mark.asyncio
async def test_library_health_finds_a_missing_file(own_library):
    before = await library_analysis.analyze_library_health()
    assert before.database_integrity is True
    assert before.health_score == 100.0

    next(own_library.glob("Jane Austen/**/*.epub")).unlink()
    after = await library_analysis.analyze_library_health()
    assert after.health_score == 75.0
    missing = next(issue for issue in after.issues_found if issue["type"] == "missing_file")
    assert missing["book_ids"] == [3]


@pytest.mark.asyncio
async def test_duplicates(own_library):
    assert (await library_analysis.find_duplicate_books()).total_duplicates == 0
    _sql(own_library, "UPDATE books SET title = 'A Study in Scarlet', author_sort = 'Doyle, Arthur Conan' WHERE id = 2")
    result = await library_analysis.find_duplicate_books()
    assert [b["id"] for b in result.duplicate_groups[0]["books"]] == [1, 2]


@pytest.mark.asyncio
async def test_reading_tools_do_not_claim_to_know_what_was_read(test_database):
    stats = await library_analysis.reading_statistics()
    assert stats.total_books_read is None
    assert stats.average_rating == 9.0
    assert stats.favorite_genres[0] == "classic"

    unread = await library_analysis.unread_priority_list()
    assert [b["rating"] for b in unread.prioritized_books] == [10, 10, 8, 8]
    assert {"Jane Austen"} <= {name for b in unread.prioritized_books for name in b["authors"]}
    assert "does not record" in unread.priority_reasons["read_status"]


@pytest.mark.asyncio
async def test_analysis_without_a_library_is_an_error():
    close_database()
    for operation in ("tag_statistics", "duplicate_books", "series_analysis", "library_health", "reading_stats"):
        result = await manage_analysis(operation=operation)
        assert result["success"] is False, operation


@pytest.mark.asyncio
async def test_comments_are_read_from_the_library(own_library):
    _sql(own_library, "DELETE FROM comments", "INSERT INTO comments (book, text) VALUES (1, 'Elementary.')")
    result = await manage_comments(operation="read", book_id="1")
    assert result["comment"]["text"] == "Elementary."
    assert (await manage_comments(operation="read", book_id="2"))["comment"] is None
    assert (await manage_comments(operation="read", book_id="999"))["success"] is False


@pytest.mark.asyncio
async def test_comments_are_written_by_calibredb_to_the_open_library(own_library, monkeypatch):
    _sql(own_library, "DELETE FROM comments", "INSERT INTO comments (book, text) VALUES (1, 'One.')")
    calls = []

    async def fake(args, lib_path=None, timeout=0):
        calls.append((list(args), Path(lib_path)))
        return CalibredbResult(0, "", "", via="direct")

    monkeypatch.setattr(comment_helpers, "run_calibredb", fake)
    result = await manage_comments(operation="append", book_id="1", text="Two.")
    assert result["success"] is True
    await manage_comments(operation="delete", book_id="1")
    assert calls == [
        (["set_metadata", "1", "--field", "comments:One.\n\nTwo."], own_library),
        (["set_metadata", "1", "--field", "comments:"], own_library),
    ]


@pytest.mark.asyncio
async def test_a_failed_comment_write_is_reported(own_library, monkeypatch):
    async def fake(args, lib_path=None, timeout=0):
        return CalibredbResult(1, "", "no such book", via="direct")

    monkeypatch.setattr(comment_helpers, "run_calibredb", fake)
    result = await manage_comments(operation="create", book_id="1", text="Hello")
    assert result["success"] is False
    assert "no such book" in result["error"]


@pytest.mark.asyncio
async def test_exports_contain_names(test_database, tmp_path):
    target = tmp_path / "books.csv"
    result = await export_books(operation="csv", output_path=str(target), open_file=False)
    assert result["books_exported"] == 4
    with target.open(encoding="utf-8-sig", newline="") as handle:
        rows = {row["title"]: row for row in csv.DictReader(handle)}
    row = rows["A Study in Scarlet"]
    assert row["authors"] == "Arthur Conan Doyle"
    assert row["series"] == "Sherlock Holmes"
    assert "EPUB" in row["formats"]

    page = tmp_path / "books.html"
    result = await export_books(operation="html", output_path=str(page), open_file=False)
    assert result["success"] is True
    assert "Arthur Conan Doyle" in page.read_text(encoding="utf-8")

    stats = tmp_path / "stats.json"
    result = await export_books(operation="stats", output_path=str(stats), open_file=False)
    assert result["success"] is True
    assert "Jane Austen" in json.dumps(json.loads(stats.read_text(encoding="utf-8")))


@pytest.mark.asyncio
async def test_health_check_of_a_local_library(test_database):
    result = await health_check_helper()
    assert result["checks"]["calibre_connection"]["status"] == "healthy"
