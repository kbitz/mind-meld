"""Tests for the additive sync model: tombstones, conflict resolution, guarded deletion.

These tests cover the behavioral rules of the additive model:
- Pull deletes a local file only when a peer's tombstone carries the hash of exactly the
  bytes it holds and this machine last synced them from that peer (Track 91A); a record
  with no hash, or a file with no recorded base, never deletes (the pull-side cases live
  in test_projectid.py and test_integration.py)
- Tombstones propagate intentional deletes with 30-day expiry and record the sha256 of the
  version that was deleted
- Conflict manifest copies are merged additively
- Auto GC runs on interactive push only
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from mind_meld import core
from mind_meld.crypto import encrypt
from mind_meld.manifest import (
    TOMBSTONE_TTL_DAYS,
    collect_tombstones,
    diff_files,
    generate_tombstones,
    is_tombstoned,
    normalize_manifest,
    serialize_manifest,
)
from mind_meld.storage.local import LocalBackend

PASSPHRASE = "test-passphrase"
MEMORY_KB = 1024


# ── Tombstone tests ──────────────────────────────────────────────────


class TestGenerateTombstones:
    def test_new_tombstone_for_deleted_file(self):
        """File in remote but not local → tombstone generated."""
        local = {
            "sources": {"claude": {"files": {"a.md": {"sha256": "aaa"}}}},
            "tombstones": {},
        }
        remote = {
            "sources": {
                "claude": {
                    "files": {
                        "a.md": {"sha256": "aaa"},
                        "b.md": {"sha256": "bbb"},
                    }
                }
            },
            "tombstones": {},
        }
        tombstones = generate_tombstones(local, remote, "dev1")
        assert "claude:b.md" in tombstones
        assert tombstones["claude:b.md"]["device_id"] == "dev1"

    def test_no_tombstone_when_file_still_exists(self):
        """File in both local and remote → no tombstone."""
        local = {
            "sources": {"claude": {"files": {"a.md": {"sha256": "aaa"}}}},
            "tombstones": {},
        }
        remote = {
            "sources": {"claude": {"files": {"a.md": {"sha256": "aaa"}}}},
            "tombstones": {},
        }
        tombstones = generate_tombstones(local, remote, "dev1")
        assert "claude:a.md" not in tombstones

    def test_carry_forward_non_expired(self):
        """Non-expired tombstones from remote carry forward."""
        recent = (datetime.now(timezone.utc) - timedelta(days=5)).isoformat()
        local = {
            "sources": {"claude": {"files": {}}},
            "tombstones": {},
        }
        remote = {
            "sources": {"claude": {"files": {}}},
            "tombstones": {"claude:old.md": {"deleted_at": recent, "device_id": "dev2"}},
        }
        tombstones = generate_tombstones(local, remote, "dev1")
        assert "claude:old.md" in tombstones

    def test_expired_tombstone_dropped(self):
        """Tombstones older than TTL are dropped."""
        expired = (datetime.now(timezone.utc) - timedelta(days=TOMBSTONE_TTL_DAYS + 1)).isoformat()
        local = {
            "sources": {"claude": {"files": {}}},
            "tombstones": {},
        }
        remote = {
            "sources": {"claude": {"files": {}}},
            "tombstones": {"claude:old.md": {"deleted_at": expired, "device_id": "dev2"}},
        }
        tombstones = generate_tombstones(local, remote, "dev1")
        assert "claude:old.md" not in tombstones

    def test_per_source_tombstones(self):
        """Tombstones are source-scoped, don't cross sources."""
        local = {
            "sources": {
                "claude": {"files": {"a.md": {"sha256": "aaa"}}},
                "gstack": {"files": {}},  # gstack has no files
            },
            "tombstones": {},
        }
        remote = {
            "sources": {
                "claude": {"files": {"a.md": {"sha256": "aaa"}}},
                "gstack": {"files": {"g.md": {"sha256": "ggg"}}},
            },
            "tombstones": {},
        }
        tombstones = generate_tombstones(local, remote, "dev1")
        assert "gstack:g.md" in tombstones
        assert "claude:g.md" not in tombstones  # no cross-source leak

    def test_no_remote_manifest(self):
        """No remote manifest → no tombstones (first push)."""
        local = {
            "sources": {"claude": {"files": {"a.md": {"sha256": "aaa"}}}},
            "tombstones": {},
        }
        tombstones = generate_tombstones(local, None, "dev1")
        assert tombstones == {}

    def test_tombstone_carries_the_sha256_of_the_deleted_version(self):
        sha = "ab" * 32
        local = {"sources": {"claude": {"files": {}}}, "tombstones": {}}
        remote = {
            "sources": {"claude": {"files": {"b.md": {"sha256": sha}}}},
            "tombstones": {},
        }
        record = generate_tombstones(local, remote, "dev1")["claude:b.md"]
        assert record["sha256"] == sha
        assert set(record) == {"deleted_at", "device_id", "sha256"}

    @pytest.mark.parametrize(
        "bad",
        ["aaa", "AB" * 32, "ab" * 31, "ab" * 33, "g" * 64, "", None, 7, ["ab" * 32]],
        ids=[
            "short",
            "uppercase",
            "63-hex",
            "65-hex",
            "not-hex",
            "empty",
            "none",
            "int",
            "list",
        ],
    )
    def test_tombstone_omits_a_hash_that_is_not_a_64_char_lowercase_hex_string(self, bad):
        local = {"sources": {"claude": {"files": {}}}, "tombstones": {}}
        remote = {
            "sources": {"claude": {"files": {"b.md": {"sha256": bad}}}},
            "tombstones": {},
        }
        assert "sha256" not in generate_tombstones(local, remote, "dev1")["claude:b.md"]

    def test_skip_mint_skips_only_the_listed_source_and_path(self):
        local = {"sources": {"claude": {"files": {}}, "gstack": {"files": {}}}, "tombstones": {}}
        remote = {
            "sources": {
                "claude": {"files": {"a.md": {"sha256": "aaa"}, "b.md": {"sha256": "bbb"}}},
                "gstack": {"files": {"a.md": {"sha256": "ccc"}}},
            },
            "tombstones": {},
        }
        skipped = generate_tombstones(local, remote, "dev1", skip_mint={("claude", "a.md")})
        assert set(skipped) == {"claude:b.md", "gstack:a.md"}
        assert set(generate_tombstones(local, remote, "dev1")) == {
            "claude:a.md",
            "claude:b.md",
            "gstack:a.md",
        }

    def test_skip_mint_does_not_drop_a_carried_record(self):
        recent = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
        carried = {"deleted_at": recent, "device_id": "dev2", "sha256": "ab" * 32}
        local = {"sources": {"claude": {"files": {}}}, "tombstones": {}}
        remote = {
            "sources": {"claude": {"files": {"a.md": {"sha256": "aaa"}}}},
            "tombstones": {"claude:old.md": carried},
        }
        out = generate_tombstones(local, remote, "dev1", skip_mint={("claude", "a.md")})
        assert out == {"claude:old.md": carried}  # the hash rides along unchanged

    def test_the_hash_survives_the_project_name_remap(self):
        from mind_meld import manifest as manifest_module

        record = {"deleted_at": "2026-11-01T00:00:00+00:00", "device_id": "d", "sha256": "ab" * 32}
        _, remapped = manifest_module._remap_keys(
            {}, {"claude:projects/-Users-user-x/memory/a.md": record}, lambda folder: "@home-x"
        )
        assert remapped == {"claude:projects/@home-x/memory/a.md": record}


