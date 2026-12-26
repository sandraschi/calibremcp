"""
OPDS 1.2 (Atom XML) and OPDS 2.0 (JSON) client for CalibreMCP.

Provides generic, provider-agnostic catalog discovery, browsing, OpenSearch
querying, local Calibre duplicate checking, and book acquisition downloading.

Supports:
- Built-in public OPDS catalogs (Standard Ebooks, Project Gutenberg, Internet Archive)
- User-configured OPDS catalogs via CALIBRE_OPDS_CATALOGS env var or runtime JSON store
  (works with Calibre Content Server, Calibre-Web, Kavita, Komga, or local OPDS bridges)
- Automatic OpenSearch description XML discovery and URI template expansion
- Read-only duplicate detection against local Calibre metadata.db
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus, urljoin, urlparse

import defusedxml.ElementTree as DefusedET
import httpx

from ...logging_config import get_logger
from ..book_management.add_book import _get_library_path

logger = get_logger("calibremcp.tools.import_export.opds")

USER_AGENT = "CalibreMCP/1.11.0 (+https://github.com/sandraschi/calibremcp)"

ATOM_NS = "http://www.w3.org/2005/Atom"
DC_NS = "http://purl.org/dc/terms/"
DC11_NS = "http://purl.org/dc/elements/1.1/"
OPDS_NS = "http://opds-spec.org/2010/catalog"
OPENSEARCH_NS = "http://a9.com/-/spec/opensearch/1.1/"

ACQUISITION_REL_PREFIX = "http://opds-spec.org/acquisition"
IMAGE_REL_PREFIX = "http://opds-spec.org/image"

MIME_TO_EXT: dict[str, str] = {
    "application/epub+zip": "epub",
    "application/pdf": "pdf",
    "application/x-mobipocket-ebook": "mobi",
    "application/vnd.amazon.ebook": "azw3",
    "application/x-fictionbook+xml": "fb2",
    "application/fb2+zip": "fb2",
    "application/x-cbz": "cbz",
    "application/x-cbr": "cbr",
    "text/plain": "txt",
}

FORMAT_PRIORITY: list[str] = ["epub", "azw3", "pdf", "mobi", "fb2", "cbz", "cbr", "txt"]


@dataclass
class OPDSCatalog:
    """Configuration for an OPDS 1.2 or 2.0 catalog endpoint."""

    name: str
    url: str
    description: str = ""
    search_template: str | None = None
    username: str | None = None
    password: str | None = None
    builtin: bool = False

    def public_dict(self) -> dict[str, Any]:
        """Serialize catalog metadata without exposing credentials."""
        return {
            "name": self.name,
            "url": self.url,
            "description": self.description,
            "search_template": self.search_template,
            "has_auth": bool(self.username or self.password),
            "builtin": self.builtin,
        }

    def httpx_auth(self) -> tuple[str, str] | None:
        if self.username and self.password is not None:
            return (self.username, self.password)
        return None


BUILTIN_CATALOGS: list[OPDSCatalog] = [
    OPDSCatalog(
        name="standard-ebooks",
        url="https://standardebooks.org/feeds/opds",
        description="Standard Ebooks - carefully formatted public domain EPUBs",
        builtin=True,
    ),
    OPDSCatalog(
        name="gutenberg",
        url="https://m.gutenberg.org/ebooks/search.opds/",
        description="Project Gutenberg OPDS catalog of public domain books",
        search_template="https://m.gutenberg.org/ebooks/search.opds/?query={searchTerms}",
        builtin=True,
    ),
    OPDSCatalog(
        name="internet-archive",
        url="https://bookserver.archive.org/catalog/",
        description="Internet Archive open-access OPDS book catalog",
        builtin=True,
    ),
]


def _catalog_store_path() -> Path:
    """Resolve the persistent JSON path for user-added OPDS catalogs."""
    override = os.getenv("CALIBRE_OPDS_CONFIG_PATH")
    if override:
        return Path(override)
    return Path.home() / ".calibre-mcp" / "opds_catalogs.json"


def _load_saved_catalogs() -> list[OPDSCatalog]:
    path = _catalog_store_path()
    if not path.is_file():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            return []
        catalogs: list[OPDSCatalog] = []
        for item in raw:
            if isinstance(item, dict) and item.get("name") and item.get("url"):
                catalogs.append(
                    OPDSCatalog(
                        name=str(item["name"]).strip(),
                        url=str(item["url"]).strip(),
                        description=str(item.get("description", "")).strip(),
                        search_template=item.get("search_template") or None,
                        username=item.get("username") or None,
                        password=item.get("password") or None,
                        builtin=False,
                    )
                )
        return catalogs
    except (OSError, json.JSONDecodeError) as e:
        logger.warning(f"Failed to read OPDS catalog store {path}: {e}")
        return []


def _save_custom_catalogs(catalogs: list[OPDSCatalog]) -> None:
    path = _catalog_store_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = [asdict(c) for c in catalogs if not c.builtin]
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _load_env_catalogs() -> list[OPDSCatalog]:
    """
    Parse CALIBRE_OPDS_CATALOGS from environment.

    Accepts either:
    1. JSON list of objects: [{"name": "local", "url": "http://127.0.0.1:8085/opds", ...}]
    2. Comma-separated pairs: local=http://127.0.0.1:8085/opds,calibre=http://127.0.0.1:8099/opds
    """
    raw = os.getenv("CALIBRE_OPDS_CATALOGS", "").strip()
    if not raw:
        return []

    catalogs: list[OPDSCatalog] = []
    if raw.startswith("["):
        try:
            items = json.loads(raw)
            if isinstance(items, list):
                for item in items:
                    if isinstance(item, dict) and item.get("name") and item.get("url"):
                        catalogs.append(
                            OPDSCatalog(
                                name=str(item["name"]).strip(),
                                url=str(item["url"]).strip(),
                                description=str(
                                    item.get("description", "Configured via CALIBRE_OPDS_CATALOGS")
                                ).strip(),
                                search_template=item.get("search_template") or None,
                                username=item.get("username") or None,
                                password=item.get("password") or None,
                                builtin=False,
                            )
                        )
        except json.JSONDecodeError as e:
            logger.warning(f"Invalid JSON in CALIBRE_OPDS_CATALOGS: {e}")
        return catalogs

    for token in raw.split(","):
        token = token.strip()
        if not token or "=" not in token:
            continue
        name, url = token.split("=", 1)
        name = name.strip()
        url = url.strip()
        if name and url:
            catalogs.append(
                OPDSCatalog(
                    name=name,
                    url=url,
                    description="Configured via CALIBRE_OPDS_CATALOGS",
                    builtin=False,
                )
            )
    return catalogs


def list_all_catalogs() -> list[OPDSCatalog]:
    """Return merged catalogs: builtins -> saved JSON -> env var overrides."""
    merged: dict[str, OPDSCatalog] = {c.name.lower(): c for c in BUILTIN_CATALOGS}
    for c in _load_saved_catalogs():
        merged[c.name.lower()] = c
    for c in _load_env_catalogs():
        merged[c.name.lower()] = c
    return list(merged.values())


def resolve_catalog(catalog_or_url: str) -> OPDSCatalog:
    """Resolve a catalog name or raw HTTP(S) URL into an OPDSCatalog."""
    target = catalog_or_url.strip()
    if target.startswith(("http://", "https://")):
        return OPDSCatalog(name=urlparse(target).netloc or "custom", url=target)

    by_name = {c.name.lower(): c for c in list_all_catalogs()}
    match = by_name.get(target.lower())
    if match is None:
        available = ", ".join(sorted(by_name.keys()))
        raise ValueError(f"Unknown OPDS catalog '{target}'. Configured catalogs: {available}")
    return match


def add_custom_catalog(
    name: str,
    url: str,
    description: str = "",
    search_template: str | None = None,
    username: str | None = None,
    password: str | None = None,
) -> OPDSCatalog:
    """Add or update a custom OPDS catalog in the local JSON store."""
    clean_name = name.strip()
    clean_url = url.strip()
    if not clean_name:
        raise ValueError("Catalog name cannot be empty.")
    if not clean_url.startswith(("http://", "https://")):
        raise ValueError("Catalog URL must start with http:// or https://")

    existing = [c for c in _load_saved_catalogs() if c.name.lower() != clean_name.lower()]
    new_cat = OPDSCatalog(
        name=clean_name,
        url=clean_url,
        description=description.strip(),
        search_template=search_template.strip() if search_template else None,
        username=username,
        password=password,
        builtin=False,
    )
    existing.append(new_cat)
    _save_custom_catalogs(existing)
    return new_cat


def remove_custom_catalog(name: str) -> bool:
    """Remove a user-added catalog from the local JSON store."""
    clean_name = name.strip().lower()
    existing = _load_saved_catalogs()
    kept = [c for c in existing if c.name.lower() != clean_name]
    if len(kept) == len(existing):
        return False
    _save_custom_catalogs(kept)
    return True


def _infer_format(mime_type: str, href: str) -> str:
    clean_mime = mime_type.split(";", 1)[0].strip().lower()
    if clean_mime in MIME_TO_EXT:
        return MIME_TO_EXT[clean_mime]
    path_lower = urlparse(href).path.lower()
    for ext in FORMAT_PRIORITY:
        if path_lower.endswith(f".{ext}"):
            return ext
    return clean_mime or "unknown"


def _normalize_isbn(raw: str | None) -> str | None:
    if not raw:
        return None
    cleaned = re.sub(r"[^0-9Xx]", "", raw).upper()
    if len(cleaned) in (10, 13):
        return cleaned
    return None


def _extract_isbn_from_text(text: str | None) -> str | None:
    if not text:
        return None
    match = re.search(r"(?:urn:isbn:|isbn[:\s]*)([0-9Xx\-]{10,17})", text, re.IGNORECASE)
    if match:
        return _normalize_isbn(match.group(1))
    return None


def _normalize_str(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def _parse_opds_12(xml_bytes: bytes, base_url: str) -> dict[str, Any]:
    """Parse an OPDS 1.2 Atom XML feed."""
    root = DefusedET.fromstring(xml_bytes)

    def _find_text(parent: Any, *tags: str) -> str:
        for tag in tags:
            el = parent.find(tag)
            if el is not None and el.text:
                return el.text.strip()
        return ""

    feed_title = _find_text(root, f"{{{ATOM_NS}}}title", "title")
    feed_updated = _find_text(root, f"{{{ATOM_NS}}}updated", "updated")

    search_links: list[dict[str, str]] = []
    next_page: str | None = None
    prev_page: str | None = None
    navigation: list[dict[str, str]] = []

    for link in root.findall(f"{{{ATOM_NS}}}link") + root.findall("link"):
        href = link.attrib.get("href", "").strip()
        if not href:
            continue
        abs_href = urljoin(base_url, href)
        rel = link.attrib.get("rel", "").strip()
        ltype = link.attrib.get("type", "").strip()
        title = link.attrib.get("title", "").strip()

        if rel == "search":
            search_links.append({"href": abs_href, "type": ltype, "title": title})
        elif rel == "next":
            next_page = abs_href
        elif rel in ("previous", "prev"):
            prev_page = abs_href
        elif "kind=navigation" in ltype or rel in (
            "start",
            "subsection",
            "http://opds-spec.org/sort/new",
            "http://opds-spec.org/sort/popular",
        ):
            navigation.append({"title": title or rel, "href": abs_href, "rel": rel, "type": ltype})

    entries: list[dict[str, Any]] = []
    raw_entries = root.findall(f"{{{ATOM_NS}}}entry") or root.findall("entry")
    for entry in raw_entries:
        entry_id = _find_text(entry, f"{{{ATOM_NS}}}id", "id")
        title = _find_text(entry, f"{{{ATOM_NS}}}title", "title")
        summary = _find_text(entry, f"{{{ATOM_NS}}}summary", f"{{{ATOM_NS}}}content", "summary", "content")
        published = _find_text(entry, f"{{{ATOM_NS}}}published", f"{{{DC_NS}}}issued", "published")
        updated = _find_text(entry, f"{{{ATOM_NS}}}updated", "updated")
        language = _find_text(entry, f"{{{DC_NS}}}language", f"{{{DC11_NS}}}language")
        publisher = _find_text(entry, f"{{{DC_NS}}}publisher", f"{{{DC11_NS}}}publisher")

        authors: list[str] = []
        for author_el in entry.findall(f"{{{ATOM_NS}}}author") + entry.findall("author"):
            name = _find_text(author_el, f"{{{ATOM_NS}}}name", "name")
            if name and name not in authors:
                authors.append(name)

        categories: list[str] = []
        for cat_el in entry.findall(f"{{{ATOM_NS}}}category") + entry.findall("category"):
            label = cat_el.attrib.get("label") or cat_el.attrib.get("term") or ""
            if label and label not in categories:
                categories.append(label.strip())

        isbn: str | None = _extract_isbn_from_text(entry_id)
        for id_el in entry.findall(f"{{{DC_NS}}}identifier") + entry.findall(f"{{{DC11_NS}}}identifier"):
            if id_el.text and not isbn:
                isbn = _extract_isbn_from_text(id_el.text) or _normalize_isbn(id_el.text)

        acquisitions: list[dict[str, str]] = []
        sub_links: list[dict[str, str]] = []
        cover_url: str | None = None

        for link in entry.findall(f"{{{ATOM_NS}}}link") + entry.findall("link"):
            href = link.attrib.get("href", "").strip()
            if not href:
                continue
            abs_href = urljoin(base_url, href)
            rel = link.attrib.get("rel", "").strip()
            ltype = link.attrib.get("type", "").strip()
            ltitle = link.attrib.get("title", "").strip()

            if rel.startswith(ACQUISITION_REL_PREFIX):
                acquisitions.append(
                    {
                        "href": abs_href,
                        "mime_type": ltype,
                        "format": _infer_format(ltype, abs_href),
                        "rel": rel,
                        "title": ltitle,
                    }
                )
            elif rel.startswith(IMAGE_REL_PREFIX) and not cover_url:
                cover_url = abs_href
            elif "application/atom+xml" in ltype or rel == "subsection":
                sub_links.append({"title": ltitle or title, "href": abs_href, "rel": rel, "type": ltype})

        if acquisitions:
            entries.append(
                {
                    "id": entry_id,
                    "title": title,
                    "authors": authors,
                    "summary": summary[:500] if summary else "",
                    "published": published,
                    "updated": updated,
                    "language": language,
                    "publisher": publisher,
                    "isbn": isbn,
                    "categories": categories,
                    "cover_url": cover_url,
                    "acquisition_links": acquisitions,
                }
            )
        elif sub_links:
            navigation.append(
                {
                    "title": title or sub_links[0]["title"],
                    "href": sub_links[0]["href"],
                    "rel": sub_links[0]["rel"],
                    "type": sub_links[0]["type"],
                }
            )

    return {
        "opds_version": "1.2",
        "title": feed_title,
        "updated": feed_updated,
        "url": base_url,
        "search_links": search_links,
        "next_page": next_page,
        "prev_page": prev_page,
        "navigation": navigation,
        "entries": entries,
    }


def _parse_opds_20(data: dict[str, Any], base_url: str) -> dict[str, Any]:
    """Parse an OPDS 2.0 JSON feed."""
    metadata = data.get("metadata", {}) or {}
    feed_title = str(metadata.get("title", ""))
    feed_updated = str(metadata.get("modified", ""))

    search_links: list[dict[str, str]] = []
    next_page: str | None = None
    prev_page: str | None = None
    navigation: list[dict[str, str]] = []

    for link in data.get("links", []) or []:
        href = str(link.get("href", "")).strip()
        if not href:
            continue
        abs_href = href if link.get("templated") else urljoin(base_url, href)
        if link.get("templated") and not href.startswith(("http://", "https://")):
            abs_href = urljoin(base_url, href)
        rels = link.get("rel", [])
        if isinstance(rels, str):
            rels = [rels]
        ltype = str(link.get("type", "")).strip()
        title = str(link.get("title", "")).strip()

        if "search" in rels:
            search_links.append(
                {
                    "href": abs_href,
                    "type": ltype,
                    "title": title,
                    "templated": "true" if link.get("templated") else "false",
                }
            )
        elif "next" in rels:
            next_page = abs_href
        elif "previous" in rels or "prev" in rels:
            prev_page = abs_href

    for nav in data.get("navigation", []) or []:
        href = str(nav.get("href", "")).strip()
        if href:
            navigation.append(
                {
                    "title": str(nav.get("title", "")),
                    "href": urljoin(base_url, href),
                    "rel": str(nav.get("rel", "subsection")),
                    "type": str(nav.get("type", "application/opds+json")),
                }
            )

    entries: list[dict[str, Any]] = []
    publications = list(data.get("publications", []) or [])
    for group in data.get("groups", []) or []:
        publications.extend(group.get("publications", []) or [])

    for pub in publications:
        pmeta = pub.get("metadata", {}) or {}
        title = str(pmeta.get("title", ""))
        entry_id = str(pmeta.get("identifier", ""))

        raw_authors = pmeta.get("author", [])
        if isinstance(raw_authors, (str, dict)):
            raw_authors = [raw_authors]
        authors: list[str] = []
        for a in raw_authors:
            if isinstance(a, str):
                authors.append(a)
            elif isinstance(a, dict) and a.get("name"):
                authors.append(str(a["name"]))

        isbn = _extract_isbn_from_text(entry_id) or _normalize_isbn(pmeta.get("isbn"))
        acquisitions: list[dict[str, str]] = []
        for link in pub.get("links", []) or []:
            href = str(link.get("href", "")).strip()
            if not href:
                continue
            rels = link.get("rel", [])
            if isinstance(rels, str):
                rels = [rels]
            if any(r.startswith(ACQUISITION_REL_PREFIX) or r == "acquisition" for r in rels):
                abs_href = urljoin(base_url, href)
                ltype = str(link.get("type", "")).strip()
                acquisitions.append(
                    {
                        "href": abs_href,
                        "mime_type": ltype,
                        "format": _infer_format(ltype, abs_href),
                        "rel": rels[0] if rels else ACQUISITION_REL_PREFIX,
                        "title": str(link.get("title", "")),
                    }
                )

        cover_url: str | None = None
        for img in pub.get("images", []) or []:
            if img.get("href"):
                cover_url = urljoin(base_url, str(img["href"]))
                break

        raw_subjects = pmeta.get("subject", [])
        if isinstance(raw_subjects, (str, dict)):
            raw_subjects = [raw_subjects]
        categories = [s["name"] if isinstance(s, dict) else str(s) for s in raw_subjects if s]

        entries.append(
            {
                "id": entry_id,
                "title": title,
                "authors": authors,
                "summary": str(pmeta.get("description", ""))[:500],
                "published": str(pmeta.get("published", "")),
                "updated": str(pmeta.get("modified", "")),
                "language": str(pmeta.get("language", "")),
                "publisher": str(pmeta.get("publisher", "")),
                "isbn": isbn,
                "categories": categories,
                "cover_url": cover_url,
                "acquisition_links": acquisitions,
            }
        )

    return {
        "opds_version": "2.0",
        "title": feed_title,
        "updated": feed_updated,
        "url": base_url,
        "search_links": search_links,
        "next_page": next_page,
        "prev_page": prev_page,
        "navigation": navigation,
        "entries": entries,
    }


def parse_opds_feed(content: bytes, content_type: str, base_url: str) -> dict[str, Any]:
    """Parse either OPDS 2.0 JSON or OPDS 1.2 Atom XML based on content-type / payload."""
    stripped = content.lstrip()
    is_json = "json" in content_type.lower() or stripped.startswith(b"{")
    if is_json:
        return _parse_opds_20(json.loads(content.decode("utf-8")), base_url)
    return _parse_opds_12(content, base_url)


def _extract_opensearch_template(osd_xml: bytes, base_url: str) -> str | None:
    """Extract an OPDS/Atom search URL template from an OpenSearch Description XML."""
    root = DefusedET.fromstring(osd_xml)
    urls = root.findall(f"{{{OPENSEARCH_NS}}}Url") + root.findall("Url")
    fallback: str | None = None
    for url_el in urls:
        template = url_el.attrib.get("template", "").strip()
        utype = url_el.attrib.get("type", "").strip().lower()
        if not template:
            continue
        abs_tpl = urljoin(base_url, template)
        if "atom+xml" in utype or "opds" in utype:
            return abs_tpl
        if fallback is None:
            fallback = abs_tpl
    return fallback


def _expand_search_template(template: str, query: str) -> str:
    encoded = quote_plus(query)
    # Replace {searchTerms} or {searchTerms?} (OpenSearch optional parameter syntax)
    expanded = re.sub(r"\{searchTerms\??\}", encoded, template)
    # Strip any remaining optional OpenSearch placeholders like {startPage?}
    expanded = re.sub(r"[&?]?[a-zA-Z0-9_]+=\{[^}]+\?\}", "", expanded)
    return expanded


def check_local_duplicates(
    entries: list[dict[str, Any]],
    library_path: str | None = None,
) -> tuple[list[dict[str, Any]], bool]:
    """
    Annotate OPDS entries with `already_in_library` and `local_match` by checking
    the local Calibre metadata.db read-only.

    Returns (annotated_entries, duplicate_check_available).
    """
    if not entries:
        return entries, True

    try:
        lib_dir = _get_library_path(library_path)
        db_file = lib_dir / "metadata.db"
        if not db_file.is_file():
            return entries, False
    except Exception:
        return entries, False

    try:
        conn = sqlite3.connect(f"file:{db_file.as_posix()}?mode=ro", uri=True, timeout=5.0)
        try:
            cur = conn.cursor()
            isbn_map: dict[str, tuple[int, str]] = {}
            for book_id, val, title in cur.execute(
                "SELECT b.id, i.val, b.title FROM identifiers i "
                "JOIN books b ON b.id = i.book WHERE lower(i.type) = 'isbn'"
            ):
                norm = _normalize_isbn(val)
                if norm:
                    isbn_map[norm] = (book_id, title)

            title_author_map: dict[tuple[str, str], tuple[int, str]] = {}
            title_only_map: dict[str, tuple[int, str]] = {}
            for book_id, title, author_name in cur.execute(
                "SELECT b.id, b.title, a.name FROM books b "
                "LEFT JOIN books_authors_link bal ON bal.book = b.id "
                "LEFT JOIN authors a ON a.id = bal.author"
            ):
                nt = _normalize_str(title or "")
                na = _normalize_str(author_name or "")
                if nt:
                    title_only_map.setdefault(nt, (book_id, title))
                    if na:
                        title_author_map.setdefault((nt, na), (book_id, title))
        finally:
            conn.close()
    except sqlite3.Error as e:
        logger.warning(f"Read-only duplicate check failed against {db_file}: {e}")
        return entries, False

    for entry in entries:
        match: dict[str, Any] | None = None
        norm_isbn = _normalize_isbn(entry.get("isbn"))
        if norm_isbn and norm_isbn in isbn_map:
            bid, btitle = isbn_map[norm_isbn]
            match = {"book_id": bid, "title": btitle, "match_type": "isbn"}
        else:
            nt = _normalize_str(entry.get("title", ""))
            authors = entry.get("authors") or []
            if nt and authors:
                for author in authors:
                    na = _normalize_str(author)
                    if (nt, na) in title_author_map:
                        bid, btitle = title_author_map[(nt, na)]
                        match = {"book_id": bid, "title": btitle, "match_type": "title_author"}
                        break
            elif nt and nt in title_only_map:
                bid, btitle = title_only_map[nt]
                match = {"book_id": bid, "title": btitle, "match_type": "title"}

        entry["already_in_library"] = match is not None
        entry["local_match"] = match

    return entries, True


async def fetch_opds_feed(
    catalog_or_url: str,
    max_results: int = 25,
    check_duplicates: bool = True,
    library_path: str | None = None,
    timeout: float = 30.0,
) -> dict[str, Any]:
    """Fetch and parse an OPDS feed by catalog name or URL."""
    cat = resolve_catalog(catalog_or_url)
    async with httpx.AsyncClient(
        timeout=timeout,
        follow_redirects=True,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/atom+xml, application/opds+json, application/xml, */*",
        },
        auth=cat.httpx_auth(),
    ) as client:
        resp = await client.get(cat.url)
        resp.raise_for_status()
        parsed = parse_opds_feed(resp.content, resp.headers.get("content-type", ""), str(resp.url))

    entries = parsed["entries"][:max_results]
    dup_available = False
    if check_duplicates and entries:
        entries, dup_available = check_local_duplicates(entries, library_path=library_path)

    parsed["entries"] = entries
    parsed["entry_count"] = len(entries)
    parsed["catalog"] = cat.name
    parsed["duplicate_check_available"] = dup_available
    return parsed


async def search_opds_catalog(
    catalog_or_url: str,
    query: str,
    max_results: int = 20,
    check_duplicates: bool = True,
    library_path: str | None = None,
    timeout: float = 30.0,
) -> dict[str, Any]:
    """
    Search an OPDS catalog using:
    1. Configured search_template on the catalog
    2. Discovered OpenSearch link (templated href or OpenSearch Description XML)
    3. Client-side filtering of the feed entries as a fallback
    """
    cat = resolve_catalog(catalog_or_url)
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/atom+xml, application/opds+json, application/xml, */*",
    }

    async with httpx.AsyncClient(
        timeout=timeout,
        follow_redirects=True,
        headers=headers,
        auth=cat.httpx_auth(),
    ) as client:
        template = cat.search_template
        root_feed: dict[str, Any] | None = None

        if not template:
            root_resp = await client.get(cat.url)
            root_resp.raise_for_status()
            root_feed = parse_opds_feed(
                root_resp.content,
                root_resp.headers.get("content-type", ""),
                str(root_resp.url),
            )
            for slink in root_feed.get("search_links", []):
                href = slink.get("href", "")
                stype = slink.get("type", "").lower()
                if "{searchTerms" in href:
                    template = href
                    break
                if "opensearchdescription" in stype or href.endswith(".xml"):
                    osd_resp = await client.get(href)
                    if osd_resp.status_code == 200:
                        discovered = _extract_opensearch_template(osd_resp.content, str(osd_resp.url))
                        if discovered:
                            template = discovered
                            break

        if template:
            search_url = _expand_search_template(template, query)
            s_resp = await client.get(search_url)
            s_resp.raise_for_status()
            parsed = parse_opds_feed(s_resp.content, s_resp.headers.get("content-type", ""), str(s_resp.url))
            search_mode = "opensearch"
        else:
            # Fallback: client-side filter over root feed entries
            parsed = root_feed or {"opds_version": "1.2", "title": cat.name, "entries": [], "navigation": []}
            q_lower = query.lower()
            filtered = [
                e
                for e in parsed.get("entries", [])
                if q_lower in (e.get("title") or "").lower()
                or any(q_lower in a.lower() for a in e.get("authors") or [])
                or q_lower in (e.get("summary") or "").lower()
            ]
            parsed["entries"] = filtered
            search_mode = "client_filter"

    entries = parsed["entries"][:max_results]
    dup_available = False
    if check_duplicates and entries:
        entries, dup_available = check_local_duplicates(entries, library_path=library_path)

    parsed["entries"] = entries
    parsed["entry_count"] = len(entries)
    parsed["catalog"] = cat.name
    parsed["query"] = query
    parsed["search_mode"] = search_mode
    parsed["duplicate_check_available"] = dup_available
    return parsed


def select_acquisition_link(
    acquisition_links: list[dict[str, str]],
    preferred_format: str = "epub",
) -> dict[str, str] | None:
    """Pick the best acquisition link matching preferred_format, else by FORMAT_PRIORITY."""
    if not acquisition_links:
        return None
    pref = preferred_format.lower().lstrip(".")
    for link in acquisition_links:
        if (link.get("format") or "").lower() == pref:
            return link
    for fmt in FORMAT_PRIORITY:
        for link in acquisition_links:
            if (link.get("format") or "").lower() == fmt:
                return link
    return acquisition_links[0]


async def download_opds_book(
    download_url: str,
    preferred_format: str = "epub",
    catalog_name: str | None = None,
    timeout: float = 120.0,
) -> tuple[str | None, str | None]:
    """
    Download an OPDS acquisition URL to a temporary file.

    Returns (temp_file_path, error_message).
    """
    auth: tuple[str, str] | None = None
    if catalog_name:
        try:
            auth = resolve_catalog(catalog_name).httpx_auth()
        except ValueError:
            auth = None

    try:
        async with httpx.AsyncClient(
            timeout=timeout,
            follow_redirects=True,
            headers={"User-Agent": USER_AGENT},
            auth=auth,
        ) as client:
            resp = await client.get(download_url)
            resp.raise_for_status()
            content = resp.content
            content_type = resp.headers.get("content-type", "")

            if "text/html" in content_type.lower() and len(content) < 50_000:
                return (
                    None,
                    "Acquisition URL returned an HTML page instead of an ebook binary. "
                    "The catalog may require authentication, a browser session, or an indirect acquisition step.",
                )

            fmt = _infer_format(content_type, str(resp.url))
            if fmt == "unknown":
                fmt = preferred_format.lower().lstrip(".") or "epub"
            suffix = f".{fmt}" if not fmt.startswith(".") else fmt

            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
                tmp.write(content)
                return tmp.name, None
    except httpx.HTTPError as e:
        logger.exception(f"OPDS download failed for {download_url}: {e}")
        return None, f"Download failed: {e}"
