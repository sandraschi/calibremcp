
## [Unreleased]

### Fixed
- **Adding, changing and deleting books, and editing comments, never answered in AI apps**
  (Windows): `calibredb` inherited the connection to the AI app and waited on it. The same was
  true for FineReader OCR.
- Adding a book with a publisher, a rating or `fetch_metadata=False`, changing a cover or an ISBN,
  and deleting with `delete_files=False` failed on every call: `calibredb` has no such options.
  `delete_files=False` now moves the files to Calibre's trash bin. `convert_to` says that
  converting is a separate step.
- Several authors given as a list became one author with a comma in the name.

## [1.11.0] - 2026-12-26

### Added
- **OPDS 1.2 / 2.0 catalog discovery (`manage_opds`)**: core portmanteau tool to list, add/remove,
  browse, OpenSearch-query, and import from public OPDS catalogs (`standard-ebooks`, `gutenberg`,
  `internet-archive`) or any user-configured local/remote OPDS feed (`CALIBRE_OPDS_CATALOGS`),
  with read-only local duplicate detection against `metadata.db` (`docs/OPDS_GUIDE.md`).
- **The desktop app runs beside a source checkout**: its backend has its own port, 11328
  (10720/10721 stay with the source checkout), its settings are in `%APPDATA%\ai.fleet.calibre-mcp`,
  its logs in `%LOCALAPPDATA%\ai.fleet.calibre-mcp\logs`.
- Start page that says what is happening, and shows the reason and the log folder if the backend
  does not start.
- Installer page that asks before it registers the server in AI apps. Entries you made yourself
  are never overwritten or removed.
- The setting for the library folder in the `.mcpb` bundle is used now.

### Fixed
- **Books were added to, changed in or deleted from the wrong library** after switching libraries:
  writes went to the library from the start, not to the open one.
- `manage_metadata(operation="show")` failed on every call: fixed by Beehtrix (issue 17, pull request 19).
- Book lists, exports and series stopped at 20 books; full text search and several filters
  returned wrong or no results (issue 18).
- Tag statistics, duplicates, series analysis and library health returned zeros. They now read the
  open library.
- Comments, exports and the EPUB viewer.
- Series Analysis, the completion report, combined search and bulk update, delete and export in the
  web app: every call failed.
- AI synopsis, critical reception, topic research and book research failed in every AI app.
- Canon lists did not load on PCs where Windows lacks a root certificate.
- In AI apps, most tools that read the library failed until a book search had opened it.
- `calibre_ocr` could not run, and was missing on Python 3.12 and 3.13.
- `manage_library_operations`: `analyze_series`, `merge_series` and `list_books` failed on every
  call. Merging shows its plan first (`dry_run`) and numbers the books after the last one.
- The search and sort forms, book pages and series pages in the desktop app.
- The chat page opened scrolled into an empty area. The sidebar and the page now scroll separately.
- Books without a cover showed a broken image in the inbox, reading and duplicates pages.
- The backend stopped answering when the diagnostics page was opened.
- The overview said the Calibre content server was online without looking.
- `manage_import(operation="from_path")` was missing its branch guard and could not run; also added `opds_search` and `opds_import` operations.

### Changed
- What was never written now says so instead of answering with nothing: format conversion, tag
  organization, automatic metadata fixes, renumbering series and the curated passes. Their buttons are gone.
- The registry entry, bundle, installer and server all report the same version.

## [1.10.0] — 2026-10-15

### Added
- **Canon Coverage page + `canon_coverage` tool** (`/canon`, sidebar → Discover):
  Gutenberg Top 100 (live, title-level, one-click import IDs), Nobel laureates
  (live API, all 116, author-level), paste-your-own lists (Mustich slices),
  and **Delphi Editions** (1020-product catalog snapshot vs owned Delphi
  volumes, author-level, per-author shop links). Missing tables carry
  buy/source hints; owned lists collapse.
- **Delphi tab extras**: owned-before-missing tables, A–Z surname filter,
  cards/list switch, A–Z/Z–A sort, per-row **"Who is that?"** modal with live
  Wikipedia bio + thumbnail (no invented facts).
