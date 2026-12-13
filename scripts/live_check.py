"""Read-only live check: `python scripts/live_check.py [base_url]`; exit 0 only if all pass."""

import http.client, socket, ssl, sys  # noqa: E401
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit, urlunsplit

TITLE = "Camden Stroh"
MAX_HOPS, TIMEOUT = 3, 10
ERRORS = (OSError, ValueError, http.client.HTTPException)


def fetch(url):
    parts = urlsplit(url)
    conn = (http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection)(parts.hostname, timeout=TIMEOUT)
    try:
        conn.request("GET", parts._replace(scheme="", netloc="", fragment="").geturl() or "/", headers={"User-Agent": "portfolio-live-check"})
        response = conn.getresponse()
        body, size = response.read(10**6), int(response.getheader("Content-Length") or 0)
        if len(body) < min(size, 10**6):  # read(n) returns a short body silently
            raise http.client.IncompleteRead(body, size - len(body))
        return response.status, response.getheader("Location"), body.decode("utf-8", "replace")
    finally:
        conn.close()


class Title(HTMLParser):  # first <title> before <body>; not in template, svg, script or attributes
    text, skip, open = "", 0, False

    def handle_starttag(self, tag, attrs):
        self.skip += tag in ("template", "svg", "body")
        self.open = tag == "title" and not (self.skip or self.text)

    def handle_endtag(self, tag):
        self.skip -= tag in ("template", "svg") and self.skip > 0
        self.open = False

    def handle_data(self, data):
        self.text += data * self.open


def describe(error, url):
    dns = "DNS lookup failed (domain not pointed at Pages yet?)"
    why = "TLS certificate not valid" if isinstance(error, ssl.SSLError) else dns if isinstance(error, socket.gaierror) else "could not check"
    return f"{why} for {url}: {error!r}"


def check_redirect(fetcher, start, apex):
    url, hosts, goal = start, {apex, f"www.{apex}"}, f"https://{apex}/"
    for _ in range(MAX_HOPS + 1):  # the last fetch must be the 200, not another redirect
        status, location, _ = fetcher(url)
        if status not in (301, 302, 303, 307, 308) or not location:
            break
        nxt = urlsplit(urljoin(url, location))
        if nxt.scheme not in ("http", "https") or nxt.hostname not in hosts or nxt.port not in (None, 80 if nxt.scheme == "http" else 443):
            return False, f"{start} redirects off the site (host, scheme or port) to {nxt.geturl()}"
        url = urlunsplit((nxt.scheme, nxt.hostname, nxt.path or "/", nxt.query, ""))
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
        results = [(True, f"TLS certificate valid for {apex}"), (status == 200 and TITLE in page.text, f"{home} status {status}, title {page.text!r}")]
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
