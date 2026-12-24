"""
Helper functions for comment CRUD operations.

These functions are NOT registered as MCP tools - they are called by
the manage_comments portmanteau tool.
"""

from typing import Any

from ...calibre_api import CalibreAPIError
from ...library_paths import active_library_dir
from ...logging_config import get_logger
from ...services.base_service import NotFoundError
from ...services.book_service import book_service
from ..book_management.calibredb_runner import run_calibredb

logger = get_logger("calibremcp.tools.comments")


def _normalize_comment(comment: Any) -> str:
    """
    Normalize comment format from Calibre API.

    Calibre returns comments in various formats:
    - String: "comment text"
    - List: [{"text": "comment text"}]
    - None/empty: None or ""

    Returns normalized string format.
    """
    if comment is None:
        return ""
    if isinstance(comment, str):
        return comment
    if isinstance(comment, list) and comment:
        # Handle list format: [{"text": "..."}]
        if isinstance(comment[0], dict) and "text" in comment[0]:
            return comment[0]["text"]
        return str(comment[0])
    return str(comment) if comment else ""


async def _read(book_id: int) -> str:
    """The comment of a book, from the open library or the content server."""
    from ...server import get_api_client

    client = await get_api_client()
    if client:
        book = await client.get_book_details(book_id)
        if not book:
            raise CalibreAPIError(f"Book with id {book_id} not found")
    else:
        try:
            book = book_service.get_by_id(book_id)
        except NotFoundError:
            raise CalibreAPIError(f"Book with id {book_id} not found") from None
    return _normalize_comment(book.get("comments"))


async def _write(book_id: int, text: str) -> None:
    """Store a comment. A local library is written by Calibre's own calibredb."""
    from ...server import get_api_client

    client = await get_api_client()
    if client:
        await client._make_request(f"book/{book_id}", method="PUT", json_data={"comments": text})
        return

    library = active_library_dir()
    if library is None:
        raise CalibreAPIError("No library is open. Use manage_libraries(operation='switch').")
    result = await run_calibredb(["set_metadata", str(book_id), "--field", f"comments:{text}"], lib_path=library)
    if result.returncode != 0:
        raise CalibreAPIError(f"calibredb could not store the comment: {result.stderr.strip() or 'unknown error'}")


def _require_text(text: str) -> None:
    if not text or not text.strip():
        raise ValueError("Comment text cannot be empty")


def _stored(book_id: int, text: str, message: str) -> dict[str, Any]:
    logger.info(message, extra={"book_id": book_id, "text_length": len(text)})
    return {"success": True, "book_id": book_id, "comment": {"book_id": book_id, "text": text}, "message": message}


async def create_comment_helper(book_id: int, text: str) -> dict[str, Any]:
    """Create the comment of a book, replacing an existing one."""
    _require_text(text)
    await _read(book_id)  # raises when the book does not exist
    await _write(book_id, text)
    return _stored(book_id, text, "Comment created successfully")


async def read_comment_helper(book_id: int) -> dict[str, Any]:
    """Read the comment of a book; "comment" is None when it has none."""
    text = await _read(book_id)
    if not text:
        return {"success": True, "book_id": book_id, "comment": None, "message": "No comment found for this book"}
    return {"success": True, "book_id": book_id, "comment": {"book_id": book_id, "text": text}}


async def update_comment_helper(book_id: int, text: str) -> dict[str, Any]:
    """Replace the comment of a book, or create it."""
    _require_text(text)
    await _read(book_id)
    await _write(book_id, text)
    return _stored(book_id, text, "Comment updated successfully")


async def delete_comment_helper(book_id: int) -> dict[str, Any]:
    """Remove the comment of a book."""
    await _read(book_id)
    await _write(book_id, "")
    return {"success": True, "book_id": book_id, "message": "Comment deleted successfully"}


async def append_comment_helper(book_id: int, text: str) -> dict[str, Any]:
    """Add text after the existing comment of a book, or create it."""
    _require_text(text)
    existing = await _read(book_id)
    new_text = f"{existing}\n\n{text}" if existing else text
    await _write(book_id, new_text)
    return _stored(book_id, new_text, "Comment appended successfully")