- **Collection contents engine (`inspect_contents`)**: Delphi-style Complete
  Works omnibuses hide dozens of works in one row — scan (metadata candidates),
  index (NCX/nav/spine TOC parse, stdlib-only, 25-work threshold), contents,
  search. Sidecar `collection_index` table; contained works are findable but
  never counted as library books. Live-proven: Gaskell 69 works, Holmes 125,
  "wisteria lodge" resolves to its story.
- **Canon ↔ contents integration**: contained works count as owned in coverage
  checks with host-volume evidence (closes the Orczy-class blind spot).
- **Help overhaul**: real markdown rendering (react-markdown + GFM tables),
  sticky TOC, new tabs — Guides, Ebooks Guide, Copyright & AI (grey libraries,
  Privatkopie, Books3/gobble, Bartz $1.5B / Kadrey / NYT case table),
  Content Server, Why E-Reading. Same renderer fixed the help modal too.
- **New docs**: `CONTENT_SERVER.md` (setup, fallback integration, copy-back
  watchlist), `EBOOKS_GUIDE.md` (free/commercial/community/bibliography,
  grey libraries, DIY/jisui scanning, megaprojects), `READING_ESSAY.md`
  (12-chapter meta essay incl. Buchpreisbindung footgun), `delphi_catalog.json`
  snapshot. ONBOARDING gained Sharing setup + first-import walkthrough.

### Fixed
- **`query_books(operation="recent")` crash**: `BookService` never had
  `get_recent_books` (only the repo did), and the caller assumed Pydantic
  `.dict()` while the service returns plain dicts. Method added
  (timestamp-desc, clamped), caller shape-tolerant.
- **Writes blocked by open GUI**: add/update/delete/metadata went
  `--library-path`-only and died on the Calibre lock. Shared `calibredb_runner`
  (direct first, `--with-library` content-server fallback on lock markers,
  180 s budget); needs `CALIBRE_SERVER_URL` + sharing credentials in `.env`.
  Live-proven with GUI open (31 MB import, metadata, add+remove).
- **Sort threads**: `sort_by=name|book_count` + `sort_order` through authors,
  series, publishers (MCP → REST → frontend); fixed series/publisher table
  paths silently name-sorting on `book_count` (real count subqueries now).
- **Taxonomy pages**: shared Cards/List toggle + server-side sort toolbar on
  authors/series/tags/publishers; URL-driven views.
- **REST client tool-map**: `canon_coverage` / `inspect_contents` registered in
  both fallback maps (direct + `module:function` forms).

## [Unreleased] — 2026-10-09 (assfix)

### Fixed
- **MCPB manifest**: `mcpb/manifest.json` `${PWD}/src` → `${__dirname}/src` (Claude Desktop never expands `${PWD}`; bundle would not start).
- **mcpb/src untracked**: 226-file staged copy removed from git index (derived artifact, regenerated every pack; `.gitignore` already covered it).
- **CORS**: webapp backend `allow_origin_regex` unconditional (was gated on `CALIBRE_TAURI`); MCP transport serves via `uvicorn.Server` on `mcp.http_app()` so CORSMiddleware applies (was `run_http_async`, which drops it); `uvicorn` promoted to direct dependency.
- **Self-termination**: `manage_system(operation="shutdown")` MCP op + `POST /api/shutdown` (200-then-exit) for the fleet launcher; `GET /api/capabilities` standard shape added.
- **hello_world double-wrap**: returns helper dict directly (matches list_tools/health_check pattern); fixed 2 stale unit asserts.
- **Docs/naming**: README/INSTALL GitHub URLs corrected to `sandraschi/calibremcp` (the real remote); FastMCP badge 3.2→3.4; added `docs/ONBOARDING.md` + MCPB one-liner.
- **CI**: added Pyright (informational, `continue-on-error` — 866-error backlog) + `npm run check` (tsc) gates; `just mcpb-pack` + `just cua-nsis-test` recipes; `scripts/mcpb-pack.ps1` fleet shim.
- **Ruff**: `T20` print-ban enforced with per-file-ignores for tests/tools/root scripts; 1 unformatted file reformatted.

## [1.9.0] — 2026-09-11

