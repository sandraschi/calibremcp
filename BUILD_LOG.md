# calibre-mcp — Build Log

> **Purpose:** Track build failures, regressions, and fixes during NSIS/PyInstaller builds.
> This is NOT a changelog (functional changes) — it records build-process issues
> so we can recover faster when a pattern repeats.

## 2026-12-26 v1.11.0 (final rebuild with OPDS)

Rebuilt after adding `manage_opds` (OPDS 1.2/2.0 client), installer 187.7 MB (`d70d4cf02009`), `.mcpb` 609.6 KB (`5cea27dd`).

- **`.mcpb` Step 10 standalone launch failed with `ImportError: attempted relative import with no known parent package`** on `server.py` line 313 (`from .skills_encoding`). Converted all 3 relative imports in `server.py` to absolute `from calibre_mcp...`; Step 10 passed.
- **Stale `.bak` files in `mcpb/`** tripped `mcpb/pack.ps1` Step 6 pollution check; removed before packing.
- **Stale `webapp/frontend/.next/types/app/curated/page.ts`** tripped `tsc --noEmit` in `native/build.ps1` (page removed in 1.11.0). Deleted `.next/` and `out/` before rebuild; Next.js static export + PyInstaller + Tauri NSIS succeeded cleanly.
- **CUA NSIS smoke test**: 13/13 phases passed (`all_passed=True`, 27/27 sidebar pages navigated, 189 backend requests, 0 log errors after rotating stale 2026-07-10 `backend-spawn.log`).

## 2026-12-24 v1.11.0

Built in a fresh clone with Python 3.12 (Tauri CLI 2.11.2), installer 186 MB, backend 184 MB.

- **The backend stopped at launch with `StopIteration` in `opentelemetry/context`.** The spec kept
  `opentelemetry-` metadata, but the folder is named `opentelemetry_api-*`, and the package was not in
  the `copy_metadata` list. Both corrected (TAURI_PRODUCTION_PITFALLS section 16, row 4). The check in
  `native/build.ps1` caught it before an installer was made.
- **The OCR tool was missing on Python 3.12 and 3.13** because `got_ocr.py` used `Image.Image` in
  annotations while `Image` is None without torch. Python 3.14 does not evaluate annotations, so tests
  there passed. CI uses 3.12: run the tests with it too.
- **The packed bundle had old prompts**: `mcpb-pack.ps1` copies `assets/prompts` over
  `mcpb/assets/prompts`. Edit the files in `assets/prompts`.
- **First screen test failed (2026-12-26).** The app log had a circular import: `app/mcp/client.py` loaded a
  tool module before `calibre_mcp.server`, so the first tool registration broke off and a second one hid it.
  Pages and routes all worked, so read the server log for ERROR lines too. `nav_must_include` must not name
  the start page. The log check reads the whole file, including errors of older versions.
- **Start time**: the installed server needs about 40 seconds before it answers an AI app (13 to unpack,
  the rest to load the unpacked files), 12 seconds from source. With another build running it took 50
  to 90 seconds, and Claude Desktop gives up after 60. A folder instead of a single file would avoid it.

## 2026-08-26 Tauri NSIS — blank UI / "problem with basepath"

**Symptom:** Rebuilt NSIS installer rendered blank/broken app. Root cause traced to `basePath` in `webapp/frontend/next.config.js`.

**Root cause:** A working-copy edit dropped `basePath: '/app'` from the Tauri branch (`output: 'export'`). The backend serves the static export as an SPA mounted at `/app` (webview navigates to `http://127.0.0.1:10720/app/`). Without basePath, Next.js emits **absolute** `/_next/...` asset URLs and `/books` page links, which 404 under the `/app` mount → blank UI.

**Fix:** Restored `basePath: '/app'` for `TAURI_BUILD=1`. Verified via `scripts/build-tauri-frontend.ps1`: `out/index.html` stays at root but now references `/app/_next/...`, `/app/books/`, etc., which resolve correctly when `out/` is mounted at `/app` by `SPAStaticFiles`.

**Verification:** `npm run build` (TAURI_BUILD=1) exports clean; `out/index.html` + `out/_next/` present; all `src/href` asset refs prefixed `/app/`.

**Detection:** Grep the built `out/index.html` for asset refs. If they start `/_next/` (not `/app/_next/`), basePath is missing and the installer will render blank.


## 2026-06-23 v1.8.6

### PyInstaller runt (14 MB instead of 186 MB)

**Symptom:** Backend exe produced at 14 MB. All third-party packages missing from the bundle.
**Root cause:** `.venv` was deleted during cleanup and recreated with `uv sync`. The new venv did not include `pyinstaller` as a dependency. `uv run pyinstaller` fell back to the global uv tools PyInstaller, which runs in its own venv (no access to project packages).
**Fix:** `uv pip install pyinstaller` to install PyInstaller in the project venv.
**Detection:** Check backend exe size before NSIS build — should be ~180-190 MB.

### Circular import: StorageBackend

**Symptom:** `cannot import name 'StorageBackend' from partially initialized module 'calibre_mcp.storage'`
**Root cause:** `storage/__init__.py` imported `from .local import LocalStorage` at line 9, before `StorageBackend` class was defined at line 13. `local.py` then tried `from . import StorageBackend` which didn't exist yet.
**Fix:** Moved `from .local import LocalStorage` and `from .remote import RemoteStorage` after the `StorageBackend` class definition.
**Lesson:** `noarchive=True` changes the import order vs PYZ — circular imports that were masked by PYZ ordering surface as real crashes.

### Mismatched webpack JS hashes (blank UI)

**Symptom:** UI rendered unstyled (black text on white, "Loading…" spinner). JS bundle returned `index.html` instead of the actual JS file.
**Root cause:** The `out/` directory accumulated stale JS chunks from multiple partial rebuilds. The HTML referenced `webpack-foo.js` but the file on disk was `webpack-bar.js`.
**Fix:** `Remove-Item out/ -Recurse -Force` then clean rebuild via `build-tauri-frontend.ps1`.
**Detection:** Check that each `<script src>` in `out/index.html` matches a real file in `out/_next/static/chunks/`.

### pathlib.Path.replace() broke on Python 3.12

**Symptom:** `TypeError: Path.replace() takes 2 positional arguments but 3 were given` on startup → "Failed to fetch books (500)" in UI.
**Root cause:** Python 3.12 repurposed `Path.replace()` from string replacement to file rename. Code used `pathlib.Path(path).resolve().replace("\\", "/")` instead of `str(pathlib.Path(path).resolve()).replace("\\", "/")`.
**Fix:** Wrapped with `str()` before calling `.replace()`.
**Fleet audit:** 2 occurrences in `src/calibre_mcp/db/database.py` (lines 73, 80). Other fleet repos use the safe `str(pathobj).replace(...)` pattern.

### Fleet-wide: Missing pyvenv.cfg

**Symptom:** `No pyvenv.cfg file` when running `uv run python`.
**Root cause:** The `.venv` directory had packages installed but was missing `pyvenv.cfg` (the marker file that identifies a venv). Caused by deleting the .venv and running `uv sync` which doesn't recreate pyvenv.cfg.
**Fix:** `Remove-Item .venv -Recurse -Force; uv sync` — full recreation.
