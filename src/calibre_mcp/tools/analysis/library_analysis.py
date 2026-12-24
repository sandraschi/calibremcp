"""
Analysis and statistics tools for CalibreMCP.

DEPRECATED: These individual tools are deprecated in favor of the manage_analysis
portmanteau tool (see tools/analysis/manage_analysis.py). These functions are kept
as helpers but are no longer registered with FastMCP 2.13+.

Use manage_analysis(operation="...") instead:
- get_tag_statistics() → manage_analysis(operation="tag_statistics")
- find_duplicate_books() → manage_analysis(operation="duplicate_books")
- get_series_analysis() → manage_analysis(operation="series_analysis")
- analyze_library_health() → manage_analysis(operation="library_health")
- unread_priority_list() → manage_analysis(operation="unread_priority")
- reading_statistics() → manage_analysis(operation="reading_stats")
"""

import asyncio
from collections import defaultdict
from difflib import SequenceMatcher
from typing import Any

from sqlalchemy import func, text
from sqlalchemy.orm import joinedload

from ...db.database import get_database
from ...db.models import Book, Data, Rating, Series, Tag
from ...library_paths import active_library_dir
from ...logging_config import get_logger

# Import the MCP server instance
from ...server import mcp
from ...server_models import (
    DuplicatesResponse,
    LibraryHealthResponse,
    ReadingStats,
    SeriesAnalysisResponse,
    TagStatsResponse,
    UnreadPriorityResponse,
)

logger = get_logger("calibremcp.tools.library_analysis")

SIMILARITY_THRESHOLD = 0.85
MAX_SERIES_SPAN = 1000

# The tools below let errors through. They used to answer with zeros instead, which
# looked like an empty library in perfect or terrible health.


def _similar_tag_groups(usage: dict[str, int]) -> list[list[str]]:
    """Groups of near-identical tag names, the most used name first.

    Only names that start with the same two characters are compared: comparing every
    pair takes minutes in a library with thousands of tags.
    """
    blocks: dict[str, list[str]] = defaultdict(list)
    for name in sorted(usage):
        blocks[name.casefold()[:2]].append(name)

    groups = []
    for names in blocks.values():
        taken: set[str] = set()
        for i, first in enumerate(names):
            if first in taken:
                continue
            matcher = SequenceMatcher(None, "", first.casefold())
            group = [first]
            for other in names[i + 1 :]:
                if other in taken:
                    continue
                matcher.set_seq1(other.casefold())
                if (
                    matcher.real_quick_ratio() >= SIMILARITY_THRESHOLD
                    and matcher.quick_ratio() >= SIMILARITY_THRESHOLD
                    and matcher.ratio() >= SIMILARITY_THRESHOLD
                ):
                    group.append(other)
                    taken.add(other)
            if len(group) > 1:
                groups.append(sorted(group, key=lambda name: -usage[name]))
    return groups


def _number_ranges(numbers: list[int]) -> str:
    """[2, 3, 5] -> '#2-#3, #5'"""
    ranges: list[list[int]] = []
    for number in numbers:
        if ranges and number == ranges[-1][1] + 1:
            ranges[-1][1] = number
        else:
            ranges.append([number, number])
    return ", ".join(f"#{a}" if a == b else f"#{a}-#{b}" for a, b in ranges)


@mcp.tool()
async def get_tag_statistics() -> TagStatsResponse:
    """
    Analyze tag usage and suggest cleanup operations.

    Identifies duplicate tags (similar names), unused tags,
    and provides suggestions for tag consolidation and organization.
    Helps maintain a clean and organized tag structure.

    Returns:
        TagStatsResponse containing:
        {
            "total_tags": int - Total number of unique tags
            "unique_tags": int - Number of distinct tags (same as total_tags)
            "duplicate_tags": List[Dict] - Groups of potentially duplicate tags with similarity scores
            "unused_tags": List[str] - Tags that are not assigned to any books
            "suggestions": List[Dict] - Recommended tag consolidation actions
        }

    Example:
        # Get tag statistics
        stats = get_tag_statistics()
        print(f"Total tags: {stats['total_tags']}")
        print(f"Unused tags: {len(stats['unused_tags'])}")

        # Review duplicate suggestions
        for dup_group in stats['duplicate_tags']:
            print(f"Similar tags: {dup_group['tags']}")
    """

    def run() -> TagStatsResponse:
        with get_database().session_scope() as session:
            rows = session.query(Tag.name, func.count(Book.id)).outerjoin(Tag.books).group_by(Tag.id)
            usage = {row[0]: row[1] for row in rows}

        unused_tags = sorted(name for name, count in usage.items() if count == 0)
        duplicate_groups: list[dict[str, Any]] = [
            {
                "tags": group,
                "similarity_score": SIMILARITY_THRESHOLD,
                "recommended": group[0],
                "total_usage": sum(usage[name] for name in group),
            }
            for group in _similar_tag_groups(usage)
        ]
        suggestions: list[dict[str, Any]] = [
            {
                "type": "merge_tags",
                "description": f"Merge {', '.join(group['tags'][1:])} into '{group['recommended']}'",
                "tags_to_merge": group["tags"][1:],
                "target_tag": group["recommended"],
                "potential_books_affected": group["total_usage"],
            }
            for group in duplicate_groups
        ]
        if unused_tags:
            suggestions.append(
                {
                    "type": "remove_unused",
                    "description": f"Remove {len(unused_tags)} unused tags",
                    "tags": unused_tags[:10],
                    "total_count": len(unused_tags),
                }
            )
        return TagStatsResponse(
            total_tags=len(usage),
            unique_tags=len(usage),
            duplicate_tags=duplicate_groups,
            unused_tags=unused_tags,
            suggestions=suggestions,
        )

    return await asyncio.to_thread(run)


