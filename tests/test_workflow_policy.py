"""Policy tests for the site checks: python -m unittest discover -s tests -p "test_*.py"."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LINKS = ROOT / "scripts" / "check_links.py"


def run_links(files: dict[str, str]) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory() as tmp:
        for name, text in files.items():
            path = Path(tmp) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        return subprocess.run(
            [sys.executable, str(LINKS), tmp], capture_output=True, text=True, check=False
        )


class LinkChecker(unittest.TestCase):
    def test_dead_internal_link_fails(self):
        result = run_links({"index.html": '<a href="/missing/">gone</a>'})
        self.assertEqual(result.returncode, 1)
        self.assertIn("/missing/", result.stdout + result.stderr)

    def test_clean_site_passes(self):
        result = run_links(
            {
                "index.html": '<a href="/about/">a</a><a href="about/#top">b</a><a href="#x">c</a><p id="x">y</p>',
                "about/index.html": '<a href="/">home</a>',
            }
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_missing_fragment_fails_and_real_anchors_pass(self):
        page = '<h2 id="here">h</h2><a name="old">o</a>'
        bad = run_links({"index.html": '<a href="#nope">x</a>' + page})
        self.assertEqual(bad.returncode, 1)
        self.assertIn("#nope", bad.stdout)
        bad = run_links({"index.html": '<a href="/b/#nope">x</a>', "b/index.html": page})
        self.assertEqual(bad.returncode, 1)
        good = run_links(
            {"index.html": '<a href="#here">a</a><a href="/b/#here">b</a><a href="#old">c</a><a href="#top">d</a>' + page,
             "b/index.html": page}
        )
        self.assertEqual(good.returncode, 0, good.stdout)

    def test_external_and_special_links_are_skipped(self):
        links = ["https://example.invalid/x", "//example.invalid/x", "mailto:a@b.c", "tel:1"]
        html = "".join(f'<a href="{link}">x</a>' for link in links)
        self.assertEqual(run_links({"index.html": html}).returncode, 0)


class WorkflowPolicy(unittest.TestCase):
    @property
    def workflow(self) -> str:
        return (ROOT / ".github" / "workflows" / "site-checks.yml").read_text(encoding="utf-8")

    def test_permissions_are_read_only_and_no_secrets(self):
        self.assertEqual(re.findall(r"^[ \t]*permissions:.*$", self.workflow, re.M), ["permissions:"])
        self.assertRegex(self.workflow, r"(?m)^permissions:\n  contents: read\n(?!  )")
        self.assertNotIn("secrets.", self.workflow)

    def test_job_runs_install_build_and_check_all(self):
        self.assertRegex(self.workflow, r"(?m)^  site-checks:$")
        steps = [self.workflow.find(run) for run in ("npm ci", "npm run build", "npm run check:all")]
        self.assertTrue(all(i >= 0 for i in steps) and steps == sorted(steps), steps)

    def test_check_all_runs_every_check(self):
        scripts = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["scripts"]
        for name in ("check:smoke", "check:a11y", "check:links", "check:lighthouse"):
            self.assertIn(f"npm run {name}", scripts["check:all"])


class LighthouseThresholds(unittest.TestCase):
    def test_thresholds_equal_the_proposal(self):
        ci = json.loads((ROOT / "lighthouserc.json").read_text(encoding="utf-8"))["ci"]
        self.assertEqual(ci["collect"]["numberOfRuns"], 3)
        self.assertNotIn("preset", ci["collect"].get("settings", {}))
        asserts = ci["assert"]["assertions"]
        expected = {
            "categories:performance": ("minScore", 0.9),
            "categories:accessibility": ("minScore", 1),
            "largest-contentful-paint": ("maxNumericValue", 2500),
            "cumulative-layout-shift": ("maxNumericValue", 0.1),
            "total-byte-weight": ("maxNumericValue", 1500000),
        }
        for audit, (key, value) in expected.items():
            level, options = asserts[audit]
            self.assertEqual((level, options[key]), ("error", value), audit)
            self.assertEqual(options.get("aggregationMethod"), "median", audit)


if __name__ == "__main__":
    unittest.main()
