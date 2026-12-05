"""Tests for mind_meld.manifest — walking, hashing, diffing."""

import contextlib
import errno
import hashlib
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest

from mind_meld import manifest as manifest_mod
from mind_meld.config import get_default_source
from mind_meld.errors import ManifestError, SnapshotChanged, SnapshotError, StorageError
from mind_meld.manifest import (
    ANCHOR_NAME,
    BROWSER_PROFILE_MARKER,
    CONFLICT_PATTERN,
    MARKER_SKIP_NAME,
    TOMBSTONE_TTL_DAYS,
    SourceHolds,
    _canonical_for_conflict,
    _FileTooLarge,
    _include_pattern_body,
    _is_active_tombstone,
    _is_excluded,
    _record_file,
    build_manifest_v2,
    deserialize_manifest,
    diff_files,
    generate_tombstones,
    is_conflict_filename,
    is_pre_inversion_conflict_filename,
    is_v1_conflict_filename,
    load_manifest,
    marker_skip_globs,
    matches_include_patterns,
    nested_repo_roots_for_paths,
    nested_repo_skip_prefixes,
    normalize_manifest,
    parse_conflict_created_at,
    parse_conflict_device_short,
    read_anchor,
    read_file_revision,
    scan_root_for,
    scan_roots,
    serialize_manifest,
    walk_claude_source,
    walk_generic_source,
    walk_grok_source,
    walk_muse_source,
    walk_source,
    write_anchor,
)
from tests.conftest import make_git_checkout
from tests.test_config import (
    GSTACK_ARTIFACT_DIRS94A,
    GSTACK_DOCUMENT_EXTENSIONS94A,
    GSTACK_LOCAL_PATHS94A,
    GSTACK_SYNCED_PATHS94A,
)


class TestIsExcluded:
    def test_excludes_node_modules(self):
        assert _is_excluded("projects/-foo/node_modules/package.json")

    def test_excludes_git(self):
        assert _is_excluded("projects/-foo/.git/HEAD")

    def test_excludes_extend_root_marker(self):
        assert _is_excluded("skills/roadmap/.extend-root")

    def test_excludes_ds_store(self):
        assert _is_excluded("projects/-foo/.DS_Store")

    def test_excludes_env(self):
        assert _is_excluded("projects/-foo/.env")

    def test_excludes_env_local(self):
        assert _is_excluded("projects/-foo/.env.local")

    def test_excludes_log(self):
        assert _is_excluded("projects/-foo/debug.log")

    def test_excludes_pyc(self):
        assert _is_excluded("projects/-foo/module.pyc")

    def test_excludes_pycache(self):
        assert _is_excluded("projects/-foo/__pycache__/module.cpython-311.pyc")

    def test_excludes_mind_meld_log(self):
        assert _is_excluded("projects/-foo/.mind-meld-log.md")

    def test_excludes_leftover_v0_conflict_copy(self):
        assert _is_excluded(
            "projects/-foo/memory/notes.sync-conflict-v0-20260420-120000-abcd1234.md"
        )

    def test_walk_claude_source_skips_leftover_v0_conflict_copy(self, tmp_path):
        memory = tmp_path / "projects" / "-foo" / "memory"
        memory.mkdir(parents=True)
        (memory / "notes.md").write_text("canonical\n")
        (memory / "notes.sync-conflict-v0-20260420-120000-abcd1234.md").write_text("leftover\n")
        walked = walk_claude_source(tmp_path)
        assert "projects/-foo/memory/notes.md" in walked
        assert (
            "projects/-foo/memory/notes.sync-conflict-v0-20260420-120000-abcd1234.md" not in walked
        )

    def test_allows_normal_files(self):
        assert not _is_excluded("projects/-foo/memory/user_role.md")

    def test_allows_nested(self):
        assert not _is_excluded("projects/-foo/todos/tasks.json")

    def test_excludes_sync_conflict_file(self):
        assert _is_excluded("projects/-foo/memory/notes.sync-conflict-20260422-120000-abc12345.md")

    def test_does_not_exclude_user_sync_conflict_log(self):
        # User file containing the infix without a timestamp is NOT excluded.
        assert not _is_excluded("projects/-foo/memory/notes.sync-conflict-log.md")


class TestIsExcludedWithPerSourcePatterns:
    """5C: per-source `exclude_patterns` extend the global EXCLUDED list.

    Matched against the FULL relative path (not just basename), so users
    can scope to subtrees like `projects/*/repo-mode.json`.
    """

    def test_per_source_glob_drops_path(self):
        assert _is_excluded(
            "projects/myapp/repo-mode.json",
            exclude_patterns=["projects/*/repo-mode.json"],
        )

    def test_per_source_glob_does_not_drop_non_match(self):
        assert not _is_excluded(
            "projects/myapp/role.md",
            exclude_patterns=["projects/*/repo-mode.json"],
        )

    def test_per_source_glob_path_scoped_not_basename(self):
        """A glob like `cache.json` matches basename only because fnmatch
        evaluates against the full relative path here. To scope to a
        subtree you spell it out: `**/cache.json` matches at any depth."""
        assert not _is_excluded(
            "projects/myapp/cache.json",
            exclude_patterns=["cache.json"],  # no path glob → only matches root
        )
        assert _is_excluded(
            "projects/myapp/cache.json",
            exclude_patterns=["**/cache.json"],
        )

    def test_global_excluded_still_applies_when_per_source_set(self):
        """exclude_patterns extends — does not replace — the EXCLUDED list."""
        assert _is_excluded(
            "projects/myapp/.env",
            exclude_patterns=["projects/*/repo-mode.json"],
        )

    def test_empty_exclude_patterns_is_no_op(self):
        assert not _is_excluded("projects/myapp/role.md", exclude_patterns=[])

    def test_none_exclude_patterns_is_no_op(self):
        assert not _is_excluded("projects/myapp/role.md", exclude_patterns=None)


class TestWalkerExcludePatterns:
    """5C: walker honors per-source exclude_patterns end-to-end.

    Generic walker + claude walker both route through `_record_file`,
    which threads exclude_patterns into `_is_excluded`.
    """

    def test_walk_generic_source_drops_excluded_paths(self, tmp_path):
        base = tmp_path / "gstack"
        projects = base / "projects" / "myapp"
        projects.mkdir(parents=True)
        (projects / "repo-mode.json").write_text("{}")
        (projects / "role.md").write_text("kept")

        files = walk_generic_source(
            {
                "name": "gstack",
                "path": str(base),
                "type": "generic",
                "include_dirs": ["projects"],
                "exclude_patterns": ["projects/*/repo-mode.json"],
            }
        )
        rels = set(files.keys())
        assert "projects/myapp/role.md" in rels
        assert "projects/myapp/repo-mode.json" not in rels

    def test_walk_generic_source_no_excludes_keeps_all(self, tmp_path):
        base = tmp_path / "gstack"
        projects = base / "projects" / "myapp"
        projects.mkdir(parents=True)
        (projects / "repo-mode.json").write_text("{}")
        (projects / "role.md").write_text("kept")

        files = walk_generic_source(
            {
                "name": "gstack",
                "path": str(base),
                "type": "generic",
                "include_dirs": ["projects"],
            }
        )
        rels = set(files.keys())
        assert "projects/myapp/repo-mode.json" in rels
        assert "projects/myapp/role.md" in rels

    def test_walk_source_threads_exclude_patterns_for_claude_type(self, tmp_path):
        """The claude walker also accepts exclude_patterns via walk_source."""
        base = tmp_path / "claude"
        memory = base / "projects" / "myapp" / "memory"
        memory.mkdir(parents=True)
        (memory / "private-notes.md").write_text("kept-locally")
        (memory / "role.md").write_text("synced")

        _, files = walk_source(
            {
                "name": "claude",
                "path": str(base),
                "type": "claude",
                "exclude_patterns": ["projects/*/memory/private-*.md"],
            }
        )
        rels = set(files.keys())
        assert "projects/myapp/memory/role.md" in rels
        assert "projects/myapp/memory/private-notes.md" not in rels

    def test_build_manifest_v2_carries_exclude_patterns_via_source_dict(self, tmp_path):
        base = tmp_path / "gstack"
        projects = base / "projects" / "myapp"
        projects.mkdir(parents=True)
        (projects / "repo-mode.json").write_text("{}")
        (projects / "role.md").write_text("kept")

        manifest = build_manifest_v2(
            "dev-a",
            "Mac A",
            [
                {
                    "name": "gstack",
                    "path": str(base),
                    "type": "generic",
                    "include_dirs": ["projects"],
                    "exclude_patterns": ["projects/*/repo-mode.json"],
                }
            ],
        )
        files = manifest["sources"]["gstack"]["files"]
        assert "projects/myapp/role.md" in files
        assert "projects/myapp/repo-mode.json" not in files


class TestWalkClaudeSource:
    def _setup_claude_dir(self, tmp_path: Path) -> Path:
        """Create a mock ~/.claude structure."""
        claude = tmp_path / ".claude"
        projects = claude / "projects" / "-Users-user-myapp"
        memory = projects / "memory"
        memory.mkdir(parents=True)
        (memory / "user_role.md").write_text("---\nname: role\n---\nData scientist")
        (memory / "feedback.md").write_text("---\nname: feedback\n---\nNo mocks")
        # Excluded files
        (projects / ".DS_Store").write_text("")
        (projects / "debug.log").write_text("log data")
        (projects / "node_modules").mkdir()
        (projects / "node_modules" / "pkg.json").write_text("{}")
        # Sessions dir — should NOT be synced
        sessions = projects / "sessions"
        sessions.mkdir(parents=True)
        (sessions / "transcript.json").write_text('{"huge": "data"}')
        return claude

    def test_walks_memory_and_todos_only(self, tmp_path):
        claude = self._setup_claude_dir(tmp_path)
        files = walk_claude_source(claude)
        assert len(files) == 2
        paths = set(files.keys())
        assert "projects/-Users-user-myapp/memory/user_role.md" in paths
        assert "projects/-Users-user-myapp/memory/feedback.md" in paths
        # Sessions should NOT be included
        for p in paths:
            assert "sessions" not in p

    def test_syncs_todos_subdir(self, tmp_path):
        claude = self._setup_claude_dir(tmp_path)
        todos = claude / "projects" / "-Users-user-myapp" / "todos"
        todos.mkdir(parents=True)
        (todos / "tasks.json").write_text('{"task": "do stuff"}')
        files = walk_claude_source(claude)
        paths = set(files.keys())
        assert "projects/-Users-user-myapp/todos/tasks.json" in paths

    def test_skips_large_files(self, tmp_path):
        claude = tmp_path / ".claude"
        memory = claude / "projects" / "-foo" / "memory"
        memory.mkdir(parents=True)
        (memory / "small.md").write_text("small")
        (memory / "big.bin").write_bytes(b"x" * 200)

        skipped = []
        files = walk_claude_source(
            claude, max_file_size=100, on_skip=lambda p, r: skipped.append((p, r))
        )
        assert len(files) == 1
        assert len(skipped) == 1
        assert "big.bin" in skipped[0][0]

    def test_empty_projects_dir(self, tmp_path):
        claude = tmp_path / ".claude"
        (claude / "projects").mkdir(parents=True)
        files = walk_claude_source(claude)
        assert files == {}

    def test_no_projects_dir(self, tmp_path):
        claude = tmp_path / ".claude"
        claude.mkdir()
        files = walk_claude_source(claude)
        assert files == {}


class TestDiffFiles:
    def test_all_new(self):
        local = {"a.json": {"sha256": "aaa"}, "b.json": {"sha256": "bbb"}}
        diff = diff_files(local)
        assert len(diff.new) == 2
        assert len(diff.modified) == 0
        assert len(diff.deleted) == 0

    def test_all_new_explicit_none(self):
        local = {"a.json": {"sha256": "aaa"}}
        diff = diff_files(local, None)
        assert len(diff.new) == 1

    def test_no_changes(self):
        files = {"a.json": {"sha256": "aaa"}}
        diff = diff_files(files, files)
        assert not diff.has_changes
        assert len(diff.unchanged) == 1

    def test_modified(self):
        local = {"a.json": {"sha256": "new-hash"}}
        remote = {"a.json": {"sha256": "old-hash"}}
        diff = diff_files(local, remote)
        assert len(diff.modified) == 1
        assert "a.json" in diff.modified

    def test_deleted(self):
        local = {}
        remote = {"a.json": {"sha256": "aaa"}}
        diff = diff_files(local, remote)
        assert len(diff.deleted) == 1
        assert "a.json" in diff.deleted

    def test_mixed(self):
        local = {
            "new.json": {"sha256": "nnn"},
            "modified.json": {"sha256": "new-m"},
            "same.json": {"sha256": "sss"},
        }
        remote = {
            "modified.json": {"sha256": "old-m"},
            "same.json": {"sha256": "sss"},
            "deleted.json": {"sha256": "ddd"},
        }
        diff = diff_files(local, remote)
        assert len(diff.new) == 1
        assert len(diff.modified) == 1
        assert len(diff.deleted) == 1
        assert len(diff.unchanged) == 1

    def test_repr_is_count_formatted(self):
        # Track 1B invariant: DiffResult.__repr__ must remain count-based,
        # not the dataclass default dict-dump. A 500-file manifest would
        # produce a 50KB wall of noise under the default repr.
        local = {"a.json": {"sha256": "aaa"}, "b.json": {"sha256": "bbb"}}
        remote = {"b.json": {"sha256": "bbb"}, "c.json": {"sha256": "ccc"}}
        diff = diff_files(local, remote)
        rep = repr(diff)
        assert rep == "DiffResult(new=1, modified=0, deleted=1, unchanged=1)"
        # No dict contents should leak into the repr.
        assert "sha256" not in rep
        assert "aaa" not in rep


class TestSerialize:
    def test_round_trip(self):
        manifest = {
            "device_id": "abc",
            "files": {"a.json": {"sha256": "xxx", "size": 100}},
        }
        data = serialize_manifest(manifest)
        result = deserialize_manifest(data)
        assert result["device_id"] == "abc"
        assert result["files"]["a.json"]["sha256"] == "xxx"

    def test_invalid_json_raises(self):
        from mind_meld.errors import ManifestError

        with pytest.raises(ManifestError):
            deserialize_manifest(b"not json")


