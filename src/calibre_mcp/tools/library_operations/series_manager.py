"""Advanced series management tools for CalibreMCP."""

import logging
from collections import defaultdict

try:
    from fastmcp import MCPTool
except ImportError:
    from ..compat import MCPTool
from pydantic import BaseModel, Field


class SeriesInfo(BaseModel):
    """Information about a book series."""

    name: str
    books: list[dict] = Field(default_factory=list)
    total_books: int | None = None
    description: str | None = None
    is_complete: bool = False
    reading_order: list[str] | None = None

    def add_book(self, book: dict, index: float | None = None):
        """Add a book to the series."""
        if not isinstance(book, dict) or "id" not in book:
            return False

        # Check if book is already in the series
        for existing in self.books:
            if existing.get("id") == book.get("id"):
                # Update the existing entry
                existing.update(book)
                if index is not None:
                    existing["series_index"] = index
                return True

        # Add new book to series
        book_data = book.copy()
        if index is not None:
            book_data["series_index"] = index
        self.books.append(book_data)
        return True

    def sort_books(self):
        """Sort books in the series by their series index."""
        self.books.sort(key=lambda x: float(x.get("series_index", 0)))

    def get_next_book(self, current_book_id: str) -> dict | None:
        """Get the next book in the series after the given book ID."""
        if not self.books:
            return None

        self.sort_books()

        # Find the current book
        current_idx = -1
        for i, book in enumerate(self.books):
            if book.get("id") == current_book_id:
                current_idx = i
                break

        # Return the next book if it exists
        if 0 <= current_idx < len(self.books) - 1:
            return self.books[current_idx + 1]
        return None


class SeriesManager(MCPTool):
    """Advanced series management tools for CalibreMCP."""

    name = "series_manager"
    description = "Advanced tools for managing book series"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.logger = logging.getLogger(__name__)
        self.series_cache = {}

    @staticmethod
    def _books_by_series() -> dict[str, list[dict]]:
        """All books of the open library that belong to a series."""
        from ...services.book_service import book_service

        series_books = defaultdict(list)
        skip = 0
        while True:
            page = book_service.get_all(skip=skip, limit=1000, sort_by="title", sort_order="asc")
            items = page.get("items", [])
            for book in items:
                series = book.get("series")
                name = series.get("name") if isinstance(series, dict) else series
                if name:
                    series_books[name].append(
                        {"id": book["id"], "title": book["title"], "series_index": book.get("series_index") or 0}
                    )
            skip += len(items)
            if not items or skip >= page.get("total", 0):
                return series_books

    async def analyze_series(self) -> dict:
        """Report for every series of the open library which numbers are missing."""
        results = {}
        for series_name, books_in_series in self._books_by_series().items():
            series_info = await self._analyze_series(series_name, books_in_series)
            results[series_name] = series_info.model_dump()
        return {"success": True, "total_series": len(results), "series": results}

    async def merge_series(self, source_series: str, target_series: str, dry_run: bool = True) -> dict:
        """
        Move all books of one series into another, numbered after its last book.

        With dry_run (the default) it only shows what would be changed.
        """
        from ..book_management.update_book import update_book_helper

        if source_series == target_series:
            return {"success": False, "error": "Source and target series cannot be the same"}

        series_books = self._books_by_series()
        source_books = series_books.get(source_series, [])
        if not source_books:
            return {"success": False, "error": f"No books found in source series: {source_series}"}

        offset = max((book["series_index"] for book in series_books.get(target_series, [])), default=0)
        changes = []
        failed = []
        for book in sorted(source_books, key=lambda b: b["series_index"]):
            change = {
                "book_id": book["id"],
                "title": book["title"],
                "old_series": source_series,
                "new_series": target_series,
                "old_index": book["series_index"],
                "new_index": book["series_index"] + offset,
            }
            if not dry_run:
                try:
                    await update_book_helper(
                        str(book["id"]), metadata={"series": target_series, "series_index": change["new_index"]}
                    )
                except Exception as e:
                    failed.append({**change, "error": str(e)})
                    continue
            changes.append(change)

        return {
            "success": not failed,
            "source_series": source_series,
            "target_series": target_series,
            "books_moved": 0 if dry_run else len(changes),
            "changes": changes,
            "failed": failed,
            "dry_run": dry_run,
        }

    async def _analyze_series(self, series_name: str, books: list[dict]) -> SeriesInfo:
        """Analyze a single series."""
        series_info = SeriesInfo(name=series_name)

        # Add all books to the series
        for book in books:
            series_info.add_book(book)

        # Sort books by series index
        series_info.sort_books()

        # Calculate statistics
        series_info.total_books = len(series_info.books)

        # Check for gaps in series indices
        indices = [float(b.get("series_index", 0)) for b in series_info.books]
        if indices:
            expected_indices = set(range(1, int(max(indices)) + 1))
            actual_indices = {int(i) for i in indices if i == int(i)}
            missing_indices = expected_indices - actual_indices

            if missing_indices:
                series_info.description = f"Missing books at positions: {sorted(missing_indices)}"
            elif all(i == int(i) for i in indices) and max(indices) == len(indices):
                series_info.is_complete = True

        return series_info
