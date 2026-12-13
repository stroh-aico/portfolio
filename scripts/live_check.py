"""Read-only live check: `python scripts/live_check.py [base_url]`; exit 0 only if all pass."""

import http.client
import re
import socket
import ssl
import sys
from urllib.parse import urljoin, urlsplit

DEFAULT_URL = "https://camdenstroh.com"
TITLE = "Camden Stroh"
MAX_HOPS, TIMEOUT = 3, 10


def fetch(url):
    """One GET, no redirects followed: (status, location, body). Raises OSError."""
    parts = urlsplit(url)
    kind = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
    conn = kind(parts.hostname, timeout=TIMEOUT)
    try:
        conn.request("GET", parts.path or "/", headers={"User-Agent": "portfolio-live-check"})
        response = conn.getresponse()
        body = response.read(1_000_000).decode("utf-8", "replace")
        return response.status, response.getheader("Location"), body
    finally:
        conn.close()


def describe(error, url):
    if isinstance(error, ssl.SSLError):
        return f"TLS certificate not valid for {url}: {error}"
    if isinstance(error, socket.gaierror):
        return f"DNS lookup failed for {urlsplit(url).hostname} (domain not pointed at Pages yet?)"
    return f"could not connect to {url}: {error}"


def check_redirect(fetcher, start, apex):
    url, allowed = start, {apex, f"www.{apex}"}
    for _ in range(MAX_HOPS):
        status, location, _body = fetcher(url)
        if status not in (301, 302, 303, 307, 308) or not location:
            return False, f"{start} answered {status}, expected a redirect to https://{apex}/"
        url = urljoin(url, location)
        parts = urlsplit(url)
        if parts.hostname not in allowed or parts.port:
            return False, f"{start} redirects off the site to {url}"
        if (parts.scheme, parts.hostname, parts.path or "/") == ("https", apex, "/"):
            return True, f"{start} redirects to https://{apex}/"
    return False, f"{start} needs more than {MAX_HOPS} redirects"


def run_checks(base_url, fetcher=fetch):
    apex = urlsplit(base_url).hostname
    home = f"https://{apex}/"
    try:
        status, _location, body = fetcher(home)
    except OSError as error:
        failure = (False, describe(error, home))
        results = [failure, failure]
    else:
        found = re.search(rf"<title[^>]*>[^<]*{TITLE}", body, re.I) is not None
        results = [
            (True, f"TLS certificate valid for {apex}"),
            (status == 200 and found, f"{home} status {status}, title {'found' if found else 'missing'}"),
        ]
    for start in (f"http://{apex}/", f"https://www.{apex}/"):
        try:
            results.append(check_redirect(fetcher, start, apex))
        except (OSError, ValueError) as error:
            results.append((False, describe(error, start)))
    return results


def main(argv, fetcher=fetch):
    results = run_checks(argv[0] if argv else DEFAULT_URL, fetcher)
    for ok, line in results:
        print(("PASS " if ok else "FAIL ") + line)
    return 0 if all(ok for ok, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