class TestCollectTombstones:
    def test_collects_from_multiple_devices(self):
        """Tombstones from all devices are collected."""
        recent = datetime.now(timezone.utc).isoformat()
        manifests = {
            "dev1": {"tombstones": {"claude:a.md": {"deleted_at": recent, "device_id": "dev1"}}},
            "dev2": {"tombstones": {"claude:b.md": {"deleted_at": recent, "device_id": "dev2"}}},
        }
        result = collect_tombstones(
            list(manifests.keys()),
            lambda did: manifests.get(did),
        )
        assert "claude:a.md" in result
        assert "claude:b.md" in result

    def test_latest_tombstone_wins(self):
        """For same path, most recent tombstone wins."""
        old = (datetime.now(timezone.utc) - timedelta(days=5)).isoformat()
        new = datetime.now(timezone.utc).isoformat()
        manifests = {
            "dev1": {"tombstones": {"claude:a.md": {"deleted_at": old, "device_id": "dev1"}}},
            "dev2": {"tombstones": {"claude:a.md": {"deleted_at": new, "device_id": "dev2"}}},
        }
        result = collect_tombstones(
            list(manifests.keys()),
            lambda did: manifests.get(did),
        )
        assert result["claude:a.md"]["device_id"] == "dev2"

    def test_expired_tombstones_filtered(self):
        """Expired tombstones are not collected."""
        expired = (datetime.now(timezone.utc) - timedelta(days=TOMBSTONE_TTL_DAYS + 1)).isoformat()
        manifests = {
            "dev1": {"tombstones": {"claude:a.md": {"deleted_at": expired, "device_id": "dev1"}}},
        }
        result = collect_tombstones(
            ["dev1"],
            lambda did: manifests.get(did),
        )
        assert "claude:a.md" not in result

    def test_missing_manifest_skipped(self):
        """Devices with no manifest are skipped."""
        result = collect_tombstones(
            ["dev1", "dev2"],
            lambda did: None,
        )
        assert result == {}


