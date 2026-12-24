"""
Tests for the Calibre MCP server implementation.

Tests verify FastMCP 2.13+ server initialization and tool registration.
"""

import pytest
from fastmcp import FastMCP

# Import the actual server
from calibre_mcp.server import mcp, server_lifespan


def test_server_initialization():
    """Test that the MCP server is properly initialized."""
    # Verify server exists and is FastMCP instance
    assert mcp is not None
    assert isinstance(mcp, FastMCP)
    assert mcp.name == "CalibreMCP"


def test_server_has_tool_decorator():
    """Test that the server has the tool decorator."""
    assert hasattr(mcp, "tool")
    assert callable(mcp.tool)


@pytest.mark.asyncio
async def test_server_lifespan_starts_without_a_library():
    """The server must come up so that a client can ask what is wrong."""
    async with server_lifespan(FastMCP("test")):
        pass


def test_tools_are_registered():
    """Test that tools are registered with the server."""
    # Import tools to trigger registration
    from calibre_mcp.tools import register_tools

    # This should not raise an error
    try:
        register_tools(mcp)
    except Exception as e:
        pytest.fail(f"Tool registration failed: {e}")


@pytest.mark.asyncio
async def test_core_tools_are_listed():
    names = {tool.name for tool in await mcp.list_tools()}
    assert {"query_books", "manage_books", "manage_libraries", "manage_metadata", "search_fulltext"} <= names


@pytest.mark.asyncio
async def test_library_discovery_reads_the_base_folder(test_library_path, monkeypatch):
    from calibre_mcp.server import discover_libraries

    monkeypatch.setenv("CALIBRE_BASE_PATH", str(test_library_path.parent))
    libraries = await discover_libraries()
    assert libraries["test_library"] == str(test_library_path)
