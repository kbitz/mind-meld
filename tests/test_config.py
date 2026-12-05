"""Tests for mind_meld.config — TOML load/save, validation."""

import os
import re
from pathlib import Path
from typing import Any

import pytest

from mind_meld import core
from mind_meld.config import (
    _GENERATED_HOST_SKILL_GLOBS,
    _GSTACK_GENERATOR_GLOBS,
    _GSTACK_INCLUDE_PATTERNS,
    _GSTACK_INCLUDE_PATTERNS_1_11_6,
    CAPTURE_BUDGET_MIN_MS,
    DEFAULT_GROK_DIR,
    DEFAULT_SOURCES,
    HOST_USAGE_AUTOPUSH_BUDGET_MIN_MS,
    HOST_USAGE_BUDGET_MAX_MS,
    HOST_USAGE_INTERACTIVE_BUDGET_MIN_MS,
    OPT_IN_SOURCE_NAMES,
    RETIRED_DEFAULT_INCLUDE_PATTERNS,
    RETIRED_SOURCE_NAMES,
    _apply_defaults,
    _configured_sources,
    _validate,
    _validate_exclude_patterns,
    _validate_sources,
    get_default_source,
    get_sources,
    grok_customization_dirs_exist,
    grok_usage_consented,
    load_config,
    patch_config_on_disk,
    resolve_sources,
    save_config,
)
from mind_meld.errors import ConfigError, SnapshotError
from mind_meld.manifest import _is_excluded

# Track 94A: paths the narrowed gstack allowlist must keep local, and paths it
# must still sync. Shared with tests/test_manifest.py's walker test.
GSTACK_ARTIFACT_DIRS94A = (
    "checkpoints",
    "checkpoint-pointers",
    "ceo-plans",
    "plans",
    "designs",
    "specs",
    "briefs",
    "cards",
    "handoffs",
    "deploy-reports",
)
GSTACK_DOCUMENT_EXTENSIONS94A = (
    "md",
    "txt",
    "html",
    "css",
    "json",
    "jsonl",
    "png",
    "jpg",
    "jpeg",
    "gif",
    "svg",
    "webp",
    "pdf",
    "patch",
    "diff",
)
GSTACK_LOCAL_PATHS94A = (
    "projects/acme/manager-status.json",
    "projects/acme/manager-fields.json",
    "projects/acme/manager-watch.json",
    "projects/acme/main-evidence.jsonl",
    "projects/acme/driver-handoff.md",
    "projects/acme/pair-review/session.from-ab12cd34-20261029-205310.yaml",
    "projects/acme/pair-review/run-qa.sh",
    "projects/acme/designs/track/build.cjs",
    "projects/acme/plans/t.autoplan-lean/eng-outside.sh",
    "projects/acme/plans/t.autoplan-lean/eng-outside.stderr",
    "projects/acme/designs/t/chrome-profile/Default/Login Data",
    "projects/acme/designs/t/Shot.PNG",
)
GSTACK_SYNCED_PATHS94A = (
    "projects/acme/driver-handoff-20261030T012053Z.md",
    "projects/acme/pair-review/deploy.md",
    "projects/acme/pair-review/report.md",
    "projects/acme/pair-review/parked-bugs.md",
    "projects/acme/main-reviews.jsonl",
    "projects/acme/x-card.md",
    "projects/acme/x-autoplan-1.md",
    # Owner decision 2026-10-29: these keep syncing.
    "analytics/skill-usage.jsonl",
    "projects/acme/question-log.jsonl",
    "projects/acme/question-events.jsonl",
    "projects/acme/question-preferences.json",
    "projects/acme/taste-profile.json",
)


def _gstack_default_excluded94a(rel: str) -> bool:
    gstack = next(s for s in DEFAULT_SOURCES if s["name"] == "gstack")
    return _is_excluded(rel, gstack["exclude_patterns"], None, gstack["include_patterns"])


class TestGstackIncludeNarrowing94A:
    """Track 94A: machine-local gstack files and artifact-dir clutter stay local."""

    @pytest.mark.parametrize("rel", GSTACK_LOCAL_PATHS94A)
    def test_machine_local_path_is_out(self, rel):
        assert _gstack_default_excluded94a(rel)

    @pytest.mark.parametrize("rel", GSTACK_SYNCED_PATHS94A)
    def test_reader_backed_path_is_in(self, rel):
        assert not _gstack_default_excluded94a(rel)

    @pytest.mark.parametrize("directory", GSTACK_ARTIFACT_DIRS94A)
    def test_artifact_dir_admits_every_document_type_at_any_depth(self, directory):
        for extension in GSTACK_DOCUMENT_EXTENSIONS94A:
            for rel in (f"{directory}/a.{extension}", f"{directory}/one/two/a.{extension}"):
                assert not _gstack_default_excluded94a(f"projects/acme/{rel}"), rel

    @pytest.mark.parametrize("directory", GSTACK_ARTIFACT_DIRS94A)
    def test_artifact_dir_rejects_non_document_types(self, directory):
        for name in ("run.sh", "build.cjs", "x.stderr", "x.yaml", "no-extension"):
            assert _gstack_default_excluded94a(f"projects/acme/{directory}/{name}")

    def test_frozen_list_is_the_shipped_default(self):
        assert len(_GSTACK_INCLUDE_PATTERNS_1_11_6) == 44
        assert len(set(_GSTACK_INCLUDE_PATTERNS_1_11_6)) == 44
        for removed in (
            "projects/*/manager-*.json",
            "projects/*/*-evidence.jsonl",
            "projects/*/driver-handoff*.md",
            "projects/*/pair-review/*",
            "projects/*/designs/**",
        ):
            assert removed in _GSTACK_INCLUDE_PATTERNS_1_11_6
            assert removed not in _GSTACK_INCLUDE_PATTERNS
        assert set(_GSTACK_INCLUDE_PATTERNS_1_11_6) != set(_GSTACK_INCLUDE_PATTERNS)
        assert RETIRED_DEFAULT_INCLUDE_PATTERNS["gstack"] == (
            frozenset(_GSTACK_INCLUDE_PATTERNS_1_11_6),
        )

    def test_default_list_shape(self):
        assert len(_GSTACK_INCLUDE_PATTERNS) == len(set(_GSTACK_INCLUDE_PATTERNS)) == 184
        generated = [p for p in _GSTACK_INCLUDE_PATTERNS if "/**/*." in p]
        assert len(generated) == len(GSTACK_ARTIFACT_DIRS94A) * len(GSTACK_DOCUMENT_EXTENSIONS94A)


def _pinned_gstack94a(patterns):
    return {
        "name": "gstack",
        "path": "~/.gstack",
        "type": "generic",
        "include_dirs": ["projects"],
        "include_patterns": patterns,
    }


class TestRetiredIncludeDefaults94A:
    """Track 94A: a config pinning the previous default list is offered the new one."""

    def test_previous_list_is_offered_with_the_new_default(self):
        diffs = core._compute_recommended_includes_diff(
            [_pinned_gstack94a(list(_GSTACK_INCLUDE_PATTERNS_1_11_6))]
        )
        assert diffs == [
            ("gstack", list(_GSTACK_INCLUDE_PATTERNS), list(_GSTACK_INCLUDE_PATTERNS_1_11_6))
        ]

    def test_reordered_previous_list_is_still_offered(self):
        pinned = list(reversed(_GSTACK_INCLUDE_PATTERNS_1_11_6))
        diffs = core._compute_recommended_includes_diff([_pinned_gstack94a(pinned)])
        assert [(name, replaced) for name, _patterns, replaced in diffs] == [("gstack", pinned)]

    def test_current_default_is_not_offered(self):
        assert (
            core._compute_recommended_includes_diff(
                [_pinned_gstack94a(list(_GSTACK_INCLUDE_PATTERNS))]
            )
            == []
        )

    def test_edited_previous_list_stays_the_owners_choice(self):
        pinned = [*_GSTACK_INCLUDE_PATTERNS_1_11_6, "projects/*/mine.md"]
        assert core._compute_recommended_includes_diff([_pinned_gstack94a(pinned)]) == []
        dropped = list(_GSTACK_INCLUDE_PATTERNS_1_11_6)[1:]
        assert core._compute_recommended_includes_diff([_pinned_gstack94a(dropped)]) == []

    def test_empty_list_stays_the_owners_choice(self):
        assert core._compute_recommended_includes_diff([_pinned_gstack94a([])]) == []

    def test_absent_key_is_offered_with_no_replaced_list(self):
        source = _pinned_gstack94a([])
        del source["include_patterns"]
        assert core._compute_recommended_includes_diff([source]) == [
            ("gstack", list(_GSTACK_INCLUDE_PATTERNS), None)
        ]

    def test_non_generic_source_is_skipped(self):
        source = _pinned_gstack94a(list(_GSTACK_INCLUDE_PATTERNS_1_11_6))
        source["type"] = "claude"
        assert core._compute_recommended_includes_diff([source]) == []

    def test_missing_recommended_names_the_pinned_source(self):
        gstack = next(s for s in DEFAULT_SOURCES if s["name"] == "gstack")

        def config_with(patterns):
            source = _pinned_gstack94a(patterns)
            source["exclude_patterns"] = list(gstack["exclude_patterns"])
            return {"sync": {"sources": [source]}}

        previous = config_with(list(_GSTACK_INCLUDE_PATTERNS_1_11_6))
        assert core._config_missing_recommended_excludes(previous) == ["gstack"]
        current = config_with(list(_GSTACK_INCLUDE_PATTERNS))
        assert core._config_missing_recommended_excludes(current) == []


class TestGstackGeneratorExcludes72B:
    def test_default_order_and_retained_categories(self):
        gstack = next(s for s in DEFAULT_SOURCES if s["name"] == "gstack")
        patterns = gstack["exclude_patterns"]
        assert patterns == [
            "config.yaml",
            "projects/*/repo-mode.json",
            "projects/*/land-deploy-confirmed",
            "analytics/.last-sync-*",
            "projects/*/decisions.active.json",
            "projects/*/brain-cache/*",
            "projects/*/pair-review/session.yaml",
            *_GSTACK_GENERATOR_GLOBS,
        ]
        assert patterns is not _GSTACK_GENERATOR_GLOBS
        for omitted in (
            "*/node_modules/*",
            "*.tar*",
            "tools",
            "fixture",
            "fixtures",
            "compact-snapshots",
            "ranking-summaries",
        ):
            assert not any(omitted in p for p in patterns)

    @pytest.mark.parametrize(
        ("glob", "rel"),
        [
            # Measured 2026-10-13 path shapes, with neutral project slugs.
            ("projects/*/venv/*", "projects/acme/wheel-20260906/venv/pyvenv.cfg"),
            ("projects/*/*.app/*", "projects/acme/spikes/artifacts/Spike.app/Contents/Info.plist"),
            (
                "projects/*/.qa-evidence/*",
                "projects/acme/review/qa/.qa-evidence/001/observation.json",
            ),
            ("*.zip", "projects/acme/usage/redacted-screenshots.zip"),
            ("*.tar", "projects/acme/review-and-prep/track-71c-uncommitted-20261011T201606Z.tar"),
            (
                "*.tar.xz",
                "projects/acme/spikes/artifacts/Spike.app/Contents/Resources/payload.tar.xz",
            ),
            (
                "*.whl",
                "projects/acme/review-and-prep/live-acceptance/wheels/mind_meld-1.5.1-py3-none-any.whl",
            ),
            (
                "*.so",
                "projects/acme/wheel-20260906/venv/lib/python3.11/"
                "site-packages/_cffi_backend.cpython-311-darwin.so",
            ),
            (
                "*.dylib",
                "projects/acme/spikes/artifacts/Spike.app/Contents/Frameworks/"
                "X.framework/Versions/A/Libraries/libEGL.dylib",
            ),
            (
                "*.pak",
                "projects/acme/spikes/artifacts/Spike.app/Contents/Frameworks/"
                "X.framework/Versions/A/Resources/resources.pak",
            ),
            # Synthetic: these six shapes had no measured match on this Mac.
            ("projects/*/.venv/*", "projects/acme/tool/.venv/bin/python"),
            ("*.tgz", "projects/acme/x.tgz"),
            ("*.tar.gz", "projects/acme/x.tar.gz"),
            ("*.tar.bz2", "projects/acme/x.tar.bz2"),
            ("*.tar.zst", "projects/acme/x.tar.zst"),
            ("*.dmg", "projects/acme/x.dmg"),
        ],
    )
    def test_each_glob_matches_its_path_shape(self, glob, rel):
        import fnmatch

        assert glob in _GSTACK_GENERATOR_GLOBS
        assert fnmatch.fnmatchcase(rel, glob)

    @pytest.mark.parametrize(
        "rel",
        [
            "projects/acme/decisions.jsonl",
            "projects/acme/checkpoints/x.md",
            "projects/acme/ceo-plans/x.md",
            "projects/acme/pair-review/report.md",
            "projects/acme/release.targets.md",
            "projects/acme/notes.tar.md",
            "projects/acme/tooling/x.md",
            "projects/acme/fixtures.md",
            "retros/x.md",
            "projects/acme/deno-source/cli/tools/desktop.rs",
            "projects/acme/probe/tests/fixtures/cases.json",
            "projects/acme/review-and-prep/run/compact-snapshots/run-1/receipt.json",
            "projects/acme/review-and-prep/run/ranking-summaries/summary.json",
            "projects/venv/ceo-plans/x.md",
            "projects/Foo.app/decisions.jsonl",
            "projects/acme/x.ZIP",
        ],
    )
    def test_retained_paths_reach_the_walker(self, rel):
        patterns = next(s for s in DEFAULT_SOURCES if s["name"] == "gstack")["exclude_patterns"]
        assert not _is_excluded(rel, patterns)

    def test_node_modules_is_already_globally_excluded(self):
        patterns = next(s for s in DEFAULT_SOURCES if s["name"] == "gstack")["exclude_patterns"]
        assert _is_excluded("projects/acme/web/node_modules/x/index.js", patterns)


class TestValidation:
    def test_valid_config(self):
        config = {
            "device": {"id": "abc123", "name": "MacBook"},
            "storage": {"path": "/tmp/mind-meld"},
        }
        _validate(config)  # should not raise

    def test_missing_device_section(self):
        config = {"storage": {"path": "/tmp"}}
        with pytest.raises(ConfigError, match="missing.*device"):
            _validate(config)

    def test_missing_device_id(self):
        config = {
            "device": {"name": "MacBook"},
            "storage": {"path": "/tmp"},
        }
        with pytest.raises(ConfigError, match="missing.*device.id"):
            _validate(config)

    def test_missing_storage_section(self):
        config = {"device": {"id": "abc", "name": "MacBook"}}
        with pytest.raises(ConfigError, match="missing.*storage"):
            _validate(config)

    def test_missing_storage_path(self):
        config = {
            "device": {"id": "abc", "name": "MacBook"},
            "storage": {},
        }
        with pytest.raises(ConfigError, match="missing.*storage.path"):
            _validate(config)


class TestDefaults:
    def test_applies_sync_defaults(self):
        config = {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": "/tmp/mind-meld"},
        }
        _apply_defaults(config)
        assert config["sync"]["max_file_size"] == 52_428_800
        assert config["crypto"]["argon2_memory_kb"] == 65_536

    def test_does_not_overwrite_existing(self):
        config = {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": "/tmp/mind-meld"},
            "sync": {"claude_dir": "/custom/claude", "max_file_size": 10_000_000},
            "crypto": {"argon2_memory_kb": 32_768},
        }
        _apply_defaults(config)
        assert config["sync"]["max_file_size"] == 10_000_000
        assert config["crypto"]["argon2_memory_kb"] == 32_768


class TestSaveLoad:
    def test_round_trip(self, tmp_path):
        config_path = tmp_path / "config.toml"
        config = {
            "device": {"id": "abc123", "name": "MacBook Pro"},
            "storage": {"path": str(tmp_path / "storage")},
            "sync": {"claude_dir": str(tmp_path / ".claude"), "max_file_size": 52_428_800},
            "crypto": {"argon2_memory_kb": 65_536},
        }
        save_config(config, config_path)
        loaded = load_config(config_path)
        assert loaded["device"]["id"] == "abc123"
        assert loaded["device"]["name"] == "MacBook Pro"
        assert loaded["storage"]["path"]

    def test_load_missing_file_raises(self, tmp_path):
        with pytest.raises(ConfigError, match="config not found"):
            load_config(tmp_path / "nonexistent.toml")

    def test_save_routes_through_fsutil_with_fsync_true(self, tmp_path, monkeypatch):
        """save_config must use fsutil.atomic_write_bytes with fsync=True —
        a corrupt config locks the user out of running mm entirely."""
        from mind_meld import config as config_module

        calls: list[dict] = []
        real_write = config_module.fsutil.atomic_write_bytes

        def spy_write(path, data, *, fsync=False, mode=None):
            calls.append({"path": path, "fsync": fsync, "mode": mode})
            real_write(path, data, fsync=fsync, mode=mode)

        monkeypatch.setattr(config_module.fsutil, "atomic_write_bytes", spy_write)
        config_path = tmp_path / "config.toml"
        config = {
            "device": {"id": "x", "name": "n"},
            "storage": {"path": str(tmp_path / "s")},
            "sync": {"claude_dir": str(tmp_path / ".claude"), "max_file_size": 1},
            "crypto": {"argon2_memory_kb": 1},
        }
        save_config(config, config_path)
        assert len(calls) == 1
        assert calls[0]["fsync"] is True


