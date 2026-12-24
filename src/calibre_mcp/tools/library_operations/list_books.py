"""
List Books Tool

This module provides functionality to list and search books in the Calibre library.
Uses BookService for proper database queries instead of mock data.
"""

from typing import Any

from ...logging_config import get_logger
from ...services.book_service import book_service
from ...tools.compat import MCPServerError

logger = get_logger("calibremcp.tools.library_operations")


async def list_books(
    query: str = "",
    author: str = "",
    tag: str = "",
    fmt: str = "",
    status: str = "",
    limit: int = 50,
    offset: int = 0,
    sort_by: str = "title",
    sort_order: str = "asc",
    library_path: str | None = None,
) -> dict[str, Any]:
    """
    List books in the library with optional filtering and pagination.

    Uses BookService to query the actual Calibre database instead of mock data.

    Args:
        query: Search query string (searches title, author, series, tags)
        author: Filter by author name (case-insensitive partial match)
        tag: Filter by tag name (case-insensitive partial match)
        format: Filter by format (e.g., "epub", "pdf")
        status: Not supported, Calibre stores no reading status
        limit: Maximum number of results to return (1-1000, default: 50)
        offset: Offset for pagination (default: 0)
        sort_by: Field to sort by (title, author, date_added, pubdate, rating)
        sort_order: Sort order (asc/desc, default: asc)
        library_path: Path to the Calibre library (optional, uses active library)

    Returns:
        Dictionary containing:
        - books: List of book dictionaries
        - total_count: Total number of matching books
        - offset: Current offset
        - limit: Current limit
        - has_more: Whether there are more results

    Raises:
        MCPServerError: If there's an error listing books
    """
    try:
        # Validate inputs
        if limit < 1 or limit > 1000:
            raise ValueError("Limit must be between 1 and 1000")

        if offset < 0:
            raise ValueError("Offset cannot be negative")

        # Map sort_by to BookService's expected values
        sort_field_map = {
            "title": "title",
            "author": "author",
            "date_added": "timestamp",
            "pubdate": "pubdate",
            "rating": "rating",
        }

        book_sort_by = sort_field_map.get(sort_by.lower(), "title")

        # Build BookService query parameters
        search_term = query if query else None
        author_name = author if author else None
        tag_name = tag if tag else None

        if status:
            raise ValueError("Calibre stores no reading status, so books cannot be filtered by it")

        def page(skip: int, size: int) -> dict[str, Any]:
            return book_service.get_all(
                skip=skip,
                limit=size,
                search=search_term,
                author_name=author_name,
                tag_name=tag_name,
                sort_by=book_sort_by,
                sort_order=sort_order.lower(),
            )

        if fmt:
            # BookService cannot filter by format, so go through every match
            matching = []
            skip = 0
            while True:
                result = page(skip, 1000)
                items = result.get("items", [])
                matching += [b for b in items if any(f["format"] == fmt.upper() for f in b.get("formats", []))]
                skip += len(items)
                if not items or skip >= result.get("total", 0):
                    break
            total_count = len(matching)
            books = matching[offset : offset + limit]
        else:
            result = page(offset, limit)
            books = result.get("items", [])
            total_count = result.get("total", 0)

        # Calculate has_more
        has_more = (offset + len(books)) < total_count

        return {
            "books": books,
            "total_count": total_count,
            "offset": offset,
            "limit": limit,
            "has_more": has_more,
        }

    except ValueError as e:
        raise MCPServerError(f"Invalid input: {str(e)}") from e
    except Exception as e:
        logger.error(f"Error listing books: {e}", exc_info=True)
        raise MCPServerError(f"Failed to list books: {str(e)}") from e
