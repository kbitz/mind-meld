"""Tests for conflict-copy preservation + mtime-skip on pull.

Covers _apply_incoming_file's decision tree:

    local missing                           -> WRITE
    local hash == remote hash               -> UNCHANGED
    should_merge(rel_path)                  -> MERGED
    local mtime > remote mtime              -> SKIPPED
    local mtime <= remote mtime             -> CONFLICTED
        rename canonical -> .sync-conflict-<ts>-<device>.<ext>
        write  remote    -> canonical

Plus the conflict_filename helper, manifest mtime helpers, and the new
mm conflicts / resolve / gc --conflicts commands.
"""

from __future__ import annotations

import errno
import hashlib
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import typer
from typer.testing import CliRunner

from mind_meld import core, pullflow, pullplan, resolveflow
from mind_meld.cli import app
from mind_meld.config import save_config
from mind_meld.devices import DeviceInventory
from mind_meld.manifest import (
    CONFLICT_INFIX,
    _canonical_for_conflict,
    hash_file,
    is_v1_conflict_filename,
    mtime_from_manifest,
    mtime_from_path,
    parse_conflict_device_short,
    walk_claude_source,
)
from mind_meld.resolveflow import (
    _find_conflict_files,
    _promote_conflict_file,
    _promote_target_path,
    _resolve_interactive_loop,
)
from mind_meld.retention import _gc_old_conflict_files

# ── helpers ──────────────────────────────────────────────────────────


def _set_mtime(path: Path, dt: datetime) -> None:
    ts = dt.timestamp()
    os.utime(path, (ts, ts))


def _remote_info(sha: str, mtime: datetime) -> dict:
    return {
        "sha256": sha,
        "size": 0,
        "mtime": mtime.isoformat(),
    }


def _v1_sidecar(
    canonical: Path,
    device_id: str,
    payload: bytes,
    ts: str = "20260421-120000",
) -> Path:
    """Seed a post-inversion sidecar whose reconstructed owner is `canonical`."""
    path = canonical.with_name(
        f"{canonical.stem}{CONFLICT_INFIX}{ts}-v1-{device_id[:8]}{canonical.suffix}"
    )
    path.write_bytes(payload)
    return path


def _older_local(path: Path, payload: bytes = b"local content") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    _set_mtime(path, datetime(2026, 4, 21, 10, 0, tzinfo=timezone.utc))


# ── _apply_incoming_file branches ────────────────────────────────────


class TestApplyIncomingFile:
    def test_write_when_local_missing(self, tmp_path: Path) -> None:
        """[W] Local file doesn't exist -> remote written to canonical path."""
        rel = "memory/user_role.md"
        local = tmp_path / rel
        remote_data = b"remote content"
        info = _remote_info("deadbeef", datetime.now(timezone.utc))

        outcome = pullflow._apply_incoming_file(
            local_path=local,
            rel_path=rel,
            plain_data=remote_data,
            remote_info=info,
            remote_device_id="devA1234",
        )

        assert outcome == "written"
        assert local.read_bytes() == remote_data
        # No conflict file created
        conflicts = list(local.parent.glob(f"*{CONFLICT_INFIX}*"))
        assert conflicts == []

    def test_unchanged_when_local_matches_remote(self, tmp_path: Path) -> None:
        """[U] Local hash == remote hash -> no-op, idempotent."""

        rel = "memory/unchanged.md"
        local = tmp_path / rel
        local.parent.mkdir(parents=True)
        local.write_bytes(b"same content")
        sha = hash_file(local)
        info = _remote_info(sha, datetime.now(timezone.utc))

        outcome = pullflow._apply_incoming_file(
            local_path=local,
            rel_path=rel,
            plain_data=b"same content",
            remote_info=info,
            remote_device_id="devA1234",
        )

        assert outcome == "unchanged"
        assert local.read_bytes() == b"same content"

    def test_merge_wins_for_jsonl_even_when_local_newer(self, tmp_path: Path) -> None:
        """[M] precedes [S]: a newer local .jsonl still merges, not skips.

        Also pins exact line-union set membership: every local line AND every
        remote line is present in the merged output. A weaker substring check
        would let a regression silently drop one side's overlap rows.
        """
        rel = "projects/p1/learnings.jsonl"
        local = tmp_path / rel
        local.parent.mkdir(parents=True)
        local.write_bytes(b'{"ts":"2026-01-01","key":"a"}\n{"ts":"2026-01-02","key":"shared"}\n')

        # Local is "newer" than remote, but merge is the correct operation.
        _set_mtime(local, datetime(2026, 4, 21, 12, 0, tzinfo=timezone.utc))

        remote_data = b'{"ts":"2026-01-02","key":"shared"}\n{"ts":"2026-02-01","key":"b"}\n'
        info = _remote_info("bbb", datetime(2026, 1, 1, tzinfo=timezone.utc))

        outcome = pullflow._apply_incoming_file(
            local_path=local,
            rel_path=rel,
            plain_data=remote_data,
            remote_info=info,
            remote_device_id="devA1234",
        )

        assert outcome == "merged"
        merged_lines = set(local.read_bytes().splitlines())
        assert b'{"ts":"2026-01-01","key":"a"}' in merged_lines
        assert b'{"ts":"2026-01-02","key":"shared"}' in merged_lines
        assert b'{"ts":"2026-02-01","key":"b"}' in merged_lines

    def test_merge_wins_for_memory_md(self, tmp_path: Path) -> None:
        """[M] MEMORY.md is line-union merged, not conflict-copied."""
        rel = "projects/p1/memory/MEMORY.md"
        local = tmp_path / rel
        local.parent.mkdir(parents=True)
        local.write_bytes(b"- [alpha](a.md)\n")
        remote_data = b"- [beta](b.md)\n"
        info = _remote_info("bbb", datetime.now(timezone.utc))

        outcome = pullflow._apply_incoming_file(
            local_path=local,
            rel_path=rel,
            plain_data=remote_data,
            remote_info=info,
            remote_device_id="devA1234",
        )

        assert outcome == "merged"
        conflicts = list(local.parent.glob(f"*{CONFLICT_INFIX}*"))
        assert conflicts == []

    def test_skip_when_local_is_newer(self, tmp_path: Path) -> None:
        """[S] Local mtime > remote mtime -> skip. No conflict file."""
        rel = "memory/user_role.md"
        local = tmp_path / rel
        local.parent.mkdir(parents=True)
        local.write_bytes(b"local content")

        # Local mtime AFTER remote
        _set_mtime(local, datetime(2026, 4, 21, 12, 0, tzinfo=timezone.utc))

        remote_mtime = datetime(2026, 4, 21, 11, 0, tzinfo=timezone.utc)
        info = _remote_info("remotehash", remote_mtime)

        outcome = pullflow._apply_incoming_file(
            local_path=local,
            rel_path=rel,
            plain_data=b"remote content",
            remote_info=info,
            remote_device_id="devA1234",
        )

        assert outcome == "skipped"
        assert local.read_bytes() == b"local content"  # untouched
        conflicts = list(local.parent.glob(f"*{CONFLICT_INFIX}*"))
        assert conflicts == []

    def test_conflict_writes_remote_to_sidecar_keeps_local_at_canonical(
        self, tmp_path: Path
    ) -> None:
        """[C] Track 5E inversion: local older than remote -> remote bytes
        land in .sync-conflict-* sidecar; local stays at canonical."""
        rel = "memory/user_role.md"
        local = tmp_path / rel
        local.parent.mkdir(parents=True)
        local.write_bytes(b"local content")
        _set_mtime(local, datetime(2026, 4, 21, 10, 0, tzinfo=timezone.utc))

        remote_mtime = datetime(2026, 4, 21, 12, 0, tzinfo=timezone.utc)
        info = _remote_info("remotehash", remote_mtime)

        outcome = pullflow._apply_incoming_file(
            local_path=local,
            rel_path=rel,
            plain_data=b"remote content",
            remote_info=info,
            remote_device_id="devA1234",
        )

        assert outcome == "conflicted"
        # Canonical UNTOUCHED — still local bytes (post-inversion).
        assert local.read_bytes() == b"local content"
        # Sidecar holds the REMOTE bytes (post-inversion).
        conflicts = list(local.parent.glob(f"*{CONFLICT_INFIX}*"))
        assert len(conflicts) == 1
        assert conflicts[0].read_bytes() == b"remote content"
        assert conflicts[0].name.endswith(".md")
        # Sidecar filename has NO `v0-` prefix — that prefix is reserved
        # for pre-inversion files migrated by Track 5E's helper.
        assert "sync-conflict-v0-" not in conflicts[0].name

    def test_empty_remote_device_id_returns_failed_not_raises(self, tmp_path: Path) -> None:
        """REGRESSION: a corrupted peer manifest with empty device_id used to
        crash the entire pull as 'unexpected error' (ValueError from
        conflict_filename propagating uncaught). Per-file isolation now
        catches it: the bad file fails, the local file is preserved at
        canonical, and the pull walk continues for other files.
        """
        rel = "memory/user_role.md"
        local = tmp_path / rel
        local.parent.mkdir(parents=True)
        local.write_bytes(b"local content")
        _set_mtime(local, datetime(2026, 4, 21, 10, 0, tzinfo=timezone.utc))

        remote_mtime = datetime(2026, 4, 21, 12, 0, tzinfo=timezone.utc)
        info = _remote_info("remotehash", remote_mtime)

        outcome = pullflow._apply_incoming_file(
            local_path=local,
            rel_path=rel,
            plain_data=b"remote content",
            remote_info=info,
            remote_device_id="",  # corrupted peer manifest
        )

        assert outcome == "failed"
        # Local file is preserved unchanged at the canonical path.
        assert local.read_bytes() == b"local content"
        # No conflict file was created (the build failed before rename).
        assert list(local.parent.glob(f"*{CONFLICT_INFIX}*")) == []

    def test_pull_is_idempotent_after_conflict(self, tmp_path: Path) -> None:
        """REGRESSION (post-v0.11.4): re-pulling the same remote bytes for
        an already-conflicted file does NOT accumulate timestamped sidecars.

        Pre-fix behavior: every re-apply stamped `datetime.now()` into a
        fresh filename (`conflict_filename` collision-detected only same-
        SECOND duplicates) so users running `mm pull` against a peer
        that hadn't rebased yet would walk away from a single conflict
        with N timestamped sidecars after N pulls. The screenshot bug
        had three sidecars from one peer at 11:59 / 12:33 / 14:15.

        Post-fix: `_apply_conflict` scans existing sidecars from this
        peer for this canonical and skips the write when bytes match.
        Track 91A: that dedup outcome is "kept" -- the copy is already
        saved and visible in `mm conflicts`, so it is neither a new
        applied file nor a new conflict (no count, no warning).
        """
        rel = "memory/user_role.md"
        local = tmp_path / rel
        local.parent.mkdir(parents=True)
        local.write_bytes(b"local content")
        _set_mtime(local, datetime(2026, 4, 21, 10, 0, tzinfo=timezone.utc))

        remote_sha = hashlib.sha256(b"remote content").hexdigest()
        info = _remote_info(remote_sha, datetime(2026, 4, 21, 12, 0, tzinfo=timezone.utc))

        first = pullflow._apply_incoming_file(
            local_path=local,
            rel_path=rel,
            plain_data=b"remote content",
            remote_info=info,
            remote_device_id="devA1234",
        )
        assert first == "conflicted"

        second = pullflow._apply_incoming_file(
            local_path=local,
            rel_path=rel,
            plain_data=b"remote content",
            remote_info=info,
            remote_device_id="devA1234",
        )
        # The conflict state persists on disk (the sidecar is still there),
        # but nothing new happened: "kept", not another "conflicted".
        assert second == "kept"
        conflicts = list(local.parent.glob(f"*{CONFLICT_INFIX}*"))
        assert len(conflicts) == 1
        assert conflicts[0].read_bytes() == b"remote content"

    def test_pull_replaces_stale_sidecar_when_peer_pushes_new_bytes(self, tmp_path: Path) -> None:
        """Different bytes from the same peer across pulls -> single sidecar
        with the latest content (stale snapshot reaped).

        Without this, peer X pushing R1 then R2 between two pulls would
        leave the user with sidecar(R1) AND sidecar(R2) -- merging the
        stale R1 could resurrect peer-deleted content. The reap keeps
        at most one current-state sidecar per peer.
        """
        rel = "memory/user_role.md"
        local = tmp_path / rel
        local.parent.mkdir(parents=True)
        local.write_bytes(b"local content")
        _set_mtime(local, datetime(2026, 4, 21, 10, 0, tzinfo=timezone.utc))

        info_old = _remote_info(
            hashlib.sha256(b"peer R1").hexdigest(),
            datetime(2026, 4, 21, 12, 0, tzinfo=timezone.utc),
        )
        info_new = _remote_info(
            hashlib.sha256(b"peer R2").hexdigest(),
            datetime(2026, 4, 21, 13, 0, tzinfo=timezone.utc),
        )

        pullflow._apply_incoming_file(
            local_path=local,
            rel_path=rel,
            plain_data=b"peer R1",
            remote_info=info_old,
            remote_device_id="devA1234",
        )
        pullflow._apply_incoming_file(
            local_path=local,
            rel_path=rel,
            plain_data=b"peer R2",
            remote_info=info_new,
            remote_device_id="devA1234",
        )

        conflicts = list(local.parent.glob(f"*{CONFLICT_INFIX}*"))
        assert len(conflicts) == 1
        assert conflicts[0].read_bytes() == b"peer R2"

    def test_dedup_does_not_collapse_sidecars_from_different_peers(self, tmp_path: Path) -> None:
        """Per-peer dedup must NOT cross peers. Two peers with the same
        canonical produce two distinct sidecars (one per device_short).
        """
        rel = "memory/user_role.md"
        local = tmp_path / rel
        local.parent.mkdir(parents=True)
        local.write_bytes(b"local content")
        _set_mtime(local, datetime(2026, 4, 21, 10, 0, tzinfo=timezone.utc))

        info = _remote_info("remotehash", datetime(2026, 4, 21, 12, 0, tzinfo=timezone.utc))

        pullflow._apply_incoming_file(
            local_path=local,
            rel_path=rel,
            plain_data=b"peer A bytes",
            remote_info=info,
            remote_device_id="devA1234",
        )
        pullflow._apply_incoming_file(
            local_path=local,
            rel_path=rel,
            plain_data=b"peer B bytes",
            remote_info=info,
            remote_device_id="devB5678",
        )

        conflicts = sorted(local.parent.glob(f"*{CONFLICT_INFIX}*"))
        assert len(conflicts) == 2
        # Each sidecar carries its peer's bytes.
        contents = {c.read_bytes() for c in conflicts}
        assert contents == {b"peer A bytes", b"peer B bytes"}

    def test_dedup_does_not_reap_pre_inversion_sidecar_from_same_peer(self, tmp_path: Path) -> None:
        """Pre-inversion (v0-) sidecars hold LOCAL bytes from a pre-v0.9.2
        conflict and must NEVER be reaped by the apply path -- they
        encode user data the inverted semantics rotated out of canonical.
        Dedup is post-inversion-only.
        """
        rel = "memory/user_role.md"
        local = tmp_path / rel
        local.parent.mkdir(parents=True)
        local.write_bytes(b"local content")
        _set_mtime(local, datetime(2026, 4, 21, 10, 0, tzinfo=timezone.utc))

        # Plant a leftover pre-v0.9.2 (v0-) sidecar AND a stale post-inversion
        # (-v1-) sidecar from the same peer devA1234.
        v0_sidecar = local.parent / "user_role.sync-conflict-v0-20260101-100000-devA1234.md"
        v0_sidecar.write_bytes(b"local-bytes-from-pre-inversion-era")
        stale_v1 = local.parent / "user_role.sync-conflict-20260420-100000-v1-devA1234.md"
        stale_v1.write_bytes(b"older peer bytes")

        info = _remote_info("remotehash", datetime(2026, 4, 21, 12, 0, tzinfo=timezone.utc))
        pullflow._apply_incoming_file(
            local_path=local,
            rel_path=rel,
            plain_data=b"current peer bytes",
            remote_info=info,
            remote_device_id="devA1234",
        )

        # Stale -v1- sidecar is reaped; fresh -v1- sidecar is written; leftover
        # v0- copy keeps its exact name and bytes.
        assert not stale_v1.exists()
        all_sidecars = sorted(local.parent.glob(f"*{CONFLICT_INFIX}*"))
        assert len(all_sidecars) == 2
        v0_files = [s for s in all_sidecars if "sync-conflict-v0-" in s.name]
        post_files = [s for s in all_sidecars if "sync-conflict-v0-" not in s.name]
        assert v0_files == [v0_sidecar]
        assert v0_sidecar.read_bytes() == b"local-bytes-from-pre-inversion-era"
        assert len(post_files) == 1
        assert post_files[0].read_bytes() == b"current peer bytes"


