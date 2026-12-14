"""Live link check: `python scripts/check_live_links.py [base_url]`; exit 0 only if every link works.

Crawls same-origin HTML pages reachable from `/`; external destinations are fetched once, never crawled.
"""

import functools
import http.client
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


def is_html(content_type):
    return (content_type or "").split(";")[0].strip().lower() in ("text/html", "application/xhtml+xml")


def fetch(url, crawl_origin=None):
    """GET url once; return (status, Location, content type, body). Only HTML of the crawl origin is read."""
    parts = urlsplit(url)
    connect = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
    conn = connect(parts.hostname, parts.port, timeout=live_check.TIMEOUT)
    conn.response_class = live_check.CompleteResponse  # chunked bodies must end with their closing CRLF
    try:
        path = parts._replace(scheme="", netloc="", fragment="").geturl() or "/"
        conn.request("GET", path, headers={"User-Agent": "portfolio-live-check"})
        response = conn.getresponse()
        content_type = response.getheader("Content-Type") or ""
        body = ""
        if is_html(content_type) and response.status == 200 and crawl_origin in (None, origin_of(url)):
            raw = response.read(live_check.MAX_BODY + 1)
            declared = int(response.getheader("Content-Length") or 0)
            if len(raw) > live_check.MAX_BODY or len(raw) < declared:  # read(n) may return a short body silently
                raise http.client.IncompleteRead(raw, max(declared - len(raw), 1))
            body = raw.decode("utf-8", "replace")
        return response.status, response.getheader("Location"), content_type, body
    finally:
        conn.close()


class RedirectError(Exception):
    pass


def get(fetcher, url):
    """Follow up to MAX_HOPS redirects; return (final url, status, content type, body)."""
    for _ in range(live_check.MAX_HOPS + 1):
        status, location, ctype, body = fetcher(url)
        if status not in REDIRECTS:
            return url, status, ctype, body
        if not location:
            raise RedirectError(f"status {status} redirect without a Location header")
        url = urljoin(url, location)
        if urlsplit(url).scheme not in ("http", "https"):
            raise RedirectError(f"redirect to a non-HTTP(S) target {url}")
    raise RedirectError(f"more than {live_check.MAX_HOPS} redirects, last to {url}")


def origin_of(url):
    parts = urlsplit(url)
    return parts.scheme, parts.hostname, parts.port or (443 if parts.scheme == "https" else 80)


def run_checks(base_url, fetcher=None):
    origin = origin_of(base_url)
    fetcher = fetcher or functools.partial(fetch, crawl_origin=origin)
    home = f"{origin[0]}://{urlsplit(base_url).netloc}/"
    queue, seen, failures = deque([(home, None)]), {home}, []

    def fetch_ok(url, source=None):
        """Return (final url, content type, body) of a good response; else record the failure, return None."""
        where = f" (linked from {source})" if source else ""
        try:
            final, status, ctype, body = get(fetcher, url)
        except (*live_check.ERRORS, RedirectError) as error:
            failures.append(f"{url}{where} could not be fetched: {error!r}")
            return None
        if (status >= 400) if source else (status != 200):  # a page must be 200; a link just not an error
            failures.append(f"{url}{where} returned status {status}")
            return None
        return final, ctype, body

    while queue:
        page, source = queue.popleft()
        fetched = fetch_ok(page, source)
        if fetched is None or origin_of(fetched[0]) != origin or not is_html(fetched[1]):
            continue  # a redirect off the origin, or a non-HTML response, is checked, never parsed
        final, _, body = fetched
        parser = Links()
        parser.feed(body)
        for href in parser.hrefs:
            try:
                url = urldefrag(urljoin(final, href))[0]
                scheme, same_origin = urlsplit(url).scheme, origin_of(url) == origin
            except ValueError as error:
                failures.append(f"{href!r} (linked from {page}) is not a valid URL: {error}")
                continue
            if scheme not in ("http", "https") or url in seen:
                continue
            seen.add(url)
            if same_origin:
                queue.append((url, page))
            else:
                landed = fetch_ok(url, page)
                back = landed and urldefrag(landed[0])[0]
                if back and origin_of(back) == origin and is_html(landed[1]) and back not in seen:
                    seen.add(back)  # an external link that lands back on the site: crawl where it landed
                    queue.append((back, page))
    return failures


def main(argv, fetcher=None):
    failures = run_checks(argv[0] if argv else "https://camdenstroh.com", fetcher)
    print("\n".join(f"FAIL {line}" for line in failures) or "PASS all live links work")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
