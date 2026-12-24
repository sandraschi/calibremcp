"""Tools read the open library and never pass a failure off as an empty result.

Each of these returned "nothing found" or an error on every local library.
"""

import shutil
import sqlite3

import pytest

from calibre_mcp.db.database import close_database, init_database
from calibre_mcp.services.book_service import book_service
from calibre_mcp.tools.book_management.fulltext_search import search_fulltext
from calibre_mcp.tools.book_management.query_books import query_books
from calibre_mcp.tools.files.manage_files import manage_files
from calibre_mcp.tools.metadata.manage_metadata import manage_metadata

BOOKS = 45


@pytest.fixture
def larger_library(tmp_path, test_library_path):
    """The test library with enough rows to notice a silent cap at 20."""
    library = tmp_path / "Larger"
    shutil.copytree(test_library_path, library)
    con = sqlite3.connect(library / "metadata.db")
    con.create_function("title_sort", 1, lambda title: title)
    con.create_function("uuid4", 0, lambda: "00000000-0000-0000-0000-000000000000")
    have = con.execute("SELECT COUNT(*) FROM books").fetchone()[0]
    con.executemany(
        "INSERT INTO books (title, path) VALUES (?, ?)", [(f"Extra {i:02}", "") for i in range(BOOKS - have)]
    )
    con.commit()
    con.close()
    close_database()
    init_database(str(library / "metadata.db"))
    yield library
    close_database()


@pytest.mark.asyncio
async def test_list_returns_the_books(test_database):
    result = await query_books(operation="list", limit=2)
    assert result["success"] is True
    assert result["total"] == 4
    assert len(result["items"]) == 2
    rest = await query_books(operation="list", limit=2, offset=2)
    assert {b["id"] for b in result["items"]}.isdisjoint(b["id"] for b in rest["items"])


@pytest.mark.asyncio
async def test_list_filters_by_author_and_tag(test_database):
    by_author = await query_books(operation="list", author="Conan Doyle")
    assert by_author["total"] == 2
    by_tag = await query_books(operation="list", tag="detective")
    assert by_tag["total"] == 2


@pytest.mark.asyncio
async def test_list_without_a_library_is_an_error():
    close_database()
    result = await query_books(operation="list")
    assert result["success"] is False


@pytest.mark.asyncio
async def test_listing_is_not_cut_off_at_twenty(larger_library):
    result = await query_books(operation="list", limit=200)
    assert len(result["items"]) == result["total"] == BOOKS
    assert len(book_service.get_all(limit=1000)["items"]) == BOOKS


def test_text_search_keeps_its_cap(larger_library):
    result = book_service.get_all(search="Extra", limit=50)
    assert result["total"] > 20
    assert len(result["items"]) == 20
    assert "max_results" in result["message"]


@pytest.mark.asyncio
async def test_by_series_is_in_reading_order(test_database):
    result = await query_books(operation="by_series", series_id=1)
    assert result["total"] == len(result["items"]) >= 1
    positions = [b["series_index"] for b in result["items"]]
    assert positions == sorted(positions)


def _ids(**filters):
    return {b["id"] for b in book_service.get_all(**filters)["items"]}


def test_rating_filters_take_stars(test_database):
    """The library holds two five-star and two four-star books."""
    assert _ids(rating=5) == {1, 3}
    assert _ids(min_rating=5) == {1, 3}
    assert _ids(max_rating=4) == {2, 4}


def test_sort_by_rating(test_database):
    ratings = [b["rating"] for b in book_service.get_all(sort_by="rating", sort_order="desc")["items"]]
    assert ratings == [10, 10, 8, 8]


def test_publisher_filters_and_field(larger_library):
    con = sqlite3.connect(larger_library / "metadata.db")
    con.execute("INSERT INTO publishers (id, name) VALUES (1, 'Ward Lock')")
    con.execute("INSERT INTO books_publishers_link (book, publisher) VALUES (1, 1)")
    con.commit()
    con.close()
    found = book_service.get_all(publisher="ward")["items"]
    assert [(b["id"], b["publisher"]) for b in found] == [(1, "Ward Lock")]
    assert _ids(publishers=["Nobody", "Lock"]) == {1}
    assert _ids(has_publisher=True) == {1}
    assert len(_ids(has_publisher=False, limit=1000)) == BOOKS - 1


@pytest.mark.asyncio
async def test_fulltext_without_an_index_explains_itself(test_database):
    result = await search_fulltext(query="Holmes")
    assert result["success"] is False
    assert "full-text" in result["error"].lower()


@pytest.mark.asyncio
async def test_metadata_show(test_database):
    result = await manage_metadata(operation="show", query="Scarlet", open_browser=False)
    assert result["success"] is True
    text = str(result)
    assert "5/5" in text and "10" not in text.split("Rating:")[1][:12]
    assert "0101-" not in text


@pytest.mark.asyncio
async def test_conversion_says_it_is_not_implemented(test_database):
    result = await manage_files(operation="convert", conversion_requests=[{"book_id": 1, "target_format": "PDF"}])
    assert result["success"] is False
    assert "not implemented" in result["error"]
