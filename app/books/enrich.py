import logging
from dataclasses import dataclass

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

OPENLIBRARY_TIMEOUT = 10.0
GOOGLE_BOOKS_TIMEOUT = 10.0
USER_AGENT = f"Quoter/0.1 ({settings.admin_email})"


@dataclass
class BookMeta:
    title: str | None = None
    subtitle: str | None = None
    author: str | None = None
    isbn13: str | None = None
    isbn10: str | None = None
    published_year: int | None = None
    language: str | None = None
    page_count: int | None = None
    cover_url: str | None = None
    description: str | None = None
    open_library_id: str | None = None
    google_books_id: str | None = None


async def from_openlibrary(isbn: str, client: httpx.AsyncClient) -> BookMeta | None:
    """Fetch book metadata from Open Library by ISBN."""
    try:
        resp = await client.get(
            f"https://openlibrary.org/isbn/{isbn}.json",
            headers={"User-Agent": USER_AGENT},
            timeout=OPENLIBRARY_TIMEOUT,
            follow_redirects=True,
        )
        if resp.status_code != 200:
            return None
        data = resp.json()

        # Resolve author name from author key
        author = None
        author_keys = data.get("authors", [])
        if author_keys:
            author = await _resolve_ol_author(author_keys[0]["key"], client)
        # If by_statement exists and no author resolved, use that
        if not author:
            by = data.get("by_statement", "")
            if by:
                author = by.split(";")[0].strip().removeprefix("by ").strip()

        # Resolve description from works endpoint
        description = None
        works = data.get("works", [])
        if works:
            description = await _resolve_ol_description(works[0]["key"], client)

        # Parse year from publish_date
        published_year = _parse_year(data.get("publish_date", ""))

        # Cover URL
        cover_url = None
        covers = data.get("covers", [])
        if covers:
            cover_url = f"https://covers.openlibrary.org/b/id/{covers[0]}-L.jpg"
        elif isbn:
            # Fallback: ISBN-based URL — verify it actually exists
            fallback = f"https://covers.openlibrary.org/b/isbn/{isbn}-L.jpg?default=false"
            try:
                head = await client.head(fallback, timeout=5.0, follow_redirects=True)
                if head.status_code == 200:
                    cover_url = fallback
            except Exception:
                pass

        # ISBN fields
        isbn_10_list = data.get("isbn_10", [])
        isbn_13_list = data.get("isbn_13", [])

        ol_key = data.get("key", "")
        ol_id = ol_key.split("/")[-1] if ol_key else None

        return BookMeta(
            title=data.get("title"),
            subtitle=data.get("subtitle"),
            author=author,
            isbn13=isbn_13_list[0] if isbn_13_list else (isbn if len(isbn) == 13 else None),
            isbn10=isbn_10_list[0] if isbn_10_list else (isbn if len(isbn) == 10 else None),
            published_year=published_year,
            language=_resolve_ol_language(data),
            page_count=data.get("number_of_pages"),
            cover_url=cover_url,
            description=description,
            open_library_id=ol_id,
        )
    except Exception:
        logger.warning("Open Library lookup failed for ISBN %s", isbn, exc_info=True)
        return None


async def _resolve_ol_author(author_key: str, client: httpx.AsyncClient) -> str | None:
    try:
        resp = await client.get(
            f"https://openlibrary.org{author_key}.json",
            headers={"User-Agent": USER_AGENT},
            timeout=OPENLIBRARY_TIMEOUT,
            follow_redirects=True,
        )
        if resp.status_code == 200:
            data = resp.json()
            return data.get("name") or data.get("personal_name")
    except Exception:
        logger.debug("Failed to resolve OL author %s", author_key)
    return None


async def _resolve_ol_description(work_key: str, client: httpx.AsyncClient) -> str | None:
    try:
        resp = await client.get(
            f"https://openlibrary.org{work_key}.json",
            headers={"User-Agent": USER_AGENT},
            timeout=OPENLIBRARY_TIMEOUT,
            follow_redirects=True,
        )
        if resp.status_code == 200:
            data = resp.json()
            desc = data.get("description", "")
            if isinstance(desc, dict):
                desc = desc.get("value", "")
            return desc if desc else None
    except Exception:
        logger.debug("Failed to resolve OL description for %s", work_key)
    return None


