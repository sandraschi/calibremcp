"""What a search writes to the log."""

import logging

import pytest

from calibre_mcp.db.database import get_database
from calibre_mcp.services.book_service import BookService
from calibre_mcp.tools.book_tools import search_books_helper


class _Collector(logging.Handler):
    def __init__(self):
        super().__init__(logging.DEBUG)
        self.records = []

    def emit(self, record):
        self.records.append(record)

    @property
    def text(self) -> str:
        return "\n".join(record.getMessage() for record in self.records).lower()

    def values(self, field: str) -> set:
        return {getattr(record, field) for record in self.records if hasattr(record, field)}


@pytest.fixture
def log(test_database):
    """Records of the server's own loggers, which do not pass theirs on to the root logger."""
    collector = _Collector()
    loggers = [logging.getLogger(name) for name in ("calibremcp", "calibre_mcp")]
    before = [(logger, logger.level) for logger in loggers]
    for logger in loggers:
        logger.addHandler(collector)
        logger.setLevel(logging.DEBUG)
    yield collector
    for logger, level in before:
        logger.removeHandler(collector)
        logger.setLevel(level)


@pytest.mark.asyncio
async def test_search_is_logged_from_start_to_finish(log):
    await search_books_helper(text="Scarlet", limit=10)
    assert "starting" in log.text
    assert "complete" in log.text
    assert "database" in log.text


@pytest.mark.asyncio
async def test_search_has_structured_fields(log):
    await search_books_helper(text="Scarlet", limit=10)
    assert log.values("service")
    assert log.values("action")
    assert log.values("correlation_id")


@pytest.mark.asyncio
async def test_rejected_search_is_logged_as_an_error(log):
    with pytest.raises(ValueError):
        await search_books_helper(limit=0)
    assert any(record.levelno >= logging.ERROR for record in log.records)


def test_service_logs_filters(log):
    BookService(get_database()).get_all(search="Scarlet", author_name="Doyle", tag_name="mystery", limit=10)
    assert "filter" in log.text


def test_service_logs_rejected_arguments(log):
    with pytest.raises(ValueError):
        BookService(get_database()).get_all(limit=0)
    assert any(record.levelno >= logging.ERROR for record in log.records)