### Added
- **Embedded Web Reader Overlay**: Direct in-app e-book reading inside `BookModal` using Calibre Content Server's native `viewer.js` engine (`http://goliath:8099/`) with full-screen iframe, title header, pop-out to new tab, and exit controls.
- **Dedicated WebApp Views**:
  - `/library-health`: Database integrity checks (`PRAGMA integrity_check`), missing covers/formats audit, actionable recommendations, and re-scan controls.
  - `/duplicates`: Duplicate candidate clusters grouped by title similarity, author match, and ISBN collisions with side-by-side cover and format comparison.
  - `/reading`: Reading Queue prioritized by rating, author prominence, and series continuity + Reading Analytics (completion metrics, categories breakdown).
  - `/collections`: Virtual shelves browser with 1-click presets ("5-Star Masterpieces", "Unread Sci-Fi", "Epic Series Starters", "Quick Reads") and custom rule builder.
- **Hybrid Search (Reciprocal Rank Fusion)**: Added `hybrid_search` operation to `calibre_rag` portmanteau tool, combining Calibre FTS5 lexical rankings (`full-text-search.db`) and LanceDB semantic vector embeddings (`lancedb_calibre`) using RRF with $k=60$.
- **Incremental LanceDB RAG Sync**: Added `upsert_book_metadata(book_id)` and `remove_book_metadata(book_id)` hooked into `manage_books` (`add`, `update`, `delete`) to keep LanceDB vectors synchronized with the library without full rebuilds.
- **Production Artifacts**: Built and certified `dist/calibre-mcp.mcpb` (MCPB v0.2 spec via `@anthropic-ai/mcpb@2.1.2`) and `dist/Calibre MCP_1.8.6_x64-setup.exe` (Tauri v2 NSIS bundle).

### Fixed
- **Pytest collection NameError**: Fixed missing `mcp` and `book_service` imports in `tools/test_concurrency.py` and synced `mcpb` package trees.
- **Next.js App Router route collision**: Separated `/library-health` UI page from `/health` API probe route.
- **Backend system probe**: Fixed route decorator in `webapp/backend/app/api/system.py` and added Content Server status probe.

---

## [Unreleased] — 2026-07-09

### Fixed
- **Tauri build no longer breaks webapp:** `native/build.ps1` now restores standalone `.next/` cache after building with `TAURI_BUILD=1` (was leaving `basePath:/app` in routes manifest, breaking `next start`)
- **Frontend standalone server now works:** `webapp/start.ps1` uses `node .next/standalone/server.js` with `PORT=10721` instead of `npm run start` (incompatible with `output: 'standalone'`); auto-copies `.next/static` into standalone output
- **`backend.rs` self-kill removed:** `free_port()` no longer kills `calibre-mcp-native.exe` by name (was killing the current process)
- **`backend.rs` missing `MCP_TRANSPORT=http`:** Added env var so backend opens HTTP port 10720 instead of stdio
- **`transport.py` Starlette `@app.get` crash:** Replaced FastAPI-style decorator with Starlette `Route` for health endpoint
- **PyInstaller metadata fixes:** Added `annotated_doc-` and `annotated-doc-` to `_keep_dist`; added `hooks/runtime-opentelemetry.py` for `StopIteration` crash
- **`build.ps1` bundles `.env.example` instead of `.env`:** Prevents personal API key leakage into installer
- **Tauri app frontend fixed:** `main.rs` navigates to backend URL immediately (with window retry); `loading.html` removed (was set as `frontendDist` but broke Tauri — needs a directory)
- **OpenTelemetry crash in frozen exe fixed:** `build.ps1` patches `opentelemetry.context` StopIteration fallback; runtime hook sets `OTEL_PROPAGATORS=none`
- **CUA smoke test improved:** pywinauto window detection (filters classic Calibre by class_name); `_release_mouse()` in finally; traceback logging for phase failures
- **Nav links now UIA-accessible:** `aria-label` on every sidebar `<Link>`; `core:window:allow-set-focus` permission added to capabilities

### Added
- **Session context injection:** `.claude-plugin/plugin.json`, `hooks/hooks.json`, updated `.cursorrules` and `.windsurfrules` with tool-awareness prompt — agents now know calibre-mcp's capabilities on session start
- **`just cua-nsis-test` recipe:** Runs CUA-NSIS smoke test (install → launch → verify → uninstall)
- **Playwright tests expanded:** From 2 to 9 tests covering backend health, API endpoints, page loads, console error detection

