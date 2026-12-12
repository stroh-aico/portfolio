import subprocess
import sys
import shutil
from tempfile import gettempdir
import unittest
from pathlib import Path
from uuid import uuid4

CHECKER = Path(__file__).resolve().parents[1] / "scripts/check_content.py"
PROJECT = """title: Test project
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
    def check(self, project):
        root = Path(gettempdir()) / f'portfolio-content-{uuid4()}'
        root.mkdir()
        self.addCleanup(shutil.rmtree, root)
        projects = root / "src/content/projects"
        projects.mkdir(parents=True)
        (projects / "fixture.md").write_text(f"---\n{project}---\n", encoding="utf-8")
        (root / "content").mkdir()
        (root / "content/approved-content.md").write_text(
            f"## fixture\n\n{project.replace('approved: true', 'approved: yes')}",
            encoding="utf-8",
        )
        images = root / "public/images"
        images.mkdir(parents=True)
        (images / "fixture.jpg").touch()
        return subprocess.run(
            [sys.executable, str(CHECKER), str(root)], capture_output=True, text=True
        )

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