class TestNestedRepositories:
    def test_nested_inventory_preserves_generated_subtree_exclusions(self, tmp_path, monkeypatch):
        generated = tmp_path / "skills" / "generated"
        private = generated / "private"
        private.mkdir(parents=True)
        (generated / ".extend-root").write_text("generated")
        original = os.scandir

        def guard(path):
            assert Path(path) != private, "entered an already-excluded generated subtree"
            return original(path)

        monkeypatch.setattr(os, "scandir", guard)
        cfg = {
            "name": "codex",
            "type": "generic",
            "path": str(tmp_path),
            "include_dirs": ["skills"],
        }
        assert nested_repo_skip_prefixes(cfg, strict=True) == []
        assert walk_generic_source(cfg, strict=True) == {}

    def test_unreadable_git_marker_refuses_publishing_and_diagnostics_do_not_write(
        self, tmp_path, monkeypatch
    ):
        directory = tmp_path / "docs"
        directory.mkdir()
        (directory / "note.md").write_text("content")
        original = Path.lstat

        def denied(path):
            if path == directory / ".git":
                raise PermissionError(errno.EACCES, "denied")
            return original(path)

        monkeypatch.setattr(Path, "lstat", denied)
        cfg = {"name": "notes", "type": "generic", "path": str(tmp_path), "include_dirs": ["docs"]}
        with pytest.raises(SnapshotError, match="could not check for a nested git repository"):
            walk_generic_source(cfg, strict=True)
        assert nested_repo_skip_prefixes(cfg) == []
        assert list(walk_generic_source(cfg)) == ["docs/note.md"]
        assert not (directory / ".git").exists()

    # The "muse" row was added by the /ship test coverage audit (pass 1).
    # Value: protects=a git checkout under Muse memory/ is pruned unread by walk_muse_source and
    # inventoried by nested_repo_skip_prefixes; fails_when=nested_repo_skip_prefixes drops its
    # muse branch or the Muse walker enters a checkout; why_new=this table covered claude,
    # generic and grok only; seam=none; no_claim=none beyond protects
    @pytest.mark.parametrize("strict", [False, True])
    @pytest.mark.parametrize("source_type", ["claude", "generic", "grok", "muse"])
    @pytest.mark.parametrize("gitlink", [False, True])
    def test_checkout_is_pruned_and_plain_content_and_source_root_repo_survive(
        self, tmp_path, monkeypatch, strict, source_type, gitlink
    ):
        base = tmp_path / "source"
        parent = {"claude": "projects/app/memory", "muse": "memory"}.get(source_type, "skills")
        repo = base / parent / "checkout"
        repo.mkdir(parents=True)
        if gitlink:
            (repo / ".git").write_text("gitdir: /private/git-worktree")
        else:
            make_git_checkout(repo)
        (repo / "bulk.txt").write_text("must not read or hash this")
        plain = base / parent / "plain" / "note.md"
        plain.parent.mkdir()
        plain.write_text("sync me")
        make_git_checkout(base)
        cfg = {"name": "source", "type": source_type, "path": str(base), "include_dirs": ["skills"]}
        original = os.scandir

        def guard(path):
            assert not Path(path).is_relative_to(repo), "entered an excluded checkout"
            return original(path)

        monkeypatch.setattr(os, "scandir", guard)
        skipped = []
        _, files = walk_source(cfg, on_skip=lambda *item: skipped.append(item), strict=strict)
        assert list(files) == [f"{parent}/plain/note.md"]
        assert skipped == [(f"{parent}/checkout", "nested git repository")]
        assert nested_repo_skip_prefixes(cfg, strict=strict) == [f"{parent}/checkout"]

    @pytest.mark.parametrize("strict", [False, True])
    def test_explicit_includes_inside_checkout_cannot_bypass_policy_and_report_once(
        self, tmp_path, strict
    ):
        repo = tmp_path / "projects" / "checkout"
        notes = repo / "notes"
        notes.mkdir(parents=True)
        (repo / ".git").write_text("gitdir: elsewhere")
        (notes / "note.md").write_text("private checkout content")
        (repo / "README.md").write_text("private checkout content")
        cfg = {
            "name": "gstack",
            "type": "generic",
            "path": str(tmp_path),
            "include_dirs": ["projects", "projects/checkout/notes"],
            "include_files": ["projects/checkout/README.md"],
        }
        skipped = []
        built = build_manifest_v2(
            "device", "Mac", [cfg], on_skip=lambda *item: skipped.append(item), strict=strict
        )
        assert built["sources"]["gstack"]["files"] == {}
        assert skipped == [("gstack:projects/checkout", "nested git repository")]
        assert nested_repo_skip_prefixes(cfg, strict=strict) == ["projects/checkout"]

    @pytest.mark.parametrize("strict", [False, True])
    def test_claude_project_checkout_is_pruned_before_entering_memory(
        self, tmp_path, monkeypatch, strict
    ):
        project = tmp_path / "projects" / "app"
        (project / "memory").mkdir(parents=True)
        make_git_checkout(project)
        original = os.scandir

        def guard(path):
            assert not Path(path).is_relative_to(project)
            return original(path)

        monkeypatch.setattr(os, "scandir", guard)
        cfg = {"name": "claude", "type": "claude", "path": str(tmp_path)}
        skipped = []
        _, files = walk_source(cfg, on_skip=lambda *item: skipped.append(item), strict=strict)
        assert files == {}
        assert skipped == [("projects/app", "nested git repository")]
        assert nested_repo_skip_prefixes(cfg, strict=strict) == ["projects/app"]

    @pytest.mark.parametrize("kind", ["file", "symlink"])
    def test_inventory_agrees_with_walker_for_non_directory_projects(self, tmp_path, kind):
        base = tmp_path / "claude"
        base.mkdir()
        if kind == "file":
            (base / "projects").write_text("not a dir")
        else:
            make_git_checkout(tmp_path / "elsewhere" / "app")
            (base / "projects").symlink_to(tmp_path / "elsewhere", target_is_directory=True)
        cfg = {"name": "claude", "type": "claude", "path": str(base)}
        assert walk_source(cfg, strict=True)[1] == {}
        assert nested_repo_skip_prefixes(cfg, strict=True) == []

    def test_inventory_reports_checkout_above_absent_include(self, tmp_path):
        make_git_checkout(tmp_path / "repo")
        cfg = {
            "name": "g",
            "type": "generic",
            "path": str(tmp_path),
            "include_dirs": ["repo/notes"],
        }
        assert nested_repo_skip_prefixes(cfg, strict=True) == ["repo"]

    @pytest.mark.parametrize("strict", [False, True])
    def test_claude_walker_omits_leaf_and_project_symlinks_in_both_modes(self, tmp_path, strict):
        base = tmp_path / "claude"
        memory = base / "projects" / "p" / "memory"
        memory.mkdir(parents=True)
        (memory / "real.md").write_text("r")
        (tmp_path / "t.md").write_text("t")
        (memory / "leaf.md").symlink_to(tmp_path / "t.md")
        (tmp_path / "ext" / "memory").mkdir(parents=True)
        (tmp_path / "ext" / "memory" / "x.md").write_text("x")
        (base / "projects" / "linked").symlink_to(tmp_path / "ext", target_is_directory=True)
        cfg = {"name": "claude", "type": "claude", "path": str(base)}
        assert sorted(walk_source(cfg, strict=strict)[1]) == ["projects/p/memory/real.md"]

    def test_walker_reports_checkout_above_an_absent_include(self, tmp_path):
        make_git_checkout(tmp_path / "repo")
        cfg = {"name": "g", "type": "generic", "path": str(tmp_path)}
        cfg["include_dirs"] = ["repo/notes"]
        skipped = []
        assert walk_source(cfg, on_skip=lambda *item: skipped.append(item), strict=True)[1] == {}
        assert skipped == [("repo", "nested git repository")]

    def test_linked_include_inside_a_checkout_reports_the_checkout(self, tmp_path):
        make_git_checkout(tmp_path / "repo")
        (tmp_path / "elsewhere").mkdir()
        (tmp_path / "repo" / "link").symlink_to(tmp_path / "elsewhere", target_is_directory=True)
        cfg = {"name": "g", "type": "generic", "path": str(tmp_path)}
        cfg["include_dirs"] = ["repo/link"]
        cfg["include_files"] = ["repo/link/f.md"]
        skipped = []
        assert walk_source(cfg, on_skip=lambda *item: skipped.append(item), strict=True)[1] == {}
        assert set(skipped) == {("repo", "nested git repository")}

    @pytest.mark.parametrize("blocked", ["unsearchable", "link"])
    def test_strict_include_below_a_blocked_path_inside_a_checkout_freezes(self, tmp_path, blocked):
        make_git_checkout(tmp_path / "repo")
        locked = tmp_path / "locked"
        locked.mkdir()
        if blocked == "unsearchable":
            (tmp_path / "repo" / "sub").mkdir()
            locked = tmp_path / "repo" / "sub"
        else:
            (tmp_path / "repo" / "sub").symlink_to(locked, target_is_directory=True)
        cfg = {"name": "g", "type": "generic", "path": str(tmp_path)}
        cfg["include_dirs"] = ["repo/sub/x"]
        skipped = []
        locked.chmod(0)
        try:
            files = walk_source(cfg, on_skip=lambda *item: skipped.append(item), strict=True)[1]
            prefixes = nested_repo_skip_prefixes(cfg, strict=True)
        finally:
            locked.chmod(0o700)
        assert files == {}
        assert skipped == [("repo", "nested git repository")]
        assert prefixes == ["repo"]

    def test_unreadable_descendant_of_a_checkout_stays_a_freeze(self, tmp_path):
        make_git_checkout(tmp_path / "repo")
        locked = tmp_path / "repo" / "secret"
        (locked / "nested" / "deep").mkdir(parents=True)
        (tmp_path / "repo" / "notes.md").write_text("n")
        cfg = {
            "name": "g",
            "type": "generic",
            "path": str(tmp_path),
            "include_dirs": ["repo/secret/nested/deep", "repo/notes.md/a/b"],
            "include_files": ["repo/secret/nested/Cookies"],
        }
        locked.chmod(0)
        try:
            files = walk_source(cfg, strict=True)[1]
            assert marker_skip_globs(cfg, strict=True) == []
            prefixes = nested_repo_skip_prefixes(cfg, strict=True)
        finally:
            locked.chmod(0o700)
        assert files == {}
        assert prefixes == ["repo"]

    def test_link_to_a_checkout_is_a_symlink_not_a_checkout(self, tmp_path):
        make_git_checkout(tmp_path / "real")
        (tmp_path / "real" / "notes").mkdir()
        (tmp_path / "real" / "notes" / "a.md").write_text("a")
        (tmp_path / "real" / "f.md").write_text("f")
        base = tmp_path / "src"
        base.mkdir()
        (base / "link").symlink_to(tmp_path / "real", target_is_directory=True)
        cfg = {"name": "g", "type": "generic", "path": str(base)}
        cfg["include_dirs"] = ["link/notes"]
        cfg["include_files"] = ["link/f.md"]
        seen = []
        assert walk_source(cfg, on_skip=lambda path, reason: seen.append(reason))[1] == {}
        assert seen and set(seen) == {"symlink"}
        assert nested_repo_skip_prefixes(cfg, strict=True) == []

    def test_incoming_path_probe_stops_at_unencodable_peer_paths(self, tmp_path):
        cfg = {"name": "g", "type": "generic", "path": str(tmp_path)}
        assert nested_repo_roots_for_paths(cfg, ["a\ud800/x.md", "b\ud800c/d/e.md"]) == []

    def test_include_below_symlinked_parent_reports_one_symlink_skip(self, tmp_path):
        (tmp_path / "real" / "notes").mkdir(parents=True)
        (tmp_path / "real" / "notes" / "a.md").write_text("a")
        base = tmp_path / "src"
        base.mkdir()
        (base / "link").symlink_to(tmp_path / "real", target_is_directory=True)
        cfg = {"name": "g", "type": "generic", "path": str(base), "include_dirs": ["link/notes"]}
        seen = []
        assert walk_source(cfg, on_skip=lambda path, reason: seen.append(reason))[1] == {}
        assert seen == ["symlink"]

    def test_incoming_path_probe_finds_checkouts_once_without_listing(self, tmp_path, monkeypatch):
        import mind_meld.manifest as manifest_module

        make_git_checkout(tmp_path / "a" / "repo")
        (tmp_path / "a" / "plain").mkdir()
        make_git_checkout(tmp_path / "linked")
        (tmp_path / "a" / "via").symlink_to(tmp_path / "linked", target_is_directory=True)
        (tmp_path / "gitlink").mkdir()
        (tmp_path / "gitlink" / ".git").write_text("gitdir: elsewhere")
        probes: list[Path] = []
        original = manifest_module._directory_is_git_repo

        def counted(directory, *args, **kwargs):
            probes.append(directory)
            return original(directory, *args, **kwargs)

        monkeypatch.setattr(manifest_module, "_directory_is_git_repo", counted)
        monkeypatch.setattr(
            os, "scandir", lambda *a: pytest.fail("the probe must not list directories")
        )
        cfg = {"name": "g", "type": "generic", "path": str(tmp_path)}
        paths = [
            "a/repo/x.md",
            "a/repo/deep/y.md",
            "a/plain/z.md",
            "a/plain/new/w.md",
            "a/via/inside.md",
            "gitlink/f.md",
            "missing/dir/f.md",
            "top.md",
            "../escape/f.md",
        ]
        assert nested_repo_roots_for_paths(cfg, paths) == ["a/repo", "gitlink"]
        assert len(probes) == len(set(probes))

    @pytest.mark.parametrize("strict", [False, True])
    @pytest.mark.parametrize("source_type", ["claude", "generic", "grok", "muse"])
    @pytest.mark.parametrize("marker", ["empty", "no-head"])
    def test_empty_or_head_less_git_dir_is_not_a_checkout(
        self, tmp_path, strict, source_type, marker
    ):
        base = tmp_path / "source"
        parent = {"claude": "projects/app/memory", "muse": "memory"}.get(source_type, "skills")
        sub = base / parent / "checkout"
        (sub / ".git").mkdir(parents=True)
        if marker == "no-head":
            (sub / ".git" / "config").write_text("[core]\n")
        (sub / "x.md").write_text("sync me")
        cfg = {"name": "source", "type": source_type, "path": str(base), "include_dirs": ["skills"]}
        skipped = []
        _, files = walk_source(cfg, on_skip=lambda *item: skipped.append(item), strict=strict)
        assert list(files) == [f"{parent}/checkout/x.md"]
        assert not any(reason == "nested git repository" for _, reason in skipped)
        assert not any("/.git/" in p or p.endswith("/.git") for p in files)
        assert nested_repo_skip_prefixes(cfg, strict=strict) == []
        assert nested_repo_roots_for_paths(cfg, [f"{parent}/checkout/x.md"]) == []

    def test_gstack_extend_stage_runs_syncs_below_empty_analytics_git_and_freezes_when_head_exists(
        self, tmp_path
    ):
        from mind_meld.config import _GSTACK_EXTEND_INCLUDE_PATTERNS

        (tmp_path / "analytics" / ".git").mkdir(parents=True)
        (tmp_path / "analytics" / "stage-runs").mkdir(parents=True)
        (tmp_path / "analytics" / "stage-runs" / "mac-a.jsonl").write_text('{"run":1}\n')
        cfg = {
            "name": "gstack-extend",
            "type": "generic",
            "path": str(tmp_path),
            "include_dirs": ["projects", "analytics/stage-runs"],
            "include_patterns": list(_GSTACK_EXTEND_INCLUDE_PATTERNS),
        }
        skipped = []
        _, files = walk_source(cfg, on_skip=lambda *item: skipped.append(item), strict=True)
        assert list(files) == ["analytics/stage-runs/mac-a.jsonl"]
        assert skipped == []
        assert nested_repo_roots_for_paths(cfg, ["analytics/stage-runs/linux-a.jsonl"]) == []

        (tmp_path / "analytics" / ".git" / "HEAD").write_text("ref: refs/heads/main\n")
        skipped.clear()
        _, files = walk_source(cfg, on_skip=lambda *item: skipped.append(item), strict=True)
        assert files == {}
        assert skipped == [("analytics", "nested git repository")]
        assert nested_repo_skip_prefixes(cfg, strict=True) == ["analytics"]
        assert nested_repo_roots_for_paths(cfg, ["analytics/stage-runs/linux-a.jsonl"]) == [
            "analytics"
        ]

    @pytest.mark.parametrize("strict", [False, True])
    @pytest.mark.parametrize("marker", ["head-file", "head-symlink", "git-file"])
    def test_real_markers_freeze_without_entering_checkout(
        self, tmp_path, monkeypatch, strict, marker
    ):
        repo = tmp_path / "skills" / "checkout"
        repo.mkdir(parents=True)
        if marker == "head-file":
            make_git_checkout(repo)
        elif marker == "head-symlink":
            (repo / ".git").mkdir()
            (repo / ".git" / "HEAD").symlink_to("refs/heads/main")
        else:
            (repo / ".git").write_text("gitdir: /private/git-worktree")
        (repo / "note.md").write_text("must not read")
        cfg = {
            "name": "codex",
            "type": "generic",
            "path": str(tmp_path),
            "include_dirs": ["skills"],
        }
        original = os.scandir

        def guard(path):
            assert not Path(path).is_relative_to(repo), "entered an excluded checkout"
            return original(path)

        monkeypatch.setattr(os, "scandir", guard)
        skipped = []
        _, files = walk_source(cfg, on_skip=lambda *item: skipped.append(item), strict=strict)
        assert files == {}
        assert skipped == [("skills/checkout", "nested git repository")]
        assert nested_repo_skip_prefixes(cfg, strict=strict) == ["skills/checkout"]
        assert nested_repo_roots_for_paths(cfg, ["skills/checkout/note.md"]) == ["skills/checkout"]

    def test_unreadable_git_head_probe_refuses_strict_and_fails_closed_permissive(
        self, tmp_path, monkeypatch
    ):
        directory = tmp_path / "docs"
        (directory / ".git").mkdir(parents=True)
        (directory / "note.md").write_text("content")
        original = Path.lstat

        def denied(path):
            if path == directory / ".git" / "HEAD":
                raise PermissionError(errno.EACCES, "denied")
            return original(path)

        monkeypatch.setattr(Path, "lstat", denied)
        cfg = {"name": "notes", "type": "generic", "path": str(tmp_path), "include_dirs": ["docs"]}
        with pytest.raises(SnapshotError, match="could not check for a nested git repository"):
            walk_generic_source(cfg, strict=True)
        assert nested_repo_skip_prefixes(cfg) == ["docs"]
        assert walk_generic_source(cfg) == {}
        assert nested_repo_roots_for_paths(cfg, ["docs/x.md"]) == ["docs"]
        assert list((directory / ".git").iterdir()) == []

    @pytest.mark.parametrize("strict", [False, True])
    @pytest.mark.parametrize("source_type", ["claude", "generic", "grok", "muse"])
    @pytest.mark.parametrize("name", [".GIT", ".Git"])
    def test_case_variant_git_directory_never_publishes_its_contents(
        self, tmp_path, strict, source_type, name
    ):
        # APFS finds a HEAD-less ``.GIT`` for the ``.git`` lookup, so it is no
        # checkout; its contents must still stay local, as pull drops them.
        base = tmp_path / "source"
        parent = {"claude": "projects/app/memory", "muse": "memory"}.get(source_type, "skills")
        sub = base / parent / "checkout"
        (sub / name).mkdir(parents=True)
        (sub / name / "config").write_text("[remote]\n")
        (sub / "x.md").write_text("sync me")
        cfg = {"name": "source", "type": source_type, "path": str(base), "include_dirs": ["skills"]}
        _, files = walk_source(cfg, strict=strict)
        assert list(files) == [f"{parent}/checkout/x.md"]
        assert _is_excluded(f"{parent}/checkout/{name}/config")


class TestWalkGenericSource:
    def _make_source(self, tmp_path: Path) -> tuple[Path, dict[str, Any]]:
        """Create a generic source directory with include_dirs and include_files."""
        base = tmp_path / "generic_source"
        base.mkdir()
        # include_dirs: projects/
        projects = base / "projects"
        projects.mkdir()
        sub = projects / "myproject"
        sub.mkdir()
        (sub / "data.yaml").write_text("key: value")
        (projects / "top.txt").write_text("top-level in projects")
        # include_files at root
        (base / "config.yaml").write_text("setting: true")
        # A dir not in include_dirs
        other = base / "other"
        other.mkdir()
        (other / "secret.txt").write_text("should not appear")
        # A root-level file not in include_files
        (base / "random.txt").write_text("should not appear")

        config = {
            "name": "test_generic",
            "path": str(base),
            "type": "generic",
            "include_dirs": ["projects"],
            "include_files": ["config.yaml"],
        }
        return base, config

    def test_walks_include_dirs_recursively_and_include_files_only(self, tmp_path):
        base, config = self._make_source(tmp_path)
        files = walk_generic_source(config)
        # Recursive under include_dirs, plus root include_files; nothing from
        # other/ or root files outside include_files.
        assert set(files) == {"projects/myproject/data.yaml", "projects/top.txt", "config.yaml"}

    def test_applies_excluded_patterns(self, tmp_path):
        base = tmp_path / "src"
        base.mkdir()
        projects = base / "projects"
        projects.mkdir()
        (projects / "good.txt").write_text("ok")
        (projects / ".DS_Store").write_text("junk")

        config = {
            "path": str(base),
            "include_dirs": ["projects"],
            "include_files": [],
        }
        files = walk_generic_source(config)
        paths = set(files.keys())
        assert "projects/good.txt" in paths
        assert "projects/.DS_Store" not in paths

    def test_returns_empty_when_source_dir_missing(self, tmp_path):
        config = {
            "path": str(tmp_path / "nonexistent"),
            "include_dirs": ["projects"],
            "include_files": ["config.yaml"],
        }
        files = walk_generic_source(config)
        assert files == {}

    def test_respects_max_file_size(self, tmp_path):
        base = tmp_path / "src"
        base.mkdir()
        data_dir = base / "data"
        data_dir.mkdir()
        (data_dir / "small.txt").write_text("small")
        (data_dir / "big.bin").write_bytes(b"x" * 500)

        config = {
            "path": str(base),
            "include_dirs": ["data"],
            "include_files": [],
        }
        skipped: list[tuple[str, str]] = []
        files = walk_generic_source(
            config, max_file_size=100, on_skip=lambda p, r: skipped.append((p, r))
        )
        assert "data/small.txt" in files
        assert "data/big.bin" not in files
        assert len(skipped) == 1
        assert "big.bin" in skipped[0][0]


class TestWalkGenericSourceDedup:
    """Group 7 preflight #2 + D6: dedup collected_paths by (st_dev, st_ino).

    When an `include_files` entry sits inside an `include_dirs` directory,
    the same on-disk file lands in `collected_paths` twice. Pre-fix, that
    double-hashed the file (wasted CPU). On case-insensitive volumes
    (APFS default) with case-mismatched config, it produced two distinct
    rel keys for one inode (a real correctness bug — manifest invariant
    violation). Filesystem identity dedup closes both.
    """

    def test_overlap_via_include_files_inside_include_dirs(self, tmp_path):
        base = tmp_path / "src"
        base.mkdir()
        projects = base / "projects"
        projects.mkdir()
        (projects / "notes.md").write_text("hello")

        config = {
            "path": str(base),
            "include_dirs": ["projects"],
            "include_files": ["projects/notes.md"],
        }
        files = walk_generic_source(config)
        assert list(files.keys()) == ["projects/notes.md"]

    def test_overlap_records_file_only_once(self, tmp_path):
        """Confirm dedup happens at the inode level via on_skip side-effect."""
        base = tmp_path / "src"
        base.mkdir()
        projects = base / "projects"
        projects.mkdir()
        (projects / "notes.md").write_text("hello")

        skip_calls: list[tuple[str, str]] = []
        config = {
            "path": str(base),
            "include_dirs": ["projects"],
            "include_files": ["projects/notes.md"],
        }
        files = walk_generic_source(config, on_skip=lambda p, r: skip_calls.append((p, r)))
        # Dedup short-circuits BEFORE _record_file is called twice.
        # No skip should fire (file is below default max_file_size).
        assert files == {
            "projects/notes.md": files["projects/notes.md"],
        }
        assert skip_calls == []

    def test_no_overlap_no_change(self, tmp_path):
        """Dedup is a no-op when there's no overlap."""
        base = tmp_path / "src"
        base.mkdir()
        projects = base / "projects"
        projects.mkdir()
        (projects / "a.md").write_text("a")
        (base / "config.yaml").write_text("x")

        config = {
            "path": str(base),
            "include_dirs": ["projects"],
            "include_files": ["config.yaml"],
        }
        files = walk_generic_source(config)
        assert "projects/a.md" in files
        assert "config.yaml" in files

    def test_symlink_to_already_walked_file_is_not_published(self, tmp_path):
        """A symlink is local routing, never a manifest entry.

        The real file remains eligible even though the symlink sorts before
        it. Publishing the alias would make another machine write through or
        replace a local link during pull.
        """
        base = tmp_path / "src"
        base.mkdir()
        projects = base / "projects"
        projects.mkdir()
        (projects / "real.md").write_text("hello")
        # Symlink in same dir pointing at the file.
        (projects / "alias.md").symlink_to(projects / "real.md")

        config = {
            "path": str(base),
            "include_dirs": ["projects"],
            "include_files": [],
        }
        files = walk_generic_source(config)
        rels = [k for k in files if k.endswith((".md",))]
        assert len(rels) == 1
        assert rels[0] == "projects/real.md"

    def test_symlinked_include_file_is_not_published(self, tmp_path):
        base = tmp_path / "src"
        base.mkdir()
        target = tmp_path / "managed-agents.md"
        target.write_text("managed")
        (base / "AGENTS.md").symlink_to(target)

        files = walk_generic_source(
            {"path": str(base), "include_dirs": [], "include_files": ["AGENTS.md"]}
        )

        assert files == {}

    def test_symlinked_include_directory_is_not_walked(self, tmp_path):
        base = tmp_path / "src"
        base.mkdir()
        managed = tmp_path / "managed-skills"
        managed.mkdir()
        (managed / "SKILL.md").write_text("managed")
        (base / "skills").symlink_to(managed, target_is_directory=True)

        files = walk_generic_source(
            {"path": str(base), "include_dirs": ["skills"], "include_files": []}
        )

        assert files == {}

    def test_symlink_omission_does_not_mint_a_tombstone(self, tmp_path):
        """The push consumer filter preserves a peer's real-file entry.

        This models an existing explicit source configuration, before its
        default exclude globs have been migrated.
        """
        from datetime import datetime, timedelta, timezone

        from mind_meld import core

        base = tmp_path / "codex"
        base.mkdir()
        target = tmp_path / "managed-agents.md"
        target.write_text("managed")
        (base / "AGENTS.md").symlink_to(target)
        recent_iso = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
        remote = {
            "sources": {"codex": {"files": {"AGENTS.md": {"sha256": "a"}}}},
            "tombstones": {
                "codex:AGENTS.md": {"deleted_at": recent_iso},
                "codex:real.md": {"deleted_at": recent_iso},
                "legacy.md": {"deleted_at": recent_iso},
            },
        }

        filtered = core._filter_symlinked_paths(
            remote, [{"name": "codex", "path": str(base), "type": "generic"}]
        )
        tombstones = generate_tombstones({"sources": {"codex": {"files": {}}}}, filtered, "me")

        assert "codex:AGENTS.md" not in tombstones
        assert "codex:real.md" in tombstones
        assert "legacy.md" in tombstones
        assert "codex:AGENTS.md" not in filtered["tombstones"]
        assert "codex:real.md" in filtered["tombstones"]
        assert "legacy.md" in filtered["tombstones"]


class TestWalkSource:
    def test_claude_type_dispatches_to_walk_claude_source(self, tmp_path):
        claude = tmp_path / ".claude"
        memory = claude / "projects" / "-foo" / "memory"
        memory.mkdir(parents=True)
        (memory / "note.md").write_text("hello")

        config = {"name": "claude", "path": str(claude), "type": "claude"}
        base_path, files = walk_source(config)
        assert "projects/-foo/memory/note.md" in files
        assert base_path == str(claude.resolve())

    def test_generic_type_dispatches_to_walk_generic_source(self, tmp_path):
        base = tmp_path / "generic"
        data = base / "data"
        data.mkdir(parents=True)
        (data / "file.txt").write_text("content")
        (base / "config.yaml").write_text("key: val")

        config = {
            "name": "test",
            "path": str(base),
            "type": "generic",
            "include_dirs": ["data"],
            "include_files": ["config.yaml"],
        }
        base_path, files = walk_source(config)
        assert "data/file.txt" in files
        assert "config.yaml" in files
        assert base_path == str(base.resolve())

    def test_unknown_type_raises_manifest_error(self, tmp_path):
        base = tmp_path / "src"
        base.mkdir()
        config = {"name": "bad", "path": str(base), "type": "unknown_type"}
        with pytest.raises(ManifestError, match="unknown source type"):
            walk_source(config)

    def test_grok_type_dispatches_to_walk_grok_source(self, tmp_path):
        grok = tmp_path / ".grok"
        skill = grok / "skills" / "my-review"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("review")
        (grok / "auth.json").write_text("secret")

        config = {"name": "grok", "path": str(grok), "type": "grok"}
        base_path, files = walk_source(config)
        assert "skills/my-review/SKILL.md" in files
        assert "auth.json" not in files
        assert base_path == str(grok.resolve())


