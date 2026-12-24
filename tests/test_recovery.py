"""Tests for corrupt-manifest recovery during push.

Covers:
- tri-state _fetch_remote_manifest (ok / missing / corrupt) — additional coverage
  beyond test_additive_sync.py::TestConflictManifestMerge
- _recover_prior_manifest chain: sidecar → peer → refuse
- sidecar read/write
- integration: two device_ids on one LocalBackend, delete→corrupt→recover cycle
"""

from __future__ import annotations

import inspect
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest
import typer

from mind_meld import core, sidecar
from mind_meld.cli import _push_core
from mind_meld.crypto import encrypt
from mind_meld.devices import register_device
from mind_meld.manifest import serialize_manifest
from mind_meld.storage.local import LocalBackend
from tests.syncthing_folder import SyncthingFolder

PASSPHRASE = "test-passphrase"
MEMORY_KB = 1024


# ── helpers ──────────────────────────────────────────────────────────


def _isolate_sidecar(monkeypatch, tmp_path):
    """Redirect the sidecar to a per-test tmp directory."""
    isolated_dir = tmp_path / "sidecar-home"
    monkeypatch.setattr(sidecar, "SIDECAR_DIR", isolated_dir)
    return isolated_dir


def _put_manifest(backend: LocalBackend, device_id: str, manifest: dict) -> None:
    enc = encrypt(serialize_manifest(manifest), PASSPHRASE, memory_kb=MEMORY_KB)
    backend.put(f"manifests/{device_id}/manifest.json.enc", enc)


def _make_manifest(device_id: str, files: dict, tombstones: dict | None = None) -> dict:
    return {
        "device_id": device_id,
        "device_name": f"dev-{device_id}",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "sources": {
            "claude": {"base_path": "~/.claude", "files": files},
        },
        "tombstones": tombstones or {},
    }


# ── _recover_prior_manifest ──────────────────────────────────────────


class TestRecoverPriorManifest:
    def test_signature_excludes_quiet(self):
        assert "quiet" not in inspect.signature(core._recover_prior_manifest).parameters

    def test_ok_passes_through(self, tmp_path):
        backend = LocalBackend(tmp_path / "storage")
        manifest = _make_manifest("abc", {"a.md": {"sha256": "aaa"}})
        fetch = core.ManifestFetch(status="ok", manifest=manifest)

        out = core._recover_prior_manifest(fetch, backend, "abc", PASSPHRASE, MEMORY_KB)
        assert out is manifest

    @pytest.mark.parametrize("dry_run", [False, True])
    @pytest.mark.parametrize("has_sidecar", [True, False])
    def test_conflict_copies_only_merges_sidecar_and_always_warns(
        self, tmp_path, monkeypatch, capsys, has_sidecar, dry_run
    ):
        _isolate_sidecar(monkeypatch, tmp_path)
        backend = LocalBackend(tmp_path / "storage")
        copies = _make_manifest("abc", {"a.md": {"sha256": "aaa"}})
        if has_sidecar:
            deleted = {"deleted_at": datetime.now(timezone.utc).isoformat(), "device_id": "abc"}
            sidecar.write(
                _make_manifest(
                    "abc", {"a.md": {"sha256": "aaa"}}, tombstones={"claude:gone.md": deleted}
                )
            )
        fetch = core.ManifestFetch(status="ok", manifest=copies, conflict_copies_only=True)

        out = core._recover_prior_manifest(
            fetch, backend, "abc", PASSPHRASE, MEMORY_KB, dry_run=dry_run
        )
        captured = capsys.readouterr()
        # Autopush (quiet) and attended runs both surface this data-at-risk rewrite on stderr.
        assert captured.out == ""
        text = " ".join(captured.err.split())
        assert "mm: warning:" in text
        assert "held only by conflict copies" in text
        assert ("mm push would rewrite it" in text) == dry_run
        if has_sidecar:
            assert "claude:gone.md" in out["tombstones"]
            assert "keeping deletion records from the local sidecar" in text
        else:
            assert out is copies
            assert "Recent local deletions may be lost" in text

    def test_missing_returns_none(self, tmp_path):
        """First push: missing means 'no prior state', tombstones should be empty.
        Refusing here would break every first push."""
        backend = LocalBackend(tmp_path / "storage")
        fetch = core.ManifestFetch(status="missing")

        out = core._recover_prior_manifest(fetch, backend, "abc", PASSPHRASE, MEMORY_KB)
        assert out is None

    def test_corrupt_recovers_from_sidecar(self, tmp_path, monkeypatch):
        """Corrupt + sidecar exists → use sidecar as prior state."""
        _isolate_sidecar(monkeypatch, tmp_path)
        backend = LocalBackend(tmp_path / "storage")
        prior = _make_manifest(
            "abc",
            {"a.md": {"sha256": "aaa"}},
            tombstones={
                "claude:gone.md": {"deleted_at": "2026-04-21T00:00:00+00:00", "device_id": "abc"}
            },
        )
        sidecar.write(prior)

        fetch = core.ManifestFetch(status="corrupt")
        out = core._recover_prior_manifest(fetch, backend, "abc", PASSPHRASE, MEMORY_KB)
        assert out is not None
        assert out["tombstones"] == prior["tombstones"]
        assert out["sources"] == prior["sources"]

    def test_corrupt_falls_back_to_peers(self, tmp_path, monkeypatch):
        """Corrupt + no sidecar + peers with tombstones → peer fallback."""
        _isolate_sidecar(monkeypatch, tmp_path)
        backend = LocalBackend(tmp_path / "storage")
        register_device(backend, "me", "me-host")
        register_device(backend, "peer1", "peer-host")

        peer_manifest = _make_manifest(
            "peer1",
            {"a.md": {"sha256": "aaa"}},
            tombstones={
                "claude:deleted-by-peer.md": {
                    "deleted_at": datetime.now(timezone.utc).isoformat(),
                    "device_id": "peer1",
                }
            },
        )
        _put_manifest(backend, "peer1", peer_manifest)

        fetch = core.ManifestFetch(status="corrupt")
        out = core._recover_prior_manifest(fetch, backend, "me", PASSPHRASE, MEMORY_KB)
        assert out is not None
        # Synthetic prior: empty sources, peer tombstones carried forward
        assert out["sources"] == {}
        assert "claude:deleted-by-peer.md" in out["tombstones"]

    def test_corrupt_no_sidecar_no_peers_refuses(self, tmp_path, monkeypatch):
        """Corrupt + no sidecar + no peers → typer.Exit (via _error)."""
        _isolate_sidecar(monkeypatch, tmp_path)
        backend = LocalBackend(tmp_path / "storage")
        register_device(backend, "me", "me-host")

        fetch = core.ManifestFetch(status="corrupt")
        with pytest.raises(typer.Exit):
            core._recover_prior_manifest(fetch, backend, "me", PASSPHRASE, MEMORY_KB)

    def test_corrupt_peers_all_corrupt_refuses(self, tmp_path, monkeypatch):
        """Corrupt + no sidecar + peers exist but all corrupt → refuse."""
        _isolate_sidecar(monkeypatch, tmp_path)
        backend = LocalBackend(tmp_path / "storage")
        register_device(backend, "me", "me-host")
        register_device(backend, "peer1", "peer-host")
        backend.put("manifests/peer1/manifest.json.enc", b"garbage")

        fetch = core.ManifestFetch(status="corrupt")
        with pytest.raises(typer.Exit):
            core._recover_prior_manifest(fetch, backend, "me", PASSPHRASE, MEMORY_KB)