class TestDefaultSources:
    """Pin DEFAULT_SOURCES contents so accidental list trims become test failures.

    Specifically guards the gstack source's include_files curation (gstack
    config + cross-machine memory + onboarding markers). Adding here widens
    the default sync surface for all new mm installs, so the contents are
    deliberately enumerated.
    """

    def test_claude_source_present(self):
        assert any(s["name"] == "claude" and s["type"] == "claude" for s in DEFAULT_SOURCES)

    def test_gstack_source_present(self):
        assert any(s["name"] == "gstack" and s["type"] == "generic" for s in DEFAULT_SOURCES)

    def test_gstack_include_dirs_unchanged(self):
        gstack = next(s for s in DEFAULT_SOURCES if s["name"] == "gstack")
        assert gstack["include_dirs"] == ["projects", "analytics", "retros"]

    def test_gstack_include_patterns_allowlist(self):
        """The default gstack allowlist covers the context-save/restore
        contract and keeps non-projects content in scope, while leaving
        per-run output (review-prep trees) local."""
        from mind_meld.config import _GSTACK_INCLUDE_PATTERNS

        gstack = next(s for s in DEFAULT_SOURCES if s["name"] == "gstack")
        assert gstack["include_patterns"] == list(_GSTACK_INCLUDE_PATTERNS)
        assert "projects/*/checkpoints/**/*.md" in gstack["include_patterns"]
        assert "projects/*/checkpoint-pointers/**/*.json" in gstack["include_patterns"]
        assert "analytics/**" in gstack["include_patterns"]
        assert "retros/**" in gstack["include_patterns"]
        for f in gstack["include_files"]:
            assert f in gstack["include_patterns"], f
        assert not any("review-and-prep" in p for p in gstack["include_patterns"])

    def test_include_patterns_lists_are_not_aliased(self):
        gstack = next(s for s in DEFAULT_SOURCES if s["name"] == "gstack")
        from mind_meld.config import _GSTACK_INCLUDE_PATTERNS

        assert gstack["include_patterns"] is not _GSTACK_INCLUDE_PATTERNS

    def test_gstack_include_files_contains_memory_content(self):
        """Memory content (retro-context.md, greptile-history.md) must be in the
        default include_files. Added 2026-04-24 for cross-machine memory continuity."""
        gstack = next(s for s in DEFAULT_SOURCES if s["name"] == "gstack")
        assert "retro-context.md" in gstack["include_files"]
        assert "greptile-history.md" in gstack["include_files"]

    def test_gstack_include_files_contains_onboarding_markers(self):
        """Onboarding markers determine which gstack first-run prompts have already
        been seen. Losing them silently re-prompts users on every machine."""
        gstack = next(s for s in DEFAULT_SOURCES if s["name"] == "gstack")
        for marker in (
            ".completeness-intro-seen",
            ".telemetry-prompted",
            ".proactive-prompted",
            ".welcome-seen",
            ".codex-desc-healed",
        ):
            assert marker in gstack["include_files"], f"missing onboarding marker {marker}"

    def test_gstack_include_files_no_longer_contains_config(self):
        """v0.9.3: config.yaml moved from include_files to exclude_patterns.
        It holds gstack version-check tracking (last successful version per
        machine), so syncing it actively breaks the version mechanism on
        whichever machine pulls last."""
        gstack = next(s for s in DEFAULT_SOURCES if s["name"] == "gstack")
        assert "config.yaml" not in gstack["include_files"]

    def test_gstack_exclude_patterns_present(self):
        """5C: per-machine artifacts (repo-mode.json, land-deploy-confirmed)
        must be in the default exclude_patterns. Losing this regression-pins
        the 2026-04-24 first-pull conflict bug. v0.9.3 added
        config.yaml for the gstack version-check reason (see test above).
        v0.11.13 added analytics/.last-sync-* (per-machine cursor files
        that churn-conflict on every pull)."""
        gstack = next(s for s in DEFAULT_SOURCES if s["name"] == "gstack")
        patterns = gstack.get("exclude_patterns") or []
        assert "projects/*/repo-mode.json" in patterns
        assert "projects/*/land-deploy-confirmed" in patterns
        assert "config.yaml" in patterns
        assert "analytics/.last-sync-*" in patterns

    def test_gstack_analytics_last_sync_glob_matches(self):
        """The `analytics/.last-sync-*` glob is meant to match both
        observed cursor files (`.last-sync-line`, `.last-sync-time`).
        Pin the fnmatch behavior so a future glob refactor can't silently
        narrow the match without breaking this test."""
        import fnmatch

        gstack = next(s for s in DEFAULT_SOURCES if s["name"] == "gstack")
        patterns = gstack.get("exclude_patterns") or []
        glob = "analytics/.last-sync-*"
        assert glob in patterns
        assert fnmatch.fnmatch("analytics/.last-sync-line", glob)
        assert fnmatch.fnmatch("analytics/.last-sync-time", glob)
        # And does NOT match the user-meaningful append-only logs in
        # the same directory.
        assert not fnmatch.fnmatch("analytics/skill-usage.jsonl", glob)
        assert not fnmatch.fnmatch("analytics/eureka.jsonl", glob)

    def test_gstack_excludes_derived_caches(self):
        """v0.12.51: the two derived-cache globs from the 2026-09-01 conflict-log
        analysis. `decisions.active.json` is gstack's minified one-line snapshot
        of `decisions.jsonl` (which mm already merges) and was the single most
        frequent conflict on the fleet -- 18 of 88. `brain-cache/*` is gbrain's
        per-machine cache -- 7 more."""
        gstack = next(s for s in DEFAULT_SOURCES if s["name"] == "gstack")
        patterns = gstack.get("exclude_patterns") or []
        assert "projects/*/decisions.active.json" in patterns
        assert "projects/*/brain-cache/*" in patterns
        assert "projects/*/pair-review/session.yaml" in patterns

    def test_gstack_derived_cache_globs_match_observed_paths(self):
        """Pin fnmatch behavior against the real observed rel_paths so a glob
        refactor can't silently stop matching. Critically, the source of truth
        `decisions.jsonl` must STAY in scope -- it merges cleanly and is what
        the excluded snapshot is rebuilt from."""
        import fnmatch

        snapshot = "projects/*/decisions.active.json"
        brain = "projects/*/brain-cache/*"
        assert fnmatch.fnmatch("projects/kbitz-mind-meld/decisions.active.json", snapshot)
        assert fnmatch.fnmatch("projects/org-capsule-cli/decisions.active.json", snapshot)
        assert fnmatch.fnmatch("projects/kbitz-mind-meld/brain-cache/_meta.json", brain)
        # The append-only log that feeds the snapshot must NOT be excluded.
        assert not fnmatch.fnmatch("projects/kbitz-mind-meld/decisions.jsonl", snapshot)
        assert not fnmatch.fnmatch("projects/kbitz-mind-meld/decisions.jsonl", brain)
        assert not fnmatch.fnmatch("projects/kbitz-mind-meld/decisions.archive.jsonl", snapshot)

    def test_gstack_excludes_pair_review_session_yaml_only(self):
        """Track 47A: session.yaml is a live per-machine state machine.
        Prose artifacts stay in scope for cross-machine resume."""
        import fnmatch

        gstack = next(s for s in DEFAULT_SOURCES if s["name"] == "gstack")
        patterns = gstack.get("exclude_patterns") or []
        glob = "projects/*/pair-review/session.yaml"
        assert glob in patterns
        assert fnmatch.fnmatch("projects/kbitz-bolt/pair-review/session.yaml", glob)
        assert not fnmatch.fnmatch("projects/kbitz-bolt/pair-review/deploy.md", glob)
        assert not fnmatch.fnmatch("projects/kbitz-bolt/pair-review/report.md", glob)
        assert not fnmatch.fnmatch("projects/kbitz-bolt/pair-review/parked-bugs.md", glob)
        assert not fnmatch.fnmatch("projects/kbitz-bolt/full-review/session.yaml", glob)

    def test_codex_excludes_host_managed_system_skills(self):
        """v0.12.51: `skills/.system/*` is Codex's OWN bundled skill payload,
        reinstalled by Codex and version-stamped in
        `.codex-system-skills.marker`. Two Macs on different Codex builds
        diverge by construction -- this produced 17 conflicts in one pull, none
        of them a file either machine authored. Codex-only: OpenCode has no
        `skills/.system`."""
        import fnmatch

        codex = next(s for s in DEFAULT_SOURCES if s["name"] == "codex")
        patterns = codex.get("exclude_patterns") or []
        assert "skills/.system/*" in patterns
        glob = "skills/.system/*"
        for observed in (
            "skills/.system/.codex-system-skills.marker",
            "skills/.system/imagegen/SKILL.md",
            "skills/.system/imagegen/references/cli.md",
            "skills/.system/plugin-creator/scripts/validate_plugin.py",
        ):
            assert fnmatch.fnmatch(observed, glob), observed
        # User-authored skills stay in scope.
        assert not fnmatch.fnmatch("skills/my-own-skill/SKILL.md", glob)

    def test_codex_entry_carries_every_generated_host_skill_glob(self):
        """v0.12.51/37B: gstack-extend RENDERS these skills per host from one
        shared source. The opencode consumer is gone; the codex entry must
        still carry the full set so a glob added to the constant actually
        takes effect.
        """
        src = next(s for s in DEFAULT_SOURCES if s["name"] == "codex")
        patterns = src.get("exclude_patterns") or []
        for glob in _GENERATED_HOST_SKILL_GLOBS:
            assert glob in patterns, f"codex is missing {glob}"

    def test_generated_host_skill_lists_are_not_aliased(self):
        """`get_default_source` hands these lists to callers that mutate them,
        so the codex entry must own a distinct list object from the shared
        constant even though it is now the only consumer."""
        codex = next(s for s in DEFAULT_SOURCES if s["name"] == "codex")
        assert codex["exclude_patterns"] is not _GENERATED_HOST_SKILL_GLOBS

    def test_gstack_extend_source_present(self):
        assert any(s["name"] == "gstack-extend" and s["type"] == "generic" for s in DEFAULT_SOURCES)

    def test_gstack_extend_syncs_projects_and_per_host_run_history(self):
        """`projects/` is the per-project state slot, and `analytics/stage-runs/*.jsonl`
        is gstack-extend's per-host run history; root bookkeeping and the rest
        of `analytics/` (`stage-runs.jsonl`, `skill-usage.jsonl`, `workflow-metrics/`)
        stay local."""
        ext = next(s for s in DEFAULT_SOURCES if s["name"] == "gstack-extend")
        assert ext["include_dirs"] == ["projects", "analytics/stage-runs"]
        assert ext["include_files"] == []
        assert ext["include_patterns"] == ["projects/**", "analytics/stage-runs/*.jsonl"]
        assert ext["exclude_patterns"] == []

    def test_gstack_extend_include_patterns_are_not_aliased(self):
        from mind_meld.config import _GSTACK_EXTEND_INCLUDE_PATTERNS, get_default_source

        ext = next(s for s in DEFAULT_SOURCES if s["name"] == "gstack-extend")
        assert ext["include_patterns"] is not _GSTACK_EXTEND_INCLUDE_PATTERNS
        copied = get_default_source("gstack-extend")
        assert copied is not None
        assert copied["include_patterns"] is not ext["include_patterns"]
        assert copied["include_dirs"] is not ext["include_dirs"]

    def test_retired_default_include_dirs_pins_old_gstack_extend_default(self):
        from mind_meld.config import RETIRED_DEFAULT_INCLUDE_DIRS

        assert RETIRED_DEFAULT_INCLUDE_DIRS == {
            "gstack-extend": (frozenset({"projects"}),),
        }

    def test_codex_source_syncs_only_durable_customization(self):
        codex = next(s for s in DEFAULT_SOURCES if s["name"] == "codex")
        assert codex["type"] == "generic"
        assert codex["include_dirs"] == ["skills", "plugins"]
        assert codex["include_files"] == ["AGENTS.md"]
        assert codex["exclude_patterns"] == [
            "skills/gstack-*",
            "skills/gstack/*",
            "skills/log-work/*",
            "skills/retro-fleet/*",
            "skills/.system/*",
            # Track 91A: Codex installs and removes plugin version folders itself; a
            # removal there would read as a deletion and delete a peer's copy.
            "plugins/cache/*",
            "plugins/.remote-plugin-install-staging/*",
            *_GENERATED_HOST_SKILL_GLOBS,
        ]

    def test_codex_default_source_excludes_gstack_runtime_root_and_keeps_user_skill(self, tmp_path):
        """Criterion 1 (Track 127A): a fresh codex source built from DEFAULT_SOURCES
        excludes skills/gstack/SKILL.md, skills/gstack/.source-path and
        skills/gstack/plan-design-review/SKILL.md, and still includes a
        user-authored skill."""
        from mind_meld import manifest
        from mind_meld.config import get_default_source

        source = get_default_source("codex")
        assert source is not None
        source["path"] = str(tmp_path / "codex")
        all_paths = (
            "skills/gstack/SKILL.md",
            "skills/gstack/.source-path",
            "skills/gstack/plan-design-review/SKILL.md",
            "skills/my-skill/SKILL.md",
        )
        for rel in all_paths:
            path = Path(source["path"]) / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(rel, encoding="utf-8")

        walked = manifest.walk_generic_source(source)
        assert set(walked) == {"skills/my-skill/SKILL.md"}

        control = {
            **source,
            "exclude_patterns": [p for p in source["exclude_patterns"] if p != "skills/gstack/*"],
        }
        assert set(manifest.walk_generic_source(control)) == set(all_paths)

    def test_explicit_codex_config_migrates_gstack_runtime_exclude_without_tombstones(
        self, tmp_path, monkeypatch
    ):
        """Criterion 8 (Track 127A): an explicit codex source that lacks
        skills/gstack/* is named by the recommended-excludes check,
        mm migrate-config appends the glob and keeps the owner's own
        exclusions, and the next manifest mints no tombstone for the newly
        excluded paths."""
        from mind_meld import config, manifest

        default = next(s for s in DEFAULT_SOURCES if s["name"] == "codex")
        source = {
            **default,
            "path": str(tmp_path / "codex"),
            "exclude_patterns": [p for p in default["exclude_patterns"] if p != "skills/gstack/*"]
            + ["custom/*"],
        }
        gstack_rels = (
            "skills/gstack/SKILL.md",
            "skills/gstack/.source-path",
            "skills/gstack/plan-design-review/SKILL.md",
        )
        for rel in (*gstack_rels, "skills/my-skill/SKILL.md"):
            path = Path(source["path"]) / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(rel, encoding="utf-8")
        path = tmp_path / "config.toml"
        cfg_data = {
            "device": {"id": "abc123", "name": "review"},
            "storage": {"path": str(tmp_path / "store")},
            "sync": {"sources": [source]},
        }
        save_config(cfg_data, path)
        monkeypatch.setattr(config, "CONFIG_PATH", path)
        assert core._config_missing_recommended_excludes(load_config(path)) == ["codex"]

        prior = manifest.build_manifest_v2("abc123", "review", [source])
        assert set(prior["sources"]["codex"]["files"]) == {
            *gstack_rels,
            "skills/my-skill/SKILL.md",
        }
        before = path.read_bytes()
        assert core._migrate_config_core(yes=True, dry_run=True) is False
        assert path.read_bytes() == before
        assert core._migrate_config_core(yes=True, dry_run=False) is True
        migrated_cfg = load_config(path)
        assert core._config_missing_recommended_excludes(migrated_cfg) == []
        migrated = migrated_cfg["sync"]["sources"][0]
        assert "skills/gstack/*" in migrated["exclude_patterns"]
        assert "custom/*" in migrated["exclude_patterns"]
        assert core._migrate_config_core(yes=True, dry_run=False) is False

        local = manifest.build_manifest_v2("abc123", "review", [migrated])
        filtered = core._filter_excluded_paths(prior, {"codex": migrated["exclude_patterns"]})
        assert set(local["sources"]["codex"]["files"]) == {"skills/my-skill/SKILL.md"}
        assert manifest.generate_tombstones(local, filtered, "abc123") == {}
        for rel in gstack_rels:
            assert (Path(source["path"]) / rel).is_file()

    def test_init_help_names_bounded_wait_for_key_header(self):
        """Criterion 10 (Track 127A): mm init --help names the bounded two-minute
        wait instead of saying init 'waits until Syncthing delivers mm-crypto-init'."""
        from typer.testing import CliRunner

        from mind_meld.cli import app

        res = CliRunner().invoke(app, ["init", "--help"])
        assert res.exit_code == 0, res.output
        # CI colors and boxes the help; codes and borders split the sentence.
        raw = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", res.stdout)
        text = " ".join(raw.replace("│", " ").split())
        assert "waits up to two minutes for Syncthing to deliver mm-crypto-init" in text
        assert "waits until Syncthing delivers" not in text

    def test_host_managed_plugin_trees_are_excluded_but_authored_plugins_are_not(self):
        import fnmatch

        codex = next(s for s in DEFAULT_SOURCES if s["name"] == "codex")
        patterns = codex["exclude_patterns"]

        def excluded(path):
            return any(fnmatch.fnmatch(path, p) for p in patterns)

        assert excluded("plugins/cache/openai-curated/gmail/1.2.0/SKILL.md")
        assert excluded("plugins/.remote-plugin-install-staging/abc123/manifest.json")
        assert not excluded("plugins/my-team-plugin/.codex-plugin/plugin.json")

    def test_explicit_codex_config_migrates_plugin_excludes_without_tombstones(
        self, tmp_path, monkeypatch
    ):
        from mind_meld import config, manifest

        added = {"plugins/cache/*", "plugins/.remote-plugin-install-staging/*"}
        default = next(s for s in DEFAULT_SOURCES if s["name"] == "codex")
        source = {
            **default,
            "path": str(tmp_path / "codex"),
            "exclude_patterns": [p for p in default["exclude_patterns"] if p not in added]
            + ["custom/*"],
        }
        for rel in (
            "plugins/cache/vendor/SKILL.md",
            "plugins/.remote-plugin-install-staging/vendor.json",
            "plugins/team/plugin.json",
        ):
            path = Path(source["path"]) / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(rel)
        path = tmp_path / "config.toml"
        save_config(
            {
                "device": {"id": "abc123", "name": "review"},
                "storage": {"path": str(tmp_path / "store")},
                "sync": {"sources": [source]},
            },
            path,
        )
        monkeypatch.setattr(config, "CONFIG_PATH", path)
        prior = manifest.build_manifest_v2("abc123", "review", [source])
        assert len(prior["sources"]["codex"]["files"]) == 3
        before = path.read_bytes()
        assert core._migrate_config_core(yes=True, dry_run=True) is False
        assert path.read_bytes() == before
        assert core._migrate_config_core(yes=True, dry_run=False) is True
        migrated = load_config(path)["sync"]["sources"][0]
        assert added <= set(migrated["exclude_patterns"])
        assert "custom/*" in migrated["exclude_patterns"]
        assert core._migrate_config_core(yes=True, dry_run=False) is False
        local = manifest.build_manifest_v2("abc123", "review", [migrated])
        filtered = core._filter_excluded_paths(prior, {"codex": migrated["exclude_patterns"]})
        assert set(local["sources"]["codex"]["files"]) == {"plugins/team/plugin.json"}
        assert manifest.generate_tombstones(local, filtered, "abc123") == {}

    def test_generated_skill_excludes_preserve_hand_authored_skills(self):
        import fnmatch

        codex = next(s for s in DEFAULT_SOURCES if s["name"] == "codex")
        patterns = codex["exclude_patterns"]
        assert any(fnmatch.fnmatch("skills/gstack-review/SKILL.md", p) for p in patterns)
        assert any(fnmatch.fnmatch("skills/retro-fleet/SKILL.md", p) for p in patterns)
        assert not any(fnmatch.fnmatch("skills/my-team-tool/SKILL.md", p) for p in patterns)

    def test_grok_default_source_has_no_user_editable_include_fields(self):
        grok = next(s for s in DEFAULT_SOURCES if s["name"] == "grok")
        assert grok == {"name": "grok", "path": DEFAULT_GROK_DIR, "type": "grok"}
        assert DEFAULT_GROK_DIR == "~/.grok"

    def test_retired_source_names_pins_opencode_only(self):
        assert RETIRED_SOURCE_NAMES == frozenset({"opencode"})

    def test_opt_in_source_names_and_legacy_non_explicit_filter(self, tmp_path, monkeypatch):
        monkeypatch.setattr(Path, "home", lambda: tmp_path)
        monkeypatch.setenv("HOME", str(tmp_path))
        for src in DEFAULT_SOURCES:
            Path(src["path"].replace("~", str(tmp_path), 1)).mkdir(parents=True, exist_ok=True)
        assert OPT_IN_SOURCE_NAMES == frozenset({"grok", "muse", "agy"})
        cfg = {
            "device": {"id": "abc123", "name": "review"},
            "storage": {"path": str(tmp_path / "store")},
            "sync": {"disabled_sources": ["muse"]},
        }
        configured, explicit = _configured_sources(cfg, strict=False)
        assert explicit is False
        configured_names = {s["name"] for s in configured}
        assert configured_names & OPT_IN_SOURCE_NAMES == {"muse"}
        resolved_names = {s["name"] for s in get_sources(cfg)}
        assert resolved_names.isdisjoint(OPT_IN_SOURCE_NAMES)
        assert "claude" in resolved_names


