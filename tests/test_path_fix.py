"""Format paths resolve to real files inside the bundled Calibre test library."""

from pathlib import Path

from calibre_mcp.services.book_service import book_service


def test_format_paths_exist(test_database):
    book = book_service.get_by_id(1)

    formats = book.get("formats", [])
    assert {f["format"].upper() for f in formats} == {"EPUB", "PDF"}
    for fmt in formats:
        assert Path(fmt["path"]).is_file(), fmt
