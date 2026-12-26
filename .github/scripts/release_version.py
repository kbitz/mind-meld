"""Print pyproject.toml's [project].version for the Release workflow.

release.yml turns this value into a git tag and passes it to later shell
steps, which run with a write token. The version is read with tomllib (exactly
[project].version, not the first ``version = `` line in the file) and must be
strict SemVer MAJOR.MINOR.PATCH with an optional pre-release. Anything else
exits 1 with the reason on stderr and prints nothing on stdout, so the step
fails closed.

Usage: python3 .github/scripts/release_version.py [path/to/pyproject.toml]
"""

import re
import sys
import tomllib

_NUMBER = r"(?:0|[1-9][0-9]*)"
_PRERELEASE_ID = r"(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*)"
# ASCII classes only (no \d) and matched with fullmatch, so full-width digits
# and a trailing newline cannot pass. Build metadata (+...) is rejected.
SEMVER = re.compile(
    rf"{_NUMBER}\.{_NUMBER}\.{_NUMBER}(?:-{_PRERELEASE_ID}(?:\.{_PRERELEASE_ID})*)?"
)


def _fail(reason: str) -> int:
    print(f"release_version.py: {reason}", file=sys.stderr)
    return 1


def main(argv: list[str]) -> int:
    path = argv[1] if len(argv) > 1 else "pyproject.toml"
    try:
        with open(path, "rb") as handle:
            data = tomllib.load(handle)
    except OSError as exc:
        return _fail(f"cannot read {ascii(path)[:80]}: {exc.strerror or type(exc).__name__}")
    # tomllib decodes the bytes as UTF-8 first, so invalid UTF-8 raises
    # UnicodeDecodeError rather than TOMLDecodeError.
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        return _fail(f"{ascii(path)[:80]} is not valid TOML: {ascii(str(exc))[:120]}")
    project = data.get("project")
    version = project.get("version") if isinstance(project, dict) else None
    if version is None:
        return _fail("missing [project].version (dynamic versions are not supported)")
    if not isinstance(version, str):
        return _fail(f"[project].version is not a string ({type(version).__name__})")
    if not SEMVER.fullmatch(version):
        return _fail(
            f"[project].version {ascii(version)[:80]} is not strict SemVer "
            "MAJOR.MINOR.PATCH[-prerelease]"
        )
    print(version)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