# ── Track 87A: vanished and Syncthing-copied own manifests ────────────

STAMP = "sync-conflict-20260101-101010-ABCDEFG"
MKEY = "manifests/abc/manifest.json.enc"


class TestVanishedManifest:
    """A manifest that was there and is gone mid-read is not a first push."""

    @pytest.mark.parametrize("vanish_on_read", [1, 2])
    def test_vanished_canonical_reads_missing_with_the_flag_not_corrupt(
        self, tmp_path, monkeypatch, vanish_on_read
    ):
        folder = SyncthingFolder(tmp_path / "storage")
        _put_manifest(folder, "abc", _make_manifest("abc", {"a.md": {"sha256": "aaa"}}))
        original_get = folder.get
        reads = 0

        def get(key, **kwargs):
            nonlocal reads
            if key == MKEY:
                reads += 1
                if reads == vanish_on_read:
                    folder.vanish_at_open(key)
            return original_get(key, **kwargs)

        monkeypatch.setattr(folder, "get", get)

        fetch = core._fetch_remote_manifest(folder, "abc", PASSPHRASE, MEMORY_KB)

        assert (fetch.status, fetch.vanished) == ("missing", True)
        assert fetch.manifest is None
        assert folder.sleeps == [0.05, 0.1, 0.2]

    @pytest.mark.parametrize("corrupt_canonical", [False, True])
    @pytest.mark.parametrize("final_read", ["vanished", "corrupt", "permission"])
    def test_validated_copy_final_read_distinguishes_absence_from_corruption(
        self, tmp_path, monkeypatch, corrupt_canonical, final_read
    ):
        folder = SyncthingFolder(tmp_path / "storage")
        copy_key = MKEY.replace("manifest.json.enc", f"manifest.json.{STAMP}.enc")
        folder.put(
            copy_key,
            encrypt(serialize_manifest(_make_manifest("abc", {})), PASSPHRASE, MEMORY_KB),
        )
        if corrupt_canonical:
            folder.put(MKEY, b"corrupt")
        copy_path = folder.root / copy_key
        original_read = Path.read_bytes
        reads = 0

        def read(path):
            nonlocal reads
            if path == copy_path:
                reads += 1
                if reads == 3:  # The format scan and validation already read it.
                    if final_read == "vanished":
                        path.unlink()
                    elif final_read == "corrupt":
                        return b"corrupt replacement"
                    else:
                        raise PermissionError("copy became unreadable")
            return original_read(path)

        monkeypatch.setattr(Path, "read_bytes", read)

        fetch = core._fetch_remote_manifest(folder, "abc", PASSPHRASE, MEMORY_KB)

        assert reads == 3
        missing = not corrupt_canonical and final_read == "vanished"
        assert fetch.status == ("missing" if missing else "corrupt")
        assert fetch.vanished is missing
        assert fetch.manifest is None

    def test_never_existing_manifest_is_a_plain_first_push(self, tmp_path):
        folder = SyncthingFolder(tmp_path / "storage")

        fetch = core._fetch_remote_manifest(folder, "abc", PASSPHRASE, MEMORY_KB)

        assert (fetch.status, fetch.vanished) == ("missing", False)
        assert folder.sleeps == []

    def test_manifest_replaced_mid_read_is_read_after_the_retry(self, tmp_path):
        folder = SyncthingFolder(tmp_path / "storage")
        _put_manifest(folder, "abc", _make_manifest("abc", {"a.md": {"sha256": "aaa"}}))
        folder.vanish_at_open(MKEY, reappear_after=1)

        fetch = core._fetch_remote_manifest(folder, "abc", PASSPHRASE, MEMORY_KB)

        assert fetch.is_ok and fetch.vanished is False
        assert "a.md" in fetch.manifest["sources"]["claude"]["files"]

    def test_vanished_canonical_with_a_syncthing_copy_reads_the_copy(self, tmp_path):
        folder = SyncthingFolder(tmp_path / "storage")
        _put_manifest(folder, "abc", _make_manifest("abc", {"a.md": {"sha256": "aaa"}}))
        folder.put(
            MKEY.replace("manifest.json.enc", f"manifest.json.{STAMP}.enc"), folder.get(MKEY)
        )
        folder.vanish_at_open(MKEY)

        fetch = core._fetch_remote_manifest(folder, "abc", PASSPHRASE, MEMORY_KB)

        assert fetch.is_ok and fetch.conflict_copies_only and fetch.vanished

    def test_syncthing_manifest_copy_merges_with_the_canonical(self, tmp_path):
        folder = SyncthingFolder(tmp_path / "storage")
        _put_manifest(folder, "abc", _make_manifest("abc", {"a.md": {"sha256": "aaa"}}))
        copy = _make_manifest(
            "abc",
            {"b.md": {"sha256": "bbb"}},
            tombstones={
                "claude:gone.md": {"deleted_at": "2026-04-21T00:00:00+00:00", "device_id": "abc"}
            },
        )
        folder.put(
            MKEY.replace("manifest.json.enc", f"manifest.json.{STAMP}.enc"),
            encrypt(serialize_manifest(copy), PASSPHRASE, memory_kb=MEMORY_KB),
        )

        fetch = core._fetch_remote_manifest(folder, "abc", PASSPHRASE, MEMORY_KB)

        assert fetch.is_ok and not fetch.conflict_copies_only
        assert set(fetch.manifest["sources"]["claude"]["files"]) == {"a.md", "b.md"}
        assert "claude:gone.md" in fetch.manifest["tombstones"]

    def test_copy_that_vanishes_during_validation_is_skipped_silently(self, tmp_path, capsys):
        folder = SyncthingFolder(tmp_path / "storage")
        _put_manifest(folder, "abc", _make_manifest("abc", {"a.md": {"sha256": "aaa"}}))
        copy_name = f"manifest.json.{STAMP}.enc"
        folder.put(MKEY.replace("manifest.json.enc", copy_name), b"being-replaced")
        folder.vanish_copy_at_validation(copy_name)

        fetch = core._fetch_remote_manifest(folder, "abc", PASSPHRASE, MEMORY_KB)

        assert fetch.is_ok and not fetch.conflict_copies_only
        assert "suspicious" not in capsys.readouterr().err

    def test_recover_sends_a_vanished_own_manifest_through_the_sidecar(self, tmp_path, monkeypatch):
        _isolate_sidecar(monkeypatch, tmp_path)
        backend = LocalBackend(tmp_path / "storage")
        prior = _make_manifest(
            "abc",
            {"a.md": {"sha256": "aaa"}},
            tombstones={
                "claude:gone.md": {"deleted_at": "2026-04-21T00:00:00+00:00", "device_id": "abc"}
            },
        )
        sidecar.write(prior)

        fetch = core.ManifestFetch(status="missing", vanished=True)
        out = core._recover_prior_manifest(fetch, backend, "abc", PASSPHRASE, MEMORY_KB)

        assert out is not None and out["tombstones"] == prior["tombstones"]

    def test_recover_vanished_falls_back_to_peers_then_refuses_with_a_wait_remedy(
        self, tmp_path, monkeypatch, capsys
    ):
        _isolate_sidecar(monkeypatch, tmp_path)
        backend = LocalBackend(tmp_path / "storage")
        register_device(backend, "me", "me-host")
        fetch = core.ManifestFetch(status="missing", vanished=True)

        with pytest.raises(typer.Exit):
            core._recover_prior_manifest(fetch, backend, "me", PASSPHRASE, MEMORY_KB)
        err = capsys.readouterr().err
        assert "still arriving from sync" in err and "Wait for the sync to finish" in err
        assert "mm init" not in err

        register_device(backend, "peer1", "peer-host")
        _put_manifest(
            backend,
            "peer1",
            _make_manifest(
                "peer1",
                {},
                tombstones={
                    "claude:by-peer.md": {
                        "deleted_at": datetime.now(timezone.utc).isoformat(),
                        "device_id": "peer1",
                    }
                },
            ),
        )
        out = core._recover_prior_manifest(fetch, backend, "me", PASSPHRASE, MEMORY_KB)
        assert out is not None and "claude:by-peer.md" in out["tombstones"]

    def test_first_push_missing_still_has_no_prior_state(self, tmp_path):
        backend = LocalBackend(tmp_path / "storage")

        out = core._recover_prior_manifest(
            core.ManifestFetch(status="missing"), backend, "abc", PASSPHRASE, MEMORY_KB
        )

        assert out is None

    def test_push_with_a_vanished_own_manifest_keeps_the_sidecar_tombstones(
        self, tmp_path, monkeypatch
    ):
        _isolate_sidecar(monkeypatch, tmp_path)
        storage_path = tmp_path / "storage"
        folder = SyncthingFolder(storage_path)
        monkeypatch.setattr("mind_meld.cli.get_backend", lambda config: folder)
        claude_a = tmp_path / "claude-a"
        (claude_a / "projects" / "p1" / "memory").mkdir(parents=True)
        (claude_a / "projects" / "p1" / "memory" / "keep.md").write_text("stays")
        (claude_a / "projects" / "p1" / "memory" / "kill.md").write_text("doomed")
        register_device(folder, "mac-a", "mac-a-name")
        config_a = {
            "device": {"id": "mac-a", "name": "mac-a-name"},
            "storage": {"path": str(storage_path)},
            "crypto": {"argon2_memory_kb": MEMORY_KB},
            "sync": {
                "claude_dir": str(claude_a),
                "max_file_size": 52_428_800,
                "sources": [{"name": "claude", "path": str(claude_a), "type": "claude"}],
            },
        }
        _push_core(config_a, PASSPHRASE, MEMORY_KB, quiet=True)
        (claude_a / "projects" / "p1" / "memory" / "kill.md").unlink()
        _push_core(config_a, PASSPHRASE, MEMORY_KB, quiet=True)

        # Syncthing is replacing this Mac's own manifest at the next push.
        folder.vanish_at_open("manifests/mac-a/manifest.json.enc")
        _push_core(config_a, PASSPHRASE, MEMORY_KB, quiet=True)

        fetch = core._fetch_remote_manifest(folder, "mac-a", PASSPHRASE, MEMORY_KB)
        assert fetch.is_ok
        assert any("kill.md" in key for key in fetch.manifest.get("tombstones", {})), (
            "a vanished own manifest was read as a first push and dropped its tombstones"
        )