class TestExcludePatternsValidation:
    """5C: _validate_sources accepts and validates the new
    exclude_patterns field at load time."""

    def test_valid_exclude_patterns_passes(self):
        sources = [
            {
                "name": "gstack",
                "path": "~/.gstack",
                "type": "generic",
                "exclude_patterns": ["projects/*/cache.json", "**/*.tmp"],
            }
        ]
        _validate_sources(sources)  # must not raise

    def test_no_exclude_patterns_field_passes(self):
        """A source without exclude_patterns is valid (the field is optional)."""
        sources = [{"name": "claude", "path": "~/.claude", "type": "claude"}]
        _validate_sources(sources)

    def test_empty_exclude_patterns_list_passes(self):
        sources = [
            {"name": "gstack", "path": "~/.gstack", "type": "generic", "exclude_patterns": []}
        ]
        _validate_sources(sources)

    def test_non_list_exclude_patterns_raises(self):
        with pytest.raises(ConfigError, match="exclude_patterns must be a list"):
            _validate_exclude_patterns("not-a-list", "gstack")

    def test_non_string_pattern_raises(self):
        with pytest.raises(ConfigError, match=r"exclude_patterns\[0\] must be a string"):
            _validate_exclude_patterns([42, "ok"], "gstack")

    def test_validate_sources_propagates_pattern_error(self):
        sources = [
            {
                "name": "gstack",
                "path": "~/.gstack",
                "type": "generic",
                "exclude_patterns": [42],
            }
        ]
        with pytest.raises(ConfigError, match="exclude_patterns"):
            _validate_sources(sources)

    def test_load_config_raises_on_bad_exclude_patterns_in_toml(self, tmp_path):
        """Headline: malformed exclude_patterns in TOML raises at load
        boundary, not mid-push."""
        config_path = tmp_path / "config.toml"
        config_path.write_text(
            "[device]\n"
            'id = "abc"\n'
            'name = "Mac"\n'
            "[storage]\n"
            f'path = "{tmp_path / "storage"}"\n'
            "[[sync.sources]]\n"
            'name = "gstack"\n'
            'path = "~/.gstack"\n'
            'type = "generic"\n'
            'exclude_patterns = "should-be-a-list"\n'
        )
        with pytest.raises(ConfigError, match="exclude_patterns must be a list"):
            load_config(config_path)

    def test_include_patterns_validation(self):
        ok = [
            {
                "name": "gstack",
                "path": "~/.gstack",
                "type": "generic",
                "include_patterns": ["projects/*/checkpoints/**"],
            }
        ]
        _validate_sources(ok)
        with pytest.raises(ConfigError, match="include_patterns must be a list"):
            _validate_sources([{**ok[0], "include_patterns": "nope"}])
        with pytest.raises(ConfigError, match=r"include_patterns\[0\] must be a string"):
            _validate_sources([{**ok[0], "include_patterns": [42]}])
        for non_generic in ("claude", "grok", "muse"):
            pat = (
                rf"source {non_generic!r} \(type {non_generic!r}\) does not support "
                r"include_patterns; only type 'generic' sources use an allowlist"
            )
            with pytest.raises(ConfigError, match=pat):
                _validate_sources(
                    [
                        {
                            "name": non_generic,
                            "path": f"~/.{non_generic}",
                            "type": non_generic,
                            "include_patterns": ["memory/**"],
                        }
                    ]
                )

    def test_round_trip_preserves_include_patterns(self, tmp_path):
        config = {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": str(tmp_path / "storage")},
            "sync": {
                "sources": [
                    {
                        "name": "gstack",
                        "path": "~/.gstack",
                        "type": "generic",
                        "include_dirs": ["projects"],
                        "include_patterns": ["projects/*/checkpoints/**"],
                    }
                ]
            },
        }
        config_path = tmp_path / "config.toml"
        save_config(config, config_path)
        loaded = load_config(config_path)
        assert loaded["sync"]["sources"][0]["include_patterns"] == ["projects/*/checkpoints/**"]


class TestTomlValueEscaping:
    """5E ship-fix (F2): _toml_value MUST escape special characters in
    strings so user-customized exclude_patterns containing `"`, `\\`, or
    a newline survive `mm migrate-config --yes` without corrupting
    config.toml. Without escaping, the next `mm` invocation fails to
    parse and the install is bricked until the user manually edits."""

    def _parse_toml_value(self, val: str) -> object:
        """Parse a single TOML value via tomllib by wrapping in `k = <val>`."""
        import tomllib

        return tomllib.loads(f"k = {val}")["k"]

    def test_quote_in_string_round_trips_via_tomllib(self):
        from mind_meld.config import _toml_value

        result = _toml_value('foo"bar*')
        assert self._parse_toml_value(result) == 'foo"bar*'

    def test_backslash_in_string_round_trips_via_tomllib(self):
        from mind_meld.config import _toml_value

        result = _toml_value("with\\backslash")
        assert self._parse_toml_value(result) == "with\\backslash"

    def test_newline_in_string_round_trips_via_tomllib(self):
        from mind_meld.config import _toml_value

        result = _toml_value("line1\nline2")
        assert self._parse_toml_value(result) == "line1\nline2"

    def test_string_list_uses_per_element_escape(self):
        from mind_meld.config import _toml_value

        result = _toml_value(['foo"bar', "ok"])
        # Both strings are quoted; the embedded quote is escaped.
        assert '\\"' in result
        assert result.startswith("[")
        assert result.endswith("]")

    def test_round_trip_with_quote_in_exclude_pattern_does_not_corrupt(self, tmp_path):
        """Headline: save_config + load_config + patch_config_on_disk
        round-trip a glob containing a quote. F2 caught a real failure
        path: migrate-config wrote the value back with no escape, the
        next load raised ConfigError on parse."""
        config_path = tmp_path / "config.toml"
        config = {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": str(tmp_path / "storage")},
            "sync": {
                "max_file_size": 52_428_800,
                "sources": [
                    {
                        "name": "gstack",
                        "path": str(tmp_path / ".gstack"),
                        "type": "generic",
                        "include_dirs": ["projects"],
                        # User wrote a custom exclude_pattern containing a quote.
                        "exclude_patterns": ['evil"name.txt', "back\\slash"],
                    }
                ],
            },
            "crypto": {"argon2_memory_kb": 1024},
        }
        save_config(config, config_path)
        # Round-trip through tomllib should succeed.
        loaded = load_config(config_path)
        src = loaded["sync"]["sources"][0]
        assert src["exclude_patterns"] == ['evil"name.txt', "back\\slash"]


class TestExcludePatternsRoundTrip:
    """exclude_patterns survives save → load → save."""

    def test_round_trip_preserves_exclude_patterns(self, tmp_path):
        config_path = tmp_path / "config.toml"
        config = {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": str(tmp_path / "storage")},
            "sync": {
                "max_file_size": 52_428_800,
                "sources": [
                    {
                        "name": "gstack",
                        "path": str(tmp_path / ".gstack"),
                        "type": "generic",
                        "include_dirs": ["projects"],
                        "exclude_patterns": [
                            "projects/*/repo-mode.json",
                            "projects/*/land-deploy-confirmed",
                        ],
                    }
                ],
            },
            "crypto": {"argon2_memory_kb": 1024},
        }
        save_config(config, config_path)
        loaded = load_config(config_path)
        src = loaded["sync"]["sources"][0]
        assert src["exclude_patterns"] == [
            "projects/*/repo-mode.json",
            "projects/*/land-deploy-confirmed",
        ]


class TestGetSources:
    def _base_config(self, tmp_path):
        """Minimal valid config with device and storage sections."""
        return {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": str(tmp_path / "storage")},
        }

    def test_returns_explicit_sources_when_present(self, tmp_path):
        claude_dir = tmp_path / ".claude"
        claude_dir.mkdir()
        config = self._base_config(tmp_path)
        config["sync"] = {
            "max_file_size": 52_428_800,
            "sources": [
                {"name": "claude", "path": str(claude_dir), "type": "claude"},
            ],
        }
        sources = get_sources(config)
        assert len(sources) == 1
        assert sources[0]["name"] == "claude"

    def test_falls_back_to_claude_dir(self, tmp_path, monkeypatch):
        claude_dir = tmp_path / ".claude"
        claude_dir.mkdir()
        # Monkeypatch home to prevent auto-detection of real ~/.gstack
        monkeypatch.setattr(Path, "home", lambda: tmp_path)
        config = self._base_config(tmp_path)
        config["sync"] = {
            "claude_dir": str(claude_dir),
            "max_file_size": 52_428_800,
        }
        sources = get_sources(config)
        assert len(sources) == 1
        assert sources[0]["name"] == "claude"
        assert sources[0]["type"] == "claude"

    def test_returns_default_sources_when_neither(self, tmp_path):
        config = self._base_config(tmp_path)
        # No sync section at all — should use DEFAULT_SOURCES
        # But only sources whose path exists will be returned.
        # Create the default paths so they show up.
        sources = get_sources(config)
        # Paths that don't exist on disk get filtered out, so this
        # may be empty on a test machine. Just verify no crash.
        assert isinstance(sources, list)

    def test_no_auto_detect_gstack_with_explicit_sources(self, tmp_path, monkeypatch):
        """When explicit sync.sources are defined, gstack auto-detection must NOT fire."""
        claude_dir = tmp_path / ".claude"
        claude_dir.mkdir()
        gstack_dir = tmp_path / ".gstack"
        gstack_dir.mkdir()

        # Monkeypatch Path.home() so ~/.gstack resolves to our temp dir
        monkeypatch.setattr(Path, "home", lambda: tmp_path)

        config = self._base_config(tmp_path)
        config["sync"] = {
            "max_file_size": 52_428_800,
            "sources": [
                {"name": "claude", "path": str(claude_dir), "type": "claude"},
            ],
        }
        sources = get_sources(config)
        names = [s["name"] for s in sources]
        assert "gstack" not in names

    def test_auto_detects_gstack_with_claude_dir_fallback(self, tmp_path, monkeypatch):
        """When using claude_dir fallback and ~/.gstack exists, gstack gets auto-detected."""
        claude_dir = tmp_path / ".claude"
        claude_dir.mkdir()
        gstack_dir = tmp_path / ".gstack"
        gstack_dir.mkdir()
        # Create dirs that gstack source expects
        (gstack_dir / "projects").mkdir()

        # Path.home() is used for the existence check; $HOME is read by
        # Path.expanduser() when resolving the "~/.gstack" default source
        # path. Patch both or a fresh CI runner's real $HOME leaks through.
        monkeypatch.setattr(Path, "home", lambda: tmp_path)
        monkeypatch.setenv("HOME", str(tmp_path))

        config = self._base_config(tmp_path)
        config["sync"] = {
            "claude_dir": str(claude_dir),
            "max_file_size": 52_428_800,
        }
        sources = get_sources(config)
        names = [s["name"] for s in sources]
        assert "claude" in names
        assert "gstack" in names

    def test_no_auto_detect_gstack_extend_with_explicit_sources(self, tmp_path, monkeypatch):
        """When explicit sync.sources are defined, gstack-extend auto-detection must NOT fire."""
        claude_dir = tmp_path / ".claude"
        claude_dir.mkdir()
        gstack_extend_dir = tmp_path / ".gstack-extend"
        gstack_extend_dir.mkdir()

        monkeypatch.setattr(Path, "home", lambda: tmp_path)

        config = self._base_config(tmp_path)
        config["sync"] = {
            "max_file_size": 52_428_800,
            "sources": [
                {"name": "claude", "path": str(claude_dir), "type": "claude"},
            ],
        }
        sources = get_sources(config)
        names = [s["name"] for s in sources]
        assert "gstack-extend" not in names

    def test_auto_detects_gstack_extend_with_claude_dir_fallback(self, tmp_path, monkeypatch):
        """When using claude_dir fallback and ~/.gstack-extend exists, it gets auto-detected."""
        claude_dir = tmp_path / ".claude"
        claude_dir.mkdir()
        ext_dir = tmp_path / ".gstack-extend"
        ext_dir.mkdir()
        # walk_generic_source tolerates a missing projects/ subdir, but the
        # source-path-existence filter requires the base path itself to exist.

        monkeypatch.setattr(Path, "home", lambda: tmp_path)
        monkeypatch.setenv("HOME", str(tmp_path))

        config = self._base_config(tmp_path)
        config["sync"] = {
            "claude_dir": str(claude_dir),
            "max_file_size": 52_428_800,
        }
        sources = get_sources(config)
        names = [s["name"] for s in sources]
        assert "claude" in names
        assert "gstack-extend" in names

    def test_auto_detects_codex_and_opencode_with_claude_dir_fallback(self, tmp_path, monkeypatch):
        claude_dir = tmp_path / ".claude"
        claude_dir.mkdir()
        (tmp_path / ".codex").mkdir()
        opencode_dir = tmp_path / ".config" / "opencode"
        opencode_dir.mkdir(parents=True)

        monkeypatch.setattr(Path, "home", lambda: tmp_path)
        monkeypatch.setenv("HOME", str(tmp_path))

        config = self._base_config(tmp_path)
        config["sync"] = {
            "claude_dir": str(claude_dir),
            "max_file_size": 52_428_800,
        }

        names = [source["name"] for source in get_sources(config)]
        assert "codex" in names
        assert "opencode" not in names

    @pytest.mark.parametrize("name", ["opencode"])
    def test_retired_sources_bypass_type_and_field_validation(self, name):
        """Retired source blocks from un-migrated configs validate cleanly."""
        _validate_sources(
            [
                {
                    "name": name,
                    "path": f"~/.{name}",
                    "type": "some-retired-type",
                    "include_dirs": ["sessions"],
                }
            ]
        )

    def test_custom_grok_type_fails_at_load_with_config_remedy(self, tmp_path):
        config = self._base_config(tmp_path)
        config["sync"] = {"sources": [{"name": "old-host", "path": str(tmp_path), "type": "grok"}]}
        path = tmp_path / "config.toml"
        save_config(config, path)
        with pytest.raises(ConfigError) as exc_info:
            load_config(path)
        msg = str(exc_info.value)
        assert "[[sync.sources]] entry 'old-host' field 'type': type 'grok' is reserved" in msg
        assert "skills/, commands/, rules/, and memory-v2/ topics" in msg
        assert "Change type to 'generic' or rename the entry to 'grok' in config.toml" in msg
        assert msg.endswith("then re-run 'mm status'.")

    def test_grok_source_validation_rejects_wrong_type_and_include_overrides(self):
        with pytest.raises(ConfigError) as exc_info:
            _validate_sources([{"name": "grok", "path": "~/.grok", "type": "generic"}])
        msg = str(exc_info.value)
        assert "[[sync.sources]] entry 'grok' field 'type': source 'grok' must use" in msg
        assert "skills/, commands/, rules/, and memory-v2/ topics" in msg
        assert "Set type = 'grok' on the 'grok' [[sync.sources]] entry in config.toml" in msg
        assert msg.endswith("then re-run 'mm status'.")

        for field, val in (("include_dirs", ["skills"]), ("include_files", ["config.toml"])):
            with pytest.raises(ConfigError) as exc_info:
                _validate_sources([{"name": "grok", "path": "~/.grok", "type": "grok", field: val}])
            msg = str(exc_info.value)
            assert f"[[sync.sources]] entry 'grok' field '{field}': source 'grok' does not" in msg
            assert "skills/, commands/, rules/, and memory-v2/ topics" in msg
            assert (
                "Remove include_dirs and include_files from the 'grok' [[sync.sources]] "
                "entry in config.toml, then re-run 'mm status'." in msg
            )

    @pytest.mark.parametrize("name", ["opencode"])
    def test_configured_sources_drops_retired_sources(self, name):
        """_configured_sources silently drops retired sources."""
        config = {
            "sync": {
                "sources": [
                    {"name": "codex", "path": "~/.codex", "type": "generic"},
                    {"name": name, "path": f"~/.{name}", "type": name},
                ]
            }
        }
        sources, explicit = _configured_sources(config, strict=False)
        assert explicit is True
        assert [s["name"] for s in sources] == ["codex"]

    def test_validates_source_configs(self):
        """Missing required fields in a source should raise ConfigError."""
        bad_sources = [{"name": "oops"}]  # missing path and type
        with pytest.raises(ConfigError, match="missing required field"):
            _validate_sources(bad_sources)

    def test_filters_out_nonexistent_paths(self, tmp_path):
        config = {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": str(tmp_path / "storage")},
            "sync": {
                "max_file_size": 52_428_800,
                "sources": [
                    {"name": "claude", "path": str(tmp_path / "nonexistent"), "type": "claude"},
                ],
            },
        }
        sources = get_sources(config)
        assert len(sources) == 0


class TestSaveConfigWithSources:
    def test_saves_and_reloads_with_sources_array(self, tmp_path):
        config_path = tmp_path / "config.toml"
        config = {
            "device": {"id": "abc123", "name": "MacBook"},
            "storage": {"path": str(tmp_path / "storage")},
            "sync": {
                "max_file_size": 52_428_800,
                "sources": [
                    {"name": "claude", "path": str(tmp_path / ".claude"), "type": "claude"},
                    {
                        "name": "gstack",
                        "path": str(tmp_path / ".gstack"),
                        "type": "generic",
                        "include_dirs": ["projects", "analytics"],
                        "include_files": ["config.yaml", ".welcome-seen"],
                    },
                ],
            },
            "crypto": {"argon2_memory_kb": 1024},
        }
        save_config(config, config_path)
        loaded = load_config(config_path)
        assert "sources" in loaded["sync"]
        loaded_sources = loaded["sync"]["sources"]
        assert len(loaded_sources) == 2
        assert loaded_sources[0]["name"] == "claude"
        assert loaded_sources[1]["name"] == "gstack"

    def test_round_trips_include_dirs_and_files(self, tmp_path):
        config_path = tmp_path / "config.toml"
        config = {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": str(tmp_path / "storage")},
            "sync": {
                "max_file_size": 52_428_800,
                "sources": [
                    {
                        "name": "test",
                        "path": str(tmp_path / ".test"),
                        "type": "generic",
                        "include_dirs": ["alpha", "beta"],
                        "include_files": ["one.yaml", "two.txt"],
                    },
                ],
            },
            "crypto": {"argon2_memory_kb": 1024},
        }
        save_config(config, config_path)
        loaded = load_config(config_path)
        src = loaded["sync"]["sources"][0]
        assert src["include_dirs"] == ["alpha", "beta"]
        assert src["include_files"] == ["one.yaml", "two.txt"]

    def test_serializes_lists_as_toml_arrays(self, tmp_path):
        config_path = tmp_path / "config.toml"
        config = {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": str(tmp_path / "storage")},
            "sync": {
                "max_file_size": 52_428_800,
                "sources": [
                    {
                        "name": "src",
                        "path": str(tmp_path / ".src"),
                        "type": "generic",
                        "include_dirs": ["d1", "d2"],
                        "include_files": ["f1"],
                    },
                ],
            },
            "crypto": {"argon2_memory_kb": 1024},
        }
        save_config(config, config_path)
        raw = config_path.read_text()
        # TOML arrays look like ["d1", "d2"]
        assert '["d1", "d2"]' in raw
        assert '["f1"]' in raw


class TestEagerSourceValidation:
    """_validate runs _validate_sources so malformed sync.sources surfaces at load
    time instead of mid-sync."""

    def _base_config(self, tmp_path):
        return {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": str(tmp_path / "storage")},
        }

    def test_validate_passes_with_valid_sync_sources(self, tmp_path):
        config = self._base_config(tmp_path)
        config["sync"] = {"sources": [{"name": "claude", "path": "~/.claude", "type": "claude"}]}
        _validate(config)  # must not raise

    def test_validate_raises_on_source_missing_field(self, tmp_path):
        config = self._base_config(tmp_path)
        config["sync"] = {
            "sources": [{"name": "claude", "type": "claude"}]  # missing path
        }
        with pytest.raises(ConfigError, match="missing required field"):
            _validate(config)

    def test_validate_raises_on_duplicate_source_name(self, tmp_path):
        config = self._base_config(tmp_path)
        config["sync"] = {
            "sources": [
                {"name": "claude", "path": "~/.claude", "type": "claude"},
                {"name": "claude", "path": "/elsewhere", "type": "claude"},
            ]
        }
        with pytest.raises(ConfigError, match="duplicate source name"):
            _validate(config)

    def test_validate_passes_with_no_sync_sources_legacy(self, tmp_path):
        """Legacy configs with only claude_dir (no sources array) must still pass."""
        config = self._base_config(tmp_path)
        config["sync"] = {"claude_dir": "~/.claude"}
        _validate(config)  # must not raise

    def test_load_config_raises_on_bad_sources_in_toml(self, tmp_path):
        """Headline test: bad sync.sources in TOML raises at load boundary, not mid-push."""
        config_path = tmp_path / "config.toml"
        config_path.write_text(
            "[device]\n"
            'id = "abc"\n'
            'name = "Mac"\n'
            "[storage]\n"
            f'path = "{tmp_path / "storage"}"\n'
            "[[sync.sources]]\n"
            'name = "claude"\n'
            'type = "claude"\n'
            # no path — eager validation should catch this
        )
        with pytest.raises(ConfigError, match="missing required field"):
            load_config(config_path)


