"""Live link check: `python scripts/check_live_links.py [base_url]`; exit 0 only if every link works.

Crawls same-origin HTML pages reachable from `/`; external destinations are fetched once, never crawled.
"""

import sys
from collections import deque
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import live_check  # noqa: E402  (reuse PR #20's fetch as shipped)

REDIRECTS = (301, 302, 303, 307, 308)


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        href = dict(attrs).get("href")
        if tag == "a" and href:
            self.hrefs.append(href)


def is_html_path(path):
    last = path.rsplit("/", 1)[-1]
    return "." not in last or last.endswith((".html", ".htm"))


def legacy_fetch(url):
    status, location, body = live_check.fetch(url)
    return status, location, "text/html", body


class RedirectError(Exception):
    pass


def get(fetcher, url):
    """Fetch url, following up to MAX_HOPS redirects; return (status, body) of a real response."""
    for _ in range(live_check.MAX_HOPS + 1):
        status, location, _, body = fetcher(url)
        if status not in REDIRECTS:
            return status, body
        if not location:
            raise RedirectError(f"status {status} redirect without a Location header")
        url = urljoin(url, location)
        if urlsplit(url).scheme not in ("http", "https"):
            raise RedirectError(f"redirect to a non-HTTP(S) target {url}")
    raise RedirectError(f"more than {live_check.MAX_HOPS} redirects, last to {url}")


def run_checks(base_url, fetcher=legacy_fetch):
    origin = urlsplit(base_url)
    home = f"{origin.scheme}://{origin.netloc}/"
    queue, seen, failures = deque([home]), {home}, []

    def fetch_ok(url, source=None):
        """Return the body of a good response; otherwise record the failure and return None."""
        where = f" (linked from {source})" if source else ""
        try:
            status, body = get(fetcher, url)
        except (*live_check.ERRORS, RedirectError) as error:
            failures.append(f"{url}{where} could not be fetched: {error!r}")
            return None
        if (status >= 400) if source else (status != 200):  # a page must be 200; a link just not an error
            failures.append(f"{url}{where} returned status {status}")
            return None
        return body

    while queue:
        page = queue.popleft()
        body = fetch_ok(page)
        if body is None:
            continue
        parser = Links()
        parser.feed(body)
        for href in parser.hrefs:
            url = urldefrag(urljoin(page, href))[0]
            parts = urlsplit(url)
            if parts.scheme not in ("http", "https") or url in seen:
                continue
            seen.add(url)
            if parts.netloc == origin.netloc and is_html_path(parts.path):
                queue.append(url)
            else:
                fetch_ok(url, page)
    return failures


def main(argv, fetcher=legacy_fetch):
    failures = run_checks(argv[0] if argv else "https://camdenstroh.com", fetcher)
    print("\n".join(f"FAIL {line}" for line in failures) or "PASS all live links work")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
