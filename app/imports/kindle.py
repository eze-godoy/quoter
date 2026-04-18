"""Kindle My Clippings.txt parser.

Format (Kindle 4, English):
    Title (Author Name)
    - Your Highlight on Location 123-125 | Added on Saturday, March 26, 2016, 02:59 PM

    The quote body goes here on one or multiple lines
    ==========

Blocks are separated by a line of exactly 10 '=' characters.
"""

import hashlib
import re
from dataclasses import dataclass, field
from datetime import datetime

SEPARATOR = "=========="
CLIPPING_LIMIT_SENTINEL = "<You have reached the clipping limit for this item>"

# Metadata line patterns
META_PATTERN = re.compile(
    r"- Your (?P<type>Highlight|Note|Bookmark|Article Clip) "
    r"(?:on )?(?:page (?P<page>\d+) \| )?(?:Location |location |Loc\. )"
    r"(?P<loc_start>\d+)(?:-(?P<loc_end>\d+))?"
    r" \| Added on (?P<date>.+)$",
    re.IGNORECASE,
)

# Fallback: simpler pattern for non-English Kindles or edge cases
META_FALLBACK = re.compile(
    r"- .*?(?:Highlight|Note|Bookmark|Subrayado|Nota|Marcador)"
    r".*?(?:(?:Location|location|Loc\.|posición|posici[oó]n)\s*(?P<loc_start>\d+)(?:-(?P<loc_end>\d+))?)"
    r".*?\| .*?(?P<date>\d.+)$",
    re.IGNORECASE,
)

# Page number extraction (separate from main pattern to avoid optional-group issues)
PAGE_PATTERN = re.compile(r"(?:page|p[aá]gina)\s+(\d+)", re.IGNORECASE)

TITLE_AUTHOR_PATTERN = re.compile(r"^(?P<title>.+?)\s*\((?P<author>[^)]+)\)\s*$")


@dataclass
class ClippingEntry:
    title: str
    author: str
    type: str  # Highlight, Note, Bookmark, Article Clip
    loc_start: int | None = None
    loc_end: int | None = None
    page: int | None = None
    date_str: str | None = None
    highlighted_at: datetime | None = None
    text: str = ""
    content_hash: str = ""


@dataclass
class ParseResult:
    entries: list[ClippingEntry] = field(default_factory=list)
    skipped: int = 0
    errors: int = 0


def parse_clippings(raw: str) -> ParseResult:
    """Parse a My Clippings.txt file into a list of ClippingEntry objects."""
    # Strip BOM
    if raw.startswith("\ufeff"):
        raw = raw[1:]

    blocks = raw.split(SEPARATOR)
    result = ParseResult()

    for block in blocks:
        lines = block.strip().splitlines()
        if len(lines) < 2:
            continue

        # Line 1: Title (Author) — strip BOM that Kindle adds to some blocks
        title_line = lines[0].strip().lstrip("\ufeff")
        title_match = TITLE_AUTHOR_PATTERN.match(title_line)
        if title_match:
            title = title_match.group("title").strip()
            author = title_match.group("author").strip()
        else:
            title = title_line
            author = ""

        # Line 2: metadata
        meta_line = lines[1].strip()
        meta_match = META_PATTERN.match(meta_line)

        clip_type = "Highlight"
        loc_start = None
        loc_end = None
        page = None
        date_str = None

        if meta_match:
            clip_type = meta_match.group("type")
            loc_start = int(meta_match.group("loc_start")) if meta_match.group("loc_start") else None
            loc_end = int(meta_match.group("loc_end")) if meta_match.group("loc_end") else None
            page = int(meta_match.group("page")) if meta_match.group("page") else None
            date_str = meta_match.group("date")
        else:
            fallback = META_FALLBACK.match(meta_line)
            if fallback:
                loc_start = int(fallback.group("loc_start")) if fallback.group("loc_start") else None
                loc_end = int(fallback.group("loc_end")) if fallback.group("loc_end") else None
                date_str = fallback.group("date")
                page_match = PAGE_PATTERN.search(meta_line)
                if page_match:
                    page = int(page_match.group(1))
                # Detect type from meta line
                meta_lower = meta_line.lower()
                if "note" in meta_lower or "nota" in meta_lower:
                    clip_type = "Note"
                elif "bookmark" in meta_lower or "marcador" in meta_lower:
                    clip_type = "Bookmark"
            else:
                result.errors += 1
                continue

        # Lines 3+: body (line 3 is usually blank)
        body_lines = lines[2:]
        # Skip the blank line after metadata
        if body_lines and not body_lines[0].strip():
            body_lines = body_lines[1:]
        text = "\n".join(body_lines).strip()

        # Skip clipping limit sentinel
        if CLIPPING_LIMIT_SENTINEL in text:
            result.skipped += 1
            continue

        # Parse date
        highlighted_at = _parse_kindle_date(date_str) if date_str else None

        content_hash = _make_content_hash(title, author, loc_start, text)

        entry = ClippingEntry(
            title=title,
            author=author,
            type=clip_type,
            loc_start=loc_start,
            loc_end=loc_end,
            page=page,
            date_str=date_str,
            highlighted_at=highlighted_at,
            text=text,
            content_hash=content_hash,
        )
        result.entries.append(entry)

    return result


