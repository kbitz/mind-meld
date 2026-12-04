# Sync mechanics — load-bearing invariants

Read BEFORE editing any of these:

- `src/mind_meld/pullflow.py` — `_pull_core` / `notice_pending_syncthing_join` / `AppliedPeer` / `applied_clause` / `PullResult.applied_by_device`
- `src/mind_meld/meshflow.py` — `MeshResult` / `run` / `format_share_summary` / `compose_hook_breadcrumb` / `ATTENDED_REQUEST_TIMEOUT_S` / `ATTENDED_PASS_BUDGET_S` / `HOOK_REQUEST_TIMEOUT_S` / `HOOK_PASS_BUDGET_S`
- `src/mind_meld/syncthing.py` — `SyncthingState` / `read_state` / `PENDING_JOIN_FIX` / `pending_join_message` / `has_valid_device_id_check_digits` / `local_device_id_offline` / `ConfiguredDevice` / `MeshSnapshot` / `SyncthingWriter` / `SyncthingWriter.mesh_snapshot`
- `src/mind_meld/statusflow.py` — `status` / `_managed_syncthing_record` / `_syncthing_status_lines`
- `src/mind_meld/cli.py` — `_push_core`
- `src/mind_meld/cli.py` — `_sync_success` / `_sync_failure` / `_emit_sync_outcome` / `_owner_action_detail`
- `src/mind_meld/core.py` — `_SyncProgress` / `_start_sync_progress` / `_sync_progress_scan_callback`
- `src/mind_meld/core.py` — `_pause_sync_progress` / `_fetch_remote_manifest`
- `src/mind_meld/core.py` — `_recover_prior_manifest`
- `src/mind_meld/core.py` — `_filter_excluded_paths` / `_filter_disabled_sources`
- `src/mind_meld/pullflow.py` — `_drop_case_collisions_from_manifests`
- `src/mind_meld/fsutil.py` — `atomic_write_bytes` / `_fsync_fd` / `fsync_dir` / (see "Atomic write publication failures" below)
- `src/mind_meld/storage/local.py` — `LocalBackend.put` / `_needs_fsync`
- `src/mind_meld/lockedjson.py` — `locked_json_rmw` / `locked_json_snapshot` / (see "Shared JSON locking")
- `src/mind_meld/storage/keys.py` — `manifest_key` / `blob_key` / `data_prefix` / `device_key` / `parse_blob_key` / `is_content_hash` / `SYNCTHING_PREFIX` / `syncthing_record_key` / `parse_syncthing_record_key` / (see "Validated storage keys")
- `src/mind_meld/projectid.py` / `src/mind_meld/manifest.py` — `manifest_to_wire` / `manifest_from_wire` (see "Project identity on the wire (Track 90A)")
- `src/mind_meld/gcflow.py` — `gc` / `_do_gc` / (see "Own-device blob collection (Track 71A)"; also read init-devices.md)
- `src/mind_meld/cli.py` — `autopull` / `autopush` / `_auto_command_setup` / (see "Visible failures in automatic commands")
- `src/mind_meld/cli.py` — `_quarantine_corrupt_manifest` / (also read init-devices.md)
- `src/mind_meld/initflow.py` — `_register_and_save` / `_publish_syncthing_record_best_effort` / (also read init-devices.md)
- `src/mind_meld/attemptlog.py` — `write` / `run_details` / `_MESH_DETAIL_RE` / (also read events-retro.md)
- `src/mind_meld/manifest.py` — `walk_generic_source` / `walk_grok_source` / `walk_muse_source` / `walk_codex_memory_source` / `CODEX_MEMORY_SOURCE_NAME` / `CODEX_MEMORY_DIRS` / `codex_memory_dir_name` / `codex_memory_path_allowed` / `configure_codex_memory` / `codex_memory_to_wire` / `codex_memory_from_wire` / `confine_codex_memory` / `load_manifest` / `collect_tombstones` / `generate_tombstones` / `marker_skip_globs` / `BROWSER_PROFILE_MARKER`
- `src/mind_meld/core.py` — `_configure_codex_memory` / `encode_manifest` / `compute_mint_guard`
- `src/mind_meld/pullflow.py` — `_ensure_codex_memory_copies_dir` / `_remove_retired_codex_memory_copies` / `retired_copies_clause` / `retired_copies_detail`
- `src/mind_meld/config.py` — `CODEX_MEMORY_COPIES_DIR` / `codex_memory_copy_dirs_missing` / `memory_index_enabled` / `memory_index_embeddings`
- `src/mind_meld/memoryindex.py` — `desired_collections` / `refresh` / `remove_mm_collections` / `start_detached_refresh` / `read_state` / `diag_state` / `memory_index` / (see "Memory index refresh (Track 159A)")
- `src/mind_meld/manifest.py` — `nested_repo_root` / `nested_repo_skip_prefixes` / `nested_repo_roots_for_paths`
- `src/mind_meld/core.py` — `_prove_omitted_paths_absent`
- `src/mind_meld/cli.py` — `_warn_push_growth`
- `src/mind_meld/core.py` — `_freeze_nested_checkout_entries`
- `src/mind_meld/cli.py` — `_drop_unfrozen_checkout_files`
- `src/mind_meld/core.py` — `_incoming_nested_roots`
- `src/mind_meld/core.py` — `_filter_excluded_paths`
- `src/mind_meld/config.py` — `save_config` / `patch_config_on_disk` / `load_config` / the config.toml keys `exclude_patterns`, `disabled_sources`, `seen_sources` (TOML keys, not module symbols) and their consumer paths
- `src/mind_meld/seen_sources.py`
- `src/mind_meld/sourceflow.py`
- `src/mind_meld/sidecar.py`
- `src/mind_meld/pullhistory.py`
- `src/mind_meld/statedb.py` / `src/mind_meld/cli.py` / `src/mind_meld/recaptureflow.py` — `log_cmd` / `recapture` (history scope) / (see "Pull/push history log (Track 73B)")
- `src/mind_meld/pullplan.py` — `decide` / `Ledger` / `parse_from` / `PullPlanner` / `totals` / (see "Fast-forward, propagated deletions and anchors (Track 91A)"; also read conflicts.md)
- `src/mind_meld/pullflow.py` — `_deletion_candidates` / `_run_deletions` / `_move_into_copy` / `_make_copy_dirs` / `_copy_then_unlink` / `_remove_owned_copy` / `_classify_with_ledger` / `_apply_fast_forward` / `_ledger_verdict` / `_own_lookup` / `deleted_clause` / `ledger_notice`
- `src/mind_meld/core.py` — `MintGuard` / `compute_mint_guard` / `stamp_left_out` / `observe_anchors` / `publish_anchors` / `stamp_ancestry` / `record_published` / `load_ledger` / `flush_ledger_files` / `commit_ledger` / `ledger_cause`
- `src/mind_meld/manifest.py` — `scan_roots` / `scan_root_for` / `write_anchor` / `read_anchor` / `ANCHOR_NAME`
- `src/mind_meld/retention.py` — `_gc_deleted_copies`
- `src/mind_meld/resolveflow.py` — `_record_resolution`
- `src/mind_meld/syncdiag.py` — local historical pull and anchor observations
- `src/mind_meld/syncthing.py` / `src/mind_meld/statusflow.py` — `_peer_states` / `_overdue_peers_line` / `_format_peer_state` / `_syncthing_status_lines` / `_syncthing_diag` / `_print_syncthing_diag` / `src/mind_meld/pullflow.py` — `_record_peer_cursors` / `src/mind_meld/statedb.py` — `read_cursors` / `commit_cursors` / `src/mind_meld/core.py` — `_manifest_cursor_hash` / `_manifest_content_hash` / `ManifestFetch.canonical_hash` / `_prefetch_manifests` (`canonical_hashes_out`) (see "Syncthing state and each peer's push (Track 92A)")

Tests pinning the invariants below: `tests/test_integration.py::TestGCSafety` (own-device collection), `tests/test_integration.py::TestExcludePatterns5C`, `tests/test_integration.py::TestDisabledSourcesTombstoneSuppression`, `tests/test_integration.py::TestCompleteSnapshots`, `tests/test_case_collision.py`, `tests/test_recover.py`, `tests/test_recovery.py`, `tests/test_pullhistory.py`, `tests/test_statedb.py`, `tests/test_seen_sources.py`, `tests/test_sourceflow.py` (source-command outcomes and the config-write stop), `tests/test_manifest_fuzz.py`, for the Track 91A ledger, deletions and anchors `tests/test_pullplan.py` (the rule), `tests/test_pullflow.py` (the deletion protocol), `tests/test_push_anchors.py` (anchors, mint guard, `left_out`, and ancestry), `tests/test_projectid.py` (fleet sequences, `Machine`) and `tests/test_statedb.py` (the tables), and for Track 92A Syncthing inspection and peer push state `tests/test_syncthing.py`, `tests/test_diag.py`, `tests/test_pullflow.py`, `tests/test_projectid.py` and `tests/test_statedb.py`, and for Track 157A Codex memory copies `tests/test_codex_memory_source.py`, and for Track 159A memory index refresh `tests/test_memory_index.py`.

---


## Attended terminal outcome (Track 78A)

For non-preview push/pull, the outer `_sync_outcome` owns the final plain-text
outcome lines (Track 129B): on success, `_sync_success` returns `list[str]` with
one `outputstyle._outcome_line(verb, part)` (`<Verb>: <part>.`) on stdout per thing
that happened; on failed/incomplete/interrupted/refused, `_sync_failure` returns
two lines on stderr (`outputstyle._error_line(...)` followed by `outputstyle._fix_line(...)`,
i.e., `mm: error: <Verb> <state> [<cause>]: ...` and `Run: <command>` on its own
last line). A confirmed Syncthing introducer clear is printed on stdout even
when the sync reports a failure, before the two failure lines. Default and
verbose share the same grammar.
Flush stdout and stderr before that write, then flush its stream. Delivery to
a broken pipe is not guaranteed; reporting failure never retries sync or undoes
known effects. Auth/migration/conflict prompts and read-only previews keep their
existing behavior. No global stream interception is used.

```text
setup/auth -> mm lock -> unchanged core / publication ledger
                        -> invocation-local accepted or recovered result
           -> capture receipt -> unlock -> eligible update
           -> history command_scope notice -> attended run record/notice
           -> flush streams -> per-thing outcome lines (or 2-line error) -> explicit exit
```

Push hands its result off immediately after manifest acceptance, before
fallible reporting/maintenance. Pull hands off its recovered result after
bookkeeping/fsync and before optional summary/rethrow. Observers only store
facts; there is no rescan, replay or rollback. Core unexpected/interrupt objects
still propagate unchanged. The outer attended boundary translates them to exit
1 after cleanup; it emits no Click Abort/default traceback afterward. A compact
trusted-frame trace is verbose-only (class, safe errno, basename/function/line;
no messages, source lines, locals, paths or cause messages).

Push display counts are recomputed from accepted user-file diffs after upload
holds. Existing content_files/content_changed evidence and GC semantics stay
unchanged; invocation-only published_content_files, usage_published,
catching_up_readers, and metadata/selection/repair facts distinguish accepted
bytes, usage publication, metadata, selection and repair. Usage publication
(`PushResult.usage_published`, Track 171A) compares newly published own-device
`mm-events` rows (host usage totals, Claude session totals, Git commits, and
queued `origin="catchup"` rows) in accepted files after upload holds against
this machine's last published snapshot from the prior accepted manifest
(including recovered sidecar entries), via `cli._read_published_usage_baseline`,
`cli._changed_own_event_files`, and `cli._published_usage_changed`. The day file
written by attended capture still requires verified publication proof from the
existing row-revision check before its rows count. Pulled peer event files,
timestamp-only re-appends, `mm-push`, empty non-catchup `git-snapshot`,
unchanged `sessions-snapshot` (order-insensitive across project rotation),
coverage/metadata-only changes, and reader dropouts without increased totals are
ignored.

Own-device files must match the device ID and UTC date in the daily filename.
The events directory and JSONL extension can vary in case. The snapshot search
stops once older days cannot change either winner. Changed older days prove
their delta from the accepted prefix or share the one bounded encrypted-blob
read budget. If prior bytes are unreadable, changes that depend on those bytes
remain inconclusive.

Usage publication and deadline-stopped attended host readers
(`PushResult.catching_up_readers`, in canonical `HOST_USAGE_TOKEN_SOURCES` order)
render on the lead `Push:`
outcome line: `; usage published` only when published usage totals or queued
catch-up data changed (e.g.
`Push: 10 content changes published; usage published.`,
`Push: no content changes; usage published.`), `; no new usage` when the lead
is `no content changes` or readers are catching up without new usage
(`Push: no content changes; no new usage.`,
`Push: no content changes; no new usage (Grok catching up).`), and
`(<readers> catching up)` in
parentheses when `catching_up_readers` is non-empty (e.g.
`Push: no content changes; usage published (Grok catching up).`). Non-empty
leads without changed usage or catching-up readers (including content, metadata,
selection, or repair pushes whose usage totals did not change, or when
`mm-events` is disabled) omit the usage clause, and `Push: no enabled sources.`
stays unchanged. `--verbose` still prints `Host usage published (manifest accepted).`,
and `mm status`/`mm diag` still report full publication proof; usage rows are
never counted as user files. Held counts print on their own outcome line
(`Push: 1 file held.` / `Push: N files held.`); paths/reasons are verbose. Pull
records per-peer applied counts (written, merged, and conflict copies) in
`PullResult.applied_by_device` and renders the attended success lead via
`pullflow.applied_clause` (`<n> content change(s) from <device>`, sorted by
sanitized display name via `safety.safe_terminal_str`, omitting peers with zero
applied files, with conflict copies still appended on the lead line). A name
that is blank after sanitization uses the sanitized device ID as its label.
`PullResult.total_applied` stays unchanged for failure/incomplete lines and
other clauses, with distinct skipped/failed counts across the selected scope,
not as unique paths; skipped counts are omitted from the default `Pull:` outcome
line and available in `mm pull -v`, `mm status`, and `mm diag`. A pull that only
skips newer local files prints `Pull: no changes.`. Track 91A's deleted clause,
`older` clause, `waiting`
clause, and `old_form` clause each emit as their own `Pull: <clause>.` line on
success (see "Fast-forward, propagated deletions and anchors (Track 91A)"). No
peers/no sources are explicit branch facts.

A positive failed-file count ends attended pull with
`mm: error: Pull incomplete [result-degraded]: ...` followed by `Run: mm diag`
and explicit exit 1 **after** writing its
existing degraded run record. Autopull retains exit 0, per-file warnings and its
`N file(s) failed` breadcrumb. Conflict-fail preflight keeps exit 3 before writes.
Original command failure wins over optional finalizer/output failures; accepted
or applied effects remain visible. Unknown effects direct read-only diagnosis
before retry; no blind retry advice or repair guarantee is added.

`_sync_failure` delegates remedy selection and trailing-repeat stripping to
`outputstyle._fix_for(msg, fallback=command)`. It keeps curated refusal text intact,
including any alternative remedy it names (such as `mm disable-source <name>`),
and drops only a trailing `then run/retry <cmd>` or `. Run/— run <cmd> first` step that repeats the selected `Run:`
command: `mm update` (newer/unsupported format), `mm migrate-config`, `mm init`,
`mm push` (snapshot refusal), else `mm diag`. Conflict-fail preflight selects
`mm pull --conflict-mode keep-both`, or `mm diag` for predicted local failures. Uncaught `MindMeldError` text is kept; other
unexpected errors show only their class name. Setup, authentication, lock-held
and refused stops, and setup/crypto-session errors without a returned result,
report no content published / no files applied. Counts are singular at 1
(`1 content change from <device>` on pull success, `1 file applied` on pull
failure/incomplete, `1 content change published`, `1 file held`). The `MINDMELD_PASSPHRASE`
remedy replaces a passphrase error only when stdin is not a terminal. A
no-source attended push ends `Push: no enabled sources.` and records run cause
`no-changes`, not `ok`.