@mcp.tool()
async def find_duplicate_books() -> DuplicatesResponse:
    """
    Find books that appear more than once with the same title and author.
    """

    def run() -> DuplicatesResponse:
        groups = []
        with get_database().session_scope() as session:
            repeated = (
                session.query(Book.title, Book.author_sort)
                .group_by(Book.title, Book.author_sort)
                .having(func.count(Book.id) > 1)
                .all()
            )
            for title, author in repeated:
                books = (
                    session.query(Book)
                    .options(joinedload(Book.data))
                    .filter(Book.title == title, Book.author_sort.is_not_distinct_from(author))
                    .all()
                )
                groups.append(
                    {
                        "title": title,
                        "author": author,
                        "books": [{"id": b.id, "formats": [d.format for d in b.data]} for b in books],
                        "confidence": 1.0,
                    }
                )
        return DuplicatesResponse(
            duplicate_groups=groups,
            total_duplicates=len(groups),
            confidence_scores={"exact_match": 1.0},
        )

    return await asyncio.to_thread(run)


@mcp.tool()
async def get_series_analysis() -> SeriesAnalysisResponse:
    """
    Analyze book series completion and provide reading order recommendations.

    Identifies incomplete series (missing volumes), calculates series statistics,
    and suggests optimal reading order based on series_index (volume numbers).
    Helps track series progress and plan reading.

    Returns:
        SeriesAnalysisResponse containing:
        {
            "incomplete_series": List[Dict] - Series with missing volumes or gaps
            "reading_order_suggestions": List[Dict] - Recommended reading order for series
            "series_statistics": Dict - Overall statistics about all series
        }

    Example:
        # Analyze series
        analysis = get_series_analysis()

        # Check incomplete series
        for series in analysis['incomplete_series']:
            print(f"{series['name']}: {series['missing_indices']} missing volumes")

        # Get reading suggestions
        for suggestion in analysis['reading_order_suggestions']:
            print(f"{suggestion['series_name']}: Start with {suggestion['first_book']}")
    """

    def run() -> SeriesAnalysisResponse:
        incomplete: list[dict[str, Any]] = []
        reading_order: list[dict[str, Any]] = []
        books_in_series = 0

        with get_database().session_scope() as session:
            all_series = session.query(Series).options(joinedload(Series.books)).order_by(Series.name).all()
            for series in all_series:
                books = sorted(series.books, key=lambda b: b.series_index or 0)
                books_in_series += len(books)
                if not books:
                    continue

                present = {int(b.series_index) for b in books if b.series_index is not None}
                first, last = (min(present), max(present)) if present else (0, 0)
                span = last - first + 1
                # Series numbered by year or date have no "missing volumes" in between
                missing = sorted(set(range(first, last + 1)) - present) if present and span <= MAX_SERIES_SPAN else []

                if missing:
                    incomplete.append(
                        {
                            "series_id": series.id,
                            "name": series.name,
                            "book_count": len(books),
                            "expected_count": span,
                            "missing_count": len(missing),
                            "missing_indices": missing,
                            "gap_description": _number_ranges(missing),
                            "first_index": books[0].series_index,
                            "last_index": books[-1].series_index,
                        }
                    )
                reading_order.append(
                    {
                        "series_id": series.id,
                        "series_name": series.name,
                        "first_book": {
                            "id": books[0].id,
                            "title": books[0].title,
                            "series_index": books[0].series_index,
                        },
                        "total_books": len(books),
                        "reading_order": [{"index": b.series_index, "title": b.title, "book_id": b.id} for b in books],
                        "is_complete": not missing,
                        "completion_percentage": round(100 * (1 - len(missing) / span), 1) if missing else 100.0,
                    }
                )
            total = len(all_series)

        return SeriesAnalysisResponse(
            incomplete_series=incomplete,
            reading_order_suggestions=reading_order,
            series_statistics={
                "total_series": total,
                "total_books_in_series": books_in_series,
                "series_with_gaps": len(incomplete),
                "average_books_per_series": round(books_in_series / total, 2) if total else 0,
                "complete_series_count": total - len(incomplete),
                "incomplete_series_count": len(incomplete),
            },
        )

    return await asyncio.to_thread(run)


