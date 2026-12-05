"""Shared command setup, manifest comparison and sync-output context."""

from __future__ import annotations

import errno
import fnmatch
import hashlib
import json
import os
import secrets
import shlex
import stat
import sys
import threading
import time
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager, suppress
from contextvars import ContextVar
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Literal

import typer
from rich.progress import Progress, SpinnerColumn, TextColumn

from mind_meld import (
    __version__,
    crypto,
    fsutil,
    manifest,
    outputstyle,
    projectid,
    pullplan,
    safety,
    sidecar,
    statedb,
    syncthing,
    updateprogress,
    upgrade,
)
from mind_meld import config as _config_module
from mind_meld import devices as _devices_module
from mind_meld import manifest as _manifest_module
from mind_meld.config import (
    MM_INTERNAL_SOURCE_NAMES,
    SourceResolution,
    get_default_source,
    get_sources,
    load_config,
    patch_config_on_disk,
)
from mind_meld.consoles import console, stderr_console
from mind_meld.crypto import (
    FORMAT_VERSION,
    MANIFEST_FORMAT_VERSION,
    CryptoInitFetch,
    decrypt_manifest,
    encrypt_manifest,
    fetch_crypto_init,
    get_passphrase,
    load_master_key,
    newer_manifest_version,
    root_salt_fingerprint,
    set_crypto_session,
    verify_passphrase,
)
from mind_meld.errors import (
    KEY_HEADER_COPIES_URL,
    NEWER_STORAGE_URL,
    ConfigError,
    CryptoError,
    LockError,
    ManifestError,
    MindMeldError,
    NewerFormatError,
    SnapshotError,
    StorageError,
    StorageNotFound,
    os_error_cause,
    snapshot_refusal,
)
from mind_meld.lockfile import acquire_lock, release_lock
from mind_meld.manifest import (
    ANCHOR_NAME,
    GROK_EXCLUDE_PATTERNS,
    MARKER_SKIP_NAME,
    MUSE_EXCLUDE_PATTERNS,
    DiffResult,
    _under_skip_prefix,
    _validate_rel_path,
    collect_tombstones,
    deserialize_manifest,
    diff_files,
    is_conflict_filename,
    is_tombstoned,
    load_manifest,
    marker_skip_globs,
    matches_include_patterns,
    mtime_from_manifest,
    serialize_manifest,
)
from mind_meld.manifest import (
    _is_excluded as _manifest_is_excluded,
)
from mind_meld.safety import safe_str
from mind_meld.storage.keys import blob_key, is_content_hash, manifest_key
from mind_meld.storage.local import LocalBackend

FetchStatus = Literal["ok", "missing", "corrupt"]


@dataclass
class ManifestFetch:
    """Tri-state result of fetching a device's remote manifest.

    "ok"      — at least one copy decrypted successfully; `manifest` is set.
    "missing" — no manifest exists at the expected key (first push, or device
                never pushed). `manifest` is None. Callers should treat this
                as "no prior state" — e.g. push with empty tombstones.
    "corrupt" — manifest(s) exist but every copy failed to decrypt/parse.
                `manifest` is None. Callers that read state (status, diff,
                pull) should surface this to the user; callers that WRITE
                state (push, gc) must NOT silently treat this as missing
                because doing so drops tombstones / orphans blobs.

    `conflict_copies_only` marks an "ok" built only from conflict copies
    because the canonical copy is absent or could not be read. GC refuses
    it as incomplete own metadata; push treats it like a corrupt manifest
    only for its no-op gate, rewriting the canonical from local truth. Its
    prior merges the copies with the local sidecar and freezes only stored
    blobs; blob diffs use the copies alone. Other callers may use the merged
    copies.

    `vanished` (Track 87A) marks an observed canonical gone after bounded
    retries, or a missing result after a validated conflict copy disappears
    on its final read. Either can be a sync replacement in flight. Readers
    treat absence as "missing", never "corrupt". A writer must not treat it as a first push:
    `_recover_prior_manifest` sends a vanished own manifest through the
    sidecar and peer tombstones before it refuses.
    """

    status: FetchStatus
    manifest: dict | None = None
    newer_version: int | None = None
    conflict_copies_only: bool = False
    vanished: bool = False
    merged: bool = False  # A union of copies was never accepted as one published snapshot.
    canonical_hash: str | None = None  # Identity from this read, before conflict-copy union.

    @property
    def is_ok(self) -> bool:
        return self.status == "ok"


def _print_outcome(line: str) -> None:
    """Print a shared outcome line to stdout, ignoring OSError.

    A stdout failure after a committed mutation is not a command failure.
    Looks up module-global ``console`` at call time; lets ``SystemExit``
    propagate so Rich's closed-pipe exit still ends walks.
    """
    try:
        console.print(
            line,
            markup=False,
            highlight=False,
            soft_wrap=True,
        )
    except OSError:
        return


def _stderr_lines(lines: Iterable[str]) -> None:
    with suppress(Exception, SystemExit), _pause_sync_progress():
        stream = stderr_console.file
        for line in lines:
            stream.write(safety.safe_terminal_str(line) + "\n")
        stream.flush()


def _warning(message: str, *, fix: str | None = None) -> None:
    _stderr_lines((outputstyle._warning_line(message, fix=fix),))


def _notice(message: str, *, fix: str | None = None) -> None:
    _stderr_lines((outputstyle._notice_line(message, fix=fix),))


def _print_error(message: str, *, fix: str | None = None) -> None:
    raw_lines = message.split("\n")
    lines = [outputstyle._error_line(raw_lines[0]), *raw_lines[1:]]
    if fix is not None:
        lines.append(outputstyle._fix_line(fix))
    _stderr_lines(lines)


def _error(msg: str, *, fix: str | None = None) -> None:
    # Route to stderr so quiet-mode autopush/autopull don't leak error text
    # to stdout (violating the one-line-stderr contract). Inside an attended
    # push/pull outcome scope the message is stored instead, and
    # _sync_failure renders it once as the final line.
    state = _SYNC_OUTPUT.get()
    if state is None:
        _print_error(msg, fix=fix)
    else:
        state["message"] = msg
        if fix is not None:
            state["fix"] = fix
    raise typer.Exit(1)


def _list_devices_warn(backend: LocalBackend, *, warn_vanished: bool = False) -> list[dict]:
    """list_devices variant that surfaces dropped entries to stderr.

    Loss of a peer's device entry is load-bearing during corrupt-manifest
    recovery: the peer's tombstones are unreachable without its device_id,
    so silent drops can mask a recoverable manifest (see docs/invariants/sync.md
    "Corrupt-manifest recovery"; blob-directory peer discovery is deferred in
    the roadmap). Emitting a warning
    per dropped entry at least makes the gap visible to support triage.

    Library callers (and direct tests) should continue to call
    `devices.list_devices` — that variant is intentionally silent so
    programmatic consumers don't spam stderr.
    """
    inventory = _devices_module.inventory_devices(backend)
    for key, reason in inventory.dropped:
        _warning(f"dropped device entry {key} — {reason}")
    if warn_vanished:
        for device_id in inventory.vanished:
            _warning(f"dropped device entry {device_id} — disappeared while reading the registry")
    return inventory.valid


def _get_config(*, read_only: bool) -> dict:
    try:
        config = load_config()
    except MindMeldError as e:
        problem, fix = outputstyle._fix_for(str(e), None)
        _error(problem, fix=fix)
        raise  # unreachable, but keeps type checker happy
    # Seam 1 — transition detection. Idempotent within a process; safe to
    # call after every successful load_config. Codex outside voice (D6)
    # rejected refactoring _auto_command_setup / init_cmd through this
    # function (would break their distinct error policies); both call
    # `upgrade.run_transition_hook` directly instead.
    if not read_only:
        upgrade.run_transition_hook(config)
    return config


def _stdin_is_terminal() -> bool:
    try:
        return sys.stdin is not None and sys.stdin.isatty()
    except (OSError, ValueError):
        return False


def _get_passphrase_or_exit(*, non_interactive: bool = False) -> str:
    try:
        return get_passphrase(non_interactive=True) if non_interactive else get_passphrase()
    except CryptoError as e:
        if (
            _SYNC_OUTPUT.get() is not None
            and "passphrase" in str(e).lower()
            and not _stdin_is_terminal()
        ):
            if "input cancelled" in str(e):
                with suppress(OSError, ValueError):
                    sys.stderr.write("\n")
            _error("Supply the passphrase securely using MINDMELD_PASSPHRASE, then retry once")
        _error(str(e))
        raise
    except Exception as e:
        # crypto.get_passphrase narrowed its keyring catch to
        # (KeyringError, ImportError) in v0.8.9. Other exception kinds
        # (OSError, RuntimeError from a misbehaving backend) now
        # propagate. Route them through _error() so interactive commands
        # print the one-line red banner instead of an uncaught traceback —
        # break-glass path (MINDMELD_PASSPHRASE env var) is already past,
        # so the user needs to see exactly why the keyring hiccuped.
        _error(
            f"keyring backend failure: {type(e).__name__}"
            if _SYNC_OUTPUT.get() is not None
            else f"keyring backend failure: {type(e).__name__}: {e}"
        )
        raise


def _newer_format_message(version: int, subject: str = "mm-crypto-init") -> str:
    """One upgrade remedy for newer envelopes, owned by the shared command core."""
    return (
        f"crypto: {subject} was written by a newer mm (format 0x{version:02x}) "
        f"or is damaged; this machine runs mm {__version__}. "
        f"Upgrade with: {upgrade.INSTALL_CMD}. "
        f"If this machine is already on the latest release, see {NEWER_STORAGE_URL}."
    )


def _apply_verified_crypto_repair(backend: LocalBackend, fetch: CryptoInitFetch) -> None:
    """Add the shared CLI remedy if newer evidence arrives after verification."""
    try:
        crypto.apply_crypto_init_repair(backend, fetch)
    except NewerFormatError as exc:
        # The exception subject can be a race sentence. The shared remedy
        # always names the file, and the typed cause keeps the race detail.
        raise CryptoError(_newer_format_message(exc.version)) from exc


def _configure_project_names(config: dict) -> None:
    """Point the project-name codec (`projectid`) at this machine's Claude source.

    The sidecar's recorded ``wire_folders`` are injected as the identities a
    folder keeps when its resolution later times out or cannot be read
    (`sidecar` imports `manifest`, so `projectid` cannot read it itself), read
    only when the index is built, so a hook with nothing to do never parses the
    sidecar. A config that does not resolve, or no `claude` source, turns the
    codec off.
    """
    try:
        claude = next((src for src in get_sources(config) if src.get("name") == "claude"), None)
    except Exception:
        claude = None
    if claude is None or claude.get("type") != "claude":
        projectid.configure(None)
        return

    def retained() -> Any:
        prior = sidecar.read(config.get("device", {}).get("id", ""))
        entry = (prior or {}).get("sources", {}).get("claude")
        return entry.get("wire_folders") if isinstance(entry, dict) else None

    projectid.configure(Path(claude["path"]).expanduser(), retained=retained)


def _configure_codex_memory(config: dict) -> None:
    """Point the codex-memory wire codec at this device's ID and Codex home (Track 157A)."""
    own_id = config.get("device", {}).get("id")
    try:
        src = next(
            (s for s in get_sources(config) if s.get("name") == manifest.CODEX_MEMORY_SOURCE_NAME),
            None,
        )
    except Exception:
        src = None
    codex_home = (
        Path(src["path"]).expanduser()
        if src is not None and src.get("type") == "codex-memory" and src.get("path")
        else None
    )
    manifest.configure_codex_memory(own_id if isinstance(own_id, str) else None, codex_home)


def _init_crypto_session(
    backend: LocalBackend,
    passphrase: str,
    config: dict,
    *,
    read_only: bool = False,
    pending: list[str] | None = None,
) -> int:
    """Read mm-crypto-init, drift-check against local config, pin process crypto session.

    Called at the top of every crypto-using command (push/pull/status/diff/gc/etc).
    Returns the authoritative argon2_memory_kb from storage — callers should use
    THIS value, not config["crypto"]["argon2_memory_kb"], to avoid silent drift
    between local config and storage.

    Side-effect: if local config's root_salt_fp is missing (e.g. first command
    after init), populate and save it so future commands can drift-check.
    With read_only=True, backfill only in memory and defer shared-storage
    repair; append its description to pending without changing the int return.

    Raises:
      MindMeldError subclasses — caller chooses presentation (_error for
      interactive; stderr print for autopull/autopush).
    """
    fetch = fetch_crypto_init(backend)
    if fetch.newer_version is not None:
        raise CryptoError(_newer_format_message(fetch.newer_version))
    if fetch.status == "missing":
        raise CryptoError(
            f"crypto: mm-crypto-init (the key header) not found in {backend.root}. "
            "Wait for this folder to finish syncing; if the file never arrives, "
            "restore it from another machine. Never reinitialize this storage."
        )
    if fetch.status == "corrupt":
        raise CryptoError(
            f"crypto: mm-crypto-init in {backend.root} is corrupt. Wait for this "
            "folder to finish syncing; if it stays corrupt, restore a valid copy "
            "from another machine and never reinitialize this storage. "
            f"For non-destructive recovery, see {NEWER_STORAGE_URL}."
        )

    assert fetch.root_salt is not None and fetch.argon2_memory_kb is not None
    storage_fp = root_salt_fingerprint(fetch.root_salt)
    local_fp = config.get("crypto", {}).get("root_salt_fp")
    repair_note = ""
    if fetch.repair_plan is not None:
        counts = crypto.crypto_init_repair_counts(fetch)
        notes = []
        if counts["delete"]:
            copies = _count(
                counts["delete"], "identical conflict copy", "identical conflict copies"
            )
            notes.append(
                "The next mm push, pull, autopull or autopush that verifies the passphrase "
                f"will remove {copies} of mm-crypto-init."
            )
        if counts["preserve"]:
            canonical = fetch.repair_plan.canonical
            if canonical is None or canonical.content_hash is None:
                notes.append(
                    "The main mm-crypto-init file is missing or unreadable; "
                    "keep every key-header copy in place."
                )
            else:
                differing = _count(
                    counts["preserve"],
                    "differing or unreadable copy",
                    "differing or unreadable copies",
                )
                stay = "stays" if counts["preserve"] == 1 else "stay"
                notes.append(f"{differing} {stay} in place; mm never moves or rewrites them.")
        repair_note = " ".join(notes)
        if read_only and pending is not None:
            pointer = (
                " Check this device with 'mm status'; to sort them out, "
                f"see {KEY_HEADER_COPIES_URL}"
                if counts["preserve"]
                else ""
            )
            pending.append(repair_note + pointer)

    if local_fp and local_fp != storage_fp:
        # The stop sentence and the pointer come first: _sync_failure cuts the
        # reason at 384 characters, so pending-cleanup text goes last.
        raise CryptoError(
            f"crypto: mm-crypto-init changed since this device was initialized "
            f"(local fp={local_fp}, storage fp={storage_fp}). If the fleet's copies "
            "are still syncing, wait. If the fingerprints still differ, stop: do not "
            "reinitialize or re-key; 'mm status' explains the copies."
            + (
                f" Pending cleanup does not resolve this mismatch. {repair_note}"
                if repair_note
                else ""
            )
            + f" See {KEY_HEADER_COPIES_URL}"
        )

    set_crypto_session(fetch.root_salt, fetch.argon2_memory_kb)
    master_key = load_master_key(passphrase, fetch.root_salt, fetch.argon2_memory_kb)
    assert fetch.keycheck_blob is not None
    verify_passphrase(master_key, fetch.keycheck_blob)
    if not read_only:
        _apply_verified_crypto_repair(backend, fetch)
    _configure_project_names(config)
    _configure_codex_memory(config)

    # Backfill local config if needed (first command after an upgrade or
    # a previously-uninitialized config). Silent one-time write.
    #
    # In-memory update serves this process's drift-check on later calls.
    # Persist via patch_config_on_disk (re-reads raw TOML and merges only
    # the crypto keys) so `_apply_defaults`' in-memory path canonicalization
    # is NOT written back over the user's hand-edited paths. Without this,
    # a user's `storage.path = "~/Library/..."` silently becomes the resolved
    # absolute form on the first run after upgrade, and symlinks get
    # dereferenced. See Track 2B (v0.8.8) in docs/roadmap-shipped.md.
    if not local_fp:
        crypto_patch = {
            "root_salt_fp": storage_fp,
            "argon2_memory_kb": fetch.argon2_memory_kb,
        }
        config.setdefault("crypto", {}).update(crypto_patch)
        if read_only:
            return fetch.argon2_memory_kb
        try:
            patch_config_on_disk({"crypto": crypto_patch})
        except OSError:
            pass  # non-fatal; drift check just won't fire next run
        except ConfigError as e:
            # ConfigError here signals on-disk TOML became malformed between
            # load_config and this call (concurrent editor crash, disk issue).
            # Per the v0.8.1 visible-failure contract (docs/invariants/sync.md): data-at-risk
            # signals reach stderr even in quiet mode.
            _warning(f"backfill skipped — {e}")

    return fetch.argon2_memory_kb