class TestConflictFilename:
    def test_syncthing_format(self) -> None:
        """Format: <stem>.sync-conflict-<YYYYMMDD-HHMMSS>-v1-<device_short>.<ext>"""
        canonical = Path("/tmp/fake/user_role.md")
        now = datetime(2026, 4, 21, 14, 30, 55, tzinfo=timezone.utc)
        path = pullflow.conflict_filename(canonical, "a1b2c3d4-e5f6-7890", now=now)
        assert path.name == "user_role.sync-conflict-20260421-143055-v1-a1b2c3d4.md"

    def test_short_device_id_padded(self, tmp_path: Path) -> None:
        """Device id shorter than 8 chars is used as-is (no padding)."""
        canonical = tmp_path / "f.md"
        path = pullflow.conflict_filename(canonical, "dev")
        assert "-dev." in path.name

    def test_collision_suffix_when_same_second(self, tmp_path: Path) -> None:
        """Same-second double conflict on same device gets 4-char random suffix."""
        canonical = tmp_path / "x.md"
        now = datetime(2026, 4, 21, 14, 30, 55, tzinfo=timezone.utc)
        first = pullflow.conflict_filename(canonical, "devA1234", now=now)
        first.parent.mkdir(parents=True, exist_ok=True)
        first.write_bytes(b"seed")
        second = pullflow.conflict_filename(canonical, "devA1234", now=now)
        assert second != first
        # Suffix pattern: <base>-<4hex>.<ext>
        assert second.stem.endswith(tuple("0123456789abcdef"))
        assert second.suffix == ".md"

    def test_preserves_multidot_stems(self, tmp_path: Path) -> None:
        """file.config.yaml keeps its middle dot in the stem portion."""
        canonical = tmp_path / "config.local.yaml"
        now = datetime(2026, 4, 21, 14, 30, 55, tzinfo=timezone.utc)
        path = pullflow.conflict_filename(canonical, "devA1234", now=now)
        assert path.name.startswith("config.local")
        assert path.suffix == ".yaml"

    def test_empty_device_id_raises(self, tmp_path: Path) -> None:
        """Empty device_id used to silently fall back to literal "unknown",
        causing cross-device filename collisions when two peers hit the same
        path. Now raises so the caller surfaces the corruption.
        """
        canonical = tmp_path / "f.md"
        with pytest.raises(ValueError, match="device_id must be non-empty"):
            pullflow.conflict_filename(canonical, "")

    def test_none_device_id_raises(self, tmp_path: Path) -> None:
        """None falls into the same trap as empty string under the old fallback."""
        canonical = tmp_path / "f.md"
        with pytest.raises(ValueError, match="device_id must be non-empty"):
            pullflow.conflict_filename(canonical, None)  # type: ignore[arg-type]

    def test_occupied_random_fallback_picks_a_free_name(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Base plus the first random candidate occupied -> return the free one."""
        canonical = tmp_path / "x.md"
        now = datetime(2026, 4, 21, 14, 30, 55, tzinfo=timezone.utc)
        base = pullflow.conflict_filename(canonical, "devA1234", now=now)
        base.write_bytes(b"occupied-base")
        tokens = iter(["aaaa", "bbbb"])
        monkeypatch.setattr("mind_meld.pullflow.secrets.token_hex", lambda n: next(tokens))
        occupied = canonical.with_name(f"{base.stem}-aaaa{base.suffix}")
        occupied.write_bytes(b"occupied-random")
        chosen = pullflow.conflict_filename(canonical, "devA1234", now=now)
        assert chosen.name.endswith("-bbbb.md")
        assert not chosen.exists()
        assert occupied.read_bytes() == b"occupied-random"
        assert is_v1_conflict_filename(chosen.name)
        assert parse_conflict_device_short(chosen.name) == "devA1234"

    def test_five_occupied_random_candidates_raise(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        canonical = tmp_path / "x.md"
        now = datetime(2026, 4, 21, 14, 30, 55, tzinfo=timezone.utc)
        base = pullflow.conflict_filename(canonical, "devA1234", now=now)
        base.write_bytes(b"base")
        tokens = ["aa11", "bb22", "cc33", "dd44", "ee55"]
        for tok in tokens:
            canonical.with_name(f"{base.stem}-{tok}{base.suffix}").write_bytes(b"taken")
        calls: list[str] = []

        def take(n: int) -> str:
            tok = tokens[len(calls)]
            calls.append(tok)
            return tok

        monkeypatch.setattr("mind_meld.pullflow.secrets.token_hex", take)
        with pytest.raises(ValueError, match="no unused name"):
            pullflow.conflict_filename(canonical, "devA1234", now=now)
        assert calls == tokens
        assert base.read_bytes() == b"base"

    def test_dangling_symlink_and_directory_are_occupied(self, tmp_path: Path) -> None:
        canonical = tmp_path / "x.md"
        now = datetime(2026, 4, 21, 14, 30, 55, tzinfo=timezone.utc)
        base = pullflow.conflict_filename(canonical, "devA1234", now=now)
        outside = tmp_path / "outside-target"
        outside.write_bytes(b"do-not-touch")
        base.symlink_to(tmp_path / "missing-target")
        chosen = pullflow.conflict_filename(canonical, "devA1234", now=now)
        assert chosen != base
        assert base.is_symlink()
        assert outside.read_bytes() == b"do-not-touch"
        chosen.mkdir()
        third = pullflow.conflict_filename(canonical, "devA1234", now=now)
        assert third != chosen
        assert chosen.is_dir()


# ── manifest mtime helpers ───────────────────────────────────────────


class TestMtimeHelpers:
    def test_roundtrip_matches_walker_output(self, tmp_path: Path) -> None:
        """mtime_from_path produces the same form that manifest walkers emit."""
        f = tmp_path / "x.md"
        f.write_bytes(b"hi")
        target = datetime(2026, 4, 21, 14, 30, 0, tzinfo=timezone.utc)
        _set_mtime(f, target)

        from_path = mtime_from_path(f)
        from_manifest_form = mtime_from_manifest(target.isoformat())

        # Same instant, both tz-aware UTC
        assert from_path.tzinfo is not None
        assert from_manifest_form.tzinfo is not None
        assert abs((from_path - from_manifest_form).total_seconds()) < 1

    def test_manifest_parses_z_suffix(self) -> None:
        """mtime_from_manifest handles `Z` suffix."""
        dt = mtime_from_manifest("2026-04-21T14:30:00+00:00")
        assert dt.year == 2026 and dt.hour == 14

    def test_manifest_rejects_timezone_less_string(self) -> None:
        with pytest.raises(ValueError, match="timezone-aware"):
            mtime_from_manifest("2026-09-08T12:00:00")


# ── _find_conflict_files / _canonical_for_conflict ────────────────────


class TestConflictDiscovery:
    def test_find_conflict_files_walks_sources(self, tmp_path: Path, monkeypatch) -> None:
        """_find_conflict_files walks configured sources and finds .sync-conflict-* files."""
        src = tmp_path / "src1"
        (src / "memory").mkdir(parents=True)
        (src / "memory" / "user.md").write_bytes(b"canonical")
        conflict = src / "memory" / "user.sync-conflict-20260421-143055-devA1234.md"
        conflict.write_bytes(b"conflict")

        config = {
            "device": {"id": "me"},
            "sync": {
                "sources": [
                    {
                        "name": "s1",
                        "path": str(src),
                        "type": "generic",
                        "include_dirs": ["memory"],
                        "include_files": [],
                    }
                ]
            },
        }

        hits = _find_conflict_files(config)
        assert len(hits) == 1
        src_name, cpath, canonical = hits[0]
        assert src_name == "s1"
        assert cpath == conflict
        assert canonical == src / "memory" / "user.md"


# ── _predict_pull_outcome ────────────────────────────────────────────


# NOTE: cli.py:_atomic_write was deleted in Track 1D. Its tmp-cleanup
# guarantees now live in fsutil.atomic_write_bytes — see tests/test_fsutil.py
# (test_write_failure_unlinks_tmp, test_replace_failure_unlinks_tmp).


class TestGcOldConflictFiles:
    def test_reaps_files_older_than_cutoff(self, tmp_path: Path, monkeypatch) -> None:
        """_gc_old_conflict_files deletes .sync-conflict-* files older than
        CONFLICT_AGE_DAYS. Fresh files are preserved.

        Both canonicals exist and hold bytes IDENTICAL to their sidecar —
        the converged case, which is the only state `_is_live_conflict`
        lets the reaper touch. Canonical-differs and canonical-missing are
        both live; see the two tests below.
        """

        src = tmp_path / "src"
        (src / "memory").mkdir(parents=True)

        pinned_now = datetime(2026, 9, 3, 12, 0, tzinfo=timezone.utc)
        old_ts = (pinned_now - timedelta(days=40)).strftime("%Y%m%d-%H%M%S")
        fresh_ts = pinned_now.strftime("%Y%m%d-%H%M%S")
        old_conflict = src / "memory" / f"a.sync-conflict-{old_ts}-devA1234.md"
        old_conflict.write_bytes(b"old")
        (src / "memory" / "a.md").write_bytes(b"old")
        new_conflict = src / "memory" / f"b.sync-conflict-{fresh_ts}-devA1234.md"
        new_conflict.write_bytes(b"new")
        (src / "memory" / "b.md").write_bytes(b"new")

        config = {
            "sync": {
                "sources": [
                    {
                        "name": "s1",
                        "path": str(src),
                        "type": "generic",
                        "include_dirs": ["memory"],
                        "include_files": [],
                    }
                ]
            },
        }

        reaped = _gc_old_conflict_files(config, dry_run=False, verbose=False, now=pinned_now)
        assert reaped.deleted == 1
        assert not old_conflict.exists(), "old conflict should be reaped"
        assert new_conflict.exists(), "fresh conflict should survive"

    def test_missing_canonical_is_never_reaped(self, tmp_path: Path) -> None:
        """A sidecar whose canonical is gone is a RECOVERY state, not an orphan.

        `_resolve_interactive_loop`'s `canonical is None` branch offers
        `(p)romote` to make the sidecar canonical, so the user is actively
        being offered a restore. The sidecar can be the only copy left on
        disk. Reaping it at day 30 destroys exactly the bytes the resolver
        is offering back. (Greptile review, PR #161.)
        """
        src = tmp_path / "src"
        (src / "memory").mkdir(parents=True)
        pinned_now = datetime(2026, 9, 3, 12, 0, tzinfo=timezone.utc)
        ancient = (pinned_now - timedelta(days=400)).strftime("%Y%m%d-%H%M%S")
        orphan = src / "memory" / f"gone.sync-conflict-{ancient}-v1-devA1234.md"
        orphan.write_bytes(b"the only remaining copy of the peer's bytes")
        assert not (src / "memory" / "gone.md").exists()

        config = {
            "sync": {
                "sources": [
                    {
                        "name": "s1",
                        "path": str(src),
                        "type": "generic",
                        "include_dirs": ["memory"],
                        "include_files": [],
                    }
                ]
            },
        }
        reaped = _gc_old_conflict_files(config, dry_run=False, verbose=False, now=pinned_now)
        assert reaped.deleted == 0
        assert reaped.kept == 1
        assert reaped.skipped == 0
        assert orphan.exists(), "canonical-missing sidecar must survive gc"

    def test_live_conflict_is_never_reaped(self, tmp_path: Path) -> None:
        """Canonical exists and still DIFFERS — the decision is open."""
        src = tmp_path / "src"
        (src / "memory").mkdir(parents=True)
        pinned_now = datetime(2026, 9, 3, 12, 0, tzinfo=timezone.utc)
        ancient = (pinned_now - timedelta(days=400)).strftime("%Y%m%d-%H%M%S")
        sidecar = src / "memory" / f"note.sync-conflict-{ancient}-v1-devA1234.md"
        sidecar.write_bytes(b"peer version")
        (src / "memory" / "note.md").write_bytes(b"my version")

        config = {
            "sync": {
                "sources": [
                    {
                        "name": "s1",
                        "path": str(src),
                        "type": "generic",
                        "include_dirs": ["memory"],
                        "include_files": [],
                    }
                ]
            },
        }
        reaped = _gc_old_conflict_files(config, dry_run=False, verbose=False, now=pinned_now)
        assert reaped.deleted == 0
        assert reaped.kept == 1
        assert sidecar.exists(), "unresolved conflict must survive gc regardless of age"

    @pytest.mark.parametrize(
        "shape",
        [
            "canonical-links-to-sidecar",
            "sidecar-links-to-canonical",
            "hard-linked-pair",
        ],
    )
    def test_canonical_symlinked_to_its_sidecar_is_never_reaped(
        self, tmp_path: Path, shape: str
    ) -> None:
        """A canonical and 30-day-old sidecar that are the same file (a symlink
        either way, or a hard-linked pair) read as identical bytes, but one name
        can be the only real file: gc must keep both names and leave the pair to
        mm resolve's same-file refusal."""
        src = tmp_path / "src"
        (src / "memory").mkdir(parents=True)
        pinned_now = datetime(2026, 9, 3, 12, 0, tzinfo=timezone.utc)
        old_ts = (pinned_now - timedelta(days=40)).strftime("%Y%m%d-%H%M%S")
        sidecar = src / "memory" / f"note.sync-conflict-{old_ts}-v1-devA1234.md"
        canonical = src / "memory" / "note.md"
        if shape == "canonical-links-to-sidecar":
            sidecar.write_bytes(b"only copy")
            canonical.symlink_to(sidecar.name)
        elif shape == "sidecar-links-to-canonical":
            canonical.write_bytes(b"only copy")
            sidecar.symlink_to(canonical.name)
        else:
            sidecar.write_bytes(b"only copy")
            try:
                os.link(sidecar, canonical)
            except OSError as e:
                pytest.skip(f"hard links unavailable on tmp_path: {e}")

        config = {
            "sync": {
                "sources": [
                    {
                        "name": "s1",
                        "path": str(src),
                        "type": "generic",
                        "include_dirs": ["memory"],
                        "include_files": [],
                    }
                ]
            },
        }
        reaped = _gc_old_conflict_files(config, dry_run=False, verbose=False, now=pinned_now)
        assert reaped.deleted == 0
        assert reaped.kept == 1
        assert sidecar.read_bytes() == b"only copy"
        assert canonical.read_bytes() == b"only copy"
        if shape == "canonical-links-to-sidecar":
            assert canonical.is_symlink()
            assert os.readlink(canonical) == sidecar.name
            assert not sidecar.is_symlink()
        elif shape == "sidecar-links-to-canonical":
            assert sidecar.is_symlink()
            assert os.readlink(sidecar) == canonical.name
            assert not canonical.is_symlink()
        else:
            st_sidecar = os.lstat(sidecar)
            st_canonical = os.lstat(canonical)
            assert (st_sidecar.st_dev, st_sidecar.st_ino) == (
                st_canonical.st_dev,
                st_canonical.st_ino,
            )
            assert st_sidecar.st_nlink == 2

    def test_deliberate_keeps_count_as_kept_not_skipped(self, tmp_path: Path, capsys) -> None:
        src = tmp_path / "src"
        memory = src / "memory"
        memory.mkdir(parents=True)
        pinned_now = datetime(2026, 9, 3, 12, 0, tzinfo=timezone.utc)
        old_ts = (pinned_now - timedelta(days=40)).strftime("%Y%m%d-%H%M%S")

        unreadable_age = memory / "notes.sync-conflict-20261345-999999-devA1234.md"
        unreadable_age.write_bytes(b"unparseable age")
        pre_inv = memory / f"pre.sync-conflict-v0-{old_ts}-devA1234.md"
        pre_inv.write_bytes(b"local pre-inversion")
        live = memory / f"live.sync-conflict-{old_ts}-v1-devA1234.md"
        live.write_bytes(b"peer version")
        (memory / "live.md").write_bytes(b"my version")

        config = {
            "sync": {
                "sources": [
                    {
                        "name": "s1",
                        "path": str(src),
                        "type": "generic",
                        "include_dirs": ["memory"],
                        "include_files": [],
                    }
                ]
            },
        }
        outcome = _gc_old_conflict_files(config, dry_run=False, verbose=True, now=pinned_now)
        assert (outcome.deleted, outcome.failed, outcome.skipped, outcome.kept) == (0, 0, 0, 3)
        assert not outcome.needs_remediation
        assert unreadable_age.exists()
        assert pre_inv.exists()
        assert live.exists()
        text = " ".join(capsys.readouterr().out.split())
        assert (
            "Conflicts: candidates=0 deleted=0 failed=0 skipped=0 kept=3 repairs=0 repair-failed=0"
        ) in text

    def test_v0_copy_matching_canonical_bytes_is_kept_by_gc(self, tmp_path: Path) -> None:
        """Criterion 3: a 40-day-old v0- copy whose original holds identical bytes
        is still never reaped by `mm gc --conflicts` apply and counts as kept."""
        src = tmp_path / "src"
        memory = src / "memory"
        memory.mkdir(parents=True)
        pinned_now = datetime(2026, 9, 3, 12, 0, tzinfo=timezone.utc)
        old_ts = (pinned_now - timedelta(days=40)).strftime("%Y%m%d-%H%M%S")

        (memory / "same.md").write_bytes(b"identical bytes")
        v0_copy = memory / f"same.sync-conflict-v0-{old_ts}-devA1234.md"
        v0_copy.write_bytes(b"identical bytes")

        config = {
            "sync": {
                "sources": [
                    {
                        "name": "s1",
                        "path": str(src),
                        "type": "generic",
                        "include_dirs": ["memory"],
                        "include_files": [],
                    }
                ]
            },
        }
        outcome = _gc_old_conflict_files(config, dry_run=False, verbose=False, now=pinned_now)
        assert (outcome.deleted, outcome.failed, outcome.skipped, outcome.kept) == (0, 0, 0, 1)
        assert v0_copy.exists()
        assert v0_copy.read_bytes() == b"identical bytes"

    def test_dry_run_does_not_delete(self, tmp_path: Path) -> None:
        """dry_run=True lists but preserves everything."""

        src = tmp_path / "src"
        (src / "memory").mkdir(parents=True)
        old = src / "memory" / "a.sync-conflict-20000101-000000-devA1234.md"
        old.write_bytes(b"old")
        old.chmod(0o640)
        ancient = datetime(2000, 1, 1, tzinfo=timezone.utc).timestamp()
        os.utime(old, (ancient, ancient))
        before = old.stat()

        config = {
            "sync": {
                "sources": [
                    {
                        "name": "s1",
                        "path": str(src),
                        "type": "generic",
                        "include_dirs": ["memory"],
                        "include_files": [],
                    }
                ]
            },
        }
        _gc_old_conflict_files(config, dry_run=True, verbose=False)
        assert old.exists(), "dry-run must not delete"
        assert old.read_bytes() == b"old"
        after = old.stat()
        assert after.st_mode & 0o777 == before.st_mode & 0o777
        assert after.st_mtime_ns == before.st_mtime_ns

    def test_scan_oserror_is_skipped_not_raised(self, monkeypatch, capsys) -> None:
        """resolveflow._find_conflict_files raising OSError (e.g. a source
        root that vanished mid-scan) must degrade to skipped=1, never crash
        `mm gc`. Track 62A threaded a `note` (--conflicts hint) through this
        branch's _render_reap_outcome call, but no test exercised the branch
        itself before or after — pin both the degrade and the note.
        """
        config = {"sync": {"sources": []}}

        def boom(cfg, **kwargs):
            raise OSError("scan root vanished")

        monkeypatch.setattr(resolveflow, "_find_conflict_files", boom)
        outcome = _gc_old_conflict_files(
            config, dry_run=True, verbose=True, deletion_requires_flag=True
        )
        assert (outcome.candidates, outcome.deleted, outcome.failed, outcome.skipped) == (
            0,
            0,
            0,
            1,
        )
        text = " ".join(capsys.readouterr().out.split())
        assert "conflict scan skipped: scan root vanished" in text
        assert "Conflicts dry-run: candidates=0 repairs=0 skipped=1" in text
        assert "(deletion requires --conflicts)" in text

    def test_unlink_failure_is_counted(self, tmp_path: Path, monkeypatch) -> None:
        src = tmp_path / "src"
        conflict = src / "memory" / "a.sync-conflict-20000101-000000-devA1234.md"
        conflict.parent.mkdir(parents=True)
        conflict.write_bytes(b"old")
        # Canonical must exist AND match: that is the only state
        # `_is_live_conflict` lets the reaper reach, so it is what puts
        # this file on the unlink path at all.
        (src / "memory" / "a.md").write_bytes(b"old")
        ancient = datetime(2000, 1, 1, tzinfo=timezone.utc).timestamp()
        os.utime(conflict, (ancient, ancient))
        config = {
            "sync": {
                "sources": [
                    {
                        "name": "s1",
                        "path": str(src),
                        "type": "generic",
                        "include_dirs": ["memory"],
                        "include_files": [],
                    }
                ]
            },
        }

        def fail_unlink(self: Path, missing_ok: bool = False) -> None:
            if self == conflict:
                raise OSError("read-only filesystem")
            raise AssertionError(f"unexpected unlink: {self}")

        monkeypatch.setattr(Path, "unlink", fail_unlink)

        outcome = _gc_old_conflict_files(config, dry_run=False, verbose=False)

        assert outcome.candidates == 1
        assert outcome.deleted == 0
        assert outcome.failed == 1
        assert conflict.exists()


class TestFindConflictFilesClaudeType:
    def test_walks_claude_projects_subtree(self, tmp_path: Path) -> None:
        """claude-type sources walk projects/*/memory and projects/*/todos."""
        src = tmp_path / "claude"
        (src / "projects" / "proj1" / "memory").mkdir(parents=True)
        (src / "projects" / "proj1" / "todos").mkdir(parents=True)
        (src / "projects" / "proj1" / "sessions").mkdir(parents=True)

        in_scope = (
            src / "projects" / "proj1" / "memory" / "a.sync-conflict-20260421-143055-devA1234.md"
        )
        in_scope.write_bytes(b"conflict")

        out_of_scope = (
            src / "projects" / "proj1" / "sessions" / "b.sync-conflict-20260421-143055-devA1234.md"
        )
        out_of_scope.write_bytes(b"should not be listed")

        config = {
            "sync": {"sources": [{"name": "claude", "path": str(src), "type": "claude"}]},
        }

        hits = _find_conflict_files(config)
        hit_paths = [h[1] for h in hits]
        assert in_scope in hit_paths
        assert out_of_scope not in hit_paths, "scope should exclude sessions/"


class TestFindConflictFilesGrokType:
    def test_walks_only_hardcoded_customization_dirs(self, tmp_path: Path) -> None:
        root = tmp_path / ".grok"
        expected: set[Path] = set()
        for directory in ("skills", "commands", "rules"):
            target = root / directory / f"{directory}.sync-conflict-20260421-143055-devA1234.md"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b"conflict")
            expected.add(target)
        for memory_sidecar in (
            # Orphan sidecar (no canonical note.md on disk) must still be listed.
            root
            / "memory-v2"
            / "global"
            / "topics"
            / "note.sync-conflict-20260421-143055-devA1234.md",
            root
            / "memory-v2"
            / "workspaces"
            / "ws-1"
            / "topics"
            / "workspace.sync-conflict-20260421-143055-devA1234.md",
        ):
            memory_sidecar.parent.mkdir(parents=True, exist_ok=True)
            memory_sidecar.write_bytes(b"conflict")
            expected.add(memory_sidecar)
        excluded_sidecars = [
            root
            / "memory-v2/global/observations/_inbox/obs.sync-conflict-20260421-143055-devA1234.md",
            root
            / "memory-v2/workspaces/ws-1/observations/_inbox"
            / "obs.sync-conflict-20260421-143055-devA1234.md",
            root / "sessions" / "chat.sync-conflict-20260421-143055-devA1234.md",
            root
            / "memory-v2"
            / "workspaces"
            / "ws-1"
            / "archive"
            / "old.sync-conflict-20260421-143055-devA1234.md",
            root
            / "memory-v2"
            / "global"
            / "topics"
            / "bad.sync-conflict-20260421-143055-devA1234.txt",
            root / "plugins" / "p.sync-conflict-20260421-143055-devA1234.md",
        ]
        for sidecar_path in excluded_sidecars:
            sidecar_path.parent.mkdir(parents=True, exist_ok=True)
            sidecar_path.write_bytes(b"private")

        hits = _find_conflict_files(
            {"sync": {"sources": [{"name": "grok", "path": str(root), "type": "grok"}]}}
        )
        hit_paths = {path for _name, path, _canonical in hits}
        assert hit_paths == expected
        for sidecar_path in excluded_sidecars:
            assert sidecar_path not in hit_paths

    def test_skips_symlinked_allowlist_dir_and_missing_dirs(self, tmp_path: Path) -> None:
        root = tmp_path / ".grok"
        sessions = root / "sessions"
        sessions.mkdir(parents=True)
        session_conflict = sessions / "chat.sync-conflict-20260421-143055-devA1234.md"
        session_conflict.write_bytes(b"private")
        (root / "skills").symlink_to(sessions, target_is_directory=True)

        hits = _find_conflict_files(
            {"sync": {"sources": [{"name": "grok", "path": str(root), "type": "grok"}]}}
        )
        assert hits == []

    def test_skips_nested_symlinked_dir_inside_real_skills_dir(self, tmp_path: Path) -> None:
        root = tmp_path / ".grok"
        real_dir = root / "skills" / "real"
        real_dir.mkdir(parents=True)
        real_sidecar = real_dir / "real.sync-conflict-20260421-143055-devA1234.md"
        real_sidecar.write_bytes(b"real")
        sessions = root / "sessions"
        sessions.mkdir(parents=True)
        session_conflict = sessions / "chat.sync-conflict-20260421-143055-devA1234.md"
        session_conflict.write_bytes(b"private")
        linked = root / "skills" / "linked"
        linked.symlink_to(sessions, target_is_directory=True)

        hits = _find_conflict_files(
            {"sync": {"sources": [{"name": "grok", "path": str(root), "type": "grok"}]}}
        )
        assert hits == [("grok", real_sidecar, None)]
        assert all(not path.is_relative_to(linked) for _name, path, _canonical in hits)


class TestFindConflictFilesMuseType:
    # Generated by the /ship test coverage audit (pass 1).
    # Value: protects=mm conflicts/resolve list Muse memory/ sidecars and never ones under
    # sessions/ or a symlinked memory/; fails_when=resolveflow._synced_scan_dirs drops its muse
    # branch (memory sidecars go unlisted) or follows a memory/ symlink; why_new=only claude
    # and generic scan scopes are pinned; seam=none; no_claim=the interactive resolve
    # prompt (listing only)
    def test_walks_only_memory_and_never_a_symlinked_memory(self, tmp_path: Path) -> None:
        root = tmp_path / "muse"
        personal = root / "memory" / "personal"
        project = root / "memory" / "projects" / "Users-user-app-0c84"
        expected = {
            personal / "role.sync-conflict-20261014-143055-devA1234.md",
            project / "notes.sync-conflict-20261014-143055-devA1234.md",
        }
        for target in expected:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b"conflict")
        sessions = root / "sessions" / "2026" / "10" / "14" / "s1"
        sessions.mkdir(parents=True)
        session_conflict = sessions / "log.sync-conflict-20261014-143055-devA1234.md"
        session_conflict.write_bytes(b"private")
        config = {"sync": {"sources": [{"name": "muse", "path": str(root), "type": "muse"}]}}

        hit_paths = {path for _name, path, _canonical in _find_conflict_files(config)}
        assert hit_paths == expected

        linked = tmp_path / "linked-muse"
        linked.mkdir()
        (linked / "memory").symlink_to(root / "sessions", target_is_directory=True)
        config["sync"]["sources"][0]["path"] = str(linked)
        assert _find_conflict_files(config) == []


class TestFindConflictFilesIncludeFiles:
    """Regression for the 2026-04-24 first-pull: a 286-file pull produced 6
    conflict copies, but `mm conflicts` listed only 5. The missing one was
    `~/.gstack/config.sync-conflict-...yaml` — a sibling of an `include_files`
    entry. `_synced_scan_dirs` only returned `include_dirs` for generic
    sources, so depth-0 conflict siblings of `include_files` entries were
    invisible to mm conflicts / mm resolve / mm gc --conflicts.

    Track 5A Task 2: _find_conflict_files now adds a depth-0 sibling-glob
    path for each generic include_files entry. is_conflict_filename's strict
    pattern still keeps user files like notes.sync-conflict-log.md filtered.
    """

    def _config(self, src: Path, include_files: list[str]) -> dict:
        return {
            "sync": {
                "sources": [
                    {
                        "name": "gstack",
                        "path": str(src),
                        "type": "generic",
                        "include_dirs": ["projects"],
                        "include_files": include_files,
                    }
                ]
            }
        }

    def test_dotfile_include_file_conflict_is_listed(self, tmp_path: Path) -> None:
        """Conflict on a leading-dot top-level include_files entry (e.g.
        `.completeness-intro-seen` — no extension). Path.stem treats the full
        name as the stem and the suffix is empty, so the glob pattern is
        `.completeness-intro-seen.sync-conflict-*`. Verifies the empty-suffix
        edge case."""
        src = tmp_path / "gstack"
        src.mkdir()
        (src / ".completeness-intro-seen").write_bytes(b"")
        conflict = src / ".completeness-intro-seen.sync-conflict-20260424-233316-889e42c0"
        conflict.write_bytes(b"divergent")

        hits = _find_conflict_files(self._config(src, [".completeness-intro-seen"]))
        hit_paths = [h[1] for h in hits]
        assert conflict in hit_paths

    def test_canonical_resolution_for_include_file_conflict(self, tmp_path: Path) -> None:
        """Each hit must report the canonical path correctly. mm resolve relies
        on this to write the chosen bytes to the right destination."""
        src = tmp_path / "gstack"
        src.mkdir()
        (src / "config.yaml").write_bytes(b"canonical")
        conflict = src / "config.sync-conflict-20260424-233316-889e42c0.yaml"
        conflict.write_bytes(b"divergent")

        hits = _find_conflict_files(self._config(src, ["config.yaml"]))
        # Find the hit corresponding to the include_files conflict.
        match = [h for h in hits if h[1] == conflict]
        assert len(match) == 1
        _src_name, _cpath, canonical = match[0]
        assert canonical == src / "config.yaml"

    def test_user_file_with_infix_at_base_not_listed(self, tmp_path: Path) -> None:
        """is_conflict_filename strictness must apply to the new sibling-glob
        path too: a user file like `notes.sync-conflict-log.md` at the source
        base (matching neither stem nor strict pattern) must not be listed."""
        src = tmp_path / "gstack"
        src.mkdir()
        (src / "config.yaml").write_bytes(b"canonical")
        # User-created file at base with .sync-conflict- substring but no timestamp.
        user_file = src / "notes.sync-conflict-log.md"
        user_file.write_bytes(b"legitimate user file")

        hits = _find_conflict_files(self._config(src, ["config.yaml"]))
        hit_paths = [h[1] for h in hits]
        assert user_file not in hit_paths

    def test_unrelated_include_file_stem_does_not_collide(self, tmp_path: Path) -> None:
        """Glob is stem-anchored: a conflict for `other.yaml` is not picked up
        when looking for `config.yaml` siblings."""
        src = tmp_path / "gstack"
        src.mkdir()
        (src / "config.yaml").write_bytes(b"a")
        (src / "other.yaml").write_bytes(b"b")
        # Only register config.yaml as include_files; conflict belongs to other.yaml.
        other_conflict = src / "other.sync-conflict-20260424-233316-889e42c0.yaml"
        other_conflict.write_bytes(b"divergent")

        hits = _find_conflict_files(self._config(src, ["config.yaml"]))
        hit_paths = [h[1] for h in hits]
        assert other_conflict not in hit_paths

    def test_include_files_and_include_dirs_both_scanned(self, tmp_path: Path) -> None:
        """End-to-end: a generic source with conflicts in BOTH include_dirs
        (recursive) and include_files (sibling-glob) surfaces both. Pre-fix
        only the include_dirs ones appeared."""
        src = tmp_path / "gstack"
        (src / "projects").mkdir(parents=True)
        # Conflict inside include_dir (recursive scan path).
        (src / "projects" / "proj.md").write_bytes(b"a")
        dir_conflict = src / "projects" / "proj.sync-conflict-20260424-100000-devA1234.md"
        dir_conflict.write_bytes(b"divergent")
        # Conflict at base for include_files entry (sibling-glob path).
        (src / "config.yaml").write_bytes(b"b")
        file_conflict = src / "config.sync-conflict-20260424-200000-devB5678.yaml"
        file_conflict.write_bytes(b"divergent")

        hits = _find_conflict_files(self._config(src, ["config.yaml"]))
        hit_paths = [h[1] for h in hits]
        assert dir_conflict in hit_paths
        assert file_conflict in hit_paths
        assert len(hits) == 2

    def test_gc_reaps_stale_include_files_conflict(self, tmp_path: Path) -> None:
        """End-to-end downstream: `mm gc --conflicts` consumes _find_conflict_files,
        so the scope fix transitively unblocks reaping stale include_files conflicts."""
        src = tmp_path / "gstack"
        src.mkdir()
        (src / "config.yaml").write_bytes(b"canonical")
        old = src / "config.sync-conflict-20000101-000000-devA1234.yaml"
        old.write_bytes(b"canonical")
        ancient = datetime(2000, 1, 1, tzinfo=timezone.utc).timestamp()
        os.utime(old, (ancient, ancient))

        reaped = _gc_old_conflict_files(
            self._config(src, ["config.yaml"]), dry_run=False, verbose=False
        )
        assert reaped.deleted == 1
        assert not old.exists()


class TestFindConflictFilesNestedDedup:
    """Track 5D Task 1: dedup pass guards against double-counting when an
    `include_files` entry sits inside an `include_dirs` directory.

    The default config doesn't trigger this (all `include_files` entries
    are bare top-level dotfiles or `retro-context.md`/`greptile-history.md`).
    But a user customizing their gstack source with `include_files:
    ["projects/notes.md"]` AND `include_dirs: ["projects"]` would have
    `_find_conflict_files` visit a `projects/notes.sync-conflict-...md`
    twice — once via the rglob and once via the depth-0 sibling-glob —
    producing duplicate rows in `mm conflicts` and double-counted reaps
    in `mm gc --conflicts`.

    Dedup key is `(src_name, conflict_path)` not bare `Path`: two
    legitimately-overlapping sources must keep distinct rows so each
    source's attribution is preserved.
    """

    def _nested_config(self, src: Path) -> dict:
        return {
            "sync": {
                "sources": [
                    {
                        "name": "gstack",
                        "path": str(src),
                        "type": "generic",
                        "include_dirs": ["projects"],
                        "include_files": ["projects/notes.md"],
                    }
                ]
            }
        }

    def test_nested_include_file_inside_include_dir_dedups(self, tmp_path: Path) -> None:
        """The headline regression pin: a single conflict file at a path
        the rglob AND the sibling-glob both reach is listed exactly once."""
        src = tmp_path / "gstack"
        (src / "projects").mkdir(parents=True)
        (src / "projects" / "notes.md").write_bytes(b"canonical")
        conflict = src / "projects" / "notes.sync-conflict-20260425-150000-devA1234.md"
        conflict.write_bytes(b"divergent")

        hits = _find_conflict_files(self._nested_config(src))
        hit_paths = [h[1] for h in hits]
        assert hit_paths.count(conflict) == 1
        assert len(hits) == 1

    def test_dedup_preserves_canonical_resolution(self, tmp_path: Path) -> None:
        """The single deduped row must still report the right canonical
        path. mm resolve relies on this."""
        src = tmp_path / "gstack"
        (src / "projects").mkdir(parents=True)
        (src / "projects" / "notes.md").write_bytes(b"canonical")
        conflict = src / "projects" / "notes.sync-conflict-20260425-150000-devA1234.md"
        conflict.write_bytes(b"divergent")

        hits = _find_conflict_files(self._nested_config(src))
        assert len(hits) == 1
        _src_name, _cpath, canonical = hits[0]
        assert canonical == src / "projects" / "notes.md"

    def test_dedup_does_not_collapse_distinct_conflicts(self, tmp_path: Path) -> None:
        """Two distinct conflict files in the overlap zone must remain as
        two distinct rows. Dedup is by `(src_name, path)`, not by canonical."""
        src = tmp_path / "gstack"
        (src / "projects").mkdir(parents=True)
        (src / "projects" / "notes.md").write_bytes(b"canonical")
        c1 = src / "projects" / "notes.sync-conflict-20260425-150000-devA1234.md"
        c2 = src / "projects" / "notes.sync-conflict-20260425-160000-devB5678.md"
        c1.write_bytes(b"divergent-1")
        c2.write_bytes(b"divergent-2")

        hits = _find_conflict_files(self._nested_config(src))
        hit_paths = {h[1] for h in hits}
        assert hit_paths == {c1, c2}
        assert len(hits) == 2

    def test_gc_reaps_nested_include_file_conflict_once(self, tmp_path: Path) -> None:
        """End-to-end via _gc_old_conflict_files: pre-fix this returned 2
        (path visited twice, second unlink no-ops via missing_ok=True but
        reaped count was inflated). After dedup it returns 1."""
        src = tmp_path / "gstack"
        (src / "projects").mkdir(parents=True)
        (src / "projects" / "notes.md").write_bytes(b"canonical")
        old = src / "projects" / "notes.sync-conflict-20000101-000000-devA1234.md"
        old.write_bytes(b"canonical")
        ancient = datetime(2000, 1, 1, tzinfo=timezone.utc).timestamp()
        os.utime(old, (ancient, ancient))

        reaped = _gc_old_conflict_files(self._nested_config(src), dry_run=False, verbose=False)
        assert reaped.deleted == 1
        assert not old.exists()

    def test_case_mismatched_config_dedups_on_apfs(self, tmp_path: Path) -> None:
        """Group 7 preflight #3 + D6: filesystem-identity dedup correctly
        collapses overlap when user config has case-mismatched paths on a
        case-insensitive volume (APFS default).

        The codex outside-voice review flagged that os.path.normcase is a
        no-op on POSIX — the original D4 fix would have done nothing here.
        (st_dev, st_ino) keying handles the case correctly because both
        paths resolve to the same inode.

        Skips on case-sensitive volumes (Linux, APFS-CS): the test setup
        relies on creating one directory and accessing it through a
        differently-cased path. On case-sensitive FS the alt-cased path
        simply doesn't exist, the test setup degenerates, and the dedup
        invariant isn't being exercised.
        """
        if sys.platform != "darwin":
            pytest.skip("case-insensitive FS test requires APFS default")

        src = tmp_path / "gstack"
        (src / "projects").mkdir(parents=True)
        (src / "projects" / "notes.md").write_bytes(b"canonical")
        conflict = src / "projects" / "notes.sync-conflict-20260425-150000-devA1234.md"
        conflict.write_bytes(b"divergent")

        # Verify the test environment is case-insensitive (APFS default).
        # Skip if the user's tmp_path happens to be on a case-sensitive volume.
        alt_case = src / "Projects" / "notes.sync-conflict-20260425-150000-devA1234.md"
        if not alt_case.exists():
            pytest.skip("tmp_path is on a case-sensitive volume")

        config = {
            "sync": {
                "sources": [
                    {
                        "name": "gstack",
                        "path": str(src),
                        "type": "generic",
                        # Case-mismatch between dir and file:
                        "include_dirs": ["Projects"],
                        "include_files": ["projects/notes.md"],
                    }
                ]
            }
        }

        hits = _find_conflict_files(config)
        # On APFS, "Projects" and "projects" are the same directory; the
        # rglob walk and the include_files sibling-glob both reach the
        # same inode; (st_dev, st_ino) dedup collapses to ONE hit.
        assert len(hits) == 1


class TestFindConflictFilesFalsePositiveGuard:
    """Latent bug fix: _find_conflict_files used a substring check that
    matched user files like `notes.sync-conflict-log.md`, so the reaper
    would silently delete them after CONFLICT_AGE_DAYS. After the
    is_conflict_filename refactor, the strict pattern guards them."""

    def test_user_file_with_infix_no_timestamp_is_not_listed(self, tmp_path: Path) -> None:
        src = tmp_path / "claude"
        memory = src / "projects" / "proj1" / "memory"
        memory.mkdir(parents=True)

        # Real conflict file: matched.
        real_conflict = memory / "notes.sync-conflict-20260421-143055-devA1234.md"
        real_conflict.write_bytes(b"divergent")
        # User file containing the infix but no timestamp: NOT matched.
        user_file = memory / "notes.sync-conflict-log.md"
        user_file.write_bytes(b"legitimate user file")

        config = {
            "sync": {"sources": [{"name": "claude", "path": str(src), "type": "claude"}]},
        }

        hits = _find_conflict_files(config)
        hit_paths = [h[1] for h in hits]
        assert real_conflict in hit_paths
        assert user_file not in hit_paths, (
            "user file with .sync-conflict- but no timestamp must NOT be listed/reapable"
        )


class TestWalkerExcludesConflictRegression:
    """Regression: v0.4.0 shipped conflict-copy creation in cli but the
    walker EXCLUDED list missed the pattern. Result: next push uploaded
    the local conflict file fleet-wide. End-to-end check at the walker
    layer that resolves the regression."""

    def test_resolved_conflict_file_does_not_propagate_on_next_walk(self, tmp_path: Path) -> None:

        # Simulate what _apply_incoming_file leaves on disk after preserving
        # a local divergent version (Syncthing convention).
        claude = tmp_path / ".claude"
        memory = claude / "projects" / "-myapp" / "memory"
        memory.mkdir(parents=True)
        canonical = memory / "notes.md"
        canonical.write_text("remote-resolved content")
        # Use the same helper the CLI uses to ensure naming alignment.
        conflict = pullflow.conflict_filename(
            canonical, device_id="abc12345dead", now=datetime(2026, 4, 22, 12, tzinfo=timezone.utc)
        )
        conflict.write_text("local divergent content")

        files = walk_claude_source(claude)
        paths = set(files.keys())
        assert "projects/-myapp/memory/notes.md" in paths
        assert all(".sync-conflict-" not in p for p in paths), (
            f"walker uploaded a conflict file: {paths}"
        )


