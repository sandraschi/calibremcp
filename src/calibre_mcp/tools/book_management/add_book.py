"""
Add Book Tool

This module provides functionality to add new books to the Calibre library.
Uses calibredb CLI to properly integrate with Calibre's directory structure and database.
"""

import shutil
from pathlib import Path
from typing import Any

from ...config import CalibreConfig
from ...library_paths import active_library_dir
from ...logging_config import get_logger
from ...server import current_library
from ...tools.compat import MCPServerError

logger = get_logger("calibremcp.tools.book_management")


def _find_calibredb() -> str | None:
    """
    Find calibredb executable in PATH.

    Returns:
        Path to calibredb executable or None if not found
    """
    calibredb_names = ["calibredb", "calibredb.exe"]

    for name in calibredb_names:
        calibredb_path = shutil.which(name)
        if calibredb_path:
            logger.debug(f"Found calibredb at: {calibredb_path}")
            return calibredb_path

    logger.warning("calibredb not found in PATH")
    return None


def _get_library_path(library_path: str | None = None) -> Path:
    """
    Get the active Calibre library path.

    Args:
        library_path: Optional explicit library path

    Returns:
        Path to the Calibre library directory

    Raises:
        MCPServerError: If library path cannot be determined
    """

    config = CalibreConfig.load_config()

    # Priority: 1) explicit library_path, 2) the open library, 3) config.local_library_path,
    # 4) discovered libraries
    if library_path:
        lib_path = Path(library_path)
        if lib_path.exists() and (lib_path / "metadata.db").exists():
            return lib_path
        raise MCPServerError(f"Invalid library path: {library_path} (metadata.db not found)")

    active = active_library_dir()
    if active is not None:
        return active

    if config.local_library_path and (config.local_library_path / "metadata.db").exists():
        return config.local_library_path

    # Try to find library from discovered libraries
    if config.discovered_libraries:
        # Use current_library if available, otherwise use first discovered
        library_name = (
            current_library
            if current_library in config.discovered_libraries
            else list(config.discovered_libraries.keys())[0]
        )
        lib_info = config.discovered_libraries[library_name]
        lib_path = Path(lib_info.path)
        if lib_path.exists() and (lib_path / "metadata.db").exists():
            return lib_path

    raise MCPServerError(
        "Cannot determine library path. Please specify library_path parameter or configure a library in CalibreConfig."
    )


