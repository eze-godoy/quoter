#!/usr/bin/env python3
"""Build a fortune-compatible quote cache from the Quoter API.

Usage:
    build_quotes.py --url https://quoter.example.com --email user@example.com --password secret
    build_quotes.py --cookie "quoter_auth=eyJ..."  # if you already have a session cookie

Output is written to ~/.local/share/quoter/quotes (+ .dat if strfile available).
No external dependencies — uses only the Python standard library.
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlencode, urljoin
from urllib.request import Request, urlopen

OUT_DIR = Path.home() / ".local" / "share" / "quoter"


def _login(base_url: str, email: str, password: str) -> str | None:
    """Login and return the auth cookie value, or None on failure."""
    login_url = urljoin(base_url, "/auth/jwt/login")
    login_data = urlencode({"username": email, "password": password}).encode()
    req = Request(login_url, data=login_data,
                  headers={"Content-Type": "application/x-www-form-urlencoded"})

    try:
        resp = urlopen(req)
        headers = resp.headers
    except Exception as e:
        if hasattr(e, "code") and e.code == 204:
            # 204 No Content is the success response — extract cookie from headers
            headers = e.headers
        else:
            print(f"Login failed: {e}", file=sys.stderr)
            return None

    # Extract quoter_auth cookie from Set-Cookie header
    for header_val in headers.get_all("Set-Cookie") or []:
        if header_val.startswith("quoter_auth="):
            return header_val.split("=", 1)[1].split(";")[0]

    print("Login succeeded but no auth cookie received", file=sys.stderr)
    return None


def fetch_fortune(base_url: str, cookie: str | None = None,
                  email: str | None = None, password: str | None = None,
                  min_length: int = 40, max_length: int = 600) -> str | None:
    """Fetch fortune-formatted quotes from the Quoter API."""
    if not cookie:
        if email and password:
            cookie = _login(base_url, email, password)
            if not cookie:
                return None
        else:
            print("Provide --cookie or both --email and --password", file=sys.stderr)
            return None

    params = urlencode({"min_length": min_length, "max_length": max_length})
    fortune_url = urljoin(base_url, f"/api/quotes/fortune?{params}")
    req = Request(fortune_url, headers={"Cookie": f"quoter_auth={cookie}"})

    try:
        resp = urlopen(req)
    except Exception as e:
        if hasattr(e, "code") and e.code == 404:
            print("No quotes found matching the length filter", file=sys.stderr)
            return None
        print(f"API error: {e}", file=sys.stderr)
        return None

    return resp.read().decode("utf-8")


def write_fortune(content: str, out_dir: Path, verbose: bool = False) -> int:
    """Write fortune file atomically and generate strfile index if available."""
    quote_count = content.count("\n%\n") + 1

    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "quotes"

    # Atomic write: temp file then rename
    fd, tmp_path = tempfile.mkstemp(dir=out_dir, prefix=".quotes-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
        os.replace(tmp_path, out_file)
    except Exception:
        os.unlink(tmp_path)
        raise

    if verbose:
        print(f"Wrote {quote_count} quotes to {out_file}")

    # Generate .dat index for O(1) random access if strfile is available
    strfile = shutil.which("strfile")
    if strfile:
        subprocess.run([strfile, "-s", str(out_file)], capture_output=True)
        if verbose:
            print(f"Generated {out_file}.dat index")
    elif verbose:
        print("strfile not found, skipping .dat generation (install fortune for faster random)")

    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Build fortune quote cache from Quoter API")
    parser.add_argument("--url", required=True, help="Quoter base URL (e.g. http://localhost:8000)")
    parser.add_argument("--email", help="Login email")
    parser.add_argument("--password", help="Login password")
    parser.add_argument("--cookie", help="quoter_auth cookie value (alternative to email/password)")
    parser.add_argument("--min-length", type=int, default=40, help="Minimum quote length (default: 40)")
    parser.add_argument("--max-length", type=int, default=600, help="Maximum quote length (default: 600)")
    parser.add_argument("-o", "--output-dir", type=Path, default=OUT_DIR,
                        help=f"Output directory (default: {OUT_DIR})")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()

    content = fetch_fortune(
        args.url, cookie=args.cookie, email=args.email, password=args.password,
        min_length=args.min_length, max_length=args.max_length,
    )
    if not content:
        return 1

    return write_fortune(content, args.output_dir, verbose=args.verbose)


if __name__ == "__main__":
    sys.exit(main())
