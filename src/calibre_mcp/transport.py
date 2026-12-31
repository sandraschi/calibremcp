"""
Dual transport for CalibreMCP (FastMCP 3.1+): stdio, HTTP streamable, optional SSE.

PORTMANTEAU PATTERN RATIONALE: One ``run_server`` / ``run_server_async`` entry so CLI and
embedders do not fork transport logic; aligns with fleet env vars (MCP_HOST, MCP_PORT).

Environment Variables:
    MCP_TRANSPORT: ``stdio`` | ``http`` | ``sse``. Default: stdio.
    MCP_HOST: Bind address for HTTP/SSE. Default: 127.0.0.1.
    MCP_PORT: Port for HTTP/SSE. Default: 10720 (fleet 10700+).
    MCP_PATH: HTTP path. Default: /mcp.

CLI:
    ``--stdio``, ``--http``, ``--sse`` (legacy), ``--host``, ``--port``, ``--path``, ``--debug``.

Usage:
    from calibre_mcp.transport import run_server_async

    await run_server_async(mcp, server_name="CalibreMCP")
"""

import argparse
import asyncio
import logging
import os
from typing import Literal

logger = logging.getLogger(__name__)

TransportType = Literal["stdio", "http", "sse"]

# Environment variable standards
ENV_TRANSPORT = "MCP_TRANSPORT"  # stdio | http | sse
ENV_HOST = "MCP_HOST"  # default: 127.0.0.1
ENV_PORT = "MCP_PORT"  # default: 10720
ENV_PATH = "MCP_PATH"  # default: /mcp (HTTP only)


def get_transport_config() -> dict:
    """
    Get transport configuration from environment variables.

    Returns:
        Dictionary with transport, host, port, and path settings.
    """
    return {
        "transport": os.getenv(ENV_TRANSPORT, "stdio").lower().strip(),
        "host": os.getenv(ENV_HOST, "127.0.0.1").strip(),
        "port": int(os.getenv(ENV_PORT, "10720").strip()),
        "path": os.getenv(ENV_PATH, "/mcp").strip(),
    }


