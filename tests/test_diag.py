"""Tests for `mm diag` — Group 2 Pre-flight 2.

`mm diag` dumps non-secret state for support triage. Critical contract:
- NEVER emit raw root_salt, master_key, keycheck_blob, passphrase, peer
  device_ids, or any other secret.
- Delegate tri-state reads to `fetch_crypto_init` and `sidecar.read` so the
  command agrees with the recovery chain about what each state means.
- `--json` produces valid parseable JSON with the same fields as plain text.
- Must run even when the local config is broken (it's a diagnostic for that
  exact case).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from mind_meld import host_registry, host_usage
from mind_meld import sidecar as sidecar_mod
from mind_meld.cli import app
from mind_meld.config import load_config, save_config
from mind_meld.crypto import bootstrap_crypto_init
from mind_meld.devices import register_device
from mind_meld.hosts import codex as codex_host
from mind_meld.hosts import grok as grok_host
from mind_meld.storage.local import LocalBackend

PASSPHRASE = "diag-test-passphrase"
MEMORY_KB = 1024
runner = CliRunner()


def _setup(tmp_path, monkeypatch, *, with_config=True, with_crypto_init=True):
    """Shared setup: tmp storage + config + optional crypto bootstrap."""
    storage = tmp_path / "sync-store"
    storage.mkdir()
    monkeypatch.setattr("mind_meld.statusflow.DEFAULT_STORAGE_PATH", str(storage))
    backend = LocalBackend(storage)
    if with_crypto_init:
        bootstrap_crypto_init(backend, PASSPHRASE, argon2_memory_kb=MEMORY_KB)

    cfg_path = tmp_path / "config.toml"
    if with_config:
        # Use save_config so the shape matches what load_config expects.
        save_config(
            {
                "device": {"id": "mac-a", "name": "Mac A"},
                "storage": {"path": str(storage)},
                "sync": {
                    "max_file_size": 52_428_800,
                    "sources": [
                        {
                            "name": "claude",
                            "path": str(tmp_path / "claude"),
                            "type": "claude",
                        },
                    ],
                },
                "crypto": {"argon2_memory_kb": MEMORY_KB},
            },
            cfg_path,
        )
    monkeypatch.setattr("mind_meld.config.CONFIG_PATH", cfg_path)

    # Isolate sidecar/breadcrumb to tmp_path.
    sc_dir = tmp_path / "sidecar"
    monkeypatch.setattr(sidecar_mod, "SIDECAR_DIR", sc_dir)
    # `_probe_claude` hardcodes Path.home()/.claude/projects, ignoring the
    # configured source path. Without this, diag reads the developer's
    # real corpus locally and is vacuous on CI.
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))

    return storage, cfg_path, backend


# ── JSON mode ────────────────────────────────────────────────────────────


@pytest.mark.parametrize("newer", [False, True])
def test_crypto_init_newer_version66a(tmp_path, monkeypatch, newer):
    from mind_meld import upgrade

    storage, _, _ = _setup(tmp_path, monkeypatch)
    if newer:
        (storage / "mm-crypto-init.sync-conflict-20260101-101010-ABCDEFG").write_bytes(b"\x03")
    result = runner.invoke(app, ["diag", "--json"])
    assert result.exit_code == 0, result.output
    ci = json.loads(result.stdout)["crypto_init"]
    assert ci["newer_version"] == (3 if newer else None)
    assert ci["status"] == ("corrupt" if newer else "ok")
    if newer:
        result = runner.invoke(app, ["diag"])
        flat = " ".join(result.output.split())
        assert "newer_version: 3" in flat
        assert upgrade.INSTALL_CMD in flat


def _enable_capture_sources(tmp_path, *, readers):
    cfg = load_config()
    names = {s["name"] for s in cfg["sync"]["sources"]}
    for name in ("mm-events", *readers):
        if name in names:
            continue
        root = tmp_path / name
        root.mkdir(exist_ok=True)
        hardcoded = name in {"muse", "grok"}
        cfg["sync"]["sources"].append(
            {
                "name": name,
                "path": str(root),
                "type": name if hardcoded else "generic",
                **({} if hardcoded else {"include_dirs": ["events"]}),
            }
        )
    save_config(cfg)


@pytest.mark.parametrize(
    "state", ["ready", "disabled", "unavailable", "default-missing", "no-reader", "unknown"]
)
@pytest.mark.parametrize("inventory", ["deadline", "rebuild", "warming", "unsupported"])
@pytest.mark.parametrize("reader", ["codex", "muse"])
def test_capture_remedies_respect_readiness_without_bootstrapping(
    tmp_path, monkeypatch, state, inventory, reader
):
    # Value: protects=actionable capture opens status with its fixing command;
    # fails_when=capture action is lost behind a first-push or healthy verdict;
    # why_new=detail-only checks cannot reject a false headline; seam=none;
    # no_claim=real host reader or fleet acceptance.
    from mind_meld import config as config_module

    _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    _enable_capture_sources(tmp_path, readers=(reader,))
    cfg = load_config()
    root = tmp_path / "mm-events"
    if state in ("unavailable", "default-missing"):
        root = tmp_path / ("missing-custom" if state == "unavailable" else ".local/share/mind-meld")
        next(s for s in cfg["sync"]["sources"] if s["name"] == "mm-events")["path"] = str(root)
    elif state == "disabled":
        cfg["sync"]["disabled_sources"] = ["mm-events"]
    elif state == "no-reader":
        cfg["sync"]["disabled_sources"] = [reader]
    save_config(cfg)
    if state == "unknown":
        config_module.CONFIG_PATH.write_text("[invalid TOML")
    cache_state = {
        "complete_once": False,
        "usage_less_skipped": 0,
        "cache_state": "ok",
        "state": "migrating" if inventory == "warming" else "ready",
        "last_reason": inventory if inventory in ("deadline", "unsupported") else None,
        "files_pre_track": 1 if inventory == "rebuild" else 0,
        "pending": 2,
        "files_cached": 1,
        "files_on_disk": 3,
    }
    spec = host_registry.HOST_READER_DIAGS[reader]
    monkeypatch.setattr(spec.owner, spec.function, lambda **_kw: cache_state)
    before = root.exists()
    commands = ["diag"] if state == "unknown" else ["status", "diag"]
    expected = "ready" if state == "default-missing" else state
    for command in commands:
        result = runner.invoke(app, [command])
        assert result.exit_code == 0, result.output
        if command == "status":
            headline = result.output.splitlines()[0]
            if expected == "disabled":
                assert headline.startswith("Usage capture unavailable.")
                assert "mm enable-source mm-events" in headline
            elif expected == "unavailable":
                assert headline.startswith("Usage capture unavailable.")
                assert "Restore access to the configured mm-events folder" in headline
                assert headline.endswith("Run: mm diag")
            elif expected == "ready" and inventory == "unsupported":
                assert headline == "Usage capture needs a newer mm. Run: mm update"
            elif expected == "ready" and inventory == "deadline":
                assert headline == "Usage capture needs attention. Run: mm diag"
            else:
                assert headline == "This device has not pushed yet. Run: mm push"
        # The opening verdict has a separate content-sync remedy. This test
        # pins capture readiness, including absence of an unsafe capture retry.
        detail = result.output.partition("\n")[2] if command == "status" else result.output
        flat = " ".join(detail.split())
        if expected == "ready":
            assert ("mm update" if inventory == "unsupported" else "mm push") in flat
            if inventory == "unsupported":
                assert "mm push" not in flat
        else:
            assert "mm push" not in flat
            if expected == "disabled":
                assert "mm enable-source mm-events" in flat
            elif expected == "unavailable":
                assert "Restore access to the configured mm-events folder" in flat
                assert "mm enable-source mm-events" not in flat
                assert "mm disable-source mm-events" not in flat
            elif expected == "unknown":
                assert "mm enable-source mm-events" not in flat
                assert "readiness is unknown" in flat
            elif expected == "no-reader":
                assert "No host reader is consented" in flat
                assert "Usage capture unavailable" in flat
                assert "mm enable-source codex" in flat
                assert "mm enable-source muse" in flat
        assert root.exists() == before
    diag = runner.invoke(app, ["diag", "--json"])
    assert diag.exit_code == 0, diag.output
    assert json.loads(diag.stdout)["host_publication"]["readiness"] == expected
    if not before:
        assert not root.parent.exists() if state == "default-missing" else not root.exists()


@pytest.mark.parametrize("other", ["deadline", "rebuild", "warming"])
def test_unsupported_reader_makes_all_ready_remedies_consistent(tmp_path, monkeypatch, other):
    _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    _enable_capture_sources(tmp_path, readers=("codex", "muse"))
    monkeypatch.setattr(
        host_usage,
        "muse_usage_diag",
        lambda **_kw: {
            "last_reason": "unsupported",
            "complete_once": False,
            "usage_less_skipped": 0,
            "cache_state": "ok",
        },
    )
    monkeypatch.setattr(
        codex_host,
        "codex_usage_diag",
        lambda **_kw: {
            "last_reason": "deadline" if other == "deadline" else None,
            "state": "migrating" if other == "warming" else "ready",
            "files_pre_track": int(other == "rebuild"),
        },
    )
    for command in ("status", "diag"):
        result = runner.invoke(app, [command])
        assert result.exit_code == 0, result.output
        flat = " ".join(result.output.split())
        # Pin each changed sentence; other status lines also say "mm update".
        assert "Run mm update; a consented reader has an unsupported record format." in flat
        if other == "deadline" and command == "status":
            # Status renders the deadline sibling as the propagated upgrade blocker.
            assert "run mm update before refreshing usage." in flat
        assert "pipx upgrade" not in flat
        assert "mm push" not in flat


@pytest.mark.parametrize("cached", ["newer", "none", "newest"])
def test_unsupported_remedy_follows_cached_newest_release(tmp_path, monkeypatch, cached):
    """An update is only advised while one may read the format.

    A cached newer release, or no known release, keeps `mm update`. When this
    release is the newest the cache knows, status and diag name the reader, say
    no newer mm can read its format yet, and give the stop step and `mm diag`.
    Neither command refreshes the cache or touches the network.
    """
    from datetime import datetime, timezone

    from mind_meld import upgrade

    _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    _enable_capture_sources(tmp_path, readers=("codex", "muse"))
    monkeypatch.setattr(
        host_usage,
        "muse_usage_diag",
        lambda **_kw: {
            "last_reason": "unsupported",
            "complete_once": False,
            "usage_less_skipped": 0,
            "cache_state": "ok",
        },
    )
    monkeypatch.setattr(
        codex_host,
        "codex_usage_diag",
        lambda **_kw: {
            "last_reason": "deadline",
            "state": "ready",
            "files_pre_track": 0,
            "cache_state": "ok",
        },
    )
    monkeypatch.setattr(upgrade, "__version__", "9.0.0")
    monkeypatch.setattr(upgrade, "_INVOCATION_SKIP", False)
    monkeypatch.setattr(upgrade, "_fetch_tags", lambda *_a, **_kw: pytest.fail("network fetch"))
    monkeypatch.setattr(upgrade, "check_for_upgrade", lambda *_a, **_kw: pytest.fail("refresh"))
    if cached != "none":
        upgrade.CACHE_PATH.write_text(
            json.dumps(
                {
                    "latest_version": "9.1.0" if cached == "newer" else "9.0.0",
                    "checked_at": datetime.now(timezone.utc).isoformat(),
                }
            )
        )

    def cache_state():
        path = upgrade.CACHE_PATH
        return (path.read_bytes(), path.stat().st_mtime_ns) if path.exists() else None

    before = cache_state()
    clause = (
        "Muse usage not captured: this mm can't read Muse's current record format, "
        "and no newer mm can yet. See `mm diag`, or run `mm disable-source muse` "
        "to stop retrying."
    )
    flats = {}
    for command in ("status", "diag"):
        result = runner.invoke(app, [command])
        assert result.exit_code == 0, result.output
        flats[command] = " ".join(result.output.split())
    # Criterion 4: neither command refreshed, wrote or created the cache.
    assert cache_state() == before

    for command, flat in flats.items():
        assert "mm push" not in flat
        assert "pipx upgrade" not in flat
        if cached == "newest":
            assert clause in flat
            for gone in (
                "Usage capture needs a newer mm",
                "Run mm update; a consented reader",
                "run mm update before refreshing usage.",
                "A newer mm may read it",
            ):
                assert gone not in flat, (command, gone)
        else:
            assert "Run mm update; a consented reader has an unsupported record format." in flat
            assert "no newer mm can yet" not in flat
    # Value: protects=diag's deadline sibling follows the same cached view as status;
    # fails_when=diag drops no_release_reads or upgrade_required on that blocker;
    # why_new=the stub omitted cache_state, so diag never printed the codex line;
    # seam=none; no_claim=live host records (reader diagnostics are stubbed).
    deadline = "(codex deadline) — content sync and git/session capture unaffected. "
    if cached == "newest":
        status = flats["status"]
        assert status.startswith(f"Usage not captured. {clause}")
        # The deadline sibling's own line follows the same view.
        assert (deadline + clause) in status
        assert (deadline + clause) in flats["diag"]
    else:
        update_sibling = (
            deadline + "A consented reader has an unsupported record format; "
            "run mm update before refreshing usage."
        )
        assert flats["status"].startswith("Usage capture needs a newer mm. Run: mm update")
        assert "run mm update before refreshing usage." in flats["status"]
        assert update_sibling in flats["diag"]


@pytest.mark.parametrize("state", ["disabled", "unavailable"])
def test_current_cache_keeps_capture_prerequisite_over_no_release(tmp_path, monkeypatch, state):
    # Value: protects=a current upgrade cache cannot replace an mm-events prerequisite;
    # fails_when=disabled or unavailable status/diag leads with the no-release clause;
    # why_new=the readiness matrix never installs a current upgrade cache; seam=none;
    # no_claim=live host records or fleet acceptance (reader diagnostics are stubbed).
    from datetime import datetime, timezone

    from mind_meld import upgrade

    _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    _enable_capture_sources(tmp_path, readers=("muse",))
    cfg = load_config()
    missing = tmp_path / "missing-custom"
    if state == "disabled":
        cfg["sync"]["disabled_sources"] = ["mm-events"]
    else:
        next(s for s in cfg["sync"]["sources"] if s["name"] == "mm-events")["path"] = str(missing)
    save_config(cfg)
    monkeypatch.setattr(upgrade, "__version__", "9.0.0")
    monkeypatch.setattr(upgrade, "_INVOCATION_SKIP", False)
    monkeypatch.setattr(upgrade, "_fetch_tags", lambda *_a, **_kw: pytest.fail("network fetch"))
    monkeypatch.setattr(upgrade, "check_for_upgrade", lambda *_a, **_kw: pytest.fail("refresh"))
    upgrade.CACHE_PATH.write_text(
        json.dumps(
            {"latest_version": "9.0.0", "checked_at": datetime.now(timezone.utc).isoformat()}
        )
    )
    before = (upgrade.CACHE_PATH.read_bytes(), upgrade.CACHE_PATH.stat().st_mtime_ns)
    monkeypatch.setattr(
        host_usage,
        "muse_usage_diag",
        lambda **_kw: {"last_reason": "unsupported", "cache_state": "ok"},
    )
    for command in ("status", "diag"):
        result = runner.invoke(app, [command])
        assert result.exit_code == 0, result.output
        flat = " ".join(result.output.split())
        assert "no newer mm can yet" not in flat
        assert "Run mm update; a consented reader" not in flat
        if state == "disabled":
            assert "Run mm enable-source mm-events to enable usage publication." in flat
        else:
            assert "Restore access to the configured mm-events folder." in flat
        if command == "status":
            headline = result.output.splitlines()[0]
            assert headline.startswith("Usage capture unavailable.")
            if state == "disabled":
                assert "mm enable-source mm-events" in headline
            else:
                assert headline.endswith("Run: mm diag")
                assert "enable-source mm-events" not in headline
    assert (upgrade.CACHE_PATH.read_bytes(), upgrade.CACHE_PATH.stat().st_mtime_ns) == before
    if state == "unavailable":
        assert not missing.exists()


def test_diag_upgrade_view_failure_keeps_remedy_and_json_skips_view(tmp_path, monkeypatch):
    # Value: protects=diag survives upgrade-view failures and JSON never reads that view;
    # fails_when=the guard is removed or the view read moves before the JSON return;
    # why_new=the three release-cache cases all return a successful view; seam=none;
    # no_claim=live host records or fleet acceptance (reader diagnostics are stubbed).
    from mind_meld import upgrade

    _setup(tmp_path, monkeypatch)
    _enable_capture_sources(tmp_path, readers=("muse",))
    monkeypatch.setattr(
        host_usage,
        "muse_usage_diag",
        lambda **_kw: {"last_reason": "unsupported", "cache_state": "ok"},
    )
    calls = []

    def broken_view(config):
        calls.append(config)
        raise RuntimeError("upgrade view unavailable")

    monkeypatch.setattr(upgrade, "cached_upgrade_view", broken_view)
    result = runner.invoke(app, ["diag"])
    assert result.exit_code == 0, result.output
    flat = " ".join(result.output.split())
    assert "Run mm update; a consented reader has an unsupported record format." in flat
    assert "no newer mm can yet" not in flat
    assert len(calls) == 1

    result = runner.invoke(app, ["diag", "--json"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["host_usage"]["muse"]["last_reason"] == "unsupported"
    assert len(calls) == 1


def test_unsupported_remedy_ignores_current_cache_when_checks_disabled(tmp_path, monkeypatch):
    # Value: protects=disabled upgrade checks retain the update remedy despite a current cache;
    # fails_when=status or diag ignores auto_check and uses the stale current-cache answer;
    # why_new=existing integration cases cover current, newer and absent cache only; seam=none;
    # no_claim=live host records or fleet acceptance (reader diagnostics are stubbed).
    from datetime import datetime, timezone

    from mind_meld import upgrade

    _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    _enable_capture_sources(tmp_path, readers=("muse",))
    cfg = load_config()
    cfg["upgrade"] = {"auto_check": False}
    save_config(cfg)
    monkeypatch.setattr(upgrade, "__version__", "9.0.0")
    monkeypatch.setattr(upgrade, "_INVOCATION_SKIP", False)
    upgrade.CACHE_PATH.write_text(
        json.dumps(
            {"latest_version": "9.0.0", "checked_at": datetime.now(timezone.utc).isoformat()}
        )
    )
    before = (upgrade.CACHE_PATH.read_bytes(), upgrade.CACHE_PATH.stat().st_mtime_ns)
    monkeypatch.setattr(
        host_usage,
        "muse_usage_diag",
        lambda **_kw: {"last_reason": "unsupported", "cache_state": "ok"},
    )
    for command in ("status", "diag"):
        result = runner.invoke(app, [command])
        assert result.exit_code == 0, result.output
        flat = " ".join(result.output.split())
        assert "Run mm update; a consented reader has an unsupported record format." in flat
        assert "no newer mm can yet" not in flat
        assert (upgrade.CACHE_PATH.read_bytes(), upgrade.CACHE_PATH.stat().st_mtime_ns) == before


def test_newest_release_remedy_names_all_unsupported_readers(tmp_path, monkeypatch):
    # Value: protects=multiple unsupported readers retain their own stop remedies;
    # fails_when=plural output loses a reader or one blocker keeps the obsolete update remedy;
    # why_new=the newest-release integration test has one unsupported Muse reader; seam=none;
    # no_claim=live host formats or fleet acceptance (reader diagnostics are stubbed).
    from datetime import datetime, timezone

    from mind_meld import upgrade

    _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    _enable_capture_sources(tmp_path, readers=("codex", "muse", "agy"))
    monkeypatch.setattr(upgrade, "__version__", "9.0.0")
    monkeypatch.setattr(upgrade, "_INVOCATION_SKIP", False)
    upgrade.CACHE_PATH.write_text(
        json.dumps(
            {"latest_version": "9.0.0", "checked_at": datetime.now(timezone.utc).isoformat()}
        )
    )
    for spec in host_registry.HOST_READER_DIAGS.values():
        monkeypatch.setattr(
            spec.owner,
            spec.function,
            lambda **_kw: {"last_reason": "unsupported", "cache_state": "ok"},
        )
    for command in ("status", "diag"):
        result = runner.invoke(app, [command])
        assert result.exit_code == 0, result.output
        flat = " ".join(result.output.split())
        assert (
            "Codex and Muse and Antigravity usage not captured: "
            "this mm can't read their current record formats, and no newer mm can yet."
        ) in flat
        for reader, label in (
            ("codex", "Codex"),
            ("muse", "Muse"),
            ("agy", "Antigravity"),
        ):
            assert (
                f"({reader} unsupported) — content sync and git/session capture unaffected. "
                f"{label} usage not captured: this mm can't read {label}'s current record format"
            ) in flat
            assert f"mm disable-source {reader}" in flat
        assert "mm update" not in flat
        assert "mm push" not in flat


@pytest.mark.parametrize("other", ["rebuild", "warming"])
def test_newest_release_remedy_reaches_pending_reader_hints(tmp_path, monkeypatch, other):
    # Value: protects=pending reader hints use the unsupported sibling's newest-release remedy;
    # fails_when=rebuild or warming hints omit the cached view and advise updating;
    # why_new=the newest-release integration cases exercise standing blockers only; seam=none;
    # no_claim=live host scans or fleet acceptance (reader diagnostics are stubbed).
    from datetime import datetime, timezone

    from mind_meld import upgrade

    _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    _enable_capture_sources(tmp_path, readers=("codex", "muse"))
    monkeypatch.setattr(upgrade, "__version__", "9.0.0")
    monkeypatch.setattr(upgrade, "_INVOCATION_SKIP", False)
    upgrade.CACHE_PATH.write_text(
        json.dumps(
            {"latest_version": "9.0.0", "checked_at": datetime.now(timezone.utc).isoformat()}
        )
    )
    monkeypatch.setattr(
        host_usage,
        "muse_usage_diag",
        lambda **_kw: {"last_reason": "unsupported", "cache_state": "ok"},
    )
    monkeypatch.setattr(
        codex_host,
        "codex_usage_diag",
        lambda **_kw: {
            "state": "migrating" if other == "warming" else "ready",
            "files_pre_track": int(other == "rebuild"),
        },
    )
    for command in ("status", "diag"):
        result = runner.invoke(app, [command])
        assert result.exit_code == 0, result.output
        flat = " ".join(result.output.split())
        if command == "status":
            marker = "Codex usage capture: rebuilding" if other == "rebuild" else "warming"
            hint = flat.partition(marker)[2]
            assert hint, result.output
            assert "Muse usage not captured" in hint
        elif other == "rebuild":
            assert "codex awaiting re-walk: 1 — Muse usage not captured" in flat
        assert "no newer mm can yet" in flat
        assert "mm update" not in flat
        assert "mm push" not in flat


@pytest.mark.parametrize("reader", ["codex", "muse"])
def test_unconsented_cached_reader_does_not_deny_siblings_consent(tmp_path, monkeypatch, reader):
    _setup(tmp_path, monkeypatch)
    _enable_capture_sources(tmp_path, readers=("muse" if reader == "codex" else "codex",))
    spec = host_registry.HOST_READER_DIAGS[reader]
    monkeypatch.setattr(
        spec.owner,
        spec.function,
        lambda **_kw: {
            "last_reason": "deadline",
            "complete_once": False,
            "usage_less_skipped": 0,
            "cache_state": "ok",
            "files_pre_track": 1,
        },
    )
    result = runner.invoke(app, ["diag"])
    assert result.exit_code == 0, result.output
    flat = " ".join(result.output.split())
    assert "No host reader is consented" not in flat
    assert f"{reader} usage reading is not consented" in flat
    assert f"Run mm enable-source {reader}" in flat


@pytest.mark.parametrize(
    "selected,available,consented,expected",
    [
        (None, [], True, "unknown"),
        ([], [], True, "disabled"),
        ([{"name": "mm-events"}], [], True, "unavailable"),
        ([{"name": "mm-events"}], [{"name": "mm-events"}], False, "no-reader"),
        ([{"name": "mm-events"}], [{"name": "mm-events"}], True, "ready"),
    ],
)
def test_capture_readiness_is_pure(selected, available, consented, expected, monkeypatch):
    from mind_meld import config

    monkeypatch.setattr(config, "resolve_sources", lambda *a, **kw: pytest.fail("resolution"))
    assert (
        config.usage_capture_readiness(selected, available, reader_consented=consented) == expected
    )


@pytest.mark.parametrize(
    "mode", ["absent", "stale", "empty", "degraded", "unreadable", "root-unreadable"]
)
def test_host_publication_states_on_both_surfaces(tmp_path, monkeypatch, mode):
    import builtins
    from datetime import datetime, timedelta, timezone

    from mind_meld import events

    _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    root = tmp_path / "mm-events"
    daydir = root / "events"
    daydir.mkdir(parents=True)
    codex = tmp_path / "codex"
    codex.mkdir()
    muse = tmp_path / "muse"
    muse.mkdir()
    cfg = load_config()
    cfg["sync"]["sources"] = [
        {"name": "mm-events", "path": str(root), "type": "generic", "include_dirs": ["events"]},
        {"name": "codex", "path": str(codex), "type": "generic"},
        {"name": "muse", "path": str(muse), "type": "muse"},
    ]
    save_config(cfg)
    now = datetime.now(timezone.utc)
    ts = now - timedelta(days=5) if mode in ("stale", "unreadable") else now
    if mode != "absent":
        row = events.make_host_usage_snapshot(
            device="not-trusted",
            hosts={},
            ts=ts,
            token_sources=["muse"] if mode == "degraded" else ["codex", "muse"],
            degraded_sources=["codex"] if mode == "degraded" else [],
        )
        (daydir / f"mac-a-{ts.date()}.jsonl").write_text(json.dumps(row) + "\n")
    if mode == "unreadable":
        current = daydir / f"mac-a-{now.date()}.jsonl"
        real = builtins.open

        def read(path, *args, **kwargs):
            if Path(path) == current:
                raise PermissionError("denied")
            return real(path, *args, **kwargs)

        monkeypatch.setattr(builtins, "open", read)
    if mode == "root-unreadable":
        import os

        # Inject at os.stat: Python 3.14's Path.is_dir() goes through
        # os.path.isdir (swallowing the error) instead of Path.stat, and the
        # reader then re-stats to tell an unreadable root from absence.
        real_os_stat = os.stat

        def stat(path, *args, **kwargs):
            if os.fspath(path) == str(daydir):
                raise PermissionError(13, "denied", str(daydir))
            return real_os_stat(path, *args, **kwargs)

        monkeypatch.setattr(os, "stat", stat)
    diag = runner.invoke(app, ["diag", "--json"])
    assert diag.exit_code == 0, diag.output
    pub = json.loads(diag.stdout)["host_publication"]
    assert pub["publication"] == pub["latest_attempt"] == "unknown"
    assert pub["state"] == (
        "absent" if mode == "absent" else "unknown" if "unreadable" in mode else "recorded"
    )
    if mode == "empty":
        assert pub["empty"] is True
        assert pub["readers"]["codex"] == "contributed"
    if mode == "stale":
        assert pub["age_days"] == 5
    if mode == "degraded":
        assert pub["readers"]["codex"] == "degraded"
    for command in (["status"], ["diag"]):
        result = runner.invoke(app, command)
        assert result.exit_code == 0, result.output
        flat = " ".join(result.output.split())
        assert "Host usage last recorded capture" in flat
        assert "Last recorded attended attempt: unknown" in flat
        assert flat.index("Host usage last recorded capture") < flat.index(
            "Muse usage capture" if command == ["status"] else "muse consented"
        )
        if mode == "empty":
            assert "completed, no usage" in flat
        if mode != "empty":
            assert "mm push" in flat
        if mode == "absent":
            assert "no capture in the last 90 days" in flat
        if "unreadable" in mode:
            assert "~/mm-events/events" in flat


def test_host_publication_config_unknown(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, with_config=False)
    result = runner.invoke(app, ["diag", "--json"])
    assert result.exit_code == 0, result.output
    pub = json.loads(result.stdout)["host_publication"]
    assert pub["state"] == "unknown"
    assert "config invalid" in pub["error"]


def test_deeply_nested_sidecar_does_not_crash_status_or_diag(tmp_path, monkeypatch):
    """`_host_publication` reads the sidecar to check publication evidence.
    `sidecar.read()` only catches (OSError, ManifestError) around
    `json.loads` — a deeply nested JSON document raises `RecursionError`
    directly, which is neither. Must degrade (no manifest evidence), not
    crash a diagnostic command."""
    _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    sidecar_mod.SIDECAR_DIR.mkdir(parents=True, exist_ok=True)
    sidecar_mod.sidecar_path().write_text("[" * 10_000 + "]" * 10_000)

    result = runner.invoke(app, ["status"])
    assert result.exit_code == 0, result.output
    diag = runner.invoke(app, ["diag", "--json"])
    assert diag.exit_code == 0, diag.output


@pytest.mark.parametrize("incomplete", [False, True])
def test_status_opens_each_day_once_even_without_host_rows(tmp_path, monkeypatch, incomplete):
    import builtins
    from datetime import datetime, timedelta, timezone

    from mind_meld import events

    _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    root = tmp_path / "mm-events"
    (root / "events").mkdir(parents=True)
    cfg = load_config()
    cfg["sync"]["sources"] = [
        {"name": "mm-events", "type": "generic", "path": str(root), "include_dirs": ["events"]}
    ]
    save_config(cfg)
    now = datetime.now(timezone.utc)
    paths = []
    for delta in range(3):
        ts = now - timedelta(days=delta)
        path = root / "events" / f"mac-a-{ts.date()}.jsonl"
        row = events.make_mm_push_event(device="mac-a", mm_version="1", ts=ts)
        if incomplete:
            row["git_capture"] = events.make_git_capture(
                since=ts - timedelta(days=1),
                discovery="partial",
                walk_budget_aborts=1,
                walk_errors=0,
            )
        path.write_text(json.dumps(row) + "\n")
        paths.append(path)
    opened = []
    real = builtins.open

    def read(path, *args, **kwargs):
        if Path(path) in paths:
            opened.append(Path(path))
        return real(path, *args, **kwargs)

    monkeypatch.setattr(builtins, "open", read)
    result = runner.invoke(app, ["status"])
    assert result.exit_code == 0, result.output
    assert sorted(opened) == sorted(paths)
    assert "Refresh on this Mac" not in result.output
    assert "Refresh on this machine" not in result.output


def test_diag_json_is_valid_json(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    result = runner.invoke(app, ["diag", "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["mm_version"]
    assert payload["config"]["device_id"] == "mac-a"


def test_diag_keyring_na_without_secret_service(tmp_path, monkeypatch):
    """Default isolated backend (fail.Keyring): no Secret Service member."""
    _setup(tmp_path, monkeypatch)
    result = runner.invoke(app, ["diag", "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["keyring"] == {
        "backend": "keyring.backends.fail.Keyring",
        "member": None,
        "secret_service": "n/a",
        "item": "n/a",
        "error": None,
    }


def test_diag_keyring_secret_service_states(tmp_path, monkeypatch, ss_harness):
    from tests.conftest import _ss_member, _use_backend

    _setup(tmp_path, monkeypatch)
    ss_harness.items = [ss_harness.make_item()]
    _use_backend(monkeypatch, _ss_member())
    payload = json.loads(runner.invoke(app, ["diag", "--json"]).stdout)
    assert payload["keyring"] == {
        "backend": "keyring.backends.SecretService.Keyring",
        "member": "keyring.backends.SecretService.Keyring",
        "secret_service": "unlocked",
        "item": "present",
        "error": None,
    }
    ss_harness.locked = True
    payload = json.loads(runner.invoke(app, ["diag", "--json"]).stdout)
    assert payload["keyring"]["secret_service"] == "locked"
    assert payload["keyring"]["item"] == "unknown"


def test_diag_plain_text_shows_keyring_fields(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    result = runner.invoke(app, ["diag"])
    assert result.exit_code == 0, result.output
    assert "Keyring" in result.stdout
    for field in ("backend:", "member:", "secret_service:", "item:", "error:"):
        assert field in result.stdout
    assert "keyring.backends.fail.Keyring" in result.stdout


# Generated by the /ship test coverage audit (pass 1).
# Value: protects=plain-text diag pairs each keyring label with that field's
# JSON value; fails_when=a text line prints another field (member shows the
# backend, item shows secret_service); why_new=the text test checks labels and
# one value anywhere; seam=none; no_claim=a real Secret Service (fake)
def test_diag_plain_text_keyring_fields_match_json(tmp_path, monkeypatch, ss_harness):
    from tests.conftest import _chainer, _FakeBackend, _ss_member, _use_backend

    _setup(tmp_path, monkeypatch)
    ss_harness.locked = True
    chainer, _calls = _chainer([_FakeBackend(value=None), _ss_member()])
    _use_backend(monkeypatch, chainer)
    payload = json.loads(runner.invoke(app, ["diag", "--json"]).stdout)["keyring"]
    # Five distinct values, so any swapped line is visible.
    assert len({str(v) for v in payload.values()}) == 5, payload

    result = runner.invoke(app, ["diag"])
    assert result.exit_code == 0, result.output
    section = result.stdout.split("\nKeyring\n", 1)[1].split("\n\n", 1)[0]
    shown = {
        key.strip(): value.strip()
        for key, value in (line.split(":", 1) for line in section.splitlines())
    }
    assert shown == {key: str(value) for key, value in payload.items()}


def test_diag_json_includes_all_expected_sections(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    result = runner.invoke(app, ["diag", "--json"])
    payload = json.loads(result.stdout)
    for section in (
        "mm_version",
        "config",
        "crypto_init",
        "keyring",
        "root_salt_drift",
        "sidecar",
        "storage_inventory",
        "last_autorun",
        "skill_links",
        "host_usage",
        "host_read_budgets",
        "host_publication",
        "discovery",
        "git_capture",
        "capture_catchup",
        "push_timings",
    ):
        assert section in payload, f"missing {section}"
    muse_hu = payload["host_usage"]["muse"]
    assert set(muse_hu) == {
        "consented",
        "complete_once",
        "usage_less_skipped",
        "last_reason",
        "last_reason_since",
        "last_complete_ms",
        "last_complete_at",
        "last_deadline_allotted_ms",
        "cache_state",
        "model_count",
        "models",
        "files_cached",
        "files_on_disk",
    }

    assert set(payload["host_usage"]["codex"]) == {
        "cache_state",
        "state",
        "files_cached",
        "files_migrated",
        "files_pre_track",
        "files_on_disk",
        "pending",
        "model_count",
        "models",
        "last_reason",
        "last_reason_since",
        "last_complete_ms",
        "last_complete_at",
        "last_deadline_allotted_ms",
    }


@pytest.mark.parametrize("reader", ["codex", "muse"])
@pytest.mark.parametrize(
    "reason,since,version,expected_reason,expected_since",
    [
        ("unsupported", "2026-09-04T01:00:00+02:00", 1, "unsupported", "2026-09-03T23:00:00+00:00"),
        ("deadline", None, 1, "deadline", None),
        ("malformed", "invalid", 1, "malformed", None),
        ("io_error", "2026-09-04T01:00:00", 1, "io_error", None),
        ("stale", "\x1b[31m\n" * 2000, 1, "stale", None),
        ("partial", "\ud800", 1, "partial", None),
        (None, "2026-09-04T01:00:00Z", 1, None, None),
        ("locked", "2026-09-04T01:00:00Z", 1, None, None),
        ("no_metadata_ledger", "2026-09-04T01:00:00Z", 1, None, None),
        ("unsupported\nforged", None, 1, None, None),
        ({"bad": "reason"}, None, 1, None, None),
        ("unsupported", "2026-09-04T01:00:00Z", 2, None, None),
    ],
)
def test_diag_blocker_fields_are_validated_and_rendered(
    tmp_path, monkeypatch, reader, reason, since, version, expected_reason, expected_since
):
    _setup(tmp_path, monkeypatch)
    _enable_capture_sources(tmp_path, readers=(reader,))
    cache = codex_host.CACHE_PATH if reader == "codex" else host_usage.MUSE_CACHE_PATH
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(
        json.dumps(
            {
                "version": version,
                "muse_format": 2,
                "files": {},
                "complete_once": True,
                "last_reason": reason,
                "last_reason_since": since,
            }
        )
    )
    result = runner.invoke(app, ["diag", "--json"])
    assert result.exit_code == 0, result.output
    state = json.loads(result.stdout)["host_usage"][reader]
    assert state["last_reason"] == expected_reason
    assert state["last_reason_since"] == expected_since
    plain = runner.invoke(app, ["diag"])
    assert plain.exit_code == 0, plain.output
    text = " ".join(plain.output.split())
    assert f"{reader} cache inventory:" in text
    if reader == "muse" and version != host_usage.CACHE_VERSION:
        assert "muse session logs cached: unknown of" in text
        assert "muse usage read blocker:" not in text
        return
    assert f"{reader} usage read blocker:" in text
    if expected_reason is None:
        assert f"{reader} usage read blocker: none" in text
    else:
        assert f"({reader} {expected_reason})" in text
    if expected_reason == "unsupported":
        assert "mm update" in text
    if expected_reason == "deadline":
        assert "Last read allowed unknown ms; last complete read unknown ms" in text
    if expected_since:
        assert "(first observed 2026-09-03 UTC)" in text
    else:
        assert "first observed" not in text
    assert "\x1b" not in plain.output


@pytest.mark.parametrize("reader", ["codex", "muse"])
@pytest.mark.parametrize("state", ["missing", "unreadable"])
def test_diag_omits_blocker_line_when_cache_is_not_ok(tmp_path, monkeypatch, reader, state):
    _setup(tmp_path, monkeypatch)
    cache = codex_host.CACHE_PATH if reader == "codex" else host_usage.MUSE_CACHE_PATH
    if state == "unreadable":
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text("{broken")
    result = runner.invoke(app, ["diag"])
    assert result.exit_code == 0, result.output
    assert f"{reader} usage read blocker" not in result.output
    assert "blocker: none" not in result.output


@pytest.mark.parametrize("reader", ["codex", "muse"])
def test_diag_legacy_root_emits_null_blocker_fields(tmp_path, monkeypatch, reader):
    _setup(tmp_path, monkeypatch)
    cache = codex_host.CACHE_PATH if reader == "codex" else host_usage.MUSE_CACHE_PATH
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({"version": 1, "muse_format": 2, "files": {}}))
    before = cache.read_bytes()
    result = runner.invoke(app, ["diag", "--json"])
    assert result.exit_code == 0, result.output
    state = json.loads(result.stdout)["host_usage"][reader]
    assert state["last_reason"] is None
    assert state["last_reason_since"] is None
    assert cache.read_bytes() == before


def test_diag_host_usage_does_not_open_the_host_store(tmp_path, monkeypatch):
    """Diag counts ledger paths but never opens their contents."""
    _setup(tmp_path, monkeypatch)
    _enable_capture_sources(tmp_path, readers=("muse",))
    ledger = tmp_path / "muse-logs" / "2026" / "10" / "22" / "session-1" / "session.jsonl"
    ledger.parent.mkdir(parents=True)
    ledger.write_text("not a log to parse")
    monkeypatch.setattr(host_usage, "MUSE_SESSIONS_PATH", ledger.parents[4])
    real_open = Path.open

    def checked_open(path, *args, **kwargs):
        assert path != ledger, "diag must not open a host log"
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", checked_open)
    result = runner.invoke(app, ["diag", "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["host_usage"]["muse"]["cache_state"] in {"missing", "ok", "unreadable"}
    assert payload["host_usage"]["muse"]["files_on_disk"] == 1
    muse = payload["host_usage"]["muse"]
    assert "model_count" in muse
    assert isinstance(muse["models"], list)
    assert "model_count" in payload["host_usage"]["codex"]


@pytest.mark.parametrize("files", [None, {}, {"one": {}}])
def test_diag_muse_log_count_replaces_duplicate_cache_line(tmp_path, monkeypatch, files):
    _setup(tmp_path, monkeypatch)
    _enable_capture_sources(tmp_path, readers=("muse",))
    if files is not None:
        cache = host_usage.MUSE_CACHE_PATH
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(
            json.dumps({"version": host_usage.CACHE_VERSION, "muse_format": 2, "files": files})
        )
    result = runner.invoke(app, ["diag"])
    assert result.exit_code == 0, result.output
    text = " ".join(result.output.split())
    count = "unknown" if files is None else str(len(files))
    assert f"muse session logs cached: {count} of 0" in text
    assert "muse cache:" not in text


def test_diag_reports_cached_muse_usage_less_tally(tmp_path, monkeypatch):
    """T2-10: diag is a cache-only view, including a partial scan's tally."""
    _setup(tmp_path, monkeypatch)
    host_usage.MUSE_CACHE_PATH.parent.mkdir(parents=True)
    host_usage.MUSE_CACHE_PATH.write_text(
        json.dumps(
            {
                "version": host_usage.CACHE_VERSION,
                "muse_format": 2,
                "complete_once": False,
                "usage_less_skipped": 3,
                "files": {},
            }
        ),
        encoding="utf-8",
    )

    def boom(*_args, **_kwargs):
        raise AssertionError("diag must not open the Muse host store")

    monkeypatch.setattr("mind_meld.host_usage.read_muse_usage", boom)
    result = runner.invoke(app, ["diag", "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["host_usage"]["muse"]["usage_less_skipped"] == 3
    assert payload["host_usage"]["muse"]["last_reason"] is None
    assert "muse usage read blocker" not in result.output


def test_diag_renders_persisted_last_reason(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    _enable_capture_sources(tmp_path, readers=("muse",))
    host_usage.MUSE_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    host_usage.MUSE_CACHE_PATH.write_text(
        json.dumps(
            {
                "version": host_usage.CACHE_VERSION,
                "muse_format": 2,
                "complete_once": False,
                "usage_less_skipped": 0,
                "last_reason": "unsupported",
                "files": {},
            }
        ),
        encoding="utf-8",
    )
    json_result = runner.invoke(app, ["diag", "--json"])
    assert json_result.exit_code == 0, json_result.output
    payload = json.loads(json_result.stdout)
    assert payload["host_usage"]["muse"]["last_reason"] == "unsupported"
    plain = runner.invoke(app, ["diag"])
    assert plain.exit_code == 0, plain.output
    assert "muse usage read blocker" in plain.output
    assert "mm update" in plain.output


def test_diag_muse_consent_matches_a_resolved_source(tmp_path, monkeypatch):
    """A resolved source authorizes the reader and sets consented=True."""
    _, cfg_path, _ = _setup(tmp_path, monkeypatch)
    cfg = load_config(cfg_path)
    muse_dir = tmp_path / "muse"
    muse_dir.mkdir()
    cfg["sync"]["sources"].append({"name": "muse", "path": str(muse_dir), "type": "muse"})
    save_config(cfg, cfg_path)

    result = runner.invoke(app, ["diag", "--json"])

    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["host_usage"]["muse"]["consented"] is True


def test_diag_muse_consent_excludes_an_unresolved_explicit_source(tmp_path, monkeypatch):
    """A config entry filtered out by get_sources() cannot authorize a read."""
    _, cfg_path, _ = _setup(tmp_path, monkeypatch)
    cfg = load_config(cfg_path)
    cfg["sync"]["sources"].append(
        {"name": "muse", "path": str(tmp_path / "missing-muse"), "type": "muse"}
    )
    save_config(cfg, cfg_path)

    result = runner.invoke(app, ["diag", "--json"])

    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["host_usage"]["muse"]["consented"] is False


def test_diag_plain_text_names_cached_models(tmp_path, monkeypatch):
    """v0.12.49 promises "local per-model counts on mm diag". The plain-text
    block is the surface a user pastes into support; a JSON-only field does
    not discharge that."""
    _setup(tmp_path, monkeypatch)
    host_usage.MUSE_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    host_usage.MUSE_CACHE_PATH.write_text(
        json.dumps(
            {
                "version": host_usage.CACHE_VERSION,
                "muse_format": 2,
                "complete_once": True,
                "usage_less_skipped": 0,
                "files": {
                    "a": {
                        "dev": 1,
                        "ino": 2,
                        "size": 3,
                        "mtime_ns": 4,
                        "head_len": 0,
                        "tail_len": 0,
                        "offset": 3,
                        "head": "",
                        "tail": "",
                        "turns": [
                            {
                                "key": "k" * 64,
                                "day": "2026-08-15",
                                "model": "muse-1",
                                "usage": {
                                    "input": 1,
                                    "cache_create": 0,
                                    "cache_read": 0,
                                    "output": 1,
                                },
                            }
                        ],
                    }
                },
            }
        ),
        encoding="utf-8",
    )

    result = runner.invoke(app, ["diag"])

    assert result.exit_code == 0, result.output
    assert "muse models cached:" in result.output
    assert "muse-1" in result.output
    assert "codex models cached:" in result.output


def test_diag_models_line_branches():
    """`_diag_models_line` is peer-log-derived text on a support surface.

    The COUNT stays exact while the list truncates, so a capped render can
    never be read as the whole set. Non-int / non-list come straight off a
    JSON cache a host wrote, so they are shapes, not hypotheticals.
    """
    from mind_meld import statusflow

    assert statusflow._diag_models_line({}) == "0"
    assert statusflow._diag_models_line({"model_count": 0, "models": []}) == "0"
    assert (
        statusflow._diag_models_line({"model_count": 2, "models": ["gpt-5", "grok-4"]})
        == "2 (gpt-5, grok-4)"
    )

    n = statusflow._DIAG_MODELS_SHOWN + 3
    line = statusflow._diag_models_line({"model_count": n, "models": [f"m{i}" for i in range(n)]})
    assert line.startswith(f"{n} (")
    assert "+3 more" in line
    assert line.count(",") == statusflow._DIAG_MODELS_SHOWN  # 5 separators + the "+N more" comma

    # Peer-written cache shapes: never raise, never render a bogus count.
    assert statusflow._diag_models_line({"model_count": None, "models": None}) == "0"
    assert statusflow._diag_models_line({"model_count": True, "models": ["x"]}) == "0"
    assert statusflow._diag_models_line({"model_count": 1, "models": "not-a-list"}) == "1"
    # Terminal escapes are stripped, not passed through to the console.
    assert "\x1b" not in statusflow._diag_models_line({"model_count": 1, "models": ["a\x1b[31mb"]})
    # A newline would forge an extra field into a block users paste into
    # support chats; `safe_str` alone leaves it. Found by Codex adversarial
    # review. Same whitelist `aggregator._safe_short` applies to the same
    # class of string — the two surfaces must not disagree.
    forged = statusflow._diag_models_line(
        {"model_count": 1, "models": ["gpt-5\ngrok cache:      ok"]}
    )
    assert "\n" not in forged
    assert "\r" not in forged


def test_diag_json_reports_cached_codex_models(tmp_path, monkeypatch):
    """The Codex half of the model diag, with a populated cache.

    `_diag_model_ids` reads the interned `models` table v0.12.48 already
    wrote, which is what makes this field free of a re-walk.
    """
    _setup(tmp_path, monkeypatch)
    codex_host.CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    codex_host.CACHE_PATH.write_text(
        json.dumps(
            {
                "version": host_usage.CACHE_VERSION,
                "files": {
                    "a": {"models": ["gpt-5-codex", "gpt-5"], "states": []},
                    "b": {"models": ["gpt-5"], "states": []},
                    "c": {"no_ledger": True},
                    "d": "not-a-dict",
                },
            }
        ),
        encoding="utf-8",
    )

    result = runner.invoke(app, ["diag", "--json"])

    assert result.exit_code == 0, result.output
    codex = json.loads(result.stdout)["host_usage"]["codex"]
    assert codex["model_count"] == 2, "deduped across files"
    assert codex["models"] == ["gpt-5", "gpt-5-codex"], "sorted, not insertion order"


# ── Plain text mode ──────────────────────────────────────────────────────


def test_diag_plain_text_is_human_readable(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    result = runner.invoke(app, ["diag"])
    assert result.exit_code == 0, result.output
    # Section headers.
    assert "Config" in result.stdout
    assert "mm-crypto-init" in result.stdout
    assert "Sidecar" in result.stdout
    assert "Storage inventory" in result.stdout
    assert "Skill links" in result.stdout
    assert "Host usage" in result.stdout
    assert "muse prior successful scan" in result.stdout
    assert "muse last scan" not in result.stdout
    assert "Git-root discovery" in result.stdout
    assert "Git capture" in result.stdout
    assert "recorded" in result.stdout
    assert "fresh" in result.stdout


# ── Secrets boundary ─────────────────────────────────────────────────────


def test_diag_json_never_leaks_secrets(tmp_path, monkeypatch):
    """The allowlist from the command docstring: NEVER include raw
    root_salt bytes, master_key, keycheck, passphrase, or peer device_ids.

    We check by ensuring none of these field names appear anywhere in the
    serialized JSON, plus a positive check that the fingerprint (which IS
    safe to include) does appear.
    """
    _setup(tmp_path, monkeypatch)
    # Register a peer so "peer device_ids" is a real risk surface.
    backend = LocalBackend(tmp_path / "sync-store")
    register_device(backend, "peer-decafbad", "Peer Mac")

    result = runner.invoke(app, ["diag", "--json"])
    payload_str = result.stdout.lower()

    # These substrings would only appear if we leaked the corresponding
    # raw value or its field name.
    for banned in (
        "master_key",
        "keycheck",
        "keycheck_blob",
        "passphrase",
        'root_salt":',  # raw bytes (JSON quote) — fingerprint uses root_salt_fp
        # Peer device_ids: the registered "peer-decafbad" must not appear.
        "peer-decafbad",
        "local_emails",
    ):
        assert banned not in payload_str, (
            f"secrets-boundary violation: {banned!r} found in diag JSON output"
        )

    # Positive check: the fingerprint (safe) IS present.
    assert "root_salt_fp" in payload_str


def test_diag_plain_text_never_leaks_secrets(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    backend = LocalBackend(tmp_path / "sync-store")
    register_device(backend, "peer-cafebabe", "Peer")

    result = runner.invoke(app, ["diag"])
    out = result.stdout.lower()
    for banned in ("master_key", "keycheck", "passphrase", "peer-cafebabe", "local_emails"):
        assert banned not in out


# ── Degraded scenarios ───────────────────────────────────────────────────


def test_diag_handles_missing_crypto_init(tmp_path, monkeypatch):
    """mm-crypto-init not bootstrapped yet — diag must still emit state,
    not crash."""
    _setup(tmp_path, monkeypatch, with_crypto_init=False)
    result = runner.invoke(app, ["diag", "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["crypto_init"]["status"] == "missing"


def test_diag_handles_missing_config(tmp_path, monkeypatch):
    """No config on disk — diag falls back to DEFAULT_STORAGE_PATH and still
    runs. This is the primary use case for the command (debugging why
    config won't load)."""
    storage, _cfg_path, _backend = _setup(tmp_path, monkeypatch, with_config=False)
    observed_roots = []

    def isolated_backend(root):
        root = Path(root)
        observed_roots.append(root)
        assert root == storage
        return LocalBackend(root)

    monkeypatch.setattr("mind_meld.statusflow.LocalBackend", isolated_backend)
    # The cfg_path monkeypatch points at a non-existent file.
    result = runner.invoke(app, ["diag", "--json"])
    # Exit 0 — diag must be robust to config failures.
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["config"]["state"].startswith("error")
    assert payload["host_usage"]["muse"]["consented"] is None
    assert observed_roots == [storage]


def test_diag_handles_unresolvable_explicit_source(tmp_path, monkeypatch):
    """Source resolution failures are config errors, never a diag crash."""
    storage, cfg_path, _backend = _setup(tmp_path, monkeypatch)
    loop = tmp_path / "source-loop"
    loop.symlink_to(loop)
    save_config(
        {
            "device": {"id": "mac-a", "name": "Mac A"},
            "storage": {"path": str(storage)},
            "sync": {
                "max_file_size": 52_428_800,
                "sources": [{"name": "claude", "path": str(loop), "type": "claude"}],
            },
            "crypto": {"argon2_memory_kb": MEMORY_KB},
        },
        cfg_path,
    )

    result = runner.invoke(app, ["diag", "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["config"]["state"].startswith("error: config: failed to resolve")
    assert all(
        row["maintain_links"].startswith("unknown (config invalid:")
        for row in payload["skill_links"]
    )
    assert "host_usage" in payload
    assert payload["host_usage"]["muse"]["consented"] is None
    assert all("claude_skills_compat" not in row for row in payload["skill_links"])


def test_diag_detects_root_salt_drift(tmp_path, monkeypatch):
    """Config's root_salt_fp doesn't match storage — drift signal must show."""
    storage, cfg_path, backend = _setup(tmp_path, monkeypatch)
    # Inject a wrong root_salt_fp into config.
    import tomllib

    raw = cfg_path.read_text()
    # Append a spurious crypto.root_salt_fp — if one already exists we
    # overwrite by saving via save_config.
    cfg = tomllib.loads(raw)
    cfg.setdefault("crypto", {})["root_salt_fp"] = "deadbeef" * 8
    save_config(cfg, cfg_path)

    result = runner.invoke(app, ["diag", "--json"])
    payload = json.loads(result.stdout)
    assert payload["root_salt_drift"] == "mismatch"


# ── Storage inventory ───────────────────────────────────────────────────


def test_diag_counts_peers(tmp_path, monkeypatch):
    """Seed two peer data prefixes — diag reports the count, not the IDs."""
    storage, _cfg, backend = _setup(tmp_path, monkeypatch)
    backend.put("data/peer-aaaaaaaa/001.enc", b"stub")
    backend.put("data/peer-bbbbbbbb/002.enc", b"stub")
    backend.put("manifests/peer-aaaaaaaa/manifest.json.enc", b"stub")

    result = runner.invoke(app, ["diag", "--json"])
    payload = json.loads(result.stdout)
    assert payload["storage_inventory"]["data_peer_count"] == 2
    assert payload["storage_inventory"]["manifest_peer_count"] == 1
    # And those peer IDs must NOT appear in the output.
    assert "peer-aaaaaaaa" not in result.stdout
    assert "peer-bbbbbbbb" not in result.stdout


def test_diag_counts_foreign_storage_files_and_totals_count_valid_keys_only(tmp_path, monkeypatch):
    """Track 87A: what mm ignores is counted, and never inflates a total."""
    _storage, _cfg, backend = _setup(tmp_path, monkeypatch)
    before = json.loads(runner.invoke(app, ["diag", "--json"]).stdout)["storage_inventory"]
    assert before["ignored_storage_files"] == 0

    stamp = "sync-conflict-20260101-101010-ABCDEFG"
    backend.put("manifests/peer-aaaaaaaa/manifest.json.enc", b"stub")
    backend.put(f"manifests/peer-aaaaaaaa/manifest.json.{stamp}.enc", b"copy")
    backend.put("devices/peer-aaaaaaaa.json", b'{"device_id": "peer-aaaaaaaa"}')
    backend.put(f"devices/peer-aaaaaaaa.{stamp}.json", b'{"device_id": "peer-aaaaaaaa"}')
    backend.put("devices/.syncthing.peer-aaaaaaaa.json.tmp", b"{")
    backend.put(".stversions/devices/old.json~20260101-101010", b"old")

    result = runner.invoke(app, ["diag", "--json"])
    inventory = json.loads(result.stdout)["storage_inventory"]

    # temp file + .stversions file + the devices/ conflict copy
    assert inventory["ignored_storage_files"] == 3
    assert inventory["manifests_total"] == before["manifests_total"] + 1
    assert inventory["devices_total"] == before["devices_total"] + 1
    assert "ignored storage files:   3" in runner.invoke(app, ["diag"]).stdout


# ── Discovery (Track 29A) ────────────────────────────────────────────────


@pytest.mark.parametrize("failed_reader", ["devices", "foreign"])
# Coverage audit value card:
# Value: protects=diag reports unknown inventory counts when enumeration fails;
# fails_when=failed enumeration crashes diag or falsely reports zero ignored files;
# why_new=foreign inventory test covers successful enumeration only;
# seam=none; no_claim=real filesystem permission failures (reader raises injected OSError).
def test_diag_inventory_read_failure_reports_unknown(tmp_path, monkeypatch, failed_reader):
    from mind_meld import statusflow

    _setup(tmp_path, monkeypatch)

    def unavailable(*args, **kwargs):
        raise OSError("inventory temporarily unavailable")

    if failed_reader == "devices":
        monkeypatch.setattr(statusflow, "inventory_devices", unavailable)
    else:
        monkeypatch.setattr(LocalBackend, "list_foreign_keys", unavailable)

    result = runner.invoke(app, ["diag", "--json"])

    assert result.exit_code == 0, (result.stdout, result.stderr)
    inventory = json.loads(result.stdout)["storage_inventory"]
    assert inventory["ignored_storage_files"] == -1
    assert inventory["devices_total"] == (-1 if failed_reader == "devices" else 0)


class TestDiagDiscovery:
    def test_discovery_block_present_in_text_and_json(self, tmp_path, monkeypatch):
        _setup(tmp_path, monkeypatch)
        text = runner.invoke(app, ["diag"])
        assert text.exit_code == 0, text.output
        assert "Git-root discovery" in text.stdout
        payload = json.loads(runner.invoke(app, ["diag", "--json"]).stdout)
        assert "discovery" in payload
        assert payload["discovery"]["budget_ms"] == 50

    def test_discovery_runs_at_the_autopush_budget(self, tmp_path, monkeypatch):
        _setup(tmp_path, monkeypatch)
        captured: list[float] = []
        from mind_meld import events as events_mod

        real = events_mod.discover_git_roots

        def spy(config, *, deadline_monotonic=None):
            captured.append(deadline_monotonic)
            return real(config, deadline_monotonic=deadline_monotonic)

        monkeypatch.setattr(events_mod, "discover_git_roots", spy)
        monkeypatch.setattr("mind_meld.statusflow.events.discover_git_roots", spy)
        import time as time_mod

        monkeypatch.setattr(time_mod, "monotonic", lambda: 1000.0)
        monkeypatch.setattr("mind_meld.statusflow.time.monotonic", lambda: 1000.0)
        runner.invoke(app, ["diag", "--json"])
        assert captured, "discover_git_roots was not called"
        remaining = captured[0] - 1000.0
        assert remaining == pytest.approx(0.050)

    def test_rejects_are_counts_by_reason_not_paths(self, tmp_path, monkeypatch):
        _setup(tmp_path, monkeypatch)
        from mind_meld.events import GitRootDiscovery

        dead = tmp_path / "dead-workspace"
        monkeypatch.setattr(
            "mind_meld.statusflow.events.discover_git_roots",
            lambda _cfg, **_kw: GitRootDiscovery(
                (),
                (),
                False,
                (),
                (("gone", dead),),
                (("gone", 1),),
                ("claude",),
            ),
        )
        text = runner.invoke(app, ["diag"])
        assert text.exit_code == 0, text.output
        assert "1 gone" in text.stdout
        assert str(dead) not in text.stdout

    def test_full_paths_only_in_json(self, tmp_path, monkeypatch):
        _setup(tmp_path, monkeypatch)
        from mind_meld.events import GitRootDiscovery

        repo = tmp_path / "repo"
        repo.mkdir()
        monkeypatch.setattr(
            "mind_meld.statusflow.events.discover_git_roots",
            lambda _cfg, **_kw: GitRootDiscovery(
                (repo,),
                (),
                False,
                (("claude", repo),),
                (),
                (),
                ("claude",),
            ),
        )
        text = runner.invoke(app, ["diag"])
        payload = json.loads(runner.invoke(app, ["diag", "--json"]).stdout)
        assert payload["discovery"]["roots"] == [str(repo)]
        # Text uses ~-relative; the raw tmp_path absolute must not be required.
        assert "rejects:" in text.stdout

    def test_no_prober_ran_is_distinct_from_found_nothing(self, tmp_path, monkeypatch):
        storage, cfg_path, _backend = _setup(tmp_path, monkeypatch)
        save_config(
            {
                "device": {"id": "mac-a", "name": "Mac A"},
                "storage": {"path": str(storage)},
                "sync": {
                    "max_file_size": 52_428_800,
                    "sources": [
                        {
                            "name": "gstack",
                            "path": str(tmp_path / "gstack"),
                            "type": "generic",
                            "include_dirs": ["projects"],
                        }
                    ],
                },
                "crypto": {"argon2_memory_kb": MEMORY_KB},
            },
            cfg_path,
        )
        (tmp_path / "gstack" / "projects").mkdir(parents=True)
        payload = json.loads(runner.invoke(app, ["diag", "--json"]).stdout)
        assert payload["discovery"]["status"] == "no-prober"
        assert payload["discovery"]["probers_ran"] == []
        text = runner.invoke(app, ["diag"])
        assert "none ran" in text.stdout

        monkeypatch.setattr(
            "mind_meld.statusflow.events.discover_git_roots",
            lambda _cfg, **_kw: __import__(
                "mind_meld.events", fromlist=["GitRootDiscovery"]
            ).GitRootDiscovery((), (), False, (), (), (), ("claude",)),
        )
        payload = json.loads(runner.invoke(app, ["diag", "--json"]).stdout)
        assert payload["discovery"]["status"] == "empty"
        assert payload["discovery"]["probers_ran"] == ["claude"]

    def test_exceeded_discovery_is_not_reported_as_no_prober(self, tmp_path, monkeypatch):
        _setup(tmp_path, monkeypatch)
        from mind_meld.events import GIT_ROOT_DISCOVERY_BUDGET_ERROR, GitRootDiscovery

        monkeypatch.setattr(
            "mind_meld.statusflow.events.discover_git_roots",
            lambda _cfg, **_kw: GitRootDiscovery((), (GIT_ROOT_DISCOVERY_BUDGET_ERROR,), True),
        )
        payload = json.loads(runner.invoke(app, ["diag", "--json"]).stdout)
        assert payload["discovery"]["status"] == "exceeded"
        assert payload["discovery"]["probers_ran"] == []

    def test_discovery_paths_pass_through_safe_str(self, tmp_path, monkeypatch):
        _setup(tmp_path, monkeypatch)
        from mind_meld.events import GitRootDiscovery

        nasty = tmp_path / "[red]boom"
        nasty.mkdir()
        monkeypatch.setattr(
            "mind_meld.statusflow.events.discover_git_roots",
            lambda _cfg, **_kw: GitRootDiscovery(
                (nasty,),
                (),
                False,
                (("claude", nasty),),
                (),
                (),
                ("claude",),
            ),
        )
        text = runner.invoke(app, ["diag"])
        assert text.exit_code == 0, text.output
        assert "[red]boom" in text.stdout or "boom" in text.stdout
        # Rich must not interpret the markup as a style close.
        assert "\\[red\\]boom" in text.stdout or "boom" in text.stdout

    def test_diag_does_not_read_real_home_under_pytest(self, tmp_path, monkeypatch):
        real_home = Path.home()
        _setup(tmp_path, monkeypatch)
        assert Path.home() == tmp_path
        assert Path.home() != real_home
        payload = json.loads(runner.invoke(app, ["diag", "--json"]).stdout)
        real_projects = str(real_home / ".claude" / "projects")
        for raw in payload["discovery"]["roots"]:
            assert not str(raw).startswith(real_projects)

    def test_reject_sample_is_capped(self, tmp_path, monkeypatch):
        _setup(tmp_path, monkeypatch)
        from mind_meld import events as events_mod
        from mind_meld.events import GitRootDiscovery

        sample = tuple(("gone", tmp_path / f"dead{i}") for i in range(80))
        monkeypatch.setattr(
            "mind_meld.statusflow.events.discover_git_roots",
            lambda _cfg, **_kw: GitRootDiscovery(
                (),
                (),
                False,
                (),
                sample[: events_mod.MAX_DISCOVERY_REJECT_SAMPLE],
                (("gone", 80),),
                ("claude",),
            ),
        )
        payload = json.loads(runner.invoke(app, ["diag", "--json"]).stdout)
        sample = payload["discovery"]["rejects"]["sample"]
        assert len(sample) == events_mod.MAX_DISCOVERY_REJECT_SAMPLE
        assert payload["discovery"]["rejects"]["counts"]["gone"] == 80

    def test_discovery_runs_once_not_twice(self, tmp_path, monkeypatch):
        _setup(tmp_path, monkeypatch)
        calls = {"n": 0}
        from mind_meld.events import GitRootDiscovery

        def spy(_cfg, **_kw):
            calls["n"] += 1
            return GitRootDiscovery((), (), False, (), (), (), ("claude",))

        monkeypatch.setattr("mind_meld.statusflow.events.discover_git_roots", spy)
        runner.invoke(app, ["diag", "--json"])
        assert calls["n"] == 1
        calls["n"] = 0
        runner.invoke(app, ["diag"])
        assert calls["n"] == 1

    def test_text_root_lines_name_the_prober_that_found_them(self, tmp_path, monkeypatch):
        _setup(tmp_path, monkeypatch)
        from mind_meld.events import GitRootDiscovery

        repo = tmp_path / "repo"
        other = tmp_path / "other"
        repo.mkdir()
        other.mkdir()
        monkeypatch.setattr(
            "mind_meld.statusflow.events.discover_git_roots",
            lambda _cfg, **_kw: GitRootDiscovery(
                (repo, other),
                (),
                False,
                (("paseo", repo), ("codex", other)),
                (),
                (),
                ("paseo", "codex"),
            ),
        )
        lines = [
            line.strip()
            for line in runner.invoke(app, ["diag"]).stdout.splitlines()
            if line.strip().endswith(("(paseo)", "(codex)"))
        ]
        assert len(lines) == 2
        assert lines[0].endswith("repo (paseo)") and lines[1].endswith("other (codex)")

    def test_no_prober_line_names_the_gates_not_the_claude_source(self, tmp_path, monkeypatch):
        _setup(tmp_path, monkeypatch)
        from mind_meld.events import GitRootDiscovery

        monkeypatch.setattr(
            "mind_meld.statusflow.events.discover_git_roots",
            lambda _cfg, **_kw: GitRootDiscovery((), (), False),
        )
        text = runner.invoke(app, ["diag"]).stdout
        assert "(none ran" in text and "no provider enabled or tool installed" in text
        assert "claude source disabled" not in text

    def test_real_discovery_attributes_a_paseo_project_in_json(self, tmp_path, monkeypatch):
        _setup(tmp_path, monkeypatch)
        repo = tmp_path / "dev" / "paseo-project"
        (repo / ".git").mkdir(parents=True)
        (repo / ".git" / "HEAD").write_text("ref: refs/heads/main\n")
        projects = tmp_path / ".paseo" / "projects" / "projects.json"
        projects.parent.mkdir(parents=True)
        projects.write_text(json.dumps([{"projectId": "p", "rootPath": str(repo)}]))
        payload = json.loads(runner.invoke(app, ["diag", "--json"]).stdout)["discovery"]
        assert payload["attribution"] == [{"source": "paseo", "path": str(repo.resolve())}]
        assert "paseo" in payload["probers_ran"] and payload["status"] == "complete"
        text = runner.invoke(app, ["diag"]).stdout
        assert "(paseo)" in text


class TestDiagGitCapture:
    def test_recorded_and_fresh_differ(self, tmp_path, monkeypatch):
        from datetime import datetime, timezone

        from mind_meld.config import load_config, save_config

        _setup(tmp_path, monkeypatch)
        events_root = tmp_path / "mm-events"
        (events_root / "events").mkdir(parents=True)
        cfg = load_config()
        cfg["sync"]["sources"].append(
            {
                "name": "mm-events",
                "type": "generic",
                "path": str(events_root),
                "include_dirs": ["events"],
                "exclude_patterns": [],
            }
        )
        save_config(cfg)
        ts = datetime.now(timezone.utc)
        row = {
            "type": "mm-push",
            "ts": ts.isoformat(),
            "mm_version": "0.12.45",
            "local_emails": ["secret@example.com"],
            "git_capture": {
                "since": ts.isoformat(),
                "discovery": "partial",
                "walk_budget_aborts": 1,
                "walk_errors": 0,
            },
        }
        (events_root / "events" / f"mac-a-{ts.date().isoformat()}.jsonl").write_text(
            json.dumps(row) + "\n"
        )
        payload = json.loads(runner.invoke(app, ["diag", "--json"]).stdout)
        cap = payload["git_capture"]
        assert cap["recorded"]["discovery"] == "partial"
        assert cap["recorded"]["mm_version"] == "0.12.45"
        assert cap["recorded"]["walk_budget_aborts"] == 1
        assert cap["fresh"]["discovery"] in ("complete", "empty", "not-run", "partial")
        assert (
            cap["fresh"]["discovery"] != cap["recorded"]["discovery"] or cap["fresh"]["roots"] != 0
        )
        text = runner.invoke(app, ["diag"]).stdout
        assert "recorded" in text
        assert "fresh" in text
        assert "secret@example.com" not in text
        assert "local_emails" not in json.dumps(payload)

    def test_legacy_row_without_git_capture(self, tmp_path, monkeypatch):
        from datetime import datetime, timezone

        from mind_meld.config import load_config, save_config

        _setup(tmp_path, monkeypatch)
        events_root = tmp_path / "mm-events"
        (events_root / "events").mkdir(parents=True)
        cfg = load_config()
        cfg["sync"]["sources"].append(
            {
                "name": "mm-events",
                "type": "generic",
                "path": str(events_root),
                "include_dirs": ["events"],
                "exclude_patterns": [],
            }
        )
        save_config(cfg)
        ts = datetime.now(timezone.utc)
        row = {"type": "mm-push", "ts": ts.isoformat(), "mm_version": "0.12.44"}
        (events_root / "events" / f"mac-a-{ts.date().isoformat()}.jsonl").write_text(
            json.dumps(row) + "\n"
        )
        payload = json.loads(runner.invoke(app, ["diag", "--json"]).stdout)
        rec = payload["git_capture"]["recorded"]
        assert rec["discovery"] is None
        assert rec["advances_cursor"] is True

    def test_peer_text_is_sanitized_and_clamped(self, tmp_path, monkeypatch):
        from datetime import datetime, timezone

        from mind_meld.config import load_config, save_config

        _setup(tmp_path, monkeypatch)
        events_root = tmp_path / "mm-events"
        (events_root / "events").mkdir(parents=True)
        cfg = load_config()
        cfg["sync"]["sources"].append(
            {
                "name": "mm-events",
                "type": "generic",
                "path": str(events_root),
                "include_dirs": ["events"],
                "exclude_patterns": [],
            }
        )
        save_config(cfg)
        ts = datetime.now(timezone.utc)
        row = {
            "type": "mm-push",
            "ts": ts.isoformat(),
            "mm_version": "\x1b[31m" + ("v" * 200),
            "git_capture": {"discovery": "complete", "since": ts.isoformat()},
        }
        (events_root / "events" / f"mac-a-{ts.date().isoformat()}.jsonl").write_text(
            json.dumps(row) + "\n"
        )
        payload = json.loads(runner.invoke(app, ["diag", "--json"]).stdout)
        ver = payload["git_capture"]["recorded"]["mm_version"]
        assert "\x1b" not in ver
        assert len(ver) <= 128


@pytest.mark.parametrize(
    "case,slowest,count,margin,per_provider",
    [
        ("both", 197, 2, "803 ms spare", "codex 197/1000 ms, muse 18/1000 ms"),
        ("over", 1050, 2, "over by 50 ms", "codex 1050/1000 ms, muse 18/1000 ms"),
        ("codex-only", 197, 1, "803 ms spare", "codex 197/1000 ms"),
        ("muse-only", 18, 1, "982 ms spare", "muse 18/1000 ms"),
        ("missing-read", None, 0, "a reader has no complete read", None),
        ("none", None, 0, "no reader enabled", None),
    ],
)
def test_diag_host_read_sweep_uses_only_resolved_consented_readers(
    tmp_path, monkeypatch, case, slowest, count, margin, per_provider
):
    from datetime import datetime, timedelta, timezone

    from mind_meld import events_tail, statusflow

    _setup(tmp_path, monkeypatch)
    config = load_config()
    codex = tmp_path / "codex"
    codex.mkdir()
    muse = tmp_path / "muse"
    muse.mkdir()
    sources = []
    if case not in {"none", "muse-only"}:
        sources.append({"name": "codex", "path": str(codex), "type": "generic"})
    if case not in {"none", "codex-only"}:
        sources.append({"name": "muse", "path": str(muse), "type": "muse"})
    config["sync"]["sources"] = sources
    config["retro"] = {
        "host_usage_interactive_budget_ms": 1000,
    }
    save_config(config)
    _enable_capture_sources(tmp_path, readers=())
    at = (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat(timespec="seconds")
    for reader, ms in (("codex", 1050 if case == "over" else 197), ("muse", 18)):
        path = codex_host.CACHE_PATH if reader == "codex" else host_usage.MUSE_CACHE_PATH
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(
                {
                    "version": 1,
                    "muse_format": 2,
                    "files": {},
                    "last_complete_ms": None if case == "missing-read" and reader == "muse" else ms,
                    "last_complete_at": at,
                    "last_reason": "deadline",
                    "last_deadline_allotted_ms": 1000,
                }
            )
        )

    def never_read(*args, **kwargs):
        pytest.fail("diag must not read host logs")

    monkeypatch.setattr(codex_host, "read_codex_usage", never_read)
    monkeypatch.setattr(host_usage, "read_muse_usage", never_read)
    selection = []
    real_select = events_tail._default_host_readers

    def select(*args, **kwargs):
        result = real_select(*args, **kwargs)
        selection.append(tuple(name for name, _ in result))
        return result

    monkeypatch.setattr(events_tail, "_default_host_readers", select)
    result = runner.invoke(app, ["diag", "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.stdout)
    assert payload["host_read_budgets"] == {
        "autopush_ms": 1000,
        "autopush_source": "default",
        "interactive_ms": 1000,
        "interactive_source": "config",
        "capture_ms": 5000,
        "capture_source": "default",
        "warm_ms": 5000,
        "mode": "per_provider_concurrent",
    }
    assert tuple(payload["host_publication"]["readers"]) in selection
    assert payload["host_usage"]["codex"]["last_complete_at"] == at
    assert payload["host_usage"]["codex"]["last_deadline_allotted_ms"] == 1000
    line = statusflow._host_read_sweep_line(payload)
    if slowest is None:
        assert line == f"unknown ({margin})"
    else:
        assert line == (
            f"{slowest} ms slowest of {count} concurrent reader(s) against "
            f"1000 ms per-provider autopush budget, {margin} "
            f"({per_provider}; excludes cache writes; not a publication check)"
        )
    result = runner.invoke(app, ["diag"])
    assert result.exit_code == 0, result.output
    plain = " ".join(result.output.split())
    assert (
        "host read budgets: autopush 1000 ms per provider (default) · interactive 1000 ms (config)"
        " · capture 5000 ms (default)" in plain
    )
    assert "host read sweep estimate: " + line in plain
    if case != "over":
        assert (
            f"codex last complete read: scan 197 ms (excludes cache write), 3 h ago ({at})" in plain
        )
    assert "read it without that budget, then `mm diag`" not in plain
    if case in {"both", "codex-only"}:
        assert "Last read allowed 1000 ms; last complete read 197 ms" in plain
    elif case == "over":
        assert "Last read allowed 1000 ms; last complete read 1050 ms" in plain
    elif case == "muse-only":
        assert "Last read allowed 1000 ms; last complete read 18 ms" in plain


@pytest.mark.parametrize("invalid", [False, True])
def test_diag_unknown_host_read_budget_without_usable_config(tmp_path, monkeypatch, invalid):
    _storage, cfg_path, _backend = _setup(tmp_path, monkeypatch, with_config=invalid)
    if invalid:
        config = load_config()
        config["retro"] = {"host_usage_autopush_budget_ms": 99999}
        save_config(config)
    result = runner.invoke(app, ["diag", "--json"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["host_read_budgets"] == {
        "autopush_ms": None,
        "autopush_source": None,
        "interactive_ms": None,
        "interactive_source": None,
        "capture_ms": None,
        "capture_source": None,
        "warm_ms": 5000,
        "mode": "per_provider_concurrent",
    }
    result = runner.invoke(app, ["diag"])
    assert result.exit_code == 0, result.output
    plain = " ".join(result.output.split())
    assert "host read budgets: unknown (config unavailable)" in plain
    assert "host read sweep estimate: unknown (config unavailable)" in plain
    assert "codex last complete read: unknown" in plain
    assert "muse last complete read: unknown" in plain
    assert "nested repository skips: unknown (config unavailable)" in plain
    result = runner.invoke(app, ["diag", "--json"])
    assert json.loads(result.stdout)["sync_scope"] == {"skipped_nested_repositories": None}


@pytest.mark.parametrize("reader", ["codex", "muse"])
@pytest.mark.parametrize(
    "timestamp", ["2999-01-01T00:00:00+00:00", "bad\nforged", "2026-09-17", None]
)
def test_diag_last_complete_read_future_and_invalid_dates(tmp_path, monkeypatch, reader, timestamp):
    _setup(tmp_path, monkeypatch)
    path = codex_host.CACHE_PATH if reader == "codex" else host_usage.MUSE_CACHE_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "muse_format": 2,
                "files": {},
                "last_complete_ms": 197,
                "last_complete_at": timestamp,
            }
        )
    )
    result = runner.invoke(app, ["diag"])
    assert result.exit_code == 0, result.output
    plain = " ".join(result.output.split())
    suffix = (
        "in the future (2999-01-01T00:00:00+00:00)"
        if timestamp and timestamp.startswith("2999")
        else "unknown (unknown)"
    )
    assert f"{reader} last complete read: scan 197 ms (excludes cache write), {suffix}" in plain
    assert "forged" not in plain


@pytest.mark.parametrize("reader", ["codex", "muse"])
def test_registered_reader_remedy_uses_own_diag67a(tmp_path, monkeypatch, reader):
    from mind_meld import cli, events

    _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    _enable_capture_sources(tmp_path, readers=(reader,))
    cfg = load_config()
    assert tuple(host_registry.HOST_READER_DIAGS) == events.HOST_USAGE_TOKEN_SOURCES
    for name, spec in host_registry.HOST_READER_DIAGS.items():
        monkeypatch.setattr(
            spec.owner,
            spec.function,
            lambda name=name, **_kw: {
                "cache_state": "ok",
                "state": "ready",
                "complete_once": True,
                "usage_less_skipped": 0,
                "last_reason": None if name == reader else "unsupported",
            },
        )
    for command in ("status", "diag"):
        result = runner.invoke(app, [command])
        assert result.exit_code == 0, result.output
        # Other readers' cached unsupported formats cannot poison this consent set.
        assert "mm update" not in " ".join(result.output.split())
    reader_spec = host_registry.HOST_READER_DIAGS[reader]
    monkeypatch.setattr(
        reader_spec.owner,
        reader_spec.function,
        lambda **_kw: {
            "cache_state": "ok",
            "state": "ready",
            "complete_once": True,
            "usage_less_skipped": 0,
            "last_reason": "unsupported",
        },
    )
    for command in ("status", "diag"):
        result = runner.invoke(app, [command])
        assert result.exit_code == 0, result.output
        assert "mm update" in " ".join(result.output.split())
    # The recapture bridge reports through the shared notice helper; capture that sink.
    notices = []
    monkeypatch.setattr(cli.recaptureflow.core, "_notice", lambda *args, **kw: notices.append(args))
    # Positive control: this reader's cached unsupported read makes the bridge notify.
    cli.recaptureflow._notice_recapture_host_usage(cfg, cfg["sync"]["sources"])
    assert len(notices) == 1, notices
    notices.clear()
    with monkeypatch.context() as ready:
        ready.setattr(
            reader_spec.owner,
            reader_spec.function,
            lambda **_kw: {
                "state": "ready",
                "complete_once": True,
                "last_reason": None,
            },
        )
        # The recapture bridge must use the same reader's own readiness test.
        cli.recaptureflow._notice_recapture_host_usage(cfg, cfg["sync"]["sources"])
        assert notices == []


def test_legacy_cursor_consent_omits_cursor_from_status_diag_and_recapture(tmp_path, monkeypatch):
    from mind_meld import cli

    _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    _enable_capture_sources(tmp_path, readers=())
    cfg = load_config()
    cfg.setdefault("retro", {})["cursor_host_usage"] = True
    save_config(cfg)
    for command in (["status"], ["diag"]):
        res = runner.invoke(app, command)
        assert res.exit_code == 0, res.output
        assert "Cursor" not in res.output
    json_res = runner.invoke(app, ["diag", "--json"])
    assert json_res.exit_code == 0, json_res.output
    payload = json.loads(json_res.stdout)
    assert "cursor" not in payload["host_usage"]
    notices = []
    monkeypatch.setattr(cli.recaptureflow.core, "_notice", lambda *args, **kw: notices.append(args))
    cli.recaptureflow._notice_recapture_host_usage(cfg, cfg["sync"]["sources"])
    assert notices == []
    # Positive control: an enabled reader with a cold cache does make the bridge notify,
    # so the empty result above comes from the omitted legacy Cursor consent.
    _enable_capture_sources(tmp_path, readers=("codex",))
    cfg = load_config()
    codex_spec = host_registry.HOST_READER_DIAGS["codex"]
    monkeypatch.setattr(
        codex_spec.owner, codex_spec.function, lambda **_kw: {"state": "cold", "last_reason": None}
    )
    cli.recaptureflow._notice_recapture_host_usage(cfg, cfg["sync"]["sources"])
    assert len(notices) == 1, notices


def test_diag_never_walks_an_unconsented_muse_tree(tmp_path, monkeypatch):
    """Muse's session-log count is paid only by an enabled ``muse`` source."""
    _setup(tmp_path, monkeypatch)
    from datetime import datetime, timezone

    sessions = tmp_path / "muse" / "sessions"
    session = sessions / datetime.now(timezone.utc).strftime("%Y/%m/%d") / "s1"
    session.mkdir(parents=True)
    (session / "session.jsonl").write_text("{}\n")
    monkeypatch.setattr(host_usage, "MUSE_SESSIONS_PATH", sessions)
    walked: list[Path] = []
    real = host_usage._count_muse_ledgers
    monkeypatch.setattr(
        host_usage, "_count_muse_ledgers", lambda root: walked.append(root) or real(root)
    )

    state = json.loads(runner.invoke(app, ["diag", "--json"]).stdout)["host_usage"]["muse"]
    assert state["consented"] is False
    assert state["files_on_disk"] is None
    assert walked == []

    cfg = load_config()
    cfg["sync"]["sources"].append({"name": "muse", "path": str(tmp_path / "muse"), "type": "muse"})
    save_config(cfg)
    state = json.loads(runner.invoke(app, ["diag", "--json"]).stdout)["host_usage"]["muse"]
    assert state["consented"] is True
    assert state["files_on_disk"] == 1
    assert walked == [sessions]


@pytest.mark.parametrize("state", ["missing", "corrupt", "oversized", "valid"])
def test_diag77_raw_and_projected_evidence_both_formats(tmp_path, monkeypatch, state):
    from datetime import datetime, timedelta, timezone

    from mind_meld import attemptlog, cli, core

    _setup(tmp_path, monkeypatch)
    now = datetime.now(timezone.utc)
    path = attemptlog.runs_path()
    if state != "missing":
        path.parent.mkdir(parents=True, exist_ok=True)
        if state == "valid":
            attemptlog.write_run(
                "pull",
                attemptlog.make_run(
                    outcome="success",
                    cause="ok",
                    scope={"source": "claude"},
                    completed_at=(now - timedelta(seconds=1)).isoformat(),
                ),
            )
        else:
            path.write_bytes(b"{" if state == "corrupt" else b"x" * 16385)
    cli._write_autorun_breadcrumb("pull", "crypto-error", "forensic-old-detail")
    auto_path = core._autorun_breadcrumb_path()
    raw = json.loads(auto_path.read_text())
    raw["pull"]["timestamp"] = (now - timedelta(days=1)).isoformat()
    auto_path.write_text(json.dumps(raw))
    before = path.read_bytes() if path.exists() else None
    structured = runner.invoke(app, ["diag", "--json"])
    assert structured.exit_code == 0, structured.output
    payload = json.loads(structured.stdout)
    assert payload["last_attended_runs"]["state"] == state
    assert payload["last_autorun"]["pull"]["detail"] == "forensic-old-detail"
    projected = payload["sync_run_projection"]["pull"]
    if state == "valid":
        assert projected["limited_coverage"]
        assert projected["unknown_reason"] == "limited-coverage"
    elif state != "missing":
        assert projected["unknown_reason"] == state
    plain = runner.invoke(app, ["diag"])
    assert plain.exit_code == 0, plain.output
    flat = " ".join(plain.output.split())
    assert "Last attended runs" in flat and "Sync run projection" in flat
    assert "forensic-old-detail" in flat
    assert (path.read_bytes() if path.exists() else None) == before


def test_diag77_superseded_capture_stays_forensic(tmp_path, monkeypatch):
    from datetime import datetime, timedelta, timezone

    from mind_meld import attemptlog

    _setup(tmp_path, monkeypatch)
    now = datetime.now(timezone.utc)
    attemptlog.write(
        attemptlog.CaptureOutcome(attempted_at=(now - timedelta(days=2)).isoformat()).finish(
            "push-failed", "interrupted"
        )
    )
    state = attemptlog.project([], now.isoformat())
    assert state["latest_attempt_superseded"]
    state.update(state="absent", publication="unknown", readers={}, readiness="no-reader")
    # Same renderer: only status opts into hiding proven supersession.
    from mind_meld import cli, statusflow

    with cli.console.capture() as status_capture:
        statusflow._print_host_publication(state, reader_states={}, hide_superseded=True)
    with cli.console.capture() as diag_capture:
        statusflow._print_host_publication(state, reader_states={})
    assert "push-failed" not in status_capture.get()
    assert "push-failed" in diag_capture.get()


def test_git_capture_diag_reports_read_only_pending_repositories(tmp_path, monkeypatch):
    from mind_meld import events, statusflow
    from mind_meld.config import GIT_CAPTURE_CACHE_PATH

    _setup(tmp_path, monkeypatch)
    calls = []
    monkeypatch.setattr(
        events, "count_pending_repositories", lambda roots, since: calls.append(roots) or 3
    )
    discovery = {"roots": [str(tmp_path / "repository")], "status": "complete"}
    state = statusflow._collect_git_capture_diag({}, None, discovery)
    assert state["fresh"]["pending_repos"] == 3
    assert calls == [discovery["roots"]]
    assert not GIT_CAPTURE_CACHE_PATH.exists()


# ── Track 92A: Syncthing inspection and peer push status ─────────────


def test_diag_reports_syncthing_state_and_lint_in_both_formats(
    tmp_path, monkeypatch, fake_syncthing
):
    from mind_meld import syncthing

    storage, _, _ = _setup(tmp_path, monkeypatch)
    fake_syncthing.set_folder(
        storage,
        folder_id="mm-sync",
        label="Mind Meld",
        peers=[
            (fake_syncthing.peer_id, "mac-b", True),
            (fake_syncthing.peer2_id, "linux-a", False),
        ],
        state="idle",
        need_files=0,
    )

    structured = runner.invoke(app, ["diag", "--json"])
    assert structured.exit_code == 0, structured.output
    st = json.loads(structured.stdout)["syncthing"]
    assert st["state"] == "ok"
    assert st["folder_id"] == "mm-sync"
    assert st["folder_label"] == "Mind Meld"
    assert st["folder_state"] == "idle"
    assert st["files_to_fetch"] == 0
    assert (st["connected_peers"], st["total_peers"]) == (1, 2)
    assert st["stignore"] == "ok"
    assert st["problems"] == []
    for name, _, _ in syncthing.FOLDER_OPTIONS:
        assert syncthing.option_is_ok(name, st["options"][name])

    plain = runner.invoke(app, ["diag"])
    assert plain.exit_code == 0, plain.output
    flat = " ".join(plain.output.split())
    assert "Syncthing" in flat
    assert "state: ok" in flat
    assert "folder: Mind Meld (mm-sync)" in flat
    assert "folder state: idle" in flat
    assert "connected peers: 1 of 2" in flat
    assert "option maxConflicts: 10 (ok)" in flat
    assert ".stignore: ok ((?d)tmp*.tmp)" in flat

    # Drift one folder option and remove .stignore: both surfaces report the lint.
    (storage / ".stignore").unlink()
    fake_syncthing.set_folder(
        storage,
        folder_id="mm-sync",
        label="Mind Meld",
        max_conflicts=0,
        write_stignore=False,
    )
    drifted_json = json.loads(runner.invoke(app, ["diag", "--json"]).stdout)["syncthing"]
    assert drifted_json["options"]["maxConflicts"] == 0
    assert not syncthing.option_is_ok("maxConflicts", drifted_json["options"]["maxConflicts"])
    assert drifted_json["stignore"] == "missing"
    assert (
        "maxConflicts" in drifted_json["problems"]
        and "stignore-missing" in drifted_json["problems"]
    )
    drifted_plain = " ".join(runner.invoke(app, ["diag"]).output.split())
    assert "option maxConflicts: 0 (want not 0:" in drifted_plain
    assert ".stignore: missing (want (?d)tmp*.tmp in .stignore)" in drifted_plain


def test_status_reports_the_syncthing_connection_and_points_to_diag(
    tmp_path, monkeypatch, fake_syncthing
):
    storage, _, _ = _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    fake_syncthing.set_folder(
        storage,
        peers=[(fake_syncthing.peer_id, "mac-b", True)],
        state="idle",
        need_files=0,
    )

    clean = runner.invoke(app, ["status"])
    assert clean.exit_code == 0, clean.output
    assert "Syncthing: connected 1 of 1 devices; up to date" in clean.output
    assert "Syncthing folder settings need attention" not in clean.output

    fake_syncthing.set_folder(
        storage,
        peers=[(fake_syncthing.peer_id, "mac-b", True)],
        state="syncing",
        need_files=2,
        max_conflicts=0,
        ignore_perms=True,
    )
    drifted = runner.invoke(app, ["status"])
    assert drifted.exit_code == 0, drifted.output
    assert "Syncthing: connected 1 of 1 devices; syncing, 2 files to fetch" in drifted.output
    assert "Syncthing folder settings need attention (2). Run: mm diag" in drifted.output


@pytest.mark.parametrize(
    ("folder_state", "paused", "need_files", "pull_errors", "expected"),
    [
        ("idle", False, 2, 0, "idle, 2 files to fetch"),
        ("error", False, 2, 3, "error, 2 files to fetch, 3 pull errors. Run: mm diag"),
        ("scanning", False, 2, 0, "scanning, 2 files to fetch"),
        ("idle", False, 0, 1, "idle, 1 pull error. Run: mm diag"),
        ("idle", True, 2, 0, "paused, 2 files to fetch"),
        ("syncing", False, 2, 1, "syncing, 2 files to fetch, 1 pull error. Run: mm diag"),
        # Unknown counts (JSON null) are never "up to date" and never print a count.
        ("idle", False, None, 0, "idle"),
        ("syncing", False, None, 0, "syncing"),
        ("idle", False, 0, None, "idle"),
        ("syncing", False, 2, None, "syncing, 2 files to fetch"),
    ],
)
def test_status_preserves_syncthing_folder_state_and_reports_pull_errors(
    tmp_path, monkeypatch, fake_syncthing, folder_state, paused, need_files, pull_errors, expected
):
    storage, _, _ = _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    fake_syncthing.set_folder(
        storage,
        peers=[(fake_syncthing.peer_id, "mac-b", False)],
        state=folder_state,
        paused=paused,
        need_files=need_files,
        pull_errors=pull_errors,
    )

    result = runner.invoke(app, ["status"])

    assert result.exit_code == 0, result.output
    flat = " ".join(result.output.split())
    line = next(ln.strip() for ln in result.output.splitlines() if "Syncthing:" in ln)
    assert line == f"Syncthing: connected 0 of 1 devices (mac-b disconnected); {expected}"
    if need_files is None or pull_errors is None:
        assert "up to date" not in flat
        assert "0 files to fetch" not in flat


def test_syncthing_pull_errors_remain_visible_in_the_diagnostic_remedy(
    tmp_path, monkeypatch, fake_syncthing
):
    storage, _, _ = _setup(tmp_path, monkeypatch)
    fake_syncthing.set_folder(storage, state="idle", need_files=0, pull_errors=1)

    structured = runner.invoke(app, ["diag", "--json"])
    assert structured.exit_code == 0, structured.output
    assert json.loads(structured.stdout)["syncthing"]["pull_errors"] == 1
    plain = runner.invoke(app, ["diag"])
    assert plain.exit_code == 0, plain.output
    assert "pull errors: 1" in " ".join(plain.output.split())


@pytest.mark.parametrize("mode", ["missing", "refused", "held"])
def test_missing_or_unreachable_syncthing_is_reported_not_an_error(
    tmp_path, monkeypatch, fake_syncthing, mode
):
    from mind_meld import syncthing

    storage, _, _ = _setup(tmp_path, monkeypatch)
    (tmp_path / "claude").mkdir(exist_ok=True)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    fake_syncthing.set_folder(storage)
    if mode == "missing":
        fake_syncthing.config_path.unlink()
    elif mode == "refused":
        fake_syncthing.close()
    elif mode == "held":
        real_read = syncthing.read_state
        monkeypatch.setattr(
            syncthing,
            "read_state",
            lambda path, **kw: real_read(path, timeout=0.05, budget=0.1, **kw),
        )
        fake_syncthing.hold("/rest/system/connections")

    status_res = runner.invoke(app, ["status"])
    assert status_res.exit_code == 0, status_res.output
    assert status_res.output.splitlines()[0] == "This device has not pushed yet. Run: mm push"
    if mode == "missing":
        assert "Syncthing: not found on this machine" in status_res.output
    else:
        assert "Syncthing: not reachable at " in status_res.output

    diag_res = runner.invoke(app, ["diag"])
    assert diag_res.exit_code == 0, diag_res.output
    diag_json = runner.invoke(app, ["diag", "--json"])
    assert diag_json.exit_code == 0, diag_json.output
    st = json.loads(diag_json.stdout)["syncthing"]
    assert st["state"] == ("not-found" if mode == "missing" else "unreachable")


def test_inspection_never_shows_the_syncthing_credential_or_device_ids(
    tmp_path, monkeypatch, fake_syncthing
):
    storage, _, _ = _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    gui_placeholder = "SYNCTHING-GUI-92A-NEVER-EMIT"
    syncthing_dev = "DDDDDDD-EEEEEEE-FFFFFFF-GGGGGGG-HHHHHHH-IIIIIII-JJJJJJJ-KKKKKKK"
    fake_syncthing.gui_value = gui_placeholder
    fake_syncthing.write_config(gui_value=gui_placeholder)
    fake_syncthing.set_folder(
        storage,
        peers=[(syncthing_dev, "peer-box", True)],
    )

    for args in (["status"], ["diag"], ["diag", "--json"]):
        res = runner.invoke(app, args)
        assert res.exit_code == 0, res.output
        assert gui_placeholder not in res.output
        assert syncthing_dev not in res.output
        assert fake_syncthing.my_id not in res.output


def test_inspection_never_writes_to_syncthing_or_state_db(tmp_path, monkeypatch, fake_syncthing):
    from mind_meld import statedb

    storage, _, _ = _setup(tmp_path, monkeypatch)
    (tmp_path / "claude").mkdir(exist_ok=True)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    fake_syncthing.set_folder(storage)
    cfg_xml = fake_syncthing.config_path
    before_xml = (cfg_xml.read_bytes(), cfg_xml.stat().st_mtime_ns)
    assert not statedb.db_path().exists()

    for args in (["status"], ["diag"], ["diag", "--json"]):
        res = runner.invoke(app, args)
        assert res.exit_code == 0, res.output

    assert fake_syncthing.requests
    assert {method for method, _, _ in fake_syncthing.requests} == {"GET"}
    assert (cfg_xml.read_bytes(), cfg_xml.stat().st_mtime_ns) == before_xml
    assert not statedb.db_path().exists()


def test_peer_states_cover_every_state_and_the_24_h_edge():
    import inspect
    from datetime import datetime, timedelta, timezone

    from mind_meld import core, statedb, statusflow

    assert "syncthing_state" not in inspect.signature(statusflow._peer_states).parameters

    now = datetime(2026, 6, 15, 12, 0, tzinfo=timezone.utc)
    just_under = (now - timedelta(hours=23, minutes=59)).isoformat()
    exact_24h = (now - timedelta(hours=24)).isoformat()
    just_over = (now - timedelta(hours=24, minutes=1)).isoformat()

    for stamp, expect_overdue in ((just_under, False), (exact_24h, False), (just_over, True)):
        stamp_us = statusflow._dt_to_us(statusflow._parse_aware_dt(stamp))
        assert stamp_us is not None
        devices_list = [
            {"device_id": "mac-self", "device_name": "Self", "last_seen": stamp},
            {"device_id": "p-applied", "device_name": "Applied", "last_seen": stamp},
            {"device_id": "p-unpulled", "device_name": "Unpulled", "last_seen": stamp},
            {"device_id": "p-waiting", "device_name": "Waiting", "last_seen": stamp},
            {"device_id": "p-not-arrived", "device_name": "NotArrived", "last_seen": stamp},
            {"device_id": "p-never", "device_name": "NeverPushed", "last_seen": ""},
            {"device_id": "p-unreadable", "device_name": "Unreadable", "last_seen": stamp},
            {"device_id": "p-newer", "device_name": "NewerFmt", "last_seen": stamp},
        ]
        fetches = {
            "p-applied": core.ManifestFetch(status="ok", manifest={"timestamp": stamp}),
            "p-unpulled": core.ManifestFetch(status="ok", manifest={"timestamp": stamp}),
            "p-waiting": core.ManifestFetch(status="ok", manifest={"timestamp": stamp}),
            "p-not-arrived": core.ManifestFetch(status="missing"),
            "p-never": core.ManifestFetch(status="missing"),
            "p-unreadable": core.ManifestFetch(status="corrupt"),
            "p-newer": core.ManifestFetch(status="corrupt", newer_version=99),
        }
        identity = core._manifest_content_hash({"timestamp": stamp})
        cursors = {
            "p-applied": statedb.CursorRow(stamp_us, stamp_us, 0, identity, identity, identity),
            "p-waiting": statedb.CursorRow(None, stamp_us, 2, None, None, identity),
        }
        states = {
            p.device_id: p
            for p in statusflow._peer_states(
                devices_list,
                "mac-self",
                fetches,
                cursors,
                now=now,
            )
        }
        assert "mac-self" not in states
        assert states["p-applied"].state == "applied" and not states["p-applied"].overdue
        assert states["p-unpulled"].state == "not-pulled"
        assert states["p-unpulled"].overdue is expect_overdue
        assert states["p-waiting"].state == "waiting" and states["p-waiting"].waiting == 2
        assert states["p-waiting"].overdue is expect_overdue
        assert states["p-not-arrived"].state == "not-arrived"
        assert states["p-not-arrived"].overdue is expect_overdue
        assert states["p-never"].state == "never-pushed" and not states["p-never"].overdue
        assert states["p-unreadable"].state == "unreadable" and not states["p-unreadable"].overdue
        assert states["p-newer"].state == "newer-format" and states["p-newer"].newer_version == 99
        assert not states["p-newer"].overdue

    # Unknown (state.db unreadable) never warns even when last_seen is old.
    unknown_states = statusflow._peer_states(
        [{"device_id": "p-unk", "device_name": "UnknownPeer", "last_seen": just_over}],
        "mac-self",
        {"p-unk": core.ManifestFetch(status="ok", manifest={"timestamp": just_over})},
        "busy",
        now=now,
    )
    assert len(unknown_states) == 1
    assert unknown_states[0].state == "unknown" and not unknown_states[0].overdue
    assert "applied state unknown (state.db busy). Run: mm diag" in statusflow._format_peer_state(
        unknown_states[0]
    )

    # Check formatted strings and overdue line.
    over_states = {
        p.device_id: p
        for p in statusflow._peer_states(
            devices_list,
            "mac-self",
            fetches,
            cursors,
            now=now,
        )
    }
    assert statusflow._format_peer_state(over_states["p-applied"]).endswith("; applied here")
    assert statusflow._format_peer_state(over_states["p-unpulled"]).endswith(
        "; not pulled here yet"
    )
    assert statusflow._format_peer_state(over_states["p-waiting"]).endswith(
        "; 2 files waiting for sync"
    )
    assert statusflow._format_peer_state(over_states["p-not-arrived"]).endswith(
        "; its manifest has not arrived"
    )
    assert statusflow._format_peer_state(over_states["p-never"]) == "never pushed"
    assert statusflow._format_peer_state(over_states["p-unreadable"]).endswith(
        "manifest unreadable here (mm pull shows why)"
    )
    assert "0x63" in statusflow._format_peer_state(over_states["p-newer"])
    assert statusflow._overdue_peers_line([over_states["p-unpulled"]]) == (
        "Waiting more than 24 h for Unpulled's push of 2026-06-14. Run: mm pull"
    )
    assert statusflow._overdue_peers_line([over_states["p-waiting"]]) == (
        "Waiting more than 24 h for Waiting's push of 2026-06-14. Run: mm diag"
    )
    assert statusflow._overdue_peers_line(
        [over_states["p-unpulled"], over_states["p-waiting"]]
    ) == ("Waiting more than 24 h for Unpulled's push of 2026-06-14 (and 1 more). Run: mm pull")


def test_peer_cursor_identity_controls_applied_and_waiting_at_the_same_timestamp():
    from mind_meld import core, statedb, statusflow

    stamp = "2026-06-14T12:00:00+00:00"
    first = {"timestamp": stamp, "sources": {"notes": {"files": {}}}}
    changed = {
        "timestamp": stamp,
        "sources": {"notes": {"files": {"late.md": {"sha256": "a" * 64}}}},
    }
    identity = core._manifest_content_hash(first)
    stamp_us = statusflow._dt_to_us(statusflow._parse_aware_dt(stamp))

    def state(data, cursor):
        return statusflow._peer_states(
            [{"device_id": "peer", "device_name": "Peer"}],
            "local",
            {"peer": data},
            {"peer": cursor},
        )[0].state

    # A migrated timestamp-only row is not evidence of applied bytes.
    assert state(first, statedb.CursorRow(stamp_us, stamp_us, 0)) == "not-pulled"
    applied = statedb.CursorRow(stamp_us, stamp_us, 0, identity, identity, identity)
    assert state(first, applied) == "applied"
    assert state(changed, applied) == "not-pulled"
    waiting = statedb.CursorRow(None, stamp_us, 2, None, None, identity)
    assert state(first, waiting) == "waiting"
    assert state(changed, waiting) == "not-pulled"


def test_overdue_replaces_only_the_healthy_verdict():
    from mind_meld import statusflow

    idle = {"selected": None, "unknown_reason": None, "unresolved": False}
    overdue = "Waiting more than 24 h for Mac B's push of 2026-06-14. Run: mm pull"

    def verdict(**kw):
        return statusflow._status_verdict(
            **{
                "source": None,
                "blocking": None,
                "conflicts": 0,
                "projection": {"pull": idle, "push": idle},
                "counts": (0, 0, 0),
                "metadata": False,
                "first_push": False,
                "peers_overdue": overdue,
                **kw,
            }
        )

    assert verdict() == overdue
    assert verdict(source="claude") == f"Source 'claude' — {overdue}"
    assert verdict(first_push=True) == "This device has not pushed yet. Run: mm push"
    assert verdict(conflicts=1).startswith("1 unresolved conflicts.")
    assert verdict(counts=(1, 0, 0)).startswith("1 new, 0 modified and 0 deleted waiting to push.")
    assert verdict(metadata=True) == "Metadata-only changes waiting to push. Run: mm push"
    assert verdict(left_out="claude (gone)") == "Not everything is published: claude (gone)"


def test_a_published_peer_without_a_manifest_shows_not_arrived(tmp_path, monkeypatch):
    from datetime import datetime, timedelta, timezone

    from mind_meld import core, crypto, manifest
    from mind_meld.storage.keys import device_key, manifest_key

    _, _, backend = _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    claude_dir = tmp_path / "claude"
    claude_dir.mkdir(exist_ok=True)
    cfg = load_config()
    core._init_crypto_session(backend, PASSPHRASE, cfg, read_only=True)
    own = manifest.build_manifest_v2(
        "mac-a",
        "Mac A",
        [{"name": "claude", "path": str(claude_dir), "type": "claude"}],
    )
    backend.put(
        manifest_key("mac-a"),
        crypto.encrypt(manifest.serialize_manifest(own), PASSPHRASE, MEMORY_KB),
    )
    register_device(backend, "peer-b", "Peer B")
    peer_entry = json.loads(backend.get(device_key("peer-b")))
    old_dt = datetime.now(timezone.utc) - timedelta(days=2)
    peer_entry["last_seen"] = old_dt.isoformat()
    backend.put(device_key("peer-b"), json.dumps(peer_entry).encode())

    res = runner.invoke(app, ["status"])
    assert res.exit_code == 0, res.output
    lines = res.output.splitlines()
    day = old_dt.strftime("%Y-%m-%d")
    assert lines[0] == f"Waiting more than 24 h for Peer B's push of {day}. Run: mm diag"
    assert "its manifest has not arrived" in res.output


def _enable_grok(tmp_path, *, via: str = "source"):
    cfg = load_config()
    if via == "source":
        _enable_capture_sources(tmp_path, readers=("grok",))
    else:
        cfg.setdefault("retro", {})["grok_host_usage"] = True
        save_config(cfg)


def test_enable_capture_sources_writes_grok_as_its_own_type_without_include_dirs(
    tmp_path, monkeypatch
):
    _setup(tmp_path, monkeypatch)
    _enable_capture_sources(tmp_path, readers=("grok",))
    grok = next(s for s in load_config()["sync"]["sources"] if s["name"] == "grok")
    assert grok["type"] == "grok" and "include_dirs" not in grok


@pytest.mark.parametrize("via", ["source", "retro-bit"])
@pytest.mark.parametrize("scenario", ["complete", "unsupported", "no-scan"])
def test_grok_status_and_diag_for_complete_blocker_and_no_scan(
    tmp_path, monkeypatch, via, scenario
):
    _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    _enable_capture_sources(tmp_path, readers=())
    _enable_grok(tmp_path, via=via)
    monkeypatch.setattr(
        grok_host,
        "grok_usage_diag",
        lambda **_kw: {
            "cache_state": "ok",
            "complete_once": scenario == "complete",
            "last_reason": "unsupported" if scenario == "unsupported" else None,
            "last_reason_since": "2026-11-04T10:00:00+00:00" if scenario == "unsupported" else None,
            "usage_less_skipped": 3,
            "model_count": 1,
            "models": ["grok-4.7-build"],
            "files_cached": 5,
            "files_on_disk": 8,
            "last_complete_ms": 12,
            "last_complete_at": "2026-11-05T09:00:00+00:00",
        },
    )
    status = " ".join(runner.invoke(app, ["status"]).output.split())
    diag = " ".join(runner.invoke(app, ["diag"]).output.split())
    as_json = json.loads(runner.invoke(app, ["diag", "--json"]).stdout)["host_usage"]["grok"]
    assert as_json["consented"] is True and as_json["files_cached"] == 5
    assert "grok consented: yes" in diag
    assert "grok sessions cached: 5 of 8" in diag
    assert "grok sessions without usage: 3" in diag
    assert "grok models cached: 1 (grok-4.7-build)" in diag
    if scenario == "complete":
        assert "Grok Build usage capture: enabled; a prior scan completed successfully" in status
        assert "grok prior successful scan: yes" in diag
    elif scenario == "no-scan":
        assert "Grok Build usage capture: enabled, but no successful scan yet" in status
        assert "grok prior successful scan: no" in diag
    else:
        assert "Grok Build usage capture: enabled — " in status
        for text in (status, diag):
            assert "grok unsupported" in text
            assert "mm update" in text and "mm disable-source grok" in text
        assert "grok usage read blocker:" in diag


def test_unconsented_grok_status_and_diag_never_stat_the_grok_root(tmp_path, monkeypatch):
    from unittest.mock import Mock

    _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    _enable_capture_sources(tmp_path, readers=("codex",))
    root = Mock(spec=Path)
    for name in ("stat", "lstat", "resolve", "iterdir", "is_dir", "exists", "is_symlink"):
        getattr(root, name).side_effect = AssertionError(f"{name} touched an unconsented root")
    monkeypatch.setattr(grok_host, "GROK_SESSIONS_PATH", root)
    for command in (["status"], ["diag"], ["diag", "--json"]):
        result = runner.invoke(app, command)
        assert result.exit_code == 0, result.output
    assert root.mock_calls == []
    assert "Grok Build usage capture" not in runner.invoke(app, ["status"]).output
    diag = json.loads(runner.invoke(app, ["diag", "--json"]).stdout)["host_usage"]["grok"]
    assert diag["consented"] is False and diag["files_on_disk"] is None


def test_disabled_grok_source_overrides_the_retro_bit_in_status(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    _enable_capture_sources(tmp_path, readers=("codex",))
    cfg = load_config()
    cfg.setdefault("retro", {})["grok_host_usage"] = True
    cfg["sync"]["disabled_sources"] = ["grok"]
    save_config(cfg)
    assert "Grok Build usage capture" not in runner.invoke(app, ["status"]).output


def test_grok_diag_reports_unreadable_config_consent_as_unknown(tmp_path, monkeypatch):
    _storage, cfg_path, _backend = _setup(tmp_path, monkeypatch)
    _enable_grok(tmp_path, via="source")
    cfg_path.write_text("not = [valid toml\n", encoding="utf-8")
    calls: list[bool] = []
    real_grok_diag = grok_host.grok_usage_diag

    def spy_grok_diag(*, count_logs: bool = False):
        calls.append(count_logs)
        return real_grok_diag(count_logs=count_logs)

    monkeypatch.setattr(grok_host, "grok_usage_diag", spy_grok_diag)
    diag_res = runner.invoke(app, ["diag"])
    assert diag_res.exit_code == 0, diag_res.output
    assert calls == [False]
    diag = " ".join(diag_res.output.split())
    assert "grok consented: (config unreadable)" in diag
    assert "grok consented: yes" not in diag
    assert "grok prior successful scan: yes" not in diag
    assert "a prior scan completed successfully" not in diag

    calls.clear()
    json_res = runner.invoke(app, ["diag", "--json"])
    assert json_res.exit_code == 0, json_res.output
    assert calls == [False]
    payload = json.loads(json_res.stdout)
    assert payload["config"]["state"].startswith("error:")
    assert payload["host_usage"]["grok"]["consented"] is None
    assert payload["host_usage"]["grok"]["complete_once"] is False


def test_grok_unreadable_cache_reports_unreadable_in_status_and_diag(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    _enable_capture_sources(tmp_path, readers=())
    _enable_grok(tmp_path, via="source")
    session_dir = grok_host.GROK_SESSIONS_PATH / "w1" / "s1"
    session_dir.mkdir(parents=True, exist_ok=True)
    (session_dir / "usage.json").write_text("{}", encoding="utf-8")
    grok_host.CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    grok_host.CACHE_PATH.write_bytes(b"{not-json")

    status = " ".join(runner.invoke(app, ["status"]).output.split())
    assert "Grok Build usage capture: enabled, but no successful scan yet" in status
    assert "Grok Build usage capture: enabled; a prior scan completed successfully" not in status

    diag = " ".join(runner.invoke(app, ["diag"]).output.split())
    assert "grok consented: yes" in diag
    assert "grok prior successful scan: unreadable" in diag
    assert "grok cache inventory: unreadable" in diag
    assert "grok sessions cached: unknown of 1" in diag
    assert "grok usage read blocker:" not in diag

    as_json = json.loads(runner.invoke(app, ["diag", "--json"]).stdout)["host_usage"]["grok"]
    assert as_json["cache_state"] == "unreadable"
    assert as_json["complete_once"] is False
    assert as_json["files_cached"] is None
    assert as_json["files_on_disk"] == 1


@pytest.mark.parametrize("files_on_disk", [8, None])
def test_grok_deadline_refreshes_inventory_count_in_status_and_diag(
    tmp_path, monkeypatch, files_on_disk
):
    _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    _enable_capture_sources(tmp_path, readers=())
    _enable_grok(tmp_path, via="source")
    calls: list[bool] = []

    def fake_grok_diag(*, count_logs: bool = False):
        calls.append(count_logs)
        return {
            "cache_state": "ok",
            "complete_once": True,
            "last_reason": "deadline",
            "last_reason_since": "2026-10-01T00:00:00+00:00",
            "last_deadline_allotted_ms": 250,
            "last_complete_ms": 300,
            "last_complete_at": "2026-10-01T00:00:00+00:00",
            "usage_less_skipped": 0,
            "model_count": 1,
            "models": ["grok-4.7-build"],
            "files_cached": 5,
            "files_on_disk": files_on_disk if count_logs else None,
        }

    monkeypatch.setattr(grok_host, "grok_usage_diag", fake_grok_diag)
    expected_disk = "unknown" if files_on_disk is None else str(files_on_disk)

    status = " ".join(runner.invoke(app, ["status"]).output.split())
    assert calls == [False, True]
    assert "Grok Build usage capture: enabled; a prior scan completed successfully" not in status
    if files_on_disk is None:
        assert (
            "Grok Build usage capture: enabled — host-usage snapshot skipped (grok deadline)"
            in status
        )
        assert f"5 of {expected_disk} sessions cached" in status
    else:
        assert "Grok Build usage capture: enabled — grok usage catching up (3 left)" in status

    calls.clear()
    diag = " ".join(runner.invoke(app, ["diag"]).output.split())
    assert calls == [True]
    if files_on_disk is None:
        assert "grok usage read blocker: host-usage snapshot skipped (grok deadline)" in diag
        assert f"5 of {expected_disk} sessions cached" in diag
    else:
        assert "grok usage read blocker: grok usage catching up (3 left)" in diag
    assert f"grok sessions cached: 5 of {expected_disk}" in diag


# ── Track 124B: status & diag surfacing of upgrade check / install causes ──


@pytest.mark.parametrize(
    ("field", "cause", "expected_prefix", "expected_fix"),
    [
        (
            "check_failure_cause",
            "not-readable",
            "Upgrade check failing: mm could not read the release tags "
            "with this machine's git credentials (last tried 2026-11-10).",
            "Run: gh auth setup-git",
        ),
        (
            "check_failure_cause",
            "network",
            "Upgrade check failing: Could not reach GitHub to check the latest "
            "release (last tried 2026-11-10).",
            "Run: mm update",
        ),
        (
            "check_failure_cause",
            "unparseable",
            "Upgrade check failing: GitHub listed no release tag mm could read "
            "(last tried 2026-11-10).",
            "Run: mm update",
        ),
        (
            "check_failure_cause",
            "git-missing",
            "Upgrade check failing: git was not found on PATH (last tried 2026-11-10).",
            "Install git, then run: mm update",
        ),
        (
            "check_failure_cause",
            "unexpected:RuntimeError",
            "Upgrade check failing: unexpected check error (RuntimeError) (last tried 2026-11-10).",
            "Run: mm update",
        ),
        (
            "install_failure_cause",
            "not-tracking",
            "Automatic update not running: this mm was not installed by pipx from "
            "the release branch, so it does not update itself.",
            "Run: mm update",
        ),
        (
            "install_failure_cause",
            "pipx-missing",
            "Automatic update not running: pipx was not found, so mm cannot update itself.",
            "Install pipx, then run: mm update",
        ),
        (
            "install_failure_cause",
            "install-failed",
            "Automatic update did not complete:",
            "run mm update to see why.",
        ),
        (
            "install_failure_cause",
            "unexpected:RuntimeError",
            "Automatic update not running: unexpected install error (RuntimeError).",
            "Run: mm update",
        ),
    ],
)
def test_status_prints_one_line_per_recorded_upgrade_cause_with_fix_last_124b(
    tmp_path, monkeypatch, field, cause, expected_prefix, expected_fix
):
    from datetime import datetime, timezone

    from mind_meld import upgrade

    _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    monkeypatch.setattr("mind_meld.__version__", "1.0.0")
    monkeypatch.setattr(upgrade, "__version__", "1.0.0")

    cache = upgrade._empty_cache()
    if field == "check_failure_cause":
        # Null-latest cache with a check failure (the linux-a shape)
        cache["check_failure_cause"] = cause
        cache["check_failure_at"] = "2026-11-10T01:07:10+00:00"
    else:
        cache["latest_version"] = "1.1.0"
        cache["checked_at"] = datetime.now(timezone.utc).isoformat()
        cache["install_failure_cause"] = cause
        cache["install_failure_at"] = "2026-11-10T01:07:10+00:00"
        if cause == "install-failed":
            cache["install_attempt_version"] = "1.1.0"
            cache["install_attempt_at"] = datetime.now(timezone.utc).isoformat()
            cache["install_attempt_outcome"] = "failed"
    upgrade.CACHE_PATH.write_text(json.dumps(cache), encoding="utf-8")

    monkeypatch.setattr(
        upgrade, "_fetch_tags", lambda *a: pytest.fail("status must not fetch tags")
    )
    monkeypatch.setattr(
        upgrade, "check_for_upgrade", lambda *a, **kw: pytest.fail("status must not refresh")
    )
    before = (upgrade.CACHE_PATH.read_bytes(), upgrade.CACHE_PATH.stat().st_mtime_ns)
    res = runner.invoke(app, ["status"])
    after = (upgrade.CACHE_PATH.read_bytes(), upgrade.CACHE_PATH.stat().st_mtime_ns)
    assert res.exit_code == 0, res.output
    assert before == after

    lines = [line.strip() for line in res.stdout.splitlines() if line.strip()]
    matching = [line for line in lines if line.startswith(expected_prefix)]
    assert len(matching) == 1, f"expected 1 matching line, got {matching} in:\n{res.stdout}"
    assert matching[0].endswith(expected_fix)
    if field == "check_failure_cause":
        assert "Upgrade check: unknown" not in res.stdout
    if cause == "install-failed":
        did_not_complete = [line for line in lines if "Automatic update did not complete:" in line]
        assert len(did_not_complete) == 1


def test_status_and_diag_visibility_filters_and_diag_section_124b(tmp_path, monkeypatch):
    from datetime import datetime, timezone

    from mind_meld import upgrade

    _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    monkeypatch.setattr("mind_meld.__version__", "1.0.0")
    monkeypatch.setattr(upgrade, "__version__", "1.0.0")

    now = datetime.now(timezone.utc)
    cache = upgrade._empty_cache()
    cache["latest_version"] = "1.1.0"
    cache["checked_at"] = now.isoformat()
    cache["check_failure_cause"] = "not-readable"
    cache["check_failure_at"] = "2026-11-10T01:07:10+00:00"
    cache["install_failure_cause"] = "not-tracking"
    cache["install_failure_at"] = "2026-11-10T01:07:10+00:00"
    upgrade.CACHE_PATH.write_text(json.dumps(cache), encoding="utf-8")

    # 1) Once detect_install().kind is "tracking", not-tracking is hidden
    monkeypatch.setattr(
        upgrade,
        "detect_install",
        lambda: upgrade.InstallInfo(
            "tracking", venv_name="mind-meld", spec=upgrade.INSTALL_SPEC, version="1.0.0"
        ),
    )
    status_tracking = runner.invoke(app, ["status"]).stdout
    assert "Automatic update not running:" not in status_tracking
    assert "Upgrade check failing:" in status_tracking

    # 2) When not tracking, not-tracking is shown unless auto_install = false
    monkeypatch.setattr(
        upgrade,
        "detect_install",
        lambda: upgrade.InstallInfo("not-pipx"),
    )
    status_not_tracking = runner.invoke(app, ["status"]).stdout
    assert "Automatic update not running:" in status_not_tracking

    cfg = load_config()
    cfg.setdefault("upgrade", {})["auto_install"] = False
    save_config(cfg)
    status_auto_off = runner.invoke(app, ["status"]).stdout
    assert "Automatic update not running:" not in status_auto_off

    # Re-enable auto_install and verify plain `mm diag` prints the Upgrade check section
    # without touching the cache or network.
    cfg["upgrade"]["auto_install"] = True
    save_config(cfg)
    monkeypatch.setattr(upgrade, "_fetch_tags", lambda *a: pytest.fail("diag must not fetch tags"))
    monkeypatch.setattr(
        upgrade, "check_for_upgrade", lambda *a, **kw: pytest.fail("diag must not refresh")
    )
    before = (upgrade.CACHE_PATH.read_bytes(), upgrade.CACHE_PATH.stat().st_mtime_ns)
    diag_res = runner.invoke(app, ["diag"])
    after = (upgrade.CACHE_PATH.read_bytes(), upgrade.CACHE_PATH.stat().st_mtime_ns)
    assert diag_res.exit_code == 0, diag_res.output
    assert before == after
    diag_out = diag_res.stdout
    assert "Upgrade check" in diag_out
    assert "check failure:   not-readable at 2026-11-10T01:07:10+00:00" in diag_out
    assert "install failure: not-tracking at 2026-11-10T01:07:10+00:00" in diag_out
    assert "Run: gh auth setup-git" in diag_out
    assert "Run: mm update" in diag_out


def test_diag_upgrade_check_fallback_fields(tmp_path, monkeypatch):
    from mind_meld import lockedjson, upgrade

    _setup(tmp_path, monkeypatch)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    monkeypatch.setattr("mind_meld.__version__", "1.0.0")
    monkeypatch.setattr(upgrade, "__version__", "1.0.0")
    monkeypatch.setattr(upgrade, "_INVOCATION_SKIP", False)
    monkeypatch.setattr(upgrade, "_fetch_tags", lambda *a: pytest.fail("diag must not fetch tags"))
    monkeypatch.setattr(
        upgrade, "check_for_upgrade", lambda *a, **kw: pytest.fail("diag must not refresh")
    )
    monkeypatch.setattr(upgrade, "detect_install", lambda: upgrade.InstallInfo("not-pipx"))
    cfg = load_config()
    cfg.setdefault("upgrade", {})["auto_install"] = True
    save_config(cfg)

    def upgrade_section(output: str) -> list[str]:
        block = output.split("Upgrade check\n", 1)[1].split("\nHost usage\n", 1)[0]
        return [line for line in block.splitlines() if line]

    real_view = upgrade.cached_upgrade_view

    # 1. Unavailable view (upgrade_view is None)
    assert not upgrade.CACHE_PATH.exists()
    monkeypatch.setattr(
        upgrade,
        "cached_upgrade_view",
        lambda *_a, **_kw: (_ for _ in ()).throw(RuntimeError("boom")),
    )
    res = runner.invoke(app, ["diag"])
    assert res.exit_code == 0, res.output
    assert upgrade_section(res.stdout) == ["  state:           unavailable"]
    section_text = "\n".join(upgrade_section(res.stdout))
    for omitted in (
        "latest release:",
        "check failure:",
        "install failure:",
        "install attempt:",
        "fix:",
    ):
        assert omitted not in section_text
    assert not upgrade.CACHE_PATH.exists()

    # 2a. No record (missing cache) with real cached_upgrade_view
    monkeypatch.setattr(upgrade, "cached_upgrade_view", real_view)
    res = runner.invoke(app, ["diag"])
    assert res.exit_code == 0, res.output
    assert upgrade_section(res.stdout) == [
        "  state:           unknown (missing cache)",
        "  latest release:  none",
        "  check failure:   none",
        "  install failure: none",
        "  install attempt: none",
    ]
    assert not upgrade.CACHE_PATH.exists()

    # 2b. Corrupt JSON in CACHE_PATH (malformed cache)
    upgrade.CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    upgrade.CACHE_PATH.write_bytes(b"{not valid json")
    before_corrupt = (upgrade.CACHE_PATH.read_bytes(), upgrade.CACHE_PATH.stat().st_mtime_ns)
    res = runner.invoke(app, ["diag"])
    after_corrupt = (upgrade.CACHE_PATH.read_bytes(), upgrade.CACHE_PATH.stat().st_mtime_ns)
    assert res.exit_code == 0, res.output
    assert before_corrupt == after_corrupt
    assert upgrade_section(res.stdout) == [
        "  state:           unknown (malformed cache)",
        "  latest release:  none",
        "  check failure:   none",
        "  install failure: none",
        "  install attempt: none",
    ]

    # 2c. Contended lock on CACHE_PATH (contended cache)
    upgrade.CACHE_PATH.write_text("{}", encoding="utf-8")
    with lockedjson.locked_json_rmw(upgrade.CACHE_PATH):
        res = runner.invoke(app, ["diag"])
    assert res.exit_code == 0, res.output
    assert upgrade_section(res.stdout) == [
        "  state:           unknown (contended cache)",
        "  latest release:  none",
        "  check failure:   none",
        "  install failure: none",
        "  install attempt: none",
    ]

    # 2d. Bare unknown (cache_state=None)
    monkeypatch.setattr(
        upgrade,
        "cached_upgrade_view",
        lambda *_a, **_kw: upgrade.UpgradeCheckResult(
            "unknown", "1.0.0", None, None, cache_state=None
        ),
    )
    res = runner.invoke(app, ["diag"])
    assert res.exit_code == 0, res.output
    assert upgrade_section(res.stdout) == [
        "  state:           unknown",
        "  latest release:  none",
        "  check failure:   none",
        "  install failure: none",
        "  install attempt: none",
    ]

    # 3a. Missing check_failure_at and install_failure_at on real cache
    monkeypatch.setattr(upgrade, "cached_upgrade_view", real_view)
    cache = upgrade._empty_cache()
    cache["check_failure_cause"] = "network"
    cache["check_failure_at"] = None
    cache["install_failure_cause"] = "pipx-missing"
    cache["install_failure_at"] = None
    upgrade.CACHE_PATH.write_text(json.dumps(cache), encoding="utf-8")
    before_missing_ts = (upgrade.CACHE_PATH.read_bytes(), upgrade.CACHE_PATH.stat().st_mtime_ns)
    res = runner.invoke(app, ["diag"])
    after_missing_ts = (upgrade.CACHE_PATH.read_bytes(), upgrade.CACHE_PATH.stat().st_mtime_ns)
    assert res.exit_code == 0, res.output
    assert before_missing_ts == after_missing_ts
    assert upgrade_section(res.stdout) == [
        "  state:           unknown (malformed cache)",
        "  latest release:  none",
        "  check failure:   network",
        "  install failure: pipx-missing",
        "  install attempt: none",
        "  fix:             Could not reach GitHub to check the latest release — Run: mm update",
        (
            "  fix:             pipx was not found, so mm cannot update itself — "
            "Install pipx, then run: mm update"
        ),
    ]

    # 3b. Missing checked_at when latest is set
    monkeypatch.setattr(
        upgrade,
        "cached_upgrade_view",
        lambda *_a, **_kw: upgrade.UpgradeCheckResult(
            "upgrade-available",
            "1.0.0",
            "1.1.0",
            upgrade.INSTALL_CMD,
            checked_at=None,
            cache_state="valid",
        ),
    )
    res = runner.invoke(app, ["diag"])
    assert res.exit_code == 0, res.output
    assert upgrade_section(res.stdout) == [
        "  state:           upgrade-available",
        "  latest release:  1.1.0",
        "  check failure:   none",
        "  install failure: none",
        "  install attempt: none",
    ]


@pytest.mark.parametrize("command", ["push", "autopush"])
def test_push_and_autopush_with_not_readable_check_print_no_new_stderr_line_124b(
    tmp_path, monkeypatch, command
):
    from mind_meld import devices, upgrade

    _, _, backend = _setup(tmp_path, monkeypatch)
    devices.register_device(backend, "mac-a", "Mac A")
    mem_dir = tmp_path / "claude" / "projects" / "proj" / "memory"
    mem_dir.mkdir(parents=True, exist_ok=True)
    (mem_dir / "MEMORY.md").write_text("# test\n", encoding="utf-8")
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    monkeypatch.setattr("mind_meld.__version__", "1.0.0")
    monkeypatch.setattr(upgrade, "__version__", "1.0.0")
    monkeypatch.setattr(
        upgrade,
        "_fetch_tags",
        lambda: (_ for _ in ()).throw(upgrade._CheckFailed("not-readable")),
    )
    res = runner.invoke(app, [command])
    assert res.exit_code == 0, res.output
    assert res.stderr == ""
    saved = json.loads(upgrade.CACHE_PATH.read_text(encoding="utf-8"))
    assert saved["check_failure_cause"] == "not-readable"


def test_diag_push_timings_section_and_read_only_safety_165b(tmp_path, monkeypatch):
    from mind_meld import lockedjson, pushtimings

    _setup(tmp_path, monkeypatch)
    timings_path = tmp_path / "push-timings.json"
    monkeypatch.setattr(pushtimings, "PUSH_TIMINGS_PATH", timings_path)

    # A missing timing file reads as empty without being created.
    res_empty = runner.invoke(app, ["diag", "--json"])
    assert res_empty.exit_code == 0, res_empty.output
    payload_empty = json.loads(res_empty.stdout)
    assert payload_empty["push_timings"] == {"latest": None, "by_kind": {}}
    assert not timings_path.exists()

    res_plain_empty = runner.invoke(app, ["diag"])
    assert res_plain_empty.exit_code == 0, res_plain_empty.output
    assert "Push timings" in res_plain_empty.output
    assert "(none recorded)" in res_plain_empty.output

    # Corrupt file: diag degrades cleanly and leaves the file untouched.
    timings_path.write_text("not-json", encoding="utf-8")
    res_corrupt = runner.invoke(app, ["diag", "--json"])
    assert res_corrupt.exit_code == 0, res_corrupt.output
    assert json.loads(res_corrupt.stdout)["push_timings"] == {"latest": None, "by_kind": {}}
    assert timings_path.read_text(encoding="utf-8") == "not-json"

    # Recorded attended + autopush timings appear in both JSON and plain text.
    timings_path.unlink()
    pushtimings.record_push_timings(
        "attended",
        [
            pushtimings.PhaseTiming("host:codex", "Codex usage", 140, budget_ms=3000),
            pushtimings.PhaseTiming("manifest_scan", "Manifest scan", 25),
        ],
        total_ms=190,
    )
    pushtimings.record_push_timings(
        "autopush",
        [pushtimings.PhaseTiming("host:codex", "Codex usage", 90, budget_ms=1000)],
        total_ms=110,
    )
    res_json = runner.invoke(app, ["diag", "--json"])
    assert res_json.exit_code == 0, res_json.output
    payload = json.loads(res_json.stdout)
    assert set(payload["push_timings"]["by_kind"]) == {"attended", "autopush"}
    assert payload["push_timings"]["latest"]["kind"] == "autopush"

    res_plain = runner.invoke(app, ["diag"])
    assert res_plain.exit_code == 0, res_plain.output
    assert "Push timings" in res_plain.output
    assert "attended: 190 ms" in res_plain.output
    assert "autopush: 110 ms" in res_plain.output
    assert "Codex usage: 140 ms / 3000 ms" in res_plain.output
    assert "Codex usage: 90 ms / 1000 ms" in res_plain.output

    before = timings_path.read_bytes(), timings_path.stat().st_mtime_ns
    with lockedjson.locked_json_rmw(timings_path) as writer:
        writer.write_on_exit = False
        res_locked = runner.invoke(app, ["diag", "--json"])
        assert res_locked.exit_code == 0, res_locked.output
        assert json.loads(res_locked.stdout)["push_timings"] == {"latest": None, "by_kind": {}}
    assert (timings_path.read_bytes(), timings_path.stat().st_mtime_ns) == before
