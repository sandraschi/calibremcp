"""Unit tests for OPDS 1.2/2.0 client and manage_opds portmanteau tool."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from calibre_mcp.tools.import_export.manage_opds import manage_opds
from calibre_mcp.tools.import_export.opds_client import (
    _expand_search_template,
    _extract_opensearch_template,
    add_custom_catalog,
    check_local_duplicates,
    list_all_catalogs,
    parse_opds_feed,
    remove_custom_catalog,
    resolve_catalog,
    select_acquisition_link,
)

SAMPLE_OPDS_12 = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"
      xmlns:dcterms="http://purl.org/dc/terms/"
      xmlns:opds="http://opds-spec.org/2010/catalog">
  <title>Sample OPDS 1.2 Catalog</title>
  <updated>2026-12-26T00:00:00Z</updated>
  <link rel="search" type="application/opensearchdescription+xml" href="/opensearch.xml"/>
  <link rel="next" type="application/atom+xml;profile=opds-catalog" href="/opds?page=2"/>
  <entry>
    <id>urn:isbn:9780441172719</id>
    <title>Dune</title>
    <author><name>Frank Herbert</name></author>
    <summary>Desert planet epic.</summary>
    <dcterms:language>en</dcterms:language>
    <dcterms:publisher>Chilton Books</dcterms:publisher>
    <category term="sci-fi" label="Science Fiction"/>
    <link rel="http://opds-spec.org/image" href="/covers/dune.jpg" type="image/jpeg"/>
    <link rel="http://opds-spec.org/acquisition" href="/dl/dune.epub" type="application/epub+zip"/>
    <link rel="http://opds-spec.org/acquisition" href="/dl/dune.pdf" type="application/pdf"/>
  </entry>
  <entry>
    <id>urn:uuid:nav-1</id>
    <title>Recent Additions</title>
    <link rel="subsection" href="/opds/recent" type="application/atom+xml;profile=opds-catalog;kind=acquisition"/>
  </entry>
</feed>
"""

SAMPLE_OPDS_20 = json.dumps(
    {
        "metadata": {"title": "Sample OPDS 2.0 Feed", "modified": "2026-12-26T00:00:00Z"},
        "links": [
            {"rel": "search", "href": "/search?q={searchTerms}", "templated": True, "type": "application/opds+json"},
            {"rel": "next", "href": "/opds2?page=2", "type": "application/opds+json"},
        ],
        "navigation": [{"title": "Popular", "href": "/opds2/popular", "type": "application/opds+json"}],
        "publications": [
            {
                "metadata": {
                    "title": "Neuromancer",
                    "identifier": "urn:isbn:978-0-441-56959-5",
                    "author": [{"name": "William Gibson"}],
                    "language": "en",
                    "description": "Cyberpunk classic.",
                },
                "links": [
                    {
                        "rel": "http://opds-spec.org/acquisition",
                        "href": "/files/neuromancer.epub",
                        "type": "application/epub+zip",
                    }
                ],
                "images": [{"href": "/covers/neuromancer.png"}],
            }
        ],
    }
).encode("utf-8")

SAMPLE_OPENSEARCH_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<OpenSearchDescription xmlns="http://a9.com/-/spec/opensearch/1.1/">
  <ShortName>Local OPDS</ShortName>
  <Url type="application/atom+xml" template="/opds/search?q={searchTerms}&amp;page={startPage?}"/>
