import http.client
import io
import importlib.util
import socket
import ssl
import tempfile
import unittest
from unittest import mock
from pathlib import Path

LIVE = Path(__file__).resolve().parents[1] / "scripts" / "live_check.py"
APEX = "camdenstroh.com"
GOOD_PAGE = (200, None, "<title>Camden Stroh</title>")


def load():
    assert LIVE.is_file(), f"{LIVE} does not exist yet"
    spec = importlib.util.spec_from_file_location("live_check", LIVE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def redirect(target):
    return (301, target, "")


def fake(routes):
    def fetch(url):
        answer = routes.get(url, (404, None, "Not found"))
        if isinstance(answer, Exception):
            raise answer
        return answer

    return fetch


def healthy():
    return {
        f"https://{APEX}/": GOOD_PAGE,
        f"http://{APEX}/": redirect(f"https://{APEX}/"),
        f"https://www.{APEX}/": redirect(f"https://{APEX}/"),
    }


class LiveCheckTests(unittest.TestCase):
    def setUp(self):
        self.live = load()

    def run_checks(self, routes):
        return self.live.run_checks(f"https://{APEX}", fake(routes))

    def failed(self, results):
        return [line for ok, line in results if not ok]

    def test_healthy_site_passes_every_check(self):
        results = self.run_checks(healthy())
        self.assertEqual(self.failed(results), [])
        self.assertEqual(len(results), 4)

    def test_apex_must_return_200_with_site_title(self):
        for page in ((200, None, "Error 1000"), (522, None, "<title>Camden Stroh</title>")):
            routes = healthy() | {f"https://{APEX}/": page}
            results = self.run_checks(routes)
            self.assertEqual([ok for ok, _ in results[:2]], [True, False], page)
            self.assertIn("title", results[1][1])

    def test_http_serving_content_fails(self):
        routes = healthy() | {f"http://{APEX}/": GOOD_PAGE}
        self.assertEqual(len(self.failed(self.run_checks(routes))), 1)

    def test_www_serving_a_page_fails(self):
        routes = healthy() | {f"https://www.{APEX}/": GOOD_PAGE}
        self.assertEqual(len(self.failed(self.run_checks(routes))), 1)

    def test_redirect_leaving_the_site_fails(self):
        routes = healthy() | {f"https://www.{APEX}/": redirect("https://example.org/")}
        self.assertEqual(len(self.failed(self.run_checks(routes))), 1)

    def test_redirect_chain_over_three_hops_fails(self):
        routes = healthy() | {
            f"http://{APEX}/": redirect(f"http://www.{APEX}/a"),
            f"http://www.{APEX}/a": redirect(f"http://www.{APEX}/b"),
            f"http://www.{APEX}/b": redirect(f"http://www.{APEX}/c"),
            f"http://www.{APEX}/c": redirect(f"https://{APEX}/"),
        }
        self.assertEqual(len(self.failed(self.run_checks(routes))), 1)

    def test_two_hop_chain_to_https_apex_passes(self):
        routes = healthy() | {
            f"http://{APEX}/": redirect(f"http://www.{APEX}/"),
            f"http://www.{APEX}/": redirect(f"https://{APEX}/"),
        }
        self.assertEqual(self.failed(self.run_checks(routes)), [])

    def test_missing_dns_gives_a_clear_message_not_a_traceback(self):
        down = socket.gaierror(11001, "getaddrinfo failed")
        routes = {url: down for url in healthy()}
        results = self.run_checks(routes)
        self.assertEqual(len(self.failed(results)), 4)
        self.assertTrue(any("DNS" in line for line in self.failed(results)))

    def test_bad_certificate_fails_the_tls_check(self):
        bad = ssl.SSLCertVerificationError("certificate verify failed")
        routes = healthy() | {f"https://{APEX}/": bad}
        self.assertTrue(any("TLS" in line for line in self.failed(self.run_checks(routes))))

    def test_redirect_to_wrong_port_fails(self):
        routes = healthy() | {f"https://www.{APEX}/": redirect(f"https://{APEX}:444/")}
        self.assertEqual(len(self.failed(self.run_checks(routes))), 1)

    def test_title_outside_title_element_fails(self):
        page = (200, None, "<title>Error 1000</title><h1>Camden Stroh</h1>")
        routes = healthy() | {f"https://{APEX}/": page}
        self.assertEqual(len(self.failed(self.run_checks(routes))), 1)

    def test_malformed_location_is_a_failed_line_not_an_exception(self):
        routes = healthy() | {f"http://{APEX}/": redirect("http://[bad")}
        try:
            results = self.run_checks(routes)
        except ValueError as error:
            self.fail(f"raised {error!r} instead of returning a FAIL line")
        self.assertEqual(len(self.failed(results)), 1)

    def test_redirect_target_must_answer_200(self):
        for source in (f"http://{APEX}/", f"https://www.{APEX}/"):
            routes = healthy() | {
                source: redirect(f"https://{APEX}/?preview=1"),
                f"https://{APEX}/?preview=1": (404, None, "Not found"),
            }
            self.assertEqual(len(self.failed(self.run_checks(routes))), 1, source)

    def test_non_http_redirect_schemes_fail(self):
        for target in (f"ftp://{APEX}/", f"file://{APEX}/"):
            routes = healthy() | {f"http://{APEX}/": redirect(target)}
            self.assertEqual(len(self.failed(self.run_checks(routes))), 1, target)

    def test_commented_or_lookalike_title_fails(self):
        for head in (
            "<!-- <title>Camden Stroh</title> --><title>Error 1000</title>",
            "<title>Error 1000</title><title-card>Camden Stroh</title-card>",
            "<title-card>Camden Stroh</title-card>",
        ):
            routes = healthy() | {f"https://{APEX}/": (200, None, head)}
            self.assertEqual(len(self.failed(self.run_checks(routes))), 1, head)

    def test_protocol_errors_are_failed_lines_not_exceptions(self):
        for error in (http.client.BadStatusLine("junk"), http.client.IncompleteRead(b"x")):
            results = None
            try:
                results = self.run_checks({url: error for url in healthy()})
            except http.client.HTTPException as raised:
                self.fail(f"raised {raised!r} instead of returning FAIL lines")
            self.assertEqual(len(self.failed(results)), 4)

    def test_explicit_default_https_port_passes(self):
        routes = healthy() | {f"https://www.{APEX}/": redirect(f"https://{APEX}:443/")}
        self.assertEqual(self.failed(self.run_checks(routes)), [])

    def test_explicit_port_zero_fails_on_both_sources(self):
        for source in (f"http://{APEX}/", f"https://www.{APEX}/"):
            routes = healthy() | {source: redirect(f"https://{APEX}:0/")}
            self.assertEqual(len(self.failed(self.run_checks(routes))), 1, source)

    def test_title_text_in_script_template_or_attribute_fails(self):
        for head in (
            "<title>Error 1000</title><script>var t = '<title>Camden Stroh</title>';</script>",
            "<title>Error 1000</title><template><title>Camden Stroh</title></template>",
            "<title>Error 1000</title><div data-x='<title>Camden Stroh</title>'></div>",
            "<body><h1>Hi</h1><title>Camden Stroh</title></body>",
        ):
            routes = healthy() | {f"https://{APEX}/": (200, None, head)}
            results = self.run_checks(routes)
            self.assertFalse(results[1][0], head)
            self.assertEqual(len(self.failed(results)), 1, head)

    def test_real_title_in_head_still_passes(self):
        page = "<!doctype html><html><head><meta charset='utf-8'><title>Camden Stroh | Portfolio</title></head><body></body></html>"
        routes = healthy() | {f"https://{APEX}/": (200, None, page)}
        self.assertEqual(self.failed(self.run_checks(routes)), [])

    def test_truncated_body_raises_from_the_real_fetch(self):
        raw = b"HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\n<title>Camden Stroh</title>"

        class Sock:
            def makefile(self, *_):
                return io.BytesIO(raw)

        class Conn:
            def __init__(self, *_, **__):
                pass

            def request(self, *_, **__):
                pass

            def getresponse(self):
                response = http.client.HTTPResponse(Sock())
                response.begin()
                return response

            def close(self):
                pass

        with mock.patch.object(http.client, "HTTPConnection", Conn), mock.patch.object(http.client, "HTTPSConnection", Conn):
            with self.assertRaises(http.client.IncompleteRead):
                self.live.fetch(f"https://{APEX}/")
            results = self.live.run_checks(f"https://{APEX}", self.live.fetch)
        self.assertEqual(len(self.failed(results)), 4)

    def test_main_exit_codes(self):
        self.assertEqual(self.live.main([], fake(healthy())), 0)
        self.assertEqual(self.live.main([f"https://{APEX}"], fake(healthy() | {f"http://{APEX}/": GOOD_PAGE})), 1)


class DeployDoneCheckTests(unittest.TestCase):
    def test_cold_deploy_fails_clearly_without_running_npm_ci(self):
        spec = importlib.util.spec_from_file_location("done_check", LIVE.with_name("done_check.py"))
        done = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(done)
        with tempfile.TemporaryDirectory() as empty, mock.patch.object(done, "ROOT", Path(empty)):
            with mock.patch.object(done.shutil, "which", return_value="npm"):
                with mock.patch.object(done.subprocess, "run") as run, mock.patch("sys.stderr", new=io.StringIO()) as err:
                    self.assertEqual(done.main(["deploy"]), 1)
        run.assert_not_called()
        self.assertIn("npm ci", err.getvalue())
        self.assertIn("online", err.getvalue())


if __name__ == "__main__":
    unittest.main()
