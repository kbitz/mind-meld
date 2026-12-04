"""Conflict discovery, promotion, and the interactive `mm resolve` walk.

Extracted from ``cli.py`` in Track 16A.

Two responsibilities that share the sidecar-filename vocabulary:

* **discovery** — ``_find_conflict_files`` walks each source's synced dirs for
  ``.sync-conflict-*`` sidecars.
* **resolution** — ``_resolve_interactive_loop`` prompts per conflict and
  applies the chosen action.

The ``@app.command()`` shells (``conflicts``, ``resolve``, ``recover``) stay in
``cli.py``; this module owns no typer registration.

Imports nothing from ``cli`` — pinned by ``tests/test_module_boundaries.py``.
The mtime and lstat-identity primitives it needs (``_stat_mtime_btime``,
``_bump_canonical_mtime_post_resolve``, and ``_unchanged_since``) live in the
``conflictmtime`` leaf precisely because ``pullflow``'s apply path calls them
too; the Rich consoles come from the ``consoles`` leaf for the same reason.

**Read ``docs/invariants/conflicts.md`` BEFORE editing.** Canonical files hold
local bytes, conflict copies hold peer bytes, leftover pre-v0.9.2 ``v0-``
copies are warned on and left untouched, and the post-(l)ocal canonical mtime
bump is what stops a resolve -> pull -> resolve loop across the fleet.
"""

from __future__ import annotations

import difflib
import hashlib
import os
import secrets
import stat
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import typer

from mind_meld import config as _config_module
from mind_meld import conflictmtime, core, fsutil, manifest, outputstyle, pullplan
from mind_meld.config import get_sources, resolve_sources
from mind_meld.conflictdiff import (
    count_divergent_lines,
    format_age_delta,
    merge_has_line_structure,
    newer_side,
    render_banner,
    render_capped_diff,
    render_prompt,
    render_time_line,
    render_verdict,
)
from mind_meld.conflictmtime import _bump_canonical_mtime_post_resolve, _stat_mtime_btime
from mind_meld.consoles import console
from mind_meld.devices import lookup_device_by_short_id
from mind_meld.errors import LEDGER_URL, StorageError
from mind_meld.manifest import (
    CONFLICT_INFIX,
    GROK_SYNCED_SUBDIRS,
    MUSE_SYNCED_SUBDIRS,
    SYNCED_SUBDIRS,
    is_conflict_filename,
    is_pre_inversion_conflict_filename,
    parse_conflict_device_short,
)
from mind_meld.merge import lcs_merge
from mind_meld.safety import safe_str, safe_terminal_str


def _synced_scan_dirs(src_cfg: dict, base_path: Path) -> list[Path]:
    """Return the directories `mm push` would walk for this source.

    Limits conflict discovery to paths mm actually syncs so we don't
    list .sync-conflict-* files from unsynced areas (e.g., ~/.claude/sessions
    when the claude source only syncs memory/ and todos/).

    - claude type: projects/<any>/memory, projects/<any>/todos
    - grok type: skills, commands, rules at the source root, plus memory-v2
      topics/ in global and each workspace
    - muse type: memory at the source root
    - agy-brain type: scan only direct files within real conversation folders
    - generic type: include_dirs (relative to source root)
    """
    src_type = src_cfg.get("type", "claude")
    if src_type == "claude":
        projects = base_path / "projects"
        if not projects.exists():
            return []
        dirs: list[Path] = []
        for project_dir in projects.iterdir():
            if not project_dir.is_dir():
                continue
            for sub in SYNCED_SUBDIRS:
                candidate = project_dir / sub
                if candidate.exists():
                    dirs.append(candidate)
        return dirs
    if src_type == "grok":
        dirs = []
        for sub in GROK_SYNCED_SUBDIRS:
            candidate = base_path / sub
            if candidate.is_dir() and not candidate.is_symlink():
                dirs.append(candidate)
        # Conflict discovery intentionally includes excluded trees.
        dirs.extend(manifest.grok_memory_scan_dirs(base_path))
        return dirs
    if src_type == "muse":
        dirs = []
        for sub in MUSE_SYNCED_SUBDIRS:
            candidate = base_path / sub
            if candidate.is_dir() and not candidate.is_symlink():
                dirs.append(candidate)
        return dirs
    if src_type == "codex-memory":
        copies_root = Path(_config_module.CODEX_MEMORY_COPIES_DIR).expanduser().absolute()
        try:
            if not _config_module.codex_memory_copy_dirs_missing(copies_root):
                return [copies_root.resolve()]
        except OSError:
            pass
        return []
    if src_type == manifest.AGY_BRAIN_SOURCE_NAME:
        dirs = []
        try:
            with os.scandir(base_path) as it:
                entries = sorted(it, key=lambda e: e.name)
        except OSError:
            return []
        for entry in entries:
            try:
                st = entry.stat(follow_symlinks=False)
            except OSError:
                continue
            if stat.S_ISDIR(st.st_mode):
                dirs.append(Path(entry.path))
        return dirs
    # generic: include_dirs (resolved) + base for single-file includes
    dirs = []
    for d in src_cfg.get("include_dirs", []):
        candidate = base_path / d
        if candidate.exists():
            dirs.append(candidate)
    return dirs


