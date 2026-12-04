"""Tests for the setup-python-deps action and the constraints check in the required lint job.

The required checks install with ``-c constraints.txt``, and the required lint job resolves the whole
file, so a Dependabot range update that doesn't resolve fails them before auto-merge can land it. The
auto-merge policy itself (and the bump-level derivation for requirement-range updates, with the
real-run fixtures that used to live here) is the org workflow in docdyhr/.github:
``.github/workflows/dependabot-auto-merge.yml``, tested by ``.github/tests/dependabot-auto-merge/``.
"""

import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
ACTION = ROOT / ".github" / "actions" / "setup-python-deps" / "action.yml"
LINT = ROOT / ".github" / "workflows" / "lint.yml"

BASH = os.environ.get("VT_TEST_BASH") or shutil.which("bash") or "bash"

pytestmark = pytest.mark.skipif(shutil.which(BASH) is None, reason="bash is required to run the action scripts")


def _run_action_steps(tmp_path: Path, with_constraints: bool) -> list[str]:
    """Run setup-python-deps' install steps (shell: bash) against a recording fake pip."""
    bindir = tmp_path / "bin"
    bindir.mkdir()
    log = tmp_path / "pip.log"
    fake = bindir / "pip"
    fake.write_text(f'#!/bin/sh\necho "$* [PIP_CONSTRAINT=$PIP_CONSTRAINT]" >> "{log}"\n')
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    work = tmp_path / "repo"
    work.mkdir()
    for name in ("requirements.txt", "requirements-dev.txt", "pyproject.toml"):
        (work / name).write_text("")
    if with_constraints:
        (work / "constraints.txt").write_text("")
    steps = yaml.safe_load(ACTION.read_text())["runs"]["steps"]
    install = [s for s in steps if s["name"] in ("Install project dependencies", "Install package in editable mode")]
    assert len(install) == 2
    env = {"PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}"}
    for step in install:
        assert step["shell"] == "bash"
        subprocess.run(
            [BASH, "--noprofile", "--norc", "-eo", "pipefail", "-c", step["run"]],
            env=env,
            cwd=work,
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )
    return log.read_text().splitlines()


def test_action_installs_requirements_with_constraints(tmp_path):
    """Every pip call in the install steps runs under PIP_CONSTRAINT, so CI resolves constraints.txt."""
    calls = _run_action_steps(tmp_path, with_constraints=True)
    assert [c.split()[2] for c in calls] == ["requirements.txt", "requirements-dev.txt", "pytest-cov", ".[dev,test]"]
    expected = f"[PIP_CONSTRAINT={tmp_path / 'repo' / 'constraints.txt'}]"
    for call in calls:
        assert call.endswith(expected), call


def test_action_editable_install_failure_fails_the_step():
    """With a pyproject.toml the constrained extras install has no silent fallback."""
    steps = yaml.safe_load(ACTION.read_text())["runs"]["steps"]
    editable = next(s["run"] for s in steps if s["name"] == "Install package in editable mode")
    pyproject_branch = editable.split("if [ -f pyproject.toml ]")[1].split("elif")[0]
    assert 'pip install -e ".[dev,test]"' in pyproject_branch
    assert "|| " not in pyproject_branch
    assert "2>/dev/null" not in pyproject_branch


def test_required_lint_check_resolves_the_whole_constraints_file():
    """The required lint job resolves constraints.txt on its own.

    pip ignores a constraint for any package the install doesn't pull in, so without this step a
    constraints-only PR for sphinx, tox, virtualenv or pre-commit is never resolved by CI at all.
    """
    job = yaml.safe_load(LINT.read_text())["jobs"]["lint"]
    assert job["name"] == "Code Linting and Formatting"  # a required status check on main
    runs = [s.get("run", "") for s in job["steps"]]
    names = [s.get("name", "") for s in job["steps"]]
    check = [i for i, r in enumerate(runs) if "--dry-run" in r and "-r constraints.txt" in r]
    assert len(check) == 1, runs
    script = runs[check[0]]
    assert "--ignore-installed" in script
    # the declared floor (requires-python >=3.12) and the newest CI Python, wheels only
    assert "for py in 3.12 3.13" in script
    assert '--python-version "$py"' in script
    assert "--only-binary=:all:" in script
    assert check[0] > names.index("Install dependencies")
    assert "continue-on-error" not in job["steps"][check[0]]


def test_action_without_constraints_file_still_installs(tmp_path):
    """A checkout without constraints.txt (the action is generic) installs unconstrained."""
    calls = _run_action_steps(tmp_path, with_constraints=False)
    assert "install -r requirements.txt [PIP_CONSTRAINT=]" in calls
    assert "install -r requirements-dev.txt [PIP_CONSTRAINT=]" in calls
    assert not any("constraints.txt" in c for c in calls)
