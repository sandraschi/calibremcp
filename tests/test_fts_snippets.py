"""Snippets from Calibre's full-text index."""

from calibre_mcp.utils.fts_utils import find_fts_database, query_fts
from tests.test_fts_budget import _small_fts_db


def test_snippets_show_the_match(tmp_path):
    _small_fts_db(tmp_path)
    (tmp_path / "metadata.db").touch()
    fts_path = find_fts_database(tmp_path / "metadata.db")
    assert fts_path is not None

    book_ids, total, snippets = query_fts(fts_path, "locked room", limit=3, include_snippets=True)

    assert book_ids == [1]
    assert total == 1
    assert "locked" in snippets[1]