class TestResolveInteractiveLoop:
    """Tests for _resolve_interactive_loop — the interactive picker invoked
    by `mm resolve`. Uses monkeypatch on typer.prompt to simulate user input.

    Track 5E (v0.9.2 BREAKING) inverted _apply_conflict: canonical now
    holds LOCAL bytes; .sync-conflict-* holds REMOTE bytes. (l) unlinks the
    sidecar, (r) renames it over canonical. Leftover pre-v0.9.2 `v0-` copies
    are warned on and never prompted.
    """

    @staticmethod
    def _make_conflict_pair(tmp_path: Path) -> tuple[Path, Path]:
        """Create a canonical + conflict sidecar pair:
        canonical = local bytes, sidecar = remote bytes.

        Returns (canonical, conflict).
        """
        canonical = tmp_path / "user.md"
        canonical.write_bytes(b"local content")
        conflict = tmp_path / "user.sync-conflict-20260421-143055-devA1234.md"
        conflict.write_bytes(b"remote content")
        return canonical, conflict

    @pytest.mark.parametrize(
        "choice",
        [
            "s",  # explicit (s)kip shares the default-or-skip branch
            "b",
            "both",
            "c",
            "f",
            "back",
            "browse",
            "between",
            "unknown",
            # Exact-match dispatch: full words must not prefix-match a key.
            "lookup",  # not (l)ocal
            "retry",  # not (r)emote
            "cancel",
        ],
    )
    def test_unknown_input_skips_silently(self, tmp_path, monkeypatch, capsys, choice):
        """(s)kip, retired keys (`b`, `both`, `c`, `f`) and unknown words leave both files."""
        canonical, conflict = self._make_conflict_pair(tmp_path)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: choice)
        _resolve_interactive_loop([("s1", conflict, canonical)])
        assert canonical.read_bytes() == b"local content"
        assert conflict.read_bytes() == b"remote content"
        captured = capsys.readouterr()
        assert "skipped; both files left on disk" in captured.out
        assert "mm: notice:" not in captured.err

    def test_resolve_uses_shared_diff_renderer_with_its_80_line_cap(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        canonical, conflict = self._make_conflict_pair(tmp_path)
        caps: list[int] = []

        def fake_renderer(diff: list[str], *, cap: int):
            caps.append(cap)
            return []

        monkeypatch.setattr(resolveflow, "render_capped_diff", fake_renderer)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "s")

        _resolve_interactive_loop([("s1", conflict, canonical)])

        assert caps == [80]

    def test_full_word_local_alias_works(self, tmp_path: Path, monkeypatch) -> None:
        """User typing 'local' (the full word) keeps local — same as 'l'."""
        canonical, conflict = self._make_conflict_pair(tmp_path)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "local")

        _resolve_interactive_loop([("s1", conflict, canonical)])

        # Local kept; remote sidecar dropped.
        assert canonical.read_bytes() == b"local content"
        assert not conflict.exists()

    def test_canonical_missing_promote(self, tmp_path: Path, monkeypatch) -> None:
        """Canonical is gone, user picks 'p' — conflict is renamed to recovered canonical path.

        D7: parallel (p)/(d)/(s) prompt unchanged from prior versions; only
        the surrounding preface was rewritten.
        """

        conflict = tmp_path / "user.sync-conflict-20260421-143055-devA1234.md"
        conflict.write_bytes(b"conflict content")
        expected_canonical = tmp_path / "user.md"
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "p")

        # canonical is None in the hit tuple because it's missing
        _resolve_interactive_loop([("s1", conflict, None)])

        assert expected_canonical.exists()
        assert expected_canonical.read_bytes() == b"conflict content"
        assert not conflict.exists()

    def test_canonical_missing_delete(self, tmp_path: Path, monkeypatch) -> None:
        """Canonical is gone, user picks 'd' — conflict file is deleted."""

        conflict = tmp_path / "user.sync-conflict-20260421-143055-devA1234.md"
        conflict.write_bytes(b"conflict content")
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "d")

        _resolve_interactive_loop([("s1", conflict, None)])

        assert not conflict.exists()

    def test_walks_multiple_conflicts(self, tmp_path: Path, monkeypatch) -> None:
        """Given multiple hits, each is prompted sequentially.

        Post-inversion: canonical = local bytes, sidecar = remote bytes.
        """

        c1 = tmp_path / "a.md"
        c1.write_bytes(b"a-local")  # canonical = local (post-inversion)
        conflict1 = tmp_path / "a.sync-conflict-20260421-143055-devA1234.md"
        conflict1.write_bytes(b"a-remote")  # sidecar = remote

        c2 = tmp_path / "b.md"
        c2.write_bytes(b"b-local")
        conflict2 = tmp_path / "b.sync-conflict-20260421-143055-devA1234.md"
        conflict2.write_bytes(b"b-remote")

        # First 'r' (keep remote — promotes sidecar over canonical),
        # then 'l' (keep local — drops sidecar).
        choices = iter(["r", "l"])
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: next(choices))

        assert _resolve_interactive_loop([("s1", conflict1, c1), ("s1", conflict2, c2)]) == (
            2,
            0,
        )

        # First pair: 'r' under post-inversion = sidecar promoted over canonical.
        assert c1.read_bytes() == b"a-remote"
        assert not conflict1.exists()
        # Second pair: 'l' under post-inversion = canonical IS local; drop sidecar.
        assert c2.read_bytes() == b"b-local"
        assert not conflict2.exists()

    def test_refuses_a_copy_that_is_a_symlink_to_its_original(
        self, tmp_path: Path, monkeypatch, capsys
    ) -> None:
        """A conflict copy linked to its own original is refused before the
        prompt: (r)emote would rename the link over the original, leaving a
        self-referencing link where the only copy of its bytes was."""
        canonical = tmp_path / "user.md"
        canonical.write_bytes(b"only copy")
        conflict = tmp_path / "user.sync-conflict-20260421-143055-devA1234.md"
        conflict.symlink_to(canonical.name)
        prompts: list[object] = []

        def answer_remote(*a, **_kw):
            prompts.append(a)
            return "r"

        monkeypatch.setattr(typer, "prompt", answer_remote)
        assert _resolve_interactive_loop([("s1", conflict, canonical)]) == (0, 1)
        assert prompts == []
        assert not canonical.is_symlink()
        assert canonical.read_bytes() == b"only copy"
        assert conflict.is_symlink()
        assert (
            f"mm: error: resolve refused: {conflict.name} — same file as user.md "
            f"(a symlink or hard link); delete {conflict.name}, then run mm resolve again"
        ) in capsys.readouterr().err

    def test_refuses_an_original_that_is_a_symlink_to_its_copy(
        self, tmp_path: Path, monkeypatch, capsys
    ) -> None:
        """An original linked to its own conflict copy is refused before the
        prompt: (l)ocal would unlink the copy, the only real file, and leave the
        original dangling. The repair moves the copy over the link."""
        conflict = tmp_path / "user.sync-conflict-20260421-143055-devA1234.md"
        conflict.write_bytes(b"only copy")
        canonical = tmp_path / "user.md"
        canonical.symlink_to(conflict.name)
        prompts: list[object] = []

        def answer_local(*a, **_kw):
            prompts.append(a)
            return "l"

        monkeypatch.setattr(typer, "prompt", answer_local)
        assert _resolve_interactive_loop([("s1", conflict, canonical)]) == (0, 1)
        assert prompts == []
        assert not conflict.is_symlink()
        assert conflict.read_bytes() == b"only copy"
        assert canonical.is_symlink()
        assert os.readlink(canonical) == conflict.name
        assert (
            f"mm: error: resolve refused: {conflict.name} — same file as user.md "
            f"(a symlink or hard link); move {conflict.name} over user.md, then run "
            "mm resolve again"
        ) in capsys.readouterr().err

    def test_refuses_an_original_linked_through_its_copy(
        self, tmp_path: Path, monkeypatch, capsys
    ) -> None:
        """When the original's symlink chain runs through the copy (original ->
        copy -> real file), deleting the copy would leave the original dangling,
        so the repair moves the copy over the original instead."""
        real = tmp_path / "document.md"
        real.write_bytes(b"real bytes")
        conflict = tmp_path / "user.sync-conflict-20260421-143055-devA1234.md"
        conflict.symlink_to(real.name)
        canonical = tmp_path / "user.md"
        canonical.symlink_to(conflict.name)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "l")
        assert _resolve_interactive_loop([("s1", conflict, canonical)]) == (0, 1)
        assert os.readlink(canonical) == conflict.name
        assert os.readlink(conflict) == real.name
        assert real.read_bytes() == b"real bytes"
        assert (
            f"mm: error: resolve refused: {conflict.name} — same file as user.md "
            f"(a symlink or hard link); move {conflict.name} over user.md, then run "
            "mm resolve again"
        ) in capsys.readouterr().err

    def test_long_relative_chain_from_the_original_still_gets_the_move_repair(
        self, tmp_path: Path, monkeypatch, capsys
    ) -> None:
        """A long chain of relative links through long directory names runs from the
        original through its copy, itself a link to the real file, within the
        kernel's limits. Joining each hop onto the previous hop's unresolved path
        would outgrow the path limit, end the walk early and advise deleting the
        copy, which would leave the original dangling."""
        try:
            path_max = os.pathconf(tmp_path, "PC_PATH_MAX")
        except (OSError, ValueError):
            pytest.skip("PC_PATH_MAX is unavailable")
        mem = tmp_path / "mem"
        mem.mkdir()
        real = mem / "document.md"
        real.write_bytes(b"real bytes")
        conflict = mem / "user.sync-conflict-20260421-143055-devA1234.md"
        conflict.symlink_to(real.name)
        name_len = 200
        hops = min(30, path_max // (name_len + 4) + 3)
        dirs = [tmp_path / "chain" / (f"{i:03d}" + "d" * (name_len - 3)) for i in range(hops)]
        for d in dirs:
            d.mkdir(parents=True)
        for i, d in enumerate(dirs):
            nxt = dirs[i + 1] / "l" if i + 1 < hops else conflict
            (d / "l").symlink_to(os.path.relpath(nxt, d))
        canonical = mem / "user.md"
        canonical.symlink_to(os.path.relpath(dirs[0] / "l", mem))
        assert os.path.samefile(canonical, conflict)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "l")
        assert _resolve_interactive_loop([("s1", conflict, canonical)]) == (0, 1)
        assert os.readlink(conflict) == real.name
        assert real.read_bytes() == b"real bytes"
        assert canonical.is_symlink()
        assert (
            f"mm: error: resolve refused: {conflict.name} — same file as user.md "
            f"(a symlink or hard link); move {conflict.name} over user.md, then run "
            "mm resolve again"
        ) in capsys.readouterr().err

    def test_single_name_copy_gets_the_move_repair_even_when_the_walk_fails(
        self, tmp_path: Path, monkeypatch, capsys
    ) -> None:
        """A regular conflict copy with a single link is the file's only name, so an
        original that is the same file must reach it through its chain. The repair
        moves the copy over the original without walking, so a walk that cannot
        finish (here every readlink overflows) never advises deleting that name."""
        conflict = tmp_path / "user.sync-conflict-20260421-143055-devA1234.md"
        conflict.write_bytes(b"only copy")
        canonical = tmp_path / "user.md"
        canonical.symlink_to(conflict.name)

        def overlong(*_a, **_kw):
            raise OSError(errno.ENAMETOOLONG, "File name too long")

        monkeypatch.setattr(os, "readlink", overlong)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "l")
        assert _resolve_interactive_loop([("s1", conflict, canonical)]) == (0, 1)
        assert conflict.read_bytes() == b"only copy"
        assert canonical.is_symlink()
        assert (
            f"mm: error: resolve refused: {conflict.name} — same file as user.md "
            f"(a symlink or hard link); move {conflict.name} over user.md, then run "
            "mm resolve again"
        ) in capsys.readouterr().err

    def test_single_name_copy_gets_the_move_repair_when_the_original_cannot_be_read(
        self, tmp_path: Path, monkeypatch, capsys
    ) -> None:
        """Once os.path.samefile has found the pair, an original whose own lstat
        then fails (a transient error) still names the copy, the file's only name.
        Treating the failure as "not a link" would advise deleting that name."""
        conflict = tmp_path / "user.sync-conflict-20260421-143055-devA1234.md"
        conflict.write_bytes(b"only copy")
        canonical = tmp_path / "user.md"
        canonical.symlink_to(conflict.name)
        real_lstat = os.lstat

        def failing_for_original(p, *a, **kw):
            if os.fspath(p) == os.fspath(canonical):
                raise OSError(errno.EIO, "Input/output error")
            return real_lstat(p, *a, **kw)

        monkeypatch.setattr(os, "lstat", failing_for_original)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "l")
        assert _resolve_interactive_loop([("s1", conflict, canonical)]) == (0, 1)
        monkeypatch.setattr(os, "lstat", real_lstat)
        assert conflict.read_bytes() == b"only copy"
        assert canonical.is_symlink()
        assert (
            f"mm: error: resolve refused: {conflict.name} — same file as user.md "
            f"(a symlink or hard link); move {conflict.name} over user.md, then run "
            "mm resolve again"
        ) in capsys.readouterr().err

    @pytest.mark.parametrize(
        "shape",
        ["original-is-symlink", "original-is-regular", "copy-links-to-symlink-original"],
    )
    def test_unreadable_copy_repair_follows_the_original(
        self, tmp_path: Path, monkeypatch, capsys, shape: str
    ) -> None:
        """When the copy's own lstat fails after os.path.samefile detected the pair,
        _links_through follows the original's chain, so moving a copy that links
        back to a symlink original cannot turn that original into a self-loop."""
        conflict = tmp_path / "user.sync-conflict-20260421-143055-devA1234.md"
        canonical = tmp_path / "user.md"
        if shape == "original-is-symlink":
            conflict.write_bytes(b"only copy")
            canonical.symlink_to(conflict.name)
            expected_repair = f"move {conflict.name} over user.md"
        elif shape == "original-is-regular":
            canonical.write_bytes(b"only copy")
            conflict.symlink_to(canonical.name)
            expected_repair = f"delete {conflict.name}"
        else:
            outside = tmp_path / "outside.md"
            outside.write_bytes(b"only copy")
            canonical.symlink_to(outside.name)
            conflict.symlink_to(canonical.name)
            expected_repair = f"inspect both {conflict.name} and user.md"
        real_lstat = os.lstat

        def failing_for_copy(p, *a, **kw):
            if os.fspath(p) == os.fspath(conflict):
                raise OSError(errno.EIO, "Input/output error")
            return real_lstat(p, *a, **kw)

        monkeypatch.setattr(os, "lstat", failing_for_copy)
        monkeypatch.setattr(
            typer,
            "prompt",
            lambda *a, **kw: pytest.fail("same-file refusal must not prompt"),
        )
        assert _resolve_interactive_loop([("s1", conflict, canonical)]) == (0, 1)
        monkeypatch.setattr(os, "lstat", real_lstat)
        assert conflict.read_bytes() == b"only copy"
        assert canonical.read_bytes() == b"only copy"
        if shape == "original-is-symlink":
            assert canonical.is_symlink()
            assert not conflict.is_symlink()
        elif shape == "original-is-regular":
            assert conflict.is_symlink()
            assert not canonical.is_symlink()
        else:
            assert conflict.is_symlink()
            assert canonical.is_symlink()
            assert os.readlink(conflict) == canonical.name
            assert os.readlink(canonical) == outside.name
            assert outside.read_bytes() == b"only copy"
        assert (
            f"mm: error: resolve refused: {conflict.name} — same file as user.md "
            f"(a symlink or hard link); {expected_repair}, then run mm resolve again"
        ) in capsys.readouterr().err


class TestResolveExitCode:
    """Tests for the (resolved, failed) return shape and resolve()'s exit code.

    Before this change, mid-walk OSError on rename/unlink/read was printed to
    stderr but the command exited 0, leaving CI scripts unable to detect that
    the user still had unresolved conflicts. Now: walk continues through every
    conflict (so the user can triage everything in one pass), and the command
    exits 1 if anything failed.
    """

    def test_loop_counts_rename_failure(self, tmp_path: Path, monkeypatch) -> None:
        """Promote choice + its no-clobber link raises OSError -> failed += 1, walk continues."""

        conflict = tmp_path / "f.sync-conflict-20260421-143055-devA1234.md"
        conflict.write_bytes(b"conflict")
        # canonical=None branch -> 'p' choice -> os.link (no-clobber promote)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "p")

        def boom(*a, **kw):
            raise OSError("simulated link failure")

        monkeypatch.setattr(os, "link", boom)

        resolved, failed = _resolve_interactive_loop([("s1", conflict, None)])
        assert (resolved, failed) == (0, 1)

    def test_loop_counts_keep_local_unlink_failure(self, tmp_path: Path, monkeypatch) -> None:
        """Post-inversion: 'l' (keep-local) unlinks the remote sidecar.
        Failure -> failed += 1, walk continues.
        """

        canonical = tmp_path / "f.md"
        canonical.write_bytes(b"local content")
        conflict = tmp_path / "f.sync-conflict-20260421-143055-devA1234.md"
        conflict.write_bytes(b"remote content")
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "l")

        def boom(self):
            raise OSError("simulated unlink failure")

        monkeypatch.setattr(Path, "unlink", boom)

        resolved, failed = _resolve_interactive_loop([("s1", conflict, canonical)])
        assert (resolved, failed) == (0, 1)

    def test_loop_counts_read_failure(self, tmp_path: Path, monkeypatch) -> None:
        """Read failure during diff display leaves the conflict unresolved -> failed."""

        canonical = tmp_path / "f.md"
        canonical.write_bytes(b"canon")
        conflict = tmp_path / "f.sync-conflict-20260421-143055-devA1234.md"
        conflict.write_bytes(b"conflict")

        def boom(self, *a, **kw):
            raise OSError("simulated read failure")

        # _resolve_interactive_loop reads bytes (for lcs_merge) before
        # decoding for the diff display, so the read trip-point is
        # read_bytes now.
        monkeypatch.setattr(Path, "read_bytes", boom)

        resolved, failed = _resolve_interactive_loop([("s1", conflict, canonical)])
        assert (resolved, failed) == (0, 1)

    def test_loop_mixed_pass_fail_continues_walk(self, tmp_path: Path, monkeypatch) -> None:
        """3 conflicts where the middle one fails. All three get prompted."""

        items = []
        for n in ("a", "b", "c"):
            canonical = tmp_path / f"{n}.md"
            canonical.write_bytes(b"local content")
            conflict = tmp_path / f"{n}.sync-conflict-20260421-143055-devA1234.md"
            conflict.write_bytes(b"remote content")
            items.append(("s1", conflict, canonical))

        # Three 'l' choices (keep local — drops sidecar under post-inversion).
        # Middle unlink fails.
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "l")
        real_unlink = Path.unlink
        call_idx = {"n": 0}

        def maybe_boom(self):
            call_idx["n"] += 1
            if call_idx["n"] == 2:
                raise OSError("simulated mid-walk failure")
            return real_unlink(self)

        monkeypatch.setattr(Path, "unlink", maybe_boom)

        resolved, failed = _resolve_interactive_loop(items)
        assert resolved == 2
        assert failed == 1

    def test_resolve_command_exits_1_on_any_failure(self, tmp_path: Path, monkeypatch) -> None:
        """End-to-end: resolve walks, encounters one rename failure, exits 1."""

        storage = tmp_path / "storage"
        storage.mkdir()
        claude = tmp_path / ".claude"
        memory = claude / "projects" / "-Users-user-app" / "memory"
        memory.mkdir(parents=True)
        canonical = memory / "role.md"
        canonical.write_bytes(b"canon")
        conflict = memory / "role.sync-conflict-20260421-143055-devA1234.md"
        conflict.write_bytes(b"conflict")

        cfg_path = tmp_path / "config.toml"
        save_config(
            {
                "device": {"id": "dev-x", "name": "Mac X"},
                "storage": {"path": str(storage)},
                "sync": {
                    "max_file_size": 52_428_800,
                    "sources": [{"name": "claude", "path": str(claude), "type": "claude"}],
                },
                "crypto": {"argon2_memory_kb": 1024},
            },
            cfg_path,
        )
        monkeypatch.setattr("mind_meld.config.CONFIG_PATH", cfg_path)
        monkeypatch.setattr("mind_meld.config.LOCK_PATH", tmp_path / "lock")
        monkeypatch.setattr("mind_meld.lockfile.LOCK_PATH", tmp_path / "lock")

        # Post-inversion: 'r' (keep remote) renames sidecar over canonical.
        # Force the rename to fail so resolve exits 1.
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "r")

        def boom(*a, **kw):
            raise OSError("simulated rename failure")

        monkeypatch.setattr(Path, "rename", boom)

        result = CliRunner().invoke(app, ["resolve"])
        assert result.exit_code == 1, (result.stdout, result.stderr)
        assert "mm: error: rename failed:" in result.stderr
        assert result.stderr.endswith("mm: error: Resolved 0 of 1; 1 failed.\nRun: mm resolve\n")


class TestPredictPullOutcome:
    def test_predicts_write_for_missing_local(self, tmp_path: Path) -> None:
        info = _remote_info("xxx", datetime.now(timezone.utc))
        assert pullplan._predict_pull_outcome("missing.md", info, tmp_path) == "write"

    def test_predicts_unchanged_for_matching_hash(self, tmp_path: Path) -> None:
        f = tmp_path / "a.md"
        f.write_bytes(b"same")
        info = _remote_info(hash_file(f), datetime.now(timezone.utc))
        assert pullplan._predict_pull_outcome("a.md", info, tmp_path) == "unchanged"

    def test_predicts_merge_for_jsonl(self, tmp_path: Path) -> None:
        f = tmp_path / "x.jsonl"
        f.write_bytes(b"line\n")
        info = _remote_info("other", datetime.now(timezone.utc))
        assert pullplan._predict_pull_outcome("x.jsonl", info, tmp_path) == "merge"

    def test_predicts_skip_when_local_newer(self, tmp_path: Path) -> None:
        f = tmp_path / "a.md"
        f.write_bytes(b"local")
        _set_mtime(f, datetime(2026, 4, 21, 12, 0, tzinfo=timezone.utc))
        info = _remote_info("other", datetime(2026, 4, 21, 11, 0, tzinfo=timezone.utc))
        assert pullplan._predict_pull_outcome("a.md", info, tmp_path) == "skip"

    def test_predicts_conflict_when_remote_newer(self, tmp_path: Path) -> None:
        f = tmp_path / "a.md"
        f.write_bytes(b"local")
        _set_mtime(f, datetime(2026, 4, 21, 10, 0, tzinfo=timezone.utc))
        info = _remote_info("other", datetime(2026, 4, 21, 12, 0, tzinfo=timezone.utc))
        assert pullplan._predict_pull_outcome("a.md", info, tmp_path) == "conflict"


class TestResolveInteractiveLoopNewBehavior:
    """v0.12.0 conflict-prompt-ux additions:
    * color LOCAL/REMOTE banners above the diff
    * device-name attribution on the REMOTE banner
    * three-number divergence summary
    * unknown input, including retired b/both, skips silently
    * (a)bort leaves all on-disk state unchanged
    """

    @staticmethod
    def _make_conflict_pair(tmp_path: Path) -> tuple[Path, Path]:
        canonical = tmp_path / "user.md"
        canonical.write_bytes(b"local content\n")
        conflict = tmp_path / "user.sync-conflict-20260421-143055-devA1234.md"
        conflict.write_bytes(b"remote content\n")
        return canonical, conflict

    def test_device_name_surfaced_on_remote_banner(
        self, tmp_path: Path, monkeypatch, capsys
    ) -> None:
        """Conflict filename's device prefix resolves against the cached
        devices list; banner shows '(from <peer_name>)'."""

        canonical, conflict = self._make_conflict_pair(tmp_path)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "s")
        # Capture Console output by redirecting Rich's console.
        from mind_meld import cli as _cli

        out_lines: list[str] = []
        monkeypatch.setattr(
            _cli.console,
            "print",
            lambda *args, **kw: out_lines.append(" ".join(str(a) for a in args)),
        )

        devices = [{"device_id": "devA1234", "device_name": "mac-a"}]
        _resolve_interactive_loop([("s1", conflict, canonical)], devices)

        joined = "\n".join(out_lines)
        assert "from " in joined and "mac-a" in joined

    def test_unknown_peer_fallback_when_no_match(self, tmp_path: Path, monkeypatch) -> None:
        """Conflict filename's device prefix doesn't match any registered
        peer -- banner falls back to '(unknown peer)'."""

        canonical, conflict = self._make_conflict_pair(tmp_path)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "s")
        from mind_meld import cli as _cli

        out_lines: list[str] = []
        monkeypatch.setattr(
            _cli.console,
            "print",
            lambda *args, **kw: out_lines.append(" ".join(str(a) for a in args)),
        )

        devices = [{"device_id": "deadbeef", "device_name": "Other Mac"}]
        _resolve_interactive_loop([("s1", conflict, canonical)], devices)

        joined = "\n".join(out_lines)
        assert "unknown peer" in joined
        assert "Other Mac" not in joined

    def test_ambiguous_prefix_renders_in_banner(self, tmp_path: Path, monkeypatch) -> None:
        """Two registered peers share the conflict's 8-char prefix;
        banner annotates 'ambiguous -- N peers match this prefix'
        (T4 cross-model finding) and refuses to attribute either name."""

        canonical, conflict = self._make_conflict_pair(tmp_path)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "s")
        # Reset the per-process notice cache so capsys sees the stderr.
        from mind_meld import cli as _cli
        from mind_meld import devices as _devices

        monkeypatch.setattr(_devices, "_AMBIGUOUS_PREFIX_NOTICED", set())

        out_lines: list[str] = []
        monkeypatch.setattr(
            _cli.console,
            "print",
            lambda *args, **kw: out_lines.append(" ".join(str(a) for a in args)),
        )

        # Both these IDs share the "devA1234" prefix the test conflict
        # filename uses -- collision against the lookup helper.
        devices = [
            {"device_id": "devA1234", "device_name": "Mac A"},
            {"device_id": "devA1234alt", "device_name": "Mac B"},
        ]
        _resolve_interactive_loop([("s1", conflict, canonical)], devices)

        joined = "\n".join(out_lines)
        assert "ambiguous" in joined
        assert "2 peers match" in joined
        # Neither peer name should leak (we refused to attribute).
        assert "Mac A" not in joined
        assert "Mac B" not in joined

    def test_divergence_summary_shows_three_numbers(self, tmp_path: Path, monkeypatch) -> None:
        """Pre-diff summary gives M / N / K so the user sees scale."""

        canonical = tmp_path / "user.md"
        canonical.write_bytes(b"line1\nline2\n")
        conflict = tmp_path / "user.sync-conflict-20260421-143055-devA1234.md"
        # 1 line replaced + 1 new line added on the remote side.
        conflict.write_bytes(b"line1\nLINE2-CHANGED\nline3\n")
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "s")
        from mind_meld import cli as _cli

        out_lines: list[str] = []
        monkeypatch.setattr(
            _cli.console,
            "print",
            lambda *args, **kw: out_lines.append(" ".join(str(a) for a in args)),
        )

        _resolve_interactive_loop([("s1", conflict, canonical)])

        joined = "\n".join(out_lines)
        # Summary names the user's lines and the peer's lines explicitly
        # so the count is mode-correct in pre_inversion too (post-clarity
        # rename from the older "removed-or-replaced on local side" copy
        # which was wrong in pre_inversion).
        assert "of yours" in joined
        assert "from peer" in joined
        assert "total diff lines" in joined

    def test_remote_overwrites_only_after_typed_confirmation(
        self, tmp_path: Path, monkeypatch, capsys
    ) -> None:
        """ROLLBACK regression (T7 / codex): pressing Enter must NOT
        promote remote bytes. Default is (s)kip; only an explicit 'r'
        triggers the destructive overwrite."""

        canonical, conflict = self._make_conflict_pair(tmp_path)
        # Simulate Enter by returning the default key the prompt was
        # configured with.
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: kw.get("default", ""))

        _resolve_interactive_loop([("s1", conflict, canonical)])

        # Default is 's' -- no overwrite.
        assert canonical.read_bytes() == b"local content\n"
        assert conflict.read_bytes() == b"remote content\n"

    def test_abort_leaves_all_files_unchanged(self, tmp_path: Path, monkeypatch) -> None:
        """ROLLBACK regression: 'a' must leave every conflict in the
        walk untouched, including subsequent unprocessed conflicts."""

        canonical1, conflict1 = self._make_conflict_pair(tmp_path)
        canonical2 = tmp_path / "second.md"
        canonical2.write_bytes(b"local2 content\n")
        conflict2 = tmp_path / "second.sync-conflict-20260421-143056-devA1234.md"
        conflict2.write_bytes(b"remote2 content\n")
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "a")

        with pytest.raises(typer.Abort):
            _resolve_interactive_loop(
                [
                    ("s1", conflict1, canonical1),
                    ("s1", conflict2, canonical2),
                ]
            )

        assert canonical1.read_bytes() == b"local content\n"
        assert conflict1.read_bytes() == b"remote content\n"
        assert canonical2.read_bytes() == b"local2 content\n"
        assert conflict2.read_bytes() == b"remote2 content\n"