# ── sidecar ──────────────────────────────────────────────────────────


class TestSidecar:
    def test_write_then_read_roundtrip(self, tmp_path, monkeypatch):
        _isolate_sidecar(monkeypatch, tmp_path)
        manifest = _make_manifest("abc", {"a.md": {"sha256": "aaa"}})
        sidecar.write(manifest)
        assert sidecar.read("abc") == manifest

    def test_read_missing_returns_none(self, tmp_path, monkeypatch):
        _isolate_sidecar(monkeypatch, tmp_path)
        assert sidecar.read("abc") is None

    def test_read_corrupt_returns_none(self, tmp_path, monkeypatch):
        _isolate_sidecar(monkeypatch, tmp_path)
        sidecar.SIDECAR_DIR.mkdir(parents=True, exist_ok=True)
        sidecar.sidecar_path().write_text("not json {")
        assert sidecar.read("abc") is None

    def test_read_rejects_wrong_device_id(self, tmp_path, monkeypatch):
        """A sidecar written for device A must NOT be usable by device B.
        Cross-model critical finding: stale sidecar from a previous `mm init`
        could otherwise bulk-tombstone files the new device never had."""
        _isolate_sidecar(monkeypatch, tmp_path)
        manifest = _make_manifest("device-a", {"a.md": {"sha256": "aaa"}})
        sidecar.write(manifest)
        # Same file, read by the "wrong" device id:
        assert sidecar.read("device-b") is None, "sidecar.read must refuse cross-device reuse"
        # Same device id still works:
        assert sidecar.read("device-a") == manifest

    def test_read_rejects_missing_structural_keys(self, tmp_path, monkeypatch):
        """Sidecar without a `sources` or `tombstones` dict is treated as
        corrupt — guards against tampered sidecars injecting fake tombstones."""
        _isolate_sidecar(monkeypatch, tmp_path)
        sidecar.SIDECAR_DIR.mkdir(parents=True, exist_ok=True)
        sidecar.sidecar_path().write_text(json.dumps({"device_id": "abc", "totally": "bogus"}))
        assert sidecar.read("abc") is None

    def test_read_rejects_non_dict_sources(self, tmp_path, monkeypatch):
        """sources must be a dict. A crafted sidecar with `sources: [...]`
        would otherwise slip past into generate_tombstones and crash."""
        _isolate_sidecar(monkeypatch, tmp_path)
        sidecar.SIDECAR_DIR.mkdir(parents=True, exist_ok=True)
        sidecar.sidecar_path().write_text(
            json.dumps(
                {
                    "device_id": "abc",
                    "sources": ["not a dict"],
                    "tombstones": {},
                }
            )
        )
        assert sidecar.read("abc") is None

    def test_write_is_atomic_no_stray_tmp(self, tmp_path, monkeypatch):
        _isolate_sidecar(monkeypatch, tmp_path)
        sidecar.write(_make_manifest("abc", {}))
        siblings = list(sidecar.SIDECAR_DIR.iterdir())
        # only the canonical file should remain; no leftover `.tmp` siblings
        names = [p.name for p in siblings]
        assert "last-push.json" in names
        tmps = [n for n in names if n.endswith(".tmp")]
        assert tmps == [], f"leftover tmp files: {tmps}"

    def test_read_returns_normalized_v2_shape(self, tmp_path, monkeypatch):
        """Contract: sidecar.read goes through deserialize+validate+normalize,
        so callers downstream of `_recover_prior_manifest` may rely on the
        same v2 shape they get from `_fetch_remote_manifest`. The structural
        check still runs against the RAW parsed dict (so a tampered sidecar
        missing keys is still rejected — see test_read_rejects_missing_*)."""
        _isolate_sidecar(monkeypatch, tmp_path)
        manifest = _make_manifest("abc", {"a.md": {"sha256": "aaa"}})
        sidecar.write(manifest)
        loaded = sidecar.read("abc")
        assert loaded is not None
        assert isinstance(loaded.get("sources"), dict)
        assert isinstance(loaded.get("tombstones"), dict)
        # Round-trip preserves the source content.
        assert loaded["sources"]["claude"]["files"] == {"a.md": {"sha256": "aaa"}}

    def test_read_handles_manifesterror_path(self, tmp_path, monkeypatch):
        """Bad bytes raise ManifestError inside deserialize_manifest; sidecar.read
        catches it and returns None. Regression for the load_manifest refactor —
        the old code caught json.JSONDecodeError, the new code catches the
        wrapping ManifestError. Both paths must return None."""
        _isolate_sidecar(monkeypatch, tmp_path)
        sidecar.SIDECAR_DIR.mkdir(parents=True, exist_ok=True)
        # Truncated UTF-16 (raises UnicodeDecodeError, wrapped as ManifestError)
        sidecar.sidecar_path().write_bytes(b"\xff\xfe{ \x00")
        assert sidecar.read("abc") is None

    def test_write_routes_through_fsutil_with_fsync_true(self, tmp_path, monkeypatch):
        """Sidecar.write must go through fsutil.atomic_write_bytes with
        fsync=True — durability is load-bearing for corrupt-manifest recovery."""
        _isolate_sidecar(monkeypatch, tmp_path)
        calls: list[dict] = []

        real_write = sidecar.fsutil.atomic_write_bytes

        def spy_write(path, data, *, fsync=False, mode=None):
            calls.append({"path": path, "fsync": fsync, "mode": mode})
            real_write(path, data, fsync=fsync, mode=mode)

        monkeypatch.setattr(sidecar.fsutil, "atomic_write_bytes", spy_write)
        sidecar.write(_make_manifest("abc", {}))
        assert len(calls) == 1
        assert calls[0]["fsync"] is True
        assert calls[0]["mode"] == 0o600

    def test_write_raises_storage_error_on_filesystem_failure(self, tmp_path, monkeypatch):
        """Regression: sidecar.write raises StorageError (not OSError)
        after the fsutil migration. Callers must catch both."""
        from mind_meld.errors import StorageError

        _isolate_sidecar(monkeypatch, tmp_path)

        def bad_write(path, data, *, fsync=False, mode=None):
            raise StorageError("simulated disk failure")

        monkeypatch.setattr(sidecar.fsutil, "atomic_write_bytes", bad_write)
        with pytest.raises(StorageError):
            sidecar.write(_make_manifest("abc", {}))


