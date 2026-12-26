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