class TestIsTombstoned:
    def test_tombstoned_path(self):
        tombstones = {"claude:a.md": {"deleted_at": "2026-01-01T00:00:00Z", "device_id": "dev1"}}
        assert is_tombstoned("claude", "a.md", tombstones) is True

    def test_non_tombstoned_path(self):
        tombstones = {"claude:a.md": {"deleted_at": "2026-01-01T00:00:00Z", "device_id": "dev1"}}
        assert is_tombstoned("claude", "b.md", tombstones) is False

    def test_cross_source_not_tombstoned(self):
        """Tombstone in claude source should not affect gstack source."""
        tombstones = {"claude:a.md": {"deleted_at": "2026-01-01T00:00:00Z", "device_id": "dev1"}}
        assert is_tombstoned("gstack", "a.md", tombstones) is False


# ── Normalize manifest with tombstones ────────────────────────────


class TestNormalizeManifestTombstones:
    def test_adds_tombstones_key(self):
        """Old manifests without tombstones get an empty dict."""
        manifest = {"files": {"a.md": {"sha256": "aaa"}}}
        normalize_manifest(manifest)
        assert "tombstones" in manifest
        assert manifest["tombstones"] == {}

    def test_preserves_existing_tombstones(self):
        """Manifests with tombstones are preserved."""
        manifest = {
            "sources": {"claude": {"base_path": "", "files": {}}},
            "tombstones": {"a.md": {"deleted_at": "2026-01-01", "device_id": "d1"}},
        }
        normalize_manifest(manifest)
        assert "a.md" in manifest["tombstones"]