# ── _collect_peer_tombstones ─────────────────────────────────────────


class TestCollectPeerTombstones:
    def test_skips_self_device(self, tmp_path):
        backend = LocalBackend(tmp_path / "storage")
        register_device(backend, "me", "me-host")
        register_device(backend, "peer1", "peer-host")

        my_manifest = _make_manifest(
            "me",
            {},
            tombstones={"claude:mine.md": {"deleted_at": "2026-04-21", "device_id": "me"}},
        )
        peer_manifest = _make_manifest(
            "peer1",
            {},
            tombstones={
                "claude:theirs.md": {
                    "deleted_at": datetime.now(timezone.utc).isoformat(),
                    "device_id": "peer1",
                }
            },
        )
        _put_manifest(backend, "me", my_manifest)
        _put_manifest(backend, "peer1", peer_manifest)

        out = core._collect_peer_tombstones(backend, "me", PASSPHRASE, MEMORY_KB)
        # mine.md must not appear — we skip self
        assert "claude:mine.md" not in out
        assert "claude:theirs.md" in out

    def test_empty_when_no_peers(self, tmp_path):
        backend = LocalBackend(tmp_path / "storage")
        register_device(backend, "me", "me-host")
        out = core._collect_peer_tombstones(backend, "me", PASSPHRASE, MEMORY_KB)
        assert out == {}