def _resolve_ol_language(data: dict) -> str | None:
    langs = data.get("languages", [])
    if langs:
        key = langs[0].get("key", "")
        # "/languages/eng" -> "eng" -> map to 2-letter
        code = key.split("/")[-1]
        lang_map = {"eng": "en", "spa": "es", "fre": "fr", "ger": "de", "por": "pt", "ita": "it"}
        return lang_map.get(code, code)
    return None


def _parse_year(date_str: str) -> int | None:
    if not date_str:
        return None
    # Try to extract a 4-digit year from various formats
    import re

    match = re.search(r"\b(\d{4})\b", date_str)
    return int(match.group(1)) if match else None


async def from_google_books(isbn: str, client: httpx.AsyncClient) -> BookMeta | None:
    """Fetch book metadata from Google Books by ISBN."""
    try:
        params = {"q": f"isbn:{isbn}"}
        if settings.google_books_api_key:
            params["key"] = settings.google_books_api_key

        resp = await client.get(
            "https://www.googleapis.com/books/v1/volumes",
            params=params,
            timeout=GOOGLE_BOOKS_TIMEOUT,
        )
        if resp.status_code != 200:
            return None
        data = resp.json()
        if data.get("totalItems", 0) == 0:
            return None

        vol = data["items"][0]["volumeInfo"]
        google_id = data["items"][0].get("id")

        # Cover URL: prefer larger, strip curl effect
        cover_url = None
        image_links = vol.get("imageLinks", {})
        for size in ("large", "medium", "small", "thumbnail"):
            if size in image_links:
                cover_url = image_links[size].replace("&edge=curl", "").replace("zoom=1", "zoom=0")
                break

        # Parse year
        published_year = _parse_year(vol.get("publishedDate", ""))

        # ISBN from identifiers
        isbn13 = isbn10 = None
        for ident in vol.get("industryIdentifiers", []):
            if ident["type"] == "ISBN_13":
                isbn13 = ident["identifier"]
            elif ident["type"] == "ISBN_10":
                isbn10 = ident["identifier"]

        authors = vol.get("authors", [])

        return BookMeta(
            title=vol.get("title"),
            subtitle=vol.get("subtitle"),
            author=authors[0] if authors else None,
            isbn13=isbn13 or (isbn if len(isbn) == 13 else None),
            isbn10=isbn10 or (isbn if len(isbn) == 10 else None),
            published_year=published_year,
            language=vol.get("language"),
            page_count=vol.get("pageCount"),
            cover_url=cover_url,
            description=vol.get("description"),
            google_books_id=google_id,
        )
    except Exception:
        logger.warning("Google Books lookup failed for ISBN %s", isbn, exc_info=True)
        return None


def _merge(primary: BookMeta | None, secondary: BookMeta | None) -> BookMeta | None:
    """Merge two BookMeta objects, preferring primary for non-None fields."""
    if not primary and not secondary:
        return None
    if not primary:
        return secondary
    if not secondary:
        return primary

    merged = BookMeta()
    for field in merged.__dataclass_fields__:
        val = getattr(primary, field)
        if val is None:
            val = getattr(secondary, field)
        setattr(merged, field, val)
    return merged