class TestApplyDefaultsAfterLegacyCleanup:
    """_apply_defaults no longer defaults claude_dir; expansion is guarded and
    uses .resolve() to match the walker / storage pattern."""

    def test_no_claude_dir_injection_when_absent(self, tmp_path):
        config = {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": str(tmp_path / "storage")},
        }
        _apply_defaults(config)
        # claude_dir should NOT have been injected
        assert "claude_dir" not in config["sync"]
        # max_file_size still defaulted
        assert config["sync"]["max_file_size"] == 52_428_800

    def test_claude_dir_expanded_and_resolved_when_present(self, tmp_path):
        # Create a real dir so .resolve() has something concrete to canonicalize
        real_dir = tmp_path / "real_claude"
        real_dir.mkdir()
        config = {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": str(tmp_path / "storage")},
            "sync": {"claude_dir": str(real_dir)},
        }
        _apply_defaults(config)
        # Resolved form should match Path.resolve() output exactly
        assert config["sync"]["claude_dir"] == str(real_dir.resolve())

    def test_symlinked_claude_dir_stores_resolved_target(self, tmp_path):
        """If claude_dir is a symlink, .resolve() dereferences it.
        Regression test for consistency with walker/storage which also .resolve()."""
        real_dir = tmp_path / "real_claude"
        real_dir.mkdir()
        symlink = tmp_path / "link_claude"
        os.symlink(real_dir, symlink)

        config = {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": str(tmp_path / "storage")},
            "sync": {"claude_dir": str(symlink)},
        }
        _apply_defaults(config)
        assert config["sync"]["claude_dir"] == str(real_dir.resolve())


class TestGetSourcesResolve:
    """get_sources must .resolve() source paths so they agree with walker-emitted paths."""

    def test_symlinked_source_path_is_resolved(self, tmp_path, monkeypatch):
        """Regression: get_sources dereferences symlinks on source paths."""
        real_dir = tmp_path / "real_claude"
        real_dir.mkdir()
        symlink = tmp_path / "link_claude"
        os.symlink(real_dir, symlink)
        monkeypatch.setattr(Path, "home", lambda: tmp_path)

        config = {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": str(tmp_path / "storage")},
            "sync": {"sources": [{"name": "claude", "path": str(symlink), "type": "claude"}]},
        }
        sources = get_sources(config)
        assert len(sources) == 1
        assert sources[0]["path"] == str(real_dir.resolve())

    def test_symlinked_mm_events_source_path_is_not_resolved(self, tmp_path, monkeypatch):
        """Custom mm-events paths use .absolute(), not .resolve() -- a
        symlinked custom root is preserved as-is (routing is local to this
        Mac), unlike the claude source above which intentionally dereferences."""
        target = tmp_path / "real_events"
        target.mkdir()
        link = tmp_path / "link_events"
        os.symlink(target, link)
        monkeypatch.setattr(Path, "home", lambda: tmp_path)

        config = {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": str(tmp_path / "storage")},
            "sync": {"sources": [{"name": "mm-events", "path": str(link), "type": "generic"}]},
        }
        sources = get_sources(config)
        assert len(sources) == 1
        assert sources[0]["path"] == str(link)

    def test_minimal_sync_block_falls_through_to_default_sources(self, tmp_path, monkeypatch):
        """Config with [sync] but no claude_dir and no sources must still work
        (no KeyError) and resolve via DEFAULT_SOURCES. Regression for legacy-cleanup."""
        # DEFAULT_SOURCES paths (~/.claude, ~/.gstack) go through
        # Path.expanduser() which reads $HOME, not Path.home(). Patch both
        # or a fresh CI runner's real $HOME leaks through and the default
        # claude source resolves to a non-existent /Users/runner/.claude.
        monkeypatch.setattr(Path, "home", lambda: tmp_path)
        monkeypatch.setenv("HOME", str(tmp_path))
        # Create the default claude path so it survives the existence filter
        (tmp_path / ".claude").mkdir()

        config = {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": str(tmp_path / "storage")},
            "sync": {"max_file_size": 52_428_800},  # no claude_dir, no sources
        }
        # _apply_defaults must not KeyError on the missing claude_dir
        _apply_defaults(config)
        sources = get_sources(config)
        names = [s["name"] for s in sources]
        assert "claude" in names


class TestLoadSaveRoundTripIdempotency:
    """load → save → load on a symlinked path must produce the same resolved path.
    Codex-tension test: the review flagged that backfill save at cli.py:227 can
    silently rewrite user config paths. Test that at least the rewrite is stable."""

    def test_symlinked_claude_dir_round_trip_is_idempotent(self, tmp_path):
        real_dir = tmp_path / "real_claude"
        real_dir.mkdir()
        symlink = tmp_path / "link_claude"
        os.symlink(real_dir, symlink)

        config_path = tmp_path / "config.toml"
        config = {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": str(tmp_path / "storage")},
            "sync": {"claude_dir": str(symlink), "max_file_size": 52_428_800},
            "crypto": {"argon2_memory_kb": 1024},
        }
        # First save + load: symlink gets resolved on load
        save_config(config, config_path)
        loaded_1 = load_config(config_path)
        resolved_once = loaded_1["sync"]["claude_dir"]
        assert resolved_once == str(real_dir.resolve())

        # Save the (now-resolved) config, load again — must be identical
        save_config(loaded_1, config_path)
        loaded_2 = load_config(config_path)
        assert loaded_2["sync"]["claude_dir"] == resolved_once


class TestValidateSourcesShapeGuards:
    """_validate_sources raises ConfigError (not TypeError) on malformed input.
    Codex-tension tests: the bare _validate_sources assumed dict/list shapes."""

    def test_raises_on_non_list_sources(self):
        with pytest.raises(ConfigError, match="sync.sources must be a list"):
            _validate_sources("claude")  # string, not list

    def test_raises_on_non_dict_source_item(self):
        with pytest.raises(ConfigError, match="must be a table"):
            _validate_sources([42])  # list with non-dict item

    def test_raises_on_non_string_field_value(self):
        """Name/path/type must be strings. A list-valued name would otherwise
        hit TypeError at seen_names.add() and autopull/autopush would silently
        swallow it via the generic-Exception branch."""
        with pytest.raises(ConfigError, match="must be a string"):
            _validate_sources([{"name": ["claude"], "path": "~/.claude", "type": "claude"}])

    def test_raises_on_integer_path(self):
        with pytest.raises(ConfigError, match="must be a string"):
            _validate_sources([{"name": "claude", "path": 42, "type": "claude"}])


class TestDisabledSourcesField:
    """Per-machine source toggle (v0.10.0): [sync].disabled_sources filter
    in get_sources() + schema validation in _validate. The field is the
    source-resolution filter; the consumer-boundary tombstone-suppression
    invariant lives in cli.py (TestDisabledSourcesTombstoneSuppression)."""

    def _base_config(self, tmp_path) -> dict:
        return {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": str(tmp_path / "storage")},
        }

    def test_validate_passes_with_valid_disabled_sources(self, tmp_path):
        config = self._base_config(tmp_path)
        config["sync"] = {"disabled_sources": ["gstack"]}
        _validate(config)  # should not raise

    def test_validate_passes_with_empty_disabled_sources(self, tmp_path):
        config = self._base_config(tmp_path)
        config["sync"] = {"disabled_sources": []}
        _validate(config)

    def test_validate_passes_when_disabled_sources_absent(self, tmp_path):
        config = self._base_config(tmp_path)
        config["sync"] = {}
        _validate(config)

    def test_validate_raises_on_non_list(self, tmp_path):
        config = self._base_config(tmp_path)
        config["sync"] = {"disabled_sources": "gstack"}
        with pytest.raises(ConfigError, match="disabled_sources must be a list"):
            _validate(config)

    def test_validate_raises_on_non_string_entry(self, tmp_path):
        config = self._base_config(tmp_path)
        config["sync"] = {"disabled_sources": [42]}
        with pytest.raises(ConfigError, match="disabled_sources\\[0\\] must be a string"):
            _validate(config)

    def test_load_config_raises_on_bad_disabled_sources_in_toml(self, tmp_path):
        config_path = tmp_path / "config.toml"
        storage = tmp_path / "storage"
        storage.mkdir()
        config_path.write_text(
            f'[device]\nid = "abc"\nname = "Mac"\n'
            f'[storage]\npath = "{storage}"\n'
            f"[sync]\ndisabled_sources = 42\n"
        )
        with pytest.raises(ConfigError):
            load_config(config_path)


class TestGetSourcesDisabledFilter:
    """get_sources() filters by [sync].disabled_sources. Filter applies AFTER
    resolution (DEFAULT_SOURCES + auto-detect + explicit) and BEFORE the
    path-existence filter."""

    def test_disabled_sources_drops_named_source(self, tmp_path, monkeypatch):
        claude_dir = tmp_path / ".claude"
        claude_dir.mkdir()
        gstack_dir = tmp_path / ".gstack"
        gstack_dir.mkdir()
        # Both Path.home() AND $HOME need redirecting: get_sources uses
        # expanduser() which reads $HOME (not Path.home()), and the
        # auto-detect branch uses Path.home(). Patching only Path.home
        # passes locally if real ~/.claude exists, but fails in CI where
        # $HOME points at a clean /Users/runner with no ~/.claude.
        monkeypatch.setattr(Path, "home", lambda: tmp_path)
        monkeypatch.setenv("HOME", str(tmp_path))

        config = {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": str(tmp_path / "storage")},
            "sync": {"disabled_sources": ["gstack"]},
        }
        sources = get_sources(config)
        names = [s["name"] for s in sources]
        assert "gstack" not in names
        assert "claude" in names

    def test_empty_disabled_sources_is_no_op(self, tmp_path, monkeypatch):
        """Regression: an empty disabled_sources list must not change behavior."""
        claude_dir = tmp_path / ".claude"
        claude_dir.mkdir()
        monkeypatch.setattr(Path, "home", lambda: tmp_path)
        monkeypatch.setenv("HOME", str(tmp_path))

        config = {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": str(tmp_path / "storage")},
            "sync": {"disabled_sources": []},
        }
        sources = get_sources(config)
        assert any(s["name"] == "claude" for s in sources)

    def test_unknown_name_in_disabled_sources_silently_ignored(self, tmp_path, monkeypatch):
        """Unknown names at this layer are silent — strict validation lives
        in the CLI (`mm disable-source <unknown>`). Validation here would
        force the CLI's --force escape hatch to live in a wrong layer."""
        claude_dir = tmp_path / ".claude"
        claude_dir.mkdir()
        monkeypatch.setattr(Path, "home", lambda: tmp_path)
        monkeypatch.setenv("HOME", str(tmp_path))

        config = {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": str(tmp_path / "storage")},
            "sync": {"disabled_sources": ["definitely-not-a-source"]},
        }
        sources = get_sources(config)
        assert any(s["name"] == "claude" for s in sources)

    def test_disabled_filter_applies_to_explicit_sources(self, tmp_path):
        """User has explicit [[sync.sources]] for claude + gstack; disable
        gstack: gstack is filtered out of resolution."""
        claude_dir = tmp_path / ".claude"
        claude_dir.mkdir()
        gstack_dir = tmp_path / ".gstack"
        gstack_dir.mkdir()

        config = {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": str(tmp_path / "storage")},
            "sync": {
                "sources": [
                    {"name": "claude", "path": str(claude_dir), "type": "claude"},
                    {"name": "gstack", "path": str(gstack_dir), "type": "generic"},
                ],
                "disabled_sources": ["gstack"],
            },
        }
        sources = get_sources(config)
        assert [s["name"] for s in sources] == ["claude"]


class TestDisabledSourcesRoundTrip:
    """save_config + load_config round-trips disabled_sources cleanly.
    Patch via patch_config_on_disk preserves [[sync.sources]] (array of
    tables) untouched."""

    def test_round_trip_disabled_sources(self, tmp_path):
        config_path = tmp_path / "config.toml"
        storage = tmp_path / "storage"
        storage.mkdir()
        config = {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": str(storage)},
            "sync": {"disabled_sources": ["gstack"]},
        }
        save_config(config, config_path)
        loaded = load_config(config_path)
        assert loaded["sync"]["disabled_sources"] == ["gstack"]

    def test_patch_disabled_sources_preserves_explicit_sources(self, tmp_path):
        """Patching [sync].disabled_sources via patch_config_on_disk must NOT
        clobber the [[sync.sources]] array of tables."""
        config_path = tmp_path / "config.toml"
        storage = tmp_path / "storage"
        storage.mkdir()
        claude_dir = tmp_path / "claude"
        claude_dir.mkdir()
        config = {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": str(storage)},
            "sync": {
                "sources": [
                    {"name": "claude", "path": str(claude_dir), "type": "claude"},
                ],
            },
        }
        save_config(config, config_path)

        patch_config_on_disk(
            {"sync": {"disabled_sources": ["gstack"]}},
            config_path,
        )

        loaded = load_config(config_path)
        assert loaded["sync"]["disabled_sources"] == ["gstack"]
        assert len(loaded["sync"]["sources"]) == 1
        assert loaded["sync"]["sources"][0]["name"] == "claude"


class TestLoadConfigNormalizesUnexpectedErrors:
    """load_config must normalize any non-ConfigError exception from validate or
    apply_defaults (e.g. .resolve() RuntimeError on cyclic symlinks) into
    ConfigError. Otherwise autopull/autopush fall through to the silent
    generic-Exception branch instead of surfacing the failure."""

    def test_unexpected_error_in_apply_defaults_becomes_config_error(self, tmp_path, monkeypatch):
        """Simulate a raw exception during _apply_defaults (e.g. what would happen
        if .resolve() hit a symlink loop) and verify it surfaces as ConfigError."""
        config_path = tmp_path / "config.toml"
        config_path.write_text(
            f'[device]\nid = "abc"\nname = "Mac"\n[storage]\npath = "{tmp_path / "storage"}"\n'
        )

        def boom(*_args, **_kwargs):
            raise RuntimeError("simulated symlink loop")

        from mind_meld import config as config_module

        monkeypatch.setattr(config_module, "_apply_defaults", boom)

        with pytest.raises(ConfigError, match="failed to load"):
            load_config(config_path)


class TestConfigErrorPrefixes:
    """load_config's non-init prefixes must say 'config:' not 'init:' because
    they fire on every command that calls _get_config (push, pull, status,
    diag, recover...). 'init: config not found' stays — that branch genuinely
    points the user at running `mm init`."""

    def test_parse_error_prefix_is_config_not_init(self, tmp_path):
        config_path = tmp_path / "config.toml"
        config_path.write_text(
            '[device]\nid = "abc"\nname = "Mac"\n[storage\n'  # unclosed table header — parse error
        )
        with pytest.raises(ConfigError, match=r"^config: failed to parse"):
            load_config(config_path)

    def test_generic_load_error_prefix_is_config_not_init(self, tmp_path, monkeypatch):
        config_path = tmp_path / "config.toml"
        config_path.write_text(
            f'[device]\nid = "abc"\nname = "Mac"\n[storage]\npath = "{tmp_path / "storage"}"\n'
        )

        def boom(*_args, **_kwargs):
            raise RuntimeError("simulated post-parse failure")

        from mind_meld import config as config_module

        monkeypatch.setattr(config_module, "_apply_defaults", boom)

        with pytest.raises(ConfigError, match=r"^config: failed to load"):
            load_config(config_path)

    def test_missing_file_error_prefix_still_init(self, tmp_path):
        """Pin: the missing-file branch still points at `mm init`."""
        with pytest.raises(ConfigError, match=r"^init: config not found"):
            load_config(tmp_path / "nonexistent.toml")


