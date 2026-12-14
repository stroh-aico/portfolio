import subprocess
import sys
import re
import shutil
from tempfile import gettempdir
import unittest
from pathlib import Path
from uuid import uuid4

CHECKER = Path(__file__).resolve().parents[1] / "scripts/check_content.py"
PROJECT = """title: Test project
summary: Approved project summary.
problem: Test problem
role: Test role
tools: Test tools
result: Finished in 5 days.
evidence: []
self_reported: true
media:
- file: fixture.jpg
  alt: Test image
approved: true
"""


class CheckContentTests(unittest.TestCase):
    def check(self, project, approved=None):
        root = Path(gettempdir()) / f"portfolio-content-{uuid4()}"
        root.mkdir()
        self.addCleanup(shutil.rmtree, root)
        projects = root / "src/content/projects"
        projects.mkdir(parents=True)
        (projects / "fixture.md").write_text(f"---\n{project}---\n", encoding="utf-8")
        (root / "content").mkdir()
        source = approved if approved is not None else project
        (root / "content/approved-content.md").write_text(
            f"## fixture\n\n{source.replace('approved: true', 'approved: yes')}",
            encoding="utf-8",
        )
        images = root / "public/images"
        images.mkdir(parents=True)
        (images / "fixture.jpg").touch()
        return subprocess.run(
            [sys.executable, str(CHECKER), str(root)], capture_output=True, text=True
        )

    def test_changed_project_summary_fails_content_check(self):
        changed = PROJECT.replace("Approved project summary.", "Different summary.")
        result = self.check(changed, approved=PROJECT)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("differs from approved-content.md", result.stderr)

    def test_result_number_needs_named_evidence_or_self_report(self):
        result = self.check(PROJECT.replace("self_reported: true\n", ""))
        self.assertIn("named evidence", result.stderr)
        self.assertNotEqual(result.returncode, 0)

    def test_image_needs_alt(self):
        result = self.check(PROJECT.replace("  alt: Test image\n", ""))
        self.assertIn("alt", result.stderr)
        self.assertNotEqual(result.returncode, 0)

    def test_self_report_needs_no_evidence(self):
        result = self.check(PROJECT)
        self.assertEqual(result.returncode, 0, result.stderr)


class ProjectBuildTests(unittest.TestCase):
    def test_fixture_approval_and_build_source_validation(self):
        repo = CHECKER.parents[1]
        root = Path(gettempdir()) / f"portfolio-build-{uuid4()}"
        root.mkdir()
        self.addCleanup(shutil.rmtree, root)
        astro = repo / "node_modules/astro/bin/astro.mjs"
        subprocess.run(
            [
                "node",
                "-e",
                "require('node:fs').symlinkSync(process.argv[1], process.argv[2], 'junction')",
                str(repo / "node_modules"),
                str(root / "node_modules"),
            ],
            check=True,
        )
        shutil.copytree(
            repo / "src", root / "src", ignore=shutil.ignore_patterns("*.md")
        )
        for folder in ("content", "public/images", "scripts"):
            (root / folder).mkdir(parents=True)
        for file in (
            "astro.config.mjs",
            "package.json",
            "scripts/check_content.py",
            "tsconfig.json",
        ):
            shutil.copyfile(repo / file, root / file)
        shutil.copyfile(
            repo / "public/images/aquaponics/system-day.jpg",
            root / "public/images/fixture.jpg",
        )
        projects = root / "src/content/projects"
        entry = projects / "fixture.md"
        source = root / "content/approved-content.md"
        source_text = "## fixture\n\n" + PROJECT.replace(
            "approved: true", "approved: yes"
        )
        source.write_text(source_text, encoding="utf-8")
        entry.write_text(f"---\n{PROJECT}---\n", encoding="utf-8")
        (projects / "hidden.md").write_text(
            "---\ntitle: Hidden fixture\napproved: false\n---\n", encoding="utf-8"
        )

        def build():
            result = subprocess.run(
                ["node", str(astro), "build"], cwd=root, capture_output=True, text=True
            )
            return result.returncode, result.stdout + result.stderr

        def assert_failed(message):
            status, output = build()
            self.assertNotEqual(status, 0, output)
            self.assertIn(message, output)

        status, output = build()
        self.assertEqual(status, 0, output)
        home = (root / "dist/index.html").read_text(encoding="utf-8")
        page = root / "dist/projects/fixture/index.html"
        rendered = page.read_text(encoding="utf-8")
        self.assertIn("/projects/fixture/", home)
        self.assertNotIn("/projects/hidden/", home)
        self.assertFalse((root / "dist/projects/hidden").exists())
        self.assertIn(">self-reported</small>", rendered)

        page.write_text(rendered.replace("self-reported", ""), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, str(CHECKER), str(root)], capture_output=True, text=True
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("visible self-reported label", result.stderr)
        page.write_text(rendered, encoding="utf-8")

        entry.write_text(
            f"---\n{PROJECT.replace('self_reported: true' + chr(10), '')}---\n",
            encoding="utf-8",
        )
        assert_failed("Result numbers need named evidence")
        entry.write_text(f"---\n{PROJECT}---\n", encoding="utf-8")
        source.write_text(
            source_text.replace("Test role", "Different role"), encoding="utf-8"
        )
        assert_failed("differs from approved-content.md")
        source.unlink()
        assert_failed("approved-content.md")

    def test_release_build_renders_approved_projects_in_order(self):
        repo = CHECKER.parents[1]
        dist = repo / "dist"
        self.assertTrue(
            (dist / "index.html").is_file(), "Build the site before checking output"
        )
        result = subprocess.run(
            [sys.executable, str(CHECKER)], cwd=repo, capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        home = (dist / "index.html").read_text(encoding="utf-8")
        slugs = [
            "combat-beetle-bot",
            "aquaponics",
            "iron-man-gauntlet",
            "neopixel-lightsaber",
        ]
        self.assertEqual(re.findall(r'href="/projects/([^/]+)/"', home), [*slugs, "quant-ml-bot"])
        quant = (dist / "projects/quant-ml-bot/index.html").read_text(encoding="utf-8")
        self.assertIn('href="https://github.com/cstroh01/Quant-ML-Bot"', quant)
        for slug in slugs:
            with self.subTest(slug=slug):
                page = (dist / f"projects/{slug}/index.html").read_text(
                    encoding="utf-8"
                )
                for label in ("Problem", "Role", "Tools", "Result"):
                    self.assertRegex(page, rf"<h2[^>]*>{label}</h2>")
                self.assertRegex(page, r'<img[^>]+\balt="[^"]+"')
                videos = re.findall(r"<video\b[^>]*>", page)
                self.assertTrue(videos)
                for video in videos:
                    self.assertIn('poster="/images/', video)
                    self.assertIn('preload="none"', video)
                    self.assertRegex(video, r"\bcontrols\b")
                    self.assertNotRegex(video, r"\bautoplay\b")