class TestResolveLocalMtimeBump:
    """``mm resolve`` picking (l)ocal MUST bump canonical's mtime past peer's.

    Without the bump, the user's "I picked local" decision is silent: canonical
    keeps its old (<= peer's) mtime, the next pull from the same peer re-hits
    the conflict path (sidecar dedup signal was just deleted), and the user is
    stuck in a resolve -> pull -> resolve -> pull loop. With the bump, the next
    pull's mtime gate sees local_mtime > remote_mtime and skips, and the next
    push broadcasts local-as-authoritative to other peers in the fleet so they
    converge.

    Pinned at the resolve seam (not the apply seam) because the bump is the
    resolve decision propagating; the apply path is unchanged.
    """

    def test_post_inversion_local_bumps_canonical_mtime_past_sidecar(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        """Post-inversion (l)ocal: canonical stays, sidecar dropped. mtime
        on canonical must end up strictly greater than the sidecar's mtime
        so the next pull from this peer hits the mtime-skip branch."""
        canonical = tmp_path / "f.md"
        canonical.write_bytes(b"local content")
        _set_mtime(canonical, datetime(2026, 4, 21, 10, 0, tzinfo=timezone.utc))
        peer_mtime_dt = datetime(2026, 5, 9, 8, 48, tzinfo=timezone.utc)
        conflict = tmp_path / "f.sync-conflict-20260512-122031-3a6c7dc9.md"
        conflict.write_bytes(b"remote content")
        _set_mtime(conflict, peer_mtime_dt)

        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "l")
        resolved, failed = _resolve_interactive_loop([("s1", conflict, canonical)])

        assert (resolved, failed) == (1, 0)
        assert canonical.exists()
        assert not conflict.exists()
        assert canonical.stat().st_mtime > peer_mtime_dt.timestamp()

    def test_resolve_local_then_pull_same_peer_skips_instead_of_reconflicting(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        """End-to-end loop closure: resolve(local) -> simulated next pull from
        the same peer with unchanged bytes -> _apply_incoming_file returns
        'skipped' (mtime gate), NOT 'conflicted'.

        This is the regression pin for the resolve -> pull -> resolve -> pull
        loop that the bump fixes. Pre-fix this assertion would fail with
        outcome == 'conflicted'.
        """
        rel = "f.md"
        canonical = tmp_path / rel
        canonical.write_bytes(b"local content")
        _set_mtime(canonical, datetime(2026, 4, 21, 10, 0, tzinfo=timezone.utc))
        peer_mtime_dt = datetime(2026, 5, 9, 8, 48, tzinfo=timezone.utc)
        conflict = tmp_path / "f.sync-conflict-20260512-122031-devA1234.md"
        conflict.write_bytes(b"remote content")
        _set_mtime(conflict, peer_mtime_dt)

        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "l")
        resolved, failed = _resolve_interactive_loop([("s1", conflict, canonical)])
        assert (resolved, failed) == (1, 0)

        # Peer pushes again with same bytes + same manifest mtime.
        remote_sha = hashlib.sha256(b"remote content").hexdigest()
        info = _remote_info(remote_sha, peer_mtime_dt)
        outcome = pullflow._apply_incoming_file(
            local_path=canonical,
            rel_path=rel,
            plain_data=b"remote content",
            remote_info=info,
            remote_device_id="devA1234",
        )
        assert outcome == "skipped"
        # No new sidecar was created.
        assert list(tmp_path.glob(f"*{CONFLICT_INFIX}*")) == []

    def test_inline_keep_local_no_dict_records_nothing_and_no_mutation(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        """Back-compat (Track 12A): `_apply_incoming_file` with
        `pending_inline_bumps=None` (the non-interactive / direct-call-test
        default) MUST neither record a bump nor mutate canonical's mtime.
        The mid-walk no-mutation guarantee from the v0.12.6 revert still holds
        at the apply seam — the bump moved entirely to `_pull_core`'s
        end-of-batch drain."""
        rel = "f.md"
        local = tmp_path / rel
        local.write_bytes(b"local content")
        original_mtime_dt = datetime(2026, 4, 21, 10, 0, tzinfo=timezone.utc)
        _set_mtime(local, original_mtime_dt)
        peer_mtime_dt = datetime(2026, 5, 9, 8, 48, tzinfo=timezone.utc)
        info = _remote_info(hashlib.sha256(b"remote content").hexdigest(), peer_mtime_dt)

        monkeypatch.setattr(
            pullflow,
            "_prompt_conflict_choice",
            lambda *a, **kw: ("keep-canonical", None),
        )

        outcome = pullflow._apply_incoming_file(
            local_path=local,
            rel_path=rel,
            plain_data=b"remote content",
            remote_info=info,
            remote_device_id="devA1234",
            interactive_resolve=True,
        )
        assert outcome == "skipped"
        # Canonical's mtime must be unchanged from the original so later
        # peers in the same pull walk see the same mtime gate result.
        assert local.stat().st_mtime == pytest.approx(original_mtime_dt.timestamp())

    def test_inline_keep_local_records_bump_but_does_not_mutate_mid_walk(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        """Core of Track 12A: keep-canonical with a `pending_inline_bumps`
        dict passed RECORDS the peer's mtime (keyed on the resolved path) but
        leaves canonical's mtime untouched. The bump is deferred to the
        end-of-batch drain so every later peer in the walk is judged against
        the same original-local baseline."""
        rel = "f.md"
        local = tmp_path / rel
        local.write_bytes(b"local content")
        original_mtime_dt = datetime(2026, 4, 21, 10, 0, tzinfo=timezone.utc)
        _set_mtime(local, original_mtime_dt)
        peer_mtime_dt = datetime(2026, 5, 9, 8, 48, tzinfo=timezone.utc)
        info = _remote_info(hashlib.sha256(b"remote content").hexdigest(), peer_mtime_dt)

        monkeypatch.setattr(
            pullflow,
            "_prompt_conflict_choice",
            lambda *a, **kw: ("keep-canonical", None),
        )

        bumps: dict[Path, float] = {}
        outcome = pullflow._apply_incoming_file(
            local_path=local,
            rel_path=rel,
            plain_data=b"remote content",
            remote_info=info,
            remote_device_id="devA1234",
            interactive_resolve=True,
            pending_inline_bumps=bumps,
            resolved_local=local.resolve(),
        )
        assert outcome == "skipped"
        # Recorded under the resolved path, value == peer's mtime.
        assert bumps == {local.resolve(): pytest.approx(peer_mtime_dt.timestamp())}
        # Canonical's mtime is NOT mutated mid-walk.
        assert local.stat().st_mtime == pytest.approx(original_mtime_dt.timestamp())

    def test_inline_keep_local_records_zero_when_remote_mtime_missing(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        """Codex #7 / Issue 2: when the peer's manifest mtime is missing (or
        malformed), the conflict path still fires but `remote_mtime` is None.
        keep-canonical records `0.0` — mirroring the resolve-side
        stat-failure degradation — so the drain still bumps to ~now. (Honest
        limit: a peer with no parseable mtime never reaches the mtime gate, so
        the bump can't close the loop for THAT peer — but recording 0.0 is
        still the correct, non-crashing mechanical choice.)"""
        rel = "f.md"
        local = tmp_path / rel
        local.write_bytes(b"local content")
        original_mtime_dt = datetime(2026, 4, 21, 10, 0, tzinfo=timezone.utc)
        _set_mtime(local, original_mtime_dt)
        # Manifest entry with NO mtime key.
        info = {"sha256": hashlib.sha256(b"remote content").hexdigest(), "size": 0}

        monkeypatch.setattr(
            pullflow,
            "_prompt_conflict_choice",
            lambda *a, **kw: ("keep-canonical", None),
        )

        bumps: dict[Path, float] = {}
        outcome = pullflow._apply_incoming_file(
            local_path=local,
            rel_path=rel,
            plain_data=b"remote content",
            remote_info=info,
            remote_device_id="devA1234",
            interactive_resolve=True,
            pending_inline_bumps=bumps,
            resolved_local=local.resolve(),
        )
        assert outcome == "skipped"
        assert bumps == {local.resolve(): 0.0}

    def test_inline_keep_local_two_peers_same_path_records_max(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        """Cross-peer max(): when two peers conflict on the same file in one
        pull walk and the user picks keep-canonical for both, the dict holds
        `max(peerA_mtime, peerB_mtime)` so the end-of-batch bump beats every
        peer walked — regardless of walk order."""
        rel = "f.md"
        local = tmp_path / rel
        local.write_bytes(b"local content")
        _set_mtime(local, datetime(2026, 4, 1, 10, 0, tzinfo=timezone.utc))
        older = datetime(2026, 5, 1, 8, 0, tzinfo=timezone.utc)
        newer = datetime(2026, 5, 9, 8, 48, tzinfo=timezone.utc)

        monkeypatch.setattr(
            pullflow,
            "_prompt_conflict_choice",
            lambda *a, **kw: ("keep-canonical", None),
        )

        bumps: dict[Path, float] = {}
        # Walk order: NEWER peer first, then OLDER — max() must still win.
        for peer_dt, dev in ((newer, "devA1234"), (older, "devB5678")):
            info = _remote_info(hashlib.sha256(b"remote content").hexdigest(), peer_dt)
            pullflow._apply_incoming_file(
                local_path=local,
                rel_path=rel,
                plain_data=b"remote content",
                remote_info=info,
                remote_device_id=dev,
                interactive_resolve=True,
                pending_inline_bumps=bumps,
                resolved_local=local.resolve(),
            )
        assert bumps == {local.resolve(): pytest.approx(newer.timestamp())}

    def test_drain_inline_bumps_bumps_canonical_past_peer_mtime(self, tmp_path: Path) -> None:
        """`_drain_inline_bumps` stamps each recorded canonical with an mtime
        strictly greater than the recorded peer mtime, and future-clamps at
        now+60s (inherited from `_bump_canonical_mtime_post_resolve`)."""

        canonical = tmp_path / "f.md"
        canonical.write_bytes(b"local content")
        _set_mtime(canonical, datetime(2026, 4, 21, 10, 0, tzinfo=timezone.utc))
        peer_mtime = datetime(2026, 5, 9, 8, 48, tzinfo=timezone.utc).timestamp()

        # Far-future peer mtime on a second file proves the clamp still applies.
        future_file = tmp_path / "g.md"
        future_file.write_bytes(b"local content")
        _set_mtime(future_file, datetime(2026, 4, 21, 10, 0, tzinfo=timezone.utc))
        far_future = time.time() + 3600.0

        before = time.time()
        pullflow._drain_inline_bumps({canonical: peer_mtime, future_file: far_future})
        after = time.time()

        assert canonical.stat().st_mtime > peer_mtime
        # future_file clamped to [before, after + 60s].
        assert before <= future_file.stat().st_mtime <= after + 60.0

        # None / empty are no-ops (non-interactive pull).
        pullflow._drain_inline_bumps(None)
        pullflow._drain_inline_bumps({})

    def test_pull_core_abort_skips_end_of_batch_drain(self, tmp_path: Path, monkeypatch) -> None:
        """Regression pin (T2-A / Codex #6): a `typer.Abort()` raised during
        the pull walk propagates past the end-of-batch drain (which lives
        inside `_pull_core`'s try block). Recorded keep-canonical decisions
        are NOT applied — abort means the user does not trust this pull, so
        half-made decisions are not broadcast to the fleet."""
        from mind_meld import cli as cli_module
        from mind_meld import core

        (tmp_path / "storage").mkdir()
        (tmp_path / "claude").mkdir()
        canonical = tmp_path / "claude" / "test.md"
        canonical.write_bytes(b"local content")
        original_dt = datetime(2026, 4, 21, 10, 0, tzinfo=timezone.utc)
        _set_mtime(canonical, original_dt)

        config = {
            "device": {"id": "selfdev"},
            "storage": {"path": str(tmp_path / "storage")},
            "sync": {
                "sources": [
                    {
                        "name": "claude",
                        "type": "claude",
                        "path": str(tmp_path / "claude"),
                        "max_file_size": 1024,
                    }
                ]
            },
            "crypto": {"argon2_memory_kb": 1024},
        }

        def fake_list_devices_warn(b):
            return [
                {"device_id": "selfdev", "device_name": "me"},
                {"device_id": "peer", "device_name": "Peer"},
            ]

        def fake_fetch_remote_manifest(b, did, pp, mk):
            if did == "peer":
                return core.ManifestFetch(
                    status="ok",
                    manifest={
                        "sources": {
                            "claude": {
                                "files": {
                                    "test.md": {
                                        "sha256": "differs",
                                        "size": 5,
                                        "mtime": "2026-05-09T08:48:00Z",
                                    }
                                }
                            }
                        },
                        "tombstones": {},
                    },
                )
            return core.ManifestFetch(status="missing")

        def aborting_download_and_apply(b, bp, td, did, pp, mk, **kw):
            # Simulate: user picked keep-canonical (records a bump), then
            # aborted on the next file.
            bumps = kw.get("pending_inline_bumps")
            if bumps is not None:
                bumps[canonical.resolve()] = datetime(
                    2026, 5, 9, 8, 48, tzinfo=timezone.utc
                ).timestamp()
            raise typer.Abort()

        monkeypatch.setattr(cli_module.core, "_list_devices_warn", fake_list_devices_warn)
        # `_pull_core` reads one device inventory per pull (Track 87A).
        monkeypatch.setattr(
            pullflow,
            "inventory_devices",
            lambda b: DeviceInventory(valid=fake_list_devices_warn(b)),
        )
        monkeypatch.setattr(cli_module.core, "_fetch_remote_manifest", fake_fetch_remote_manifest)
        monkeypatch.setattr(pullflow, "_download_and_apply", aborting_download_and_apply)
        monkeypatch.setattr(cli_module, "get_backend", lambda c: None)
        monkeypatch.setattr(pullflow, "get_backend", lambda c: None)
        monkeypatch.setattr(pullflow, "_refuse_unreadable_devices", lambda *a, **kw: None)
        monkeypatch.setattr(pullflow, "collect_tombstones", lambda *a, **kw: {})

        with pytest.raises(typer.Abort):
            pullflow._pull_core(
                config=config,
                passphrase="pp",
                memory_kb=1024,
                conflict_mode="prompt",
            )
        # Drain was skipped — canonical's mtime is untouched.
        assert canonical.stat().st_mtime == pytest.approx(original_dt.timestamp())

    def test_pull_core_drains_pending_bumps_after_device_loop(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        """End-to-end (Test 5 integration): on a clean interactive pull,
        `_pull_core` drains the shared `pending_inline_bumps` dict after the
        device loop — canonical's mtime ends up bumped past the recorded peer
        mtime."""
        from mind_meld import cli as cli_module
        from mind_meld import core

        (tmp_path / "storage").mkdir()
        (tmp_path / "claude").mkdir()
        canonical = tmp_path / "claude" / "test.md"
        canonical.write_bytes(b"local content")
        _set_mtime(canonical, datetime(2026, 4, 21, 10, 0, tzinfo=timezone.utc))
        peer_mtime = datetime(2026, 5, 9, 8, 48, tzinfo=timezone.utc).timestamp()

        config = {
            "device": {"id": "selfdev"},
            "storage": {"path": str(tmp_path / "storage")},
            "sync": {
                "sources": [
                    {
                        "name": "claude",
                        "type": "claude",
                        "path": str(tmp_path / "claude"),
                        "max_file_size": 1024,
                    }
                ]
            },
            "crypto": {"argon2_memory_kb": 1024},
        }

        def fake_list_devices_warn(b):
            return [
                {"device_id": "selfdev", "device_name": "me"},
                {"device_id": "peer", "device_name": "Peer"},
            ]

        def fake_fetch_remote_manifest(b, did, pp, mk):
            if did == "peer":
                return core.ManifestFetch(
                    status="ok",
                    manifest={
                        "sources": {
                            "claude": {
                                "files": {
                                    "test.md": {
                                        "sha256": "differs",
                                        "size": 5,
                                        "mtime": "2026-05-09T08:48:00Z",
                                    }
                                }
                            }
                        },
                        "tombstones": {},
                    },
                )
            return core.ManifestFetch(status="missing")

        def keep_local_download_and_apply(b, bp, td, did, pp, mk, **kw):
            # Simulate keep-canonical: record the bump, don't touch canonical.
            bumps = kw.get("pending_inline_bumps")
            assert bumps is not None  # interactive pull -> dict is allocated
            bumps[canonical.resolve()] = peer_mtime
            return 0, {
                "written": [],
                "merged": [],
                "merged-via-lcs": [],
                "skipped": ["test.md"],
                "conflicted": [],
                "unchanged": [],
                "failed": [],
            }

        monkeypatch.setattr(cli_module.core, "_list_devices_warn", fake_list_devices_warn)
        # `_pull_core` reads one device inventory per pull (Track 87A).
        monkeypatch.setattr(
            pullflow,
            "inventory_devices",
            lambda b: DeviceInventory(valid=fake_list_devices_warn(b)),
        )
        monkeypatch.setattr(cli_module.core, "_fetch_remote_manifest", fake_fetch_remote_manifest)
        monkeypatch.setattr(pullflow, "_download_and_apply", keep_local_download_and_apply)
        monkeypatch.setattr(cli_module, "get_backend", lambda c: None)
        monkeypatch.setattr(pullflow, "get_backend", lambda c: None)
        monkeypatch.setattr(pullflow, "_refuse_unreadable_devices", lambda *a, **kw: None)
        monkeypatch.setattr(pullflow, "collect_tombstones", lambda *a, **kw: {})
        monkeypatch.setattr(core, "_cleanup_conflict_copies", lambda *a, **kw: None)

        pullflow._pull_core(
            config=config,
            passphrase="pp",
            memory_kb=1024,
            conflict_mode="prompt",
            quiet=True,
        )
        # Drain ran after the device loop — canonical bumped past the peer.
        assert canonical.stat().st_mtime > peer_mtime

    def test_download_and_apply_outcome_gate_invalidates_on_canonical_write(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        """Integration pin for the outcome-gated invalidation in
        _download_and_apply (the seam that owns the eligibility invariant
        post-restructure): when _apply_incoming_file returns an outcome in
        _CANONICAL_WRITE_OUTCOMES, the corresponding entry in
        pending_inline_bumps is popped. When it returns 'failed' or 'skipped',
        the entry is retained. Drives the real _download_and_apply with a
        MagicMock backend + monkeypatched decrypt + monkeypatched
        _apply_incoming_file so the gate is exercised, not mocked."""
        from unittest.mock import MagicMock

        rel = "f.md"
        canonical = tmp_path / rel
        canonical.write_bytes(b"local content")
        resolved = canonical.resolve()
        peer_mtime = datetime(2026, 5, 9, 8, 48, tzinfo=timezone.utc).timestamp()
        info = {
            "sha256": hashlib.sha256(b"remote").hexdigest(),
            "size": 6,
            "mtime": "2026-05-09T08:48:00Z",
        }

        backend = MagicMock()
        backend.get = MagicMock(return_value=b"encrypted-blob-bytes")
        monkeypatch.setattr(pullflow, "decrypt", lambda enc, pp, mk: b"remote")

        # Outcome "written" -> in the gate set -> pops.
        bumps = {resolved: peer_mtime}
        monkeypatch.setattr(pullflow, "_apply_incoming_file", lambda **kw: "written")
        pullflow._download_and_apply(
            backend,
            tmp_path,
            {rel: info},
            "peerB",
            "pp",
            1024,
            quiet=True,
            pending_inline_bumps=bumps,
        )
        assert bumps == {}

        # Outcome "failed" -> NOT in the gate set -> entry retained.
        bumps = {resolved: peer_mtime}
        monkeypatch.setattr(pullflow, "_apply_incoming_file", lambda **kw: "failed")
        pullflow._download_and_apply(
            backend,
            tmp_path,
            {rel: info},
            "peerB",
            "pp",
            1024,
            quiet=True,
            pending_inline_bumps=bumps,
        )
        assert bumps == {resolved: peer_mtime}

        # Outcome "skipped" -> NOT in the gate set -> entry retained
        # (also the keep-canonical RECORD outcome — must not self-invalidate).
        bumps = {resolved: peer_mtime}
        monkeypatch.setattr(pullflow, "_apply_incoming_file", lambda **kw: "skipped")
        pullflow._download_and_apply(
            backend,
            tmp_path,
            {rel: info},
            "peerB",
            "pp",
            1024,
            quiet=True,
            pending_inline_bumps=bumps,
        )
        assert bumps == {resolved: peer_mtime}

    def test_post_inversion_local_mtime_capped_at_now_plus_60s(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        """Future-clamp symmetry: if peer's sidecar mtime is way in the future
        (e.g. set by a buggy/malicious peer that bypassed _restore_mtime_best_effort),
        the bump must cap at now + 60s so downstream peers don't have to
        clamp our pushed mtime. Mirrors the _restore_mtime_best_effort cap."""
        canonical = tmp_path / "f.md"
        canonical.write_bytes(b"local content")
        _set_mtime(canonical, datetime(2026, 4, 21, 10, 0, tzinfo=timezone.utc))
        conflict = tmp_path / "f.sync-conflict-20260512-122031-devA1234.md"
        conflict.write_bytes(b"remote content")
        # Sidecar mtime 1 hour in the future (far past the 60s clamp).
        far_future = time.time() + 3600.0
        os.utime(conflict, (far_future, far_future))

        before = time.time()
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "l")
        resolved, failed = _resolve_interactive_loop([("s1", conflict, canonical)])
        after = time.time()

        assert (resolved, failed) == (1, 0)
        # Canonical's bumped mtime must be within [before, after + 60s].
        canonical_mtime = canonical.stat().st_mtime
        assert canonical_mtime <= after + 60.0
        assert canonical_mtime >= before


class TestParseConflictDeviceShort:
    """Parser pin for ``manifest.parse_conflict_device_short``.

    The conflict-prompt-ux REMOTE banner attribution depends on extracting
    the 8-char device prefix `conflict_filename()` stamps into a sidecar
    name. Two grammar shapes (post-inversion / pre-inversion `v0-`), plus
    the optional 4-char same-second random suffix, plus extension stripping.
    """

    @pytest.mark.parametrize(
        "name,device",
        [
            ("user.sync-conflict-20260421-143055-devA1234.md", "devA1234"),
            ("role.sync-conflict-v0-20260420-120000-devA1234.md", "devA1234"),  # pre-inversion
            # Same-second collision suffix `-abcd`: device is the segment before it.
            ("user.sync-conflict-20260421-143055-devA1234-abcd.md", "devA1234"),
            ("notes.draft.sync-conflict-20260421-143055-devA1234.md", "devA1234"),
            ("user.sync-conflict-20260903-151747-v1-deadbeef.md", "deadbeef"),
            ("user.sync-conflict-20260903-151747-v1-deadbeef-ab12.md", "deadbeef"),
            ("plain.md", None),
            ("user.sync-conflict-log.md", None),
        ],
    )
    def test_extracts_device(self, name, device) -> None:
        from mind_meld.manifest import parse_conflict_device_short

        assert parse_conflict_device_short(name) == device


# ── Component 1: never default Enter to (m)erge ──────────────────────


class TestInlinePromptUnknownInput:
    @staticmethod
    def _local_file(tmp_path: Path) -> Path:
        local = tmp_path / "notes.md"
        local.write_bytes(b"local content\n")
        return local

    @pytest.mark.parametrize("choice", ["b", "both", "back", "browse", "between", "unknown"])
    def test_unknown_input_keeps_both_silently(self, tmp_path, monkeypatch, capsys, choice):
        local = self._local_file(tmp_path)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: choice)
        outcome, merged = pullflow._prompt_conflict_choice("notes.md", local, b"remote content\n")
        assert (outcome, merged) == ("keep-both", None)
        assert local.read_bytes() == b"local content\n"
        assert "mm: notice:" not in capsys.readouterr().err

    @pytest.mark.parametrize("choice", ["c", "f"])
    def test_old_directional_letters_keep_existing_inline_fallback(
        self, tmp_path: Path, monkeypatch, capsys, choice: str
    ) -> None:
        local = self._local_file(tmp_path)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: choice)

        outcome, merged = pullflow._prompt_conflict_choice("notes.md", local, b"remote content\n")

        assert (outcome, merged) == ("keep-both", None)
        captured = capsys.readouterr()
        assert "no longer accepted" not in captured.err
        assert "mm: notice:" not in captured.err

    def test_uses_shared_diff_renderer_with_its_60_line_cap(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        from mind_meld import conflictdiff

        local = self._local_file(tmp_path)
        caps: list[int] = []

        def fake_renderer(diff: list[str], *, cap: int):
            caps.append(cap)
            return []

        monkeypatch.setattr(conflictdiff, "render_capped_diff", fake_renderer)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "s")

        outcome, merged = pullflow._prompt_conflict_choice("notes.md", local, b"remote content\n")

        assert (outcome, merged) == ("keep-both", None)
        assert caps == [60]


class TestNeverDefaultToMerge:
    """Component 1: the prompt default key is always (s)kip, never (m)erge,
    even when the LCS merge would be clean. A clean merge of two genuinely
    different documents has zero markers, so Enter-defaulting to (m) is a
    one-keystroke silent-corruption footgun. (m)erge stays selectable when
    the user types it.
    """

    @staticmethod
    def _clean_merge_pair(tmp_path: Path) -> tuple[Path, Path]:
        """Canonical + sidecar whose lcs_merge is CLEAN (purely additive)."""
        canonical = tmp_path / "notes.md"
        canonical.write_bytes(b"line one\nline two\n")
        conflict = tmp_path / "notes.sync-conflict-20260421-143055-devA1234.md"
        conflict.write_bytes(b"line one\nline two\nline three\n")
        return canonical, conflict

    def test_resolve_loop_default_is_skip_on_clean_merge(self, tmp_path: Path, monkeypatch) -> None:
        canonical, conflict = self._clean_merge_pair(tmp_path)
        captured: dict = {}

        def fake_prompt(*a, **kw):
            captured["default"] = kw.get("default")
            return "s"

        monkeypatch.setattr(typer, "prompt", fake_prompt)
        _resolve_interactive_loop([("s1", conflict, canonical)])
        assert captured["default"] == "s", (
            "default key must be (s)kip even when the LCS merge is clean"
        )

    def test_prompt_conflict_choice_default_is_skip_on_clean_merge(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        local = tmp_path / "notes.md"
        local.write_bytes(b"line one\nline two\n")
        captured: dict = {}

        def fake_prompt(*a, **kw):
            captured["default"] = kw.get("default")
            return "s"

        monkeypatch.setattr(typer, "prompt", fake_prompt)
        pullflow._prompt_conflict_choice("notes.md", local, b"line one\nline two\nline three\n")
        assert captured["default"] == "s", (
            "inline pull-time prompt default must be (s)kip even on a clean merge"
        )

    def test_merge_still_selectable_when_typed(self, tmp_path: Path, monkeypatch) -> None:
        """Only the DEFAULT changed -- typing (m) still applies the clean merge."""
        canonical, conflict = self._clean_merge_pair(tmp_path)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "m")
        _resolve_interactive_loop([("s1", conflict, canonical)])
        assert canonical.read_bytes() == b"line one\nline two\nline three\n"
        assert not conflict.exists()


class TestSuppressMergeWithoutLineStructure:
    """(m)erge is not offered when either side is a single line.

    lcs_merge is line-based, so a minified one-line file (gstack's
    `decisions.active.json`, the fleet's most frequent conflict) can only
    produce one <<<<<<< region wrapping both versions whole -- invalid JSON
    and a guaranteed manual editor round-trip. Suppression routes through the
    existing binary-content gate, so a typed `m` degrades to keep-both
    exactly as it does for binary input.
    """

    _MINIFIED_LOCAL = b'[{"id":"a","decision":"one"}]'
    _MINIFIED_REMOTE = b'[{"id":"b","decision":"two"}]'

    def _one_line_pair(self, tmp_path: Path) -> tuple[Path, Path]:
        canonical = tmp_path / "decisions.active.json"
        canonical.write_bytes(self._MINIFIED_LOCAL)
        conflict = tmp_path / "decisions.active.sync-conflict-20260901-114040-devA1234.json"
        conflict.write_bytes(self._MINIFIED_REMOTE)
        return canonical, conflict

    def test_resolve_loop_does_not_offer_merge_on_one_line_file(
        self, tmp_path: Path, monkeypatch, capsys
    ) -> None:
        canonical, conflict = self._one_line_pair(tmp_path)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "s")
        _resolve_interactive_loop([("s1", conflict, canonical)])
        assert "(m)erge" not in capsys.readouterr().out

    def test_resolve_loop_typed_m_is_refused_and_keeps_both(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        # Same contract as binary content: (m) was never offered, so the
        # literal letter must not write a marker-laden file over canonical.
        canonical, conflict = self._one_line_pair(tmp_path)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "m")
        _resolve_interactive_loop([("s1", conflict, canonical)])
        assert canonical.read_bytes() == self._MINIFIED_LOCAL
        assert conflict.read_bytes() == self._MINIFIED_REMOTE

    def test_inline_prompt_does_not_offer_merge_on_one_line_file(
        self, tmp_path: Path, monkeypatch, capsys
    ) -> None:
        local = tmp_path / "decisions.active.json"
        local.write_bytes(self._MINIFIED_LOCAL)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "s")
        pullflow._prompt_conflict_choice("decisions.active.json", local, self._MINIFIED_REMOTE)
        assert "(m)erge" not in capsys.readouterr().out

    def test_inline_prompt_typed_m_returns_keep_both(self, tmp_path: Path, monkeypatch) -> None:
        local = tmp_path / "decisions.active.json"
        local.write_bytes(self._MINIFIED_LOCAL)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "m")
        choice, merged = pullflow._prompt_conflict_choice(
            "decisions.active.json", local, self._MINIFIED_REMOTE
        )
        assert choice == "keep-both"
        assert merged is None

    def test_inline_prompt_still_offers_merge_on_multiline_file(
        self, tmp_path: Path, monkeypatch, capsys
    ) -> None:
        """Positive control for the INLINE site specifically.

        The resolve-site control below is not a substitute: the two sites
        compute `merge_available` independently, so an inverted or dropped
        predicate at the inline site would leave every other test in this class
        passing. Nothing else in the suite asserts that the inline prompt offers
        `(m)erge` at all — the pre-existing `_prompt_conflict_choice` merge
        tests all use single-line content on both sides and only exercise the
        retired `b`/`both` keys (ordinary unknown input).
        """
        local = tmp_path / "notes.md"
        local.write_bytes(b"line one\nline two\n")
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "m")
        choice, merged = pullflow._prompt_conflict_choice(
            "notes.md", local, b"line one\nline two\nline three\n"
        )
        assert "(m)erge" in capsys.readouterr().out
        assert choice == "merge"
        assert merged == b"line one\nline two\nline three\n"

    def test_multiline_file_still_offers_merge(self, tmp_path: Path, monkeypatch, capsys) -> None:
        # Regression guard: the suppression must be narrow. A genuinely
        # line-structured file keeps (m)erge exactly as before.
        canonical = tmp_path / "notes.md"
        canonical.write_bytes(b"line one\nline two\n")
        conflict = tmp_path / "notes.sync-conflict-20260901-114040-devA1234.md"
        conflict.write_bytes(b"line one\nline two\nline three\n")
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "s")
        _resolve_interactive_loop([("s1", conflict, canonical)])
        assert "(m)erge" in capsys.readouterr().out


# ── Component 2: (p)romote helpers ───────────────────────────────────


class TestPromoteHelpers:
    """Component 2: _promote_target_path (naming + collision) and
    _promote_conflict_file (os.link no-clobber)."""

    _NOW = datetime(2026, 5, 14, 21, 40, 20, tzinfo=timezone.utc)

    def test_promoted_name_is_from_peer(self, tmp_path: Path) -> None:
        canonical = tmp_path / "report.md"
        target = _promote_target_path(canonical, "devA1234", now=self._NOW)
        assert target.name == "report.from-devA1234-20260514-214020.md"

    def test_none_peer_short_falls_back_to_unknown(self, tmp_path: Path) -> None:
        canonical = tmp_path / "report.md"
        target = _promote_target_path(canonical, None, now=self._NOW)
        assert target.name == "report.from-unknown-20260514-214020.md"

    def test_collision_appends_hex(self, tmp_path: Path) -> None:
        canonical = tmp_path / "report.md"
        (tmp_path / "report.from-devA1234-20260514-214020.md").write_bytes(b"x")
        target = _promote_target_path(canonical, "devA1234", now=self._NOW)
        assert target.name != "report.from-devA1234-20260514-214020.md"
        assert target.name.startswith("report.from-devA1234-20260514-214020-")
        assert target.suffix == ".md"

    def test_conflict_file_happy_path(self, tmp_path: Path) -> None:
        src = tmp_path / "report.sync-conflict-X.md"
        src.write_bytes(b"sidecar bytes")
        target = tmp_path / "report.from-devA1234-ts.md"
        actual = _promote_conflict_file(src, target)
        assert actual == target
        assert target.read_bytes() == b"sidecar bytes"
        assert not src.exists(), "sidecar consumed by the promote"

    def test_conflict_file_no_clobber(self, tmp_path: Path) -> None:
        """os.link must NOT silently overwrite a pre-existing target -- a
        promoted file is a first-class user filename, so clobber = data loss."""
        src = tmp_path / "report.sync-conflict-X.md"
        src.write_bytes(b"sidecar bytes")
        target = tmp_path / "report.from-devA1234-ts.md"
        target.write_bytes(b"PRE-EXISTING -- must not be clobbered")
        actual = _promote_conflict_file(src, target)
        assert actual != target, "must retry with a fresh suffix, not overwrite"
        assert target.read_bytes() == b"PRE-EXISTING -- must not be clobbered"
        assert actual.read_bytes() == b"sidecar bytes"
        assert not src.exists()


