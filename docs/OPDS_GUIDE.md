# CalibreMCP - OPDS 1.2 / 2.0 Catalog Guide

**Last Updated**: 2026-12-26

CalibreMCP includes a first-class, provider-agnostic **OPDS 1.2 (Atom XML)** and **OPDS 2.0 (JSON)** client exposed through the core `manage_opds` portmanteau tool (and mirrored in `manage_import` via `opds_search` / `opds_import`).

Because `manage_opds` is registered as a core tool, it is available immediately without enabling `CALIBRE_BETA_TOOLS`.

---

## Why OPDS?

OPDS (Open Publication Distribution System) is the standard feed protocol spoken by almost every ebook server and catalog:
- Public domain & open-access catalogs (Standard Ebooks, Project Gutenberg, Internet Archive)
- Self-hosted ebook servers (Calibre Content Server, Calibre-Web, Kavita, Komga, COPS)
- Local/third-party OPDS bridges (for example, local Z-Library OPDS bridges or self-hosted torrent/metadata indexes)

By keeping `calibre-mcp` strictly generic OPDS:
1. **No hardcoded fragile scrapers or rotating mirror URLs** inside the public repository.
2. **Automatic OpenSearch discovery** - if a catalog exposes `<link rel="search">` (OPDS 1.2 OpenSearch XML or OPDS 2.0 templated link), `manage_opds` discovers and expands `{searchTerms}` automatically.
3. **Pre-download duplicate detection** - `browse` and `search` check every entry read-only against your local Calibre `metadata.db` (by normalized ISBN first, then title + author) and annotate each result with `already_in_library` and `local_match`.

---

## Built-in Public Catalogs

Available out of the box with zero configuration:

| Name | Protocol | Description |
|---|---|---|
| `standard-ebooks` | OPDS 1.2 | Carefully formatted public domain EPUBs |
| `gutenberg` | OPDS 1.2 | Project Gutenberg public domain catalog |
| `internet-archive` | OPDS 1.2 | Internet Archive open-access OPDS catalog |

---

## Configuring Custom / Local OPDS Catalogs

You can add any local or remote OPDS 1.2 / 2.0 catalog in two ways:

### Option A: Environment Variable (`CALIBRE_OPDS_CATALOGS`)

**Simple comma-separated `name=url` format** (in `.env` or MCP client env):
```bash
CALIBRE_OPDS_CATALOGS="local-calibre=http://127.0.0.1:8099/opds,local-bridge=http://127.0.0.1:8085/opds"
```

**JSON array format** (when you need a custom `search_template`, description, or HTTP Basic Auth):
```bash
CALIBRE_OPDS_CATALOGS='[
  {
    "name": "local-bridge",
    "url": "http://127.0.0.1:8085/opds",
    "description": "Local OPDS bridge",
    "search_template": "http://127.0.0.1:8085/opds/search?q={searchTerms}"
  },
  {
    "name": "kavita",
    "url": "http://127.0.0.1:5005/api/opds/<api-key>",
    "description": "Local Kavita server",
    "username": "user",
    "password": "app-password"
  }
]'
```

### Option B: Runtime Tool Call (`add_catalog`)

Custom catalogs added via `manage_opds(operation="add_catalog", ...)` are persisted to `~/.calibre-mcp/opds_catalogs.json` (override path with `CALIBRE_OPDS_CONFIG_PATH`). Passwords are never echoed back in `list_catalogs` (which only reports `has_auth: true`).

---

## Tool Reference: `manage_opds`

### 1. List configured catalogs
```python
manage_opds(operation="list_catalogs")
```

### 2. Add or remove a custom catalog
```python
manage_opds(
    operation="add_catalog",
    catalog="local-bridge",
    url="http://127.0.0.1:8085/opds",
    description="Local OPDS bridge",
)

manage_opds(operation="remove_catalog", catalog="local-bridge")
```