class TestWalkGrokSource:
    def _mixed_home(self, tmp_path: Path) -> Path:
        home = tmp_path / ".grok"
        (home / "sessions" / "encoded").mkdir(parents=True)
        (home / "sessions" / "encoded" / "updates.jsonl").write_text("{}\n")
        (home / "sessions" / "encoded" / "chat_history.jsonl").write_text("prompt\n")
        (home / "memory-v2" / "global" / "topics").mkdir(parents=True)
        (home / "memory-v2" / "global" / "topics" / "a.md").write_text("topic\n")
        (home / "memory-v2" / "global" / "MEMORY.md").write_text("index\n")
        (home / "memory-v2" / "global" / "memory_state.sqlite").write_bytes(b"sqlite")
        (home / "memory-v2" / "workspaces" / "w" / "archive").mkdir(parents=True)
        (home / "memory-v2" / "workspaces" / "w" / "archive" / "old.md").write_text("archived\n")
        (home / "plugins" / "p").mkdir(parents=True)
        (home / "plugins" / "p" / "plugin.json").write_text("{}\n")
        (home / "hooks").mkdir()
        (home / "hooks" / "h.sh").write_text("#!/bin/sh\n")
        (home / "auth.json").write_text("secret")
        (home / "config.toml").write_text("key = 1")
        (home / "trusted_folders.toml").write_text("")
        (home / "logs").mkdir()
        (home / "logs" / "app.log").write_text("log")
        (home / "worktrees").mkdir()
        (home / "marketplace-cache").mkdir()
        vendor = home / "bundled" / "skills" / "vendor"
        vendor.mkdir(parents=True)
        (vendor / "SKILL.md").write_text("shipped")
        skill = home / "skills" / "my-review"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("mine")
        (home / "commands").mkdir()
        (home / "commands" / "ship.md").write_text("ship")
        (home / "rules").mkdir()
        (home / "rules" / "house.md").write_text("rule")
        generated = home / "skills" / "gstack-review"
        generated.mkdir()
        (generated / "SKILL.md").write_text("generated")
        return home

    def test_mixed_fixture_uploads_only_allowlisted_files(self, tmp_path):
        from mind_meld.config import get_default_source

        home = self._mixed_home(tmp_path)
        src = get_default_source("grok")
        assert src is not None
        src["path"] = str(home)
        files = walk_grok_source(src)
        assert set(files) == {
            "skills/my-review/SKILL.md",
            "commands/ship.md",
            "rules/house.md",
            "memory-v2/global/topics/a.md",
        }
        assert "memory-v2/global/MEMORY.md" not in files
        assert "memory-v2/global/memory_state.sqlite" not in files
        assert "memory-v2/workspaces/w/archive/old.md" not in files
        assert "plugins/p/plugin.json" not in files
        assert "hooks/h.sh" not in files

    def test_nested_dir_symlink_into_sessions_is_not_walked(self, tmp_path):
        home = tmp_path / ".grok"
        sessions = home / "sessions" / "encoded"
        sessions.mkdir(parents=True)
        (sessions / "chat_history.jsonl").write_text("prompt\n")
        skills = home / "skills"
        skills.mkdir()
        (skills / "evil").symlink_to(sessions, target_is_directory=True)
        files = walk_grok_source({"path": str(home), "type": "grok"})
        assert files == {}

    @pytest.mark.parametrize(
        "target_rel,is_dir",
        [
            ("sessions", True),
            ("config.toml", False),
            ("auth.json", False),
            ("memory-v2", True),
            ("plugins", True),
        ],
    )
    def test_nested_skills_symlink_to_forbidden_target_uploads_zero_files(
        self, tmp_path, target_rel, is_dir
    ):
        home = tmp_path / ".grok"
        target = home / target_rel
        if is_dir:
            target.mkdir(parents=True)
            (target / "secret.txt").write_text("secret\n")
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("secret\n")
        skills = home / "skills"
        skills.mkdir()
        (skills / "link").symlink_to(target, target_is_directory=is_dir)
        manifest = build_manifest_v2(
            "dev1",
            "Mac",
            [{"name": "grok", "path": str(home), "type": "grok"}],
            strict=True,
        )
        assert manifest["sources"]["grok"]["files"] == {}

    def test_symlinked_include_dir_is_not_walked(self, tmp_path):
        home = tmp_path / ".grok"
        home.mkdir()
        target = tmp_path / "sessions"
        target.mkdir()
        (target / "chat_history.jsonl").write_text("prompt\n")
        (home / "skills").symlink_to(target, target_is_directory=True)
        files = walk_grok_source({"path": str(home), "type": "grok"})
        assert files == {}

    @pytest.mark.parametrize("forbidden_rel", ["auth.json", "sessions/encoded/updates.jsonl"])
    def test_hardlink_to_forbidden_file_is_not_walked(self, tmp_path, forbidden_rel):
        home = tmp_path / ".grok"
        target = home / forbidden_rel
        target.parent.mkdir(parents=True)
        target.write_text("secret")
        skills = home / "skills"
        skills.mkdir()
        (skills / "copied-secret").hardlink_to(target)

        skipped: list[tuple[str, str]] = []
        files = walk_grok_source(
            {"path": str(home), "type": "grok"},
            on_skip=lambda path, reason: skipped.append((path, reason)),
        )

        assert files == {}
        assert skipped == [(str(skills / "copied-secret"), "hardlink")]

    def test_missing_dirs_are_a_noop(self, tmp_path):
        home = tmp_path / ".grok"
        home.mkdir()
        files = walk_grok_source({"path": str(home), "type": "grok"})
        assert files == {}

    def test_root_stat_error_strict_raises_snapshot_error_and_non_strict_returns_empty(
        self, tmp_path, monkeypatch
    ):
        import errno
        import os

        from mind_meld.errors import SnapshotError

        home = tmp_path / ".grok"
        (home / "skills" / "my-review").mkdir(parents=True)
        (home / "skills" / "my-review" / "SKILL.md").write_text("mine\n")
        resolved_home = home.resolve()
        real_stat = os.stat

        def patched_stat(p, *args, **kwargs):
            try:
                is_home = Path(p) == resolved_home
            except TypeError:
                is_home = False
            if is_home:
                raise PermissionError(errno.EACCES, "Permission denied", str(home))
            return real_stat(p, *args, **kwargs)

        monkeypatch.setattr(os, "stat", patched_stat)
        with pytest.raises(SnapshotError, match="could not be read"):
            walk_grok_source(
                {"name": "grok", "path": str(home), "type": "grok"},
                strict=True,
            )
        assert walk_grok_source({"name": "grok", "path": str(home), "type": "grok"}) == {}


class TestBuildManifestV2:
    def _make_claude_dir(self, tmp_path: Path) -> Path:
        d = tmp_path / ".claude"
        memory = d / "projects" / "-myapp" / "memory"
        memory.mkdir(parents=True)
        (memory / "role.md").write_text("Data scientist")
        return d

    def _make_generic_dir(self, tmp_path: Path) -> Path:
        d = tmp_path / ".gstack"
        projects = d / "projects"
        projects.mkdir(parents=True)
        (projects / "state.yaml").write_text("active: true")
        (d / "config.yaml").write_text("version: 1")
        return d

    def test_multiple_sources(self, tmp_path):
        claude = self._make_claude_dir(tmp_path)
        gstack = self._make_generic_dir(tmp_path)
        sources = [
            {"name": "claude", "path": str(claude), "type": "claude"},
            {
                "name": "gstack",
                "path": str(gstack),
                "type": "generic",
                "include_dirs": ["projects"],
                "include_files": ["config.yaml"],
            },
        ]
        m = build_manifest_v2("dev1", "Mac", sources)
        # Track 1B: sources-only, no top-level "files" mirror.
        assert "files" not in m
        assert len(m["sources"]) == 2
        assert "claude" in m["sources"]
        assert "gstack" in m["sources"]
        assert all("base_path" in src for src in m["sources"].values())
        # Claude source contains only synced-subdir paths.
        assert all(key.startswith("projects/") for key in m["sources"]["claude"]["files"])
        # gstack should have 2 files (projects/state.yaml + config.yaml)
        assert len(m["sources"]["gstack"]["files"]) == 2
        # claude should have 1 file
        assert len(m["sources"]["claude"]["files"]) == 1

    def test_manifest_has_device_info(self, tmp_path):
        claude = self._make_claude_dir(tmp_path)
        sources = [{"name": "claude", "path": str(claude), "type": "claude"}]
        m = build_manifest_v2("dev-x", "Laptop", sources)
        assert m["device_id"] == "dev-x"
        assert m["device_name"] == "Laptop"
        assert "timestamp" in m


class TestNormalizeManifest:
    def test_v2_manifest_passes_through(self):
        m = {
            "device_id": "a",
            "files": {"x.md": {"sha256": "aaa"}},
            "sources": {
                "claude": {
                    "base_path": "/home/.claude",
                    "files": {"x.md": {"sha256": "aaa"}},
                }
            },
        }
        result = normalize_manifest(m)
        assert result is m  # same object, not a copy
        assert result["sources"]["claude"]["base_path"] == "/home/.claude"

    def test_v1_manifest_wrapped_as_claude_source(self):
        m = {
            "device_id": "a",
            "base_path": "/home/.claude",
            "files": {
                "projects/-foo/memory/role.md": {"sha256": "aaa", "size": 10},
            },
        }
        result = normalize_manifest(m)
        assert "sources" in result
        assert "claude" in result["sources"]
        assert (
            result["sources"]["claude"]["files"]["projects/-foo/memory/role.md"]["sha256"] == "aaa"
        )

    def test_preserves_base_path_from_v1(self):
        m = {
            "device_id": "b",
            "base_path": "/custom/path/.claude",
            "files": {},
        }
        result = normalize_manifest(m)
        assert result["sources"]["claude"]["base_path"] == "/custom/path/.claude"

    def test_v1_without_base_path_defaults_to_empty(self):
        m = {"device_id": "c", "files": {"a.md": {"sha256": "x"}}}
        result = normalize_manifest(m)
        assert result["sources"]["claude"]["base_path"] == ""


class TestCanonicalForConflict:
    @pytest.mark.parametrize(
        ("conflict_name", "canonical_name"),
        [
            ("user_role.sync-conflict-20260421-143055-a1b2c3d4.md", "user_role.md"),
            ("user_role.sync-conflict-20260421-143055-a1b2c3d4-7f9a.md", "user_role.md"),
            ("user_role.sync-conflict-20260421-143055-v1-a1b2c3d4.md", "user_role.md"),
            ("user_role.sync-conflict-v0-20260421-143055-a1b2c3d4.md", "user_role.md"),
            ("README.sync-conflict-20260421-143055-a1b2c3d4", "README"),
            (".config.sync-conflict-20260421-143055-a1b2c3d4", ".config"),
            ("archive.tar.sync-conflict-20260421-143055-a1b2c3d4.gz", "archive.tar.gz"),
            (
                "notes.sync-conflict-log.sync-conflict-20260421-143055-v1-devA1234.md",
                "notes.sync-conflict-log.md",
            ),
            ("notes[1].sync-conflict-20260421-143055-v1-devA1234.md", "notes[1].md"),
            ("notes.sync-conflict-20260421-143055-v1-devA1234.", "notes."),
            ("....sync-conflict-20260421-143055-v1-devA1234", "..."),
            ("plain.md", "plain.md"),
        ],
    )
    def test_reconstructs_owner_from_final_infix(
        self, conflict_name: str, canonical_name: str
    ) -> None:
        parent = Path("/x")
        assert _canonical_for_conflict(parent / conflict_name) == parent / canonical_name

    @pytest.mark.parametrize(
        "conflict_name",
        [
            ".sync-conflict-20260421-143055-v1-devA1234",
            ".sync-conflict-20260421-143055-v1-devA1234.",
            "..sync-conflict-20260421-143055-v1-devA1234",
            "..sync-conflict-20260421-143055-v1-devA1234.",
            "...sync-conflict-20260421-143055-v1-devA1234",
        ],
    )
    def test_invalid_reconstruction_is_ownerless(self, conflict_name: str) -> None:
        cpath = Path("/x") / conflict_name
        assert is_conflict_filename(conflict_name)
        assert _canonical_for_conflict(cpath) is None


class TestIsConflictFilename:
    def test_happy_path_with_extension(self):
        assert is_conflict_filename("notes.sync-conflict-20260422-120000-abc12345.md")

    def test_happy_path_extensionless(self):
        # conflict_filename() emits no trailing extension when canonical has none
        # (e.g., a top-level README). Pattern must still match.
        assert is_conflict_filename("README.sync-conflict-20260422-120000-abc12345")

    def test_false_positive_guard_no_digits(self):
        # User file that happens to contain ".sync-conflict-" but no timestamp.
        assert not is_conflict_filename("notes.sync-conflict-log.md")

    def test_false_positive_guard_word_after_infix(self):
        assert not is_conflict_filename("foo.sync-conflict-abc.md")

    def test_canonical_file_not_excluded(self):
        assert not is_conflict_filename("foo.md")

    def test_empty_string(self):
        assert is_conflict_filename("") is False

    def test_infix_alone_without_suffix(self):
        # ".sync-conflict-" with nothing after
        assert not is_conflict_filename("foo.sync-conflict-")

    def test_false_positive_guard_short_digits(self):
        # Cross-model adversarial catch: previous loose pattern matched
        # `notes.sync-conflict-2024-summary.md` (only 4 digits before dash).
        # Strict 8+6-digit timestamp pattern eliminates this class.
        assert not is_conflict_filename("notes.sync-conflict-2024-summary.md")
        assert not is_conflict_filename("notes.sync-conflict-1-a.md")

    def test_pattern_constant_matches_documented_format(self):
        # Lock the pattern so accidental edits to CONFLICT_PATTERN that drop
        # the strict timestamp anchor fail loudly.
        assert CONFLICT_PATTERN == (
            "*.sync-conflict-[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]-"
            "[0-9][0-9][0-9][0-9][0-9][0-9]-*"
        )


class TestParseConflictCreatedAt:
    """A1–A12: filename birth-time parser and v1 era marker."""

    EXPECTED = datetime(2026, 9, 3, 15, 17, 47, tzinfo=timezone.utc)

    def test_unprefixed_post_inversion(self):
        got = parse_conflict_created_at("a.sync-conflict-20260903-151747-deadbeef.md")
        assert got == self.EXPECTED

    def test_v0_prefix_tolerated(self):
        got = parse_conflict_created_at("a.sync-conflict-v0-20260903-151747-deadbeef.md")
        assert got == self.EXPECTED

    def test_v1_after_timestamp(self):
        name = "a.sync-conflict-20260903-151747-v1-deadbeef.md"
        assert parse_conflict_created_at(name) == self.EXPECTED
        assert is_v1_conflict_filename(name)

    def test_v1_with_rand4_suffix(self):
        name = "a.sync-conflict-20260903-151747-v1-deadbeef-ab12.md"
        assert parse_conflict_created_at(name) == self.EXPECTED
        assert is_v1_conflict_filename(name)

    def test_extensionless(self):
        assert (
            parse_conflict_created_at("README.sync-conflict-20260903-151747-deadbeef")
            == self.EXPECTED
        )

    def test_digit_shaped_invalid_date_returns_none(self):
        assert parse_conflict_created_at("a.sync-conflict-20261345-999999-deadbeef.md") is None

    def test_garbage_digits_return_none(self):
        assert parse_conflict_created_at("a.sync-conflict-99999999-999999-x.md") is None

    def test_non_conflict_returns_none(self):
        assert parse_conflict_created_at("notes.md") is None

    def test_double_infix_parses_last(self):
        name = "notes.sync-conflict-log.sync-conflict-20260101-000000-abcd1234.md"
        assert parse_conflict_created_at(name) == datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)

    def test_parsed_as_utc_not_local(self):
        got = parse_conflict_created_at("a.sync-conflict-20260903-151747-deadbeef.md")
        assert got is not None
        assert got.tzinfo is timezone.utc
        assert got == datetime(2026, 9, 3, 15, 17, 47, tzinfo=timezone.utc)

    def test_v1_shape_stays_excluded_and_device_parsable(self):
        name = "a.sync-conflict-20260903-151747-v1-deadbeef.md"
        assert is_conflict_filename(name)
        assert not is_pre_inversion_conflict_filename(name)
        assert _is_excluded("memory/" + name)
        assert parse_conflict_device_short(name) == "deadbeef"

    def test_v1_as_prefix_is_not_a_conflict_filename(self):
        """Regression: a v0-style prefix would un-exclude the copy."""
        prefix = "a.sync-conflict-v1-20260903-151747-deadbeef.md"
        assert not is_conflict_filename(prefix)
        assert not _is_excluded("memory/" + prefix)
        assert not is_v1_conflict_filename(prefix)


class TestMarkerSkipGlobs:
    """Track 47A: directories containing `.extend-root` drop out of sync."""

    def test_permissive_marker_scan_skips_unreadable_sibling(self, tmp_path, monkeypatch):
        import mind_meld.manifest as m

        base = tmp_path / "codex"
        marked = base / "skills" / "new-skill"
        marked.mkdir(parents=True)
        (marked / MARKER_SKIP_NAME).write_text("gstack-extend")
        bad = base / "skills" / "blocked"
        bad.mkdir()
        real_scandir = os.scandir

        def boom(path):
            if Path(path) == bad:
                raise PermissionError("denied")
            return real_scandir(path)

        monkeypatch.setattr(m.os, "scandir", boom)
        cfg = {
            "name": "codex",
            "path": str(base),
            "type": "generic",
            "include_dirs": ["skills"],
        }
        assert marker_skip_globs(cfg) == ["skills/new-skill"]

    def test_marked_dir_children_are_not_enumerated(self, tmp_path, monkeypatch):
        import mind_meld.manifest as m

        base = tmp_path / "codex"
        marked = base / "skills" / "new-skill"
        private = marked / "private"
        private.mkdir(parents=True)
        (marked / MARKER_SKIP_NAME).write_text("gstack-extend")
        scanned = []
        real_scandir = os.scandir

        def tracking(path):
            scanned.append(Path(path))
            return real_scandir(path)

        monkeypatch.setattr(m.os, "scandir", tracking)
        cfg = {
            "name": "codex",
            "path": str(base),
            "type": "generic",
            "include_dirs": ["skills"],
        }
        assert marker_skip_globs(cfg, strict=True) == ["skills/new-skill"]
        assert private not in scanned

    def test_walker_skips_marked_dir_keeps_unmarked(self, tmp_path: Path):
        base = tmp_path / "codex"
        marked = base / "skills" / "new-skill"
        marked.mkdir(parents=True)
        (marked / MARKER_SKIP_NAME).write_text("gstack-extend")
        (marked / "SKILL.md").write_text("generated")
        unmarked = base / "skills" / "my-own"
        unmarked.mkdir(parents=True)
        (unmarked / "SKILL.md").write_text("hand-authored")
        cfg = {
            "name": "codex",
            "path": str(base),
            "type": "generic",
            "include_dirs": ["skills"],
        }
        assert marker_skip_globs(cfg) == ["skills/new-skill"]
        paths = set(walk_generic_source(cfg).keys())
        assert "skills/my-own/SKILL.md" in paths
        assert "skills/new-skill/SKILL.md" not in paths
        assert "skills/new-skill/.extend-root" not in paths

    def test_no_include_dirs_returns_empty(self):
        assert marker_skip_globs({"name": "claude", "path": "~/.claude", "type": "claude"}) == []

    @pytest.mark.parametrize("configured", ["skills/", "./skills", "skills"])
    def test_include_root_exemption_survives_unnormalized_config(
        self, tmp_path: Path, configured: str
    ):
        """`include_dirs` entries are never validated or normalized.

        A trailing slash or a `./` prefix must not defeat the include-root
        exemption: `rel_dir` comes from `as_posix()`, `dir_name` is raw
        config, and a mismatch turns the whole configured tree into a skip
        prefix — silently dropping hand-authored files out of sync.
        (Greptile review, PR #161.)
        """
        base = tmp_path / "codex"
        skills = base / "skills"
        skills.mkdir(parents=True)
        (skills / MARKER_SKIP_NAME).write_text("misplaced")
        mine = skills / "my-own"
        mine.mkdir()
        (mine / "SKILL.md").write_text("hand-authored")
        cfg = {
            "name": "codex",
            "path": str(base),
            "type": "generic",
            "include_dirs": [configured],
        }
        assert marker_skip_globs(cfg) == []
        assert "skills/my-own/SKILL.md" in walk_generic_source(cfg)

    def test_literal_star_directory_is_a_prefix_not_a_glob(self, tmp_path: Path):
        """A marker under a directory named ``*`` must not exclude siblings."""
        from mind_meld.manifest import _under_skip_prefix

        base = tmp_path / "gstack"
        starred = base / "projects" / "*"
        starred.mkdir(parents=True)
        (starred / MARKER_SKIP_NAME).write_text("planted")
        (base / "projects" / "myapp").mkdir(parents=True)
        (base / "projects" / "myapp" / "role.md").write_text("keep")
        cfg = {
            "name": "gstack",
            "path": str(base),
            "type": "generic",
            "include_dirs": ["projects"],
        }
        prefixes = marker_skip_globs(cfg)
        assert prefixes == ["projects/*"]
        assert _under_skip_prefix("projects/*/SKILL.md", prefixes)
        assert not _under_skip_prefix("projects/myapp/role.md", prefixes)
        files = walk_generic_source(cfg)
        assert "projects/myapp/role.md" in files
        assert "projects/*/SKILL.md" not in files