class TestResolvePromote:
    """Component 2: (p)romote in the _resolve_interactive_loop canonical-exists
    path -- keep BOTH files by renaming the sidecar to its own filename."""

    @staticmethod
    def _post_inversion_pair(tmp_path: Path) -> tuple[Path, Path]:
        canonical = tmp_path / "report.md"
        canonical.write_bytes(b"local report\n")
        conflict = tmp_path / "report.sync-conflict-20260421-143055-devA1234.md"
        conflict.write_bytes(b"remote report\n")
        return canonical, conflict

    def test_promote_post_inversion(self, tmp_path: Path, monkeypatch) -> None:
        canonical, conflict = self._post_inversion_pair(tmp_path)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "p")
        resolved, failed = _resolve_interactive_loop([("s1", conflict, canonical)])
        assert (resolved, failed) == (1, 0)
        assert canonical.read_bytes() == b"local report\n", "canonical untouched"
        assert not conflict.exists(), "sidecar renamed away"
        promoted = list(tmp_path.glob("report.from-*"))
        assert len(promoted) == 1
        assert promoted[0].name.startswith("report.from-devA1234-")
        assert promoted[0].suffix == ".md"
        assert promoted[0].read_bytes() == b"remote report\n"

    def test_promote_link_oserror_counts_failed(self, tmp_path: Path, monkeypatch) -> None:
        canonical, conflict = self._post_inversion_pair(tmp_path)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "p")

        def boom(*a, **kw):
            raise OSError("disk full")

        monkeypatch.setattr(os, "link", boom)
        resolved, failed = _resolve_interactive_loop([("s1", conflict, canonical)])
        assert (resolved, failed) == (0, 1)
        assert conflict.exists(), "sidecar left in place on failure"
        assert canonical.exists()

    def test_promote_does_not_follow_a_symlinked_sidecar(self, tmp_path: Path, monkeypatch) -> None:
        """Keep-both promotes a symlinked sidecar as the link itself, as a rename
        would move it: it never turns the link's target into a regular file
        beside the canonical, where it would sync."""
        outside = tmp_path / "outside"
        outside.mkdir()
        target = outside / "secret.json"
        target.write_bytes(b"not for sync")
        work = tmp_path / "work"
        work.mkdir()
        canonical = work / "report.md"
        canonical.write_bytes(b"local report\n")
        conflict = work / "report.sync-conflict-20260421-143055-devA1234.md"
        conflict.symlink_to(target)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "p")
        resolved, failed = _resolve_interactive_loop([("s1", conflict, canonical)])
        assert (resolved, failed) == (1, 0)
        promoted = list(work.glob("report.from-*"))
        assert len(promoted) == 1
        assert promoted[0].is_symlink()
        assert os.stat(target).st_nlink == 1
        assert not os.path.lexists(conflict)
        assert canonical.read_bytes() == b"local report\n"

    def test_promote_include_files_source_warns(self, tmp_path: Path, monkeypatch, capsys) -> None:
        """A promoted file under an include_files-only source falls outside the
        sync surface -- promote succeeds but warns."""
        src_root = tmp_path / "src"
        src_root.mkdir()
        canonical = src_root / "config.yaml"
        canonical.write_bytes(b"local: 1\n")
        conflict = src_root / "config.sync-conflict-20260421-143055-devA1234.yaml"
        conflict.write_bytes(b"remote: 2\n")
        src_cfg = {
            "name": "s1",
            "path": str(src_root),
            "type": "generic",
            "include_files": ["config.yaml"],
            "include_dirs": [],
        }
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "p")
        _resolve_interactive_loop([("s1", conflict, canonical)], None, {"s1": src_cfg})
        err = capsys.readouterr().err
        assert "will not sync" in err
        assert "include_files" in err

    def test_promote_include_dirs_source_no_warning(
        self, tmp_path: Path, monkeypatch, capsys
    ) -> None:
        """A promoted file inside an include_dir DOES sync -- no warning."""
        src_root = tmp_path / "src"
        sub = src_root / "notes"
        sub.mkdir(parents=True)
        canonical = sub / "report.md"
        canonical.write_bytes(b"local\n")
        conflict = sub / "report.sync-conflict-20260421-143055-devA1234.md"
        conflict.write_bytes(b"remote\n")
        src_cfg = {
            "name": "s1",
            "path": str(src_root),
            "type": "generic",
            "include_dirs": ["notes"],
            "include_files": [],
        }
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "p")
        _resolve_interactive_loop([("s1", conflict, canonical)], None, {"s1": src_cfg})
        err = capsys.readouterr().err
        assert "will not sync" not in err

    def test_promote_include_patterns_miss_warns_and_match_does_not(
        self, tmp_path: Path, monkeypatch, capsys
    ) -> None:
        """Under a generic source with include_patterns (like gstack), promoting
        learnings.jsonl -> learnings.from-<peer>-<ts>.jsonl misses exact-name
        allowlist patterns and must warn; promoting a .md under checkpoints/**
        matches and must not warn."""
        src_root = tmp_path / "gstack"
        slug = src_root / "projects" / "demo"
        ckpt = slug / "checkpoints"
        ckpt.mkdir(parents=True)
        src_cfg = {
            "name": "gstack",
            "path": str(src_root),
            "type": "generic",
            "include_dirs": ["projects"],
            "include_files": [],
            "include_patterns": [
                "projects/*/learnings.jsonl",
                "projects/*/checkpoints/**",
            ],
        }
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "p")

        canonical_jsonl = slug / "learnings.jsonl"
        canonical_jsonl.write_bytes(b"{}\n")
        conflict_jsonl = slug / "learnings.sync-conflict-20260421-143055-devA1234.jsonl"
        conflict_jsonl.write_bytes(b'{"a":1}\n')
        _resolve_interactive_loop(
            [("gstack", conflict_jsonl, canonical_jsonl)], None, {"gstack": src_cfg}
        )
        err = capsys.readouterr().err
        assert "will not sync" in err

        canonical_md = ckpt / "note.md"
        canonical_md.write_bytes(b"local\n")
        conflict_md = ckpt / "note.sync-conflict-20260421-143055-devA1234.md"
        conflict_md.write_bytes(b"remote\n")
        _resolve_interactive_loop(
            [("gstack", conflict_md, canonical_md)], None, {"gstack": src_cfg}
        )
        err2 = capsys.readouterr().err
        assert "will not sync" not in err2

    def test_no_base_promote_still_renames_to_canonical(self, tmp_path: Path, monkeypatch) -> None:
        """The pre-existing no-base (p)romote path is unchanged: when canonical
        is gone, promote renames the sidecar to the canonical name."""
        conflict = tmp_path / "report.sync-conflict-20260421-143055-devA1234.md"
        conflict.write_bytes(b"orphan bytes")
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "p")
        resolved, failed = _resolve_interactive_loop([("s1", conflict, None)])
        assert (resolved, failed) == (1, 0)
        canonical = tmp_path / "report.md"
        assert canonical.read_bytes() == b"orphan bytes"
        assert not conflict.exists()

    def test_no_base_promote_keeps_a_canonical_created_after_discovery(
        self, tmp_path: Path, monkeypatch, capsys
    ) -> None:
        """Another writer (an agent or editor) can create the canonical while the
        prompt waits. (p)romote must not replace it: the promote fails, both
        files keep their bytes, and the walk counts the failure."""
        conflict = tmp_path / "report.sync-conflict-20260421-143055-devA1234.md"
        conflict.write_bytes(b"orphan bytes")
        canonical = tmp_path / "report.md"

        def prompt_after_another_writer(*_a, **_kw):
            canonical.write_bytes(b"written after discovery")
            return "p"

        monkeypatch.setattr(typer, "prompt", prompt_after_another_writer)
        resolved, failed = _resolve_interactive_loop([("s1", conflict, None)])
        assert (resolved, failed) == (0, 1)
        assert canonical.read_bytes() == b"written after discovery"
        assert conflict.read_bytes() == b"orphan bytes"
        err = capsys.readouterr().err
        assert (
            f"mm: error: promote failed: {conflict.name} — report.md now exists; "
            "run mm resolve again"
        ) in err

    def test_no_base_promote_reports_a_broken_symlink_at_the_canonical_name(
        self, tmp_path: Path, monkeypatch, capsys
    ) -> None:
        """Discovery treats a dangling symlink as no canonical, but the name is
        taken. Promote must not replace the link and must not send the owner
        round a rerun that fails the same way."""
        conflict = tmp_path / "report.sync-conflict-20260421-143055-devA1234.md"
        conflict.write_bytes(b"orphan bytes")
        canonical = tmp_path / "report.md"
        canonical.symlink_to(tmp_path / "missing-target.md")
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "p")
        resolved, failed = _resolve_interactive_loop([("s1", conflict, None)])
        assert (resolved, failed) == (0, 1)
        assert canonical.is_symlink()
        assert conflict.read_bytes() == b"orphan bytes"
        err = capsys.readouterr().err
        assert (
            f"mm: error: promote failed: {conflict.name} — report.md is a broken "
            "symlink; repair or remove it, then run mm resolve again"
        ) in err

    def test_no_base_promote_does_not_follow_a_symlinked_sidecar(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        """A symlinked sidecar is moved as a link, as a rename would move it:
        promote never turns the link's target into a regular synced file."""
        outside = tmp_path / "outside"
        outside.mkdir()
        target = outside / "secret.json"
        target.write_bytes(b"not for sync")
        work = tmp_path / "work"
        work.mkdir()
        conflict = work / "report.sync-conflict-20260421-143055-devA1234.md"
        conflict.symlink_to(target)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "p")
        resolved, failed = _resolve_interactive_loop([("s1", conflict, None)])
        assert (resolved, failed) == (1, 0)
        canonical = work / "report.md"
        assert canonical.is_symlink()
        assert os.stat(target).st_nlink == 1
        assert not os.path.lexists(conflict)

    def test_promote_post_inversion_bumps_canonical_mtime(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        """Post-inversion (p)romote must bump canonical's mtime past peer's --
        otherwise the local half of "keep both" silently fails to propagate
        across the fleet (origin peer's next pull mtime-gates it out). Same
        load-bearing fleet-propagation contract as (l)ocal: see
        _bump_canonical_mtime_post_resolve.
        """
        canonical, conflict = self._post_inversion_pair(tmp_path)
        # Stamp canonical with an old mtime and peer-sidecar with a NEW one
        # so the bug case is set up: without the bump, canonical mtime stays
        # at the old value (the peer would mtime-skip it on next pull).
        old_mtime = time.time() - 3600  # 1h ago
        peer_mtime = time.time() - 60  # 1m ago
        os.utime(canonical, (old_mtime, old_mtime))
        os.utime(conflict, (peer_mtime, peer_mtime))
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "p")
        resolved, failed = _resolve_interactive_loop([("s1", conflict, canonical)])
        assert (resolved, failed) == (1, 0)
        bumped = canonical.stat().st_mtime
        assert bumped > peer_mtime, (
            f"canonical mtime ({bumped}) must be > peer_mtime ({peer_mtime}) "
            f"so the local half of keep-both propagates across the fleet"
        )


class TestResolveNewerShortcut:
    """`(n)ewer` at the mm resolve prompt keeps whichever side has the greater
    mtime by remapping to the existing (l)/(r) dispatch.
    """

    @staticmethod
    def _post_inversion_pair(tmp_path: Path, local_mtime: float, remote_mtime: float):
        canonical = tmp_path / "user.md"
        canonical.write_bytes(b"local content")
        conflict = tmp_path / "user.sync-conflict-20260421-143055-devA1234.md"
        conflict.write_bytes(b"remote content")
        os.utime(canonical, (local_mtime, local_mtime))
        os.utime(conflict, (remote_mtime, remote_mtime))
        return canonical, conflict

    def test_post_inversion_remote_newer_keeps_remote(self, tmp_path: Path, monkeypatch) -> None:
        canonical, conflict = self._post_inversion_pair(tmp_path, 100.0, 200.0)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "n")
        _resolve_interactive_loop([("s1", conflict, canonical)])
        # newer == remote → same as (r): sidecar promoted over canonical.
        assert canonical.read_bytes() == b"remote content"
        assert not conflict.exists()

    def test_post_inversion_local_newer_keeps_local(self, tmp_path: Path, monkeypatch) -> None:
        canonical, conflict = self._post_inversion_pair(tmp_path, 300.0, 100.0)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "n")
        _resolve_interactive_loop([("s1", conflict, canonical)])
        # newer == local → same as (l): canonical kept, sidecar unlinked.
        assert canonical.read_bytes() == b"local content"
        assert not conflict.exists()

    def test_tie_reprompts_then_skips(self, tmp_path: Path, monkeypatch, capsys) -> None:
        canonical, conflict = self._post_inversion_pair(tmp_path, 150.0, 150.0)
        choices = iter(["n", "s"])  # tie 'n' must re-prompt, then skip
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: next(choices))
        _resolve_interactive_loop([("s1", conflict, canonical)])
        # Nothing changed: tie 'n' did not advance/guess; the follow-up 's' skipped.
        assert canonical.read_bytes() == b"local content"
        assert conflict.read_bytes() == b"remote content"
        assert "equal mtime" in capsys.readouterr().out

    def test_unreadable_mtime_suppresses_and_reprompts(
        self, tmp_path: Path, monkeypatch, capsys
    ) -> None:
        canonical, conflict = self._post_inversion_pair(tmp_path, 100.0, 200.0)
        # Force both stats to fail so (n)ewer is unavailable / unknown.
        monkeypatch.setattr("mind_meld.resolveflow._stat_mtime_btime", lambda p: (None, None))
        choices = iter(["n", "s"])
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: next(choices))
        _resolve_interactive_loop([("s1", conflict, canonical)])
        # Typed 'n' while suppressed re-prompts (does not advance), then skip.
        assert canonical.read_bytes() == b"local content"
        assert conflict.read_bytes() == b"remote content"
        assert "unavailable" in capsys.readouterr().out

    def test_canonical_none_typed_n_stays_skip(self, tmp_path: Path, monkeypatch) -> None:
        # The canonical-is-None prompt is promote/delete/skip -- it offers no
        # (n)ewer, and typed 'n' must remain a skip/no-op (Codex eng #4).
        conflict = tmp_path / "user.sync-conflict-20260421-143055-devA1234.md"
        conflict.write_bytes(b"remote orphan")
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "n")
        resolved, failed = _resolve_interactive_loop([("s1", conflict, None)])
        assert conflict.exists()  # untouched
        assert (resolved, failed) == (0, 0)


class TestInlinePromptTimestamps:
    """The inline `mm pull --conflict-mode prompt` site shows timestamps + a
    recency verdict but offers NO (n)ewer: _apply_incoming_file already skips
    before prompting when local is newer (cli.py mtime gate), so remote is
    always newer-or-equal there and (n)ewer would just alias (r).
    """

    def test_shows_remote_modified_from_manifest_and_no_newer_option(
        self, tmp_path: Path, monkeypatch, capsys
    ) -> None:
        local = tmp_path / "user.md"
        local.write_bytes(b"local content")
        os.utime(local, (100.0, 100.0))
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "s")
        remote_mtime = datetime(2026, 6, 20, 12, 0, tzinfo=timezone.utc)
        choice, merged = pullflow._prompt_conflict_choice(
            "user.md", local, b"remote content", remote_mtime=remote_mtime
        )
        out = capsys.readouterr().out
        assert "modified" in out  # both sides render a modified line
        assert "2026-06-" in out  # remote modified came from the manifest dt
        assert "(n)ewer" not in out  # no shortcut at the inline site
        assert choice == "keep-both"  # 's' → keep-both

    def test_typed_n_inline_falls_to_keep_both_not_keep_remote(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        local = tmp_path / "user.md"
        local.write_bytes(b"local content")
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "n")
        choice, merged = pullflow._prompt_conflict_choice(
            "user.md",
            local,
            b"remote content",
            remote_mtime=datetime(2026, 6, 20, tzinfo=timezone.utc),
        )
        # No inline (n) branch → unrecognized → keep-both (skip), NOT keep-remote.
        assert choice == "keep-both"
        assert merged is None


class TestResolveMergeGuards:
    """Guards in the (m)erge branch of ``_resolve_interactive_loop``.

    These were covered only by ``tests/test_conflictlog.py``, which Track 16A
    deleted along with the CONFLICT-TELEMETRY collector it tested. The telemetry
    rows were incidental; the accounting and the binary-suppression guard they
    happened to assert on are not. Both gaps were mutation-verified during the
    /review pass: neutering either guard left the full suite green.
    """

    @staticmethod
    def _pair(tmp_path, canonical_bytes: bytes, sidecar_bytes: bytes):
        canonical = tmp_path / "user.md"
        canonical.write_bytes(canonical_bytes)
        conflict = tmp_path / "user.sync-conflict-20260421-143055-devA1234.md"
        conflict.write_bytes(sidecar_bytes)
        return canonical, conflict

    def test_merge_on_binary_pair_is_a_no_op(self, tmp_path, monkeypatch) -> None:
        """Typing (m) on binary content must not write lcs_merge's empty output.

        ``lcs_merge`` returns ``(b"", -1)`` for NUL-containing input, so
        ``merge_available`` is False and (m) is never offered. Without the
        ``if not merge_available`` guard, the typed 'm' would fall through and
        ``atomic_write_bytes(canonical, b"")`` would truncate the user's file --
        silent data loss on exactly the content type that cannot be recovered
        by re-merging.
        """
        canonical, conflict = self._pair(tmp_path, b"local\x00bytes", b"remote\x00bytes")
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "m")

        resolved, failed = resolveflow._resolve_interactive_loop([("s1", conflict, canonical)])

        assert (resolved, failed) == (0, 0)
        assert canonical.read_bytes() == b"local\x00bytes", "canonical must be untouched"
        assert conflict.exists(), "sidecar stays on disk for a later manual resolve"

    def test_merge_write_failure_counts_as_failed_not_resolved(self, tmp_path, monkeypatch) -> None:
        """A failed merge write increments ``failed``, so ``mm resolve`` exits 1.

        ``resolve``'s documented contract is a non-zero exit when any conflict
        was not actually resolved, so CI driving it can tell. Mis-attributing
        this to ``resolved`` would report success on a conflict still on disk.
        """
        canonical, conflict = self._pair(tmp_path, b"a\nb\n", b"a\nb\nc\n")
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "m")

        def boom(*_a, **_kw):
            raise OSError("disk full")

        monkeypatch.setattr("mind_meld.fsutil.atomic_write_bytes", boom)

        resolved, failed = resolveflow._resolve_interactive_loop([("s1", conflict, canonical)])

        assert (resolved, failed) == (0, 1)
        assert canonical.read_bytes() == b"a\nb\n", "canonical unchanged on write failure"
        assert conflict.exists()

    def test_merge_write_failure_advances_to_next_conflict(self, tmp_path, monkeypatch) -> None:
        """The failed first merge stays unresolved while the second one succeeds.

        The write-error ``continue`` must advance the outer conflict walk. Without
        it, the first failed merge would fall through to unlink its sidecar and be
        counted as resolved despite its canonical bytes never being written.
        """
        first_canonical = tmp_path / "first.md"
        first_canonical.write_bytes(b"a\nb\n")
        first_conflict = tmp_path / "first.sync-conflict-20260421-143055-devA1234.md"
        first_conflict.write_bytes(b"a\nb\nc\n")
        second_canonical = tmp_path / "second.md"
        second_canonical.write_bytes(b"one\ntwo\n")
        second_conflict = tmp_path / "second.sync-conflict-20260421-143055-devA1234.md"
        second_conflict.write_bytes(b"one\ntwo\nthree\n")

        prompts = 0

        def choose_merge(*_args, **_kwargs):
            nonlocal prompts
            prompts += 1
            return "m"

        monkeypatch.setattr(typer, "prompt", choose_merge)
        real_write = resolveflow.fsutil.atomic_write_bytes
        writes = 0

        def fail_first_write(*args, **kwargs):
            nonlocal writes
            writes += 1
            if writes == 1:
                raise OSError("disk full")
            return real_write(*args, **kwargs)

        monkeypatch.setattr(resolveflow.fsutil, "atomic_write_bytes", fail_first_write)

        resolved, failed = resolveflow._resolve_interactive_loop(
            [
                ("s1", first_conflict, first_canonical),
                ("s1", second_conflict, second_canonical),
            ]
        )

        assert prompts == 2
        assert writes == 2
        assert (resolved, failed) == (1, 1)
        assert first_canonical.read_bytes() == b"a\nb\n"
        assert first_conflict.exists()
        assert second_canonical.read_bytes() == b"one\ntwo\nthree\n"
        assert not second_conflict.exists()


class TestGcFilenameClock:
    """C2–C5: gc bar reads the filename, not st_mtime."""

    def _config(self, src: Path) -> dict:
        return {
            "sync": {
                "sources": [
                    {
                        "name": "s1",
                        "path": str(src),
                        "type": "generic",
                        "include_dirs": ["memory"],
                    }
                ]
            }
        }

    def test_day0_sidecar_with_old_peer_mtime_survives(self, tmp_path: Path) -> None:
        src = tmp_path / "src"
        memory = src / "memory"
        memory.mkdir(parents=True)
        pinned_now = datetime(2026, 9, 3, 12, 0, tzinfo=timezone.utc)
        fresh_ts = pinned_now.strftime("%Y%m%d-%H%M%S")
        sidecar = memory / f"notes.sync-conflict-{fresh_ts}-devA1234.md"
        sidecar.write_bytes(b"peer bytes")
        ancient = (pinned_now - timedelta(days=90)).timestamp()
        os.utime(sidecar, (ancient, ancient))
        outcome = _gc_old_conflict_files(
            self._config(src), dry_run=False, verbose=False, now=pinned_now
        )
        assert sidecar.exists()
        assert outcome.deleted == 0

    def test_unparseable_filename_not_reaped(self, tmp_path: Path) -> None:
        src = tmp_path / "src"
        memory = src / "memory"
        memory.mkdir(parents=True)
        # Digit-shaped but not a real date — is_conflict_filename True,
        # parse_conflict_created_at None.
        sidecar = memory / "notes.sync-conflict-20261345-999999-devA1234.md"
        sidecar.write_bytes(b"x")
        pinned_now = datetime(2026, 9, 3, 12, 0, tzinfo=timezone.utc)
        outcome = _gc_old_conflict_files(
            self._config(src), dry_run=False, verbose=False, now=pinned_now
        )
        assert sidecar.exists()
        assert outcome.deleted == 0
        assert outcome.kept == 1
        assert outcome.skipped == 0

    def test_live_conflict_not_reaped_at_day_30(self, tmp_path: Path) -> None:
        src = tmp_path / "src"
        memory = src / "memory"
        memory.mkdir(parents=True)
        pinned_now = datetime(2026, 9, 3, 12, 0, tzinfo=timezone.utc)
        old_ts = (pinned_now - timedelta(days=40)).strftime("%Y%m%d-%H%M%S")
        canonical = memory / "notes.md"
        canonical.write_bytes(b"local")
        sidecar = memory / f"notes.sync-conflict-{old_ts}-devA1234.md"
        sidecar.write_bytes(b"remote")
        outcome = _gc_old_conflict_files(
            self._config(src), dry_run=False, verbose=False, now=pinned_now
        )
        assert sidecar.exists()
        assert canonical.read_bytes() == b"local"
        assert outcome.deleted == 0

    def test_ancient_filename_on_live_conflict_does_not_reap(self, tmp_path: Path) -> None:
        """C5: a peer-chosen 1970 timestamp cannot drive the bar below the
        live-conflict floor."""
        src = tmp_path / "src"
        memory = src / "memory"
        memory.mkdir(parents=True)
        canonical = memory / "notes.md"
        canonical.write_bytes(b"local")
        sidecar = memory / "notes.sync-conflict-19700101-000000-deadbeef.md"
        sidecar.write_bytes(b"remote")
        outcome = _gc_old_conflict_files(self._config(src), dry_run=False, verbose=False)
        assert sidecar.exists()
        assert outcome.deleted == 0


class TestConflictsAgeColumns:
    def test_conflict_age_from_filename_peer_age_from_mtime(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        from mind_meld.config import save_config

        src = tmp_path / "src"
        memory = src / "memory"
        memory.mkdir(parents=True)
        (memory / "notes.md").write_bytes(b"local")
        sidecar = memory / "notes.sync-conflict-20260901-000000-devA1234.md"
        sidecar.write_bytes(b"remote")
        ancient = datetime(2026, 3, 1, tzinfo=timezone.utc).timestamp()
        os.utime(sidecar, (ancient, ancient))
        config_path = tmp_path / "config.toml"
        save_config(
            {
                "device": {"id": "dev", "name": "Dev"},
                "storage": {"path": str(tmp_path / "storage")},
                "sync": {
                    "max_file_size": 52_428_800,
                    "sources": [
                        {
                            "name": "s1",
                            "path": str(src),
                            "type": "generic",
                            "include_dirs": ["memory"],
                        }
                    ],
                },
                "crypto": {"argon2_memory_kb": 1024},
            },
            config_path,
        )
        monkeypatch.setattr("mind_meld.config.CONFIG_PATH", config_path)
        runner = CliRunner()
        result = runner.invoke(app, ["conflicts"])
        assert result.exit_code == 0, result.output
        # Rich wraps headers around box-drawing glyphs at pytest's width.
        words = "".join(ch if ch.isalnum() else " " for ch in result.output)
        flat = " ".join(words.split())
        assert "Conflict age" in flat
        assert "Peer edit" in flat
        from mind_meld.conflictdiff import format_age_delta

        now = datetime.now(timezone.utc)
        created = datetime(2026, 9, 1, tzinfo=timezone.utc)
        peer = datetime(2026, 3, 1, tzinfo=timezone.utc)
        assert format_age_delta((now - created).total_seconds()) in result.output
        assert format_age_delta((now - peer).total_seconds()) in result.output

    def test_unreadable_clocks_render_question_mark(self, tmp_path: Path, monkeypatch) -> None:
        from mind_meld.config import save_config

        src = tmp_path / "src"
        memory = src / "memory"
        memory.mkdir(parents=True)
        sidecar = memory / "notes.sync-conflict-20261345-999999-devA1234.md"
        sidecar.write_bytes(b"x")
        config_path = tmp_path / "config.toml"
        save_config(
            {
                "device": {"id": "dev", "name": "Dev"},
                "storage": {"path": str(tmp_path / "storage")},
                "sync": {
                    "max_file_size": 52_428_800,
                    "sources": [
                        {
                            "name": "s1",
                            "path": str(src),
                            "type": "generic",
                            "include_dirs": ["memory"],
                        }
                    ],
                },
                "crypto": {"argon2_memory_kb": 1024},
            },
            config_path,
        )
        monkeypatch.setattr("mind_meld.config.CONFIG_PATH", config_path)
        result = CliRunner().invoke(app, ["conflicts"])
        assert result.exit_code == 0, result.output
        assert "?" in result.output


class TestPostInversionLocalLeavesCanonical:
    def test_resolve_local_on_v1_sidecar_leaves_canonical(
        self, tmp_path: Path, monkeypatch
    ) -> None:
        canonical = tmp_path / "user.md"
        canonical.write_bytes(b"local content")
        conflict = tmp_path / "user.sync-conflict-20260903-151747-v1-devA1234.md"
        conflict.write_bytes(b"remote content")
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "l")
        _resolve_interactive_loop([("s1", conflict, canonical)])
        assert canonical.read_bytes() == b"local content"
        assert not conflict.exists()

    def test_mtime_restore_still_feeds_newer_side(self, tmp_path: Path) -> None:
        from mind_meld.conflictdiff import newer_side
        from mind_meld.conflictmtime import _stat_mtime_btime

        rel = "memory/user_role.md"
        local = tmp_path / rel
        local.parent.mkdir(parents=True)
        local.write_bytes(b"local content")
        _set_mtime(local, datetime(2026, 7, 1, 12, 0, tzinfo=timezone.utc))
        remote_mtime = datetime(2026, 8, 1, 12, 0, tzinfo=timezone.utc)
        info = _remote_info("remotehash", remote_mtime)
        outcome = pullflow._apply_incoming_file(
            local_path=local,
            rel_path=rel,
            plain_data=b"remote content",
            remote_info=info,
            remote_device_id="devA1234",
        )
        assert outcome == "conflicted"
        sidecars = list(local.parent.glob(f"*{CONFLICT_INFIX}*"))
        assert len(sidecars) == 1
        assert "v1" in sidecars[0].name
        remote_stat, _btime = _stat_mtime_btime(sidecars[0])
        local_stat, _ = _stat_mtime_btime(local)
        assert newer_side(local_stat, remote_stat) == "remote"
        assert remote_stat is not None
        assert abs(remote_stat - remote_mtime.timestamp()) < 2.0


# ── Track 48A: exact ownership, publish-then-cleanup, occupancy ─────────