class TestUpdateConfigOnDisk:
    """patch_config_on_disk re-reads the raw TOML, merges a patch at section
    granularity, and persists. Critical invariant: untouched fields and
    untouched sections are byte-identical to what the user wrote.

    This is the backfill-save contract — first-run-after-upgrade persists
    crypto fingerprints WITHOUT silently rewriting `~/.claude` →
    `/Users/alice/.claude` or dereferencing symlinked storage paths."""

    def _write_minimal_config(self, config_path, storage_path_value):
        """Write a minimal valid config with the given storage.path value verbatim."""
        config_path.write_text(
            "[device]\n"
            'id = "abc"\n'
            'name = "Mac"\n'
            "[storage]\n"
            f'path = "{storage_path_value}"\n'
            "[sync]\n"
            'claude_dir = "~/.claude"\n'
            "max_file_size = 52428800\n"
        )

    def test_merges_into_existing_section(self, tmp_path):
        config_path = tmp_path / "config.toml"
        config_path.write_text(
            "[device]\n"
            'id = "abc"\n'
            'name = "Mac"\n'
            "[storage]\n"
            f'path = "{tmp_path / "s"}"\n'
            "[crypto]\n"
            "argon2_memory_kb = 1024\n"
        )
        patch_config_on_disk(
            {"crypto": {"root_salt_fp": "deadbeef"}},
            path=config_path,
        )
        loaded = load_config(config_path)
        assert loaded["crypto"]["root_salt_fp"] == "deadbeef"
        # Pre-existing field preserved
        assert loaded["crypto"]["argon2_memory_kb"] == 1024

    def test_creates_section_if_absent(self, tmp_path):
        """When the patched section doesn't exist on disk, helper creates it."""
        config_path = tmp_path / "config.toml"
        self._write_minimal_config(config_path, str(tmp_path / "s"))
        # No [crypto] section exists yet
        patch_config_on_disk(
            {"crypto": {"root_salt_fp": "x", "argon2_memory_kb": 65536}},
            path=config_path,
        )
        loaded = load_config(config_path)
        assert loaded["crypto"]["root_salt_fp"] == "x"
        assert loaded["crypto"]["argon2_memory_kb"] == 65536

    def test_preserves_tilde_storage_path(self, tmp_path):
        """CRITICAL REGRESSION: helper does NOT resolve '~/' in storage.path
        when persisting a patch to an unrelated section."""
        config_path = tmp_path / "config.toml"
        self._write_minimal_config(config_path, "~/Library/Mobile Documents/CloudDocs/mm")
        patch_config_on_disk(
            {"crypto": {"root_salt_fp": "x"}},
            path=config_path,
        )
        # Re-read raw TOML (not through load_config, which would mutate in memory)
        import tomllib

        with open(config_path, "rb") as f:
            raw = tomllib.load(f)
        assert raw["storage"]["path"] == "~/Library/Mobile Documents/CloudDocs/mm"

    def test_preserves_symlinked_storage_path(self, tmp_path):
        """CRITICAL REGRESSION: helper does NOT dereference symlinks in
        storage.path when persisting a patch to an unrelated section."""
        real_dir = tmp_path / "real_storage"
        real_dir.mkdir()
        symlink = tmp_path / "link_storage"
        os.symlink(real_dir, symlink)

        config_path = tmp_path / "config.toml"
        self._write_minimal_config(config_path, str(symlink))
        patch_config_on_disk(
            {"crypto": {"root_salt_fp": "x"}},
            path=config_path,
        )
        import tomllib

        with open(config_path, "rb") as f:
            raw = tomllib.load(f)
        assert raw["storage"]["path"] == str(symlink)

    def test_preserves_tilde_claude_dir(self, tmp_path):
        """CRITICAL REGRESSION: legacy sync.claude_dir survives backfill."""
        config_path = tmp_path / "config.toml"
        self._write_minimal_config(config_path, str(tmp_path / "s"))
        patch_config_on_disk(
            {"crypto": {"root_salt_fp": "x"}},
            path=config_path,
        )
        import tomllib

        with open(config_path, "rb") as f:
            raw = tomllib.load(f)
        assert raw["sync"]["claude_dir"] == "~/.claude"

    def test_preserves_sync_sources_array_verbatim(self, tmp_path):
        """Modern multi-source config: sources array stays byte-identical."""
        config_path = tmp_path / "config.toml"
        config_path.write_text(
            "[device]\n"
            'id = "abc"\n'
            'name = "Mac"\n'
            "[storage]\n"
            f'path = "{tmp_path / "s"}"\n'
            "[sync]\n"
            "max_file_size = 52428800\n"
            "[[sync.sources]]\n"
            'name = "claude"\n'
            'path = "~/.claude"\n'
            'type = "claude"\n'
            "[[sync.sources]]\n"
            'name = "gstack"\n'
            'path = "~/.gstack"\n'
            'type = "generic"\n'
            'include_dirs = ["projects", "analytics"]\n'
            'include_files = ["config.yaml"]\n'
        )
        patch_config_on_disk(
            {"crypto": {"root_salt_fp": "x"}},
            path=config_path,
        )
        import tomllib

        with open(config_path, "rb") as f:
            raw = tomllib.load(f)
        assert raw["sync"]["sources"][0]["path"] == "~/.claude"
        assert raw["sync"]["sources"][1]["path"] == "~/.gstack"
        assert raw["sync"]["sources"][1]["include_dirs"] == ["projects", "analytics"]

    def test_raises_config_error_on_missing_file(self, tmp_path):
        with pytest.raises(ConfigError, match="cannot update"):
            patch_config_on_disk(
                {"crypto": {"x": "y"}},
                path=tmp_path / "nonexistent.toml",
            )

    def test_patches_multiple_sections_independently(self, tmp_path):
        """Pin the dict-of-dicts contract: patches to multiple sections in a
        single call all land, each on its own section."""
        config_path = tmp_path / "config.toml"
        self._write_minimal_config(config_path, str(tmp_path / "s"))
        patch_config_on_disk(
            {
                "crypto": {"root_salt_fp": "abc"},
                "notify": {"email": "x@y.z"},
            },
            path=config_path,
        )
        loaded = load_config(config_path)
        assert loaded["crypto"]["root_salt_fp"] == "abc"
        assert loaded["notify"]["email"] == "x@y.z"

    def test_overwrites_existing_field_in_section(self, tmp_path):
        """A field update overwrites the on-disk value (same section, same
        key) without disturbing sibling fields. This is the backfill contract
        for argon2_memory_kb."""
        config_path = tmp_path / "config.toml"
        config_path.write_text(
            "[device]\n"
            'id = "abc"\n'
            'name = "Mac"\n'
            "[storage]\n"
            f'path = "{tmp_path / "s"}"\n'
            "[crypto]\n"
            'root_salt_fp = "OLD"\n'
            "argon2_memory_kb = 1024\n"
        )
        patch_config_on_disk(
            {"crypto": {"root_salt_fp": "NEW"}},
            path=config_path,
        )
        loaded = load_config(config_path)
        assert loaded["crypto"]["root_salt_fp"] == "NEW"
        # Sibling field in the same section is untouched
        assert loaded["crypto"]["argon2_memory_kb"] == 1024

    def test_raises_config_error_on_malformed_toml(self, tmp_path):
        config_path = tmp_path / "config.toml"
        config_path.write_text("[unclosed\n")
        with pytest.raises(ConfigError, match="failed to parse"):
            patch_config_on_disk(
                {"crypto": {"x": "y"}},
                path=config_path,
            )


class TestMmEventsSource:
    """mm-events DEFAULT_SOURCES entry and explicit-writer bootstrap.

    `get_sources` / `resolve_sources` default to `bootstrap=False`.
    Inspection walks a missing default root as empty; init, real push,
    recapture, and pull-apply pass `bootstrap=True` / `not dry_run`.
    """

    def test_default_sources_includes_mm_events(self):
        names = [s["name"] for s in DEFAULT_SOURCES]
        assert "mm-events" in names

    @pytest.mark.no_mm_events_isolation
    def test_mm_events_default_shape(self):
        """Pinned shape of the mm-events default. Opts out of the autouse
        `_isolate_mm_events_path` fixture (which patches `.path` to a
        per-test tmp dir) so this test sees the canonical `~/.local/share`
        value it documents."""
        entry = next(s for s in DEFAULT_SOURCES if s["name"] == "mm-events")
        assert entry["type"] == "generic"
        assert entry["path"] == "~/.local/share/mind-meld"
        assert entry["include_dirs"] == ["events"]
        assert entry["exclude_patterns"] == []

    def test_mm_events_in_internal_source_names(self):
        from mind_meld.config import MM_INTERNAL_SOURCE_NAMES

        assert "mm-events" in MM_INTERNAL_SOURCE_NAMES

    def test_isolated_default_path_is_still_the_default(self, tmp_path):
        from mind_meld.config import DEFAULT_SOURCES, _is_default_mm_events_path

        isolated = next(s["path"] for s in DEFAULT_SOURCES if s["name"] == "mm-events")
        assert _is_default_mm_events_path(isolated)
        assert not _is_default_mm_events_path(str(tmp_path / "custom"))

    @pytest.mark.no_mm_events_isolation
    def test_get_sources_bootstraps_mm_events_path(self, tmp_path, monkeypatch):
        """`get_sources(..., bootstrap=True)` creates the mm-events
        base dir at mode 0700. Path-existence filter then keeps the
        source in the resolved list.

        Opts out of `_isolate_mm_events_path` so the canonical
        `~/.local/share/mind-meld` path is used; HOME redirection then
        keeps the bootstrap inside tmp_path."""
        # Redirect ~ to tmp_path so we don't pollute the real home dir.
        monkeypatch.setenv("HOME", str(tmp_path))
        config = {
            "device": {"id": "d1", "name": "Mac"},
            "storage": {"path": str(tmp_path / "icloud")},
            "sync": {},  # no explicit sources → DEFAULT_SOURCES applies
        }
        sources = get_sources(config, bootstrap=True)
        names = [s["name"] for s in sources]
        assert "mm-events" in names

        # Bootstrap created the directory at mode 0700.
        events_base = tmp_path / ".local" / "share" / "mind-meld"
        assert events_base.is_dir()
        # On macOS APFS the mode bits are tracked accurately; mask out the
        # high bits and check the bottom 9.
        assert (events_base.stat().st_mode & 0o777) == 0o700

    @pytest.mark.no_mm_events_isolation
    def test_bootstrap_idempotent(self, tmp_path, monkeypatch):
        """Re-calling get_sources() doesn't fail when the dir already exists."""
        monkeypatch.setenv("HOME", str(tmp_path))
        config = {
            "device": {"id": "d1", "name": "Mac"},
            "storage": {"path": str(tmp_path / "icloud")},
            "sync": {},
        }
        get_sources(config, bootstrap=True)
        # Second call must not raise; same source list.
        sources = get_sources(config, bootstrap=True)
        assert "mm-events" in [s["name"] for s in sources]

    @pytest.mark.no_mm_events_isolation
    def test_bootstrap_failure_emits_warning_and_drops_source(self, tmp_path, monkeypatch, capsys):
        """Permission denied on mkdir → mm: warning: stderr breadcrumb,
        source dropped via path-existence filter. Visible-failure contract
        per the curated stderr taxonomy in docs/invariants/auto-upgrade.md."""
        # Reset module-level warned-paths cache so this test is robust to
        # ordering against test_bootstrap_warns_once_per_process.
        from mind_meld import config as _config_module

        monkeypatch.setattr(_config_module, "_BOOTSTRAP_WARNED_PATHS", set())
        monkeypatch.setenv("HOME", str(tmp_path))
        # Make ~/.local/share read-only so mkdir of mind-meld/ fails.
        share = tmp_path / ".local" / "share"
        share.mkdir(parents=True)
        share.chmod(0o500)  # r-x — no write
        try:
            config = {
                "device": {"id": "d1", "name": "Mac"},
                "storage": {"path": str(tmp_path / "icloud")},
                "sync": {},
            }
            sources = get_sources(config, bootstrap=True)
            captured = capsys.readouterr()
            assert "mm: warning:" in captured.err
            assert "mm-events" in captured.err
            # Bootstrap failed → path doesn't exist → source dropped by
            # path-existence filter.
            names = [s["name"] for s in sources]
            assert "mm-events" not in names
        finally:
            # Restore so tmp cleanup can rm.
            share.chmod(0o755)

    @pytest.mark.no_mm_events_isolation
    def test_bootstrap_warns_once_per_process(self, tmp_path, monkeypatch, capsys):
        """Group 7 hotfix regression: chmod-restricted home must NOT spam
        `mm: warning:` on every read-only command. First call surfaces the
        breadcrumb (visible-failure contract); subsequent calls in the
        same process stay silent.

        Pinned by docs/ROADMAP.md Group 7 hotfix bullet — `_bootstrap_mm_events_path`
        is called from ~11 sites including read-only `mm sources` / `mm status` /
        `mm conflicts` / `mm diff` / `mm log`.
        """
        from mind_meld import config as _config_module

        monkeypatch.setattr(_config_module, "_BOOTSTRAP_WARNED_PATHS", set())
        monkeypatch.setenv("HOME", str(tmp_path))
        share = tmp_path / ".local" / "share"
        share.mkdir(parents=True)
        share.chmod(0o500)
        try:
            config = {
                "device": {"id": "d1", "name": "Mac"},
                "storage": {"path": str(tmp_path / "icloud")},
                "sync": {},
            }
            # Simulate 5 invocations (~roughly the read-only command-chain
            # observed when a user runs `mm status` in the wedged state).
            for _ in range(5):
                sources = get_sources(config, bootstrap=True)
                # Path-existence filter drops mm-events on every call (no
                # behavior change there) — the cache only suppresses the
                # warning emit + mkdir attempt.
                assert "mm-events" not in [s["name"] for s in sources]
            captured = capsys.readouterr()
            occurrences = captured.err.count("mm: warning: could not create mm-events")
            assert occurrences == 1, (
                f"expected exactly 1 warning across 5 get_sources() calls, "
                f"got {occurrences}; stderr was:\n{captured.err}"
            )
        finally:
            share.chmod(0o755)


class TestRetiredSourcesConfig:
    @pytest.mark.parametrize("name", sorted(RETIRED_SOURCE_NAMES))
    def test_retired_sources_allowed_in_validate_sources(self, name):
        _validate(
            {
                "device": {"id": "abc123", "name": "Mac"},
                "storage": {"path": "/tmp"},
                "sync": {
                    "sources": [
                        {
                            "name": name,
                            "path": f"~/.{name}",
                            "type": name,
                        }
                    ]
                },
            }
        )

    def test_unknown_retro_keys_are_not_rejected(self):
        _validate(
            {
                "device": {"id": "abc123", "name": "Mac"},
                "storage": {"path": "/tmp"},
                "retro": {"author_emails": ["a@example.com"], "grok_host_usage": True},
            }
        )


class TestSkillsSection:
    """[skills] maintain_links + agents. Track 25C."""

    def _base(self) -> dict:
        return {
            "device": {"id": "abc123", "name": "Mac"},
            "storage": {"path": "/tmp"},
        }

    def test_absent_table_is_valid(self):
        _validate(self._base())

    def test_maintain_links_true_and_false(self):
        cfg = self._base()
        cfg["skills"] = {"maintain_links": True}
        _validate(cfg)
        cfg["skills"] = {"maintain_links": False}
        _validate(cfg)

    def test_maintain_links_string_is_config_error(self):
        cfg = self._base()
        cfg["skills"] = {"maintain_links": "false"}
        with pytest.raises(ConfigError, match="skills.maintain_links must be a boolean"):
            _validate(cfg)

    def test_agents_list_of_str_accepted(self):
        cfg = self._base()
        cfg["skills"] = {"agents": ["codex", "nope"]}
        _validate(cfg)

    def test_agents_non_list_is_config_error(self):
        cfg = self._base()
        cfg["skills"] = {"agents": "codex"}
        with pytest.raises(ConfigError, match="skills.agents must be a list"):
            _validate(cfg)

    def test_agents_non_str_element_names_index(self):
        cfg = self._base()
        cfg["skills"] = {"agents": [42]}
        with pytest.raises(ConfigError, match=r"skills.agents\[0\] must be a string"):
            _validate(cfg)

    def test_empty_agents_is_config_error_naming_maintain_links(self):
        cfg = self._base()
        cfg["skills"] = {"agents": []}
        with pytest.raises(
            ConfigError, match="skills.agents must not be empty.*maintain_links = false"
        ):
            _validate(cfg)

    def test_skills_non_table_is_config_error(self):
        cfg = self._base()
        cfg["skills"] = "bad"
        with pytest.raises(ConfigError, match=r"\[skills\] must be a table, got str"):
            _validate(cfg)

    def test_unknown_agent_name_is_accepted(self):
        cfg = self._base()
        cfg["skills"] = {"agents": ["grok"]}
        _validate(cfg)

    def test_explicit_source_symlink_loop_is_a_config_error(self, tmp_path):
        loop = tmp_path / "source-loop"
        loop.symlink_to(loop)
        cfg = self._base()
        cfg["sync"] = {"sources": [{"name": "claude", "path": str(loop), "type": "claude"}]}

        with pytest.raises(ConfigError, match="failed to resolve source 'claude' path"):
            get_sources(cfg)

    def test_explicit_source_loop_is_rejected_when_resolve_is_nonstrict(
        self, tmp_path, monkeypatch
    ):
        """Python 3.13+ can return a lexical path for an ELOOP."""
        loop = tmp_path / "source-loop"
        loop.symlink_to(loop)
        cfg = self._base()
        cfg["sync"] = {"sources": [{"name": "claude", "path": str(loop), "type": "claude"}]}

        monkeypatch.setattr(Path, "resolve", lambda self, *_args, **_kwargs: self)

        with pytest.raises(ConfigError, match="failed to resolve source 'claude' path"):
            get_sources(cfg)

    def test_explicit_missing_source_remains_absent(self, tmp_path):
        cfg = self._base()
        cfg["sync"] = {
            "sources": [{"name": "claude", "path": str(tmp_path / "missing"), "type": "claude"}]
        }

        assert get_sources(cfg) == []

    def test_round_trip_preserves_both_keys(self, tmp_path):
        config_path = tmp_path / "config.toml"
        storage = tmp_path / "storage"
        storage.mkdir()
        config = {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": str(storage)},
            "skills": {"maintain_links": False, "agents": ["codex"]},
        }
        save_config(config, config_path)
        loaded = load_config(config_path)
        assert loaded["skills"]["maintain_links"] is False
        assert loaded["skills"]["agents"] == ["codex"]

    def test_patch_config_on_disk_writes_flat_skills_section(self, tmp_path):
        config_path = tmp_path / "config.toml"
        storage = tmp_path / "storage"
        storage.mkdir()
        save_config(
            {
                "device": {"id": "abc", "name": "Mac"},
                "storage": {"path": str(storage)},
            },
            config_path,
        )
        patch_config_on_disk(
            {"skills": {"maintain_links": True, "agents": ["claude", "codex"]}},
            config_path,
        )
        loaded = load_config(config_path)
        assert loaded["skills"]["maintain_links"] is True
        assert loaded["skills"]["agents"] == ["claude", "codex"]


class TestRepoRootsValidation:
    def _base(self):
        return {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": "/tmp/mind-meld"},
        }

    def test_repo_roots_bare_string_raises_configerror(self):
        config = self._base()
        config["retro"] = {"repo_roots": "/Users/user/src"}
        with pytest.raises(ConfigError, match="retro.repo_roots must be a list"):
            _validate(config)

    def test_repo_roots_empty_string_entry_raises(self):
        config = self._base()
        config["retro"] = {"repo_roots": [""]}
        with pytest.raises(ConfigError, match="non-empty"):
            _validate(config)

    def test_repo_roots_relative_path_raises(self):
        config = self._base()
        config["retro"] = {"repo_roots": ["src/mind-meld"]}
        with pytest.raises(ConfigError, match="absolute"):
            _validate(config)

    def test_repo_roots_valid_list_round_trips(self, tmp_path):
        config_path = tmp_path / "config.toml"
        storage = tmp_path / "storage"
        storage.mkdir()
        config = {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": str(storage)},
            "retro": {"repo_roots": [str(tmp_path / "repo"), "~/src"]},
        }
        _validate(config)
        save_config(config, config_path)
        loaded = load_config(config_path)
        assert loaded["retro"]["repo_roots"] == [str(tmp_path / "repo"), "~/src"]


class TestGetSourcesStrict:
    def _base_config(self, tmp_path):
        return {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": str(tmp_path / "storage")},
        }

    def test_explicit_default_legacy_shape_matches_permissive(self, tmp_path, monkeypatch):
        claude_dir = tmp_path / ".claude"
        claude_dir.mkdir()
        monkeypatch.setattr(Path, "home", lambda: tmp_path)
        monkeypatch.setenv("HOME", str(tmp_path))
        config = self._base_config(tmp_path)
        config["sync"] = {
            "max_file_size": 52_428_800,
            "sources": [{"name": "claude", "path": str(claude_dir), "type": "claude"}],
        }
        permissive = get_sources(config)
        strict = get_sources(config, strict=True)
        assert [s["name"] for s in permissive] == [s["name"] for s in strict] == ["claude"]

        legacy = self._base_config(tmp_path)
        legacy["sync"] = {"claude_dir": str(claude_dir), "max_file_size": 52_428_800}
        assert [s["name"] for s in get_sources(legacy, strict=True)] == [
            s["name"] for s in get_sources(legacy)
        ]

    def test_selected_probe_error_retains_source_and_cause(self, tmp_path, monkeypatch):
        claude_dir = tmp_path / ".claude"
        claude_dir.mkdir()
        monkeypatch.setattr(Path, "home", lambda: tmp_path)
        monkeypatch.setenv("HOME", str(tmp_path))
        config = self._base_config(tmp_path)
        config["sync"] = {"max_file_size": 52_428_800}
        real_stat = Path.stat

        def boom(self, *a, **kw):
            if self == claude_dir or self == Path(str(claude_dir)):
                raise PermissionError("denied")
            return real_stat(self, *a, **kw)

        monkeypatch.setattr(Path, "stat", boom)
        with pytest.raises(SnapshotError, match="source claude") as exc:
            get_sources(config, strict=True)
        assert "denied" in str(exc.value) or "Permission" in str(exc.value)
        names = [s["name"] for s in get_sources(config)]
        assert "claude" not in names

    def test_never_used_optional_absence_succeeds(self, tmp_path, monkeypatch):
        monkeypatch.setattr(Path, "home", lambda: tmp_path)
        monkeypatch.setenv("HOME", str(tmp_path))
        config = self._base_config(tmp_path)
        config["sync"] = {"max_file_size": 52_428_800}
        (tmp_path / ".claude").mkdir()
        resolution = resolve_sources(config, strict=True)
        names = [s["name"] for s in resolution.available]
        assert "claude" in names
        assert "gstack" not in names

    def test_disabled_root_is_not_probed(self, tmp_path, monkeypatch):
        claude_dir = tmp_path / ".claude"
        claude_dir.mkdir()
        gstack_dir = tmp_path / ".gstack"
        gstack_dir.mkdir()
        config = self._base_config(tmp_path)
        config["sync"] = {
            "max_file_size": 52_428_800,
            "disabled_sources": ["gstack"],
            "sources": [
                {"name": "claude", "path": str(claude_dir), "type": "claude"},
                {"name": "gstack", "path": str(gstack_dir), "type": "generic"},
            ],
        }
        probed = []
        real_stat = Path.stat

        def tracking(self, *a, **kw):
            probed.append(self)
            return real_stat(self, *a, **kw)

        monkeypatch.setattr(Path, "stat", tracking)
        sources = get_sources(config, strict=True)
        assert [s["name"] for s in sources] == ["claude"]
        assert gstack_dir not in probed

    def test_strict_bootstrap_fails_after_warn_once(self, tmp_path, monkeypatch):
        from mind_meld import config as config_mod

        monkeypatch.setattr(config_mod, "_BOOTSTRAP_WARNED_PATHS", set())
        monkeypatch.setenv("HOME", str(tmp_path))
        events_root = tmp_path / ".local" / "share" / "mind-meld"
        config = self._base_config(tmp_path)
        config["sync"] = {
            "max_file_size": 52_428_800,
            "sources": [
                {
                    "name": "mm-events",
                    "path": str(events_root),
                    "type": "generic",
                    "include_dirs": ["events"],
                }
            ],
        }
        real_mkdir = Path.mkdir

        def boom(self, *a, **kw):
            if self == events_root:
                raise PermissionError("denied")
            return real_mkdir(self, *a, **kw)

        monkeypatch.setattr(Path, "mkdir", boom)
        get_sources(config, bootstrap=True)
        assert str(events_root) in config_mod._BOOTSTRAP_WARNED_PATHS
        with pytest.raises(SnapshotError, match="mm-events"):
            get_sources(config, strict=True, bootstrap=True)


