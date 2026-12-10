"""Done-check for the portfolio site: `python scripts/done_check.py scaffold`.

Runs npm ci, npm run build and npm run check; exits non-zero on any failure.
"""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STEPS = [["ci"], ["run", "build"], ["run", "check"]]


def main(argv: list[str]) -> int:
    if argv != ["scaffold"]:
        print("usage: done_check.py scaffold", file=sys.stderr)
        return 2
    npm = shutil.which("npm")
    if npm is None:
        print("done_check: npm not found on PATH", file=sys.stderr)
        return 1
    for step in STEPS:
        print(f"done_check: npm {' '.join(step)}", flush=True)
        if subprocess.run([npm, *step], cwd=ROOT).returncode != 0:
            print(f"done_check: FAILED at npm {' '.join(step)}", file=sys.stderr)
            return 1
        if step == ["run", "build"] and not (ROOT / "dist" / "index.html").is_file():
            print("done_check: FAILED, dist/index.html missing after build", file=sys.stderr)
            return 1
    print("done_check: scaffold OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
