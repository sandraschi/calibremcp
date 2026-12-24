"""
Library operations portmanteau tool for Calibre MCP server.

Consolidates all library-level operations into a single unified interface:
- Series analysis and management
- Library-wide metadata operations
- Bulk organizational tasks
"""

from pathlib import Path
from typing import Any

from ...library_paths import active_library_dir
from ...logging_config import get_logger
from ...server import mcp
from .list_books import list_books

# Import operation implementations
from .series_manager import SeriesManager

logger = get_logger("calibremcp.tools.library_operations")


@mcp.tool()
async def manage_library_operations(
    operation: str,
    # Common parameters
    library_path: str | None = None,
    dry_run: bool = True,
    # Series management parameters
    source_series: str | None = None,
    target_series: str | None = None,
    # Book listing parameters
    query: str = "",
    author: str = "",
    tag: str = "",
    format_filter: str = "",
    status: str = "",
    limit: int = 50,
    offset: int = 0,
    sort_by: str = "title",
    sort_order: str = "asc",
) -> dict[str, Any]:
    """
    Unified interface for bulk library-level book and series operations.

    Operations:
    - analyze_series: List every series with its books and the numbers that are missing.
    - fix_series_metadata: Not implemented.
    - merge_series: Move the books of source_series into target_series (dry_run=True only shows the changes).
    - list_books: Advanced library-wide book listing with multi-field filtering.

    Example:
    - manage_library_operations(operation="analyze_series")
    - manage_library_operations(operation="list_books", author="Tolkien", limit=10)
    """

    try:
        if library_path:
            current = active_library_dir()
            if current is None or Path(library_path).resolve() != current.resolve():
                return {
                    "success": False,
                    "error": f"This library is not open: {library_path}",
                    "message": "Open it first with manage_libraries(operation='switch').",
                }

        if operation == "analyze_series":
            return await SeriesManager().analyze_series()

        if operation == "fix_series_metadata":
            return {
                "success": False,
                "error": "not_implemented",
                "message": "Renumbering series automatically is not implemented: it cannot tell a gap from a mistake. "
                "Use analyze_series to find gaps and manage_books(operation='update') to correct a book.",
            }

        if operation == "merge_series":
            if not source_series or not target_series:
                return {
                    "success": False,
                    "error": "source_series and target_series parameters required for merging",
                    "message": "Please specify both source and target series names for the merge operation.",
                }
            series_manager = SeriesManager()
            return await series_manager.merge_series(
                source_series=source_series,
                target_series=target_series,
                dry_run=dry_run,
            )

        if operation == "list_books":
            return await list_books(
                query=query,
                author=author,
                tag=tag,
                fmt=format_filter,
                status=status,
                limit=limit,
                offset=offset,
                sort_by=sort_by,
                sort_order=sort_order,
                library_path=library_path,
            )

        available_ops = ["analyze_series", "fix_series_metadata", "merge_series", "list_books"]
        return {
            "success": False,
            "error": f"Unknown operation: {operation}",
            "message": f"Available operations: {', '.join(available_ops)}",
            "available_operations": available_ops,
        }

    except Exception as e:
        logger.error(f"Library operation '{operation}' failed: {e}", exc_info=True)
        return {
            "success": False,
            "error": f"Library operation failed: {str(e)}",
            "operation": operation,
            "message": f"Sorry, the {operation.replace('_', ' ')} operation encountered an error. Please check the logs for details.",
        }