def _conflict_sources(config: dict) -> list[dict]:
    """Resolve the enabled sources against their local conflict destinations."""
    sources = list(get_sources(config))
    codex = next(
        (s for s in resolve_sources(config).selected if s.get("type") == "codex-memory"),
        None,
    )
    if codex is not None:
        sources = [s for s in sources if s["name"] != "codex-memory"]
        sources.append({**codex, "path": _config_module.CODEX_MEMORY_COPIES_DIR})
    return sources


def _find_conflict_files(
    config: dict,
) -> list[tuple[str, Path, Path | None]]:
    """Walk all sync sources looking for .sync-conflict-* files.

    Scoped to the same paths mm push walks — won't surface conflict files
    from unsynced areas of the source tree. Returns (source_name,
    conflict_path, canonical_path_if_exists). Canonical is None if the user
    has already deleted it.

    Two scan strategies, since `mm push` walks two surfaces per source:
      1. Recursive scan inside include_dirs (and claude SYNCED_SUBDIRS).
      2. Depth-0 sibling-glob for generic include_files entries — top-level
         single-file syncs whose conflict siblings live next to them, not
         inside `_synced_scan_dirs`' recursive surface. Without (2), conflict
         files for top-level entries like ~/.gstack/retro-context.md are invisible
         to `mm conflicts` / `mm resolve` / `mm gc --conflicts` (the
         2026-04-24 first-pull bug — listed 5 of 6 conflicts).

    Surface asymmetry (load-bearing, currently surprising): this walk
    does NOT consult `exclude_patterns`. Discovery, gc, and resolve
    all reach trees that sync does not. A sidecar stranded in an
    excluded tree can never converge — `(l)`/`(r)` operate on a file
    that will never sync again.

    Dedup: scan strategies (1) and (2) overlap when an `include_files`
    entry sits inside an `include_dirs` directory (e.g. user customizes
    `include_files: ["projects/notes.md"]` AND `include_dirs:
    ["projects"]`). Without dedup, `mm conflicts` shows duplicate rows
    and `mm gc --conflicts` double-counts reaped files. Dedup keeps source
    attribution when two configured sources reference overlapping subtrees.
    Walkable hits use file identity. Leftover hits use directory-entry
    identity so separately named copies are still visible when they share bytes.
    """
    hits: list[tuple[str, Path, Path | None]] = []
    seen: set[tuple[str, tuple[int, int] | tuple[int, int, str] | Path]] = set()

    def _identity_key(conflict_path: Path) -> tuple[int, int] | tuple[int, int, str] | Path:
        if is_pre_inversion_conflict_filename(conflict_path.name):
            return _leftover_entry_key(conflict_path)
        # File identity keeps ordinary APFS case aliases from becoming duplicate hits.
        try:
            st = conflict_path.stat()
        except OSError:
            return conflict_path
        return st.st_dev, st.st_ino

    def _try_add(src_name: str, conflict_path: Path, canonical: Path | None) -> None:
        identity = (src_name, _identity_key(conflict_path))
        if identity in seen:
            return
        seen.add(identity)
        hits.append((src_name, conflict_path, canonical))

    for src_cfg in _conflict_sources(config):
        base_path = Path(src_cfg["path"]).expanduser()
        if src_cfg.get("type") != "codex-memory":
            base_path = base_path.resolve()
            if not base_path.exists():
                continue

        # (1) Recursive scan in include_dirs / SYNCED_SUBDIRS (depth-0 for agy-brain).
        for scan_dir in _synced_scan_dirs(src_cfg, base_path):
            # glob/rglob is loose (substring); filter strictly via is_conflict_filename
            # so user files like notes.sync-conflict-log.md are not listed/reaped.
            pattern = f"*{CONFLICT_INFIX}*"
            candidates = (
                scan_dir.glob(pattern)
                if src_cfg.get("type") == manifest.AGY_BRAIN_SOURCE_NAME
                else scan_dir.rglob(pattern)
            )
            for conflict_path in candidates:
                if not is_conflict_filename(conflict_path.name):
                    continue
                if src_cfg.get("type") == "codex-memory":
                    canonical_pre = manifest._canonical_for_conflict(conflict_path)
                    if manifest.path_has_descendant_symlink(conflict_path, scan_dir) or (
                        canonical_pre is not None
                        and manifest.path_has_descendant_symlink(canonical_pre, scan_dir)
                    ):
                        continue
                try:
                    is_regular = conflict_path.is_file()
                except OSError as e:
                    core._warning(
                        f"conflict sidecar unreadable (left in place): {conflict_path} \u2014 {e}"
                    )
                    continue
                if not is_regular:
                    continue
                if src_cfg.get("type") == "grok":
                    canonical_pre = manifest._canonical_for_conflict(conflict_path)
                    if canonical_pre is None or not canonical_pre.is_relative_to(base_path):
                        continue
                    rel_canonical = canonical_pre.relative_to(base_path).as_posix()
                    if rel_canonical.startswith(
                        manifest.GROK_MEMORY_ROOT + "/"
                    ) and not manifest.grok_memory_path_allowed(rel_canonical):
                        continue
                canonical = manifest._canonical_for_conflict(conflict_path)
                _try_add(
                    src_cfg["name"],
                    conflict_path,
                    canonical if canonical is not None and canonical.exists() else None,
                )

        # (2) Depth-0 sibling-glob for include_files entries. Gate on data
        # presence (not source type) so a future schema that adds
        # include_files to other source types doesn't silently lose
        # conflict visibility — the same scope-mismatch class of bug as
        # the original Track 5A Task 2.
        if src_cfg.get("include_files"):
            for filename in src_cfg.get("include_files", []):
                canonical = base_path / filename
                # parent_dir handles both top-level entries (parent == base_path)
                # and nested entries like "subdir/file.txt" (parent == base/subdir).
                # .glob() is depth-0 — never recurses into unsynced subtrees.
                parent_dir = canonical.parent
                if not parent_dir.exists():
                    continue
                # Fixed glob: stem-prefix patterns treat literal metacharacters
                # in the canonical name as glob syntax and also match a
                # different file that shares a prefix (notes.md vs
                # notes.sync-conflict-log.md). Ownership is exact Path equality
                # via the shared parser, checked before stat.
                for conflict_path in parent_dir.glob(f"*{CONFLICT_INFIX}*"):
                    if not is_conflict_filename(conflict_path.name):
                        continue
                    if manifest._canonical_for_conflict(conflict_path) != canonical:
                        continue
                    try:
                        is_regular = conflict_path.is_file()
                    except OSError as e:
                        core._warning(
                            "conflict sidecar unreadable (left in place): "
                            f"{conflict_path} \u2014 {e}"
                        )
                        continue
                    if not is_regular:
                        continue
                    _try_add(
                        src_cfg["name"],
                        conflict_path,
                        canonical if canonical.exists() else None,
                    )
    return hits