Presentation never changes quiet/attended execution, budgets, warming, locks,
encryption or schemas. In a real terminal (`not verbose and not dry_run and not console.is_dumb_terminal and core._console_is_terminal()`), attended `mm push` and `mm pull` render a transient Rich spinner (`_SyncProgress`) with phase labels, measured batch counters (`updateprogress.UpdateProgress`; pull counts per source batch; attended push adds per-phase counts via `_sync_progress_count`), and elapsed seconds `· <elapsed>s` per phase on both commands (pull's Syncthing delivery wait holds its phase timer across changing file counts via `hold_phase_timer`), animated by a 100 ms daemon ticker thread that joins with a bounded timeout on shutdown (`_stop_sync_progress`), repainting per-file advances at ticker rate (phase changes and first/final files paint at once; synchronous refreshes can still wait on terminal output). During push's `Scanning sources` phase, attended terminal runs pass `core._sync_progress_scan_callback()` into `build_manifest_v2(on_progress=…)` so the detail column shows `<source> <scope>` ahead of the elapsed suffix (sanitized via `safety.safe_terminal_str`, capped at 48 characters, rendered non-forced through the 10 Hz gate, and cleared once the scan returns). In `_pull_core`, the post-apply maintenance block runs under `Finishing pull`, and on normal completion `_print_pull_summary` runs inside `core._pause_sync_progress()` rather than stopping the spinner; on both `push` and `pull`, the spinner stays live through the post-sync tail (mesh checks, pending-join notices, memory-index refresh when enabled, and `Checking for updates`), stops via `on_upgrade_available=core._stop_sync_progress` when a newer release is found, pauses around mid-run warnings or interactive conflict prompts on the push/pull paths (`_pause_sync_progress`; leaf-module warnings cannot pause it), and is torn down finally by `_sync_outcome` before the final outcome lines. A successful `mm push --verbose` with recorded phases prints a `Phase timings:` block before the `Push:` outcome lines. Each phase shows elapsed milliseconds and includes its allowance when one was recorded. `mm update` and a foreground automatic update during an attended terminal `mm push` or `mm pull` run through the same `_SyncProgress` (`_installer_progress`). Progress/capture/cache/budget/nested notices are verbose;
actual degradations reach existing status/diag evidence, including failures
without a returned result. When a non-verbose attended `mm push` succeeds with a
recorded `degraded` run, `cli._sync_outcome` inspects `state.get("record")` via
`cli._owner_action_detail` and emits one `mm: notice: <detail>` line on stderr
via `core._notice` immediately before `_emit_sync_outcome` writes `Push: ...` to
stdout for the first recorded degradation that names an owner command (`Run mm ...`,
``run `mm ...``, or `mm disable-source ...`), while skipping advisory zero-repository
discovery (`events_tail._ROOT_DISCOVERY_EMPTY_DEGRADATION`), missing `mm-events`
folder warnings already emitted via `core._warning`, and auto-continuing or
auto-retrying catch-up details (`the next attended mm push continues it` /
`the next attended mm push retries automatically`). If the same run reports
automatic Git catch-up, the held-cursor detail stays in the run record and its
recapture notice stays quiet. Actionable/data-at-risk warnings remain visible in
all modes before the outcome: growth, migration, missing custom events root,
unsafe/corrupt peer skips, kept conflict copies, files deleted because a peer deleted them (autopull prints one `mm:` line), apply/fsync/recovery failures,
unavailable history/run evidence, and piped/`--verbose` actionable update faults (on a terminal without `--verbose`, `_emit_update_lines` prints the update's `Updated mm <old> → <new>.` or `mm: notice: … Run: mm update` line after a successful sync's outcome line, and before a failed sync's failure lines so the sync's `Run:` line stays last; cancellation keeps its existing notice and reinstall remedy, while nudges for installs mm cannot update keep their prior ordering). Automatic successful changes and no-ops
are silent; existing automatic error/exit policies remain. The emitter census
and isolated transcript are implementation artifacts, not live fleet acceptance.


## Project identity on the wire (Track 90A)

Claude keeps a project's memory in `~/.claude/projects/<folder>/`, where
`<folder>` is the checkout's path with every non-alphanumeric character replaced
by `-`. That name is machine-specific, so the same repository checked out at two
paths, or on a Mac and a Linux box, was two projects. `projectid.py` (a leaf)
and the codec in `manifest.py` publish a machine-independent name instead.

**One codec, at the byte boundary.** In memory every manifest carries **local**
folder names: walkers, tombstones, diffs, holds, freezes, uploads, apply,
previews, status, history, `exclude_patterns`, `synclog` and the sidecar never
see a wire name. `core.encode_manifest(local_manifest, *, wire_names, ...)` is
the one production path to published bytes: it maps through
`manifest.manifest_to_wire` (a copy, never a mutation) and stamps
`"wire_names": true` and `wire_folders` on the local `claude` entry in place, so
the sidecar keeps them. `load_manifest` ends with `manifest_from_wire`, once per
decoded manifest, requiring the marker `is True` and never raising on shape. The
sidecar is read through `normalize_manifest`, not `load_manifest`: it is already
local. Only the source *named* `claude` is mapped; a renamed claude-type source
keeps machine-specific names. `ProjectFormState` (`core.project_form_state`) is
the one decision for push, its dry run and `mm status`, and reads no device record.

**Names.** For a `projects/<folder>/...` key: (1) the folder owns an identity,
`@git-<quote(identity, safe="")>`; (2) it equals the encoded home, `@home`;
(3) it sits under it, `@home-<rest>`; (4) otherwise literal. No encoded name
contains `@`, and percent-encoding removes `/` and `:`, so a wire name is one
path segment that `_validate_rel_path` accepts (a hostile remote with `..`
stays inside that segment). The identity is `projectid.project_identity`: the
canonical `host/path` of a network `origin` (`https`, `http`, `git`, `ssh`, or
scp with user `git` or none) with a non-default port kept (`host:port/path`),
another ssh user kept (`user@host/path`, with a leading `/` kept, so a path
relative to that user's home differs from an absolute one) and no password, ever.
A query or parameters on the last path segment are dropped; `?` or `;` in an earlier
segment means no identity. Local paths, `file://`, a loopback or unspecified host, a
remote helper (`gcrypt::`), host-only forms, control characters and a malformed URL
or port have none. This
name authorizes writes and deletions, so it is stricter than `retro-fleet`'s
`canonicalize_remote_url`, which still groups loosely.

**The index.** Built lazily, once per process, over every directory under the
`claude` source's `projects/`, on a daemon worker with a 2 s wall-clock cap
(about 60 ms measured at 361 folders). A folder owns an identity when decoding
its name by descent from the filesystem root (never following a symlink, with a
per-run listing memo) gives exactly one directory, that directory has a `.git`
directory with `HEAD`, and its `.git/config` (`RawConfigParser`; a quoted or
escaped value, an inline comment or continued line, a section spelling the parser
misses, an `include` or a parse failure asks git itself about this file only, with a
2 s timeout, so it never reads a parent repository's config) names
a network `origin`. No git spawn on the common path, no transcript read, no walk
of the home folder. `FileNotFoundError` and `NotADirectoryError` mean gone; any
other failure, including a non-regular `.git/config`, and a timeout, mean
*indeterminate*: the folder keeps the identity recorded for it in this machine's
sidecar (`wire_folders`, injected by `core._configure_project_names` because
`sidecar` imports `manifest`, and read only when the index is built), so a stale
mount or a hook with narrower disk permissions never flips a folder to
home-relative. One odd folder never stops the others. Each identity has one owner,
and a folder owns one identity: folders holding `memory/` first, then the smallest
encoded name; a retained identity competes only when nothing resolved; next, a
folder deleted from `projects/` whose recorded checkout still resolves to that
identity, so deleting a project's folder is a real deletion; a linked worktree's
nomination of its main checkout, and the current directory's main checkout (pull
paths only, `projectid.allow_cwd_candidate()` at `_pull_core` entry, probed on its
own daemon thread under the same deadline), join only when the identity has no
other candidate. Non-owners publish home-relative. Linked
worktrees own nothing (Claude writes to the main checkout's folder); a
submodule, a bare layout, no `origin` and a local-path remote are home-relative.
`mm diag --json` reports the index as `project_index`. Under pytest the codec stays off unless
`MM_TEST_WIRE_HOME` (`projectid.WIRE_HOME_TEST_ENV`) is set, so existing fixtures behave as before.

**Loading.** `@git-<x>` goes to the folder owning that identity, else stays
literal and is **unplaced**. `@home` forms go to the encoded home unless that
folder owns an identity (then they stay literal and are dropped as
*superseded*: an identity-owned folder takes only identity names, so a stale
copy can neither union into its memory nor delete from it). A literal that names
an owned folder, or any entry whose local name another entry already holds,
becomes `@lit-<folder>`: displaced entries move and never drop, so `mm gc`
keeps every sha. An unmarked entry (a peer still on path names) whose
`base_path` ends in `.claude` under a different home: a folder equal to or under
the publisher's encoded home becomes `@old-<folder>`. Tombstone keys follow the
same rules; one whose source has no entry passes through both ways, except that an
`@` name used only by deletion records (published with the source disabled or the
codec off) maps by the marked rules in any entry, because it names its own
provenance.
`projectid.unplaceable_reason(folder)` reads the name only: `@git-` unplaced,
`@old-` old form, `@home` / `@lit-` superseded. `core._filter_excluded_paths`
drops those in files and tombstones of `claude` at its existing pull, push, diff
and status sites, including on its fast path, so such an entry is never applied,
never tombstoned and never reaches the omission proof. The one exception is push's
own prior (`own_prior=True`), which keeps its deletion records under `@git-` and
`@home` names: the owner or home can come back, and dropping the record would undo
the deletion on the next pull. Pull writes one
`excluded` history row per peer per run for them, and leaves that peer's conflict copies
in place, because one may be the only manifest naming memory it did not apply and that
peer's `mm gc` reads its manifests. `walk_claude_source` skips a
project directory starting with `@`.

**A moved checkout mints nothing.** A publisher records
`wire_folders: {"@git-<x>": "<its local folder>"}`. On load, when the recorded
folder differs from the identity's current owner here, the owner joins an
in-memory `moved_folders` (kept by `_merge_manifests`, never serialized and
stripped if a manifest carries one). `core.reconcile_recovered_prior` does the
same for a recovered prior, adding the recorded folder too, because a sidecar's
files sit under it, and doing so when the identity has no owner now. A marked
entry published from another Claude folder (`base_path` differs: a peer, or this
machine before its home or `claude` path changed) adds every local folder it maps
to, so moving the Claude folder mints nothing either, and so does an unmarked own
prior from another Claude folder. A `projects/` that cannot be listed does the same
for every name form and every kind of prior, for the folders that hold files: an
outage is not a mass deletion. A deleted folder's recorded owner still stands in an
outage, so a pull restores what peers hold and can deliver. Recovery respells a sidecar's
deletion records the way a healthy load would.
`generate_tombstones` skips paths under it, and `core.content_counts` /
`iter_content_diffs` do not count a prior entry under a moved or unplaceable
name as deleted, or a local file with the same sha and subpath as new. A remote
change therefore republishes once (`Push: project names updated.`) and mints
nothing; `republish_due` refreshes `wire_folders` on a push with no other change.

**Unplaced memory** stays encrypted in its publisher's `data/<id>/`, referenced
by its manifest; nothing is written locally. `mm status` prints
`Not placed here: N files in M projects ...` (once per `(identity, rel path)`
across peers, from `core.project_name_report`), `mm pull --dry-run --verbose`
lists them with a clone hint, and a join adds the line once. It is not
`waiting`, not `degraded`, changes no exit code and prints nothing on push or a
default pull. Unplaced and old-form counts are not "pending" for O3.2's 24 h
warning (see "Syncthing state and each peer's push (Track 92A)" below). A peer still on path names shows as
`PullResult.old_form_peers` (`312 files from Mac B wait until it publishes
shared names (mm status)`), kept apart from `WaitingPeer` because it waits on a
person. A marked peer's stale 0x02 conflict copy adds no such row: that machine
has switched, and no remedy on it would clear the copy.

**The first push.** `switch_due` (codec on, own prior not marked, `projects/` listed) and
`republish_due` join push's no-op check with their own wording
(`Would refresh manifest (shared project names)`), upload no content blob outside
`mm-events`, mint no tombstone, are not content changes and run no GC. The marker
is set exactly when the envelope byte is 0x03. A push that cannot list `projects/`
does not switch (`switch_held`): nothing would own a project, so its deletion records would
take home names its folder ignores once it returns. It publishes the old form, and an attended
push and `mm status` say project memory is not published; `mm diag --json` reports `project_index.reason` as
`projects_unlisted`; autopush stays quiet. The next listed push switches with those records
still held. Because the held push dropped the project files from its manifest, that push
republishes them as content and can run GC, so it is not the no-content switch above. A symlinked
`projects/` is the exception: `_filter_symlinked_paths` has already dropped those records from
the prior, so a deleted file can return, and a live symlink lists, so it switches with no hold.
The decision reads the index encoding reads, so one listing decides both, and a machine with no
`projects/` at all stays on the old form until the folder exists. Post-push GC does not run while
`projects/` cannot be listed, on a held or a switched machine: that push dropped those references
without seeing the files. The gate delays the sweep rather than preventing it: a later listed push
without those files collects their blobs. It holds for the whole push once the index saw `projects/`
unlisted; when the index was built before a mid-push loss, it re-lists, so a folder back by then
lets that push collect them too. Explicit `mm gc` has no gate. A machine with no `projects/` collects nothing
post-push until the folder exists, so `mm gc` is its remedy. A machine with no readable prior
publishes the new form at its next listed push and mints nothing; one with no resolvable
home publishes the old form. Rollback past the switch is unsupported.

**Limits (accepted, owner-visible).** Linux's folder encoding is unmeasured
(L1 in the plan); a long name Claude might shorten and a non-BMP character
(Node encodes it as two UTF-16 units) are unverified; a fork, an SSH alias host,
a different path case, or `ssh://` and `https://` on a non-default port is a
different identity, visible as not placed on both sides; a checkout that is gone
or on an unmounted disk flips that folder to home-relative until it returns
(a peer on another layout may keep a duplicate home-relative copy that its
identity-owned folders ignore); deleting a folder whose checkout is gone mints
no tombstone, so peers keep their copies; a stale copy of a project under a path
identity-owned elsewhere stays local and harmless; a literal outside-home name can
reach an identity-owned folder at the same path; folder names decode lossily, so a
deleted `~/my_proj`'s folder resolves to a live `~/my-proj` and publishes under its
identity (two live candidates are ambiguous and own nothing); the current-directory
rule both places a project's memory in, and later publishes memory from, any
directory whose `.git/config` claims that origin, unattended through `mm autopull`
(decided in the plan); an ssh user name is kept as written, so a token used as one
reaches the sidecar and `mm diag --json`; a query string is dropped, so two
repositories differing only by it share an identity; a project folder deleted during
a push that cannot read its checkout, or whose index runs out of time, mints nothing,
so peers keep their copies (a false tombstone would block the project fleet-wide); a
file deleted on the old form, in a folder already gone when a machine switches, can come back on
any machine that owns the project, on any pull, for the rest of its 30 days: nothing ties that
record to the project, a machine owning it reads the home-relative name as superseded, and its
next push republishes the file under the identity (the owner, 2026-10-31, who removed the first-switch
spelling rather than patch it, and accepted this scope). On the switching machine itself, a pull
elsewhere leaves the folder gone; a pull inside that checkout, or anything that recreates the
folder, makes it an owner too. The same holds for a file in a folder gone since the last old-form
push. A linked worktree's folder that still nominates the removed folder as owner is the
exception: all that folder's records, earlier ones included, publish identity-wide as after any
switch, so a peer in another layout stops receiving those names until they expire. A live
folder's old-form record publishes under whatever origin sits at that path at the switch, so a
path re-cloned from another repository inside the 30 days can suppress that repository's
same-named file across the fleet until the record expires. A live folder whose checkout is
unavailable, or whose index runs out of time, at the switch publishes its deletion records
home-relative, so once it owns the project any pull can restore those files. A push that loses
`projects/` between the manifest load and the scan mints for every file it cannot see. On a
switched machine, or one whose index was built at the load, those records publish identity-wide,
suppressing those names across the fleet until the files return and the next push clears them,
or for up to 30 days; earlier releases minted on the same absence path-scoped, which a same-home
fleet honours too. On an unswitched machine whose index is built later, the push holds and the
records stay home-relative for a folder that does not return. Track 91A re-checked these limits when
tombstones began to delete; what each became follows this paragraph. A peer with a withheld name keeps all its conflict copies until its next publishing push, so a
dormant peer's copy can outlive a deletion's 30 days; `mm pull` with `claude` disabled strips
that source before the withheld check, so it can clean a peer's conflict copy that alone names
unplaced memory, as it does for any disabled source; a
push while `projects/` is missing publishes those folders' removal, so a file deleted
just before it mints nothing and can return, and an identity folder with no deletion
record then restores only on a pull inside its checkout; if no push ran during the outage, once `projects/`
exists again, by a pull or by Claude, whatever is still absent reads as deleted at the
next push, including a peer's blob not yet delivered, as every earlier release treated
any absence; own
manifest recovery combined with a home rename or a folder gaining a remote can leave
one deletion record under the old spelling; a hand-edited `.git/config`
with two spellings of `origin` can read differently from git; `mm diff` lists a renamed project's files
as `+ push` where `mm status` reports only the rename; `mm status` and `mm diag`
read each peer's whole manifest with no time bound; 14 of the 17 no-remote folders measured were dead paths;
`autoMemoryDirectory` is unsupported.

**What those limits became when tombstones began to delete (Track 91A).** A record
now carries the sha256 of the version it deletes, and a peer deletes only identical
bytes it last synced from that peer (see "Fast-forward, propagated deletions and
anchors" below). Each limit above falls in one of these classes:

- *No deleting effect: the name differs on each side, or no tombstone is minted.*
  Unmeasured Linux encoding, long names, non-BMP names, a fork, an SSH alias host,
  path case, port form, two spellings of `origin`; a checkout that is gone or on an
  unmounted disk; deleting a folder whose checkout is gone; a stale copy under an
  identity-owned path; an index that runs out of time; a dormant peer's conflict copy;
  a pull with `claude` disabled cleaning a peer's conflict copy; the ssh-user token
  (a privacy limit); `mm diff` and `mm status` reading each peer's whole manifest;
  `autoMemoryDirectory`.
- *Suppress only (hash-less).* Old-form records, including the live-folder origin
  case and the unavailable-at-switch case, carry no hash. They never delete; they keep
  their old effect of stopping re-download. A hash-less record is not retired, because
  that would drop the suppression and the records age out in 30 days anyway: a file
  can return, never be lost.
- *Bounded by hash and base.* A literal name reaching an identity-owned folder, lossy
  folder names, a query-only difference, the current-directory rule and a recovery
  that leaves a record under an old spelling can now delete, but only bytes that
  peer itself published to that same path and this machine last synced from it.
  Unchanged suppression can still delay a same-named file for up to 30 days.
- *Fixed.* A push that loses `projects/` between the manifest load and the scan, and
  an outage with no push whose absent files used to mint at the next push: a returned
  or recreated scan root has a new token, so nothing under it mints and a pull
  restores (see "Anchors and the mint guard" below).
- *Unchanged and safe.* A push while `projects/` is missing still drops those
  folders' files with no tombstone, and they return by pull.
- *New and named.* A folder moved away and returned during a single scan keeps its
  token and can mint (out of reach); a lost database can let one machine mint a second
  record, bounded by hash and base.

The five items re-checked before this Track began, as they stand now:

1. *Outage, no push.* Fixed. A returned scan root has a new token.
2. *Loss between the manifest load and the scan.* Fixed. The token is read after the
   scan, at the guard.
3. *A file deleted on the old form, in a folder already gone at the switch, can return
   on any machine owning the project.* Not retired: its record has no hash, so it
   deletes nothing and only suppresses. Its effect stays: a file can return, never
   be lost.
4. *A linked worktree's folder nominating a removed main folder; a live folder's
   old-form record under whatever origin sits at that path.* Old-form records carry
   no hash, so they delete nothing. A new hashed record published identity-wide
   deletes only bytes that peer itself published to that path. Suppression can delay
   a same-named file for up to 30 days.
5. *The post-push GC gate only delays the sweep.* It holds while `projects/` cannot be
   listed and now also while the push left files out (`PushResult.left_out_files`);
   explicit `mm gc` has no gate. Blob collection removes this device's store blobs,
   never a local file, and tombstones do not drive it. The residual: a file only this
   machine held, lost before any peer received it, loses its blob at a later push that
   leaves nothing out or at `mm gc`. This is the same loss as before the Track and is
   the owner's to accept or fix.

## Fast-forward, propagated deletions and anchors (Track 91A)

Until this Track a pull never deleted anything, and every peer edit to a file this
machine had not touched was a conflict. Three pieces change that and only work
together: the **ledger** (what this machine remembers about each path), the **pull
rule** built on it (the table is in
[conflicts.md](conflicts.md#the-pull-rule-last-synced-base-ancestry-and-the-mtime-guard-load-bearing-track-91a)),
and **propagated deletions**, which are safe only because a push mints a deletion
record just for a file this machine held and can prove gone (**anchors**). Read all
of them before touching any one.

**The ledger.** Migration 2 in `statedb.py` adds two tables with no compat bump, so
an older reader keeps working and ignores them:

- `peer_base(peer, source, path, sha)`, key `(peer, source, path)`: the full sha256
  this machine and that peer last agreed on for the path.
- `seen_version(source, path, sha, time, kind, deleted_by)`, key
  `(source, path, sha)`: `sha` is the 16-hex **prefix** (the spelling `from` uses);
  `time` is integer microseconds, kept strictly increasing per path; `kind` is
  `held` (this machine built, wrote or published that version), `ancestor`
  (inherited provenance of a version it held), or `seen` (a conflict-only
  observation). Only `held` can be the local baseline; inherited provenance is
  never evidence of having held those bytes. `deleted_by` is a nullable device id, stamped when a
  followed deletion removed that version. Rows older than 365 days are pruned in
  the commit.

Keys are local rel paths. `mm-events` keeps no rows (its tombstones never delete;
its files use the peer base only and it publishes no `from`). `core.load_ledger`
reads both tables read-only. An absent database, or a v1 database without the
tables, is a normal empty ledger (a fresh machine) and is silent. Any other read
failure gives an unreadable ledger (`Ledger(readable=False)`): nothing counts as
held, nothing is committed, the pull rule falls to the no-base fallback and **no
file is deleted**. The cause is reported and never fatal: `busy`, `too-new`,
`corrupt`, `interrupted`, `unavailable` or `unreadable`. An attended pull prints
`mm: notice: <cause>. Fast-forward and deletions are paused: ... See <README
History database>`, autopull records `degraded: pull ledger unavailable (<cause>)`,
and a push that cannot write the ledger prints `mm: notice: pull ledger
unavailable (<cause>); deletions are paused. See <README History database>`
(autopush: `pull ledger unavailable (<cause>)` in its `degraded` breadcrumb). A dry run reads with `connect(read_only=True)`
and never creates the database. `pullplan.Ledger` is a pure in-memory overlay
(`pullplan` is a leaf): bases, held versions and ancestry update in memory after each
settled outcome, in apply and planner alike, so a later peer in the same pull
sees them. Ordinary settlement commits at pull end, with a separate transaction
before the deletion pass moves its first file, and once after a push.

**Who writes it.** A pull (its deletion pass, and its `finally`), a push
after its manifest is accepted, and each successful `mm resolve` choice of
`(l)ocal`, `(r)emote` or `(m)erge` (`resolveflow._record_resolution`), all under
the mm lock. Each transaction is
the innermost lock
(`core.commit_ledger` → `statedb.commit_ledger`, writing only rows that changed).
A push records every published version as `held` (`core.record_published`) and
clears any `deleted_by` stamp on a path it publishes again. A pull records an outcome
only as the table in conflicts.md says; failed, waiting, symlink-skipped, `older`,
`held` and `stale` files record nothing. On an aborted pull the inline keep-local
rows are dropped from the batch (`Ledger.flush_deferred` runs only on the normal
path).

**Durability decision.** The two tables
stay in the existing rollback journal (`journal_mode=DELETE`) with
`synchronous=FULL` and no `fullfsync`: the same level as the file flush below. No
WAL. The tables are rebuildable, so a corrupted database costs a rebuild, not data.
No `incremental_vacuum` (rows are small and pages reuse) and no re-measurement
receipt (no sync logic reads history). **A base is never more durable than the bytes
it describes.** After a power loss, damaged bytes with a base equal to the remote
would read as a local edit, be skipped, be published and fast-forward good copies on
peers. So before the commit the pull flushes (`core.flush_ledger_files`): plain
`os.fsync` (`fsutil.fsync_file`, the same level as the database; `F_FULLFSYNC`
per file would cost minutes on a first pull) of every written, merged or
kept-conflict-copy file a recorded row describes. Matching canonical files and
agreeing no-op applies or merges also flush their bytes and parent directory when
they establish pending ledger rows; already-settled matches skip this work. A file
whose flush fails is dropped
from the batch (`Ledger.discard`) and the next pull re-derives it. A directory-fsync
failure (`_fsync_touched_parents` warnings) skips the commit entirely, on the normal
and the interrupted path. A busy, too-new, corrupt or full database records nothing,
prints the notice above and fails no sync.

**Lost-base recovery.** The base is rebuilt: the next pull records the base for every
file whose bytes match a peer's. Until then the no-base fallback runs (today's
mtime and union rule, where the peer published no ancestry), so a deleted line can
return through the union, and **no file is deleted** (a deletion needs this
peer's base to equal the record's hash). README's move-aside remedy is therefore
safe, and the recovery copies of deleted files live outside `state.db` and survive
it. One residual: the stamp that stops a follower minting a second record lives in
the same database, so a lost database can let one machine mint a second record for a
file it followed. The second record carries the same hash, so it deletes only
identical bytes a peer's base names.

**Provisional tables.** Migration 5 (Track 143A) dropped `ledger`, `own_log`
and `displaced`, which no release read or wrote, without a compat bump.

**Ancestry: the `from` field.** A manifest file entry gains `"from": [<16-hex sha
prefix>, ...]`, newest first, at most 16, omitted when empty; an unchanged entry
keeps the list it published before only when the newest held baseline is absent
or still equals those bytes. Pulling another version and then reverting to the
last published bytes rebuilds the list, even without publishing the intermediate
version. An unreadable ledger preserves prior ancestry for unchanged bytes.
`core.stamp_ancestry` builds it from the versions this machine held at that path,
their inherited ancestry, and the prior entry's sha. The newest held baseline
comes before inherited rows learned by a later byte-equal match, so the 16-entry
cap cannot drop that immediate parent. Other rows are newest first. Ancestors of
a held version persist as `ancestor` in the existing unrestricted `kind` column;
no schema or compatibility migration is needed. `held` outranks `ancestor`,
which outranks `seen`; a later held version may promote earlier conflict-only
observations to inherited ancestry. This lets A → B → C → A handoffs fast-forward
even when C never held A's intermediate bytes.
Its only reader is the pull rule; a diff ignores it, so it never triggers a
republish. Because a peer controls it, `pullplan.parse_from` reads any invalid
shape (not a list, more than 16 entries, an item that is not 16 lowercase hex) as
absent. Older peers publish none, and their files use the base-only rows
(3, 6, 7). A conflict's remote sha is `seen`, never `held`, so it is never
published in `from`, and neither is its conflict-only ancestry; a union records
both sides `held` and inherits their ancestry. Limit: `from` holds 16
entries, so an edit chain longer than that between two machines' syncs reads as both
changed and shows a conflict.

**Propagated deletions.** A peer's tombstone now deletes the local file, and only
when every guard in `pullflow._deletion_candidates` holds. The pass runs after the
device loop, over each pull target's **own** `tombstones` in the filtered per-peer
manifest (not the merged fleet set, whose newest-wins can drop a hash). That filter
already dropped excluded, nested-checkout and unplaced paths, so a deletion never
reaches below a peer-side checkout or an unplaced project. A file is a candidate
only when all of these hold; anything else leaves it untouched, and `mm pull
--dry-run --verbose` prints `keep (<reason>)` for each active record whose file
exists:

1. the ledger is readable;
2. the source is enabled here, passes `--source` and is not `mm-events`;
3. that peer and source had no `failed` or `waiting` outcome this pull (a rename's
   replacement may still be undelivered);
4. the record is active (`manifest._is_active_tombstone`, within
   `TOMBSTONE_TTL_DAYS` = 30), since load and the filters keep expired ones;
5. the record's `device_id` is this peer's own (a recovery can carry another
   machine's record whose origin has since restored the file);
6. the record carries a valid content hash (64 lowercase hex). **A record with no
   hash, which is every record from a release before this one, never deletes: it
   keeps its old effect of stopping re-download;**
7. this peer's base for the path equals that hash;
8. the peer's manifest does not list the path (a merged manifest can hold both), and
   on a case-insensitive volume lists no path equal to it after NFC and casefold
   (a case-only rename on Linux must not delete the live file on a Mac). Both
   preview and apply use the live-name inventory from before case-collision
   write filtering; skipping a colliding write is not evidence of absence;
9. the local path has no symlink component below the source root (the root itself
   may be a symlink), resolves inside the source root, is a
   regular file, and its bytes hash to the record's hash.

Multiple peers or configured source aliases naming one resolved file give one
candidate and one physical recovery copy. The candidate carries every configured
source/path alias, including an alias omitted by `--source` or with no tombstone.
The transaction drops bases and stamps the followed deletion for all aliases;
a refused/restored move restores each alias's original bases together. This keeps
a later push through another name from minting a second deletion.
`is_tombstoned` suppression is
unchanged: a different file on a third machine stays suppressed for up to 30 days
and returns after; its bytes are untouched.

Protocol (`pullflow._run_deletions`), in order:

1. Create the recovery folder `~/.config/mind-meld/deleted/<UTC
   YYYYMMDD-HHMMSS>-<rand4>/<source>/<rel_path>` (one per pull, 0700 folders,
   `_make_copy_dirs`, guarded) and fsync every folder created. A failure deletes
   nothing and counts each file `failed`.
2. Flush written files and the directories, then commit **one** ledger
   transaction: drop every peer's base for each path and stamp the deleted version
   `deleted_by` with the origin's device id. If it fails, nothing is deleted.
3. Per file, `_move_into_copy`: reserve the recovery name with `O_EXCL` (including
   case aliases on that volume), then `os.rename` the file's own inode over only
   that private empty reservation into the folder,
   `chmod 0600`, hash the moved file. A matching hash completes the deletion. A
   mismatch hard-links it back with no clobber (`os.link`), restores the original
   mode through the recovery path, and removes the owned copy
   (`restored`: the local file is kept and counts `failed`). If the link fails for
   any reason, including a re-created path or unavailable hard links, the moved
   file stays private (0600) in the recovery folder (`kept-copy`) and the warning
   names that folder. Restoration never falls back to a rename over the canonical path.
   Moving the inode closes the check-then-unlink window: a writer that replaces
   the path afterwards creates a new file that survives; one holding the file
   open writes into the copy. On `EXDEV` (a source on another volume) it falls
   back to an exclusively created copy, flush its bytes and parent, then re-stat
   size, `mtime_ns`, `ctime_ns` and inode before unlink (`_copy_then_unlink`):
   a named check-to-unlink window. The writers call `fsutil.refuse_real_state_write_under_pytest` first.
4. Fsync the recovery folders and the local parents.

A refused move, or changed bytes successfully restored to the canonical path,
undoes step 2 for all aliases (the original bases return and the stamps clear),
so the next pull may try again. A moved inode retained in the recovery folder
keeps the stamps, including when chmod or hash verification fails or no-clobber
restoration cannot link it back; the warning names that folder. An unlink that
fails after the cross-volume copy was written also keeps the stamps and is not retried.
Step 2 already dropped the base, so the next pull keeps the file (`keep`: never
synced from the peer), and because the deleted version is stamped this machine mints
nothing until the file is published again. Delete it by hand, or keep it and this
machine republishes it.

**One deletion, one record.** The machine where a file was removed outside mm holds
the only tombstone. A machine that deleted it because of that record mints
nothing: `core.compute_mint_guard` skips every absent path whose newest
`seen_version` row is stamped `deleted_by`, and the stamp clears when the path is
published again. A second record would do harm: B deletes X, C follows, B restores X
and its record clears, then C's push would mint a fresh record dated after the
restore, B's copy would be deleted again, and the 30 days would restart. Instead a
pull restores X on C, because the origin's restore is row 1's `write` (a peer that is
the origin of the followed deletion is never "held"), even if `mv`, `cp -p` or
Finder's Put Back kept an old mtime. A file put back on a follower from the recovery
folder stays local until the record expires, because the origin's tombstone
suppresses it there; recovery goes through the origin (README "Recovering a deleted
file").

**Recovery folder and reaper.** Copies are local (0600) and depend on no store blob,
so blob collection never removes them and a lost `state.db` leaves them. `retention._gc_deleted_copies` reaps a whole
folder older than `DELETED_COPY_DAYS` (30) by its **name's** date, never by mtime
(mtimes lie after a restore); an unparseable name is never reaped. It runs in `mm gc`
(previewed by `mm gc --dry-run`) and at the start of every real pull's deletion pass:
hooks never run `mm gc`, and copies only grow when a pull deletes. So 30 days is a
minimum. The reaper trusts the local clock: a clock set far ahead reaps copies early
(a named limit). A failure stops nothing, prints one notice and leaves every folder.
Folders emptied by a delete stay; mm never removes them. `mm recover` is the
corrupt-manifest escape hatch and has nothing to do with these copies.

**Reporting.** An attended pull ends `Pull: 3 files deleted because Mac B deleted
them; copies in <folder> for 30 days; see <README#recovering-a-deleted-file>.` (the
origin's sanitized device name, or `peers`; success prints its own outcome line,
it joins `effects` on partial and interrupted runs, and `--verbose` lists the
paths). Autopull prints that clause as one `mm:` stderr line (data at risk is never
quiet-gated) and adds `N files deleted by <origin>; copies in <folder>` to its
breadcrumb. History gains the `deleted` action (`mm log --action deleted`; the row's
`extra` holds the folder) and `.mind-meld-log.md` lists deleted files.
`mm pull --dry-run` predicts `delete` (`totals`: `N would be deleted`) and never
reaps.

When rows 4 or 6 see an older remote mtime, the pull rule sends `.jsonl` and
`MEMORY.md` to the row-8 union (`both`) and holds other files as `older`.
`_apply_merge` gives the canonical file the pull's write time. `_apply_write`
and `_apply_fast_forward` restore the peer's mtime on the canonical file, and
peers' clocks or republished mtimes can disagree. Before Track 151B, the
two-peer test held Peer C's older V2 at apply time and left V1 on disk in both
cases (Peer B merged V1 with the pull's write time or wrote V1 with an ahead
clock). The planner already predicted a merge for C in the first case.

A no-op union (such as a restored machine's subset) settles the peer's SHA
as the newest `held` version without changing local bytes. The local file
can differ from the held version until a push publishes the file again, so a
subsequent peer edit can take the union path too. A push that skips publication
leaves that ledger state in place.

Every per-source stdout summary line in `_print_pull_summary` uses `<peer>/<source>:`
and carries at least one count. Held edits print
`Pull: N older peer edits not applied (mm pull --verbose).` on their own outcome
line. `mm pull --verbose` keeps `Up to date with <peer>/<source>.` when a source
holds only older edits. It prints `<peer>/<source>: N older peer edits held` in
the summary and lists each `older peer edit not applied: <peer>/<source>/<path>`.
`mm pull --dry-run` predicts the hold. To accept a held edit, compare both
versions, then run `touch <file>` and `mm push` on
the machine whose version should win: the mtime-only republish makes it newer. `mm
diag` and `--json` gain a read-only `fast_forward` section (ledger state,
`peer_base` rows per peer, `seen_version` rows, each scan root's token state; a
symlinked source root is allowed, descendant links are not); it
shows prior `older` observations from the private local
`sync-observations.json` cache (`syncdiag.py`), never fresh peer-manifest evidence.
A real pull replaces the prior observation, including an empty list; interruption
records partial coverage. Rows carry peer, source, relative path and both mtimes,
with an observation time, completeness flag and `may_be_stale`. The bounded cache
uses `lockedjson`; diag reads without creating, repairing or waiting for its lock.
Missing, unreadable, unsupported or contended state is unknown, and no sync
decision reads this cache. It also retains consecutive accepted-push anchor
mismatches when no files were absent; after two, push names the restore-tool or
filesystem-rollback limit rather than repeatedly advising `mm push`.

**Anchors and the mint guard.** A tombstone is minted only for a file this machine
held and can prove gone, so a removed or restored scan root can never read as a mass
deletion. Each source's **scan roots** come from `manifest.scan_roots(src)`:
`projects` for a claude-type source, `skills`, `commands` and `rules` for Grok,
`memory` for Muse, `""` (the `brain/` base itself) for `agy-brain`, each `include_dirs`
entry for a generic source, and the source root itself when it has `include_files`.
`mm-events` and `codex-memory` have none. Each scan root holds a
file `.mind-meld-anchor` with a random 32-hex token (0600, `manifest.write_anchor`,
guarded, `atomic_write_bytes`). The name is in `EXCLUDED` and in
`_filter_excluded_paths`' conflict-shaped test, so no source publishes it and no peer
plants it.

- **A token is a generation.** Every publishing push (`core.publish_anchors`)
  writes a fresh random token into each existing, writable scan root and records
  it as `sources[src]["root_ids"] = {"<scan root>": "<token>"}` (the generic root
  `""` for `include_files`). Peers ignore the field; `_merge_manifests` keeps a token
  only when every copy agrees. A scan root removed and recreated has no token; a
  root restored in place by `rsync -a --delete` or a filesystem rollback brings an
  older token back; both mismatch the recorded one, so nothing under them mints and
  a pull restores. A crash between the write and the publish costs one push that
  mints nothing. There is no inode, birth time or `st_dev`: a token dies with its
  folder on every filesystem, `os.stat` exposes no birth time on Linux, and
  `st_dev` can change across reboots. `read_anchor` opens with `O_NOFOLLOW` and
  `O_NONBLOCK`, caps the size and checks the format, so a FIFO cannot hang
  autopush and a symlink cannot publish a target's bytes.
- **The guard** (`core.compute_mint_guard`) runs after the scan and the absence
  proof and before all three `generate_tombstones` calls in `_push_core`; `mm status`
  applies it too, so left-out files never show as pending deletions. An absent prior
  path mints only when its scan root lists and still carries the token the prior entry
  recorded. Everything else joins `skip` and mints nothing: a path whose root is
  gone, new or unreadable; a path under no scan root; a path still on disk (an
  omission only the hardcoded `EXCLUDED` list explains); a deletion this machine only
  followed (`deleted_by`). An unreadable ledger or recovered/merged prior also
  authorizes no mint. A minted record carries `sha256` for the newest held
  version, resolving its prefix against full hashes in the prior entry and local
  peer bases. An unknown or ambiguous full hash mints nothing; with no held row,
  the accepted prior entry's valid full digest is used. The hash survives `_remap_keys`, `_merge_manifests` and carry-forward because they copy the
  info dict.
- **`left_out`.** The skipped paths a gone, new or unreadable root explains join an
  in-memory `left_out` set per source, attached to the prior manifest copies
  (`core.stamp_left_out`) and never to the manifest that is published.
  `iter_source_diffs` stops counting those paths as deleted, so `iter_content_diffs`
  and `names_only_change`, which are built on it, do too, and a recreated folder does
  not read as a rename.
  It holds only prior paths absent from the scan, so a lost dotfile with every file
  present reports nothing beyond `metadata updated`. The owner must act when it holds
  files, so a separate outcome line says `Push: N files left out because <folder> is new; run mm
  pull to restore them.` (`is missing`, or `cannot be read; restore read access.`),
  and autopush carries it in its breadcrumb.
  `any(row["pending"] for row in core.observe_anchors(...))` joins the no-op check, so a push whose only change is a token still
  publishes (`metadata updated`) and the next push settles. A push with left-out
  `@git-` paths keeps the prior's `wire_folders` entries for the folders it dropped
  (`encode_manifest(..., kept_wire_folders=)`) so a pull outside the checkout still
  restores them; those entries last one publish, and after a further content push
  with no pull between, such a project restores only on a pull inside its checkout
  (the existing limit under "Project identity on the wire").
- **Quiet and unwritable cases.** The first push after upgrading (the prior records
  no token) is silent: it mints nothing once, then the next push does. A scan root
  that cannot be written has no token, so nothing under it mints; an attended push
  prints `mm: notice: deletions under <folder> will not propagate; restore write
  access, then mm push` and autopush records it as `degraded`. A missing or
  non-directory scan root is never created. A scan root inside a nested checkout gets
  no anchor (mm never writes into a checkout) and mints nothing. A recovered or merged
  own prior mints nothing new, because it was never accepted as is.
- **Named limits.** Anything removed *below* a live scan root is a real deletion on
  every peer holding identical bytes, with a 30-day copy: one project folder (a
  deleted folder with a live checkout is deliberately still a deletion), and also
  `rm -rf ~/.claude/projects/*`, which leaves the token file and mints for every file.
  No threshold or mass-deletion stop exists, by decision; the incident runbook in the
  README is the answer. A folder moved away and returned during a single scan keeps
  its token and can mint; this is treated as out of reach. A lost database can let one
  machine mint a second record (above).

**Host-managed trees.** The `codex` default excludes gain `plugins/cache/*` and
`plugins/.remote-plugin-install-staging/*`. Codex installs and removes version
folders there itself, and a removal would otherwise delete a peer's copy. Narrowing
mints nothing.

**More limits (Track 91A).**

- A fast-forward overwrites local bytes with no recovery copy (an owner-accepted limit).
- A line deleted on one side can return when both sides changed a mergeable file (an owner-accepted limit). The same effect can occur when pull line-merges a peer's `.jsonl` or `MEMORY.md` edit with an older mtime than the local version it built on.
- The mtime gate survives only as the `older` guard on non-mergeable files (rows 4 and 6; `.jsonl` and `MEMORY.md` union first) and the no-base fallback (row 7).
- `mm-events` tombstones stay suppress-only (see events-retro.md).
- A machine that catches up and deletes before its next push uses its newest held
  version's full hash from the peer bases. If no full hash identifies that version,
  it publishes no deletion record; peers keep their copies.
- When one machine deletes a file another has edited, a third machine still holding
  the old bytes deletes its copy and the edit stays suppressed there for up to 30
  days, then arrives (an owner-accepted limit).
- A machine that never held a deleted file can still receive it from a dormant peer
  after the record's 30 days (an owner-accepted limit). `docs/SPEC.md` keeps removing a dead machine as an
  owner step.
- `from` holds 16 entries (above).
- The post-push GC gate holds while `projects/` cannot be listed
  (`projectid.projects_listed()`) and while the push left files out; explicit `mm gc`
  has no gate. A file only this machine held, whose scan root was recreated, can
  still lose its store blob at a later push that leaves nothing out or at `mm gc`
  (re-check item 5 below).

## Shared JSON locking

`lockedjson.py` (v0.11.14, extended v0.12.22) — extracted single-file flock R/M/W primitive shared by `upgrade.py`, `token_usage.py`, and `identity.py` (v0.11.17). Its read-only shared-lock snapshot serves dry-run planners without creating, rewriting, re-permissioning, or normalizing a cache; R/M/W remains the exclusive mutation path. `locked_json_snapshot` (v0.14.11) takes an optional `blocking=False` so a caller (Grok's diag read) can report contention as unknown immediately instead of waiting; existing planners keep the blocking default. Three contention modes: `block` / `raise` / `warn`. Do NOT route new flock-guarded JSON caches through ad-hoc fcntl calls; extend `lockedjson` if the contract needs to grow. `devices-write.lock` stays ad-hoc — its multi-file lock-on-sibling shape doesn't fit the single-file R/M/W contract.

## Validated storage keys

Storage keys are constructed via helpers in `storage/keys.py` (`manifest_key`, `blob_key`, `data_prefix`, `device_key`), which validate components at construction time, so a corrupt or malicious peer manifest cannot smuggle a `sha256: "../../../etc/passwd"` through `backend.get`. `is_content_hash` is the shared 64-character lowercase-hex predicate used by blob-key construction and parsing (`parse_blob_key`), tombstone generation, the mint guard and deletion candidates. `data_prefix(device_id)` validates the owner and includes the trailing slash, preventing prefix-sharing identities from entering an own-device listing. Do NOT build storage keys with raw f-strings at new call sites.

`retired_record_key` and `parse_retired_record_key` own encrypted retirement
keys. A retire stops on a failed durable write or directory flush before
deleting the original records. The final mesh removal check uses strict
registry and Syncthing-record listings, so an incomplete directory walk
cannot release a removal hold. Ordinary inspection and pairing retain the
best-effort listing behavior.

Retro's targeted retirement and manifest lookups use
`LocalBackend.get_bounded`. The reader opens each directory component and the
file without following symlinks, then checks regular-file type and the byte
limit on that descriptor. A missing or unusable record supplies no name.

## Own-device blob collection (Track 71A)

Both explicit `mm gc` and post-publication GC on a content-changing attended
push use `_do_gc`. It reads only this device's raw, normalized manifest, retaining
excluded, disabled-source and frozen nested-checkout references. It lists only
`storage.keys.data_prefix(device_id)` and requires every parsed blob owner to
equal that device before counting or deleting an orphan. Malformed keys are
preserved with sanitized notices: one shared `mm: warning:` line on stderr
ending `Run: mm gc -v` in both explicit `mm gc` and attended push when not
verbose or `--dry-run` (verbose and `--dry-run` per-key lines stay on stdout).
Peer registry entries and manifests neither
authorize nor veto collection; no peer namespace is collected.

A missing own manifest returns `GcBlobResult(deleted=0, collected=False)` without listing or deleting blob candidates,
with a visible `mm: warning:` line on stderr naming this device, skipped collection and no blobs
deleted (`... Wait for sync, inspect with 'mm diag', then retry` ending with `Run: mm gc`); inspection does not
repair missing metadata. Explicit `mm gc` always prints its `Gc:` outcome line:
`Gc: blob collection skipped (own manifest missing); local retention complete.`
(or `Gc: blob collection skipped (own manifest missing).` when local retention
was incomplete) instead of a deleted-blob count, while normal `mm gc` prints
`Gc: <N> orphaned blob(s) deleted.` (per-reaper retention summaries print under
`-v` / `--dry-run`). When any retention reaper reports a failure or a skip, one
shared `mm: warning: Retention cleanup was incomplete ...` line follows the
`Gc:` line as the last line, ending with `Run: mm gc --conflicts -v` after
`--conflicts` or `Run: mm gc -v` otherwise; deliberate keeps (`ReapOutcome.kept`)
never warn.
A valid empty manifest is distinct and can collect own orphans. Own corrupt or
newer-format metadata refuses in apply and preview (`Run: mm update` for
newer-format, `Run: mm push` for corrupt or conflict-copies-only). So does an own manifest held
only by conflict copies (iCloud, Dropbox or Syncthing) because the canonical is absent or unreadable
(`ManifestFetch.conflict_copies_only`): an older copy alone is an incomplete
reference set, and no peer reference masks it any more. The refusal's `mm push`
remedy works without a content change: push treats that state like a corrupt
manifest for its no-op gate, rewrites the canonical (keeping the local
sidecar's deletion records) and removes the conflict copies. The pre-delete recheck of
the own manifest runs before candidate listing/deletion; it refuses on the same
conditions, skips like a missing manifest if the manifest vanished, and adds any
references that appeared since the first read. The shared crypto-init gate, caller error
classifications, local retention and own temporary-file sweep are unchanged;
missing-own skips still let the outer local reapers and dry-run completion run.

Before the first attended `mm push` or `mm gc` on any Mac, including a dormant
one, every `mm` it can run must have own-device GC: older releases' GC can delete
peer blobs during a push or gc. Hooks do not run GC, but their background update
is conditional (pipx `@latest`, v1.3.0+, `auto_install`), so it is not a rollout
guarantee. This device never cleans abandoned peer blobs. `mm devices retire`
removes fleet registrations and their Syncthing records. A lagging peer reading a prior manifest
can still miss an own blob that has since been collected. Protection is limited
to peer namespaces from this updated installation's GC; clone/shared-device-ID
protection and general arrival-order safety remain outside this repair.
`mm update` covers only pipx installs: any other `mm` on `PATH` (Homebrew, an
old worktree build) that predates own-device GC still runs the fleet-wide
collector on attended push or gc, so the README Upgrading note asks for a
per-Mac `which -a mm` check and treats "this device's" in `<path> gc --help` as
the marker of an own-device build. `autopush`/`autopull` do not run GC. Before Track 71A any Mac's attended content
push swept every namespace; now a Mac that syncs mostly through hooks keeps its
superseded blobs until an attended content push or `mm gc` runs on that Mac.
Adding own-device GC to autopush or a status nudge is deferred work.

## Visible failures in automatic commands

`ConfigError` (bad `config.toml`) surfaces as a one-line stderr message — not a silent exit. This is the visible-failure contract: truly unexpected errors still degrade silently via the generic `except Exception` fallback, but malformed config is loud so users don't wedge their background sync without noticing. Relies on `load_config` normalizing non-`ConfigError` exceptions (e.g. cyclic-symlink `.resolve()` failures) into `ConfigError` at the load boundary — do not bypass that by calling `_validate` / `_apply_defaults` directly from a new call site.

**Load-bearing warnings reach stderr even in quiet mode (v0.8.1).** The visible-failure contract extends beyond `ConfigError` to a curated set of degradation signals that quiet-mode used to swallow: corrupt-manifest sidecar recovery, corrupt-manifest peer-fallback recovery, "no sync sources" misconfig in autopush, durability `fsync_dir` failure on pull, and per-file apply failures. Apply failures print one `mm: warning:` line per failed file plus the count line. Do NOT add a new `if not quiet:` gate around a warning that signals data-at-risk degradation — match the established pattern (always-stderr, prefixed `mm:`).

**`autopush` writes a `no-sources` breadcrumb (v0.8.1)** when `get_sources(config)` returns empty, distinguishing "broken config no-op" from "nothing to push" no-op. Without this, `mm status` only sees `outcome: "success"` forever and monitoring on top of it never catches the wedge.

**Syncthing mesh evidence (Track 152A).** Hooks retain existing sync details
and use the remaining space in a 300-character budget for mesh degradations
followed by the share summary. A mesh degradation makes the breadcrumb
`degraded`. An `autopush` with no sources keeps `no-sources` and includes the
mesh detail. Attended runs pass mesh degradations through `attemptlog.run_details`
for path-free run records. Share summaries use sanitized registry names and
seven-character Syncthing ID prefixes.

**Keyring skips (Track 73A).** `_auto_command_setup` catches `KeyringUnavailableError` before `CryptoError`: one `mm: <verb> skipped - <remedy>` stderr line in every mode (same shape as `no-passphrase`), exit 0, no `auto<verb>.log` entry, and a `keyring-locked` breadcrumb (detail `locked` or `denied`) or `keyring-no-collection` (no detail). `mm status` prints a post-hoc hint after the `Last auto-<verb>` line for both outcomes, with or without a detail. The reader contract — why the keyring cannot answer, the chainer walk, env fallback and residuals — lives in [init-devices.md "Non-interactive keyring reads (Track 73A)"](init-devices.md#non-interactive-keyring-reads-track-73a). The pre-existing `keyring-error` arm (unexpected exception kinds) and `no-passphrase` outcome name are unchanged; the no-passphrase message now names the backend after its pinned prefix, and its breadcrumb detail records the module-qualified backend the hook process saw (`crypto._keyring_backend_label()`; readers: `mm status`, `mm diag` `last_autorun`), because hooks run in the agent's environment, which a terminal `mm diag` may not share.

## Atomic write publication failures

[`fsutil.py`](../../src/mind_meld/fsutil.py)'s `atomic_write_bytes` publishes at
successful `os.replace`. Before replacement, this invocation preserves an
existing target's bytes or leaves an absent target absent, assuming no external
writer. Replacement changes the pathname, including replacing a symlink rather
than writing its referent; default mode lookup uses `stat`, which follows that
referent. With `fsync=True`, directory open/flush/close runs after replacement
and can fail while complete new bytes are visible and durability is unconfirmed.
Cleanup never rolls back publication. A caller must follow its own stop/readback
policy before deciding what to write next; a failed durable return alone does not
establish the disk state. With `fsync=False` no fallible step follows
`os.replace`, so an `OSError` / `StorageError` raised by the call means this
invocation did not replace the target (an asynchronous interrupt in the last
bytecodes is not covered). Pull's apply sites rely on that: a raised write
becomes `reporter.failed(...)`, which neither voids a deferred keep-local bump
nor registers a touched parent. Moving an apply site to `fsync=True` first needs
a publication signal from the primitive (see "Residual windows" below).

`fsync=False` is the default and requests no fsync calls or crash persistence.
`fsync=True` flushes the temp file before replacement and the parent afterward;
normal return confirms those platform-reported local flushes. `_fsync_fd`
prefers Darwin `F_FULLFSYNC`, falls back to `os.fsync` on ENOTSUP/EINVAL/EOPNOTSUPP,
and uses `os.fsync` directly elsewhere. Real I/O errors propagate. This is no
physical power-loss or peer-delivery certification. Readback
establishes visible state only; a later flush does not retroactively establish
the failed operation's guarantee. `fsync_dir` alone does not flush file contents.

`errors.py:StorageError` subclasses `MindMeldError`, not `OSError`.
`atomic_write_bytes` wraps `OSError` inside its temp-write/replacement try, but
mode/stat errors other than FileNotFoundError occur before that try and escape
raw. `fsync_dir` wraps open/flush errors as `StorageError`, which propagates;
its finally-close can raise raw `OSError`, mask a flush error, and be wrapped by
`atomic_write_bytes` **after publication**. Neither type nor message prefix is a
publication-phase API. Only caught `OSError` triggers best-effort unlink of the
owned temp. Unlink failure, process death or other uncaught exceptions can strand
it. `retention.py:_sweep_local_tmp_files` covers only this device's storage
`data/<id>/` and `manifests/<id>/`; no reaper covers other temps (devices,
crypto-init, config, caches, markers, the skill store, or pull/resolve temps in
source trees, which the manifest walker's `*.tmp` exclusion keeps out of sync).

**Point-in-time inventory.** Re-enumerated on 2026-11-16 at HEAD
`a47ce60a4bb6c84b14e1da05e683feb9ea6bfaf4`: search `src/` with
`rg -n 'atomic_write_bytes' src`, resolve imports/aliases
and every call's omitted/literal/conditional `fsync`, then search `backend.put`,
`save_config` and `patch_config_on_disk` and follow their consumers, handlers and
next readers. An ad hoc AST call listing cross-checked the source trace: 21 helper
calls, six literal True, one conditional, eight False, six omitted (default
False). The six literal-True calls include `pullflow.py:_tidy_line_indexes`.
Those six families plus conditional `LocalBackend.put` cover the durable
atomic-write calls. The table has nine rows: the six literal-True families,
the manifest and device consumers of `LocalBackend.put`, and the separate
create-only `LocalBackend.put_exclusive` protocol used for the crypto header.
These are observed counts, not an allowlist or an automated inventory gate.
Re-enumerate when changing a writer or wrapper. Verdicts qualify the inspected
policy, not physical crash survival or every CLI retry.

| Durable writer and consumers | Error policy and next reader | Evidence verdict |
|---|---|---|
| `storage/local.py:LocalBackend.put_exclusive` → `crypto.py:bootstrap_crypto_init` (the key header, `mm-crypto-init`) | Its only caller is `initflow._bootstrap_new_fleet`. A write or fsync failure attempts to remove `put_exclusive`'s own temp file and raises; a lost race (`EEXIST`, or a header already present) refuses and names `mm init`; any other failure exits 1 saying no key header was created. `crypto.py:apply_crypto_init_repair` no longer writes: it only unlinks conflict copies byte-identical to canonical. Next `fetch_crypto_init` reads actual canonical/copies and creates a fresh plan. | **No demonstrated defect:** the exclusive create is atomic locally; two fleets minted at once on unsynced machines remain possible and are caught afterwards by the fingerprint refusal, which deletes nothing. See init-devices.md. |
| Same `LocalBackend.put` → `cli.py:_push_core` (`manifests/`) | Put failure stops before `content_accepted`, sidecar, last_seen and conflict cleanup. `push` catches `OSError` / `MindMeldError`; `_auto_command_scope` records failure for autopush. Push's finally then records any attended capture attempt as `push-failed` via `Attempt.stopped()`, and `_host_publication` judges publication from the unrefreshed sidecar. Next push/pull uses `_fetch_remote_manifest` and `_recover_prior_manifest` on actual storage; a following no-op push returns before `sidecar.write`, so the sidecar can stay one generation behind a visible manifest and later corrupt-manifest recovery would use it as prior state. | **Unknown:** no stale content retry was found, but after a late error that follows visible replacement, `push` says content was not pushed, the attempt record says `push-failed`, and `mm status` reports publication `unknown` for a manifest peers can read. Owner: CLI/sync maintainer; prove pre/post-failure receipt, warning, attempt/status and next-push sidecar behavior with isolated manifest-parent faults before proposing a repair. |
| Same `LocalBackend.put` → `devices.py:update_last_seen` (`devices/`) | Put errors propagate after the read inside `_devices_write_lock`, which yields without the lock once its retries are exhausted (its warning says the update is skipped; it is not). `_push_core` warns/continues for attended maintenance; unattended errors reach `_auto_command_scope`. Next `update_last_seen` re-GETs; `list_devices` / `inventory_devices` read current registry bytes. Registration itself uses the excluded create-only writer below. | **No demonstrated defect** in publication-failure handling: current last_seen/version fields are recomputed from a fresh read, with no cached-state retry. Under lock contention the read-modify-write can run unlocked. `tests/test_storage_local.py:TestFsyncRouting` pins the conditional prefixes and mode, not every failure handler. |
| `sidecar.py:write` → `cli.py:_push_core` | Catches `OSError` / `StorageError`, warns and continues after successful manifest acceptance. It does not restore the old sidecar. Next `_recover_prior_manifest`, `_host_publication`, `_collect_diag_state` or `recover` calls `sidecar.read`, which opens current bytes and validates shape/device identity. | **No demonstrated defect** in the inspected read/write policy. The warning's promised peer fallback overstates what a late error proves: a visible valid sidecar is still eligible. No fresh reproduction of historical sidecar disappearance is established. |
| `config.py:save_config` → `initflow.py:_register_and_save`; `config.py:patch_config_on_disk` → CLI patch consumers | Save errors propagate. Init's `except Exception` deletes the device key and re-raises without config readback. Patches first re-read TOML: `sourceflow.py`'s `disable_source`, `enable_source`, `reconfigure_sources`, and `core.py:_migrate_config_core` all propagate config-patch write errors and stop before success/acknowledgment; migration releases its lock in finally. `install_skills_cmd` catches `ConfigError` / `OSError` / `StorageError` and exits before changing links; its "could not write" message, like the sidecar warning, can follow a visible write. `_init_crypto_session` backfill catches only `OSError` / `ConfigError`; `StorageError` reaches its command's crypto-error handler. Next `load_config` / `_get_config` and init's `_load_prior_device_metadata` read actual config; each later patch also re-reads. | **Reproduced defects** in init cleanup and in the backfill handler (both below). **No demonstrated defect** in the source-toggle/migration/install stop-and-fresh-read policies. No config-family blanket safety claim. |
| `attemptlog.py:write` → `cli.py:push` guarded finally | A separate `except Exception` notices that the attempt could not be durably recorded; outer finally releases the mm lock. No rollback or altered content-sync exit. Next status/diag uses `attemptlog.project` → `read`, with distinct missing/unreadable/corrupt states. | **No demonstrated defect:** existing `tests/test_integration.py:test_attempt_write_failure_keeps_push_exit_and_releases_lock` covers pre/post-rename and mkdir faults, actual record state and released lock. events-retro.md already admits old/new-record uncertainty. |
| `cli.py:_quarantine_corrupt_manifest` → `recover` | Copy errors propagate before source unlink, so a late copy failure can leave both names. `recover` catches FileNotFoundError / `OSError`, not `StorageError`; the post-unlink directory flush separately catches both. A later recover or push re-fetches the canonical through `_fetch_remote_manifest`; no same-call retry. | **Reproduced defect** in presentation (below): the copy's `StorageError` escapes `recover` uncaught instead of its "quarantine failed" error. Source retention holds; a re-run quarantines again and leaves any earlier copy. |
| `fsutil.py:atomic_write_bytes(fsync=True)` → `pullflow.py:_tidy_line_indexes` | Runs after incoming applies and deletions for each `MEMORY.md` this pull line-union merged. The merge records its bytes; tidy proceeds only when the path is still regular with those bytes and its `lstat` tuple stays unchanged across the tidy read and target checks. Catches `OSError` / `StorageError` and emits one `mm: notice:` line (`lines for missing memory files may remain`), leaving pull outcome/counts unchanged. A pre-replacement write failure leaves the merged bytes; a directory-flush error after `os.replace` can leave tidied bytes visible. Each later pull re-reads actual disk bytes. | **Tested pre/post-replacement handling:** `test_a_failed_tidy_keeps_the_merged_index_and_prints_one_notice` pins the pre-replacement `StorageError` notice and preserved merged index. `test_a_late_tidy_flush_failure_keeps_the_tidied_index_and_prints_one_notice` pins one notice, unchanged pull counts and visible tidied bytes after an injected post-replacement failure; it does not certify crash durability. |

**Existing separate init reproduction.** At this same HEAD, the planning probe
ran the real `_register_and_save` against temporary config and LocalBackend paths,
with Keychain access forbidden. A config-parent `StorageError` left the new
device id in config.toml but deleted its registry entry; the file-flush control
left config absent and removed registration. Both cases passed. The roadmap card
"Preserve coherent state after config publication failures" (Track 71A in
[ROADMAP.md](../ROADMAP.md), drained from the TODOS entry "Init deletes device
registration after a published config save fails") owns repair under the
init/CLI maintainer. Preserve
pre-publication cleanup and investigate `_ensure_device_registered` self-heal,
full CLI retry and passphrase/guard behavior before choosing a repair. Do not
assume the registration is durable or was reported accurately: its
`put_exclusive` write has no parent flush (see Exclusions), and
`register_device` treats every `StorageError` as an existing entry. Those
outcomes remain unqualified; Track 69B changes no consumer or exception API.

**Review reproductions: handlers that catch `OSError` for a `StorageError`.**
Two handlers expect `OSError` from a helper write that raises `StorageError`.
Both were reproduced on the Track 69B branch, whose runtime matches that HEAD,
with tmp_path state under the repo's conftest isolation, each with a file-flush (pre-publication) and a parent-flush
(post-publication) fault. `_init_crypto_session`'s backfill comment says
`except OSError: pass  # non-fatal`, yet `StorageError` escaped in both phases,
which its callers turn into a command error; after the parent fault the
backfilled keys were already on disk. `mm recover --abandon-manifest --yes`
exited 1 on an uncaught `StorageError` rather than "quarantine failed"; the
source stayed, and after the parent fault a quarantine copy existed too. A
fault-free re-run completed and left that copy. The same roadmap card (Track
71A, drained from the TODOS entry "Two handlers catch OSError for helper writes
that raise StorageError") owns repair.

**Exclusions.** Explicit False calls are `pullflow.py:_apply_write`, `_apply_merge`,
`_apply_conflict`, both writes in `_apply_incoming_file`,
`resolveflow.py:_resolve_interactive_loop`, and
`synclog.py:write_sync_log`. Omitted/default-False calls are the two sentinel
writes in `skill_link.py:_prepare_store_dir`, payload/metadata writes in
`_publish_skill_store`, `manifest.py:write_anchor` and `initflow.py:_write_stignore`.
`cli.py:_upload_changed_blobs` selects `data/`, so
`LocalBackend.put` is non-durable there (and for unknown prefixes).
`LocalBackend.put_exclusive` uses its own create-only link protocol, outside this
helper's replacement contract and weaker than its durable prefixes: one
unchecked `os.write`, plain `os.fsync` (not `F_FULLFSYNC`) and no parent flush.
A raw write/flush `OSError` now attempts to unlink its own temp before
propagating; a failed unlink can still strand it. Its consumers are
`devices.py:register_device` and `crypto.py:bootstrap_crypto_init`. Ordinary
`lockedjson.py:locked_json_rmw` / `_write_json` forensic caches (identity,
upgrade, token usage, Codex/Grok/Muse/Antigravity host usage), `seen_sources` in-place flock
writes and `fsutil.py:flock_append_jsonl` are separate protocols, not omitted
durable atomic-write families. Pull's end-of-batch `fsync_dir` has the separate
apply exception boundary below. This audit does not qualify the crash
durability of these `fsync=False` writes: a directory flush covers entries, not
file contents, so `_apply_write`'s "Deferred durability" comment and
`storage/local.py`'s "self-healing via re-push" rationale for `data/` blobs under
a durable manifest remain unverified premises.

**Remaining helper unknown.** If `os.fdopen` fails after `mkstemp` returns,
descriptor ownership/closure is not proven by temp-unlink assertions. Owner:
fsutil maintainer; a bounded descriptor-count/fd-validity fault probe must
establish a leak before filing a repair. No such defect is claimed here.
Existing `tests/test_fsutil.py:TestAtomicWriteBytes`, `TestFsyncFd` and `TestFsyncDir`
retain phase/mode/platform and four-fault readback coverage. Track 68A's
tests-only C2 model, which replayed those faults against its own reference
adapter, was retired on 2026-11-08 with the rest of that suite. Review found
one concrete missing assertion: the fallback test now covers all three
documented `F_FULLFSYNC` errnos, so on Darwin (where they are distinct)
narrowing that tuple fails a test.

## Complete snapshots (load-bearing, v0.14.3)

Publishing scans (`_push_core`, including the mm-events rescan) use strict mode: directory enumeration, classification, descriptor identity, and hash errors raise `SnapshotError` instead of omitting the path. Status also uses strict mode to avoid a falsely healthy comparison; other diagnostic walkers stay permissive. A published entry's digest and size describe the accepted file bytes and mtime describes that same observed revision. This is not a filesystem-wide atomic snapshot.

**One changing file is held, not a refusal (Track 75A).** `SnapshotChanged(SnapshotError)` (`errors.py`, with `reason` `changed`, `vanished` or `grew`) is the only transient snapshot exception. It comes from `read_file_revision` and `_upload_changed_blobs`, classified at the raise site and never by message text. The reader reports changed, vanished or grew past `max_file_size` *while being read*: a file under the cap at its pre-open lstat and over it at the descriptor is `grew`; over it at both is the unchanged `_FileTooLarge` skip. The per-file lstat in the muse and generic loops separately re-probes `FileNotFoundError` once, then records `vanished` directly when a collector is present or raises plain `SnapshotError` without one. Everything else stays a plain `SnapshotError` and refuses the whole push, so a retry that lands in one of them refuses instead of holding: could not be read, directory enumeration (including a discovered directory that vanishes and `.extend-root` marker discovery), confinement (symlink, non-regular file, hardlink privacy), missing previously published roots, and still-present omissions. The subclass keeps every `except SnapshotError` handler, pull's included, unchanged.

Each site re-reads **once**, counted exactly: scan read 1 in `_record_file`, immediate read 2; upload read 1 is the verify read, read 2 is deferred to the end of that source's upload loop (the other uploads are the settle delay; no sleep; there is no read 3). A verified read 2 publishes *its own* revision, which need not equal read 1 or the scan: at upload its blob is keyed by its own digest and `_upload_changed_blobs` returns the replacement entry in `UploadOutcome.patches` (a read-2 digest equal to the scanned one is an idempotent put plus an mtime-only republish, no special case). A file still changing after read 2 is **held** when the caller passed a collector (`build_manifest_v2(held=..., held_candidates=...)`, opt-in like `nested_roots`; status and diff pass none, and a transient without one raises after its retry). A hold leaves the previously published version in place: the file keeps its accepted prior entry (no upload, no tombstone), or, if it was never published, is left out. Only the accepted prior entry is ever carried, never a first-scan revision: that revision's blob is not stored until the upload loop, so carrying it would publish a dangling entry. The same file is therefore never both held and re-uploaded, and a held scan path reads as unchanged and cannot be held again at upload.

Hold eligibility is exactly `not recovering_from_corrupt` (`fetch.status == "corrupt"` or `fetch.conflict_copies_only` or `fetch.vanished`). `ok` holds at the fetched entry; `missing` (first push, not recovery) holds by omission; a recovered prior (sidecar, peers or conflict copies) was never accepted as-is, so there the retry still runs and settles normally, but a still-changing file refuses, naming the file and the fix. `_push_core` passes no collector under recovery and `_upload_changed_blobs(allow_hold=False)` re-raises. Held-file injection (`_inject_held_entries`, one helper for the scan and the rescan) runs after the unselected/exclude filters, the symlink prior-drop and the nested-checkout freeze, and before the omission proof and tombstones: it skips frozen, excluded and tombstoned paths (pruned, never counted: excluded or deleted, not waiting), needs no blob-exists probe (parity with the accepted freeze path), and so needs no omission-proof exemption (the proof skips locally present paths). A hold candidate is a scandir entry that vanished between its listing and its stat; it is re-lstat'ed at injection: still missing and an exact prior file holds at the prior, still missing under a prior directory refuses (an unenumerated subtree cannot be proven tombstone-safe), still missing and neither is omitted, present again in any form refuses.

The mm-events rescan replaces its sources, so it takes their holds from its own scan: a path it reads cleanly leaves the held set and uploads normally, a path it holds keeps its accepted prior entry (or is left out), and a held path under a checkout the rescan reports moves to frozen handling (held and frozen stay disjoint; upload skips both). An upload-time hold puts no blob and skips only that file: the loop continues and the manifest still publishes the rest. Its entry is patched back to the accepted prior entry (or removed) and read-2 patches are applied **before the manifest is serialized**, so the manifest never advertises a blob that was not put. After upload holds, tombstones are reconciled against those final entries: a recreated file that could not publish keeps its accepted deletion and is not counted as waiting. Counters describe published bytes: upload holds leave `total_new`/`total_modified` by fresh-diff membership, and `content_files` only for non-mm-internal sources; `content_changed` is the pre-upload gate fact and is not recomputed.

| State | What you see | What to do |
|---|---|---|
| **Held** (still changing, vanished or grew) | `PushResult.held`; the attended outcome names the count; paths and reasons are verbose-only as *not yet synced*; autopush records them in a `degraded` breadcrumb and prints nothing | Nothing: the prior version stays published and the file goes with a later push. A file held on every push is one something keeps writing; `exclude_patterns` ends it. |
| **Frozen** (under a nested git checkout) | `skipped: nested git repository` with `--verbose` or `--dry-run`; its published entries are kept | See [Nested git checkouts](#nested-git-checkouts-are-frozen-never-published) for resuming sync or excluding the subtree |
| **Skipped / excluded** (oversized at the scan, glob, marker) | `skipped:` lines with `--verbose`; excluded paths silent | Raise `sync.max_file_size` or adjust the glob |
| **Tombstoned** | The deletion record is published (with the deleted version's sha256); a path with a tombstone is never frozen or held | Nothing: the record suppresses restoration of the missing file, and a peer that last synced exactly those bytes from this machine deletes its copy with a 30-day recovery copy (see "Fast-forward, propagated deletions and anchors (Track 91A)"); a peer holding different bytes keeps its file |
| **Refused** (could not read, enumeration, confinement, missing root, recovered prior with a changing file) | One four-part `Cannot publish: ...` reason in `mm: error: Push refused [snapshot-refused]: ...` followed by `Run: <command>`, exit 1, previous snapshot kept | The fix in the message; blobs uploaded before the stop remain as orphans for GC |

Frozen checkout entries and held files are the **only** sanctioned exceptions to a complete snapshot. A third exception requires revisiting the manifest model, not another special case. Held-only exits: a scan that holds everything takes the existing no-substantive-change exit (no manifest put, sidecar, last_seen or events tail) but returns a `PushResult` carrying `held` and never claims "up to date"; an upload that holds everything still puts the manifest. `mm push --dry-run` applies the scan hold, shows the held count after the per-source summaries, and exits 0; upload re-reads stay unpreviewed. `mm recapture` takes its written-locally-but-not-synced exit when any held path is mm-internal; otherwise it prints the push's `Push: N files held.` line just before its own outcome line, or before a partial run's cause lines (paths with `--verbose`). A file that is written continuously can be held on every push; the held count is visible each time (paths with `--verbose`), and `exclude_patterns` ends it.

The autopush breadcrumb budgets about 300 characters for its combined detail.
It prefers whole held paths, truncates a long first path when needed, and counts
omitted paths with `+N more`. Existing events degradations and the held count
are never dropped; if those alone exhaust the budget, they take precedence
over paths and the size target.

Status now uses strict hashing for scan completeness (77A), so it does not
reuse `diagnostic_hash` from the single event-file scan. This may reread event
bytes, an explicit unmeasured I/O tradeoff; it adds no EventScan parsing pass.
`_record_file`'s strict branch never consults the callback. Publication always
performs its own descriptor-bound scan and upload verification.

`generate_tombstones` stays a pure comparison. Before the scan and rescan calls, `_prove_omitted_paths_absent` checks omitted prior paths against the trusted local source map. The final reconciliation after upload holds uses the accepted entries and tombstones described above. ENOENT/ENOTDIR below an accessible root is genuine absence. A still-present regular file omitted by size cap or inode dedup refuses. A missing previously populated selected user-source root refuses the whole push; removing a source from selection drops its file entries, preserves existing tombstones, and is itself a manifest change.

Before applying vanished upload holds for a previously published source, `_push_core`
rechecks its trusted configured root through `_require_published_source_root`, the
same check used by the omission proof. A root that disappears after that earlier
proof still refuses publication; individual missing files under an available root
can be held.

**mm-events ownership (Tracks 59A/60A).** The default `~/.local/share/mind-meld` root is mm-owned: a missing root, a present root with `events/` gone, or individual missing event files represent deletions. A real push creates the default root at 0700 and publishes that snapshot, including its usual new activity row. A missing **custom** mm-events root is never created: push warns with the folder and remedies, drops that source's prior entries without new tombstones, preserves existing tombstones, skips the events tail, and publishes the other sources. Autopush records the same warning as a degraded breadcrumb. When the custom folder returns, the next push publishes it again. User-source missing-root refusal is unchanged.

`_upload_changed_blobs` verifies the upload revision against the scanned digest, size, and mtime **before** `backend.put`. A mismatch, a vanished file or growth past the cap is queued, re-read once after the rest of that source has uploaded, and then either published as its own revision (patched entry) or held (no blob put); it never uploads bytes under a digest they do not match, and a non-transient failure aborts at once. Earlier correctly keyed encrypted blobs may remain as orphans. The encrypted manifest is the commit boundary; last_seen, sidecar, and conflict cleanup run only after that put.

Attended host capture's publication evidence runs immediately after that
manifest put. `PushResult.content_accepted` is recorded at the put, so a later
maintenance error cannot undo content acceptance; `_report_usage_publication`
then reports the row published only when the exact day-file revision containing
it is in the accepted manifest, not merely because the push returned a truthy
`PushResult`. Status/diag use the existing local accepted-manifest sidecar as
evidence; if the current day-file revision no longer matches it, publication
is unknown. A known failed read of the winning revision is `unverified`.
65A's attended receipt hashes the same bytes it parses, once: post-acceptance
mutation is unverified, never proof the row was not published. Configuration
exclusion, absence of the day file from the accepted manifest, or matching accepted
bytes without the row prove non-publication. The private local
`last-attended-capture.json` records that attempt independently; it never goes to
storage, and cannot prove delivery to another Mac. See events-retro.md for its
atomic write, closed vocabulary and write-free inspection contract. Host rows add
only reader-name `empty_sources` evidence, scoped to retained days.

`_download_and_apply` hashes plaintext after the non-mutating symlink/containment guards and before `_apply_incoming_file`. A mismatch is a per-file `failed` outcome; later valid files continue. Unchanged historical blobs are not rewritten by a no-op push; incoming verification rejects them if encountered.

---

## exclude_patterns + consumer-boundary filter (load-bearing, v0.9.1, v0.9.3, v0.11.13)
Per-source `exclude_patterns: list[str]` of fnmatch globs is matched against the
relative path. The default `gstack` source ships with:

- Per-machine caches and state: `config.yaml`, `projects/*/repo-mode.json`,
  `projects/*/land-deploy-confirmed`, `analytics/.last-sync-*`,
  `projects/*/decisions.active.json`, `projects/*/brain-cache/*`,
  `projects/*/pair-review/session.yaml`.
- Generated output (v1.8.0): `projects/*/venv/*`, `projects/*/.venv/*`,
  `projects/*/*.app/*`, `projects/*/.qa-evidence/*`, `*.zip`, `*.tar`, `*.tgz`,
  `*.tar.gz`, `*.tar.xz`, `*.tar.bz2`, `*.tar.zst`, `*.whl`, `*.so`, `*.dylib`,
  `*.pak`, `*.dmg`.

The walker drops excluded paths from the local manifest at push time. The
cache rationale and generator measurements live in
[Generated files are not sync data](#generated-files-are-not-sync-data-load-bearing-v01251).

`_filter_excluded_paths(manifest, exclude_map)` applies at THREE consumer-boundary call sites — all AFTER `_fetch_remote_manifest` returns: (1) `_pull_core` filters peer manifests in `manifest_cache` BEFORE `collect_tombstones` and the per-source download loop; (2) `_push_core` filters the manifest returned by `_recover_prior_manifest` (covers ok / sidecar / peer-fallback uniformly) BEFORE `generate_tombstones`; (3) `diff_cmd` filters its default or `--from` comparison manifest with both exclude globs and marker skip prefixes. A fourth call in `status` filters a copy of the prior to select frozen nested-checkout entries and check omitted paths (see "Nested git checkouts are frozen, never published"); the diff's remote side stays unfiltered. The filter MUST NOT apply at `_fetch_remote_manifest` itself — `mm gc` reads this device's raw manifest via that path to compute referenced blobs, and a filtered manifest there would mark live own blobs as orphans (codex-2 #1, pinned by `test_mm_gc_does_not_orphan_excluded_path_blobs`).

**Tombstone-suppression invariant.** Adding a path to `exclude_patterns` must NOT generate a deletion tombstone on the next push (2026-04-24 first-pull regression). Removing a glob brings the path back as new. Sidecar recovery is filtered too so a corrupt-manifest recovery on a freshly-migrated config doesn't re-introduce pre-exclude paths via the sidecar (codex-2 #2). All four scenarios (two-device first-pull, tombstone-on-exclude, tombstone-on-unexclude, sidecar-bypass-guard) are pinned in `tests/test_integration.py::TestExcludePatterns5C`.

**Visible-failure contract for migration UX (v0.9.1).** Existing configs need to opt in by running `mm migrate-config`. autopull / autopush NEVER auto-mutate config — they record the missing-excludes signal to `~/.config/mind-meld/migration-state.json` and let `mm status` surface it. Interactive `mm pull` / `mm push` prompt-once. Silent config mutation in a hook would be exactly the class of "wedged sync I never noticed" failure the visible-failure contract exists to prevent. Add the new "config missing recommended excludes" warning to the existing curated stderr signal set (corrupt-manifest recovery, fsync failures, no-sources misconfig, etc.).

**v1.8.0 rollout.** Until every active Mac has migrated and pushed, each attended
`mm pull` on a migrated Mac logs one `excluded` row per file an unmigrated peer
still lists under these globs: about 8,000 rows / 2 MB on the measured Mac.
Before Track 73B this exceeded the shared 1 MB cap and evicted earlier
history. The table now retains 20,000 excluded rows independently of conflicts;
legacy backup copies stay readable with jq (not mm log).
[Back up history and upgrade, migrate and push every active Mac before the next
attended pull on any of them](../archive/upgrading-1x.md#v180-scope-trim).
Auto-update installs per Mac. A default-config Mac publishes the trim on its
next push or autopush; autopush stays silent on success (including those deletions).
Those deletions count manifest entries, remove no local files and write no
tombstones. Autopush never runs GC. An explicit-config Mac waits for
`mm migrate-config`; a direct successful migration tells the owner to run
`mm push` to publish, while migration inside push, pull or recapture leaves
that instruction to the calling command's own flow. `mm status` after pushing
should show no migration warning and no pending gstack deletions.

Optional diagnostic: capture `date -u +%FT%TZ` before an attended pull, then
run `mm log --action excluded --source gstack --limit 0 --format jsonl --since <that>`
and read `device` on rows under the new globs. This identifies peers still
listing those files; it does not certify fleet completion.

## `include_patterns` allowlist + inverse consumer filter

Generic sources may declare `include_patterns: list[str]` (`_validate_sources`
rejects the key on non-`generic` sources so producer and consumer filters cannot
diverge): when non-empty, only relative paths matching at least one pattern are
walked, published or applied. The dialect is segment-aware
(`manifest.matches_include_patterns`): `*` and `?` never cross `/`, a whole `**`
segment crosses (adjacent `**` segments collapse). This is deliberately unlike
the legacy fnmatch exclude globs, whose `*` crosses `/` —
`projects/*/pair-review/*` must mean top-level files only. Excludes win:
global `EXCLUDED`, marker skip prefixes and `exclude_patterns` are evaluated
first in `_is_excluded`, so `pair-review/session.yaml` stays out even though
`projects/*/pair-review/*` matches it. In `walk_generic_source`, `_is_excluded`
also runs before `(st_dev, st_ino)` deduplication so an earlier-sorting
excluded hardlink sibling cannot claim the inode and drop a later-sorting
allowlisted sibling.

**Why.** Measured 2026-10-21 on device 889e42c0: `projects/` held 43,323
synced files / 1.5 GB raw (0.40 GB sealed). Bucketed by first component under
each slug, per-run artifact trees (`review-and-prep/`, `run-*/`,
`*-worktree-tmp`, `gate-diff/`, `defect-candidates/`) were 79% of files and
loose run files another 13%; durable cross-machine context was ~1.5%.
The set grew from 35,689 files (2026-10-13, before Track 72B's generator
globs) to 43,323 after them — blacklist batches cannot outrun producer
vocabulary (1,044 distinct subdir names, 5,656 distinct loose filenames;
names recurring in 3+ projects: 13 dirs, 12 files). The default list in
`config._GSTACK_INCLUDE_PATTERNS` therefore names readers instead:
`/context-restore` (checkpoints + checkpoint-pointers), plan/design resume
(ceo-plans, plans, designs, specs), factory handoffs (briefs, cards,
handoffs, the timestamped `driver-handoff-*.md` archives), land-and-deploy
(deploy-reports), pair-review's `deploy.md`, `report.md` and
`parked-bugs.md`, and the loose ledgers (learnings/decisions search,
timeline + context recovery, question log/preferences/events, taste
profile, `*-reviews.jsonl` reused cross-machine by wtree fingerprint, test
plans `/ship` reads, autoplan plan/restore artifacts). The ten artifact
directories (checkpoints, checkpoint-pointers, ceo-plans, plans, designs,
specs, briefs, cards, handoffs, deploy-reports) admit document types only:
`projects/*/<dir>/**/*.<ext>` for md, txt, html, css, json, jsonl, png, jpg,
jpeg, gif, svg, webp, pdf, patch and diff, matched case-sensitively.
`analytics/**`, `retros/**` and the `include_files` literals keep
non-`projects/` content unchanged. Result on the measured Mac with the
original list: 3,375 files / 40 MB inside `projects/`. New skill output
stays local until an entry is added — fail-closed is the point; admission
requires naming the cross-machine reader. `matches_include_patterns`
compiles the whole list into one cached alternation, so a 184-entry list
costs the walker about what the original 44 did per path.

### Removed 2026-10-29 (Track 94A, owner decisions)

Five readers above were machine-local state, not cross-machine readers, and
left the allowlist. Narrowing writes no tombstones and deletes nothing on any
Mac (mechanics below). Browser profiles under any of these paths are also
skipped by marker (see "Browser profiles (Track 94A)").

- `projects/*/manager-*.json`: mmm-factory manager live state, with agent IDs
  and status/watch files rewritten every poll (gstack sync audit 2026-10-29).
  Factory handover moves to the opt-in `mmm` source (docs/SPEC.md "Factory
  handover").
- `projects/*/*-evidence.jsonl`: gstack-evidence documents itself as
  "MACHINE-LOCAL by design" (`bin/gstack-evidence`). `*-reviews.jsonl` stays.
- the live `projects/*/driver-handoff.md`: the timestamped
  `driver-handoff-*.md` archives stay.
- pair-review top-level files other than `deploy.md`, `report.md` and
  `parked-bugs.md`: the `session.from-*` copies `resolveflow.py` writes and
  stray scripts.
- non-document files in the ten artifact directories (`.sh`, `.cjs`,
  `.stderr`, `.yaml` and similar): per-run scripts and output, e.g. 53 `.sh`
  and 43 `.stderr` files under `plans/` on the measured Mac.

Kept by the same decision: `question-log.jsonl`, `question-events.jsonl`,
`question-preferences.json`, `taste-profile.json` and `analytics/**` still
sync, although upstream gstack keeps them machine-local
(`bin/gstack-artifacts-init`). Hazard: `analytics/skill-usage.jsonl`
set-union merges across Macs, while gstack-telemetry-sync's per-Mac cursor
`analytics/.last-sync-line` (excluded per Mac) counts lines of that file, so
peer lines merged into it shift what the cursor points at and telemetry can
re-send or skip lines.

Review resume survives de-scoping `review-and-prep/` and `ship-and-land/` by
design: both skills keep their durable handoff in the PR receipt and state
that a machine-local path is not portable evidence; the synced
`*-reviews.jsonl` ledgers carry completed-review reuse.
This supersedes [Bulk generator output](#bulk-generator-output) Decision 6's
retention of `compact-snapshots/` / `ranking-summaries/` receipts (owner
decision 2026-10-22): those trees are out with the rest of review-prep.

**Mechanics mirror exclude_patterns.** The walker threads the list through
`_stat_collected_file` / `_record_file` into `_is_excluded`, so a de-scoped
path is silent (no `on_skip`, no hold) exactly like an excluded one; the
walker still scandirs the whole tree (hashing is skipped, traversal is not —
pruning is future work). `_build_include_map` feeds the same
`_filter_excluded_paths` at the same four consumer-boundary sites, stripping
non-matching entries and tombstone keys from prior/peer manifests before
`generate_tombstones` / `collect_tombstones` and the omission proof, so
narrowing mints no tombstones and deletes nothing on any Mac; widening
brings paths back as new. The filter still never runs inside
`_fetch_remote_manifest` (gc-bypass hazard). `_inject_held_entries` and
`_prove_omitted_paths_absent` take the include map for the same reason.
Pinned by `tests/test_integration.py::TestIncludePatternsAllowlist` (narrow,
fresh-pull-from-fat-peer, widen) plus matcher/walker tests in
`tests/test_manifest.py`.

**Migration UX mirrors recommended excludes.** `_compute_recommended_includes_diff`
fires when the key is absent, or when the present list equals as a set a
previous default frozen in `config.RETIRED_DEFAULT_INCLUDE_PATTERNS` (Track
94A: the v1.11.6 list). Any other present list, even empty, is the user's
choice; deleting the key re-prompts. It proposes the default wholesale —
unlike excludes there is no per-glob merge — and `mm migrate-config` shows a
replaced list as `(previous default list)` with only the removed and added
entries. Exclude patterns are left alone, so a local
`projects/*/chrome-profile/*` stopgap stays until the owner deletes it. The signal unions into
`_config_missing_recommended_excludes`, so status breadcrumbs, auto-command
breadcrumbs and the attended prompt all fire unchanged, and
`_migrate_config_core` applies both halves in one config write. Own store
space is reclaimed by an attended content-changing push's GC or `mm gc` once
the slim manifest publishes. Until every active Mac migrates and pushes, an
attended pull on a migrated Mac logs one `excluded` row per de-scoped file
an unmigrated peer still lists — on the measured Mac that is ~40k rows
against the 20,000-row excluded retention, so earlier excluded history
rotates out first; conflict history is unaffected. Migrate and push every
active Mac before the next attended pull on any of them (README "Syncing
gstack").

### gstack-extend run history (Track 113A)

The default `gstack-extend` source (`~/.gstack-extend`, `config.DEFAULT_SOURCES`) lists
`include_dirs = ["projects", "analytics/stage-runs"]` and
`include_patterns = ["projects/**", "analytics/stage-runs/*.jsonl"]`
(`config._GSTACK_EXTEND_INCLUDE_PATTERNS`). Only regular `.jsonl` files directly in
`analytics/stage-runs/` (such as `mac-a.jsonl` and `linux-a.jsonl`) publish and apply:
`*` in `matches_include_patterns` never crosses `/`, so nested folders stay out, and
`walk_generic_source` never follows a symlink, including a symlinked `analytics/` or
`analytics/stage-runs/`. The cross-machine reader is gstack-extend's own telemetry
reader, which joins the historical `analytics/stage-runs.jsonl` and the sorted
`analytics/stage-runs/*.jsonl`.

- **Why the historical file and the rest of `analytics/` stay local.** Before
  gstack-extend v0.71.0, every machine wrote its own run rows to the same filename
  `analytics/stage-runs.jsonl`; syncing it would make different machines' histories
  collide at one path, and from v0.71.0 gstack-extend never writes that file again.
  `analytics/skill-usage.jsonl`, `analytics/workflow-metrics/` and every other file
  under `analytics/` stay local as well, and `_filter_excluded_paths` with
  `_build_include_map` strips any excluded `analytics/` shape from peer and prior
  manifests at the consumer boundary. gstack-extend's documented no-clobber move of the
  historical file to `analytics/stage-runs/<host>.legacy.jsonl` (for example
  `mac-a.legacy.jsonl`) produces a direct `.jsonl` child of `stage-runs/` that syncs
  like any other per-host file; moving historical rows is gstack-extend's job, not mm's.
- **Migration.** An explicit `[[sync.sources]]` entry for `gstack-extend` with no
  `include_patterns` key is offered the default allowlist by
  `_compute_recommended_includes_diff` (existing absent-key rule). When that migration
  fires and the entry's `include_dirs` equals as a set a previous default frozen in
  `config.RETIRED_DEFAULT_INCLUDE_DIRS` (`{"gstack-extend": (frozenset({"projects"}),)}`),
  `core._migrate_config_core` also updates `include_dirs` to
  `["projects", "analytics/stage-runs"]` in the same `patch_config_on_disk` write. Any
  other `include_dirs` list (edited or extended) is respected as the owner's choice.
  The new allowlist still narrows those custom entries: paths outside it stop syncing,
  with no tombstones or local deletions. Publication also requires a matching
  `include_dirs` or `include_files` entry; the preview explains both limits. A present
  `gstack-extend` `include_patterns` list, even `[]`, is left unchanged and does not
  trigger this directory update.
- **Anchors, permissions and host collisions.** Adding `analytics/stage-runs` to
  `include_dirs` makes it a scan root (`manifest.scan_roots`), so publishing pushes
  write `.mind-meld-anchor` there; gstack-extend's `*.jsonl` reader glob ignores it.
  Peers' pulled copies are written with the process umask like every synced file, not
  gstack-extend's local `0600` creation mode. Two machines that write the same host
  filename share one `stage-runs/<host>.jsonl` file, which then goes through the
  ordinary `.jsonl` set-union merge on pull; setting gstack-extend's `host_id` gives
  each machine its own file.

## Nested git checkouts are frozen, never published

Source walkers that traverse directory trees prune a directory with a regular `.git` file (worktree or
submodule) or a `.git` directory in which `lstat` finds `HEAD` as a file or
symlink strictly below its source root, before enumerating or hashing checkout
contents. An empty or HEAD-less `.git` directory (a placeholder some sandboxed
tools leave) is not a checkout: the folder publishes and receives normally, and
the `.git/` exclusion (any letter case) still keeps anything inside the marker
local. The source
root itself remains exempt. Check ancestors of configured
includes so a direct include inside a checkout cannot bypass the rule.
`nested_repo_root` probes components in order and stops at the first missing,
non-directory or symlinked one, so a checkout above a descendant link is still
found and nothing is probed through a link; callers check it before the
descendant-symlink omission. Strict publishing and status refuse an unreadable component
or `.git`/`.git/HEAD` probe; permissive scans treat an unreadable `.git` as no
checkout and a `.git` directory whose `HEAD` cannot be probed as a checkout.
The `codex-memory` walker reads an explicit file set from Codex's own
Git-tracked memory folder. It never enters the Git metadata.

**One observation per command.** `build_manifest_v2(nested_roots=...)` returns the
roots its own walk skipped. Push, status and diff never re-walk for them, and
`_build_exclude_map` takes roots only from its caller. Pull (and `mm diff`'s
remote filter) uses `_incoming_nested_roots` / `nested_repo_roots_for_paths`:
it lstats only the local ancestors of incoming peer files and tombstones, once
per directory, stopping at missing, non-directory or symlinked components. Never
reintroduce a local tree walk into pull/autopull. diag's
`nested_repo_skip_prefixes` is the only inventory walk: write-free, best-effort,
not persisted sync state.

**Freeze, do not exclude, on push.** `_freeze_nested_checkout_entries` copies this
Mac's prior entries under each walker-reported root into the local manifest
unchanged, before the symlink filter and without inspecting what replaced them
on disk. The push prior filter leaves those roots' tombstones in place, and a
path with a prior tombstone is never frozen (merged conflict copies can carry
both; reviving it would advertise a reaped blob). Adding `.git` over published
files therefore uploads nothing, mints no tombstones and keeps peer copies;
deleting the checkout later tombstones them like any deletion (with the deleted
versions' hashes, so a peer holding identical bytes deletes its copy). Filtering the
prior instead (exclusion) made deletion stop converging: peers kept republishing
their plain copies and the next pull resurrected them. Upload skips every frozen
path, so their changed local bytes are never read. With `fetch.is_ok` the prior
is this Mac's accepted manifest. A recovered prior freezes only entries whose
blob still exists under this device's key; the rest are excluded (their only
loss is convergence on a later delete). `_drop_unfrozen_checkout_files` then
drops every unfrozen prior file entry under a root (tombstoned or blob-less),
keeping tombstones, so the omission guard never probes checkout contents. The
mm-events rescan carries frozen entries across its source replacement, except
paths it sees again (their `.git` vanished mid-push), which upload normally.
The symlink filter then exempts every root (`exempt_roots`), keeping their
entries and tombstones without probing beneath a frozen checkout. Walkers
report a checkout above an absent or linked include too. Status freezes from
the same exclusion-filtered prior so frozen entries never show as pending
deletions, while an excluded one still does.

`_prove_omitted_paths_absent` has no checkout exemption. Frozen entries are
present in the local manifest; anything else still on disk but omitted (for
example an include deselected while its folder became a checkout, unless another
include still reaches that checkout root) refuses as it always did. An
exemption there minted tombstones for files still on disk.

Frozen entries retire when the checkout is deleted (tombstones everywhere), or
without tombstones (peer copies stay) when an `exclude_patterns` glob such as
`<folder>/*` or a new `.extend-root` marker above the checkout covers them. A
folder that only an empty marker froze (releases before this fix) unfreezes on
the next push, its current bytes publish over the frozen entries with no
tombstones, and pulls write peer files there again. The freeze also ends silently whenever the prior
no longer lists them: disable then enable of the source, `mm recover
--abandon-manifest`, peer-fallback recovery, blob-less recovery, or adding then
removing a glob. Those paths lose delete convergence like the exclusion they
amount to.

Verbose attended push and previews print one `mm: notice: skipped: nested git repository
source:rel` line per root; autopush and `mm recapture` stay silent (recapture passes
`report_nested_repositories=False` to its inner `_push_core`; a skip deletes nothing, so it
is not a data-at-risk warning), and status summarizes the selected roots with an exact count and mm diag
for path detail. Diag retains roots. Attended pull (not
`--dry-run` or autopull, which write no `excluded` history) logs one `excluded`
record per root and device manifest, not per file; a peer with only tombstones
there is logged too (informational: pull never writes into a checkout, and a
deletion record never reaches below one). Pull's probe treats a peer path the filesystem cannot
encode as a stop, never an exception. Conflict-copy discovery (`resolveflow`)
still walks inside checkouts; pull's no-write guarantee covers peer files.
`marker_skip_globs` checks `nested_repo_root` and parent links before its first
lstat of an include, so marker discovery never probes inside a checkout. Status
filters its freeze candidates through the full exclude map, marker prefixes
included: a checkout reached directly by an `include_dirs` or `include_files`
entry can sit below a marker directory, and push drops (never freezes) its prior
entries. Only sanitized
display copies reach terminals; exclusion keys keep their original bytes.

`.git` is a local selection marker like `.extend-root`: `_filter_excluded_paths`
drops any peer path or tombstone with a `.git` segment in any letter case (APFS
lstat matches `.GIT`), so a peer cannot plant one to switch off sync of a
subtree. It also drops `.` and empty segments, which `Path` would normalize away
after literal prefix matching. Push's walkers also skip a `.git` segment in any
letter case (`manifest._is_git_segment`), so the contents of a HEAD-less `.GIT`
directory, which APFS finds for `.git` but which is not a checkout, never
publish; honest walkers never produce these paths below a source root.

`_warn_push_growth` uses already-materialized new-file diffs, counts groups by
source and first two directory components, and names up to three groups exceeding
1,000 new files. Its warning never refuses a push, includes no modified files and
is skipped without an accepted manifest of this Mac's own (`fetch.is_ok` false).

## Generated files are not sync data (load-bearing, v0.12.51)

**The rule: if a file has a generator on every machine, it does not belong in `exclude_patterns`' complement.** Derived from a forensic pass over all 88 `conflicted` records in `~/.config/mind-meld/pull-history.jsonl{,.1}` (2026-05-01 → 2026-09-01). **47 of 88 — 53% — were pure generator output** with no author on either machine (derived caches + host-reinstalled payload + per-host renders); counting machine-written session state (`pair-review/session.yaml`, `full-review/session.yaml`) takes it to 56 of 88 (64%). They cannot be fixed by a better merger, because both machines are *correct* and simply regenerated at different times. Adding a glob is the only fix that converges.

Every figure in this section was recomputed by matching globs against the records, not estimated. The first draft claimed "63 of 88 — 72%", which corresponds to no defensible cut of the data, and credited `skills/.system/*` with 17 conflicts by double-counting the `skills/roadmap/SKILL.md` conflict that belongs to the generated-renders group. Caught by `/ship`'s own CHANGELOG-accuracy check on the release that introduced them.

Proof the mechanism works, and the precedent for trusting it: `analytics/.last-sync-line` conflicted 4× on 2026-05-01, was added to the gstack `exclude_patterns` in v0.11.13, and has conflicted **zero** times in the four months since.

The four v0.12.51 additions, each with the observed conflict count:

| glob | source | n | why it can never merge |
|---|---|---|---|
| `projects/*/decisions.active.json` | gstack | 18 | Derived snapshot, ONE minified `JSON.stringify` line |
| `skills/.system/*` | codex | 16 | Codex's own bundled payload, version-stamped in `.codex-system-skills.marker` |
| `projects/*/brain-cache/*` | gstack | 7 | gbrain per-machine cache |
| `_GENERATED_HOST_SKILL_GLOBS` | codex | 2 | gstack-extend renders one shared skill per host, byte-differently. Historically also opencode; that source was retired in Track 44A (numbered 37B before the 2026-09-02 split). |

**`decisions.active.json` — do NOT "fix" this with a JSON merge strategy.** It is a JSON array of records each carrying a unique `id`, so a union-by-`id` merge in `merge.py` looks obviously right and is wrong: `computeActive()` in gstack deliberately **omits superseded decisions**, so a union would resurrect every decision any machine had retired. Exclusion is the only correct resolution. It is also lossless — the source of truth `projects/*/decisions.jsonl` stays in scope and merges cleanly (37 clean merges on record over the same window), and `gstack-decision-search` self-heals via `rebuildSnapshot()` when the snapshot is absent or empty. Pinned by `test_gstack_derived_cache_globs_match_observed_paths`, which asserts `decisions.jsonl` and `decisions.archive.jsonl` are NOT matched by either new glob.

**`_GENERATED_HOST_SKILL_GLOBS` is kept as a shared constant even though only the codex entry consumes it after Track 44A retired the opencode source.** The symmetry with opencode is historical — the same logical skill used to be rendered twice, and excluding it from one host only left the other half of the pair conflicting on every pull. Track 47A (the sync-surface card) inherits this mechanism rather than re-extracting the list. The list is still splatted (`*_GENERATED_HOST_SKILL_GLOBS`) rather than shared by reference because `get_default_source` hands these lists to callers that mutate them — pinned by `test_codex_entry_carries_every_generated_host_skill_glob` and `test_generated_host_skill_lists_are_not_aliased` (`codex["exclude_patterns"] is not _GENERATED_HOST_SKILL_GLOBS`).

**Detection is by name AND by marker (v0.14.0, Track 47A).** gstack-extend drops a `.extend-root` file in each dir it renders. `manifest.marker_skip_globs` returns those directories as **path prefixes, not fnmatch globs** — `_under_skip_prefix` matches `rel_path == prefix` or `rel_path.startswith(prefix + "/")`. A `{rel_dir}/*` glob would be wrong twice over: fnmatch `*` crosses `/`, and a directory literally named `*` carrying a marker would exclude every sibling subtree. `walk_generic_source` and `core._build_exclude_map` both thread the prefixes alongside `exclude_patterns` so `_filter_excluded_paths` strips them from prior/peer manifests too. A marker skip must not generate deletion tombstones, exactly as adding a glob must not. The name-based `_GENERATED_HOST_SKILL_GLOBS` stay as belt-and-braces for dirs that lost their marker; a new gstack-extend skill no longer needs a new glob to drop out of sync.

**Browser profiles (Track 94A).** A directory holding a regular, non-symlink `Local State` file (`manifest.BROWSER_PROFILE_MARKER`, written by Chromium and Electron at the root of a user-data directory) is skipped in every generic source, the same way as an `.extend-root` directory: `marker_skip_globs` returns it as a path **prefix**, never a glob, and no folder name is hard-coded (`chrome-profile`, `signed-profile` and `.dev/user-data` all occur). Differences from `.extend-root`:

- No include-root exemption. A `Local State` on an include root returns that include as its prefix; `.extend-root` there still marks nothing. With `include_dirs = ["."]`, prefix `.` means the whole source, including explicit `include_files`, and the walker and nested-repository inventory return before descending.
- Parents of every selected `include_dirs` entry and `include_files` entry are checked, up to and including the source root, for a regular non-symlink `Local State`. The directory that holds it is the prefix, so an include that starts inside the profile (`include_dirs = ["profile/Default"]`, or `include_files` with no `include_dirs`) is left out of the walk and out of the prior manifest, with no tombstone. `.extend-root` is not looked up in parents and keeps its include-root exemption. A symlink directory is not entered, a symlink marker marks nothing, a missing path is not an error, and the walk never goes above the source root. A directory inside a nested checkout is not probed, because that checkout is already frozen. Strict mode refuses on a read error; permissive mode skips it.
- `_collect_marker_files` looks `Local State` up by name before stat-ing any sibling and returns without descending. A live profile churns, and a strict scan refuses on an entry that vanishes mid-scan, so profile internals are never enumerated or stat-ed.
- No tombstones: `core._build_exclude_map` feeds the same prefixes to `_filter_excluded_paths`, so the first push after the marker appears drops the profile from the manifest without a deletion record.
- A peer's `Local State` goes through ordinary source filters; it is not categorically dropped as a peer-planted `.extend-root` is (`_filter_excluded_paths._conflict_shaped` is unchanged). Where those filters admit it, the local marker stops later republication. A peer can therefore plant one and narrow a subtree: lost propagation, nothing deleted. The resulting local prefix also filters later peer tombstones for the marker; to restore propagation, remove an unwanted marker locally and exclude that exact marker path until its publisher stops listing it. A marker at a selected source root can stop the whole source, not only a subtree.

Transition residual: until every Mac runs this release, an un-upgraded peer keeps publishing profile files, and a migrated Mac without that profile can receive them on pull. The new artifact allowlist admits document types but drops the extensionless `Local State`, so those unmarked fragments can be republished indefinitely, even after the fleet upgrades. With no allowlist the marker can arrive too. There is no pull-side profile detection. Narrowing deletes nothing: existing copies require manual identification, exact local exclusions and a push before deletion on every Mac, including those without a copy; wait for dormant Macs too (README "Upgrading"). Leave those explicit exclusions in place to prevent stale copies returning, since deleting a marked directory also removes the marker that was protecting it. Deleting a still-published copy without that sequence can mint tombstones, which an un-upgraded peer applies into the 30-day recoverable store. A non-browser directory holding a file named `Local State` drops out of sync silently, which loses propagation but deletes nothing.

The remaining over-exclusion: `roadmap`, `full-review`, `test-plan`, `pair-review`, and `review-apparatus` are **generic names**, and unlike `skills/gstack-*` they carry no distinguishing prefix. A user who hand-authors `~/.codex/skills/roadmap/SKILL.md` on a machine without gstack-extend (and without an `.extend-root` marker) still gets it **silently dropped from sync** by the name glob. Nothing is deleted (exclusion only narrows the manifest), so this is lost propagation rather than lost data, but the user is not told.

**`skills/gstack/*` on `codex` (Track 127A).** gstack's `setup` also writes a `~/.codex/skills/gstack/` runtime root holding `SKILL.md`, `.source-path` (the machine's absolute checkout path), and nested `skills/gstack/<skill>/SKILL.md` copies. The manager reported two first-pull conflicts on 2026-11-09, at `.source-path` and `plan-design-review/SKILL.md`; that report was not reproduced here. `skills/gstack-*` requires a literal hyphen and misses this runtime root. `skills/gstack/*` covers its top-level files, dotfiles and nested copies because fnmatch's `*` crosses `/`; user-authored skills outside it remain synced. Each machine's gstack setup regenerates the tree, and a peer's `.source-path` can name the wrong home (`/Users/user/...` versus `/home/user/...`). gstack 1.97.0.0's setup was checked: `AGY_SKILLS="$HOME/.gemini/antigravity-cli/skills"` and `GEMINI_SKILLS="$HOME/.gemini/skills"` both lie outside mm's `agy` source at `~/.gemini/config`; that source needs no added glob. As with every exclusion, files and conflict sidecars an earlier pull already wrote remain in place, including a peer's `.source-path`; gstack's own setup can rewrite its generated install.

The equal-bytes check on a path that remains synced found no violation: `test_equal_bytes_on_synced_path_never_writes_conflict_copy` covers equal local/remote bytes with older and newer local mtimes and two peers publishing the same new path. Each pull wrote no conflict sidecar; no pull-rule TODO or repair was needed.

**What is deliberately NOT excluded.** `~/.gstack/projects/*/pair-review/` prose artifacts (`deploy.md`, `report.md`, `parked-bugs.md`) stay in scope: pair-review advertises cross-machine resume as a feature. Since Track 94A the allowlist admits exactly those three pair-review files and nothing else at that level. `projects/*/pair-review/session.yaml` IS excluded (v0.14.0) — it is a live per-machine state machine and definitionally cannot be shared. The measurement behind leaving the prose in: the same paths took **31 conflicts against 178 mtime-skips**, so the existing local-is-newer gate already absorbs 85% of these collisions. The fuller fix is device-scoped artifact paths (`pair-review/<device>/`) in gstack, not a blanket mm exclusion.

### Bulk generator output

Agent-written environments, app bundles, archives, binaries and QA evidence
are not sync data even when they never conflict: they cost bytes in every
2.0 snapshot. Track 72B's 16 globs above address the P1 demand measured
2026-10-11 and re-measured 2026-10-13 on device 889e42c0.

Method: a read-only walk of `projects/`, `analytics/` and `retros/`, applying
the walker's global `EXCLUDED` list and the seven prior gstack globs, pruning
nested git checkouts. Match each glob with fnmatch against the relative path.
Sealed size below is per-file `gzip.compress` at its default level, as
`crypto._encrypt_with_master_key` compresses before encryption; the fixed
AES-GCM overhead is omitted. This is a proxy for 2.0 snapshots, which frame
many files per payload, rather than a measured snapshot size.

Measured 2026-10-13, device 889e42c0; overlaps count in each glob row:

| glob | files | raw MB | sealed MB |
|---|---:|---:|---:|
| `projects/*/venv/*` | 3,650 | 62.1 | 18.3 |
| `projects/*/.venv/*` | 0 | 0.0 | 0.0 |
| `projects/*/*.app/*` | 43 | 59.2 | 42.9 |
| `projects/*/.qa-evidence/*` | 4,458 | 20.1 | 4.1 |
| `*.zip` | 2 | 39.1 | 39.0 |
| `*.tar` | 2 | 0.5 | 0.1 |
| `*.tar.xz` | 1 | 19.2 | 19.2 |
| `*.whl` | 1 | 0.5 | 0.5 |
| `*.so` | 6 | 24.3 | 7.7 |
| `*.dylib` | 3 | 7.0 | 2.7 |
| `*.pak` | 4 | 15.3 | 14.7 |
| `*.tgz`, `*.tar.gz`, `*.tar.bz2`, `*.tar.zst`, `*.dmg` | 0 | 0.0 | 0.0 |
| union | 8,156 | 181.6 | 104.9 |
| gstack set before | 35,689 | 1,286.2 | 345.7 |

The union is 23% of files, 14% of raw bytes and 30% of sealed bytes. Archive
and binary bytes mostly sit inside virtualenvs and app bundles, so summing
the categories overstates the saving. In 1.x this trims manifest entries;
own storage is reclaimed by an attended content-changing push's GC or `mm gc`.

`node_modules` is already in the global `EXCLUDED` list. `*.tar*` is deliberately
absent: fnmatch `*` crosses `/`, so that glob also matches `release.targets.md`
and `notes.tar.md`. Directory globs are anchored under `projects/*/` so a slug
named `venv` or `Foo.app` keeps its project notes. Inside a project, directories
named `venv`, `.venv`, `*.app` or `.qa-evidence` are skipped at any depth.
The extension globs match anywhere in the gstack source, including `analytics/`
and `retros/`. Matching is case-sensitive: `*.ZIP` stays in scope.

`tools/`, `fixture/` and `fixtures/` stay in scope: their 741 files / 3.2 MB
sealed (0.9% of the set) include real copied source and test fixtures.
Decision 6 also keeps `compact-snapshots/` and `ranking-summaries/` review
receipts in scope (2026-10-13). No skill reads or writes those names, but an
active project's notes cite the receipts as durable evidence; the names
describe one run's directories, not a generator class. Retire them by deleting
that run's directory when its work closes.

Exclusion deletes nothing on any Mac. There is no default-glob opt-out:
removing a recommended glob from explicit config brings back the status
warning and attended migration prompt, which re-adds it by default.

## disabled_sources + consumer-boundary filter (load-bearing, v0.10.0)
Per-machine source toggle. `[sync].disabled_sources: list[str]` lists source
names to skip on this device only (config.toml is per-machine, never synced).
`get_sources()` filters by name after resolution and before the path-existence
filter. Retired source names (`RETIRED_SOURCE_NAMES = frozenset({"opencode"})`)
are dropped silently so old configs and peer manifests continue working without
minting deletion tombstones. The default `grok` source (`type: "grok"`, Tracks 109A and 111A)
has its own walker shape (`skills/`, `commands/`, `rules/`, and the allowlisted
`memory-v2/` subtrees `memory-v2/global/topics/**/*.md` and
`memory-v2/workspaces/*/topics/**/*.md` hardcoded at
`~/.grok`, refusing child links, hard links and every other path under `~/.grok`,
with `GROK_EXCLUDE_PATTERNS` applied on push and pull) and never auto-activates:
neither a legacy config without explicit `[[sync.sources]]` nor `_retain_prior_default_sources`
re-selects it. `mm init` defaults to yes when `config.grok_customization_dirs_exist`
finds a real `skills/`, `commands/`, or `rules/` directory and defaults to no otherwise.
Grok Build can create `memory-v2/` on its own, so that tree alone never makes
Grok detected. `mm reconfigure-sources` defaults to the current active state
with explicit sources and to detection on legacy configs. A disabled Grok
source defaults to no.
Only `mm enable-source grok` (which also clears `"grok"` from `disabled_sources`),
or accepting the Grok prompt in `mm init` or `mm reconfigure-sources`, or a pre-v1.11.8
config that still carries an enabled `grok` block selects file sync.
`scan_roots` for `type: "grok"` returns `["skills", "commands", "rules", "memory-v2"]`,
so `~/.grok/memory-v2/.mind-meld-anchor` anchors deletion propagation across all
`memory-v2/` scopes without creating `~/.grok/memory-v2/` when absent.
`manifest.grok_memory_path_allowed` admits only lowercase `.md` files (excluding
`.sync-conflict-*` sidecars) under `memory-v2/global/topics/`
and `memory-v2/workspaces/<scope>/topics/` (where `<scope>`
is a single non-dot component and not `.retired-stores`). Everything else under
`memory-v2/` stays local: `MEMORY.md` (derived index rebuilt by Grok Build after
consolidation; syncing or line-union merging it would re-introduce stale links),
`index.sqlite` and `memory_state.sqlite` (plus `-shm`/`-wal` sidecars; binary SQLite
stores and Dream lock/watermark state), `archive/` (Dream-archived raw observations),
all `observations/` files (including `_inbox/`), and `.retired-stores/`. On the
consumer side,
`core._filter_excluded_paths` filters every `grok` source file and tombstone through
`manifest.grok_path_allowed` (including when `exclude_map` is empty), so a peer
manifest cannot write or tombstone-delete paths outside `skills/`, `commands/`,
`rules/`, or the `memory-v2/` allowlist. This includes all
`observations/**` paths: neither a peer file nor an active matching-base
observation tombstone can change local observations. The ordinary missing-file
rule in `pullplan._held_missing` has no Grok inbox exception.

The owner amended Track 111A to topics-only sync after the 1.0.77 live check
showed that a warmed receiving Grok store did not consolidate copied schema-2
observations. On the sending machine, `/flush` then `/dream` in Grok produces
the topics for `mm push`; the receiving machine runs `mm pull` before its next
Grok session. Grok also Dreams automatically when enough observations
accumulate, but observations captured after the sender's last Dream remain
local until consolidated and published as topics. Topics become model context
on every receiving machine, in the same trust class as synced skills.

Every publishing push calls `core.publish_anchors`, rewriting the existing
`memory-v2/.mind-meld-anchor` even when `memory-v2/*` is excluded. The anchor
is local metadata and never creates a missing root; the opt-out suppresses
topic content and its deletion records, not this anchor maintenance.

Grok workspace names are opaque: mm copies them unchanged and does not implement
Grok's hash or add branch names. The 1.0.77 live checks recorded in docs/archive/host-parity.md
show matching origin-derived names for clones and linked worktrees. The owner
accepted on 2026-11-06 that no-origin repositories (`device_local=1`) and
non-repository scopes transfer as inert copies when the receiving Grok computes
a different path-derived name. Only global topics and topics in matching
origin-derived repository scopes promise active cross-machine memory in this
Track; no-origin
mapping remains outside its accepted scope.
`resolveflow._synced_scan_dirs` includes `manifest.grok_memory_scan_dirs(base_path)`
and `resolveflow._find_conflict_files` checks `manifest.grok_memory_path_allowed` on
the derived canonical path (`manifest._canonical_for_conflict`) so `mm conflicts`
and `mm resolve` surface conflict sidecars in allowlisted `memory-v2/` subtrees
(including orphan sidecars whose canonical `.md` file was removed).
`config.grok_usage_consented` reports usage consent from that enabled block or
the legacy `[retro] grok_host_usage = true` bit. The legacy bit never selects
file sync and is never written or migrated; `disabled_sources = ["grok"]`
overrides both forms of usage consent. The default `agy` source (`type: "generic"`) syncs
`skills/`, `rules/`, `AGENTS.md`, and `GEMINI.md` at `~/.gemini/config`, excluding
`agents/`, `mcp_config.json`, `hooks.json`, `skills.json`, and `projects/`. Like
`grok` and `muse`, it never auto-activates on legacy configs without explicit `[[sync.sources]]`
opt-in; `mm init` and `mm reconfigure-sources` treat it as detected/available
when either `~/.gemini/config` or `agy_sessions_root()` exists. The default
`muse` source (`type: "muse"`) has its own walker shape (`memory/` hardcoded
at `~/.local/share/muse`, `.muse-memory.lock` excluded on push and pull) and
never auto-activates in background resolution without an explicit `[[sync.sources]]`
entry: Muse creates an empty `memory/` directory on first run, so `config.muse_memory_dir_exists`
requires `memory/` to be a real directory (not a symlink) holding at least one
regular file (not a symlink) whose basename does not match `MUSE_EXCLUDE_PATTERNS`.
In `mm init`, all user-facing sources (`claude`, `gstack`, `gstack-extend`, `codex`,
`grok`, `muse`, `agy`) default to yes (`[y/n] (Enter = y)`) when detected and no
(`[y/n] (Enter = n)`) otherwise; in `mm reconfigure-sources`, each source defaults
to its current active state (or to detected on a legacy config without explicit
`[[sync.sources]]`). CLI surface: `mm enable-source <name>` / `mm disable-source <name>` /
`mm reconfigure-sources` (top-level kebab-case to match `mm migrate-config`
pattern). Strict by default; `--force` accepts unknown names for forward-compat
(pre-disable codex before it ships).

`_push_core` uses `_filter_unselected_sources` on the prior manifest BEFORE
`generate_tombstones`, covering ok-fetch / sidecar / peer-fallback uniformly.
`_filter_disabled_sources(manifest, disabled)` filters pull's peer manifests
BEFORE `collect_tombstones`; it always drops retired source names, including
when the disabled list is empty. Status and diff use it with an empty disabled
list to ignore retired sources while retaining ordinary disabled-source changes.
Disable-then-exclude order drops whole sources before walking their patterns.
The filter MUST NOT apply at
`_fetch_remote_manifest` itself — `mm gc` reads its own raw manifest via that path
and a filtered manifest there orphans live own blobs (codex-2 #1 hazard,
mirrored from exclude_patterns).

**Tombstone-suppression invariant.** Disabling a source on machine A and
pushing must NOT generate deletion tombstones for that source's files.
Spurious tombstones suppress restoration and propagation of a missing path
across upgraded and stale peers until expiry (`manifest.TOMBSTONE_TTL_DAYS
= 30`, re-broadcast newest-wins by `collect_tombstones`), and since Track 91A a
hashed one also deletes identical bytes on a peer. Existing local
bytes are never removed (a disabled source is not a local pull source, so no
deletion record deletes under it either). Re-enabling brings the source's files back as
fresh entries (not tombstones). Sidecar recovery filters too so a corrupt-
manifest recovery on a freshly-disabled config doesn't re-introduce
disabled-source paths via the sidecar. All five scenarios (push, re-enable,
pull, sidecar recovery, gc) plus the Track 44A retirement transition pinned
in `tests/test_integration.py::TestDisabledSourcesTombstoneSuppression`.

`seen_sources.py` (new module, mirrors pullhistory.py shape) tracks per-machine
acknowledgment of source names at `~/.config/mind-meld/seen-sources.json`
(0600). `read(initial)` lazy-initializes under `fcntl.flock` on first call,
seeded with the names of currently-resolved sources. **Migration invariant**:
without the lazy-init seed, every existing user's first post-v0.10.0 `mm
status` would surface spurious "New source: claude!" / "New source: gstack!"
hints for sources they're already syncing. Pinned by
`test_seen_sources_initialized_to_existing_on_upgrade`.

`mm status` surfaces two breadcrumbs: "Disabled sources (this device): X, Y"
when the disabled list is non-empty, and "New source available: X" (one-shot
via `seen_sources.compute_new_sources`) when DEFAULT_SOURCES grows on upgrade
and the user hasn't yet enabled or disabled the new name. `mm sources` lists
resolved sources with `[sync].disabled_sources` bypassed
(`core._resolve_all_configured_sources`): disabled rows appear dimmed with `N`
in `Enabled`, while a source whose path is missing on disk does not appear
(except mm's default `mm-events` root before creation).

The `_prompt_source_toggle(source, *, current_state, detected=None)` helper (extracted from
`_prompt_sources` in v0.10.0) is the single source of truth for the per-source
yes/no prompt copy + default rule (`core.ask_yes_no`, rendering
`[y/n] (Enter = y)` or `[y/n] (Enter = n)`). `_prompt_sources` (init) and
`reconfigure_sources` both call it; `mm init` defaults every user-facing source
(including Grok and Muse) to yes when detected on disk and no otherwise.

**`has_explicit_sources` gates on key presence, not list truthiness (Track 61A
pre-landing review).** `enable_source` and `reconfigure_sources` both compute
`has_explicit_sources = "sources" in sync` (`sourceflow.py`), which tells an
explicit `sync.sources = []` apart from an absent key. In `enable_source`, it
decides whether enabling `grok`, `muse` or `agy` first writes the resolved
legacy source set into `sync.sources`, whether a default source must be
appended to an explicit list, and whether the already-enabled no-op fires. In
`reconfigure_sources`, it decides each prompt's `currently_active` default
(Track 61A fixed `reconfigure_sources`, which had used list truthiness `not
explicit_sources` and defaulted every `DEFAULT_SOURCES` prompt back to Y after
a user explicitly cleared `sync.sources`). A new `sync.sources` consumer should use it too.

## `walk_generic_source` filesystem-identity dedup (load-bearing, v0.10.1)
Mirror of `_find_conflict_files`'s dedup at the manifest-walk layer. When `include_files` overlaps `include_dirs`, the same on-disk file lands in `collected_paths` twice. Pre-v0.10.1, the second pass got hashed and overwrote the first manifest entry — wasted CPU on identical bytes. On case-insensitive volumes (APFS default) with case-mismatched config, two distinct rel-keys could be created for one inode — a real correctness bug producing phantom add/delete fleet churn.

Dedup uses `set[tuple[int, int]]` keyed on `(st_dev, st_ino)`. Sort `collected_paths` by relative-to-base path BEFORE the dedup pass so the rel-key kept on hardlink/symlink overlap is deterministic across runs and across machines (include_files entries follow include_dirs results in config order, and enumeration order varies across machines). Without the sort, two peers walking the same tree could pick different rel keys for the same inode and generate phantom add/delete churn in the manifest diff. Sites: `manifest.py:walk_generic_source` (the pre-hash loop). A permissive walk still skips a stat failure. A strict publishing walk does not: it re-probes a vanished file once, then holds it when a collector is present or refuses (see Complete snapshots above).

## Pull-time case-collision detection (load-bearing, v0.10.1)
A Linux peer can legitimately have BOTH `Projects/x.md` AND `projects/x.md` (case-sensitive ext4). A macOS APFS puller can only represent one — the second WRITE would silently alias / overwrite the first via inode collision. Pre-v0.10.1, this was a silent data-loss hazard.

`_detect_case_insensitive_fs(path)` is a non-invasive probe (no writes): when the root is missing, find its nearest existing ancestor, then compare that basename's swapcase variant with `samefile()`. An absent alternate spelling proves case sensitivity; an inconclusive probe (I/O failure or a case-neutral basename) conservatively treats the volume as case-insensitive. This keeps incoming paths that differ only in case from overwriting each other while restoring into a missing root.

`_detect_pull_case_collisions(manifest_cache, local_sources_map)` aggregates across ALL peer manifests so a collision between peer A's `"Projects/x.md"` and peer B's `"projects/x.md"` is detected even when neither peer alone exposes both casings. Returns clusters keyed by source name AND casefold key. It probes `base_path.resolve()`, not the source's on-record path: `local_sources_map` deliberately keeps a symlinked mm-events custom root unresolved (so ownership/bootstrap checks stay symlink-aware, see `_normalized_mm_events_path`), but that same unresolved path is the wrong input here — a source root symlink can cross a volume boundary with different case-sensitivity than the link's own parent, and this probe must judge the filesystem the bytes actually land on.

`_drop_case_collisions_from_manifests(manifest_cache, collisions)` returns a NEW cache (input not mutated) with all-but-lex-first paths dropped per cluster. Tombstones are NOT touched — collision is about per-pull WRITES on a case-insensitive consumer; tombstones encode prior consensus and stay intact (mirrors the asymmetric `_filter_disabled_sources` invariant). Manifest keys are NOT case-normalized GLOBALLY — only consumer-side WRITE skipping. Cross-platform peers retain their distinct casing in the synced manifest. The raw manifest stays intact for `mm gc` (which reads via `_fetch_remote_manifest`, unfiltered).

Hook site: `_pull_core` BEFORE `collect_tombstones` and the per-source download loop, AFTER the disabled-sources / exclude-patterns filter chain. Per-cluster `mm: warning:` to stderr names the kept and dropped paths so the user sees what was skipped (visible-failure contract).

## Pull/push history log (Track 73B)

`state.db` holds the forensic `history` table (this section) and, since Track 91A,
the rebuildable pull ledger (`peer_base`, `seen_version`; see "Fast-forward,
propagated deletions and anchors (Track 91A)"). Track 92A adopts `cursors` for
each peer's push and waiting state. Obligations here bind
whichever Track first writes non-history, non-rebuildable `state.db` data.

`pullhistory` owns the forensic `history` table in the local, never-synced
`~/.config/mind-meld/state.db` (0600; a directory statedb creates is 0700, an
existing one keeps its mode). `statedb` is a leaf:
standard library plus `fsutil` only, lazy `sqlite3`, no cached connections.
`connect(read_only=...)` closes on exit. `transaction` uses explicit
BEGIN IMMEDIATE / COMMIT / ROLLBACK and refuses nesting. Every SQL statement
in history runs under `statedb.translate`, including execute/fetch failures.
Error classification checks extended SQLITE_READONLY_ROLLBACK (776) first,
then primary codes (`code & 0xFF`): busy/locked, corrupt/not-a-database, or
unclassified. Missing sqlite3 instructs reinstalling Python with SQLite support.

New files use exclusive, no-follow creation at 0600; existing files must be
regular and are tightened by path, never opened outside SQLite (closing an
extra descriptor could drop SQLite's POSIX locks). The pytest account-state
write guard runs before every writable open or filesystem mutation. Busy
wait is 5000 ms (`BUSY_TIMEOUT_MS`; contention tests use 100 ms).
`synchronous=FULL`, without `fullfsync`, applies per writable connection.
Only an empty new database gets persistent `auto_vacuum=INCREMENTAL` and
`journal_mode=DELETE`, outside a transaction. Connect never resets journal
mode: the pull ledger stays in the rollback journal (Track 91A decided against
WAL), and no `incremental_vacuum` runs. No foreign keys exist.

Migrations are forward-only tuples of individual SQL statements, all pending
steps and `user_version` changes in one transaction. The script execution API
is forbidden because its implicit commit breaks migration atomicity. Before
migration or persistent settings, `meta.compat_version` refuses a file requiring
more than this build's schema v1. Newer compatible `user_version` values are
used as-is, never migrated backward. Only changes to released readers' tables
(`meta`, `history`) require a compatibility bump. Read-only opens never migrate,
import, create files or change settings. A zero-byte file, version 0, absent DB
or missing import marker uses the legacy JSONL reader. The URI is percent-quoted
and has `mode=ro`. A hot rollback journal raises the typed read-only error;
every non-preview push/pull/auto command and `mm recapture` repairs it under the
mm lock before work, even on an unchanged sync. Recovery failures never fail
sync. `mm log` rechecks compat_version inside its read snapshot, and every
write transaction rechecks it after BEGIN IMMEDIATE; malformed
stored values (compat_version, legacy_jsonl_stat, a row's extra) are corrupt.

A statedb write transaction is always the **innermost** lock: never acquire the
mm lockfile or upgrade-state's flock inside one. statedb itself takes neither.
History, its import bookkeeping in `meta`, and schema migrations may write
outside the mm lock (the self-upgrade hook releases its upgrade flock first);
row writes to `peer_base`, `seen_version` and `cursors` require the mm lock.

`append` and `append_self_upgrade` retain their legacy dict shapes; `sidecar=`
is removed, but imported sidecar keys survive. `row` stamps `ts` at append time.
`write_rows(conn, rows)` only inserts inside its caller's transaction, rejects
unknown new keys and never imports, prunes or commits. Every UTF-8-encodable
string goes into its named history column; other values, unknown legacy keys
and lone surrogates go into sorted, ASCII-escaped JSON `extra`. NULL columns
are omitted when decoding, preserving absent versus explicit-null keys.
`ts_us` is integer UTC microseconds (naive timestamps are UTC), NULL on parse
failure. It and `id` are private and never emitted.

The first flush stats both legacy files, then imports `.1` then live
`pull-history.jsonl`, skipping invalid JSON/UTF-8 (and over-deep) lines and
individual malformed rows (SQLite TOOBIG, CONSTRAINT, MISMATCH, RANGE or a
non-SQLite row error), and commits the import marker with the rows. Any other
SQLite failure, or one that ended the transaction (FULL, IOERR), aborts the
whole flush so a later flush retries the import; it never autocommits a part. The files remain inert. Non-ENOENT OS errors abort the entire
legacy import, but still set `history_imported` and sanitized
`history_import_pending`: new rows stay visible, `mm log` notices, and a later
flush retries the whole import exactly once. Deferred rows get
ids below the current minimum. Successful import records each legacy file's
size and mtime_ns (or absence) taken before reading, without inode/device, so
an older mm's append during the import also fires the notice. `mm log` stats both files;
a changed or newly present file yields the stale-binary notice, evidence of
past divergence rather than proof an older mm still runs. Moving both aside
silences it. Neither import nor log reads `~/mm-history-backup/` copies.

`batch()` buffers in a ContextVar, binds its database path at entry, joins an
outer batch, flushes at 1000 rows and in finally, including SystemExit and
KeyboardInterrupt (which still propagate). Empty batches never connect.
`_pull_core` covers bookkeeping and exclusions; each `_push_core` call (push,
autopush, recapture) is one batch, so per-source upload batches join it.
A failed flush drops its buffer without retry. `command_scope`, entered before
config/transition handling, skips every later history write and recovery after
the first failure: at most one busy timeout per command. Attended push, pull
and recapture print one plain `mm: notice: history not recorded ...` line. Push
and pull supply `pause_output=core._pause_sync_progress` so it prints clear of
the transient line. Auto commands stay silent. History swallows Exception only; the pytest write guard and other
BaseExceptions propagate. Nothing new is persisted for failure reporting.

Retention keeps the newest 20,000 ids **per known (verb, action) class**, NULL
matched with IS; unknown future classes are never pruned by an older binary.
Per-file push `uploaded` rows stay; no summary action exists. This replaces the
shared 1 MB ring: excluded rows cannot evict conflicted rows. About 8,000
excluded rows per attended pull means at least two complete exclusion audits;
conflicted rows generally cover years. Measured ~263–400 bytes per row and
roughly ten full classes suggest ~80 MB, a workload estimate, not a bound.
History is forensic: records that sync logic reads belong in their owner's table
or a separately retained class (the pull ledger is its own pair of tables). A SIGKILL or
power loss can drop up to 999 buffered rows; a failed flush drops its buffer.
History makes no hard power-loss durability claim on macOS: rollback-journal
corruption is possible. Measured 4,500 commits cost 1,640 ms versus 5.1 ms
batched; eight 1000-row fullfsync commits cost 124 ms. The ledger's durability
decision is under "Fast-forward, propagated deletions and anchors (Track 91A)".

`query` filters in SQL (ts_us for --since), orders
`ts DESC, id ASC` and applies positive limits (clamped to SQLite's integer
range). A filter value that is not UTF-8-encodable matches no table row (such
values live in `extra`). The legacy path retains the
same filtering and stable sort. All matching compact tuples are loaded in one
read transaction, then the connection closes before decoding/printing.
`--limit 0` memory grows with retained rows; no paging or partial stdout on
read errors. Table titles name state.db or legacy pull-history.jsonl. Cells use
safe_str; jsonl keeps raw sorted-key legacy objects. Errors are one plain,
sanitized stderr line (except a too-new database, which prints `Run: mm update`
on a second line), exit 1, empty stdout. Only the curated fix separator creates
a line break; newlines in paths or error details keep their visible `\n`
notation, including inside history notices. `pullhistory.explain` owns pinned
error/notice strings and errors.STATEDB_HELP_URL.

**Move-aside remedy boundary:** the corrupt-database move-aside advice in README is
valid while every non-history table is rebuildable or unused. That holds for the
pull ledger and `cursors` (both are rebuilt on the next pull; until then today's mtime and
union rule runs and no file is deleted). A
Track that stores data the machine cannot rebuild in `state.db` must replace the
advice first.

### Schema columns and readers

Migration 1 pins six tables and four indexes; migration 2 adds `peer_base`,
`seen_version` and two indexes; migration 3 drops and recreates `cursors`,
migration 4 adds its three manifest identity columns, and migration 5 drops
`ledger`, `own_log` and `displaced`; none raises
`compat_version` (statedb.py). Tests assert table_info and
index_list independently.

| Table | Columns and readers |
|---|---|
| meta | key/value: compat_version gates every connection; history_imported selects history; history_import_pending reports deferred import; legacy_jsonl_stat feeds the two-file stale-binary notice (73B). No other keys yet. |
| history | id orders insertions/prune/ties, ts renders and sorts, ts_us filters --since, verb/device/source/rel_path/action/local_sha/remote_sha/extra reconstruct mm log rows (73B); old_version/new_version live in extra. |
| peer_base | peer/source/path/sha: the pull rule's rows 3, 6 and 7, its baseline when no version is `held`, and the deletion guard read the peer's last-synced sha (`core.load_ledger`, `pullplan.Ledger.base`); written by pull and explicit resolution, and rebuilt on loss (Track 91A). `mm diag` counts rows per peer. |
| seen_version | source/path/sha-prefix/time/kind/deleted_by: the pull rule's baseline and ancestry (`Ledger.newest_held`, `entries`), `stamp_ancestry`'s `from` list and the mint guard's `deleted_by` stamp read it; written by pull, push and explicit resolution (Track 91A). `mm diag` counts rows. |
| cursors | peer/applied/seen/waiting/applied_hash/applied_canonical_hash/seen_hash: each peer's applied and seen manifest times (UTC microseconds), waiting file count, and the matching content identities described below; read by `statusflow.status` (`statedb.read_cursors`, `statusflow._peer_states`) and written at the end of an unscoped non-interrupted pull by `pullflow._record_peer_cursors` (`statedb.commit_cursors`; Track 92A). Rebuilt on the next pull. |

### History API recipes

These fenced Python blocks are extracted and executed by tests against an
isolated DB_DIR. Read through the public query API:

```python
from mind_meld import pullhistory, statedb
records = pullhistory.query(limit=5)
```

A batch flush imports, inserts and prunes in one transaction:

```python
rows = [pullhistory.row(verb="push", device="example", source="gstack",
                       rel_path="note.md", action="uploaded")]
with statedb.connect(read_only=False) as conn, statedb.transaction(conn):
    pullhistory.import_if_needed(conn)
    pullhistory.write_rows(conn, rows)
    pullhistory.prune(conn)
```

## Corrupt-manifest recovery (load-bearing)
`_fetch_remote_manifest` returns a tri-state `ManifestFetch(status: "ok"|"missing"|"corrupt", manifest)`. On `corrupt` (or `missing` with `vanished`, see [Syncthing-tolerant reads](#syncthing-tolerant-reads-and-waiting-track-87a)), `push` runs a recovery chain before writing a new manifest: (1) local sidecar at `~/.config/mind-meld/last-push.json` (preserves this device's fresh deletions), (2) peer-manifest tombstone aggregation (propagated deletions only), (3) refuse with actionable error. Never treat corrupt as empty — that silently un-deletes files fleet-wide. An `ok` result built only from conflict copies (canonical absent or unreadable) sets `conflict_copies_only`; push then bypasses its no-op gate and rewrites the canonical from local truth, diffing against the merged copies so unchanged blobs are not re-uploaded. Older copies can predate this device's latest deletions, so `_recover_prior_manifest` merges the local sidecar into the prior (tombstones, source retention, nested-checkout freeze) with a warning, even in autopush, that also says recent deletions may be lost when no usable sidecar exists. Like other recovered priors, it freezes nested-checkout entries only when their blob is still stored. `mm gc` refuses when its own manifest is corrupt or conflict-copies-only (referenced own blobs may still be live); peer manifests are outside its collection scope. See SPEC.md "Manifest corruption recovery" and "Merge invariants" for the full invariant.

## Syncthing-tolerant reads and waiting (Track 87A)

A registered peer can have no visible manifest yet. `PullResult.missing_peer_manifests`
holds that fact for the initial `mm init` pull. Init uses it to postpone writing
synced Codex instructions until the fleet files arrive. A missing manifest still
uses the existing pull outcome and waiting rules.

Syncthing delivers files late and out of order, replaces them with a rename and
leaves temporary and conflict files beside them. Storage reads tolerate that
without treating it as corruption or failure. Tests use one shared folder,
`tests/syncthing_folder.py` (late delivery, manifest before blobs, removal after
listing and during a read); no sleeps: the retry clock is injected.

**One name classifier** (`storage/local.py`: `is_foreign_name`,
`is_conflict_name`, `is_conflict_of`) serves `list_keys`, `find_conflict_copies`,
the device table and `mm diag`. *Foreign*: any dot-prefixed component
(`.syncthing.<name>.tmp`, `.stfolder`, `.stversions/`, `.DS_Store`) or a
`~syncthing~` name. `list_keys` never returns a foreign key and does not descend
into a foreign directory; `list_foreign_keys` returns them for diag. *Conflict
copies* are iCloud (`name 2.ext`), Dropbox (`(conflicted copy ...)`) and
Syncthing (`<stem>.sync-conflict-YYYYMMDD-HHMMSS[-<7 chars>]<ext>`, stacked, or
extensionless like `mm-crypto-init.sync-conflict-...`). `mm-crypto-init.preserved-*`
(written by releases before Track 89A, never by this one) never matches. A candidate that disappears before validation is skipped silently.

**`LocalBackend.get(key, *, expected=False)`** opens the file directly (no
`exists` pre-check). Only `FileNotFoundError` is absence and raises
`StorageNotFound(key, vanished=)`; every other `OSError` (EACCES, ENOTDIR) stays a
`StorageError` failure. `expected=True` means the caller listed, `exists`-checked
or conflict-scanned the key, so ENOENT from the first open is a replacement in
flight: retry on `_VANISH_RETRY_DELAYS_S` (0.05, 0.1, 0.2 s, about 0.35 s per
file) within a per-backend-instance budget of about 2 s (one backend per
command), then raise with `vanished=True`. A key never seen (blobs, a manifest
that was never there) reads missing at once, with no delay. `sleep` is injectable.

**`ManifestFetch.vanished`**: an observed canonical manifest that is gone after
the retry reads `status="missing", vanished=True` (or `ok` from conflict copies).
A validated conflict copy that disappears at its final read also sets `vanished`
when no manifest remains; that direct read has no bounded retry. Readers treat
these absences as missing, never corrupt. Writers must not read it as a first
push: `_recover_prior_manifest` runs a vanished own manifest through the
corrupt chain (sidecar, then peer tombstones, then refuse with a wait remedy) and
`push` rewrites it (`recovering_from_corrupt`). GC's missing-own-manifest skip
already holds. Pull must not read it as waiting either: the own manifest carries
this Mac's deletion records, which are not applied that pull, so a file deleted
here can come back from a peer. `_pull_core` adds it to `corrupt_peers`
(`_CorruptPeer.own_vanished`), which keeps the load-bearing stderr warning and
`corrupt_peer_count`, so `mm autopull` records `degraded` (detail
`N corrupt peer manifest(s)`). `mm status` must not read it as a first push:
`_status_verdict(manifest_arriving=)` opens with the still-arriving verdict
(see [Status verdict](#status-verdict-and-attended-sync-evidence-track-77a)).

**One device inventory per pull** (`devices.inventory_devices`, `DeviceInventory`:
`valid`, `dropped`, `vanished`, `foreign`) feeds the unreadable-record gate, peer
selection, tombstone collection, early returns and the waiting notice, so a
replacement between two reads cannot make them disagree. A file counts as a
device only when it is `devices/<id>.json` holding `device_id == <id>`.
Conflict copies, misnamed files and a body whose id is not its file name are
foreign and do not participate in pull. A key-named unreadable or shape-invalid
entry is `dropped` and refuses the pull. A key-named entry that vanished mid-read
stays in the manifest set so its tombstones still apply. Pull skips that peer's
files and reports the entry as waiting.

**`waiting` outcome.** Per file: `_download_and_apply` maps `StorageNotFound` on a
blob to `waiting` (an `ApplyOutcome` key). Nothing was applied, nothing failed, no
`pullhistory` row is written, and it is never `degraded`. Available files from
the same peer still apply. A peer is fully applied only when it has zero waiting
and zero failed files; manifest conflict-copy cleanup waits for that point
(a kept copy may be the only holder of the manifest the missing blob belongs
to), and a waiting-only device gets no
`device_names` entry. `PullResult.waiting` holds per-peer `WaitingPeer` facts
(files, vanished manifest, vanished device entry) and `total_waiting` counts
files. `waiting_clause` builds `waiting for 2 files from Mac B, Mac C's manifest,
cccccccc's device entry`, appended to the attended success line and placed before
`Run:` on a failed one; `waiting_detail` is the autopull `success` breadcrumb
detail (`mm status` prints it). Attended runs record no waiting count in
`last-attended-runs.json`; instead, pull records each peer's waiting count in
`cursors` (see "Syncthing state and each peer's push (Track 92A)" below).
`mm diag` adds `ignored_storage_files`; its manifest and device
totals count valid keys only.

**Pre-pull Syncthing delivery probe and wait (Track 158A).** Before calling
`inventory_devices` or reading peer manifests, `_pull_core` inspects the fleet folder's live
Syncthing state through the GET-only `syncthing.read_state` API whether mm or
the owner manages Syncthing. The pure predicate
`syncthing.delivery_pending(state)` is true iff `state.state == "ok"`, a
matched folder is not paused, `"no-folder"` is absent, and either
`files_to_fetch > 0` or `folder_state in ("syncing", "sync-preparing")`. The
`cli.py` shells choose `syncthing_delivery`: `"wait"` for an attended terminal
`mm pull` (non-`--dry-run`, non-join), `"probe"` for an attended non-terminal
`mm pull`, `"hook"` for `mm autopull`, and `"off"` for `--dry-run`, `mm init`'s
join pull. Direct `_pull_core` callers default to `"off"`. The initial attended
probe allows 1 s per REST request within a 2 s budget. The hook probe has a
500 ms REST budget and never sleeps or retries. A terminal pull that waits sets
the transient phase `Waiting for Syncthing to deliver N files` (or `... files`
without a count). It uses `_delivery_now` for the deadline and `_delivery_sleep`
to pause for up to 1 s before each retry. Each retry clips its REST budget to
the time remaining under `sync.pull_syncthing_wait_ms` (default 15,000 ms,
range 0–60,000 ms). A retry that times out on a shortened budget keeps the last
pending observation. Otherwise, a non-pending result clears the pending
observation. Setting the wait to zero keeps just the initial probe.
The wait holds the mm lock, so another hook that reaches that lock records
`lock-held` and exits silently. If delivery is still pending after the probe
or bound, pull applies what has arrived and records
`PullResult.syncthing_still_delivering` and `syncthing_pending_files`. These
fields are informational. `waiting`/`WaitingPeer`, `_record_peer_cursors`, the
ledger and `pullhistory` follow the actual peer and file outcomes. Pending
delivery alone keeps the pull successful. `delivering_clause` (`Syncthing is still
delivering N files. Run: mm pull`, or countless form) is appended by
`cli._sync_success` and `_print_pull_summary` so `Pull: no changes.` /
`nothing to apply` never stands alone while delivery is pending.
`cli._sync_failure` includes the pending observation in its error details
and keeps the repair command last. An initial
probe with an unreachable, unauthorized or unconfigured API or `no-folder`
(for example, iCloud Drive) adds no delivery output. `mm autopull` prints
nothing for pending delivery and adds `delivering_detail` to the breadcrumb
on success. `mm status` surfaces live pending delivery in
`_status_verdict(syncthing_pending=)` (after `left_out`, before `peers_overdue`).
The live pending verdict clears once the folder catches up. The last
auto-pull line presents its recorded delivery count as a past observation
without a retry command.

## Syncthing state and each peer's push (Track 92A)

`syncthing.py` is a standard-library-only leaf module (enforced by
`tests/test_module_boundaries.py`). It discovers local Syncthing configuration
(`config_dirs()`: `~/Library/Application Support/Syncthing` on macOS;
`$XDG_CONFIG_HOME/syncthing`, `~/.config/syncthing`,
`$XDG_STATE_HOME/syncthing`, then `~/.local/state/syncthing` on Linux,
skipping unset XDG paths and duplicate directories) and reads
`config.xml`, `https-cert.pem` and `.stignore` after `lstat()` regular-file and
1 MiB size checks (symlinks are rejected). It uses the GUI host and port from
the owner's local configuration; unspecified hosts (`0.0.0.0`, `::`, `[::]`
or empty) rewrite to loopback. Unix sockets and malformed addresses return
`state="address-unsupported"` without opening a socket. `read_state` and
`classify_config` send only `GET` requests directly, ignoring proxy environment
variables, with `X-API-Key` from `config.xml`, refuse HTTP redirects, verify
HTTPS against `https-cert.pem` in the config directory (`cause="tls"` when
missing or mismatched), default to `2 s` per request within a `5 s` REST budget,
and cap each response at 4 MiB. Mutations go only through the gated writer
described under **Default configuration and the gated writer (Track 117A)**
below. The API key stays internal to the REST client. Pending device IDs stay out of the `SyncthingState` repr
and diagnostic output. The mesh diagnostics in `mm status` and `mm diag` can show
seven-character Syncthing ID prefixes.
Missing or unreachable Syncthing is reported (`not-found`, `config-unreadable`,
`address-unsupported`, `unreachable`, `unauthorized`, `error`), never a command
error.

**Default configuration and the gated writer (Track 117A, updated Track 152A).** `classify_config(*, sanitize, timeout=2.0, budget=5.0, deadline=None) -> ConfigCheck` classifies a local Syncthing configuration as `default` exactly when it has no remote device and no folder except Syncthing's stock Default Folder (`id == "default"` at `stock_default_folder_path()`, `~/Sync`), unshared and empty on disk under `_folder_is_empty` (absent, or a real directory containing only `.DS_Store` regular file and `.stfolder` as an empty regular file or a real directory holding only `syncthing-folder-*.txt` regular files; `.stignore`, `.stversions`, subdirectories and symlinks count as content). GUI and option changes are ignored. When the REST API answers completely (`/rest/system/status`, `/rest/config/devices`, `/rest/config/folders`), `classify_config` reads from REST (`source == "rest"`). Folder sharing must be a list of non-empty string device IDs or entries with a non-empty string `deviceID`: a missing, malformed or partially unreadable list produces `unknown`/`bad-response`, never a managed record. Writer removal refuses an unreadable sharing list; existing-folder retries and sharing return `error`/`bad-response` without a write. An explicit empty list remains valid and unshared. When the API is unreachable (`unreachable` or `address-unsupported`) and `config.xml` parses (`_load_config`), it reads offline from `config.xml` (`source == "config"`), inspecting only direct `<device>` and `<folder>` children of `<configuration>` (`_config_shapes`, ignoring `<defaults>`): a single `<device>` is this machine, and with two or more devices this machine is identified from `cert.pem` (`_device_id_from_cert`, Syncthing's SHA-256 + base32 + Luhn-32, validated by `has_valid_device_id_check_digits` and exposed offline via `local_device_id_offline()`) for `reasons` only, never affecting `state`. The four states are `default`, `pre-existing`, `unknown` (reserved for a configuration mm cannot read or parse completely: unreadable or malformed `config.xml`, missing `config.xml` when `cert.pem` or `key.pem` exists per `_identity_files_present`, or a running API that returns an error or unusable body) and `no-config` (no `config.xml` and no identity files). Every device or folder name in `PreExisting` passes through the caller's required `sanitize` callable, and `reasons` never hold device IDs. `ManagedRecord(device_id)` has one field, read by `SyncthingWriter`'s gate and matched against the live `/rest/system/status` `myID` on every operation; only a live REST `default` mints it (`ConfigCheck.managed_record()`), while an offline `default`, `pre-existing`, `unknown` or `no-config` refuses, and Track 118A persists it. When `read_state(..., managed=)` is given a `ManagedRecord` whose `device_id` is canonical and matches step 1's `/rest/system/status` `myID` (Track 148A), it also reads `GET /rest/cluster/pending/devices` within the same `timeout` and `budget` and stores the sorted remote canonical pending IDs, raw names, and count in `SyncthingState.pending_device_ids`, `pending_device_names`, and `pending_device_count` (Tracks 153A, 154A). An absent or mismatched record, or a failure on that sixth GET, leaves the IDs/names empty and the count `None` without changing the other state fields. `SyncthingWriter` (`initflow`, `devicesflow`, and `meshflow`) writes only over REST, within its per-operation budget (`timeout=2.0`, `budget=5.0`) and optional monotonic `deadline: float | None = None` (`min(now + budget, deadline)` in `_begin`), and `_send_json` checks `_WRITE_ROUTES` (`POST /rest/config/folders`, `POST /rest/config/devices`, `PATCH /rest/config/folders/{id}`, `PATCH /rest/config/devices/{id}`, `DELETE /rest/config/folders/default`, `DELETE /rest/config/devices/{id}`) before opening a connection, raising `ValueError` on any other method or route. Each operation checks preconditions and returns `unchanged` on reruns (`create_folder` and `accept_folder_offer` verify `FOLDER_OPTIONS` after `POST`, refuse overlapping paths or mismatched existing folders, and return `unchanged` when already present with matching path, options and peers; `add_device` validates canonical IDs via `is_device_id`, refuses own ID, sets `introducer`/`autoAcceptFolders`/`paused` false, and returns `unchanged` if configured; `share_folder` requires an existing folder linting clean against `FOLDER_OPTIONS` and a configured remote device, copies existing folder-device entries verbatim on `PATCH`, and returns `unchanged` if already shared. When meshflow passes `expected_path`, sharing rechecks the resolved path and writer shape from its own configuration reads; `pending_devices` sends only `GET /rest/cluster/pending/devices` and returns raw `PendingDevice` entries for `devicesflow.approve` to sanitize; `approval_state(folder_id, device_id) -> ApprovalState` is GET-only and gated like the other operations, reading `GET /rest/config/devices` and `GET /rest/config/folders` for Track 119A's `approve` to report `folder` (`"missing"`, `"not-mm"`, or `"ok"`), `configured` (exact `deviceID == device_id` match), `introducer` (`is True` only), `shared` (from `_folder_device_ids`; unreadable list returns `error`/`bad-response`), and `writer_shape` (`addresses == ["dynamic"]`, `autoAcceptFolders is False`, `paused is False`, and `introducedBy` absent or `""`, ignoring `introducer` and `name`); `mesh_snapshot(folder_id) -> MeshSnapshot` is GET-only and gated like `approval_state`, reading `/rest/system/status`, `/rest/config/devices`, `/rest/config/folders`, and `/rest/cluster/pending/devices` in one pass for `meshflow.run` and returning `ConfiguredDevice` entries (with raw `name` hidden from `repr`), `own_name`, `folder_device_ids`, `pending_ids`, `pending_devices`, `folder_path`, and `folder_problems`; `set_device_name(device_id, name)` validates canonical remote `device_id` (refusing own ID and non-string/whitespace `name`), rechecks `GET /rest/config/devices`, returns `unchanged` when equal, and sends `PATCH /rest/config/devices/{id}` with `{"name": name}` only; `remove_device(device_id, *, fleet_folder_id="mind-meld")` validates canonical remote `device_id`, rechecks `GET /rest/config/devices` (`unchanged` if absent; passes `still_retired` the `introducedBy` peer ID only when that peer is still configured with `introducer: True`, otherwise `""`), `GET /rest/system/connections` (`refused`/`device-connected` if connected), and `GET /rest/config/folders` (`refused`/`shared-in-other-folder` if in any non-fleet folder), then sends `DELETE /rest/config/devices/{id}`; `clear_introducer(device_id, expected_path=...)` validates a canonical non-self configured device, rechecks `GET /rest/config/devices`, returns `unchanged` when `introducer` is not `True`, and with the mesh's expected path rechecks live folder bindings and declines peers now shared in another folder. It sends `PATCH /rest/config/devices/{id}` with `{"introducer": False}` (no writer method sets `introducer: True`). Both `meshflow` and interactive `devicesflow.approve` pass `expected_path` to `share_folder`, which rechecks the resolved path and writer shape so a device paused or changed after the snapshot or add is skipped or refused (`device-changed`); `remove_default_folder` deletes `/rest/config/folders/default` only when it is at `~/Sync`, unshared and empty, returning `unchanged` when absent). Only the authenticated init pull opts into join-only adds. The same managed joiner may finish those adds for the existing registrations recorded in its local config during init. Those adds read the validated local `/rest/config` once per candidate to verify the resolved fleet folder, exclude existing or ignored device IDs, and refuse a paused fleet folder. Only these gates are retained from that response. Ordinary adds retain their previous request sequence. A write that times out after sending may have applied, and a rerun reports `unchanged`. `accept_folder_offer` checks the already-configured path, options and required peers before requiring a pending offer, because Syncthing removes accepted offers; an absent folder still requires an offer before creation. Both `read_state` and the writer validate the GUI credential as an HTTP header (`_header_value_ok`) before their first request and return `config-unreadable` for malformed bytes without exposing them in an exception. Writer path expansion or resolution failures (`OSError` or `RuntimeError`) return `error`/`path-unreadable` without exception text. The writer never deletes files on disk or writes `.stignore` or `config.xml`; `key.pem` is never opened; the module prints and logs nothing; and per `docs/SPEC.md` O2.4/O2.6, outside these routes and without a matching `ManagedRecord`, mm never changes Syncthing.

**Folder lint (`FOLDER_OPTIONS`).** After `expanduser().resolve()`, an exact
storage-root folder match wins; otherwise inspection uses the deepest containing
Syncthing folder. A setup with neither reports `no-folder`. `read_state()` checks
that folder's five options from `store-v2` §10
(`type = sendreceive`, `versioning = none`, `maxConflicts != 0`,
`ignorePerms = false`, `order = alphabetic`) and `.stignore` for `(?d)tmp*.tmp`
(plus `paused`). `mm status` prints one `Syncthing: ...` line, a second line
pointing to `mm diag` when folder settings need attention, and, on a managed
machine with positive `pending_device_count` (Tracks 148A, 154A), join-request
and superseded-registration lines via `devices.compose_pending_syncthing_join_items`
(`syncthing.pending_join_message`, `syncthing.PENDING_JOIN_FIX = "mm devices approve"`); an attended
non-preview, non-join `mm pull` emits the same items as `mm: notice:` stderr
lines after releasing `mind-meld.lock`. Status and both attended pull paths
exclude vouched IDs when the fleet records are available, match knocking pending
device names against unpublished registered fleet machines (`Run: mm update`),
and surface superseded old registrations (`Run: mm devices retire <old-id>`).
See the [setup and mesh invariants](init-devices.md) for both notice paths.
`mm diag` prints and emits
in `--json` each option's value and whether it matches.
Needed files do not imply active syncing: status preserves the reported folder
state (or paused), appends the needed count independently, and reports positive
pull errors with `mm diag` as the fixing command. Only idle with known zero
needed files and zero pull errors is rendered as "up to date".
Diagnostics retain `pull_errors` (including unknown/null in JSON) and show
positive counts in plain text.

**Adopted `cursors` table and pull recording.** Migration 3 in `statedb.py` drops
and recreates `cursors(peer TEXT NOT NULL PRIMARY KEY, applied INTEGER, seen
INTEGER, waiting INTEGER NOT NULL DEFAULT 0) WITHOUT ROWID` with `compat = None`
so older binaries keep working. Migration 4 appends nullable TEXT columns
`applied_hash`, `applied_canonical_hash` and `seen_hash`, also without a compat
bump. `statedb.read_cursors(conn)` is read-only and
returns `{}` when `conn is None`, the table is absent, or its columns are still
migration 1's provisional shape or migration 3's timestamp-only shape. On a
write open, migration 4 keeps old timestamps with unknown identities; they
cannot prove applied content until a full pull refreshes them.
`statedb.commit_cursors(conn, rows)` upserts in the caller's transaction,
writing only changed rows. A pull without a valid applied timestamp preserves
the earlier applied time and both applied hashes together; a pull with a valid
applied timestamp replaces all three,
including clearing an absent canonical hash. In `pullflow._pull_core`'s
`finally`, when `not dry_run and
interruption is None and source_filter is None and ledger_exc is None`,
`_record_peer_cursors` writes one row per pulled peer whose manifest decrypted;
`ts_us` is its aware `timestamp` in microseconds, or `None` when invalid.
It writes `applied = ts_us` when that peer had zero
`waiting` and zero `failed` files across its sources (`seen = ts_us, waiting = 0`),
or retains the previous applied evidence when any file waited or failed.
`core._manifest_cursor_hash` identifies canonical JSON of the effective merged
manifest before consumer filters; it is saved as `seen_hash` and, on completion,
`applied_hash`. It excludes only the local, transient Claude `moved_folders`
bookkeeping; decoded file placement remains part of identity. The shared
canonical hash encoder handles accepted surrogateescaped strings without
changing ordinary Unicode hashes. `ManifestFetch.canonical_hash` captures the separately decrypted
canonical copy from that same read, before unioning conflict copies, and is
saved as `applied_canonical_hash` on completion. This second proven identity
keeps status applied after pull removes conflict copies without rewriting the
canonical. Never certify a later reread: it could contain an unprocessed push.
A late older copy can add content while retaining the newest timestamp, so the
timestamp alone is never enough to identify applied or waiting content.
Unplaced project
memory and old-form peer files are filtered before the source loop and never
block `applied`. Cursor write failures emit one `mm: notice:` line on stderr
(`safe_terminal_str`) in every mode, including quiet mode. They count as a
maintenance failure and leave the pull degraded without failing content sync.

**Per-peer status and the 24 h warning.** `statusflow.status` decrypts each peer's
manifest once and shares that map between `_peer_states` and
`_project_name_lines(..., manifests=peer_manifests)`. `_peer_states` classifies
each peer as `applied` (`applied >= manifest_us` and the current effective hash
matches either recorded applied identity), `waiting` (`waiting > 0`, the current
hash matches `seen_hash`, and either timestamp is unknown or
`seen >= manifest_us`), `not-pulled`,
`not-arrived` (device entry has `last_seen`
but manifest is missing), `never-pushed` (no manifest and no `last_seen`),
`unreadable`, `newer-format` or `unknown` (`state.db` unreadable). A peer is
`overdue` when `now - since > 24 h` (`PEER_WAIT_WARN`, strictly `> 24 h`) in
`not-pulled` (`remedy="mm pull"`), `waiting` (`remedy="mm diag"`) or
`not-arrived` (`remedy="mm diag"`). Unplaced and old-form files never make a peer
`not-pulled` or `waiting` after a pull. `_overdue_peers_line` formats
`Waiting more than 24 h for <peer>'s push of YYYY-MM-DD (and K more). Run: <remedy>`,
and `_status_verdict(..., peers_overdue=)` places it immediately before `"In sync
with this device's last push."` in every mode (including `--source`). When a
higher-priority verdict wins, the overdue notice follows that verdict. Both
`mm status` and `mm diag` remain strictly read-only (`statedb.connect(read_only=True)`,
no `state.db` creation; they call only `read_state`, never `SyncthingWriter`, so they send only `GET`).

## Manifest read-path invariant (load-bearing)
Every manifest loaded from bytes/disk MUST go through `manifest.load_manifest(bytes) -> dict`, which composes `deserialize_manifest + normalize_manifest` plus full inner-shape validation. The function guarantees the returned dict has dict-typed `sources` and `tombstones`, each source has a dict `files`, each file value is a dict with a string `sha256`, and each tombstone value is a dict. Non-string file mtimes normalize to `None` only after the file shape is validated. Malformed manifests raise `ManifestError` at the load boundary instead of crashing downstream consumers (`_merge_manifests`, `collect_tombstones`, `generate_tombstones`, the diff loop) with `AttributeError`. `_fetch_remote_manifest` already catches `ManifestError` and falls through to the recovery chain, so a malformed peer manifest degrades to a clean "corrupt" status. Do NOT add a new manifest-load path that bypasses `load_manifest` (sidecar.read uses `deserialize_manifest + structural-check + normalize_manifest` deliberately, to preserve the anti-tampering guard on raw input).

## Pull-time mtime preservation (load-bearing, v0.12.3)
`_apply_write` and `_apply_conflict` (pullflow.py) MUST call `_restore_mtime_best_effort(path, remote_info.get("mtime"))` after a successful `atomic_write_bytes`. Without it, every pulled file lands with `st_mtime = now-of-pull`, and any downstream consumer that orders by mtime (e.g. gstack skill preambles' `ls -t` recency scan over `~/.gstack/projects/*/checkpoints/`) sees freshly-pulled-old files as "newer" than locally-authored newer ones. `_apply_fast_forward` (and the keep-remote interactive branch in `_apply_incoming_file`, which goes through `_apply_fast_forward`) does the same restore. Because the inline prompt can wait indefinitely, keep-remote (through `_apply_fast_forward`) and merge (through `_unchanged_since`) recheck the file against the `before` `lstat` tuple taken with the hash before writing: a changed file keeps both through `_apply_conflict`, and a removed one is a contained failure.

`_apply_merge` and the interactive merge-via-LCS branch leave the merged file's
mtime at the time of the local write. The canonical file holds a locally authored
merge, and restoring the peer's mtime would give mtime-based consumers the age of
one input instead of the age of the merge.

**Future-clamp invariant.** `conflictmtime.py:_restore_mtime_best_effort` caps the applied mtime at `now + _MTIME_RESTORE_MAX_SKEW_SECONDS` (60s). Without the clamp, a peer with a bad clock OR a passphrase-holding attacker minting a manifest dated in 2099 would poison the victim's local mtime into a permanent `local_mtime > remote_mtime` hold (the `older` guard, or the no-base fallback's skip in `pullflow.py:_apply_incoming_file`) — silently locking the victim out of all future legitimate updates to that path. The 60s window absorbs normal NTP drift between Macs without admitting year-2099 abuse.

**Defensive parsing.** `_restore_mtime_best_effort`, the apply mtime gate, and `pullplan._predict_pull_outcome` catch `TypeError | ValueError | OverflowError | OSError`, including comparison of a timezone-less remote timestamp with the timezone-aware local mtime. `mtime_from_manifest` rejects timezone-less strings. `load_manifest` rejects non-dict file values and missing/non-string `sha256` with `ManifestError` before coercing any non-string `mtime` to `None`. A malformed entry degrades to the existing corrupt-peer warning; other peers continue. An existing divergent file with `mtime=None` takes the conflict path. Consumer guards also protect direct callers and local-clock overflow. `_upload_changed_blobs` takes freshly scanned local revisions, never loaded peer metadata.

## Apply exception boundary (Track 53A)

`_download_and_apply` contains exactly `(OSError, MindMeldError)` around `_apply_incoming_file`. An unrecorded apply becomes `failed` and later files, sources, and peers continue. `typer.Abort`, `SystemExit`, `KeyboardInterrupt`, programming errors, and every other exception propagate. Never widen this boundary to `except Exception` (Abort is a RuntimeError subclass).

A per-source `_ApplyReporter` owns outcomes, byte accounting, deferred-bump invalidation, and touched parents. Each file starts with `begin`; every publication site (write, merge, fast-forward, sidecar, inline keep-remote and inline LCS merge) calls `published` immediately after successful `atomic_write_bytes`, before mtime restore, cleanup, or output. Publication and normal return must agree; different words raise `RuntimeError`. Unchanged/skipped/failed and `kept` (a deduplicated conflict) returns are recorded at the boundary if nothing was published. The reporter also owns the pull ledger settlement for each recorded word (conflicts.md, "The pull rule"); a deletion is recorded by `_run_deletions` as `deleted` and is not an apply of an incoming file. No disk reconcile: matching bytes cannot prove this attempt wrote them. Direct helper calls default to diagnostics without a ledger.

Every apply failure uses `_warn_apply_failure`, on stderr in quiet and interactive modes. `_download_and_apply` calls `reporter.begin` before its pre-apply checks and reports a bad blob key, a blob read error, a decrypt failure, a path outside the source root and a content-check mismatch through `_ApplyReporter.failed`; no apply-failure cause prints on stdout or only under `--verbose`. A blob read error passes `remedy=""` because its errno describes the sync folder, not the destination. Interactive progress is constructed with `redirect_stderr=False` so those lines stay on the real stderr while the widget runs. Every dynamic field uses `safety.safe_terminal_str` to enforce one physical line, including device/source/path, operation, preservation text, and exception. Errno comes from the exception or its cause (atomic writes wrap OSError in StorageError). The actual first existing non-directory ancestor is named as a folder/file conflict with the peer. `_print_apply_warning` swallows only output `OSError`. A contained exception after publication preserves the outcome and prints a notice naming the publication and failed follow-up; stale-sidecar cleanup warnings and unreadable-sidecar scan warnings use the same non-raising printer. Directory creation is one component at a time so a later mkdir failure still registers every directory that landed. iCloud/Dropbox/Syncthing manifest conflict-copy cleanup waits until that device had no contained apply failures or waiting files.

`_pull_core` sets `in_flight` before calling the source and clears it after bookkeeping. Aggregate accounting is separate from `_record_source_bookkeeping`; history and sync-log attempts are tracked so recovery never replays already attempted writes. On `BaseException`, partial outcomes are counted once, `_fsync_touched_parents` runs first (its warnings assigned to the enclosing summary), bookkeeping runs under an `(Exception, SystemExit)` guard, and the original exception is re-raised. On an in-flight exception, `_pull_core`, `_attended_pull` and `push` still stop the spinner before the summary or tail; on normal completion `_pull_core` pauses around `_print_pull_summary` and `_sync_outcome` owns final teardown. A summary or progress teardown failure cannot replace an in-flight exception; a summary failure on normal completion still propagates. Deferred inline bumps drain only in the normal try path.

Directory durability includes each published file's parent and the parent of every newly created directory, including the topmost ancestor. The set is shared with recovery so a later failure cannot discard it. `_fsync_touched_parents` collects both `StorageError` and raw `OSError` (including directory-close failures) as warnings so recovery continues through the remaining parents and bookkeeping. Ctrl-C waits for this bounded fsync work.

**Residual windows.** An interrupt between `atomic_write_bytes` returning and `published()` loses that file's row and its parent fsync registration; its bytes are already on disk. Closing that window requires a callback inside the atomic-write primitive and is outside this contract. A second Ctrl-C during recovery can interrupt bookkeeping and replace the first traceback. No rollback is claimed.

Attended pull uses `mm: error: Pull incomplete [result-degraded]:` (followed by `Run: mm diag`) for a positive failed-file count. Interrupt and unexpected-error lines say completed changes remain. The legacy `Pull incomplete:` summary, and interrupted/aborted lines that say completed changes were kept, remain only for a direct caller with no outcome owner. Success output never includes "failed". Autopull retains the byte-identical breadcrumb detail `N file(s) failed` and exit 0; its count line explains retry on the next pull. Attended pull exits 1 for per-file failures after finalization (78A). `mm status` points a degraded failed-file breadcrumb back to `mm pull`.

Tests: `tests/test_pull_helpers.py::TestApplyExceptionBoundary53A`, publication/failure matrix tests in that module, `tests/test_integration.py::TestApplyRecovery53A`, and `tests/test_manifest.py::TestLoadManifestApplyMetadata53A`.


## rel_path traversal defense (load-bearing, v0.11.21, security)
`manifest._validate_rel_path` rejects any `sources[*].files` key (and any tombstone path part) that could escape its source root when concatenated to `base_path`. Rejection criteria: empty string, null bytes, leading `/` or `\` (absolute path — Python's `Path('/base') / '/abs'` returns `Path('/abs')` so the right-hand side wins), Windows drive letters (`C:foo`), or any segment equal to `..` after splitting on either separator. **Do NOT pre-`posixpath.normpath`**: `normpath` collapses `a/..` to `.` and would silently drop the suspicious segment before the check fires.

Threat model: a peer with the storage passphrase can mint an authenticated manifest with arbitrary UTF-8 keys — the GCM authenticator only proves "the bytes came from someone with the passphrase," not "the bytes describe a confined path." Without this guard, `_download_and_apply` (pullflow.py) would build `local_path = base_path / rel_path` and `mkdir(parents=True, exist_ok=True) + atomic_write_bytes(local_path, ...)` decrypted blob bytes anywhere the user can write — `~/.ssh/authorized_keys`, `~/.zshrc`, `/etc/cron.d/*`, etc. — escalating passphrase + storage-write into RCE on every fleet device that pulls.

Defense-in-depth: `_download_and_apply` ALSO checks `local_path.resolve(strict=False).is_relative_to(base_path.resolve(strict=False))` before calling `_apply_incoming_file`. The dual check exists because `manifest.load_manifest` is the canonical load boundary, but legacy on-disk caches and test fixtures could in principle reach the apply path through a different route; the resolve+is_relative_to assertion catches anything that slips past the load-boundary validator.

## Symlink policy at the manifest and apply boundaries (load-bearing, v0.12.17)

Symlinks **below** a source root are local routing, not synced content. Strict publishing scans omit descendant symlinks for Claude, generic, Grok, Muse, and Codex memory. Prior-state filtering suppresses those omissions before deletion proof so a converted link is not tombstoned. The publishing root itself may be a symlink so users can locate an entire source through a link. Do not weaken the rel-path traversal defense to admit child links. An unavailable symlink/privacy probe refuses rather than becoming an intentional omission.

The Grok, Muse, and Codex memory walkers also reject a candidate whose
inode has more than one link. A hard link to `auth.json` or a session transcript
inside an allowlisted `skills/`, Muse memory, or Codex memory path has no symlink
component but would otherwise evade
the scoped-source privacy boundary. Do not replace this conservative refusal
with an inode-path search that can race the filesystem walk.

The omission is tombstone-safe only because `_push_core` filters the recovered prior manifest through `_filter_symlinked_paths` before `generate_tombstones`. That filter removes matching file entries and tombstones using the current local source paths. It applies equally to normal fetches, sidecar recovery, and peer-fallback recovery, and protects existing explicit configurations that have not yet migrated to the default `exclude_patterns`. Never move it into `_fetch_remote_manifest`: `mm gc` must keep seeing raw manifests when retaining referenced blobs.

On pull, `_classify_with_ledger` checks each destination before hashing or settling it, routing symlinked paths to the existing apply skip without queuing a ledger flush. `_download_and_apply` checks again before containment resolution. It returns `skipped` with a breadcrumb when the destination itself is a symlink (including dangling) or any component strictly below the source root is one. This prevents `atomic_write_bytes` from replacing a local link or following it outside the source. `_apply_incoming_file` repeats the leaf check for direct callers. A symlinked source root remains allowed. Skipping is intentional rather than a conflict: a conflict outcome would create a new `.sync-conflict-*` sidecar on every pull beside a link that can never become writable.

Default Codex exclusions additionally cover the known generated skill namespaces (`skills/gstack-*`, `skills/gstack/*`, `skills/log-work/*`, and `skills/retro-fleet/*`) while leaving hand-authored skill trees syncable. v0.12.51 extended that set: `skills/.system/*` (Codex only — its own bundled payload) and `config._GENERATED_HOST_SKILL_GLOBS` (gstack-extend's per-host renders; historically shared with the opencode source, which Track 44A retired). Track 91A adds `plugins/cache/*` and `plugins/.remote-plugin-install-staging/*` (Codex installs and removes plugin version folders there itself; a removal would otherwise read as a deletion and delete the same files on a peer). See "Generated files are not sync data" above for the counts and the reasoning. `manifest.GROK_EXCLUDE_PATTERNS` deliberately did NOT follow; the omission is a measured absence documented at that constant. These globs are migration-safe through the existing exclude consumer-boundary filter; dynamic symlink filtering remains the forward-compatible safety net for new installer layouts and explicit source configurations.

Honest writers (`manifest.walk_*`) build rel keys via `path.relative_to(base)` which by construction NEVER produces `..` segments or absolute paths, so the validator only fires on attacker-crafted manifests; legitimate sync is unaffected. Mirrors `storage/keys.py:_validate_component`'s sibling defense for the sha256 component (sha is hex-bounded, rel_path is free-form, so rel_path is strictly the more reachable surface). Pinned by `tests/test_manifest.py::TestLoadManifestRelPathTraversal` (load-boundary rejection: 11 cases) and `tests/test_pull_helpers.py::TestDownloadAndApplyPathTraversalGuard` (apply-site belt-and-braces: 3 cases). Fuzz strategies in `tests/test_manifest_fuzz.py` were narrowed to the new `valid_rel_path_strategy` for round-trip tests; the wild-input invariant (normalize tolerates garbage) remains covered by `arbitrary_dict_strategy` because `normalize_manifest` itself is unchanged.

## Push dry-run setup contract (Track 56A)

`mm push --dry-run` changes nothing except the local lock file, including the lock parent's creation when needed. `_get_config(read_only=True)` skips the entire transition hook, and push skips its second config load because migration cannot run. Migration emits the existing warning; only when both streams are TTYs does it explain that the preview uses current config and the command without `--dry-run` offers `mm migrate-config` (default yes). No confirm prompt runs. Crypto repair and mm-events bootstrap are planned; fingerprint backfill stays in memory. The update-or-nudge tail (`upgrade.update_or_nudge`, v1.3.0) is gated on `not dry_run` in push's finally block, so a preview never checks, installs or nudges. Previews never scan, warm or capture host usage. `lockfile.py` and `_prove_omitted_paths_absent` retain their existing contracts.

**Missing mm-events root (PC3 reversed by Track 59A).** Missing default event files are deletions, even when the root itself or its `events/` child is gone. Preview completes and reports the deletion a real push would publish, except for the activity row already excluded from preview. A missing default root is omitted from the source list passed to the unchanged deletion proof; it remains an empty source in the local manifest. There is no loss check or automatic restore. Missing custom roots follow the warning-and-skip rule above, in preview and real push. Strict read/access failures still refuse.

Successful previews always print pending setup and “Dry run complete. Nothing was changed except the local lock file.” plus the not-previewed scope (host-usage capture, activity row, GC, upload re-reads). Refusals never print completion and carry the lock-qualified suffix. Exit codes remain 0 completed, 1 stopped, 2 usage error. Tests in `TestPushPreviewNoMutation56A` record filesystem/network/keyring mutation attempts and compare the entire isolated tree with pinned mtimes. Track 62A extends this to the commands and explicit inspection exemptions below.

## Preview and inspection contract (Track 62A)

The [README everyday commands](../../README.md#previews) introduce previews. The [command reference](../../SPEC.md#commands) lists their options.
`push`, `pull`, `gc`, and `recapture` with `--dry-run` may create/flock only the
local mm lock and its parent. `migrate-config --dry-run` and `diff` do not even
take that lock. No config, keyring, history, upgrade cache, crypto repair,
source bootstrap or network mutation attempt is allowed. Read-only Git walks
remain external to the in-process guarantee. All pending version transitions
survive previews/inspections and are recorded by the next mutating caller.

`_get_config(*, read_only: bool)` and `_maybe_prompt_migration(config, *,
read_only: bool)` require an explicit policy. Interactive previews skip the
post-migration reload and never prompt, even on a TTY; their notice names the
current command without assuming push. Pull also skips its entire conflict
discovery/migration sweep, excluded-path history and the update-or-nudge tail
(no check, install or nudge). Real pull
keeps those writes. Success trailers are owned by command wrappers; interrupted
or refused previews never say they completed. Core setup/crypto/fleet/device,
GC and recapture refusals carry the lock-qualified dry-run suffix; config,
passphrase and held-lock errors retain their existing wording.

The test-only `COMMAND_INTENTS62` table classifies every registered command,
recursing through groups, and requires a lock allowance for any callback with
`dry_run` or a `--dry-run` option. Every preview and inspection runs under the
audit window plus whole-tree comparison. Worker threads started during the
window participate; older workers do not. Bytecode writes are disabled,
subprocess launches recorded, and external launches stubbed at their boundary.
Descriptor exemptions match inodes, never descriptor numbers.

Inspection exemptions are exact owned files: status may seed/recover missing,
empty, malformed or corrupt `seen-sources.json` (and create its parent), while
steady state opens O_RDONLY under LOCK_SH. Recovery reopens O_RDWR|O_CREAT
without truncation, acquires LOCK_EX and re-reads before writing, preserving an
interleaved `acknowledge()`. Author-filtered retro-fleet may write
`identity-cache.json` on fresh, stale and missing-cache runs; no-author-filter
has no exemption. Diag's Grok and identity's Git/GitHub subprocess state is
outside mm's in-process guarantee; the devices child has its own audited entry.

## Pull predictions (Track 62A)

`pullplan.py` imports nothing from cli. `_plan_pull` uses it only for dry-run
or fail-mode preflight; predictions never select real downloads. Diff's
single-file annotation uses the same predictor. Each local file is hashed at
most once per source/path. `_PerSourceResult.predictions` supplies per-source
lines, header suppression, totals and parity evidence; fail-mode uses the same
planned outcomes and prints corrupt-peer and unknown-source warnings before
refusing.

After exclusions/tombstones, decision order is descendant symlink → structural
file/directory collision → unreadable → `pullplan.decide` (the same eight rows as
the real pull: absent, matched, skip, fast-forward, `older`, `stale`, the no-base
fallback of mergeable → newer local mtime → conflict, and both-changed; see
conflicts.md). The planner works on a private copy of the ledger overlay
(`Ledger.copy`, so a dry run never touches real state) and settles virtual
outcomes into it, so a later peer sees them. It also predicts `delete` (via
`predict_delete`, with `keep (<reason>)` lines under `--verbose`), `older` and
`kept`, and `totals` names them only when non-zero; `delete` and `kept` are not
fail-mode refusals. `_plan_pull`, `--conflict-mode fail` and `mm diff --from DEVICE`
pass the peer's ledger; the own-manifest diff passes none. `pullplan` stays a leaf:
`_plan_pull` injects the callables that answer whether a sidecar already holds the
remote sha and whether the own manifest lists a path. Virtual state tracks files and
directories along ancestors. Write and fast-forward set the remote digest and
future-clamped mtime; merge sets an UNKNOWN digest; skip/conflict/unchanged leave canonical
state untouched. UNKNOWN never compares equal, so merges are an upper bound.
Fail mode refuses conflicts and possible local failures with exit 3, while
mergeable changes from multiple peers no longer cause false conflicts.

Preview omits blob download/decrypt errors, history, sync logs, manifest
conflict-copy cleanup, old conflict renames, the ledger commit, recovery
folders and the recovery-copy reaper (a dry run never reaps). The missing default mm-events
folder note reports its creation without creating it. Pull prints an
incomplete-preview line only for corrupt manifests; unknown sources remain
warnings. No output or exit-code change applies to autopull. Twin-tree parity
tests cover encrypted two-peer input, exclusions/tombstones, symlinks,
unreadability, file/directory collisions in both orders and conflict retries.


## Status verdict and attended sync evidence (Track 77A)

After existing authentication, status emits one sanitized, unwrapped stdout
line before notices, title or detail. `_status_verdict` is pure over explicit
observations: blocking setup/storage/format/incomplete scan, conflicts, unresolved
same-verb failure/actionable degradation or uncertain history, current capture
prerequisite/reader blockers, own manifest still arriving, first push, pending content,
shared project names owed (`names_ready`), forward-only metadata, a held first switch
(`names_held`), left-out scan roots (`left_out`), live Syncthing delivery
(`syncthing_pending`, Track 158A), overdue peer pushes (`peers_overdue`, Track 92A),
then “In sync with this device's last push.” Missing own
metadata selects the first-push verdict unless a higher-priority action applies;
missing with `ManifestFetch.vanished` (observed, then gone mid-read; Track 87A)
selects “This device's manifest is still arriving from sync. Run: mm status”
instead. Peer push convergence and Syncthing state are reported as described in
"Syncthing state and each peer's push (Track 92A)" above. Every --source verdict names its source; verdict counts come from
`core.content_counts` and the detail rows from `core.iter_content_diffs`, so both
leave out Claude name-only differences. Selection, availability and previous publication must
agree: missing previously published enabled roots, unavailable requested roots,
unknown/disabled filters, zero usable sources and failed conflict inspection
never fall through to healthy. Absent never-used optional sources and deliberate
disables remain normal. Strict source enumeration/hashing detects incomplete
observations; no second host parsing or peer-health scan is added. Frozen
nested entries retain the existing semantics. Scan failure remains visible and
comparison unavailable, never fabricated deletions. Fatal collection restores
streams, reports failure first, retains notices and ends with the fixing command;
authentication stays outside capture. No update, capture, bootstrap or receipt
rewrite is added to inspection; seen-sources remains the sole status exemption.

Attended callback finalization surrounds setup and core. Typed result/error and
local stage facts classify every callback outcome, including no-op, scoped pull,
lock skip and interruption. Only an acquired mm lock is released. Track 78A places the terminal outcome after
capture-finally, maintenance/update, history and run-evidence finalization.
Known accepted content cannot be revoked by later maintenance failure; recovered pull counts are handed off before rethrow; without that receipt,
effects remain unknown. Previews
bypass evidence, preserving their existing local mm-lock/parent exemption.
Pre-callback parsing and SIGKILL are unrecordable.

`attemptlog` owns private local `last-attended-runs.json` beside the distinct
capture receipt, resolved through SIDECAR_DIR at call time. Status and diag are
its readers. Schema version 1 contains at most push and pull, each with aware
UTC completion time, closed outcome/cause, finite nonboolean integer counts
(0..2**53), known content acceptance or null, bounded source/from-device scope,
safe bounded details, omissions, ordering uncertainty and errno name. Generated
JSON <=16 KiB, <=8 details of <=384 chars. No raw exceptions, credentials,
absolute user paths or host logs are retained. Missing custom mm-events paths
normalize to their source label. Unknown/unsafe detail is omitted truthfully.
See [Attended sync-run evidence and status projection](events-retro.md#attended-sync-run-evidence-and-status-projection-track-77a) for causes and counter units.
`attemptlog` also owns private local `last-mesh.json` (`mesh_waits_path`,
`write_mesh_waits`, `read_mesh_waits`), written at the end of `meshflow.run`
from every `push`, `pull`, `autopush` and `autopull` only when
`MeshResult.removals_evaluated` is true (the mesh snapshot succeeded, the fleet
folder is valid, and retirement-record listing succeeded; an unevaluated pass
writes nothing so a stopped run never clears a standing wait). Its only readers
are `mm status` and the `mm diag` state dict (`syncthing.last_mesh`). Wait
lines (`Syncthing device removals wait for ...`) are rendered from
`last-mesh.json` after the attended/auto run block (and omitted from new
attended-run `degradations` and autorun breadcrumb text). A hook with only
removal waits still records a `degraded` breadcrumb. It sets `removal_wait_only`
after a successful record write. When the record is valid,
`attemptlog.project_runs` keeps the wait out of the status verdict while
retaining the recorded outcome. The inspection projection also uses the valid
record to hide earlier wait clauses in hook breadcrumbs
and attended status lines. It keeps any other diagnostics and leaves the
underlying records intact.

Use `locked_json_rmw(retry_intervals=(), on_contention="raise", mode=0o600)`;
check is_locked and write_error. Capture completion once before locking. A delayed
older completion never replaces a newer same-verb completion; conflicting
equal or older timestamp writes retain the newer facts and become ordering
unknown. Delayed writes and clock rollback cannot be distinguished here. Successful independent verb updates preserve both.
Write failure is best-effort, never sync failure; its bounded stderr notice
names verb/known side effects/code, forbids repeating sync solely for history,
and directs mm diag after local access/storage repair. Guard BaseException and
interruptions propagate. No atomic durability/old-byte preservation is claimed
for this truncate/write protocol.

New evidence and autorun inspection use `locked_json_snapshot(blocking=False)`.
Missing is normal absent history, not success; corrupt, empty, malformed,
unreadable, oversized or contended is unknown, with no repair. Reject ordinary
files >16 KiB before parsing; the stat race retains the shared 64 MiB ceiling.
Deep JSON is unknown. Contention permits one read-only status retry then diag;
other damage/ordering/scope uncertainty directs diag without deleting evidence,
blind sync retries or live locks. A later real writer may repair recoverable
records, not necessarily every damaged file.

Project the newest available execution per verb without deleting the underlying
latest auto or attended records. Each kind retains only its latest record per
verb; later writes overwrite it, so overwritten failures are not retained.
Strict valid timestamp ordering and sufficient scope let completed success of
either kind resolve an available earlier same-verb failure. Ties, invalid/naive/future
timestamps cannot clear it. A scoped pull explicitly limits coverage and cannot
prove global recovery. A skip proves neither failure nor recovery; a routine
lock skip may coexist with a healthy complete local comparison only without
known unresolved same-verb failure. Finding zero repositories is advisory,
not lost work. Keep auto hook-age meaning in diag; attended age is not hook
liveness. `last_autorun`, `last_attended_runs`, `sync_run_projection` remain in
both diag formats. Status shows only selected summaries plus current capture
facts; only existing latest_attempt_superseded proof hides a capture row.
No history engine or future capture counters are introduced here; peer-state
assessment is in Track 92A above. Track 78A changes exits/tails only as
described above.

## Codex memory copies (Track 157A)

**Track 161A fold.** When `codex` survives disabled-source filtering,
`config.resolve_sources` derives an internal `codex-memory` entry at the
`codex` path. It uses legacy memory `exclude_patterns` and
`sync.codex_memory_exclude_patterns` on the derived entry. The old block's
path and the old `disabled_sources` name have no effect on selection.
`mm migrate-config` and `mm reconfigure-sources` remove both and save any
memory file exclusions in `sync.codex_memory_exclude_patterns`. The legacy
toggle commands print a one-line notice pointing to `codex` and write
nothing. `mm sources` includes the derived entry's kept files in the
`codex` row, including a receive-only configuration with a missing Codex
home. The wire name and manifest keys stay the same. Consumers gate on the
resolved sources.

This derived `codex-memory` source publishes this machine's Codex memory summaries without ever writing into `~/.codex`, and places peers' copies under `config.CODEX_MEMORY_COPIES_DIR` (`~/.local/share/mind-meld/codex-memory/<peer device id>/`).

- **Hardcoded folder and copy set.** `manifest.codex_memory_dir_name(base)`
  returns `memories_v2` when it is a real directory, else `memories` when that
  is one, else `memories_v2`. `manifest.walk_codex_memory_source` reads only
  `memory_summary.md`, `MEMORY.md`, and direct `.md` children of
  `rollout_summaries/` (`manifest.codex_memory_path_allowed`), accepting only
  singly-linked regular files (`st_nlink == 1`) and skipping symlinks. It never
  enters `.git`, `.codex-baseline`, `extensions/`, or SQLite stores. Config
  validation reserves type `codex-memory` for name `codex-memory` and refuses
  `include_dirs`, `include_files`, and `include_patterns`.
- **Local vs. wire form and the encode guard.** Local push manifests and the
  last-push sidecar keep local keys `<memdir>/<sub>` under `~/.codex`, so
  upload verification, omission proofs, and held-file injection resolve
  `base / rel` unchanged. `core.encode_manifest` applies
  `manifest.codex_memory_to_wire` on a copy in both `wire_names` and old-form
  branches, mapping `<memdir>/<sub>` to `<device id>/<sub>` so published
  manifests never carry the local folder name. A file key outside the local
  form and allowlist, or a tombstone colliding with a mapped file, raises
  `ManifestError`. The push also runs this check on the assembled snapshot
  before it uploads any source blobs. Tombstones
  under any other device's prefix (e.g. from peer-fallback recovery) are
  dropped. `manifest.codex_memory_from_wire` runs at the end of `load_manifest`
  (after `manifest_from_wire`) and maps only this device's own manifest back to
  local form via `manifest.configure_codex_memory` (called by
  `core._configure_codex_memory` in `_init_crypto_session`, `_push_core`, and
  `_pull_core`). Recovery respells a sidecar's paths to the active local folder
  before comparison. Peer manifests stay in wire form.
- **Anchorless deletions.** `manifest.scan_roots` returns `[]` for
  `codex-memory` so `publish_anchors` / `observe_anchors` never write
  `.mind-meld-anchor` into Codex's git-tracked memory folder. In
  `core.compute_mint_guard`, a `codex-memory` source with empty `scan_roots`
  mints absent paths as if their root were unchanged while retaining every
  other guard (`still_present`, `prior_accepted`, readable ledger,
  `newest_stamp`, and held-digest resolution). If an already-published memory
  folder disappears under the same published source root, the omission proof
  refuses the push. An empty real memory folder still proves that individual
  files are absent. When the prior and scanned Codex source paths differ,
  `core._prove_omitted_paths_absent` adds the omitted prior memory paths to
  `still_present` for the mint guard. The old root's paths leave the snapshot
  without deletion records, and the prior manifest's path is never opened.
  A push from the new root refreshes the manifest even when the files stay
  identical. A later push can then recognize a deletion at that root.
  If the new root is absent, push can omit an independently published older
  memory root from the prior comparison before checking for missing roots.
  A prior snapshot with both sources at the same root still requires that
  root, including when its symlink disappears or a legacy config retains it
  as a previously published default. The ordinary guard still checks any
  separately published Codex customizations.
- **One-writer confinement of files and deletion records.** On pull (when
  building `filtered_cache`, before downloads, `all_tombstones`, and
  `deletion_manifests`) and in peer-fallback collection
  (`core._collect_peer_tombstones`), `manifest.confine_codex_memory(m, did)`
  keyed by storage-key `did` drops any `codex-memory` file or `codex-memory:`
  tombstone whose path is not `<did>/<allowed>`. Refused paths are not `failed`
  outcomes (so they do not block legitimate deletions); attended pulls and
  autopull print one sanitized `mm: warning:` line per offending peer naming
  the count and `upgrade mm on that machine`.
- **Pull root (mode 0700) and conflict discovery.** A selected `codex-memory`
  source joins `pull_sources` even when `~/.codex` is absent, with
  `local_sources_map["codex-memory"]["path"]` pointing at
  `CODEX_MEMORY_COPIES_DIR`. Before applying files,
  `pullflow._ensure_codex_memory_copies_dir` creates `~/.local/share/mind-meld`
  and `codex-memory` at mode `0700`. Apply, deletion, retirement and conflict
  discovery refuse linked directories below the home directory. An absent or
  refused copies root does not pause deletion propagation in other sources.
  An unusable root fails this source's incoming files with a warning. A publisher's
  ID must match any existing directory's name exactly, including on a case-insensitive
  volume. No source walks
  `codex-memory/` on push (`mm-events` lists only `events/`).
  `resolveflow._synced_scan_dirs` returns the copies root (never `~/.codex`) so
  `mm conflicts` and `mm resolve` find conflict sidecars created if a copy is
  edited locally. The chosen version settles the ledger relative to the same
  copies root. A clean copy fast-forwards to its publisher's successor even
  when the publisher's timestamp is older. Two edits use the conflict flow
  without automatic `MEMORY.md` line union.
- **Retirement removal.** On real pulls when `codex-memory` is selected (and
  `source_filter` is `None` or `"codex-memory"`),
  `pullflow._remove_retired_codex_memory_copies` reads authenticated
  `retired/*.enc` records (`devices.read_retirement_records`), validates each
  retired ID via `storage.keys._validate_component`, skips IDs still registered
  or waiting on a registration, and moves regular files under
  `<copies root>/<id>/` into the 30-day recovery folder without following
  symlinks, flushes recovery directories before any move, removes emptied directories,
  and reports one pull-summary clause
  (`retired_copies_clause` / `retired_copies_detail`). Unreadable or vanished
  records remove nothing, and previews write nothing.
- **Disable deletes nothing.** Disabling `codex` on one machine drops
  both `codex` and derived `codex-memory` prior entries through
  `_filter_unselected_sources` (and strips both from peer manifests in
  `_filter_disabled_sources` while preserving tombstones) without minting
  deletion records, so peers keep existing copies.

Tests: `tests/test_codex_memory_source.py`.

## Memory index refresh (Track 159A)

Each machine where `[memory_index] enabled = true` is set in local `config.toml`
maintains one local qmd index over enabled providers' memory folders and
per-machine Codex memory copies. The index is derived and never synced; the
markdown files remain the source of truth.

- **Collection boundary.** `memoryindex.py` adds or removes only
  `mm-`-prefixed collections (`mm-claude`, `mm-grok`, `mm-muse`,
  `mm-codex-<slug>`) through qmd's own CLI (argv-only, never a shell) and never
  reads or edits qmd's files directly. Routine operations that open an index
  select Mind Meld's dedicated index (`--index mind-meld`), even when a sync
  starts inside a project with its own qmd index, so default and project
  indexes are never updated, embedded, or touched on fresh installs or routine
  runs. Only the one-time migration cleanup touches the default `index`: when
  a valid `memory-index.json` record has `"index": "index"` (including a
  legacy v1 record that omits `"index"`), the next successful
  `mm memory-index on` or enabled refresh creates/updates the desired
  collections in `--index mind-meld` and then removes only legacy `mm-`
  collections from `--index index` (never running `update` or `embed` there).
  Cleanup failure preserves the `"index"` marker and the reconciled
  `mind-meld` collections list in the record. The next `mm memory-index on`
  or enabled refresh retries the remaining legacy `mm-` collections.
  Embedding waits until the full refresh succeeds.
  Own Codex uses `manifest.codex_memory_dir_name`
  with the brace mask `{MEMORY.md,memory_summary.md,rollout_summaries/*.md}`;
  peer Codex collections are driven by real subdirectories on disk under
  `CODEX_MEMORY_COPIES_DIR`, named from the plaintext device registry with
  device-id fallback and deterministic collision suffixes.
- **Pointer line and enablement output.** `memoryindex.POINTER_LINE` carries
  the canonical `--index mind-meld` search/get pointer line consumed by
  `initflow` (keeping symlinked instruction files print-only). Successful
  `mm memory-index on` emits the shared O8 `Memory-Index:` outcome line linking
  to `memoryindex.AGENT_SETUP_URL` (`#agent-setup` in `README.md`) followed by
  `Run: mm memory-index off`, without editing instruction files or printing
  MCP commands from `src/`.
- **Post-lock sync tails.** Attended `mm push` and `mm pull` call
  `cli._sync_memory_index(config)` (module-qualified `memoryindex.refresh`)
  after `core._release_sync_lock()`, only on a completed non-preview sync, and
  print nothing on success or failure. With `embeddings = true`, a successful
  `qmd --index mind-meld update` and any required legacy cleanup are followed
  by a detached `qmd --index mind-meld embed` with all streams set to `DEVNULL`.
  `mm autopush` and `mm autopull` spawn `memoryindex.start_detached_refresh`
  (`sys.executable -P -m mind_meld.memoryindex`, all streams `DEVNULL`,
  `start_new_session=True`) after `_auto_command_scope` exits and releases the
  lock, never wait, and print nothing. The child starts outside the caller's
  project directory. Beside it, a deadline-stopped `mm autopush` spawns
  `capturecatchup.start_detached_catchup(trigger_phases)`
  (`sys.executable -P -m mind_meld.capturecatchup`, all streams `DEVNULL`,
  detached session) after `_auto_command_scope` releases `mind-meld.lock`.
  Catch-up uses the hook's working directory so relative source paths keep
  their meaning. The hook sets
  `capture_deadline_only = True` on its `push` breadcrumb only when every
  recorded degradation is a pure capture deadline notice; see
  `docs/invariants/events-retro.md` ("Background capture catch-up (Track 165C)").
- **Failure isolation and single-flight state.** A missing qmd, old version
  (< 2.8.3), or failed/timed-out refresh never changes a sync's outcome or exit
  code. `refresh` holds a single-flight `lockedjson.locked_json_rmw` flock on
  `memory-index.json` bounded by one 30-second deadline (contended runs skip
  silently without writing) and persists a closed-vocabulary record
  (`version`, `index`, `result`, `at`, `qmd_version`, `collections`, where
  `index` is `"mind-meld"` or `"index"` and an absent `index` on a legacy v1
  record validates as `"index"`).
  The on/off commands take the same flock. Off waits up to the refresh budget
  for an active refresh to finish. A busy lock at the deadline produces a
  retry message. Successful off removes the dedicated index's `mm-`
  collections and clears the refresh record. If cleanup is still pending,
  clearing that record also loses the marker used to resume it.
  Refresh rechecks the saved toggle under that lock so a completed off command
  also stops refreshes launched with older sync config.
- **Write-free previews and inspection.** Previews (`--dry-run`) never refresh,
  `mm status` never runs qmd (reads `memory-index.json` via non-blocking
  `locked_json_snapshot` only when enabled), and `mm diag` probes qmd only when
  enabled. The bare command and enabled diag verify recorded collection names
  with `qmd --index mind-meld collection show` and `INDEX_PATH=:memory:`.
  The standalone `qmd --version` probe opens no index. The list command
  initializes the qmd index, so it runs only on refresh and cleanup. Config toggles use
  `config.patch_config_on_disk` and state writes use `lockedjson`. Both have
  the pytest write guard. Detached refresh and embed send output to `DEVNULL`.

Tests: `tests/test_memory_index.py`.

## Antigravity conversation documents (Track 174A)

When `agy` survives disabled-source filtering, `config.resolve_sources` derives an internal
`agy-brain` entry (`type: "agy-brain"`) at the fixed root `config.DEFAULT_AGY_BRAIN_DIR`
(`~/.gemini/antigravity-cli/brain`). Direct `[[sync.sources]]` entries named `agy-brain` or of
type `agy-brain` are rejected by `config._validate_sources`.

- **One-level walker (`manifest.walk_agy_brain_source`).** Lists `brain/` once and each real
  (non-symlink) conversation directory once, collecting only regular files directly inside each
  conversation folder. Never descends into `.system_generated/`, `scratch/`, `.user_uploaded/` or
  any other conversation subfolder (and never calls `_collect_regular_files_scandir`). Files
  directly in `brain/` (including `.mind-meld-anchor`) are silently skipped; symlinks are skipped
  and reported; nested git checkouts are skipped and reported (`NESTED_REPO_SKIP_REASON`). No
  extension filter is added, though the global `EXCLUDED` list (`.env`, `.env.*`, `*.log`, `*.tmp`,
  `*.pyc`, `.DS_Store`, `.mind-meld-log.md`, conflict copies, markers and anchors) still applies as
  in every other source. Hard links keep generic dedup semantics.
- **Scan root and anchor.** `manifest.scan_roots` returns `[""]` for `agy-brain`, placing
  `.mind-meld-anchor` directly in `brain/`, and `manifest.scan_root_for` returns `""` only when
  `manifest.agy_brain_path_allowed(rel)` holds (exact two-segment `<folder>/<file>` path). Removing
  a conversation folder or one of its documents therefore mints deletion records (each kept as a
  30-day recovery copy on peers). Removing and recreating `brain/` mints no deletion records.
  Before publishing a snapshot that omits documents after a root reset, push checks whether
  an active peer deletion already covers each omitted version. Every remaining version needs
  a readable peer blob with matching bytes and a path eligible for pull. If verification
  fails, push keeps its accepted manifest. When that snapshot is available for recovery, the
  refusal names `mm pull --from <device-id> --source agy-brain`.
- **Consumer confinement and disabled translation.** `core._filter_excluded_paths` (including its
  empty-map fast path) drops any `agy-brain` file or `agy-brain:` tombstone failing
  `manifest.agy_brain_path_allowed`. `core._filter_disabled_sources` ignores a stale `agy-brain`
  entry and strips `agy-brain` whenever `agy` is disabled, preserving tombstones so disabling `agy`
  deletes nothing on peers.
- **Toggles, availability, pull and refusals.** `mm enable-source agy-brain` and
  `mm disable-source agy-brain` leave config untouched and point to `agy`. `mm sources` shows
  `agy-brain` as its own row with its own path, enabled exactly when `agy` is. An initially missing
  `brain/` is a selected, unavailable source. Push quietly skips a root that has never
  published locally, and pull waits for an existing root. Pull creates a missing
  conversation folder inside an existing `brain/`. If
  the root disappears after selection, the in-flight apply fails and the root stays absent.
  Refusals for a vanished or unreadable `brain/` route their fix command through
  `config.source_toggle_name`, naming `mm disable-source agy`.
- **Depth-0 conflict discovery.** `resolveflow._synced_scan_dirs` returns only real child
  directories of `brain/`, `resolveflow._find_conflict_files` uses depth-0 `scan_dir.glob(...)`
  (never `rglob`) for `agy-brain`. `resolveflow._promote_target_will_sync` checks
  `manifest.agy_brain_path_allowed(rel)`, the global exclusions, and the nested-checkout policy.

Tests: `tests/test_manifest.py::TestAgyBrainWalker174A`, `tests/test_config.py::TestAgyBrainDerivationAndBoundaries174A`, `tests/test_conflict_copy.py::TestAgyBrainConflictDiscovery174A`, `tests/test_integration.py::TestAgyBrainSync174A`.