class TestBrowserProfileMarker94A:
    """Track 94A: a directory holding `Local State` is a browser profile and stays local."""

    @staticmethod
    def _write(base: Path, *rels: str) -> None:
        for rel in rels:
            path = base / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("x")

    @staticmethod
    def _gstack(base: Path, *, allowlist: bool = True) -> dict[str, Any]:
        source = get_default_source("gstack")
        assert source is not None
        source["path"] = str(base)
        if not allowlist:
            del source["include_patterns"]
        return source

    def test_marker_is_chromiums_user_data_file(self):
        assert BROWSER_PROFILE_MARKER == "Local State"

    def test_profile_under_designs_is_skipped_by_marker_not_by_type(self, tmp_path: Path):
        design = "projects/acme/designs/track-17f"
        self._write(
            tmp_path,
            f"{design}/chrome-profile/Local State",
            f"{design}/chrome-profile/Default/Login Data",
            # Document types the allowlist admits: only the marker drops them.
            f"{design}/chrome-profile/Default/Extensions/x/1.0/manifest.json",
            f"{design}/chrome-profile/Default/Extensions/x/1.0/icon.png",
            f"{design}/finalized.html",
            f"{design}/notes.md",
        )
        source = self._gstack(tmp_path)
        assert marker_skip_globs(source) == [f"{design}/chrome-profile"]
        assert set(walk_generic_source(source)) == {
            f"{design}/finalized.html",
            f"{design}/notes.md",
        }

    def test_profiles_under_pair_review_branches_are_skipped(self, tmp_path: Path):
        runtime = "projects/p/pair-review/branches/feat/runtime"
        self._write(
            tmp_path,
            f"{runtime}/signed-profile/Local State",
            f"{runtime}/signed-profile/Default/Login Data",
            f"{runtime}/desktop/.dev/user-data/Local State",
            f"{runtime}/desktop/.dev/user-data/Default/Cookies",
            "projects/p/pair-review/branches/feat/report.md",
        )
        source = self._gstack(tmp_path, allowlist=False)
        assert marker_skip_globs(source) == [
            f"{runtime}/desktop/.dev/user-data",
            f"{runtime}/signed-profile",
        ]
        assert set(walk_generic_source(source)) == {
            "projects/p/pair-review/branches/feat/report.md"
        }

    def test_no_folder_name_is_hard_coded(self, tmp_path: Path):
        self._write(tmp_path, "projects/p/chrome-profile/Default/Preferences")
        self._write(
            tmp_path, "projects/p/dir-marker/Local State/inside.txt", "projects/p/dir-marker/k.txt"
        )
        self._write(tmp_path, "projects/p/link-marker/real.txt", "projects/p/link-marker/k.txt")
        os.symlink(
            tmp_path / "projects/p/link-marker/real.txt",
            tmp_path / "projects/p/link-marker/Local State",
        )
        source = self._gstack(tmp_path, allowlist=False)
        assert marker_skip_globs(source) == []
        kept = set(walk_generic_source(source))
        assert "projects/p/chrome-profile/Default/Preferences" in kept
        assert "projects/p/dir-marker/Local State/inside.txt" in kept
        assert "projects/p/dir-marker/k.txt" in kept
        assert "projects/p/link-marker/k.txt" in kept

    def test_every_generic_source_honors_the_marker(self, tmp_path: Path):
        self._write(
            tmp_path,
            "skills/x/browser/Local State",
            "skills/x/browser/Default/Cookies",
            "skills/x/SKILL.md",
        )
        source = get_default_source("codex")
        assert source is not None
        source["path"] = str(tmp_path)
        assert marker_skip_globs(source) == ["skills/x/browser"]
        assert set(walk_generic_source(source)) == {"skills/x/SKILL.md"}

    def test_profile_internals_are_never_enumerated(self, tmp_path: Path, monkeypatch):
        import mind_meld.manifest as m

        profile = tmp_path / "projects/p/designs/t/chrome-profile"
        self._write(tmp_path, "projects/p/designs/t/chrome-profile/Local State")
        self._write(tmp_path, "projects/p/designs/t/chrome-profile/Default/Cookies")
        scanned: list[Path] = []
        real_scandir = os.scandir

        def tracking(path):
            scanned.append(Path(path))
            return real_scandir(path)

        monkeypatch.setattr(m.os, "scandir", tracking)
        source = self._gstack(tmp_path)
        assert marker_skip_globs(source, strict=True) == ["projects/p/designs/t/chrome-profile"]
        assert profile in scanned
        assert profile / "Default" not in scanned
        scanned.clear()
        assert walk_generic_source(source, strict=True) == {}
        assert profile / "Default" not in scanned

    def test_profile_siblings_are_not_stat_ed_so_churn_cannot_refuse(
        self, tmp_path: Path, monkeypatch
    ):
        """A live profile churns: a sibling that vanishes mid-scan must not
        refuse a strict scan once `Local State` has marked the directory."""
        import mind_meld.manifest as m

        profile = tmp_path / "projects/p/designs/t/chrome-profile"
        self._write(tmp_path, "projects/p/designs/t/chrome-profile/Local State")
        self._write(tmp_path, "projects/p/designs/t/chrome-profile/churn.tmp")
        real_scandir = os.scandir

        class _Entry:
            def __init__(self, entry: os.DirEntry):
                self._entry = entry
                self.name = entry.name
                self.path = entry.path

            def stat(self, *, follow_symlinks: bool = True):
                if self.name == "churn.tmp":
                    raise FileNotFoundError(errno.ENOENT, "vanished", self.path)
                return self._entry.stat(follow_symlinks=follow_symlinks)

        @contextlib.contextmanager
        def churning(path):
            with real_scandir(path) as iterator:
                yield [_Entry(entry) for entry in iterator]

        monkeypatch.setattr(m.os, "scandir", churning)
        source = self._gstack(tmp_path)
        assert marker_skip_globs(source, strict=True) == ["projects/p/designs/t/chrome-profile"]
        (profile / "Local State").unlink()
        with pytest.raises(SnapshotError):
            marker_skip_globs(source, strict=True)

    @pytest.mark.parametrize("configured", ["designs", "designs/", "./designs"])
    def test_profile_at_include_root_skips_the_include(self, tmp_path: Path, configured: str):
        self._write(tmp_path, "designs/Local State", "designs/notes.md", "designs/a/b.md")
        source = {
            "name": "notes",
            "path": str(tmp_path),
            "type": "generic",
            "include_dirs": [configured],
        }
        assert marker_skip_globs(source) == ["designs"]
        assert walk_generic_source(source) == {}

    @pytest.mark.parametrize("configured", [["."], ["./"], [".", "Default"], ["Default", "."]])
    def test_profile_at_source_root_is_pruned(self, tmp_path: Path, configured, monkeypatch):
        self._write(tmp_path, "Local State", "notes.md", "Default/manifest.json")
        source = {
            "name": "notes",
            "path": str(tmp_path),
            "type": "generic",
            "include_dirs": configured,
            "include_files": ["notes.md"],
        }
        real_scandir = os.scandir

        def no_profile_internals(path):
            assert Path(path) != tmp_path / "Default"
            return real_scandir(path)

        monkeypatch.setattr(os, "scandir", no_profile_internals)
        assert marker_skip_globs(source, strict=True) == ["."]
        assert walk_generic_source(source, strict=True) == {}
        assert nested_repo_skip_prefixes(source, strict=True) == []

    def test_absolute_include_root_keeps_extend_root_exemption(self, tmp_path):
        self._write(tmp_path, ".extend-root", "notes.md")
        source = {
            "name": "notes",
            "path": str(tmp_path),
            "type": "generic",
            "include_dirs": [str(tmp_path)],
        }
        assert marker_skip_globs(source, strict=True) == []
        assert set(walk_generic_source(source, strict=True)) == {"notes.md"}

    @pytest.mark.parametrize(
        "configured", [["profile", "profile/Default"], ["profile/Default", "profile"]]
    )
    def test_nested_overlapping_profile_includes_are_pruned(
        self, tmp_path, configured, monkeypatch
    ):
        self._write(tmp_path, "profile/Local State", "profile/Default/manifest.json")
        source = {
            "name": "notes",
            "path": str(tmp_path),
            "type": "generic",
            "include_dirs": configured,
            "include_files": [
                "profile/Default/manifest.json",
                str(tmp_path / "profile/Default/manifest.json"),
            ],
        }
        real_scandir, real_lstat = os.scandir, Path.lstat

        def guarded_scandir(path):
            assert not Path(path).is_relative_to(tmp_path / "profile/Default")
            return real_scandir(path)

        def guarded_lstat(path, *args, **kwargs):
            assert not path.is_relative_to(tmp_path / "profile/Default")
            return real_lstat(path, *args, **kwargs)

        monkeypatch.setattr(os, "scandir", guarded_scandir)
        monkeypatch.setattr(Path, "lstat", guarded_lstat)
        assert marker_skip_globs(source, strict=True) == ["profile"]
        assert walk_generic_source(source, strict=True) == {}
        assert nested_repo_skip_prefixes(source, strict=True) == []

    def test_source_root_skip_filters_prior_files_and_peer_tombstones(self, tmp_path):
        from mind_meld import core

        self._write(tmp_path, "Local State", "notes.md")
        source = {
            "name": "notes",
            "path": str(tmp_path),
            "type": "generic",
            "include_dirs": ["."],
        }
        exclude_map, prefixes = core._build_exclude_map({}, [source], strict=True)
        prior = {
            "sources": {"notes": {"files": {"notes.md": {"sha256": "a"}}}},
            "tombstones": {"notes:gone.md": {"deleted_at": "2026-01-01T00:00:00+00:00"}},
        }
        filtered = core._filter_excluded_paths(prior, exclude_map, prefixes)
        assert filtered["sources"]["notes"]["files"] == {}
        assert filtered["tombstones"] == {}

    def test_default_pull_filter_can_leave_unmarked_profile_fragments(self, tmp_path):
        from mind_meld import core

        source = self._gstack(tmp_path)
        profile = "projects/acme/designs/t/user-data"
        marker = f"{profile}/Local State"
        document = f"{profile}/Default/Extensions/x/manifest.json"
        peer = {"sources": {"gstack": {"files": {marker: {}, document: {}}}}}
        excludes, prefixes = core._build_exclude_map({}, [source], strict=True)
        includes = core._build_include_map({}, [source])
        received = core._filter_excluded_paths(peer, excludes, prefixes, includes)
        assert set(received["sources"]["gstack"]["files"]) == {document}
        self._write(tmp_path, *received["sources"]["gstack"]["files"])
        assert marker_skip_globs(source) == []
        assert set(walk_generic_source(source)) == {document}
        # An explicit local exclusion also removes prior entries: push before
        # deleting the fragment, just as the manual cleanup instructions say.
        source["exclude_patterns"].append(f"{profile}/*")
        excludes, prefixes = core._build_exclude_map({}, [source], strict=True)
        assert walk_generic_source(source) == {}
        assert (
            core._filter_excluded_paths(received, excludes, prefixes, includes)["sources"][
                "gstack"
            ]["files"]
            == {}
        )

    def _assert_left_out(self, source: dict[str, Any], rel: str, kept: str | None) -> None:
        from mind_meld import core

        walked = walk_generic_source(source, strict=True)
        assert rel not in walked
        if kept is not None:
            assert kept in walked
        prior = {
            "sources": {
                source["name"]: {
                    "files": {rel: {"sha256": "a"}, **({kept: {"sha256": "b"}} if kept else {})}
                }
            }
        }
        exclude_map, prefixes = core._build_exclude_map({}, [source], strict=True)
        filtered = core._filter_excluded_paths(prior, exclude_map, prefixes)
        files = filtered["sources"][source["name"]]["files"]
        assert rel not in files
        if kept is not None:
            assert kept in files
        tombstones = generate_tombstones(
            {"sources": {source["name"]: {"files": walked}}}, filtered, "me"
        )
        assert f"{source['name']}:{rel}" not in tombstones

    def test_include_below_profile_is_skipped(self, tmp_path: Path):
        self._write(tmp_path, "profile/Local State", "profile/Default/Cookies")
        source = {
            "name": "notes",
            "path": str(tmp_path),
            "type": "generic",
            "include_dirs": ["profile/Default"],
        }
        assert marker_skip_globs(source, strict=True) == ["profile"]
        self._assert_left_out(source, "profile/Default/Cookies", None)

    def test_include_file_below_profile_is_skipped_without_include_dirs(self, tmp_path: Path):
        self._write(tmp_path, "profile/Local State", "profile/Default/Cookies", "keep.md")
        source = {
            "name": "notes",
            "path": str(tmp_path),
            "type": "generic",
            "include_files": ["profile/Default/Cookies", "keep.md"],
        }
        assert marker_skip_globs(source, strict=True) == ["profile"]
        self._assert_left_out(source, "profile/Default/Cookies", "keep.md")

    def test_include_file_below_profile_is_skipped_beside_unrelated_dirs(self, tmp_path: Path):
        self._write(
            tmp_path,
            "profile/Local State",
            "profile/Default/Cookies",
            "notes/keep.md",
        )
        source = {
            "name": "notes",
            "path": str(tmp_path),
            "type": "generic",
            "include_dirs": ["notes"],
            "include_files": ["profile/Default/Cookies"],
        }
        assert marker_skip_globs(source, strict=True) == ["profile"]
        self._assert_left_out(source, "profile/Default/Cookies", "notes/keep.md")

    def test_extend_root_in_a_parent_does_not_skip_the_child(self, tmp_path: Path):
        self._write(tmp_path, "rendered/.extend-root", "rendered/child/SKILL.md")
        source = {
            "name": "notes",
            "path": str(tmp_path),
            "type": "generic",
            "include_dirs": ["rendered/child"],
        }
        assert marker_skip_globs(source, strict=True) == []
        assert set(walk_generic_source(source, strict=True)) == {"rendered/child/SKILL.md"}

    def test_dotdot_include_does_not_adopt_an_outside_marker(self, tmp_path: Path):
        outside = tmp_path.parent / f"mm-out-{tmp_path.name}"
        outside.mkdir()
        (outside / "Local State").write_text("x")
        self._write(tmp_path, "keep.md")
        source = {
            "name": "notes",
            "path": str(tmp_path),
            "type": "generic",
            "include_files": ["keep.md", f"sub/../../{outside.name}/Cookies"],
        }
        try:
            assert marker_skip_globs(source, strict=True) == []
            assert set(walk_generic_source(source, strict=True)) == {"keep.md"}
        finally:
            (outside / "Local State").unlink()
            outside.rmdir()

    def test_symlink_parent_does_not_adopt_an_outside_marker(self, tmp_path: Path):
        outside = tmp_path.parent / f"mm-link-{tmp_path.name}"
        (outside / "Default").mkdir(parents=True)
        (outside / "Local State").write_text("x")
        (outside / "Default" / "Cookies").write_text("c")
        (tmp_path / "up").symlink_to(Path(".."), target_is_directory=True)
        self._write(tmp_path, "keep.md")
        source = {
            "name": "notes",
            "path": str(tmp_path),
            "type": "generic",
            "include_files": [f"up/{outside.name}/Default/Cookies", "keep.md"],
        }
        try:
            assert marker_skip_globs(source, strict=True) == []
            assert set(walk_generic_source(source, strict=True)) == {"keep.md"}
        finally:
            (outside / "Default" / "Cookies").unlink()
            (outside / "Local State").unlink()
            (outside / "Default").rmdir()
            outside.rmdir()


class TestGstackAllowlistWalk94A:
    """Track 94A: the default gstack allowlist, walked and matched as one list."""

    def test_walk_keeps_exactly_the_reader_backed_paths(self, tmp_path: Path):
        for rel in (*GSTACK_LOCAL_PATHS94A, *GSTACK_SYNCED_PATHS94A):
            path = tmp_path / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("x")
        source = get_default_source("gstack")
        assert source is not None
        source["path"] = str(tmp_path)
        assert set(walk_generic_source(source)) == set(GSTACK_SYNCED_PATHS94A)

    def test_walk_artifact_types_at_each_depth(self, tmp_path: Path):
        expected = set()
        for directory in GSTACK_ARTIFACT_DIRS94A:
            for extension in (*GSTACK_DOCUMENT_EXTENSIONS94A, "PNG", "sh", "cjs", "stderr"):
                for depth in ("", "one/two/"):
                    stem = "upper" if extension == "PNG" else "a"
                    rel = f"projects/acme/{directory}/{depth}{stem}.{extension}"
                    path = tmp_path / rel
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text("x")
                    if extension in GSTACK_DOCUMENT_EXTENSIONS94A:
                        expected.add(rel)
        source = get_default_source("gstack")
        assert source is not None
        source["path"] = str(tmp_path)
        assert set(walk_generic_source(source)) == expected

    def test_combined_matcher_equals_any_over_single_patterns(self):
        defaults = get_default_source("gstack")
        assert defaults is not None
        patterns = defaults["include_patterns"]
        paths = [
            *GSTACK_LOCAL_PATHS94A,
            *GSTACK_SYNCED_PATHS94A,
            "retro-context.md",
            "retros/2026/w43.json",
            "projects/acme/review-and-prep/run-1/x.md",
            "projects/a/b/checkpoints/x.md",
            "projects/acme/checkpoints/line1\nline2.md",
            *(
                f"projects/acme/{directory}/{depth}a.{extension}"
                for directory in GSTACK_ARTIFACT_DIRS94A
                for extension in (*GSTACK_DOCUMENT_EXTENSIONS94A, "sh")
                for depth in ("", "one/two/")
            ),
        ]
        for rel in paths:
            expected = any(re.fullmatch(_include_pattern_body(p), rel, re.DOTALL) for p in patterns)
            assert matches_include_patterns(rel, patterns) is expected, rel
        assert matches_include_patterns("anything", []) is False
        assert matches_include_patterns("a/b", ("a/*",)) is True


class TestWalkerExcludesConflictFiles:
    """Walker MUST exclude Syncthing-style conflict copies in synced subdirs.

    Regression: v0.4.0 shipped conflict-copy creation but missed the walker
    exclusion. Result: next push uploaded the conflict file fleet-wide, with
    other devices receiving it as a regular source file.
    """

    def test_claude_source_skips_conflict_in_todos(self, tmp_path):
        claude = tmp_path / ".claude"
        todos = claude / "projects" / "-Users-user-myapp" / "todos"
        todos.mkdir(parents=True)
        (todos / "tasks.json").write_text("[]")
        (todos / "tasks.sync-conflict-20260422-120000-abc12345.json").write_text("[1, 2]")

        files = walk_claude_source(claude)
        paths = set(files.keys())
        assert "projects/-Users-user-myapp/todos/tasks.json" in paths
        assert all(".sync-conflict-" not in p for p in paths)

    def test_claude_source_does_not_exclude_user_false_positive(self, tmp_path):
        claude = tmp_path / ".claude"
        memory = claude / "projects" / "-Users-user-myapp" / "memory"
        memory.mkdir(parents=True)
        # User-named file containing the infix but no timestamp digits.
        (memory / "notes.sync-conflict-log.md").write_text("legitimate user file")

        files = walk_claude_source(claude)
        assert "projects/-Users-user-myapp/memory/notes.sync-conflict-log.md" in files

    def test_generic_source_skips_conflict_files(self, tmp_path):
        # Same exclusion contract MUST hold for the gstack/generic source path
        # (regression guard if EXCLUDED handling ever forks between walkers).
        base = tmp_path / "generic_source"
        memory = base / "memory"
        memory.mkdir(parents=True)
        (memory / "good.md").write_text("ok")
        (memory / "good.sync-conflict-20260422-120000-abc12345.md").write_text(
            "should not propagate"
        )
        config = {
            "name": "gstack",
            "path": str(base),
            "type": "generic",
            "include_dirs": ["memory"],
            "include_files": [],
        }

        files = walk_generic_source(config)
        paths = set(files.keys())
        assert "memory/good.md" in paths
        assert all(".sync-conflict-" not in p for p in paths)


