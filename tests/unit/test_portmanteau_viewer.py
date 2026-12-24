"""Unit tests for the manage_viewer portmanteau tool, on a real book of the test library."""

import zipfile
from unittest.mock import patch

import pytest

from calibre_mcp.tools.viewer.manage_viewer import manage_viewer
from calibre_mcp.viewers.epub import EpubViewer


@pytest.fixture
def epub(test_library_path, test_database):
    return str(next(test_library_path.glob("Arthur Conan Doyle/A Study in Scarlet*/*.epub")))


@pytest.mark.asyncio
async def test_open(epub):
    result = await manage_viewer(operation="open", book_id=1, file_path=epub)
    assert result["success"] is True
    assert result["pages"]["total"] >= 1


@pytest.mark.asyncio
async def test_get_page_and_metadata(epub):
    page = await manage_viewer(operation="get_page", book_id=1, file_path=epub, page_number=0)
    assert page["success"] is True
    metadata = await manage_viewer(operation="get_metadata", book_id=1, file_path=epub)
    assert "Scarlet" in metadata["title"]
    assert "Doyle" in metadata["author"]


def test_epub_with_its_index_at_the_top_level(tmp_path):
    """Page paths were built as "./chapter 1.xhtml", which no zip file contains."""
    book = tmp_path / "flat.epub"
    with zipfile.ZipFile(book, "w") as z:
        z.writestr("META-INF/container.xml", '<container><rootfile full-path="content.opf"/></container>')
        z.writestr(
            "content.opf",
            '<package><manifest><item id="c1" href="chapter%201.xhtml"/></manifest>'
            '<spine><itemref idref="c1"/></spine></package>',
        )
        z.writestr("chapter 1.xhtml", "<html><body><p>It begins.</p></body></html>")
    viewer = EpubViewer()
    viewer.load(str(book))
    assert "It begins." in viewer.render_page(0)["content"]


@pytest.mark.asyncio
async def test_state_is_kept_until_close(epub):
    await manage_viewer(operation="open", book_id=1, file_path=epub)
    updated = await manage_viewer(operation="update_state", book_id=1, file_path=epub, current_page=2)
    assert updated["success"] is True
    state = await manage_viewer(operation="get_state", book_id=1, file_path=epub)
    assert state["current_page"] == 2
    closed = await manage_viewer(operation="close", book_id=1, file_path=epub)
    assert closed["success"] is True


@pytest.mark.asyncio
async def test_open_file_finds_the_book_by_id(epub):
    with patch("calibre_mcp.tools.viewer.manage_viewer._open_file") as open_file:
        result = await manage_viewer(operation="open_file", book_id=1)
    assert result["success"] is True
    assert str(open_file.call_args.args[0]).endswith(".epub")


@pytest.mark.asyncio
@pytest.mark.parametrize("arguments", [{}, {"book_id": 123, "file_path": "/path/to/book.epub"}])
async def test_invalid_operation(arguments):
    result = await manage_viewer(operation="invalid", **arguments)
    assert "Invalid operation" in result["error"]


@pytest.mark.asyncio
async def test_missing_file_is_reported():
    result = await manage_viewer(operation="open", book_id=1, file_path="/path/to/book.epub")
    assert result["success"] is False
    assert "not found" in result["error"]