def _fetch_remote_manifest(
    backend: LocalBackend, device_id: str, passphrase: str, memory_kb: int
) -> ManifestFetch:
    """Fetch and decrypt remote manifest, merging any conflict copies.

    Read-only: does NOT delete conflict copies. Use _cleanup_conflict_copies()
    after the manifest has been successfully used in a mutating operation.

    Tri-state return — see ManifestFetch. Callers MUST distinguish MISSING
    (no manifest at all — valid first-push state) from CORRUPT (manifest(s)
    exist but unreadable — needs recovery path). Conflating the two drops
    tombstones on every first push.

    Returns a ManifestFetch whose `manifest` (when status="ok") is already
    normalized via load_manifest — `sources` and `tombstones` keys are
    guaranteed dicts with v2 shape. Callers may rely on this contract and
    do not need to call normalize_manifest themselves.
    """
    mkey = manifest_key(device_id)
    manifests: list[dict] = []
    canonical_hash: str | None = None

    canonical_exists = backend.exists(mkey)
    canonical_vanished = False
    # Reserved-window bytes are unreadable even beside an older sibling.
    # The validator used to return False for them, which hid a newer conflict
    # or let an older copy win. Record every observed byte, including the
    # validator's own read, and refuse before either outcome.
    newer_seen: list[int] = []

    def _note_manifest_bytes(raw: bytes | None) -> None:
        if raw is None:
            return
        version = newer_manifest_version(raw)
        if version is not None:
            newer_seen.append(version)

    def _corrupt_if_newer() -> ManifestFetch | None:
        if not newer_seen:
            return None
        return ManifestFetch(status="corrupt", newer_version=max(newer_seen))

    if canonical_exists:
        try:
            _note_manifest_bytes(backend.get(mkey, expected=True))
        except StorageNotFound:
            canonical_vanished = True
        except (OSError, MindMeldError):
            pass
    for path in backend.find_conflict_copies(mkey, lambda _path: True):
        try:
            _note_manifest_bytes(path.read_bytes())
        except OSError:
            pass
    if (blocked := _corrupt_if_newer()) is not None:
        return blocked

    def _valid_and_current(path: Path) -> bool:
        try:
            raw = path.read_bytes()
        except OSError:
            return False
        # Judge this read. A second read can observe a newer replacement and
        # report it as an ordinary invalid sibling.
        _note_manifest_bytes(raw)
        if (
            newer_manifest_version(raw) is not None
            or not raw
            or raw[0] not in (FORMAT_VERSION, MANIFEST_FORMAT_VERSION)
        ):
            return False
        try:
            deserialize_manifest(decrypt_manifest(raw, passphrase, memory_kb))
            return True
        except Exception:
            return False

    conflict_copies = backend.find_conflict_copies(mkey, _valid_and_current)
    if (blocked := _corrupt_if_newer()) is not None:
        return blocked

    # Try canonical manifest. Storage-layer errors (OSError, StorageError, any
    # MindMeldError) are treated as "this copy unreadable" — try conflict
    # copies next. Without this, a TOCTOU race between backend.exists() and
    # backend.get(), or a permission flip mid-scan, would escape as an
    # exception and crash recovery.
    if canonical_exists and not canonical_vanished:
        try:
            enc_data = backend.get(mkey, expected=True)
            plain = decrypt_manifest(enc_data, passphrase, memory_kb)
            canonical = load_manifest(plain)
            manifests.append(canonical)
            canonical_hash = _manifest_cursor_hash(canonical)
        except StorageNotFound:
            canonical_vanished = True
        except NewerFormatError as exc:
            # The preliminary scan can miss a copy that becomes newer before
            # this read. Do not fall through to an older sibling.
            return ManifestFetch(status="corrupt", newer_version=exc.version)
        except (CryptoError, ManifestError, OSError, MindMeldError):
            pass  # canonical unreadable — try conflict copies
    # Absent or unreadable canonical: any result comes from conflict copies.
    conflict_copies_only = not manifests
    # Decide absence after the final reads: a source observed during the scan
    # can disappear before decryption. Other read/decrypt errors stay corrupt.
    had_any_source = canonical_exists and not canonical_vanished
    conflict_vanished = False

    # Try conflict copies (iCloud/Dropbox/Syncthing)
    for conflict_path in conflict_copies:
        try:
            enc_data = conflict_path.read_bytes()
            plain = decrypt_manifest(enc_data, passphrase, memory_kb)
            manifests.append(load_manifest(plain))
        except FileNotFoundError:
            conflict_vanished = True
        except NewerFormatError as exc:
            return ManifestFetch(status="corrupt", newer_version=exc.version)
        except (CryptoError, ManifestError, OSError, MindMeldError):
            had_any_source = True  # unreadable is distinct from absent

    if not manifests:
        if had_any_source:
            return ManifestFetch(status="corrupt")
        return ManifestFetch(status="missing", vanished=canonical_vanished or conflict_vanished)

    if len(manifests) == 1:
        return ManifestFetch(
            status="ok",
            manifest=manifests[0],
            conflict_copies_only=conflict_copies_only,
            vanished=canonical_vanished,
            canonical_hash=canonical_hash,
        )

    # Merge multiple manifests additively.
    #
    # INVARIANT (load-bearing): files are merged as a UNION across conflict
    # copies (see _merge_manifests). Tombstones are newest-timestamp-wins.
    # The asymmetry is correct because the manifest walker is LOSSY — it
    # Diagnostic walkers drop files on permission errors, size-exceeded, and
    # read failures; publishing scans refuse those paths instead. A file
    # missing from the newer conflict copy is NOT causal evidence of deletion;
    # only an explicit tombstone is. Swapping files to newest-wins would silently
    # resurrect-via-erase any file that happened to be locked/unreadable
    # during one scan but not another. The correctness guarantee is:
    # union-for-files + newest-wins-for-tombstones + is_tombstoned() gate
    # at every downstream consumer. See SPEC.md "Merge invariants".
    return ManifestFetch(
        status="ok",
        manifest=_merge_manifests(manifests),
        conflict_copies_only=conflict_copies_only,
        vanished=canonical_vanished,
        merged=True,
        canonical_hash=canonical_hash,
    )


def _build_exclude_map(
    config: dict,
    sources: list[dict[str, Any]] | None = None,
    *,
    strict: bool = False,
    nested_roots: Mapping[str, Iterable[str]] | None = None,
) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """Map source name -> exclude_patterns and directory-skip prefixes.

    Empty glob entries are pruned. Marker-skip prefixes (directories
    containing `.extend-root` or a browser profile's `Local State`) are
    returned separately so the consumer-boundary filter can prefix-match
    rather than fnmatch. Without that merge, a walker-only skip would emit
    deletion tombstones for previously-synced generated files.

    ``nested_roots`` adds nested-checkout roots the caller already observed
    (pull's and diff's probe of incoming paths); this helper never walks for
    them. Push freezes entries under its walk's roots instead.

    Publishing supplies the already-resolved source list and strict mode
    so this helper does not re-enter a permissive ``get_sources``.
    """
    out: dict[str, list[str]] = {}
    prefixes: dict[str, list[str]] = {}
    resolved = sources if sources is not None else get_sources(config)
    for src in resolved:
        patterns = list(src.get("exclude_patterns") or [])
        if src.get("type") == "grok":
            patterns = [*GROK_EXCLUDE_PATTERNS, *patterns]
        elif src.get("type") == "muse":
            patterns = [*MUSE_EXCLUDE_PATTERNS, *patterns]
        prefs = marker_skip_globs(src, strict=strict)
        prefs = [*prefs, *sorted((nested_roots or {}).get(src["name"], ()))]
        if patterns:
            out[src["name"]] = patterns
        if prefs:
            prefixes[src["name"]] = prefs
    return out, prefixes


def _build_include_map(
    config: dict,
    sources: list[dict[str, Any]] | None = None,
) -> dict[str, list[str]]:
    """Map source name -> include_patterns allowlist (generic sources).

    Fed to ``_filter_excluded_paths`` alongside the exclude map so narrowing
    a source's allowlist strips de-scoped entries from prior/peer manifests
    at the consumer boundary instead of minting deletion tombstones for
    every file the narrower walk no longer publishes.
    """
    resolved = sources if sources is not None else get_sources(config)
    out: dict[str, list[str]] = {}
    for src in resolved:
        if src.get("type") != "generic":
            continue
        patterns = list(src.get("include_patterns") or [])
        if patterns:
            out[src["name"]] = patterns
    return out


def _filter_excluded_paths(
    manifest: dict,
    exclude_map: dict[str, list[str]],
    skip_prefixes: dict[str, list[str]] | None = None,
    include_map: dict[str, list[str]] | None = None,
    *,
    own_prior: bool = False,
) -> dict:
    """Return a shallow copy of `manifest` with excluded source-paths stripped.

    Drops entries from `sources.<name>.files` and `tombstones` whose relative
    path matches any glob in `exclude_map[name]` or — when `include_map[name]`
    is non-empty — matches no allowlist pattern in it, AND any conflict-shaped
    basename, `.extend-root` marker, `.git` segment in any letter case, or `.`
    or empty segment. The push-side ``manifest._is_excluded`` gate matches a
    `.git` segment in any letter case too, but not `.` or empty segments. A
    peer-chosen ``foo.sync-conflict-19700101-000000-deadbeef.md`` must not
    materialize — after the gc bar reads the filename timestamp, that
    string would drive the reap age directly.

    Empty `exclude_map` still strips conflict-shaped names; if none are
    present it returns `manifest` unchanged (load-bearing for hot paths:
    avoid copying large manifests when no source declares excludes).

    Apply at the CONSUMER boundary (_pull_core, _push_core), NOT inside
    `_fetch_remote_manifest`. `mm gc` reads this device's raw manifest via
    `_fetch_remote_manifest` to compute referenced blobs — a filtered manifest
    there would mark live own blobs (which peers still read) as orphans and
    silently delete them (codex-2 #1, the gc-bypass hazard). The filter is a CONSUMER-side fix
    for the tombstone-on-exclude-transition bug, not a fetch-side scrub.

    Tombstone keys are `<source>:<rel_path>` post-Track-1B. Bare-path keys
    (legacy v1 manifests) default to the `claude` source per the same
    promotion rule `normalize_manifest` applies.

    ``own_prior`` (push, on this device's own manifest) keeps a deletion record
    under an ``@git-`` or ``@home`` name while it cannot be placed: the folder
    can come back, and dropping the record would undo the deletion.
    """

    def _conflict_shaped(rel_path: str) -> bool:
        # `.extend-root` and `.git` are local selection markers: a peer-planted
        # one would silently narrow what this Mac syncs. `.git` is found by a
        # case-insensitive lstat on APFS, so match any case. Honest writers
        # never publish a `.git` segment (EXCLUDED matches every path part),
        # nor `.`/empty segments, which would dodge literal prefix matching.
        parts = rel_path.split("/")
        return (
            is_conflict_filename(parts[-1])
            or parts[-1] == MARKER_SKIP_NAME
            or parts[-1] == ANCHOR_NAME
            or any(part.casefold() == ".git" or part in ("", ".") for part in parts)
        )

    def _unplaceable(src_name: str, rel_path: str) -> bool:
        # Track 90A: a Claude project folder this machine cannot place (a wire
        # name with no checkout here, another home's names from a peer still on
        # path names, a superseded copy) is neither applied nor tombstoned.
        if src_name != "claude" or not rel_path.startswith("projects/"):
            return False
        parts = rel_path.split("/", 2)
        return len(parts) == 3 and projectid.unplaceable_reason(parts[1]) is not None

    def _kept_deletion(src_name: str, rel_path: str) -> bool:
        if not own_prior or src_name != "claude":
            return False
        parts = rel_path.split("/", 2)
        return len(parts) == 3 and parts[0] == "projects" and projectid.carries_a_deletion(parts[1])

    def _excluded(src_name: str, rel_path: str, *, tombstone: bool = False) -> bool:
        if _conflict_shaped(rel_path):
            return True
        if src_name == "grok" and not _manifest_module.grok_path_allowed(rel_path):
            return True
        if (
            src_name == _manifest_module.AGY_BRAIN_SOURCE_NAME
            and not _manifest_module.agy_brain_path_allowed(rel_path)
        ):
            return True
        if _unplaceable(src_name, rel_path) and not (
            tombstone and _kept_deletion(src_name, rel_path)
        ):
            return True
        if _under_skip_prefix(rel_path, (skip_prefixes or {}).get(src_name)):
            return True
        patterns = exclude_map.get(src_name)
        if patterns and any(fnmatch.fnmatch(rel_path, p) for p in patterns):
            return True
        includes = (include_map or {}).get(src_name)
        return bool(includes) and not matches_include_patterns(rel_path, includes)

    if not exclude_map and not skip_prefixes and not include_map:
        has_conflict = False
        for src_name, src_data in manifest.get("sources", {}).items():
            for rel in src_data.get("files", {}):
                if (
                    _conflict_shaped(rel)
                    or _unplaceable(src_name, rel)
                    or (src_name == "grok" and not _manifest_module.grok_path_allowed(rel))
                    or (
                        src_name == _manifest_module.AGY_BRAIN_SOURCE_NAME
                        and not _manifest_module.agy_brain_path_allowed(rel)
                    )
                ):
                    has_conflict = True
                    break
            if has_conflict:
                break
        if not has_conflict:
            for key in manifest.get("tombstones", {}):
                if isinstance(key, str) and ":" in key:
                    tomb_src, _, rel = key.partition(":")
                else:
                    tomb_src, rel = "claude", key
                if isinstance(rel, str) and (
                    _conflict_shaped(rel)
                    or (_unplaceable(tomb_src, rel) and not _kept_deletion(tomb_src, rel))
                    or (tomb_src == "grok" and not _manifest_module.grok_path_allowed(rel))
                    or (
                        tomb_src == _manifest_module.AGY_BRAIN_SOURCE_NAME
                        and not _manifest_module.agy_brain_path_allowed(rel)
                    )
                ):
                    has_conflict = True
                    break
        if not has_conflict:
            return manifest

    out = dict(manifest)

    new_sources: dict[str, dict] = {}
    for src_name, src_data in manifest.get("sources", {}).items():
        files = src_data.get("files", {})
        new_files = {rel: info for rel, info in files.items() if not _excluded(src_name, rel)}
        if new_files == files:
            new_sources[src_name] = src_data
        else:
            new_sources[src_name] = {**src_data, "files": new_files}
    out["sources"] = new_sources

    new_tombstones: dict[str, dict] = {}
    for key, info in manifest.get("tombstones", {}).items():
        if isinstance(key, str) and ":" in key:
            src_name, rel = key.split(":", 1)
        else:
            src_name, rel = "claude", key  # legacy bare-path tombstones
        if _excluded(src_name, rel, tombstone=True):
            continue
        new_tombstones[key] = info
    out["tombstones"] = new_tombstones

    return out


def _filter_symlinked_paths(
    manifest: dict,
    sources: list[dict[str, Any]],
    *,
    strict: bool = False,
    exempt_roots: Mapping[str, Iterable[str]] | None = None,
) -> dict:
    """Remove locally-symlinked paths from a prior manifest before tombstones.

    Walkers deliberately omit descendant symlinks. Filtering the prior
    manifest at this consumer boundary prevents that omission from minting a
    fleet-wide deletion tombstone, including for pre-migration explicit source
    configurations that do not yet carry the new default exclude globs.
    Applies to every source type (Claude, generic, Grok, Muse). Entries and tombstones under
    ``exempt_roots`` (frozen nested checkouts) are kept without probing.
    """
    exempt = {name: sorted(roots) for name, roots in (exempt_roots or {}).items()}
    source_roots = {
        source["name"]: Path(source["path"]).expanduser()
        for source in sources
        if source.get("name") and source.get("path")
    }
    if not source_roots:
        return manifest

    def _symlinked(source_name: str, rel_path: str) -> bool:
        base_path = source_roots.get(source_name)
        if base_path is None or _under_skip_prefix(rel_path, exempt.get(source_name)):
            return False
        if source_name == "claude" and rel_path.startswith("projects/@"):
            return False  # a carried wire name is no path here (and can exceed NAME_MAX)
        try:
            _validate_rel_path(rel_path, where=f"{source_name}:{rel_path}")
        except ManifestError:
            return False
        return pullplan._has_symlinked_component(
            base_path / rel_path,
            base_path,
            strict=strict,
            source_name=source_name,
        )

    out = dict(manifest)
    out["sources"] = {
        source_name: {
            **source_data,
            "files": {
                rel_path: info
                for rel_path, info in source_data.get("files", {}).items()
                if not _symlinked(source_name, rel_path)
            },
        }
        for source_name, source_data in manifest.get("sources", {}).items()
    }

    out["tombstones"] = {
        key: info
        for key, info in manifest.get("tombstones", {}).items()
        if not (isinstance(key, str) and ":" in key and _symlinked(*key.split(":", 1)))
    }
    return out