class TestV1TombstoneMigrationEndToEnd:
    """A v1-shaped manifest with bare-path tombstones (defensive: no shipped
    mm version emits this) loaded via load_manifest emerges with claude:-
    prefixed keys, and is_tombstoned correctly reports the deletion under
    source='claude'. Guards against silent deletion-resurrection if such a
    manifest ever lands in storage (manual edit, external tooling, future
    format)."""

    def test_load_then_is_tombstoned(self):
        from mind_meld.manifest import load_manifest

        v1_blob = serialize_manifest(
            {
                "device_id": "peer1",
                "files": {},
                "tombstones": {
                    "memory/deleted.md": {
                        "deleted_at": "2026-04-22T10:00:00+00:00",
                        "device_id": "peer1",
                    },
                },
            }
        )
        loaded = load_manifest(v1_blob)
        # is_tombstoned uses src:path keys; if migration didn't fire, this
        # would silently return False and the deleted file would re-download.
        assert is_tombstoned("claude", "memory/deleted.md", loaded["tombstones"])
        # Cross-source check still safe: gstack source is unaffected.
        assert not is_tombstoned("gstack", "memory/deleted.md", loaded["tombstones"])

    def test_migrated_key_carries_forward_through_generate_tombstones(self):
        """The whole point of migrating bare keys at v1→v2 promotion is that
        the migrated `claude:foo.md` tombstone is treated as native v2 by
        downstream code. Specifically: when load_manifest produces a migrated
        tombstone and we then call generate_tombstones with that as the prior
        remote, the migrated key must carry forward into the new manifest,
        keeping the deletion record alive across the next push.
        """
        from mind_meld.manifest import load_manifest

        # A v1 prior manifest someone hand-created (or external tooling did).
        v1_prior = serialize_manifest(
            {
                "device_id": "peer1",
                "files": {},
                "tombstones": {
                    "memory/deleted.md": {
                        "deleted_at": (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(),
                        "device_id": "peer1",
                    },
                },
            }
        )
        prior_remote = load_manifest(v1_prior)

        # Local has no record of the deleted file (matches the "deleted" state).
        local_manifest = {
            "device_id": "this-device",
            "sources": {"claude": {"base_path": "", "files": {}}},
            "tombstones": {},
        }

        next_tombstones = generate_tombstones(local_manifest, prior_remote, "this-device")
        # The migrated `claude:memory/deleted.md` must survive carry-forward
        # so the next push propagates the deletion to other devices.
        assert "claude:memory/deleted.md" in next_tombstones, (
            "carry-forward dropped the migrated tombstone — silent un-delete"
        )


class TestMergeManifestsAfterLoadRefactor:
    """_merge_manifests no longer normalizes inputs in-loop (relies on
    load_manifest at the fetch boundary). Pin the contract: when called
    with two pre-normalized v2 manifests that overlap on a tombstone,
    newest-timestamp wins."""

    def test_pre_normalized_inputs_merge_correctly(self):
        from mind_meld.manifest import load_manifest

        old_blob = serialize_manifest(
            {
                "device_id": "peer1",
                "device_name": "old",
                "timestamp": "2026-04-20T10:00:00+00:00",
                "sources": {
                    "claude": {
                        "base_path": "",
                        "files": {
                            "a.md": {
                                "sha256": "old",
                                "size": 1,
                                "mtime": "2026-04-20T10:00:00+00:00",
                            }
                        },
                    },
                },
                "tombstones": {
                    "claude:b.md": {
                        "deleted_at": "2026-04-20T10:00:00+00:00",
                        "device_id": "peer1",
                    },
                },
            }
        )
        new_blob = serialize_manifest(
            {
                "device_id": "peer1",
                "device_name": "new",
                "timestamp": "2026-04-22T10:00:00+00:00",
                "sources": {
                    "claude": {
                        "base_path": "",
                        "files": {
                            "a.md": {
                                "sha256": "new",
                                "size": 2,
                                "mtime": "2026-04-22T10:00:00+00:00",
                            }
                        },
                    },
                },
                "tombstones": {
                    "claude:b.md": {
                        "deleted_at": "2026-04-22T10:00:00+00:00",
                        "device_id": "peer1",
                    },
                },
            }
        )
        old = load_manifest(old_blob)
        new = load_manifest(new_blob)

        merged = core._merge_manifests([old, new])
        # File entry: union with newer-timestamp manifest winning per-key.
        assert merged["sources"]["claude"]["files"]["a.md"]["sha256"] == "new"
        # Tombstone: newest-timestamp wins (this is the load-bearing
        # asymmetry from SPEC.md "Merge invariants").
        assert merged["tombstones"]["claude:b.md"]["deleted_at"] == "2026-04-22T10:00:00+00:00"

    def test_merge_output_has_no_top_level_files_key(self):
        """REGRESSION (Track 1B): v2 writers do not emit a redundant top-level
        `files` mirror, and `normalize_manifest` strips it on v2 passthrough.
        `_merge_manifests` inherits the winning manifest via a shallow dict
        copy (cli.py:553) — if a future commit re-introduces the mirror in
        either writer, that mirror would carry through the copy and resurrect
        a silently-stale view of the claude source. Lock it out.
        """
        from mind_meld.manifest import load_manifest

        # Simulate a pre-Track-1B manifest that still carries the mirror.
        # After load_manifest (which normalizes), the mirror is scrubbed —
        # but if someone regresses normalize_manifest, this test catches it.
        blob = serialize_manifest(
            {
                "device_id": "peer1",
                "device_name": "old",
                "timestamp": "2026-04-20T10:00:00+00:00",
                "files": {
                    "a.md": {"sha256": "stale", "size": 1, "mtime": "2026-04-20T10:00:00+00:00"}
                },
                "sources": {
                    "claude": {
                        "base_path": "",
                        "files": {
                            "a.md": {
                                "sha256": "fresh",
                                "size": 1,
                                "mtime": "2026-04-20T10:00:00+00:00",
                            }
                        },
                    },
                },
                "tombstones": {},
            }
        )
        loaded = load_manifest(blob)
        # Read-path invariant: scrubbed on v2 passthrough.
        assert "files" not in loaded

        merged = core._merge_manifests([loaded])
        # Merge output inherits the scrubbed shape.
        assert "files" not in merged
        # Source-scoped files survived unchanged.
        assert merged["sources"]["claude"]["files"]["a.md"]["sha256"] == "fresh"

    def test_content_hash_tiebreak_is_deterministic(self):
        """REGRESSION (Group 2 pre-flight 1): two conflict copies with
        identical ISO-second timestamps but different contents must merge
        to the SAME result regardless of input list order.

        Before the fix, Python's stable sort preserved insertion order on
        equal timestamps, and `find_conflict_copies` returns Path.glob
        order (filesystem-dependent, not sorted cross-device). Two Macs
        could briefly see different merged states for the same pair of
        conflict copies.
        """
        from mind_meld.manifest import load_manifest

        same_ts = "2026-04-22T10:00:00+00:00"

        a_blob = serialize_manifest(
            {
                "device_id": "peer1",
                "device_name": "hostA",
                "timestamp": same_ts,
                "sources": {
                    "claude": {
                        "base_path": "",
                        "files": {"x.md": {"sha256": "aaaa", "size": 1, "mtime": same_ts}},
                    },
                },
                "tombstones": {},
            }
        )
        b_blob = serialize_manifest(
            {
                "device_id": "peer1",
                "device_name": "hostB",
                "timestamp": same_ts,
                "sources": {
                    "claude": {
                        "base_path": "",
                        "files": {"y.md": {"sha256": "bbbb", "size": 1, "mtime": same_ts}},
                    },
                },
                "tombstones": {},
            }
        )
        a = load_manifest(a_blob)
        b = load_manifest(b_blob)

        merged_ab = core._merge_manifests([a, b])
        merged_ba = core._merge_manifests([b, a])

        # Both inputs contribute files (UNION semantic).
        assert set(merged_ab["sources"]["claude"]["files"].keys()) == {"x.md", "y.md"}
        assert set(merged_ba["sources"]["claude"]["files"].keys()) == {"x.md", "y.md"}

        # Base (device_name, the non-union field from sorted_manifests[-1])
        # is identical regardless of input order — this is the determinism
        # guarantee the tiebreak fix establishes.
        assert merged_ab["device_name"] == merged_ba["device_name"]

        # The winner is the manifest with the lexicographically LARGER
        # content hash (per the sort key). Pin this explicitly so a future
        # "oh let's flip to min instead of max" refactor gets caught.
        hash_a = core._manifest_content_hash(a)
        hash_b = core._manifest_content_hash(b)
        winner = a if hash_a > hash_b else b
        assert merged_ab["device_name"] == winner["device_name"]


class TestMergeManifestsKeepsTrack91AFields:
    """The tombstone hash, a scan root's token and a file's `from` list ride through a merge."""

    @staticmethod
    def _copy(files, tombstones=None, root_ids=None, stamp="2026-11-01T10:00:00+00:00"):
        entry = {"base_path": "", "files": files}
        if root_ids is not None:
            entry["root_ids"] = root_ids
        return {
            "device_id": "peer1",
            "device_name": "host",
            "timestamp": stamp,
            "sources": {"claude": entry},
            "tombstones": tombstones or {},
        }

    def test_a_token_survives_only_when_every_copy_agrees(self):
        a = "0" * 32
        b = "1" * 32
        same = core._merge_manifests(
            [
                self._copy({}, root_ids={"projects": a}),
                self._copy({}, root_ids={"projects": a}, stamp="2026-11-01T11:00:00+00:00"),
            ]
        )
        assert same["sources"]["claude"]["root_ids"] == {"projects": a}
        differ = core._merge_manifests(
            [
                self._copy({}, root_ids={"projects": a}),
                self._copy({}, root_ids={"projects": b}, stamp="2026-11-01T11:00:00+00:00"),
            ]
        )
        assert "root_ids" not in differ["sources"]["claude"]  # disagreement means no id
        one_silent = core._merge_manifests(
            [
                self._copy({}, root_ids={"projects": a}),
                self._copy({}, stamp="2026-11-01T11:00:00+00:00"),
            ]
        )
        assert "root_ids" not in one_silent["sources"]["claude"]

    def test_each_root_is_judged_alone(self):
        a, b = "0" * 32, "1" * 32
        merged = core._merge_manifests(
            [
                self._copy({}, root_ids={"d": a, "e": a}),
                self._copy({}, root_ids={"d": a, "e": b}, stamp="2026-11-01T11:00:00+00:00"),
            ]
        )
        assert merged["sources"]["claude"]["root_ids"] == {"d": a}

    def test_from_and_the_tombstone_hash_survive(self):
        entry = {"sha256": "ab" * 32, "size": 1, "mtime": "2026-11-01T10:00:00+00:00"}
        entry["from"] = ["0123456789abcdef", "fedcba9876543210"]
        record = {"deleted_at": "2026-11-01T10:00:00+00:00", "device_id": "d", "sha256": "cd" * 32}
        merged = core._merge_manifests(
            [
                self._copy({"a.md": entry}, {"claude:gone.md": record}),
                self._copy({}, stamp="2026-11-01T11:00:00+00:00"),
            ]
        )
        assert merged["sources"]["claude"]["files"]["a.md"]["from"] == entry["from"]
        assert merged["tombstones"]["claude:gone.md"]["sha256"] == "cd" * 32


# ── Conflict manifest resolution ─────────────────────────────────


class TestConflictManifestMerge:
    """Tests for _merge_manifests and conflict-aware _fetch_remote_manifest."""

    def test_dropbox_regex_checks_stem(self, tmp_path):
        """Dropbox conflict regex must check base filename, not just extension."""
        backend = LocalBackend(tmp_path / "storage")
        backend.put("manifests/abc/manifest.json.enc", b"data")

        # Create an unrelated .enc file with Dropbox conflict pattern
        unrelated = (
            tmp_path
            / "storage"
            / "manifests"
            / "abc"
            / "other.json (conflicted copy 2026-03-18).enc"
        )
        unrelated.write_bytes(b"unrelated")

        conflicts = backend.find_conflict_copies("manifests/abc/manifest.json.enc")
        assert len(conflicts) == 0, "Should not match unrelated .enc files"

    def test_conflict_copy_read_error_skipped(self, tmp_path):
        """Conflict copies that can't be read are skipped gracefully."""
        backend = LocalBackend(tmp_path / "storage")

        # Write a valid canonical manifest
        manifest = {
            "device_id": "abc",
            "timestamp": "2026-01-01T00:00:00Z",
            "files": {"a.md": {"sha256": "aaa", "size": 10, "mtime": "2026-01-01"}},
        }
        enc = encrypt(serialize_manifest(manifest), PASSPHRASE, memory_kb=MEMORY_KB)
        backend.put("manifests/abc/manifest.json.enc", enc)

        # Create a corrupt conflict copy
        conflict = (
            tmp_path
            / "storage"
            / "manifests"
            / "abc"
            / "manifest.json.sync-conflict-20260101-101010-ABCDEFG.enc"
        )
        conflict.write_bytes(b"not valid encrypted data")

        # Should still return the canonical manifest (status == "ok")
        result = core._fetch_remote_manifest(backend, "abc", PASSPHRASE, MEMORY_KB)
        assert result.is_ok
        # Post-Track-1B: v1 input is promoted to v2 and the top-level "files"
        # mirror is scrubbed. The payload lives under sources.claude.files.
        assert "a.md" in result.manifest["sources"]["claude"]["files"]

    def test_all_copies_corrupt_returns_corrupt_status(self, tmp_path):
        """If all manifest copies are corrupt, return status='corrupt'."""
        backend = LocalBackend(tmp_path / "storage")
        backend.put("manifests/abc/manifest.json.enc", b"corrupt data")

        result = core._fetch_remote_manifest(backend, "abc", PASSPHRASE, MEMORY_KB)
        assert result.status == "corrupt"
        assert result.manifest is None

    def test_no_manifest_at_all_returns_missing_status(self, tmp_path):
        """If no manifest exists (first push / fresh device), return
        status='missing' — NOT corrupt. Conflating the two would refuse
        every first push."""
        backend = LocalBackend(tmp_path / "storage")
        # no put — device has never pushed

        result = core._fetch_remote_manifest(backend, "fresh-device", PASSPHRASE, MEMORY_KB)
        assert result.status == "missing"
        assert result.manifest is None

    def test_cleanup_only_from_mutating_ops(self, tmp_path):
        """_cleanup_conflict_copies deletes only validator-approved conflicts."""

        backend = LocalBackend(tmp_path / "storage")
        backend.put("manifests/abc/manifest.json.enc", b"original")

        # Write a REAL encrypted manifest as the conflict — validator approves.
        real_manifest = {
            "device_id": "abc",
            "timestamp": "2026-01-01T00:00:00Z",
            "files": {},
        }
        enc = encrypt(serialize_manifest(real_manifest), PASSPHRASE, memory_kb=MEMORY_KB)
        real_conflict = (
            tmp_path
            / "storage"
            / "manifests"
            / "abc"
            / "manifest.json.sync-conflict-20260101-101010-ABCDEFG.enc"
        )
        real_conflict.write_bytes(enc)

        # Also write a BOGUS file matching the same pattern — validator rejects.
        bogus = (
            tmp_path
            / "storage"
            / "manifests"
            / "abc"
            / "manifest.json.sync-conflict-20260102-101010-ABCDEFG.enc"
        )
        bogus.write_bytes(b"not a real manifest")

        count = core._cleanup_conflict_copies(backend, "abc", PASSPHRASE, MEMORY_KB)
        assert count == 1
        assert not real_conflict.exists(), "Real conflict copy must be deleted"
        assert bogus.exists(), "Bogus sibling must be left alone"


# ── Additive pull behavior ───────────────────────────────────────


class TestAdditivePull:
    def test_pull_preserves_local_only_files(self, tmp_path):
        """Files that exist locally but not remotely must be preserved."""
        # This is the core additive model test
        local_files = {
            "a.md": {"sha256": "aaa"},
            "b.md": {"sha256": "bbb"},
        }
        remote_files = {
            "a.md": {"sha256": "aaa"},
            # b.md is local-only
        }

        # Arg-swap: pull path passes (remote, local) so diff.new/modified are
        # files to download; diff.deleted is local-only (ignored under
        # additive pull). See diff_files docstring.
        diff = diff_files(remote_files, local_files)

        # diff.deleted contains local-only files, but additive pull ignores them
        assert len(diff.deleted) == 1
        assert "b.md" in diff.deleted

        # The pull code downloads only diff.new and diff.modified, and diff.deleted never
        # deletes: only a peer's tombstone does, under its guards (hash, base, regular file).
        to_download = {**diff.new, **diff.modified}
        assert len(to_download) == 0  # nothing to download, everything in sync

    def test_without_a_recorded_base_a_changed_file_keeps_todays_rule(self):
        """No base and no ancestry: the fallback runs (union, local-newer skip, conflict)."""
        from mind_meld import pullplan

        local = pullplan.LocalFile(True, "a" * 64, None)
        assert (
            pullplan.decide(None, "peer", "claude", "a.md", local, "b" * 64, None, []) == "fallback"
        )
        empty = pullplan.Ledger()
        assert pullplan.decide(empty, "peer", "claude", "a.md", local, "b" * 64, None, []) == (
            "fallback"
        )
        unreadable = pullplan.Ledger(readable=False)
        assert pullplan.decide(unreadable, "peer", "claude", "a.md", local, "b" * 64, None, []) == (
            "fallback"
        )

    def test_with_a_recorded_base_an_untouched_file_fast_forwards_and_a_current_one_skips(self):
        from mind_meld import pullplan

        ledger = pullplan.Ledger({("peer", "claude", "a.md"): "a" * 64})
        untouched = pullplan.LocalFile(True, "a" * 64, None)
        assert pullplan.decide(ledger, "peer", "claude", "a.md", untouched, "b" * 64, None, []) == (
            "fast-forward"
        )
        assert pullplan.decide(
            ledger,
            "peer",
            "claude",
            "a.md",
            pullplan.LocalFile(True, "c" * 64, None),
            "a" * 64,
            None,
            [],
        ) == ("skip")  # the remote equals the base: nothing to do
        edited = pullplan.LocalFile(True, "c" * 64, None)
        assert pullplan.decide(ledger, "peer", "claude", "a.md", edited, "b" * 64, None, []) == (
            "both"
        )


# ── Auto GC ──────────────────────────────────────────────────────


class TestAutoGC:
    def test_gc_returns_count(self, tmp_path):
        """_do_gc should return the number of orphaned blobs deleted."""
        from mind_meld.devices import register_device
        from mind_meld.gcflow import _do_gc

        storage = LocalBackend(tmp_path / "storage")
        config = {
            "device": {"id": "dev1", "name": "Test"},
            "storage": {"path": str(tmp_path / "storage")},
            "crypto": {"argon2_memory_kb": MEMORY_KB},
            "sync": {"claude_dir": "~/.claude", "max_file_size": 52_428_800},
        }

        register_device(storage, "dev1", "Test")

        # Create a manifest referencing sha_ref (post-1C: blob/parse_blob_key
        # require 64-hex sha shape, so fixtures use real hex).
        sha_ref = "a" * 64
        sha_orphan = "b" * 64
        manifest = {
            "device_id": "dev1",
            "device_name": "Test",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "files": {"a.md": {"sha256": sha_ref, "size": 10, "mtime": "2026-01-01"}},
            "sources": {
                "claude": {
                    "base_path": "",
                    "files": {"a.md": {"sha256": sha_ref, "size": 10, "mtime": "2026-01-01"}},
                }
            },
            "tombstones": {},
        }
        enc = encrypt(serialize_manifest(manifest), PASSPHRASE, memory_kb=MEMORY_KB)
        storage.put("manifests/dev1/manifest.json.enc", enc)

        # Create referenced + orphaned blobs
        storage.put(f"data/dev1/{sha_ref}.enc", b"referenced")
        storage.put(f"data/dev1/{sha_orphan}.enc", b"orphaned")

        result = _do_gc(config, PASSPHRASE, MEMORY_KB, dry_run=False, verbose=False)
        assert result.deleted == 1
        assert storage.exists(f"data/dev1/{sha_ref}.enc")
        assert not storage.exists(f"data/dev1/{sha_orphan}.enc")

    def test_gc_logs_malformed_blob_paths_in_verbose(self, tmp_path, capsys):
        """Wrong-depth .enc files under this device's data/ are surfaced in verbose mode and
        NEVER auto-reaped. Before this change, _do_gc silently skipped them
        (`if len(parts) != 3: continue`), making them invisible accumulators.
        """
        from mind_meld.devices import register_device
        from mind_meld.gcflow import _do_gc

        storage = LocalBackend(tmp_path / "storage")
        config = {
            "device": {"id": "dev1", "name": "Test"},
            "storage": {"path": str(tmp_path / "storage")},
            "crypto": {"argon2_memory_kb": MEMORY_KB},
            "sync": {"claude_dir": "~/.claude", "max_file_size": 52_428_800},
        }
        register_device(storage, "dev1", "Test")

        manifest = {
            "device_id": "dev1",
            "device_name": "Test",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "files": {},
            "sources": {"claude": {"base_path": "", "files": {}}},
            "tombstones": {},
        }
        enc = encrypt(serialize_manifest(manifest), PASSPHRASE, memory_kb=MEMORY_KB)
        storage.put("manifests/dev1/manifest.json.enc", enc)

        # Malformed own blob: depth 4 instead of expected depth 3.
        storage.put("data/dev1/nested/stray_artifact.enc", b"who put this here")

        _do_gc(config, PASSPHRASE, MEMORY_KB, dry_run=True, verbose=True)
        captured = capsys.readouterr()
        assert "malformed" in captured.out
        assert "data/dev1/nested/stray_artifact.enc" in captured.out
        # Even in non-dry-run, the malformed file is NEVER deleted.
        _do_gc(config, PASSPHRASE, MEMORY_KB, dry_run=False, verbose=False)
        assert storage.exists("data/dev1/nested/stray_artifact.enc")
        assert storage.get("data/dev1/nested/stray_artifact.enc") == b"who put this here"

    def test_gc_summarizes_malformed_count_when_not_verbose(self, tmp_path, capsys):
        """In non-verbose, non-dry-run mode the user still gets a one-line
        warning that N malformed blobs were skipped — silent accumulation
        is exactly the bug this test pins.
        """
        from mind_meld.devices import register_device
        from mind_meld.gcflow import _do_gc

        storage = LocalBackend(tmp_path / "storage")
        config = {
            "device": {"id": "dev1", "name": "Test"},
            "storage": {"path": str(tmp_path / "storage")},
            "crypto": {"argon2_memory_kb": MEMORY_KB},
            "sync": {"claude_dir": "~/.claude", "max_file_size": 52_428_800},
        }
        register_device(storage, "dev1", "Test")
        manifest = {
            "device_id": "dev1",
            "device_name": "Test",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "files": {},
            "sources": {"claude": {"base_path": "", "files": {}}},
            "tombstones": {},
        }
        enc = encrypt(serialize_manifest(manifest), PASSPHRASE, memory_kb=MEMORY_KB)
        storage.put("manifests/dev1/manifest.json.enc", enc)
        storage.put("data/dev1/nested/stray.enc", b"x")

        _do_gc(config, PASSPHRASE, MEMORY_KB, dry_run=False, verbose=False)
        captured = capsys.readouterr()
        assert "1 blob(s) at unexpected path depth" not in captured.out
        assert captured.err == (
            "mm: warning: 1 blob(s) at unexpected path depth (skipped; kept in place) "
            "Run: mm gc -v\n"
        )
        assert storage.exists("data/dev1/nested/stray.enc")
        assert storage.get("data/dev1/nested/stray.enc") == b"x"
