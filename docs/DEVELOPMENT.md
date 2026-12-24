# Development

For using the app, see [INSTALL.md](../INSTALL.md). This page is for working on the source.

Tools: Git, [uv](https://docs.astral.sh/uv/), Node.js 22 and [just](https://github.com/casey/just). Python 3.12 or newer.

## From source

```powershell
git clone https://github.com/sandraschi/calibremcp
cd calibremcp
just sync
just start-webapp
```

The backend listens on port 10720 and the web app on 10721.

MCP server only:

```powershell
uv sync
uv run calibre-mcp
```

Entry in `claude_desktop_config.json` for a source checkout:

```json
{
  "mcpServers": {
    "calibre-mcp": {
      "command": "uv",
      "args": ["run", "--directory", "C:/path/to/calibremcp", "calibre-mcp"],
      "env": {
        "CALIBRE_LIBRARY_PATH": "C:/Users/you/Calibre Library"
      }
    }
  }
}
```

## Checks (the same as in CI)

```powershell
uv sync --all-extras
uv run ruff check src tests
uv run ruff format --check src tests
uv run python -m pytest tests/ -q --tb=short --no-cov
```

In `webapp/frontend`: `npm ci`, `npm run biome:ci`, `npm run check`.

## Packages

- Claude Desktop bundle: `just mcpb-pack`
- Windows installer: `just build-native`, see [TAURI.md](TAURI.md)
- Problems met while building: [BUILD_LOG.md](../BUILD_LOG.md)