class TestNormalizeManifestTombstoneMigration:
    """Bare-key tombstone migration MUST fire only at v1→v2 promotion.

    For manifests already shaped as v2, unknown bare keys are preserved
    verbatim — we don't speculate on adversarial/external data. `is_tombstoned`
    returning False is the safe default for adversarial keys.
    """

    def test_v1_promotion_migrates_bare_tombstone_to_claude(self):
        m = {
            "device_id": "a",
            "files": {},
            "tombstones": {
                "memory/foo.md": {"deleted_at": "2026-04-22T10:00:00+00:00", "device_id": "a"},
            },
        }
        out = normalize_manifest(m)
        assert "claude:memory/foo.md" in out["tombstones"]
        assert "memory/foo.md" not in out["tombstones"]
        assert out["tombstones"]["claude:memory/foo.md"]["device_id"] == "a"

    def test_v1_promotion_leaves_already_normalized_keys_alone(self):
        m = {
            "device_id": "a",
            "files": {},
            "tombstones": {
                "claude:memory/already.md": {
                    "deleted_at": "2026-04-22T10:00:00+00:00",
                    "device_id": "a",
                },
            },
        }
        out = normalize_manifest(m)
        assert "claude:memory/already.md" in out["tombstones"]
        # No double-prefix.
        assert "claude:claude:memory/already.md" not in out["tombstones"]

    def test_v1_promotion_with_empty_tombstones_is_noop(self):
        m = {"device_id": "a", "files": {}, "tombstones": {}}
        out = normalize_manifest(m)
        assert out["tombstones"] == {}

    def test_v1_promotion_with_missing_tombstones_synthesizes_empty(self):
        m = {"device_id": "a", "files": {}}
        out = normalize_manifest(m)
        assert out["tombstones"] == {}

    def test_v2_manifest_with_bare_keys_preserves_them(self):
        # Manifest has explicit `sources` → not a v1 promotion. We do NOT
        # migrate ambiguous keys here. is_tombstoned will return False for
        # this bare key under any source — safe default.
        m = {
            "device_id": "a",
            "sources": {"claude": {"base_path": "", "files": {}}},
            "tombstones": {
                "memory/bare.md": {"deleted_at": "2026-04-22T10:00:00+00:00", "device_id": "a"},
            },
        }
        out = normalize_manifest(m)
        assert "memory/bare.md" in out["tombstones"]
        assert "claude:memory/bare.md" not in out["tombstones"]

    def test_v1_promotion_tolerates_malformed_value(self):
        # A non-dict value (string, None, integer) must not crash the loop;
        # entry passes through with the new key.
        m = {
            "device_id": "a",
            "files": {},
            "tombstones": {
                "memory/foo.md": "not-a-dict",
                "memory/bar.md": None,
            },
        }
        out = normalize_manifest(m)
        # Migration tolerates the malformed values; downstream `is_tombstoned`
        # only checks key presence so the entries are still effective markers.
        assert "claude:memory/foo.md" in out["tombstones"]
        assert "claude:memory/bar.md" in out["tombstones"]

    def test_normalize_is_idempotent_on_v1_input(self):
        m = {
            "device_id": "a",
            "files": {},
            "tombstones": {
                "memory/foo.md": {"deleted_at": "2026-04-22T10:00:00+00:00", "device_id": "a"},
            },
        }
        once = normalize_manifest(dict(m))
        twice = normalize_manifest(dict(once))
        assert once == twice


class TestLoadManifest:
    def test_loads_v2_manifest(self):
        m = {
            "device_id": "a",
            "device_name": "laptop",
            "timestamp": "2026-04-22T10:00:00+00:00",
            "files": {},
            "sources": {"claude": {"base_path": "", "files": {}}},
            "tombstones": {},
        }
        loaded = load_manifest(serialize_manifest(m))
        assert loaded["device_id"] == "a"
        assert isinstance(loaded["sources"], dict)
        assert isinstance(loaded["tombstones"], dict)

    def test_promotes_v1_with_tombstone_migration(self):
        m = {
            "device_id": "a",
            "files": {
                "memory/x.md": {"sha256": "x", "size": 1, "mtime": "2026-04-22T10:00:00+00:00"}
            },
            "tombstones": {
                "memory/deleted.md": {"deleted_at": "2026-04-22T10:00:00+00:00", "device_id": "a"},
            },
        }
        loaded = load_manifest(serialize_manifest(m))
        assert "claude" in loaded["sources"]
        assert "claude:memory/deleted.md" in loaded["tombstones"]

    def test_raises_on_bad_json(self):
        with pytest.raises(ManifestError):
            load_manifest(b"{not valid json")

    def test_raises_on_empty_bytes(self):
        with pytest.raises(ManifestError):
            load_manifest(b"")

    def test_raises_on_non_dict_top_level(self):
        with pytest.raises(ManifestError):
            load_manifest(b'["array", "not", "object"]')

    def test_round_trip_preserves_keys(self):
        original = {
            "device_id": "z",
            "sources": {
                "claude": {
                    "base_path": "/p",
                    "files": {"a.md": {"sha256": "h", "size": 1, "mtime": "t"}},
                }
            },
            "tombstones": {"claude:b.md": {"deleted_at": "t", "device_id": "z"}},
        }
        loaded = load_manifest(serialize_manifest(original))
        assert loaded["sources"] == original["sources"]
        assert loaded["tombstones"] == original["tombstones"]

    def test_rejects_non_dict_sources(self):
        # Hardening: enforce the load-boundary contract. A tampered or
        # bit-corrupted peer manifest with `{"sources": "x"}` must fail
        # at the front door instead of crashing downstream consumers.
        with pytest.raises(ManifestError, match="sources"):
            load_manifest(b'{"device_id":"a","sources":"x","tombstones":{}}')

    def test_rejects_non_dict_tombstones(self):
        with pytest.raises(ManifestError, match="tombstones"):
            load_manifest(
                b'{"device_id":"a","sources":{"claude":{"base_path":"","files":{}}},"tombstones":[]}'
            )

    def test_rejects_v1_with_non_dict_tombstones(self):
        # v1 promotion path must not crash either. load_manifest catches.
        with pytest.raises(ManifestError, match="tombstones"):
            load_manifest(b'{"device_id":"a","files":{},"tombstones":"not-a-dict"}')

    def test_rejects_non_dict_source_value(self):
        # Cross-model adversarial catch: inner shape was not validated.
        # `{"sources": {"claude": "x"}}` would survive load and crash deep
        # in _merge_manifests / generate_tombstones with AttributeError.
        with pytest.raises(ManifestError, match=r"sources\['claude'\]"):
            load_manifest(b'{"device_id":"a","sources":{"claude":"not-a-dict"},"tombstones":{}}')

    def test_rejects_non_dict_source_files(self):
        with pytest.raises(ManifestError, match=r"\['files'\]"):
            load_manifest(
                b'{"device_id":"a","sources":{"claude":{"base_path":"","files":"x"}},"tombstones":{}}'
            )

    def test_rejects_non_dict_tombstone_value(self):
        with pytest.raises(ManifestError, match=r"tombstones\['claude:a.md'\]"):
            load_manifest(
                b'{"device_id":"a","sources":{"claude":{"base_path":"","files":{}}},"tombstones":{"claude:a.md":"x"}}'
            )


class TestLoadManifestRelPathTraversal:
    """Path-traversal defense at the manifest load boundary.

    A peer with the storage passphrase can mint an authenticated manifest
    whose ``sources[*].files`` keys are free-form UTF-8. Without this guard,
    `_download_and_apply` would build ``base_path / rel_path`` and write
    decrypted bytes outside the source root — Python's `Path /` follows
    `..` segments and lets an absolute right-hand side override the base.
    Mirrors `storage/keys.py`'s sibling defense for the sha256 component.
    """

    def _wrap(self, files: dict[str, Any], tombstones: dict[str, Any] | None = None) -> bytes:
        m: dict[str, Any] = {
            "device_id": "a",
            "sources": {"claude": {"base_path": "", "files": files}},
            "tombstones": tombstones or {},
        }
        return serialize_manifest(m)

    def test_rejects_parent_dir_segment(self):
        with pytest.raises(ManifestError, match=r"'\.\.' segments"):
            load_manifest(
                self._wrap({"../../etc/passwd": {"sha256": "h", "size": 1, "mtime": "t"}})
            )

    def test_rejects_parent_dir_in_middle(self):
        with pytest.raises(ManifestError, match=r"'\.\.' segments"):
            load_manifest(self._wrap({"a/../../etc/x": {"sha256": "h", "size": 1, "mtime": "t"}}))

    def test_rejects_bare_parent_dir(self):
        with pytest.raises(ManifestError, match=r"'\.\.' segments"):
            load_manifest(self._wrap({"..": {"sha256": "h", "size": 1, "mtime": "t"}}))

    def test_rejects_backslash_parent_dir(self):
        # Mixed/back-slash spelled traversal — Python's Path / on POSIX
        # treats backslash as a literal char, but on case-insensitive
        # filesystems with cross-platform tooling we still refuse to
        # let any ".." spelling through the load boundary.
        with pytest.raises(ManifestError, match=r"'\.\.' segments"):
            load_manifest(self._wrap({"a\\..\\etc\\x": {"sha256": "h", "size": 1, "mtime": "t"}}))

    def test_rejects_absolute_posix_path(self):
        # Path('/base') / '/etc/passwd' returns Path('/etc/passwd') —
        # absolute RHS overrides base entirely.
        with pytest.raises(ManifestError, match="must not be absolute"):
            load_manifest(
                self._wrap({"/etc/cron.d/mm-pwn": {"sha256": "h", "size": 1, "mtime": "t"}})
            )

    def test_rejects_absolute_backslash_path(self):
        with pytest.raises(ManifestError, match="must not be absolute"):
            load_manifest(
                self._wrap({"\\Windows\\System32\\evil": {"sha256": "h", "size": 1, "mtime": "t"}})
            )

    def test_rejects_drive_letter(self):
        with pytest.raises(ManifestError, match="drive letter"):
            load_manifest(self._wrap({"C:Windows\\evil": {"sha256": "h", "size": 1, "mtime": "t"}}))

    def test_rejects_null_byte(self):
        with pytest.raises(ManifestError, match="null bytes"):
            load_manifest(self._wrap({"a\x00b": {"sha256": "h", "size": 1, "mtime": "t"}}))

    def test_rejects_empty_key(self):
        with pytest.raises(ManifestError, match="non-empty"):
            load_manifest(self._wrap({"": {"sha256": "h", "size": 1, "mtime": "t"}}))

    def test_rejects_traversal_in_tombstone_path_part(self):
        # Tombstones don't drive deletion (pull is additive-only), but a
        # tombstone keyed on a `..` path could still mask legitimate files
        # via `is_tombstoned` checks. Reject at the load boundary to keep
        # the invariant uniform.
        with pytest.raises(ManifestError, match=r"'\.\.' segments"):
            load_manifest(
                self._wrap(
                    {},
                    tombstones={
                        "claude:../../etc/passwd": {
                            "deleted_at": "2026-04-22T10:00:00+00:00",
                            "device_id": "a",
                        }
                    },
                )
            )

    def test_accepts_normal_relative_paths(self):
        # Confirm the validator does NOT false-positive on legitimate
        # paths that contain dots in extensions or single-dot hidden
        # filenames — ".env.local", "a.b.c.md", "memory/.gitkeep" all
        # contain `.` segments that are NOT `..`.
        loaded = load_manifest(
            self._wrap(
                {
                    "memory/user_role.md": {"sha256": "h", "size": 1, "mtime": "t"},
                    "todos/.env.local": {"sha256": "h", "size": 1, "mtime": "t"},
                    "memory/a.b.c.md": {"sha256": "h", "size": 1, "mtime": "t"},
                    "deeply/nested/path/file.txt": {"sha256": "h", "size": 1, "mtime": "t"},
                }
            )
        )
        assert "memory/user_role.md" in loaded["sources"]["claude"]["files"]
        assert "todos/.env.local" in loaded["sources"]["claude"]["files"]


class TestRecordFile:
    """Direct coverage of the _record_file pipeline helper.

    Closes the long-standing gap where stat-PermissionError and hash-OSError
    branches were unreachable via the walker-level tests (which operate on
    real filesystems). Also pins the exact on_skip reason strings — those
    are surfaced in cli.py verbose walker output, so their shape is
    load-bearing user-visible contract.
    """

    def test_happy_path_returns_rel_and_info(self, tmp_path):
        base = tmp_path
        sub = base / "sub"
        sub.mkdir()
        f = sub / "a.md"
        f.write_text("hello")
        result = _record_file(f, base, max_file_size=1_000_000)
        assert result is not None
        rel, info = result
        assert rel == "sub/a.md"
        assert info["sha256"] == hashlib.sha256(b"hello").hexdigest()
        assert info["size"] == 5
        assert "mtime" in info

    def test_excluded_returns_none_without_on_skip(self, tmp_path):
        """_is_excluded path returns None and does NOT invoke on_skip —
        excluded files are silent (by design; they're filtered, not skipped)."""
        base = tmp_path
        f = base / ".DS_Store"
        f.write_text("")
        skipped: list[tuple[str, str]] = []
        result = _record_file(
            f,
            base,
            max_file_size=1_000_000,
            on_skip=lambda p, r: skipped.append((p, r)),
        )
        assert result is None
        assert skipped == []  # exclusion is silent

    def test_stat_permission_error_emits_on_skip(self, tmp_path, monkeypatch):
        """Permission-denied on stat() surfaces the exact reason string.

        Scope the stat patch to the target path only, so that any incidental
        .stat() call elsewhere in the pipeline (future symlink sniffing,
        etc.) isn't silently absorbed by this test.
        """
        base = tmp_path
        f = base / "a.md"
        f.write_text("x")

        real_stat = Path.stat

        def scoped_raise(self, *args, **kwargs):
            if self == f:
                raise PermissionError("simulated")
            return real_stat(self, *args, **kwargs)

        monkeypatch.setattr(Path, "stat", scoped_raise)
        skipped: list[tuple[str, str]] = []
        result = _record_file(
            f,
            base,
            max_file_size=1_000_000,
            on_skip=lambda p, r: skipped.append((p, r)),
        )
        assert result is None
        assert skipped == [("a.md", "permission denied")]

    def test_size_exceeded_emits_formatted_on_skip(self, tmp_path):
        """Size-cap skip pins the exact reason format: `exceeds max_file_size (<N.N>MB)`."""
        base = tmp_path
        f = base / "big.bin"
        f.write_bytes(b"x" * 2048)  # 2 KB
        skipped: list[tuple[str, str]] = []
        result = _record_file(
            f,
            base,
            max_file_size=1024,
            on_skip=lambda p, r: skipped.append((p, r)),
        )
        assert result is None
        assert len(skipped) == 1
        rel, reason = skipped[0]
        assert rel == "big.bin"
        # 2048 bytes / (1024 * 1024) = 0.001953125 MB, rounded to 0.0MB
        assert reason == "exceeds max_file_size (0.0MB)"

    def test_hash_os_error_emits_on_skip(self, tmp_path, monkeypatch):
        """hash_file raising OSError (e.g. mid-walk unlink) surfaces the `read error` reason."""
        import mind_meld.manifest as m

        base = tmp_path
        f = base / "a.md"
        f.write_text("x")

        def raise_os(path):
            raise OSError("simulated read error")

        monkeypatch.setattr(m, "hash_file", raise_os)
        skipped: list[tuple[str, str]] = []
        result = _record_file(
            f,
            base,
            max_file_size=1_000_000,
            on_skip=lambda p, r: skipped.append((p, r)),
        )
        assert result is None
        assert skipped == [("a.md", "read error")]


class TestIsActiveTombstone:
    """Direct coverage of _is_active_tombstone — the shared predicate for
    `generate_tombstones` (carry-forward) and `collect_tombstones` (fleet
    aggregation). Pins the tz-naive → UTC guard (load-bearing: naive vs
    tz-aware comparison raises TypeError) and the (ValueError, TypeError)
    fallthrough.
    """

    def _cutoff_now(self):
        from datetime import datetime, timedelta, timezone

        return datetime.now(timezone.utc) - timedelta(days=TOMBSTONE_TTL_DAYS)

    def test_tz_aware_non_expired_is_active(self):
        from datetime import datetime, timezone

        info = {"deleted_at": datetime.now(timezone.utc).isoformat()}
        assert _is_active_tombstone(info, self._cutoff_now()) is True

    def test_tz_naive_non_expired_is_active(self):
        """Naive `deleted_at` string must be treated as UTC, not raise on
        the cutoff comparison. Older mm versions or external tooling could
        write naive timestamps; the guard here prevents a fleet-wide
        TypeError crash."""
        from datetime import datetime, timezone

        # Drop tzinfo to get a naive datetime in UTC without using the
        # deprecated datetime.utcnow().
        naive_iso = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
        info = {"deleted_at": naive_iso}
        assert _is_active_tombstone(info, self._cutoff_now()) is True

    def test_expired_is_not_active(self):
        from datetime import datetime, timedelta, timezone

        expired = (datetime.now(timezone.utc) - timedelta(days=TOMBSTONE_TTL_DAYS + 1)).isoformat()
        info = {"deleted_at": expired}
        assert _is_active_tombstone(info, self._cutoff_now()) is False

    def test_unparseable_returns_false(self):
        """Empty string, garbage string, and non-string all return False —
        conservative: a corrupt `deleted_at` drops the tombstone rather than
        living forever."""
        cutoff = self._cutoff_now()
        assert _is_active_tombstone({"deleted_at": ""}, cutoff) is False
        assert _is_active_tombstone({"deleted_at": "not-a-date"}, cutoff) is False
        assert _is_active_tombstone({}, cutoff) is False  # missing key
        assert _is_active_tombstone({"deleted_at": 12345}, cutoff) is False  # non-string


class TestGenerateTombstonesContract:
    """Pins the post-Track-1B caller contract on generate_tombstones:
    `remote_manifest` MUST be v2-normalized (or None).

    Previously, generate_tombstones defensively called normalize_manifest
    on its input at line 607. Cross-model adversarial review (Claude + Codex,
    2026-04-24) found that this call did DOUBLE duty: migrate bare-path
    tombstone keys (cosmetic) AND promote v1 `"files"` → v2 `"sources"`
    right before the new-tombstone detection loop. Dropping it silently
    turned v1-shaped input into a zero-tombstone result — a silent
    delete-propagation loss.

    Fix: enforce the contract at the function boundary. A v1-shaped dict
    (no `"sources"` key) now raises ManifestError instead of silently
    producing wrong output. Every internal caller already routes through
    load_manifest or hand-builds v2 shape, so this is a loud-fail guard
    for future-caller bugs, not a behavior break for current code.

    The happy-path carry-forward semantics (v1 → load_manifest → migrated
    `claude:<path>` tombstones survive through generate_tombstones) is
    covered by test_additive_sync.py::test_migrated_key_carries_forward_through_generate_tombstones.
    """

    def test_raises_on_v1_shaped_input(self):
        """A v1-shaped dict (with `files` but no `sources`) fed DIRECTLY
        raises ManifestError — rather than silently producing zero
        tombstones, which would be silent delete-propagation loss."""
        from datetime import datetime, timedelta, timezone

        recent_iso = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()

        raw_v1 = {
            "device_id": "peer1",
            "files": {
                "memory/foo.md": {
                    "sha256": "a" * 64,
                    "size": 1,
                    "mtime": "2026-04-20T00:00:00+00:00",
                },
            },
            "tombstones": {
                "memory/foo.md": {
                    "deleted_at": recent_iso,
                    "device_id": "peer1",
                },
            },
        }
        local_manifest = {
            "device_id": "this-device",
            "sources": {"claude": {"base_path": "", "files": {}}},
            "tombstones": {},
        }

        with pytest.raises(ManifestError, match="v2-normalized"):
            generate_tombstones(local_manifest, raw_v1, "this-device")

    def test_none_remote_still_allowed(self):
        """None remote (first-push case) is still valid — the guard only
        triggers on a non-None dict that's missing the `sources` key."""
        local_manifest = {
            "device_id": "this-device",
            "sources": {"claude": {"base_path": "", "files": {}}},
            "tombstones": {},
        }
        # Must not raise.
        result = generate_tombstones(local_manifest, None, "this-device")
        assert result == {}

    def test_empty_first_custom_source_push_does_not_tombstone_unknown_files(self):
        """This device never had custom files. Empty local custom source must not mint
        tombstones for a peer's files — generate_tombstones only diffs
        this device's prior manifest."""
        local_manifest = {
            "device_id": "this-device",
            "sources": {"custom": {"base_path": "", "files": {}}},
            "tombstones": {},
        }
        prior = {
            "device_id": "this-device",
            "sources": {"claude": {"base_path": "", "files": {}}},
            "tombstones": {},
        }
        result = generate_tombstones(local_manifest, prior, "this-device")
        assert not any(key.startswith("custom:") for key in result)


