"""Author statistics against the bundled Calibre test library."""

from calibre_mcp.services.author_service import author_service


def test_author_stats(test_database):
    stats = author_service.get_author_stats()

    assert stats["total_authors"] == 3
    counts = {a["name"]: a["book_count"] for a in stats["top_authors"]}
    assert counts == {"Arthur Conan Doyle": 2, "Jane Austen": 1, "Mark Twain": 1}
    assert stats["top_authors"][0]["name"] == "Arthur Conan Doyle"
