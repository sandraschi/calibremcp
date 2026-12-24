"""Every tool has to work as the first call of a session, not only after query_books."""

import pytest
from fastmcp import Client, FastMCP

from calibre_mcp.db.database import close_database, get_database
from calibre_mcp.library_paths import active_library_dir


@pytest.fixture
def client(test_library_path, monkeypatch):
    from calibre_mcp.server import mcp
    from calibre_mcp.tools import register_tools

    register_tools(mcp)
    close_database()
    monkeypatch.setenv("CALIBRE_LIBRARY_PATH", str(test_library_path))
    monkeypatch.delenv("CALIBRE_BASE_PATH", raising=False)
    yield Client(mcp)
    close_database()


async def call(client, name, **args):
    async with client:
        return (await client.call_tool(name, args)).structured_content


async def test_the_first_call_opens_the_library(client):
    with pytest.raises(RuntimeError):
        get_database()
    result = await call(client, "manage_library_operations", operation="analyze_series")
    assert result["success"], result
    assert result["series"]["Sherlock Holmes"]["total_books"] == 2
    assert active_library_dir() is not None


async def test_list_books_filters_by_format(client):
    result = await call(client, "manage_library_operations", operation="list_books", format_filter="cbz")
    assert "books" in result, result
    assert [book["title"] for book in result["books"]] == ["The Adventures of Tom Sawyer"]


async def test_merge_series(client, monkeypatch):
    from calibre_mcp.tools.book_management import update_book

    written = []

    async def write(book_id, metadata=None, **_):
        written.append((book_id, metadata))

    monkeypatch.setattr(update_book, "update_book_helper", write)
    args = {"operation": "merge_series", "source_series": "Sherlock Holmes", "target_series": "Holmes"}
    planned = await call(client, "manage_library_operations", **args)
    assert planned["success"] and planned["books_moved"] == 0 and len(planned["changes"]) == 2 and not written
    done = await call(client, "manage_library_operations", dry_run=False, **args)
    assert done["books_moved"] == 2
    assert written[0][1] == {"series": "Holmes", "series_index": 1.0}


async def test_another_library_is_refused(client, tmp_path):
    result = await call(client, "manage_library_operations", operation="list_books", library_path=str(tmp_path))
    assert result["success"] is False and "not open" in result["error"]


async def test_ocr_tool_takes_a_source_and_answers():
    from calibre_mcp.tools.ocr.calibre_ocr_tool import OCRTool

    server = FastMCP("ocr")
    OCRTool.register(server)
    async with Client(server) as c:
        (tool,) = await c.list_tools()
        assert tool.inputSchema["required"] == ["source"]
        result = (await c.call_tool("calibre_ocr", {"source": "missing.pdf"})).structured_content
    assert result["success"] is False and result["error"]