async def add_book_helper(
    file_path: str,
    metadata: dict[str, Any] | None = None,
    fetch_metadata: bool = True,
    convert_to: str | None = None,
    library_path: str | None = None,
) -> dict[str, Any]:
    """
    Add a new book to the Calibre library using calibredb CLI.

    This function uses Calibre's calibredb command-line tool to properly:
    - Create Calibre's directory structure: {author_sort}/{title} ({id})/
    - Move the book file into the proper location
    - Write database entries to metadata.db
    - Extract and store metadata

    Args:
        file_path: Path to the book file to add
        metadata: Optional metadata to override extracted metadata
        fetch_metadata: No effect here. calibredb reads the metadata inside the file and never goes online
        convert_to: Not supported by calibredb: gives an error that names the tool to use instead
        library_path: Path to the Calibre library (optional, auto-detected if not provided)

    Returns:
        Dictionary containing the added book's information with:
        - id: Book ID assigned by Calibre
        - title: Book title
        - authors: List of authors
        - formats: List of available formats
        - cover_url: URL to cover image (if available)
        - status: Reading status
        - progress: Reading progress (0.0-1.0)
        - date_added: ISO timestamp when book was added

    Raises:
        MCPServerError: If there's an error adding the book
    """
    try:
        if convert_to:
            raise MCPServerError(
                "calibredb cannot convert while adding. Add the book without convert_to, "
                "then use manage_files(operation='convert')."
            )

        # Validate input file
        file_path_obj = Path(file_path)
        if not file_path_obj.exists():
            raise MCPServerError(f"File not found: {file_path}")

        if not file_path_obj.is_file():
            raise MCPServerError(f"Path is not a file: {file_path}")

        # Get library path
        lib_path = _get_library_path(library_path)
        logger.info(f"Adding book to library: {lib_path}")

        # Find calibredb executable
        calibredb = _find_calibredb()
        if not calibredb:
            raise MCPServerError(
                "calibredb not found in PATH. Please install Calibre and ensure calibredb is available. "
                "See: https://calibre-ebook.com/download"
            )

        # Shared add arguments (file + metadata flags). The library selector
        # (--library-path vs --with-library) is appended per route below.
        cmd = [
            calibredb,
            "add",
            str(file_path_obj),
            "--duplicates",  # Allow duplicates (Calibre will handle deduplication)
        ]

        # Add metadata overrides if provided
        later_fields: list[str] = []
        if metadata:
            if "title" in metadata and metadata["title"]:
                cmd.extend(["--title", str(metadata["title"])])
            if "authors" in metadata and metadata["authors"]:
                # Calibre separates authors with "&"; a comma belongs to the name
                authors_str = (
                    " & ".join(metadata["authors"])
                    if isinstance(metadata["authors"], list)
                    else str(metadata["authors"])
                )
                cmd.extend(["--authors", authors_str])
            if "tags" in metadata and metadata["tags"]:
                tags_str = ", ".join(metadata["tags"]) if isinstance(metadata["tags"], list) else str(metadata["tags"])
                cmd.extend(["--tags", tags_str])
            if "series" in metadata and metadata["series"]:
                cmd.extend(["--series", str(metadata["series"])])
            if "series_index" in metadata and metadata["series_index"] is not None:
                cmd.extend(["--series-index", str(metadata["series_index"])])
            # calibredb add has no option for these two: they are set once the book is in
            if "publisher" in metadata and metadata["publisher"]:
                later_fields.extend(["--field", f"publisher:{metadata['publisher']}"])
            if "rating" in metadata and metadata["rating"] is not None:
                later_fields.extend(["--field", f"rating:{metadata['rating']}"])
            if "isbn" in metadata and metadata["isbn"]:
                cmd.extend(["--isbn", str(metadata["isbn"])])
            if "languages" in metadata and metadata["languages"]:
                lang_str = (
                    ", ".join(metadata["languages"])
                    if isinstance(metadata["languages"], list)
                    else str(metadata["languages"])
                )
                cmd.extend(["--languages", lang_str])

        from .calibredb_runner import run_calibredb

        # Direct --library-path first; content-server fallback when the GUI
        # holds the library (shared runner handles both routes + timeout).
        result = await run_calibredb(cmd[1:], lib_path=str(lib_path))
        via = result.via

        if result.returncode != 0:
            error_msg = result.stderr or "Unknown error"
            logger.error(f"calibredb add failed with return code {result.returncode}: {error_msg}")
            raise MCPServerError(f"Failed to add book: {error_msg}")

        # Parse output to get book ID
        # calibredb add outputs: "Added book ids: 123" or "Added book id: 123"
        output = result.stdout.strip()
        logger.debug(f"calibredb output: {output}")

        # Extract book ID from output
        book_id = None
        for line in output.split("\n"):
            if "Added book id" in line or "Added book ids" in line:
                # Extract number(s) from line
                import re

                ids = re.findall(r"\d+", line)
                if ids:
                    book_id = int(ids[0])  # Use first ID if multiple
                    break

        if not book_id:
            logger.warning(f"Could not extract book ID from calibredb output: {output}")
            # Try to get the book by searching for the filename
            # This is a fallback - ideally calibredb should return the ID
            raise MCPServerError(f"Book was added but could not determine book ID. calibredb output: {output}")

        logger.info(f"Successfully added book with ID: {book_id}")

        if later_fields:
            result = await run_calibredb(["set_metadata", str(book_id), *later_fields], lib_path=str(lib_path))
            if result.returncode != 0:
                raise MCPServerError(
                    f"The book was added with ID {book_id}, but its publisher or rating could not be set: "
                    f"{result.stderr or 'Unknown error'}"
                )

        # Retrieve the added book to return complete information
        from .get_book import get_book_helper

        try:
            book_data = await get_book_helper(
                book_id=str(book_id),
                include_metadata=True,
                include_formats=True,
                include_cover=False,
                library_path=str(lib_path),
            )

            return {
                "id": str(book_id),
                "title": book_data.get("title", "Unknown"),
                "authors": book_data.get("authors", []),
                "formats": book_data.get("formats", []),
                "cover_url": book_data.get("cover_url"),
                "status": book_data.get("status", "unread"),
                "progress": book_data.get("progress", 0.0),
                "date_added": book_data.get("timestamp"),
                "via": via,
            }
        except Exception as e:
            logger.warning(f"Could not retrieve book details after adding: {e}")
            # Return minimal response with book ID
            return {
                "id": str(book_id),
                "title": metadata.get("title", file_path_obj.stem) if metadata else file_path_obj.stem,
                "authors": metadata.get("authors", ["Unknown"]) if metadata else ["Unknown"],
                "formats": [file_path_obj.suffix[1:].upper()] if file_path_obj.suffix else [],
                "cover_url": None,
                "status": "unread",
                "progress": 0.0,
                "date_added": None,
                "via": via,
            }

    except MCPServerError:
        raise
    except Exception as e:
        logger.error(f"Error adding book: {e}", exc_info=True)
        raise MCPServerError(f"Failed to add book: {str(e)}") from e
