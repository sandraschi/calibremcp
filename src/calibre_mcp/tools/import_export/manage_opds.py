"""
OPDS catalog discovery, search, and import portmanteau tool for CalibreMCP.

Speaks OPDS 1.2 (Atom XML) and OPDS 2.0 (JSON) against built-in public catalogs
and any user-configured local or remote OPDS feeds (Calibre Content Server,
Calibre-Web, Kavita, Komga, or local OPDS bridges).
"""

from __future__ import annotations

import contextlib
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import Field

from ...logging_config import get_logger
from ...server import mcp
from ..book_management.add_book import add_book_helper
from ..shared.error_handling import format_error_response, handle_tool_error
from .opds_client import (
    add_custom_catalog,
    download_opds_book,
    fetch_opds_feed,
    list_all_catalogs,
    remove_custom_catalog,
    search_opds_catalog,
)

logger = get_logger("calibremcp.tools.import_export.manage_opds")

OPDSOperation = Literal[
    "list_catalogs",
    "add_catalog",
    "remove_catalog",
    "browse",
    "search",
    "import_book",
]


@mcp.tool()
async def manage_opds(
    operation: Annotated[
        OPDSOperation,
        Field(
            description=(
                "OPDS operation to perform: 'list_catalogs', 'add_catalog', 'remove_catalog', "
                "'browse', 'search', or 'import_book'."
            )
        ),
    ],
    catalog: Annotated[
        str | None,
        Field(
            description=(
                "Catalog name (from list_catalogs) or direct OPDS feed URL. "
                "Required for: browse, search, add_catalog (as name), remove_catalog."
            )
        ),
    ] = None,
    url: Annotated[
        str | None,
        Field(
            description=("Feed URL (for add_catalog / browse) or direct acquisition download URL (for import_book).")
        ),
    ] = None,
    query: Annotated[
        str | None,
        Field(description="Search query text. Required for: search."),
    ] = None,
    description: Annotated[
        str,
        Field(description="Optional human-readable description for add_catalog."),
    ] = "",
    search_template: Annotated[
        str | None,
        Field(
            description=(
                "Optional OpenSearch URL template containing {searchTerms} for add_catalog "
                "(auto-discovered if omitted)."
            )
        ),
    ] = None,
    username: Annotated[
        str | None,
        Field(description="Optional HTTP Basic Auth username for add_catalog."),
    ] = None,
    password: Annotated[
        str | None,
        Field(description="Optional HTTP Basic Auth password for add_catalog."),
    ] = None,
    preferred_format: Annotated[
        str,
        Field(description="Preferred ebook format for import_book (default: 'epub')."),
    ] = "epub",
    max_results: Annotated[
        int,
        Field(description="Maximum entries to return for browse/search (default: 20).", ge=1, le=100),
    ] = 20,
    check_duplicates: Annotated[
        bool,
        Field(
            description=(
                "Check each result against local Calibre metadata.db (read-only) "
                "to flag books already in your library (default: True)."
            )
        ),
    ] = True,
    library_path: Annotated[
        str | None,
        Field(description="Optional explicit Calibre library path for duplicate checking and import."),
    ] = None,
) -> dict[str, Any]:
    """
    Browse, search, and import ebooks from any OPDS 1.2 (Atom XML) or OPDS 2.0 (JSON) catalog.

    [RATIONALE]
    Consolidates OPDS catalog registry management, feed navigation, OpenSearch querying,
    local Calibre duplicate detection, and acquisition importing into one portmanteau tool.
    Works out of the box with public catalogs (standard-ebooks, gutenberg, internet-archive)
    and any user-configured local or remote OPDS feed via CALIBRE_OPDS_CATALOGS or add_catalog.

    SUPPORTED OPERATIONS:
    - list_catalogs: List all built-in, saved, and env-configured OPDS catalogs (credentials masked).
    - add_catalog: Save a custom OPDS catalog (requires catalog, url; optional search_template, auth).
    - remove_catalog: Remove a user-saved custom catalog (requires catalog).
    - browse: Fetch and parse an OPDS feed by catalog name or URL (requires catalog or url).
    - search: Search a catalog via OpenSearch or client-side fallback with local duplicate detection
      (requires catalog or url, and query).
    - import_book: Download an OPDS acquisition link and add it to Calibre (requires url).

    ## Return Format
    Dictionary containing:
    - success (bool): Whether the operation succeeded.
    - action (str): The executed operation name.
    - message (str): Concise human-readable summary.
    - Additional domain fields: catalogs, entries, navigation, next_page, search_mode, book, etc.

    ## Examples
    - manage_opds(operation="list_catalogs")
    - manage_opds(operation="search", catalog="standard-ebooks", query="frankenstein")
    - manage_opds(operation="add_catalog", catalog="local-bridge", url="http://127.0.0.1:8085/opds")
    - manage_opds(operation="import_book", url="https://standardebooks.org/.../book.epub")
    """
    try:
        if operation == "list_catalogs":
            cats = [c.public_dict() for c in list_all_catalogs()]
            return {
                "success": True,
                "action": "list_catalogs",
                "message": f"Found {len(cats)} configured OPDS catalog(s).",
                "count": len(cats),
                "catalogs": cats,
            }

        if operation == "add_catalog":
            if not catalog or not catalog.strip():
                return format_error_response(
                    error_msg="catalog (name) is required for add_catalog",
                    error_code="MISSING_PARAM",
                    error_type="ValueError",
                    operation=operation,
                    suggestions=["Provide catalog='my-opds' and url='http://127.0.0.1:8085/opds'"],
                    related_tools=["manage_opds"],
                )
            if not url or not url.strip():
                return format_error_response(
                    error_msg="url is required for add_catalog",
                    error_code="MISSING_PARAM",
                    error_type="ValueError",
                    operation=operation,
                    suggestions=["Provide url='http://...' pointing to an OPDS 1.2 or 2.0 feed"],
                    related_tools=["manage_opds"],
                )
            added = add_custom_catalog(
                name=catalog,
                url=url,
                description=description,
                search_template=search_template,
                username=username,
                password=password,
            )
            return {
                "success": True,
                "action": "add_catalog",
                "message": f"Registered OPDS catalog '{added.name}' ({added.url}).",
                "catalog": added.public_dict(),
            }

        if operation == "remove_catalog":
            if not catalog or not catalog.strip():
                return format_error_response(
                    error_msg="catalog (name) is required for remove_catalog",
                    error_code="MISSING_PARAM",
                    error_type="ValueError",
                    operation=operation,
                    suggestions=["Call manage_opds(operation='list_catalogs') to see removable catalogs"],
                    related_tools=["manage_opds"],
                )
            removed = remove_custom_catalog(catalog)
            if not removed:
                return {
                    "success": False,
                    "action": "remove_catalog",
                    "error": f"Custom catalog '{catalog}' not found (built-in and env-configured catalogs cannot be deleted here).",
                }
            return {
                "success": True,
                "action": "remove_catalog",
                "message": f"Removed custom OPDS catalog '{catalog}'.",
            }

        if operation == "browse":
            target = (url or catalog or "").strip()
            if not target:
                return format_error_response(
                    error_msg="catalog or url is required for browse",
                    error_code="MISSING_PARAM",
                    error_type="ValueError",
                    operation=operation,
                    suggestions=["Pass catalog='standard-ebooks' or url='https://.../opds'"],
                    related_tools=["manage_opds"],
                )
            feed = await fetch_opds_feed(
                catalog_or_url=target,
                max_results=max_results,
                check_duplicates=check_duplicates,
                library_path=library_path,
            )
            return {
                "success": True,
                "action": "browse",
                "message": (
                    f"Loaded OPDS {feed['opds_version']} feed '{feed['title'] or feed['catalog']}' "
                    f"({feed['entry_count']} entries, {len(feed['navigation'])} navigation links)."
                ),
                **feed,
            }

        if operation == "search":
            target = (catalog or url or "").strip()
            if not target:
                return format_error_response(
                    error_msg="catalog or url is required for search",
                    error_code="MISSING_PARAM",
                    error_type="ValueError",
                    operation=operation,
                    suggestions=["Call manage_opds(operation='list_catalogs') to see available catalogs"],
                    related_tools=["manage_opds"],
                )
            if not query or not query.strip():
                return format_error_response(
                    error_msg="query is required for search",
                    error_code="MISSING_PARAM",
                    error_type="ValueError",
                    operation=operation,
                    suggestions=["Provide query='author or title'"],
                    related_tools=["manage_opds"],
                )
            result = await search_opds_catalog(
                catalog_or_url=target,
                query=query.strip(),
                max_results=max_results,
                check_duplicates=check_duplicates,
                library_path=library_path,
            )
            in_lib = sum(1 for e in result["entries"] if e.get("already_in_library"))
            dup_note = f" ({in_lib} already in local library)" if result.get("duplicate_check_available") else ""
            return {
                "success": True,
                "action": "search",
                "message": (
                    f"Found {result['entry_count']} result(s) for '{query.strip()}' "
                    f"in '{result['catalog']}' via {result['search_mode']}{dup_note}."
                ),
                **result,
            }

        if operation == "import_book":
            if not url or not url.strip():
                return format_error_response(
                    error_msg="url (acquisition download URL) is required for import_book",
                    error_code="MISSING_PARAM",
                    error_type="ValueError",
                    operation=operation,
                    suggestions=["Pick an acquisition_links[].href from browse or search results"],
                    related_tools=["manage_opds"],
                )
            tmp_path, err = await download_opds_book(
                download_url=url.strip(),
                preferred_format=preferred_format,
                catalog_name=catalog,
            )
            if err or not tmp_path:
                return {
                    "success": False,
                    "action": "import_book",
                    "error": err or "Failed to download book from OPDS acquisition URL.",
                }
            try:
                import_res = await add_book_helper(
                    file_path=tmp_path,
                    fetch_metadata=True,
                    library_path=library_path,
                )
                return {
                    "success": bool(import_res.get("success", True)),
                    "action": "import_book",
                    "message": import_res.get("message") or f"Imported book from {url.strip()}",
                    "source_url": url.strip(),
                    "result": import_res,
                }
            finally:
                with contextlib.suppress(OSError):
                    Path(tmp_path).unlink(missing_ok=True)

        return format_error_response(
            error_msg=f"Invalid operation: '{operation}'",
            error_code="INVALID_OPERATION",
            error_type="ValueError",
            operation=operation,
            suggestions=["Use one of: list_catalogs, add_catalog, remove_catalog, browse, search, import_book"],
            related_tools=["manage_opds"],
        )
    except Exception as e:
        return handle_tool_error(
            exception=e,
            operation=operation,
            parameters={"catalog": catalog, "url": url, "query": query},
            tool_name="manage_opds",
            context="OPDS catalog operation",
        )