## [Unreleased] — 2026-07-05 (continued)

### Added
- **Agentic chat:** `/api/llm/agentic` endpoint with proper OpenAI-compatible tool calling (ReAct loop, 6 MCP tools, up to 5 tool calls per turn)
- **Custom personality:** Editable textarea when "Custom" personality is selected, persisted to localStorage
- **Model settings:** Auto-fetch models on provider/URL change, default model selector saved to localStorage, chat reads saved preference
- **Book description preview:** List view shows first 2 lines of rendered HTML description

### Changed
- **Chat rewrite:** Uses `/api/llm/agentic` with native `tool_calls` instead of fragile keyword matching + JSON parsing
- **AppLayout:** `h-screen` instead of `min-h-screen` for fixed viewport height + `main` is `flex-col` for proper child sizing
- **Logger modal:** Level filter dropdown (Error/Warning/Info/Debug), auto-scroll toggle, refresh button, color-coded log levels
- **Sidebar:** Collapse toggle moved into header bar (right edge, per fleet standard)
- **Zoom hook:** Keyboard shortcuts (Ctrl+Plus/Minus/0) added, dev browser fallback uses CSS `zoom`
- **Containers dropdown:** Removed from topbar (was fleet infra noise in e-book app)

### Fixed
- **LLM timeout:** Increased from 30s to 120s; agentic endpoint wrapped in try/except for friendly error messages
- **Hydration error:** `suppressHydrationWarning` on `<body>` for Dark Reader + ZoomControls uses `useState(1.0)` with post-mount localStorage read
- **API routes:** Restored missing `/api/llm/models` and `/api/llm/chat` endpoints (accidentally dropped in rewrite)
- **CORS:** Explicit Tauri origins with `CALIBRE_TAURI` env var gating

---

## [Unreleased] — 2026-07-05

### Added
- **API endpoints:** `/api/v1/diagnostics` for CUA smoke testing, `/api/health` as alias for `/health`
- **Zoom UI:** `-` `100%` `+` controls in topbar + Ctrl+Plus/Minus/0 keyboard shortcuts
- **Logger modal:** Now shows live backend logs instead of raw system status JSON

### Changed
- **Webapp backend merge:** Single FastAPI process on 10720 serves REST API, MCP at `/mcp`, health, diagnostics — no port conflict
- **Health endpoint:** Returns full shape (server, version, uptime, tool_count, providers)
- **CORS:** Explicit Tauri origins with `CALIBRE_TAURI` env var gating
- **NSIS hooks:** Fleet-standard (Stop-Process layer, UninstallPrevious, Sleep 3000, ExecWait)
- **Tauri backend spawn:** Fleet-standard MCP_PORT/MCP_HOST env vars, 240s kill poll with UAC escalation, TCP health check
- **Chat page:** Full SOTA rewrite — localStorage persistence, export/clear, provider status, example prompts, data-testids
- **Sidebar:** Collapse toggle moved to top (fleet standard)
- **Zoom:** Dev browser fallback uses CSS `zoom` instead of `transform: scale()` (fleet standard)
- **Containers dropdown:** Removed from topbar (was fleet infrastructure noise in an e-book app)
- **API routes:** Fixed arXiv double-prefix bug, health/help/status route mismatches
- **Version gaslights:** All version strings unified to `1.8.6` (was split across `1.0.0`, `1.4.0`, `1.8.6`)

### Fixed
- **Diagnostics tool_count:** Returns real tool count instead of hardcoded `0`
- **`plex_media` filter bug:** Genre, year, actor, director, min_rating, unwatched params now actually passed through to search
- **Hydration error:** `suppressHydrationWarning` on `<body>` for Dark Reader browser extension
- **Console spam:** Removed `CALIBRE_DEBUG` print statements from webapp backend

---

## [Unreleased] — 2026-06-17

