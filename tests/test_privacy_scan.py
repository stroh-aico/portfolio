import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
SCAN = [sys.executable, str(ROOT / "scripts" / "privacy_scan.py")]


class PrivacyScanTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.public = self.root / "public"
        self.dist = self.root / "dist"
        self.public.mkdir()
        self.dist.mkdir()

    def scan(self, folder, name, data):
        path = folder / name
        path.write_bytes(data)
        result = subprocess.run(
            [*SCAN, str(self.dist), str(self.public)], capture_output=True, text=True
        )
        self.assertEqual(path.read_bytes(), data)
        return result

    def assert_rejected(self, folder, name, data, reason):
        result = self.scan(folder, name, data)
        output = result.stdout + result.stderr
        self.assertIn(reason, output)
        self.assertIn(name, output)
        self.assertEqual(result.returncode, 1, output)

    def test_rejects_jpeg_with_gps_exif(self):
        self.assert_rejected(
            self.public,
            "gps.jpg",
            (FIXTURES / "gps.jpg").read_bytes(),
            "image metadata",
        )

    def test_rejects_unapproved_email(self):
        self.assert_rejected(
            self.dist, "page.html", b"<p>other@example.test</p>", "email"
        )

    def test_rejects_phone_pattern(self):
        self.assert_rejected(self.dist, "page.html", b"<p>(202) 555-0123</p>", "phone")

    def test_rejects_form_case_insensitively(self):
        self.assert_rejected(self.dist, "page.html", b"<FORM action='/'>", "form")

    def test_rejects_street_address(self):
        self.assert_rejected(
            self.dist, "page.html", b"<p>42 Example Avenue</p>", "address"
        )

    def test_rejects_unapproved_email_in_mailto_query(self):
        html = b'<a href="mailto:cstroh01@villanova.edu?bcc=other%40example.test">Email</a>'
        self.assert_rejected(self.dist, "page.html", html, "email")

    def test_allows_approved_mailto_with_query(self):
        html = (
            b'<a href="mailto:camdenstroh12@gmail.com?subject=Hello%20there">Email</a>'
        )
        result = self.scan(self.dist, "page.html", html)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_rejects_svg_metadata(self):
        svg = b'<svg xmlns="http://www.w3.org/2000/svg"><metadata>GPS</metadata></svg>'
        self.assert_rejected(self.public, "picture.svg", svg, "image metadata")

    def test_allows_svg_with_accessible_title(self):
        result = self.scan(
            self.public, "picture.svg", b"<svg><title>Logo</title></svg>"
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_rejects_phone_in_pdf(self):
        self.assert_rejected(
            self.public, "phone.pdf", (FIXTURES / "phone.pdf").read_bytes(), "phone"
        )

    def test_rejects_pdf_without_extractable_text(self):
        self.assert_rejected(
            self.public, "blank.pdf", (FIXTURES / "blank.pdf").read_bytes(), "PDF text"
        )