class TestFileRevision:
    def test_stable_descriptor_empty_and_binary(self, tmp_path):
        empty = tmp_path / "empty.bin"
        empty.write_bytes(b"")
        binary = tmp_path / "bin.dat"
        binary.write_bytes(b"\x00\xff\xfe hello")
        for path in (empty, binary):
            rev = read_file_revision(
                path, max_file_size=1_000_000, retain_bytes=True, base=tmp_path
            )
            data = path.read_bytes()
            assert rev.data == data
            assert rev.digest == hashlib.sha256(data).hexdigest()
            assert rev.size == len(data)
            assert "T" in rev.mtime_iso

    def test_same_size_content_mutation_refuses(self, tmp_path, monkeypatch):
        import mind_meld.manifest as m

        path = tmp_path / "a.md"
        path.write_text("aaaa")
        real_fstat = os.fstat
        calls = {"n": 0}

        def mutating_fstat(fd):
            st = real_fstat(fd)
            calls["n"] += 1
            if calls["n"] >= 2:
                return os.stat_result(
                    (
                        st.st_mode,
                        st.st_ino,
                        st.st_dev,
                        st.st_nlink,
                        st.st_uid,
                        st.st_gid,
                        st.st_size,
                        st.st_atime,
                        st.st_mtime,
                        st.st_ctime,
                        st.st_atime_ns,
                        st.st_mtime_ns + 1,
                        st.st_ctime_ns,
                    )
                )
            return st

        monkeypatch.setattr(m.os, "fstat", mutating_fstat)
        with pytest.raises(SnapshotError, match="changed while being read"):
            read_file_revision(path, max_file_size=1_000_000, retain_bytes=True, base=tmp_path)

    def test_short_read_refuses_when_size_unchanged(self, tmp_path, monkeypatch):
        import mind_meld.manifest as m

        path = tmp_path / "a.md"
        path.write_text("hello")
        real_read = os.read
        state = {"n": 0}

        def short_read(fd, n):
            state["n"] += 1
            if state["n"] == 1:
                return b"hel"
            if state["n"] == 2:
                return b""
            return real_read(fd, n)

        monkeypatch.setattr(m.os, "read", short_read)
        with pytest.raises(SnapshotError, match="changed while being read"):
            read_file_revision(path, max_file_size=1_000_000, retain_bytes=True, base=tmp_path)

    def test_fifo_replacement_does_not_hang(self, tmp_path):
        path = tmp_path / "fifo"
        os.mkfifo(path)
        with pytest.raises(SnapshotError, match="no longer a confined regular file"):
            read_file_revision(path, max_file_size=1_000_000, retain_bytes=True, base=tmp_path)

    def test_directory_open_refuses(self, tmp_path):
        path = tmp_path / "dir"
        path.mkdir()
        with pytest.raises(SnapshotError, match="no longer a confined regular file"):
            read_file_revision(path, max_file_size=1_000_000, retain_bytes=True, base=tmp_path)

    def test_leaf_symlink_refuses(self, tmp_path):
        target = tmp_path / "target.md"
        target.write_text("secret")
        link = tmp_path / "link.md"
        link.symlink_to(target)
        with pytest.raises(SnapshotError, match="no longer a confined regular file"):
            read_file_revision(link, max_file_size=1_000_000, retain_bytes=True, base=tmp_path)

    def test_growth_beyond_cap_refuses_without_keeping_whole_file(self, tmp_path, monkeypatch):
        import mind_meld.manifest as m

        path = tmp_path / "grow.bin"
        path.write_bytes(b"ab")
        real_read = os.read
        chunks = {0: b"a", 1: b"b", 2: b"c"}
        state = {"n": 0}

        def bounded_read(fd, n):
            idx = state["n"]
            state["n"] += 1
            if idx in chunks:
                return chunks[idx]
            return real_read(fd, n)

        monkeypatch.setattr(m.os, "read", bounded_read)
        with pytest.raises(SnapshotError, match="grew beyond max_file_size"):
            read_file_revision(path, max_file_size=2, retain_bytes=True, base=tmp_path)

    @pytest.mark.parametrize("field", ["st_size", "st_mtime_ns", "st_ctime_ns", "st_ino"])
    def test_descriptor_mismatch_refuses(self, tmp_path, monkeypatch, field):
        import mind_meld.manifest as m

        path = tmp_path / "a.md"
        path.write_text("hello")
        real_fstat = os.fstat
        calls = {"n": 0}

        def mutating_fstat(fd):
            st = real_fstat(fd)
            calls["n"] += 1
            if calls["n"] >= 2:
                kwargs = {
                    "st_mode": st.st_mode,
                    "st_ino": st.st_ino + (1 if field == "st_ino" else 0),
                    "st_dev": st.st_dev,
                    "st_nlink": st.st_nlink,
                    "st_uid": st.st_uid,
                    "st_gid": st.st_gid,
                    "st_size": st.st_size + (1 if field == "st_size" else 0),
                    "st_atime": st.st_atime,
                    "st_mtime": st.st_mtime,
                    "st_ctime": st.st_ctime,
                    "st_atime_ns": st.st_atime_ns,
                    "st_mtime_ns": st.st_mtime_ns + (1 if field == "st_mtime_ns" else 0),
                    "st_ctime_ns": st.st_ctime_ns + (1 if field == "st_ctime_ns" else 0),
                }
                return os.stat_result(
                    (
                        kwargs["st_mode"],
                        kwargs["st_ino"],
                        kwargs["st_dev"],
                        kwargs["st_nlink"],
                        kwargs["st_uid"],
                        kwargs["st_gid"],
                        kwargs["st_size"],
                        kwargs["st_atime"],
                        kwargs["st_mtime"],
                        kwargs["st_ctime"],
                        kwargs["st_atime_ns"],
                        kwargs["st_mtime_ns"],
                        kwargs["st_ctime_ns"],
                    )
                )
            return st

        monkeypatch.setattr(m.os, "fstat", mutating_fstat)
        with pytest.raises(SnapshotError, match="changed while being read"):
            read_file_revision(path, max_file_size=1_000_000, retain_bytes=False, base=tmp_path)

    def test_open_identity_mismatch_refuses(self, tmp_path, monkeypatch):
        import mind_meld.manifest as m

        path = tmp_path / "a.md"
        path.write_text("hello")
        real_fstat = os.fstat
        calls = {"n": 0}

        def first_fd_wrong(fd):
            st = real_fstat(fd)
            calls["n"] += 1
            if calls["n"] == 1:
                return os.stat_result(
                    (
                        st.st_mode,
                        st.st_ino + 1,
                        st.st_dev,
                        st.st_nlink,
                        st.st_uid,
                        st.st_gid,
                        st.st_size,
                        st.st_atime,
                        st.st_mtime,
                        st.st_ctime,
                        st.st_atime_ns,
                        st.st_mtime_ns,
                        st.st_ctime_ns,
                    )
                )
            return st

        monkeypatch.setattr(m.os, "fstat", first_fd_wrong)
        with pytest.raises(SnapshotError, match="changed while being read"):
            read_file_revision(path, max_file_size=1000, retain_bytes=True, base=tmp_path)

    def test_unreadable_component_refuses_in_strict_symlink_probe(self, tmp_path, monkeypatch):
        from mind_meld.manifest import path_has_descendant_symlink

        base = tmp_path / "src"
        nested = base / "docs" / "a.md"
        nested.parent.mkdir(parents=True)
        nested.write_text("x")
        real_lstat = Path.lstat

        def boom(self):
            if self == nested.parent:
                raise PermissionError("denied")
            return real_lstat(self)

        monkeypatch.setattr(Path, "lstat", boom)
        with pytest.raises(SnapshotError, match="could not be read"):
            path_has_descendant_symlink(nested, base, strict=True, source_name="gstack")
        assert path_has_descendant_symlink(nested, base, strict=False) is True

    def test_enotdir_on_descendant_is_absence_not_refusal(self, tmp_path, monkeypatch):
        from mind_meld.manifest import path_has_descendant_symlink

        base = tmp_path / "src"
        nested = base / "docs" / "old.md"
        nested.parent.mkdir(parents=True)
        nested.write_text("x")
        real_lstat = Path.lstat

        def boom(self):
            if self == nested:
                err = OSError("not a directory")
                err.errno = errno.ENOTDIR
                raise err
            return real_lstat(self)

        monkeypatch.setattr(Path, "lstat", boom)
        assert path_has_descendant_symlink(nested, base, strict=True) is False


class TestStrictWalkers:
    def test_claude_scandir_failure_refuses(self, tmp_path, monkeypatch):
        import mind_meld.manifest as m

        claude = tmp_path / ".claude"
        projects = claude / "projects"
        memory = projects / "p" / "memory"
        memory.mkdir(parents=True)
        (memory / "a.md").write_text("ok")
        real_scandir = os.scandir

        def boom(path):
            if Path(path) == projects:
                raise PermissionError("denied")
            return real_scandir(path)

        monkeypatch.setattr(m.os, "scandir", boom)
        with pytest.raises(SnapshotError, match="could not be enumerated"):
            walk_claude_source(claude, strict=True, source_name="claude")

    def test_generic_rglob_suppressed_error_is_visible_when_strict(self, tmp_path, monkeypatch):
        import mind_meld.manifest as m

        root = tmp_path / "src"
        inc = root / "docs"
        inc.mkdir(parents=True)
        (inc / "a.md").write_text("ok")
        real_scandir = os.scandir
        state = {"n": 0}

        def flaky(path):
            state["n"] += 1
            if Path(path) == inc and state["n"] == 1:
                raise OSError("io")
            return real_scandir(path)

        monkeypatch.setattr(m.os, "scandir", flaky)
        cfg = {
            "name": "gstack",
            "path": str(root),
            "type": "generic",
            "include_dirs": ["docs"],
        }
        with pytest.raises(SnapshotError, match="could not be enumerated"):
            walk_generic_source(cfg, strict=True)

    def test_grok_selected_path_failure_refuses(self, tmp_path, monkeypatch):
        import mind_meld.manifest as m

        root = tmp_path / ".grok"
        skills = root / "skills"
        skills.mkdir(parents=True)
        (skills / "a.md").write_text("ok")
        real_scandir = os.scandir

        def boom(path):
            if Path(path) == skills:
                raise PermissionError("denied")
            return real_scandir(path)

        monkeypatch.setattr(m.os, "scandir", boom)
        cfg = {"name": "grok", "path": str(root), "type": "grok"}
        with pytest.raises(SnapshotError, match="could not be enumerated"):
            walk_grok_source(cfg, strict=True)

    def test_generic_dedup_stat_failure_refuses_before_record(self, tmp_path, monkeypatch):
        import mind_meld.manifest as m

        root = tmp_path / "src"
        docs = root / "docs"
        docs.mkdir(parents=True)
        target = docs / "a.md"
        target.write_text("hello")
        recorded = []
        real_record = m._record_file
        real_lstat = Path.lstat

        def scoped_lstat(self):
            if self == target:
                raise OSError("stat failed")
            return real_lstat(self)

        def tracking_record(*a, **kw):
            recorded.append(a[0])
            return real_record(*a, **kw)

        monkeypatch.setattr(Path, "lstat", scoped_lstat)
        monkeypatch.setattr(m, "_record_file", tracking_record)
        cfg = {
            "name": "gstack",
            "path": str(root),
            "type": "generic",
            "include_dirs": ["docs"],
        }
        with pytest.raises(SnapshotError, match="could not be read"):
            walk_generic_source(cfg, strict=True)
        assert recorded == []

    def test_include_file_probe_failure_refuses(self, tmp_path, monkeypatch):
        root = tmp_path / "src"
        root.mkdir()
        target = root / "notes.md"
        target.write_text("x")
        real_lstat = Path.lstat

        def scoped(self):
            if self == target:
                raise PermissionError("denied")
            return real_lstat(self)

        monkeypatch.setattr(Path, "lstat", scoped)
        cfg = {
            "name": "gstack",
            "path": str(root),
            "type": "generic",
            "include_dirs": [],
            "include_files": ["notes.md"],
        }
        with pytest.raises(SnapshotError, match="could not be read"):
            walk_generic_source(cfg, strict=True)

    def test_missing_optional_include_file_still_succeeds(self, tmp_path):
        root = tmp_path / "src"
        root.mkdir()
        cfg = {
            "name": "gstack",
            "path": str(root),
            "type": "generic",
            "include_dirs": [],
            "include_files": ["absent.md"],
        }
        assert walk_generic_source(cfg, strict=True) == {}

    def test_marker_discovery_failure_refuses(self, tmp_path, monkeypatch):
        import mind_meld.manifest as m

        root = tmp_path / "src"
        skills = root / "skills"
        child = skills / "roadmap"
        child.mkdir(parents=True)
        (child / ".extend-root").write_text("")
        (child / "SKILL.md").write_text("x")
        real_scandir = os.scandir

        def boom(path):
            if Path(path) == skills:
                raise OSError("scan failed")
            return real_scandir(path)

        monkeypatch.setattr(m.os, "scandir", boom)
        cfg = {
            "name": "codex",
            "path": str(root),
            "type": "generic",
            "include_dirs": ["skills"],
        }
        with pytest.raises(SnapshotError, match="could not be enumerated"):
            marker_skip_globs(cfg, strict=True)

    def test_unreadable_excluded_subtree_is_not_traversed(self, tmp_path, monkeypatch):
        import mind_meld.manifest as m

        root = tmp_path / "src"
        docs = root / "docs"
        # Exercise the source-root exemption: docs/.git now excludes docs
        # itself under the nested-checkout policy.
        git = root / ".git"
        git.mkdir(parents=True)
        docs.mkdir()
        (docs / "ok.md").write_text("ok")
        (git / "objects").mkdir()
        scanned = []
        real_scandir = os.scandir

        def tracking(path):
            scanned.append(Path(path))
            if Path(path) == git:
                raise PermissionError("denied")
            return real_scandir(path)

        monkeypatch.setattr(m.os, "scandir", tracking)
        cfg = {
            "name": "gstack",
            "path": str(root),
            "type": "generic",
            "include_dirs": ["."],
        }
        files = walk_generic_source(cfg, strict=True)
        assert "docs/ok.md" in files
        assert git not in scanned

    def test_strict_failure_independent_of_on_skip(self, tmp_path, monkeypatch):
        path = tmp_path / "a.md"
        path.write_text("x")
        real_stat = Path.stat

        def boom(self, *a, **kw):
            if self == path:
                raise PermissionError("denied")
            return real_stat(self, *a, **kw)

        real_lstat = Path.lstat

        def lboom(self):
            # Python 3.14's Path.lstat bypasses Path.stat (calls os.lstat).
            if self == path:
                raise PermissionError("denied")
            return real_lstat(self)

        monkeypatch.setattr(Path, "stat", boom)
        monkeypatch.setattr(Path, "lstat", lboom)
        with pytest.raises(SnapshotError):
            _record_file(path, tmp_path, 1_000_000, on_skip=None, strict=True, source_name="claude")

    def test_claude_leaf_symlink_skipped_without_tombstone_or_target_bytes(self, tmp_path):
        claude = tmp_path / ".claude"
        memory = claude / "projects" / "p" / "memory"
        memory.mkdir(parents=True)
        secret = tmp_path / "secret.md"
        secret.write_text("do-not-publish")
        (memory / "note.md").write_text("local")
        (memory / "link.md").symlink_to(secret)
        files = walk_claude_source(claude, strict=True, source_name="claude")
        assert "projects/p/memory/note.md" in files
        assert "projects/p/memory/link.md" not in files
        secret_digest = hashlib.sha256(b"do-not-publish").hexdigest()
        assert all(info["sha256"] != secret_digest for info in files.values())

    def test_strict_oversized_new_file_still_skips(self, tmp_path):
        skipped = []
        path = tmp_path / "big.bin"
        path.write_bytes(b"x" * 200)
        result = _record_file(
            path,
            tmp_path,
            50,
            on_skip=lambda p, r: skipped.append((p, r)),
            strict=True,
            source_name="claude",
        )
        assert result is None
        assert skipped and "exceeds max_file_size" in skipped[0][1]

    def test_discovered_child_vanishing_refuses(self, tmp_path, monkeypatch):
        import mind_meld.manifest as m

        root = tmp_path / "src"
        docs = root / "docs"
        nested = docs / "nested"
        nested.mkdir(parents=True)
        (nested / "b.md").write_text("x")
        real_scandir = os.scandir

        def vanish(path):
            if Path(path) == nested:
                raise FileNotFoundError("gone")
            return real_scandir(path)

        monkeypatch.setattr(m.os, "scandir", vanish)
        cfg = {
            "name": "gstack",
            "path": str(root),
            "type": "generic",
            "include_dirs": ["docs"],
        }
        with pytest.raises(SnapshotError, match="disappeared while being read"):
            walk_generic_source(cfg, strict=True)


def _tweak_stat(st, *, size=0, mtime_ns=0, ino=0):
    return os.stat_result(
        (
            st.st_mode,
            st.st_ino + ino,
            st.st_dev,
            st.st_nlink,
            st.st_uid,
            st.st_gid,
            st.st_size + size,
            st.st_atime,
            st.st_mtime,
            st.st_ctime,
            st.st_atime_ns,
            st.st_mtime_ns + mtime_ns,
            st.st_ctime_ns,
        )
    )


class TestSnapshotChangedClassification:
    """Track 75A: only per-file changed/vanished/grew is transient, per raise site."""

    def test_subclass_keeps_snapshot_error_handlers(self):
        assert issubclass(SnapshotChanged, SnapshotError)
        with pytest.raises(SnapshotError):
            raise SnapshotChanged("x", "changed")
        assert SnapshotChanged("x").reason == "changed"

    def test_missing_file_is_vanished(self, tmp_path):
        with pytest.raises(SnapshotChanged, match="disappeared while being read") as exc:
            read_file_revision(
                tmp_path / "gone.md", max_file_size=1000, retain_bytes=False, base=tmp_path
            )
        assert exc.value.reason == "vanished"

    def test_vanish_after_read_is_vanished(self, tmp_path, monkeypatch):
        path = tmp_path / "a.md"
        path.write_text("hello")
        real_lstat = Path.lstat
        calls = {"n": 0}

        def vanish_late(self):
            if self == path:
                calls["n"] += 1
                if calls["n"] >= 2:
                    raise FileNotFoundError("gone")
            return real_lstat(self)

        monkeypatch.setattr(Path, "lstat", vanish_late)
        with pytest.raises(SnapshotChanged) as exc:
            read_file_revision(path, max_file_size=1000, retain_bytes=False, base=tmp_path)
        assert exc.value.reason == "vanished"

    def test_descriptor_change_is_changed(self, tmp_path, monkeypatch):
        import mind_meld.manifest as m

        path = tmp_path / "a.md"
        path.write_text("hello")
        real_fstat = os.fstat
        calls = {"n": 0}

        def mutating_fstat(fd):
            st = real_fstat(fd)
            calls["n"] += 1
            return _tweak_stat(st, mtime_ns=1) if calls["n"] >= 2 else st

        monkeypatch.setattr(m.os, "fstat", mutating_fstat)
        with pytest.raises(SnapshotChanged) as exc:
            read_file_revision(path, max_file_size=1000, retain_bytes=False, base=tmp_path)
        assert exc.value.reason == "changed"

    def test_growth_during_read_is_grew(self, tmp_path, monkeypatch):
        import mind_meld.manifest as m

        path = tmp_path / "grow.bin"
        path.write_bytes(b"ab")
        real_read = os.read
        chunks = iter([b"a", b"b", b"c"])

        def growing(fd, n):
            return next(chunks, None) or real_read(fd, n)

        monkeypatch.setattr(m.os, "read", growing)
        with pytest.raises(SnapshotChanged) as exc:
            read_file_revision(path, max_file_size=2, retain_bytes=True, base=tmp_path)
        assert exc.value.reason == "grew"

    def test_under_cap_at_lstat_over_cap_at_descriptor_is_grew(self, tmp_path, monkeypatch):
        path = tmp_path / "grow.bin"
        path.write_bytes(b"0123456789")
        real_lstat = Path.lstat
        calls = {"n": 0}

        def small_first(self):
            st = real_lstat(self)
            if self == path:
                calls["n"] += 1
                if calls["n"] == 1:
                    return _tweak_stat(st, size=-7)
            return st

        monkeypatch.setattr(Path, "lstat", small_first)
        with pytest.raises(SnapshotChanged, match="grew beyond max_file_size") as exc:
            read_file_revision(path, max_file_size=5, retain_bytes=False, base=tmp_path)
        assert exc.value.reason == "grew"

    def test_stable_oversize_is_not_transient(self, tmp_path):
        path = tmp_path / "big.bin"
        path.write_bytes(b"0123456789")
        with pytest.raises(_FileTooLarge):
            read_file_revision(path, max_file_size=5, retain_bytes=False, base=tmp_path)

    @pytest.mark.parametrize("kind", ["symlink", "fifo", "directory", "unreadable"])
    def test_confinement_and_read_failures_are_not_transient(self, tmp_path, monkeypatch, kind):
        import mind_meld.manifest as m

        path = tmp_path / "x"
        if kind == "symlink":
            (tmp_path / "t").write_text("t")
            path.symlink_to(tmp_path / "t")
        elif kind == "fifo":
            os.mkfifo(path)
        elif kind == "directory":
            path.mkdir()
        else:
            path.write_text("x")

            def deny(_path):
                raise PermissionError("denied")

            monkeypatch.setattr(m, "_open_nofollow_nonblock", deny)
        with pytest.raises(SnapshotError) as exc:
            read_file_revision(path, max_file_size=1000, retain_bytes=False, base=tmp_path)
        assert not isinstance(exc.value, SnapshotChanged)

    @pytest.mark.parametrize("source_type", ["grok", "muse"])
    def test_hardlink_replacement_is_not_transient(self, tmp_path, source_type):
        base = tmp_path / source_type
        tree = base / ("skills" if source_type == "grok" else "memory")
        tree.mkdir(parents=True)
        path = tree / ("SKILL.md" if source_type == "grok" else "memo.md")
        path.write_text("ok")
        os.link(path, tree / "alias.md")
        with pytest.raises(SnapshotError) as exc:
            read_file_revision(
                path, max_file_size=1000, retain_bytes=False, source_type=source_type, base=base
            )
        assert not isinstance(exc.value, SnapshotChanged)


