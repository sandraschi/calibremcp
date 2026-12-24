# Installing calibre-mcp

> First time? Read [docs/ONBOARDING.md](docs/ONBOARDING.md) — wrappee install, costs, sanity check.

## Option A — Desktop app (recommended)

**Download, double-click, done.** No Git, no Python, no `just`, no build step.

1. Go to [Releases](https://github.com/sandraschi/calibremcp/releases/latest)
2. Download **`calibre-mcp-<version>-setup.exe`**
3. Double-click the installer → finish the wizard
4. Launch **Calibre MCP** from the Start menu
5. The app finds the libraries Calibre knows about. For another one, see [docs/Configuration.md](docs/Configuration.md) (settings go in a `.env` file in `%APPDATA%\ai.fleet.calibre-mcp`)

That's it. The app starts its own backend on port **11328**, so it can run next to a source checkout (10720/10721). Logs: `%LOCALAPPDATA%\ai.fleet.calibre-mcp\logs`.

**In AI apps**, the installed server needs about 40 seconds before it answers for the first time. If the app reports a timeout, for example while the PC is busy, restart the app.

**Requirements:** Windows 10/11 and an existing Calibre library on disk. [WebView2](https://developer.microsoft.com/microsoft-edge/webview2/) if prompted.

---

## Other install paths

### Prerequisites (Options B–E only)

| Tool | Purpose |
|------|---------|
| Git, uv | Clone and run from source |
| Node.js | Webapp dev |
| just | Optional dev shortcuts |
| Calibre library | Book metadata + files |

Python **3.12+** for source installs.

---

## Option B — MCPB drag and drop

1. Go to [Releases](https://github.com/sandraschi/calibremcp/releases/latest)
2. Download `calibremcp.mcpb` (or build with `just mcpb-pack`)
3. Claude Desktop → Settings → MCP Servers → Install from file

MCP tools only — no desktop UI.

---

## Option C — Fastest from source (webapp)

```powershell
git clone https://github.com/sandraschi/calibremcp
cd calibremcp
.\webapp\start.bat
```

Or from PowerShell: `.\webapp\start.ps1` (starts backend **10720**, frontend **10721** in standalone mode without any external repository dependencies).

---

## Option D — MCP stdio only

```powershell
git clone https://github.com/sandraschi/calibremcp
cd calibremcp
uv sync
uv run calibre-mcp
```

Or: `just mcp`

---

## Option E — Developer mode

```powershell
winget install Casey.Just
git clone https://github.com/sandraschi/calibremcp
cd calibremcp
just sync-dev
just start-webapp-dev
```

Other recipes: `just test`, `just lint`, `just mcpb-pack`. List all: `just --list`.

**Build the Windows installer** (maintainers only): `just build-native` → [docs/TAURI.md](docs/TAURI.md).

---

## Verify installation

1. Desktop app running: the header shows **System Online**
2. `GET http://127.0.0.1:11328/api/health` → OK (source checkout: port 10720)
3. MCP prompt: *Search my Calibre library for recent science fiction.*

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| Desktop app won't start | Install [WebView2](https://developer.microsoft.com/microsoft-edge/webview2/) |
| Library not found | Set `CALIBRE_LIBRARY_PATH` to your `metadata.db` folder |
| Port 10720/10721 in use (source), 11328 (desktop app) | Stop other service on that port |
| `just` not found | Use Option A (no just) or Option C without just |
| Dependencies out of sync | `just sync-dev` or `uv sync --all-extras` |
| Windows Terminal Error `0x800700e8` (`ERROR_NO_DATA`) | Windows Terminal pseudoconsole pipe closed prematurely. Launch with `.\webapp\start.bat` or run PowerShell directly with `-NoExit`. |

---

*Feature overview: [README.md](README.md)*