class TestSourceBootstrapPreview56A:
    def test_resolution_defaults_do_not_create_root(self, tmp_path, monkeypatch):
        monkeypatch.setenv("HOME", str(tmp_path))
        root = tmp_path / ".local" / "share" / "mind-meld"
        cfg = {"sync": {"sources": [{"name": "mm-events", "path": str(root), "type": "generic"}]}}
        assert resolve_sources(cfg).would_create == ("mm-events",)
        assert get_sources(cfg)
        assert not root.exists()

    @pytest.mark.parametrize("kind", ["default", "custom", "symlink"])
    def test_bootstrap_tightens_only_real_default_root(self, tmp_path, monkeypatch, kind):
        from mind_meld import config as mod

        monkeypatch.setenv("HOME", str(tmp_path))
        root = tmp_path / ".local" / "share" / "mind-meld"
        root.parent.mkdir(parents=True)
        target = root if kind == "default" else tmp_path / "custom"
        target.mkdir(mode=0o755)
        if kind == "symlink":
            root.symlink_to(target, target_is_directory=True)
        path = root if kind != "custom" else target
        mod._bootstrap_mm_events_path(str(path), strict=True)
        assert target.stat().st_mode & 0o777 == (0o700 if kind == "default" else 0o755)

    def test_tighten_failure_warns_once_and_does_not_refuse(self, tmp_path, monkeypatch, capsys):
        from mind_meld import config as mod

        monkeypatch.setenv("HOME", str(tmp_path))
        root = tmp_path / ".local" / "share" / "mind-meld"
        root.mkdir(mode=0o755, parents=True)
        monkeypatch.setattr(mod, "_BOOTSTRAP_WARNED_PATHS", set())

        def fail(*args):
            raise PermissionError("denied")

        monkeypatch.setattr(mod.os, "fchmod", fail)
        for _ in range(2):
            mod._bootstrap_mm_events_path(str(root), strict=True)
        assert capsys.readouterr().err.count("mm: warning:") == 1

    def test_missing_root_available_without_mkdir(self, tmp_path, monkeypatch):
        monkeypatch.setenv("HOME", str(tmp_path))
        root = tmp_path / ".local" / "share" / "mind-meld"
        cfg = {
            "sync": {
                "sources": [
                    {
                        "name": "mm-events",
                        "path": str(root),
                        "type": "generic",
                        "include_dirs": ["events"],
                    }
                ]
            }
        }
        result = resolve_sources(cfg, strict=True, bootstrap=False)
        assert result.would_create == ("mm-events",)
        assert result.available == result.selected
        assert get_sources(cfg, strict=True, bootstrap=False) == result.available
        assert not root.parent.exists()
        real = resolve_sources(cfg, strict=True, bootstrap=True)
        assert real.would_create == ()
        assert root.is_dir()
        assert resolve_sources(cfg, strict=True, bootstrap=False).would_create == ()

    def test_stat_error_retains_strict_bootstrap_refusal(self, tmp_path, monkeypatch):
        import errno

        from mind_meld import config as config_module

        monkeypatch.setenv("HOME", str(tmp_path))
        root = tmp_path / ".local" / "share" / "mind-meld"
        original = Path.stat

        def stat(path, *a, **kw):
            if path == root:
                raise OSError(errno.EIO, "stat failed")
            return original(path, *a, **kw)

        # Default paths bypass explicit-config path resolution, reaching the
        # bootstrap's stat failure boundary, just like real default selection.
        monkeypatch.setattr(
            config_module,
            "DEFAULT_SOURCES",
            [
                {
                    "name": "mm-events",
                    "path": str(root),
                    "type": "generic",
                    "include_dirs": ["events"],
                }
            ],
        )
        monkeypatch.setattr(config_module, "_optional_host_present", lambda *a: False)
        monkeypatch.setattr(Path, "stat", stat)
        # Python 3.14's Path.lstat calls os.lstat directly instead of
        # self.stat(follow_symlinks=False); inject the fault on both seams.
        original_lstat = Path.lstat

        def lstat(path):
            if path == root:
                raise OSError(errno.EIO, "stat failed")
            return original_lstat(path)

        monkeypatch.setattr(Path, "lstat", lstat)
        with pytest.raises(SnapshotError, match="could not be created.*EIO"):
            resolve_sources({}, strict=True, bootstrap=False)
        with pytest.raises(FileNotFoundError):
            original(root)

    def test_legacy_retention_preserves_would_create(self, tmp_path, monkeypatch):
        from mind_meld import config as config_module
        from mind_meld import core

        claude = tmp_path / "claude"
        claude.mkdir()
        cfg = {"sync": {"claude_dir": str(claude)}}
        monkeypatch.setattr(config_module, "_optional_host_present", lambda *a: False)
        monkeypatch.setattr(config_module, "muse_memory_dir_exists", lambda *a, **kw: False)
        resolution = resolve_sources(cfg, strict=True, bootstrap=False)
        # claude_dir legacy resolution itself never adds mm-events; supply the
        # pending root in the resolution to exercise the reconstruction seam.
        from dataclasses import replace

        resolution = replace(resolution, would_create=("mm-events",))
        retained = core._retain_prior_default_sources(
            resolution, {"sources": {"gstack": {"files": {"projects/a.md": {}}}}}, cfg
        )
        assert not retained.explicit
        assert retained.would_create == ("mm-events",)
        assert [s["name"] for s in retained.selected] == ["claude", "gstack"]
        assert retained.available == resolution.available


@pytest.mark.parametrize(
    "key,minimum",
    [
        ("host_usage_autopush_budget_ms", HOST_USAGE_AUTOPUSH_BUDGET_MIN_MS),
        ("host_usage_interactive_budget_ms", HOST_USAGE_INTERACTIVE_BUDGET_MIN_MS),
    ],
)
@pytest.mark.parametrize("bad", [True, False, 1.5, "500", -1, HOST_USAGE_BUDGET_MAX_MS + 1, None])
def test_invalid_host_read_budget(key, minimum, bad):
    config = {
        "device": {"id": "dev", "name": "Mac"},
        "storage": {"path": "/tmp/mm"},
        "retro": {key: bad},
    }
    with pytest.raises(ConfigError) as err:
        _validate(config)
    assert str(err.value) == (
        f"config: retro.{key} must be an integer between {minimum} and "
        f"{HOST_USAGE_BUDGET_MAX_MS}, got {bad}."
    )


@pytest.mark.parametrize(
    "auto,interactive",
    [
        (HOST_USAGE_AUTOPUSH_BUDGET_MIN_MS, HOST_USAGE_INTERACTIVE_BUDGET_MIN_MS),
        (350, 500),
        (1000, 3000),
        (HOST_USAGE_BUDGET_MAX_MS, HOST_USAGE_BUDGET_MAX_MS),
    ],
)
def test_valid_host_read_budgets(auto, interactive):
    from mind_meld import config as mm_config

    assert mm_config.DEFAULT_HOST_USAGE_AUTOPUSH_BUDGET_MS == 1000
    config = {
        "device": {"id": "dev", "name": "Mac"},
        "storage": {"path": "/tmp/mm"},
        "retro": {
            "host_usage_autopush_budget_ms": auto,
            "host_usage_interactive_budget_ms": interactive,
        },
    }
    _validate(config)


def test_unset_autopush_budget_clamps_to_explicit_smaller_attended_ceiling():
    from mind_meld import events_tail

    assert events_tail.resolve_host_read_budget(_retro_config({}), interactive=False) == (
        1000,
        "default",
    )
    assert events_tail.resolve_host_read_budget(
        _retro_config({"host_usage_autopush_budget_ms": 1000}), interactive=False
    ) == (1000, "config")
    for retro, expected in (
        ({"capture_budget_ms": CAPTURE_BUDGET_MIN_MS}, CAPTURE_BUDGET_MIN_MS),
        ({"host_usage_interactive_budget_ms": 300}, 300),
        ({"capture_budget_ms": 500, "host_usage_interactive_budget_ms": 300}, 300),
        ({"capture_budget_ms": 400, "host_usage_interactive_budget_ms": 600}, 400),
        ({"capture_budget_ms": 5000}, 1000),
    ):
        cfg = _retro_config(retro)
        _validate(cfg)
        assert events_tail.resolve_host_read_budget(cfg, interactive=False) == (
            expected,
            "default",
        )


@pytest.mark.parametrize(
    "retro,auto,interactive",
    [
        ({"host_usage_autopush_budget_ms": 3001}, 3001, 3000),
        ({"host_usage_autopush_budget_ms": 400, "host_usage_interactive_budget_ms": 300}, 400, 300),
    ],
)
def test_host_read_budgets_check_effective_order(retro, auto, interactive):
    config = {
        "device": {"id": "dev", "name": "Mac"},
        "storage": {"path": "/tmp/mm"},
        "retro": retro,
    }
    with pytest.raises(ConfigError) as err:
        _validate(config)
    assert str(err.value) == (
        f"config: retro.host_usage_autopush_budget_ms ({auto}) must not exceed "
        f"retro.host_usage_interactive_budget_ms ({interactive})."
    )


@pytest.mark.parametrize(
    "key,value", [("host_usage_autopush_budget_ms", 99), ("host_usage_interactive_budget_ms", 249)]
)
def test_host_read_budget_lower_bounds(key, value):
    config = {
        "device": {"id": "dev", "name": "Mac"},
        "storage": {"path": "/tmp/mm"},
        "retro": {key: value},
    }
    with pytest.raises(ConfigError, match="must be an integer between"):
        _validate(config)


def _retro_config(retro):
    return {
        "device": {"id": "dev", "name": "Mac"},
        "storage": {"path": "/tmp/mm"},
        "retro": retro,
    }


@pytest.mark.parametrize("bad", [True, False, 1.5, "15000", -1, 60001, None])
def test_invalid_pull_syncthing_wait_ms(bad, tmp_path):
    cfg = {
        "device": {"id": "dev", "name": "Mac"},
        "storage": {"path": str(tmp_path)},
        "sync": {"pull_syncthing_wait_ms": bad},
    }
    with pytest.raises(ConfigError) as err:
        _validate(cfg)
    msg = str(err.value)
    assert "sync.pull_syncthing_wait_ms must be an integer between 0 and 60000" in msg
    assert f"got {bad}" in msg
    assert "Fix [sync] pull_syncthing_wait_ms in ~/.config/mind-meld/config.toml." in msg


@pytest.mark.parametrize("good", [0, 1, 15000, 60000])
def test_valid_pull_syncthing_wait_ms_and_default(good, tmp_path):
    from mind_meld import config as mm_config

    assert mm_config.DEFAULT_PULL_SYNCTHING_WAIT_MS == 15000
    assert mm_config.PULL_SYNCTHING_WAIT_MAX_MS == 60000
    cfg = {
        "device": {"id": "dev", "name": "Mac"},
        "storage": {"path": str(tmp_path)},
        "sync": {"pull_syncthing_wait_ms": good},
    }
    _validate(cfg)

    cfg_file = tmp_path / "config.toml"
    cfg_file.write_text(
        f'[device]\nid = "abc"\nname = "Mac"\n\n[storage]\npath = "{tmp_path}"\n',
        encoding="utf-8",
    )
    loaded = mm_config.load_config(cfg_file)
    assert loaded["sync"]["pull_syncthing_wait_ms"] == 15000

    cfg_file.write_text(
        f'[device]\nid = "abc"\nname = "Mac"\n\n[storage]\npath = "{tmp_path}"\n\n'
        "[sync]\npull_syncthing_wait_ms = 0\n",
        encoding="utf-8",
    )
    loaded_zero = mm_config.load_config(cfg_file)
    assert loaded_zero["sync"]["pull_syncthing_wait_ms"] == 0

    cfg_file.write_text(
        f'[device]\nid = "abc"\nname = "Mac"\n\n[storage]\npath = "{tmp_path}"\n\n'
        "[sync]\npull_syncthing_wait_ms = -5\n",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="sync.pull_syncthing_wait_ms"):
        mm_config.load_config(cfg_file)


@pytest.mark.parametrize("bad", [True, 1.5, "5000", 249, 60001, None])
def test_invalid_capture_budget(bad):
    with pytest.raises(ConfigError, match="retro.capture_budget_ms must be an integer between"):
        _validate(_retro_config({"capture_budget_ms": bad}))


# pregate-literal: DEFAULT_HOST_USAGE_AUTOPUSH_BUDGET_MS=250 capture budget's own lower bound
@pytest.mark.parametrize("good", [250, 5000, 60000])
def test_valid_capture_budget(good):
    _validate(_retro_config({"capture_budget_ms": good}))


def test_capture_budget_is_autopush_ceiling_when_set():
    # Valid against capture (5000) even though it exceeds the legacy 500.
    _validate(_retro_config({"capture_budget_ms": 5000, "host_usage_autopush_budget_ms": 600}))
    # An explicitly pinned legacy sweep still caps autopush (legacy rule).
    with pytest.raises(ConfigError, match="host_usage_interactive_budget_ms"):
        _validate(
            _retro_config(
                {
                    "capture_budget_ms": 5000,
                    "host_usage_interactive_budget_ms": 300,
                    "host_usage_autopush_budget_ms": 400,
                }
            )
        )
    with pytest.raises(ConfigError) as err:
        _validate(_retro_config({"capture_budget_ms": 300, "host_usage_autopush_budget_ms": 400}))
    assert "must not exceed retro.capture_budget_ms (300)" in str(err.value)


@pytest.mark.parametrize("bad", [True, False, 1.5, "30000", 4999, 60001, None])
def test_invalid_attended_capture_cap_default_capture(bad):
    with pytest.raises(ConfigError) as err:
        _validate(_retro_config({"attended_capture_cap_ms": bad}))
    msg = str(err.value)
    assert "retro.attended_capture_cap_ms must be an integer between 5000" in msg
    assert "and 60000" in msg
    assert f"got {bad}" in msg
    assert "Fix [retro] attended_capture_cap_ms in ~/.config/mind-meld/config.toml." in msg


def test_attended_capture_cap_respects_configured_capture_budget(tmp_path):
    from mind_meld import config as mm_config

    assert mm_config.DEFAULT_ATTENDED_CAPTURE_CAP_MS == 30000
    assert mm_config.ATTENDED_CAPTURE_CAP_MAX_MS == 60000
    # Unset cap accepted with default or explicit capture_budget_ms.
    _validate(_retro_config({}))
    _validate(_retro_config({"capture_budget_ms": 45000}))
    # Equal to capture_budget_ms accepted (including below 5000 when capture_budget_ms is lowered).
    _validate(
        _retro_config(
            {
                "capture_budget_ms": CAPTURE_BUDGET_MIN_MS,
                "attended_capture_cap_ms": CAPTURE_BUDGET_MIN_MS,
            }
        )
    )
    _validate(_retro_config({"capture_budget_ms": 5000, "attended_capture_cap_ms": 5000}))
    _validate(_retro_config({"attended_capture_cap_ms": 30000}))
    _validate(_retro_config({"attended_capture_cap_ms": 60000}))
    # Explicit capture_budget_ms above explicit attended_capture_cap_ms rejected.
    with pytest.raises(ConfigError) as err:
        _validate(_retro_config({"capture_budget_ms": 10000, "attended_capture_cap_ms": 8000}))
    assert "between 10000 and 60000, got 8000" in str(err.value)
    # Autopush ceiling stays anchored to capture_budget_ms, not attended_capture_cap_ms.
    with pytest.raises(ConfigError, match=r"must not exceed retro\.capture_budget_ms \(300\)"):
        _validate(
            _retro_config(
                {
                    "capture_budget_ms": 300,
                    "attended_capture_cap_ms": 30000,
                    "host_usage_autopush_budget_ms": 400,
                }
            )
        )
    # load_config normalizes ConfigError for invalid attended_capture_cap_ms.
    cfg_file = tmp_path / "config.toml"
    cfg_file.write_text(
        '[device]\nid = "abc"\nname = "Mac"\n\n'
        f'[storage]\npath = "{tmp_path}"\n\n'
        "[retro]\nattended_capture_cap_ms = 4000\n"
    )
    with pytest.raises(ConfigError, match="retro.attended_capture_cap_ms"):
        mm_config.load_config(cfg_file)


class TestCursorHostConsentRemoved114A:
    @pytest.mark.parametrize("value", [True, "true", 1, [], {}])
    def test_legacy_cursor_host_usage_key_accepted(self, value):
        _validate(
            {
                "device": {"id": "abc", "name": "Mac"},
                "storage": {"path": "/tmp"},
                "retro": {"cursor_host_usage": value},
            }
        )

    def test_load_config_tolerates_legacy_key_and_drops_cursor_consent_helpers(self, tmp_path):
        from mind_meld import config

        cfg_file = tmp_path / "config.toml"
        cfg_file.write_text(
            '[device]\nid = "abc"\nname = "Mac"\n\n'
            f'[storage]\npath = "{tmp_path}"\n\n'
            "[retro]\ncursor_host_usage = true\n"
        )
        loaded = config.load_config(cfg_file)
        assert loaded["retro"]["cursor_host_usage"] is True
        assert not hasattr(config, "cursor_host_usage_enabled")
        assert not hasattr(config, "HOST_USAGE_ONLY_CONSENT")
        assert "cursor" not in {s["name"] for s in DEFAULT_SOURCES}
        assert "cursor" not in config.usage_capture_remedy("no-reader").lower()
        assert (
            config.host_usage_consent_remedy("grok", enabled=False) == "Run mm disable-source grok."
        )


