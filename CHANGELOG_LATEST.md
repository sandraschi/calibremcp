## Calibre MCP v1.11.0 (2026-12-24)

### Added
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

### Changed
- What was never written now says so instead of answering with nothing: format conversion, tag
  organization, automatic metadata fixes, renumbering series and the curated passes. Their buttons are gone.
- The registry entry, bundle, installer and server all report the same version.

## Calibre MCP v1.10.0 (2026-10-15)

### Governance
- **GitHub hygiene**: legacy `.md` issue templates migrated to issue forms (`bug_report.yml`, `feature_request.yml` — reproducer required), PR template and contributing guide aligned with the fleet standard (`mcp-central-docs/templates/github-hygiene`).

### Highlights
- **Canon Coverage page** (`/canon`): gap analysis vs Gutenberg Top 100 (live), Nobel laureates (all 116, live API), Delphi Classics catalog (1020-edition snapshot), and pasted lists — with buy/source hints and per-author shop links.
- **Collection contents engine**: Delphi-style Complete Works omnibuses get TOC indexing (69 works in Gaskell, 125 in Holmes) — contained stories are searchable ("wisteria lodge" finds its story) and count toward canon coverage, never as fake books.
- **Writes with the GUI open**: add/update/delete/metadata automatically route via the Calibre Content Server when it holds the library (`"via": "content_server"`).
- **Delphi tab extras**: owned-first tables, A–Z filter, cards/list, sort, and "Who is that?" Wikipedia bios.
- **Help overhaul**: real markdown rendering, new Guides / Ebooks / Copyright & AI / Content Server / Why E-Reading tabs, plus new `CONTENT_SERVER.md`, `EBOOKS_GUIDE.md`, and 12-chapter `READING_ESSAY.md` docs.
- **Taxonomy upgrades**: Cards/List toggle + Name/Book-count server-side sort on Authors, Series, Tags, Publishers.
- **Fixes**: `query_books(recent)` crash, honest `book_count` sorting in series/publisher services.
