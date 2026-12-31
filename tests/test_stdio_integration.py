"""The server as an AI app starts it: its own process, talking over stdin and stdout."""

import ast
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


def test_programs_do_not_share_the_mcp_input():
    """On stdio, a program that inherits stdin blocks on the MCP connection: calibredb hung."""
    calls = []
    for f in (SRC / "calibre_mcp").rglob("*.py"):
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Call) and ast.unparse(n.func) in (
                "subprocess.run",
                "subprocess.Popen",
                "subprocess.check_call",
                "subprocess.check_output",
                "asyncio.create_subprocess_exec",
            ):
                calls.append((f"{f.name}:{n.lineno}", {k.arg for k in n.keywords}))
    assert len(calls) >= 7
    assert [where for where, given in calls if "stdin" not in given] == []


@pytest.mark.skipif(sys.platform != "win32", reason="only Windows programs block on an inherited stdin")
@pytest.mark.asyncio
async def test_add_book_answers_on_stdio(test_library_path, tmp_path):
    """Python stands in for calibredb: both hang at startup when they inherit the MCP connection."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "calibredb.cmd").write_text(f'@"{sys.executable}" -c "print(\'Added book ids: 1\')"\n')
    book = tmp_path / "book.txt"
    book.write_text("text")
    transport = StdioTransport(
        sys.executable,
        ["-m", "calibre_mcp"],
        env={
            **os.environ,
            "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
            "PYTHONPATH": str(SRC),
            "CALIBRE_BASE_PATH": str(test_library_path.parent),
        },
        cwd=str(tmp_path),
    )
    async with Client(transport, timeout=60) as client:
        await client.call_tool("manage_libraries", {"operation": "switch", "library_name": "test_library"})
        added = await client.call_tool("manage_books", {"operation": "add", "file_path": str(book)}, timeout=30)
        assert added.structured_content["id"] == "1"
