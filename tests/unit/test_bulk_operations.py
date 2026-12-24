"""Bulk operations on the open library. The write functions are replaced: no calibredb runs here."""

import zipfile
from unittest.mock import AsyncMock, patch

import pytest

# A no-op decorator: the tool is a beta tool and must not appear in the server of the other tests
with patch("calibre_mcp.server.mcp") as _mcp:
    _mcp.tool = lambda *_a, **_kw: lambda f: f
    from calibre_mcp.tools.advanced_features.manage_bulk_operations import manage_bulk_operations

BOOKS = "calibre_mcp.tools.book_management"


@pytest.mark.asyncio
async def test_update_reports_each_book_and_ignored_fields():
    update = AsyncMock(side_effect=[{"updated_fields": ["tags"]}, RuntimeError("locked"), {"updated_fields": []}])
    with patch(f"{BOOKS}.update_book.update_book_helper", update):
        result = await manage_bulk_operations("update_metadata", book_ids=[1, 2, 3], updates={"tags": "a, b"})
    assert (result["successful"], result["failed"], result["success"]) == (1, 2, False)
    assert [e["error"] for e in result["errors"]] == ["locked", "Not changed: tags"]


@pytest.mark.asyncio
async def test_delete_calls_the_single_book_function():
    delete = AsyncMock(return_value={"success": True})
    with patch(f"{BOOKS}.delete_book.delete_book_helper", delete):
        result = await manage_bulk_operations("delete", book_ids=[4, 5])
    assert result["success"] and result["book_ids"] == [4, 5]
    assert [c.args[0] for c in delete.await_args_list] == ["4", "5"]


@pytest.mark.asyncio
@pytest.mark.parametrize("fmt", ["directory", "zip"])
async def test_export_copies_the_files(tmp_path, fmt):
    library, target = tmp_path / "lib", tmp_path / "out"
    folder = library / "Jane Austen" / "Emma (1)"
    folder.mkdir(parents=True)
    (folder / "Emma.epub").write_bytes(b"book")
    service = "calibre_mcp.services.book_service.book_service.get_by_id"
    with patch(service, return_value={"path": "Jane Austen/Emma (1)"}):
        result = await manage_bulk_operations(
            "export", book_ids=[1], export_path=str(target), library_path=str(library), fmt=fmt
        )
    assert result["success"] and result["files"] == 1, result
    if fmt == "zip":
        with zipfile.ZipFile(result["export_path"]) as z:
            assert z.namelist() == ["Jane Austen/Emma (1)/Emma.epub"]
    else:
        assert (target / "Jane Austen" / "Emma (1)" / "Emma.epub").read_bytes() == b"book"


@pytest.mark.asyncio
async def test_convert_says_it_is_not_implemented():
    result = await manage_bulk_operations("convert", book_ids=[1], target_format="MOBI")
    assert result["error_code"] == "NOT_IMPLEMENTED"