def create_argument_parser(server_name: str) -> argparse.ArgumentParser:
    """
    Create standardized CLI argument parser for MCP servers.

    Args:
        server_name: Name of the MCP server for help text.

    Returns:
        Configured ArgumentParser instance.
    """
    parser = argparse.ArgumentParser(
        description=f"{server_name} - FastMCP 2.14.4+ Server",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""
Environment Variables:
  {ENV_TRANSPORT}    Transport mode: stdio, http, sse (default: stdio)
  {ENV_HOST}         Bind address (default: 127.0.0.1)
  {ENV_PORT}         Port number (default: 10720)
  {ENV_PATH}         HTTP endpoint path (default: /mcp)

Examples:
  # STDIO mode (Claude Desktop)
  python -m {server_name.replace("-", "_")} --stdio

  # HTTP mode (web apps)
  python -m {server_name.replace("-", "_")} --http --port 10720

  # Via environment
  MCP_TRANSPORT=http MCP_PORT=10720 python -m {server_name.replace("-", "_")}
""",
    )

    transport_group = parser.add_mutually_exclusive_group()
    transport_group.add_argument("--stdio", action="store_true", help="Run in STDIO (JSON-RPC) mode (default)")
    transport_group.add_argument("--http", action="store_true", help="Run in HTTP Streamable mode (FastMCP 2.14.4+)")
    transport_group.add_argument("--sse", action="store_true", help="Run in SSE mode (deprecated, use --http)")

    parser.add_argument("--host", default=None, help=f"Host to bind to (default: ${ENV_HOST} or 127.0.0.1)")
    parser.add_argument("--port", type=int, default=None, help=f"Port to listen on (default: ${ENV_PORT} or 10720)")
    parser.add_argument("--path", default=None, help=f"HTTP endpoint path (default: ${ENV_PATH} or /mcp)")
    parser.add_argument("--debug", action="store_true", help="Enable debug logging")

    return parser


def resolve_transport(args: argparse.Namespace) -> TransportType:
    """
    Resolve transport type from CLI args with environment fallback.

    Priority:
        1. CLI arguments (--http, --stdio, --sse)
        2. Environment variable (MCP_TRANSPORT)
        3. Default (stdio)

    Args:
        args: Parsed CLI arguments.

    Returns:
        Transport type string.
    """
    if args.http:
        return "http"
    if args.sse:
        logger.warning(
            "SSE transport is deprecated. Consider using --http instead. "
            "SSE support will be removed in a future version."
        )
        return "sse"
    if args.stdio:
        return "stdio"
    # Fall back to environment variable
    env_transport = os.getenv(ENV_TRANSPORT, "stdio").lower().strip()
    if env_transport not in ("stdio", "http", "sse"):
        logger.warning(f"Invalid {ENV_TRANSPORT}='{env_transport}', defaulting to stdio")
        return "stdio"
    if env_transport == "sse":
        logger.warning("SSE transport is deprecated. Consider using MCP_TRANSPORT=http instead.")
    return env_transport  # type: ignore[return-value]


def resolve_config(args: argparse.Namespace) -> dict:
    """
    Resolve full transport configuration from CLI args and environment.

    CLI args take precedence over environment variables.

    Args:
        args: Parsed CLI arguments.

    Returns:
        Dictionary with transport, host, port, path settings.
    """
    env_config = get_transport_config()

    return {
        "transport": resolve_transport(args),
        "host": args.host if args.host is not None else env_config["host"],
        "port": args.port if args.port is not None else env_config["port"],
        "path": args.path if args.path is not None else env_config["path"],
    }


def run_server(mcp_app, args: argparse.Namespace | None = None, server_name: str = "mcp-server") -> None:
    """
    Unified server runner for all transport modes.

    This is the main entry point for running an MCP server with proper
    transport configuration based on CLI arguments and environment variables.

    Args:
        mcp_app: FastMCP application instance.
        args: Parsed CLI arguments (optional, will parse if None).
        server_name: Server name for logging and help text.

    Raises:
        Exception: If server fails to start.
    """
    # Simply run the async version
    asyncio.run(run_server_async(mcp_app, args, server_name))


async def run_server_async(mcp_app, args: argparse.Namespace | None = None, server_name: str = "mcp-server") -> None:
    """
    Asynchronous unified server runner for all transport modes.

    Args:
        mcp_app: FastMCP application instance.
        args: Parsed CLI arguments (optional, will parse if None).
        server_name: Server name for logging and help text.
    """
    if args is None:
        parser = create_argument_parser(server_name)
        args = parser.parse_args()

    # Configure logging
    if args.debug:
        logging.getLogger().setLevel(logging.DEBUG)
        logger.debug(f"Debug logging enabled for {server_name}")

    config = resolve_config(args)
    transport = config["transport"]

    logger.info(f"Starting {server_name} v{getattr(mcp_app, 'version', '?.?.?')}")
    logger.info(f"Transport: {transport.upper()}")

    try:
        if transport == "stdio":
            logger.info("Running in STDIO mode - Ready for Claude Desktop!")
            await mcp_app.run_stdio_async()

        elif transport == "http":
            host = config["host"]
            port = config["port"]
            path = config["path"]
            endpoint = f"http://{host}:{port}{path}"

            from pydantic import BaseModel

            class LaunchRequest(BaseModel):
                repo_path: str

            # Professional Fleet Launch Protocol Injection
            # Note: This endpoint is handled by the main FastAPI app in server.py
            # The fleet launch protocol is integrated into the main HTTP app

            class SearchQuery(BaseModel):
                query: str
                limit: int = 10
                search_type: str = "metadata"  # metadata or fulltext

            class ChatQuery(BaseModel):
                """Single-turn (message) or multi-turn (messages); same shape as webapp ``/api/llm/chat``."""

                message: str = ""
                context: str = ""
                messages: list[dict[str, str]] | None = None
                model: str = "gemma4:12b"
                stream: bool = False
                provider: str | None = None
                base_url: str | None = None

            # Note: HTTP endpoints are handled by the main FastAPI app in server.py
            # These endpoints would be integrated into the main HTTP app if needed

            # Note: HTTP endpoints are handled by the main FastAPI app in server.py
            # These endpoints would be integrated into the main HTTP app if needed

            logger.info(f"Running in HTTP Streamable mode: {endpoint}")

            # Inject CORS and Health for Antigravity discovery
            app = mcp_app.http_app()
            from fastapi.middleware.cors import CORSMiddleware

            app.add_middleware(
                CORSMiddleware,
                allow_origins=[
                    "http://127.0.0.1:10721",
                    "http://localhost:10721",
                    "http://tauri.localhost",
                    "https://tauri.localhost",
                    "tauri://localhost",
                    "http://127.0.0.1:10720",
                    "http://localhost:10720",
                ],
                allow_origin_regex=r"https?://(?:[a-zA-Z0-9-]+\.ts\.net|.*?\.tail-[a-f0-9]+\.ts\.net|tauri\.localhost|localhost|127\.0\.0\.1|192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}|100\.\d{1,3}\.\d{1,3}\.\d{1,3})(?::\d+)?$|^tauri://localhost$",
                allow_credentials=True,
                allow_methods=["*"],
                allow_headers=["*"],
            )

            from starlette.responses import JSONResponse

            async def health(request):
                return JSONResponse({"status": "ok", "server": server_name})

            from starlette.routing import Route

            app.routes.append(Route("/health", endpoint=health, methods=["GET"]))

            # Serve via uvicorn on mcp.http_app() so the CORSMiddleware above
            # actually applies. mcp_app.run_http_async() drops middleware
            # (it serves its own internal app) — silent CORS failure class.
            import uvicorn

            _uv_config = uvicorn.Config(app, host=host, port=port, log_level="warning")
            _uv_server = uvicorn.Server(_uv_config)
            await _uv_server.serve()

        elif transport == "sse":
            host = config["host"]
            port = config["port"]
            logger.warning("SSE mode is deprecated. Migrate to HTTP Streamable (--http).")
            logger.info(f"Running in SSE mode: http://{host}:{port}")
            await mcp_app.run_async(transport="sse", host=host, port=port)

    except asyncio.CancelledError:
        logger.info(f"{server_name} task cancelled")
    except Exception as e:
        logger.error(f"{server_name} failed: {e}", exc_info=True)
        raise


# Export public API
__all__ = [
    "TransportType",
    "ENV_TRANSPORT",
    "ENV_HOST",
    "ENV_PORT",
    "ENV_PATH",
    "get_transport_config",
    "create_argument_parser",
    "resolve_transport",
    "resolve_config",
    "run_server",
    "run_server_async",
]