async def from_openlibrary_search(
    title: str, author: str, client: httpx.AsyncClient
) -> BookMeta | None:
    """Search Open Library by title+author, fetch edition details for the best match."""
    try:
        resp = await client.get(
            "https://openlibrary.org/search.json",
            params={"title": title, "author": author, "limit": 1},
            headers={"User-Agent": USER_AGENT},
            timeout=OPENLIBRARY_TIMEOUT,
        )
        if resp.status_code != 200:
            return None
        data = resp.json()
        docs = data.get("docs", [])
        if not docs:
            return None

        doc = docs[0]
        work_key = doc.get("key", "")  # e.g. "/works/OL123W"

        # Cover from cover_i (search result field)
        cover_url = None
        cover_i = doc.get("cover_i")
        if cover_i:
            cover_url = f"https://covers.openlibrary.org/b/id/{cover_i}-L.jpg"

        # Description from work endpoint
        description = None
        if work_key:
            description = await _resolve_ol_description(work_key, client)

        # ISBNs from search result
        isbn_list = doc.get("isbn", [])
        isbn13 = next((i for i in isbn_list if len(i) == 13), None)
        isbn10 = next((i for i in isbn_list if len(i) == 10), None)

        # Published year
        published_year = doc.get("first_publish_year")

        # Language
        languages = doc.get("language", [])
        lang_map = {"eng": "en", "spa": "es", "fre": "fr", "ger": "de", "por": "pt", "ita": "it"}
        language = lang_map.get(languages[0], languages[0]) if languages else None

        # Author
        authors = doc.get("author_name", [])

        # OL edition key
        edition_keys = doc.get("edition_key", [])
        ol_id = edition_keys[0] if edition_keys else None

        return BookMeta(
            title=doc.get("title"),
            subtitle=doc.get("subtitle"),
            author=authors[0] if authors else None,
            isbn13=isbn13,
            isbn10=isbn10,
            published_year=published_year,
            language=language,
            page_count=doc.get("number_of_pages_median"),
            cover_url=cover_url,
            description=description,
            open_library_id=ol_id,
        )
    except Exception:
        logger.warning("Open Library search failed for '%s' by '%s'", title, author, exc_info=True)
        return None


async def from_google_books_search(
    title: str, author: str, client: httpx.AsyncClient
) -> BookMeta | None:
    """Search Google Books by title+author, return metadata from the first result."""
    try:
        params: dict[str, str] = {"q": f"intitle:{title}+inauthor:{author}"}
        if settings.google_books_api_key:
            params["key"] = settings.google_books_api_key

        resp = await client.get(
            "https://www.googleapis.com/books/v1/volumes",
            params=params,
            timeout=GOOGLE_BOOKS_TIMEOUT,
        )
        if resp.status_code != 200:
            return None
        data = resp.json()
        if data.get("totalItems", 0) == 0:
            return None

        vol = data["items"][0]["volumeInfo"]
        google_id = data["items"][0].get("id")

        cover_url = None
        image_links = vol.get("imageLinks", {})
        for size in ("large", "medium", "small", "thumbnail"):
            if size in image_links:
                cover_url = image_links[size].replace("&edge=curl", "").replace("zoom=1", "zoom=0")
                break

        published_year = _parse_year(vol.get("publishedDate", ""))

        isbn13 = isbn10 = None
        for ident in vol.get("industryIdentifiers", []):
            if ident["type"] == "ISBN_13":
                isbn13 = ident["identifier"]
            elif ident["type"] == "ISBN_10":
                isbn10 = ident["identifier"]

        authors = vol.get("authors", [])

        return BookMeta(
            title=vol.get("title"),
            subtitle=vol.get("subtitle"),
            author=authors[0] if authors else None,
            isbn13=isbn13,
            isbn10=isbn10,
            published_year=published_year,
            language=vol.get("language"),
            page_count=vol.get("pageCount"),
            cover_url=cover_url,
            description=vol.get("description"),
            google_books_id=google_id,
        )
    except Exception:
        logger.warning("Google Books search failed for '%s' by '%s'", title, author, exc_info=True)
        return None


async def enrich_book(isbn: str) -> BookMeta | None:
    """Look up a book by ISBN using Open Library (primary) + Google Books (fallback).

    Returns merged metadata, or None if both fail.
    """
    async with httpx.AsyncClient() as client:
        ol_result = await from_openlibrary(isbn, client)
        gb_result = await from_google_books(isbn, client)
    return _merge(ol_result, gb_result)


async def enrich_by_title_author(title: str, author: str) -> BookMeta | None:
    """Look up a book by title+author using Open Library + Google Books.

    Returns merged metadata, or None if both fail.
    """
    async with httpx.AsyncClient() as client:
        ol_result = await from_openlibrary_search(title, author, client)
        gb_result = await from_google_books_search(title, author, client)
    return _merge(ol_result, gb_result)