class TestConflictOwnershipApply:
    """Wrong-owner sidecars must not be deleted or used as a dedup hit."""

    def _apply(
        self,
        local: Path,
        remote: bytes,
        device_id: str = "devA1234",
    ) -> str:
        info = _remote_info(
            hashlib.sha256(remote).hexdigest(),
            datetime(2026, 4, 21, 12, 0, tzinfo=timezone.utc),
        )
        return pullflow._apply_incoming_file(
            local_path=local,
            rel_path=local.name,
            plain_data=remote,
            remote_info=info,
            remote_device_id=device_id,
        )

    def test_wrong_owner_different_bytes_are_not_deleted(self, tmp_path: Path) -> None:
        notes = tmp_path / "notes.md"
        other = tmp_path / "notes.sync-conflict-log.md"
        _older_local(notes)
        other.write_bytes(b"canonical B")
        other_mtime = other.stat().st_mtime_ns
        other_sidecar = _v1_sidecar(other, "devA1234", b"peer bytes for B")
        other_sidecar_mtime = other_sidecar.stat().st_mtime_ns

        outcome = self._apply(notes, b"peer bytes for A")
        assert outcome == "conflicted"
        assert notes.read_bytes() == b"local content"
        assert other.read_bytes() == b"canonical B"
        assert other.stat().st_mtime_ns == other_mtime
        assert other_sidecar.exists()
        assert other_sidecar.read_bytes() == b"peer bytes for B"
        assert other_sidecar.stat().st_mtime_ns == other_sidecar_mtime
        owned = [
            p
            for p in tmp_path.iterdir()
            if p.is_file()
            and is_v1_conflict_filename(p.name)
            and _canonical_for_conflict(p) == notes
        ]
        assert len(owned) == 1
        assert owned[0].read_bytes() == b"peer bytes for A"

    def test_wrong_owner_identical_bytes_do_not_suppress_conflict(self, tmp_path: Path) -> None:
        notes = tmp_path / "notes.md"
        other = tmp_path / "notes.sync-conflict-log.md"
        _older_local(notes)
        other.write_bytes(b"canonical B")
        incoming = b"shared remote bytes"
        other_sidecar = _v1_sidecar(other, "devA1234", incoming)

        outcome = self._apply(notes, incoming)
        assert outcome == "conflicted"
        assert other_sidecar.exists()
        assert other_sidecar.read_bytes() == incoming
        owned = [
            p
            for p in tmp_path.iterdir()
            if p.is_file()
            and is_v1_conflict_filename(p.name)
            and _canonical_for_conflict(p) == notes
        ]
        assert len(owned) == 1
        assert owned[0].read_bytes() == incoming
        assert owned[0] != other_sidecar

    @pytest.mark.parametrize("name", ["notes[1].md", "notes*.md", "notes?.md"])
    def test_literal_metacharacters_own_their_sidecar(self, tmp_path: Path, name: str) -> None:
        canonical = tmp_path / name
        neighbor = tmp_path / "notes1.md"
        _older_local(canonical)
        _older_local(neighbor, b"neighbor local")
        own = _v1_sidecar(canonical, "devA1234", b"stale own")
        neighbor_sidecar = _v1_sidecar(neighbor, "devA1234", b"neighbor remote")
        neighbor_bytes = neighbor_sidecar.read_bytes()

        outcome = self._apply(canonical, b"fresh own")
        assert outcome == "conflicted"
        assert canonical.read_bytes() == b"local content"
        assert neighbor_sidecar.exists()
        assert neighbor_sidecar.read_bytes() == neighbor_bytes
        owned = [
            p
            for p in tmp_path.iterdir()
            if p.is_file()
            and is_v1_conflict_filename(p.name)
            and _canonical_for_conflict(p) == canonical
        ]
        assert len(owned) == 1
        assert owned[0].read_bytes() == b"fresh own"
        assert not own.exists() or owned[0] == own

    def test_empty_suffix_does_not_overmatch_extension(self, tmp_path: Path) -> None:
        todo = tmp_path / "TODO"
        todo_md = tmp_path / "TODO.md"
        _older_local(todo)
        _older_local(todo_md, b"todo md local")
        other_sidecar = _v1_sidecar(todo_md, "devA1234", b"todo md remote")

        outcome = self._apply(todo, b"todo remote")
        assert outcome == "conflicted"
        assert other_sidecar.exists()
        assert other_sidecar.read_bytes() == b"todo md remote"
        owned = [
            p
            for p in tmp_path.iterdir()
            if p.is_file()
            and is_v1_conflict_filename(p.name)
            and _canonical_for_conflict(p) == todo
        ]
        assert len(owned) == 1
        assert owned[0].read_bytes() == b"todo remote"

    def test_unprefixed_post_inversion_is_cleanup_eligible(self, tmp_path: Path) -> None:
        local = tmp_path / "doc.md"
        _older_local(local)
        unprefixed = local.parent / "doc.sync-conflict-20260421-120000-devA1234.md"
        unprefixed.write_bytes(b"peer R1")
        outcome = self._apply(local, b"peer R2")
        assert outcome == "conflicted"
        assert not unprefixed.exists()
        owned = [
            p
            for p in tmp_path.iterdir()
            if p.is_file()
            and is_v1_conflict_filename(p.name)
            and _canonical_for_conflict(p) == local
        ]
        assert len(owned) == 1
        assert owned[0].read_bytes() == b"peer R2"

    def test_empty_stem_conflict_sibling_does_not_abort_apply(self, tmp_path: Path) -> None:
        notes = tmp_path / "notes.md"
        _older_local(notes)
        empty_stem = tmp_path / ".sync-conflict-20260421-143055-v1-devA1234"
        empty_stem.write_bytes(b"not ours")
        outcome = self._apply(notes, b"peer A")
        assert outcome == "conflicted"
        assert empty_stem.exists()
        assert empty_stem.read_bytes() == b"not ours"
        owned = [
            p
            for p in tmp_path.iterdir()
            if p.is_file()
            and is_v1_conflict_filename(p.name)
            and _canonical_for_conflict(p) == notes
        ]
        assert len(owned) == 1
        assert owned[0].read_bytes() == b"peer A"


