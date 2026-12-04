"""Configuration management for Mind Meld.

Reads and writes ~/.config/mind-meld/config.toml.
"""

from __future__ import annotations

import copy
import errno
import fnmatch
import os
import stat
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Literal, Sequence

from mind_meld import fsutil, syncthing
from mind_meld.errors import ConfigError, SnapshotError, os_error_cause, snapshot_refusal
from mind_meld.safety import safe_terminal_str

CONFIG_DIR = Path.home() / ".config" / "mind-meld"
CONFIG_PATH = CONFIG_DIR / "config.toml"
LOCK_PATH = CONFIG_DIR / "mind-meld.lock"
GIT_CAPTURE_CACHE_PATH = CONFIG_DIR / "git-capture-cache.json"
SYNCTHING_FOLDER_ID = "mind-meld"
SYNCTHING_FOLDER_LABEL = "Mind Meld"

# Defaults. Paths use tilde-form so they round-trip through TOML readably.
# Expansion happens at use sites (get_sources, walker, storage) — keeping
# this as a literal avoids mutating user config on first-run-after-upgrade.
DEFAULT_MAX_FILE_SIZE = 52_428_800  # 50MB
DEFAULT_ARGON2_MEMORY_KB = 65_536  # 64MB
DEFAULT_CLAUDE_DIR = "~/.claude"
DEFAULT_CODEX_DIR = "~/.codex"
CODEX_MEMORY_COPIES_DIR = "~/.local/share/mind-meld/codex-memory"
DEFAULT_GROK_DIR = "~/.grok"
DEFAULT_MUSE_DIR = "~/.local/share/muse"
DEFAULT_AGY_DIR = "~/.gemini/config"
DEFAULT_AGY_BRAIN_DIR = "~/.gemini/antigravity-cli/brain"
DEFAULT_STORAGE_PATH = "~/Sync/mind-meld"
# Source names that are mm-owned infrastructure (auto-included at init,
# not user-prompted). Per-machine opt-out remains via `mm disable-source`.
MM_INTERNAL_SOURCE_NAMES: frozenset[str] = frozenset({"mm-events"})

RETIRED_SOURCE_NAMES: frozenset[str] = frozenset({"opencode"})

# Only `mm enable-source`, or explicit inclusion at `mm init` or
# `mm reconfigure-sources`, activates these sources.
OPT_IN_SOURCE_NAMES: frozenset[str] = frozenset({"grok", "muse", "agy"})

UsageCaptureReadiness = Literal["ready", "disabled", "unavailable", "no-reader", "unknown"]


def usage_capture_readiness(
    selected: Sequence[dict] | None,
    available: Sequence[dict],
    *,
    reader_consented: bool,
) -> UsageCaptureReadiness:
    """Pure prerequisite verdict; None selection means config could not be read.

    Resolve once at the caller with its own write policy. In read-only resolution
    a missing bootstrapable default root is already available; custom roots are not.
    """
    if selected is None:
        return "unknown"
    if not any(s.get("name") == "mm-events" for s in selected):
        return "disabled"
    if not any(s.get("name") == "mm-events" for s in available):
        return "unavailable"
    return "ready" if reader_consented else "no-reader"


def host_usage_consent_remedy(reader: str, *, enabled: bool) -> str:
    verb = "enable" if enabled else "disable"
    return f"Run mm {verb}-source {reader}."


def usage_capture_remedy(readiness: UsageCaptureReadiness, *, reader: str | None = None) -> str:
    """One prerequisite action shared by capture, status, diag and reader notices."""
    if readiness == "no-reader" and reader is not None:
        return f"{reader} usage reading is not consented. " + host_usage_consent_remedy(
            reader, enabled=True
        )
    return {
        "ready": "Attended mm push refreshes and publishes host usage automatically.",
        "disabled": "Run mm enable-source mm-events to enable usage publication.",
        "unavailable": "Restore access to the configured mm-events folder.",
        "no-reader": (
            "No host reader is consented. Run mm enable-source codex, mm enable-source grok, "
            "mm enable-source muse, or mm enable-source agy."
        ),
        "unknown": "Usage capture readiness is unknown; repair the unreadable config first.",
    }[readiness]


# Per-normalized-path warning suppression for explicit bootstrap/tightening
# attempts. Read-only resolution never calls bootstrap. Strict creation
# errors still raise on every attempt; tests reset this set per case.
_BOOTSTRAP_WARNED_PATHS: set[str] = set()

# Skill directories that gstack-extend RENDERS per host (`setup --host auto`)
# from one shared source. Each host gets a byte-different copy of the same
# logical skill, so one upstream edit becomes N divergences across the fleet
# and mm cannot know the copies are related — `skills/roadmap/SKILL.md`
# historically conflicted under BOTH the codex and opencode sources in the
# same pull (the opencode source was retired in Track 44A). Generated +
# regenerable + already version-controlled upstream = not sync data.
# Only the codex entry consumes this list today; the constant is kept so
# Track 47A inherits the mechanism rather than re-extracting it. Splatted
# into a fresh list at each use site because `get_default_source` hands
# these lists to callers that mutate them.
#
# Detection is by NAME, matching the established `skills/gstack-*` convention,
# PLUS a marker-aware walker skip (Track 47A): `manifest.marker_skip_globs`
# drops any directory containing `.extend-root`. The globs remain as
# belt-and-braces for dirs that lost their marker; a new gstack-extend
# skill no longer needs a new glob here to drop out of sync.
# `gstack-extend-init` and `gstack-extend-upgrade` are already covered by
# `skills/gstack-*`.
_GENERATED_HOST_SKILL_GLOBS: list[str] = [
    "skills/roadmap/*",
    "skills/full-review/*",
    "skills/test-plan/*",
    "skills/pair-review/*",
    "skills/review-apparatus/*",
]

# Generator output measured 2026-10-11 (store-v2 P1 demand), re-measured
# 2026-10-13 on device 889e42c0: about 30% of the gstack set's sealed bytes.
# Exclusion writes no tombstones, so peers keep their copies. Anchor directory
# globs under projects/*/ so a slug named venv or Foo.app stays in scope.
# node_modules is already globally EXCLUDED; avoid *.tar* because fnmatch's *
# crosses /. tools/, fixture(s)/ and review receipts stay in scope; see sync.md
# "Bulk generator output" for the measurement and retained-content rationale.
# Splat into a fresh list, as with _GENERATED_HOST_SKILL_GLOBS above.
_GSTACK_GENERATOR_GLOBS: list[str] = [
    "projects/*/venv/*",
    "projects/*/.venv/*",
    "projects/*/*.app/*",
    "projects/*/.qa-evidence/*",
    "*.zip",
    "*.tar",
    "*.tgz",
    "*.tar.gz",
    "*.tar.xz",
    "*.tar.bz2",
    "*.tar.zst",
    "*.whl",
    "*.so",
    "*.dylib",
    "*.pak",
    "*.dmg",
]