### Added
- **GPU RAG (fleet standard):** `just rag-gpu-install`, `just rag-gpu-metadata`, `just rag-cpu-install` — fastembed-gpu + onnxruntime-gpu with batched embed (CPU 64 / GPU 256). Scripts: `enable-rag-gpu.ps1`, `run-rag-gpu-metadata.ps1`, `rag_reindex_metadata.py`, `fastembed_gpu.py`.
- **Passage RAG filters:** `rag_retrieve` and `/rag` webapp support optional `book_ids` and `formats` query filters (LanceDB prefilter).

### Changed
- Metadata and content LanceDB stores use fleet `create_text_embedding()` instead of plain CPU fastembed.

---

## [Unreleased] — 2026-06-17

### Fixed
- **PyInstaller PYZ import bug**: stdlib modules (`difflib`, `statistics`, `pydoc`) failed to import at runtime despite being in the PYZ archive. Fix: `noarchive=True` in spec forces all `.pyc` to extract to disk.
- **Frontend `/app/` 404**: StaticFiles mount returned 404 at request time due to Starlette path normalization on Windows temp dirs. Fix: `os.path.realpath()` + `follow_symlink=True`.
- **Missing `jwt` module**: Added PyJWT to `collect_all` packages in spec.
- **Missing `statistics` module**: Added to `hiddenimports`.

### Changed
- `calibre-mcp-backend.spec`: `noarchive=False` → `noarchive=True`
- `webapp/backend/app/main.py`: StaticFiles mount uses `os.path.realpath()` + `follow_symlink=True`
- `webapp/frontend/next.config.js`: Added `basePath: '/app'` for Tauri builds (fixes `/_next/` asset 404s)
- `webapp/backend/app/config.py`: Added `http://goliath:10721` to CORS_ORIGINS for Tailscale access

---

## [Unreleased] — 2026-06-14

### Added
- Tauri CORS: 	auri://localhost, http://tauri.localhost, https://tauri.localhost in CORS origins
- Tauri CORS: _TAURI env var toggle with allow_origin_regex for secure WebView access
- build.ps1: auto-copy NSIS installer to dist/ on build
- CUA-NSIS: config-driven smoke test (`scripts/cua-smoke.py`, `scripts/cua-nsis-config.json`)
- CUA-NSIS: `just build-native` + `just cua-nsis-test` recipes
- CUA-NSIS: 11-phase smoke (install, launch, WebView OCR, feature route, diagnostics, uninstall)
- CUA-NSIS: local certification — all 11 phases pass locally (2026-06-14)

### Changed
- CORS: allow_origins=["*"] → explicit origins list for Tauri webview compatibility
# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.8.6] - 2026-06-08

### Added

- **Fleet MCP tool metrics**: `fleet_tool_metrics.py` Prometheus counters/histograms wired in `server.py`.
- **Root `start.bat`**: Thin wrapper delegating to `start.ps1` for fleet launchers.

### Changed

- **Tauri desktop 1.8.6**: Production backend on port 10720 with hardened native spawn.
- **Docker compose**: Unified monitoring labels (`monitoring.unified`, `monitoring.job`).
- **Documentation**: Hub/index cleanup (pywinauto pattern); archive banners on stale fleet-import docs.
- **Package identity**: `uv.lock` aligned to PyPI name `calibremcp`.

## [1.8.0] - 2026-04-18

### Industrialization & SOTA Hardening
- **Pydantic V2 Migration**: Completed mandatory upgrade from legacy `@validator` to `@field_validator(..., mode="after")` + `@classmethod` for all models. Standardized on `v2`-native validation patterns.
- **Ruff Linting Excellence**: Resolved over 100 manual linting violations (TRY400, B904, PTH, SIM, S110). Replaced silent `except: pass` with `contextlib.suppress`.
- **Backend Modernization**: Systematic migration from `os.path` to `pathlib.Path` in core service and server modules.
- **Structured Logging**: Standardized on `logger.exception` for diagnostic-rich error reporting across the MCP lifecycle.
- **Robustness**: Replaced deprecated `TimeoutError` aliases and established binary `stdio` hygiene for Windows compatibility.
- **Venv Repair**: Resolved environment corruption where site-packages were accidentally modified during bulk refactoring. Recreated `webapp/backend` venv with Python 3.12.9.

### Fixed
- **Query Tools Resilience**: Fixed major syntax and indentation errors in `book_tools.py` and `metadata_rag.py` introduced during automated industrialization.
- **Model Registration**: Fixed `PydanticUserError` runtime blockers in the book model registry.