class TestRecordFileRetryAndHold:
    """Track 75A: one re-read per scanned file, then hold (opt-in) or refuse."""

    def _patch_reads(self, monkeypatch, outcomes):
        import mind_meld.manifest as m

        real = m.read_file_revision
        calls = []

        def fake(path, **kw):
            calls.append(path)
            outcome = outcomes[min(len(calls), len(outcomes)) - 1]
            if outcome == "real":
                return real(path, **kw)
            raise outcome

        monkeypatch.setattr(m, "read_file_revision", fake)
        return calls

    def _file(self, tmp_path):
        path = tmp_path / "a.md"
        path.write_text("hello")
        return path

    def test_settles_on_retry(self, tmp_path, monkeypatch):
        path = self._file(tmp_path)
        calls = self._patch_reads(monkeypatch, [SnapshotChanged("x", "changed"), "real"])
        holds = SourceHolds()
        rel, info = _record_file(
            path, tmp_path, 1000, strict=True, source_name="claude", holds=holds
        )
        assert rel == "a.md"
        assert info["sha256"] == hashlib.sha256(b"hello").hexdigest()
        assert len(calls) == 2
        assert holds.reasons == {}

    def test_still_changing_is_held_after_exactly_two_reads(self, tmp_path, monkeypatch):
        path = self._file(tmp_path)
        calls = self._patch_reads(monkeypatch, [SnapshotChanged("x", "changed")])
        holds = SourceHolds()
        assert _record_file(path, tmp_path, 1000, strict=True, holds=holds) is None
        assert holds.reasons == {"a.md": "changed"}
        assert len(calls) == 2

    def test_second_read_reason_wins(self, tmp_path, monkeypatch):
        path = self._file(tmp_path)
        self._patch_reads(
            monkeypatch, [SnapshotChanged("x", "changed"), SnapshotChanged("y", "vanished")]
        )
        holds = SourceHolds()
        assert _record_file(path, tmp_path, 1000, strict=True, holds=holds) is None
        assert holds.reasons == {"a.md": "vanished"}

    def test_without_collector_still_changing_raises_after_retry(self, tmp_path, monkeypatch):
        path = self._file(tmp_path)
        calls = self._patch_reads(monkeypatch, [SnapshotChanged("x", "changed")])
        with pytest.raises(SnapshotChanged):
            _record_file(path, tmp_path, 1000, strict=True)
        assert len(calls) == 2

    def test_retry_landing_in_non_transient_class_refuses(self, tmp_path, monkeypatch):
        path = self._file(tmp_path)
        self._patch_reads(
            monkeypatch, [SnapshotChanged("x", "changed"), SnapshotError("confinement lost")]
        )
        holds = SourceHolds()
        with pytest.raises(SnapshotError, match="confinement lost") as exc:
            _record_file(path, tmp_path, 1000, strict=True, holds=holds)
        assert not isinstance(exc.value, SnapshotChanged)
        assert holds.reasons == {}

    def test_retry_landing_on_stable_oversize_takes_skip_path(self, tmp_path, monkeypatch):
        path = self._file(tmp_path)
        self._patch_reads(monkeypatch, [SnapshotChanged("x", "grew"), _FileTooLarge(99)])
        skipped = []
        holds = SourceHolds()
        result = _record_file(
            path,
            tmp_path,
            10,
            on_skip=lambda p, r: skipped.append((p, r)),
            strict=True,
            holds=holds,
        )
        assert result is None
        assert holds.reasons == {}
        assert skipped and "exceeds max_file_size" in skipped[0][1]

    def test_non_transient_first_read_is_not_retried(self, tmp_path, monkeypatch):
        path = self._file(tmp_path)
        calls = self._patch_reads(monkeypatch, [SnapshotError("denied")])
        with pytest.raises(SnapshotError, match="denied"):
            _record_file(path, tmp_path, 1000, strict=True, holds=SourceHolds())
        assert len(calls) == 1

    def test_excluded_path_is_never_read_or_held(self, tmp_path, monkeypatch):
        path = tmp_path / "x.tmp"
        path.write_text("x")
        calls = self._patch_reads(monkeypatch, [SnapshotChanged("x", "changed")])
        holds = SourceHolds()
        assert _record_file(path, tmp_path, 1000, strict=True, holds=holds) is None
        assert calls == [] and holds.reasons == {}


def _walker_cfg(kind, root):
    if kind == "generic":
        return {"name": "gstack", "path": str(root), "type": "generic", "include_dirs": ["docs"]}
    return {"name": kind, "path": str(root), "type": kind}


def _walker_tree(kind, tmp_path):
    """Two regular files under the synced subdir of each walker kind."""
    root = tmp_path / kind
    sub = {
        "generic": "docs",
        "grok": "skills",
        "muse": "memory",
        "claude": "projects/p/memory",
    }[kind]
    tree = root / sub
    tree.mkdir(parents=True)
    (tree / "keep.md").write_text("keep")
    (tree / "flaky.md").write_text("flaky")
    return root, tree


def _run_walker(kind, root, **kw):
    if kind == "claude":
        return walk_claude_source(root, strict=True, source_name="claude", **kw)
    walker = {"generic": walk_generic_source, "grok": walk_grok_source, "muse": walk_muse_source}
    return walker[kind](_walker_cfg(kind, root), strict=True, **kw)


class TestWalkerHolds:
    """Track 75A: each walker holds a per-file vanish only when handed a collector."""

    @pytest.mark.parametrize("kind", ["generic", "grok", "muse"])
    def test_probe_vanish_is_a_hold_with_collector(self, tmp_path, monkeypatch, kind):
        root, tree = _walker_tree(kind, tmp_path)
        target = tree / "flaky.md"
        real_lstat = Path.lstat

        def vanish(self):
            if self == target:
                raise FileNotFoundError("gone")
            return real_lstat(self)

        monkeypatch.setattr(Path, "lstat", vanish)
        holds = SourceHolds()
        files = _run_walker(kind, root, holds=holds)
        assert [Path(rel).name for rel in files] == ["keep.md"]
        assert {Path(rel).name: reason for rel, reason in holds.reasons.items()} == {
            "flaky.md": "vanished"
        }

    @pytest.mark.parametrize("kind", ["generic", "grok", "muse"])
    def test_probe_vanish_without_collector_still_refuses(self, tmp_path, monkeypatch, kind):
        root, tree = _walker_tree(kind, tmp_path)
        target = tree / "flaky.md"
        real_lstat = Path.lstat

        def vanish(self):
            if self == target:
                raise FileNotFoundError("gone")
            return real_lstat(self)

        monkeypatch.setattr(Path, "lstat", vanish)
        with pytest.raises(SnapshotError, match="could not be read"):
            _run_walker(kind, root)

    @pytest.mark.parametrize("collector", [False, True])
    @pytest.mark.parametrize("kind", ["generic", "grok", "muse"])
    def test_probe_reprobe_that_succeeds_records_the_file(
        self, tmp_path, monkeypatch, kind, collector
    ):
        # Value: protects=settling per-file disappearance retries during recovery;
        # fails_when=retry depends on a hold collector;
        # why_new=existing cases always supplied a collector; seam=none;
        # no_claim=real writer timing (injected first lstat failure).
        from mind_meld import manifest as manifest_module

        root, tree = _walker_tree(kind, tmp_path)
        target = tree / "flaky.md"
        real_lstat = Path.lstat
        real_probe = manifest_module._stat_collected_file
        state = {"n": 0, "probing": False}

        def probe(*args, **kwargs):
            state["probing"] = True
            try:
                return real_probe(*args, **kwargs)
            finally:
                state["probing"] = False

        def flicker(self):
            if self == target and state["probing"]:
                state["n"] += 1
                if state["n"] == 1:
                    raise FileNotFoundError("gone")
            return real_lstat(self)

        monkeypatch.setattr(manifest_module, "_stat_collected_file", probe)
        monkeypatch.setattr(Path, "lstat", flicker)
        holds = SourceHolds() if collector else None
        files = _run_walker(kind, root, holds=holds)
        assert sorted(Path(rel).name for rel in files) == ["flaky.md", "keep.md"]
        assert state["n"] == 2
        if holds is not None:
            assert holds.reasons == {}

    @pytest.mark.parametrize("kind", ["generic", "grok", "muse"])
    def test_probe_other_oserror_refuses_even_with_collector(self, tmp_path, monkeypatch, kind):
        root, tree = _walker_tree(kind, tmp_path)
        target = tree / "flaky.md"
        real_lstat = Path.lstat

        def deny(self):
            if self == target:
                raise PermissionError("denied")
            return real_lstat(self)

        monkeypatch.setattr(Path, "lstat", deny)
        with pytest.raises(SnapshotError, match="could not be read") as exc:
            _run_walker(kind, root, holds=SourceHolds())
        assert not isinstance(exc.value, SnapshotChanged)

    def test_excluded_vanished_probe_is_skipped_silently(self, tmp_path, monkeypatch):
        root, tree = _walker_tree("generic", tmp_path)
        cfg = {**_walker_cfg("generic", root), "exclude_patterns": ["docs/flaky.md"]}
        target = tree / "flaky.md"
        real_lstat = Path.lstat

        def vanish(self):
            if self == target:
                raise FileNotFoundError("gone")
            return real_lstat(self)

        monkeypatch.setattr(Path, "lstat", vanish)
        holds = SourceHolds()
        files = walk_generic_source(cfg, strict=True, holds=holds)
        assert list(files) == ["docs/keep.md"]
        assert holds.reasons == {}

    @pytest.mark.parametrize("kind", ["claude", "generic", "grok", "muse"])
    def test_still_changing_read_is_held_per_walker(self, tmp_path, monkeypatch, kind):
        import mind_meld.manifest as m

        root, tree = _walker_tree(kind, tmp_path)
        real = m.read_file_revision

        def flaky(path, **kw):
            if Path(path).name == "flaky.md":
                raise SnapshotChanged("changed", "changed")
            return real(path, **kw)

        monkeypatch.setattr(m, "read_file_revision", flaky)
        holds = SourceHolds()
        files = _run_walker(kind, root, holds=holds)
        assert [Path(rel).name for rel in files] == ["keep.md"]
        assert {Path(rel).name: reason for rel, reason in holds.reasons.items()} == {
            "flaky.md": "changed"
        }
        with pytest.raises(SnapshotChanged):
            _run_walker(kind, root)


class _VanishingScandir:
    """os.scandir stand-in whose entry for ``vanish`` fails its stat (renamed away).

    The first stat of that entry succeeds: marker discovery lists the tree before
    the file walk does, and this exercises the file walk's own entry stat.
    """

    def __init__(self, monkeypatch, module, vanish):
        real = os.scandir
        stats = {"n": 0}
        self.stats = stats

        class Entry:
            def __init__(self, entry):
                self._entry = entry
                self.name = entry.name
                self.path = entry.path

            def stat(self, follow_symlinks=True):
                if self.name == vanish:
                    stats["n"] += 1
                    if stats["n"] >= 2:
                        raise FileNotFoundError("gone")
                return self._entry.stat(follow_symlinks=follow_symlinks)

        def fake(path):
            real_cm = real(path)

            class CM:
                def __enter__(self):
                    return [Entry(e) for e in real_cm.__enter__()]

                def __exit__(self, *exc):
                    return real_cm.__exit__(*exc)

            return CM()

        monkeypatch.setattr(module.os, "scandir", fake)


class TestScandirHoldCandidates:
    def _tree(self, tmp_path):
        root = tmp_path / "src"
        docs = root / "docs"
        docs.mkdir(parents=True)
        (docs / "keep.md").write_text("keep")
        (docs / "tmpfile").write_text("x")
        return {"name": "gstack", "path": str(root), "type": "generic", "include_dirs": ["docs"]}

    def test_entry_vanish_becomes_candidate_with_collector(self, tmp_path, monkeypatch):
        import mind_meld.manifest as m

        cfg = self._tree(tmp_path)
        _VanishingScandir(monkeypatch, m, "tmpfile")
        holds = SourceHolds(candidates=set())
        files = walk_generic_source(cfg, strict=True, holds=holds)
        assert list(files) == ["docs/keep.md"]
        assert holds.candidates == {"docs/tmpfile"}
        assert holds.reasons == {}

    @pytest.mark.parametrize("collector", [False, True])
    def test_entry_vanish_refuses_without_candidate_collection(
        self, tmp_path, monkeypatch, collector
    ):
        # Value: protects=entry loss refuses unless candidate validation is enabled;
        # fails_when=holds without candidates silently omit an unclassified entry;
        # why_new=the second old call reused counters and failed in marker discovery;
        # seam=none; no_claim=real concurrent rename timing.
        import mind_meld.manifest as m

        cfg = self._tree(tmp_path)
        scan = _VanishingScandir(monkeypatch, m, "tmpfile")
        holds = SourceHolds() if collector else None
        with pytest.raises(SnapshotError, match="disappeared while being read"):
            walk_generic_source(cfg, strict=True, holds=holds)
        assert scan.stats["n"] == 2

    def test_directory_vanishing_before_its_listing_still_refuses(self, tmp_path, monkeypatch):
        # Value: protects=vanished directories never become file-hold candidates;
        # fails_when=collector-enabled file walks silently skip an unlisted subtree;
        # why_new=the old injection stopped in marker discovery before the file walk;
        # seam=none; no_claim=real concurrent rename timing.
        import mind_meld.manifest as m

        root = tmp_path / "src"
        nested = root / "docs" / "nested"
        nested.mkdir(parents=True)
        (nested / "b.md").write_text("x")
        real_scandir = os.scandir
        real_collect = m._collect_regular_files_scandir
        state = {"file_walk": False, "injected": False}

        def collect(*args, **kwargs):
            state["file_walk"] = True
            try:
                return real_collect(*args, **kwargs)
            finally:
                state["file_walk"] = False

        def vanish(path):
            if Path(path) == nested and state["file_walk"]:
                state["injected"] = True
                raise FileNotFoundError("gone")
            return real_scandir(path)

        monkeypatch.setattr(m, "_collect_regular_files_scandir", collect)
        monkeypatch.setattr(m.os, "scandir", vanish)
        cfg = {"name": "gstack", "path": str(root), "type": "generic", "include_dirs": ["docs"]}
        holds = SourceHolds(candidates=set())
        with pytest.raises(SnapshotError, match="disappeared while being read"):
            walk_generic_source(cfg, strict=True, holds=holds)
        assert state["injected"] is True
        assert holds.candidates == set()


class TestBuildManifestHolds:
    @pytest.mark.parametrize("kind", ["claude", "generic", "grok", "muse"])
    def test_collector_receives_holds_per_source_and_manifest_omits_them(
        self, tmp_path, monkeypatch, kind
    ):
        # Value: protects=all host dispatch routes preserve per-file holds;
        # fails_when=walk_source drops the collector for a host;
        # why_new=Grok and Muse hold tests called walkers directly; seam=none;
        # no_claim=real concurrent writer timing (injected transient).
        import mind_meld.manifest as m

        root, tree = _walker_tree(kind, tmp_path)
        cfg = _walker_cfg(kind, root)
        keep = (tree / "keep.md").relative_to(root).as_posix()
        flaky_rel = (tree / "flaky.md").relative_to(root).as_posix()
        real = m.read_file_revision

        def flaky(path, **kw):
            if Path(path).name == "flaky.md":
                raise SnapshotChanged("changed", "grew")
            return real(path, **kw)

        monkeypatch.setattr(m, "read_file_revision", flaky)
        held: dict = {}
        candidates: dict = {}
        manifest = build_manifest_v2(
            "dev",
            "A",
            [cfg],
            strict=True,
            held=held,
            held_candidates=candidates,
        )
        assert list(manifest["sources"][cfg["name"]]["files"]) == [keep]
        assert held == {cfg["name"]: {flaky_rel: "grew"}}
        assert candidates == {cfg["name"]: set()}
        with pytest.raises(SnapshotChanged):
            build_manifest_v2("dev", "A", [cfg], strict=True)


class TestLoadManifestApplyMetadata53A:
    @pytest.mark.parametrize(
        "entry",
        [
            None,
            "scalar",
            1234,
            True,
            [],
            {},
            {"size": 1},
            {"sha256": None},
            {"sha256": 1234},
            {"sha256": []},
        ],
    )
    def test_invalid_file_metadata_is_manifest_error(self, entry):
        data = {
            "version": 2,
            "sources": {"claude": {"files": {"notes.md": entry}}},
            "tombstones": {},
        }
        with pytest.raises(ManifestError, match="object with a string sha256"):
            load_manifest(serialize_manifest(data))

    @pytest.mark.parametrize("mtime", [1234, True, False, [], {}, None])
    def test_nonstring_mtime_normalizes_to_none(self, mtime):
        data = {
            "version": 2,
            "sources": {"claude": {"files": {"notes.md": {"sha256": "a" * 64, "mtime": mtime}}}},
            "tombstones": {},
        }
        info = load_manifest(serialize_manifest(data))["sources"]["claude"]["files"]["notes.md"]
        assert info["mtime"] is None
        assert info["sha256"] == "a" * 64


@pytest.mark.parametrize("replacement", ["symlink", "hardlink", "hardlink-replacement"])
def test_retry_confinement_loss_still_refuses(tmp_path, monkeypatch, replacement):
    import mind_meld.manifest as m

    # Value: protects=fatal privacy classification on the final scan read;
    # fails_when=identity change masks symlink or hardlink loss as a hold;
    # why_new=existing cases inject the exception, not the actual filesystem race;
    # seam=none; no_claim=real concurrent writer timing.
    path = tmp_path / "memory.md"
    path.write_text("benign local content")
    target = tmp_path / "target.md"
    target.write_text("other benign local content")
    inode = path.stat().st_ino
    original_reader = m.read_file_revision
    original_read = os.read
    attempts = 0
    swapped = False

    def first_changes_then_real_read(*args, **kwargs):
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise SnapshotChanged("synthetic first-attempt change", "changed")
        return original_reader(*args, **kwargs)

    def replace_after_read(fd, size):
        nonlocal swapped
        data = original_read(fd, size)
        if data and not swapped and os.fstat(fd).st_ino == inode:
            swapped = True
            if replacement == "symlink":
                path.unlink()
                path.symlink_to(target)
            elif replacement == "hardlink-replacement":
                path.unlink()
                os.link(target, path)
            else:
                os.link(path, tmp_path / "alias.md")
        return data

    monkeypatch.setattr(m, "read_file_revision", first_changes_then_real_read)
    monkeypatch.setattr(m.os, "read", replace_after_read)
    holds = m.SourceHolds()
    with pytest.raises(SnapshotError) as exc:
        m._record_file(
            path, tmp_path, 1024, strict=True, source_name="muse", source_type="muse", holds=holds
        )
    assert attempts == 2 and swapped
    assert type(exc.value) is SnapshotError
    assert not holds.reasons


@pytest.mark.parametrize("source_type", ["grok", "muse"])
def test_preopen_hardlink_replacement_refuses_before_identity_change(
    tmp_path, monkeypatch, source_type
):
    import mind_meld.manifest as m

    # Value: protects=pre-open replacement cannot mask hardlink privacy;
    # fails_when=identity mismatch raises SnapshotChanged before privacy;
    # why_new=existing hardlink tests begin with an already linked file;
    # seam=none; no_claim=real concurrent timing.
    path = tmp_path / "memory.md"
    path.write_text("old")
    replacement = tmp_path / "replacement.md"
    replacement.write_text("new")
    real_open = m._open_nofollow_nonblock

    def replace_then_open(candidate):
        path.unlink()
        os.link(replacement, path)
        return real_open(candidate)

    monkeypatch.setattr(m, "_open_nofollow_nonblock", replace_then_open)
    with pytest.raises(SnapshotError) as caught:
        read_file_revision(
            path,
            max_file_size=1024,
            retain_bytes=False,
            base=tmp_path,
            source_name=source_type,
            source_type=source_type,
        )
    assert type(caught.value) is SnapshotError
    assert "extra hard link" in str(caught.value)


class TestMatchesIncludePatterns:
    """Segment-aware allowlist used by generic-source include_patterns.

    ``*`` and ``?`` never cross ``/``; ``**`` as a whole segment crosses.
    Deliberately unlike the legacy fnmatch exclude globs.
    """

    def test_empty_list_matches_nothing(self):
        assert not matches_include_patterns("projects/x/checkpoints/a.md", [])

    def test_dir_pattern_matches_any_depth_below(self):
        pats = ["projects/*/checkpoints/**"]
        assert matches_include_patterns("projects/slug/checkpoints/a.md", pats)
        assert matches_include_patterns("projects/slug/checkpoints/sub/b.md", pats)

    def test_star_does_not_cross_slash(self):
        pats = ["projects/*/pair-review/*"]
        assert matches_include_patterns("projects/slug/pair-review/report.md", pats)
        assert not matches_include_patterns("projects/slug/pair-review/branches/b/report.md", pats)

    def test_loose_file_pattern_is_exact_depth(self):
        pats = ["projects/*/*-reviews.jsonl"]
        assert matches_include_patterns("projects/slug/main-reviews.jsonl", pats)
        assert not matches_include_patterns("projects/slug/kbitz/main-reviews.jsonl", pats)

    def test_slug_star_does_not_swallow_extra_segments(self):
        pats = ["projects/*/checkpoints/**"]
        assert not matches_include_patterns("projects/a/b/checkpoints/a.md", pats)

    def test_literal_dots_are_not_regex(self):
        pats = ["projects/*/timeline.jsonl"]
        assert matches_include_patterns("projects/slug/timeline.jsonl", pats)
        assert not matches_include_patterns("projects/slug/timelineXjsonl", pats)

    def test_bare_filename_matches_root_only(self):
        pats = ["retro-context.md"]
        assert matches_include_patterns("retro-context.md", pats)
        assert not matches_include_patterns("projects/slug/retro-context.md", pats)

    def test_double_star_mid_pattern(self):
        pats = ["analytics/**"]
        assert matches_include_patterns("analytics/skill-usage.jsonl", pats)
        assert not matches_include_patterns("projects/slug/analytics/x.jsonl", pats)

    def test_consecutive_double_stars_and_newline_segments(self):
        assert matches_include_patterns("a/b", ["a/**/**/b"])
        assert matches_include_patterns("a/x/y/b", ["a/**/**/b"])
        assert matches_include_patterns("a/b", ["a/**/**"])
        assert matches_include_patterns(
            "projects/slug/checkpoints/line1\nline2.md",
            ["projects/*/checkpoints/**"],
        )
        assert not matches_include_patterns(
            "projects/slug/learnings.jsonl\n",
            ["projects/*/learnings.jsonl"],
        )

    def test_is_excluded_applies_allowlist_after_excludes(self):
        pats = ["projects/*/checkpoints/**", "projects/*/pair-review/*"]
        # Not on the allowlist -> excluded.
        assert _is_excluded("projects/s/review-and-prep/r/x.md", None, None, pats)
        # On the allowlist -> kept.
        assert not _is_excluded("projects/s/checkpoints/a.md", None, None, pats)
        # Exclude glob still wins over an allowlist match.
        assert _is_excluded(
            "projects/s/pair-review/session.yaml",
            ["projects/*/pair-review/session.yaml"],
            None,
            pats,
        )
        # No allowlist configured -> unchanged behavior.
        assert not _is_excluded("projects/s/review-and-prep/r/x.md", None, None, None)
        assert not _is_excluded("projects/s/review-and-prep/r/x.md", None, None, [])