# Allowlist for the gstack source (segment-aware dialect: manifest.
# matches_include_patterns; * never crosses /, ** does). Measured
# 2026-10-21/22 on device 889e42c0: projects/ held 43,323 files / 1.5 GB,
# of which durable cross-machine context was ~1.5%; the rest was per-run
# output (review-prep trees, gate-diff, loop state) whose producers'
# vocabulary is unbounded while the cross-machine readers are a short,
# stable list. Each entry names a reader: checkpoints + checkpoint-
# pointers (/context-restore), ceo-plans/plans/designs/specs (plan and
# design resume), briefs/cards/handoffs/driver-handoff-*.md archives
# (factory handoffs), deploy-reports (land-and-deploy), pair-review's
# deploy.md/report.md/parked-bugs.md (cross-machine resume), and the loose
# ledgers (learnings/decisions search, timeline + context recovery,
# question log/preferences, taste profile, `*-reviews.jsonl` that make
# completed reviews reusable by wtree fingerprint, test plans /ship
# reads, autoplan plan/restore artifacts). analytics/**, retros/** and
# the include_files literals keep non-projects content as before.
# New skill output stays local until an entry is added here.
#
# Track 94A removed the readers that were really machine-local state:
# manager-*.json, *-evidence.jsonl, the live driver-handoff.md, pair-review
# resume copies and stray scripts, and non-document files in the artifact
# directories (docs/invariants/sync.md "Removed 2026-10-29").
_GSTACK_ARTIFACT_DIRS: tuple[str, ...] = (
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
# Document file types the artifact directories admit. Fail-closed: a `.sh`,
# `.cjs`, `.stderr` or `.yaml` there stays local until an entry is added.
# Matching is case-sensitive, so `.PNG` stays local too.
_GSTACK_DOCUMENT_EXTENSIONS: tuple[str, ...] = (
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
_GSTACK_INCLUDE_PATTERNS: list[str] = [
    "retro-context.md",
    "greptile-history.md",
    ".completeness-intro-seen",
    ".telemetry-prompted",
    ".proactive-prompted",
    ".welcome-seen",
    ".codex-desc-healed",
    "retros/**",
    *(
        f"projects/*/{directory}/**/*.{extension}"
        for directory in _GSTACK_ARTIFACT_DIRS
        for extension in _GSTACK_DOCUMENT_EXTENSIONS
    ),
    "projects/*/pair-review/deploy.md",
    "projects/*/pair-review/report.md",
    "projects/*/pair-review/parked-bugs.md",
    "projects/*/learnings.jsonl",
    "projects/*/decisions.jsonl",
    "projects/*/decisions.archive.jsonl",
    "projects/*/timeline.jsonl",
    "projects/*/greptile-history.md",
    "projects/*/land-and-deploy.jsonl",
    "projects/*/land-deploy.jsonl",
    "projects/*/health-history.jsonl",
    "projects/*/canary-history.jsonl",
    "projects/*/distillation-proposals.json",
    "projects/*/.former-slugs",
    "projects/*/reviews.jsonl",
    "projects/*/resources-shown.jsonl",
    "projects/*/*-reviews.jsonl",
    "projects/*/*-autoplan-*.md",
    "projects/*/*-test-plan-*.md",
    "projects/*/*-card.md",
    "projects/*/driver-handoff-*.md",
    # Owner decision 2026-10-29 (Track 94A): these keep syncing. Upstream
    # gstack keeps them machine-local (bin/gstack-artifacts-init allowlist).
    # Hazard: analytics/skill-usage.jsonl set-union merges across Macs, while
    # gstack-telemetry-sync's per-Mac cursor analytics/.last-sync-line counts
    # lines of that file (excluded per Mac below). Peer lines merged into the
    # file shift what the cursor points at, so telemetry can re-send or skip
    # lines.
    "analytics/**",
    "projects/*/question-log.jsonl",
    "projects/*/question-events.jsonl",
    "projects/*/question-preferences.json",
    "projects/*/taste-profile.json",
]

# Frozen literal copy of the allowlist v1.11.6 shipped (commit 5dc484b), the
# only version before Track 94A narrowed it. Do not edit it: it is data, the
# list a config written by that release pins.
_GSTACK_INCLUDE_PATTERNS_1_11_6: tuple[str, ...] = (
    "analytics/**",
    "retros/**",
    "retro-context.md",
    "greptile-history.md",
    ".completeness-intro-seen",
    ".telemetry-prompted",
    ".proactive-prompted",
    ".welcome-seen",
    ".codex-desc-healed",
    "projects/*/checkpoints/**",
    "projects/*/checkpoint-pointers/**",
    "projects/*/ceo-plans/**",
    "projects/*/plans/**",
    "projects/*/designs/**",
    "projects/*/specs/**",
    "projects/*/briefs/**",
    "projects/*/cards/**",
    "projects/*/handoffs/**",
    "projects/*/deploy-reports/**",
    "projects/*/pair-review/*",
    "projects/*/learnings.jsonl",
    "projects/*/decisions.jsonl",
    "projects/*/decisions.archive.jsonl",
    "projects/*/timeline.jsonl",
    "projects/*/question-log.jsonl",
    "projects/*/question-events.jsonl",
    "projects/*/question-preferences.json",
    "projects/*/taste-profile.json",
    "projects/*/greptile-history.md",
    "projects/*/land-and-deploy.jsonl",
    "projects/*/land-deploy.jsonl",
    "projects/*/health-history.jsonl",
    "projects/*/canary-history.jsonl",
    "projects/*/distillation-proposals.json",
    "projects/*/.former-slugs",
    "projects/*/reviews.jsonl",
    "projects/*/resources-shown.jsonl",
    "projects/*/*-reviews.jsonl",
    "projects/*/*-evidence.jsonl",
    "projects/*/*-autoplan-*.md",
    "projects/*/*-test-plan-*.md",
    "projects/*/*-card.md",
    "projects/*/driver-handoff*.md",
    "projects/*/manager-*.json",
)

# Previous default `include_patterns` lists per source, each compared as a
# set. `core._compute_recommended_includes_diff` offers the current default
# to a config that still pins exactly one of them; any other present list
# (edited, extended or empty) stays the owner's choice. Named like
# RETIRED_SOURCE_NAMES.
RETIRED_DEFAULT_INCLUDE_PATTERNS: dict[str, tuple[frozenset[str], ...]] = {
    "gstack": (frozenset(_GSTACK_INCLUDE_PATTERNS_1_11_6),),
}

# Previous default `include_dirs` lists per source, each compared as a set.
# `core._migrate_config_core` replaces a list only when the include migration
# fires for that source and its `include_dirs` equals one of these; any other
# list stays the owner's choice.
RETIRED_DEFAULT_INCLUDE_DIRS: dict[str, tuple[frozenset[str], ...]] = {
    "gstack-extend": (frozenset({"projects"}),),
}

_GSTACK_EXTEND_INCLUDE_PATTERNS: list[str] = [
    "projects/**",
    "analytics/stage-runs/*.jsonl",
]

DEFAULT_SOURCES: list[dict[str, Any]] = [
    {"name": "claude", "path": DEFAULT_CLAUDE_DIR, "type": "claude"},
    {
        # mm-owned synced source for the per-device event log used by Group 8's
        # retro-fleet skill. Explicit writers create the default root;
        # source resolution and inspection leave it absent on a fresh Mac.
        # Per-device daily JSONL files land at events/<device>-<YYYY-MM-DD>.jsonl
        # under this base path. Subdir nesting plays cleanly with
        # walk_generic_source (avoids the include_dirs: ["."] pathlib quirk).
        "name": "mm-events",
        "path": "~/.local/share/mind-meld",
        "type": "generic",
        "include_dirs": ["events"],
        "exclude_patterns": [],
    },
    {
        "name": "gstack",
        "path": "~/.gstack",
        "type": "generic",
        "include_dirs": ["projects", "analytics", "retros"],
        # Allowlist inside those dirs: only context with a named
        # cross-machine reader syncs. See _GSTACK_INCLUDE_PATTERNS above
        # for the measurement and per-entry readers. Existing explicit
        # configs opt in via mm migrate-config.
        "include_patterns": [*_GSTACK_INCLUDE_PATTERNS],
        # Curated to two categories: cross-machine memory content
        # (retro-context.md, greptile-history.md) and onboarding markers
        # (the dotfiles). Bare top-level files only — directories go in
        # include_dirs above. Adding here widens the default sync surface for
        # all new mm installs; existing configs with explicit [[sync.sources]]
        # need to opt in manually.
        "include_files": [
            "retro-context.md",
            "greptile-history.md",
            ".completeness-intro-seen",
            ".telemetry-prompted",
            ".proactive-prompted",
            ".welcome-seen",
            ".codex-desc-healed",
        ],
        # Per-machine artifacts that gstack recomputes on each device. Syncing
        # them produces a churning conflict file every pull (2026-04-24 first-pull regression).
        # repo-mode.json: 7-day TTL solo-vs-collaborative cache, recomputed
        # locally. land-deploy-confirmed: deploy-config-hash markers, computed
        # per-machine. config.yaml: holds gstack version-check tracking
        # (last successful version per machine); syncing it actively breaks
        # the version mechanism on whichever machine pulls last (v0.9.3).
        # analytics/.last-sync-*: per-machine cursor files (line + time) that
        # track each device's progress through gstack's local analytics
        # jsonls. Definitionally per-machine — syncing them produces a
        # conflict file on every pull from any peer (v0.11.13).
        # projects/*/decisions.active.json: gstack's bounded ACTIVE-decision
        # snapshot, derived from projects/*/decisions.jsonl — which mm
        # already merges cleanly. Serialized by `JSON.stringify(active)` as
        # ONE minified line, so line-based lcs_merge sees a single wholly-
        # divergent line and every collision becomes a total conflict: the
        # single highest-frequency conflict file on the fleet (18 of 88
        # recorded conflicts, plus 66 mtime-skips). Safe to drop because
        # `gstack-decision-search` self-heals via `rebuildSnapshot()` when
        # the snapshot is missing or empty. Do NOT "fix" this with a
        # union-by-id JSON merge instead: `computeActive()` deliberately
        # OMITS superseded decisions, so a union would resurrect them.
        # projects/*/brain-cache/*: gbrain's per-machine cache, `_meta.json`
        # included. Definitionally derived (7 conflicts + 40 mtime-skips).
        # Excluding at the per-source glob level keeps the global EXCLUDED
        # list focused on universal junk (.git, *.tmp, etc.).
        # projects/*/pair-review/session.yaml: live per-machine state
        # machine, definitionally unshareable. The prose artifacts
        # (deploy.md, report.md, parked-bugs.md) STAY — pair-review
        # advertises cross-machine resume as a feature.
        "exclude_patterns": [
            "config.yaml",
            "projects/*/repo-mode.json",
            "projects/*/land-deploy-confirmed",
            "analytics/.last-sync-*",
            "projects/*/decisions.active.json",
            "projects/*/brain-cache/*",
            "projects/*/pair-review/session.yaml",
            *_GSTACK_GENERATOR_GLOBS,
        ],
    },
    {
        # Sibling of the gstack source for gstack-extend's persistent state.
        # `projects/` is the per-project state slot (mirrors gstack's
        # `~/.gstack/projects/<slug>/` shape). `analytics/stage-runs/*.jsonl`
        # is gstack-extend's per-host run history (one file per machine,
        # named by `host_id` or the short nodename, created 0600 by
        # gstack-extend v0.71.0+), read by gstack-extend's own reader, which
        # joins the historical `analytics/stage-runs.jsonl` and the sorted
        # `stage-runs/*.jsonl`; the historical file stays local because every
        # machine has its own file at that same name (docs/invariants/sync.md
        # "gstack-extend run history (Track 113A)"). Per-machine root
        # bookkeeping (`config`, `just-upgraded-from`, `update-snoozed`,
        # `projects.json`) and the rest of `analytics/` (`skill-usage.jsonl`,
        # `workflow-metrics/`) stay local.
        "name": "gstack-extend",
        "path": "~/.gstack-extend",
        "type": "generic",
        "include_dirs": ["projects", "analytics/stage-runs"],
        "include_patterns": [*_GSTACK_EXTEND_INCLUDE_PATTERNS],
        "include_files": [],
        "exclude_patterns": [],
    },
    {
        # Codex config.toml can embed MCP/provider environment variables, so
        # syncing it wholesale would leak credentials. Sync only instructions,
        # reusable skills, and locally-installed plugins by default.
        "name": "codex",
        "path": DEFAULT_CODEX_DIR,
        "type": "generic",
        "include_dirs": ["skills", "plugins"],
        "include_files": ["AGENTS.md"],
        # Generated host links are per-machine routing, not portable skill
        # content. Keep user-authored skills in scope; the walker also rejects
        # every symlink as defense in depth for explicit legacy configs.
        # skills/.system/*: Codex's OWN bundled system skills (imagegen,
        # plugin-creator, skill-creator, skill-installer, ...), reinstalled by
        # Codex itself and version-stamped in `.codex-system-skills.marker`.
        # Two Macs on different Codex builds diverge by construction: this
        # produced 17 conflicts in a single pull, every one of them a file
        # neither machine authored. Codex-specific — OpenCode has no
        # `skills/.system`, so the glob is NOT mirrored onto that entry.
        # skills/gstack-* matches the flat skills/gstack-<name>/SKILL.md
        # directories, while skills/gstack/* matches the skills/gstack/ runtime
        # root that gstack's setup writes under ~/.codex/skills/gstack
        # (SKILL.md, .source-path with the local checkout path under the user's
        # home directory, and nested skills/gstack/<skill>/SKILL.md renders;
        # fnmatch requires the '-' in skills/gstack-*, so skills/gstack/...
        # slipped past; Track 127A). claude, grok and muse already miss
        # skills/gstack/ (symlinked repo directory vs hardcoded allowlists),
        # and gstack's setup writes Antigravity's runtime root under
        # ~/.gemini/antigravity-cli/skills/gstack (AGY_SKILLS), outside mm's
        # agy source at ~/.gemini/config.
        "exclude_patterns": [
            "skills/gstack-*",
            "skills/gstack/*",
            "skills/log-work/*",
            "skills/retro-fleet/*",
            "skills/.system/*",
            # Host-managed plugin trees: Codex installs and removes version
            # folders itself. A removal would otherwise read as a deletion and
            # delete the same files on a peer (Track 91A).
            "plugins/cache/*",
            "plugins/.remote-plugin-install-staging/*",
            *_GENERATED_HOST_SKILL_GLOBS,
        ],
    },
    {
        # Same Claude-shaped entry: name/path/type only. The walker
        # hardcodes skills/, commands/, and rules/ — not user-editable
        # include_dirs — so a config edit cannot widen the walk onto
        # sessions/, memory-v2/, config.toml, auth.json, or plugins/.
        # See manifest.GROK_SYNCED_SUBDIRS.
        "name": "grok",
        "path": DEFAULT_GROK_DIR,
        "type": "grok",
    },
    {
        # Same Claude-shaped entry: name/path/type only. The walker
        # hardcodes memory/ — not user-editable include_dirs — so a
        # config edit cannot widen the walk onto sessions/ or the
        # session index. See manifest.MUSE_SYNCED_SUBDIRS.
        "name": "muse",
        "path": DEFAULT_MUSE_DIR,
        "type": "muse",
    },
    {
        "name": "agy",
        "path": DEFAULT_AGY_DIR,
        "type": "generic",
        "include_dirs": ["skills", "rules"],
        "include_files": ["AGENTS.md", "GEMINI.md"],
        "exclude_patterns": [
            "skills/gstack-*",
            "skills/log-work/*",
            "skills/retro-fleet/*",
            *_GENERATED_HOST_SKILL_GLOBS,
        ],
    },
]


def get_default_source(name: str) -> dict[str, Any] | None:
    """Return a deep copy of the DEFAULT_SOURCES entry matching name.

    Callers mutate the returned dict (inserting it into a user config),
    so deep-copy protects DEFAULT_SOURCES from aliasing pollution.
    Returns None if no default exists for this name.
    """
    for src in DEFAULT_SOURCES:
        if src["name"] == name:
            return copy.deepcopy(src)
    return None


REQUIRED_FIELDS = {
    "device": ["id", "name"],
    "storage": ["path"],
}


def load_config(path: Path | None = None) -> dict[str, Any]:
    """Load and validate config.toml."""
    config_path = path or CONFIG_PATH
    if not config_path.exists():
        raise ConfigError(f"init: config not found at {config_path} — run 'mm init' first.")
    try:
        with open(config_path, "rb") as f:
            config = tomllib.load(f)
    except Exception as e:
        raise ConfigError(f"config: failed to parse {config_path} — {e}") from e

    # Normalize any non-ConfigError exceptions from validate/apply_defaults
    # (e.g. .resolve() RuntimeError on cyclic symlinks) into ConfigError so
    # autopull/autopush surface them via the typed-error branch instead of
    # falling through to the silent generic-Exception branch.
    try:
        _validate(config)
        _apply_defaults(config)
    except ConfigError:
        raise
    except Exception as e:
        raise ConfigError(f"config: failed to load {config_path} — {e}") from e
    return config


DEFAULT_HOST_USAGE_AUTOPUSH_BUDGET_MS = 1000
DEFAULT_HOST_USAGE_INTERACTIVE_BUDGET_MS = 3000
HOST_USAGE_AUTOPUSH_BUDGET_MIN_MS = 100
HOST_USAGE_INTERACTIVE_BUDGET_MIN_MS = 250
HOST_USAGE_BUDGET_MAX_MS = 5000
DEFAULT_CAPTURE_BUDGET_MS = 5000
CAPTURE_BUDGET_MIN_MS = 250
CAPTURE_BUDGET_MAX_MS = 60000
DEFAULT_ATTENDED_CAPTURE_CAP_MS = 30000
ATTENDED_CAPTURE_CAP_MAX_MS = 60000
DEFAULT_PULL_SYNCTHING_WAIT_MS = 15000
PULL_SYNCTHING_WAIT_MAX_MS = 60000


def _validate(config: dict[str, Any]) -> None:
    """Check required fields exist."""
    for section, fields in REQUIRED_FIELDS.items():
        if section not in config:
            raise ConfigError(f"config: missing [{section}] section.")
        for field in fields:
            if field not in config[section]:
                raise ConfigError(f"config: missing {section}.{field}.")

    # Eager source validation: surface malformed sync.sources at load time
    # instead of mid-sync. Runs before _apply_defaults, so we only check
    # structure — path expansion happens in get_sources.
    sync = config.get("sync")
    if isinstance(sync, dict):
        if "sources" in sync:
            _validate_sources(sync["sources"])
        if "disabled_sources" in sync:
            _validate_disabled_sources(sync["disabled_sources"])
        if "codex_memory_exclude_patterns" in sync:
            _validate_str_list(
                sync["codex_memory_exclude_patterns"], "sync.codex_memory_exclude_patterns"
            )
        if "pull_syncthing_wait_ms" in sync:
            value = sync["pull_syncthing_wait_ms"]
            if type(value) is not int or not (0 <= value <= PULL_SYNCTHING_WAIT_MAX_MS):
                raise ConfigError(
                    f"config: sync.pull_syncthing_wait_ms must be an integer between 0 and "
                    f"{PULL_SYNCTHING_WAIT_MAX_MS}, got {value}. "
                    f"Fix [sync] pull_syncthing_wait_ms in ~/.config/mind-meld/config.toml."
                )

    retro = config.get("retro")
    if isinstance(retro, dict):
        for key, minimum in (
            ("host_usage_autopush_budget_ms", HOST_USAGE_AUTOPUSH_BUDGET_MIN_MS),
            ("host_usage_interactive_budget_ms", HOST_USAGE_INTERACTIVE_BUDGET_MIN_MS),
        ):
            if key in retro:
                value = retro[key]
                if type(value) is not int or not minimum <= value <= HOST_USAGE_BUDGET_MAX_MS:
                    raise ConfigError(
                        f"config: retro.{key} must be an integer between {minimum} and "
                        f"{HOST_USAGE_BUDGET_MAX_MS}, got {value}."
                    )
        if "capture_budget_ms" in retro:
            value = retro["capture_budget_ms"]
            if type(value) is not int or not (
                CAPTURE_BUDGET_MIN_MS <= value <= CAPTURE_BUDGET_MAX_MS
            ):
                raise ConfigError(
                    f"config: retro.capture_budget_ms must be an integer between "
                    f"{CAPTURE_BUDGET_MIN_MS} and {CAPTURE_BUDGET_MAX_MS}, got {value}. "
                    f"Fix [retro] capture_budget_ms in ~/.config/mind-meld/config.toml."
                )
        if "attended_capture_cap_ms" in retro:
            value = retro["attended_capture_cap_ms"]
            min_cap = retro.get("capture_budget_ms", DEFAULT_CAPTURE_BUDGET_MS)
            if type(value) is not int or not (min_cap <= value <= ATTENDED_CAPTURE_CAP_MAX_MS):
                raise ConfigError(
                    f"config: retro.attended_capture_cap_ms must be an integer between "
                    f"{min_cap} and {ATTENDED_CAPTURE_CAP_MAX_MS}, got {value}. "
                    f"Fix [retro] attended_capture_cap_ms in ~/.config/mind-meld/config.toml."
                )
        # capture_budget_ms takes precedence as the attended ceiling, and the
        # legacy rule still applies when the legacy key is set explicitly: a
        # user who pinned the attended sweep does not get a larger unattended
        # one. When host_usage_autopush_budget_ms is unset, resolve_host_read_budget
        # clamps the default to the active attended ceiling so configs that set
        # capture_budget_ms or host_usage_interactive_budget_ms in 250..999
        # remain valid. Autopush otherwise keeps its fixed share (Track 85A d1).
        ceilings: list[tuple[int, str]] = []
        if "capture_budget_ms" in retro:
            ceilings.append((retro["capture_budget_ms"], "capture_budget_ms"))
        if "host_usage_interactive_budget_ms" in retro or not ceilings:
            ceilings.append(
                (
                    retro.get(
                        "host_usage_interactive_budget_ms",
                        DEFAULT_HOST_USAGE_INTERACTIVE_BUDGET_MS,
                    ),
                    "host_usage_interactive_budget_ms",
                )
            )
        interactive, interactive_key = min(ceilings)
        if "host_usage_autopush_budget_ms" in retro:
            autopush = retro["host_usage_autopush_budget_ms"]
            if autopush > interactive:
                raise ConfigError(
                    f"config: retro.host_usage_autopush_budget_ms ({autopush}) must not exceed "
                    f"retro.{interactive_key} ({interactive})."
                )
        elif "capture_budget_ms" not in retro and "host_usage_interactive_budget_ms" not in retro:
            assert DEFAULT_HOST_USAGE_AUTOPUSH_BUDGET_MS <= interactive
        if "repo_roots" in retro:
            _validate_repo_roots(retro["repo_roots"])

    if "skills" in config:
        _validate_skills(config["skills"])


def _apply_defaults(config: dict[str, Any]) -> None:
    """Fill in optional fields with defaults."""
    sync = config.setdefault("sync", {})
    sync.setdefault("max_file_size", DEFAULT_MAX_FILE_SIZE)
    sync.setdefault("pull_syncthing_wait_ms", DEFAULT_PULL_SYNCTHING_WAIT_MS)

    crypto = config.setdefault("crypto", {})
    crypto.setdefault("argon2_memory_kb", DEFAULT_ARGON2_MEMORY_KB)

    # Auto-upgrade nudge (v0.9.4): on by default. Lenient validation —
    # unknown keys under [upgrade] are silently ignored (so a typo like
    # `auto_chec = false` never crashes a hook). Only the specific keys
    # we recognize are read by `mind_meld.upgrade`.
    upgrade = config.setdefault("upgrade", {})
    if "auto_check" not in upgrade or not isinstance(upgrade.get("auto_check"), bool):
        upgrade["auto_check"] = True
    # Self-update (v1.3.0): on by default, and it only acts on what
    # `auto_check` finds. Same no-crash leniency, opposite fallback: this key
    # lets mm run pipx, so a value that is not a boolean (`"false"`, `0`)
    # reads as off rather than on.
    if "auto_install" not in upgrade:
        upgrade["auto_install"] = True
    elif not isinstance(upgrade["auto_install"], bool):
        upgrade["auto_install"] = False

    # Local qmd memory index (Track 159A): off by default, per-machine. Same
    # no-crash leniency as [upgrade].auto_install — this table lets mm run an
    # external process, so a non-dict table or non-bool value reads as off.
    raw_memory_index = config.get("memory_index")
    memory_index: dict[str, Any] = raw_memory_index if isinstance(raw_memory_index, dict) else {}
    if not isinstance(raw_memory_index, dict):
        config["memory_index"] = memory_index
    if not isinstance(memory_index.get("enabled"), bool):
        memory_index["enabled"] = False
    if not isinstance(memory_index.get("embeddings"), bool):
        memory_index["embeddings"] = False

    # Canonicalize paths: expanduser + resolve matches the walker / storage pattern.
    # claude_dir is only present in legacy configs; guard the expansion accordingly.
    config["storage"]["path"] = str(Path(config["storage"]["path"]).expanduser().resolve())
    if "claude_dir" in sync:
        sync["claude_dir"] = str(Path(sync["claude_dir"]).expanduser().resolve())


def _validate_sources(sources: Any) -> None:
    """Check sync.sources is a list of dicts with required fields and unique names."""
    if not isinstance(sources, list):
        raise ConfigError(f"config: sync.sources must be a list, got {type(sources).__name__}.")
    seen_names: set[str] = set()
    for i, src in enumerate(sources):
        if not isinstance(src, dict):
            raise ConfigError(f"config: source #{i} must be a table, got {type(src).__name__}.")
        name = src.get("name")
        if isinstance(name, str) and name in RETIRED_SOURCE_NAMES:
            continue
        for field in ("name", "path", "type"):
            if field not in src:
                raise ConfigError(f"config: source #{i} missing required field '{field}'.")
            if not isinstance(src[field], str):
                raise ConfigError(
                    f"config: source #{i} field '{field}' must be a string, "
                    f"got {type(src[field]).__name__}."
                )
        name = src["name"]
        if src["type"] == "grok" and name != "grok":
            raise ConfigError(
                f"config: [[sync.sources]] entry '{name}' field 'type': "
                "type 'grok' is reserved for source name 'grok' so only its "
                "hardcoded allowlist (skills/, commands/, rules/, and memory-v2/ "
                "topics) is walked. "
                "Change type to 'generic' or rename the entry to 'grok' in config.toml, "
                "then re-run 'mm status'."
            )
        if name == "grok":
            if src["type"] != "grok":
                raise ConfigError(
                    "config: [[sync.sources]] entry 'grok' field 'type': "
                    "source 'grok' must use type 'grok' so only its "
                    "hardcoded allowlist (skills/, commands/, rules/, and memory-v2/ "
                    "topics) is walked. "
                    "Set type = 'grok' on the 'grok' [[sync.sources]] entry in config.toml, "
                    "then re-run 'mm status'."
                )
            if "include_dirs" in src or "include_files" in src:
                bad_field = "include_dirs" if "include_dirs" in src else "include_files"
                raise ConfigError(
                    f"config: [[sync.sources]] entry 'grok' field '{bad_field}': "
                    "source 'grok' does not support include_dirs or include_files; "
                    "it syncs skills/, commands/, rules/, and memory-v2/ "
                    "topics only. "
                    "Remove include_dirs and include_files from the 'grok' [[sync.sources]] "
                    "entry in config.toml, then re-run 'mm status'."
                )
        if src["type"] == "muse" and name != "muse":
            raise ConfigError(
                "config: type 'muse' is reserved for source name 'muse' so only its "
                "hardcoded memory allowlist is walked."
            )
        if name == "muse":
            if src["type"] != "muse":
                raise ConfigError(
                    "config: source 'muse' must use type 'muse' so only its "
                    "hardcoded memory allowlist is walked."
                )
            if "include_dirs" in src or "include_files" in src:
                raise ConfigError(
                    "config: source 'muse' does not support include_dirs or include_files; "
                    "it syncs memory/ only."
                )
        if src["type"] == "codex-memory" and name != "codex-memory":
            raise ConfigError(
                "config: type 'codex-memory' is reserved for source name 'codex-memory' so only "
                "its hardcoded memory allowlist is walked."
            )
        if name == "codex-memory":
            if src["type"] != "codex-memory":
                raise ConfigError(
                    "config: source 'codex-memory' must use type 'codex-memory' so only its "
                    "hardcoded memory allowlist is walked."
                )
            if "include_dirs" in src or "include_files" in src:
                raise ConfigError(
                    "config: source 'codex-memory' does not support include_dirs or "
                    "include_files; it syncs Codex memory files only."
                )
        if name == "agy-brain" or src["type"] == "agy-brain":
            raise ConfigError(
                f"config: [[sync.sources]] entry '{name}': "
                "Antigravity conversation documents ('agy-brain') follow the 'agy' source "
                "automatically and cannot be configured directly. "
                "Remove this [[sync.sources]] entry from config.toml, then re-run 'mm status'."
            )
        if name in seen_names:
            raise ConfigError(f"config: duplicate source name '{name}'.")
        seen_names.add(name)
        if "exclude_patterns" in src:
            _validate_exclude_patterns(src["exclude_patterns"], name)
        if "include_patterns" in src:
            if src["type"] != "generic":
                raise ConfigError(
                    f"config: source '{name}' (type '{src['type']}') does not support "
                    "include_patterns; only type 'generic' sources use an allowlist."
                )
            _validate_pattern_list(src["include_patterns"], name, "include_patterns")


def _validate_str_list(value: Any, label: str) -> None:
    """Check ``value`` is a list[str]. Shared by disabled_sources and skills.agents."""
    if not isinstance(value, list):
        raise ConfigError(f"config: {label} must be a list, got {type(value).__name__}.")
    for j, item in enumerate(value):
        if not isinstance(item, str):
            raise ConfigError(f"config: {label}[{j}] must be a string, got {type(item).__name__}.")


def _validate_repo_roots(value: Any) -> None:
    """Check ``retro.repo_roots`` is a list of non-empty absolute-or-tilde paths.

    A bare string iterates characters, each becoming a 1-char Path. An empty
    string resolves to the process CWD, which under the autopush hook is the
    user's project — a silent, plausible-looking wrong root. Relative paths
    have the same CWD dependence. Tilde paths are accepted: they expand to
    absolute at discovery time and are not CWD-relative.
    """
    _validate_str_list(value, "retro.repo_roots")
    for j, item in enumerate(value):
        if not item:
            raise ConfigError(
                f"config: retro.repo_roots[{j}] must be a non-empty path, got {item!r}."
            )
        expanded = Path(item).expanduser()
        if not expanded.is_absolute():
            raise ConfigError(
                f"config: retro.repo_roots[{j}] must be an absolute path "
                f"(or start with ~), got {item!r}."
            )


def _validate_disabled_sources(names: Any) -> None:
    """Check sync.disabled_sources is a list[str].

    Per-machine off-switch field (v0.10.0). Names need not match any
    currently-configured source — `--force` disable accepts unknown
    names for forward-compat (pre-disabling a not-yet-shipped source).
    Validation here is purely structural: shape errors at load time
    instead of crashing mid-sync on iteration.
    """
    _validate_str_list(names, "sync.disabled_sources")


def _validate_skills(skills: Any) -> None:
    """Check the optional [skills] table.

    ``maintain_links`` is a strict bool — a string ``"false"`` is truthy in
    Python, and a lenient read would silently ignore a user's decline.
    ``agents`` is an exhaustive allowlist when present; an empty list is
    rejected because ``maintain_links = false`` is the one way to say "none".
    Unknown agent names are accepted and inert (same forward-compat allowance
    as ``disabled_sources``).
    """
    if not isinstance(skills, dict):
        raise ConfigError(f"config: [skills] must be a table, got {type(skills).__name__}.")
    if "maintain_links" in skills and not isinstance(skills["maintain_links"], bool):
        raise ConfigError(
            "config: skills.maintain_links must be a boolean, "
            f"got {type(skills['maintain_links']).__name__}."
        )
    if "agents" in skills:
        _validate_str_list(skills["agents"], "skills.agents")
        if not skills["agents"]:
            raise ConfigError(
                "config: skills.agents must not be empty; "
                "use maintain_links = false to turn skill-link maintenance off."
            )


def _validate_pattern_list(patterns: Any, source_name: str, field: str) -> None:
    """Check a per-source pattern field is a list[str].

    Both pattern dialects accept any string (no syntax errors), so we only
    enforce the structural shape. This guards the malformed-schema branch
    (e.g. user wrote a single string instead of a list) at load time so
    push/pull don't crash mid-walk with a TypeError on iteration.
    """
    if not isinstance(patterns, list):
        raise ConfigError(
            f"config: source '{source_name}' {field} must be a list, got {type(patterns).__name__}."
        )
    for j, pat in enumerate(patterns):
        if not isinstance(pat, str):
            raise ConfigError(
                f"config: source '{source_name}' {field}[{j}] must be "
                f"a string, got {type(pat).__name__}."
            )


def _validate_exclude_patterns(patterns: Any, source_name: str) -> None:
    """Check exclude_patterns is a list[str] of compilable fnmatch globs."""
    _validate_pattern_list(patterns, source_name, "exclude_patterns")


def grok_customization_dirs_exist(root: Path) -> bool:
    """True if at least one hardcoded Grok customization dir exists under ``root``.

    Drives the ``detected`` label and ``mm init`` default (yes when detected,
    no otherwise; ``mm reconfigure-sources`` defaults to the source's current
    setting, or to detected on a legacy config without explicit sources).
    Background resolution still requires explicit consent in ``config.toml`` or
    ``mm enable-source grok``.
    """
    from mind_meld.manifest import GROK_SYNCED_SUBDIRS

    for name in GROK_SYNCED_SUBDIRS:
        try:
            st = (root / name).lstat()
        except OSError:
            continue
        if stat.S_ISDIR(st.st_mode) and not stat.S_ISLNK(st.st_mode):
            return True
    return False


def muse_memory_dir_exists(root: Path) -> bool:
    """True if Muse's real ``memory/`` dir under ``root`` holds a syncable file.

    Muse creates an empty ``memory/`` directory on first run, so detection
    requires ``memory/`` to be a real directory (not a symlink) containing at
    least one regular file (not a symlink) whose basename does not match
    ``MUSE_EXCLUDE_PATTERNS``. Drives the ``detected`` label and ``mm init``
    default; background resolution still requires explicit consent in
    ``config.toml`` or ``mm enable-source muse``.
    """
    from mind_meld.manifest import MUSE_EXCLUDE_PATTERNS, MUSE_SYNCED_SUBDIRS

    try:
        stack = [root / name for name in MUSE_SYNCED_SUBDIRS if (root / name).is_dir()]
        while stack:
            directory = stack.pop()
            if directory.is_symlink():
                continue
            with os.scandir(directory) as entries:
                for entry in entries:
                    if entry.is_dir(follow_symlinks=False):
                        stack.append(Path(entry.path))
                    elif entry.is_file(follow_symlinks=False) and not any(
                        fnmatch.fnmatch(entry.name, pattern) for pattern in MUSE_EXCLUDE_PATTERNS
                    ):
                        return True
    except OSError:
        return False
    return False


def grok_usage_consented(config: dict[str, Any]) -> bool:
    """Return True when Grok Build usage capture is consented on this device.

    Pure config read (no filesystem probes):
    - False when ``"grok"`` is in ``sync.disabled_sources``.
    - True when explicit ``sync.sources`` holds an entry named ``"grok"``.
    - Otherwise True only when ``[retro].grok_host_usage is True``.
    """
    sync = config.get("sync")
    if isinstance(sync, dict):
        disabled = sync.get("disabled_sources")
        if isinstance(disabled, list) and "grok" in disabled:
            return False
        sources = sync.get("sources")
        if isinstance(sources, list) and any(
            isinstance(src, dict) and src.get("name") == "grok" for src in sources
        ):
            return True
    retro = config.get("retro")
    return isinstance(retro, dict) and retro.get("grok_host_usage") is True


def memory_index_enabled(config: dict[str, Any] | None) -> bool:
    """Return True when the local qmd memory index is enabled on this device."""
    if not isinstance(config, dict):
        return False
    table = config.get("memory_index")
    return isinstance(table, dict) and table.get("enabled") is True


def memory_index_embeddings(config: dict[str, Any] | None) -> bool:
    """Return True when background qmd embeddings are enabled on this device."""
    if not isinstance(config, dict):
        return False
    table = config.get("memory_index")
    return isinstance(table, dict) and table.get("embeddings") is True


def _resolve_source_path(value: str, *, label: str) -> str:
    """Resolve one configured source path or raise a typed config error."""
    path = Path(value).expanduser()
    try:
        resolved = path.resolve()
        # ``resolve(strict=False)`` intentionally preserves an absent source so
        # get_sources can later omit it.  On newer Python versions, though, a
        # symlink loop can also resolve lexically instead of raising.  A
        # follow-symlink stat distinguishes the two: FileNotFoundError remains
        # the supported absent-source case; ELOOP and other traversal failures
        # are invalid explicit config.
        path.stat()
    except FileNotFoundError:
        return str(resolved)
    except (OSError, RuntimeError) as e:
        raise ConfigError(f"config: failed to resolve {label} path {value!r} — {e}") from e
    return str(resolved)


@dataclass(frozen=True)
class SourceResolution:
    """Configured selection versus currently walkable sources.

    ``selected`` is the intended set after disabled-source filtering and
    before availability. ``available`` is the walkable subset, including
    empty would-create roots when bootstrap is disabled. ``would_create``
    names missing default mm-owned roots; preview omits them from the
    deletion proof and treats absent event files as deletions. Diagnostics need ``available``.
    """

    selected: list[dict[str, Any]]
    available: list[dict[str, Any]]
    explicit: bool = False
    would_create: tuple[str, ...] = ()


def _optional_host_present(path: Path) -> bool:
    """Best-effort optional auto-detect probe. Never raises."""
    try:
        path.stat()
        return True
    except OSError:
        return False


def codex_memory_copy_dirs_missing(copies_root: Path) -> list[Path]:
    """Inspect the copies path from the home directory down, without following links."""
    dirs = [copies_root]
    home = Path.home().absolute()
    for parent in copies_root.parents:
        if parent == home or parent == parent.parent:
            break
        dirs.append(parent)
    dirs.reverse()
    for index, directory in enumerate(dirs):
        try:
            st = directory.lstat()
        except FileNotFoundError:
            return dirs[index:]
        if not stat.S_ISDIR(st.st_mode):
            raise NotADirectoryError(errno.ENOTDIR, "expected a real directory", str(directory))
    return []


def source_toggle_name(name: str) -> str:
    """Return the user-facing toggle name for ``name``, mapping derived sources to their parent."""
    if name == "codex-memory":
        return "codex"
    if name == "agy-brain":
        return "agy"
    return name


def _source_path_available(path_str: str, *, strict: bool, source_name: str) -> bool:
    """Probe a selected source root. Strict mode refuses permission/I/O errors."""
    path = Path(path_str)
    try:
        path.stat()
        return True
    except FileNotFoundError:
        if source_name == "agy" and path == Path(DEFAULT_AGY_DIR).expanduser():
            from mind_meld import host_usage

            return host_usage.agy_sessions_root().exists()
        return False
    except OSError as e:
        if strict:
            raise SnapshotError(
                snapshot_refusal(
                    source=source_name,
                    problem="could not be read",
                    cause=os_error_cause(e),
                    next_action=(
                        "Restore the source folder, or run "
                        f"'mm disable-source {source_toggle_name(source_name)}' "
                        "if it should stop syncing."
                    ),
                )
            ) from e
        return False


def _configured_sources(
    config: dict[str, Any], *, strict: bool
) -> tuple[list[dict[str, Any]], bool]:
    """Build configured/default/legacy candidates before bootstrap and exists."""
    sync = config.get("sync", {})
    disabled = set(sync.get("disabled_sources", []) or [])
    explicit_sources = "sources" in sync

    if explicit_sources:
        sources = []
        for src in sync["sources"]:
            if (
                src.get("name") in RETIRED_SOURCE_NAMES
                or src.get("name") == "codex-memory"
                or src.get("name") in disabled
            ):
                continue
            try:
                path = _resolve_source_path(src["path"], label=f"source {src['name']!r}")
            except ConfigError as e:
                if strict:
                    raise SnapshotError(str(e)) from e
                raise
            if src["name"] in MM_INTERNAL_SOURCE_NAMES:
                path = str(Path(src["path"]).expanduser().absolute())
            sources.append({**src, "path": path})
    elif "claude_dir" in sync:
        sources = [
            {
                "name": "claude",
                "path": _resolve_source_path(sync["claude_dir"], label="claude_dir"),
                "type": "claude",
            }
        ]
    else:
        # DEFAULT_SOURCES paths (~/.claude, ~/.gstack) are only expanduser'd
        # here — the walker / storage re-resolve at use time, so skipping
        # .resolve() here keeps a cyclic user symlink (e.g. broken ~/.gstack)
        # from breaking get_sources for every command startup.
        sources = [{**src, "path": str(Path(src["path"]).expanduser())} for src in DEFAULT_SOURCES]
        # Grok Build, Muse, and Antigravity never auto-activate on legacy
        # non-explicit configs. Muse creates memory/ itself on first run,
        # Antigravity DBs live separately, and Grok requires explicit opt-in;
        # an enabled source also authorizes their usage readers. Only
        # `mm enable-source`, or explicit inclusion at `mm init` or
        # `mm reconfigure-sources`, activates them.
        sources = [
            s
            for s in sources
            if (s.get("type") not in OPT_IN_SOURCE_NAMES and s["name"] not in OPT_IN_SOURCE_NAMES)
            or s["name"] in disabled
        ]

    # Auto-detect: append default gstack source if ~/.gstack exists but
    # no gstack source is already in the list.
    # Only auto-detect when NOT using explicit sync.sources config.
    # Optional host detection stays best-effort and never inspects a
    # disabled name just to establish strict health.
    gstack_path = Path.home() / ".gstack"
    has_gstack = any(s["name"] == "gstack" for s in sources)
    if (
        not explicit_sources
        and "gstack" not in disabled
        and not has_gstack
        and _optional_host_present(gstack_path)
    ):
        default_gstack = next((s for s in DEFAULT_SOURCES if s["name"] == "gstack"), None)
        if default_gstack:
            # Same rationale as the DEFAULT_SOURCES branch above: walker resolves
            # at use time, so no need to .resolve() a hardcoded ~/.gstack here
            # and risk cyclic-symlink failures at every command startup.
            sources.append(
                {
                    **default_gstack,
                    "path": str(Path(default_gstack["path"]).expanduser()),
                }
            )

    # Same auto-detect pattern for gstack-extend's per-project state slot.
    gstack_extend_path = Path.home() / ".gstack-extend"
    has_gstack_extend = any(s["name"] == "gstack-extend" for s in sources)
    if (
        not explicit_sources
        and "gstack-extend" not in disabled
        and not has_gstack_extend
        and _optional_host_present(gstack_extend_path)
    ):
        default_gstack_extend = next(
            (s for s in DEFAULT_SOURCES if s["name"] == "gstack-extend"), None
        )
        if default_gstack_extend:
            sources.append(
                {
                    **default_gstack_extend,
                    "path": str(Path(default_gstack_extend["path"]).expanduser()),
                }
            )

    # Keep legacy configs on the same agent-parity path as fresh installs.
    # Explicit `sync.sources` is intentional user curation, so it remains an
    # opt-in surface (via `mm enable-source codex`).
    if not explicit_sources:
        for source_name, source_path in (("codex", Path.home() / ".codex"),):
            if source_name in disabled or any(s["name"] == source_name for s in sources):
                continue
            present = _optional_host_present(source_path)
            if present:
                default_source = get_default_source(source_name)
                if default_source:
                    default_source["path"] = str(Path(default_source["path"]).expanduser())
                    sources.append(default_source)

    return sources, explicit_sources


def _codex_memory_exclude_patterns(sync: dict[str, Any]) -> list[str]:
    """Keep explicit memory exclusions across the source fold."""
    legacy = next((src for src in sync.get("sources", []) if src["name"] == "codex-memory"), {})
    return list(
        dict.fromkeys(
            [*sync.get("codex_memory_exclude_patterns", []), *legacy.get("exclude_patterns", [])]
        )
    )


def _derive_codex_memory_source(codex: dict[str, Any], sync: dict[str, Any]) -> dict[str, Any]:
    source: dict[str, Any] = {
        "name": "codex-memory",
        "path": codex["path"],
        "type": "codex-memory",
    }
    if patterns := _codex_memory_exclude_patterns(sync):
        source["exclude_patterns"] = patterns
    return source


def _derive_agy_brain_source() -> dict[str, Any]:
    """Derive the internal ``agy-brain`` source from the fixed Antigravity brain root."""
    return {
        "name": "agy-brain",
        "path": str(Path(DEFAULT_AGY_BRAIN_DIR).expanduser()),
        "type": "agy-brain",
    }


def resolve_sources(
    config: dict[str, Any], *, strict: bool = False, bootstrap: bool = False
) -> SourceResolution:
    """Resolve intended selection and currently available sources.

    Diagnostic ``get_sources`` returns ``available``. Publishing uses the
    full resolution so a missing previously populated root can refuse
    before the no-sources shortcut.
    """
    sources, explicit = _configured_sources(config, strict=strict)
    _validate_sources(sources)

    # Per-machine disabled toggle (v0.10.0): drop sources whose name is
    # in [sync].disabled_sources. The list is per-device — config.toml is
    # never synced — so this is naturally a per-machine preference.
    # See docs/designs/source-toggle.md.
    #
    # IMPORTANT: this is the source-resolution filter, NOT the consumer-
    # boundary filter. _push_core and _pull_core MUST also drop disabled
    # entries from prior_manifest / peer manifests respectively, before
    # tombstone computation, to prevent fleet-wide data loss on first
    # post-disable push. See cli.py and TestDisabledSourcesTombstoneSuppression.
    disabled = config.get("sync", {}).get("disabled_sources", []) or []
    if disabled:
        sources = [s for s in sources if s["name"] not in disabled]

    # Track 161A: Codex memory follows the selected `codex` source. Derive
    # the internal `codex-memory` source with `codex`'s resolved path verbatim
    # after disabled-source filtering. Only the legacy entry's exclusions
    # carry forward, so the fold cannot publish a file kept local before.
    codex_source = next((s for s in sources if s["name"] == "codex"), None)
    if codex_source is not None:
        sources.append(_derive_codex_memory_source(codex_source, config.get("sync", {})))

    # Track 174A: Antigravity conversation documents follow the selected `agy`
    # source after disabled-source filtering, at the fixed brain root.
    if any(s["name"] == "agy" for s in sources):
        sources.append(_derive_agy_brain_source())

    # Only explicit writers bootstrap. Missing default roots remain empty
    # walks for inspection and previews; custom roots are never created.
    # `_is_default_mm_events_path` / `_bootstrap_mm_events_path` are named
    # for the current sole member of MM_INTERNAL_SOURCE_NAMES ("mm-events").
    # A second internal source would need its own default-path helper, not
    # reuse these unconditionally by name membership.
    would_create: list[str] = []
    for src in sources:
        if src["name"] in MM_INTERNAL_SOURCE_NAMES and _is_default_mm_events_path(src["path"]):
            if bootstrap:
                _bootstrap_mm_events_path(src["path"], strict=strict)
            elif _preview_mm_events_bootstrap(src["path"], strict=strict):
                would_create.append(src["name"])

    available = [
        s
        for s in sources
        if s["name"] in would_create
        or _source_path_available(s["path"], strict=strict, source_name=s["name"])
    ]
    return SourceResolution(
        selected=sources, available=available, explicit=explicit, would_create=tuple(would_create)
    )


def get_sources(
    config: dict[str, Any], *, strict: bool = False, bootstrap: bool = False
) -> list[dict[str, Any]]:
    """Resolve the list of sync sources from config.

    Priority:
    1. config["sync"]["sources"] if present (explicit list)
    2. config["sync"]["claude_dir"] wrapped as a single claude source
    3. DEFAULT_SOURCES

    Auto-detection: if a known agent directory exists on disk but its source
    is absent from a legacy (non-explicit) config, append that default source.

    Finally, filter to sources whose path actually exists on disk. With
    bootstrap=False, missing mm-owned roots are also returned as empty walks;
    publishing callers need resolve_sources().would_create for the deletion-proof source list.

    Raises ``ConfigError`` when an explicitly configured source path cannot
    be resolved. Callers can then honor the normal typed-config-error path.
    Strict publishing raises ``SnapshotError`` on selected-source probe
    failures instead of silently dropping them.
    """
    return resolve_sources(config, strict=strict, bootstrap=bootstrap).available


def _preview_mm_events_bootstrap(path: str, *, strict: bool) -> bool:
    """Check whether bootstrap would create a root, without attempting mkdir."""
    p = Path(path).expanduser()
    try:
        try:
            p.lstat()
            return False
        except FileNotFoundError:
            pass
        ancestor = p.parent
        while True:
            try:
                ancestor.stat()
                break
            except FileNotFoundError:
                parent = ancestor.parent
                if parent == ancestor:
                    raise
                ancestor = parent
        if not os.access(ancestor, os.W_OK | os.X_OK):
            raise PermissionError(errno.EACCES, os.strerror(errno.EACCES), str(ancestor))
        return True
    except OSError as e:
        if strict:
            raise SnapshotError(
                snapshot_refusal(
                    source="mm-events",
                    problem="could not be created",
                    cause=os_error_cause(e),
                    next_action=(
                        "Restore write access to the mm-events directory, then run mm push."
                    ),
                )
            ) from e
        return False


def _normalized_mm_events_path(path: str) -> Path:
    # Normalize ancestors (including /var -> /private/var on macOS), without
    # following the root itself: symlinked roots are local user routing.
    p = Path(path).expanduser().absolute()
    return p.parent.resolve() / p.name


def _is_default_mm_events_path(path: str) -> bool:
    default = Path.home() / ".local" / "share" / "mind-meld"
    return _normalized_mm_events_path(path) == _normalized_mm_events_path(str(default))


def _missing_custom_mm_events_message(path: str) -> str:
    return (
        f"mm-events folder {path} is missing; plug it in, create it, or run "
        "mm disable-source mm-events. Skipping mm-events for this sync."
    )


def _warn_mm_events_once(path: Path, message: str) -> None:
    key = str(path)
    if key not in _BOOTSTRAP_WARNED_PATHS:
        _BOOTSTRAP_WARNED_PATHS.add(key)
        print(f"mm: warning: {safe_terminal_str(message)}", file=sys.stderr)


def _bootstrap_mm_events_path(
    path: str,
    *,
    strict: bool = False,
    on_created: Callable[[Path], None] | None = None,
) -> list[Path]:
    """Create the default root one component at a time; tighten only owned roots.

    The callback records partial creation even if a later mkdir fails. Custom
    and symlinked roots are never created or chmodded. Tightening is best effort.
    """
    p = _normalized_mm_events_path(path)
    created: list[Path] = []
    try:
        if not _is_default_mm_events_path(path):
            if not p.is_dir():
                raise SnapshotError(_missing_custom_mm_events_message(path))
            return created
        try:
            info = p.lstat()
        except FileNotFoundError:
            fsutil.refuse_real_state_write_under_pytest(p)
            missing = [p]
            ancestor = p.parent
            while not ancestor.exists():
                missing.append(ancestor)
                ancestor = ancestor.parent
            for directory in reversed(missing):
                try:
                    directory.mkdir(mode=0o700)
                except FileExistsError:
                    if not directory.is_dir():
                        raise
                else:
                    created.append(directory)
                    if on_created is not None:
                        on_created(directory)
            info = p.lstat()
        if stat.S_ISLNK(info.st_mode):
            return created
        if not stat.S_ISDIR(info.st_mode):
            raise NotADirectoryError(f"{p} exists and is not a directory")
    except OSError as e:
        message = snapshot_refusal(
            source="mm-events",
            problem="could not be created",
            cause=os_error_cause(e),
            next_action="Restore write access to the mm-events directory, then retry.",
        )
        if strict:
            raise SnapshotError(message) from e
        _warn_mm_events_once(p, f"could not create mm-events source dir {p}: {e}")
        return created

    if info.st_mode & 0o077:
        fsutil.refuse_real_state_write_under_pytest(p)
        try:
            fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY)
            try:
                actual = os.fstat(fd)
                if stat.S_ISDIR(actual.st_mode) and actual.st_uid == os.getuid():
                    os.fchmod(fd, 0o700)
            finally:
                os.close(fd)
        except OSError as e:
            _warn_mm_events_once(p, f"could not tighten mm-events folder {p} to 0700: {e}")
    return created


def save_config(config: dict[str, Any], path: Path | None = None) -> None:
    """Write config dict as TOML."""
    config_path = path or CONFIG_PATH
    fsutil.refuse_real_state_write_under_pytest(config_path)
    config_path.parent.mkdir(parents=True, exist_ok=True)

    lines: list[str] = []
    for section, values in config.items():
        if isinstance(values, dict):
            # Separate scalar/list values, nested dicts, and array-of-tables
            simple: dict[str, Any] = {}
            nested: dict[str, Any] = {}
            array_tables: dict[str, list[dict[str, Any]]] = {}

            for k, v in values.items():
                if isinstance(v, list) and v and isinstance(v[0], dict):
                    array_tables[k] = v
                elif isinstance(v, dict):
                    nested[k] = v
                else:
                    simple[k] = v

            if simple:
                lines.append(f"[{section}]")
                for key, val in simple.items():
                    lines.append(f"{key} = {_toml_value(val)}")
                lines.append("")

            for sub_key, sub_values in nested.items():
                lines.append(f"[{section}.{sub_key}]")
                for key, val in sub_values.items():
                    lines.append(f"{key} = {_toml_value(val)}")
                lines.append("")

            # Serialize arrays of tables as [[section.key]]
            for arr_key, arr_items in array_tables.items():
                for item in arr_items:
                    lines.append(f"[[{section}.{arr_key}]]")
                    for key, val in item.items():
                        lines.append(f"{key} = {_toml_value(val)}")
                    lines.append("")

    # fsync=True: config corruption leaves the user unable to run mm.
    # Low call volume (only on save), so the durability cost is negligible.
    # 0600: the config contains device identity and storage paths —
    # internal state, not user-shared content.
    data = "\n".join(lines).encode("utf-8")
    fsutil.atomic_write_bytes(config_path, data, fsync=True, mode=0o600)


def syncthing_record_path() -> Path:
    """Return the Syncthing management record path, derived from ``CONFIG_PATH`` at call time."""
    return CONFIG_PATH.parent / "syncthing.toml"


def save_syncthing_record(device_id: str) -> None:
    """Write ``syncthing.toml`` recording that mm manages Syncthing for ``device_id``."""
    if not syncthing.is_device_id(device_id):
        raise ConfigError("config: managed_device_id is not a canonical Syncthing device ID.")
    save_config({"syncthing": {"managed_device_id": device_id}}, syncthing_record_path())


def load_syncthing_record() -> str | None:
    """Read ``managed_device_id`` from ``syncthing.toml``, or return ``None`` when absent."""
    record_path = syncthing_record_path()
    try:
        raw_bytes = record_path.read_bytes()
    except FileNotFoundError:
        return None
    except OSError as e:
        raise ConfigError(
            f"config: {safe_terminal_str(record_path)} is not a valid Syncthing record "
            f"({os_error_cause(e)})."
        ) from e
    try:
        parsed = tomllib.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        raise ConfigError(
            f"config: {safe_terminal_str(record_path)} is not a valid Syncthing record "
            f"(could not parse TOML: {safe_terminal_str(e)})."
        ) from e
    st_table = parsed.get("syncthing") if isinstance(parsed, dict) else None
    if not isinstance(st_table, dict):
        raise ConfigError(
            f"config: {safe_terminal_str(record_path)} is not a valid Syncthing record "
            "(missing [syncthing] table)."
        )
    if "managed_device_id" not in st_table:
        raise ConfigError(
            f"config: {safe_terminal_str(record_path)} is not a valid Syncthing record "
            "(missing syncthing.managed_device_id)."
        )
    device_id = st_table.get("managed_device_id")
    if not syncthing.is_device_id(device_id):
        raise ConfigError(
            f"config: {safe_terminal_str(record_path)} is not a valid Syncthing record "
            "(syncthing.managed_device_id is not a canonical Syncthing device ID)."
        )
    assert isinstance(device_id, str)
    return device_id


@dataclass(frozen=True)
class JoinRecord:
    """Saved plain-`mm init` join answers for resuming an interrupted join."""

    storage_path: str
    fleet_device_id: str | None
    device_name: str
    sources: tuple[str, ...]
    memory_index: bool | None = None
    embeddings: bool | None = None
    pointer_line: bool | None = None


def join_record_path() -> Path:
    """Return the saved join record path, derived from ``CONFIG_PATH`` at call time."""
    return CONFIG_PATH.parent / "join.toml"


def _valid_join_source_names() -> frozenset[str]:
    return frozenset(
        s["name"] for s in DEFAULT_SOURCES if s["name"] not in MM_INTERNAL_SOURCE_NAMES
    ) | frozenset({"codex-memory"})


def save_join_record(record: JoinRecord) -> None:
    """Write ``join.toml`` recording the user's join answers (never the passphrase)."""
    if not isinstance(record.storage_path, str) or not record.storage_path.strip():
        raise ConfigError("config: join.storage_path must be a non-empty string.")
    if record.fleet_device_id is not None and not syncthing.is_device_id(record.fleet_device_id):
        raise ConfigError("config: join.fleet_device_id is not a canonical Syncthing device ID.")
    if not isinstance(record.device_name, str) or not record.device_name.strip():
        raise ConfigError("config: join.device_name must be a non-empty string.")
    if not isinstance(record.sources, (tuple, list)) or not record.sources:
        raise ConfigError("config: join.sources must be a non-empty list of source names.")
    valid_sources = _valid_join_source_names()
    for src in record.sources:
        if not isinstance(src, str) or not src.strip():
            raise ConfigError("config: join.sources entries must be non-empty strings.")
        if src in MM_INTERNAL_SOURCE_NAMES:
            raise ConfigError(
                f"config: join.sources cannot include internal source '{safe_terminal_str(src)}'."
            )
        if src not in valid_sources:
            raise ConfigError(f"config: unknown source '{safe_terminal_str(src)}' in join.sources.")
    for key, val in (
        ("memory_index", record.memory_index),
        ("embeddings", record.embeddings),
        ("pointer_line", record.pointer_line),
    ):
        if val is not None and not isinstance(val, bool):
            raise ConfigError(f"config: join.{key} must be a boolean.")
    join_table: dict[str, Any] = {"storage_path": record.storage_path}
    if record.fleet_device_id is not None:
        join_table["fleet_device_id"] = record.fleet_device_id
    join_table["device_name"] = record.device_name
    join_table["sources"] = list(record.sources)
    if record.memory_index is not None:
        join_table["memory_index"] = record.memory_index
    if record.embeddings is not None:
        join_table["embeddings"] = record.embeddings
    if record.pointer_line is not None:
        join_table["pointer_line"] = record.pointer_line
    save_config({"join": join_table}, join_record_path())


def load_join_record() -> JoinRecord | None:
    """Read ``JoinRecord`` from ``join.toml``, or return ``None`` when absent."""
    record_path = join_record_path()
    try:
        raw_bytes = record_path.read_bytes()
    except FileNotFoundError:
        return None
    except OSError as e:
        raise ConfigError(
            f"config: {safe_terminal_str(record_path)} is not a valid join record "
            f"({os_error_cause(e)})."
        ) from e
    try:
        parsed = tomllib.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as e:
        raise ConfigError(
            f"config: {safe_terminal_str(record_path)} is not a valid join record "
            f"(could not parse TOML: {safe_terminal_str(e)})."
        ) from e
    join_table = parsed.get("join") if isinstance(parsed, dict) else None
    if not isinstance(join_table, dict):
        raise ConfigError(
            f"config: {safe_terminal_str(record_path)} is not a valid join record "
            "(missing [join] table)."
        )
    if "storage_path" not in join_table:
        raise ConfigError(
            f"config: {safe_terminal_str(record_path)} is not a valid join record "
            "(missing join.storage_path)."
        )
    storage_path = join_table.get("storage_path")
    if not isinstance(storage_path, str) or not storage_path.strip():
        raise ConfigError(
            f"config: {safe_terminal_str(record_path)} is not a valid join record "
            "(join.storage_path must be a non-empty string)."
        )
    fleet_device_id = join_table.get("fleet_device_id")
    if fleet_device_id is not None and not syncthing.is_device_id(fleet_device_id):
        raise ConfigError(
            f"config: {safe_terminal_str(record_path)} is not a valid join record "
            "(join.fleet_device_id is not a canonical Syncthing device ID)."
        )
    if "device_name" not in join_table:
        raise ConfigError(
            f"config: {safe_terminal_str(record_path)} is not a valid join record "
            "(missing join.device_name)."
        )
    device_name = join_table.get("device_name")
    if not isinstance(device_name, str) or not device_name.strip():
        raise ConfigError(
            f"config: {safe_terminal_str(record_path)} is not a valid join record "
            "(join.device_name must be a non-empty string)."
        )
    if "sources" not in join_table:
        raise ConfigError(
            f"config: {safe_terminal_str(record_path)} is not a valid join record "
            "(missing join.sources)."
        )
    raw_sources = join_table.get("sources")
    if not isinstance(raw_sources, list) or not raw_sources:
        raise ConfigError(
            f"config: {safe_terminal_str(record_path)} is not a valid join record "
            "(join.sources must be a non-empty list of source names)."
        )
    valid_sources = _valid_join_source_names()
    sources: list[str] = []
    for item in raw_sources:
        if not isinstance(item, str) or not item.strip():
            raise ConfigError(
                f"config: {safe_terminal_str(record_path)} is not a valid join record "
                "(join.sources entries must be non-empty strings)."
            )
        if item in MM_INTERNAL_SOURCE_NAMES:
            raise ConfigError(
                f"config: {safe_terminal_str(record_path)} is not a valid join record "
                f"(join.sources cannot include internal source '{safe_terminal_str(item)}')."
            )
        if item not in valid_sources:
            raise ConfigError(
                f"config: {safe_terminal_str(record_path)} is not a valid join record "
                f"(unknown source '{safe_terminal_str(item)}' in join.sources)."
            )
        sources.append(item)
    memory_answers: dict[str, bool | None] = {}
    for key in ("memory_index", "embeddings", "pointer_line"):
        val = join_table.get(key)
        if val is not None and not isinstance(val, bool):
            raise ConfigError(
                f"config: {safe_terminal_str(record_path)} is not a valid join record "
                f"(join.{key} must be a boolean)."
            )
        memory_answers[key] = val
    return JoinRecord(
        storage_path=storage_path,
        fleet_device_id=fleet_device_id,
        device_name=device_name,
        sources=tuple(sources),
        memory_index=memory_answers["memory_index"],
        embeddings=memory_answers["embeddings"],
        pointer_line=memory_answers["pointer_line"],
    )


def delete_join_record() -> None:
    """Remove ``join.toml`` if present."""
    path = join_record_path()
    fsutil.refuse_real_state_write_under_pytest(path)
    path.unlink(missing_ok=True)


def patch_config_on_disk(updates: dict[str, dict[str, Any]], path: Path | None = None) -> None:
    """Re-read TOML from disk, shallow-merge `updates` per field within each
    section, save.

    Used by backfill flows that need to persist a small patch (e.g. crypto
    session fingerprints after first-run-after-upgrade) WITHOUT writing
    `_apply_defaults`' in-memory path canonicalization back over the user's
    hand-edited TOML. `~/.claude` stays `~/.claude`; symlinks stay symlinks.

    Narrow contract — only for partial patches. This bypasses `_validate` /
    `_apply_defaults` by design, because the whole point is to preserve the
    raw user-authored text for fields outside the patch. For a full config
    write (fresh init, manual rewrite) use `save_config` directly.

    `updates` is shallow-keyed by section and shallow-valued by field:
    e.g. `{"crypto": {"root_salt_fp": "...", "argon2_memory_kb": 65536}}`.
    Sections not mentioned are untouched; fields not mentioned within a
    section are untouched. Sections absent from disk are created.

    The merge is section-level shallow: passing `{"sync": {"sources": [...]}}`
    REPLACES the existing sources array wholesale, not per-item. Array-of-tables
    sections (`[[sync.sources]]`) and nested tables cannot be partially
    patched through this helper — only flat key/value sections.

    Raises `ConfigError` on missing / malformed TOML or on a malformed
    on-disk section (e.g. `crypto = "bad"` where a table was expected).
    Callers in non-fatal backfill paths must swallow with their own try/except.
    """
    config_path = path or CONFIG_PATH
    try:
        with open(config_path, "rb") as f:
            on_disk = tomllib.load(f)
    except FileNotFoundError as e:
        raise ConfigError(f"config: cannot update — {config_path} does not exist.") from e
    except Exception as e:
        raise ConfigError(f"config: failed to parse {config_path} — {e}") from e

    for section, field_updates in updates.items():
        section_dict = on_disk.setdefault(section, {})
        if not isinstance(section_dict, dict):
            raise ConfigError(
                f"config: cannot patch — section [{section}] in {config_path} is not a table."
            )
        section_dict.update(field_updates)

    save_config(on_disk, config_path)


def _toml_value(val: Any) -> str:
    """Format a Python value as a TOML literal.

    Strings are emitted as TOML basic strings (`"..."`) with `\\` and
    `"` escaped, plus literal CR/LF mapped to `\\r`/`\\n`. Without
    escaping, a user-supplied `exclude_patterns` value containing a
    quote (e.g. `foo"bar*`) would round-trip through `migrate-config`
    as a malformed TOML literal that wedges the next `mm` invocation
    on parse error (5E ship-fix; caught by /ship pre-landing review's
    adversarial pass).
    """
    if isinstance(val, str):
        escaped = (
            val.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r")
        )
        return f'"{escaped}"'
    if isinstance(val, bool):
        return "true" if val else "false"
    if isinstance(val, int):
        return str(val)
    if isinstance(val, float):
        return str(val)
    if isinstance(val, list):
        if all(isinstance(v, str) for v in val):
            items = ", ".join(_toml_value(v) for v in val)
            return f"[{items}]"
        return str(val)  # fallback for non-string lists
    return _toml_value(str(val))