def dedup_overlapping(entries: list[ClippingEntry]) -> list[ClippingEntry]:
    """Keep only the longest body per (title, author, loc_start) group."""
    groups: dict[tuple, ClippingEntry] = {}
    for entry in entries:
        key = (entry.title.lower(), entry.author.lower(), entry.loc_start)
        existing = groups.get(key)
        if not existing or len(entry.text) > len(existing.text):
            groups[key] = entry
    return list(groups.values())


def filter_highlights(entries: list[ClippingEntry]) -> list[ClippingEntry]:
    """Keep only Highlight entries with non-empty text."""
    return [e for e in entries if e.type == "Highlight" and e.text]


def _make_content_hash(title: str, author: str, loc_start: int | None, text: str) -> str:
    raw = f"{title}|{author}|{loc_start}|{text}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


_MONTH_MAP = {
    "january": 1, "february": 2, "march": 3, "april": 4,
    "may": 5, "june": 6, "july": 7, "august": 8,
    "september": 9, "october": 10, "november": 11, "december": 12,
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4,
    "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
    "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
}

# Matches: "day_of_week, DD de month de YYYY HH:MM:SS" (Spanish 24h)
#      or: "day_of_week, month DD, YYYY, HH:MM AM/PM" (English 12h)
_DATE_RE = re.compile(
    r"(\d{1,2})\s+de\s+(\w+)\s+de\s+(\d{4})\s+(\d{1,2}):(\d{2}):?(\d{2})?"  # Spanish
    r"|(\w+)\s+(\d{1,2}),\s*(\d{4}),?\s+(\d{1,2}):(\d{2}):?(\d{2})?\s*(AM|PM)?",  # English
    re.IGNORECASE,
)


def _parse_kindle_date(date_str: str) -> datetime | None:
    """Best-effort parse of Kindle date strings (English or Spanish)."""
    if not date_str:
        return None
    m = _DATE_RE.search(date_str.strip())
    if not m:
        return None
    try:
        if m.group(1):  # Spanish match
            day = int(m.group(1))
            month = _MONTH_MAP.get(m.group(2).lower())
            year = int(m.group(3))
            hour = int(m.group(4))
            minute = int(m.group(5))
            second = int(m.group(6) or 0)
        else:  # English match
            month_name = m.group(7).lower()
            month = _MONTH_MAP.get(month_name)
            day = int(m.group(8))
            year = int(m.group(9))
            hour = int(m.group(10))
            minute = int(m.group(11))
            second = int(m.group(12) or 0)
            ampm = (m.group(13) or "").upper()
            if ampm == "PM" and hour != 12:
                hour += 12
            elif ampm == "AM" and hour == 12:
                hour = 0
        if month is None:
            return None
        return datetime(year, month, day, hour, minute, second)
    except (ValueError, TypeError):
        return None
