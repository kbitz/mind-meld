"""Release workflow hardening pins.

release.yml runs with ``contents: write``. It used to read the version with
``grep -E '^version = ' pyproject.toml | head -1 | cut -d'"' -f2`` and paste
``${{ steps.ver.outputs.* }}`` straight into later ``run:`` scripts, so a crafted
``version = `` line could inject shell. The version now comes from
``.github/scripts/release_version.py`` (tomllib, exact ``[project].version``,
strict SemVer, fails closed), and step outputs reach the shell only through
``env:``. release.yml cannot run on a PR, so these tests are its regression
evidence.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / ".github" / "scripts" / "release_version.py"
RELEASE_YML = ROOT / ".github" / "workflows" / "release.yml"
CI_YML = ROOT / ".github" / "workflows" / "ci.yml"
WORKFLOWS = (RELEASE_YML, CI_YML)

_RUN_LINE = re.compile(r"^(?P<indent>\s*)(?P<dash>- )?run:(?P<rest>.*)$")
_USES_LINE = re.compile(r"^\s*(- )?uses:")
_PINNED_USES = re.compile(r"\s*(- )?uses: [\w.-]+/[\w.-]+@[0-9a-f]{40} # v\d+\.\d+\.\d+\s*")


def _run_script(path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), str(path)],
        capture_output=True,
        text=True,
        check=False,
    )


def _write_pyproject(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "pyproject.toml"
    path.write_text(body, encoding="utf-8")
    return path


def _run_bodies(text: str) -> list[str]:
    """Every ``run:`` value in a workflow, found by indentation.

    The value is the rest of the ``run:`` line (a plain scalar, or the
    ``|``/``>-`` block indicator) plus every following line that is blank or
    indented deeper than the ``run`` key, which covers block scalars and plain
    multi-line scalars alike.
    """
    lines = text.splitlines()
    bodies: list[str] = []
    i = 0
    while i < len(lines):
        match = _RUN_LINE.match(lines[i])
        if not match:
            i += 1
            continue
        run_column = len(match["indent"]) + (2 if match["dash"] else 0)
        body = [match["rest"]]
        i += 1
        while i < len(lines):
            line = lines[i]
            if line.strip() and len(line) - len(line.lstrip()) <= run_column:
                break
            body.append(line)
            i += 1
        bodies.append("\n".join(body))
    return bodies


def _step_with_id(text: str, step_id: str) -> str:
    """Text of the release.yml step whose ``id:`` is ``step_id``."""
    steps = re.split(r"(?m)^      - ", text)
    matches = [s for s in steps if re.search(rf"(?m)^        id: {re.escape(step_id)}\s*$", s)]
    assert len(matches) == 1, f"release.yml has {len(matches)} steps with id {step_id!r}"
    return matches[0]


def test_release_version_reads_real_pyproject() -> None:
    result = _run_script(ROOT / "pyproject.toml")
    assert result.returncode == 0, result.stderr
    with (ROOT / "pyproject.toml").open("rb") as handle:
        expected = tomllib.load(handle)["project"]["version"]
    assert result.stdout == f"{expected}\n"
    assert result.stdout.strip() == (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    assert result.stderr == ""


def test_release_version_reads_project_table_not_first_version_line(tmp_path: Path) -> None:
    """The old ``grep | head -1`` took the first ``version = `` in any table."""
    path = _write_pyproject(
        tmp_path, '[tool.other]\nversion = "9.9.9"\n\n[project]\nversion = "1.2.3"\n'
    )
    result = _run_script(path)
    assert result.returncode == 0, result.stderr
    assert result.stdout == "1.2.3\n"


@pytest.mark.parametrize("version", ["1.2.3-rc.1", "0.0.0", "10.20.30-alpha.0.x-y"])
def test_release_version_accepts_semver(tmp_path: Path, version: str) -> None:
    result = _run_script(_write_pyproject(tmp_path, f'[project]\nversion = "{version}"\n'))
    assert result.returncode == 0, result.stderr
    assert result.stdout == f"{version}\n"


def _hostile_cases(marker: Path) -> dict[str, str]:
    """TOML documents that must all fail closed (exit 1, nothing on stdout)."""
    project = '[project]\nname = "mind-meld"\n'
    return {
        "command-substitution": f'{project}version = "$(touch {marker})"\n',
        "backticks": f'{project}version = "`touch {marker}`"\n',
        "quote-break": f'{project}version = "1.2.3\\" && touch {marker} #"\n',
        "newline-workflow-command": f'{project}version = "1.2.3\\n::error::x"\n',
        "trailing-newline": f'{project}version = "1.2.3\\n"\n',
        "full-width-digit": f'{project}version = "\uff11.2.3"\n',
        "four-part": f'{project}version = "2.0.3.1"\n',
        "build-metadata": f'{project}version = "2.0.3+local"\n',
        "v-prefix": f'{project}version = "v2.0.3"\n',
        "leading-zero": f'{project}version = "01.2.3"\n',
        "empty-prerelease": f'{project}version = "1.2.3-"\n',
        "not-a-string": f"{project}version = 1\n",
        "no-version": project,
        "dynamic-version": '[project]\nname = "mind-meld"\ndynamic = ["version"]\n',
        "no-project-table": '[tool.other]\nversion = "1.2.3"\n',
        "project-not-a-table": 'project = "1.2.3"\n',
        "invalid-toml": '[project\nversion = "1.2.3"\n',
    }


_HOSTILE_IDS = list(_hostile_cases(Path("marker")))


@pytest.mark.parametrize("case", _HOSTILE_IDS)
def test_release_version_rejects_hostile_or_non_semver(tmp_path: Path, case: str) -> None:
    marker = tmp_path / "pwned"
    path = _write_pyproject(tmp_path, _hostile_cases(marker)[case])
    result = _run_script(path)
    assert result.returncode == 1, (result.stdout, result.stderr)
    assert result.stdout == ""
    assert result.stderr.startswith("release_version.py: ")
    # One line: an escaped value cannot start a new `::command::` log line.
    assert result.stderr.count("\n") == 1, result.stderr
    assert not marker.exists()


def test_release_version_rejects_invalid_utf8_without_traceback(tmp_path: Path) -> None:
    """tomllib raises UnicodeDecodeError (not TOMLDecodeError) on bad bytes."""
    path = tmp_path / "pyproject.toml"
    path.write_bytes(b'[project]\nversion = "1.2.3\xff"\n')
    result = _run_script(path)
    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr.startswith("release_version.py: ")
    assert "is not valid TOML" in result.stderr
    assert result.stderr.count("\n") == 1, result.stderr


def test_release_version_rejects_missing_file(tmp_path: Path) -> None:
    result = _run_script(tmp_path / "absent.toml")
    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr.startswith("release_version.py: cannot read ")


def _ver_step_script() -> str:
    bodies = _run_bodies(_step_with_id(RELEASE_YML.read_text(encoding="utf-8"), "ver"))
    assert len(bodies) == 1, bodies
    # Drop the block indicator line and the common indentation.
    lines = bodies[0].splitlines()[1:]
    indent = min(len(line) - len(line.lstrip()) for line in lines if line.strip())
    return "\n".join(line[indent:] for line in lines) + "\n"


def _run_ver_step(tmp_path: Path, pyproject_text: str) -> tuple[subprocess.CompletedProcess, Path]:
    """Run release.yml's real ``ver`` step body the way Actions does."""
    workspace = tmp_path / "workspace"
    (workspace / ".github" / "scripts").mkdir(parents=True)
    shutil.copy(SCRIPT, workspace / ".github" / "scripts" / SCRIPT.name)
    (workspace / "pyproject.toml").write_text(pyproject_text, encoding="utf-8")
    step = tmp_path / "step.sh"
    step.write_text(_ver_step_script(), encoding="utf-8")
    # The runner's `python3` is whatever is on PATH; pin it to this
    # interpreter so the test does not depend on the host's python3.
    shim_dir = tmp_path / "bin"
    shim_dir.mkdir()
    shim = shim_dir / "python3"
    shim.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n', encoding="utf-8")
    shim.chmod(0o755)
    output = tmp_path / "github_output"
    env = dict(os.environ)
    env["PATH"] = f"{shim_dir}{os.pathsep}{env.get('PATH', '')}"
    env["GITHUB_OUTPUT"] = str(output)
    result = subprocess.run(
        ["bash", "--noprofile", "--norc", "-eo", "pipefail", str(step)],
        cwd=workspace,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    return result, output


def test_ver_step_body_publishes_real_version(tmp_path: Path) -> None:
    real = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    result, output = _run_ver_step(tmp_path, real)
    assert result.returncode == 0, result.stderr
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    assert output.read_text(encoding="utf-8") == f"version={version}\ntag=v{version}\n"
    assert f"Detected version: {version} (tag: v{version})" in result.stdout


@pytest.mark.parametrize("case", ["command-substitution", "backticks", "quote-break"])
def test_ver_step_body_fails_closed_on_hostile_version(tmp_path: Path, case: str) -> None:
    marker = tmp_path / "pwned"
    result, output = _run_ver_step(tmp_path, _hostile_cases(marker)[case])
    assert result.returncode == 1
    annotation = "::error::pyproject.toml [project].version is missing or not strict SemVer"
    assert annotation in result.stdout
    assert "release_version.py: [project].version " in result.stderr
    assert not output.exists() or output.read_text(encoding="utf-8") == ""
    assert not marker.exists()


def test_release_version_step_uses_tomllib_script() -> None:
    bodies = _run_bodies(_step_with_id(RELEASE_YML.read_text(encoding="utf-8"), "ver"))
    assert len(bodies) == 1
    body = bodies[0]
    assert "python3 .github/scripts/release_version.py pyproject.toml" in body
    assert not re.search(r"\bgrep\b", body), body
    assert not re.search(r"\bcut\b", body), body


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda p: p.name)
def test_workflow_run_blocks_contain_no_expressions(workflow: Path) -> None:
    """Step outputs reach the shell through env:, never as ${{ }} in run:."""
    bodies = _run_bodies(workflow.read_text(encoding="utf-8"))
    assert bodies, f"no run: blocks found in {workflow.name}"
    offending = [body for body in bodies if "${{" in body]
    assert offending == [], f"{workflow.name} interpolates expressions in run: {offending}"


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda p: p.name)
def test_workflow_uses_are_pinned_to_full_sha(workflow: Path) -> None:
    """A mutable tag lets an upstream retag run new code with the job's token."""
    lines = workflow.read_text(encoding="utf-8").splitlines()
    uses = [line for line in lines if _USES_LINE.match(line)]
    assert uses, f"no uses: lines found in {workflow.name}"
    unpinned = [line for line in uses if not _PINNED_USES.fullmatch(line)]
    assert unpinned == [], f"{workflow.name} has uses: not pinned to a SHA + # vX.Y.Z"


def test_run_body_extraction_covers_block_and_plain_scalars() -> None:
    """Guard the helper itself: a parsing miss would pass the test above."""
    text = (
        "steps:\n"
        "  - name: a\n"
        "    run: |\n"
        '      echo "${{ steps.x.outputs.y }}"\n'
        "\n"
        "      echo after-blank\n"
        "  - run: >-\n"
        "      echo ${{ github.ref }}\n"
        "  - name: c\n"
        "    run: echo ${{ inputs.z }}\n"
        "    env:\n"
        "      A: ${{ steps.env.outputs.only }}\n"
    )
    bodies = _run_bodies(text)
    assert len(bodies) == 3
    assert all("${{" in body for body in bodies)
    assert "after-blank" in bodies[0]
    assert all("steps.env.outputs.only" not in body for body in bodies)