class TestWalkGenericIncludePatterns:
    def _source(self, tmp_path: Path) -> dict[str, Any]:
        base = tmp_path / "gstack"
        slug = base / "projects" / "demo"
        (slug / "checkpoints").mkdir(parents=True)
        (slug / "checkpoints" / "20261022-save.md").write_text("ctx")
        (slug / "review-and-prep" / "run-1").mkdir(parents=True)
        (slug / "review-and-prep" / "run-1" / "scratch.md").write_text("junk")
        (slug / "learnings.jsonl").write_text("{}\n")
        (slug / "manager-asks.json").write_text("{}")
        (slug / "manager-asks.lock").write_text("")
        analytics = base / "analytics"
        analytics.mkdir()
        (analytics / "skill-usage.jsonl").write_text("{}\n")
        (base / "retro-context.md").write_text("notes")
        return {
            "name": "gstack",
            "path": str(base),
            "type": "generic",
            "include_dirs": ["projects", "analytics"],
            "include_files": ["retro-context.md"],
            "include_patterns": [
                "analytics/**",
                "retro-context.md",
                "projects/*/checkpoints/**",
                "projects/*/learnings.jsonl",
                "projects/*/manager-*.json",
            ],
        }

    def test_walk_keeps_only_allowlisted(self, tmp_path):
        files = walk_generic_source(self._source(tmp_path))
        assert set(files) == {
            "projects/demo/checkpoints/20261022-save.md",
            "projects/demo/learnings.jsonl",
            "projects/demo/manager-asks.json",
            "analytics/skill-usage.jsonl",
            "retro-context.md",
        }

    def test_walk_without_allowlist_unchanged(self, tmp_path):
        cfg = self._source(tmp_path)
        del cfg["include_patterns"]
        files = walk_generic_source(cfg)
        assert "projects/demo/review-and-prep/run-1/scratch.md" in files
        assert "projects/demo/manager-asks.lock" in files

    def test_hardlink_between_excluded_and_allowlisted_keeps_allowlisted(self, tmp_path):
        """An earlier-sorting excluded hardlink sibling must not claim the inode
        in `seen` and cause the later-sorting allowlisted sibling to be dropped."""
        cfg = self._source(tmp_path)
        base = Path(cfg["path"])
        excluded_earlier = base / "projects" / "demo" / "archive" / "note.md"
        excluded_earlier.parent.mkdir(parents=True)
        excluded_earlier.write_text("shared inode content")
        allowlisted_later = base / "projects" / "demo" / "checkpoints" / "note.md"
        os.link(excluded_earlier, allowlisted_later)

        files = walk_generic_source(cfg, strict=True)
        assert "projects/demo/checkpoints/note.md" in files
        assert "projects/demo/archive/note.md" not in files

    def test_vanished_excluded_file_with_holds_none_does_not_refuse(self, tmp_path, monkeypatch):
        """Strict walk with holds=None (mm status / recovery mm push) must ignore
        a vanished un-allowlisted file at _stat_collected_file instead of raising
        SnapshotError."""
        cfg = self._source(tmp_path)
        scratch = (
            Path(cfg["path"]) / "projects" / "demo" / "review-and-prep" / "run-1" / "scratch.md"
        )
        real_lstat = Path.lstat

        def _vanish_scratch(self_path: Path, *args, **kwargs):
            if self_path == scratch:
                raise FileNotFoundError(2, "No such file or directory", str(self_path))
            return real_lstat(self_path, *args, **kwargs)

        monkeypatch.setattr(Path, "lstat", _vanish_scratch)
        files = walk_generic_source(cfg, strict=True, holds=None)
        assert "projects/demo/checkpoints/20261022-save.md" in files
        assert "projects/demo/review-and-prep/run-1/scratch.md" not in files


# ── Track 91A: scan-root anchors ───────────────────────────────────────


class TestScanRootsAnchors91A:
    ANCHOR_VALUE = "0123456789abcdef0123456789abcdef"

    @pytest.mark.parametrize(
        "src,expected",
        [
            ({"type": "claude"}, ["projects"]),
            ({"type": "grok"}, ["skills", "commands", "rules", "memory-v2"]),
            ({"type": "muse"}, ["memory"]),
            ({"type": "generic", "include_dirs": ["projects", "skills/"]}, ["projects", "skills"]),
            ({"type": "generic", "include_dirs": ["a", "a", ".", ""]}, ["a", ""]),
            ({"type": "generic", "include_files": ["AGENTS.md"]}, [""]),
            (
                {"type": "generic", "include_dirs": ["skills"], "include_files": ["AGENTS.md"]},
                ["skills", ""],
            ),
            ({"type": "generic"}, []),
        ],
    )
    def test_scan_roots_name_every_folder_the_walker_lists(self, src, expected):
        assert scan_roots(src) == expected

    def test_a_path_belongs_to_the_scan_root_that_lists_it(self):
        src = {
            "type": "generic",
            "include_dirs": ["skills", "plugins"],
            "include_files": ["AGENTS.md"],
        }
        assert scan_root_for(src, "skills/a/SKILL.md") == "skills"
        assert scan_root_for(src, "plugins/x.json") == "plugins"
        assert scan_root_for(src, "AGENTS.md") == ""
        assert scan_root_for(src, "skills") == "skills"
        assert scan_root_for(src, "skillset/x.md") is None  # a prefix is not a folder
        assert scan_root_for(src, "README.md") is None  # under no scan root
        assert scan_root_for({"type": "claude"}, "projects/p/memory/a.md") == "projects"

    def test_write_then_read_round_trips_with_a_private_mode(self, tmp_path):
        (tmp_path / "scan").mkdir()
        write_anchor(tmp_path, "scan", self.ANCHOR_VALUE)
        written = tmp_path / "scan" / ANCHOR_NAME
        assert written.stat().st_mode & 0o777 == 0o600
        assert read_anchor(tmp_path, "scan") == self.ANCHOR_VALUE
        write_anchor(tmp_path, "scan", "f" * 32)
        assert read_anchor(tmp_path, "scan") == "f" * 32

    def test_the_source_root_itself_can_hold_the_anchor(self, tmp_path):
        write_anchor(tmp_path, "", self.ANCHOR_VALUE)
        assert (tmp_path / ANCHOR_NAME).read_text().strip() == self.ANCHOR_VALUE
        assert read_anchor(tmp_path, "") == self.ANCHOR_VALUE

    def test_a_scan_root_that_is_not_there_is_never_created(self, tmp_path):
        with pytest.raises(StorageError):
            write_anchor(tmp_path, "missing", self.ANCHOR_VALUE)
        assert not (tmp_path / "missing").exists()
        assert read_anchor(tmp_path, "missing") is None

    @pytest.mark.parametrize(
        "content",
        [
            "",
            "short\n",
            "G" * 32 + "\n",
            "a" * 31 + "\n",
            "a" * 33 + "\n",
            "a" * 32 + "\nextra\n",
            "a" * 32 + "\n" + "b" * 100,
        ],
        ids=["empty", "short", "not-hex", "31", "33", "trailing-text", "oversized"],
    )
    def test_a_malformed_token_reads_as_none(self, tmp_path, content):
        (tmp_path / "scan").mkdir()
        (tmp_path / "scan" / ANCHOR_NAME).write_text(content)
        assert read_anchor(tmp_path, "scan") is None

    def test_the_walker_never_publishes_the_anchor(self, tmp_path):
        claude = tmp_path / ".claude"
        memory = claude / "projects" / "-Users-user-p" / "memory"
        memory.mkdir(parents=True)
        (memory / "a.md").write_text("a")
        (memory / ANCHOR_NAME).write_text(self.ANCHOR_VALUE + "\n")  # even inside a project folder
        write_anchor(claude, "projects", self.ANCHOR_VALUE)
        assert set(walk_claude_source(claude)) == {"projects/-Users-user-p/memory/a.md"}

        base = tmp_path / "gen"
        (base / "d").mkdir(parents=True)
        (base / "d" / "n.md").write_text("n")
        write_anchor(base, "d", self.ANCHOR_VALUE)
        write_anchor(base, "", self.ANCHOR_VALUE)
        (base / "AGENTS.md").write_text("agents")
        config = {
            "name": "g",
            "path": str(base),
            "type": "generic",
            "include_dirs": ["d"],
            "include_files": ["AGENTS.md"],
        }
        assert set(walk_generic_source(config)) == {"d/n.md", "AGENTS.md"}

    def test_the_name_is_excluded_by_the_hardcoded_list(self):
        assert _is_excluded(f"projects/p/memory/{ANCHOR_NAME}")
        assert _is_excluded(ANCHOR_NAME)


class TestGenerateTombstonesHash91A:
    @staticmethod
    def _pair(prior_sha):
        local = {"sources": {"claude": {"files": {}}}, "tombstones": {}}
        prior = {
            "sources": {"claude": {"files": {"a.md": {"sha256": prior_sha}}}},
            "tombstones": {},
        }
        return local, prior

    def test_a_record_names_the_priors_hash(self):
        local, prior = self._pair("ab" * 32)
        record = generate_tombstones(local, prior, "dev")["claude:a.md"]
        assert record["sha256"] == "ab" * 32

    def test_a_hash_that_is_not_lowercase_hex_is_left_off(self):
        for bad in ("AB" * 32, "ab" * 31, "zz" * 32, None):
            local, prior = self._pair(bad)
            assert "sha256" not in generate_tombstones(local, prior, "dev")["claude:a.md"]

    def test_skip_mint_is_exact_on_source_and_path(self):
        local, prior = self._pair("ab" * 32)
        assert generate_tombstones(local, prior, "dev", skip_mint={("claude", "a.md")}) == {}
        other = generate_tombstones(local, prior, "dev", skip_mint={("gstack", "a.md")})
        assert set(other) == {"claude:a.md"}


def test_build_manifest_v2_on_progress_reports_sources_and_scopes_without_changing_result(tmp_path):
    claude_dir = tmp_path / "claude"
    (claude_dir / "projects" / "-Users-user-a" / "memory").mkdir(parents=True)
    (claude_dir / "projects" / "-Users-user-a" / "memory" / "one.md").write_text("a1")
    (claude_dir / "projects" / "-Users-user-a" / "todos").mkdir(parents=True)
    (claude_dir / "projects" / "-Users-user-a" / "todos" / "t.json").write_text("{}")
    (claude_dir / "projects" / "-Users-user-b" / "memory").mkdir(parents=True)
    (claude_dir / "projects" / "-Users-user-b" / "memory" / "two.md").write_text("b1")

    gstack_dir = tmp_path / "gstack"
    (gstack_dir / "projects" / "my-slug").mkdir(parents=True)
    (gstack_dir / "projects" / "my-slug" / "one.md").write_text("g1")
    (gstack_dir / "projects" / "my-slug" / "two.md").write_text("g2")
    (gstack_dir / "analytics").mkdir(parents=True)
    (gstack_dir / "analytics" / "usage.jsonl").write_text("{}\n")

    grok_dir = tmp_path / "grok"
    (grok_dir / "memory-v2" / "global" / "topics").mkdir(parents=True)
    (grok_dir / "memory-v2" / "global" / "topics" / "note.md").write_text("grok1")
    (grok_dir / "memory-v2" / "global" / "topics" / "other.md").write_text("grok2")

    muse_dir = tmp_path / "muse"
    (muse_dir / "memory").mkdir(parents=True)
    (muse_dir / "memory" / "m.md").write_text("muse1")

    sources_cfg = [
        {"name": "claude", "type": "claude", "path": str(claude_dir)},
        {
            "name": "gstack",
            "type": "generic",
            "path": str(gstack_dir),
            "include_dirs": ["projects", "analytics"],
        },
        {"name": "grok", "type": "grok", "path": str(grok_dir)},
        {"name": "muse", "type": "muse", "path": str(muse_dir)},
    ]

    for strict in (True, False):
        events: list[tuple[str, str]] = []
        with_cb = build_manifest_v2(
            "dev-1",
            "mac-a",
            sources_cfg,
            strict=strict,
            on_progress=lambda src, scope: events.append((src, scope)),
        )
        without_cb = build_manifest_v2("dev-1", "mac-a", sources_cfg, strict=strict)
        assert with_cb["sources"] == without_cb["sources"]
        expected = [
            ("claude", ""),
            ("claude", "projects/-Users-user-a"),
            ("claude", "projects/-Users-user-b"),
            ("gstack", ""),
            ("gstack", "projects"),
            ("gstack", "analytics"),
            ("gstack", "projects/my-slug"),
            ("grok", ""),
            ("grok", "memory-v2/global"),
            ("muse", ""),
        ]
        if strict:
            assert events == expected
        else:
            assert set(events) == set(expected)
            assert events[0] == ("claude", "")
        assert len(events) == len(set(events))

    # Direct walk_source callers with default on_progress=None stay unaffected.
    _, files_claude = walk_source(sources_cfg[0])
    assert set(files_claude) == {
        "projects/-Users-user-a/memory/one.md",
        "projects/-Users-user-a/todos/t.json",
        "projects/-Users-user-b/memory/two.md",
    }


class TestAgyBrainWalker174A:
    def _src(self, brain: Path) -> dict:
        return {
            "name": manifest_mod.AGY_BRAIN_SOURCE_NAME,
            "path": str(brain),
            "type": manifest_mod.AGY_BRAIN_SOURCE_NAME,
        }

    def test_publishes_only_top_level_regular_files_inside_conversation_folders(self, tmp_path):
        brain = tmp_path / "brain"
        conv = brain / "conv-1"
        (conv / ".system_generated" / "steps").mkdir(parents=True)
        (conv / "scratch").mkdir()
        (conv / ".user_uploaded").mkdir()
        (conv / "deeper" / "d").mkdir(parents=True)
        (brain / "empty-conv").mkdir()

        (brain / "stray.md").write_text("stray")
        (brain / ANCHOR_NAME).write_text("0" * 32 + "\n")
        (conv / "spec-draft.md").write_text("# spec")
        (conv / "pass3.diff").write_text("--- a\n+++ b\n")
        (conv / "notes").write_text("plain notes")
        (conv / ".system_generated" / "steps" / "big.bin").write_bytes(b"x" * 64)
        (conv / "scratch" / "x.md").write_text("scratch")
        (conv / ".user_uploaded" / "u.png").write_bytes(b"\x89PNG")
        (conv / "deeper" / "d" / "e.md").write_text("deep")

        outside_file = tmp_path / "outside.md"
        outside_file.write_text("outside")
        (conv / "link.md").symlink_to(outside_file)

        outside_dir = tmp_path / "outside-conv"
        outside_dir.mkdir()
        (outside_dir / "hidden.md").write_text("hidden")
        (brain / "symlinked-conv").symlink_to(outside_dir, target_is_directory=True)

        os.mkfifo(conv / "pipe")

        skips: list[tuple[str, str]] = []
        _, files = walk_source(
            self._src(brain),
            on_skip=lambda p, r: skips.append((p, r)),
            strict=True,
        )

        assert set(files) == {
            "conv-1/spec-draft.md",
            "conv-1/pass3.diff",
            "conv-1/notes",
        }
        symlink_skips = {Path(p).name for p, r in skips if r == "symlink"}
        assert symlink_skips == {"link.md", "symlinked-conv"}

    def test_strict_walk_never_lists_or_opens_conversation_subfolders(self, tmp_path, monkeypatch):
        brain = tmp_path / "brain"
        conv = brain / "conv-1"
        (conv / ".system_generated" / "steps").mkdir(parents=True)
        (conv / "scratch").mkdir()
        (conv / ".user_uploaded").mkdir()
        (conv / "deeper" / "d").mkdir(parents=True)
        (conv / "spec-draft.md").write_text("doc")
        (conv / ".system_generated" / "steps" / "big.bin").write_bytes(b"big")
        (conv / "scratch" / "x.md").write_text("scratch")
        (conv / ".user_uploaded" / "u.png").write_bytes(b"png")
        (conv / "deeper" / "d" / "e.md").write_text("deep")

        scandir_paths: list[Path] = []
        open_paths: list[Path] = []
        real_scandir = os.scandir
        real_open = os.open

        def spy_scandir(path="."):
            scandir_paths.append(Path(path).resolve())
            return real_scandir(path)

        def spy_open(path, *args, **kwargs):
            open_paths.append(Path(path).resolve())
            return real_open(path, *args, **kwargs)

        monkeypatch.setattr(os, "scandir", spy_scandir)
        monkeypatch.setattr(os, "open", spy_open)

        files = manifest_mod.walk_agy_brain_source(self._src(brain), strict=True)
        assert set(files) == {"conv-1/spec-draft.md"}
        assert set(scandir_paths) == {brain.resolve(), conv.resolve()}

        forbidden_roots = [
            (conv / ".system_generated").resolve(),
            (conv / "scratch").resolve(),
            (conv / ".user_uploaded").resolve(),
            (conv / "deeper").resolve(),
        ]
        for recorded in [*scandir_paths, *open_paths]:
            for forbidden in forbidden_roots:
                assert not recorded.is_relative_to(forbidden), (
                    f"walker touched forbidden subfolder path: {recorded}"
                )

    def test_missing_brain_returns_empty_on_strict_walk(self, tmp_path):
        missing = tmp_path / "does-not-exist"
        assert manifest_mod.walk_agy_brain_source(self._src(missing), strict=True) == {}

    def test_nested_git_checkout_folder_is_skipped_and_reported(self, tmp_path):
        brain = tmp_path / "brain"
        repo_conv = brain / "conv-repo"
        (repo_conv / ".git").mkdir(parents=True)
        (repo_conv / ".git" / "HEAD").write_text("ref: refs/heads/main\n")
        (repo_conv / "spec-draft.md").write_text("inside repo")

        ok_conv = brain / "conv-ok"
        ok_conv.mkdir()
        (ok_conv / "keep.md").write_text("keep")

        skips: list[tuple[str, str]] = []
        files = manifest_mod.walk_agy_brain_source(
            self._src(brain),
            on_skip=lambda p, r: skips.append((p, r)),
            strict=True,
        )
        assert set(files) == {"conv-ok/keep.md"}
        assert ("conv-repo", manifest_mod.NESTED_REPO_SKIP_REASON) in skips

    def test_vanishing_entry_between_scandir_and_stat_records_hold_candidate(
        self, tmp_path, monkeypatch
    ):
        brain = tmp_path / "brain"
        conv = brain / "conv-1"
        conv.mkdir(parents=True)
        vanishing = conv / "vanish.md"
        vanishing.write_text("gone")
        kept = conv / "keep.md"
        kept.write_text("kept")

        real_scandir = os.scandir

        class _VanishingEntry:
            def __init__(self, wrapped):
                self._wrapped = wrapped
                self.name = wrapped.name
                self.path = wrapped.path

            def stat(self, *, follow_symlinks=True):
                if self.name == "vanish.md":
                    raise FileNotFoundError(self.path)
                return self._wrapped.stat(follow_symlinks=follow_symlinks)

        class _ScandirCtx:
            def __init__(self, path):
                self._ctx = real_scandir(path)

            def __enter__(self):
                entries = self._ctx.__enter__()
                return (_VanishingEntry(e) for e in entries)

            def __exit__(self, *exc):
                return self._ctx.__exit__(*exc)

        monkeypatch.setattr(os, "scandir", lambda path=".": _ScandirCtx(path))

        holds = manifest_mod.SourceHolds(candidates=set())
        files = manifest_mod.walk_agy_brain_source(
            self._src(brain),
            strict=True,
            holds=holds,
        )
        assert set(files) == {"conv-1/keep.md"}
        assert holds.candidates == {"conv-1/vanish.md"}

    @pytest.mark.parametrize(
        ("rel", "expected"),
        [
            ("a/b", True),
            ("conv-1/spec-draft.md", True),
            ("a", False),
            ("a/b/c", False),
            ("../b", False),
            ("a/..", False),
            ("./b", False),
            ("a/.", False),
            ("/a", False),
            ("/a/b", False),
            ("a//b", False),
            ("a/", False),
            ("", False),
            (None, False),
        ],
    )
    def test_agy_brain_path_allowed_and_scan_roots(self, rel, expected):
        assert manifest_mod.agy_brain_path_allowed(rel) is expected
        src = {"name": "agy-brain", "path": "/tmp/brain", "type": "agy-brain"}
        assert scan_roots(src) == [""]
        assert scan_root_for(src, rel if isinstance(rel, str) else "") == ("" if expected else None)