def _split_leftover_copies(
    hits: list[tuple[str, Path, Path | None]],
) -> tuple[list[tuple[str, Path, Path | None]], list[tuple[str, Path, Path | None]]]:
    """Separate walkable hits from distinct pre-v0.9.2 leftover entries."""
    walkable: list[tuple[str, Path, Path | None]] = []
    leftovers: dict[tuple[int, int, str] | Path, tuple[str, Path, Path | None]] = {}
    for hit in hits:
        if is_pre_inversion_conflict_filename(hit[1].name):
            leftovers.setdefault(_leftover_entry_key(hit[1]), hit)
        else:
            walkable.append(hit)
    return walkable, list(leftovers.values())


def _leftover_entry_key(path: Path) -> tuple[int, int, str] | Path:
    """Identify the named directory entry without following its final link."""
    try:
        parent = path.parent.stat()
    except OSError:
        return path
    return parent.st_dev, parent.st_ino, path.name


def _leftover_copy_warning(cpath: Path, canonical: Path | None) -> str:
    """Return one-line warning copy for a leftover pre-v0.9.2 ``v0-`` conflict copy."""
    description = (
        f"{safe_terminal_str(cpath)} is a conflict copy from before v0.9.2 "
        "holding this machine's older edits"
    )
    preserve = "Save any edits you want to keep in a separate regular file."
    if canonical is not None:
        return (
            f"{description} (left in place). Compare it with {safe_terminal_str(canonical)} "
            f"by hand. {preserve} If the original links to this copy, replace the link "
            "with a regular file before deleting the copy."
        )
    return (
        f"{description} (original missing; left in place). {preserve} Then delete the copy by hand."
    )


def _promote_target_path(
    canonical: Path,
    peer_short: str | None,
    now: datetime | None = None,
) -> Path:
    """Compute the collision-free target filename for promoting a conflict sidecar.

    The sidecar holds the peer's bytes -> ``<stem>.from-<peer>-<ts>.<ext>``.

    ``<ts>`` is not collision-proof at same-second granularity; if the computed
    path already exists, append a 4-hex random suffix (same pattern as
    ``conflict_filename``). This is a best-effort pre-check -- ``os.link`` in
    ``_promote_conflict_file`` is the actual atomic no-clobber guarantee.
    """
    now = now or datetime.now(timezone.utc)
    ts = now.strftime("%Y%m%d-%H%M%S")
    stem = canonical.stem
    suffix = canonical.suffix
    base_name = f"{stem}.from-{peer_short or 'unknown'}-{ts}"
    target = canonical.with_name(f"{base_name}{suffix}")
    if target.exists():
        target = canonical.with_name(f"{base_name}-{secrets.token_hex(2)}{suffix}")
    return target


def _promote_conflict_file(cpath: Path, target: Path) -> Path:
    """Rename a conflict sidecar to ``target`` with a no-clobber guarantee.

    ``os.link`` raises ``FileExistsError`` atomically if ``target`` exists --
    closing the TOCTOU window a plain ``Path.rename()`` (which silently
    replaces the target on POSIX) would leave open. The promoted file is a
    first-class user filename, so silent clobber is real data loss. On the
    rare race, retry once with a fresh 4-hex suffix. Returns the actual path
    written. Raises ``OSError`` on any other failure (caller counts it as
    ``failed``). ``follow_symlinks=False`` moves a symlinked sidecar as the
    link itself, as a rename would, never as a hard link to its target.
    """
    try:
        os.link(cpath, target, follow_symlinks=False)
    except FileExistsError:
        target = target.with_name(f"{target.stem}-{secrets.token_hex(2)}{target.suffix}")
        os.link(cpath, target, follow_symlinks=False)
    os.unlink(cpath)
    return target


