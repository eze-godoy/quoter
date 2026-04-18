"""Tests for the Kindle My Clippings.txt parser (spec §6)."""

from pathlib import Path

from app.imports.kindle import dedup_overlapping, filter_highlights, parse_clippings

FIXTURES = Path(__file__).parent / "fixtures"


def _read_fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_parse_basic():
    """1 book (3 highlights + 1 note) + 1 book (1 highlight) = 5 entries with correct types."""
    raw = _read_fixture("my_clippings_sample.txt")
    result = parse_clippings(raw)

    assert len(result.entries) == 5
    types = [e.type for e in result.entries]
    assert types.count("Highlight") == 4
    assert types.count("Note") == 1

    # Check the note
    notes = [e for e in result.entries if e.type == "Note"]
    assert notes[0].text == "This is a personal note about the highlight."
    assert notes[0].title == "Meditations"
    assert notes[0].author == "Marcus Aurelius"


def test_filter_highlights():
    """filter_highlights keeps only Highlights with non-empty text."""
    raw = _read_fixture("my_clippings_sample.txt")
    result = parse_clippings(raw)
    highlights = filter_highlights(result.entries)

    assert len(highlights) == 4
    assert all(e.type == "Highlight" for e in highlights)
    assert all(e.text for e in highlights)


def test_parse_overlapping_dedup():
    """3 highlights same (book, loc_start) with different lengths -> keep longest."""
    raw = _read_fixture("clippings_overlapping.txt")
    result = parse_clippings(raw)

    assert len(result.entries) == 3
    highlights = filter_highlights(result.entries)
    deduped = dedup_overlapping(highlights)

    assert len(deduped) == 1
    assert deduped[0].text == "The happiness of your life depends upon the quality of your thoughts."


def test_parse_clipping_limit():
    """Entry with clipping limit sentinel is skipped."""
    raw = _read_fixture("clippings_limit.txt")
    result = parse_clippings(raw)

    assert result.skipped == 1
    assert len(result.entries) == 1
    assert result.entries[0].text == "Waste no more time arguing about what a good man should be. Be one."


def test_parse_bom():
    """File with BOM parses correctly, no \\ufeff in first title."""
    raw = _read_fixture("clippings_bom.txt")
    result = parse_clippings(raw)

    assert len(result.entries) == 1
    assert result.entries[0].title == "Meditations"
    assert not result.entries[0].title.startswith("\ufeff")


def test_parse_multiline_body():
    """Body with newlines is preserved."""
    raw = _read_fixture("clippings_multiline.txt")
    result = parse_clippings(raw)

    assert len(result.entries) == 1
    text = result.entries[0].text
    assert "\n" in text
    assert "therefore, guard accordingly" in text
    assert "unsuitable to virtue" in text


def test_content_hash_deterministic():
    """Same input produces same content_hash."""
    raw = _read_fixture("my_clippings_sample.txt")
    result1 = parse_clippings(raw)
    result2 = parse_clippings(raw)

    for e1, e2 in zip(result1.entries, result2.entries):
        assert e1.content_hash == e2.content_hash
        assert len(e1.content_hash) == 16


def test_parse_location_and_date():
    """Location and date are parsed correctly."""
    raw = _read_fixture("my_clippings_sample.txt")
    result = parse_clippings(raw)

    first = result.entries[0]
    assert first.loc_start == 100
    assert first.loc_end == 102
    assert first.highlighted_at is not None
    assert first.highlighted_at.year == 2016
    assert first.highlighted_at.month == 3
    assert first.highlighted_at.day == 26


def test_different_books_parsed():
    """Multiple books are parsed into separate entries."""
    raw = _read_fixture("my_clippings_sample.txt")
    result = parse_clippings(raw)
    highlights = filter_highlights(result.entries)

    titles = {e.title for e in highlights}
    assert titles == {"Meditations", "The War of Art"}


def test_parse_spanish_format():
    """Spanish Kindle format: subrayado, posición, página, Añadido el."""
    raw = _read_fixture("clippings_spanish.txt")
    result = parse_clippings(raw)

    assert len(result.entries) == 3

    # Highlight with position only
    h1 = result.entries[0]
    assert h1.title == "Doctor sueño"
    assert h1.author == "Stephen King"
    assert h1.type == "Highlight"
    assert h1.loc_start == 8560
    assert h1.loc_end == 8561
    assert h1.highlighted_at is not None
    assert h1.highlighted_at.year == 2024
    assert h1.highlighted_at.month == 2

    # Highlight with page + position
    h2 = result.entries[1]
    assert h2.page == 469
    assert h2.loc_start == 7187
    assert h2.loc_end == 7188

    # Bookmark
    h3 = result.entries[2]
    assert h3.type == "Bookmark"
    assert h3.text == ""

    # filter_highlights removes bookmark and empty text
    highlights = filter_highlights(result.entries)
    assert len(highlights) == 2