# ── Integration: delete → corrupt → recover cycle ────────────────────


class TestPushRewriteOnRecovery:
    """Regression: after recovering from a corrupt manifest, _push_core MUST
    rewrite the remote manifest even if local file diffs are zero. Otherwise
    the corrupt manifest stays in place and recovered tombstones never
    republish (Codex finding X1)."""

    def test_corrupt_remote_healed_when_no_file_changes(self, tmp_path, monkeypatch):
        _isolate_sidecar(monkeypatch, tmp_path)

        storage_path = tmp_path / "storage"
        backend = LocalBackend(storage_path)

        claude_a = tmp_path / "claude-a"
        (claude_a / "projects" / "p1" / "memory").mkdir(parents=True)
        (claude_a / "projects" / "p1" / "memory" / "keep.md").write_text("stays")

        register_device(backend, "mac-a", "mac-a")
        config_a = {
            "device": {"id": "mac-a", "name": "mac-a"},
            "storage": {"path": str(storage_path)},
            "crypto": {"argon2_memory_kb": MEMORY_KB},
            "sync": {
                "claude_dir": str(claude_a),
                "max_file_size": 52_428_800,
                "sources": [
                    {"name": "claude", "path": str(claude_a), "type": "claude"},
                ],
            },
        }

        # First push: legit state persisted to both remote and sidecar.
        _push_core(config_a, PASSPHRASE, MEMORY_KB, quiet=True)

        # Corrupt the remote manifest. Local files unchanged.
        backend.put("manifests/mac-a/manifest.json.enc", b"garbage")

        # Without the fix, this push would report "Nothing to push" and
        # leave the corrupt manifest in place. With the fix, recovery
        # kicks in and the manifest is rewritten.
        _push_core(config_a, PASSPHRASE, MEMORY_KB, quiet=True)

        fetch = core._fetch_remote_manifest(backend, "mac-a", PASSPHRASE, MEMORY_KB)
        assert fetch.is_ok, (
            "corrupt manifest should have been healed by the recovery push "
            "even though local file diffs were zero"
        )


