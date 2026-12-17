import http.client
import importlib.util
import io
import unittest
from unittest import mock
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_live_links.py"
BASE = "https://camdenstroh.com"


def load():
    assert SCRIPT.is_file(), f"{SCRIPT} does not exist yet"
    spec = importlib.util.spec_from_file_location("check_live_links", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def page(*links):
    return (200, None, "text/html", "<html><body>" + "".join(f'<a href="{link}">x</a>' for link in links) + "</body></html>")


def fake(routes, calls):
    def fetch(url):
        calls.append(url)
        answer = routes.get(url, (404, None, "text/html", "Not found"))
        if isinstance(answer, Exception):
            raise answer
        return answer

    return fetch


class FakeResponse:
    def __init__(self, status, headers, body=b""):
        self.status, self.headers, self.body = status, headers, body
        self.reads = []

    def getheader(self, name, default=None):
        return self.headers.get(name, default)

    def read(self, amount=None):
        self.reads.append(amount)
        if self.status == 200 and not self.getheader("Content-Type", "").startswith("text/html"):
            raise AssertionError("a non-HTML body must not be downloaded")
        return self.body[:amount]


def fake_connection(response, made):
    class Connection:
        def __init__(self, host, port=None, timeout=None):
            made.append((host, port))

        def request(self, method, path, headers=None):
            made.append((method, path))

        def getresponse(self):
            return response

        def close(self):
            pass

    return Connection


class RawSocket:
    def __init__(self, raw):
        self.raw = raw

    def makefile(self, mode="rb", *args, **kwargs):
        return io.BytesIO(self.raw)


def routed_connection(responses):
    """Connections whose response is picked by (host, path); a raw bytes answer goes through response_class."""

    class Connection:
        response_class = http.client.HTTPResponse

        def __init__(self, host, port=None, timeout=None):
            self.host = host

        def request(self, method, path, headers=None):
            self.path = path

        def getresponse(self):
            answer = responses[(self.host, self.path)]
            if isinstance(answer, bytes):
                answer = self.response_class(RawSocket(answer))
                answer.begin()
            return answer

        def close(self):
            pass

    return Connection


class FetchTests(unittest.TestCase):
    def setUp(self):
        self.tool = load()
        self.made = []

    def fetch(self, url, response):
        connection = fake_connection(response, self.made)
        with mock.patch.object(http.client, "HTTPSConnection", connection), \
                mock.patch.object(http.client, "HTTPConnection", connection):
            return self.tool.fetch(url)

    def test_the_url_port_is_used(self):
        self.fetch("https://outside.example:8443/file?q=1", FakeResponse(200, {"Content-Type": "text/html"}, b"hi"))
        self.assertEqual(self.made[0], ("outside.example", 8443))
        self.assertEqual(self.made[1], ("GET", "/file?q=1"))

    def test_a_large_pdf_is_healthy_and_its_body_is_not_downloaded(self):
        response = FakeResponse(200, {"Content-Type": "application/pdf", "Content-Length": "1000001"})
        status, location, ctype, body = self.fetch("https://outside.example/a.pdf", response)
        self.assertEqual((status, ctype, body), (200, "application/pdf", ""))

    def test_a_short_html_body_is_an_error(self):
        response = FakeResponse(200, {"Content-Type": "text/html", "Content-Length": "9"}, b"<a>")
        with self.assertRaises(http.client.IncompleteRead):
            self.fetch("https://outside.example/", response)

    def test_a_chunked_html_body_without_its_closing_crlf_is_an_error(self):
        raw = b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\nTransfer-Encoding: chunked\r\n\r\n3\r\n<a>\r\n0\r\n"
        connection = routed_connection({("outside.example", "/"): raw})
        with mock.patch.object(http.client, "HTTPSConnection", connection):
            with self.assertRaises(http.client.IncompleteRead):
                self.tool.fetch("https://outside.example/")

    def test_an_html_body_is_returned_as_text(self):
        response = FakeResponse(200, {"Content-Type": "text/html; charset=utf-8"}, b"<a>")
        self.assertEqual(self.fetch("https://outside.example/", response)[3], "<a>")


class LiveLinkTests(unittest.TestCase):
    def setUp(self):
        self.tool = load()
        self.calls = []

    def run_links(self, routes):
        return self.tool.run_checks(BASE, fake(routes, self.calls))

    def test_local_cloudflare_links_are_never_fetched_even_after_redirect(self):
        routes = {
            f"{BASE}/": page("/cdn-cgi/l/email-protection#abc", "/go"),
            f"{BASE}/go": (302, "/cdn-cgi/other?q=1", "", ""),
        }
        self.assertEqual(self.run_links(routes), [])
        self.assertEqual(self.calls, [f"{BASE}/", f"{BASE}/go"])

    def test_only_the_local_cloudflare_prefix_is_exempt(self):
        links = ["https://outside.example/cdn-cgi/x", f"{BASE}:8443/cdn-cgi/x",
                 f"{BASE}/nested/cdn-cgi/x", f"{BASE}/cdn-cgi"]
        failures = self.run_links({f"{BASE}/": page(*links)})
        self.assertEqual(self.calls[1:], links)
        self.assertEqual(len(failures), len(links))
        for url, failure in zip(links, failures):
            self.assertIn(url, failure)
            self.assertIn("404", failure)

    def test_linkedin_999_is_accepted_at_the_final_host(self):
        apex = "https://linkedin.com/in/example"
        www = "https://www.linkedin.com/in/example"
        landing = "https://uk.linkedin.com/in/example"
        blocked = (999, None, "text/html", "")
        routes = {
            f"{BASE}/": page(apex, www, "/go"),
            apex: blocked,
            www: blocked,
            f"{BASE}/go": (301, "/next", "", ""),
            f"{BASE}/next": (302, landing, "", ""),
            landing: blocked,
        }
        self.assertEqual(self.run_links(routes), [])
        self.assertEqual(self.calls, list(routes))

    def test_other_hosts_and_real_linkedin_errors_still_fail(self):
        for host, status in (("notlinkedin.com", 999), ("linkedin.com.example", 999),
                             ("linkedin.com", 404), ("www.linkedin.com", 503)):
            with self.subTest(host=host, status=status):
                url = f"https://{host}/profile"
                failures = self.run_links({f"{BASE}/": page(url), url: (status, None, "", "")})
                self.assertEqual(len(failures), 1)
                self.assertIn(url, failures[0])
                self.assertIn(str(status), failures[0])

    def test_linkedin_exception_needs_both_a_link_and_a_linkedin_destination(self):
        profile = "https://linkedin.com/profile"
        outside = "https://outside.example/"
        routes = {
            f"{BASE}/": page(profile),
            profile: (302, outside, "", ""),
            outside: (999, None, "", ""),
        }
        failures = self.run_links(routes)
        self.assertEqual(len(failures), 1)
        self.assertIn(profile, failures[0])
        self.assertIn("999", failures[0])
        routes[f"{BASE}/"] = (302, profile, "", "")
        routes[profile] = (999, None, "", "")
        failures = self.run_links(routes)
        self.assertEqual(len(failures), 1)
        self.assertIn(f"{BASE}/", failures[0])
        self.assertIn("999", failures[0])


    def test_healthy_site_passes_and_external_pages_are_not_crawled(self):
        routes = {
            f"{BASE}/": page("/about/", "https://other.example/x", "mailto:a@b.c", "#top", "/about/#team"),
            f"{BASE}/about/": page("/", "https://other.example/x"),
            "https://other.example/x": page("https://deeper.example/"),
        }
        self.assertEqual(self.run_links(routes), [])
        self.assertNotIn("https://deeper.example/", self.calls)
        self.assertEqual(self.calls.count("https://other.example/x"), 1)
        self.assertEqual(self.calls.count(f"{BASE}/about/"), 1)

    def test_broken_same_origin_link_fails_with_url_and_status(self):
        failures = self.run_links({f"{BASE}/": page("/missing/")})
        self.assertEqual(len(failures), 1)
        self.assertIn(f"{BASE}/missing/", failures[0])
        self.assertIn("404", failures[0])

    def test_broken_external_link_fails_and_fetch_errors_are_named(self):
        routes = {
            f"{BASE}/": page("https://gone.example/", "https://down.example/"),
            "https://gone.example/": (410, None, "text/html", ""),
            "https://down.example/": http.client.HTTPException("boom"),
        }
        failures = self.run_links(routes)
        self.assertEqual(len(failures), 2)
        self.assertIn("https://gone.example/", failures[0])
        self.assertIn("410", failures[0])
        self.assertIn("https://down.example/", failures[1])
        self.assertIn("boom", failures[1])

    def test_unreachable_home_page_fails(self):
        failures = self.run_links({f"{BASE}/": OSError("refused")})
        self.assertEqual(len(failures), 1)
        self.assertIn("refused", failures[0])

    def test_redirects_are_followed_to_a_good_page(self):
        routes = {
            f"{BASE}/": page("/old/"),
            f"{BASE}/old/": (301, "/new/", "text/html", ""),
            f"{BASE}/new/": page(),
        }
        self.assertEqual(self.run_links(routes), [])

    def test_redirects_that_never_reach_a_working_page_fail(self):
        routes = {
            f"{BASE}/": page("https://loop.example/", "/loop.pdf", "/nolocation", "/mail"),
            "https://loop.example/": (302, "https://loop.example/", "text/html", ""),
            f"{BASE}/loop.pdf": (302, "/loop.pdf", "application/pdf", ""),
            f"{BASE}/nolocation": (302, None, "text/html", ""),
            f"{BASE}/mail": (302, "mailto:a@b.c", "text/html", ""),
        }
        failures = self.run_links(routes)
        self.assertEqual(len(failures), 4, failures)
        self.assertNotIn("mailto:a@b.c", self.calls)

    def test_links_resolve_against_the_final_url_after_a_redirect(self):
        routes = {
            f"{BASE}/": page("/old/"),
            f"{BASE}/old/": (301, "/new/", "text/html", ""),
            f"{BASE}/new/": page("child"),
            f"{BASE}/new/child": page(),
        }
        self.assertEqual(self.run_links(routes), [])
        self.assertNotIn(f"{BASE}/old/child", self.calls)

    def test_a_redirect_off_the_origin_is_not_crawled(self):
        routes = {
            f"{BASE}/": page("/out/", f"http://camdenstroh.com/plain"),
            f"{BASE}/out/": (302, "https://other.example/p", "text/html", ""),
            "https://other.example/p": page("child"),
            "http://camdenstroh.com/plain": page("deeper"),
        }
        self.assertEqual(self.run_links(routes), [])
        self.assertNotIn("https://other.example/child", self.calls)
        self.assertNotIn(f"{BASE}/out/child", self.calls)
        self.assertNotIn("http://camdenstroh.com/deeper", self.calls)

    def test_content_type_decides_what_is_crawled(self):
        routes = {
            f"{BASE}/": page("/release.v2", "/plain", "/doc.html"),
            f"{BASE}/release.v2": page("/broken"),
            f"{BASE}/plain": (200, None, "text/plain", '<a href="/missing">x</a>'),
            f"{BASE}/doc.html": (200, None, "application/pdf", '<a href="/missing2">x</a>'),
        }
        failures = self.run_links(routes)
        self.assertEqual(len(failures), 1, failures)
        self.assertIn(f"{BASE}/broken", failures[0])
        self.assertNotIn(f"{BASE}/missing", self.calls)
        self.assertNotIn(f"{BASE}/missing2", self.calls)

    def test_a_malformed_href_is_reported_and_the_next_link_is_still_checked(self):
        routes = {f"{BASE}/": page("http://[bad/", "/missing/")}
        failures = self.run_links(routes)
        self.assertEqual(len(failures), 2, failures)
        self.assertIn("http://[bad/", failures[0])
        self.assertIn(f"{BASE}/missing/", failures[1])

    def test_a_redirect_from_an_external_link_back_to_the_site_is_crawled(self):
        routes = {
            f"{BASE}/": page("https://outside.example/"),
            "https://outside.example/": (302, f"{BASE}/returned/", "text/html", ""),
            f"{BASE}/returned/": page("missing"),
        }
        failures = self.run_links(routes)
        self.assertEqual(len(failures), 1, failures)
        self.assertIn(f"{BASE}/returned/missing", failures[0])

    def test_an_external_redirect_back_to_the_site_crawls_the_page_it_landed_on(self):
        landings = [page("/returned/missing"), page()]
        routes = {f"{BASE}/": page("https://outside.example/"),
                  "https://outside.example/": (302, f"{BASE}/returned/", "text/html", "")}

        def fetch(url):
            self.calls.append(url)
            return landings.pop(0) if url == f"{BASE}/returned/" else fake(routes, [])(url)

        failures = self.tool.run_checks(BASE, fetch)
        self.assertEqual(len(failures), 1, failures)
        self.assertIn(f"{BASE}/returned/missing", failures[0])
        self.assertEqual(self.calls.count(f"{BASE}/returned/"), 1)

    def test_terminal_responses_that_cannot_validate_a_link_fail(self):
        for status in (101, 206, 300, 304, 305, 306):
            routes = {f"{BASE}/": page("/direct", "/moved", "https://outside.example/x", "/off"),
                      f"{BASE}/direct": (status, None, "text/html", ""),
                      f"{BASE}/moved": (301, "/landing", "text/html", ""),
                      f"{BASE}/landing": (status, None, "text/html", ""),
                      "https://outside.example/x": (status, None, "text/html", ""),
                      f"{BASE}/off": (302, "https://outside.example/y", "text/html", ""),
                      "https://outside.example/y": (status, None, "text/html", "")}
            failures = self.run_links(routes)
            self.assertEqual(len(failures), 4, (status, failures))
            self.assertTrue(all(str(status) in line for line in failures), failures)

    def test_a_204_link_is_not_a_failure_but_the_home_page_must_be_200(self):
        routes = {f"{BASE}/": page("/empty.pdf", "/empty", "https://outside.example/ok"),
                  f"{BASE}/empty.pdf": (204, None, "application/pdf", ""),
                  f"{BASE}/empty": (204, None, "text/html", ""),
                  "https://outside.example/ok": (204, None, "text/html", "")}
        self.assertEqual(self.run_links(routes), [])
        failures = self.run_links({f"{BASE}/": (204, None, "text/html", "")})
        self.assertEqual(len(failures), 1, failures)
        self.assertIn("204", failures[0])

    def test_a_large_external_html_page_is_healthy_and_never_read(self):
        outside = FakeResponse(200, {"Content-Type": "text/html", "Content-Length": "1000001"}, b"x" * 1000001)
        home = FakeResponse(200, {"Content-Type": "text/html"}, page("https://outside.example/big")[3].encode())
        connection = routed_connection({("camdenstroh.com", "/"): home, ("outside.example", "/big"): outside})
        with mock.patch.object(http.client, "HTTPSConnection", connection):
            failures = self.tool.run_checks(BASE)
        self.assertEqual(failures, [])
        self.assertEqual(outside.reads, [])

    def test_main_exit_code_follows_failures(self):
        good = fake({f"{BASE}/": page()}, [])
        bad = fake({f"{BASE}/": page("/missing/")}, [])
        self.assertEqual(self.tool.main([], good), 0)
        self.assertEqual(self.tool.main([], bad), 1)


if __name__ == "__main__":
    unittest.main()
