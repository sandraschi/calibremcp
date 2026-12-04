"""Database init plus tag statistics against the bundled Calibre test library."""

from calibre_mcp.services.tag_service import tag_service


def test_tag_statistics(test_database):
    stats = tag_service.get_tag_statistics()

    assert stats["total_tags"] == 5
    assert stats["unused_tags_count"] == 0
    counts = {t["name"]: t["book_count"] for t in stats["top_tags"]}
    assert counts == {"classic": 4, "mystery": 2, "detective": 2, "romance": 1, "adventure": 1}