class TestGCRefusesOnCorruptOwnManifest:
    """Regression: `mm gc` (dry-run AND write mode) must refuse when
    this device has a corrupt manifest. Printing an incomplete orphan list in
    dry-run would mislead a user into deleting live blobs (Claude finding
    C3)."""

    def test_dry_run_refuses_when_corrupt_own_manifest(self, tmp_path):
        from mind_meld.gcflow import _do_gc

        storage = LocalBackend(tmp_path / "storage")
        register_device(storage, "dev1", "Test")
        storage.put("manifests/dev1/manifest.json.enc", b"corrupt bytes")

        config = {
            "device": {"id": "dev1", "name": "Test"},
            "storage": {"path": str(tmp_path / "storage")},
            "crypto": {"argon2_memory_kb": MEMORY_KB},
            "sync": {"claude_dir": "~/.claude", "max_file_size": 52_428_800},
        }

        with pytest.raises(typer.Exit):
            _do_gc(config, PASSPHRASE, MEMORY_KB, dry_run=True, verbose=False)

    def test_write_mode_refuses_when_corrupt_own_manifest(self, tmp_path):
        from mind_meld.gcflow import _do_gc

        storage = LocalBackend(tmp_path / "storage")
        register_device(storage, "dev1", "Test")
        storage.put("manifests/dev1/manifest.json.enc", b"corrupt bytes")
        # Create a blob that would otherwise be reaped as orphan:
        orphan_key = "data/dev1/" + "a" * 64 + ".enc"
        storage.put(orphan_key, b"orphan-bytes")

        config = {
            "device": {"id": "dev1", "name": "Test"},
            "storage": {"path": str(tmp_path / "storage")},
            "crypto": {"argon2_memory_kb": MEMORY_KB},
            "sync": {"claude_dir": "~/.claude", "max_file_size": 52_428_800},
        }

        with pytest.raises(typer.Exit):
            _do_gc(config, PASSPHRASE, MEMORY_KB, dry_run=False, verbose=False)

        # The blob MUST still exist — GC must never delete while corrupt.
        assert storage.exists(orphan_key), (
            "GC must refuse to delete blobs while a manifest is corrupt; "
            "we cannot prove the blob is an orphan without the manifest"
        )


class TestRejectedHostileSiblingFetch:
    """Real _fetch_remote_manifest must not treat rejected siblings as state."""

    def test_invalid_hostile_sibling_keeps_missing(self, tmp_path, capsys):
        backend = LocalBackend(tmp_path / "storage")
        parent = backend.root / "manifests" / "fresh"
        parent.mkdir(parents=True)
        hostile_name = "manifest.json (conflicted copy 2026-03-18\x1b]52;c;ZXZpbA==\x07).enc"
        hostile = parent / hostile_name
        payload = b"not-a-manifest"
        hostile.write_bytes(payload)

        fetch = core._fetch_remote_manifest(backend, "fresh", PASSPHRASE, MEMORY_KB)
        captured = capsys.readouterr()
        assert fetch.status == "missing"
        assert fetch.manifest is None
        assert captured.err.startswith("mm: warning:")
        assert "failed validation" in captured.err
        assert "File left in place" in captured.err
        assert "\x1b" not in captured.err
        assert "\x07" not in captured.err
        assert captured.err.count("\n") == 1
        assert hostile.read_bytes() == payload

    def test_valid_encrypted_sibling_recovers_despite_hostile_reject(self, tmp_path, capsys):
        backend = LocalBackend(tmp_path / "storage")
        parent = backend.root / "manifests" / "mac-a"
        parent.mkdir(parents=True)
        manifest = _make_manifest("mac-a", {"keep.md": {"sha256": "aaa"}})
        enc = encrypt(serialize_manifest(manifest), PASSPHRASE, memory_kb=MEMORY_KB)
        copy = parent / "manifest.json.sync-conflict-20260101-101010-ABCDEFG.enc"
        copy.write_bytes(enc)
        hostile_name = "manifest.json (conflicted copy 2026-03-18\x1b]52;c;ZXZpbA==\x07).enc"
        hostile = parent / hostile_name
        hostile.write_bytes(b"garbage")

        fetch = core._fetch_remote_manifest(backend, "mac-a", PASSPHRASE, MEMORY_KB)
        captured = capsys.readouterr()
        assert fetch.is_ok
        assert fetch.manifest is not None
        assert "keep.md" in fetch.manifest["sources"]["claude"]["files"]
        assert hostile.exists()
        assert hostile.read_bytes() == b"garbage"
        assert "failed validation" in captured.err
        assert "\x1b" not in captured.err
        assert "\x07" not in captured.err
        assert copy.read_bytes() == enc