def _filter_disabled_sources(manifest: dict, disabled: list[str]) -> dict:
    """Return a shallow copy of `manifest` with disabled-source entries stripped.

    Drops `sources.<name>` entries whose source name is in `disabled` or
    `RETIRED_SOURCE_NAMES`.
    Empty `disabled` returns `manifest` unchanged when no retired source is present.

    Apply at the CONSUMER boundary (`_pull_core`). Push uses
    `_filter_unselected_sources` for the same asymmetric contract (drop
    unselected source files, keep tombstones). Do not apply inside
    `_fetch_remote_manifest`. Same hazard as `_filter_excluded_paths`:
    `mm gc` reads this device's raw manifest via that path to compute
    referenced blobs, and a filtered manifest there would mark live own
    blobs as orphans.
    Mirror of the exclude_patterns invariant (docs/invariants/sync.md, 2026-04-24
    first-pull regression).

    Without this filter at `_push_core`: disabling a source on machine A
    and pushing would generate a deletion tombstone for every file in that
    source (because `generate_tombstones` compares prior_manifest with
    new_manifest, and the new manifest no longer has the disabled source
    via get_sources's filter). Spurious tombstones suppress restoration
    and propagation of a missing path across upgraded and stale peers
    until expiry (`manifest.TOMBSTONE_TTL_DAYS = 30`, re-broadcast
    newest-wins by `collect_tombstones`), and a hashed one also deletes
    identical bytes on a peer that last synced them from this machine
    (Track 91A). Disabling never removes local bytes here: a disabled
    source is not a pull source, so no deletion record deletes under it
    either. The consumer-boundary filter is still required: a 30-day
    fleet-wide propagation freeze, or a peer-side deletion, is the failure
    it prevents.

    **Asymmetric filter — sources stripped, tombstones preserved.** Codex
    adversarial review 2026-04-25 caught this: if A deletes `gstack:x`,
    pushes a real tombstone, then disables gstack and pushes again, dropping
    the prior tombstone purges A's legitimate deletion. A long-offline peer
    that comes back and pulls only A's manifest would lose the deletion and
    `x` would resurrect. Tombstones encode prior consensus that disabling
    must not undo. Generate_tombstones still won't ADD spurious tombstones
    because both prior and new manifest lack the disabled source's `sources`
    section — empty diff = no new tombstones. Existing
    `tombstones[<disabled>:*]` keys flow through unchanged.
    """
    disabled_set = set(disabled) - {"codex-memory", _manifest_module.AGY_BRAIN_SOURCE_NAME}
    if "codex" in disabled_set:
        disabled_set.add("codex-memory")
    if "agy" in disabled_set:
        disabled_set.add(_manifest_module.AGY_BRAIN_SOURCE_NAME)
    disabled_set |= _config_module.RETIRED_SOURCE_NAMES
    current = manifest.get("sources", {})
    if not current or not any(name in disabled_set for name in current):
        return manifest

    out = dict(manifest)
    out["sources"] = {name: data for name, data in current.items() if name not in disabled_set}
    # Tombstones intentionally preserved across the disable filter — see
    # the asymmetric-filter rationale in the docstring above.

    return out


def _freeze_nested_checkout_entries(
    local_manifest: dict,
    prior_manifest: dict,
    nested_roots: Mapping[str, Iterable[str]],
    *,
    keep: Callable[[dict], bool] | None = None,
) -> dict[str, set[str]]:
    """Keep this Mac's last published entries under its current nested checkouts.

    A checkout's contents stop publishing, but entries advertised before it
    appeared stay unchanged: no upload, no tombstone, and its prior
    tombstones carry forward. Deleting the checkout later tombstones them like
    any deletion, so peer copies converge instead of returning on pull.
    A tombstoned path is never revived (merged conflict copies can carry both).
    ``keep`` gates recovered entries on a stored blob. Returns the frozen paths
    per source; upload must never re-read them.
    """
    frozen: dict[str, set[str]] = {}
    tombstones = prior_manifest.get("tombstones", {})
    for name, roots in nested_roots.items():
        prefixes = sorted(roots)
        local_src = local_manifest.get("sources", {}).get(name)
        prior_files = prior_manifest.get("sources", {}).get(name, {}).get("files", {})
        if local_src is None or not prefixes:
            continue
        files = local_src["files"]
        for rel_path, info in prior_files.items():
            if (
                rel_path not in files
                and _under_skip_prefix(rel_path, prefixes)
                and not is_tombstoned(name, rel_path, tombstones)
                and (keep is None or keep(info))
            ):
                files[rel_path] = dict(info)
                frozen.setdefault(name, set()).add(rel_path)
    return frozen


def _require_published_source_root(src_name: str, base: Path) -> None:
    """Refuse a missing or inaccessible previously published source root."""
    toggle_name = _config_module.source_toggle_name(src_name)
    try:
        base.stat()
    except FileNotFoundError as e:
        raise SnapshotError(
            snapshot_refusal(
                source=src_name,
                problem="is missing after it was previously published",
                cause=os_error_cause(e),
                next_action=(
                    "Restore the source folder, or run "
                    f"'mm disable-source {toggle_name}' if it should stop syncing."
                ),
            )
        ) from e
    except OSError as e:
        raise SnapshotError(
            snapshot_refusal(
                source=src_name,
                problem="could not be read",
                cause=os_error_cause(e),
                next_action=(
                    "Restore read access, or run "
                    f"'mm disable-source {toggle_name}' if it should stop syncing."
                ),
            )
        ) from e


def _codex_memory_root_changed(prior_source: dict, scanned_source: dict) -> bool:
    prior_root = prior_source.get("base_path")
    scanned_root = scanned_source.get("base_path")
    return bool(prior_root and scanned_root and prior_root != scanned_root)


def _prove_omitted_paths_absent(
    local_manifest: dict,
    prior_manifest: dict | None,
    sources: list[dict[str, Any]],
    *,
    max_file_size: int,
    still_present: set[tuple[str, str]] | None = None,
) -> None:
    """Refuse if an omitted prior path is still present or its root is unreadable.

    ``still_present`` collects ``(source, path)`` pairs omitted by a pattern
    while still on disk, or omitted because the Codex memory source moved.
    Neither omission establishes a deletion.

    ``generate_tombstones`` stays a pure comparison. This bounded probe uses
    the trusted local source map only — never a recovered ``base_path``.
    ENOENT/ENOTDIR below an accessible root is genuine absence. A still-
    present regular file omitted by cap/dedup is a snapshot refusal.
    """
    if prior_manifest is None:
        return
    source_map = {source["name"]: source for source in sources if source.get("name")}
    local_sources = local_manifest.get("sources", {})
    for src_name, remote_src in prior_manifest.get("sources", {}).items():
        # Usage-only hosts can publish an empty source before a configuration
        # root exists. Only prior files require an accessible root for proof.
        if not remote_src.get("files"):
            continue
        src_cfg = source_map.get(src_name)
        if src_cfg is None or not src_cfg.get("path"):
            continue
        local_src = local_sources.get(src_name, {})
        local_files = local_src.get("files", {})
        if src_name == manifest.CODEX_MEMORY_SOURCE_NAME and _codex_memory_root_changed(
            remote_src, local_src
        ):
            # The new scan cannot prove absence under the old root. Compare
            # manifest metadata only; never open the prior root as a path.
            if still_present is not None:
                still_present.update(
                    (src_name, rel) for rel in remote_src["files"] if rel not in local_files
                )
            continue
        base = Path(src_cfg["path"]).expanduser()
        _require_published_source_root(src_name, base)
        if (
            src_name == manifest.CODEX_MEMORY_SOURCE_NAME
            and remote_src["files"].keys() - local_files.keys()
        ):
            # A missing memory folder is not proof that Codex deleted each
            # published memory. The folder is never anchored or recreated by mm.
            memdir = manifest.codex_memory_dir_name(base, strict=True, source_name=src_name)
            try:
                real_dir = stat.S_ISDIR((base / memdir).lstat().st_mode)
            except FileNotFoundError:
                real_dir = False
            except OSError as e:
                raise SnapshotError(
                    snapshot_refusal(
                        source=src_name,
                        rel_path=memdir,
                        problem="could not be read",
                        cause=os_error_cause(e),
                        next_action="Restore read access, then run mm push.",
                    )
                ) from e
            if not real_dir:
                raise SnapshotError(
                    snapshot_refusal(
                        source=src_name,
                        rel_path=memdir,
                        problem="is missing after this source was previously published",
                        next_action=("Restore the memory folder, or run mm disable-source codex."),
                    )
                )
        for rel_path in remote_src.get("files", {}):
            if rel_path in local_files:
                continue
            try:
                _validate_rel_path(rel_path, where=f"{src_name}:{rel_path}")
            except ManifestError:
                continue
            extra = list(src_cfg.get("exclude_patterns") or [])
            if src_cfg.get("type") == "grok":
                extra = [*GROK_EXCLUDE_PATTERNS, *extra]
            elif src_cfg.get("type") == "muse":
                extra = [*MUSE_EXCLUDE_PATTERNS, *extra]
            if _manifest_is_excluded(
                rel_path, extra, None, list(src_cfg.get("include_patterns") or []) or None
            ):
                if still_present is not None:
                    with suppress(OSError):
                        if stat.S_ISREG((base / rel_path).lstat().st_mode):
                            still_present.add((src_name, rel_path))
                continue
            path = base / rel_path
            try:
                st = path.lstat()
            except FileNotFoundError:
                continue
            except OSError as e:
                if e.errno == errno.ENOTDIR:
                    continue
                raise SnapshotError(
                    snapshot_refusal(
                        source=src_name,
                        rel_path=rel_path,
                        problem="could not be read",
                        cause=os_error_cause(e),
                        next_action="Restore read access, then run mm push.",
                    )
                ) from e
            if stat.S_ISLNK(st.st_mode):
                continue
            if not stat.S_ISREG(st.st_mode):
                continue
            if st.st_size > max_file_size:
                size_mb = st.st_size / (1024 * 1024)
                remedy = "Raise sync.max_file_size in config.toml"
                if src_name != manifest.AGY_BRAIN_SOURCE_NAME:
                    remedy += " or add a precise exclude_patterns glob under this source"
                raise SnapshotError(
                    snapshot_refusal(
                        source=src_name,
                        rel_path=rel_path,
                        problem=(f"is still present but exceeds max_file_size ({size_mb:.1f}MB)"),
                        next_action=f"{remedy}, then run mm push.",
                    )
                )
            raise SnapshotError(
                snapshot_refusal(
                    source=src_name,
                    rel_path=rel_path,
                    problem="is still present but was omitted from the snapshot",
                    next_action=(
                        "Remove the extra hard-link alias or restore a unique "
                        "path, then run mm push."
                    ),
                )
            )


def _retain_prior_default_sources(
    resolution: SourceResolution,
    remote_manifest: dict | None,
    config: dict,
) -> SourceResolution:
    """Keep previously published default sources selected on legacy configs.

    Auto-detect only appends gstack/codex/gstack-extend when the root is
    present. If a prior snapshot advertised one of those names and the
    root is now missing, selection would otherwise look like retirement.
    Explicit ``sync.sources`` stays user-curated.
    """
    if resolution.explicit or remote_manifest is None:
        return resolution
    disabled = set(config.get("sync", {}).get("disabled_sources") or [])
    selected = list(resolution.selected)
    selected_names = {src["name"] for src in selected}
    extra = False
    for name in remote_manifest.get("sources", {}):
        if name in selected_names or name in disabled:
            continue
        # A legacy config's prior grok entry comes only from pre-v1.11.8
        # auto-activation; grok is selected only by explicit enrollment.
        if name == "grok":
            continue
        default = get_default_source(name)
        if default is None:
            continue
        selected.append({**default, "path": str(Path(default["path"]).expanduser())})
        selected_names.add(name)
        extra = True
    if not extra:
        return resolution
    if "codex" in selected_names and manifest.CODEX_MEMORY_SOURCE_NAME not in selected_names:
        # Treat a retained Codex home as still selected for both source keys.
        # A temporary outage must not discard its published memory snapshot.
        codex = next(src for src in selected if src["name"] == "codex")
        selected.append(_config_module._derive_codex_memory_source(codex, config.get("sync", {})))
    return replace(
        resolution,
        selected=selected,
        available=list(resolution.available),
    )


def _filter_unavailable_repointed_codex_memory(
    prior: dict | None, resolution: SourceResolution
) -> dict | None:
    """Leave memory from a different root out of the comparison if the new root is absent."""
    if prior is None:
        return prior
    name = manifest.CODEX_MEMORY_SOURCE_NAME
    sources = prior.get("sources", {})
    old_root = sources.get(name, {}).get("base_path")
    if not isinstance(old_root, str) or not old_root:
        return prior
    if old_root == sources.get("codex", {}).get("base_path"):
        # Both sources published from a shared root. If its symlink goes
        # missing, the configured path may no longer resolve to that root.
        return prior
    memory = next((src for src in resolution.selected if src["name"] == name), None)
    if memory is None or memory in resolution.available:
        return prior
    if old_root == os.path.realpath(memory["path"]):
        return prior
    return {**prior, "sources": {key: value for key, value in sources.items() if key != name}}


def _manifest_content_hash(manifest: dict) -> str:
    """Stable SHA-256 of a manifest's canonical JSON.

    Used as the deterministic tiebreaker in `_merge_manifests` when
    conflict copies carry identical timestamps. Canonical JSON
    means sorted keys + no ASCII escaping, so the hash is stable across
    any platform that implements the same JSON serializer contract.
    Surrogate pass preserves accepted POSIX filename strings without changing
    the hash of ordinary Unicode text; these bytes are only hashed, never stored.
    """
    canonical = json.dumps(manifest, sort_keys=True, ensure_ascii=False).encode(
        "utf-8", errors="surrogatepass"
    )
    return hashlib.sha256(canonical).hexdigest()


def _manifest_cursor_hash(manifest: dict) -> str:
    """Identify decoded content and placement, excluding transient move bookkeeping."""
    sources = manifest.get("sources", {})
    claude = sources.get("claude")
    if isinstance(claude, dict) and "moved_folders" in claude:
        manifest = {
            **manifest,
            "sources": {
                **sources,
                "claude": {k: v for k, v in claude.items() if k != "moved_folders"},
            },
        }
    return _manifest_content_hash(manifest)


def _merge_manifests(manifests: list[dict]) -> dict:
    """Merge multiple manifest variants additively.

    For each source, takes the union of all files. When the same relative path
    appears in multiple manifests, the entry from the manifest with the latest
    timestamp wins.

    Policy asymmetry (load-bearing): files are UNIONED across copies, tombstones
    are newest-timestamp-wins. The walker is lossy (permission errors, size
    caps, read failures drop files from a scan), so absence from a newer copy
    is NOT causal evidence of deletion — only tombstones are. Pairing this with
    the `is_tombstoned()` gate at every consumer of a merged manifest is what
    keeps deletions correct. See SPEC.md "Merge invariants".

    Merge order (N conflict copies for ONE device):

        timestamps differ:          [t1] [t2] [t3]  →  sort by t        →  [t1, t2, t3]
                                                                                  └─ base (winner)

        timestamps tie (t2a == t2b): [t2a] [t2b]    →  sort by (t, hash) →  determined by
                                                                            lex-ordering of
                                                                            content hashes:
                                                                            stable across devices
                                                                            regardless of FS
                                                                            listing order from
                                                                            find_conflict_copies.

    `device_id` is NOT in the sort key: every input here is a conflict copy
    of the SAME device's manifest (core.py:_fetch_remote_manifest keys the
    fetch by device_id), so device_id is constant across inputs and would
    be a no-op tiebreaker.
    """
    # Sort by (timestamp, content_hash) so same-second conflict copies produce
    # a deterministic base across devices. Without the content-hash tiebreak,
    # Python's stable sort preserves find_conflict_copies insertion order,
    # which comes from Path.glob (filesystem-dependent, not sorted cross-device).
    sorted_manifests = sorted(
        manifests,
        key=lambda m: (m.get("timestamp", ""), _manifest_content_hash(m)),
    )

    merged = dict(sorted_manifests[-1])  # start with latest as base
    merged_sources: dict[str, dict] = {}

    # Inputs are pre-normalized via load_manifest at _fetch_remote_manifest;
    # we may rely on `sources` and `tombstones` being present + v2-shaped.
    for m in sorted_manifests:
        for src_name, src_data in m.get("sources", {}).items():
            if src_name not in merged_sources:
                merged_sources[src_name] = {
                    "base_path": src_data.get("base_path", ""),
                    "files": {},
                }
            # Union: later manifests overwrite earlier for same path
            merged_sources[src_name]["files"].update(src_data.get("files", {}))
            if src_name == "claude":
                # Track 90A: the marker, the recorded folders and the moved
                # folders survive a merge; per-name `@` forms carry provenance,
                # so a 0x02 copy beside a 0x03 canonical stays correct.
                dst = merged_sources[src_name]
                if src_data.get("wire_names") is True:
                    dst["wire_names"] = True
                if isinstance(src_data.get("wire_folders"), dict):
                    dst.setdefault("wire_folders", {}).update(src_data["wire_folders"])
                if src_data.get("moved_folders"):
                    dst["moved_folders"] = sorted(
                        {*dst.get("moved_folders", ()), *src_data["moved_folders"]}
                    )

    # Track 91A: a scan root's token survives a merge only when every copy that
    # names the source agrees on it; a disagreement means no id (nothing mints).
    for src_name, dst in merged_sources.items():
        copies = []
        for m in sorted_manifests:
            if src_name not in m.get("sources", {}):
                continue
            ids = m["sources"][src_name].get("root_ids")
            copies.append(
                {
                    root: token
                    for root, token in ids.items()
                    if isinstance(root, str)
                    and isinstance(token, str)
                    and len(token) == 32
                    and manifest._ANCHOR_RE.fullmatch(token)
                }
                if isinstance(ids, dict)
                else {}
            )
        roots = set().union(*copies) if copies else set()
        agreed = {
            root: values.pop()
            for root in roots
            if len(values := {c.get(root) for c in copies}) == 1 and None not in values
        }
        if agreed:
            dst["root_ids"] = agreed

    merged["sources"] = merged_sources
    # Track 1B: the redundant top-level "files" mirror is not written by
    # this code (and `normalize_manifest` strips it on v2 passthrough), so
    # `merged` inherits whatever came via `dict(sorted_manifests[-1])`
    # above — which is always files-free post-normalize.

    # Merge tombstones additively too
    merged_tombstones: dict[str, dict] = {}
    for m in sorted_manifests:
        for path, info in m.get("tombstones", {}).items():
            existing = merged_tombstones.get(path)
            if existing is None or info.get("deleted_at", "") > existing.get("deleted_at", ""):
                merged_tombstones[path] = info
    merged["tombstones"] = merged_tombstones

    return merged