def _promote_target_will_sync(src_cfg: dict, target: Path) -> bool:
    """True if ``target`` falls within the source's recursively-synced surface.

    A promoted file is a NEW filename, so it can only sync if it lives inside
    one of the source's scanned directories (``_synced_scan_dirs``) and is not
    filtered out by ``exclude_patterns`` or ``include_patterns``. An
    ``include_files`` source matches only exact configured filenames -- a
    promoted ``<stem>.from-...`` / ``<stem>.local-...`` name will never match
    one, and a narrower ``include_patterns`` allowlist (such as
    ``projects/*/learnings.jsonl``) will not match ``learnings.from-...jsonl``
    either, so promote produces a file that will not sync until the user adds
    it to config.
    """
    if src_cfg.get("type") == "codex-memory":
        return False
    base_path = Path(src_cfg["path"]).expanduser().resolve()
    try:
        resolved_target = target.resolve()
        rel = resolved_target.relative_to(base_path).as_posix()
    except (ValueError, OSError):
        return False
    in_scan_dir = False
    for scan_dir in _synced_scan_dirs(src_cfg, base_path):
        try:
            resolved_target.relative_to(scan_dir.resolve())
            in_scan_dir = True
            break
        except (ValueError, OSError):
            continue
    if not in_scan_dir:
        return False
    if src_cfg.get("type") == manifest.AGY_BRAIN_SOURCE_NAME:
        return (
            manifest.agy_brain_path_allowed(rel)
            and not manifest._is_excluded(rel)
            and manifest.nested_repo_root(resolved_target.parent, base_path) is None
        )
    exclude_patterns = list(src_cfg.get("exclude_patterns") or [])
    include_patterns = (
        list(src_cfg.get("include_patterns") or [])
        if src_cfg.get("type", "claude") == "generic"
        else []
    )
    return not manifest._is_excluded(
        rel,
        exclude_patterns or None,
        None,
        include_patterns or None,
    )


def _record_resolution(
    ledger: pullplan.Ledger | None,
    ledger_error: BaseException | None,
    peer_id: str | None,
    src_name: str,
    src_cfg: dict | None,
    canonical: Path,
    remote_bytes: bytes,
    local_bytes: bytes,
    choice: str,
) -> None:
    """Keep a successful explicit decision from conflicting again after a lost base.

    The filename must identify exactly one registered peer. Each completed
    decision commits independently, so aborting a later prompt retains it.
    Never make the base more durable than the chosen canonical bytes.
    """
    if ledger is None or src_cfg is None:
        return

    def notice(cause: str) -> None:
        core._notice(
            f"resolution kept; settled base not recorded ({cause}); "
            f"a later pull may conflict again. See {LEDGER_URL}."
        )

    if not peer_id:
        notice("peer could not be identified")
        return
    if not ledger.readable:
        notice(core.ledger_cause(ledger_error) or "unreadable")
        return
    try:
        base = Path(src_cfg["path"]).expanduser().resolve()
        rel_path = canonical.relative_to(base).as_posix()
        if manifest.path_has_descendant_symlink(canonical, base):
            notice("path is a symlink")
            return
        fsutil.fsync_file(canonical)
        fsutil.fsync_dir(canonical.parent)
    except (OSError, StorageError, ValueError):
        notice("chosen file could not be flushed")
        return

    remote_sha = hashlib.sha256(remote_bytes).hexdigest()
    merged = choice in ("m", "merge")
    ledger.settle(
        peer_id,
        src_name,
        rel_path,
        remote_sha,
        hold=choice not in ("l", "local"),
        also_hold=(hashlib.sha256(local_bytes).hexdigest(),) if merged else (),
    )
    if error := core.commit_ledger(ledger):
        ledger.discard(src_name, rel_path)
        notice(core.ledger_cause(error) or "unreadable")


def _links_through(path: Path, target: Path) -> bool | None:
    """Whether ``path``'s own symlink chain reaches ``target``'s inode.

    For two names of one file. An unreadable ``target`` compares the names in
    ``path``'s symlink chain with ``target``'s own name, without following it.
    A symlink original alone does not justify moving the copy over it: the copy
    might link back to the original, making that move create a self-loop.
    If that unreadable-copy walk cannot establish a match, return None rather
    than recommend deleting a possible case/Unicode alias of the copy. A regular
    original still returns False, since deleting its other name is safe.
    A regular ``target`` with a single link is the file's only name, so ``path``
    reaches it exactly when ``path`` is a symlink, checked without walking; True
    if that check fails, since the two are one file. Otherwise follows ``path``
    one link at a time (each hop joined onto its link's real directory) and
    compares each hop's ``os.lstat`` identity with ``target``'s, never ``path``
    itself: a name that only resolves to the same file does not count, a hard
    link of ``target`` in the chain does. Picks the repair for a same-file pair
    (when the original's chain runs through the copy, deleting the copy would
    usually leave it dangling). With a readable target, an unreadable or
    overlong hop keeps the existing False fallback.
    """
    try:
        want = os.lstat(target)
    except OSError:
        want = None
    try:
        if want is None and not stat.S_ISLNK(os.lstat(path).st_mode):
            return False
        if want is not None and stat.S_ISREG(want.st_mode) and want.st_nlink == 1:
            try:
                return stat.S_ISLNK(os.lstat(path).st_mode)
            except OSError:
                return True
        target_entry = Path(os.path.realpath(target.parent)) / target.name if want is None else None
        step = path
        for _ in range(40):  # the kernel's own symlink-follow limit
            if not stat.S_ISLNK(os.lstat(step).st_mode):
                return None if want is None else False
            step = Path(os.path.realpath(step.parent)) / os.readlink(step)
            if want is None:
                if Path(os.path.realpath(step.parent)) / step.name == target_entry:
                    return True
            else:
                st = os.lstat(step)
                if (st.st_dev, st.st_ino) == (want.st_dev, want.st_ino):
                    return True
    except OSError:
        return None if want is None else False
    return None if want is None else False


