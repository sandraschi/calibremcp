"""
Core library operations tools for CalibreMCP.

These tools provide essential functionality for listing, searching,
and retrieving book information from Calibre libraries.
"""

import asyncio
from typing import Any

from ...logging_config import get_logger, log_error
from ...server_models import ConnectionTestResponse
from ...services.book_service import book_service

# NOTE: get_api_client lives in ...server *after* the register_tools() call,
# so a top-level import re-creates the circular ImportError this module just
# escaped (server_models holds the models; this holds the live client).
# It is imported lazily at the three call sites below instead.

logger = get_logger("calibremcp.tools.core")


# Helper function - called by query_books portmanteau tool
# NOT registered as MCP tool (no @mcp.tool() decorator)
async def list_books_helper(
    query: str | None = None,
    limit: int = 50,
    sort: str = "title",
    author: str | None = None,
    tag: str | None = None,
    series: str | None = None,
    offset: int = 0,
    sort_order: str = "asc",
) -> dict[str, Any]:
    """
    List books from the current Calibre library, one page at a time.

    Reads the open library directly; uses the content server only when remote
    access is switched on. Errors are raised, never reported as an empty library.

    Args:
        query: Optional text filter for title, author, or series
        limit: Maximum number of books to return (1-200)
        sort: Sort order - title, author, series, timestamp or pubdate
        author: Only books by this author (partial match)
        tag: Only books with this tag (partial match)
        series: Only books in this series (partial match)
        offset: Number of books to skip
        sort_order: asc or desc

    Returns:
        {"success": True, "items": [...], "total": int, "limit": int, "offset": int}
    """
    from ...server import get_api_client  # lazy: defined after register_tools(); top-level import re-arms the cycle

    limit = max(1, min(200, limit))
    offset = max(0, offset)

    client = await get_api_client()
    if client:
        items = await client.search_library(query=query or author or tag or series, limit=limit, sort=sort)
        total = len(items)
    else:
        result = book_service.get_all(
            skip=offset,
            limit=limit,
            search=query,
            author_name=author,
            tag_name=tag,
            series_name=series,
            sort_by=sort,
            sort_order=sort_order,
        )
        items, total = result["items"], result["total"]

    return {"success": True, "items": items, "total": total, "limit": limit, "offset": offset}


async def test_calibre_connection_helper() -> ConnectionTestResponse:
    """Helper for connection test. Use manage_libraries(operation='test_connection') or test_calibre_connection."""
    try:
        start_time = asyncio.get_event_loop().time()
        from ...server import get_api_client  # lazy: defined after register_tools(); top-level import re-arms the cycle

        client = await get_api_client()

        # Check if using local library mode (client is None)
        if client is None:
            # Local library mode - check database connection instead
            from calibre_mcp.config import CalibreConfig
            from calibre_mcp.db.database import get_database

            config = CalibreConfig()
            db = get_database()

            # Test local database connection
            try:
                with db.session_scope() as session:
                    from calibre_mcp.db.models import Book

                    book_count = session.query(Book).count()

                end_time = asyncio.get_event_loop().time()
                response_time_ms = int((end_time - start_time) * 1000)

                return ConnectionTestResponse(
                    connected=True,
                    server_url="local://" + (str(config.local_library_path) if config.local_library_path else "local"),
                    server_version="Local SQLite",
                    library_count=1,
                    total_books=book_count,
                    response_time_ms=response_time_ms,
                )
            except Exception as db_e:
                return ConnectionTestResponse(
                    connected=False,
                    server_url="local://unknown",
                    server_version=None,
                    library_count=0,
                    total_books=0,
                    response_time_ms=0,
                    error_message=f"Local database connection failed: {str(db_e)}",
                )

        # Remote server mode - test HTTP connection
        server_info = await client.test_connection()

        end_time = asyncio.get_event_loop().time()
        response_time_ms = int((end_time - start_time) * 1000)

        return ConnectionTestResponse(
            connected=True,
            server_url=str(client.config.server_url),
            server_version=server_info.get("version"),
            library_count=len(await client.list_libraries()),
            total_books=server_info.get("total_books", 0),
            response_time_ms=response_time_ms,
        )

    except Exception as e:
        log_error(logger, "test_calibre_connection", e)
        return ConnectionTestResponse(connected=False, server_url="unknown", response_time_ms=0, error_message=str(e))
