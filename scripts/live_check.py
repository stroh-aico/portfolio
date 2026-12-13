"""Read-only live check: `python scripts/live_check.py [base_url]`; exit 0 only if all pass."""

import http.client
import re
import socket
import ssl
import sys
from urllib.parse import urljoin, urlsplit, urlunsplit

TITLE = "Camden Stroh"
MAX_HOPS, TIMEOUT = 3, 10
ERRORS = (OSError, ValueError, http.client.HTTPException)


def fetch(url):
    parts = urlsplit(url)
    kind = http.client.HTTPSConnection if parts.scheme == "https" else http.client.HTTPConnection
    conn = kind(parts.hostname, timeout=TIMEOUT)
    try:
        target = parts._replace(scheme="", netloc="", fragment="").geturl() or "/"
        conn.request("GET", target, headers={"User-Agent": "portfolio-live-check"})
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
    return f"could not check {url}: {error!r}"


def check_redirect(fetcher, start, apex):
    url, hosts, goal = start, {apex, f"www.{apex}"}, f"https://{apex}/"
    for _ in range(MAX_HOPS + 1):  # the last fetch must be the 200, not another redirect
        status, location, _body = fetcher(url)
        if status not in (301, 302, 303, 307, 308) or not location:
            break
        nxt = urlsplit(urljoin(url, location))
        if nxt.scheme not in ("http", "https") or nxt.hostname not in hosts or nxt.port:
            return False, f"{start} redirects off the site (host, scheme or port) to {nxt.geturl()}"
        url = urlunsplit((nxt.scheme, nxt.hostname, nxt.path or "/", nxt.query, ""))
    return url == goal and status == 200, f"{start} ends at {url} (status {status}), want 200 at {goal}"


def run_checks(base_url, fetcher=fetch):
    apex = urlsplit(base_url).hostname
    home = f"https://{apex}/"
    try:
        status, _location, body = fetcher(home)
    except ERRORS as error:
        results = [(False, describe(error, home))] * 2
    else:
        page = re.sub(r"<!--.*?-->", "", body, flags=re.S)
        title = re.search(r"<title(?:\s[^>]*)?>(.*?)</title>", page, re.S | re.I)
        text = title.group(1) if title else ""
        results = [
            (True, f"TLS certificate valid for {apex}"),
            (status == 200 and TITLE in text, f"{home} status {status}, title {text!r}"),
        ]
    for start in (f"http://{apex}/", f"https://www.{apex}/"):
        try:
            results.append(check_redirect(fetcher, start, apex))
        except ERRORS as error:
            results.append((False, describe(error, start)))
    return results


def main(argv, fetcher=fetch):
    results = run_checks(argv[0] if argv else "https://camdenstroh.com", fetcher)
    for ok, line in results:
        print(("PASS " if ok else "FAIL ") + line)
    return 0 if all(ok for ok, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
