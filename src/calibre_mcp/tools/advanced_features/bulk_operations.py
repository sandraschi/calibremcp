"""Bulk operations: the single-book functions, applied to a list of books."""

import asyncio
import shutil
import zipfile
from collections.abc import Awaitable, Callable
from datetime import datetime
from pathlib import Path
from typing import Any


async def _for_each(book_ids: list[int | str], action: Callable[[int | str], Awaitable[Any]]) -> dict[str, Any]:
    """Run action for every book, one after the other: calibredb allows one writer at a time."""
    done: list[int | str] = []
    errors: list[dict[str, Any]] = []
    for book_id in book_ids:
        try:
            await action(book_id)
            done.append(book_id)
        except Exception as e:
            errors.append({"book_id": book_id, "error": str(e)})
    return {
        "success": not errors,
        "total": len(book_ids),
        "successful": len(done),
        "failed": len(errors),
        "book_ids": done,
        "errors": errors,
    }


class BulkOperationsTool:
    """Bulk operations on the open Calibre library."""

    async def bulk_update_metadata(
        self,
        book_ids: list[int | str],
        updates: dict[str, Any],
        library_path: str | None = None,
        batch_size: int = 10,
    ) -> dict[str, Any]:
        """Set the same metadata fields on several books. batch_size is accepted but not needed."""
        from ..book_management.update_book import update_book_helper

        async def update(book_id: int | str) -> None:
            result = await update_book_helper(str(book_id), metadata=updates, library_path=library_path)
            missing = set(updates) - set(result.get("updated_fields") or [])
            if missing:
                raise ValueError(f"Not changed: {', '.join(sorted(missing))}")

        return await _for_each(book_ids, update)

    async def bulk_delete(
        self, book_ids: list[int | str], library_path: str | None = None, delete_files: bool = True
    ) -> dict[str, Any]:
        """Delete several books from the library."""
        from ..book_management.delete_book import delete_book_helper

        async def delete(book_id: int | str) -> None:
            await delete_book_helper(str(book_id), delete_files=delete_files, library_path=library_path)

        return await _for_each(book_ids, delete)

    async def bulk_export(
        self,
        book_ids: list[int | str],
        export_path: str,
        library_path: str | None = None,
        format: str = "directory",
    ) -> dict[str, Any]:
        """Copy the files of several books to a folder, or into one zip file in that folder."""
        from ...library_paths import active_library_dir
        from ...services.book_service import book_service

        library = Path(library_path) if library_path else active_library_dir()
        if library is None:
            raise ValueError("No library is open")
        target = Path(export_path).expanduser()
        if not target.is_absolute():
            raise ValueError("export_path must be a full path, for example C:\\Books\\Export")
        await asyncio.to_thread(target.mkdir, parents=True, exist_ok=True)

        files: list[tuple[Path, Path]] = []

        async def collect(book_id: int | str) -> None:
            book = book_service.get_by_id(int(book_id))
            folder = library / book["path"]
            found = [f for f in folder.iterdir() if f.is_file()] if folder.is_dir() else []
            if not found:
                raise ValueError("No files for this book")
            files.extend((f, Path(book["path"]) / f.name) for f in found)

        result = await _for_each(book_ids, collect)

        def write() -> str:
            if format == "zip":
                archive = target / f"calibre-export-{datetime.now():%Y%m%d-%H%M%S}.zip"
                with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED) as z:
                    for source, name in files:
                        z.write(source, name)
                return str(archive)
            for source, name in files:
                (target / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target / name)
            return str(target)

        if files:
            result["export_path"] = await asyncio.to_thread(write)
        result["files"] = len(files)
        return result
