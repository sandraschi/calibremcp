# Test Fixtures

This directory contains a minimal test Calibre library for automated testing and CI/CD.

## Structure

```
test_library/                 # a real Calibre library, written by Calibre itself
├── metadata.db               # Calibre schema (39 tables, triggers), 4 books
└── <Author>/<Title> (<id>)/
    └── <Title> - <Author>.<fmt>
source_books/                 # input files the builder adds as formats
```

## Test Data

- **4 books**: A Study in Scarlet, The Sign of the Four, Pride and Prejudice, Tom Sawyer
- **3 authors**: Arthur Conan Doyle, Jane Austen, Mark Twain
- **5 tags**: mystery, detective, classic, romance, adventure
- **1 series**: Sherlock Holmes (2 books)
- **6 formats**: EPUB, PDF and CBZ
- Ratings and comments on every book

## Rebuilding

`metadata.db` and the book folders are committed, so CI needs neither Calibre
nor a real library. To change the data, edit `BOOKS` in
`scripts/create_test_db.py` and run it on a machine with Calibre installed:

```bash
uv run python scripts/create_test_db.py
```

It re-launches itself under `calibre-debug` (set `CALIBRE_DEBUG` if it is not
on PATH) and writes the library through Calibre's own API, so it works even
while the Calibre GUI or content server is running.

Tests receive a per-session copy of the library (see `tests/conftest.py`), so
writes during a test run never modify the committed fixture.

## Usage in Tests

Use the pytest fixtures from `tests/conftest.py`:

```python
def test_search_books(test_database):
    """Test uses the test database."""
    results = book_service.get_all(search="Conan Doyle")
    assert len(results["items"]) >= 2


def test_open_book_file(test_library):
    """Test uses full library (database + files)."""
    library_path = test_library["path"]
    # Files exist at library_path/[author]/[book]/[id].epub
```

## File Sizes

All test files are minimal but valid:
- EPUB: ~2-3 KB each
- PDF: ~0.6 KB each
- CBZ: ~0.5 KB each
- Database: ~20-30 KB

**Total fixture size: < 50 KB** (safe for GitHub)

## CI/CD

These fixtures are committed to GitHub and used in:
- GitHub Actions workflows
- Local pytest runs
- Integration tests without mocking

## Notes

- Files are valid but minimal (contain just enough structure to be valid)
- Database uses real Calibre schema structure
- All files should be committed (not in .gitignore)
- Update fixtures if schema changes significantly
