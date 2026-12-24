"""System management API endpoints."""

from fastapi import APIRouter, Query

from ..mcp.client import mcp_client
from ..utils.errors import handle_mcp_error

router = APIRouter()


@router.get("/help")
async def get_help(
    level: str = Query("basic", regex="^(basic|intermediate|advanced|expert)$"),
    topic: str | None = None,
):
    """Get comprehensive help system."""
    try:
        result = await mcp_client.call_tool(
            "manage_system",
            {
                "operation": "help",
                "level": level,
                "topic": topic,
            },
        )
        return result
    except Exception as e:
        raise handle_mcp_error(e)


@router.get("/status")
async def get_system_status(
    status_level: str = Query("basic", regex="^(basic|intermediate|advanced|diagnostic)$"),
    focus: str | None = None,
):
    """Get system status and diagnostic information."""
    try:
        result = await mcp_client.call_tool(
            "manage_system",
            {
                "operation": "status",
                "status_level": status_level,
                "focus": focus,
            },
        )
        return result
    except Exception as e:
        raise handle_mcp_error(e)


@router.get("/tools")
async def list_tools(category: str | None = None):
    """List all available tools."""
    try:
        result = await mcp_client.call_tool(
            "manage_system",
            {
                "operation": "list_tools",
                "category": category,
            },
        )
        return result
    except Exception as e:
        raise handle_mcp_error(e)


@router.get("/tools/{tool_name}/help")
async def get_tool_help(
    tool_name: str,
    tool_help_level: str = Query("basic", regex="^(basic|intermediate|advanced|expert)$"),
):
    """Get detailed help for a specific tool."""
    try:
        result = await mcp_client.call_tool(
            "manage_system",
            {
                "operation": "tool_help",
                "tool_name": tool_name,
                "tool_help_level": tool_help_level,
            },
        )
        return result
    except Exception as e:
        raise handle_mcp_error(e)


@router.get("/api-docs-info")
async def get_api_docs_info():
    """Return Swagger UI, ReDoc, and OpenAPI schema URLs for this server."""
    from ..config import settings

    base = f"http://localhost:{settings.PORT}"
    return {
        "swagger_ui": f"{base}/docs",
        "redoc": f"{base}/redoc",
        "openapi_json": f"{base}/openapi.json",
        "backend_port": settings.PORT,
        "note": "Open swagger_ui in a browser to explore and test all endpoints interactively.",
    }


@router.get("/health-check")
async def health_check():
    """Machine-readable health check for monitoring."""
    try:
        result = await mcp_client.call_tool(
            "manage_system",
            {
                "operation": "health_check",
            },
        )
        return result
    except Exception as e:
        raise handle_mcp_error(e)


@router.get("/content-server")
async def get_content_server_status():
    """Check if Calibre Content Server is running and reachable."""
    import os

    import httpx

    target_url = (
        os.environ.get("CALIBRE_CONTENT_SERVER_URL") or os.environ.get("CALIBRE_SERVER_URL") or "http://127.0.0.1:8099"
    ).rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=1.5) as client:
            resp = await client.get(f"{target_url}/")
            server_header = resp.headers.get("server", "")
            return {
                "online": resp.status_code == 200,
                "status_code": resp.status_code,
                "server": server_header,
                "url": target_url,
            }
    except Exception as e:
        return {
            "online": False,
            "error": str(e),
            "url": target_url,
        }
