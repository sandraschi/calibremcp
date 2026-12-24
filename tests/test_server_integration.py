"""The server, called through a FastMCP client in the same process."""

import pytest
from fastmcp import Client

from calibre_mcp.server import mcp


async def _call(name: str, **arguments) -> dict:
    async with Client(mcp) as client:
        result = await client.call_tool(name, arguments)
    return result.structured_content


@pytest.mark.asyncio
async def test_list(test_database):
    result = await _call("query_books", operation="list", limit=2)
    assert len(result["items"]) == 2
    assert result["total"] == 4


@pytest.mark.asyncio
async def test_details(test_database):
    result = await _call("manage_books", operation="details", book_id="1")
    assert result["success"] is True
    assert result["book"]["title"] == "A Study in Scarlet"


@pytest.mark.asyncio
async def test_search(test_database):
    result = await _call("query_books", operation="search", author="Austen")
    assert "Pride and Prejudice" in str(result)
    assert "Scarlet" not in str(result)


@pytest.mark.asyncio
async def test_libraries(test_library_path, test_database, monkeypatch):
    monkeypatch.setenv("CALIBRE_BASE_PATH", str(test_library_path.parent))
    result = await _call("manage_libraries", operation="list")
    assert "test_library" in str(result["libraries"])
