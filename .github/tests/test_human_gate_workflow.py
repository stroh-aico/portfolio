"""human-gate.yml runs from the base branch and never runs PR code (issue #6, D1014).

Run: uv run --no-project --python 3.13 --with pytest --with pyyaml pytest -q .github/tests
"""

import re
from pathlib import Path

import yaml

WORKFLOW = Path(__file__).resolve().parents[1] / "workflows" / "human-gate.yml"
DOC = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
JOB = DOC["jobs"]["human-gate"]
STEPS = JOB["steps"]
RUNS = "\n".join(step.get("run", "") for step in STEPS)


def test_triggers_only_on_pull_request_target():
    triggers = DOC.get("on", DOC.get(True))  # YAML 1.1 reads a bare `on` key as True
    assert set(triggers) == {"pull_request_target"}
    assert triggers["pull_request_target"]["branches"] == ["main"]
    assert JOB["if"] == "github.event_name == 'pull_request_target'"


def test_read_only_and_no_secrets():
    assert DOC["permissions"] == {"contents": "read"}
    assert "permissions" not in JOB
    assert "secrets." not in WORKFLOW.read_text(encoding="utf-8")


def test_never_checks_out_pr_code():
    checkouts = [s for s in STEPS if s.get("uses", "").startswith("actions/checkout@")]
    assert len(checkouts) == 1
    inputs = checkouts[0].get("with", {})
    assert not {"ref", "repository"} & set(inputs), "checkout must stay on the base (default ref)"
    assert inputs.get("persist-credentials") is False
    assert not re.search(r"\bgit\s+(checkout|switch|restore|worktree|reset|merge|pull|apply|am)\b", RUNS)


def test_checker_and_lists_come_from_the_base():
    for name in ("human_gate.py", "gate-paths.txt", "gate-labels.txt"):
        assert f'git show "${{base}}:.github/{name}" > "${{RUNNER_TEMP}}/{name}"' in RUNS
    assert 'python -I "${RUNNER_TEMP}/human_gate.py"' in RUNS
    assert 'git fetch --no-tags origin "${HEAD_SHA}"' in RUNS
    assert '--head "${HEAD_SHA}" --gate-file' in RUNS


def test_fails_closed():
    assert all("continue-on-error" not in s for s in STEPS)
    assert "continue-on-error" not in JOB
    assert "|| true" not in RUNS and "set +e" not in RUNS
    assert all("shell" not in s for s in STEPS)  # default bash runs with -e -o pipefail
