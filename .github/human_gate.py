"""Fail when a pull request changes a gate path, so only Camden can merge it.

Gate paths are the files that decide what agents may do or how their work is judged: CI,
ownership, agent instructions and config, acceptance tests, graders. Everything else may
auto-merge once the other required checks pass. Stdlib only; CI runs the base branch's copy.
"""

import argparse
import json
import subprocess
import sys
from pathlib import PurePosixPath


def changed_paths(base: str, head: str, cwd: str) -> list[str]:
    """NUL-delimited with rename detection off: a rename is a deletion plus an addition, and
    no name is ever quoted."""
    out = subprocess.run(
        ["git", "diff", "--name-only", "-z", "--no-renames", f"{base}...{head}"],
        cwd=cwd,
        check=True,
        capture_output=True,
    ).stdout
    return [p.decode("utf-8", "surrogateescape") for p in out.split(b"\0") if p]


def load_patterns(text: str) -> list[str]:
    lines = (line.split("#", 1)[0].strip() for line in text.splitlines())
    return [line for line in lines if line]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-path", default=".")
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--gate-file", required=True)
    parser.add_argument("--label-file", required=True, help="T3 labels, one per line")
    parser.add_argument("--labels-json", default="[]", help="the PR's labels, as a JSON list")
    args = parser.parse_args()
    with open(args.label_file, encoding="utf-8") as f:
        gate_labels = set(load_patterns(f.read()))
    raised = sorted(set(json.loads(args.labels_json)) & gate_labels)
    with open(args.gate_file, encoding="utf-8") as f:
        patterns = load_patterns(f.read())
    paths = changed_paths(args.base, args.head, args.repo_path)
    # Case-insensitive on purpose: Windows and macOS hosts resolve `claude.md` as `CLAUDE.md`,
    # so a differently cased path must still count as the gate path it can stand in for.
    hits = [
        p
        for p in paths
        if any(PurePosixPath(p).full_match(g, case_sensitive=False) for g in patterns)
    ]
    print(f"{len(paths)} changed path(s), {len(hits)} gate path(s), T3 labels: {raised or 'none'}")
    for path in hits:
        print(f"  {path!r}")
    if hits or raised:
        print("::error::T3 change (gate path or label): Camden merges this PR, never auto-merge.")
        return 1
    print("No gate paths changed; this PR may auto-merge once the other checks pass.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