@mcp.tool()
async def analyze_library_health() -> LibraryHealthResponse:
    """
    Analyze library health: missing book files, books without files or covers, database integrity.

    health_score is the percentage of books whose files are all there.
    """

    def run() -> LibraryHealthResponse:
        library = active_library_dir()
        if library is None:
            raise RuntimeError("No library is open. Use manage_libraries(operation='switch').")

        with get_database().session_scope() as session:
            integrity = session.execute(text("PRAGMA quick_check(1)")).scalar()
            books = {
                book_id: (path, has_cover)
                for book_id, path, has_cover in session.query(Book.id, Book.path, Book.has_cover)
            }
            files = [tuple(row) for row in session.query(Data.book, Data.name, Data.format)]

        missing_files = {
            book_id
            for book_id, name, fmt in files
            if book_id in books and not (library / books[book_id][0] / f"{name}.{fmt.lower()}").is_file()
        }
        without_files = set(books) - {book_id for book_id, _, _ in files}
        without_cover = {book_id for book_id, (_, has_cover) in books.items() if not has_cover}

        issues: list[dict[str, Any]] = [
            {
                "type": kind,
                "severity": severity,
                "description": description,
                "count": len(ids),
                "book_ids": sorted(ids)[:100],
            }
            for kind, severity, description, ids in (
                ("missing_file", "high", "Book files listed in the database are not on disk", missing_files),
                ("no_formats", "medium", "Books without any book file", without_files),
                ("no_cover", "low", "Books without a cover", without_cover),
            )
            if ids
        ]
        healthy_database = integrity == "ok"
        if not healthy_database:
            issues.insert(
                0,
                {"type": "database", "severity": "high", "description": f"Database check: {integrity}", "count": None},
            )

        recommendations = []
        if not healthy_database:
            recommendations.append("Run Calibre's Library maintenance > Check library, or restore metadata.db.")
        if missing_files:
            recommendations.append(f"Restore the files of {len(missing_files)} books from a backup.")
        if without_files:
            recommendations.append(f"Add a book file to {len(without_files)} books, or remove the empty entries.")
        if without_cover:
            recommendations.append(f"Download covers for {len(without_cover)} books in Calibre.")

        affected = missing_files | without_files
        return LibraryHealthResponse(
            health_score=round(100 * (1 - len(affected) / len(books)), 1) if books else 100.0,
            issues_found=issues,
            recommendations=recommendations,
            database_integrity=healthy_database,
        )

    return await asyncio.to_thread(run)


@mcp.tool()
async def unread_priority_list() -> UnreadPriorityResponse:
    """
    Suggest what to read next: the 20 highest rated books.

    Calibre does not record which books have been read, so this cannot tell read from
    unread books. total_unread counts all books in the library.
    """

    def run() -> UnreadPriorityResponse:
        with get_database().session_scope() as session:
            total = session.query(func.count(Book.id)).scalar() or 0
            rows = (
                session.query(Book, Rating.rating)
                .join(Book.ratings)
                .filter(Rating.rating > 0)
                .order_by(Rating.rating.desc(), Book.sort)
                .limit(20)
                .all()
            )
            books = [
                {"id": book.id, "title": book.title, "authors": [a.name for a in book.authors], "rating": rating}
                for book, rating in rows
            ]
        return UnreadPriorityResponse(
            prioritized_books=books,
            priority_reasons={
                "quality": "Highest rated first (Calibre scale, 10 = five stars)",
                "read_status": "Calibre does not record which books have been read",
            },
            total_unread=total,
        )

    return await asyncio.to_thread(run)


@mcp.tool()
async def reading_statistics() -> ReadingStats:
    """
    Average rating, most common tags and size of the collection.

    Calibre does not record which books have been read: total_books_read is null.
    average_rating covers rated books only and uses Calibre's scale, 10 = five stars.
    """

    def run() -> ReadingStats:
        with get_database().session_scope() as session:
            total = session.query(func.count(Book.id)).scalar() or 0
            rated, average = (
                session.query(func.count(Book.id), func.avg(Rating.rating))
                .join(Book.ratings)
                .filter(Rating.rating > 0)
                .one()
            )
            tags = (
                session.query(Tag.name)
                .join(Tag.books)
                .group_by(Tag.id)
                .order_by(func.count(Book.id).desc(), Tag.name)
                .limit(10)
                .all()
            )
        return ReadingStats(
            total_books_read=None,
            average_rating=round(float(average or 0), 2),
            favorite_genres=[name for (name,) in tags],
            reading_patterns={"total_collection_size": total, "rated_books": rated},
        )

    return await asyncio.to_thread(run)