_SYNC_OUTPUT = ContextVar("sync_output", default=None)


@contextmanager
def _pause_sync_progress():
    state = _SYNC_OUTPUT.get()
    progress = state.get("progress") if state is not None else None
    paused = getattr(progress, "paused", None)
    if paused is None:
        yield
        return
    with paused():
        yield


def _count(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


def _has_mtime_only_changes_vs_remote(
    local_manifest: dict[str, Any],
    remote_sources: dict[str, Any],
    source_filter: str | None = None,
) -> bool:
    """True iff any file in `local_manifest` has identical sha256 but a
    STRICTLY-NEWER mtime versus the same file in `remote_sources`.

    Drives the manifest-republish leg of the resolve(local) fleet-propagation
    fix (v0.12.6). The v0.12.2 substantive-change gate skips `mm push` when
    no source has any `diff_files` change, and `diff_files` keys equality on
    sha256 alone. That gate is correct for "no bytes changed AND no metadata
    needs broadcasting" but wrong when the user just ran `mm resolve` and
    picked (l)ocal -- ``_bump_canonical_mtime_post_resolve`` bumped the mtime
    in-place, sha256 stayed the same, and the gate would silently swallow
    the new mtime. Result: the resolving machine breaks its local conflict loop
    but its peers never see its authoritative claim and the fleet stays divergent.

    **Forward-only invariant (load-bearing, Codex P2 catch).** Trips only on
    `local_mtime > remote_mtime`, NOT on `!=`. A push that downgrades the
    manifest's recorded mtime is a silent-skip hazard: a peer holding
    different bytes with a mtime between the old-remote and the downgraded
    value would now hit `local_mtime > remote_mtime` and SKIP the pull
    (where pre-downgrade it would have hit the conflict path). Downgrades
    happen on benign operations like `git checkout` / file-restore /
    `touch -t`, so the forward-only gate is required for correctness, not
    just safety.

    **Parse before compare (Codex P2 5th-pass catch).** ``load_manifest``
    does NOT type-check ``files[*].mtime`` -- a peer with a wrong-typed
    value (e.g. ``mtime: 1234``) or a non-canonical ISO spelling (``Z`` vs
    ``+00:00``) would either crash on a raw ``>`` string compare or
    lexically misorder otherwise-equal timestamps. Both sides parse through
    ``mtime_from_manifest(...).timestamp()`` (same path
    ``_restore_mtime_best_effort`` uses) and any parse failure on either
    side returns "no drift on this file" -- conservative: better to under-
    publish a metadata refresh than crash the gate.

    Files present only in local (`remote_info is None`) are skipped here --
    they're caught as `new` by the existing sha256 gate. Files with mismatched
    sha256 are also skipped -- caught as `modified`. We only fire on the
    intersection: same path, same content, strictly-newer local mtime.

    ``source_filter`` (optional) scopes the walk to a single named source,
    mirroring ``iter_source_diffs``'s same-named arg so callers like
    ``mm status --source <name>`` don't surface metadata-pending hints from
    other sources.
    """
    for src_name, src_data in local_manifest.get("sources", {}).items():
        if src_name == manifest.CODEX_MEMORY_SOURCE_NAME:
            # Track 157A: each codex-memory file has one writer and Codex
            # regenerates identical bytes with a fresh mtime; mtime-only drift
            # must not trigger a manifest republish.
            continue
        if source_filter is not None and src_name != source_filter:
            continue
        local_files = src_data.get("files", {})
        remote_src = remote_sources.get(src_name, {})
        remote_files = remote_src.get("files", {})
        for rel_path, local_info in local_files.items():
            remote_info = remote_files.get(rel_path)
            if remote_info is None:
                continue
            if local_info.get("sha256") != remote_info.get("sha256"):
                continue
            local_mt = local_info.get("mtime")
            remote_mt = remote_info.get("mtime")
            if not local_mt or not remote_mt:
                continue
            try:
                local_ts = mtime_from_manifest(local_mt).timestamp()
                remote_ts = mtime_from_manifest(remote_mt).timestamp()
            except (TypeError, ValueError, OverflowError, OSError):
                # Malformed mtime on either side (peer wrote `mtime: 1234`
                # int, or unparseable string). Conservative: treat as
                # non-drifting so we don't republish a manifest with garbage
                # the next push would just re-pull-and-skip.
                continue
            if local_ts > remote_ts:
                return True
    return False


def iter_source_diffs(
    local_manifest: dict,
    remote_sources: dict,
    *,
    source_filter: str | None = None,
    skip_unchanged: bool = False,
) -> Iterator[tuple[str, dict, dict, DiffResult]]:
    """Yield (src_name, src_data, remote_src, diff) per local source.

    Args:
      local_manifest: local manifest v2 with a "sources" dict.
      remote_sources: remote manifest's sources dict (`{}` if no remote).
      source_filter: if set, yield only this one source.
      skip_unchanged: if True, skip sources where `diff.has_changes` is False.
    """
    for src_name, src_data in local_manifest["sources"].items():
        if source_filter is not None and src_name != source_filter:
            continue
        remote_src = remote_sources.get(src_name, {"files": {}})
        diff = diff_files(src_data["files"], remote_src.get("files", {}))
        # Paths a gone or recreated scan root hides are not deletions (Track 91A).
        left_out = remote_src.get("left_out")
        if left_out and diff.deleted:
            diff = replace(diff, deleted=[p for p in diff.deleted if p not in left_out])
        if skip_unchanged and not diff.has_changes:
            continue
        yield src_name, src_data, remote_src, diff


@dataclass
class MintGuard:
    """What a push must not read as deleted (Track 91A).

    ``skip`` is every ``(source, path)`` that mints nothing. ``left_out`` is the
    part a gone, new or unreadable scan root explains, per source; ``reasons``
    names that root and why. A prior that recorded no token for a root (the first
    push after upgrading) is skipped silently. ``deleted_hashes`` holds the
    unambiguous full digest of the newest held version, or the prior version
    when no held version exists.
    """

    skip: set[tuple[str, str]] = field(default_factory=set)
    left_out: dict[str, set[str]] = field(default_factory=dict)
    reasons: dict[str, dict[str, str]] = field(default_factory=dict)
    folders: dict[tuple[str, str], str] = field(default_factory=dict)
    root_counts: dict[tuple[str, str], int] = field(default_factory=dict)
    deleted_hashes: dict[tuple[str, str], str] = field(default_factory=dict)

    @property
    def left_out_files(self) -> int:
        return sum(len(v) for v in self.left_out.values())

    def clause(self) -> str:
        """``3 files left out because /home/user/.claude/projects is new; run mm pull ...``."""
        if not self.left_out_files:
            return ""
        clauses = []
        for (src, root), folder in self.folders.items():
            count = self.root_counts[(src, root)]
            if not count:
                continue
            reason = self.reasons[src][root]
            state = "cannot be read" if reason == "unreadable" else f"is {reason}"
            remedy = (
                "restore read access" if reason == "unreadable" else "run mm pull to restore them"
            )
            clauses.append(
                f"{_count(count, 'file', 'files')} left out because "
                f"{safe_str(folder)} {state}; {remedy}"
            )
        return "; ".join(clauses) + "." if clauses else ""


def compute_mint_guard(
    local_manifest: dict,
    prior: dict | None,
    sources: list[dict[str, Any]],
    ledger: pullplan.Ledger | None,
    *,
    still_present: set[tuple[str, str]] | None = None,
    prior_accepted: bool = True,
) -> MintGuard:
    """Decide which absent prior paths are real deletions.

    A path mints only when the file's scan root is the same folder this machine
    last published (its token is unchanged) and the scan listed that folder.
    Anything below a gone, recreated, restored or unreadable root, a path under
    no scan root, a file still on disk, and a deletion this machine only
    followed all mint nothing. An unreadable ledger cannot rule out a followed
    deletion, and a recovered/merged prior was never accepted as-is: neither
    authorizes any new user-file deletion record. Newest held prefixes resolve
    only against full hashes in the prior entry and local peer bases; an
    unknown or ambiguous digest mints nothing.
    """
    guard = MintGuard(skip=set(still_present or ()))
    if prior is None:
        return guard
    known_hashes: dict[tuple[str, str, str], set[str]] = {}
    if ledger is not None and ledger.readable:
        for (_peer, name, rel), sha in ledger.bases.items():
            if is_content_hash(sha):
                known_hashes.setdefault((name, rel, sha[:16]), set()).add(sha)
    for cfg in sources:
        name = cfg.get("name")
        if not name or name in MM_INTERNAL_SOURCE_NAMES:
            continue
        entry = (prior.get("sources") or {}).get(name)
        if not isinstance(entry, dict) or not entry.get("files"):
            continue
        local_files = (local_manifest.get("sources") or {}).get(name, {}).get("files", {})
        absent = [p for p in entry["files"] if p not in local_files]
        if not absent:
            continue
        if not prior_accepted or ledger is None or not ledger.readable:
            guard.skip.update((name, rel) for rel in absent)
        base = Path(cfg["path"]).expanduser()
        ids = entry.get("root_ids") if isinstance(entry.get("root_ids"), dict) else {}
        status: dict[str, str] = {}
        anchorless = cfg.get("type") == "codex-memory" and not manifest.scan_roots(cfg)
        for rel in absent:
            if ledger is not None and ledger.newest_stamp(name, rel) is not None:
                guard.skip.add((name, rel))
                continue
            if anchorless:
                root_state = "unchanged"
                root = ""
            else:
                root = manifest.scan_root_for(cfg, rel)
                if root is None:
                    guard.skip.add((name, rel))
                    continue
                if root not in status:
                    status[root] = _root_status(base, root, ids.get(root))
                root_state = status[root]
            if root_state == "unchanged":
                if (name, rel) in guard.skip:
                    continue
                prior_sha = entry["files"][rel].get("sha256")
                held = ledger.newest_held(name, rel) if ledger is not None else None
                if held is None:
                    candidates = {prior_sha} if is_content_hash(prior_sha) else set()
                else:
                    candidates = set(known_hashes.get((name, rel, held), ()))
                    if is_content_hash(prior_sha) and prior_sha[:16] == held:
                        candidates.add(prior_sha)
                # Never substitute the last-published version for a newer held
                # version whose complete digest is unknown or ambiguous.
                if len(candidates) == 1:
                    guard.deleted_hashes[(name, rel)] = next(iter(candidates))
                else:
                    guard.skip.add((name, rel))
                continue
            guard.skip.add((name, rel))
            if root_state != "unanchored":
                guard.left_out.setdefault(name, set()).add(rel)
                guard.reasons.setdefault(name, {})[root] = root_state
                guard.folders.setdefault((name, root), str(base / root if root else base))
                guard.root_counts[(name, root)] = guard.root_counts.get((name, root), 0) + 1
    return guard


def _root_status(base: Path, root: str, recorded: object) -> str:
    """One of unchanged, unanchored (no token published), missing, unreadable or new."""
    if not isinstance(recorded, str):
        return "unanchored"
    folder = base / root if root else base
    if manifest.path_has_descendant_symlink(folder, base):
        return "missing"
    try:
        info = folder.stat()
    except FileNotFoundError:
        return "missing"
    except OSError:
        return "unreadable"
    if not stat.S_ISDIR(info.st_mode):
        return "missing"
    if not os.access(folder, os.R_OK | os.X_OK):
        return "unreadable"
    return "unchanged" if manifest.read_anchor(base, root) == recorded else "new"


def stamp_left_out(guard: MintGuard, *manifests: dict | None) -> None:
    """Attach the in-memory ``left_out`` sets (never serialized) the diffs read."""
    for m in manifests:
        if not m:
            continue
        for src, paths in guard.left_out.items():
            entry = (m.get("sources") or {}).get(src)
            if isinstance(entry, dict):
                entry["left_out"] = set(paths)


def observe_anchors(
    prior: dict | None,
    sources: list[dict[str, Any]],
    nested_roots: Mapping[str, Iterable[str]],
    *,
    local_manifest: dict | None = None,
) -> list[dict[str, Any]]:
    """Read pre-publication token state; diagnostic counters never authorize a mint."""
    observations = []
    for cfg in sources:
        name = cfg.get("name")
        if not name or name in MM_INTERNAL_SOURCE_NAMES:
            continue
        entry = ((prior or {}).get("sources") or {}).get(name) or {}
        ids = entry.get("root_ids") if isinstance(entry.get("root_ids"), dict) else {}
        local_files = (((local_manifest or {}).get("sources") or {}).get(name) or {}).get(
            "files", {}
        )
        absent_roots = {
            manifest.scan_root_for(cfg, rel)
            for rel in entry.get("files", {})
            if local_manifest is not None and rel not in local_files
        }
        base = Path(cfg["path"]).expanduser()
        for root in manifest.scan_roots(cfg):
            folder = base / root if root else base
            if root and manifest._under_skip_prefix(root, list(nested_roots.get(name, ()))):
                continue
            if manifest.path_has_descendant_symlink(folder, base):
                continue
            try:
                if not stat.S_ISDIR(folder.stat().st_mode) or not os.access(folder, os.W_OK):
                    continue
            except OSError:
                continue
            token = manifest.read_anchor(base, root)
            recorded = ids.get(root)
            pending = token is None or token != recorded
            known = (
                isinstance(recorded, str)
                and len(recorded) == 32
                and manifest._ANCHOR_RE.fullmatch(recorded)
            )
            state = (
                "absent" if root in absent_roots else "mismatch" if known and pending else "stable"
            )
            observations.append(
                {
                    "source": name,
                    "root": root,
                    "folder": str(folder),
                    "state": state,
                    "pending": pending,
                }
            )
    return observations


def publish_anchors(
    local_manifest: dict,
    sources: list[dict[str, Any]],
    nested_roots: Mapping[str, Iterable[str]],
) -> list[str]:
    """Write a fresh token into each scan root and record it; return unwritable folders.

    A publishing push renews every token, so a root restored from backup (which
    brings an older token back) mismatches. A missing or non-directory root is
    never created, and mm never writes into a nested checkout. A root that cannot
    be written has no id, so nothing under it mints.
    """
    unwritable: list[str] = []
    # Filesystem identity is only a per-call dedup key, never persisted. Aliased
    # sources must record the same generation for their one physical folder.
    published: dict[tuple[int, int], str] = {}
    for cfg in sources:
        name = cfg.get("name")
        if not name or name in MM_INTERNAL_SOURCE_NAMES:
            continue
        entry = (local_manifest.get("sources") or {}).get(name)
        if not isinstance(entry, dict):
            continue
        base = Path(cfg["path"]).expanduser()
        ids: dict[str, str] = {}
        for root in manifest.scan_roots(cfg):
            folder = base / root if root else base
            if root and manifest._under_skip_prefix(root, list(nested_roots.get(name, ()))):
                continue
            if manifest.path_has_descendant_symlink(folder, base):
                continue
            try:
                info = folder.stat()
                if not stat.S_ISDIR(info.st_mode):
                    continue
            except OSError:
                continue
            identity = (info.st_dev, info.st_ino)
            if identity in published:
                ids[root] = published[identity]
                continue
            token = secrets.token_hex(16)
            try:
                manifest.write_anchor(base, root, token)
            except (OSError, StorageError):
                unwritable.append(str(folder))
                continue
            ids[root] = token
            published[identity] = token
        if ids:
            entry["root_ids"] = ids
        else:
            entry.pop("root_ids", None)
    return unwritable


def stamp_ancestry(local_manifest: dict, prior: dict | None, ledger: pullplan.Ledger) -> None:
    """Add each changed file's ``from`` list: the versions this machine built it on.

    Newest first, at most 16 prefixes. An unchanged entry keeps the list it
    published before unless the held baseline moved since. ``mm-events`` publishes none.
    """
    for name, entry in (local_manifest.get("sources") or {}).items():
        if name in ledger.untracked:
            continue
        prior_files = (((prior or {}).get("sources") or {}).get(name) or {}).get("files") or {}
        for rel, info in (entry.get("files") or {}).items():
            head = pullplan.prefix(info.get("sha256"))
            old = prior_files.get(rel)
            baseline = ledger.newest_held(name, rel) if ledger.readable else None
            if (
                isinstance(old, dict)
                and old.get("sha256") == info.get("sha256")
                and baseline in (None, head)
            ):
                kept = pullplan.parse_from(old)
                if kept:
                    info["from"] = kept
                continue
            if not ledger.readable:
                continue
            chain = [h for h in ledger.ancestry_newest_first(name, rel) if h != head]
            old_head = pullplan.prefix(old.get("sha256")) if isinstance(old, dict) else None
            if old_head and old_head != head and old_head not in chain:
                chain.insert(0, old_head)
            if chain:
                info["from"] = chain[: pullplan.FROM_MAX]


def record_published(ledger: pullplan.Ledger, local_manifest: dict) -> None:
    """After a push, every published version is one this machine held; stamps clear."""
    if not ledger.readable:
        return
    for name, entry in (local_manifest.get("sources") or {}).items():
        for rel, info in (entry.get("files") or {}).items():
            sha = info.get("sha256")
            if isinstance(sha, str):
                ledger.hold(name, rel, sha)
                ledger.clear_stamps(name, rel)


@dataclass(frozen=True)
class ProjectFormState:
    """What a push does about the Claude project-name format (Track 90A).

    ``publish_new``: the local manifest has a ``claude`` entry, the codec is on and
    the own prior is marked or ``projects/`` can be listed, so the manifest is
    written with shared project names (byte 0x03).
    ``switch_held``: the first switch is owed but ``projects/`` cannot be listed, so
    this push stays on the old form and the next listed push switches.
    ``switch_due``: ``publish_new`` and the own prior is not yet marked, so the
    first push in the new form is owed even with no content change.
    ``republish_due``: the own prior is marked but records a folder other than
    the identity's current owner (a checkout moved), so the next push refreshes
    it. Both dues upload no content blob outside ``mm-events``, mint no
    tombstone, are not content changes and run no GC.
    """

    publish_new: bool
    switch_due: bool
    republish_due: bool
    switch_held: bool = False

    @property
    def due(self) -> bool:
        return self.switch_due or self.republish_due


def project_form_state(local_manifest: dict, own_prior: dict | None) -> ProjectFormState:
    """The one decision for push, its dry run and status. Reads no backend and no device."""
    entry = local_manifest.get("sources", {}).get("claude")
    prior_entry = ((own_prior or {}).get("sources") or {}).get("claude")
    marked = isinstance(prior_entry, dict) and prior_entry.get("wire_names") is True
    publish_new = isinstance(entry, dict) and projectid.enabled()
    switch_held = False
    if publish_new and not marked:
        # A first switch needs a listing: without one nothing owns a project, so its
        # deletion records would take home names its folder ignores once it returns.
        # Encoding reads this same index, so one listing decides both.
        idx = projectid.index()
        switch_held = idx is not None and not idx.listed
        publish_new = not switch_held
    return ProjectFormState(
        publish_new=publish_new,
        switch_due=publish_new and not marked,
        republish_due=publish_new
        and marked
        and bool(isinstance(prior_entry, dict) and prior_entry.get("moved_folders")),
        switch_held=switch_held,
    )


def encode_manifest(
    local_manifest: dict,
    *,
    wire_names: bool,
    passphrase: str,
    memory_kb: int,
    kept_wire_folders: Mapping[str, str] | None = None,
) -> bytes:
    """The one production path from a local manifest to its published bytes.

    With ``wire_names`` the ``claude`` entry is stamped, in place, with
    ``"wire_names": true`` and the ``wire_folders`` it published (so the sidecar
    keeps both), the Claude project folders are mapped to shared names on a copy,
    and the envelope's first byte is 0x03. Without, the old form is written as
    0x02. The marker is set exactly when the byte is 0x03.
    """
    if wire_names:
        entry = local_manifest["sources"]["claude"]
        entry["wire_names"] = True
        wire_manifest = manifest.manifest_to_wire(local_manifest)
        published = dict(wire_manifest["sources"]["claude"].get("wire_folders", {}))
        # A push that left files out keeps the folder owners it would drop, so a
        # ``@git-`` project still restores from a pull outside its checkout.
        for wire, folder in (kept_wire_folders or {}).items():
            published.setdefault(wire, folder)
        entry["wire_folders"] = published
        wire_manifest["sources"]["claude"]["wire_folders"] = dict(published)
        wire_manifest = manifest.codex_memory_to_wire(wire_manifest)
        data = serialize_manifest(wire_manifest)
    else:
        wire_manifest = manifest.codex_memory_to_wire(local_manifest)
        data = serialize_manifest(wire_manifest)
    return encrypt_manifest(data, passphrase, memory_kb, wire_names=wire_names)


def reconcile_recovered_prior(prior: dict | None) -> dict | None:
    """Apply the moved-checkout rule to a prior recovered from a sidecar or a merge.

    A sidecar's files sit under the folder recorded at its push, and a merged
    prior's also under the current owner: when those differ, or the identity has
    no owner now, both join the in-memory ``moved_folders``, so recovery mints
    no deletion either. So does every folder of a sidecar written from another
    Claude folder, or read while ``projects/`` cannot be listed. Its deletion
    records are respelled as a healthy load would spell them: a recorded folder
    follows its identity, and a carried ``@`` name goes to the local folder it
    names now.
    """
    entry = ((prior or {}).get("sources") or {}).get("claude")
    if not isinstance(entry, dict):
        return prior
    idx = projectid.index()
    if idx is None or idx.home_enc is None:
        return prior
    moved = set(entry.get("moved_folders") or ())
    respelled: dict[str, str] = {}
    recorded_folders = entry.get("wire_folders")
    for wire, recorded in (recorded_folders if isinstance(recorded_folders, dict) else {}).items():
        identity = projectid.wire_identity(wire) if isinstance(wire, str) else None
        owner = idx.owners.get(identity) if identity else None
        if isinstance(recorded, str) and recorded != owner:
            moved.add(recorded)
            if owner:
                moved.add(owner)
            respelled[recorded] = owner or wire
    base = entry.get("base_path")
    if not idx.listed or (isinstance(base, str) and base and base != idx.claude_real):
        for rel in entry.get("files") or ():
            if isinstance(rel, str) and (parts := manifest._split_project_key(rel)):
                moved.add(parts[0])
    if moved:
        entry["moved_folders"] = sorted(moved)

    def local_name(folder: str) -> str:
        if folder in respelled:
            return respelled[folder]
        if projectid.carries_a_deletion(folder):
            return manifest._marked_mapping({folder}, idx, idx.home_enc)[folder]
        return folder

    tombstones = prior.get("tombstones")
    if isinstance(tombstones, dict):
        prior["tombstones"] = manifest._remap_keys({}, tombstones, local_name)[1]
    return prior


def _name_only_adjusted(diff: DiffResult, remote_src: dict) -> DiffResult:
    """Drop a ``claude`` diff's name-only differences (Track 90A).

    A prior entry under an unplaceable (``@``) name, or under a moved folder,
    is a name that changed and not a file that was deleted; a local file with
    the same sha and subpath is not new.
    """
    moved = set(remote_src.get("moved_folders") or ())
    freed: dict[tuple[str, str], int] = {}
    deleted: list[str] = []
    prior_files = remote_src.get("files", {})
    for rel in diff.deleted:
        parts = manifest._split_project_key(rel)
        if parts and (projectid.unplaceable_reason(parts[0]) is not None or parts[0] in moved):
            pair = (parts[1], str(prior_files.get(rel, {}).get("sha256")))
            freed[pair] = freed.get(pair, 0) + 1
            continue
        deleted.append(rel)
    if len(deleted) == len(diff.deleted):
        return diff
    new: dict[str, dict] = {}
    for rel, info in diff.new.items():
        parts = manifest._split_project_key(rel)
        pair = (parts[1], str(info.get("sha256"))) if parts else None
        if pair is not None and freed.get(pair):
            freed[pair] -= 1
            continue
        new[rel] = info
    return DiffResult(new=new, modified=diff.modified, deleted=deleted, unchanged=diff.unchanged)


def iter_content_diffs(
    local_manifest: dict,
    remote_sources: dict,
    *,
    source_filter: str | None = None,
    skip_unchanged: bool = False,
) -> Iterator[tuple[str, dict, dict, DiffResult]]:
    """`iter_source_diffs` with the ``claude`` source's name-only differences removed."""
    for src_name, src_data, remote_src, diff in iter_source_diffs(
        local_manifest, remote_sources, source_filter=source_filter
    ):
        if src_name == "claude":
            diff = _name_only_adjusted(diff, remote_src)
        if skip_unchanged and not diff.has_changes:
            continue
        yield src_name, src_data, remote_src, diff


def content_counts(
    local_manifest: dict, remote_sources: dict, *, source_filter: str | None = None
) -> tuple[int, int, int]:
    """``(new, modified, deleted)`` file totals with name-only differences removed."""
    new = modified = deleted = 0
    for *_, diff in iter_content_diffs(
        local_manifest, remote_sources, source_filter=source_filter, skip_unchanged=True
    ):
        new += len(diff.new)
        modified += len(diff.modified)
        deleted += len(diff.deleted)
    return new, modified, deleted


def names_only_change(local_manifest: dict, remote_sources: dict) -> bool:
    """True when the ``claude`` diff differs only in project names (a rename)."""
    raw = next(iter_source_diffs(local_manifest, remote_sources, source_filter="claude"), None)
    if raw is None or not raw[3].has_changes:
        return False
    adjusted = next(
        iter_content_diffs(local_manifest, remote_sources, source_filter="claude"), None
    )
    return adjusted is not None and not adjusted[3].has_changes


@dataclass
class ProjectNameReport:
    """What a set of peer manifests holds that this machine cannot place (Track 90A).

    ``old_form``: files per device withheld as another home's path names from a
    peer still on the old form. ``not_placed``: ``@git-`` wire folder -> device
    -> subpaths, for projects whose checkout is not on this machine.
    ``superseded``: ``@home`` / ``@lit-`` folder -> device -> subpaths, stale
    copies of a project that is real here (never applied, never deleted).
    Counts are files, once per ``(wire folder, subpath)`` across devices.
    """

    old_form: dict[str, int] = field(default_factory=dict)
    not_placed: dict[str, dict[str, set[str]]] = field(default_factory=dict)
    superseded: dict[str, dict[str, set[str]]] = field(default_factory=dict)
    # Devices with any name withheld here: their conflict copies stay, because one
    # may be the only manifest naming memory this pull did not apply.
    withheld: set[str] = field(default_factory=set)

    @staticmethod
    def _once(table: dict[str, dict[str, set[str]]]) -> int:
        return sum(len(set().union(*by_device.values())) for by_device in table.values())

    @property
    def not_placed_files(self) -> int:
        return self._once(self.not_placed)

    @property
    def not_placed_projects(self) -> int:
        return len(self.not_placed)


def project_name_report(manifests: Mapping[str, dict | None]) -> ProjectNameReport:
    """Classify the ``claude`` project folders of decoded peer manifests by wire name."""
    report = ProjectNameReport()
    for device_id, peer in manifests.items():
        entry = ((peer or {}).get("sources") or {}).get("claude")
        if not isinstance(entry, dict):
            continue
        for rel in entry.get("files") or ():
            parts = manifest._split_project_key(rel) if isinstance(rel, str) else None
            if parts is None:
                continue
            reason = projectid.unplaceable_reason(parts[0])
            if reason is not None:
                report.withheld.add(device_id)
            if reason == "old_form":
                # A marked entry has switched: these names come from its stale
                # conflict copy, and no remedy on that machine would clear them.
                if entry.get("wire_names") is not True:
                    report.old_form[device_id] = report.old_form.get(device_id, 0) + 1
            elif reason in ("unplaced", "superseded"):
                table = report.not_placed if reason == "unplaced" else report.superseded
                table.setdefault(parts[0], {}).setdefault(device_id, set()).add(parts[1])
    return report


def _home_relative_path(path: Path) -> str:
    """Render ``path`` as ``~/...`` when it sits under $HOME."""
    try:
        resolved = path.expanduser()
        home = Path.home()
        try:
            return "~/" + resolved.relative_to(home).as_posix()
        except ValueError:
            return str(resolved)
    except OSError:
        return str(path)


def _resolve_all_configured_sources(config: dict) -> list[dict[str, Any]]:
    """Return the resolution-time view of configured sources, BYPASSING the
    [sync].disabled_sources filter. Include receive-only Codex memory.

    Used by `mm sources` so the table can show disabled rows alongside
    active ones with an Enabled column. Resolve the same source configuration
    while treating its missing Codex home as an empty local publication.
    """
    sync = dict(config.get("sync", {}) or {})
    sync["disabled_sources"] = []
    config_no_disable = {**config, "sync": sync}
    resolution = _config_module.resolve_sources(config_no_disable)
    return [
        src
        for src in resolution.selected
        if src in resolution.available
        or src["name"] in ("codex", manifest.CODEX_MEMORY_SOURCE_NAME)
    ]


def _both_streams_are_terminals() -> bool:
    """Return True when both stdin and stdout are attached to a terminal."""
    try:
        return _stdin_is_terminal() and sys.stdout is not None and sys.stdout.isatty()
    except (OSError, ValueError):
        return False


def ask_yes_no(prompt: str, *, default: bool) -> bool:
    """Ask a unified yes/no question with explicit [y/n] and Enter default.

    Renders ``<prompt> [y/n] (Enter = y)`` or ``<prompt> [y/n] (Enter = n)``.
    Accepts ``y``, ``yes``, ``n``, ``no`` in any case; Enter takes ``default``;
    any other input prints a one-line hint naming what Enter does and re-asks.
    Raises ``typer.Abort`` on EOF/Ctrl-C.
    """
    default_token = "y" if default else "n"
    default_word = "yes" if default else "no"
    full_prompt = f"{prompt} [y/n] (Enter = {default_token})"
    while True:
        try:
            raw = typer.prompt(full_prompt, default=default_token, show_default=False)
        except (OSError, ValueError):
            raise typer.Abort() from None
        choice = raw.strip().lower()
        if not choice:
            return default
        if choice in ("y", "yes"):
            return True
        if choice in ("n", "no"):
            return False
        console.print(f"  Answer y or n; Enter means {default_word} here.")


def _prompt_source_toggle(
    source: dict[str, Any], *, current_state: bool, detected: bool | None = None
) -> bool:
    """One yes/no confirm for a single source.

    Single source of truth for the prompt copy and default rule. Used
    by `_prompt_sources` (init flow) and `reconfigure_sources` (eng-review
    D5). `current_state` is the default answer:
      - init: whether the source has a qualifying on-disk tree
      - reconfigure: existing consent, or detected state on legacy config
    """
    name = source["name"]
    path_str = str(source.get("path", ""))
    if path_str:
        if detected is None:
            detected = _source_path_is_detected(source)
        detection_label = "detected" if detected else "not detected"
        prompt = f"Sync '{name}' source at {path_str}? ({detection_label})"
    else:
        prompt = f"Sync '{name}' source?"
    return ask_yes_no(prompt, default=current_state)


def _source_path_is_detected(source: dict[str, Any]) -> bool:
    """Return whether a source has the on-disk state that warrants a yes default.

    Grok detection requires at least one hardcoded customization directory
    (``skills/``, ``commands/``, ``rules/``), and Muse detection requires at
    least one non-excluded regular file inside its real ``memory/`` directory.
    Antigravity's default source is also detected by its separate local
    conversations root. Custom paths use their own existence.
    """
    path_str = str(source.get("path", ""))
    if not path_str:
        return False
    root = Path(path_str).expanduser()
    if source.get("type") == "grok" or source.get("name") == "grok":
        return _config_module.grok_customization_dirs_exist(root)
    if source.get("type") == "muse" or source.get("name") == "muse":
        return _config_module.muse_memory_dir_exists(root)
    if source.get("type") == "codex-memory" or source.get("name") == "codex-memory":
        mem_dir = manifest.codex_memory_dir_name(root)
        try:
            return stat.S_ISDIR((root / mem_dir).lstat().st_mode)
        except OSError:
            return False
    if source.get("name") == "agy" and path_str == _config_module.DEFAULT_AGY_DIR:
        from mind_meld import host_usage as _host_usage

        return root.exists() or _host_usage.agy_sessions_root().exists()
    return root.exists()


SYNCTHING_GUIDE_HEADING = "Configuring Syncthing yourself"


def _syncthing_start_command(platform: str | None = None) -> str:
    """Return the platform command that starts Syncthing at login."""
    target = sys.platform if platform is None else platform
    if target == "darwin":
        return "brew services start syncthing"
    return "systemctl --user enable --now syncthing.service"


def _has_valid_device_id_check_digits(device_id: str) -> bool:
    """Return True when every 14-char group of ``device_id`` passes Luhn-32."""
    return syncthing.has_valid_device_id_check_digits(device_id)


def _normalize_device_id(raw: str) -> str:
    """Trim, upper-case and hyphenate a 56-character dashless Syncthing device ID."""
    candidate = raw.strip().upper()
    if "-" not in candidate and len(candidate) == 56:
        candidate = "-".join(candidate[i : i + 7] for i in range(0, 56, 7))
    return candidate


def _device_id_problem(candidate: str, local_id: str | None) -> str | None:
    """Return the validation failure reason for a normalized device ID, or None."""
    if not syncthing.is_device_id(candidate):
        return "expected 8 groups of 7 base32 characters"
    if not _has_valid_device_id_check_digits(candidate):
        return "check digit mismatch"
    if local_id is not None and candidate == local_id:
        return "that is this machine's own device ID"
    return None


def _compute_recommended_excludes_diff(
    sources: list[dict],
) -> list[tuple[str, list[str], list[str]]]:
    """For each user-configured source, compute the missing recommended globs.

    Returns [(source_name, missing_globs, current_globs)] only for sources
    that (a) match a DEFAULT_SOURCES entry by name AND (b) the default
    declares `exclude_patterns` AND (c) at least one default glob is absent
    from the user's current list. Idempotent: a source already containing
    every recommended glob is omitted.
    """
    diffs: list[tuple[str, list[str], list[str]]] = []
    for src in sources:
        default = get_default_source(src.get("name", ""))
        if default is None:
            continue
        recommended = default.get("exclude_patterns") or []
        if not recommended:
            continue
        current: list[str] = list(src.get("exclude_patterns") or [])
        missing = [p for p in recommended if p not in current]
        if missing:
            diffs.append((src["name"], missing, current))
    return diffs


def _compute_recommended_includes_diff(
    sources: list[dict],
) -> list[tuple[str, list[str], list[str] | None]]:
    """Sources whose default `include_patterns` the config lacks or has outgrown.

    Unlike exclude globs, a partial allowlist is a different allowlist, so
    migration fires only when the key is absent or the present list equals,
    as a set, a previous default in `config.RETIRED_DEFAULT_INCLUDE_PATTERNS`
    that the current default replaced, and then proposes the default list
    wholesale. Any other present list, even an empty one, is the user's
    choice; deleting the key brings the prompt back, mirroring recommended
    excludes.
    Returns [(source_name, default_patterns, replaced)]: `replaced` is None
    for an absent key and the list the config holds today otherwise.
    """
    diffs: list[tuple[str, list[str], list[str] | None]] = []
    for src in sources:
        if src.get("type") != "generic":
            continue
        default = get_default_source(src.get("name", ""))
        if default is None:
            continue
        recommended = default.get("include_patterns") or []
        if not recommended:
            continue
        if "include_patterns" not in src:
            diffs.append((src["name"], list(recommended), None))
            continue
        present = src["include_patterns"]
        if not isinstance(present, list) or not all(isinstance(p, str) for p in present):
            continue
        retired = _config_module.RETIRED_DEFAULT_INCLUDE_PATTERNS.get(src["name"], ())
        if set(present) != set(recommended) and frozenset(present) in retired:
            diffs.append((src["name"], list(recommended), list(present)))
    return diffs


def _config_missing_recommended_excludes(config: dict) -> list[str]:
    """Names of explicit `[[sync.sources]]` entries missing recommended excludes.

    Also covers sources missing a recommended `include_patterns` allowlist:
    one migration signal drives the status breadcrumb, the auto-command
    breadcrumb and the interactive prompt, and `mm migrate-config` applies
    both halves. Returns [] when there's no explicit `sync.sources` array
    (legacy claude_dir-only configs and bare configs use DEFAULT_SOURCES
    verbatim, which already includes the recommended patterns — nothing to
    migrate).
    """
    sources = config.get("sync", {}).get("sources")
    if not sources:
        return []
    names = [name for name, _missing, _current in _compute_recommended_excludes_diff(sources)]
    for name, _patterns, _replaced in _compute_recommended_includes_diff(sources):
        if name not in names:
            names.append(name)
    return names


def _autorun_breadcrumb_path() -> Path:
    """`last-autorun.json` next to the recovery sidecar.

    Resolves `sidecar.SIDECAR_DIR` at call time so tests that monkeypatch
    the source constant get full isolation.
    """
    return sidecar.SIDECAR_DIR / "last-autorun.json"


_AUTORUN_VERBS = ("push", "pull")


def _normalize_autorun_breadcrumbs(payload: object) -> dict[str, dict]:
    """Return the valid per-verb entries from current or legacy payload."""
    if not isinstance(payload, dict):
        return {}
    keyed: dict[str, dict] = {}
    for verb in _AUTORUN_VERBS:
        entry = payload.get(verb)
        if isinstance(entry, dict) and "outcome" in entry:
            keyed[verb] = entry
    if keyed:
        return keyed
    verb = payload.get("verb")
    if verb in _AUTORUN_VERBS and "outcome" in payload:
        entry = {k: v for k, v in payload.items() if k != "verb"}
        return {verb: entry}
    return {}


DRY_RUN_COMPLETE = "Dry run complete. Nothing was changed except the local lock file."


DRY_RUN_COMPLETE_LOCK_FREE = "Dry run complete. Nothing was changed."


DRY_RUN_REFUSAL = " Nothing was changed except the local lock file (dry run)."


def _make_manifest_validator(passphrase: str, memory_kb: int) -> Callable[[Path], bool]:
    """Return a predicate that accepts `path` only if it decrypts AND
    deserializes as a Mind Meld manifest.

    Used by find_conflict_copies / delete_conflict_copies in storage/local.py
    to reject bogus siblings (random files whose name happens to match the
    iCloud or Dropbox rename pattern). Without this, `_fetch_remote_manifest`
    can spuriously flip status=missing → status=corrupt when the user drops
    a stray file into manifests/<device>/.

    Catches the same exception set as _fetch_remote_manifest's inline
    decrypt/deserialize (see cli.py:197) so the definitions of "valid" agree.
    OSError is included to cover TOCTOU (the file disappears mid-read because
    iCloud sync removed it) — the candidate is simply treated as "not a real
    conflict" rather than crashing the caller.
    """

    def is_valid(path: Path) -> bool:
        try:
            enc_data = path.read_bytes()
        except OSError:
            # File vanished mid-scan (iCloud sync race). Treat as "not a
            # conflict" — caller skips it, next fetch will re-evaluate.
            return False
        # Cheap magic-byte shortcut before paying Argon2. Non-Mind-Meld
        # files (stray backups, user scratch files) bail out in ~1ms
        # instead of ~200-500ms per candidate.
        if not enc_data or enc_data[0] not in (FORMAT_VERSION, MANIFEST_FORMAT_VERSION):
            return False
        try:
            plain = decrypt_manifest(enc_data, passphrase, memory_kb)
            deserialize_manifest(plain)
            return True
        except Exception:
            # Defense in depth: a single malformed candidate (e.g., stale
            # passphrase after `mm init`, corrupt ciphertext, unexpected
            # argon2 error) must never crash the whole recovery sweep.
            return False

    return is_valid


def _incoming_nested_roots(
    sources: list[dict[str, Any]], manifests: Iterable[dict | None]
) -> dict[str, list[str]]:
    """Map source name -> local checkout roots above incoming peer files and tombstones."""
    incoming: dict[str, set[str]] = {}
    for peer in manifests:
        if peer is None:
            continue
        for name, data in peer.get("sources", {}).items():
            incoming.setdefault(name, set()).update(data.get("files", {}))
        for key in peer.get("tombstones", {}):
            if not isinstance(key, str):
                continue
            name, rel = key.split(":", 1) if ":" in key else ("claude", key)
            incoming.setdefault(name, set()).add(rel)
    out: dict[str, list[str]] = {}
    for src in sources:
        if roots := manifest.nested_repo_roots_for_paths(src, incoming.get(src["name"], ())):
            out[src["name"]] = roots
    return out


def _recover_prior_manifest(
    fetch: ManifestFetch,
    backend: LocalBackend,
    device_id: str,
    passphrase: str,
    memory_kb: int,
    *,
    dry_run: bool = False,
) -> dict | None:
    """Resolve a prior-state manifest for tombstone generation.

    Called by _push_core after fetching THIS device's remote manifest.
    Returns the manifest to pass to `generate_tombstones` as `remote_manifest`.

    Recovery chain:
      1. status == "ok"       → return the fetched manifest (normal path).
      2. status == "missing"  → return None (first push; no prior state is
                                 the correct answer, tombstones will be empty).
      3. status == "corrupt"  → try sidecar (fresh-deletion-preserving);
                                 then peer fallback (propagated tombstones
                                 only); then _error with recovery steps.
      4. status == "missing" with `vanished` (Track 87A: the manifest was
                                 there and a sync tool is replacing it) →
                                 the same chain as corrupt, because a writer
                                 that read it as a first push would drop this
                                 device's tombstones.

    An "ok" built only from conflict copies may predate this device's latest
    deletions, so it is merged with the sidecar to keep their tombstones.

    Raises typer.Exit(1) via _error() when corrupt + no sidecar + no peers.
    """
    if fetch.is_ok and not fetch.conflict_copies_only:
        return fetch.manifest
    if fetch.is_ok:
        # The returned prior (tombstones, source retention, nested-checkout
        # freeze) gains the last accepted push's records; blob diffs still
        # compare against fetch.manifest alone.
        sidecar_manifest = sidecar.read(device_id)
        if sidecar_manifest is not None:
            manifest.codex_memory_from_wire(sidecar_manifest, recovered_local=True)
        rewrite = "mm push would rewrite it" if dry_run else "rewriting it"
        if sidecar_manifest is None:
            msg = (
                "this device's manifest is held only by conflict copies and no usable "
                f"local sidecar exists; {rewrite} from local files with those copies "
                "as the deletion baseline. Recent local deletions may be lost — verify "
                "no files have resurrected."
            )
        else:
            msg = (
                "this device's manifest is held only by conflict copies; "
                f"{rewrite} from local files, keeping deletion records from the "
                "local sidecar."
            )
        # Rewriting a manifest from conflict copies is data-at-risk work;
        # always surface to stderr, including under autopush.
        _warning(msg)
        if sidecar_manifest is None:
            return fetch.manifest
        return reconcile_recovered_prior(_merge_manifests([fetch.manifest, sidecar_manifest]))
    if fetch.status == "missing" and not fetch.vanished:
        return None

    # status == "corrupt", or "missing" because the manifest vanished mid-read.
    what = "corrupt" if fetch.status == "corrupt" else "unreadable (still arriving from sync)"
    sidecar_manifest = sidecar.read(device_id)
    if sidecar_manifest is not None:
        msg = (
            f"remote manifest {what}; recovered prior state from local "
            f"sidecar ({sidecar.sidecar_path()})."
        )
        # Load-bearing: silently swallowing a corrupt-manifest recovery
        # in autopush leaves the user with no signal that storage is
        # degrading. Always surface to stderr.
        _warning(msg)
        return reconcile_recovered_prior(
            manifest.codex_memory_from_wire(sidecar_manifest, recovered_local=True)
        )

    # No sidecar — try peer fallback
    peer_tombstones = _collect_peer_tombstones(backend, device_id, passphrase, memory_kb)
    if peer_tombstones:
        msg = (
            f"remote manifest {what} and no local sidecar; recovered "
            f"{len(peer_tombstones)} tombstone(s) from peer device(s). "
            "Recent local deletions may be lost — verify no files have "
            "resurrected."
        )
        # Load-bearing: peer-fallback recovery is the riskiest branch
        # (recent deletions can be lost). Must reach the user even in
        # autopush.
        _warning(msg)
        # Synthetic prior manifest: no prior file list (so fresh-deletion
        # detection is disabled — we have no basis for it), but the
        # carry-forward loop in generate_tombstones() preserves these.
        return {"sources": {}, "tombstones": peer_tombstones}

    # Nothing to recover from — refuse rather than silently drop tombstones.
    suffix = " Nothing was changed except the local lock file (dry run)." if dry_run else ""
    remedy = (
        "Run 'mm status' to inspect storage state, then 'mm init' if storage is unrecoverable."
        if fetch.status == "corrupt"
        else "Wait for the sync to finish, then run 'mm push' again."
    )
    _error(
        f"remote manifest {what}, no local sidecar, and no peer manifests "
        f"available for recovery. {remedy} Pushing now would "
        "erase this device's deletion records across your fleet." + suffix
    )
    return None  # unreachable; _error raises


def _require_left_out_restorable(
    guard: MintGuard,
    prior: dict | None,
    backend: LocalBackend,
    device_id: str,
    passphrase: str,
    memory_kb: int,
    *,
    max_file_size: int,
    own_snapshot_available: bool,
    case_insensitive: bool = False,
) -> None:
    """Keep the last published brain documents unless ordinary pull can restore them."""
    source = manifest.AGY_BRAIN_SOURCE_NAME
    missing = guard.left_out.get(source)
    if not missing or prior is None:
        return

    try:
        inventory = _devices_module.inventory_devices(backend)
    except (OSError, MindMeldError):
        inventory = _devices_module.DeviceInventory()
    pullable_peers = {device["device_id"] for device in inventory.valid} - {device_id}
    peer_manifests = {}
    # Like pull, read deletion records from recently vanished device entries
    # but only use registered peers for file recovery.
    for peer_id in sorted(pullable_peers.union(inventory.vanished) - {device_id}):
        with suppress(OSError, MindMeldError):
            fetched = _fetch_remote_manifest(backend, peer_id, passphrase, memory_kb)
            if fetched.is_ok and fetched.manifest is not None:
                peer_manifests[peer_id] = fetched.manifest

    manifests = {**peer_manifests, device_id: prior}
    tombstones = collect_tombstones(list(manifests), manifests.get)
    prior_files = prior["sources"][source]["files"]
    settled_deletions = {
        rel
        for rel in missing
        if is_content_hash(digest := prior_files[rel].get("sha256"))
        and tombstones.get(f"{source}:{rel}", {}).get("sha256") == digest
    }
    unverified = missing - settled_deletions
    # Keep the omission out of the content diff and omit its recovery notice.
    guard.root_counts[(source, "")] -= len(settled_deletions)
    dropped_by_case: set[str] = set()
    if case_insensitive and unverified:
        seen_by_fold: dict[str, set[str]] = {}
        for peer_id, peer in peer_manifests.items():
            if peer_id not in pullable_peers:
                continue
            for rel_path in peer.get("sources", {}).get(source, {}).get("files", {}):
                if manifest.agy_brain_path_allowed(rel_path) and not manifest._is_excluded(
                    rel_path
                ):
                    seen_by_fold.setdefault(rel_path.casefold(), set()).add(rel_path)
        for paths in seen_by_fold.values():
            if len(paths) > 1:
                dropped_by_case.update(sorted(paths)[1:])
    for peer_id, peer in peer_manifests.items():
        if peer_id not in pullable_peers:
            continue
        peer_files = peer.get("sources", {}).get(source, {}).get("files", {})
        for rel in sorted(unverified.intersection(peer_files)):
            if (
                rel in dropped_by_case
                or not manifest.agy_brain_path_allowed(rel)
                or manifest._is_excluded(rel)
                or is_tombstoned(source, rel, tombstones)
            ):
                continue
            info = prior_files[rel]
            digest = info.get("sha256")
            size = info.get("size")
            if (
                not is_content_hash(digest)
                or peer_files[rel].get("sha256") != digest
                or type(size) is not int
                or not 0 <= size <= max_file_size
            ):
                continue
            try:
                # Allow for gzip overhead and the encryption envelope.
                encrypted = backend.get_bounded(
                    blob_key(peer_id, digest), max_bytes=2 * size + 65_536
                )
                data = crypto.decrypt(
                    encrypted, passphrase, memory_kb=memory_kb, max_plaintext_bytes=size
                )
            except (OSError, MindMeldError, ValueError):
                continue
            if hashlib.sha256(data).hexdigest() == digest:
                unverified.remove(rel)
        if not unverified:
            break

    if not unverified:
        return
    suppressed = {
        rel
        for rel in unverified
        if rel in dropped_by_case or is_tombstoned(source, rel, tombstones)
    }
    next_action = "Restore the documents from a recovery copy or backup, then run mm push."
    if own_snapshot_available and unverified - suppressed:
        command = f"mm pull --from {shlex.quote(device_id)} --source {source}"
        next_action = f"Recover from this device's published snapshot with '{command}'."
        if suppressed:
            next_action += " Restore any remaining documents from a recovery copy or backup."
    raise SnapshotError(
        snapshot_refusal(
            source=source,
            rel_path=next(iter(unverified)) if len(unverified) == 1 else None,
            problem=f"has {_count(len(unverified), 'omitted document', 'omitted documents')} "
            "with no verified peer copy",
            next_action=next_action,
        )
    )


def _collect_peer_tombstones(
    backend: LocalBackend, my_device_id: str, passphrase: str, memory_kb: int
) -> dict[str, dict[str, str]]:
    """Aggregate tombstones from all peer devices. Returns {} if none.

    `list_devices` can fail if the storage layer raises (permissions, I/O) or
    if the devices-directory read itself errors. We swallow those specifically
    so recovery can fall through to "refuse" rather than crashing mid-recovery.
    Unexpected exceptions propagate — we don't want to mask bugs here.
    """
    try:
        devices = _list_devices_warn(backend)
    except (OSError, MindMeldError):
        return {}

    peer_manifests: dict[str, dict | None] = {}
    for d in devices:
        did = d["device_id"]
        if did == my_device_id:
            continue
        # Per-peer try/except — one flaky peer must not abort recovery.
        try:
            peer_fetch = _fetch_remote_manifest(backend, did, passphrase, memory_kb)
            if peer_fetch.is_ok and peer_fetch.manifest is not None:
                confined, _ = manifest.confine_codex_memory(peer_fetch.manifest, did)
                peer_manifests[did] = confined
            else:
                peer_manifests[did] = None
        except (OSError, MindMeldError):
            peer_manifests[did] = None

    if not peer_manifests:
        return {}

    tombstones = collect_tombstones(
        list(peer_manifests.keys()),
        lambda did: peer_manifests.get(did),
    )
    # Even legitimate Codex memory records from peers have other publishers'
    # prefixes. The own codec would drop all of them, so they cannot establish
    # that this device has a usable prior for corrupt-manifest recovery.
    return {
        key: info
        for key, info in tombstones.items()
        if not key.startswith(f"{manifest.CODEX_MEMORY_SOURCE_NAME}:")
    }


def load_ledger(peer_ids: Iterable[str] | None) -> tuple[pullplan.Ledger, BaseException | None]:
    """Read the pull ledger. An unreadable table gives an unreadable ledger.

    An absent database, or a v1 database without the tables, is a normal empty
    ledger: that is a fresh machine. Anything else means nothing counts as held,
    so today's rule runs and nothing deletes; the caller reports the cause.
    ``None`` loads all peer bases so push can resolve a held prefix to a full hash.
    """
    untracked = frozenset(_config_module.MM_INTERNAL_SOURCE_NAMES)
    try:
        with statedb.connect(read_only=True) as conn:
            bases: dict[tuple[str, str, str], str] = {}
            if peer_ids is None:
                bases = statedb.read_all_peer_bases(conn)
            else:
                for peer in peer_ids:
                    for (source, path), sha in statedb.read_peer_bases(conn, peer).items():
                        bases[(peer, source, path)] = sha
            seen = statedb.read_seen(conn)
    except (statedb.StateDBError, OSError) as exc:
        return pullplan.Ledger(readable=False, untracked=untracked), exc
    return pullplan.Ledger(bases, seen, untracked=untracked), None


# Above this many files one pull flushes with a single os.sync() on Linux, where
# a per-file fsync is a real device flush. [estimated threshold]
LINUX_SYNC_THRESHOLD = 500


def flush_ledger_files(
    ledger: pullplan.Ledger, *, on_error: Callable[[Path, OSError], None] | None = None
) -> float:
    """Flush each file a settled row describes; a row whose file cannot be flushed is dropped.

    A base must never be more durable than its bytes: after a power loss, damaged
    bytes with a base equal to the remote would read as a local edit. Returns the
    seconds spent (``--verbose`` prints it). ``on_error`` receives each file
    whose durability could not be established, after its unsafe rows are dropped.
    """
    started = time.monotonic()
    total = sum(len(paths) for paths in ledger.flush_paths.values())
    if sys.platform != "darwin" and total > LINUX_SYNC_THRESHOLD:
        try:
            os.sync()
        except OSError as exc:
            for key, paths in list(ledger.flush_paths.items()):
                ledger.discard(*key)
                if on_error is not None:
                    for path in paths:
                        on_error(path, exc)
        return time.monotonic() - started
    for key, paths in list(ledger.flush_paths.items()):
        for path in paths:
            try:
                fsutil.fsync_file(path)
            except OSError as exc:
                ledger.discard(*key)
                if on_error is not None:
                    on_error(path, exc)
    return time.monotonic() - started


def commit_ledger(ledger: pullplan.Ledger) -> BaseException | None:
    """Write the ledger's uncommitted rows in one transaction; return the failure, if any.

    A busy, too-new, corrupt or full database records nothing and fails no sync;
    the next pull re-derives what was dropped.
    """
    if not ledger.readable or not ledger.dirty:
        return None
    seen = [
        (source, path, head, kind, when, by)
        for (source, path, head), (kind, when, by) in ledger.new_seen.items()
    ]
    try:
        with statedb.connect(read_only=False) as conn, statedb.transaction(conn):
            statedb.commit_ledger(
                conn,
                bases=ledger.new_bases,
                drop_bases=ledger.drop_bases,
                seen=seen,
                unstamp=ledger.unstamp,
                now_us=ledger.now_us,
                drop_seen=ledger.drop_seen,
            )
    except (statedb.StateDBError, OSError) as exc:
        return exc
    ledger.mark_committed()
    return None


def ledger_cause(exc: BaseException | None) -> str | None:
    """A stable word for why the ledger could not be read or written."""
    if exc is None:
        return None
    for cls, word in (
        (statedb.StateDBBusy, "busy"),
        (statedb.StateDBTooNew, "too-new"),
        (statedb.StateDBCorrupt, "corrupt"),
        (statedb.StateDBHotJournal, "interrupted"),
        (statedb.StateDBUnavailable, "unavailable"),
    ):
        if isinstance(exc, cls):
            return word
    return "unreadable"


def _cleanup_conflict_copies(
    backend: LocalBackend, device_id: str, passphrase: str, memory_kb: int
) -> int:
    """Delete conflict copies for a device's manifest.

    Call ONLY from mutating operations (push, pull) after the manifest
    has been successfully used. Never from status, diff, gc, or dry-run.

    A validator predicate (decrypt + deserialize_manifest) gates deletion:
    candidates whose name matches the iCloud/Dropbox rename patterns but
    which don't deserialize as Mind Meld manifests are left on disk with
    a stderr warning. Only real manifest conflict copies are removed.
    """
    mkey = manifest_key(device_id)
    is_valid = _make_manifest_validator(passphrase, memory_kb)
    return backend.delete_conflict_copies(mkey, is_valid)


def _print_apply_warning(message: str) -> None:
    """A dead stderr must not turn a contained failure into a batch failure."""
    with _pause_sync_progress():
        try:
            print(message, file=sys.stderr)
        except OSError:
            pass


# ── push ──────────────────────────────────────────────────────────────


def _console_is_terminal() -> bool:
    """True only when console writes to a live terminal fd (not FORCE_COLOR on a pipe)."""
    try:
        return bool(console.is_terminal and console.file.isatty())
    except (Exception, SystemExit):
        return False


class _SyncProgress:
    """Transient terminal spinner and counter display for push, pull, and mm update.

    The one transient, terminal-only progress display for attended push/pull and
    installer steps (through `_installer_progress`), with a 100ms ticker thread,
    display-failure isolation, and `transient=True` so the working line clears
    before warnings, prompts, or the final outcome line.
    """

    def __init__(
        self, *, enabled: bool, delay: float | None = None, include_elapsed: bool = False
    ) -> None:
        self._enabled = enabled
        self._delay = delay
        self._lock = threading.RLock()
        self._progress: Progress | None = None
        self._task: Any = None
        self._stop_ticking: threading.Event | None = None
        self._ticker: threading.Thread | None = None
        self._state = updateprogress.UpdateProgress("")
        self._batch_phase = ""
        self._batch_unit = ""
        self._batch_completed = 0
        self._batch_total = 0
        self._pause_depth = 0
        self._stopped = False
        self._started_at: float | None = None
        self._phase_started_at = time.monotonic()
        self._show_percent = True
        self._include_elapsed = include_elapsed
        self._last_render_at = 0.0
        self._note = ""
        self._hold_phase_timer_depth = 0

    def _can_draw(self) -> bool:
        # A closed/replaced stdout makes isatty() raise; that is a display
        # failure, never a sync failure.
        return self._enabled and not self._stopped and _console_is_terminal()

    def _delay_elapsed_locked(self) -> bool:
        delay = _SYNC_PROGRESS_DELAY_SECONDS if self._delay is None else self._delay
        return self._started_at is not None and time.monotonic() - self._started_at >= delay

    def _format_detail_locked(self, state: updateprogress.UpdateProgress, now: float) -> str:
        count = ""
        if state.total and state.completed is not None:
            count = (
                f"{100 * state.completed / state.total:.1f}% {state.detail}".rstrip()
                if self._show_percent
                else state.detail.rstrip()
            )
        base = " ".join(part for part in (self._note, count) if part)
        if not self._include_elapsed:
            return base
        elapsed = max(0.0, now - self._phase_started_at)
        return f"{base} · {elapsed:.1f}s" if base else f"· {elapsed:.1f}s"

    def _start_progress_locked(self) -> bool:
        if self._progress is not None:
            return True
        if not self._can_draw():
            return False
        now = time.monotonic()
        detail = self._format_detail_locked(self._state, now)
        progress = Progress(
            SpinnerColumn(),
            TextColumn("{task.description}", markup=False),
            TextColumn("{task.fields[detail]}", markup=False),
            console=console,
            transient=True,
            auto_refresh=False,
            redirect_stdout=False,
            redirect_stderr=False,
        )
        task = progress.add_task(self._state.phase, total=1, detail=detail)
        try:
            progress.start()
        except (Exception, SystemExit, KeyboardInterrupt) as exc:
            with suppress(Exception, SystemExit):
                progress.stop()
            with suppress(Exception, SystemExit):
                console.show_cursor(True)  # A failed start can skip Rich's own restore.
            self._enabled = False
            if isinstance(exc, KeyboardInterrupt):
                raise
            return False
        self._progress = progress
        self._task = task
        # stop() cannot wait on this lock: terminal startup may block beyond
        # its bounded ticker join. Publish first, then retire a late display
        # ourselves so neither ordering can leave a live spinner after shutdown.
        if self._stopped:
            self._progress = None
            self._task = None
            with suppress(Exception, SystemExit):
                progress.stop()
            with suppress(Exception, SystemExit):
                console.show_cursor(True)
            return False
        self._last_render_at = now
        return True

    def _render_locked(
        self,
        state: updateprogress.UpdateProgress,
        *,
        force: bool = False,
        started_at: float | None = None,
    ) -> None:
        now = time.monotonic()
        if state.phase != self._state.phase:
            self._note = ""
        if started_at is not None:
            self._phase_started_at = started_at
        elif state.phase != self._state.phase and self._hold_phase_timer_depth == 0:
            self._phase_started_at = now
        self._state = state
        if not self._enabled or self._pause_depth > 0:
            return
        if self._progress is None:
            if self._delay_elapsed_locked():
                self._start_progress_locked()
            return
        if self._task is None:
            return
        detail = self._format_detail_locked(state, now)
        # Per-file advances only update the task fields; the ticker paints
        # them at 10 Hz. A synchronous redraw per file would let a stalled
        # terminal block the sync mid-run, lock held. Forced renders (phase
        # changes, first/final file) paint immediately.
        do_refresh = force or now - self._last_render_at >= _UPDATE_SPINNER_TICK_SECONDS
        try:
            self._progress.update(
                self._task,
                completed=0,
                description=state.phase,
                detail=detail.rstrip(),
                refresh=do_refresh,
            )
        except (Exception, SystemExit):
            # Dead terminal: stop retrying the draw on every remaining file.
            self._enabled = False
            return
        if do_refresh:
            self._last_render_at = now

    def start(self, phase: str) -> None:
        with self._lock:
            now = time.monotonic()
            if self._started_at is None:
                self._started_at = now
            if phase != self._state.phase:
                if self._hold_phase_timer_depth == 0:
                    self._phase_started_at = now
                self._note = ""
            self._show_percent = True
            self._state = updateprogress.UpdateProgress(phase)
            self._batch_total = 0
            if self._progress is not None:
                self._render_locked(self._state, force=True)
                return
            if not self._can_draw():
                return
            if self._delay_elapsed_locked() and not self._start_progress_locked():
                return
            if self._ticker is not None:
                return
            stop_ticking = threading.Event()

            def tick() -> None:
                while not stop_ticking.wait(_UPDATE_SPINNER_TICK_SECONDS):
                    with self._lock:
                        if self._stopped or not self._enabled or self._pause_depth > 0:
                            continue
                        if self._progress is None:
                            if not self._delay_elapsed_locked():
                                continue
                            self._start_progress_locked()
                            continue
                        progress = self._progress
                        task = self._task
                        detail = self._format_detail_locked(self._state, time.monotonic())
                        if task is not None:
                            with suppress(Exception, SystemExit):
                                progress.update(task, detail=detail, refresh=False)
                    try:
                        progress.refresh()
                    except (Exception, SystemExit):  # First failed draw: timer off.
                        return

            ticker = threading.Thread(target=tick, name="mm-sync-spinner", daemon=True)
            self._stop_ticking = stop_ticking
            self._ticker = ticker
            try:
                with suppress(Exception):  # No ticker thread: state changes still redraw.
                    ticker.start()
            except BaseException:
                self.stop()
                raise

    def set_phase(self, phase: str) -> None:
        with self._lock:
            self._batch_total = 0
            self._show_percent = True
            self._render_locked(updateprogress.UpdateProgress(phase), force=True)

    def set_note(self, note: str) -> None:
        with self._lock:
            if note == self._note:
                return
            self._note = note
            self._render_locked(self._state)

    @contextmanager
    def hold_phase_timer(self):
        """Keep the current phase elapsed clock running across sub-phase label updates."""
        with self._lock:
            self._hold_phase_timer_depth += 1
            if self._hold_phase_timer_depth == 1:
                self._phase_started_at = time.monotonic()
        try:
            yield
        finally:
            with self._lock:
                self._hold_phase_timer_depth = max(0, self._hold_phase_timer_depth - 1)

    def show(self, state: updateprogress.UpdateProgress) -> None:
        with self._lock:
            self._batch_total = 0
            self._show_percent = True
            self._render_locked(state, force=True)

    @property
    def drawing(self) -> bool:
        with self._lock:
            return self._progress is not None

    def start_batch(self, phase: str, total: int, unit: str) -> None:
        with self._lock:
            self._batch_phase = phase
            self._batch_unit = unit
            self._batch_completed = 0
            self._batch_total = max(total, 0)
            self._show_percent = True
            self._render_locked(updateprogress.UpdateProgress(phase), force=True)

    def ensure_batch(self, phase: str, total: int, unit: str) -> None:
        with self._lock:
            if (
                self._batch_total > 0
                and self._batch_completed < self._batch_total
                and self._batch_phase == phase
            ):
                return
            self.start_batch(phase, total, unit)

    def advance(self, step: int = 1) -> None:
        with self._lock:
            if self._batch_total <= 0:
                return
            self._batch_completed = min(self._batch_total, self._batch_completed + step)
            detail = f"{self._batch_completed}/{self._batch_total} {self._batch_unit}".rstrip()
            self._render_locked(
                updateprogress.UpdateProgress(
                    self._batch_phase,
                    completed=self._batch_completed,
                    total=self._batch_total,
                    detail=detail,
                ),
                force=self._batch_completed in (1, self._batch_total),
            )

    def set_count(
        self,
        phase: str,
        completed: int,
        total: int,
        unit: str = "",
        *,
        started_at: float | None = None,
    ) -> None:
        with self._lock:
            phase_changed = phase != self._state.phase
            self._batch_phase = phase
            self._batch_unit = unit
            self._batch_total = max(total, 0)
            self._batch_completed = (
                min(max(completed, 0), self._batch_total) if self._batch_total > 0 else 0
            )
            self._show_percent = bool(unit)
            if self._batch_total > 0:
                detail = f"{self._batch_completed}/{self._batch_total} {unit}".rstrip()
                state = updateprogress.UpdateProgress(
                    phase,
                    completed=self._batch_completed,
                    total=self._batch_total,
                    detail=detail,
                )
            else:
                state = updateprogress.UpdateProgress(phase)
            self._render_locked(
                state,
                force=phase_changed or self._batch_completed in (0, 1, self._batch_total),
                started_at=started_at,
            )

    @contextmanager
    def paused(self):
        with self._lock:
            self._pause_depth += 1
            progress = self._progress if self._pause_depth == 1 else None
        if progress is not None:
            with suppress(Exception, SystemExit):
                progress.stop()
        propagating = False
        try:
            yield
        except BaseException:
            # Unwinding (e.g. Ctrl-C at a prompt): do not resurrect the
            # spinner on the way out. A pause inside a handled `except:`
            # block is not propagation and still resumes.
            propagating = True
            raise
        finally:
            with self._lock:
                self._pause_depth = max(0, self._pause_depth - 1)
                if (
                    self._pause_depth == 0
                    and self._progress is not None
                    and not self._stopped
                    and not propagating
                    and self._can_draw()
                ):
                    try:
                        self._progress.start()
                        self._render_locked(self._state, force=True)
                    except (Exception, SystemExit):
                        with suppress(Exception, SystemExit):
                            self._progress.stop()
                        with suppress(Exception, SystemExit):
                            console.show_cursor(True)
                        # Match start() failure: drop the dead display so no
                        # later render targets it. Ticker refs stay for stop().
                        self._progress = None
                        self._task = None
                        self._enabled = False

    def stop(self) -> None:
        self._stopped = True
        progress = self._progress
        stop_ticking = self._stop_ticking
        ticker = self._ticker
        self._progress = None
        self._task = None
        self._stop_ticking = None
        self._ticker = None
        if stop_ticking is not None:
            stop_ticking.set()
        if ticker is not None:
            with suppress(Exception, SystemExit):
                if ticker.ident is not None:
                    ticker.join(timeout=_UPDATE_SPINNER_JOIN_SECONDS)
        if progress is not None and (ticker is None or not ticker.is_alive()):
            with suppress(Exception, SystemExit):
                progress.stop()


@contextmanager
def _installer_progress(label: str):
    """Run an installer step under the shared transient terminal progress display."""
    progress = _SyncProgress(enabled=True, delay=0.0)
    try:
        progress.start(label)
        yield progress.show if progress.drawing else None
    finally:
        progress.stop()


def _current_sync_progress() -> _SyncProgress | None:
    state = _SYNC_OUTPUT.get()
    if state is None:
        return None
    progress = state.get("progress")
    return progress if isinstance(progress, _SyncProgress) else None


def _start_sync_progress(phase: str) -> None:
    progress = _current_sync_progress()
    if progress is not None:
        progress.start(phase)


def _sync_progress_phase(phase: str) -> None:
    progress = _current_sync_progress()
    if progress is not None:
        progress.set_phase(phase)


def _sync_progress_start_batch(phase: str, total: int, unit: str) -> None:
    progress = _current_sync_progress()
    if progress is not None:
        progress.start_batch(phase, total, unit)


def _sync_progress_ensure_batch(phase: str, total: int, unit: str) -> None:
    progress = _current_sync_progress()
    if progress is not None:
        progress.ensure_batch(phase, total, unit)


def _sync_progress_advance(step: int = 1) -> None:
    progress = _current_sync_progress()
    if progress is not None:
        progress.advance(step)


def _sync_progress_count(
    phase: str, completed: int, total: int, unit: str = "", *, started_at: float | None = None
) -> None:
    progress = _current_sync_progress()
    if progress is not None:
        progress.set_count(phase, completed, total, unit, started_at=started_at)


_SCAN_NOTE_MAX_CHARS = 48


def _scan_note(source: str, scope: str) -> str:
    """Format a bounded single-line scan note for the terminal progress line."""
    src = safety.safe_terminal_str(source).strip()
    scp = safety.safe_terminal_str(scope).strip()
    if not src and not scp:
        return ""
    if not scp:
        return src if len(src) <= _SCAN_NOTE_MAX_CHARS else "…" + src[-(_SCAN_NOTE_MAX_CHARS - 1) :]
    if not src:
        return scp if len(scp) <= _SCAN_NOTE_MAX_CHARS else "…" + scp[-(_SCAN_NOTE_MAX_CHARS - 1) :]
    combined = f"{src} {scp}"
    if len(combined) <= _SCAN_NOTE_MAX_CHARS:
        return combined
    prefix = f"{src} …"
    tail_budget = _SCAN_NOTE_MAX_CHARS - len(prefix)
    if tail_budget > 0:
        return f"{prefix}{scp[-tail_budget:]}"
    return src[:_SCAN_NOTE_MAX_CHARS]


def _sync_progress_scan_callback() -> Callable[[str, str], None] | None:
    """Return a read-only scan progress callback when attended terminal progress is active."""
    progress = _current_sync_progress()
    if progress is None or not progress._can_draw():
        return None

    def report(source: str, scope: str) -> None:
        with suppress(Exception):
            progress.set_note(_scan_note(source, scope))

    return report


def _stop_sync_progress() -> None:
    progress = _current_sync_progress()
    if progress is not None:
        progress.stop()


def _sync_diagnostic(message: str, degraded: bool = False) -> None:
    """Retain facts before best-effort rendering; never change execution policy."""
    state = _SYNC_OUTPUT.get()
    if state is not None and degraded:
        state["diagnostics"].append(message.removeprefix("mm: notice: ").strip())
    if state is None or state["verbose"]:
        with suppress(Exception, SystemExit):
            print(safety.safe_terminal_str(message.rstrip()), file=sys.stderr)


def _sync_warning(message: str) -> None:
    with suppress(Exception, SystemExit):
        _print_apply_warning(message)


def _release_sync_lock() -> None:
    if _SYNC_OUTPUT.get() is None:
        release_lock()
        return
    try:
        release_lock()
    except (Exception, SystemExit) as exc:
        _sync_diagnostic("lock release could not be confirmed", True)
        _warning(f"lock release could not be confirmed ({type(exc).__name__}). Run: mm diag")


# ── migrate-config ────────────────────────────────────────────────────


def _explicit_retired_sources(sources: list[dict] | None) -> list[str]:
    """Return explicit [[sync.sources]] names that belong to RETIRED_SOURCE_NAMES.

    Retired names are already ignored during source resolution and at manifest
    consumer boundaries, without deletion tombstones. ``mm migrate-config``
    removes their inert blocks and records their names in ``disabled_sources``.
    """
    if not sources:
        return []
    return [
        s["name"]
        for s in sources
        if isinstance(s.get("name"), str) and s["name"] in _config_module.RETIRED_SOURCE_NAMES
    ]


def _migrate_config_core(*, yes: bool, dry_run: bool) -> bool:
    """Body of `mm migrate-config`. Extracted so the interactive
    `_maybe_prompt_migration` can call it directly without going through
    typer's option-parsing machinery. Returns True only after writing exclusions.
    """
    config = _get_config(read_only=dry_run)

    sync = config.get("sync", {}) or {}
    sources = sync.get("sources")
    disabled_sources = list(sync.get("disabled_sources", []) or [])
    has_folded_entry = bool(
        sources
        and any(
            isinstance(s, dict) and s.get("name") == manifest.CODEX_MEMORY_SOURCE_NAME
            for s in sources
        )
    )
    has_folded_disabled = manifest.CODEX_MEMORY_SOURCE_NAME in disabled_sources
    has_codex_memory_fold = has_folded_entry or has_folded_disabled
    memory_exclusions = _config_module._codex_memory_exclude_patterns(sync)

    if not sources and not has_codex_memory_fold:
        console.print(
            f"[dim]Config has no explicit {safe_str('[[sync.sources]]')} entries — "
            "nothing to migrate. DEFAULT_SOURCES already include the "
            "recommended excludes.[/dim]"
        )
        if dry_run:
            console.print(DRY_RUN_COMPLETE_LOCK_FREE)
        return False

    diffs = _compute_recommended_excludes_diff(sources) if sources else []
    include_diffs = _compute_recommended_includes_diff(sources) if sources else []
    retired = _explicit_retired_sources(sources) if sources else []
    if not diffs and not include_diffs and not retired and not has_codex_memory_fold:
        console.print("[green]Config is already up to date.[/green]")
        if dry_run:
            console.print(DRY_RUN_COMPLETE_LOCK_FREE)
        return False

    source_by_name = {
        s["name"]: s
        for s in (sources or [])
        if isinstance(s, dict) and isinstance(s.get("name"), str)
    }
    include_dirs_new: dict[str, list[str]] = {}
    for name, _patterns, _replaced in include_diffs:
        src_entry = source_by_name.get(name, {})
        current_dirs = src_entry.get("include_dirs")
        retired_dirs = _config_module.RETIRED_DEFAULT_INCLUDE_DIRS.get(name, ())
        default_src = get_default_source(name)
        if (
            default_src is not None
            and isinstance(current_dirs, list)
            and all(isinstance(d, str) for d in current_dirs)
            and frozenset(current_dirs) in retired_dirs
        ):
            include_dirs_new[name] = list(default_src["include_dirs"])

    if diffs:
        explanation = "These globs stop per-machine caches and generated output from syncing"
        if any(name == "gstack" for name, _missing, _current in diffs):
            explanation += (
                " (for gstack: virtualenvs, app bundles, archives and binaries, QA evidence)"
            )
        console.print(
            f"\n{explanation}. Pushing publishes the smaller set: that push counts these files "
            "as deleted from this machine's manifest, writes no tombstones, and every machine "
            "keeps its copy. Removing a recommended glob later brings this prompt back."
        )
        console.print("\n[bold]Recommended exclude_patterns updates:[/bold]")
        for name, missing, current in diffs:
            console.print(f"\n  [bold]{name}[/bold]  (current: {current!r})")
            for p in missing:
                console.print(f"    [green]+ {p}[/green]")
    if include_diffs:
        if any(name == "gstack" for name, _p, _r in include_diffs):
            console.print(
                "\nThe include_patterns allowlist syncs only context with a cross-machine "
                "reader (checkpoints, plans, learnings/decisions ledgers, handoffs); per-run "
                "output (review-prep trees, loop state, gate diffs) stays on this machine. "
                "Factory manager files, evidence ledgers, pair-review resume copies and "
                "non-document files in artifact directories stay local too. "
                "Pushing publishes the smaller set with no tombstones, and every machine keeps "
                "its local files. Deleting the key later brings this prompt back; editing "
                "the list (even to empty) is respected as your choice."
            )
        if any(name == "gstack-extend" for name, _p, _r in include_diffs):
            console.print(
                "\nFor gstack-extend: each machine's run history "
                "(analytics/stage-runs/*.jsonl, one file per machine) is allowed; "
                "the historical analytics/stage-runs.jsonl and the rest of analytics/ "
                "stay on this machine. Publishing still requires matching include_dirs "
                "or include_files. Other configured paths outside this allowlist stop "
                "syncing; local files are kept. Edit include_patterns to retain custom paths."
            )
        console.print("\n[bold]Recommended include_patterns updates:[/bold]")
        for name, patterns, replaced in include_diffs:
            if replaced is None:
                console.print(f"\n  [bold]{name}[/bold]  (no include_patterns today)")
                shown_removed: list[str] = []
                shown_added = patterns
            else:
                # Only the difference: the unchanged entries are not news.
                console.print(f"\n  [bold]{name}[/bold]  (previous default list)")
                shown_removed = [p for p in replaced if p not in patterns]
                shown_added = [p for p in patterns if p not in replaced]
            for p in shown_removed:
                console.print(f"    [red]- {p}[/red]")
            for p in shown_added:
                console.print(f"    [green]+ {p}[/green]")
            if name in include_dirs_new:
                existing_dirs = set(source_by_name.get(name, {}).get("include_dirs") or [])
                for d in include_dirs_new[name]:
                    if d not in existing_dirs:
                        console.print(f"    [green]+ include_dirs: {d}[/green]")
    if retired:
        console.print("\n[bold]Retired sources:[/bold]")
        for rname in retired:
            console.print(
                f"  [bold]{rname}[/bold] — already stopped syncing; remove the leftover "
                f"{safe_str('[[sync.sources]]')} block and record the name in disabled_sources. "
                "Local files are preserved."
            )
    if has_codex_memory_fold:
        console.print("\n[bold]Folded sources:[/bold]")
        if has_folded_entry:
            console.print(
                f"  [bold]codex-memory[/bold] — now follows the 'codex' source; remove the "
                f"leftover {safe_str('[[sync.sources]]')} entry. Local files are preserved."
            )
            if memory_exclusions:
                console.print(
                    "    Keep memory file exclusions in sync.codex_memory_exclude_patterns."
                )
            if "codex" not in source_by_name or "codex" in disabled_sources:
                _notice("Codex memory sync is off.", fix="mm enable-source codex")
        if has_folded_disabled:
            console.print(
                "  [bold]codex-memory[/bold] — now follows the 'codex' source; remove "
                "'codex-memory' from disabled_sources."
            )

    if dry_run:
        console.print(DRY_RUN_COMPLETE_LOCK_FREE)
        return False

    if not yes and not ask_yes_no("\nApply these updates?", default=True):
        console.print("[yellow]Cancelled.[/yellow]")
        return False

    try:
        acquire_lock()
    except LockError as e:
        _error(str(e))

    try:
        if has_codex_memory_fold:
            current_sync = _get_config(read_only=True)["sync"]
            if current_sync.get("sources") != sources or current_sync.get(
                "codex_memory_exclude_patterns"
            ) != sync.get("codex_memory_exclude_patterns"):
                _error("source configuration changed during migration.", fix="mm migrate-config")
            # Keep toggles completed while the migration prompt was open.
            disabled_sources = list(current_sync.get("disabled_sources", []) or [])
        diff_map = {name: missing for name, missing, _current in diffs}
        include_map_new = {name: patterns for name, patterns, _replaced in include_diffs}
        sync_updates: dict[str, Any] = {}
        if sources and (diffs or include_diffs or retired or has_folded_entry):
            new_sources: list[dict] = []
            for src in sources:
                if (
                    src.get("name") in _config_module.RETIRED_SOURCE_NAMES
                    or src.get("name") == manifest.CODEX_MEMORY_SOURCE_NAME
                ):
                    continue
                if src.get("name") in diff_map or src.get("name") in include_map_new:
                    merged = dict(src)
                    if src.get("name") in diff_map:
                        current = list(src.get("exclude_patterns") or [])
                        merged["exclude_patterns"] = current + diff_map[src["name"]]
                    if src.get("name") in include_map_new:
                        merged["include_patterns"] = include_map_new[src["name"]]
                        if src["name"] in include_dirs_new:
                            merged["include_dirs"] = list(include_dirs_new[src["name"]])
                    new_sources.append(merged)
                else:
                    new_sources.append(src)
            sync_updates["sources"] = new_sources

        # One patch for all halves. patch_config_on_disk is section-level
        # shallow and REPLACES sync.sources wholesale; disabled_sources is
        # a sibling field in the same section. Record retirements and drop the
        # folded codex-memory name in the same write.
        if retired or has_folded_disabled:
            disabled = [d for d in disabled_sources if d != manifest.CODEX_MEMORY_SOURCE_NAME]
            for rname in retired:
                if rname not in disabled:
                    disabled.append(rname)
            sync_updates["disabled_sources"] = sorted(disabled)
        if has_folded_entry and memory_exclusions:
            sync_updates["codex_memory_exclude_patterns"] = memory_exclusions
        patch_config_on_disk({"sync": sync_updates})
        # Clear any prior migration breadcrumb — config now matches.
        breadcrumb = _migration_state_path()
        try:
            breadcrumb.unlink()
        except FileNotFoundError:
            pass
        except OSError:
            pass
        parts: list[str] = []
        if diffs or include_diffs:
            updated = {name for name, _m, _c in diffs} | {name for name, _p, _r in include_diffs}
            parts.append(f"Updated {len(updated)} source(s)")
        if retired:
            parts.append(f"removed retired source block(s): {', '.join(retired)}")
        if has_codex_memory_fold:
            fold_bits: list[str] = []
            if has_folded_entry:
                fold_bits.append("source entry")
            if has_folded_disabled:
                fold_bits.append("disabled_sources entry")
            parts.append(f"removed folded codex-memory {' and '.join(fold_bits)}")
        console.print(
            f"[green]{'; '.join(parts)}.[/green] Config written to {_config_module.CONFIG_PATH}."
        )
    finally:
        release_lock()
    return bool(diffs or include_diffs)


# Rich's Progress default refresh rate; the dots spinner advances by clock,
# so redrawing at this interval animates smoothly. The timer only redraws
# the current state: phases and counters still change solely on installer
# output, never on elapsed time.
_UPDATE_SPINNER_TICK_SECONDS = 0.1
_SYNC_PROGRESS_DELAY_SECONDS = 3.0


_UPDATE_SPINNER_JOIN_SECONDS = 1.0


def _migration_state_path() -> Path:
    """`migration-state.json` next to the recovery sidecar.

    Records that an auto-command observed missing recommended excludes but
    refused to mutate config (visible-failure contract — auto-commands MUST
    NEVER silently change user config). `mm status` and the interactive
    prompts read this so the signal stays visible until the user runs
    `mm migrate-config`.
    """
    return sidecar.SIDECAR_DIR / "migration-state.json"


def _maybe_prompt_migration(config: dict, *, read_only: bool) -> None:
    """Once-per-invocation interactive prompt for pending config migrations.

    Called from the top of `mm push` / `mm pull` / `mm recapture` ONLY
    (interactive verbs). Auto-commands (autopull/autopush) NEVER prompt and
    NEVER mutate config — they write a `migration-state.json` breadcrumb
    instead and let `mm status` surface the signal. Visible-failure
    contract: silent config mutation in a hook would be exactly the class
    of "wedged sync I never noticed" failure the contract exists to prevent.
    """
    missing = _config_missing_recommended_excludes(config)
    retired_sources = _explicit_retired_sources(config.get("sync", {}).get("sources"))
    if not missing and not retired_sources:
        return
    is_tty = _both_streams_are_terminals()
    if read_only or not is_tty:
        # Skip the confirm prompt for a read-only preview, or when either
        # stream is not a TTY (CI, piped invocation).
        bits: list[str] = []
        if missing:
            bits.append(f"config missing recommended excludes for source(s) {', '.join(missing)}")
        if retired_sources:
            joined_retired = ", ".join(retired_sources)
            bits.append(f"config still has retired [[sync.sources]] block(s): {joined_retired}")
        _warning("; ".join(bits) + ".", fix="mm migrate-config")
        if read_only and is_tty:
            stderr_console.print(
                "This preview uses your current config. Without --dry-run, this command "
                "first offers to run mm migrate-config (default: yes)."
            )
        return
    if missing:
        console.print(
            f"\n[yellow]Config is missing recommended exclude_patterns for "
            f"source(s):[/yellow] {', '.join(missing)}"
        )
    if retired_sources:
        console.print(
            f"\n[yellow]Retired sync source(s) detected:[/yellow] {', '.join(retired_sources)}"
        )
        console.print(
            "  These sources have already stopped syncing. mm migrate-config removes "
            "their inert blocks and records their names in disabled_sources. "
            "Local files are preserved."
        )
    if ask_yes_no("Run 'mm migrate-config' now?", default=True):
        # Call the core directly so typer's option machinery isn't in the
        # way; the inner "Apply these updates?" prompt still confirms
        # before writing.
        _migrate_config_core(yes=False, dry_run=False)