## [1.7.0] - 2026-04-16

### Added

**`media_research_book` — Deep book research tool**

New MCP tool and REST endpoint `POST /api/rag/research/{book_id}`.

Given any book ID from your Calibre library, fetches and synthesises:
- Wikipedia article (book) — summary, plot, reception, adaptations, accolades
- Wikipedia article (author) — biography and bibliography context
- SF Encyclopedia — for SF/fantasy/space opera/cyberpunk tagged books
- TVTropes Literature page — for fiction (best-effort, graceful fallback)
- Anime News Network Encyclopedia — for manga/light novel/anime tagged books
- Open Library — for books with ISBN identifier

All sources fetched concurrently with per-source timeout and graceful failure.
Source routing is automatic based on Calibre tags/genres.

Local data combined into synthesis: your rating, series, personal notes from
`calibre_mcp_data.db`, and top RAG passages from content index if built.

Synthesised via LLM sampling into a structured markdown report with sections:
Overview, The Author, Plot & Content, Critical Reception, Themes & Tropes,
Adaptations & Related Media, If You Liked This, Your Library.

Requires sampling-capable MCP client (Claude Desktop / Cursor).

**Frontend: Research tab on RAG page**

Fourth tab on `/rag` page alongside Metadata / Passages / Synopsis.
- Book ID input with spoilers toggle
- Source attribution bar (green = fetched, grey = failed)
- Local data badges (rating stars, series, notes indicator, RAG passage count)
- Full report rendered in scrollable panel

**Spec documented at `docs/BOOK_RESEARCH_SPEC.md`**



### Added

**Calibre plugin — first working release**
- `calibre_plugin/` is now fully functional and tested. Install with `calibre-customize -b calibre_plugin` or from the pre-built ZIP.
- Extended metadata panel (`Ctrl+Shift+M`): First Published, Translator, personal notes — stored in `calibre_mcp_data.db`, shared with the MCP server. Works standalone with no webapp required.
- VL from Query: calls `/api/search`, retrieves book IDs, creates a Calibre saved search as a virtual library.
- Config dialog: server URL, DB path override.
- Full dev/test script at `scripts/calibre-plugin-test.ps1` with full Windows paths.
- Complete documentation at `calibre_plugin/README.md` and `docs/integrations/CALIBRE_INTEGRATION_GUIDE.md`.

**RAG API — new endpoints**
- `GET /api/rag/retrieve` — full-text passage retrieval via `rag_retrieve` (LanceDB content index)
- `POST /api/rag/content/build` — build/rebuild the content index (separate from metadata index)
- `POST /api/rag/search` — combined portmanteau search via `calibre_rag`
- `POST /api/rag/synopsis/{book_id}` — RAG-synthesised spoiler-aware synopsis via `media_synopsis`
- `POST /api/rag/critical-reception/{book_id}` — critical reception synthesis
- `POST /api/rag/deep-research` — cross-book thematic analysis
- `POST /api/rag/metadata/export` — JSON metadata export for external pipelines

**Series API — new endpoints**
- `GET /api/series/analysis?series_name=` — reading order + owned/missing breakdown for a named series
- `GET /api/series/completion` — library-wide series completion report

**Webapp frontend — RAG page overhaul**
- Three-tab interface: Metadata search / Passage retrieval / Synopsis generator
- Separate build controls for metadata index (fast) and content index (slow/large libraries)
- Passage results with `<mark>` snippet highlighting
- Synopsis panel with spoilers toggle

**Webapp frontend — Series Analysis page**
- New page at `/series/analysis`
- Named series lookup with progress bar (owned/total ratio)
- Reading order list with Owned/Missing badges, links to book pages
- Accessible from sidebar and from the Series list page header

### Fixed
- All stale port 13000 references corrected to 10720 throughout plugin, webapp backend config, and MCP client.
- CORS origins corrected from port 13001 to 10721.
- `config_widget.py` fallback URL was writing 13000 back on empty save — fixed.
- Archived stale `CALIBRE_PLUGIN_IMPLEMENTATION_NOTES.md` (January 2025 checklist, superseded).
- Replaced 22KB boilerplate `CALIBRE_INTEGRATION_GUIDE.md` with accurate architecture doc.