class TestGrokSourceAndConsent109A:
    def _base_config(self, tmp_path) -> dict:
        return {
            "device": {"id": "abc", "name": "Mac"},
            "storage": {"path": str(tmp_path / "storage")},
        }

    def test_legacy_config_omits_grok_even_when_customization_dir_exists(
        self, tmp_path, monkeypatch
    ):
        monkeypatch.setattr(Path, "home", lambda: tmp_path)
        monkeypatch.setenv("HOME", str(tmp_path))
        (tmp_path / ".claude").mkdir()
        skill = tmp_path / ".grok" / "skills" / "x" / "SKILL.md"
        skill.parent.mkdir(parents=True)
        skill.write_text("# x\n")

        default_cfg = self._base_config(tmp_path)
        default_cfg["sync"] = {}
        res_default = resolve_sources(default_cfg)
        assert "grok" not in [s["name"] for s in res_default.selected]
        assert "grok" not in [s["name"] for s in res_default.available]

        legacy_cfg = self._base_config(tmp_path)
        legacy_cfg["sync"] = {"claude_dir": str(tmp_path / ".claude")}
        res_legacy = resolve_sources(legacy_cfg)
        assert "grok" not in [s["name"] for s in res_legacy.selected]
        assert "grok" not in [s["name"] for s in res_legacy.available]

    def test_pre_v1_11_8_grok_block_loads_selects_and_consents(self, tmp_path, monkeypatch):
        monkeypatch.setattr(Path, "home", lambda: tmp_path)
        monkeypatch.setenv("HOME", str(tmp_path))
        grok_dir = tmp_path / ".grok"
        (grok_dir / "skills").mkdir(parents=True)

        config_path = tmp_path / "config.toml"
        config_path.write_text(
            "[device]\n"
            'id = "abc"\n'
            'name = "Mac"\n'
            "[storage]\n"
            f'path = "{tmp_path / "storage"}"\n'
            "[sync]\n"
            "max_file_size = 52428800\n"
            "[[sync.sources]]\n"
            'name = "grok"\n'
            'path = "~/.grok"\n'
            'type = "grok"\n'
            'exclude_patterns = ["skills/custom-*"]\n'
        )
        loaded = load_config(config_path)
        res = resolve_sources(loaded)
        assert [s["name"] for s in res.selected] == ["grok"]
        assert [s["name"] for s in res.available] == ["grok"]
        assert grok_usage_consented(loaded) is True

        loaded["sync"]["disabled_sources"] = ["grok"]
        res_disabled = resolve_sources(loaded)
        assert [s["name"] for s in res_disabled.selected] == []
        assert grok_usage_consented(loaded) is False

    @pytest.mark.parametrize(
        "retro_val,disabled,expected",
        [
            (True, [], True),
            (False, [], False),
            ("true", [], False),
            (1, [], False),
            (None, [], False),
            (True, ["grok"], False),
        ],
    )
    def test_retro_grok_host_usage_bit_loads_and_controls_consent(
        self, tmp_path, monkeypatch, retro_val, disabled, expected
    ):
        monkeypatch.setattr(Path, "home", lambda: tmp_path)
        monkeypatch.setenv("HOME", str(tmp_path))
        (tmp_path / ".claude").mkdir()
        (tmp_path / ".grok" / "skills").mkdir(parents=True)

        cfg = self._base_config(tmp_path)
        cfg["sync"] = {"disabled_sources": disabled} if disabled else {}
        cfg["retro"] = {"grok_host_usage": retro_val}
        _validate(cfg)
        res = resolve_sources(cfg)
        assert "grok" not in [s["name"] for s in res.selected]
        assert grok_usage_consented(cfg) is expected

    def test_grok_usage_consented_agrees_with_resolve_sources_and_never_touches_disk(
        self, tmp_path, monkeypatch
    ):
        monkeypatch.setattr(Path, "home", lambda: tmp_path)
        monkeypatch.setenv("HOME", str(tmp_path))
        grok_dir = tmp_path / ".grok"
        grok_dir.mkdir()
        claude_dir = tmp_path / ".claude"
        claude_dir.mkdir()

        configs = [
            {"sync": {}},
            {"sync": {"claude_dir": str(claude_dir)}},
            {
                "sync": {
                    "sources": [
                        {"name": "claude", "path": str(claude_dir), "type": "claude"},
                    ]
                }
            },
            {
                "sync": {
                    "sources": [
                        {"name": "claude", "path": str(claude_dir), "type": "claude"},
                        {"name": "grok", "path": str(grok_dir), "type": "grok"},
                    ]
                }
            },
            {
                "sync": {
                    "sources": [
                        {"name": "grok", "path": str(grok_dir), "type": "grok"},
                    ],
                    "disabled_sources": ["grok"],
                }
            },
        ]
        expected = ["grok" in [s["name"] for s in resolve_sources(cfg).selected] for cfg in configs]

        def forbid_stat(*_args, **_kwargs):
            raise AssertionError("grok_usage_consented must not touch the filesystem")

        monkeypatch.setattr(Path, "stat", forbid_stat)
        monkeypatch.setattr(Path, "lstat", forbid_stat)
        monkeypatch.setattr(os, "stat", forbid_stat)

        for cfg, exp in zip(configs, expected, strict=True):
            assert grok_usage_consented(cfg) is exp

    def test_grok_customization_dirs_exist_checks_real_allowlisted_dirs_only(self, tmp_path):
        root = tmp_path / ".grok"
        assert grok_customization_dirs_exist(root) is False
        root.mkdir()
        (root / "sessions").mkdir()
        (root / "memory-v2").mkdir()
        (root / "config.toml").write_text("x = 1\n")
        assert grok_customization_dirs_exist(root) is False

        target = tmp_path / "outside-skills"
        target.mkdir()
        (root / "skills").symlink_to(target, target_is_directory=True)
        assert grok_customization_dirs_exist(root) is False
        (root / "skills").unlink()

        (root / "rules").mkdir()
        assert grok_customization_dirs_exist(root) is True

    def test_migrate_config_keeps_grok_block_and_removes_only_opencode(
        self, tmp_path, monkeypatch, capsys
    ):
        from mind_meld import config as config_module

        path = tmp_path / "config.toml"
        monkeypatch.setattr(config_module, "CONFIG_PATH", path)
        monkeypatch.setattr(config_module, "LOCK_PATH", tmp_path / "mm.lock")

        grok_only = {
            "device": {"id": "abc123", "name": "Mac"},
            "storage": {"path": str(tmp_path / "store")},
            "sync": {
                "sources": [
                    {"name": "claude", "path": "~/.claude", "type": "claude"},
                    {"name": "grok", "path": "~/.grok", "type": "grok"},
                ]
            },
        }
        save_config(grok_only, path)
        before = path.read_bytes()
        core._maybe_prompt_migration(load_config(path), read_only=True)
        assert capsys.readouterr().err == ""
        assert core._migrate_config_core(yes=True, dry_run=False) is False
        assert "Config is already up to date." in capsys.readouterr().out
        assert path.read_bytes() == before
        assert "grok" not in (load_config(path)["sync"].get("disabled_sources") or [])

        both = {
            "device": {"id": "abc123", "name": "Mac"},
            "storage": {"path": str(tmp_path / "store")},
            "sync": {
                "sources": [
                    {"name": "claude", "path": "~/.claude", "type": "claude"},
                    {"name": "grok", "path": "~/.grok", "type": "grok"},
                    {"name": "opencode", "path": "~/.config/opencode", "type": "generic"},
                ]
            },
        }
        save_config(both, path)
        core._maybe_prompt_migration(both, read_only=True)
        err = capsys.readouterr().err
        assert "opencode" in err
        assert "grok" not in err
        assert core._migrate_config_core(yes=True, dry_run=False) is False
        migrated = load_config(path)
        assert [s["name"] for s in migrated["sync"]["sources"]] == ["claude", "grok"]
        assert migrated["sync"]["disabled_sources"] == ["opencode"]


class TestSyncthingRecord118A:
    """Track 118A: Syncthing management record in syncthing.toml."""

    VALID_ID = "AAAAAAA-AAAAAAA-AAAAAAA-AAAAAAA-AAAAAAA-AAAAAAA-AAAAAAA-AAAAAAA"

    def test_constants_and_record_path_follow_patched_config_path(self, tmp_path, monkeypatch):
        from mind_meld import config as config_module

        assert config_module.SYNCTHING_FOLDER_ID == "mind-meld"
        assert config_module.SYNCTHING_FOLDER_LABEL == "Mind Meld"

        custom_cfg = tmp_path / "custom-dir" / "config.toml"
        monkeypatch.setattr(config_module, "CONFIG_PATH", custom_cfg)
        assert config_module.syncthing_record_path() == custom_cfg.parent / "syncthing.toml"

    def test_absent_returns_none_and_round_trip_writes_0600(self, tmp_path, monkeypatch):
        import stat

        from mind_meld import config as config_module

        monkeypatch.setattr(config_module, "CONFIG_PATH", tmp_path / "cfg" / "config.toml")
        assert config_module.load_syncthing_record() is None

        config_module.save_syncthing_record(self.VALID_ID)
        rec_path = config_module.syncthing_record_path()
        assert rec_path.is_file()
        assert stat.S_IMODE(rec_path.stat().st_mode) == 0o600
        assert config_module.load_syncthing_record() == self.VALID_ID

    @pytest.mark.parametrize(
        "raw",
        [
            b"[syncthing\nbroken",
            b'syncthing = "not-a-table"\n',
            b"[other]\nx = 1\n",
            b'[syncthing]\nother = "value"\n',
            b'[syncthing]\nmanaged_device_id = "not-a-device-id"\n',
            b"[syncthing]\nmanaged_device_id = 123\n",
        ],
    )
    def test_invalid_record_raises_config_error_naming_path(self, tmp_path, monkeypatch, raw):
        from mind_meld import config as config_module

        monkeypatch.setattr(config_module, "CONFIG_PATH", tmp_path / "config.toml")
        rec_path = config_module.syncthing_record_path()
        rec_path.write_bytes(raw)
        with pytest.raises(ConfigError) as exc_info:
            config_module.load_syncthing_record()
        assert str(rec_path) in str(exc_info.value)

    @pytest.mark.parametrize("bad_id", ["", "not-an-id", "aaaaaaa-" * 7 + "aaaaaaa", 123])
    def test_save_refuses_bad_id_before_writing_anything(self, tmp_path, monkeypatch, bad_id):
        from mind_meld import config as config_module

        cfg_dir = tmp_path / "uncreated"
        monkeypatch.setattr(config_module, "CONFIG_PATH", cfg_dir / "config.toml")
        with pytest.raises(ConfigError):
            config_module.save_syncthing_record(bad_id)  # type: ignore[arg-type]
        assert not cfg_dir.exists()

    def test_save_refuses_protected_root(
        self, synthetic_account_home, monkeypatch, forbid_fs_mutations
    ):
        from mind_meld import config as config_module
        from mind_meld import fsutil

        root = synthetic_account_home / ".config/mind-meld"
        monkeypatch.setattr(config_module, "CONFIG_PATH", root / "config.toml")
        destination = config_module.syncthing_record_path()
        assert destination == root / "syncthing.toml"
        with pytest.raises(fsutil.PytestRealStateWriteError):
            fsutil.refuse_real_state_write_under_pytest(destination)
        calls = forbid_fs_mutations()
        with pytest.raises(fsutil.PytestRealStateWriteError):
            config_module.save_syncthing_record(self.VALID_ID)
        assert calls == []
        assert not root.exists()


class TestJoinRecord151A:
    """Track 151A: saved join answers in join.toml."""

    VALID_ID = "AAAAAAA-AAAAAAA-AAAAAAA-AAAAAAA-AAAAAAA-AAAAAAA-AAAAAAA-AAAAAAA"

    def test_record_path_follows_patched_config_path_and_absent_returns_none(
        self, tmp_path, monkeypatch
    ):
        from mind_meld import config as config_module

        custom_cfg = tmp_path / "custom-dir" / "config.toml"
        monkeypatch.setattr(config_module, "CONFIG_PATH", custom_cfg)
        assert config_module.join_record_path() == custom_cfg.parent / "join.toml"
        assert config_module.load_join_record() is None

    def test_round_trip_with_and_without_fleet_device_id_writes_0600_and_ignores_extra_keys(
        self, tmp_path, monkeypatch
    ):
        import stat
        import tomllib

        from mind_meld import config as config_module

        monkeypatch.setattr(config_module, "CONFIG_PATH", tmp_path / "cfg" / "config.toml")
        rec_path = config_module.join_record_path()

        managed = config_module.JoinRecord(
            storage_path="~/Sync/mind-meld",
            fleet_device_id=self.VALID_ID,
            device_name="Mac B",
            sources=("claude", "gstack"),
        )
        config_module.save_join_record(managed)
        assert rec_path.is_file()
        assert stat.S_IMODE(rec_path.stat().st_mode) == 0o600
        assert config_module.load_join_record() == managed

        owner_managed = config_module.JoinRecord(
            storage_path="~/Sync/mind-meld",
            fleet_device_id=None,
            device_name="Mac B",
            sources=("claude",),
        )
        config_module.save_join_record(owner_managed)
        on_disk = tomllib.loads(rec_path.read_text(encoding="utf-8"))
        assert "fleet_device_id" not in on_disk["join"]
        assert set(on_disk["join"]) == {"storage_path", "device_name", "sources"}
        assert config_module.load_join_record() == owner_managed

        # Extra keys are ignored on load.
        rec_path.write_text(
            rec_path.read_text(encoding="utf-8") + 'extra_note = "ignored"\n',
            encoding="utf-8",
        )
        assert config_module.load_join_record() == owner_managed

    def test_memory_answers_round_trip_absent_as_none_and_reject_non_bool(
        self, tmp_path, monkeypatch
    ):
        import stat
        import tomllib

        from mind_meld import config as config_module

        monkeypatch.setattr(config_module, "CONFIG_PATH", tmp_path / "cfg" / "config.toml")
        rec_path = config_module.join_record_path()

        # Pre-change record without memory keys loads with all three as None.
        rec_path.parent.mkdir(parents=True, exist_ok=True)
        rec_path.write_text(
            '[join]\nstorage_path = "~/Sync/mind-meld"\n'
            'device_name = "Mac B"\nsources = ["claude"]\n',
            encoding="utf-8",
        )
        loaded_old = config_module.load_join_record()
        assert loaded_old == config_module.JoinRecord(
            storage_path="~/Sync/mind-meld",
            fleet_device_id=None,
            device_name="Mac B",
            sources=("claude",),
            memory_index=None,
            embeddings=None,
            pointer_line=None,
        )

        # Round-trip with all three answers set keeps mode 0600.
        full = config_module.JoinRecord(
            storage_path="~/Sync/mind-meld",
            fleet_device_id=self.VALID_ID,
            device_name="Mac B",
            sources=("claude", "gstack"),
            memory_index=True,
            embeddings=False,
            pointer_line=True,
        )
        config_module.save_join_record(full)
        assert stat.S_IMODE(rec_path.stat().st_mode) == 0o600
        on_disk = tomllib.loads(rec_path.read_text(encoding="utf-8"))
        assert on_disk["join"]["memory_index"] is True
        assert on_disk["join"]["embeddings"] is False
        assert on_disk["join"]["pointer_line"] is True
        assert config_module.load_join_record() == full

        # Non-bool value on disk raises ConfigError naming the key.
        for key, bad_toml in (
            ("memory_index", '"yes"'),
            ("embeddings", "1"),
            ("pointer_line", '"no"'),
        ):
            rec_path.write_text(
                '[join]\nstorage_path = "~/Sync/mind-meld"\ndevice_name = "Mac B"\n'
                f'sources = ["claude"]\n{key} = {bad_toml}\n',
                encoding="utf-8",
            )
            with pytest.raises(ConfigError) as exc_info:
                config_module.load_join_record()
            assert f"join.{key}" in str(exc_info.value)

        # Non-bool value passed to save_join_record raises ConfigError naming the key.
        for key in ("memory_index", "embeddings", "pointer_line"):
            kwargs: dict[str, object] = {
                "storage_path": "~/Sync/mind-meld",
                "fleet_device_id": None,
                "device_name": "Mac B",
                "sources": ("claude",),
                key: "yes",
            }
            with pytest.raises(ConfigError) as exc_info:
                config_module.save_join_record(config_module.JoinRecord(**kwargs))  # type: ignore[arg-type]
            assert f"join.{key}" in str(exc_info.value)

    @pytest.mark.parametrize(
        "raw",
        [
            b"\xff\xfe",
            b"[join\nbroken",
            b'join = "not-a-table"\n',
            b"[other]\nx = 1\n",
            b'[join]\ndevice_name = "Mac B"\nsources = ["claude"]\n',
            b'[join]\nstorage_path = ""\ndevice_name = "Mac B"\nsources = ["claude"]\n',
            b'[join]\nstorage_path = "   "\ndevice_name = "Mac B"\nsources = ["claude"]\n',
            b'[join]\nstorage_path = 123\ndevice_name = "Mac B"\nsources = ["claude"]\n',
            (
                b'[join]\nstorage_path = "~/Sync/mind-meld"\n'
                b'fleet_device_id = "bad-id"\ndevice_name = "Mac B"\nsources = ["claude"]\n'
            ),
            (
                b'[join]\nstorage_path = "~/Sync/mind-meld"\n'
                b'fleet_device_id = 42\ndevice_name = "Mac B"\nsources = ["claude"]\n'
            ),
            b'[join]\nstorage_path = "~/Sync/mind-meld"\nsources = ["claude"]\n',
            b'[join]\nstorage_path = "~/Sync/mind-meld"\ndevice_name = ""\nsources = ["claude"]\n',
            b'[join]\nstorage_path = "~/Sync/mind-meld"\ndevice_name = 99\nsources = ["claude"]\n',
            b'[join]\nstorage_path = "~/Sync/mind-meld"\ndevice_name = "Mac B"\n',
            (
                b'[join]\nstorage_path = "~/Sync/mind-meld"\n'
                b'device_name = "Mac B"\nsources = "claude"\n'
            ),
            b'[join]\nstorage_path = "~/Sync/mind-meld"\ndevice_name = "Mac B"\nsources = []\n',
            b'[join]\nstorage_path = "~/Sync/mind-meld"\ndevice_name = "Mac B"\nsources = [""]\n',
            b'[join]\nstorage_path = "~/Sync/mind-meld"\ndevice_name = "Mac B"\nsources = [123]\n',
            (
                b'[join]\nstorage_path = "~/Sync/mind-meld"\n'
                b'device_name = "Mac B"\nsources = ["unknown-src"]\n'
            ),
            (
                b'[join]\nstorage_path = "~/Sync/mind-meld"\n'
                b'device_name = "Mac B"\nsources = ["mm-events"]\n'
            ),
        ],
    )
    def test_invalid_record_raises_config_error_naming_path(self, tmp_path, monkeypatch, raw):
        from mind_meld import config as config_module

        monkeypatch.setattr(config_module, "CONFIG_PATH", tmp_path / "config.toml")
        rec_path = config_module.join_record_path()
        rec_path.write_bytes(raw)
        with pytest.raises(ConfigError) as exc_info:
            config_module.load_join_record()
        assert f"config: {rec_path} is not a valid join record (" in str(exc_info.value)

    def test_unreadable_record_raises_config_error(self, tmp_path, monkeypatch):
        from mind_meld import config as config_module

        monkeypatch.setattr(config_module, "CONFIG_PATH", tmp_path / "config.toml")
        rec_path = config_module.join_record_path()
        rec_path.mkdir()
        with pytest.raises(ConfigError) as exc_info:
            config_module.load_join_record()
        assert f"config: {rec_path} is not a valid join record (" in str(exc_info.value)

    @pytest.mark.parametrize(
        "bad_kwargs",
        [
            {"storage_path": ""},
            {"storage_path": "  "},
            {"fleet_device_id": "not-a-device-id"},
            {"device_name": ""},
            {"device_name": "  "},
            {"sources": ()},
            {"sources": ("",)},
            {"sources": ("unknown-src",)},
            {"sources": ("mm-events",)},
        ],
    )
    def test_save_refuses_invalid_record_before_writing_anything(
        self, tmp_path, monkeypatch, bad_kwargs
    ):
        from mind_meld import config as config_module

        cfg_dir = tmp_path / "uncreated"
        monkeypatch.setattr(config_module, "CONFIG_PATH", cfg_dir / "config.toml")
        base: dict[str, Any] = {
            "storage_path": "~/Sync/mind-meld",
            "fleet_device_id": self.VALID_ID,
            "device_name": "Mac B",
            "sources": ("claude",),
        }
        base.update(bad_kwargs)
        record = config_module.JoinRecord(**base)
        with pytest.raises(ConfigError):
            config_module.save_join_record(record)
        assert not cfg_dir.exists()

    def test_delete_missing_and_existing_record(self, tmp_path, monkeypatch):
        from mind_meld import config as config_module

        monkeypatch.setattr(config_module, "CONFIG_PATH", tmp_path / "config.toml")
        config_module.delete_join_record()
        assert not config_module.join_record_path().exists()

        config_module.save_join_record(
            config_module.JoinRecord(
                storage_path="~/Sync/mind-meld",
                fleet_device_id=None,
                device_name="Mac B",
                sources=("claude",),
            )
        )
        assert config_module.join_record_path().is_file()
        config_module.delete_join_record()
        assert not config_module.join_record_path().exists()

    def test_save_and_delete_refuse_protected_root(
        self, synthetic_account_home, monkeypatch, forbid_fs_mutations
    ):
        from mind_meld import config as config_module
        from mind_meld import fsutil

        root = synthetic_account_home / ".config/mind-meld"
        monkeypatch.setattr(config_module, "CONFIG_PATH", root / "config.toml")
        destination = config_module.join_record_path()
        assert destination == root / "join.toml"
        with pytest.raises(fsutil.PytestRealStateWriteError):
            fsutil.refuse_real_state_write_under_pytest(destination)
        record = config_module.JoinRecord(
            storage_path="~/Sync/mind-meld",
            fleet_device_id=self.VALID_ID,
            device_name="Mac B",
            sources=("claude",),
        )
        calls = forbid_fs_mutations()
        with pytest.raises(fsutil.PytestRealStateWriteError):
            config_module.save_join_record(record)
        with pytest.raises(fsutil.PytestRealStateWriteError):
            config_module.delete_join_record()
        assert calls == []
        assert not root.exists()


