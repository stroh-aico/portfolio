import http.client
import io
import json
import importlib.util
import socket
import ssl
import tempfile
import unittest
from unittest import mock
from pathlib import Path

LIVE = Path(__file__).resolve().parents[1] / "scripts" / "live_check.py"
APEX = "camdenstroh.com"
GOOD_PAGE = (200, None, "<html><head><title>Camden Stroh</title></head><body></body></html>")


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
        for page in ((200, None, "Error 1000"), (522, None, "<head><title>Camden Stroh</title></head>")):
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
        page = (200, None, "<head><title>Error 1000</title></head><h1>Camden Stroh</h1>")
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
            "<head><!-- <title>Camden Stroh</title> --><title>Error 1000</title></head>",
            "<head><title>Error 1000</title><title-card>Camden Stroh</title-card></head>",
            "<head><title-card>Camden Stroh</title-card></head>",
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

    def test_expected_text_outside_the_document_title_fails(self):
        # No earlier error title anywhere: the only expected text is outside the head <title>.
        for head in (
            "<head><script>var t = '<title>Camden Stroh</title>';</script></head>",
            "<head><template><title>Camden Stroh</title></template></head>",
            "<head></head><div data-x='<title>Camden Stroh</title>'></div>",
            "<head></head><body><h1>Hi</h1><title>Camden Stroh</title></body>",
            "<head></head><body><noscript><title>Camden Stroh</title></noscript></body>",
            "<head></head><body><math><title>Camden Stroh</title></math></body>",
            "<head></head><body><select><title>Camden Stroh</title></select></body>",
            "<head><noscript><title>Camden Stroh</title></noscript></head>",
            "<head><title></title><title>Camden Stroh</title></head>",
            "<title>Camden Stroh</title>",
        ):
            routes = healthy() | {f"https://{APEX}/": (200, None, head)}
            results = self.run_checks(routes)
            self.assertFalse(results[1][0], head)
            self.assertEqual(len(self.failed(results)), 1, head)

    def test_real_title_in_head_still_passes(self):
        page = "<!doctype html><html><head><meta charset='utf-8'><title>Camden Stroh | Portfolio</title></head><body></body></html>"
        routes = healthy() | {f"https://{APEX}/": (200, None, page)}
        self.assertEqual(self.failed(self.run_checks(routes)), [])

    def test_content_before_a_later_head_disqualifies_its_title(self):
        for prefix in ("<title>Error 1000</title>", "Error 1000", "<p>Error</p>", "<head></head>", "<meta>"):
            with self.subTest(prefix=prefix):
                body = f"<!doctype html>{prefix}<head><title>Camden Stroh</title></head>"
                results = self.run_checks(healthy() | {f"https://{APEX}/": (200, None, body)})
                self.assertFalse(results[1][0], results[1][1])

    def fetch_with(self, responses):
        """Run the real fetch over real HTTPResponse parsing; responses maps (scheme, host) to raw bytes."""

        class Sock:
            def __init__(self, raw):
                self.raw = raw

            def makefile(self, *_):
                return io.BytesIO(self.raw)

        def conn_for(scheme):
            class Conn:
                response_class = http.client.HTTPResponse
                def __init__(self, host, **_):
                    self.raw = responses[(scheme, host)]

                def request(self, *_, **__):
                    pass

                def getresponse(self):
                    response = self.response_class(Sock(self.raw))
                    response.begin()
                    return response

                def close(self):
                    pass

            return Conn

        patches = (
            mock.patch.object(http.client, "HTTPConnection", conn_for("http")),
            mock.patch.object(http.client, "HTTPSConnection", conn_for("https")),
        )
        with patches[0], patches[1]:
            return self.live.run_checks(f"https://{APEX}", self.live.fetch)

    def raw_ok(self, length=None, body=b"<head><title>Camden Stroh</title></head>"):
        size = len(body) if length is None else length
        return b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\n\r\n" % size + body

    def raw_redirect(self, length=None, body=b""):
        size = len(body) if length is None else length
        head = b"HTTP/1.1 301 Moved\r\nLocation: https://%b/\r\nContent-Length: %d\r\n\r\n" % (APEX.encode(), size)
        return head + body

    def real_world(self, **overrides):
        world = {
            ("https", APEX): self.raw_ok(),
            ("http", APEX): self.raw_redirect(),
            ("https", f"www.{APEX}"): self.raw_redirect(),
        }
        return world | overrides

    def test_the_real_fetch_passes_a_healthy_site(self):
        self.assertEqual(self.failed(self.fetch_with(self.real_world())), [])

    def test_short_body_fails_on_every_endpoint(self):
        for key, raw in (
            (("https", APEX), self.raw_ok(length=100)),
            (("http", APEX), self.raw_redirect(length=100)),
            (("https", f"www.{APEX}"), self.raw_redirect(length=100)),
        ):
            self.assertTrue(self.failed(self.fetch_with(self.real_world() | {key: raw})), key)

    def test_chunked_responses_need_the_final_blank_line_on_each_endpoint(self):
        for key, raw in self.real_world().items():
            headers, body = raw.split(b"\r\n\r\n", 1)
            head = headers.rsplit(b"\r\n", 1)[0]  # replace the fixture's Content-Length
            chunk = b"%x\r\n%b\r\n" % (len(body), body) if body else b""
            raw = head + b"\r\nTransfer-Encoding: chunked\r\n\r\n" + chunk + b"0\r\n"
            for trailers in (b"", b"Digest: example\r\n"):
                with self.subTest(endpoint=key, trailers=trailers):
                    complete = self.real_world() | {key: raw + trailers + b"\r\n"}
                    partial = self.real_world() | {key: raw + trailers}
                    self.assertEqual(self.failed(self.fetch_with(complete)), [])
                    self.assertTrue(self.failed(self.fetch_with(partial)), key)

    def test_body_at_the_read_limit_fails_unless_it_arrived_complete(self):
        cap = 10**6  # the documented read limit
        title = b"<head><title>Camden Stroh</title></head>"
        # Content-Length over the cap: fail even though exactly cap bytes arrive.
        over = self.raw_ok(length=cap + 1, body=title + b"x" * (cap - len(title)))
        over_redirect = self.raw_redirect(length=cap + 1, body=b"x" * cap)
        for key, raw in (
            (("https", APEX), over),
            (("http", APEX), over_redirect),
            (("https", f"www.{APEX}"), over_redirect),
        ):
            failed = self.failed(self.fetch_with(self.real_world() | {key: raw}))
            self.assertTrue(failed, key)
        # No Content-Length and more than the cap: cannot be read completely, so fail.
        chunk = b"HTTP/1.1 200 OK\r\nConnection: close\r\n\r\n" + title + b"x" * cap
        self.assertTrue(self.failed(self.fetch_with(self.real_world() | {("https", APEX): chunk})))
        # A complete body of exactly the cap passes.
        exact = self.raw_ok(body=title + b"x" * (cap - len(title)))
        self.assertEqual(self.failed(self.fetch_with(self.real_world() | {("https", APEX): exact})), [])

    def test_main_exit_codes(self):
        self.assertEqual(self.live.main([], fake(healthy())), 0)
        self.assertEqual(self.live.main([f"https://{APEX}"], fake(healthy() | {f"http://{APEX}/": GOOD_PAGE})), 1)


