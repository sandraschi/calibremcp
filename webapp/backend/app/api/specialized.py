"""Specialized library organization API endpoints. Planned, not written yet."""

from fastapi import APIRouter, HTTPException

router = APIRouter()


@router.get("/japanese-organizer")
@router.get("/it-curator")
@router.get("/reading-recommendations")
async def specialized_not_implemented():
    """Not implemented. For what to read next, use /api/analysis/unread-priority."""
    raise HTTPException(status_code=501, detail="not_implemented: the curated passes are planned, not written yet")