class TestPushRecoveryIntegration:
    """Two device_ids sharing one LocalBackend. Simulates the user-facing
    guarantee: 'delete on Mac A, Mac A's manifest corrupts, next push
    recovers the deletion from the sidecar so Mac B pull still respects
    the deletion.'"""

    def test_sidecar_recovery_preserves_deletion_across_corruption(self, tmp_path, monkeypatch):
        _isolate_sidecar(monkeypatch, tmp_path)

        # Shared storage (simulates Syncthing folder)
        storage_path = tmp_path / "storage"
        backend = LocalBackend(storage_path)

        # Mac A config — we drive push directly
        claude_a = tmp_path / "claude-a"
        (claude_a / "projects" / "p1" / "memory").mkdir(parents=True)
        (claude_a / "projects" / "p1" / "memory" / "keep.md").write_text("stays")
        (claude_a / "projects" / "p1" / "memory" / "kill.md").write_text("doomed")

        register_device(backend, "mac-a", "mac-a-name")
        register_device(backend, "mac-b", "mac-b-name")

        config_a = {
            "device": {"id": "mac-a", "name": "mac-a-name"},
            "storage": {"path": str(storage_path)},
            "crypto": {"argon2_memory_kb": MEMORY_KB},
            "sync": {
                "claude_dir": str(claude_a),
                "max_file_size": 52_428_800,
                "sources": [
                    {"name": "claude", "path": str(claude_a), "type": "claude"},
                ],
            },
        }

        # First push: both files present.
        _push_core(config_a, PASSPHRASE, MEMORY_KB, quiet=True)

        # Sidecar was written — verify it captured the initial state.
        first_sidecar = sidecar.read("mac-a")
        assert first_sidecar is not None
        assert any("kill.md" in path for path in first_sidecar["sources"]["claude"]["files"].keys())

        # Delete kill.md locally, push again — tombstone should propagate.
        (claude_a / "projects" / "p1" / "memory" / "kill.md").unlink()
        _push_core(config_a, PASSPHRASE, MEMORY_KB, quiet=True)

        # Verify tombstone was recorded in the remote manifest.
        fetch = core._fetch_remote_manifest(backend, "mac-a", PASSPHRASE, MEMORY_KB)
        assert fetch.is_ok
        tombstones = fetch.manifest.get("tombstones", {})
        assert any("kill.md" in key for key in tombstones), (
            f"expected a tombstone for kill.md, got {list(tombstones)}"
        )

        # CORRUPT the remote manifest (simulate sync glitch / bit rot).
        backend.put("manifests/mac-a/manifest.json.enc", b"completely-garbage")

        # Third push with no changes to local files — the recovery chain
        # should pull the sidecar and re-write a correct manifest.
        _push_core(config_a, PASSPHRASE, MEMORY_KB, quiet=True)

        # After recovery: remote manifest is readable AND still carries
        # the kill.md tombstone.
        fetch = core._fetch_remote_manifest(backend, "mac-a", PASSPHRASE, MEMORY_KB)
        assert fetch.is_ok, "remote manifest should be readable after recovery push"
        tombstones_after = fetch.manifest.get("tombstones", {})
        assert any("kill.md" in key for key in tombstones_after), (
            f"tombstone for kill.md was lost during recovery; got {list(tombstones_after)}"
        )


# ── Group 2 Track 2A.3: list_devices warnings + shape validation ─────


class TestListDevicesShapeValidation:
    """REGRESSION (Group 2 Track 2A.3): list_devices must drop shape-invalid
    entries, not just unparseable JSON, and surface warnings for dropped
    entries when called via core.py's _list_devices_warn wrapper.

    Before the fix, devices.py:53 silently dropped only parse failures.
    Callers indexed d["device_id"] / d["device_name"] directly, so a
    JSON-valid but shape-invalid entry (non-dict top level, missing keys)
    would crash the CLI at the index site instead of being dropped at
    the load boundary.
    """

    def _with_entries(self, tmp_path, entries: dict[str, bytes]) -> LocalBackend:
        backend = LocalBackend(tmp_path / "storage")
        for key, data in entries.items():
            backend.put(f"devices/{key}", data)
        return backend

    def test_silent_variant_drops_parse_failure(self, tmp_path):
        from mind_meld.devices import list_devices

        backend = self._with_entries(
            tmp_path,
            {
                "g.json": json.dumps({"device_id": "g", "device_name": "good"}).encode(),
                "bad.json": b"not-json{",
            },
        )
        result = list_devices(backend)
        assert len(result) == 1
        assert result[0]["device_id"] == "g"

    def test_silent_variant_drops_non_dict_top_level(self, tmp_path):
        from mind_meld.devices import list_devices

        backend = self._with_entries(
            tmp_path,
            {
                "g.json": json.dumps({"device_id": "g", "device_name": "good"}).encode(),
                "array.json": json.dumps(["not", "a", "dict"]).encode(),
                "scalar.json": json.dumps(42).encode(),
            },
        )
        result = list_devices(backend)
        assert len(result) == 1
        assert result[0]["device_id"] == "g"

    def test_silent_variant_drops_missing_device_id(self, tmp_path):
        from mind_meld.devices import list_devices

        backend = self._with_entries(
            tmp_path,
            {
                "g.json": json.dumps({"device_id": "g", "device_name": "good"}).encode(),
                "noid.json": json.dumps({"device_name": "orphan"}).encode(),
                "emptyid.json": json.dumps({"device_id": "", "device_name": "also-bad"}).encode(),
                "nonstringid.json": json.dumps(
                    {"device_id": 42, "device_name": "numeric-id"}
                ).encode(),
            },
        )
        result = list_devices(backend)
        assert len(result) == 1
        assert result[0]["device_id"] == "g"

    def test_silent_variant_drops_non_string_device_name(self, tmp_path):
        from mind_meld.devices import list_devices

        backend = self._with_entries(
            tmp_path,
            {
                "g.json": json.dumps({"device_id": "g", "device_name": "good"}).encode(),
                "numname.json": json.dumps({"device_id": "numname", "device_name": 42}).encode(),
            },
        )
        result = list_devices(backend)
        assert len(result) == 1

    def test_warn_variant_emits_one_warning_per_dropped_entry(self, tmp_path, capsys):
        """core.py's _list_devices_warn wires drops to stderr_console. We
        expect one warning line per dropped entry, none for good entries."""
        backend = self._with_entries(
            tmp_path,
            {
                "g.json": json.dumps({"device_id": "g", "device_name": "good"}).encode(),
                "bad-json.json": b"not-json{",
                "bad-shape.json": json.dumps({"device_name": "missing-id"}).encode(),
            },
        )
        result = core._list_devices_warn(backend)
        captured = capsys.readouterr()
        # Good entry survives.
        assert len(result) == 1
        assert result[0]["device_id"] == "g"
        # Warnings for both drops, each on its own "line" — not batched.
        assert captured.err.count("mm: warning:") == 2
        assert "bad-json.json" in captured.err
        assert "bad-shape.json" in captured.err


