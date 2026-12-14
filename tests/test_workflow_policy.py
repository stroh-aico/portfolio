"""Policy tests for the site checks: python -m unittest discover -s tests -p "test_*.py"."""

import json
import os
import re
import shutil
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


class DailyLiveCheck(unittest.TestCase):
    path = ROOT / ".github" / "workflows" / "daily-live-check.yml"

    @property
    def workflow(self) -> str:
        self.assertTrue(self.path.is_file(), f"{self.path} does not exist yet")
        return self.path.read_text(encoding="utf-8")

    def report_script(self) -> str:
        match = re.search(r"- name: Open issue on failure\n(?:      .*\n)*?        run: \|\n((?:          .*\n|\n)+)", self.workflow)
        self.assertIsNotNone(match, "no 'Open issue on failure' run step")
        return re.sub(r"(?m)^          ", "", match.group(1))

    def test_runs_daily_on_a_schedule_with_scoped_permissions(self):
        self.assertRegex(self.workflow, r"(?m)^  schedule:\n    - cron: \"\d+ \d+ \* \* \*\"$")
        self.assertRegex(self.workflow, r"(?m)^permissions:\n  contents: read\n(?!  )")
        self.assertRegex(self.workflow, r"(?m)^    permissions:\n      contents: read\n      issues: write\n(?!      )")
        self.assertNotIn("secrets.", self.workflow)
        self.assertNotIn("pull_request", self.workflow)

    def test_actions_are_pinned_and_credentials_not_persisted(self):
        uses = re.findall(r"uses: (\S+)", self.workflow)
        self.assertTrue(uses)
        for ref in uses:
            self.assertRegex(ref, r"@[0-9a-f]{40}$")
        self.assertEqual(self.workflow.count("persist-credentials: false"), self.workflow.count("actions/checkout@"))

    def test_runs_both_checks_then_reports_and_keeps_the_run_failed(self):
        order = [self.workflow.find(text) for text in (
            "python scripts/live_check.py", "python scripts/check_live_links.py", "Open issue on failure", "Fail the run")]
        self.assertTrue(all(i >= 0 for i in order) and order == sorted(order), order)
        self.assertEqual(self.workflow.count("continue-on-error: true"), 2)

    def test_final_step_fails_the_run_when_either_check_failed(self):
        match = re.search(r"- name: Fail the run\n((?:        .*\n?)+)", self.workflow)
        self.assertIsNotNone(match, "no 'Fail the run' step")
        self.assertRegex(match.group(1), r"(?m)^        if: steps\.live\.outcome != 'success' \|\| steps\.links\.outcome != 'success'$")
        self.assertRegex(match.group(1), r"(?m)^        run: exit 1$")
        self.assertTrue(self.workflow.rstrip().endswith(match.group(0).rstrip()), "the failing step must be last")

    def run_report(self, live: str, links: str):
        bash = shutil.which("bash")
        if bash is None:
            self.fail("bash is required to exercise the issue step")
        stub = 'gh() { printf "%s\\n" "$@" > "$STUB_OUT"; }\n'
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "gh-args.txt"
            env = {**os.environ, "STUB_OUT": out.as_posix(), "LIVE_OUTCOME": live, "LINKS_OUTCOME": links,
                   "RUN_URL": "https://github.com/o/r/actions/runs/7", "GITHUB_REPOSITORY": "o/r"}
            result = subprocess.run([bash, "-c", stub + self.report_script()], env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            return out.read_text(encoding="utf-8") if out.exists() else None

    def test_success_opens_no_issue(self):
        self.assertIsNone(self.run_report("success", "success"))

    def test_live_failure_opens_issue_naming_check_and_run(self):
        args = self.run_report("failure", "success")
        self.assertIn("issue\ncreate", args)
        self.assertIn("live_check.py", args)
        self.assertNotIn("check_live_links.py", args)
        self.assertIn("https://github.com/o/r/actions/runs/7", args)

    def test_link_failure_opens_issue_naming_check_and_run(self):
        args = self.run_report("success", "failure")
        self.assertIn("issue\ncreate", args)
        self.assertIn("check_live_links.py", args)
        self.assertNotIn("live_check.py", args)
        self.assertIn("https://github.com/o/r/actions/runs/7", args)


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