class DeployDoneCheckTests(unittest.TestCase):
    def deploy_with(self, lock_packages, installed_packages, cached_packages=None):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        base = Path(root.name)
        (base / "node_modules").mkdir()
        (base / "dist").mkdir()
        (base / "dist" / "index.html").write_text("ok")
        (base / "package-lock.json").write_text(json.dumps({"packages": {"": {}, **lock_packages}}))
        cached = installed_packages if cached_packages is None else cached_packages
        (base / "node_modules" / ".package-lock.json").write_text(json.dumps({"packages": cached}))
        for name, metadata in installed_packages.items():
            (base / name).mkdir(parents=True)
            (base / name / "package.json").write_text(json.dumps(metadata))
        spec = importlib.util.spec_from_file_location("done_check", LIVE.with_name("done_check.py"))
        done = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(done)
        finished = mock.Mock(returncode=0)
        with mock.patch.object(done, "ROOT", base), mock.patch.object(done.shutil, "which", return_value="npm"), mock.patch.object(done.subprocess, "run", return_value=finished) as run:
            try:
                code = done.main(["deploy"])
            except SystemExit as raised:
                code = raised
        return code, run

    def test_stale_dependencies_are_refused_without_running_anything(self):
        lock = {"node_modules/a": {"version": "1.0.0"}, "node_modules/b": {"version": "2.0.0"}}
        for installed in ({"node_modules/a": {"version": "1.0.0"}}, {"node_modules/a": {"version": "1.0.0"}, "node_modules/b": {"version": "1.9.0"}}):
            code, run = self.deploy_with(lock, installed)
            run.assert_not_called()
            self.assertIsInstance(code, SystemExit, installed)
            self.assertIn("npm ci", str(code))

    def test_current_dependencies_run_offline_and_skip_optional_extras(self):
        lock = {"node_modules/a": {"version": "1.0.0"}, "node_modules/win": {"version": "1.0.0", "optional": True}}
        code, run = self.deploy_with(lock, {"node_modules/a": {"version": "1.0.0"}})
        self.assertEqual(code, 0)
        steps = [call.args[0][1:] for call in run.call_args_list if call.args[0][0] == "npm"]
        self.assertEqual(steps, [["run", "build"]])

    def test_current_npm_cache_cannot_mask_installed_package_versions(self):
        name = "node_modules/a"
        for optional in (False, True):
            lock = {name: {"version": "2", "optional": optional}}
            for version in (None, "1", "2"):
                with self.subTest(optional=optional, version=version):
                    installed = {} if version is None else {name: {"version": version}}
                    code, run = self.deploy_with(lock, installed, cached_packages=lock)
                    if version == "2" or (optional and version is None):
                        self.assertEqual(code, 0)
                    else:
                        self.assertIsInstance(code, SystemExit)
                        run.assert_not_called()

    def test_cold_deploy_fails_clearly_without_running_npm_ci(self):
        spec = importlib.util.spec_from_file_location("done_check", LIVE.with_name("done_check.py"))
        done = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(done)
        empty = tempfile.TemporaryDirectory()
        self.addCleanup(empty.cleanup)
        with mock.patch.object(done, "ROOT", Path(empty.name)), mock.patch.object(done.shutil, "which", return_value="npm"), mock.patch.object(done.subprocess, "run") as run, self.assertRaises(SystemExit) as raised:
            done.main(["deploy"])
        run.assert_not_called()
        self.assertIn("npm ci", str(raised.exception))
        self.assertIn("online", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