# ── Group 2 Track 2A.1: mm recover --abandon-manifest destructive path ─


class TestRecoverAbandonManifestDestructive:
    """INTEGRATION (Group 2 Track 2A.1): the destructive path `mm recover
    --abandon-manifest` exists for. Scenario: local manifest is corrupt,
    NO sidecar on disk, NO peers with tombstones. The user ran `mm push`,
    got the refuse-with-actionable-message, and now runs recover.

    This test pins the accepted cost: after recover + push, any file the
    user had deleted locally since the last successful push is NOT
    propagated as a tombstone. Peers would see the file come back on
    their next pull. That's the "amputation, not recovery" property
    codex flagged during /plan-eng-review.
    """

    def test_abandon_manifest_loses_pending_deletion_records(self, tmp_path, monkeypatch):
        from typer.testing import CliRunner

        from mind_meld.cli import app
        from mind_meld.config import save_config
        from mind_meld.crypto import bootstrap_crypto_init

        runner = CliRunner()

        # Setup: single device, single claude source, one file, push once.
        storage = tmp_path / "storage"
        storage.mkdir()
        backend = LocalBackend(storage)
        bootstrap_crypto_init(backend, PASSPHRASE, argon2_memory_kb=MEMORY_KB)

        claude = tmp_path / "claude"
        project = claude / "projects" / "-Users-user-myapp" / "memory"
        project.mkdir(parents=True)
        kept = project / "kept.md"
        deleted = project / "will-be-deleted.md"
        kept.write_text("survives the whole test")
        deleted.write_text("about to be deleted after first push")

        cfg_path = tmp_path / "config.toml"
        save_config(
            {
                "device": {"id": "mac-a", "name": "Mac A"},
                "storage": {"path": str(storage)},
                "sync": {
                    "max_file_size": 52_428_800,
                    "sources": [
                        {"name": "claude", "path": str(claude), "type": "claude"},
                    ],
                },
                "crypto": {"argon2_memory_kb": MEMORY_KB},
            },
            cfg_path,
        )
        monkeypatch.setattr("mind_meld.config.CONFIG_PATH", cfg_path)
        monkeypatch.setattr("mind_meld.crypto.store_passphrase_in_keyring", lambda _pw: False)
        monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)

        # Isolate sidecar + autorun breadcrumb to tmp.
        sc_dir = tmp_path / "sidecar"
        monkeypatch.setattr(sidecar, "SIDECAR_DIR", sc_dir)

        # Register + first push.
        register_device(backend, "mac-a", "Mac A")
        r = runner.invoke(app, ["push"])
        assert r.exit_code == 0, r.output

        # User deletes will-be-deleted.md locally — this is the deletion
        # we want to prove is lost when abandon-manifest runs.
        deleted.unlink()

        # Corrupt the remote manifest to simulate the exact scenario.
        backend.put("manifests/mac-a/manifest.json.enc", b"garbage-not-a-valid-blob")

        # Nuke the sidecar so the recovery chain has NO non-destructive
        # source (matching the codex-called-out scenario).
        for p in sc_dir.glob("*"):
            p.unlink()

        # Run recover --abandon-manifest --yes.
        r = runner.invoke(app, ["recover", "--abandon-manifest", "--yes"])
        assert r.exit_code == 0, r.output

        # After recover: next push starts fresh, no tombstones.
        r = runner.invoke(app, ["push"])
        assert r.exit_code == 0, r.output

        # Verify: the remote manifest is readable, BUT contains no
        # tombstone for will-be-deleted.md. This is the accepted loss.
        fetch = core._fetch_remote_manifest(backend, "mac-a", PASSPHRASE, MEMORY_KB)
        assert fetch.is_ok, "post-recover push should produce a readable manifest"
        tombstones = fetch.manifest.get("tombstones", {})
        # The file was deleted locally between pushes, but with no prior-
        # state manifest, generate_tombstones() had nothing to compare
        # against, so no tombstone was emitted. That's the load-bearing
        # cost codex flagged: peers would see will-be-deleted.md come back.
        assert not any("will-be-deleted.md" in key for key in tombstones), (
            "Expected no tombstone for will-be-deleted.md after "
            "--abandon-manifest — if this assertion starts failing, the "
            "recover command has stopped being destructive and now "
            "preserves deletion records (safer, but re-read SPEC.md's "
            "Last-resort escape hatch section before relaxing this test)."
        )

        # Sanity: the quarantine artifact is still on disk for post-mortem.
        quarantine_siblings = [
            p
            for p in (storage / "manifests" / "mac-a").glob("manifest.json.enc*")
            if ".corrupt-" in p.name
        ]
        assert quarantine_siblings, "quarantine file missing — crash-durability may have failed"