</OpenSearchDescription>
"""


def _make_fake_calibre_db(tmp_path: Path) -> Path:
    db_path = tmp_path / "metadata.db"
    conn = sqlite3.connect(db_path)
    conn.executescript(
        """
        CREATE TABLE books (id INTEGER PRIMARY KEY, title TEXT);
        CREATE TABLE authors (id INTEGER PRIMARY KEY, name TEXT);
        CREATE TABLE books_authors_link (id INTEGER PRIMARY KEY, book INTEGER, author INTEGER);
        CREATE TABLE identifiers (id INTEGER PRIMARY KEY, book INTEGER, type TEXT, val TEXT);

        INSERT INTO books VALUES (1, 'Dune');
        INSERT INTO authors VALUES (1, 'Frank Herbert');
        INSERT INTO books_authors_link VALUES (1, 1, 1);
        INSERT INTO identifiers VALUES (1, 1, 'isbn', '978-0-441-17271-9');

        INSERT INTO books VALUES (2, 'Snow Crash');
        INSERT INTO authors VALUES (2, 'Neal Stephenson');
        INSERT INTO books_authors_link VALUES (2, 2, 2);
        """
    )
    conn.commit()
    conn.close()
    return tmp_path


def test_parse_opds_12():
    parsed = parse_opds_feed(SAMPLE_OPDS_12, "application/atom+xml", "https://books.example/opds")
    assert parsed["opds_version"] == "1.2"
    assert parsed["title"] == "Sample OPDS 1.2 Catalog"
    assert parsed["next_page"] == "https://books.example/opds?page=2"
    assert len(parsed["search_links"]) == 1
    assert parsed["search_links"][0]["href"] == "https://books.example/opensearch.xml"
    assert len(parsed["navigation"]) == 1
    assert parsed["navigation"][0]["title"] == "Recent Additions"

    assert len(parsed["entries"]) == 1
    entry = parsed["entries"][0]
    assert entry["title"] == "Dune"
    assert entry["authors"] == ["Frank Herbert"]
    assert entry["isbn"] == "9780441172719"
    assert entry["cover_url"] == "https://books.example/covers/dune.jpg"
    assert len(entry["acquisition_links"]) == 2
    best = select_acquisition_link(entry["acquisition_links"], "epub")
    assert best is not None
    assert best["href"] == "https://books.example/dl/dune.epub"
    assert best["format"] == "epub"


def test_parse_opds_20():
    parsed = parse_opds_feed(SAMPLE_OPDS_20, "application/opds+json", "https://opds2.example/feed")
    assert parsed["opds_version"] == "2.0"
    assert parsed["title"] == "Sample OPDS 2.0 Feed"
    assert parsed["search_links"][0]["href"] == "https://opds2.example/search?q={searchTerms}"
    assert len(parsed["entries"]) == 1
    entry = parsed["entries"][0]
    assert entry["title"] == "Neuromancer"
    assert entry["authors"] == ["William Gibson"]
    assert entry["isbn"] == "9780441569595"
    assert entry["acquisition_links"][0]["href"] == "https://opds2.example/files/neuromancer.epub"


def test_opensearch_discovery_and_expansion():
    tpl = _extract_opensearch_template(SAMPLE_OPENSEARCH_XML, "http://127.0.0.1:8085/opensearch.xml")
    assert tpl == "http://127.0.0.1:8085/opds/search?q={searchTerms}&page={startPage?}"
    expanded = _expand_search_template(tpl, "frank herbert dune")
    assert expanded == "http://127.0.0.1:8085/opds/search?q=frank+herbert+dune"


def test_catalog_registry_env_and_persistence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    store = tmp_path / "opds_catalogs.json"
    monkeypatch.setenv("CALIBRE_OPDS_CONFIG_PATH", str(store))
    monkeypatch.setenv(
        "CALIBRE_OPDS_CATALOGS",
        "local-zlib=http://127.0.0.1:8085/opds,calibre-srv=http://127.0.0.1:8099/opds",
    )

    added = add_custom_catalog(
        name="my-kavita",
        url="http://127.0.0.1:5005/api/opds",
        description="Local Kavita",
        username="sandra",
        password="secret-password",
    )
    assert added.public_dict()["has_auth"] is True
    assert "password" not in added.public_dict()

    names = {c.name for c in list_all_catalogs()}
    assert {"standard-ebooks", "gutenberg", "internet-archive", "local-zlib", "calibre-srv", "my-kavita"} <= names

    resolved = resolve_catalog("local-zlib")
    assert resolved.url == "http://127.0.0.1:8085/opds"

    assert remove_custom_catalog("my-kavita") is True
    assert remove_custom_catalog("my-kavita") is False


def test_local_duplicate_detection(tmp_path: Path):
    lib_dir = _make_fake_calibre_db(tmp_path)
    entries = [
        {"title": "Dune (Anniversary Edition)", "authors": ["Frank Herbert"], "isbn": "9780441172719"},
        {"title": "Snow Crash", "authors": ["Neal Stephenson"], "isbn": None},
        {"title": "Hyperion", "authors": ["Dan Simmons"], "isbn": "9780553283686"},
    ]
    annotated, available = check_local_duplicates(entries, library_path=str(lib_dir))
    assert available is True
    assert annotated[0]["already_in_library"] is True
    assert annotated[0]["local_match"]["match_type"] == "isbn"
    assert annotated[1]["already_in_library"] is True
    assert annotated[1]["local_match"]["match_type"] == "title_author"
    assert annotated[2]["already_in_library"] is False
    assert annotated[2]["local_match"] is None


@pytest.mark.asyncio
async def test_manage_opds_list_add_remove(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CALIBRE_OPDS_CONFIG_PATH", str(tmp_path / "opds.json"))
    monkeypatch.delenv("CALIBRE_OPDS_CATALOGS", raising=False)

    res = await manage_opds(operation="list_catalogs")
    assert res["success"] is True
    assert res["count"] >= 3

    add_res = await manage_opds(
        operation="add_catalog",
        catalog="local-bridge",
        url="http://127.0.0.1:8085/opds",
        description="Local OPDS bridge",
    )
    assert add_res["success"] is True
    assert add_res["catalog"]["name"] == "local-bridge"

    rm_res = await manage_opds(operation="remove_catalog", catalog="local-bridge")
    assert rm_res["success"] is True


@pytest.mark.asyncio
async def test_manage_opds_search_with_opensearch_discovery(tmp_path: Path):
    lib_dir = _make_fake_calibre_db(tmp_path)

    def _mock_response(url: str, content: bytes, content_type: str) -> MagicMock:
        r = MagicMock()
        r.status_code = 200
        r.url = url
        r.content = content
        r.headers = {"content-type": content_type}
        r.raise_for_status = MagicMock()
        return r

    async def _fake_get(url: str, *args: Any, **kwargs: Any) -> MagicMock:
        if url.endswith("/opensearch.xml"):
            return _mock_response(url, SAMPLE_OPENSEARCH_XML, "application/opensearchdescription+xml")
        return _mock_response(url, SAMPLE_OPDS_12, "application/atom+xml")

    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=_fake_get)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("calibre_mcp.tools.import_export.opds_client.httpx.AsyncClient", return_value=mock_client):
        res = await manage_opds(
            operation="search",
            catalog="http://127.0.0.1:8085/opds",
            query="dune",
            library_path=str(lib_dir),
        )

    assert res["success"] is True
    assert res["search_mode"] == "opensearch"
    assert res["entry_count"] == 1
    assert res["entries"][0]["already_in_library"] is True
    assert res["entries"][0]["local_match"]["book_id"] == 1


@pytest.mark.asyncio
async def test_manage_opds_import_rejects_html_lander():
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.url = "http://127.0.0.1:8085/dl/book.epub"
    mock_resp.content = b"<html><body>Please log in</body></html>"
    mock_resp.headers = {"content-type": "text/html; charset=utf-8"}
    mock_resp.raise_for_status = MagicMock()

    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=mock_resp)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("calibre_mcp.tools.import_export.opds_client.httpx.AsyncClient", return_value=mock_client):
        res = await manage_opds(
            operation="import_book",
            url="http://127.0.0.1:8085/dl/book.epub",
        )

    assert res["success"] is False
    assert "HTML page" in res["error"]
