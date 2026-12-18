"""
Regression test for manage_metadata(operation="show").

The show branch imported the book_service module instead of the shared
book_service instance, so get_by_id() raised AttributeError.
"""

from unittest.mock import AsyncMock, patch

import pytest

# Patch mcp.tool before importing to make it a no-op
with patch("calibre_mcp.server.mcp") as mock_mcp_instance:
    mock_mcp_instance.tool = lambda *_a, **_kw: lambda f: f
    from calibre_mcp.tools.metadata.manage_metadata import manage_metadata


@pytest.mark.asyncio
async def test_manage_metadata_show_uses_book_service_instance():
    search_result = {"items": [{"id": 42, "title": "Discourse"}]}
    book_data = {
        "id": 42,
        "title": "Discourse",
        "authors": [{"name": "Author"}],
        "tags": [],
        "formats": [],
        "comments": [],
    }
    with (
        patch(
            "calibre_mcp.tools.book_tools.search_books_helper",
            AsyncMock(return_value=search_result),
        ),
        patch(
            "calibre_mcp.services.book_service.book_service.get_by_id",
            return_value=book_data,
        ) as get_by_id,
    ):
        result = await manage_metadata(operation="show", query="Discourse", open_browser=False)

    get_by_id.assert_called_once_with(42)
    assert result["success"] is True
    assert result["book_id"] == 42
    assert result["title"] == "Discourse"