class TestCodexMemoryFoldResolutionAndMigration:
    """Track 161A: codex-memory derives from codex and folds in migrate-config."""

    def test_derived_entry_follows_custom_codex_path_and_ignores_stale_entries(self, tmp_path):
        custom_codex = tmp_path / "custom-codex"
        custom_codex.mkdir()
        stale_other = tmp_path / "stale-codex"
        stale_other.mkdir()
        codex_src = get_default_source("codex")
        assert codex_src is not None
        codex_src["path"] = str(custom_codex)

        cfg = {
            "device": {"id": "dev-a", "name": "Mac A"},
            "storage": {"path": str(tmp_path / "store")},
            "sync": {
                "sources": [
                    codex_src,
                    {"name": "codex-memory", "path": str(stale_other), "type": "codex-memory"},
                ],
                "disabled_sources": ["codex-memory"],
            },
        }
        res = resolve_sources(cfg)
        cm_entries = [s for s in res.selected if s["name"] == "codex-memory"]
        assert cm_entries == [
            {"name": "codex-memory", "path": str(custom_codex.resolve()), "type": "codex-memory"}
        ]
        assert any(s["name"] == "codex-memory" for s in res.available)

    def test_no_derived_entry_without_codex_or_when_codex_disabled(self, tmp_path):
        claude_dir = tmp_path / "claude"
        claude_dir.mkdir()
        codex_dir = tmp_path / "codex"
        codex_dir.mkdir()
        codex_src = get_default_source("codex")
        assert codex_src is not None
        codex_src["path"] = str(codex_dir)

        cfg_no_codex = {
            "device": {"id": "dev-a", "name": "Mac A"},
            "storage": {"path": str(tmp_path / "store")},
            "sync": {
                "sources": [
                    {"name": "claude", "path": str(claude_dir), "type": "claude"},
                    {"name": "codex-memory", "path": str(codex_dir), "type": "codex-memory"},
                ],
            },
        }
        assert not any(s["name"] == "codex-memory" for s in resolve_sources(cfg_no_codex).selected)

        cfg_codex_disabled = {
            "device": {"id": "dev-a", "name": "Mac A"},
            "storage": {"path": str(tmp_path / "store")},
            "sync": {
                "sources": [
                    {"name": "claude", "path": str(claude_dir), "type": "claude"},
                    codex_src,
                ],
                "disabled_sources": ["codex"],
            },
        }
        selected_names = [s["name"] for s in resolve_sources(cfg_codex_disabled).selected]
        assert "codex" not in selected_names
        assert "codex-memory" not in selected_names

    def test_saved_join_record_with_legacy_codex_memory_still_loads(self, tmp_path, monkeypatch):
        from mind_meld import config as config_module

        monkeypatch.setattr(config_module, "CONFIG_PATH", tmp_path / "config.toml")
        join_path = config_module.join_record_path()
        join_path.write_text(
            '[join]\nstorage_path = "~/Sync/mind-meld"\ndevice_name = "Mac B"\n'
            'sources = ["claude", "codex", "codex-memory"]\n'
        )
        loaded = config_module.load_join_record()
        assert loaded is not None
        assert loaded.sources == ("claude", "codex", "codex-memory")

    def test_migrate_config_folds_entry_and_disabled_name_preview_and_apply(
        self, tmp_path, monkeypatch, capsys
    ):
        from mind_meld import config as config_module
        from mind_meld import core, sidecar

        cfg_path = tmp_path / "config.toml"
        monkeypatch.setattr(config_module, "CONFIG_PATH", cfg_path)
        monkeypatch.setattr(config_module, "CONFIG_DIR", tmp_path)
        monkeypatch.setattr(config_module, "LOCK_PATH", tmp_path / "mm.lock")
        monkeypatch.setattr(sidecar, "SIDECAR_DIR", tmp_path / "sidecar")

        codex_src = get_default_source("codex")
        assert codex_src is not None
        codex_src["path"] = str(tmp_path / "custom-codex")
        cfg = {
            "device": {"id": "dev-a", "name": "Mac A"},
            "storage": {"path": str(tmp_path / "store")},
            "sync": {
                "sources": [
                    {"name": "claude", "path": str(tmp_path / "claude"), "type": "claude"},
                    codex_src,
                    {
                        "name": "codex-memory",
                        "path": str(tmp_path / "old-codex"),
                        "type": "codex-memory",
                    },
                ],
                "disabled_sources": ["codex-memory", "muse"],
            },
        }
        save_config(cfg, cfg_path)
        before_bytes = cfg_path.read_bytes()

        # Preview lists both removals and writes nothing.
        assert core._migrate_config_core(yes=False, dry_run=True) is False
        preview_out = capsys.readouterr().out
        assert "codex-memory" in preview_out
        assert "[[sync.sources]]" in preview_out
        assert "disabled_sources" in preview_out
        assert cfg_path.read_bytes() == before_bytes

        # Apply removes both while preserving other entries, customizations and disabled names.
        assert core._migrate_config_core(yes=True, dry_run=False) is False
        reloaded = load_config(cfg_path)
        names = [s["name"] for s in reloaded["sync"]["sources"]]
        assert names == ["claude", "codex"]
        assert reloaded["sync"]["sources"][1]["path"] == str(tmp_path / "custom-codex")
        assert reloaded["sync"]["disabled_sources"] == ["muse"]

        # Second run reports already up to date.
        capsys.readouterr()
        assert core._migrate_config_core(yes=True, dry_run=False) is False
        assert "already up to date" in capsys.readouterr().out

    def test_migrate_config_keeps_a_toggle_applied_during_confirmation(self, tmp_path, monkeypatch):
        from mind_meld import config as config_module
        from mind_meld import core

        cfg_path = tmp_path / "config.toml"
        monkeypatch.setattr(config_module, "CONFIG_PATH", cfg_path)
        monkeypatch.setattr(config_module, "CONFIG_DIR", tmp_path)
        monkeypatch.setattr(config_module, "LOCK_PATH", tmp_path / "mm.lock")
        save_config(
            {
                "device": {"id": "dev-a", "name": "Mac A"},
                "storage": {"path": str(tmp_path / "store")},
                "sync": {"disabled_sources": ["codex-memory"]},
            },
            cfg_path,
        )

        def disable_codex_while_prompt_is_open(*args, **kwargs):
            config_module.patch_config_on_disk(
                {"sync": {"disabled_sources": ["codex", "codex-memory"]}}, path=cfg_path
            )
            return True

        monkeypatch.setattr(core, "ask_yes_no", disable_codex_while_prompt_is_open)
        assert core._migrate_config_core(yes=False, dry_run=False) is False
        assert load_config(cfg_path)["sync"]["disabled_sources"] == ["codex"]

    def test_migrate_config_folds_disabled_name_only_and_entry_only_and_combined_retired(
        self, tmp_path, monkeypatch, capsys
    ):
        from mind_meld import config as config_module
        from mind_meld import core, sidecar

        cfg_path = tmp_path / "config.toml"
        monkeypatch.setattr(config_module, "CONFIG_PATH", cfg_path)
        monkeypatch.setattr(config_module, "CONFIG_DIR", tmp_path)
        monkeypatch.setattr(config_module, "LOCK_PATH", tmp_path / "mm.lock")
        monkeypatch.setattr(sidecar, "SIDECAR_DIR", tmp_path / "sidecar")

        # 1. Disabled-name-only on a legacy config (no explicit sources).
        save_config(
            {
                "device": {"id": "dev-a", "name": "Mac A"},
                "storage": {"path": str(tmp_path / "store")},
                "sync": {"disabled_sources": ["codex-memory", "gstack"]},
            },
            cfg_path,
        )
        assert core._migrate_config_core(yes=True, dry_run=False) is False
        reloaded = load_config(cfg_path)
        assert "sources" not in reloaded["sync"]
        assert reloaded["sync"]["disabled_sources"] == ["gstack"]

        # 2. Entry-only fold.
        codex_src = get_default_source("codex")
        assert codex_src is not None
        save_config(
            {
                "device": {"id": "dev-a", "name": "Mac A"},
                "storage": {"path": str(tmp_path / "store")},
                "sync": {
                    "sources": [
                        codex_src,
                        {"name": "codex-memory", "path": "~/.codex", "type": "codex-memory"},
                    ],
                },
            },
            cfg_path,
        )
        assert core._migrate_config_core(yes=True, dry_run=False) is False
        reloaded = load_config(cfg_path)
        assert [s["name"] for s in reloaded["sync"]["sources"]] == ["codex"]

        # 3. Combined retired (opencode) + folded (codex-memory) in one patch.
        save_config(
            {
                "device": {"id": "dev-a", "name": "Mac A"},
                "storage": {"path": str(tmp_path / "store")},
                "sync": {
                    "sources": [
                        codex_src,
                        {"name": "opencode", "path": "~/.config/opencode", "type": "generic"},
                        {"name": "codex-memory", "path": "~/.codex", "type": "codex-memory"},
                    ],
                    "disabled_sources": ["codex-memory"],
                },
            },
            cfg_path,
        )
        assert core._migrate_config_core(yes=True, dry_run=False) is False
        reloaded = load_config(cfg_path)
        assert [s["name"] for s in reloaded["sync"]["sources"]] == ["codex"]
        assert reloaded["sync"]["disabled_sources"] == ["opencode"]


class TestAgyBrainConfigValidation174A:
    @pytest.mark.parametrize(
        "entry",
        [
            {"name": "agy-brain", "path": "~/.gemini/antigravity-cli/brain", "type": "generic"},
            {
                "name": "custom-brain",
                "path": "~/.gemini/antigravity-cli/brain",
                "type": "agy-brain",
            },
            {"name": "agy-brain", "path": "~/.gemini/antigravity-cli/brain", "type": "agy-brain"},
        ],
        ids=["name-only", "type-only", "full"],
    )
    def test_rejects_direct_agy_brain_source_entry(self, entry):
        with pytest.raises(ConfigError) as exc_info:
            _validate(
                {
                    "device": {"id": "dev-a", "name": "Mac A"},
                    "storage": {"path": "/tmp/store"},
                    "sync": {"sources": [entry]},
                }
            )
        msg = str(exc_info.value)
        assert "agy" in msg
        assert "config.toml" in msg


class TestAgyBrainDerivationAndBoundaries174A:
    def test_explicit_agy_derives_agy_brain_without_mutating_config(self, tmp_path, monkeypatch):
        from mind_meld import config as config_mod
        from mind_meld import core

        agy_dir = tmp_path / "agy-config"
        agy_dir.mkdir()
        brain_dir = tmp_path / "agy-brain"
        brain_dir.mkdir()
        monkeypatch.setattr(config_mod, "DEFAULT_AGY_BRAIN_DIR", str(brain_dir))

        agy_src = get_default_source("agy")
        assert agy_src is not None
        agy_src["path"] = str(agy_dir)
        cfg_path = tmp_path / "config.toml"
        save_config(
            {
                "device": {"id": "dev-a", "name": "Mac A"},
                "storage": {"path": str(tmp_path / "store")},
                "sync": {"sources": [agy_src]},
            },
            cfg_path,
        )
        before_bytes = cfg_path.read_bytes()
        loaded = load_config(cfg_path)

        res = resolve_sources(loaded)
        by_name = {s["name"]: s for s in res.selected}
        assert "agy-brain" in by_name
        assert by_name["agy-brain"] == {
            "name": "agy-brain",
            "path": str(brain_dir),
            "type": "agy-brain",
        }
        assert any(s["name"] == "agy-brain" for s in res.available)
        assert cfg_path.read_bytes() == before_bytes
        assert "agy-brain" not in core._config_missing_recommended_excludes(loaded)
        assert get_default_source("agy-brain") is None
        assert "agy-brain" not in OPT_IN_SOURCE_NAMES
        assert all(s["name"] != "agy-brain" for s in DEFAULT_SOURCES)

    def test_disabled_agy_resolves_neither(self, tmp_path, monkeypatch):
        from mind_meld import config as config_mod

        agy_dir = tmp_path / "agy-config"
        agy_dir.mkdir()
        brain_dir = tmp_path / "agy-brain"
        brain_dir.mkdir()
        monkeypatch.setattr(config_mod, "DEFAULT_AGY_BRAIN_DIR", str(brain_dir))

        agy_src = get_default_source("agy")
        assert agy_src is not None
        agy_src["path"] = str(agy_dir)
        cfg = {"sync": {"sources": [agy_src], "disabled_sources": ["agy"]}}
        res = resolve_sources(cfg)
        assert [s["name"] for s in res.selected] == []
        assert [s["name"] for s in res.available] == []

    def test_no_agy_resolves_no_agy_brain(self, tmp_path, monkeypatch):
        from mind_meld import config as config_mod

        brain_dir = tmp_path / "agy-brain"
        brain_dir.mkdir()
        monkeypatch.setattr(config_mod, "DEFAULT_AGY_BRAIN_DIR", str(brain_dir))
        claude_dir = tmp_path / "claude"
        claude_dir.mkdir()

        cfg = {"sync": {"sources": [{"name": "claude", "path": str(claude_dir), "type": "claude"}]}}
        res = resolve_sources(cfg)
        assert "agy-brain" not in [s["name"] for s in res.selected]
        assert "agy-brain" not in [s["name"] for s in res.available]

    def test_missing_brain_is_selected_but_unavailable_strict_and_non_strict(
        self, tmp_path, monkeypatch
    ):
        from mind_meld import config as config_mod

        agy_dir = tmp_path / "agy-config"
        agy_dir.mkdir()
        missing_brain = tmp_path / "missing-brain"
        monkeypatch.setattr(config_mod, "DEFAULT_AGY_BRAIN_DIR", str(missing_brain))

        agy_src = get_default_source("agy")
        assert agy_src is not None
        agy_src["path"] = str(agy_dir)
        cfg = {"sync": {"sources": [agy_src]}}

        for strict in (False, True):
            res = resolve_sources(cfg, strict=strict)
            assert "agy-brain" in [s["name"] for s in res.selected]
            assert "agy-brain" not in [s["name"] for s in res.available]

    def test_legacy_non_explicit_config_resolves_no_agy_brain(self, tmp_path, monkeypatch):
        from mind_meld import config as config_mod

        brain_dir = tmp_path / "agy-brain"
        brain_dir.mkdir()
        monkeypatch.setattr(config_mod, "DEFAULT_AGY_BRAIN_DIR", str(brain_dir))
        monkeypatch.setattr(Path, "home", lambda: tmp_path)
        monkeypatch.setenv("HOME", str(tmp_path))
        (tmp_path / ".claude").mkdir()

        res = resolve_sources({"sync": {}})
        assert "agy-brain" not in [s["name"] for s in res.selected]

    def test_filter_disabled_sources_translates_agy_and_ignores_stale_agy_brain(self):
        from mind_meld import core

        m = {
            "sources": {
                "agy": {"files": {"AGENTS.md": {"sha256": "a" * 64}}},
                "agy-brain": {"files": {"conv-1/spec.md": {"sha256": "b" * 64}}},
                "claude": {"files": {"projects/p/memory/m.md": {"sha256": "c" * 64}}},
            },
            "tombstones": {
                "agy-brain:conv-1/old.md": {"deleted_at": "2026-12-04T00:00:00Z"},
            },
        }
        # Stale agy-brain entry alone does nothing.
        stale = core._filter_disabled_sources(m, ["agy-brain"])
        assert set(stale["sources"]) == {"agy", "agy-brain", "claude"}
        assert "agy-brain:conv-1/old.md" in stale["tombstones"]

        # Disabling agy strips both agy and agy-brain while preserving tombstones.
        disabled = core._filter_disabled_sources(m, ["agy"])
        assert set(disabled["sources"]) == {"claude"}
        assert "agy-brain:conv-1/old.md" in disabled["tombstones"]

    def test_filter_excluded_paths_confines_agy_brain_files_and_tombstones(self):
        from mind_meld import core

        m = {
            "sources": {
                "agy-brain": {
                    "files": {
                        "conv-1/spec-draft.md": {"sha256": "1" * 64},
                        "stray.md": {"sha256": "2" * 64},
                        "conv-1/.system_generated/big.bin": {"sha256": "3" * 64},
                    }
                }
            },
            "tombstones": {
                "agy-brain:conv-1/deleted.md": {"deleted_at": "2026-12-04T00:00:00Z"},
                "agy-brain:stray.md": {"deleted_at": "2026-12-04T00:00:00Z"},
                "agy-brain:conv-1/scratch/tmp.md": {"deleted_at": "2026-12-04T00:00:00Z"},
            },
        }
        filtered = core._filter_excluded_paths(m, {})
        assert set(filtered["sources"]["agy-brain"]["files"]) == {"conv-1/spec-draft.md"}
        assert set(filtered["tombstones"]) == {"agy-brain:conv-1/deleted.md"}

    @pytest.mark.parametrize(
        ("name", "expected"),
        [
            ("codex-memory", "codex"),
            ("agy-brain", "agy"),
            ("agy", "agy"),
            ("claude", "claude"),
            ("custom", "custom"),
        ],
    )
    def test_source_toggle_name(self, name, expected):
        from mind_meld import config as config_mod

        assert config_mod.source_toggle_name(name) == expected
