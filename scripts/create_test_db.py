"""Build the CI test library (tests/fixtures/test_library) with Calibre itself.

The library is written by Calibre's own library API, so ``metadata.db`` has
Calibre's real schema (tables, views, triggers) and the book folders follow
Calibre's naming. The result is committed, so CI needs neither Calibre nor a
real library.

Run with any Python; the script re-launches itself inside Calibre's bundled
interpreter via ``calibre-debug`` (on PATH, or set CALIBRE_DEBUG). Unlike
``calibredb``, this works while the Calibre GUI or content server is open,
because it only touches a fresh temporary library:

    uv run python scripts/create_test_db.py
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEST_LIBRARY_DIR = ROOT / "tests" / "fixtures" / "test_library"
SOURCE_DIR = ROOT / "tests" / "fixtures" / "source_books"

# (title, author, tags, series, series_index, rating 1-5, comment, {format: source file})
BOOKS = [
    (
        "A Study in Scarlet",
        "Arthur Conan Doyle",
        ["mystery", "detective", "classic"],
        "Sherlock Holmes",
        1.0,
        5,
        "The first Sherlock Holmes novel, introducing the detective and Dr. Watson.",
        {"EPUB": "study-in-scarlet.epub", "PDF": "study-in-scarlet.pdf"},
    ),
    (
        "The Sign of the Four",
        "Arthur Conan Doyle",
        ["mystery", "detective", "classic"],
        "Sherlock Holmes",
        2.0,
        4,
        "The second Sherlock Holmes novel.",
        {"EPUB": "sign-of-the-four.epub"},
    ),
    (
        "Pride and Prejudice",
        "Jane Austen",
        ["classic", "romance"],
        None,
        None,
        5,
        "A romantic novel of manners written by Jane Austen.",
        {"EPUB": "pride-and-prejudice.epub"},
    ),
    (
        "The Adventures of Tom Sawyer",
        "Mark Twain",
        ["classic", "adventure"],
        None,
        None,
        4,
        "A novel about a young boy growing up along the Mississippi River.",
        {"EPUB": "tom-sawyer.epub", "CBZ": "tom-sawyer.cbz"},
    ),
]


def build_in_calibre() -> None:
    """Runs inside calibre-debug: write the library with Calibre's API."""
    from calibre.ebooks.metadata.book.base import Metadata
    from calibre.library import db as calibre_db

    with tempfile.TemporaryDirectory() as tmp:
        library = Path(tmp) / "test_library"
        library.mkdir()
        legacy = calibre_db(str(library))
        api = legacy.new_api
        for title, author, tags, series, series_index, rating, comment, formats in BOOKS:
            mi = Metadata(title, [author])
            mi.tags = tags
            mi.comments = comment
            mi.rating = rating * 2  # Calibre stores ratings on a 0-10 scale
            if series:
                mi.series = series
                mi.series_index = series_index
            paths = {fmt: str(SOURCE_DIR / name) for fmt, name in formats.items()}
            api.add_books([(mi, paths)], add_duplicates=True, run_hooks=False)
        legacy.close()
        if TEST_LIBRARY_DIR.exists():
            shutil.rmtree(TEST_LIBRARY_DIR)
        shutil.copytree(library, TEST_LIBRARY_DIR)


def main() -> None:
    try:
        import calibre  # noqa: F401  (only importable inside calibre-debug)
    except ImportError:
        exe = os.environ.get("CALIBRE_DEBUG") or shutil.which("calibre-debug") or "calibre-debug"
        subprocess.run([exe, str(Path(__file__).resolve())], check=True)
        return
    build_in_calibre()


if __name__ == "__main__":
    main()