class TestConflictOwnershipDiscovery:
    def _config(self, src: Path, include_files: list[str]) -> dict:
        return {
            "sync": {
                "sources": [
                    {
                        "name": "gstack",
                        "path": str(src),
                        "type": "generic",
                        "include_dirs": [],
                        "include_files": include_files,
                    }
                ]
            }
        }

    def test_include_files_attributes_only_exact_owner(self, tmp_path: Path) -> None:
        src = tmp_path / "gstack"
        src.mkdir()
        notes = src / "notes.md"
        other = src / "notes.sync-conflict-log.md"
        notes.write_bytes(b"A")
        other.write_bytes(b"B")
        a_sidecar = _v1_sidecar(notes, "devA1234", b"A remote")
        b_sidecar = _v1_sidecar(other, "devA1234", b"B remote")

        only_a = _find_conflict_files(self._config(src, ["notes.md"]))
        assert [h[1] for h in only_a] == [a_sidecar]
        assert only_a[0][2] == notes

        both = _find_conflict_files(self._config(src, ["notes.md", "notes.sync-conflict-log.md"]))
        paths = {h[1] for h in both}
        assert paths == {a_sidecar, b_sidecar}
        by_path = {h[1]: h[2] for h in both}
        assert by_path[a_sidecar] == notes
        assert by_path[b_sidecar] == other

    def test_include_files_owned_stat_error_skips_without_abort(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        src = tmp_path / "gstack"
        src.mkdir()
        notes = src / "notes.md"
        other = src / "other.md"
        notes.write_bytes(b"A")
        other.write_bytes(b"B")
        owned = _v1_sidecar(notes, "devA1234", b"A remote")
        other_sidecar = _v1_sidecar(other, "devA1234", b"B remote")
        orig_is_file = Path.is_file

        def boom_owned(self: Path) -> bool:
            if self == owned:
                raise PermissionError("stat denied")
            return orig_is_file(self)

        monkeypatch.setattr(Path, "is_file", boom_owned)
        hits = _find_conflict_files(self._config(src, ["notes.md", "other.md"]))
        assert owned.exists()
        assert owned.read_bytes() == b"A remote"
        assert [h[1] for h in hits] == [other_sidecar]
        err = capsys.readouterr().err
        assert err.startswith("mm: warning: conflict sidecar unreadable (left in place): ")
        assert "\x1b" not in err

    @pytest.mark.parametrize("name", ["notes[1].md", "notes*.md", "notes?.md"])
    def test_include_files_literal_metacharacters_own_their_sidecar(
        self, tmp_path: Path, name: str
    ) -> None:
        src = tmp_path / "gstack"
        src.mkdir()
        canonical = src / name
        neighbor = src / "notes1.md"
        canonical.write_bytes(b"own")
        neighbor.write_bytes(b"neighbor")
        own = _v1_sidecar(canonical, "devA1234", b"own remote")
        neighbor_sidecar = _v1_sidecar(neighbor, "devA1234", b"neighbor remote")
        hits = _find_conflict_files(self._config(src, [name]))
        assert [h[1] for h in hits] == [own]
        assert hits[0][2] == canonical
        assert neighbor_sidecar.exists()

    def test_empty_stem_directory_does_not_abort_discovery(self, tmp_path: Path) -> None:
        src = tmp_path / "gstack"
        src.mkdir()
        notes = src / "notes.md"
        notes.write_bytes(b"A")
        poison = src / ".sync-conflict-20260421-143055-v1-devA1234"
        poison.mkdir()
        own = _v1_sidecar(notes, "devA1234", b"A remote")
        hits = _find_conflict_files(self._config(src, ["notes.md"]))
        assert [h[1] for h in hits] == [own]
        assert poison.is_dir()

    def test_recursive_stat_error_preserves_copy_and_continues_discovery(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        src = tmp_path / "gstack"
        memory = src / "memory"
        memory.mkdir(parents=True)
        notes = memory / "notes.md"
        other = memory / "other.md"
        notes.write_bytes(b"A local")
        other.write_bytes(b"B local")
        unreadable = _v1_sidecar(notes, "devA1234", b"A remote")
        readable = _v1_sidecar(other, "devA1234", b"B remote")
        prior_mtime = unreadable.stat().st_mtime_ns
        config = self._config(src, [])
        config["sync"]["sources"][0]["include_dirs"] = ["memory"]
        real_is_file = Path.is_file

        def fail_one_stat(path: Path) -> bool:
            if path == unreadable:
                raise PermissionError("stat denied \x1b[31mRED")
            return real_is_file(path)

        monkeypatch.setattr(Path, "is_file", fail_one_stat)
        hits = _find_conflict_files(config)

        assert hits == [("gstack", readable, other)]
        assert unreadable.read_bytes() == b"A remote"
        assert unreadable.stat().st_mtime_ns == prior_mtime
        captured = capsys.readouterr()
        assert captured.out == ""
        assert "mm: warning: conflict sidecar unreadable (left in place)" in captured.err
        assert str(unreadable) in captured.err
        assert "\x1b" not in captured.err
        assert "[31m" not in captured.err

        # The read-only command must retain the same discovery warning without
        # migrating or renaming any sidecar.
        names_before = sorted(p.name for p in memory.iterdir())

        def read_config(*, read_only):
            assert read_only is True
            return config

        monkeypatch.setattr(core, "_get_config", read_config)
        result = CliRunner().invoke(app, ["conflicts"])
        assert result.exit_code == 0, result.output
        assert result.stderr.startswith(
            "mm: warning: conflict sidecar unreadable (left in place): "
        )
        assert "\x1b" not in result.stderr
        assert sorted(p.name for p in memory.iterdir()) == names_before
        assert unreadable.read_bytes() == b"A remote"
        assert readable.read_bytes() == b"B remote"

    def test_ownerless_promote_refuses_without_mutation_and_continues_walk(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        ownerless = tmp_path / ".sync-conflict-20260421-143055-v1-devA1234"
        ownerless.write_bytes(b"only ownerless copy")
        prior_mtime = ownerless.stat().st_mtime_ns
        canonical = tmp_path / "notes.md"
        recoverable = _v1_sidecar(canonical, "devA1234", b"recoverable remote")
        hits = [("gstack", ownerless, None), ("gstack", recoverable, None)]
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "p")

        resolved, failed = _resolve_interactive_loop(hits)

        assert (resolved, failed) == (1, 1)
        assert ownerless.read_bytes() == b"only ownerless copy"
        assert ownerless.stat().st_mtime_ns == prior_mtime
        assert canonical.read_bytes() == b"recoverable remote"
        assert not recoverable.exists()
        captured = capsys.readouterr()
        assert (
            "Resolve: promoted notes.sync-conflict-20260421-120000-v1-devA1234.md -> notes.md."
            in captured.out
        )
        assert (
            "mm: error: promote failed: .sync-conflict-20260421-143055-v1-devA1234 "
            "\u2014 cannot reconstruct a canonical name for this sidecar"
        ) in captured.err
        assert "mm: error: Resolved 1 of 2; 1 failed.\nRun: mm resolve" in captured.err

    def test_ownerless_sidecar_is_discovered_without_self_canonical(self, tmp_path: Path) -> None:
        src = tmp_path / "gstack"
        (src / "memory").mkdir(parents=True)
        sidecar = src / "memory" / ".sync-conflict-20260421-143055-v1-devA1234"
        sidecar.write_bytes(b"only copy")
        config = {
            "sync": {
                "sources": [
                    {
                        "name": "s1",
                        "path": str(src),
                        "type": "generic",
                        "include_dirs": ["memory"],
                        "include_files": [],
                    }
                ]
            }
        }
        hits = _find_conflict_files(config)
        assert len(hits) == 1
        assert hits[0][1] == sidecar
        assert hits[0][2] is None

    @pytest.mark.parametrize(
        "conflict_name",
        [
            ".sync-conflict-20200101-000000-v1-devA1234",
            ".sync-conflict-20200101-000000-v1-devA1234.",
            "..sync-conflict-20200101-000000-v1-devA1234",
            "..sync-conflict-20200101-000000-v1-devA1234.",
            "...sync-conflict-20200101-000000-v1-devA1234",
        ],
    )
    def test_ownerless_sidecar_resolve_skip_and_gc_preserve_bytes(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, conflict_name: str
    ) -> None:
        src = tmp_path / "gstack"
        (src / "memory").mkdir(parents=True)
        sidecar = src / "memory" / conflict_name
        sidecar.write_bytes(b"only copy")
        config = {
            "sync": {
                "sources": [
                    {
                        "name": "s1",
                        "path": str(src),
                        "type": "generic",
                        "include_dirs": ["memory"],
                        "include_files": [],
                    }
                ]
            }
        }
        hits = _find_conflict_files(config)
        assert hits == [("s1", sidecar, None)]
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "s")
        resolved, failed = _resolve_interactive_loop(hits)
        assert (resolved, failed) == (0, 0)
        assert sidecar.exists()
        assert sidecar.read_bytes() == b"only copy"
        pinned_now = datetime(2026, 9, 3, 12, 0, tzinfo=timezone.utc)
        reaped = _gc_old_conflict_files(config, dry_run=False, verbose=False, now=pinned_now)
        assert reaped.deleted == 0
        assert sidecar.exists()
        assert sidecar.read_bytes() == b"only copy"

    def test_resolve_remote_only_touches_owned_canonical(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        src = tmp_path / "gstack"
        src.mkdir()
        notes = src / "notes.md"
        other = src / "notes.sync-conflict-log.md"
        notes.write_bytes(b"A local")
        other.write_bytes(b"B local")
        a_sidecar = _v1_sidecar(notes, "devA1234", b"A remote")
        b_sidecar = _v1_sidecar(other, "devA1234", b"B remote")
        hits = _find_conflict_files(self._config(src, ["notes.md"]))
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "r")
        resolved, failed = _resolve_interactive_loop(hits)
        assert (resolved, failed) == (1, 0)
        assert notes.read_bytes() == b"A remote"
        assert not a_sidecar.exists()
        assert other.read_bytes() == b"B local"
        assert b_sidecar.exists()
        assert b_sidecar.read_bytes() == b"B remote"


class TestConflictPublishThenCleanup:
    def test_cleanup_unlinks_only_after_new_bytes_exist(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from mind_meld import fsutil as fsutil_mod

        local = tmp_path / "doc.md"
        _older_local(local)
        old = _v1_sidecar(local, "devA1234", b"peer R1")
        occupied_base = local.with_name("doc.sync-conflict-20260421-143055-v1-devA1234.md")
        occupied_base.mkdir()
        frozen = datetime(2026, 4, 21, 14, 30, 55, tzinfo=timezone.utc)
        real_cf = pullflow.conflict_filename

        def frozen_cf(canonical: Path, device_id: str, now: datetime | None = None) -> Path:
            return real_cf(canonical, device_id, now=frozen)

        monkeypatch.setattr(pullflow, "conflict_filename", frozen_cf)
        events: list[str] = []
        real_write = fsutil_mod.atomic_write_bytes

        def spy_write(path: Path, data: bytes, **kw: object) -> None:
            events.append(f"write:{path.name}")
            assert old.exists()
            real_write(path, data, **kw)

        real_unlink = Path.unlink

        def spy_unlink(self: Path, missing_ok: bool = False) -> None:
            events.append(f"unlink:{self.name}")
            if self == old:
                owned = [
                    p
                    for p in tmp_path.iterdir()
                    if p.is_file()
                    and is_v1_conflict_filename(p.name)
                    and _canonical_for_conflict(p) == local
                    and p != old
                ]
                assert owned and owned[0].read_bytes() == b"peer R2"
            real_unlink(self, missing_ok=missing_ok)

        monkeypatch.setattr(fsutil_mod, "atomic_write_bytes", spy_write)
        monkeypatch.setattr(Path, "unlink", spy_unlink)
        info = _remote_info(
            hashlib.sha256(b"peer R2").hexdigest(),
            datetime(2026, 4, 21, 13, 0, tzinfo=timezone.utc),
        )
        outcome = pullflow._apply_incoming_file(
            local_path=local,
            rel_path="doc.md",
            plain_data=b"peer R2",
            remote_info=info,
            remote_device_id="devA1234",
        )
        assert outcome == "conflicted"
        assert events[0].startswith("write:")
        assert any(e == f"unlink:{old.name}" for e in events)
        owned = [
            p
            for p in tmp_path.iterdir()
            if p.is_file()
            and is_v1_conflict_filename(p.name)
            and _canonical_for_conflict(p) == local
        ]
        assert len(owned) == 1
        assert owned[0].read_bytes() == b"peer R2"
        assert occupied_base.is_dir()

    def test_cleanup_unlink_failure_keeps_both(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        local = tmp_path / "doc.md"
        _older_local(local)
        old = _v1_sidecar(local, "devA1234", b"peer R1")
        local_mtime = local.stat().st_mtime_ns
        real_unlink = Path.unlink

        def fail_old(self: Path, missing_ok: bool = False) -> None:
            if self == old:
                raise OSError("read-only")
            real_unlink(self, missing_ok=missing_ok)

        monkeypatch.setattr(Path, "unlink", fail_old)
        outcome = pullflow._apply_conflict(local, "doc.md", b"peer R2", "devA1234")
        assert outcome == "conflicted"
        assert local.read_bytes() == b"local content"
        assert local.stat().st_mtime_ns == local_mtime
        assert old.exists()
        assert old.read_bytes() == b"peer R1"
        owned = [
            p
            for p in tmp_path.iterdir()
            if p.is_file()
            and is_v1_conflict_filename(p.name)
            and _canonical_for_conflict(p) == local
        ]
        assert any(p.read_bytes() == b"peer R2" for p in owned)
        err = capsys.readouterr().err
        assert "replacement saved" in err
        assert "mm resolve" in err
        assert old.name in err

    def test_cleanup_failure_then_unchanged_retry_leaves_extras(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        local = tmp_path / "doc.md"
        _older_local(local)
        old = _v1_sidecar(local, "devA1234", b"peer R1")
        real_unlink = Path.unlink

        def fail_old(self: Path, missing_ok: bool = False) -> None:
            if self == old:
                raise OSError("read-only")
            real_unlink(self, missing_ok=missing_ok)

        monkeypatch.setattr(Path, "unlink", fail_old)
        first = pullflow._apply_conflict(local, "doc.md", b"peer R2", "devA1234")
        assert first == "conflicted"
        writes: list[Path] = []
        unlinks: list[Path] = []
        from mind_meld import fsutil as fsutil_mod

        real_write = fsutil_mod.atomic_write_bytes

        def spy_write(path: Path, data: bytes, **kw: object) -> None:
            writes.append(path)
            real_write(path, data, **kw)

        def spy_unlink(self: Path, missing_ok: bool = False) -> None:
            unlinks.append(self)
            real_unlink(self, missing_ok=missing_ok)

        monkeypatch.setattr(fsutil_mod, "atomic_write_bytes", spy_write)
        monkeypatch.setattr(Path, "unlink", spy_unlink)
        second = pullflow._apply_conflict(local, "doc.md", b"peer R2", "devA1234")
        assert second == "kept"
        assert writes == []
        assert unlinks == []
        assert old.exists()
        current = [
            p
            for p in tmp_path.iterdir()
            if p.is_file()
            and is_v1_conflict_filename(p.name)
            and _canonical_for_conflict(p) == local
            and p.read_bytes() == b"peer R2"
        ]
        assert len(current) == 1
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "s")
        hits = [("s1", p, local) for p in (old, current[0])]
        resolved, failed = _resolve_interactive_loop(hits)
        assert (resolved, failed) == (0, 0)
        assert old.exists() and current[0].exists()
        assert old.read_bytes() != current[0].read_bytes()


class TestConflictOwnerBeforeStat:
    def test_unrelated_owner_is_not_statted(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        notes = tmp_path / "notes.md"
        other = tmp_path / "notes.sync-conflict-log.md"
        _older_local(notes)
        other.write_bytes(b"B")
        other_sidecar = _v1_sidecar(other, "devA1234", b"B remote")
        probed: list[Path] = []
        orig_is_file = Path.is_file
        orig_read = Path.read_bytes

        def spy_is_file(self: Path) -> bool:
            if self == other_sidecar:
                probed.append(self)
            return orig_is_file(self)

        def spy_read(self: Path) -> bytes:
            if self == other_sidecar:
                probed.append(self)
            return orig_read(self)

        monkeypatch.setattr(Path, "is_file", spy_is_file)
        monkeypatch.setattr(Path, "read_bytes", spy_read)
        info = _remote_info(
            hashlib.sha256(b"A remote").hexdigest(),
            datetime(2026, 4, 21, 12, 0, tzinfo=timezone.utc),
        )
        outcome = pullflow._apply_incoming_file(
            local_path=notes,
            rel_path="notes.md",
            plain_data=b"A remote",
            remote_info=info,
            remote_device_id="devA1234",
        )
        assert outcome == "conflicted"
        assert probed == []
        assert other_sidecar.exists()

    def test_owned_stat_error_is_skipped_and_preserved_on_failed_publish(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from mind_meld import cli as cli_module

        local = tmp_path / "doc.md"
        _older_local(local)
        old = _v1_sidecar(local, "devA1234", b"peer R1")
        orig_is_file = Path.is_file

        def boom_owned(self: Path) -> bool:
            if self == old:
                raise PermissionError("stat denied")
            return orig_is_file(self)

        monkeypatch.setattr(Path, "is_file", boom_owned)
        monkeypatch.setattr(
            cli_module.fsutil,
            "atomic_write_bytes",
            lambda *a, **kw: (_ for _ in ()).throw(OSError("disk full")),
        )
        outcome = pullflow._apply_conflict(local, "doc.md", b"peer R2", "devA1234")
        assert outcome == "failed"
        assert old.exists()
        assert old.read_bytes() == b"peer R1"

    def test_discovery_does_not_stat_unrelated_owner(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        src = tmp_path / "gstack"
        src.mkdir()
        notes = src / "notes.md"
        other = src / "notes.sync-conflict-log.md"
        notes.write_bytes(b"A")
        other.write_bytes(b"B")
        other_sidecar = _v1_sidecar(other, "devA1234", b"B remote")
        _v1_sidecar(notes, "devA1234", b"A remote")
        probed: list[Path] = []
        orig_is_file = Path.is_file

        def spy_is_file(self: Path) -> bool:
            if self == other_sidecar:
                probed.append(self)
            return orig_is_file(self)

        monkeypatch.setattr(Path, "is_file", spy_is_file)
        config = {
            "sync": {
                "sources": [
                    {
                        "name": "gstack",
                        "path": str(src),
                        "type": "generic",
                        "include_dirs": [],
                        "include_files": ["notes.md"],
                    }
                ]
            }
        }
        hits = _find_conflict_files(config)
        assert probed == []
        assert [h[1] for h in hits][0].name.startswith("notes.sync-conflict-")
        assert all(_canonical_for_conflict(h[1]) == notes for h in hits)


class TestUnreadableCandidateNotCleaned:
    def test_successful_publish_retains_unreadable_old(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        local = tmp_path / "doc.md"
        _older_local(local)
        unreadable = _v1_sidecar(local, "devA1234", b"peer R1", ts="20260421-110000")
        readable = _v1_sidecar(local, "devA1234", b"peer R1b", ts="20260421-120000")
        orig_read = Path.read_bytes

        def selective_read(self: Path) -> bytes:
            if self == unreadable:
                raise PermissionError("read denied")
            return orig_read(self)

        monkeypatch.setattr(Path, "read_bytes", selective_read)
        outcome = pullflow._apply_conflict(local, "doc.md", b"peer R2", "devA1234")
        assert outcome == "conflicted"
        assert unreadable.exists()
        monkeypatch.setattr(Path, "read_bytes", orig_read)
        assert unreadable.read_bytes() == b"peer R1"
        assert not readable.exists()
        current = [
            p
            for p in tmp_path.iterdir()
            if p.is_file()
            and is_v1_conflict_filename(p.name)
            and _canonical_for_conflict(p) == local
            and p != unreadable
        ]
        assert len(current) == 1
        assert current[0].read_bytes() == b"peer R2"
        err = capsys.readouterr().err
        assert err.startswith("mm: warning: conflict sidecar unreadable (left in place): ")
        assert "\x1b" not in err

    def test_failed_publish_retains_unreadable_old(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from mind_meld import cli as cli_module

        local = tmp_path / "doc.md"
        _older_local(local)
        old = _v1_sidecar(local, "devA1234", b"peer R1")
        orig_read = Path.read_bytes

        def boom_read(self: Path) -> bytes:
            if self == old:
                raise PermissionError("read denied")
            return orig_read(self)

        monkeypatch.setattr(Path, "read_bytes", boom_read)
        monkeypatch.setattr(
            cli_module.fsutil,
            "atomic_write_bytes",
            lambda *a, **kw: (_ for _ in ()).throw(OSError("disk full")),
        )
        outcome = pullflow._apply_conflict(local, "doc.md", b"peer R2", "devA1234")
        assert outcome == "failed"
        monkeypatch.setattr(Path, "read_bytes", orig_read)
        assert old.exists()
        assert old.read_bytes() == b"peer R1"


# ── Track 91A: the apply path under the pull ledger ─────────────────────

PEER91 = "devA1234"
SRC91 = "notes"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _ledger_with(*rows: tuple[str, bytes], peer: str = PEER91) -> pullplan.Ledger:
    """A ledger that has synced each `(path, data)` from `peer`: its base and a held version."""
    ledger = pullplan.Ledger()
    for path, data in rows:
        ledger.settle(peer, SRC91, path, _sha(data))
    ledger.mark_committed()  # as if loaded from the database
    return ledger


def _apply91(
    tmp_path: Path,
    rel: str,
    remote: bytes,
    mtime: datetime,
    ledger: pullplan.Ledger | None,
    *,
    peer: str = PEER91,
    interactive: bool = False,
    pending: dict | None = None,
    **info_extra: object,
):
    """`_download_and_apply`'s per-file steps: begin, apply, then record the returned word."""
    local = tmp_path / rel
    info = {"sha256": _sha(remote), "size": len(remote), "mtime": mtime.isoformat()} | info_extra
    reporter = pullflow._ApplyReporter(
        device_name="Peer",
        src_name=SRC91,
        outcomes=pullflow._empty_outcomes(),
        pending_inline_bumps=pending,
        ledger=ledger,
        peer_id=peer,
    )
    reporter.begin(rel, local, local.resolve(), info["sha256"])
    outcome = pullflow._apply_incoming_file(
        local_path=local,
        rel_path=rel,
        plain_data=remote,
        remote_info=info,
        remote_device_id=peer,
        interactive_resolve=interactive,
        pending_inline_bumps=pending,
        resolved_local=local.resolve(),
        reporter=reporter,
    )
    reporter.record(outcome)
    return outcome, reporter


def _put(path: Path, data: bytes, when: datetime) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    _set_mtime(path, when)
    return path


LOCAL_T = datetime(2026, 4, 21, 10, 0, tzinfo=timezone.utc)
REMOTE_T = datetime(2026, 4, 21, 12, 0, tzinfo=timezone.utc)


class TestFastForward91A:
    @pytest.mark.parametrize("rel", ["notes.md", "projects/p/memory/MEMORY.md"])
    def test_writes_remote_without_union_and_restores_its_mtime(self, tmp_path, rel):
        local = _put(tmp_path / rel, b"- a\n- b\n", LOCAL_T)
        ledger = _ledger_with((rel, b"- a\n- b\n"))

        outcome, reporter = _apply91(tmp_path, rel, b"- a\n", REMOTE_T, ledger)

        assert outcome == "written"
        assert local.read_bytes() == b"- a\n"  # the deleted line stays deleted: no union
        assert mtime_from_path(local) == REMOTE_T
        assert list(tmp_path.rglob(f"*{CONFLICT_INFIX}*")) == []
        assert ledger.base(PEER91, SRC91, rel) == _sha(b"- a\n")
        assert ledger.newest_held(SRC91, rel) == _sha(b"- a\n")[:16]
        assert reporter.outcomes["written"] == [rel]

    def test_a_forward_edit_chain_applies_without_any_base_for_the_peer(self, tmp_path):
        # The peer's `from` names the version this machine holds: the handoff case.
        rel = "memory/MEMORY.md"
        local = _put(tmp_path / rel, b"- a\n- b\n", LOCAL_T)
        ledger = pullplan.Ledger()
        ledger.hold(SRC91, rel, _sha(b"- a\n- b\n"))  # held, but this peer has no base
        outcome, _ = _apply91(
            tmp_path,
            rel,
            b"- a\n",
            REMOTE_T,
            ledger,
            **{"from": [_sha(b"- a\n- b\n")[:16]]},
        )
        assert outcome == "written" and local.read_bytes() == b"- a\n"

    @pytest.mark.parametrize("rel", ["note.md", "events/log.jsonl"])
    def test_a_file_written_between_the_hash_and_the_replace_is_both_changed(
        self, tmp_path, monkeypatch, rel
    ):
        local = _put(tmp_path / rel, b'{"base":1}\n', LOCAL_T)
        ledger = _ledger_with((rel, b'{"base":1}\n'))
        real_verdict = pullflow._ledger_verdict

        def verdict_then_write(local_path, local_hash, remote_info, reporter):
            word = real_verdict(local_path, local_hash, remote_info, reporter)
            local.write_bytes(b'{"typed":1}\n')  # the owner saves while the pull decides
            return word

        monkeypatch.setattr(pullflow, "_ledger_verdict", verdict_then_write)

        outcome, _ = _apply91(tmp_path, rel, b'{"remote":1}\n', REMOTE_T, ledger)

        # Never overwritten: a conflict copy for a plain file, a union for a mergeable one.
        if rel.endswith(".jsonl"):
            assert outcome == "merged"
            assert set(local.read_bytes().split()) == {b'{"typed":1}', b'{"remote":1}'}
        else:
            assert outcome == "conflicted"
            assert local.read_bytes() == b'{"typed":1}\n'
            (copy,) = tmp_path.glob(f"*{CONFLICT_INFIX}*")
            assert copy.read_bytes() == b'{"remote":1}\n'

    @pytest.mark.parametrize("how", ["size", "mtime", "inode"])
    def test_every_part_of_the_lstat_fingerprint_is_checked(self, tmp_path, monkeypatch, how):
        rel = "note.md"
        local = _put(tmp_path / rel, b"base!\n", LOCAL_T)
        ledger = _ledger_with((rel, b"base!\n"))
        real_verdict = pullflow._ledger_verdict

        def change(local_path, local_hash, remote_info, reporter):
            word = real_verdict(local_path, local_hash, remote_info, reporter)
            if how == "size":
                local.write_bytes(b"base!! longer\n")
                _set_mtime(local, LOCAL_T)
            elif how == "mtime":
                local.write_bytes(b"typed\n")  # same length as "base!\n"
                _set_mtime(local, LOCAL_T + timedelta(seconds=7))
            else:
                replacement = tmp_path / "swap.tmp"
                replacement.write_bytes(b"typed\n")
                before = local.stat()
                os.utime(replacement, ns=(before.st_atime_ns, before.st_mtime_ns))
                os.replace(replacement, local)  # same size, same mtime, new inode
            return word

        monkeypatch.setattr(pullflow, "_ledger_verdict", change)
        outcome, _ = _apply91(tmp_path, rel, b"remote\n", REMOTE_T, ledger)
        assert outcome == "conflicted"
        assert local.read_bytes() != b"remote\n"

    def test_an_unreadable_local_file_is_a_read_failure_never_missing(self, tmp_path, capsys):
        if os.geteuid() == 0:
            pytest.skip("root can read anything")
        rel = "note.md"
        local = _put(tmp_path / rel, b"mine\n", LOCAL_T)
        ledger = _ledger_with((rel, b"mine\n"))
        local.chmod(0)
        try:
            outcome, reporter = _apply91(tmp_path, rel, b"remote\n", REMOTE_T, ledger)
        finally:
            local.chmod(0o600)
        assert outcome == "failed"
        assert local.read_bytes() == b"mine\n"
        assert reporter.outcomes["failed"] == [rel]
        assert not ledger.dirty  # a failed word never settles
        assert "read failed" in capsys.readouterr().err

    def test_the_prefilter_sends_an_unreadable_file_to_the_apply_path_not_to_write(self, tmp_path):
        if os.geteuid() == 0:
            pytest.skip("root can read anything")
        local = _put(tmp_path / "note.md", b"mine\n", LOCAL_T)
        ledger = _ledger_with(("note.md", b"mine\n"))
        reporter = pullflow._ApplyReporter(
            src_name=SRC91, outcomes=pullflow._empty_outcomes(), ledger=ledger, peer_id=PEER91
        )
        info = {"sha256": _sha(b"remote\n"), "size": 7, "mtime": REMOTE_T.isoformat()}
        local.chmod(0)
        try:
            queued = pullflow._classify_with_ledger(
                {"note.md": info}, tmp_path, SRC91, PEER91, {}, reporter
            )
        finally:
            local.chmod(0o600)
        assert list(queued) == ["note.md"]
        assert reporter.older == [] and not ledger.dirty

    @pytest.mark.parametrize(
        "bad", ["not a date", "", "2026-04-21T12:00:00", "2026-13-45T99:00:00Z"]
    )
    def test_an_unparseable_mtime_is_never_older(self, tmp_path, bad):
        rel = "note.md"
        newer_local = datetime(2030, 1, 1, tzinfo=timezone.utc)
        local = _put(tmp_path / rel, b"base\n", newer_local)
        ledger = _ledger_with((rel, b"base\n"))
        info = {"sha256": _sha(b"remote\n"), "size": 7, "mtime": bad}
        reporter = pullflow._ApplyReporter(
            src_name=SRC91, outcomes=pullflow._empty_outcomes(), ledger=ledger, peer_id=PEER91
        )
        reporter.begin(rel, local, local.resolve(), info["sha256"])
        outcome = pullflow._apply_incoming_file(
            local_path=local,
            rel_path=rel,
            plain_data=b"remote\n",
            remote_info=info,
            remote_device_id=PEER91,
            reporter=reporter,
        )
        assert outcome == "written" and local.read_bytes() == b"remote\n"
        assert reporter.older == []

    def test_an_unparseable_mtime_never_counts_as_not_newer_for_a_removed_file(self, tmp_path):
        # Row 1 holds a removed file only when the remote is provably not newer.
        ledger = _ledger_with(("note.md", b"remote\n"))
        reporter = pullflow._ApplyReporter(
            src_name=SRC91,
            outcomes=pullflow._empty_outcomes(),
            ledger=ledger,
            peer_id=PEER91,
            own=lambda src, rel: (True, True),
        )
        parseable = {"sha256": _sha(b"remote\n"), "size": 7, "mtime": REMOTE_T.isoformat()}
        broken = dict(parseable, mtime="garbage")
        # A parseable mtime older than the row's moment: held (not downloaded).
        old = dict(parseable, mtime=datetime(2020, 1, 1, tzinfo=timezone.utc).isoformat())
        queued = pullflow._classify_with_ledger(
            {"note.md": old}, tmp_path, SRC91, PEER91, {}, reporter
        )
        assert queued == {}
        queued = pullflow._classify_with_ledger(
            {"note.md": broken}, tmp_path, SRC91, PEER91, {}, reporter
        )
        assert list(queued) == ["note.md"]


class TestOlderHold91A:
    def _newer_local(self, tmp_path):
        rel = "note.md"
        local = _put(tmp_path / rel, b"base\n", datetime(2026, 4, 21, 18, 0, tzinfo=timezone.utc))
        return rel, local, _ledger_with((rel, b"base\n"))

    def test_records_the_path_writes_nothing_and_records_no_base(self, tmp_path):
        rel, local, ledger = self._newer_local(tmp_path)
        mtime_before = local.stat().st_mtime_ns

        outcome, reporter = _apply91(tmp_path, rel, b"restored\n", REMOTE_T, ledger)

        assert outcome == "unchanged"
        assert reporter.older == [rel]
        assert local.read_bytes() == b"base\n" and local.stat().st_mtime_ns == mtime_before
        assert list(tmp_path.glob(f"*{CONFLICT_INFIX}*")) == []
        assert ledger.base(PEER91, SRC91, rel) == _sha(b"base\n")  # unchanged
        assert not ledger.dirty  # nothing recorded for the held version
        assert _sha(b"restored\n")[:16] not in ledger.entries(SRC91, rel)

    def test_the_prefilter_holds_it_without_reading_a_blob(self, tmp_path):
        rel, _, ledger = self._newer_local(tmp_path)
        reporter = pullflow._ApplyReporter(
            src_name=SRC91, outcomes=pullflow._empty_outcomes(), ledger=ledger, peer_id=PEER91
        )
        info = {"sha256": _sha(b"restored\n"), "size": 9, "mtime": REMOTE_T.isoformat()}
        queued = pullflow._classify_with_ledger({rel: info}, tmp_path, SRC91, PEER91, {}, reporter)
        assert queued == {} and reporter.older == [rel]

    def test_touch_and_push_ends_the_hold_on_the_next_pull(self, tmp_path):
        # The owner of the held-back edit runs `touch` and pushes: same bytes, newer mtime.
        rel, local, ledger = self._newer_local(tmp_path)
        held, _ = _apply91(tmp_path, rel, b"restored\n", REMOTE_T, ledger)
        assert held == "unchanged" and local.read_bytes() == b"base\n"

        touched = datetime(2026, 4, 22, 9, 0, tzinfo=timezone.utc)
        outcome, reporter = _apply91(tmp_path, rel, b"restored\n", touched, ledger)

        assert outcome == "written" and local.read_bytes() == b"restored\n"
        assert reporter.older == []
        assert ledger.base(PEER91, SRC91, rel) == _sha(b"restored\n")


class TestSettleRules91A:
    """The remote version is settled after outcomes that agree with the peer, never otherwise."""

    def _base_and_kind(self, ledger, rel, remote):
        row = ledger.entries(SRC91, rel).get(_sha(remote)[:16])
        return ledger.base(PEER91, SRC91, rel), row.kind if row else None

    def test_written_records_base_and_holds(self, tmp_path):
        ledger = pullplan.Ledger()
        outcome, _ = _apply91(tmp_path, "new.md", b"remote\n", REMOTE_T, ledger)
        assert outcome == "written"
        assert self._base_and_kind(ledger, "new.md", b"remote\n") == (_sha(b"remote\n"), "held")

    def test_merged_records_base_and_holds_both_sides(self, tmp_path):
        rel = "memory/MEMORY.md"
        _put(tmp_path / rel, b"- mine\n", LOCAL_T)
        ledger = pullplan.Ledger()
        outcome, _ = _apply91(tmp_path, rel, b"- theirs\n", REMOTE_T, ledger)
        assert outcome == "merged"
        assert self._base_and_kind(ledger, rel, b"- theirs\n") == (_sha(b"- theirs\n"), "held")
        assert ledger.entries(SRC91, rel)[_sha(b"- mine\n")[:16]].kind == "held"

    def test_merged_via_lcs_records_base_and_holds_both_sides(self, tmp_path, monkeypatch):
        rel = "note.md"
        _put(tmp_path / rel, b"one\ntwo\nlocal\n", LOCAL_T)
        monkeypatch.setattr(
            pullflow, "_prompt_conflict_choice", lambda *a, **k: ("merge", b"one\ntwo\nboth\n")
        )
        ledger = pullplan.Ledger()
        outcome, _ = _apply91(
            tmp_path, rel, b"one\ntwo\nremote\n", REMOTE_T, ledger, interactive=True
        )
        assert outcome == "merged-via-lcs"
        assert self._base_and_kind(ledger, rel, b"one\ntwo\nremote\n") == (
            _sha(b"one\ntwo\nremote\n"),
            "held",
        )
        assert ledger.entries(SRC91, rel)[_sha(b"one\ntwo\nlocal\n")[:16]].kind == "held"

    def test_conflicted_records_base_and_only_sees_the_remote(self, tmp_path):
        rel = "note.md"
        _put(tmp_path / rel, b"mine\n", LOCAL_T)
        ledger = pullplan.Ledger()
        outcome, _ = _apply91(tmp_path, rel, b"theirs\n", REMOTE_T, ledger)
        assert outcome == "conflicted"
        assert self._base_and_kind(ledger, rel, b"theirs\n") == (_sha(b"theirs\n"), "seen")
        assert ledger.newest_held(SRC91, rel) is None

    def test_kept_records_base_and_only_sees_the_remote(self, tmp_path):
        rel = "note.md"
        _put(tmp_path / rel, b"mine\n", LOCAL_T)
        _v1_sidecar(tmp_path / rel, PEER91, b"theirs\n")
        ledger = pullplan.Ledger()
        outcome, _ = _apply91(tmp_path, rel, b"theirs\n", REMOTE_T, ledger)
        assert outcome == "kept"
        assert self._base_and_kind(ledger, rel, b"theirs\n") == (_sha(b"theirs\n"), "seen")

    def test_matched_records_base_and_holds(self, tmp_path):
        rel = "note.md"
        _put(tmp_path / rel, b"same\n", LOCAL_T)
        ledger = pullplan.Ledger()
        outcome, _ = _apply91(tmp_path, rel, b"same\n", REMOTE_T, ledger)
        assert outcome == "unchanged"
        assert self._base_and_kind(ledger, rel, b"same\n") == (_sha(b"same\n"), "held")

    def test_a_no_op_union_settles_as_agreement(self, tmp_path):
        rel = "memory/MEMORY.md"
        _put(tmp_path / rel, b"- a\n- b\n", LOCAL_T)
        ledger = pullplan.Ledger()
        outcome, _ = _apply91(tmp_path, rel, b"- a\n", REMOTE_T, ledger)
        assert outcome == "unchanged"  # local already covers the remote
        assert ledger.base(PEER91, SRC91, rel) == _sha(b"- a\n")

    def test_failed_never_settles(self, tmp_path, monkeypatch):
        from mind_meld import fsutil

        rel = "new.md"
        monkeypatch.setattr(
            fsutil, "atomic_write_bytes", lambda *a, **k: (_ for _ in ()).throw(OSError("full"))
        )
        ledger = pullplan.Ledger()
        outcome, reporter = _apply91(tmp_path, rel, b"remote\n", REMOTE_T, ledger)
        assert outcome == "failed" and reporter.outcomes["failed"] == [rel]
        assert not ledger.dirty and ledger.base(PEER91, SRC91, rel) is None

    def test_a_local_symlink_skip_never_settles(self, tmp_path):
        target = _put(tmp_path / "target.md", b"outside\n", LOCAL_T)
        (tmp_path / "note.md").symlink_to(target)
        ledger = pullplan.Ledger()
        outcome, _ = _apply91(tmp_path, "note.md", b"remote\n", REMOTE_T, ledger)
        assert outcome == "skipped" and not ledger.dirty
        assert target.read_bytes() == b"outside\n"

    def test_todays_local_newer_skip_never_settles(self, tmp_path):
        rel = "note.md"
        _put(tmp_path / rel, b"mine\n", datetime(2026, 4, 21, 18, 0, tzinfo=timezone.utc))
        ledger = pullplan.Ledger()  # no base: the fallback rule
        outcome, _ = _apply91(tmp_path, rel, b"theirs\n", REMOTE_T, ledger)
        assert outcome == "skipped" and not ledger.dirty

    def test_a_stale_version_never_settles(self, tmp_path):
        rel = "note.md"
        _put(tmp_path / rel, b"newest\n", LOCAL_T)
        ledger = pullplan.Ledger()
        ledger.hold(SRC91, rel, _sha(b"old\n"))
        ledger.hold(SRC91, rel, _sha(b"newest\n"))
        ledger.mark_committed()
        outcome, _ = _apply91(tmp_path, rel, b"old\n", REMOTE_T, ledger)
        assert outcome == "unchanged" and not ledger.dirty
        assert ledger.base(PEER91, SRC91, rel) is None

    @pytest.mark.parametrize("word", ["failed", "waiting", "skipped", "deleted"])
    def test_these_outcome_words_never_settle(self, tmp_path, word):
        ledger = pullplan.Ledger()
        reporter = pullflow._ApplyReporter(
            src_name=SRC91, outcomes=pullflow._empty_outcomes(), ledger=ledger, peer_id=PEER91
        )
        reporter.begin("note.md", tmp_path / "note.md", None, _sha(b"x"))
        reporter.record(word)
        assert not ledger.dirty

    def test_without_a_ledger_nothing_changes(self, tmp_path):
        rel = "note.md"
        _put(tmp_path / rel, b"mine\n", LOCAL_T)
        outcome, _ = _apply91(tmp_path, rel, b"theirs\n", REMOTE_T, None)
        assert outcome == "conflicted"

    def test_an_unreadable_ledger_runs_todays_rule_and_records_nothing(self, tmp_path):
        rel = "note.md"
        local = _put(tmp_path / rel, b"base\n", LOCAL_T)
        ledger = pullplan.Ledger(readable=False)
        outcome, _ = _apply91(tmp_path, rel, b"theirs\n", REMOTE_T, ledger)
        assert outcome == "conflicted" and local.read_bytes() == b"base\n"
        assert not ledger.dirty

    def test_inline_keep_local_is_deferred_until_the_pull_is_not_aborted(
        self, tmp_path, monkeypatch
    ):
        rel = "note.md"
        local = _put(tmp_path / rel, b"mine\n", LOCAL_T)
        monkeypatch.setattr(
            pullflow, "_prompt_conflict_choice", lambda *a, **k: ("keep-canonical", None)
        )
        ledger = pullplan.Ledger()
        pending: dict = {}
        outcome, _ = _apply91(
            tmp_path, rel, b"theirs\n", REMOTE_T, ledger, interactive=True, pending=pending
        )
        assert outcome == "skipped" and local.read_bytes() == b"mine\n"
        assert ledger.base(PEER91, SRC91, rel) is None and not ledger.dirty  # not yet
        assert ledger.deferred == [(PEER91, SRC91, rel, _sha(b"theirs\n"), ())]
        ledger.flush_deferred()  # the pull finished without an abort
        assert ledger.base(PEER91, SRC91, rel) == _sha(b"theirs\n")
        assert ledger.entries(SRC91, rel)[_sha(b"theirs\n")[:16]].kind == "seen"

    def test_an_abort_queues_nothing(self, tmp_path, monkeypatch):
        rel = "note.md"
        _put(tmp_path / rel, b"mine\n", LOCAL_T)
        monkeypatch.setattr(pullflow, "_prompt_conflict_choice", lambda *a, **k: ("abort", None))
        ledger = pullplan.Ledger()
        with pytest.raises(typer.Abort):
            _apply91(tmp_path, rel, b"theirs\n", REMOTE_T, ledger, interactive=True, pending={})
        assert ledger.deferred == [] and not ledger.dirty


class TestKeptOutcome91A:
    def test_a_second_pull_with_the_copy_already_holding_the_peers_bytes_counts_nothing(
        self, tmp_path, capsys
    ):
        rel = "note.md"
        local = _put(tmp_path / rel, b"mine\n", LOCAL_T)
        copy = _v1_sidecar(tmp_path / rel, PEER91, b"theirs\n")
        ledger = pullplan.Ledger()

        outcome, reporter = _apply91(tmp_path, rel, b"theirs\n", REMOTE_T, ledger, **{})

        assert outcome == "kept"
        assert reporter.outcomes["kept"] == [rel]
        assert reporter.outcomes["conflicted"] == [] and reporter.outcomes["written"] == []
        assert capsys.readouterr().err == ""  # no warning repeated
        assert local.read_bytes() == b"mine\n" and copy.read_bytes() == b"theirs\n"
        assert list(tmp_path.glob(f"*{CONFLICT_INFIX}*")) == [copy]  # no second sidecar
        # Still a conflict the owner can resolve.
        config = {
            "sync": {
                "sources": [
                    {"name": SRC91, "path": str(tmp_path), "type": "generic", "include_dirs": ["."]}
                ]
            }
        }
        assert [(n, p) for n, p, _ in _find_conflict_files(config)] == [(SRC91, copy)]

    def test_kept_is_unapplied_and_is_not_a_change_for_the_per_source_result(self):
        assert "kept" in pullflow._UNAPPLIED
        result = pullflow._PerSourceResult(
            src_name=SRC91,
            device_name="Peer",
            device_id=PEER91,
            outcomes=pullflow._empty_outcomes() | {"kept": ["a.md"]},
            bytes_transferred=0,
            touched_parents=set(),
        )
        assert result.had_changes is False
        result.older = ["b.md"]
        assert result.had_changes is True  # an older edit is news

    def test_kept_adds_to_no_total(self):
        result = pullflow.PullResult()
        assert result.total_applied == 0 and result.total_conflicted == 0

    def test_a_kept_conflict_voids_a_pending_inline_bump_like_the_conflict_it_replaced(
        self, tmp_path, monkeypatch
    ):
        # Track 12A: a keep-local decision is void once a copy of the same file exists
        # that the owner has not seen. The dedup return used to be "conflicted", which voided it.
        rel = "note.md"
        local = _put(tmp_path / rel, b"mine\n", LOCAL_T)
        _v1_sidecar(tmp_path / rel, "devB5678", b"theirs from B\n")
        pending: dict = {}
        choices = iter([("keep-canonical", None), ("keep-both", None)])
        monkeypatch.setattr(pullflow, "_prompt_conflict_choice", lambda *a, **k: next(choices))
        ledger = pullplan.Ledger()
        first, _ = _apply91(
            tmp_path, rel, b"theirs from A\n", REMOTE_T, ledger, interactive=True, pending=pending
        )
        assert first == "skipped" and local.resolve() in pending
        second, _ = _apply91(
            tmp_path,
            rel,
            b"theirs from B\n",
            REMOTE_T,
            ledger,
            peer="devB5678",
            interactive=True,
            pending=pending,
        )
        assert second == "kept"
        assert pending == {}


# ── Track 130B: shared output style for conflicts & resolve ─────────────


class TestSharedStyleResolveAndConflictsOutput:
    def test_resolve_outcomes_and_forced_terminal_preserve_brackets_without_ansi(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        import io

        from rich.console import Console

        buf = io.StringIO()
        err_buf = io.StringIO()
        monkeypatch.setattr(
            resolveflow,
            "console",
            Console(file=buf, force_terminal=True, color_system="standard", width=200),
        )
        monkeypatch.setattr(
            core,
            "console",
            Console(file=buf, force_terminal=True, color_system="standard", width=200),
        )
        monkeypatch.setattr(
            core,
            "stderr_console",
            Console(file=err_buf, force_terminal=True, color_system="standard", width=200),
        )

        # 1. canonical is None -> (p)romote
        orphan_p = tmp_path / "orphan[p].sync-conflict-20260421-143055-v1-devA1234.md"
        orphan_p.write_bytes(b"orphan p\n")
        # 2. canonical is None -> (d)elete
        orphan_d = tmp_path / "orphan[d].sync-conflict-20260421-143055-v1-devA1234.md"
        orphan_d.write_bytes(b"orphan d\n")
        # 3. leftover pre-v0.9.2 v0- copy -> warning only, never prompted or mutated
        leftover_canon = tmp_path / "pre[l].md"
        leftover_canon.write_bytes(b"remote\n")
        leftover_sidecar = tmp_path / "pre[l].sync-conflict-v0-20260101-100000-devA1234.md"
        leftover_sidecar.write_bytes(b"local\n")
        # 4. (l)ocal -> kept local; discarded remote
        post_l_canon = tmp_path / "post[l].md"
        post_l_canon.write_bytes(b"local\n")
        post_l_sidecar = tmp_path / "post[l].sync-conflict-20260421-143055-v1-devA1234.md"
        post_l_sidecar.write_bytes(b"remote\n")
        # 5. (r)emote -> kept remote; promoted
        post_r_canon = tmp_path / "post[r].md"
        post_r_canon.write_bytes(b"local\n")
        post_r_sidecar = tmp_path / "post[r].sync-conflict-20260421-143055-v1-devA1234.md"
        post_r_sidecar.write_bytes(b"remote\n")
        # 6. clean (m)erge
        clean_canon = tmp_path / "clean[m].md"
        clean_canon.write_bytes(b"line1\nline2\n")
        clean_sidecar = tmp_path / "clean[m].sync-conflict-20260421-143055-v1-devA1234.md"
        clean_sidecar.write_bytes(b"line1\nline2\nline3\n")
        # 7. marker (m)erge
        marker_canon = tmp_path / "marker[m].md"
        marker_canon.write_bytes(b"shared\nmine\n")
        marker_sidecar = tmp_path / "marker[m].sync-conflict-20260421-143055-v1-devA1234.md"
        marker_sidecar.write_bytes(b"shared\ntheirs\n")
        # 8. (p)romote with canonical present
        prom_canon = tmp_path / "prom[p].md"
        prom_canon.write_bytes(b"local\n")
        prom_sidecar = tmp_path / "prom[p].sync-conflict-20260421-143055-v1-devA1234.md"
        prom_sidecar.write_bytes(b"remote\n")

        hits = [
            ("s1", orphan_p, None),
            ("s1", orphan_d, None),
            ("s1", leftover_sidecar, leftover_canon),
            ("s1", post_l_sidecar, post_l_canon),
            ("s1", post_r_sidecar, post_r_canon),
            ("s1", clean_sidecar, clean_canon),
            ("s1", marker_sidecar, marker_canon),
            ("s1", prom_sidecar, prom_canon),
        ]
        answers = iter(["p", "d", "l", "r", "m", "m", "p"])
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: next(answers))

        resolved, failed = resolveflow._resolve_interactive_loop(hits)
        assert (resolved, failed) == (7, 0)
        assert leftover_sidecar.read_bytes() == b"local\n"
        assert leftover_canon.read_bytes() == b"remote\n"

        resolve_lines = [
            line for line in buf.getvalue().splitlines() if line.startswith("Resolve:")
        ]
        assert len(resolve_lines) == 8
        assert resolve_lines[0] == (
            "Resolve: promoted orphan[p].sync-conflict-20260421-143055-v1-devA1234.md "
            "-> orphan[p].md."
        )
        assert (
            resolve_lines[1]
            == "Resolve: deleted orphan[d].sync-conflict-20260421-143055-v1-devA1234.md."
        )
        assert resolve_lines[2] == (
            "Resolve: kept local; discarded remote "
            "post[l].sync-conflict-20260421-143055-v1-devA1234.md."
        )
        assert resolve_lines[3] == (
            "Resolve: kept remote; promoted "
            "post[r].sync-conflict-20260421-143055-v1-devA1234.md -> post[r].md."
        )
        assert resolve_lines[4] == "Resolve: merged clean[m].md (clean LCS merge)."
        assert (
            resolve_lines[5]
            == "Resolve: merged marker[m].md (contains 1 <<<<<<< region; resolve in editor)."
        )
        assert resolve_lines[6].startswith(
            "Resolve: promoted prom[p].sync-conflict-20260421-143055-v1-devA1234.md "
            "-> prom[p].from-devA1234-"
        )
        assert resolve_lines[6].endswith(".md.")
        assert resolve_lines[7] == "Resolve: resolved 7 of 7."
        for line in resolve_lines:
            assert "\x1b" not in line
        err_lines = err_buf.getvalue().splitlines()
        assert len(err_lines) == 1
        assert err_lines[0].startswith("mm: warning: ")
        assert leftover_sidecar.name in err_lines[0]
        assert leftover_canon.name in err_lines[0]

    def test_resolve_error_and_warning_lines_use_shared_stderr_helpers(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        # 1. canonical is None -> (p)romote OSError and (d)elete OSError
        orphan_p = tmp_path / "op.sync-conflict-20260421-143055-v1-devA1234.md"
        orphan_p.write_bytes(b"op\n")
        orphan_d = tmp_path / "od.sync-conflict-20260421-143055-v1-devA1234.md"
        orphan_d.write_bytes(b"od\n")
        # 2. (l)ocal unlink OSError and (r)emote rename OSError
        post_l_canon = tmp_path / "postl.md"
        post_l_canon.write_bytes(b"l\n")
        post_l_sc = tmp_path / "postl.sync-conflict-20260421-143055-v1-devA1234.md"
        post_l_sc.write_bytes(b"r\n")
        post_r_canon = tmp_path / "postr.md"
        post_r_canon.write_bytes(b"l\n")
        post_r_sc = tmp_path / "postr.sync-conflict-20260421-143055-v1-devA1234.md"
        post_r_sc.write_bytes(b"r\n")
        # 3. merge write failure
        m_canon = tmp_path / "mw.md"
        m_canon.write_bytes(b"a\nb\n")
        m_sc = tmp_path / "mw.sync-conflict-20260421-143055-v1-devA1234.md"
        m_sc.write_bytes(b"a\nb\nc\n")
        # 4. promote OSError when canonical exists
        pr_canon = tmp_path / "pr.md"
        pr_canon.write_bytes(b"a\n")
        pr_sc = tmp_path / "pr.sync-conflict-20260421-143055-v1-devA1234.md"
        pr_sc.write_bytes(b"b\n")

        monkeypatch.setattr(
            Path, "rename", lambda *a, **kw: (_ for _ in ()).throw(OSError("r-err"))
        )
        monkeypatch.setattr(
            Path, "unlink", lambda *a, **kw: (_ for _ in ()).throw(OSError("u-err"))
        )
        # The no-canonical (p)romote links without overwriting (os.link), so its
        # failure is injected there rather than through Path.rename.
        monkeypatch.setattr(os, "link", lambda *a, **kw: (_ for _ in ()).throw(OSError("l-err")))
        monkeypatch.setattr(
            resolveflow.fsutil,
            "atomic_write_bytes",
            lambda *a, **kw: (_ for _ in ()).throw(OSError("w-err")),
        )
        monkeypatch.setattr(
            resolveflow,
            "_promote_conflict_file",
            lambda *a, **kw: (_ for _ in ()).throw(OSError("p-err")),
        )
        answers = iter(["p", "d", "l", "r", "m", "p"])
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: next(answers))

        resolved, failed = resolveflow._resolve_interactive_loop(
            [
                ("s1", orphan_p, None),
                ("s1", orphan_d, None),
                ("s1", post_l_sc, post_l_canon),
                ("s1", post_r_sc, post_r_canon),
                ("s1", m_sc, m_canon),
                ("s1", pr_sc, pr_canon),
            ]
        )
        assert (resolved, failed) == (0, 6)
        err = capsys.readouterr().err
        expected_errors = [
            f"mm: error: promote failed: {orphan_p.name} \u2014 l-err",
            f"mm: error: delete failed: {orphan_d.name} \u2014 u-err",
            f"mm: error: delete failed: {post_l_sc.name} \u2014 u-err",
            f"mm: error: rename failed: {post_r_sc.name} \u2014 r-err",
            f"mm: error: merge write failed: {m_canon.name} \u2014 w-err",
            f"mm: error: promote failed: {pr_sc.name} \u2014 p-err",
            "mm: error: Resolved 0 of 6; 6 failed.\nRun: mm resolve",
        ]
        for expected in expected_errors:
            assert expected in err

    def test_resolve_read_failure_merge_unlink_warning_and_ledger_notice(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        # 1. Read failure
        r_canon = tmp_path / "readfail.md"
        r_canon.write_bytes(b"local\n")
        r_sc = tmp_path / "readfail.sync-conflict-20260421-143055-v1-devA1234.md"
        r_sc.write_bytes(b"remote\n")
        real_read = Path.read_bytes

        def fail_read(self: Path) -> bytes:
            if self == r_canon:
                raise OSError("permission denied")
            return real_read(self)

        with monkeypatch.context() as mp:
            mp.setattr(Path, "read_bytes", fail_read)
            resolved, failed = resolveflow._resolve_interactive_loop([("s1", r_sc, r_canon)])
        assert (resolved, failed) == (0, 1)
        err1 = capsys.readouterr().err
        assert f"mm: error: read failed: {r_sc.name} \u2014 permission denied" in err1
        assert "mm: error: Resolved 0 of 1; 1 failed.\nRun: mm resolve" in err1

        # 2. Merge sidecar unlink failure warning + ledger notice
        m_canon = tmp_path / "mwarn.md"
        m_canon.write_bytes(b"line1\nline2\n")
        m_sc = tmp_path / "mwarn.sync-conflict-20260421-143055-v1-devA1234.md"
        m_sc.write_bytes(b"line1\nline2\nline3\n")
        real_unlink = Path.unlink

        def fail_sidecar_unlink(self: Path, missing_ok: bool = False) -> None:
            if self == m_sc:
                raise OSError("busy sidecar")
            return real_unlink(self, missing_ok=missing_ok)

        with monkeypatch.context() as mp:
            mp.setattr(Path, "unlink", fail_sidecar_unlink)
            mp.setattr(typer, "prompt", lambda *a, **kw: "m")
            mp.setattr(
                core,
                "commit_ledger",
                lambda *_a, **_kw: OSError("corrupt pull-ledger.json"),
            )
            resolved, failed = resolveflow._resolve_interactive_loop(
                [("s1", m_sc, m_canon)],
                [{"device_id": "devA1234", "device_name": "Peer"}],
                {"s1": {"name": "s1", "path": str(tmp_path), "type": "generic"}},
            )
        assert (resolved, failed) == (1, 0)
        captured = capsys.readouterr()
        assert "Resolve: merged mwarn.md (clean LCS merge)." in captured.out
        assert "Resolve: resolved 1 of 1." in captured.out
        assert (
            f"mm: warning: merged result written; sidecar unlink failed: {m_sc.name} "
            "\u2014 busy sidecar"
        ) in captured.err
        assert (
            "mm: notice: resolution kept; settled base not recorded (unreadable); "
            "a later pull may conflict again. See"
        ) in captured.err

    def test_touched_source_files_contain_no_legacy_yellow_or_red_message_prefixes(self) -> None:
        src_dir = Path(__file__).resolve().parents[1] / "src" / "mind_meld"
        touched = (
            "pullflow.py",
            "resolveflow.py",
            "initflow.py",
            "devicesflow.py",
            "sourceflow.py",
        )
        for name in touched:
            source = (src_dir / name).read_text(encoding="utf-8")
            assert "[yellow]Warning:" not in source, name
            assert "[yellow]warning:" not in source, name
            for line in source.splitlines():
                if "[red]" in line:
                    assert name == "sourceflow.py" and '"[red]N[/red]"' in line, (name, line)


# ── Track 132D: settle resolved conflicts before reporting to stdout ─────

_RESOLVE_OUTPUT_ERRORS = [
    pytest.param(
        lambda: BrokenPipeError(errno.EPIPE, "Broken pipe"),
        id="epipe",
    ),
    pytest.param(
        lambda: OSError(errno.EIO, "Input/output error"),
        id="eio",
    ),
]


class TestResolveOutputFailureAfterMutation:
    @staticmethod
    def _install_outcome_print_failure(
        monkeypatch: pytest.MonkeyPatch, exc_factory: object
    ) -> None:
        def _fake_print(*args: object, **_kwargs: object) -> None:
            if args and isinstance(args[0], str) and args[0].startswith("Resolve: "):
                raise exc_factory()  # type: ignore[operator]

        monkeypatch.setattr(resolveflow.console, "print", _fake_print)

    @staticmethod
    def _devices_and_sources(tmp_path: Path) -> tuple[list[dict[str, str]], dict[str, dict]]:
        return (
            [{"device_id": "devA1234", "device_name": "Peer"}],
            {"s1": {"name": "s1", "path": str(tmp_path), "type": "generic"}},
        )

    @pytest.mark.parametrize("choice", ["l", "r"])
    @pytest.mark.parametrize("exc_factory", _RESOLVE_OUTPUT_ERRORS)
    def test_local_and_remote_choices_stay_counted_and_settled_after_output_oserror(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        choice: str,
        exc_factory: object,
    ) -> None:
        canonical = tmp_path / "note.md"
        sidecar = tmp_path / "note.sync-conflict-20260421-143055-v1-devA1234.md"
        canonical.write_bytes(b"local bytes\n")
        sidecar.write_bytes(b"remote bytes\n")

        self._install_outcome_print_failure(monkeypatch, exc_factory)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: choice)
        devices, sources_by_name = self._devices_and_sources(tmp_path)

        resolved, failed = resolveflow._resolve_interactive_loop(
            [("s1", sidecar, canonical)],
            devices=devices,
            sources_by_name=sources_by_name,
        )

        assert (resolved, failed) == (1, 0)
        assert not sidecar.exists()
        expected_bytes = b"local bytes\n" if choice == "l" else b"remote bytes\n"
        assert canonical.read_bytes() == expected_bytes
        assert "mm: error:" not in capsys.readouterr().err

        ledger, ledger_err = core.load_ledger(["devA1234"])
        assert ledger_err is None
        remote_sha = hashlib.sha256(b"remote bytes\n").hexdigest()
        assert ledger.base("devA1234", "s1", "note.md") == remote_sha

        canonical_sha = hashlib.sha256(canonical.read_bytes()).hexdigest()
        verdict = pullplan.decide(
            ledger,
            "devA1234",
            "s1",
            "note.md",
            pullplan.LocalFile(True, canonical_sha),
            remote_sha,
            None,
            [],
        )
        assert verdict in ("skip", "matched")
        assert verdict != "fallback"

    @pytest.mark.parametrize("choice", ["p", "d"])
    @pytest.mark.parametrize("exc_factory", _RESOLVE_OUTPUT_ERRORS)
    def test_orphan_promote_and_delete_stay_counted_without_settling(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        choice: str,
        exc_factory: object,
    ) -> None:
        sidecar = tmp_path / "orphan.sync-conflict-20260421-143055-v1-devA1234.md"
        sidecar.write_bytes(b"orphan bytes\n")
        target = tmp_path / "orphan.md"

        self._install_outcome_print_failure(monkeypatch, exc_factory)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: choice)
        devices, sources_by_name = self._devices_and_sources(tmp_path)

        resolved, failed = resolveflow._resolve_interactive_loop(
            [("s1", sidecar, None)],
            devices=devices,
            sources_by_name=sources_by_name,
        )

        assert (resolved, failed) == (1, 0)
        assert not sidecar.exists()
        if choice == "p":
            assert target.read_bytes() == b"orphan bytes\n"
        else:
            assert not target.exists()
        assert "mm: error:" not in capsys.readouterr().err

        ledger, ledger_err = core.load_ledger(["devA1234"])
        assert ledger_err is None
        assert ledger.base("devA1234", "s1", "orphan.md") is None

    @pytest.mark.parametrize("exc_factory", _RESOLVE_OUTPUT_ERRORS)
    def test_merge_and_canonical_promote_stay_counted_and_merge_settled(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        exc_factory: object,
    ) -> None:
        m_canon = tmp_path / "merge.md"
        m_canon.write_bytes(b"line1\nline2\n")
        m_sidecar = tmp_path / "merge.sync-conflict-20260421-143055-v1-devA1234.md"
        m_sidecar.write_bytes(b"line1\nline2\nline3\n")

        p_canon = tmp_path / "prom.md"
        p_canon.write_bytes(b"local\n")
        p_sidecar = tmp_path / "prom.sync-conflict-20260421-143055-v1-devA1234.md"
        p_sidecar.write_bytes(b"remote\n")

        self._install_outcome_print_failure(monkeypatch, exc_factory)
        answers = iter(["m", "p"])
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: next(answers))
        devices, sources_by_name = self._devices_and_sources(tmp_path)

        resolved, failed = resolveflow._resolve_interactive_loop(
            [("s1", m_sidecar, m_canon), ("s1", p_sidecar, p_canon)],
            devices=devices,
            sources_by_name=sources_by_name,
        )

        assert (resolved, failed) == (2, 0)
        assert not m_sidecar.exists()
        assert m_canon.read_bytes() == b"line1\nline2\nline3\n"
        assert not p_sidecar.exists()
        assert p_canon.read_bytes() == b"local\n"
        promoted = list(tmp_path.glob("prom.from-devA1234-*.md"))
        assert len(promoted) == 1
        assert promoted[0].read_bytes() == b"remote\n"
        assert "mm: error:" not in capsys.readouterr().err

        ledger, ledger_err = core.load_ledger(["devA1234"])
        assert ledger_err is None
        remote_sha = hashlib.sha256(b"line1\nline2\nline3\n").hexdigest()
        assert ledger.base("devA1234", "s1", "merge.md") == remote_sha
        assert ledger.base("devA1234", "s1", "prom.md") is None

    @pytest.mark.parametrize("choice", ["l", "r"])
    def test_system_exit_from_outcome_print_preserves_mutation_and_ledger_base(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        choice: str,
    ) -> None:
        canonical = tmp_path / "sysexit.md"
        canonical.write_bytes(b"local bytes\n")
        sidecar = tmp_path / "sysexit.sync-conflict-20260421-143055-v1-devA1234.md"
        sidecar.write_bytes(b"remote bytes\n")

        self._install_outcome_print_failure(monkeypatch, lambda: SystemExit(1))
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: choice)
        devices, sources_by_name = self._devices_and_sources(tmp_path)

        with pytest.raises(SystemExit) as exc_info:
            resolveflow._resolve_interactive_loop(
                [("s1", sidecar, canonical)],
                devices=devices,
                sources_by_name=sources_by_name,
            )

        assert exc_info.value.code == 1
        assert not sidecar.exists()
        expected_bytes = b"local bytes\n" if choice == "l" else b"remote bytes\n"
        assert canonical.read_bytes() == expected_bytes
        assert "failed" not in capsys.readouterr().err

        ledger, ledger_err = core.load_ledger(["devA1234"])
        assert ledger_err is None
        remote_sha = hashlib.sha256(b"remote bytes\n").hexdigest()
        assert ledger.base("devA1234", "s1", "sysexit.md") == remote_sha

    @pytest.mark.parametrize(
        ("choice", "expected_prefix"),
        [
            pytest.param("l", "delete failed:", id="post-l-unlink-fail"),
            pytest.param("r", "rename failed:", id="post-r-rename-fail"),
        ],
    )
    def test_genuine_disk_failure_stays_failed_with_output_fake_installed(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        choice: str,
        expected_prefix: str,
    ) -> None:
        canonical = tmp_path / "diskfail.md"
        canonical.write_bytes(b"local bytes\n")
        sidecar = tmp_path / "diskfail.sync-conflict-20260421-143055-v1-devA1234.md"
        sidecar.write_bytes(b"remote bytes\n")

        self._install_outcome_print_failure(
            monkeypatch, lambda: BrokenPipeError(errno.EPIPE, "Broken pipe")
        )
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: choice)
        if choice == "l":
            real_unlink = Path.unlink

            def _fail_unlink(self_path: Path, missing_ok: bool = False) -> None:
                if self_path == sidecar:
                    raise OSError(errno.EIO, "disk I/O error")
                real_unlink(self_path, missing_ok=missing_ok)

            monkeypatch.setattr(Path, "unlink", _fail_unlink)
        else:
            real_rename = Path.rename

            def _fail_rename(self_path: Path, target: Path) -> Path:
                if self_path == sidecar:
                    raise OSError(errno.EIO, "disk I/O error")
                return real_rename(self_path, target)

            monkeypatch.setattr(Path, "rename", _fail_rename)

        devices, sources_by_name = self._devices_and_sources(tmp_path)
        resolved, failed = resolveflow._resolve_interactive_loop(
            [("s1", sidecar, canonical)],
            devices=devices,
            sources_by_name=sources_by_name,
        )

        assert (resolved, failed) == (0, 1)
        err = capsys.readouterr().err
        assert f"mm: error: {expected_prefix} {sidecar.name}" in err
        assert sidecar.exists()
        assert canonical.read_bytes() == b"local bytes\n"

        ledger, ledger_err = core.load_ledger(["devA1234"])
        assert ledger_err is None
        assert ledger.base("devA1234", "s1", "diskfail.md") is None

    def test_output_failure_does_not_retry_mutation(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        canonical = tmp_path / "noretry.md"
        canonical.write_bytes(b"local bytes\n")
        sidecar = tmp_path / "noretry.sync-conflict-20260421-143055-v1-devA1234.md"
        sidecar.write_bytes(b"remote bytes\n")

        self._install_outcome_print_failure(
            monkeypatch, lambda: BrokenPipeError(errno.EPIPE, "Broken pipe")
        )
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "r")
        real_rename = Path.rename
        rename_calls = 0

        def _counting_rename(self_path: Path, target: Path) -> Path:
            nonlocal rename_calls
            if self_path == sidecar:
                rename_calls += 1
            return real_rename(self_path, target)

        monkeypatch.setattr(Path, "rename", _counting_rename)
        devices, sources_by_name = self._devices_and_sources(tmp_path)

        resolved, failed = resolveflow._resolve_interactive_loop(
            [("s1", sidecar, canonical)],
            devices=devices,
            sources_by_name=sources_by_name,
        )

        assert (resolved, failed) == (1, 0)
        assert rename_calls == 1


# ── Track 155A: re-check the conflict pair before mm resolve writes ──────


class TestResolveRecheckBeforeWrite155A:
    @staticmethod
    def _setup_pair(
        tmp_path: Path,
    ) -> tuple[Path, Path, bytes, bytes, list[dict[str, str]], dict[str, dict]]:
        canonical = tmp_path / "note.md"
        sidecar = tmp_path / "note.sync-conflict-20260421-143055-v1-devA1234.md"
        canonical_orig = b"a\nb\n"
        sidecar_orig = b"a\nb\nc\n"
        canonical.write_bytes(canonical_orig)
        sidecar.write_bytes(sidecar_orig)
        devices = [{"device_id": "devA1234", "device_name": "Peer"}]
        sources_by_name = {"s1": {"name": "s1", "path": str(tmp_path), "type": "generic"}}
        return canonical, sidecar, canonical_orig, sidecar_orig, devices, sources_by_name

    @pytest.mark.parametrize("choice", ["l", "r", "m"])
    @pytest.mark.parametrize("edited_side", ["canonical", "copy"])
    @pytest.mark.parametrize("edit_kind", ["write_different_len", "replace_same_len"])
    def test_edit_while_prompt_waits_stops_without_mutating_or_settling(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        choice: str,
        edited_side: str,
        edit_kind: str,
    ) -> None:
        canonical, sidecar, canonical_orig, sidecar_orig, devices, sources_by_name = (
            self._setup_pair(tmp_path)
        )
        target_path = canonical if edited_side == "canonical" else sidecar
        other_path = sidecar if edited_side == "canonical" else canonical
        target_orig = canonical_orig if edited_side == "canonical" else sidecar_orig
        other_orig = sidecar_orig if edited_side == "canonical" else canonical_orig

        if edit_kind == "write_different_len":
            edited_bytes = target_orig + b"edited while prompt waited\n"
        else:
            # Same byte length as target_orig, written via os.replace for a new inode.
            edited_bytes = b"X" + target_orig[1:]
            assert len(edited_bytes) == len(target_orig)

        def _prompt_after_edit(*_args: object, **_kwargs: object) -> str:
            if edit_kind == "write_different_len":
                target_path.write_bytes(edited_bytes)
            else:
                replacement = tmp_path / "replacement.tmp"
                replacement.write_bytes(edited_bytes)
                os.replace(replacement, target_path)
            return choice

        monkeypatch.setattr(typer, "prompt", _prompt_after_edit)

        resolved, failed = resolveflow._resolve_interactive_loop(
            [("s1", sidecar, canonical)],
            devices=devices,
            sources_by_name=sources_by_name,
        )

        assert (resolved, failed) == (0, 1)
        assert canonical.exists()
        assert sidecar.exists()
        assert target_path.read_bytes() == edited_bytes
        assert other_path.read_bytes() == other_orig

        err = capsys.readouterr().err
        assert target_path.name in err
        assert "changed while the prompt waited; both files left; run mm resolve again" in err

        ledger, ledger_err = core.load_ledger(["devA1234"])
        assert ledger_err is None
        assert ledger.base("devA1234", "s1", "note.md") is None

    @pytest.mark.parametrize("choice", ["l", "r", "m"])
    @pytest.mark.parametrize("removed_side", ["canonical", "copy"])
    def test_removal_while_prompt_waits_counts_as_changed_and_failed(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
        choice: str,
        removed_side: str,
    ) -> None:
        canonical, sidecar, canonical_orig, sidecar_orig, devices, sources_by_name = (
            self._setup_pair(tmp_path)
        )
        removed_path = canonical if removed_side == "canonical" else sidecar
        surviving_path = sidecar if removed_side == "canonical" else canonical
        surviving_orig = sidecar_orig if removed_side == "canonical" else canonical_orig

        def _prompt_after_unlink(*_args: object, **_kwargs: object) -> str:
            removed_path.unlink()
            return choice

        monkeypatch.setattr(typer, "prompt", _prompt_after_unlink)

        resolved, failed = resolveflow._resolve_interactive_loop(
            [("s1", sidecar, canonical)],
            devices=devices,
            sources_by_name=sources_by_name,
        )

        assert (resolved, failed) == (0, 1)
        assert not removed_path.exists()
        assert surviving_path.exists()
        assert surviving_path.read_bytes() == surviving_orig

        err = capsys.readouterr().err
        assert removed_path.name in err
        assert "changed while the prompt waited; both files left; run mm resolve again" in err

        ledger, ledger_err = core.load_ledger(["devA1234"])
        assert ledger_err is None
        assert ledger.base("devA1234", "s1", "note.md") is None


class TestLeftoverPreInversionCopies173A:
    """Criteria 3, 4, and 8: leftover v0- copies are warned on and left in place."""

    def _setup_cli_env(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        *,
        source_dirs: tuple[str, ...] = ("memory",),
    ):
        from typer.testing import CliRunner

        from mind_meld import cli, config

        src = tmp_path / "notes"
        memory = src / "memory"
        memory.mkdir(parents=True)
        if "alias" in source_dirs:
            (src / "alias").symlink_to(memory.name, target_is_directory=True)
        storage_dir = tmp_path / "storage"
        storage_dir.mkdir()
        cfg_path = tmp_path / "config.toml"
        sources = [
            {
                "name": f"notes-{index}",
                "path": str(src),
                "type": "generic",
                "include_dirs": [directory],
                "include_files": [],
            }
            for index, directory in enumerate(source_dirs)
        ]
        config.save_config(
            {
                "device": {"id": "devself1", "name": "Self"},
                "storage": {"path": str(storage_dir)},
                "sync": {
                    "max_file_size": 52_428_800,
                    "sources": sources,
                },
            },
            cfg_path,
        )
        monkeypatch.setattr("mind_meld.config.CONFIG_PATH", cfg_path)
        lock_path = tmp_path / "mm.lock"
        monkeypatch.setattr("mind_meld.config.LOCK_PATH", lock_path)
        monkeypatch.setattr("mind_meld.lockfile.LOCK_PATH", lock_path)
        return CliRunner(), cli.app, src / source_dirs[0]

    @pytest.mark.parametrize(
        "source_dirs", [("memory",), ("memory", "memory"), ("memory", "alias")]
    )
    def test_conflicts_and_resolve_cli_warn_on_leftovers_without_prompting(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, source_dirs: tuple[str, ...]
    ) -> None:
        runner, app, memory = self._setup_cli_env(tmp_path, monkeypatch, source_dirs=source_dirs)
        orig = memory / "role.md"
        orig.write_bytes(b"current bytes\n")
        v0_with_orig = memory / "role.sync-conflict-v0-20260420-120000-devA1234.md"
        v0_with_orig.write_bytes(b"old local edits\n")
        v0_missing_orig = memory / "gone.sync-conflict-v0-20260420-120001-devA1234.md"
        v0_missing_orig.write_bytes(b"orphan old local edits\n")

        monkeypatch.setattr(
            typer, "prompt", lambda *a, **kw: pytest.fail("must not prompt for leftover v0- copies")
        )

        # mm conflicts: one warning line per leftover, no table / no Run: mm resolve, exit 0.
        conflicts_res = runner.invoke(app, ["conflicts"])
        assert conflicts_res.exit_code == 0, (conflicts_res.stdout, conflicts_res.stderr)
        assert "Run: mm resolve" not in conflicts_res.stdout
        assert "Mode" not in conflicts_res.stdout
        err_lines = [line for line in conflicts_res.stderr.splitlines() if line]
        assert len(err_lines) == 2
        assert all(line.startswith("mm: warning: ") for line in err_lines)
        assert any(v0_with_orig.name in line and orig.name in line for line in err_lines)
        assert any(v0_missing_orig.name in line and "missing" in line for line in err_lines)

        # mm resolve: same warning lines, no prompt, no mutation, exit 0.
        resolve_res = runner.invoke(app, ["resolve"])
        assert resolve_res.exit_code == 0, (resolve_res.stdout, resolve_res.stderr)
        res_err_lines = [line for line in resolve_res.stderr.splitlines() if line]
        assert len(res_err_lines) == 2
        assert all(line.startswith("mm: warning: ") for line in res_err_lines)

        # mm resolve <path> targeting one leftover also warns and exits 0.
        single_res = runner.invoke(app, ["resolve", str(v0_with_orig)])
        assert single_res.exit_code == 0, (single_res.stdout, single_res.stderr)
        single_err = [line for line in single_res.stderr.splitlines() if line]
        assert len(single_err) == 1
        assert single_err[0].startswith("mm: warning: ")
        assert v0_with_orig.name in single_err[0]

        # Neither leftover nor original was renamed, deleted, or modified.
        assert orig.read_bytes() == b"current bytes\n"
        assert v0_with_orig.read_bytes() == b"old local edits\n"
        assert v0_missing_orig.read_bytes() == b"orphan old local edits\n"

    @pytest.mark.parametrize("command", ["conflicts", "resolve"])
    def test_leftover_warning_preserves_edits_when_original_links_to_copy(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, command: str
    ) -> None:
        runner, app, memory = self._setup_cli_env(tmp_path, monkeypatch)
        copy = memory / "role.sync-conflict-v0-20260420-120000-devA1234.md"
        copy.write_bytes(b"old local edits\n")
        original = memory / "role.md"
        original.symlink_to(copy.name)
        monkeypatch.setattr(
            typer, "prompt", lambda *a, **kw: pytest.fail("must not prompt for leftover v0- copies")
        )

        result = runner.invoke(app, [command])

        assert result.exit_code == 0, result.output
        warning = result.stderr.splitlines()
        assert len(warning) == 1
        assert "separate regular file" in warning[0]
        assert "replace the link with a regular file" in warning[0]
        assert original.readlink() == Path(copy.name)
        assert copy.read_bytes() == b"old local edits\n"

    @pytest.mark.parametrize("source_dir", ["memory", "alias"])
    def test_resolve_targets_a_leftover_symlink_by_its_listed_name(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, source_dir: str
    ) -> None:
        runner, app, memory = self._setup_cli_env(tmp_path, monkeypatch, source_dirs=(source_dir,))
        target = memory / "saved-edits.md"
        target.write_bytes(b"saved edits\n")
        copy = memory / "gone.sync-conflict-v0-20260420-120000-devA1234.md"
        copy.symlink_to(target.name)
        monkeypatch.setattr(
            typer, "prompt", lambda *a, **kw: pytest.fail("must not prompt for leftover v0- copies")
        )

        result = runner.invoke(app, ["resolve", str(copy)])

        assert result.exit_code == 0, result.output
        warning = result.stderr.splitlines()
        assert len(warning) == 1
        assert warning[0].startswith("mm: warning: ")
        assert copy.name in warning[0]
        assert copy.readlink() == Path(target.name)
        assert target.read_bytes() == b"saved edits\n"

    def test_unlisted_leftover_symlink_does_not_select_an_ordinary_conflict(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        runner, app, memory = self._setup_cli_env(tmp_path, monkeypatch)
        original = memory / "role.md"
        original.write_bytes(b"current local bytes\n")
        copy = memory / "role.sync-conflict-20260420-120000-v1-devA1234.md"
        copy.write_bytes(b"ordinary peer copy\n")
        unlisted = tmp_path / "role.sync-conflict-v0-20260420-120000-devA1234.md"
        unlisted.symlink_to(copy)
        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "s")

        result = runner.invoke(app, ["resolve", str(unlisted)])

        assert result.exit_code == 1, result.output
        assert "No conflict file matching" in result.stderr
        assert "Conflict in" not in result.stdout
        assert original.read_bytes() == b"current local bytes\n"
        assert copy.read_bytes() == b"ordinary peer copy\n"
        assert unlisted.readlink() == copy

    @pytest.mark.parametrize("link_kind", ["hardlink", "symlink"])
    def test_distinct_leftover_names_warn_even_when_they_share_file_bytes(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, link_kind: str
    ) -> None:
        runner, app, memory = self._setup_cli_env(tmp_path, monkeypatch)
        first = memory / "first.sync-conflict-v0-20260420-120000-devA1234.md"
        second = memory / "second.sync-conflict-v0-20260420-120000-devA1234.md"
        first.write_bytes(b"old local edits\n")
        if link_kind == "hardlink":
            second.hardlink_to(first)
        else:
            second.symlink_to(first.name)
        monkeypatch.setattr(
            typer, "prompt", lambda *a, **kw: pytest.fail("must not prompt for leftover v0- copies")
        )

        for command in ("conflicts", "resolve"):
            result = runner.invoke(app, [command])
            assert result.exit_code == 0, result.output
            warnings = result.stderr.splitlines()
            assert len(warnings) == 2
            for copy in (first, second):
                assert sum(copy.name in line for line in warnings) == 1

        for copy in (first, second):
            result = runner.invoke(app, ["resolve", str(copy)])
            assert result.exit_code == 0, result.output
            warning = result.stderr.splitlines()
            assert len(warning) == 1 and copy.name in warning[0]
            assert copy.read_bytes() == b"old local edits\n"
        assert first.samefile(second)

    def test_rerun_after_failed_promote_never_shows_pre_inversion_labels_for_v0_copy(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Criterion 4 (wi-ac59dd): a leftover v0- copy alongside a canonical file
        created by another writer emits only the leftover warning, never prompts,
        never renders pre-inversion labels or preface, and mutates neither file."""
        canonical = tmp_path / "report.md"
        canonical.write_bytes(b"created by another writer\n")
        v0_copy = tmp_path / "report.sync-conflict-v0-20260420-120000-devA1234.md"
        v0_copy.write_bytes(b"old local edits\n")

        monkeypatch.setattr(
            typer, "prompt", lambda *a, **kw: pytest.fail("must not prompt for leftover v0- copy")
        )
        resolved, failed = resolveflow._resolve_interactive_loop([("s1", v0_copy, canonical)])
        assert (resolved, failed) == (0, 0)
        captured = capsys.readouterr()
        assert "remote (" not in captured.out
        assert "local  (" not in captured.out
        assert "pre-v0.9.2 conflict file holds your LOCAL edits" not in captured.out
        assert captured.err.startswith("mm: warning: ")
        assert v0_copy.name in captured.err
        assert canonical.read_bytes() == b"created by another writer\n"
        assert v0_copy.read_bytes() == b"old local edits\n"

    def test_rerun_after_failed_v1_promote_labels_new_canonical_local_and_copy_remote(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Criterion 4 counterpart: after a failed no-base promote of a -v1- copy
        because another writer created the canonical file, a rerun labels the new
        canonical file `local` and the copy `remote`."""
        canonical = tmp_path / "report.md"
        v1_copy = tmp_path / "report.sync-conflict-20260421-143055-v1-devA1234.md"
        v1_copy.write_bytes(b"peer version\n")

        def prompt_then_race(*_a, **_kw) -> str:
            canonical.write_bytes(b"created by another writer\n")
            return "p"

        monkeypatch.setattr(typer, "prompt", prompt_then_race)
        resolved, failed = resolveflow._resolve_interactive_loop([("s1", v1_copy, None)])
        assert (resolved, failed) == (0, 1)
        capsys.readouterr()

        monkeypatch.setattr(typer, "prompt", lambda *a, **kw: "s")
        resolved2, failed2 = resolveflow._resolve_interactive_loop([("s1", v1_copy, canonical)])
        assert (resolved2, failed2) == (0, 0)
        out = capsys.readouterr().out
        assert f"local  ({canonical.name})" in out
        assert f"remote ({v1_copy.name})" in out


class TestAgyBrainConflictDiscovery174A:
    def test_synced_scan_dirs_lists_real_conversation_folders_only(self, tmp_path: Path) -> None:
        brain = tmp_path / "brain"
        conv_a = brain / "conv-a"
        (conv_a / ".system_generated").mkdir(parents=True)
        conv_b = brain / "conv-b"
        conv_b.mkdir()
        (brain / "stray.md").write_text("stray")

        outside = tmp_path / "outside-conv"
        outside.mkdir()
        (brain / "linked-conv").symlink_to(outside, target_is_directory=True)

        src_cfg = {"name": "agy-brain", "type": "agy-brain", "path": str(brain)}
        dirs = resolveflow._synced_scan_dirs(src_cfg, brain.resolve())
        assert dirs == [conv_a.resolve(), conv_b.resolve()]

    def test_find_conflict_files_uses_depth_zero_glob_and_never_calls_rglob(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        brain = tmp_path / "brain"
        conv = brain / "conv-1"
        sub = conv / ".system_generated"
        sub.mkdir(parents=True)

        canonical = conv / "spec-draft.md"
        canonical.write_text("local")
        sidecar = conv / "spec-draft.sync-conflict-20261204-120000-devA1234.md"
        sidecar.write_text("remote")
        nested_sidecar = sub / "step.sync-conflict-20261204-120000-devA1234.md"
        nested_sidecar.write_text("nested")

        src_cfg = {"name": "agy-brain", "type": "agy-brain", "path": str(brain)}
        monkeypatch.setattr(resolveflow, "_conflict_sources", lambda _cfg: [src_cfg])

        def forbid_rglob(self, *_args, **_kwargs):
            raise AssertionError("Path.rglob must never be called for agy-brain")

        monkeypatch.setattr(Path, "rglob", forbid_rglob)

        hits = resolveflow._find_conflict_files({"sync": {}})
        assert len(hits) == 1
        src_name, hit_sidecar, hit_canonical = hits[0]
        assert src_name == "agy-brain"
        assert hit_sidecar.resolve() == sidecar.resolve()
        assert hit_canonical is not None and hit_canonical.resolve() == canonical.resolve()

    def test_promote_target_will_sync_allows_direct_doc_and_rejects_nested(
        self, tmp_path: Path
    ) -> None:
        brain = tmp_path / "brain"
        conv = brain / "conv-1"
        (conv / ".system_generated").mkdir(parents=True)
        src_cfg = {"name": "agy-brain", "type": "agy-brain", "path": str(brain)}

        direct = conv / "spec-draft.from-devA1234-20261204-120000.md"
        nested = conv / ".system_generated" / "spec-draft.from-devA1234-20261204-120000.md"
        assert resolveflow._promote_target_will_sync(src_cfg, direct) is True
        assert resolveflow._promote_target_will_sync(src_cfg, nested) is False
        (conv / ".git").mkdir()
        (conv / ".git" / "HEAD").write_text("ref: refs/heads/main\n")
        assert resolveflow._promote_target_will_sync(src_cfg, direct) is False
