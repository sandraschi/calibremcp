"""The server as an AI app starts it: its own process, talking over stdin and stdout."""

import os
import sys
from pathlib import Path

import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport

SRC = Path(__file__).parent.parent / "src"


@pytest.mark.asyncio
async def test_stdio_server(test_library_path, tmp_path):
    transport = StdioTransport(
        sys.executable,
        ["-m", "calibre_mcp"],
        env={**os.environ, "PYTHONPATH": str(SRC), "CALIBRE_BASE_PATH": str(test_library_path.parent)},
        cwd=str(tmp_path),
    )
    async with Client(transport, timeout=60) as client:
        assert len(await client.list_tools()) >= 30

        switched = await client.call_tool("manage_libraries", {"operation": "switch", "library_name": "test_library"})
        assert switched.structured_content["success"] is True

        books = (await client.call_tool("query_books", {"operation": "list", "limit": 5})).structured_content
        assert books["total"] == 4

        book_id = str(books["items"][0]["id"])
        details = await client.call_tool("manage_books", {"operation": "details", "book_id": book_id})
        assert details.structured_content["success"] is True