### 3. Browse a catalog or direct OPDS feed URL
```python
manage_opds(operation="browse", catalog="standard-ebooks", max_results=20)
# Follow any navigation link or next_page URL directly:
manage_opds(operation="browse", url="https://standardebooks.org/feeds/opds/new-releases")
```

### 4. Search with local duplicate detection
```python
manage_opds(
    operation="search",
    catalog="standard-ebooks",
    query="frankenstein",
    check_duplicates=True,
)
```
Each returned entry includes:
- `title`, `authors`, `isbn`, `language`, `publisher`, `summary`, `categories`, `cover_url`
- `acquisition_links`: list of `{href, mime_type, format, rel, title}`
- `already_in_library` (`bool`) and `local_match` (`{"book_id": ..., "title": ..., "match_type": "isbn" | "title_author"}` or `None`)

### 5. Download and import into Calibre
```python
manage_opds(
    operation="import_book",
    url="https://standardebooks.org/ebooks/.../downloads/....epub",
    preferred_format="epub",
)
```
`import_book` downloads the acquisition link to a temp file, rejects HTML login/lander pages cleanly, imports into Calibre via `add_book_helper` (`calibredb`), and cleans up the temp file.

---

## The Z-Library & Post-Anna's-Archive Situation (Dec 2026)

### Background
On **December 16, 2026**, Anna's Archive announced it was shutting down operations after losing access to its server infrastructure in an apparent enforcement action. While the underlying datasets remain mirrored across torrents and volunteer archives, the centralized Anna's Archive web search/download front end is offline, so `manage_import(operation="annas_search")` will generally fail against the legacy mirror list.

> [!WARNING]
> **Copycat / Phishing Sites**: Anna's Archive's farewell notice included a PGP public key and warned that any unsigned "replacement" or "relaunch" site using the Anna's Archive name to ask for logins or donations is likely fraudulent. The same applies to Z-Library lookalike domains on the clearnet.

### Practical Z-Library Access Architecture with CalibreMCP
CalibreMCP intentionally **does not** bundle Z-Library scrapers, session-cookie extractors, or hardcoded shadow-library domains. Instead, keep external source access decoupled on your local machine and bridge it into CalibreMCP cleanly:

1. **Local OPDS Bridge -> `manage_opds` (Recommended for Agentic Search)**
   - Third-party FOSS CLI/bridge tools (for example, `heartleo/zlib` running in its local OPDS server mode, or any self-hosted OPDS index) expose a standard OPDS feed on `127.0.0.1:<port>`.
   - Register that local loopback URL in `CALIBRE_OPDS_CATALOGS` or via `manage_opds(operation="add_catalog", catalog="local-bridge", url="http://127.0.0.1:<port>/opds")`.
   - Your agent can then run `manage_opds(operation="search", catalog="local-bridge", query="...")`, automatically see which results are already in your Calibre `metadata.db`, and import missing books in one step.
   - **Security note**: Third-party bridges rely on unofficial API/session auth and can break when endpoints rotate. Audit any third-party repo before giving it account credentials.

2. **Direct Official Z-Library Channels -> Local Import (Zero Maintenance)**
   - **Tor (`.onion`)**: Most reliable baseline for verifying official links and downloading the official desktop app without hitting clearnet phishing clones.
   - **Official Desktop App**: Handles endpoint routing and built-in proxy/Tor fallback automatically.
   - **Personal Telegram Bot**: Bound from your account's Z-Access page; lets you search and pull EPUBs/PDFs in Telegram with no browser CAPTCHAs or domain blocks.
   - Drop downloaded files into a local folder and import with `manage_import(operation="from_path", file_path="...")` (or `bookcraft add-book`).

3. **Open-Access / Academic Alternatives**
   - For recent academic papers (where Sci-Hub ingestions remain largely stalled), use `manage_import(operation="arxiv_search")` / `arxiv-mcp`, DOAJ, or Unpaywall.
   - For public domain books, `standard-ebooks`, `gutenberg`, and `internet-archive` work directly inside `manage_opds`.
