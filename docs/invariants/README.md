# Module map and invariant routing

Module paths below are relative to `src/mind_meld/` (a bare `aggregator.py` is
`skills/retro_fleet/aggregator.py`); invariant docs, tests, fixtures and other
repository files are relative to the repository root. Before editing code, find its file or
function here and read every invariant doc named by the matching rows.

## Source Layout

One line per module, with what lives there. Grep this table for a filename
before grepping the code. (It used to be a `{a,b,c}.py` brace-expansion
one-liner, which does not match a search for `resolveflow.py`.)

| Module | Owns |
|---|---|
| `cli.py` | Every `@app.command()` shell, `_push_core`, (64A) attended host-usage capture inside the push lock (`_capture_attended_usage`) and its publication reporting, the `init` shell, and the `autopull`/`autopush` shells |
| `core.py` | (83A/86A) Shared setup, crypto-session and manifest helpers, source filtering and comparison, config migration, autorun breadcrumb normalization, shared sync-output state and the complete `_SyncProgress` family (incl. (130A) `_console_is_terminal` and `_installer_progress`, (169A) `_sync_progress_scan_callback`); (88A) the per-source prompt helpers shared by init and `reconfigure-sources`; (90A) the project-name decisions (`project_form_state`, `encode_manifest`, `reconcile_recovered_prior`, `content_counts`, `project_name_report`); (91A) the push-side mint guard and anchors (`MintGuard`, `compute_mint_guard`, `stamp_left_out`, `observe_anchors`, `publish_anchors`), the `from` ancestry stamp (`stamp_ancestry`) and the pull-ledger load/flush/commit helpers (`load_ledger`, `flush_ledger_files`, `commit_ledger`, `record_published`, `ledger_cause`); (92A) stable manifest cursor identities (`_manifest_cursor_hash`) and same-read canonical identity (`ManifestFetch.canonical_hash`); (119A) the Syncthing guide heading, start command and device-ID normalization/validation helpers (`SYNCTHING_GUIDE_HEADING`, `_syncthing_start_command`, `_has_valid_device_id_check_digits`, `_normalize_device_id`, `_device_id_problem`) shared by `initflow` and `devicesflow`; (129B/140A) the shared output-style I/O helpers (`_print_outcome`, `_stderr_lines`, `_warning`, `_notice`, `_print_error`, `_error`); (157A) `_configure_codex_memory` |
| `pullflow.py` | (86A) `_pull_core`, per-file download/apply and inline conflict helpers, `PullResult`, pull planning orchestration and summary rendering; (91A) the ledger-driven apply (`_classify_with_ledger`, `_ledger_verdict`, `_apply_fast_forward`), propagated deletions (`_deletion_candidates`, `_run_deletions`, `_make_copy_dirs`, `_move_into_copy`, `_copy_then_unlink`, `_remove_owned_copy`) and their output clauses (`deleted_clause`, `ledger_notice`); (92A) per-peer cursor recording (`_record_peer_cursors`); (153A/154A) pending-join notice emission and fallback filtering (`notice_pending_syncthing_join`), with notice composition in `devices.py`; (157A) Codex memory copies root setup, retired-peer copy removal, and summary clauses (`_ensure_codex_memory_copies_dir`, `_remove_retired_codex_memory_copies`, `retired_copies_clause`, `retired_copies_detail`); (164A) per-peer applied counts and outcome-lead formatting (`AppliedPeer`, `applied_clause`); the command shells stay in `cli.py` |
| `initflow.py` | (88A) `mm init`'s body (`init`) and its init-only helpers: (89A) the folder classifier, `--new-fleet` bootstrap (`_bootstrap_new_fleet`, the only writer of the key header) and `.stignore` writer, the join's passphrase verify, the no-header stop and re-init guard, passphrase prompts, `_register_and_save`, source prompts; (118A) the Syncthing configuration check (`_check_syncthing`, `_SyncthingSetup`), managed `--new-fleet` folder setup (`_managed_new_fleet_folder`, `_is_inside_stock_default_folder`), and managed join (`_managed_join`, `_read_fleet_device_id`, `_save_syncthing_record_or_stop`, `_require_syncthing`, `_read_syncthing_state_or_stop`); (127A) the bounded post-accept key-header wait (`HEADER_WAIT_SECONDS`, `HEADER_POLL_SECONDS`, `_pause`, `_fetch_header_or_stop`, `_wait_for_header`); (151A) the start-or-join prompt, saved-join resume and approval wait (`APPROVAL_WAIT_SECONDS`, `APPROVAL_POLL_SECONDS`, `_load_join_record_or_stop`, `_save_join_record_or_stop`, `_forget_join_record`, `_ask_start_or_join`, `_sources_from_names`, `_managed_folder_ready`, `_require_shareable_folder`, `_stop_waiting`); (152A) best-effort encrypted Syncthing record publication (`_publish_syncthing_record_best_effort`); (153A) the default device-name resolver (`_default_device_name`); the command shell and the join's pull (`_attended_pull`) stay in `cli.py` |
| `sourceflow.py` | (90B) The bodies of `mm sources`, `mm enable-source`, `mm disable-source` and `mm reconfigure-sources` (`sources`, `enable_source`, `disable_source`, `reconfigure_sources`) and the helpers only they call (`_known_source_names`, `_validate_source_name`, `_record_seen`); the command shells and `--help` text stay in `cli.py` |
| `devicesflow.py` | (119A/154A) The bodies of `mm devices`, `mm devices approve` and `mm devices retire` (`devices`, `approve`, `retire`) and the approval stop helpers (`_stop_bad_device_id`, `_stop_not_managed`, `_stop_unchanged`, `_stop_partial`); the `@devices_app` group callback and subcommand shells and `--help` text stay in `cli.py` |
| `meshflow.py` | (152A/153A/154A/170A) Best-effort Syncthing record publication and encrypted-record mesh pairing, stale introducer-flag clearing, retirement-removal, and device-name correction pass (`MeshResult`, `MeshResult.cleared`, `MeshResult.unpublished_names`, `MeshResult.vouched_ids`, `run`, `format_share_summary`, `format_outcome_clauses`, `compose_hook_breadcrumb`, `ATTENDED_REQUEST_TIMEOUT_S`, `ATTENDED_PASS_BUDGET_S`, `HOOK_REQUEST_TIMEOUT_S`, `HOOK_PASS_BUDGET_S`) invoked inside the sync lock by `cli.push`, `cli._attended_pull`, `cli.autopush` and `cli.autopull`; never imports `cli`, `devicesflow` or `initflow` |
| `memoryindex.py` | (159A) Local qmd memory index collection reconciliation (`Collection`, `desired_collections`, `_reconcile`), single-flight refresh and closed-vocabulary state (`RefreshResult`, `RemoveResult`, `refresh`, `remove_mm_collections`, `state_path`, `read_state`, `problem_text`, `diag_state`), detached entry (`start_detached_refresh`, `_detached_main`), and the `mm memory-index` body (`memory_index`); shell in `cli.py`; never imports `cli` |
| `capturecatchup.py` | (165C) Single-flight detached background capture catch-up (`CATCHUP_LOCK_PATH`, `CATCHUP_STATE_PATH`, `is_catchup_running`, `start_detached_catchup`, `read_catchup_state`, `record_catchup_state`, `catchup_observation`, `covers_deadline_backlog`, `diag_catchup_state`, `run_catchup`, `_detached_main`); never imports `cli`, `core`, or any `*flow` module |
| `diffflow.py` | (133A) `mm diff`'s body (`diff_cmd`); the `@app.command(name="diff")` shell and `--help` text stay in `cli.py` |
| `gcflow.py` | (133A) `mm gc`'s body (`gc`), own-device orphan blob collector (`_do_gc`) and its result type (`GcBlobResult`, read by `gc` and `cli.push`); the `@app.command()` shell and `--help` text stay in `cli.py` |
| `recaptureflow.py` | (133A) `mm recapture`'s body (`recapture`) and its window/commit/held-file/host-notice helpers (`RECAPTURE_NOT_PREVIEWED`, `RECAPTURE_EXIT_PARTIAL`, `_held_blocks_recapture`, `_notice_recapture_host_usage`, `_parse_recapture_window`, `_recapture_commit_stats`, `_oldest_commit_date`); the `@app.command()` shell and `--help` text stay in `cli.py` |
| `outputstyle.py` | (133A) Leaf: pure shared output-style line constructors (`_error_line`, `_fix_line`, `_warning_line`, `_notice_line`, `_outcome_line`, `_fix_for`); standard library only |
| `statusflow.py` | (83A) Status and diagnostic collection/rendering, host-usage and publication inspection, and autorun breadcrumb read/presentation helpers; (92A) Syncthing status and diag helpers (`_managed_syncthing_record`, `_syncthing_status_lines`, `_syncthing_diag`, `_print_syncthing_diag`) and per-peer push state (`PeerState`, `_peer_states`, `_overdue_peers_line`, `_format_peer_state`); (153A) `status` pending-join filtering through `devices.read_fleet_records` and `syncthing.unvouched_pending_ids`; command shells stay in `cli.py` |
| `pullplan.py` | (62A) Read-only virtual local state, pull predictions across peers, symlink/collision/mtime decisions and preview totals; never selects real downloads; (91A) the pull rule itself (`decide`, used by apply and planner alike) and the pure in-memory ledger overlay (`Ledger`, `parse_from`) |
| `manifest.py` | Manifest build/load/diff, rel-path validation, conflict-filename predicates, `_canonical_for_conflict`, tombstones, nested-checkout detection and skip prefixes; (90A) the project-name codec at the manifest byte boundary (`manifest_to_wire`, `manifest_from_wire`) and the moved-folder tombstone skip; (91A) scan roots and the `.mind-meld-anchor` token file (`scan_roots`, `scan_root_for`, `write_anchor`, `read_anchor`) and the hashed, `skip_mint`-aware `generate_tombstones`; (111A) the Grok `memory-v2/` allowlist (`GROK_MEMORY_ROOT`, `grok_memory_path_allowed`, `grok_path_allowed`, `grok_memory_scan_dirs`); (157A) Codex memory walker, wire codec and confinement (`CODEX_MEMORY_SOURCE_NAME`, `CODEX_MEMORY_DIRS`, `codex_memory_dir_name`, `codex_memory_path_allowed`, `walk_codex_memory_source`, `configure_codex_memory`, `codex_memory_to_wire`, `codex_memory_from_wire`, `confine_codex_memory`); (174A) Antigravity conversation-document one-level walker and path predicate (`AGY_BRAIN_SOURCE_NAME`, `agy_brain_path_allowed`, `walk_agy_brain_source`) |
| `projectid.py` | (90A) Leaf: Claude project identity from the canonical git remote, the home-relative form, the bounded project index, the process-wide codec context, wire-name helpers and `unplaceable_reason`; the git-remote helpers moved here from `events.py` |
| `crypto.py` | AES-256-GCM envelope, argon2 KDF, keyring, (73A) the prompt-free hook keyring read and the `mm diag` keyring probe, crypto-init bootstrap; (90A) the manifest format API (`MANIFEST_FORMAT_VERSION` 0x03, `encrypt_manifest`, `decrypt_manifest`, `newer_manifest_version`) |
| `config.py` | `config.toml` load/validate/save, `DEFAULT_SOURCES`, `OPT_IN_SOURCE_NAMES`, (157A) `CODEX_MEMORY_COPIES_DIR`, (174A) `DEFAULT_AGY_BRAIN_DIR`, `source_toggle_name`, exclude patterns, (64A) the five-state `usage_capture_readiness` verdict and its shared `usage_capture_remedy` text; (118A) the local Syncthing management record (`SYNCTHING_FOLDER_ID`, `SYNCTHING_FOLDER_LABEL`, `syncthing_record_path`, `save_syncthing_record`, `load_syncthing_record`); (151A) the saved join-answers record (`JoinRecord`, `join_record_path`, `save_join_record`, `load_join_record`, `delete_join_record`) |
| `devices.py` | Device registry, short-id generation and lookup; (152A) encrypted Syncthing device-ID record publication and reader (`MAX_SYNCTHING_RECORD_BYTES`, `FleetSyncthingRecords`, `publish_record`, `read_fleet_records`); (154A) encrypted retirement records (`RetirementRecord`, `FleetRetirementRecords`, `write_retirement_record`, `read_retirement_records`, `read_single_syncthing_record`) and unpublished/superseded split and pending-join notice composition (`SupersededRegistration`, `UnpublishedSplit`, `split_unpublished`, `published_record_mm_ids`, `normalize_device_name`, `compose_pending_syncthing_join_message`, `compose_pending_syncthing_join_items`) |
| `events.py` | mm-events log: git-root discovery, git/session walkers, budgets; (61A) shared day scan and publication projection; (64A) size- and origin-guarded `write_push_event` (`EventAppendSkipped`, `GIT_SNAPSHOT_ORIGIN_INIT`) |
| `rootprobes.py` | (102A) Leaf: the host-record probers for git-root discovery (`RootProber`, `PROBERS`, `installed`, `_discovery_home`): units, stamps and readers for the records that name a working directory (Codex rollouts' `session_meta`, Muse sessions, Antigravity summaries, Paseo's project list, mmm items); the generic index and registry hook live in `events.py` (`_probe_host_records`); standard library + `token_usage` only, never a usage reader |
| `token_usage.py` | Session-jsonl walker, token + skill caches, bundled pricing and local pricing-cache overlay, incremental resume, and the shared token/host diagnostic sink (`diagnostic_scope`, `_diagnostic`) |
| `host_usage.py` | Shared host-usage reader kit (types, reducer, fingerprint, standing-reason and timing carry, inclusive counter normalization), plus the Muse (`session.jsonl` `model_completed` events, source-gated) and Antigravity (`~/.gemini/antigravity-cli/conversations/<cid>.db` SQLite conversation steps, source-gated) standalone usage readers, strict host-family classifier, and isolated host-token caches |
| `host_registry.py` | (84A) Host-usage reader registry and dispatch (`HOST_READER_DIAGS`, `HostReaderDiag`, `reader_usage_diag`, `reader_cache_cold`, `warm_host_cache_inline`); resolves reader and diagnostic callables on their owner modules at call time |
| `hosts/grok.py` | (110A) Local Grok Build host-usage reader adapter (`read_grok_usage`, `grok_usage_diag`, the `~/.grok/sessions/*/*/usage.json` walker, per-session entry cache `grok-host-tokens.json`, turn-key dedup); reads only `usage.json`, consent-gated by `config.grok_usage_consented`; record shapes in `tests/fixtures/host_sessions/grok/CONTRACT.md` |
| `hosts/codex.py` | (84A) Local Codex host-usage reader adapter (`read_codex_usage`, `codex_usage_diag`, live `CODEX_SESSIONS_PATH` and archived `CODEX_ARCHIVED_SESSIONS_PATH` rollout walkers, incremental rollout resume, `host-tokens.json` cache entry validation, (101A) name-dated archive settle groups, and (105A) the settled records' memoized totals, slim settled entries and per-pass closure re-check) |
| `gitenv.py` | Repository-local Git environment scrub and stable message locale |
| `identity.py` | Author-email set behind a flock-guarded 7d-TTL cache |
| `merge.py` | Merge dispatch (`.jsonl`, `MEMORY.md`) + `lcs_merge` 3-way merge |
| `upgrade.py` | Release check, nudge, transition hook; (v1.3.0) self-update: install classification (`detect_install`), the two pipx subprocess seams, the one-attempt-per-release gate, `update_or_nudge`; (130A) `SyncUpdateDisplay`, `update_step_label`, `updated_line`; `mm update` progress capture: the private PTY for the in-place upgrade (`_PipxOutputStream`), the best-effort `_ProgressRelay`, the foreground hangup guard and `_final_frames` |
| `updateprogress.py` | Read-only installer-output parser for `mm update` progress: measured download/Git/package counters and fixed phase labels; no timing estimates |
| `pullhistory.py` | Forensic table-backed pull/push/self-upgrade history, legacy import, batching and mm log queries |
| `statedb.py` | Local state.db connections, forward migrations, translated errors and transactions; (91A) the pull-ledger tables (`peer_base`, `seen_version`: `read_peer_bases`, `read_seen`, `ledger_counts`, `commit_ledger`) and the recovery-copy folder (`deleted_copies_dir`); (92A) the adopted `cursors` table (`read_cursors`, `commit_cursors`); standard library + fsutil leaf |
| `syncthing.py` | (92A) Leaf: local Syncthing configuration discovery (`config_dirs`, `_load_config`), read-only GUI REST client (`read_state`, `SyncthingState`, `SyncthingState.pending_device_ids`, `SyncthingState.pending_device_names`, `PENDING_JOIN_FIX`, `short_device_id`, `pending_join_message`, `unvouched_pending_ids`) and folder-option / `.stignore` lint (`FOLDER_OPTIONS`, `option_is_ok`); (117A) the default-configuration check over REST or `config.xml` (`classify_config`, `ConfigCheck`, `PreExisting`) and the writer gated by `ManagedRecord` (`SyncthingWriter`, `_WRITE_ROUTES`); (119A) the GET-only approval state read (`ApprovalState`, `SyncthingWriter.approval_state`); (152A) Luhn-32 check-digit validation (`has_valid_device_id_check_digits`), offline `cert.pem` device-ID derivation (`local_device_id_offline`), the GET-only mesh snapshot (`ConfiguredDevice`, `MeshSnapshot`, `SyncthingWriter.mesh_snapshot`), and `SyncthingWriter(deadline=)`; (153A/154A/170A) own and peer device-name writes (`SyncthingWriter.set_own_device_name`, `SyncthingWriter.set_device_name`), stale introducer-flag clearing (`SyncthingWriter.clear_introducer`) and disconnected device removal (`SyncthingWriter.remove_device`); standard library only |
| `syncdiag.py` | (91A) Local historical pull/anchor observations for passphrase-free diagnostics; bounded `sync-observations.json` through `lockedjson`, never sync authorization |
| `seen_sources.py` | First-seen source tracking for the enable/disable prompts |
| `synclog.py` | Per-project `.mind-meld-log.md` writer |
| `sidecar.py` | Manifest sidecar read/write |
| `attemptlog.py` | (65A) Local attended-capture outcome holder, atomic private record, closed-vocabulary validation, and write-free attempt projection/render states |
| `pushtimings.py` | (165B/165C) Leaf: per-phase push timing model (`PhaseTiming`, `PhaseTimer`, `PUSH_TIMINGS_PATH`, `PUSH_KINDS` including `catchup`, `VALID_PHASE_STATUSES`, `format_verbose_timings`, `record_push_timings`, `read_push_timings`, `diag_timings_state`); stdlib + `config`/`lockedjson`/`safety` only |
| `lockfile.py` | The mm lockfile (`acquire_lock`, `release_lock`, read-only `is_lock_held`, and `adopt_lock` for a detached worker's inherited descriptor) |
| `lockedjson.py` | Single-file flock read/modify/write primitive |
| `fsutil.py` | Atomic write, flock-append (61A opt-in strict outcome; (64A) whole-batch size ceiling, torn-row separator, regular-files-only), `fsync_dir`, (91A) `fsync_file` (plain data flush behind a recorded ledger base), the shared pytest account-state write guard |
| `errors.py` | Exception hierarchy |
| **`consoles.py`** | **(16A)** The two shared Rich `Console` singletons |
| **`conflictmtime.py`** | **(16A/155A)** mtime and `lstat`-identity primitives (`_restore_mtime_best_effort`, `_stat_mtime_btime`, `_bump_canonical_mtime_post_resolve`, `_unchanged_since`) shared by the apply path and the resolver |
| **`skill_link.py`** | **(16A)** retro-fleet skill installer, the mm-owned `SKILL.md` store at `~/.local/share/mind-meld/agent-skills/` (24A), its 24h drift gate and markers, the `mm status` / `mm diag` link diagnosis, the `AGENT_ROWS` registry — add a new agent HERE — (25C) `consented_agent_keys` / `AgentRow.consent_source` / the installer `declined` status, and (28A) the deletion guard — `_marker_exists`, the `removed-by-user` status, and the rule that an ABSENT link is intent, not damage |
| **`events_tail.py`** | **(16A)** The push/init mm-events tail, its walk budgets, (19A) the host-usage capture, (61A) shared host-only capture/warm helper, (31A) reader-scoped failure isolation, (30A) git-only recapture, the attended push scans and bounded init and background host shares, and (165B) equal 1,000 ms concurrent per-provider autopush deadlines and `phase_timer_scope` |
| **`resolveflow.py`** | **(16A)** Conflict discovery, promotion, the interactive `mm resolve` walk and durable per-choice ledger settlement (`_record_resolution`), incl. (157A) scanning `CODEX_MEMORY_COPIES_DIR` via `_synced_scan_dirs` and (174A) depth-0 conflict discovery inside `agy-brain` conversation folders |
| **`retention.py`** | **(16A)** The `mm gc` reapers + crashed-push tmp sweep; (91A) the deleted-file recovery-copy reaper (`_gc_deleted_copies`) |
| `safety.py` | Peer-controlled string sanitization |
| `conflictdiff.py` | Pure leaf renderers for the conflict prompts |
| `storage/local.py` | Local backend |
| `storage/keys.py` | Validated storage-key construction (1.x namespace + (152A) `syncthing/<id>.enc` record keys: `SYNCTHING_PREFIX`, `syncthing_record_key`, `parse_syncthing_record_key` + (154A) `retired/<id>.enc` record keys: `RETIRED_PREFIX`, `retired_record_key`, `parse_retired_record_key`) |
| `skills/retro_fleet/aggregator.py` | Fleet-retro aggregator and its `SKILL.md`; documented invocations use `mm retro-fleet` (`cli.py:retro_fleet_cmd`), and SKILL.md must never fall back to `python -m`. Store, installer and packaging rules: `docs/invariants/events-retro.md` |

**Import direction (Tracks 16A/83A/84A/86A/88A/90B/119A/133A/152A/159A/165C, load-bearing).** `cli` imports `core`,
`statusflow`, `pullflow`, `initflow`, `sourceflow`, `devicesflow`, `meshflow`, `memoryindex`, `capturecatchup`, `diffflow`, `gcflow`, `recaptureflow` and the six Track 16A modules above; none of them imports
`cli`, at module scope *or* function scope (`meshflow` also never imports `devicesflow` or `initflow`; `capturecatchup` never imports `cli`, `core`, or any `*flow` module). `statusflow`, `pullflow`, `initflow`, `sourceflow`, `devicesflow`, `meshflow`, `memoryindex`, `diffflow`, `gcflow` and `recaptureflow` may import
`core`; `core` never imports `statusflow`, `pullflow`, `initflow`, `sourceflow`, `devicesflow`, `meshflow`, `memoryindex`, `capturecatchup`, `diffflow`, `gcflow` or `recaptureflow`. Host reader adapters under `hosts/` (`codex.py`, `grok.py`) import only
stdlib and `host_usage`, `token_usage`, `lockedjson`, `fsutil`, and `errors`,
calling shared `host_usage` helpers module-qualified (`host_usage._expired(...)`);
`host_usage` never imports `hosts/*` or `host_registry`, and `host_registry`
never imports `cli` or `events_tail`. The leaves (`consoles`, `conflictmtime`, `safety`, `conflictdiff`, `fsutil`,
`gitenv`, `outputstyle`, `pullplan`, `attemptlog`, `pushtimings`, `updateprogress`, `statedb`, `projectid`, `rootprobes`, `syncthing`) import nothing from the CLI layer at all. `projectid` imports only `gitenv`, `safety` and the standard library. `rootprobes` imports only `token_usage` and the standard library, and `events` imports no usage reader (`host_usage`, `host_registry`, `hosts/*`). Enforced by
`tests/test_module_boundaries.py` — ruff's F811 cannot see
function-local shadowing, so lint alone will never catch a re-introduced cycle.
`aggregator.py` reaches the CLI as a **subprocess**
(`sys.executable -m mind_meld.cli devices --format json`), never as an import.

Call moved symbols module-qualified (`resolveflow.foo(...)`), not via
from-import. A from-import binds `cli`'s own global, so patching the owner in a
test would not reach it — the dead-alias trap in reverse.

The symbol-to-owner inventories, patch example and add/exempt/move procedure are
in [the boundary gates](../../tests/test_module_boundaries.py) beside
`PULL_CORE_DEFINITIONS`, `PULLFLOW_DEFINITIONS`, `INIT_CORE_DEFINITIONS`, `INITFLOW_DEFINITIONS`, `SOURCEFLOW_DEFINITIONS`, `DEVICESFLOW_DEFINITIONS`, `DIFFFLOW_DEFINITIONS`, `GCFLOW_DEFINITIONS` and `RECAPTUREFLOW_DEFINITIONS`. New shared dependencies
follow AC1 to `core` to a fixed point; shells and tests follow their owner.

## Invariant pointer table

Load-bearing invariants live in `docs/invariants/<topic>.md`. Read the relevant file BEFORE editing the listed code. The tables below are file-path-keyed routing rules — match the file or function you're about to touch and read the named invariant doc(s) first.

| If you're editing… | READ FIRST |
|---|---|
| `crypto.py:derive_key` | `docs/invariants/init-devices.md`; the default time_cost and parallelism derive every existing fleet's master key, so never change them |
| `crypto.py:decrypt` (optional plaintext limit) / `cli.py:_read_published_event_blob` / `events.py:device_event_filename` / `events.py:event_bytes_match` | `docs/invariants/events-retro.md` and `docs/invariants/sync.md` (accepted event revision comparison) |
| `attemptlog.py` / `attemptlog.py:run_details` / `attemptlog.py:_MESH_DETAIL_RE` / `events.py:host_reader_outcomes` / `empty_host_readers` / `host_reader_label` / `EventScan` / `RowRevision` / `cli.py:_usage_publication_verdict` / `cli.py:_publication_remedy` / `cli.py:push` (attempt finally) / `aggregator.py:_AcceptedHostRow.empty_sources` | `docs/invariants/events-retro.md` and `docs/invariants/sync.md` |
| `config.py:UsageCaptureReadiness` / `usage_capture_readiness` / `usage_capture_remedy` / `statusflow.py:_reader_capture_readiness` / `_usage_capture_needs_upgrade` / `_usage_capture_remedy` / `cli.py:_print_usage_push_mode` / `cli.py:_push_result_or_none` / `cli.py:_read_published_usage_baseline` / `cli.py:_changed_own_event_files` / `cli.py:_published_usage_changed` / `PushResult.content_changed` / `PushResult.content_files` / `PushResult.content_accepted` / `PushResult.host_usage_published` / `PushResult.usage_published` / `events.py:GIT_SNAPSHOT_ORIGIN_INIT` / `write_push_event` (batch origin guard) / `events.py:is_device_event_file` / `events.py:host_usage_changed` / `events.py:sessions_usage_changed` / `events.py:git_snapshot_counts_as_usage` / `events.py:iter_jsonl_bytes` / `events.py:read_verified_event_bytes` / `events_tail.py:_capture_event_snapshots` (`origin`) / `_run_events_tail` (`capture_activity`) / `cli.py:_push_core` (`attended`, `host_row_appended`, `capture_activity`, content gate) | `docs/invariants/events-retro.md` and `docs/invariants/sync.md` |
| `pullplan.py` / `pullflow.py:_plan_pull` / `pullflow.py:_fail_mode_refusals` / `pullflow.py:_print_pull_prediction` / preview completion/refusal constants / `diffflow.py:diff_cmd` exclude filtering | `docs/invariants/sync.md` and `docs/invariants/conflicts.md` (the pull rule) |
| `seen_sources.py:read` / `_read_under_lock` / status seed recovery and exemptions | `docs/invariants/sync.md` |
| `cli.py:_capture_attended_usage` / `cli.py:_report_usage_publication` / `statusflow.py:_read_capture_rows` / `_host_publication` / `_print_host_publication` / `recaptureflow.py:_notice_recapture_host_usage` / `events.py:latest_event_rows` / `project_host_publication` / `capture_revision_in_manifest` / `recorded_row_revision` / `events_tail.py:_capture_host_snapshot` / `skills/retro_fleet/aggregator.py:ATTENDED_USAGE_MIN_VERSION` / `_attended_usage_remedy` / `local_host_capture_candidate` / `_host_row_order_key` / `_accept_host_row_at` | `docs/invariants/events-retro.md` and `docs/invariants/sync.md` |
| `fsutil.py:flock_append_jsonl` / `AppendSizeLimit` / `events.py:write_push_event` (strict append, `EventAppendSkipped`, size guard) / `cli.py:_push_core` (inline manifest acceptance) | `docs/invariants/events-retro.md` and `docs/invariants/sync.md` |
| `pullflow.py:_pull_core` / `cli.py:_push_core` / `core.py:_SyncProgress` / `core.py:_start_sync_progress` / `core.py:_sync_progress_count` / `core.py:_sync_progress_scan_callback` / `core.py:_pause_sync_progress` / `_fetch_remote_manifest` / `core.py:_recover_prior_manifest` / `core.py:_filter_excluded_paths` / `_build_include_map` / `_compute_recommended_includes_diff` / `_filter_disabled_sources` / `pullflow.py:_drop_case_collisions_from_manifests` | `docs/invariants/sync.md` |
| `pullflow.py:_download_and_apply` / (rel_path + base_path concatenation site) | `docs/invariants/sync.md` |
| `pullflow.py:_ApplyReporter` / `pullflow.py:_first_existing_ancestor` / `pullflow.py:_pull_one_source` / `pullflow.py:_record_source_bookkeeping` / `pullflow.py:_fsync_touched_parents` / `pullflow.py:_PerSourceResult` / `pullflow.py:_print_pull_summary` / `pullplan._predict_pull_outcome` (publication ledger, recovery, and count wording) | `docs/invariants/sync.md` |
| `pullflow.py:_warn_apply_failure` / `core.py:_print_apply_warning` / `errors.py:PULL_FAILURES_URL` (plain stderr uses `safety.safe_terminal_str` on every dynamic field) | `docs/invariants/sync.md` and `docs/invariants/init-devices.md` |
| `pullflow.py:_ApplyReporter` / (publication-time deferred-bump invalidation) | `docs/invariants/conflicts.md` |
| `cli.py:autopull` / `statusflow.py:status` (failed-file count and breadcrumb detail) | `docs/invariants/sync.md` |
| `cli.py:autopull` / `cli.py:autopush` / `cli.py:_auto_command_setup` / (tail self-update via `upgrade.update_or_nudge`, unattended) | `docs/invariants/auto-upgrade.md` |
| `config.py:load_config` / `_validate` / `_apply_defaults` / `cli.py:autopush` / `cli.py:autopull` / `cli.py:_auto_command_setup` / (`ConfigError` normalization, `no-sources` breadcrumb) | `docs/invariants/sync.md` (Visible failures in automatic commands) |
| `lockedjson.py:locked_json_rmw` / `locked_json_snapshot` | `docs/invariants/sync.md` (Shared JSON locking) |
| `storage/keys.py:manifest_key` / `blob_key` / `data_prefix` / `device_key` / `parse_blob_key` / `is_content_hash` / `SYNCTHING_PREFIX` / `syncthing_record_key` / `parse_syncthing_record_key` / `RETIRED_PREFIX` / `retired_record_key` / `parse_retired_record_key` / `_validate_component` / `_validate_hex_sha` / `storage/local.py:LocalBackend.get_bounded` | `docs/invariants/sync.md` (Validated storage keys) and `docs/invariants/init-devices.md` |
| `manifest.py:walk_generic_source` / `walk_grok_source` / `GROK_SYNCED_SUBDIRS` / `GROK_MEMORY_ROOT` / `grok_memory_path_allowed` / `grok_path_allowed` / `grok_memory_scan_dirs` / `GROK_EXCLUDE_PATTERNS` / `walk_muse_source` / `MUSE_SYNCED_SUBDIRS` / `walk_codex_memory_source` / `CODEX_MEMORY_SOURCE_NAME` / `CODEX_MEMORY_DIRS` / `codex_memory_dir_name` / `codex_memory_path_allowed` / `configure_codex_memory` / `codex_memory_to_wire` / `codex_memory_from_wire` / `confine_codex_memory` (157A) / `walk_agy_brain_source` / `AGY_BRAIN_SOURCE_NAME` / `agy_brain_path_allowed` (174A) / `walk_claude_source` / `build_manifest_v2` / (`on_progress` scan reporting, `nested_roots` out-parameter) / `load_manifest` / `_validate_rel_path` / `collect_tombstones` / `generate_tombstones` / `marker_skip_globs` / `nested_repo_root` / `nested_repo_skip_prefixes` / `nested_repo_roots_for_paths` / `_directory_is_git_repo` / `_collect_regular_files_scandir` / `SourceHolds` / `config.py:DEFAULT_AGY_BRAIN_DIR` / `config.py:source_toggle_name` (174A) / `core.py:_configure_codex_memory` (157A) / `core.py:_prove_omitted_paths_absent` / `_require_published_source_root` / `cli.py:_warn_push_growth` / `core.py:_freeze_nested_checkout_entries` / `manifest.py:recheck_held_files` / `cli.py:_HELD_RECHECK_SETTLE_S` / `cli.py:_inject_held_entries` / `cli.py:_upload_changed_blobs` (held files, Track 75A) / `cli.py:_drop_unfrozen_checkout_files` / `core.py:_incoming_nested_roots` / `statusflow.py:_collect_diag_state` / (diag `sync_scope`) | `docs/invariants/sync.md` |
| `pullflow.py:_ensure_codex_memory_copies_dir` / `pullflow.py:_remove_retired_codex_memory_copies` / `pullflow.py:retired_copies_clause` / `pullflow.py:retired_copies_detail` / `config.py:CODEX_MEMORY_COPIES_DIR` (157A) | `docs/invariants/sync.md` |
| `config.py:codex_memory_copy_dirs_missing` / `pullflow.py:_check_codex_memory_peer_dir` / `resolveflow.py:_conflict_sources` (157A) | `docs/invariants/sync.md` |
| `memoryindex.py` / `cli.py:_sync_memory_index` / `statusflow.py:_print_memory_index_diag` / `statusflow.py:status` (memory-index line) / `statusflow.py:_collect_diag_state` (`memory_index` key) (159A) | `docs/invariants/sync.md` |
| `config.py` exclude_patterns / disabled_sources / `grok_usage_consented` / `grok_customization_dirs_exist` / `seen_sources.py` consumer paths | `docs/invariants/sync.md` |
| `sourceflow.py:sources` / `disable_source` / `enable_source` / `reconfigure_sources` / `_known_source_names` / `_validate_source_name` / `_record_seen` (config patch write errors stop before success and acknowledgment; `has_explicit_sources` key presence) | `docs/invariants/sync.md` |
| `config.py:_GENERATED_HOST_SKILL_GLOBS` / the `DEFAULT_SOURCES` `exclude_patterns` lists (adding or removing a glob) | `docs/invariants/sync.md` (generated-files section) |
| `pullhistory.py` (forensic log) / `statedb.py` / `cli.py:log_cmd` | `docs/invariants/sync.md` and `docs/invariants/auto-upgrade.md` |
| `pullflow.py:_apply_write` / `pullflow.py:_apply_merge` / `pullflow.py:_apply_conflict` / `pullflow.py:_apply_incoming_file` / `pullflow.py:_apply_fast_forward` (mtime restore + future-clamp) | `docs/invariants/sync.md` |
| `conflictmtime.py:_restore_mtime_best_effort` / `_MTIME_RESTORE_MAX_SKEW_SECONDS` (future-clamp) | `docs/invariants/sync.md` |
| `pullflow.py:_apply_conflict` / `pullflow.py:_apply_incoming_file` / `pullflow.py:_apply_fast_forward` / `pullflow.py:_ledger_verdict` / `pullflow.py:_classify_with_ledger` / `pullflow.py:_prompt_conflict_choice` / `pullflow.py:_refuse_unreadable_devices` / `pullflow.py:conflict_filename` / `core.py:_filter_excluded_paths` / `pullplan.py:decide` / `Ledger` / `parse_from` / `PullPlanner` | `docs/invariants/conflicts.md` and `docs/invariants/sync.md` (Fast-forward, propagated deletions and anchors) |
| `retention.py:_gc_old_conflict_files` / `_is_live_conflict` | `docs/invariants/conflicts.md` |
| `pullflow.py:_deletion_candidates` / `_run_deletions` / `_make_copy_dirs` / `_move_into_copy` / `_copy_then_unlink` / `_remove_owned_copy` / `_own_lookup` / `deleted_clause` / `deleted_detail` / `older_clause` / `ledger_notice` / `retention.py:_gc_deleted_copies` / `DELETED_COPY_DAYS` / `statedb.py:deleted_copies_dir` / `commit_ledger` / `read_peer_bases` / `read_seen` / `ledger_counts` / `core.py:MintGuard` / `compute_mint_guard` / `stamp_left_out` / `observe_anchors` / `publish_anchors` / `stamp_ancestry` / `record_published` / `load_ledger` / `flush_ledger_files` / `commit_ledger` / `ledger_cause` / `manifest.py:scan_roots` / `scan_root_for` / `write_anchor` / `read_anchor` / `ANCHOR_NAME` / `fsutil.py:fsync_file` | `docs/invariants/sync.md` (Fast-forward, propagated deletions and anchors) and `docs/invariants/conflicts.md` (the pull rule) |
| `syncdiag.py` / `statusflow.py:_fast_forward_state` / (historical sync observations and root diagnostics) | `docs/invariants/sync.md` |
| `resolveflow.py:_record_resolution` / `core.py:_print_outcome` | `docs/invariants/sync.md` and `docs/invariants/conflicts.md` |
| `resolveflow.py:_resolve_interactive_loop` / `_links_through` / `_find_conflict_files` / `_split_leftover_copies` / `_leftover_entry_key` / `_leftover_copy_warning` / `_synced_scan_dirs` / `_promote_target_path` / `_promote_conflict_file` / `_promote_target_will_sync` | `docs/invariants/conflicts.md` |
| `conflictmtime.py:_bump_canonical_mtime_post_resolve` / `_stat_mtime_btime` / `_unchanged_since` / (both prompt sites share these) | `docs/invariants/conflicts.md` |
| `pullflow.py:_record_inline_bump` / `pullflow.py:_invalidate_inline_bump` / `pullflow.py:_drain_inline_bumps` / `pullflow.py:_CANONICAL_WRITE_OUTCOMES` / `pullflow.py:_pull_core` / `pullflow.py:_pull_one_source` / `pullflow.py:_download_and_apply` / (`pending_inline_bumps` plumbing and outcome-gated invalidation) | `docs/invariants/conflicts.md` |
| `conflictdiff.py` (incl. `format_ts` / `format_age_delta` / `newer_side` / `render_time_line` / `render_verdict` / `merge_has_line_structure`) / `merge.py:lcs_merge` / `merge_jsonl` / `_extract_ts` / `manifest.py:_canonical_for_conflict` / `parse_conflict_device_short` / `parse_conflict_created_at` / `is_v1_conflict_filename` / either prompt site's `merge_available` computation | `docs/invariants/conflicts.md` |
| `initflow.py:_register_and_save` / `initflow.py:_publish_syncthing_record_best_effort` / `cli.py:_ensure_device_registered` / `initflow.py:init` / `initflow.py:APPROVAL_WAIT_SECONDS` / `initflow.py:APPROVAL_POLL_SECONDS` / `initflow.py:HEADER_WAIT_SECONDS` / `initflow.py:HEADER_POLL_SECONDS` / `initflow.py:_pause` / `initflow.py:_default_device_name` / `initflow.py:_fetch_header_or_stop` / `initflow.py:_wait_for_header` / `initflow.py:_SyncthingSetup` / `core.py:SYNCTHING_GUIDE_HEADING` / `core.py:_syncthing_start_command` / `initflow.py:_check_syncthing` / `initflow.py:_save_syncthing_record_or_stop` / `initflow.py:_load_join_record_or_stop` / `initflow.py:_save_join_record_or_stop` / `initflow.py:_forget_join_record` / `initflow.py:_ask_start_or_join` / `initflow.py:_sources_from_names` / `initflow.py:_managed_folder_ready` / `initflow.py:_require_shareable_folder` / `initflow.py:_stop_waiting` / `initflow.py:_require_syncthing` / `initflow.py:_read_syncthing_state_or_stop` / `initflow.py:_is_inside_stock_default_folder` / `initflow.py:_managed_new_fleet_folder` / `core.py:_has_valid_device_id_check_digits` / `core.py:_normalize_device_id` / `core.py:_device_id_problem` / `initflow.py:_read_fleet_device_id` / `initflow.py:_managed_join` / `config.py:SYNCTHING_FOLDER_ID` / `config.py:SYNCTHING_FOLDER_LABEL` / `config.py:syncthing_record_path` / `config.py:save_syncthing_record` / `config.py:load_syncthing_record` / `config.py:JoinRecord` / `config.py:join_record_path` / `config.py:save_join_record` / `config.py:load_join_record` / `config.py:delete_join_record` / `initflow.py:_init_storage_guard` / `initflow.py:_classify_folder` / `initflow.py:_bootstrap_new_fleet` / `initflow.py:_verify_join` / `initflow.py:_write_stignore` / `cli.py:_attended_pull` / `gcflow.py:gc` / `gcflow.py:_do_gc` / (its peer-controlled blob-key prints) | `docs/invariants/init-devices.md` and `docs/invariants/sync.md` (Own-device blob collection) |
| `devicesflow.py:approve` / `devicesflow.py:retire` / `devicesflow.py:_stop_bad_device_id` / `devicesflow.py:_stop_not_managed` / `devicesflow.py:_stop_unchanged` / `devicesflow.py:_stop_partial` / `cli.py:devices_approve` / `cli.py:devices_retire` | `docs/invariants/init-devices.md` and `docs/invariants/sync.md` (the Syncthing writer paragraph) |
| `meshflow.py:MeshResult` / `meshflow.py:MeshResult.cleared` / `meshflow.py:MeshResult.unpublished_names` / `meshflow.py:MeshResult.vouched_ids` / `meshflow.py:run` / `meshflow.py:format_share_summary` / `meshflow.py:format_outcome_clauses` / `meshflow.py:compose_hook_breadcrumb` / `meshflow.py:ATTENDED_REQUEST_TIMEOUT_S` / `meshflow.py:ATTENDED_PASS_BUDGET_S` / `meshflow.py:HOOK_REQUEST_TIMEOUT_S` / `meshflow.py:HOOK_PASS_BUDGET_S` | `docs/invariants/init-devices.md` and `docs/invariants/sync.md` |
| `devices.py` / `devices.py:MAX_SYNCTHING_RECORD_BYTES` / `devices.py:FleetSyncthingRecords` / `devices.py:publish_record` / `devices.py:read_fleet_records` / `devices.py:read_single_syncthing_record` / `devices.py:RetirementRecord` / `devices.py:FleetRetirementRecords` / `devices.py:write_retirement_record` / `devices.py:read_retirement_records` / `devices.py:SupersededRegistration` / `devices.py:UnpublishedSplit` / `devices.py:split_unpublished` / `devices.py:published_record_mm_ids` / `devices.py:normalize_device_name` / `devices.py:compose_pending_syncthing_join_message` / `devices.py:compose_pending_syncthing_join_items` / `storage/local.py:put_exclusive` / `find_conflict_copies` | `docs/invariants/init-devices.md` |
| `storage/local.py:LocalBackend.get` / `list_keys` / `list_foreign_keys` / `is_foreign_name` / `is_conflict_name` / `is_conflict_of` / `errors.py:StorageNotFound` / `storage/keys.py:parse_device_key` / `devices.py:inventory_devices` / `DeviceInventory` / `core.py:ManifestFetch.vanished` / `pullflow.py:WaitingPeer` / `waiting_clause` / `waiting_detail` / `_waiting_peers` / the `waiting` outcome | `docs/invariants/sync.md` (Syncthing-tolerant reads), `docs/invariants/init-devices.md` and `docs/invariants/conflicts.md` |
| `safety.py` or any new print site interpolating peer-controlled strings | `docs/invariants/init-devices.md` |
| `crypto.py:store_passphrase_in_keyring` / `get_passphrase` / `_non_interactive_keyring_read` / `_read_secret_service` / `_secret_service_state` / `errors.py:KeyringUnavailableError` / keyring path | `docs/invariants/init-devices.md` |
| `fsutil.py:refuse_real_state_write_under_pytest` / `PytestRealStateWriteError` / `_pytest_refused_roots` / `_pytest_config_stamp` / `_pytest_config_strings` / `_expand_pytest_root` / `_root_cache_identity` / `_pytest_resolved_roots` / `_pytest_root_anchors` / `_PYTEST_CONFIG_MAX_BYTES` / `atomic_write_bytes` / `flock_append_jsonl` / `lockedjson.py:locked_json_rmw` (test write protection) | [Test write guard](README.md#test-write-guard); keyring protection: `docs/invariants/init-devices.md` |
| `cli.py:_log_unexpected` / `cli.py:_write_migration_breadcrumb` / `pullflow.py:_apply_incoming_file` / `initflow.py:_write_stignore` | [Test write guard](README.md#test-write-guard); `test_log_unexpected_refuses_protected_root`, `test_migration_write_refuses_protected_root`, `test_migration_unlink_refuses_protected_root`, `test_pull_apply_refuses_protected_root`, `test_init_storage_refuses_protected_root`, `test_stignore_write_refuses_protected_root` |
| `storage/local.py:LocalBackend.put` / `LocalBackend.put_exclusive` / `LocalBackend.delete` / `LocalBackend.delete_conflict_copies` | [Test write guard](README.md#test-write-guard); `test_local_put_refuses_protected_root`, `test_local_put_exclusive_refuses_protected_root`, `test_local_delete_refuses_protected_root`, `test_local_delete_conflict_copies_refuses_protected_root` |
| `seen_sources.py:read` / `acknowledge` | [Test write guard](README.md#test-write-guard); `test_seen_read_refuses_protected_root`, `test_seen_acknowledge_refuses_protected_root` |
| `upgrade.py:_pipx_install_lock` / `_write_update_log` / `_spawn_pipx` | [Test write guard](README.md#test-write-guard); `test_pipx_install_lock_refuses_protected_root`, `test_update_log_refuses_protected_root`, `test_spawn_pipx_refuses_protected_root` (pipx guard disabled, as `test_self_update` does) |
| `lockfile.py:acquire_lock` | [Test write guard](README.md#test-write-guard); `test_acquire_lock_refuses_protected_root` |
| `devices.py:_devices_write_lock` | [Test write guard](README.md#test-write-guard); `test_devices_write_lock_refuses_protected_root` |
| `config.py:save_config` / `_bootstrap_mm_events_path` | [Test write guard](README.md#test-write-guard); `test_save_config_refuses_protected_root`, `test_events_bootstrap_refuses_protected_root` |
| `sidecar.py:write` | [Test write guard](README.md#test-write-guard); `test_sidecar_write_refuses_protected_root` |
| `attemptlog.py:write` | [Test write guard](README.md#test-write-guard); `test_attemptlog_write_refuses_protected_root` |
| `crypto.py:apply_crypto_init_repair` / `CryptoInitCandidate` / `crypto_init_repair_counts` / `storage/local.py:_needs_fsync` (crypto-init durability) | `docs/invariants/init-devices.md` |
| `upgrade.py:cached_upgrade_view` / `statusflow.py:status` / `diag` (cached upgrade view; plain-text diag only) / `events_tail.py:_capture_skip_phrase` / `_run_events_tail` / `_run_events_backfill` (capture, tail and init cached upgrade view) | `docs/invariants/auto-upgrade.md` |
| `pullflow.py:_detect_case_insensitive_fs` / `pullflow.py:_detect_pull_case_collisions` | `docs/invariants/sync.md` |
| `core.py:_get_config` / `_init_crypto_session` / `core.py:_maybe_prompt_migration` (`read_only=` / `dry_run=` gates) / `crypto.py:fetch_crypto_init` / `CryptoInitRepairPlan` (pure fetch and bound repair plan) | `docs/invariants/sync.md` and `docs/invariants/init-devices.md` |
| `events_tail.py:_run_events_tail` / `_run_events_backfill` / `_prepare_recapture` / `_decide_token_walk_policy` / `_enabled_claude_paths` / `deadline_stopped_phases` / `Degradations` (`deadline_phases`, `deadline_notices`) / `_commit_recorded_git_rows` | `docs/invariants/events-retro.md` |
| `capturecatchup.py` / `lockfile.py:is_lock_held` / `events.py:GIT_SNAPSHOT_ORIGIN_CATCHUP` / `events.py:discover_git_roots` (`before_read`) / `token_usage.py:warm_token_cache_inline` (`before_read`) / `cli.py:PushResult.capture_deadline_phases` / `cli.py:_write_autorun_breadcrumb` (`capture_deadline_only`, `last_capture_at`) / `cli.py:autopush` (detached catch-up trigger) / `statusflow.py:status` (catch-up observation and suppression) / `statusflow.py:_collect_diag_state` (`capture_catchup` key) (165C) | `docs/invariants/events-retro.md` and `docs/invariants/sync.md` |
| `events_tail.py:_capture_host_usage` / `_default_host_readers` / `_host_skip_phrase` / `_capture_skip_phrase` / `_deadline_read_evidence` / `_evidence_left` / `CAPTURE_PROGRESS_PATH` / `CAPTURE_PROGRESS_MAX_AGE` / `CaptureProgress` / `_read_capture_progress` / `_record_host_progress` / `_record_git_progress` / `_attach_git_pending_left` / `HostReadEvidence` / `host_read_age` / `resolve_host_read_budget` / `resolve_capture_budget` / `resolve_catchup_scan_cap` / `CATCHUP_SCAN_CAP_MS` / `UNCAPPED_SCAN_MS` / `attended_push_host_budget` / `_warm_host_cache_with_notice` / `HostUsageCapture` / `_merge_host_usage_maps` / `_merge_warm_retry_capture` / `HOST_USAGE_READ_BUDGET_*` / `_host_phase_ms` / `WARMABLE_HOST_READERS` / `phase_timer_scope` / `pushtimings.py` (`PhaseTiming`, `PhaseTimer`, `PUSH_TIMINGS_PATH`, `record_push_timings`, `read_push_timings`, `diag_timings_state`, `format_verbose_timings`) / `events.py:make_host_usage_snapshot` / `HostUsageSnapshot` / `MAX_PENDING_LEFT` / `HOST_USAGE_TOKEN_SOURCES` / `config.py:HOST_USAGE_BUDGET_MAX_MS` | `docs/invariants/events-retro.md` (host-usage-snapshot section) |
| `cli.py:PushResult.events_degradations` / the `autopush` breadcrumb outcome / `statusflow.py:_breadcrumb_staleness_suffix` | `docs/invariants/events-retro.md` |
| `events.py:_read_cwd_from_latest_jsonl` / `_iter_mm_push_objs` / `_scan_one_project` cwd-scan site / `walk_git_projects` future-collection blocks / `token_usage.is_cache_cold` / `token_usage.iter_bounded_lines` / `pullhistory._yield_lines` | `docs/invariants/events-retro.md` (tolerant-binary-reads + one-cwd-scan sections) |
| `skill_link.py:SkillTarget` / `SkillInstallResult` / `_ensure_retro_skill_link*` / `_skill_link*_check_due*` / `_resolve_retro_skill_src` / `_marker_dir` / `_marker_exists` / `AGENT_ROWS` / `_descriptor_for` / `_real_guard_paths` / `_refuse_real_home_under_pytest` | `docs/invariants/events-retro.md` |
| `skill_link.py:_skill_store_dir` / `_publish_skill_store` / `_prepare_store_dir` / `_should_publish` / `_store_needs_refresh` / `_store_is_healthy` / `_read_store_meta` / `_reject_payload_symlink` / `_store_publish_lock` / `_legacy_shape` / `_points_at_store` / `_symlink_lives` / `_replace_symlink` | `docs/invariants/events-retro.md` |
| `skill_link.py:diagnose_skill_links` / `_diagnose_one` / `render_skill_status` / `_emit_status_notice` / `BROKEN_SKILL_STATUSES` / `SkillInstallStatus` | `docs/invariants/events-retro.md` |
| `skill_link.py:consented_agent_keys` / `_row_is_consented` / `AgentRow.consent_source` / `_owned_store_exists` | `docs/invariants/events-retro.md` |
| `config.py:_validate_skills` / `_validate_str_list` | `docs/invariants/events-retro.md` |
| `cli.py:install_skills_cmd` / `cli.py:retro_fleet_cmd` (typer shells, including pricing-refresh flag forwarding) | `docs/invariants/events-retro.md` |
| `statusflow.py:status` / `diag` / `_collect_diag_state` (their `skill_link.diagnose_skill_links` consumers) | `docs/invariants/events-retro.md` |
| `cli.py:refresh_identity_cmd` / `devicesflow.py:devices` / `cli.py:devices` (its `--format json` path) | `docs/invariants/events-retro.md` |
| `recaptureflow.py:recapture` / `recaptureflow.py:RECAPTURE_NOT_PREVIEWED` / `recaptureflow.py:RECAPTURE_EXIT_PARTIAL` / `recaptureflow.py:_held_blocks_recapture` / `recaptureflow.py:_parse_recapture_window` / `recaptureflow.py:_recapture_commit_stats` / `recaptureflow.py:_oldest_commit_date` / `cli.py:recapture` / `events_tail.py:_prepare_recapture` / `events.py:resolve_push_cursor` / `capture_advances_cursor` / `make_git_capture` / `count_pending_repositories` / `preview_pending_repositories` | `docs/invariants/events-retro.md` (and `docs/invariants/sync.md` for recapture's history scope, hot-journal recovery and silent nested-checkout notice) |
| `retention.py:EVENTS_RETENTION_DAYS` / `CONFLICT_AGE_DAYS` / `_gc_old_event_files` / `_gc_old_conflict_files` / `_is_live_conflict` / `_gc_token_cache` / `_sweep_local_tmp_files` / `_gc_orphan_retros_dir` | `docs/invariants/events-retro.md` |
| `gitenv.py:scrubbed_git_env` / `GIT_REPO_LOCAL_ENV_VARS` / `events.py:_walk_one_repo` / `projectid.py:_origin_remote_url` / `projectid.py:_git_origin` / `identity.py:_gather_global_email` / `_gather_per_repo_emails` / `read_cached_identities` / `_normalize_cache` | `docs/invariants/events-retro.md` |
| `rootprobes.py:RootProber` / `installed` / `_discovery_home` / `events.py:_probe_host_records` / `_enabled_root_probers` / `_enabled_source_names` / `_strip_probe_roots` / `_classify_named_dirs` / `_normalize_probe_index` / (the `probe_index` cache field) | `docs/invariants/events-retro.md` (Provider and tool root probers, Track 102A) |
| `hosts/grok.py:read_grok_usage` / `grok_usage_diag` / `GROK_SESSIONS_PATH` / `CACHE_PATH` / `GROK_USAGE_CENSUS_HOST_VERSION` / `_scan_grok_root` / `_session_entry` / `_read_usage_file` / `_parse_usage` / `_counters` / `_day_of` / `_turn_key` / `_validated_entry` / `_aggregate_files` / `_count_sessions` / `events_tail.py:_default_host_readers` (`grok_consented`) | `docs/invariants/events-retro.md` ([Grok Build usage reader](events-retro.md#grok-build-usage-reader-track-110a), plus the [adapter contract](events-retro.md#host-reader-adapter-contract)); record shapes: `tests/fixtures/host_sessions/grok/CONTRACT.md` |
| `events.py` / `identity.py` / `token_usage.py` | `docs/invariants/events-retro.md` |
| `hosts/codex.py:read_codex_usage` / `codex_usage_diag` / `CACHE_PATH` / `CODEX_SESSIONS_PATH` / `CODEX_ARCHIVED_SESSIONS_PATH` / `_archive_root_exists` / `_iter_archived_rollouts` / `_iter_rollouts` / `_scan_codex_root` / `_read_rollout` / `_read_full_rollout` / `_resume_rollout` / `_carries_usage` / `_no_ledger_entry` / `_validated_entry` / `_validated_settled_days` / `_validated_settled_memo` / `_validated_settled_entry` / `_slim_entry` / `_unclosed_settled_records` / `_record_memo` / `_reduce_with_settled_memos` / `_archive_group_rel` / `_archive_group_digest` / `_settled_rel_date` / `_ARCHIVED_NAME_DATE` / `_ARCHIVE_GROUP_REL` / `host_registry.py:HOST_READER_DIAGS` / `HostReaderDiag` / `reader_usage_diag` / `reader_cache_cold` / `warm_host_cache_inline` / `host_usage.py:read_muse_usage` / `muse_usage_diag` / `_scan_muse_root` / `_freeze_muse_day` / `_validated_muse_frozen` / `_iter_muse_day_dirs` / `_muse_day_logs` / `_muse_now` / `_muse_turn_from_record` / `_validate_muse_counters` / `MUSE_USAGE_CENSUS_HOST_VERSION` / `read_agy_usage` / `agy_usage_diag` / `agy_sessions_root` / `_scan_agy_root` / `AGY_CONVERSATIONS_PATH` / `AGY_CACHE_PATH` / `AGY_USAGE_CENSUS_HOST_VERSION` | `docs/invariants/events-retro.md` (incl. [host reader adapter contract](events-retro.md#host-reader-adapter-contract)); Muse record shapes: `tests/fixtures/host_sessions/muse/CONTRACT.md`; Antigravity record shapes: `tests/fixtures/host_sessions/agy/CONTRACT.md` |
| `host_usage.py:_read_single_agy_db` / `_lstat_agy_sqlite_files` / `_agy_fingerprint` / `_agy_entry_matches_stat` / `_validated_agy_entry` / `_count_agy_dbs` / `_decode_protobuf_varint` / `_iter_protobuf_fields` / `_ReadFailure` / `_SQLITE_DETAIL_CODE` / `AGY_USAGE_CENSUS_HOST_VERSION` | `tests/fixtures/host_sessions/agy/CONTRACT.md` and `docs/invariants/events-retro.md` (coverage states) |
| `host_usage.py:PERMANENT_REASONS` / `PERSISTABLE_REASONS` / `events_tail.py:_HOST_PERMANENT_REASONS` | `docs/invariants/events-retro.md` (standing read blockers) |
| `host_usage.py:_carry_reason` / `_carry_read_timing` / `_cached_read_timing` / `_cached_read_ms` / `_skip_failed_cache_write` / `_pause_gc` / `_cached_last_reason` / `_cached_reason_since` / (both cache roots' last_reason and last_reason_since fields) / `statusflow.py:status` / `diag` / `_host_usage_blocker` / `_host_read_budgets` / `_host_complete_read_line` / `_host_read_sweep_line` | `docs/invariants/events-retro.md` (standing read blockers) |
| `events.py:make_host_usage_snapshot` (`partial_sources` / `degraded_sources` disjointness / `COUNTER_SEMANTICS_DISJOINT_V1`) / `events_tail.py:HostUsageCapture` / `_merge_partial_days` / `_canonical_partial` / `_merge_warm_retry_capture` | `docs/invariants/events-retro.md` (coverage states) |
| `skills/retro_fleet/aggregator.py:_accept_optional_source_list` / `_sibling_tie_key` / `_agent_coverage_notes` / `_host_reader_coverage_notes` / `_reader_catching_up_note` / `MAX_PENDING_LEFT` / `_dump_host_inventory` / `_serialize_host_snapshot` / `_project_git_capture` / `_uncovered_intervals` / `aggregate_git` (`origin` guard) | `docs/invariants/events-retro.md` (coverage states) |
| `token_usage.py:PRICING` / `MODEL_FAMILY_TIERS` / `PRICING_FAMILY_BY_MODEL` / `GROK_47_MODEL_IDS` / `VENDOR_FAMILY_TIERS` / `VENDOR_LONG_CONTEXT_TIERS` / `resolve_prices` / `resolve_long_context_prices` / `model_family` / `vendor_model_family` / `is_verified_model` / `pricing_cache` / `_pricing_cache_memoized` / `active_cached_model_ids` / `parse_model_price` / `update_pricing_cache` / `PricingCacheUnreadableError` / `PRICING_CACHE_PATH` / `estimate_cost` / `_cost_under` / `_CACHE_WRITE_MULT` | `docs/invariants/events-retro.md` (cost-estimation section) |
| `token_usage.py:walk_jsonl_segment` / `iter_bounded_lines` / `_drain_to_newline` / `get_or_compute` / `_resume_plan` / `head_fingerprint` / `head_probe_len` / `_carry_tail_ids` / `merge_token_days` / `merge_skill_days` / `TAIL_MSG_ID_LOOKBACK` / `_HEAD_PROBE_BYTES` / `_MAX_TAIL_MSG_ID_LEN` | `docs/invariants/events-retro.md` (incremental-resume section) |
| `aggregator.py:_agent_row_cost` / `agent_row_floor_causes` / `_unpriced_token_summary` / `_short_model_name` / `_format_usd` / `_format_usd_short` / `_long_context_cause` | `docs/invariants/events-retro.md` (cost-estimation section) |
| `events.py:_cap_by_model` / `_model_rank` / `_copy_tokens_by_day` / `MAX_HOST_MODELS_PER_DAY` / `MAX_HOST_MODELS_PER_ROW` (cap runs AFTER the day trim; mirrors the aggregator constants) | `docs/invariants/events-retro.md` |
| `skills/retro_fleet/aggregator.py` (incl. `aggregate_host_usage` / `_accept_host_usage_snapshot` / `_render_ascii_card` / `_aggregate_git_period_pair` / `_classify_commit_subject` / `_detect_bursts` / `_safe_prose`) | `docs/invariants/events-retro.md` |
| `skills/retro_fleet/aggregator.py` unified-agents surface (`FleetAgentRow` / `FleetAgentUsage` / `aggregate_agent_usage` / `_detect_duplicate_ledgers` / `_host_family_day_tuples` / `_windowed_host_by_model_scoped` / `FoldedGroup` / `UnregisteredDevice` / `RegistrationResolution` / `get_unregistered_device_names` / `_resolve_unregistered_registrations` / `_event_device_names` / `_normalize_device_name` / `_render_agents_table` / `_render_agents_card_block` / `AGENT_ROW_ORDER` / `AgentRhythmView` / `_agent_rhythm_view` / `_agent_coverage_notes` / `_window_day_keys` / `device_labels` / `device_label`) and `token_usage.sum_bucket` | `docs/invariants/events-retro.md` (unified-agents renderer contract) |
| `skills/retro_fleet/aggregator.py:_render_health_block` / `_health_summary_line` / every `note(<code>, …)` call in `format_retro` / `SKILL_MIN_VERSION` | `docs/invariants/events-retro.md` (health-payload contract) |
| `skills/retro_fleet/SKILL.md` (two-pass card flow; `## Step 0: preflight` and its terminal rule) | `docs/invariants/events-retro.md` |
| `config.py:MM_INTERNAL_SOURCE_NAMES` / `_bootstrap_mm_events_path` / `_preview_mm_events_bootstrap` / `resolve_sources` / `get_sources` (`bootstrap=` gate, `SourceResolution.would_create`) / `DEFAULT_SOURCES` mm-events entry | `docs/invariants/events-retro.md` |
| `lockfile.py:acquire_lock` / `release_lock` | `docs/invariants/auto-upgrade.md` (mm lockfile) |
| `upgrade.py` / `cli.py` upgrade hook seams / `pullhistory.py:append_self_upgrade` | `docs/invariants/auto-upgrade.md` |
| `cli.py:update` / `cli.py:_update_refusal` / `cli.py:_run_update_with_progress` / `cli.py:_sync_update` / `cli.py:_emit_update_lines` / `core.py:_console_is_terminal` / `core.py:_installer_progress` / `upgrade.py:update_or_nudge` / `upgrade.py:SyncUpdateDisplay` / `upgrade.py:update_step_label` / `upgrade.py:updated_line` / `detect_install` / `update_argv` / `run_update` / `_claim_install_attempt` / `_attempt_state` / `_run_pipx` / `_signal_pipx_group` / `_PipxOutputStream` / `_pipx_output_stream` / `_hangup_ignored` / `_ProgressRelay` / `_final_frames` / `_spawn_pipx` / `auto_install_enabled` / `updateprogress.py:PipxProgressParser` / `config.py:_apply_defaults` (the `[upgrade]` keys) | `docs/invariants/auto-upgrade.md` (self-update section) |
| `projectid.py` (all of it, including the moved `canonicalize_remote_url` / `_resolve_git_dirs` / `_origin_remote_url`) / `manifest.py:manifest_to_wire` / `manifest_from_wire` / `_from_wire_mapping` / `_marked_mapping` / `generate_tombstones` (`moved_folders`) / `walk_claude_source` (`@` folders) / `core.py:project_form_state` / `encode_manifest` / `reconcile_recovered_prior` / `content_counts` / `iter_content_diffs` / `names_only_change` / `project_name_report` / `_configure_project_names` / `_filter_excluded_paths` (unplaceable names) / `_merge_manifests` (`wire_names`, `wire_folders`, `moved_folders`) / `pullflow.py:old_form_clause` / `old_form_detail` / `not_placed_line` / `OldFormPeer` / `statusflow.py:_project_name_lines` / `_project_index_state` / `errors.py:RETIRE_MACHINE_URL` | `docs/invariants/sync.md` (Project identity on the wire) and `docs/invariants/auto-upgrade.md` (Storage-format gates) |
| `crypto.py:MANIFEST_FORMAT_VERSION` / `encrypt_manifest` / `decrypt_manifest` / `newer_manifest_version` / `core.py:_fetch_remote_manifest` / `_make_manifest_validator` (manifest byte readers) | `docs/invariants/init-devices.md` (Newer-format refusal) and `docs/invariants/auto-upgrade.md` (Storage-format gates) |
| Storage-format gates and peer-snapshot compatibility | `docs/invariants/auto-upgrade.md` |
| `pyproject.toml` version bump / tagging | `docs/invariants/auto-upgrade.md` |
| `syncthing.py:FOLDER_OPTIONS` / `SyncthingState` / `SyncthingState.pending_device_ids` / `PENDING_JOIN_FIX` / `pending_join_message` / `unvouched_pending_ids` / `config_dirs` / `option_is_ok` / `read_state` / `_load_config` / `ConfigCheck` / `PreExisting` / `ManagedRecord` / `classify_config` / `is_device_id` / `has_valid_device_id_check_digits` / `local_device_id_offline` / `stock_default_folder_path` / `SyncthingWriter` / `SyncthingWriter.set_own_device_name` / `SyncthingWriter.clear_introducer` / `WriteResult` / `PendingDevice` / `ApprovalState` / `SyncthingWriter.approval_state` / `ConfiguredDevice` / `MeshSnapshot` / `SyncthingWriter.mesh_snapshot` / `_send_json` / (all of it) / `statusflow.py:status` / `statusflow.py:_managed_syncthing_record` / `statusflow.py:PeerState` / `PEER_WAIT_WARN` / `_peer_states` / `_overdue_peers_line` / `_format_last_push` / `_format_peer_state` / `_syncthing_status_lines` / `_syncthing_diag` / `_print_syncthing_diag` / `_status_verdict` (`peers_overdue`) / `devices.py:compose_pending_syncthing_join_message` / `devices.py:compose_pending_syncthing_join_items` / `pullflow.py:notice_pending_syncthing_join` / `pullflow.py:_record_peer_cursors` / `_aware_timestamp_us` / `statedb.py:CursorRow` / `read_cursors` / `commit_cursors` / `core.py:_manifest_cursor_hash` / `_manifest_content_hash` / `ManifestFetch.canonical_hash` / `_prefetch_manifests` (`canonical_hashes_out`) | `docs/invariants/sync.md` (Syncthing state and each peer's push, Track 92A) and `docs/invariants/init-devices.md` |
| `outputstyle.py:_error_line` / `_fix_line` / `_warning_line` / `_notice_line` / `_outcome_line` / `_fix_for` / `core.py:_print_outcome` / `_error` / `_print_error` / `_warning` / `_notice` / `_stderr_lines` / `cli.py:_sync_success` / `_sync_failure` / `_emit_sync_outcome` / `_owner_action_detail` / `_SharedStyleGroup` / `pullflow.py:AppliedPeer` / `applied_clause` / `PullResult.applied_by_device` | [Output style](README.md#output-style) and `docs/invariants/sync.md` |

If you're touching multiple areas (e.g., adding a new field to mm-push event that also flows through aggregator + adds a CLI flag), read every applicable invariant file. They're short; bulk-reading is cheap. The cost of skipping one and breaking a load-bearing invariant is much higher.

## Output style

Five shared output forms (Track 129B, `docs/SPEC.md` O7). Pure line constructors (`_error_line`, `_fix_line`, `_warning_line`, `_notice_line`, `_outcome_line`, `_fix_for`) live in the standard-library-only `outputstyle.py` leaf (Tracks 133A/140A) and callers use `outputstyle` module-qualified directly; `core.py` owns only the I/O helpers (`_print_outcome`, `_stderr_lines`, `_warning`, `_notice`, `_print_error`, `_error`). Leaf modules may keep an existing literal `mm: notice:`, `mm: warning:` or `mm: error:` prefix that matches the shared form, and new leaf code uses the `outputstyle` builders:

- **Outcome (`<Verb>: <what happened>.`)** — built by `outputstyle._outcome_line(verb, detail)` and printed on stdout through `core._print_outcome(line)` (`console.print(line, markup=False, highlight=False, soft_wrap=True)` ignoring `OSError` escaping `Console.print` so that print failure does not change completed work's result; Rich's closed-pipe `SystemExit(1)` still propagates and ends the command; non-preview `mm push` and `mm pull` emit their built outcome lines through `cli._emit_sync_outcome`), one line per thing that happened (`Push: 10 content changes published; usage published.`, `Push: 1 file held.`, `Pull: 1 content change from mac-a, 2 content changes from mac-b (1 conflict copy).`).
- **Error (`mm: error: <what broke>`)** — `outputstyle._error_line(msg)` formatted and written via `core._print_error(msg, *, fix=None)` or `core._error(msg, *, fix=None)` (which exits 1).
- **Warning (`mm: warning: <what is wrong>`)** — `core._warning(msg, *, fix=None)`. Data-at-risk warnings are never quiet-gated.
- **Notice (`mm: notice: <what changed or was skipped>`)** — `core._notice(msg, *, fix=None)`.
- **Fix command (`Run: <command>`)** — `outputstyle._fix_line(cmd)` and `outputstyle._fix_for(message, fallback=None)`, which returns `(problem, command)`. When an error caller supplies `fix=`, `Run: <command>` is written on its own last line after `mm: error: ...`; a warning or notice given `fix=` ends its one line with `Run: <command>`, and a status verdict includes `Run: <command>` at the end of its message. Usage errors via `cli._SharedStyleGroup` catch Click's `UsageError`, print `mm: error: <message>` + `Run: <command path> --help` on stderr, and exit **2** without Typer's Rich error panel.

The shared stderr helpers use `core._stderr_lines(lines)`, taking one iterable: plain text, one physical line per element (`safety.safe_terminal_str`), written to `stderr_console.file` and flushed while `_SyncProgress` is paused. Output is best-effort under `suppress(Exception, SystemExit)` so reporting never changes the command's outcome. `_print_error` first splits curated message newlines; it adds a separate fix line only for an explicit `fix=`. `outputstyle._fix_for` selects `mm update`, `mm migrate-config`, `mm init`, or `mm devices`, otherwise the caller's fallback (such as `mm push` or `mm diag`), and strips a trailing `then run/retry <command>` or `. Run/— run <command> first` step only when it repeats the selected command. Track 130B routes setup, approval, source-toggle and resolution outcomes through `_outcome_line`, and pull/resolution diagnostics through the shared stderr forms. Track 133A does the same for `mm gc` and `mm recapture` outcomes and for the gc, retention, diff and recapture diagnostics. Track 134A routes the empty `mm conflicts` and `mm resolve` results (`Conflicts: no conflict files.` / `Resolve: no conflict files.`) through `_outcome_line`. Track 140A promotes `resolveflow._print_outcome` to `core._print_outcome` across all Rich outcome prints and removes the four `core` pass-through builders. `pullflow.py` retains `core._sync_warning` and `core._print_apply_warning` for sync/apply warnings and ledger notices; `initflow.py` and `devicesflow.py` stops that embed `Run:` in their message text work unchanged. Config failures with no inferred remedy keep their text without a separate fix line.

## Test write guard

`fsutil.py:refuse_real_state_write_under_pytest` checks the nonempty
`PYTEST_CURRENT_TEST` marker at call time, including in marker-inheriting child
processes. It is independent of conftest and its `_isolate_*` fixtures.
The single `_pytest_refused_roots` inventory protects:

- Four account trees: `.config/mind-meld`, `.local/share/mind-meld`,
  `Library/Mobile Documents/com~apple~CloudDocs/mind-meld`, `Sync/mind-meld`.
- Eight agent trees: `.claude`, `.codex`, `.grok`, `.gstack`, `.gstack-extend`,
  `.local/share/muse`, `.gemini/config`, `.gemini/antigravity-cli`.
- `storage.path`, every explicit `sync.sources[i].path` (including disabled
  sources), and legacy `sync.claude_dir` from the **real account config**
  `<account-home>/.config/mind-meld/config.toml`.

All home-relative roots above use `pwd.getpwuid(os.getuid()).pw_dir`, never
`$HOME`, `Path.home()` or patched config constants. A test that patches pwd
retargets the guard. DEFAULT_SOURCES paths and AGENT_ROWS skills-root **values**
are pinned against this helper by `test_default_source_and_agent_roots_pin`;
its `no_mm_events_isolation` and `owns_skill_paths` opt-outs preserve canonical
inputs, and a value that is not `~`-anchored fails the pin. Adding a default
destination requires updating the helper and its pin.

Configured roots use stdlib `tomllib`, imported lazily only after the active
marker branch. Missing/empty config adds no roots. A non-regular, unreadable,
over-cap (`_PYTEST_CONFIG_MAX_BYTES`, 1 MiB), unparseable or malformed-shape
config refuses every guarded write. `storage`/`sync` must be tables,
`sync.sources` a list of tables with string paths; duplicate keys are invalid
TOML. Missing/non-string/empty `storage.path` adds no storage root. Repairs
name the real config file and the offending path key, never credential values.
The session preflight runs the guard once before workers start, so any lookup
failure (config, configured root, unreachable protected root such as a symlink
loop) fails the run once by name; the writer guard itself remains conftest-free.

| Config spelling | Guard expansion / production relationship |
|---|---|
| Absolute | Keep lexical and resolved spellings for classification. |
| Bare `~`, `~/...` | Normalize like production (`~//x` is `~/x`), then expand against pwd home. Deliberately differs from production `expanduser`, which honors a patched HOME. |
| `~user/...` | `pwd.getpwnam`; lookup failure refuses with a chained cause. |
| Still relative | Resolve against `Path.cwd()`, matching production. |
| Symlinked | Classify lexical location, resolved target and ancestor identity. Production mm-internal source paths retain their absolute, unresolved spelling; the guard additionally classifies the target. |
| Disabled explicit source / legacy claude_dir | Still protected real user data. |

A configured root equal to `/`, the pwd home, or an ancestor of it refuses as
a **configured-root lookup failure**, naming the root and the edit required.
Raw strings cache by `(config path, st_mtime_ns, st_size, pwd home)` and
re-expand per call, relative spellings against the current cwd. Resolved
roots/anchors key on those absolute roots, the config stamp and live ancestor
identities,
invalidating stable link retargeting; a root whose first missing
component is a dangling symlink, or whose missing suffix contains `..`, is never
cached, because links it resolves through can change without touching the anchor. Same-size rewrites with a
changed mtime and chdir are tested. Config schema changes must update this
extractor and the scoped production-parity test (absolute, `~user`, and
HOME-equals-pwd-home examples).

Roots and descendants use lexical containment, resolved containment and
read-only existing-ancestor device/inode identity checks anchored on both the
root and its resolved target. The destination entry is also classified inside
its resolved parent without following its final component: helpers create
temps, rename and lock there. Each prefix before `..` is classified because
recursive mkdir can create it before normalization. Stable symlinks into and
out of roots are covered. Existing distinct case variants on a sensitive
filesystem are allowed; missing indistinguishable variants refuse
conservatively. Ordinary nonexistent suffixes, including beneath a regular
file, retain native writer errors. Other lookup failures refuse with chained
causes. No case probes or home-tree scans run. Outside pytest the guard returns
before any account, path or config lookup, or tomllib import.

**C1 closed for the frozen inventory below under an active marker.** Each
writer calls the raising fsutil guard on its destination **before its first
mutation, mkdir included**, without rerouting its write protocol. This
completes retained 71B acceptance only for these named writers under an active
marker; it does not establish suite-wide safety.

| Writer | Guard destination and placement | No-op / read edge |
|---|---|---|
| `cli.py:_log_unexpected` | log path before SIDECAR_DIR mkdir and `a+b` open | BaseException escapes its Exception handler; original error stays diagnosable |
| `cli.py:_write_migration_breadcrumb` | breadcrumb path at entry, before unlink or mkdir | even missing-file deletion refuses; docstring has guard carve-out |
| `pullflow.py:_apply_incoming_file` | local_path once before ancestor mkdir loop | leaf symlink skip remains read-only |
| `initflow.py:_write_stignore` | `.stignore` path before the folder mkdir and the write | `--new-fleet` CliRunner flow tested; existing line makes it a no-op |
| `storage/local.py:LocalBackend.put` / `put_exclusive` | key path before mkdir/temp/link | exclusive EEXIST path also refuses |
| `storage/local.py:LocalBackend.delete` / `delete_conflict_copies` | key path at entry | missing key and zero copies still refuse |
| `seen_sources.py:read` / `acknowledge` | SEEN file before recovery/write mkdir | successful O_RDONLY read never guards |
| `upgrade.py:_pipx_install_lock` / `_write_update_log` / `_spawn_pipx` | lock/log path before mkdir/open | `_install_is_running` read-only; the pipx guard usually refuses spawn first, but `test_self_update` disables it, so the log-path guard has its own refusal test |
| `lockfile.py:acquire_lock` / `devices.py:_devices_write_lock` | lock path before mkdir/open | release preserves lock inode |
| `config.py:save_config` | config path before parent mkdir | — |
| `config.py:_bootstrap_mm_events_path` | p before creation loop and before mode-tightening branch | existing 0700 root and inspection never guard |
| `sidecar.py:write` / `attemptlog.py:write` | written path before SIDECAR_DIR mkdir | — |

Already guarded: `atomic_write_bytes`, nonempty `flock_append_jsonl`,
`statedb.connect(read_only=False)` and `locked_json_rmw`. Empty appends remain
no-ops; snapshots and `fsync_dir` are read-only. Allowed-path lock, permission,
publication, retry and durability contracts remain unchanged.
`test_<writer>_refuses_protected_root` and `test_<writer>_tmp_control` give
each writer its own discoverable refusal/control pair (`_spawn_pipx` has no
`tmp_control`); the
static `tests/test_write_guard_inventory.py` census detects unreviewed raw
sites and checks same-function guard ordering, including seeded violations.
Its primitives cover open/mkdir/makedirs, writes, unlink/rmdir/removedirs,
link/symlink/rename/renames/replace, chmod/chown/utime/truncate, tempfile
file and directory creation (including TemporaryFile and mkstemp), `shutil` copy/move/rmtree/archive helpers and
`sqlite3.connect`; fd-only operations ride on their tracked opens. It recognizes stdlib import aliases and
direct method aliases, and rejects writable os flags in reviewed read-only opens. It supplements behavioral
tests; it is not control-flow or sandbox proof.

Track 91A adds writers under the same convention, outside the frozen
inventory above; each calls the guard on its destination before its first
mutation, and the static census reviews them:

| Writer | Guard destination and placement | No-op / read edge |
|---|---|---|
| `pullflow.py:_make_copy_dirs` | the recovery folder (`~/.config/mind-meld/deleted/<stamp>/`) before the first mkdir | creates only missing components, 0700 |
| `pullflow.py:_move_into_copy` / `pullflow.py:_copy_then_unlink` | the recovery copy path and the local path, both before the rename; the cross-volume copy fallback runs under the same two guards | `_move_into_copy` reserves the destination with `O_EXCL` before renaming the file's own inode; `_copy_then_unlink` creates its copy with `O_EXCL`, writes and flushes it before re-checking and unlinking the source |
| `pullflow.py:_remove_owned_copy` | the recovery copy path before `lstat` and `unlink` | unlinks only the owned device/inode; `empty=True` also requires zero size, refusing a replacement or filled reservation |
| `retention.py:_gc_deleted_copies` | each recovery folder before its `shutil.rmtree` | a preview, an empty listing and an unparseable folder name never guard or remove |
| `manifest.py:write_anchor` | the `.mind-meld-anchor` path before `atomic_write_bytes` | `read_anchor`, and a root that is not a directory, never guard |
| `config.py:delete_join_record` | the `join.toml` path (`join_record_path()`) before `unlink(missing_ok=True)` | missing file still calls the guard first (`save_join_record` writes through `save_config`, already guarded) |
| `initflow.py:_write_pointer_line` | the target instruction file (`~/.claude/CLAUDE.md` or `CODEX_HOME/AGENTS.md`) before `atomic_write_bytes` (creates no parent folders) | symlinked files or containing folders, non-regular files, paths resolving outside `Path.home()`, and missing files whose parent folder does not exist are print-only and never guard; an already-present line returns without writing |

`fsutil.fsync_file` opens read-only with `O_NOFOLLOW | O_NONBLOCK`, requires a
regular descriptor and mutates nothing.
`core.commit_ledger` writes through `statedb.connect(read_only=False)`, already guarded.

Copy this pattern for a new writer. Guard the written file (logs/config/
sidecars), lock file, backend key path, apply local_path, or init storage path;
bootstrap guards the root p only on branches that create or tighten it:

```python
from mind_meld import fsutil


def write_state(path, data):
    fsutil.refuse_real_state_write_under_pytest(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fsutil.atomic_write_bytes(path, data)
```

Refusal-test skeleton (prepare synthetic sentinels before denying mutations;
retarget destination constants **after** autouse patches):

```python
def test_writer_refuses_real_state(
    synthetic_account_home, monkeypatch, forbid_fs_mutations
):
    root = synthetic_account_home / ".config/mind-meld"
    destination = root / "state.json"
    # Patch this writer's destination here, then assert it classifies under root.
    with pytest.raises(fsutil.PytestRealStateWriteError):
        fsutil.refuse_real_state_write_under_pytest(destination)
    calls = forbid_fs_mutations()
    with pytest.raises(fsutil.PytestRealStateWriteError):
        write_state(destination, b"{}")
    assert calls == [], f"denied mutation attempts: {calls!r}"
```

Ordinary isolated tests stay simple:

```python
from mind_meld import fsutil


def test_state_write(tmp_path):
    fsutil.atomic_write_bytes(tmp_path / "state.json", b"{}")
```

`PytestRealStateWriteError` derives from `BaseException` so forensic
`except Exception` handlers cannot hide it. Diagnostics quote paths and keys,
name the test, matched root/source, real config and pwd home (`$HOME is ignored`),
and distinguish protected hits from lookup failures. Example refusal (wrapped
for readability):

```text
Test write guard refused '/account/.claude/state'; PYTEST_CURRENT_TEST='test_writer (call)':
protected account-state path under '/account/.claude'; matched root='/account/.claude',
source key='.claude', real config='/account/.config/mind-meld/config.toml',
pwd account home='/account'; $HOME is ignored.
Isolate write destinations under tmp_path and keep the isolation fixtures enabled.
No write occurred. Fix the destination/config and rerun; nothing to clean up.
See docs/invariants/README.md#test-write-guard
```

Five-idiom decision rule: use the **raising fsutil guard at write sites**;
`skill_link` keeps its **skip-loudly boolean guard on the push path only**;
keyring returns **False**; upgrade's pipx guard raises **OSError**;
`host_usage` keeps its destination comparator (**RuntimeError** for real
Antigravity SQLite opens). These contracts
are not interchangeable. The skill_link direct symlink/unlink gap remains;
fsutil does not wrap those raw operations. The host-usage comparator keeps its
existing narrow store-open scope, not an eviction guarantee.

Surviving residuals: missing/empty marker incl. collection-time and
env-scrubbed subprocesses; concurrent symlink swap; malicious tests;
worker-thread-local refusals; raw unlinks, renames and links outside the
inventory; future writers that skip the call, which the census flags for its
listed primitives. Module-level test code can run
before a marker exists. A same-size, same-mtime config rewrite can retain the
cached raw strings. A refusal in a worker thread need not fail its parent test.
Raw retention unlinks and empty-directory rmdir (the recovery-copy reaper's `rmtree` is guarded above), crypto conflict-copy,
and cli stale-copy/quarantine/migration-cleanup deletes stay
outside this frozen inventory (P3 TODO, revisit on an observed deletion or
near-miss). So do resolveflow's promotion links and resolution
renames, which **overwrite** canonical files, and conflictmtime's mtime-only
`os.utime`; the P3 TODO's revisit covers them too. The os.devnull output open is a process sink, not account state.
New implementation-time finds belong here and in the reviewed census, not in
the writer scope. Later writers must adopt the call convention; the
`LocalBackend` rows stay, because 2.0 keeps the local-folder backend.
