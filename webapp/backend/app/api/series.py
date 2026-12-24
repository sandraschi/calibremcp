"""Series API endpoints."""

from fastapi import APIRouter, HTTPException, Query

from ..cache import _ttl_key, get_libraries_cache, get_ttl_cached, set_ttl_cached
from ..mcp.client import mcp_client
from ..utils.errors import handle_mcp_error

router = APIRouter()


@router.get("/")
async def list_series(
    query: str | None = None,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    letter: str | None = Query(None, description="Filter by first letter"),
    sort_by: str = Query("name", pattern="^(name|book_count)$"),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
):
    """List series with optional search and sorting. Cached 60s."""
    lib = get_libraries_cache().get("current_library") or ""
    key = _ttl_key(
        "series",
        lib=lib,
        query=query or "",
        limit=limit,
        offset=offset,
        letter=letter or "",
        sort_by=sort_by,
        sort_order=sort_order,
    )
    cached = get_ttl_cached(key)
    if cached is not None:
        return cached
    try:
        args = {"operation": "list", "limit": limit, "offset": offset, "sort_by": sort_by, "sort_order": sort_order}
        if query:
            args["query"] = query
        if letter:
            args["operation"] = "by_letter"
            args["letter"] = letter
        result = await mcp_client.call_tool("manage_series", args)
        set_ttl_cached(key, result)
        return result
    except Exception as e:
        raise handle_mcp_error(e)


@router.get("/stats")
async def get_series_stats():
    """Library-wide series statistics."""
    lib = get_libraries_cache().get("current_library") or ""
    key = _ttl_key("series_stats", lib=lib)
    cached = get_ttl_cached(key)
    if cached is not None:
        return cached
    try:
        result = await mcp_client.call_tool("manage_series", {"operation": "stats"})
        set_ttl_cached(key, result)
        return result
    except Exception as e:
        raise handle_mcp_error(e)


async def _library_series_analysis() -> dict:
    result = await mcp_client.call_tool("analyze_library", {"operation": "series"})
    if result.get("success") is False:
        raise HTTPException(status_code=503, detail=result.get("error"))
    return result


@router.get("/analysis")
async def get_series_analysis(
    series_name: str = Query(..., min_length=1, description="Series name, or a part of it"),
):
    """Reading order of a series and the numbers missing between its first and last volume."""
    try:
        data = await _library_series_analysis()
        wanted = series_name.strip().lower()
        matches = [s for s in data["reading_order_suggestions"] if wanted in s["series_name"].lower()]
        if not matches:
            return {"error": f"No series matching '{series_name}' in this library", "books": []}
        series = min(matches, key=lambda s: (s["series_name"].lower() != wanted, len(s["series_name"])))
        gaps = next((s for s in data["incomplete_series"] if s["series_id"] == series["series_id"]), None)
        missing = gaps["missing_indices"] if gaps else []
        books = [{**b, "owned": True} for b in series["reading_order"]]
        books += [{"index": n, "title": f"Volume {n}", "owned": False} for n in missing]
        books.sort(key=lambda b: b["index"] or 0)
        return {
            "series": series["series_name"],
            "books": books,
            "missing": [f"Volume {n}" for n in missing],
            "total_volumes": len(books),
            "owned_count": series["total_books"],
        }
    except HTTPException:
        raise
    except Exception as e:
        raise handle_mcp_error(e)


@router.get("/completion")
async def get_series_completion(
    min_books: int = Query(2, ge=1, description="Minimum books in series to include"),
    incomplete_only: bool = Query(True, description="Only return incomplete series"),
):
    """Which series have numbers missing between their first and last volume."""
    try:
        data = await _library_series_analysis()
        gaps = {s["series_id"]: s["missing_count"] for s in data["incomplete_series"]}
        return {
            "series": [
                {
                    "name": s["series_name"],
                    "owned": s["total_books"],
                    "total": s["total_books"] + gaps.get(s["series_id"], 0),
                }
                for s in data["reading_order_suggestions"]
                if s["total_books"] >= min_books and (s["series_id"] in gaps or not incomplete_only)
            ]
        }
    except HTTPException:
        raise
    except Exception as e:
        raise handle_mcp_error(e)


@router.get("/{series_id}")
async def get_series(series_id: int):
    """Get series details by ID."""
    try:
        return await mcp_client.call_tool("manage_series", {"operation": "get", "series_id": series_id})
    except Exception as e:
        raise handle_mcp_error(e)


@router.get("/{series_id}/books")
async def get_series_books(
    series_id: int,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    """Get all books in a series."""
    try:
        return await mcp_client.call_tool(
            "manage_series",
            {"operation": "get_books", "series_id": series_id, "limit": limit, "offset": offset},
        )
    except Exception as e:
        raise handle_mcp_error(e)