def _changed_conflict_pair_names(
    canonical: Path,
    canonical_before: os.stat_result,
    cpath: Path,
    cpath_before: os.stat_result,
) -> list[str]:
    """Return sanitized filenames in ``(canonical, cpath)`` whose lstat identity changed."""
    changed: list[str] = []
    for path, before in ((canonical, canonical_before), (cpath, cpath_before)):
        try:
            unchanged = conflictmtime._unchanged_since(path, before)
        except OSError:
            unchanged = False
        if not unchanged:
            changed.append(safe_terminal_str(path.name))
    return changed


def _resolve_interactive_loop(
    hits: list[tuple[str, Path, Path | None]],
    devices: list[dict[str, Any]] | None = None,
    sources_by_name: dict[str, dict] | None = None,
) -> tuple[int, int]:
    """Walk each conflict and prompt for resolution. Extracted so `resolve`
    stays a thin wrapper around acquire/release lock boilerplate.

    ``devices`` is the cached device list from ``list_devices(backend)``,
    used by the REMOTE banner to attribute conflict bytes to a peer name.
    None disables attribution -- legacy callers and unit tests can pass
    ``None`` (or omit the arg) and get an "(unknown peer)" annotation.
    Cache hoisted at the loop entry so a multi-conflict walk doesn't N+1
    on iCloud cold-cache reads.

    ``sources_by_name`` maps source name -> source config, used by the
    ``(p)romote`` branch to warn when a promoted file would land outside the
    source's sync surface (an ``include_files`` source). None disables the
    warning -- unit tests that don't exercise promote can omit it.

    Returns (resolved, failed). `failed` counts per-conflict failures that
    left the conflict in place: a failed read, rename, link, unlink or merged
    write, or a refused promote or same-file pair. A conflict copy that cannot
    be removed after a successful merge only warns. `resolve` uses the
    failure count to decide its exit code; the walk itself does not abort on
    per-file errors (so the user gets to triage every conflict in one pass).
    """

    devices = devices or []
    sources_by_name = sources_by_name or {}
    walkable, leftovers = _split_leftover_copies(hits)
    for _src_name, cpath, canonical in leftovers:
        core._warning(_leftover_copy_warning(cpath, canonical))
    if not walkable:
        return 0, 0
    ledger, ledger_error = (
        core.load_ledger([d["device_id"] for d in devices if d.get("device_id")])
        if sources_by_name
        else (None, None)
    )
    resolved = 0
    failed = 0
    for src_name, cpath, canonical in walkable:
        console.print(
            f"\n[bold yellow]Conflict in {safe_str(src_name)}:[/bold yellow] {safe_str(cpath)}"
        )

        if canonical is None:
            console.print(
                "  [dim]No canonical file exists. This conflict file "
                "holds REMOTE bytes from another machine.[/dim]"
            )
            console.print(
                "  [dim]Promote it to make it the canonical file, "
                "delete it to discard, or skip to leave it for later.[/dim]"
            )
            choice = (
                typer.prompt(
                    "  (p)romote / (d)elete / (s)kip",
                    default="s",
                    show_default=False,
                )
                .strip()
                .lower()
            )
            # Exact-match dispatch (not startswith): "post"/"plan"/"description"
            # must not silently promote/delete. (codex /review v0.9.0)
            if choice in ("p", "promote"):
                target_canonical = manifest._canonical_for_conflict(cpath)
                if target_canonical is None:
                    core._print_error(
                        f"promote failed: {safe_terminal_str(cpath.name)} \u2014 "
                        "cannot reconstruct a canonical name for this sidecar"
                    )
                    failed += 1
                else:
                    # No-clobber, like _promote_conflict_file: another writer may
                    # have created the canonical while this prompt waited, and a
                    # plain rename would silently replace it. os.link raises
                    # FileExistsError instead. follow_symlinks=False moves a
                    # symlinked sidecar as the link itself, as rename did.
                    try:
                        os.link(cpath, target_canonical, follow_symlinks=False)
                        os.unlink(cpath)
                    except FileExistsError:
                        # Discovery's exists() follows links, so a dangling
                        # symlink at the name lands here on every run.
                        occupant = (
                            "is a broken symlink; repair or remove it, then run mm resolve again"
                            if target_canonical.is_symlink() and not target_canonical.exists()
                            else "now exists; run mm resolve again"
                        )
                        core._print_error(
                            f"promote failed: {safe_terminal_str(cpath.name)} \u2014 "
                            f"{safe_terminal_str(target_canonical.name)} {occupant}"
                        )
                        failed += 1
                    except OSError as e:
                        core._print_error(
                            f"promote failed: {safe_terminal_str(cpath.name)} \u2014 "
                            f"{safe_terminal_str(e)}"
                        )
                        failed += 1
                    else:
                        resolved += 1
                        core._print_outcome(
                            outputstyle._outcome_line(
                                "resolve",
                                f"promoted {safe_terminal_str(cpath.name)} -> "
                                f"{safe_terminal_str(target_canonical.name)}",
                            )
                        )
            elif choice in ("d", "delete"):
                try:
                    cpath.unlink()
                except OSError as e:
                    core._print_error(
                        f"delete failed: {safe_terminal_str(cpath.name)} \u2014 "
                        f"{safe_terminal_str(e)}"
                    )
                    failed += 1
                else:
                    resolved += 1
                    core._print_outcome(
                        outputstyle._outcome_line(
                            "resolve", f"deleted {safe_terminal_str(cpath.name)}"
                        )
                    )
            # else: skip (default)
            continue

        # Two names for one file (a symlink either way, or two hard links
        # such as a promote interrupted between its link and unlink) make
        # every choice unsafe or empty: the diff shows nothing, renaming a
        # link over its own target leaves a self-referencing link, and
        # unlinking the real name leaves a dangling one. Refuse before the
        # prompt and name the manual repair; never delete (Track 132D).
        try:
            same_file = os.path.samefile(cpath, canonical)
        except OSError:
            same_file = False
        if same_file:
            copy_name = safe_terminal_str(cpath.name)
            links_through = _links_through(canonical, cpath)
            if links_through is None:
                repair = f"inspect both {copy_name} and {safe_terminal_str(canonical.name)}"
            elif links_through:
                # The original's chain reaches the copy's inode, so the copy takes
                # its place; deleting the copy would usually leave it dangling.
                repair = f"move {copy_name} over {safe_terminal_str(canonical.name)}"
            else:
                repair = f"delete {copy_name}"
            core._print_error(
                f"resolve refused: {copy_name} — same file as "
                f"{safe_terminal_str(canonical.name)} (a symlink or hard link); "
                f"{repair}, then run mm resolve again"
            )
            failed += 1
            continue

        try:
            canonical_before = canonical.lstat()
            cpath_before = cpath.lstat()
            canonical_bytes = canonical.read_bytes()
            cpath_bytes = cpath.read_bytes()
        except OSError as e:
            core._print_error(
                f"read failed: {safe_terminal_str(cpath.name)} \u2014 {safe_terminal_str(e)}"
            )
            failed += 1
            continue

        canonical_text = canonical_bytes.decode("utf-8", errors="replace").splitlines()
        cpath_text = cpath_bytes.decode("utf-8", errors="replace").splitlines()

        # Try LCS-as-synthetic-base 3-way merge so the (m)erge prompt option
        # can offer a clean union of additive edits. Canonical holds local
        # bytes and cpath holds remote bytes. Binary input (NUL byte) returns
        # conflict_count = -1 -- suppress (m).
        merged_bytes, merge_conflicts = lcs_merge(canonical_bytes, cpath_bytes)
        # A single-line side gives lcs_merge nothing to align on, so (m) could
        # only ever emit one marker region wrapping both versions whole.
        # Suppress it through the same gate as binary content.
        merge_available = merge_conflicts >= 0 and merge_has_line_structure(
            canonical_text, cpath_text
        )

        # Banner attribution: pull the device-short out of the conflict
        # filename and look it up against the cached devices list.
        short = parse_conflict_device_short(cpath.name)
        peer_name: str | None = None
        peer_id: str | None = None
        ambiguous_count = 0
        if short is not None:
            match, count = lookup_device_by_short_id(devices, short)
            if match is not None:
                peer_name = match.get("device_name")
                peer_id = match.get("device_id")
            elif count > 1:
                ambiguous_count = count

        # Canonical holds local bytes; conflict copy holds remote bytes.
        from_label = f"local  ({safe_str(canonical.name)})"
        to_label = f"remote ({safe_str(cpath.name)})"

        # Color banners ABOVE the diff so the user can scan-identify which
        # side is which without parsing diff prefixes. Both peer-controlled
        # paths AND the peer-controlled device_name flow into render_banner,
        # which strips terminal escapes via safe_text before they reach the
        # terminal (closes the same trust boundary safe_str closes for
        # filenames).
        # Timestamp display. Both files are on disk here, so stat both. The
        # local side shows genuine created+modified; the remote sidecar shows
        # modified (the peer's restored source mtime) + "pulled" (the local
        # copy's birthtime -- NOT the peer's real creation, so it is never
        # labeled "created").
        local_mtime_ts, local_btime_ts = _stat_mtime_btime(canonical)
        remote_mtime_ts, remote_btime_ts = _stat_mtime_btime(cpath)

        console.print(render_banner("local", canonical.name, None))
        console.print(render_time_line([("modified", local_mtime_ts), ("created", local_btime_ts)]))
        console.print(
            render_banner(
                "remote",
                cpath.name,
                peer_name,
                ambiguous_count=ambiguous_count,
            )
        )
        console.print(
            render_time_line([("modified", remote_mtime_ts), ("pulled", remote_btime_ts)])
        )
        _verdict = render_verdict(local_mtime_ts, remote_mtime_ts)
        if _verdict is not None:
            console.print(_verdict)

        diff = list(
            difflib.unified_diff(
                canonical_text,
                cpath_text,
                fromfile=from_label,
                tofile=to_label,
                lineterm="",
                n=3,
            )
        )

        # Three-number divergence summary BEFORE the diff so the user
        # gets a glance at scale. Diff is local -> remote, so m = local-only
        # and n = remote-only directly.
        # Replacements count as one of each (a 1-line change is "1 of
        # yours + 1 from peer", K=2) -- the wording is honest about that.
        local_only, remote_only, k = count_divergent_lines(diff)
        if k:
            console.print(
                f"  [dim]{local_only} unique line"
                f"{'' if local_only == 1 else 's'} of yours; "
                f"{remote_only} unique line"
                f"{'' if remote_only == 1 else 's'} from peer; "
                f"{k} total diff lines.[/dim]"
            )

        # Rendering is shared so both consent surfaces keep the same terminal
        # safety and color contract. The cap remains resolve-specific: this
        # post-pull walk has historically shown 80 raw unified-diff entries.
        for renderable in render_capped_diff(diff, cap=80):
            console.print(renderable)

        # Concrete-action prompt copy. Filenames pre-sanitized via safe_str
        # since render_prompt does plain f-string interpolation. (m)erge
        # is offered when the LCS attempt succeeded (binary content sets
        # merge_available=False). (s)kip remains the default key even for a
        # clean merge, so the user must explicitly choose (m)erge.
        # Pass local/remote line counts so render_prompt can annotate (l)ocal /
        # (r)emote with the consequential drop count. Suppress the counts on
        # empty-diff (binary) so the annotation doesn't claim "drops 0 lines"
        # when we couldn't actually compare.
        prompt_local_only: int | None = local_only if diff else None
        prompt_remote_only: int | None = remote_only if diff else None
        # (n)ewer is offered when BOTH mtimes are readable (incl. a tie --
        # pressing it on a tie re-prompts, see the input loop below). It maps
        # to the existing (l)/(r) dispatch, so keep-local / keep-remote
        # semantics and the mtime bump come for free.
        nside = newer_side(local_mtime_ts, remote_mtime_ts)
        newer_available = nside != "unknown"
        if nside in ("local", "remote"):
            _delta = format_age_delta((local_mtime_ts or 0.0) - (remote_mtime_ts or 0.0))
            newer_desc = f"{'LOCAL' if nside == 'local' else 'REMOTE'}, {_delta} newer"
        else:
            newer_desc = ""  # tie: shown without a winner annotation
        console.print(
            render_prompt(
                safe_str(canonical.name),
                safe_str(cpath.name),
                merge_available=merge_available,
                merge_conflicts=max(merge_conflicts, 0),
                promote_available=True,
                newer_available=newer_available,
                newer_desc=newer_desc,
                local_only_lines=prompt_local_only,
                remote_only_lines=prompt_remote_only,
            )
        )
        # Default key is always (s)kip -- never (m)erge or (n)ewer. A clean
        # LCS merge of two genuinely-different documents has zero markers, and
        # "more recently modified" is a heuristic, not correctness -- Enter
        # must not silently accept either. The user types m / n to pick them.
        prompt_default = "s"
        # Loop ONLY the input read. (n)ewer remaps to (l)/(r) here; a tie or an
        # unreadable-mtime 'n' re-prompts rather than skipping (never advance
        # the conflict on an action keystroke). Every other choice breaks out
        # to the existing dispatch below UNCHANGED -- the dispatch owns the
        # apply side-effects, and its `continue` advances the OUTER for-loop,
        # so wrapping the dispatch here would re-prompt a partially-applied
        # conflict (Codex eng review #3). Loop the parse, not the dispatch.
        while True:
            choice = (
                typer.prompt("  Choice", default=prompt_default, show_default=False).strip().lower()
            )

            # (n)ewer: keep the more recently modified side. Remaps to the
            # existing (l)/(r) letters so the apply + mtime bump are reused
            # verbatim. Never guesses -- on a tie or when a mtime was
            # unreadable (option suppressed) it re-prompts with a note rather
            # than advancing the conflict.
            if choice in ("n", "newer"):
                if nside == "local":
                    choice = "l"
                elif nside == "remote":
                    choice = "r"
                elif nside == "tie":
                    console.print("  [dim]equal mtime — choose manually[/dim]")
                    continue
                else:  # unknown -- (n)ewer was not offered
                    console.print(
                        "  [dim](n)ewer unavailable (timestamp unreadable); "
                        "choose (l)/(r)/(s)[/dim]"
                    )
                    continue

            break

        # Exact-match dispatch (not startswith): "leave" / "lookup" must
        # not silently keep local; "retry" / "remove" must not silently
        # delete the conflict file. (codex /review v0.9.0 — caught a real
        # silent-data-loss footgun the eng review missed.)
        if choice in ("l", "local", "r", "remote") or (
            choice in ("m", "merge") and merge_available
        ):
            changed_names = _changed_conflict_pair_names(
                canonical, canonical_before, cpath, cpath_before
            )
            if changed_names:
                core._print_error(
                    f"resolve stopped: {' and '.join(changed_names)} changed while the "
                    "prompt waited; both files left; run mm resolve again"
                )
                failed += 1
                continue
        resolved_before = resolved
        outcome: str | None = None
        promoted_target: Path | None = None
        if choice in ("l", "local"):
            # Capture peer's mtime BEFORE the unlink so we can bump canonical
            # past it afterward -- see _bump_canonical_mtime_post_resolve for
            # the load-bearing fleet-propagation rationale.
            try:
                peer_mtime = cpath.stat().st_mtime
            except OSError:
                peer_mtime = 0.0
            try:
                cpath.unlink()
            except OSError as e:
                core._print_error(
                    f"delete failed: {safe_terminal_str(cpath.name)} \u2014 {safe_terminal_str(e)}"
                )
                failed += 1
            else:
                if src_name != manifest.CODEX_MEMORY_SOURCE_NAME:
                    _bump_canonical_mtime_post_resolve(canonical, peer_mtime)
                resolved += 1
                outcome = f"kept local; discarded remote {safe_terminal_str(cpath.name)}"
        elif choice in ("r", "remote"):
            try:
                cpath.rename(canonical)
            except OSError as e:
                core._print_error(
                    f"rename failed: {safe_terminal_str(cpath.name)} \u2014 {safe_terminal_str(e)}"
                )
                failed += 1
            else:
                resolved += 1
                outcome = (
                    f"kept remote; promoted {safe_terminal_str(cpath.name)} -> "
                    f"{safe_terminal_str(canonical.name)}"
                )
        elif choice in ("m", "merge"):
            # (m)erge accept: write merged_bytes to canonical, drop sidecar.
            # Refuse silently when merge_available is False -- (m) was not
            # offered, treat any "m" / "merge" string as skip rather than
            # writing potentially-empty bytes from the binary-skip branch.
            if not merge_available:
                console.print(
                    "  [dim]merge unavailable for this file; "
                    "skipped (both files left on disk)[/dim]"
                )
                continue
            try:
                fsutil.atomic_write_bytes(canonical, merged_bytes, fsync=False)
            except (OSError, StorageError) as e:
                core._print_error(
                    f"merge write failed: {safe_terminal_str(canonical.name)} \u2014 "
                    f"{safe_terminal_str(e)}"
                )
                failed += 1
                continue
            # Sidecar unlink is best-effort: canonical already holds the
            # merged bytes, so a unlink failure is cosmetic. Stale
            # sidecars get reaped by `mm gc --conflicts` (30d TTL).
            try:
                cpath.unlink()
            except OSError as e:
                core._warning(
                    f"merged result written; sidecar unlink failed: {cpath.name} \u2014 {e}"
                )
            resolved += 1
            if merge_conflicts == 0:
                outcome = f"merged {safe_terminal_str(canonical.name)} (clean LCS merge)"
            else:
                outcome = (
                    f"merged {safe_terminal_str(canonical.name)} "
                    f"(contains {merge_conflicts} <<<<<<< region"
                    f"{'s' if merge_conflicts != 1 else ''}; "
                    f"resolve in editor)"
                )
        elif choice in ("p", "promote"):
            # Keep BOTH: rename the sidecar to its own first-class filename
            # (from-<peer>-<ts>). Capture peer's mtime BEFORE the rename so we
            # can bump canonical past it afterward. Without the bump, the local
            # half of "keep both" fails to propagate -- canonical's mtime stays
            # at its old value, the peer's manifest mtime is newer, and the
            # origin peer's next pull mtime-gates this device's local bytes out.
            # Same fleet-propagation rationale as (l)ocal -- promote means
            # keep-both ACROSS the fleet, not just locally.
            try:
                peer_mtime = cpath.stat().st_mtime
            except OSError:
                peer_mtime = 0.0
            target = _promote_target_path(canonical, short)
            try:
                target = _promote_conflict_file(cpath, target)
            except OSError as e:
                core._print_error(
                    f"promote failed: {safe_terminal_str(cpath.name)} \u2014 {safe_terminal_str(e)}"
                )
                failed += 1
            else:
                if peer_mtime > 0.0 and src_name != manifest.CODEX_MEMORY_SOURCE_NAME:
                    _bump_canonical_mtime_post_resolve(canonical, peer_mtime)
                resolved += 1
                outcome = (
                    f"promoted {safe_terminal_str(cpath.name)} -> {safe_terminal_str(target.name)}"
                )
                promoted_target = target
        elif choice in ("a", "abort"):
            raise typer.Abort()
        else:
            # Default-or-skip path -- includes (s)kip, plain Enter, and any
            # unrecognized input. Both files stay on disk; user can run
            # `mm resolve` later or delete the .sync-conflict-* manually.
            console.print("  [dim]skipped; both files left on disk[/dim]")

        if resolved > resolved_before and choice in ("l", "local", "r", "remote", "m", "merge"):
            _record_resolution(
                ledger,
                ledger_error,
                peer_id,
                src_name,
                sources_by_name.get(src_name),
                canonical,
                cpath_bytes,
                canonical_bytes,
                choice,
            )
        if outcome is not None:
            core._print_outcome(outputstyle._outcome_line("resolve", outcome))
        if promoted_target is not None:
            # Warn if the promoted file landed outside the source's sync
            # surface (an include_files source matches only exact configured
            # names -- a from- name will never be one of them).
            src_cfg = sources_by_name.get(src_name)
            if src_name == manifest.CODEX_MEMORY_SOURCE_NAME:
                core._notice(
                    f"{safe_terminal_str(promoted_target.name)} stays local to this machine."
                )
            elif src_cfg is not None and not _promote_target_will_sync(src_cfg, promoted_target):
                if src_name == manifest.AGY_BRAIN_SOURCE_NAME:
                    core._notice(
                        f"{safe_terminal_str(promoted_target.name)} stays local under the "
                        "Antigravity conversation sync rules."
                    )
                else:
                    core._warning(
                        f"{promoted_target.name} is under an include_files source and will not "
                        "sync until you add it to config."
                    )

    if failed:
        core._print_error(
            f"Resolved {resolved} of {len(walkable)}; {failed} failed.",
            fix="mm resolve",
        )
    else:
        core._print_outcome(
            outputstyle._outcome_line("resolve", f"resolved {resolved} of {len(walkable)}")
        )
    return resolved, failed


__all__ = [
    "_find_conflict_files",
    "_leftover_copy_warning",
    "_leftover_entry_key",
    "_promote_conflict_file",
    "_promote_target_path",
    "_promote_target_will_sync",
    "_resolve_interactive_loop",
    "_split_leftover_copies",
    "_synced_scan_dirs",
]
