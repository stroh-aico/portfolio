"""Done-check for the portfolio site: `python scripts/done_check.py scaffold`.

`scaffold` runs npm ci, npm run build and npm run check; `checks` runs npm ci, npm run build,
the workflow policy tests and npm run check:all. `projects` builds and runs the project checks.
`deploy` builds and runs the live_check unit tests (no network); `live` runs live_check.py against
the deployed site and fails until DNS and Pages are set up.
"""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODES = {
    "scaffold": [["ci"], ["run", "build"], ["run", "check"]],
    "projects": [["run", "build"]],
    "checks": [["ci"], ["run", "build"], ["run", "check:all"]],
    "privacy": [["run", "build"]],
    "design": [["ci"], ["run", "build"], ["run", "check"]],
    "deploy": [["ci"], ["run", "build"]],
}
UNITTEST = [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p"]


def main(argv: list[str]) -> int:
    if argv == ["live"]:
        return subprocess.run([sys.executable, "scripts/live_check.py"], cwd=ROOT).returncode
    if len(argv) != 1 or argv[0] not in MODES:
        print("usage: done_check.py scaffold|checks|projects|privacy|design|deploy|live", file=sys.stderr)
        return 2
    npm = shutil.which("npm")
    if npm is None:
        print("done_check: npm not found on PATH", file=sys.stderr)
        return 1
    mode = argv[0]
    for step in MODES[mode]:
        print(f"done_check: npm {' '.join(step)}", flush=True)
        if subprocess.run([npm, *step], cwd=ROOT).returncode != 0:
            print(f"done_check: FAILED at npm {' '.join(step)}", file=sys.stderr)
            return 1
        if step != ["run", "build"]:
            continue
        if not (ROOT / "dist" / "index.html").is_file():
            message = "done_check: FAILED, dist/index.html missing after build"
            print(message, file=sys.stderr)
            return 1
        pattern = {
            "projects": "test_check_content.py",
            "checks": "test_*.py",
            "deploy": "test_live_check.py",
        }.get(mode)
        if pattern and subprocess.run([*UNITTEST, pattern], cwd=ROOT).returncode:
            print("done_check: FAILED at the workflow policy tests", file=sys.stderr)
            return 1
    if mode == "privacy":
        scan = [sys.executable, "scripts/privacy_scan.py", "dist", "public"]
        if subprocess.run(scan, cwd=ROOT).returncode:
            return 1
    print(f"done_check: {mode} OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
