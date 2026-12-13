"""Read-only live check: `python scripts/live_check.py [base_url]`; exit 0 only if all pass."""

import http.client
import socket
import ssl
import sys
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit

TITLE = "Camden Stroh"
MAX_HOPS = 3
TIMEOUT = 10
MAX_BODY = 1_000_000  # a response over this, or one that does not arrive whole, fails
ERRORS = (OSError, ValueError, http.client.HTTPException)


class CompleteResponse(http.client.HTTPResponse):
    def _read_and_discard_trailer(self):
        # HTTPResponse accepts EOF here. Chunked framing requires the closing CRLF.
        lines = http.client._read_headers(self.fp)
        if lines[-1] != b"\r\n":
            raise http.client.IncompleteRead(b"")


def fetch(url):
    parts = urlsplit(url)
    connect = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
    conn = connect(parts.hostname, timeout=TIMEOUT)
    conn.response_class = CompleteResponse
    try:
        path = parts._replace(scheme="", netloc="", fragment="").geturl() or "/"
        conn.request("GET", path, headers={"User-Agent": "portfolio-live-check"})
        response = conn.getresponse()
        declared = int(response.getheader("Content-Length") or 0)
        body = response.read(MAX_BODY + 1)  # the extra byte shows a body that does not fit
        if len(body) > MAX_BODY or len(body) < declared:  # read(n) returns a short body silently
            raise http.client.IncompleteRead(body, max(declared - len(body), 1))
        return response.status, response.getheader("Location"), body.decode("utf-8", "replace")
    finally:
        conn.close()


class Title(HTMLParser):
    """Text of the first <title> that is a direct child of <head>; nothing else counts."""

    def __init__(self):
        super().__init__()
        self.text, self.open_tags, self.reading = None, [], False
        self.before_head = True
        self.document_head = False

    def handle_starttag(self, tag, attrs):
        if tag == "head":
            self.document_head = self.before_head
        if tag != "html":
            self.before_head = False
        if tag in ("meta", "link", "base"):  # void elements never open a scope
            return
        in_head = [name for name in self.open_tags if name != "html"] == ["head"]
        if tag == "title" and self.document_head and in_head and self.text is None:
            self.text, self.reading = "", True
        self.open_tags.append(tag)

    def handle_endtag(self, tag):
        self.before_head = False
        self.reading = self.reading and tag != "title"
        if tag in self.open_tags:
            while self.open_tags.pop() != tag:
                pass

    def handle_data(self, data):
        if data.strip():
            self.before_head = False
        if self.reading:
            self.text += data


def describe(error, url):
    if isinstance(error, ssl.SSLError):
        why = "TLS certificate not valid"
    elif isinstance(error, socket.gaierror):
        why = "DNS lookup failed (domain not pointed at Pages yet?)"
    else:
        why = "could not check"
    return f"{why} for {url}: {error!r}"


def check_redirect(fetcher, start, apex):
    url, hosts, goal = start, {apex, f"www.{apex}"}, f"https://{apex}/"
    for _ in range(MAX_HOPS + 1):  # the last fetch must be the 200, not another redirect
        status, location, _ = fetcher(url)
        if status not in (301, 302, 303, 307, 308) or not location:
            break
        target = urlsplit(urljoin(url, location))
        port_ok = target.port in (None, 80 if target.scheme == "http" else 443)
        on_site = port_ok and target.scheme in ("http", "https") and target.hostname in hosts
        if not on_site:
            return False, f"{start} redirects off the site (host, scheme or port) to {target.geturl()}"
        url = urlunsplit((target.scheme, target.hostname, target.path or "/", target.query, ""))
    return url == goal and status == 200, f"{start} ends at {url} (status {status}), want 200 at {goal}"


def run_checks(base_url, fetcher=fetch):
    apex = urlsplit(base_url).hostname
    home = f"https://{apex}/"
    try:
        status, _, body = fetcher(home)
    except ERRORS as error:
        results = [(False, describe(error, home))] * 2
    else:
        page = Title()
        page.feed(body)
        title_ok = status == 200 and TITLE in (page.text or "")
        results = [(True, "TLS certificate valid"), (title_ok, f"{home} status {status}, title {page.text!r}")]
    for start in (f"http://{apex}/", f"https://www.{apex}/"):
        try:
            results.append(check_redirect(fetcher, start, apex))
        except ERRORS as error:
            results.append((False, describe(error, start)))
    return results


def main(argv, fetcher=fetch):
    results = run_checks(argv[0] if argv else "https://camdenstroh.com", fetcher)
    print("\n".join(("PASS " if ok else "FAIL ") + line for ok, line in results))
    return 0 if all(ok for ok, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