### Added
- **SOTA 2026 Industrialization**: Fleet-wide modernization for April 2026 standards.
- **FastMCP 3.2.0 Parity**: Full integration of native prompts, skills, and sampling features.
- **Biome Integration**: High-fidelity linting and formatting toolchain for the web dashboard.
- **Universal Connect Pattern**: Support for multiple simultaneous clients via stdio and HTTP transports.
- **Concurrency Safety**: Thread-safe database operations preventing race conditions in multi-client environments.

### Changed
- **Codebase Hardening**: Purged all executable `print` statements to ensure strict JSON-RPC protocol compliance.
- **Ruff Standard**: Aligned with 120-character line length and expanded SOTA linting rules.
- **Webapp Performance**: Optimized Next.js dashboard with adjacent port assignments (10722).

### Fixed
- **FastAPI Routing Error**: Removed legacy decorators to align with FastMCP 3.2+ architecture.
- **Database Concurrency**: Implemented thread-safe operations with row-level locking.
### Added
- **Import Hub Stabilization**: Comprehensive hardening of automated book ingestion sources.
- **Anna's Archive UX Optimization**:
    - Automatic detection of interactive "landing pages" (CAPTCHAs and timers).
    - Improved mirror management with support for custom mirrors via `ANNAS_MIRRORS` environment variable.
    - Specialized error code `MANUAL_INTERACTION_REQUIRED` for mirrors requiring browser fallback.
- **arXiv Reliability**:
    - Exponential backoff retry logic (5 attempts) to mitigate `HTTP 429` rate limiting.
    - Custom User-Agent string to comply with arXiv API usage guidelines.
- **Global Import Settings**:
    - Persistent UI settings for target library selection.
    - Automated tag injection (e.g., "automated-import") and series assignment for incoming books.
- **Documentation**: New [DOWNLOAD_SITES.md](docs/DOWNLOAD_SITES.md) guide detailing mirror configurations and technical requirements.

## [1.4.0] - 2026-03-27
### Added
- **MCPB — mcp-central-docs alignment:** `mcpb/manifest.json` v0.2 with `python -m calibre_mcp`, `tools` as `{name, description}` list, `user_config`, compatibility.
- **docs/PROMPTS.md** — MCP `@mcp.prompt()` catalog with suggested tool pairings.
- **docs/COOKBOOK.md** — Goal-oriented recipes (FTS vs RAG lanes, workflows).
- **skill://calibre-expert** — Bundled expert skill for library management.
- **Self-contained LanceDB vector store** — Decoupled RAG logic for easier maintenance.
- **Metadata RAG build progress** — Background build with percentage gauge and status polling for large libraries.
### Changed
- **GitHub Actions:** Unified `ci.yml` and released-based `ci-cd.yml` with PyPI publishing.
- **Webapp startup SOTA** — Port reservoir 10720/10721; `start.ps1` with zombie clear.
- **FastMCP 3.1 Tool Preloading** — Fixed issues with module resolution on Windows.
### Fixed
- **Book isbn/lccn AttributeError** — Fixed ORM mapping for identifiers.
- **Webapp layout** — Standardized 3-column layout and improved topbar accessibility.

## [1.3.0] - 2026-02-26
### Added
- **Neural Media RAG Portmanteau**: Unified semantic search and Q&A tool powered by LanceDB.
- **DeepIngestor**: Full-text parsing and semantic chunking for high-density embeddings.
- **Agentic Synthesis API**: Expanded webapp backend with search/chat endpoints for central docs integration.

## [1.2.0] - 2026-02-04
### Added
- **MCPB Packaging**: Support for bundle-based installation.
### Fixed
- **Startup Reliability**: Standardized on system Python and fixed dependency resolution.

## [1.1.0] - 2026-01-22
### Added
- **Natural Language Search**: Intelligent query parsing with FastMCP sampling.
- **Auto-Open Books**: Unique search results automatically launch in system viewer.
- **Title-Specific Search**: Precise title matching bypassing FTS.

## [1.0.0] - 2025-10-21
### Added
- Initial release with core library management tools.
