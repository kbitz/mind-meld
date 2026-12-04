# Events / fleet retro — load-bearing invariants

Read BEFORE editing any of these:

- `src/mind_meld/cli.py` — `install_skills_cmd` / `retro_fleet_cmd` / `refresh_identity_cmd` / `devices` (`--format json`)
- `src/mind_meld/recaptureflow.py` — `recapture` / `_notice_recapture_host_usage` / `_recapture_commit_stats` / `_held_blocks_recapture`
- `src/mind_meld/statusflow.py` — `status` / `diag` / `_collect_diag_state`
- `src/mind_meld/cli.py` — `PushResult.events_degradations`
- `src/mind_meld/statusflow.py` — `_breadcrumb_staleness_suffix` / `_host_usage_blocker` / `_host_read_budgets` / `_host_complete_read_line` / `_host_read_sweep_line`
- `src/mind_meld/events_tail.py` — `_run_events_tail` / `_run_events_backfill` / `_configured_device_name` / `_identity_inputs_digest_for_push` / `_decide_token_walk_policy` / `_enabled_claude_paths` / `_capture_host_usage` / `_default_host_readers` / `_host_skip_phrase` / `HostReadEvidence` / `host_read_age` / `resolve_host_read_budget` / `resolve_capture_budget` / `resolve_attended_capture_cap` / `_host_phase_ms` / `_warm_host_cache_with_notice` / `HostUsageCapture` / `_merge_host_usage_maps` / `_merge_warm_retry_capture` / `HOST_USAGE_READ_BUDGET_*` / `WARMABLE_HOST_READERS` / `_HOST_PERMANENT_REASONS` / `phase_timer_scope`
- `src/mind_meld/pushtimings.py` — `PhaseTiming` / `PhaseTimer` / `PUSH_TIMINGS_PATH` / `PUSH_KINDS` / `record_push_timings` / `read_push_timings` / `diag_timings_state` / `format_verbose_timings`
- `src/mind_meld/capturecatchup.py` — `CATCHUP_LOCK_PATH` / `CATCHUP_STATE_PATH` / `is_catchup_running` / `start_detached_catchup` / `read_catchup_state` / `record_catchup_state` / `catchup_observation` / `covers_deadline_backlog` / `diag_catchup_state` / `run_catchup` / `_detached_main`
- `src/mind_meld/skill_link.py` — `_ensure_retro_skill_links` / `_skill_link*_check_due*` / `_resolve_retro_skill_src` / `_skill_store_dir` / `_publish_skill_store` / `_prepare_store_dir` / `_should_publish` / `_store_needs_refresh` / `diagnose_skill_links` / `render_skill_status` / `BROKEN_SKILL_STATUSES` / `_emit_status_notice` / `_marker_dir` / `AGENT_ROWS` / `_descriptor_for` / `_real_guard_paths` / `consented_agent_keys` / `_row_is_consented` / `AgentRow.consent_source` / `_owned_store_exists` / `_marker_exists`
- `src/mind_meld/retention.py` — `EVENTS_RETENTION_DAYS` / `CONFLICT_AGE_DAYS` / `_gc_old_event_files` / `_gc_old_conflict_files` / `_gc_token_cache` / `_sweep_local_tmp_files` / `_gc_orphan_retros_dir`
- `src/mind_meld/rootprobes.py` — `RootProber` / `PROBERS` / `installed` / `_discovery_home`
- `src/mind_meld/events.py` — `MmPushEvent` / `make_mm_push_event` / `wire_row` / `record_uncommitted_push_roots` / `configured_author_emails` / `identity_inputs_digest` / `_configured_author_spellings` / `resolve_walk_author_emails` / `is_checkpoint_commit` / `CHECKPOINT_AUTHOR_EMAIL` / `CHECKPOINT_SUBJECT_PREFIX` / `_parse_git_log_numstat` / `walk_session_metadata` / `walk_git_projects` / `discover_git_roots` / `_probe_host_records` / `_enabled_root_probers` / `_strip_probe_roots` / `_classify_named_dirs` / `_normalize_probe_index` / `resolve_push_cursor` / `EVENTS_SCHEMA_VERSION` / `WALK_TIME_BUDGET_*` / `RECAPTURE_PER_REPO_TIMEOUT_MS` / `RECAPTURE_WALK_BUDGET_MS` / `HostUsageSnapshot` / `make_host_usage_snapshot` / `HOST_USAGE_TOKEN_SOURCES`
- `src/mind_meld/hosts/codex.py` — `read_codex_usage` / `codex_usage_diag` / `CACHE_PATH` / `CODEX_SESSIONS_PATH` / `CODEX_ARCHIVED_SESSIONS_PATH` / `_archive_root_exists` / `_iter_archived_rollouts` / `_iter_rollouts` / `_scan_codex_root` / `_read_rollout` / `_read_full_rollout` / `_resume_rollout` / `_carries_usage` / `_no_ledger_entry` / `_validated_entry` / `_validated_settled_days` / `_validated_settled_memo` / `_validated_settled_entry` / `_slim_entry` / `_unclosed_settled_records` / `_record_memo` / `_reduce_with_settled_memos` / `_archive_group_rel` / `_archive_group_digest` / `_settled_rel_date` / `_ARCHIVED_NAME_DATE` / `_ARCHIVE_GROUP_REL`
- `src/mind_meld/hosts/grok.py` — `read_grok_usage` / `grok_usage_diag` / `GROK_SESSIONS_PATH` / `CACHE_PATH` / `_scan_grok_root` / `_parse_usage`
- `src/mind_meld/host_registry.py` — `HOST_READER_DIAGS` / `HostReaderDiag` / `reader_usage_diag` / `reader_cache_cold` / `warm_host_cache_inline`
- `src/mind_meld/host_usage.py` — `read_muse_usage` / `muse_usage_diag` / `_scan_muse_root` / `_freeze_muse_day` / `_validated_muse_frozen` / `_iter_muse_day_dirs` / `_muse_day_logs` / `_muse_now` / `_muse_turn_from_record` / `_validate_muse_counters` / `MUSE_USAGE_CENSUS_HOST_VERSION` / `read_agy_usage` / `agy_usage_diag` / `agy_sessions_root` / `_scan_agy_root` / `AGY_CONVERSATIONS_PATH` / `AGY_CACHE_PATH` / `AGY_USAGE_CENSUS_HOST_VERSION` / `_read_single_agy_db` / `_lstat_agy_sqlite_files` / `_agy_fingerprint` / `_agy_entry_matches_stat` / `_validated_agy_entry` / `_count_agy_dbs` / `_decode_protobuf_varint` / `_iter_protobuf_fields` / `_ReadFailure` / `_NoCacheCommit` / `_cached_last_reason` / `_cached_reason_since` / `_carry_reason` / `_carry_read_timing` / `_cached_read_timing` / `_cached_read_ms` / `_skip_failed_cache_write` / `_pause_gc` / `PERMANENT_REASONS` / `PERSISTABLE_REASONS`
- `src/mind_meld/gitenv.py` — `scrubbed_git_env` / `GIT_REPO_LOCAL_ENV_VARS`
- `src/mind_meld/attemptlog.py` — local attended-attempt writer, validation and read/render states (65A)
- `src/mind_meld/identity.py` — `gather_local_identities` / `refresh_identity_cache` / `read_cached_identities` / `_normalize_cache` / `_is_cache_stale` / `_store_refresh` / `_persist_or_yield_concurrent` / `_persist_force` / `CACHE_PATH` / `TTL_SECONDS`
- `src/mind_meld/skills/retro_fleet/aggregator.py` — `aggregate` / `aggregate_local_emails_from_events` / `aggregate_git` / `aggregate_sessions` / `aggregate_host_usage` / `_accept_host_usage_snapshot` / `_aggregate_git_period_pair` / `gather_author_emails` / `_emit_custom_path_notice_if_due` / `FoldedGroup` / `UnregisteredDevice` / `RegistrationResolution` / `get_unregistered_device_names` / `_resolve_unregistered_registrations` / `_event_device_names` / `_normalize_device_name` / `_windowed_host_by_model_scoped` / `_serialize_host_snapshot`
- `src/mind_meld/config.py` — `MM_INTERNAL_SOURCE_NAMES` / `_bootstrap_mm_events_path` / `DEFAULT_SOURCES` / `_validate_skills` / `_validate_str_list` / `HOST_USAGE_BUDGET_MAX_MS` / `DEFAULT_ATTENDED_CAPTURE_CAP_MS` / `ATTENDED_CAPTURE_CAP_MAX_MS`
- `src/mind_meld/token_usage.py` — `walk_session_metadata` token-cache wiring

Tests: `tests/test_events.py`, `tests/test_identity.py`, `tests/test_init_events_backfill.py`, `tests/test_gc_events.py`, `tests/test_retention.py`, `tests/test_retro_fleet_aggregator.py`, `tests/test_skill_link.py`, `tests/test_devices_json.py`, `tests/test_token_usage.py`, `tests/test_host_usage.py` (readers), `tests/test_host_adapter_contract.py` (host reader contract), `tests/test_host_usage_snapshot.py` (capture policy), `tests/test_agy_usage.py`, `tests/test_diag.py`, `tests/test_root_probers.py` (host-record root probers), `tests/test_recapture.py`.


## Sync diagnostic presentation (Track 78A)

During attended non-preview push/pull, capture/cache/reader/discovery/cursor/
budget/nested-repository and healthy progress notices are verbose-only. The
same diagnostics are suppressed on successful automatic commands. Descriptions
of legacy stderr notices below retain their direct-library/init/recapture
meaning; this sync-specific policy governs presentation. No execution policy,
cache mode, TTL, time budget, deadline, warm eligibility or capture/publication
schema changes. Direct callers and standalone update keep their defaults.

Token/host diagnostics share `token_usage.diagnostic_scope`, backed by one
Python 3.11-compatible ContextVar set/reset in finally; explicit callbacks cross the Git worker/pump
boundary. Identity refresh has a per-call callback. No leaf imports CLI and no
console/stderr monkeypatch implements this policy. Cache contention uses the
existing raising lockedjson mode with identical retries, then preserves the
original unlocked/skip result. A failed diagnostic renderer cannot erase a fact
or skip warming. Routine refresh/warm progress contributes no degradation.

Actual degradations survive even if content later refuses: invocation candidates
are bounded to 8 sanitized details of at most 384 characters, deduplicated, with
scalar occurrence/omission counts capped at 2**53. Only bounded candidates pass
through attemptlog.run_details/make_run; producer omissions merge into the
existing omitted_details before write_run validation. Unknown cache-write or
oversize details are honestly omitted, never encoded as a fabricated known
reader cause. The run-detail allowlist retains exact count-bearing host and Git
catch-up phrases; formatting and allowlisting never read any host store.
Existing events_degradations counts retain occurrences without
one retained string per file. Readers remain mm status/mm diag; no new log or
persisted field is added. Empty-repository discovery remains advisory.

`walk_git_projects(diagnostic=...)` retains collected projects and marks each
known uncollected root once with the existing raised skip reason after a
whole-walk exception. Its callback runs after that evidence exists and before
optional rendering. Existing walk_errors and git_capture therefore expose loss,
not a complete empty walk. Discovery/cursor allowlists and walk-budget behavior
remain unchanged: a walk error does not introduce a new cursor-HOLD rule.

Capture prerequisites, reader loss, no-row, append failure and unverified
publication remain in the existing capture receipt/status projection while
content's exit stays independent. Attended push still refreshes and publishes a
fresh `host-usage-snapshot` (preserving `as_of`, `host_usage_published`,
`attemptlog`, `--verbose`, and `mm status`/`mm diag` receipts), while
`PushResult.usage_published` gates `; usage published` on changed published
usage totals or queued catch-up data (Track 171A). The final `Push:` line
reports `; usage published` only when usage changed, `; no new usage` on idle
pushes or catching-up readers without new usage, and names deadline-stopped host
readers. See
[Attended terminal outcome](sync.md#attended-terminal-outcome-track-78a).
Verbose output shows the optional phase. When a non-verbose attended `mm push` records
`outcome == "degraded"`, `cli._sync_outcome` inspects `record["degradations"]`
via `cli._owner_action_detail` and emits one `mm: notice: <detail>` line on
stderr via `core._notice` immediately before `Push: ...` for the first detail
that names an owner command (`Run mm ...`, ``run `mm ...``, or `mm disable-source ...`),
skipping advisory zero-repository discovery (`_ROOT_DISCOVERY_EMPTY_DEGRADATION`),
missing `mm-events` folder details already emitted as `mm: warning:`, and
auto-continuing/auto-retrying catch-up details (`the next attended mm push continues it` /
`the next attended mm push retries automatically`). When the run also records
automatic Git catch-up, the held-cursor remedy stays in the run record and its
notice stays quiet. Append-size warnings, missing custom folders
and other actionable/data-at-risk warnings remain visible. No three-push
escalation or total-budget redesign is delivered here. See sync.md for the
terminal outcome and finalization order; auto-upgrade.md owns update eligibility.


## Contents

- [`mm-events` default source](#mm-events-default-source--bootstrap-load-bearing-v0101)
- [Events tail in `_push_core`](#events-tail-in-_push_core-load-bearing-v0103-gated-v0122)
- [Git subprocess environment](#git-subprocess-environment-load-bearing-track-55a)
- [Cursor gate + recapture](#cursor-gate--recapture-load-bearing-track-30a)
- [Provider and tool root probers](#provider-and-tool-root-probers-track-102a)
- [Host-usage snapshot capture](#host-usage-snapshot-capture-load-bearing-track-19a)
- [Track 22A consumer](#track-22a-consumer-last-known-good-inventory)
- [Unified-agents renderer contract](#unified-agents-renderer-contract-track-67a-supersedes-23a)
- [Coverage states (Track 34A)](#coverage-states-track-34a)
- [Init-time event backfill](#init-time-event-backfill-v0118)
- [Sessions snapshot v=2](#sessions-snapshot-v2-full-inventory-load-bearing-v0110)
- [Cost estimation](#cost-estimation--one-predicate-honest-degradation-load-bearing-v01213)
- [Fleet-wide author email](#fleet-wide-author-email-trust-set-load-bearing-v01117)
- [Host reader adapter contract (Track 84A)](#host-reader-adapter-contract)
- [Grok Build usage reader (Track 110A)](#grok-build-usage-reader-track-110a)

---

## `mm-events` default source + bootstrap (load-bearing, v0.10.1)
`DEFAULT_SOURCES` has a new mm-owned synced source for the per-device daily JSONL event log Group 8's `retro-fleet` skill will read.

```toml
{ name = "mm-events", path = "~/.local/share/mind-meld",
  type = "generic", include_dirs = ["events"], exclude_patterns = [] }
```

Subdir nesting (`include_dirs = ["events"]` rather than `["."]`) plays cleanly with `walk_generic_source` and avoids the `pathlib`-`["."]` quirk. Per-device daily JSONL files land at `events/<device>-<YYYY-MM-DD>.jsonl` under this base path.

**Ownership (Track 59A).** The default `~/.local/share/mind-meld` root is shared with the agent skill store; only its `events/` subtree belongs to mm-events. Removing the root, removing `events/`, or removing an event file means deletion, and the next push publishes it. No loss check or automatic restore runs. A missing custom root is user-managed and never created: push warns and skips that source for this push, preserves existing tombstones without generating new ones, skips the events tail, and records an autopush degradation. Recapture refuses before writing rows; pull skips the source's incoming files with one warning. A returned custom root is included again on the next push.

**Read-only resolution.** `resolve_sources` / `get_sources` default to `bootstrap=False`. A missing default root remains selected and available as an empty walk, with its name in `SourceResolution.would_create`; strict preview checks the nearest existing ancestor with `os.access(W_OK | X_OK)`. `_retain_prior_default_sources` preserves that field. Push preview omits those roots from the unchanged deletion proof and shows their deletions, including after sidecar recovery. Inspection and source-toggle commands create neither the default root nor `events/`. Pull with no mm-events files to apply also creates neither. `mm install-skills` is a writer: its store shares the default root and creates that root at 0700 when absent, even with mm-events disabled.

**Explicit creators.** Init resolves with `bootstrap=True` before backfill; `_push_core` (including autopush) and recapture resolve with `strict=True, bootstrap=not dry_run`. `_pull_one_source` calls `_bootstrap_mm_events_path` once before its first mm-events apply, with the configured path. The bootstrap creates missing components one at a time at 0700, returns them, and reports each to `created_ancestor` through a callback so partial creation is recorded even on a later mkdir failure. Pull fsyncs the existing parent of the topmost new directory. Bootstrap failure fails the source's incoming files with one warning. Recapture catches source-resolution/bootstrap `SnapshotError`, states that no rows were written, and includes the dry-run suffix when applicable; an unavailable source is not called disabled.

**Permission tightening.** Only an existing default root is eligible. Normalize ancestors in both compared paths without following the root itself; leave custom and symlinked roots untouched. Open with `O_NOFOLLOW | O_DIRECTORY`, verify through `fstat` that the descriptor is a directory owned by `os.getuid()`, and `fchmod(0o700)` when group/other bits are present. Failure warns once per normalized path and does not refuse. `_BOOTSTRAP_WARNED_PATHS` suppresses repeated mkdir/tightening warnings; strict creation failures still raise on every attempt. Tests reset that set per case.

## `MM_INTERNAL_SOURCE_NAMES` + init contract (v0.10.1)
`frozenset({"mm-events"})` in `config.py` enumerates source names that are mm-owned infrastructure, not user-prompted. Two consumer sites:

1. **`_prompt_sources` (init):** mm-internal entries auto-include without a Y/n prompt — they're mm-owned infrastructure for fleet-wide features (retro-fleet) and shouldn't burden the init UX with a question whose only legitimate answer is "yes." Per-machine opt-out remains via `mm disable-source mm-events` post-init (v0.10.0).
2. **`init_cmd` no-sources guard:** an init that produces only mm-internal sources fails the `user_facing_sources` check (refuses with the same "no sync sources enabled" error as the pre-Group-7 zero-sources case). A config with only mm-events is effectively "user wanted nothing synced" — push/pull would silently no-op for the user's own data; better to refuse and let them re-run.

Adding a new mm-internal source name requires updating the frozenset AND the explicit bootstrap handling in `resolve_sources()` AND (if it has a meaningful per-machine state) wiring `mm disable-source` strict-mode allowance. Keep the set small — every entry sidesteps the init-prompt UX, so only mm-owned synced infrastructure qualifies (today: events).

## Events tail in `_push_core` (load-bearing, v0.10.3, gated v0.12.2)

Track 7B wires `events.py` (Track 7A foundation, v0.10.2) into the push hot path. `_run_events_tail(config, sources, device_id, *, dry_run, quiet)` runs from `_push_core` AFTER the substantive-change gate (v0.12.2): `build_manifest_v2` walks all sources first, the diff against the recovered remote manifest is computed, and only when `iter_source_diffs(local_manifest, remote_sources, skip_unchanged=True)` yields at least one entry (or `fetch.status == "corrupt"`) does the events tail fire. After firing, `_push_core` re-walks the `mm-events` source and folds the just-written row into `local_manifest["sources"]` so it can ship in the same push. If Track 75A holds that day file, only its accepted prior entry is preserved (or the path is omitted when none exists), and the new row waits for a later push. Four invariants govern the wiring:

1. **Single call site, gated on substantive change (Codex C4 + v0.12.2).** Pre-v0.12.2 the tail fired at the HEAD of `_push_core` unconditionally (the original Codex C4 fix replaced inline-before-each-early-return with a head-position single call to avoid branch fragility against the "must run on every push attempt" trust boundary). v0.12.2 relaxed the trust boundary to "must run on every push that uploads bytes" — empty pushes were writing a `mm-push` event row, mutating the mm-events file, and reporting "1 file uploaded" forever as the only "change" pushed (phantom-change-on-empty-push regression). The gate counts diffs across ALL sources (user + mm-events), so an un-flushed prior-push event row from a partial-upload failure still triggers a fresh push that drains it. Do NOT add additional call sites; do NOT move the tail back to HEAD.

2. **`dry_run` no-op (preview contract, Track 56A).** `mm push --dry-run` changes nothing except the local lock file (including creation of its parent when absent). No blob, manifest, last_seen, event, config, history, skill, or mm-cache writes and no upgrade HTTP check. The events tail and device/skill hooks retain their dry-run gates. Push also skips migration prompts, the whole transition hook, fingerprint persistence, mm-events bootstrap, crypto-init repair, and the update-or-nudge tail. Strict scan and deletion-proof failures still refuse; a scan-time hold of a still-changing file (Track 75A) applies and its count is printed with exit 0. The trailer and pending setup lines belong to `push()`, after every successful `_push_core` return, including no-op/no-sources returns. No trailer on refusal. The preview omits host-usage capture, the activity row a real push appends, post-push GC, and upload re-reads. Track 62A extends the setup guarantee to all previews in the [preview and inspection contract](sync.md#preview-and-inspection-contract-track-62a). Recapture preview writes no rows or config/upgrade state, reports non-benign walk skips separately from discovery errors/budget expiry, and retains exit 0 on partial scans. No repositories exits 1 with a preview-preserving remedy. Disabled and not-configured sources are distinct, with disabled taking precedence.

3. **`mm-events`-resolved gate, NOT `disabled_sources` (Codex C1).** The gate is `next((s for s in sources if s.get("name") == "mm-events"), None) is not None`. This covers fresh / migrated / un-migrated configs uniformly: a config that pre-dates v0.10.1 simply has no `mm-events` entry and the tail no-ops, no migration prompt required. Gating only on `disabled_sources` would let pre-v0.10.1 configs accumulate local cruft forever (the `~/.local/share/mind-meld/events/` tree never created, never written). Real push explicitly bootstraps the default root before reaching the tail; a missing custom root is excluded from the tail entirely.

4. **Wall-clock budget (Codex C4 + C5; walk-scoped v0.12.9).** `WALK_TIME_BUDGET_AUTOPUSH_MS` (250) for `quiet=True` (autopush hook). `WALK_TIME_BUDGET_INTERACTIVE_MS` (500) remains the session-walk cap for init and for an attended push that sets `host_usage_interactive_budget_ms` without either capture key. With `capture_budget_ms` or `attended_capture_cap_ms` set, or with none of those keys set, the attended tail uses the scan-cap partition's shared deadline, so that session walk is not capped at 500 ms (see **One capture budget** below). The deadline is plumbed through to `walk_session_metadata` via the new keyword-only `deadline_monotonic` param — `_read_cwd_from_latest_jsonl` reads jsonl line-by-line until a `cwd` field appears, so a single pathological project can blow the budget without per-project deadline checks. On autopush, init, and that legacy-only attended push, the `mm: notice: events tail budget exceeded` notice reports specifically on the **session-metadata walk**: `deadline` is reset (events_tail.py) AFTER `walk_git_projects` runs, so the git walk is NOT in this comparison — it self-bounds via its own `total_budget_ms` arg. A partitioned attended tail passes one `deadline_monotonic` through discovery, the git walk, token warm and the session walk, so earlier phases can exhaust that notice's deadline. Git-walk repository loss is a separate degradation (`session_walk_exceeded_budget` is the session-walk flag; do not rename it back). The flag that used to be called `walk_exceeded_budget` measured the session walk and is why git-walk loss was invisible. The check compares a `walk_done = time.monotonic()` snapshot captured the moment the session walk finishes against `deadline`, NOT a post-write `time.monotonic()`. **Load-bearing (v0.12.9):** the snapshot MUST precede `identity.gather_local_identities(allow_refresh=True)` (events_tail.py), whose cold path runs a synchronous refresh bounded by its OWN timeouts (`identity._GIT_GLOBAL_TIMEOUT_S` + `_PER_REPO_BUDGET_S` + `_GH_TIMEOUT_S` ≈ up to 10s, 7d TTL). Pre-v0.12.9 the check sat after the gather + write, so a routine cold identity refresh tripped the walk-budget notice even though the walk itself finished in ~200ms — a misleading signal (the gather emits its own `refreshing identity cache (one-off)` line; the two concerns are now orthogonal). `_run_events_backfill` mirrors this exactly: its `walk_done` snapshot precedes the deliberate `refresh_identity_cache(force=True)` init warm, which ALWAYS runs. Do NOT move either snapshot back below the identity gather. The notice remains a visible-failure-contract signal (the push/init proceeds regardless).

**Git-root discovery budget and reuse (Track 18C, classifier Track 29A).** Root discovery has its own cooperative deadline: `ROOT_DISCOVERY_BUDGET_AUTOPUSH_MS` (50) for autopush, `ROOT_DISCOVERY_BUDGET_ATTENDED_MS` (Track 106A: 1,500 ms) plus `E = T - B` for the partitioned attended tail, and `ROOT_DISCOVERY_BUDGET_INTERACTIVE_MS` (100) for init and a legacy-only attended push. Autopush, init, and a legacy-only attended push still run the git and session walks on separate budgets after that. The partitioned attended tail clamps that extended discovery budget to the shared tail deadline. Discovery can consume the entire tail share, leaving the Git and session walks unfinished (`session_walk_exceeded_budget` may record, and a later push resumes the retained progress). At cap equality, discovery keeps its previous 1,500 ms ceiling inside the default 2,000 ms tail share. `discover_git_roots`' own default deadline (100 ms), `mm diag` (50 ms) and the retro aggregator's gather are unchanged. `mm recapture`, its `--dry-run` and `mm refresh-identity` discover on `RECAPTURE_DISCOVERY_BUDGET_MS` (30 s). `events.discover_git_roots()` returns one frozen `GitRootDiscovery(roots, errors, exceeded)` that remains compatible with `roots, errors = ...`; capture retains that exact object and passes it to a cold tail gather or forced init identity refresh so one invocation never repeats the root probes. Explicit `[retro].repo_roots` classify before automatic probes. Their canonical order starts with Claude, then the provider and tool probers of Track 102A; incomplete passes rotate the automatic starting point ([below](#provider-and-tool-root-probers-track-102a)). The gstack prober was deleted in Track 29A — `repo-mode.json` never carried a root path — and Track 102A's census re-read gstack's project state and found no record naming a directory. The deadline is checked before every registry entry, JSONL file/line, and git-root classify step; classification is a `.git` + `HEAD`/`gitdir:` stat, not a `git rev-parse` subprocess. It is cooperative rather than a filesystem-interrupt guarantee: a system call already running may finish, but no later discovery step starts after expiry. Preserve successful roots and append the stable `git root discovery exceeded its time budget` forensic error with `exceeded=True`; never report it as a clean no-repositories result. `Path.exists()` / `Path.is_dir()` raise `PermissionError` on Python 3.11-3.13 and return False on 3.14+ (see the Python 3.14 audit item in docs/TODOS.md); the classifier body is `try/except OSError` and prober `validate()` sits inside the prober `try`, so one unreadable directory cannot abort the events tail. `mm diag` runs discovery at the autopush budget and is the support-facing observation surface.

**Resumable Git discovery and capture (Track 82A).** The private local
`GIT_CAPTURE_CACHE_PATH` JSON cache contains `projects`, `discovery_resume_after`,
`pending_refresh_since`, `repo_cursors`, `repo_cursor_stores`,
`uncommitted_push_roots`, and `incomplete_streak`. Discovery reads
it by default; only real push, init backfill, recapture and explicit identity
refresh persist progress. Inspection and previews never create the cache or its
lock. Cache locking uses `lockedjson`; an unavailable cache remains best effort.
Each indexed project retains its directory mtime, newest JSONL stat, cwd (including
`None`), and Git root. Warm projects check the two stats before directory listing;
these cached checks and root validation reuse indexed evidence even when a
changed-project JSONL refresh must wait for the next deadline. Cached roots are reclassified so deleted worktrees cannot survive as repositories.
Unknown per-project fields remain intact for Track 83A compatibility. Complete
discovery retires cursors for repositories no longer selected; disabling Claude
clears its automatic project index. Partial discovery keeps retained cursors,
so removal cannot be inferred from an interrupted scan.

Discovery completes its first pass over unindexed and cached projects before
refreshing changed indexed projects. A probe interrupted mid-directory cannot
become a cached empty cwd or advance the resume marker. Deferred changes pin
`pending_refresh_since` to the oldest required window without making an already
fully indexed project inventory incomplete. Newly discovered roots inherit that
window. Session-metadata indexing remains outside this Track.

**One capture budget, attended scan cap, and session indexing (Tracks 85A / 124A).** `[retro]
capture_budget_ms` (integer, not bool, 250–60000; default 5000 via
`events_tail.resolve_capture_budget`) is the initial attended capture budget, and
`[retro] attended_capture_cap_ms` (integer, not bool, `effective capture_budget_ms`–60000
`ATTENDED_CAPTURE_CAP_MAX_MS`; default 30000 `DEFAULT_ATTENDED_CAPTURE_CAP_MS` via
`events_tail.resolve_attended_capture_cap`, or `capture_budget_ms` when larger) bounds
total attended push scan time across the
pre-scan `_capture_host_snapshot` (sweep + inline warm) and `_run_events_tail`
(discovery, git walk capped at the tail share, token warm, session walk),
excluding `build_manifest_v2` scan time. These are cooperative scan deadlines;
in-flight calls, cache writes and running Git workers can finish later, so this is
not a ceiling on total CLI runtime. When either key is configured (or under the
default partition when neither key nor legacy `host_usage_interactive_budget_ms` is set),
`resolve_host_read_budget` returns the host sweep budget (legacy value or 3000 ms default,
capped at three fifths of the attended scan cap by `_host_phase_ms`, or three fifths of
`capture_budget_ms` when `scan_cap=False` for `mm init` backfill) and stashes the
total (`T = resolve_attended_capture_cap(config)[0]` for attended push, `B = resolve_capture_budget(config)[0]`
for backfill) for `_capture_host_snapshot`, whose sweep and warm retries share that
phase deadline; warmers receive the remaining `budget_s`/`deadline_s` only
when `inspect.signature` shows they accept it, so one-arg test patches keep
working. Elapsed attended host time is recorded in `events_tail` and the tail
keeps at least two fifths of `T` plus whatever the host phase
left unused (Track 101A; Track 85A split it in half). With extension `E = max(0, T - B)`,
the partitioned attended tail passes `root_discovery_budget_ms = ROOT_DISCOVERY_BUDGET_ATTENDED_MS + E`,
`git_budget_ms = min(git_walk_budget_ms(quiet=False, since=since) + E, tail_budget_ms)`,
and `per_repo_cap_ms = PER_REPO_TIMEOUT_CAP_MS + E` (via `_accepted_kwargs`), so setting
`attended_capture_cap_ms = capture_budget_ms` (`E = 0`) reproduces the pre-124A ceilings
exactly while the 30 s default cap gives slow repositories and cold warmable readers
more time before reporting unfinished capture. The tail's git walk, token warm and session walk share ONE absolute
deadline minted from that share, so the share is spent once across phases,
not once per phase (if discovery exhausts the deadline, `walk_git_projects`
records `WALK_SKIP_BUDGET_ABORT` for discovered roots without spawning worker
threads). With only the legacy interactive key configured, the concurrent
host sweep uses that key's allowance per reader. Warm retries keep separate
allowances, and the tail keeps its legacy budgets. With
no key set the 30000 ms attended cap partitions both phases on attended push (and 5000 ms on `mm init` backfill), so the attended
session walk is no longer capped at the legacy 500 ms. Autopush uses separate
walk and discovery budgets, gives each enabled host reader an equal 1,000 ms per-provider deadline concurrently, and never warms.
Config validation checks an explicit `host_usage_autopush_budget_ms` against
`capture_budget_ms` when set (never `attended_capture_cap_ms`) and against an explicitly set legacy interactive
value (the legacy rule). When neither key is set, an explicit autopush budget still must not
exceed the 3000 ms interactive default. When both ceilings apply, an explicit autopush budget
must not exceed the smaller one. When `host_usage_autopush_budget_ms` is unset,
`resolve_host_read_budget(config, interactive=False)` clamps the 1000 ms default to
`min(HOST_USAGE_READ_BUDGET_AUTOPUSH_MS, ceiling)` against the active attended ceiling
(`capture_budget_ms` and/or `host_usage_interactive_budget_ms`, else 3000 ms), returning
`(clamped_ms, "default")` so configs that set `capture_budget_ms` or
`host_usage_interactive_budget_ms` in `250..999` remain valid without an explicit
autopush key.

`walk_session_metadata(..., persist=False)` is the legacy read-only walk.
With `persist=True` it rotates its starting project via the per-Claude-root
`session_resume_after` map in the same `GIT_CAPTURE_CACHE_PATH` cache, and
reuses a project's complete `cache["projects"][key]["session_meta"]` only when
the full-project JSONL stat digest (every parent `*.jsonl` and
`<session>/subagents/*.jsonl` as `(rel, size, mtime_ns)`) is unchanged — never
the Track 82A newest-jsonl stamps, which `_probe_claude` refreshes earlier and
which miss non-newest and subagent appends. A record carries `v`
(`SESSION_META_VERSION`), `tc` (token cache version), `complete` and
`has_tokens`: a token walk never reuses a `has_tokens=False` record, a
no-token walk strips token/skill keys from reused or retained metadata
(preserving the absent-key signal), an incomplete project never overwrites a
complete record, a deadline-interrupted project stops the walk and does not
advance its root's rotation cursor while non-deadline stat/token drift
continues the walk and advances the cursor so an active project cannot livelock
rotation, and
unvisited projects retain their prior complete metadata so the v2 snapshot
stays a full inventory. Staging requires a demonstrably complete scan:
deadline unhit, file stats unchanged across the scan, and every file's token
buckets persisted for token walks. `_probe_claude` prunes only its own root's
entries and treats a `session_meta`-only entry as unindexed. The walk only stages state; `flush_pending_session_state` writes it
after the token cache's `lock_and_get_files` exits, and stages nothing when
zero projects were visited. `walk_done` is bound inside that lock context
(and in the no-token and no-claude-paths branches) before its exit write.

The Codex adapter scans the date tree and `archived_sessions/` newest-first.
A `YYYY/MM/DD` day freezes into `host-tokens.json` `settled_days` (additive on
cache version 1) when its date is at least 2 UTC days old, every rollout has
been idle at least 24h, no entry carries `pending`, no entry has an empty
`turn_id`, and no `turn_id` is shared with any `CacheEntry` outside the day.
A settled record stores its aggregate contribution once (Track 105A): `totals`
(`{day: {model: Usage}}`) and `partial_days` sit on the record beside `keys`,
and the whole-corpus reduction runs over the staged entries OUTSIDE every
record, then merges each memo with `_add_usage` and the `partial_days` union.
`_validated_settled_memo` accepts a memo only when `totals` passes Muse's
frozen-day validator (`_validated_muse_frozen_days`) with every day key
through `_validated_day`, `partial_days` passes `_validated_turn_partial_days`,
and every partial day appears in `totals`; a malformed memo, or one half of it,
drops the whole record, so its files are read per-file again. A pre-105A record
(neither half) is accepted and memoized on its first complete pass. A newly
frozen record and a pre-105A one each get their memo from one `_aggregate` call
over their own entries in the same path order as the whole-corpus reduction
(`_record_memo`). Each unsettled or newly memoized entry reaches `_aggregate`
once per complete pass; entries with an existing memo are not reduced again.
The upgrade pass re-parses no unchanged, still-closed settled group.
All sums are integers, so the merged memos equal a
whole-corpus reduction as dicts, zero `t -> t` buckets included. Pinned by
`test_host_usage.py::TestCodexSettledMemo105A`, whose oracle is `_aggregate`
over a full parse of every rollout on disk.

On a complete pass every entry under a record becomes the slim settled shape,
`{"settled": true}` plus `turn_ids` and `models` when non-empty (`_slim_entry`);
a partial pass slims nothing and keeps the prior map. Kept fields and their
readers: `turn_ids` for `_freeze_settled_days`' turn-sharing check and
`_unclosed_settled_records`; `models` for `_diag_model_ids` (diag `models` and
`model_count`); `settled` for `_validated_settled_entry` and `codex_usage_diag`,
which counts it as migrated, never pre-track, so missing `states` does not by
itself make `state` `migrating`. Dropped, because nothing reads them once the
totals live on the record: `dev`, `ino`, `size` and `mtime_ns` are the cache-hit
identity and `_aggregate`'s per-file id (`dev:ino:size:mtime_ns`); resume also
checks `dev`, `ino` and `size`; a not-yet-settled day reads `mtime_ns` for the
24h idle check and `(size, mtime_ns)` for the freeze digest. `head`, `head_len`,
`tail` and `tail_len` are the cache-hit fingerprint and the resume probe.
`offset` is the resume seek and must equal `size`; it is not part of the
per-file id or the digest. `states` and `days` are read by `_aggregate` and
resume; `last_total`, `last_model` and `last_turn` by resume only. `pending`
never exists on a settled entry. `_validated_entry` is unchanged and rejects
the slim shape (no `states`), so a slim entry can never count as a cache hit:
an evicted record's files are re-read in full.

A memo is exact only while the record's lineages are closed, and
`_freeze_settled_days` proves closure only when a record settles. So
`_scan_codex_root` re-checks it on every pass, after the per-file loop and
before the freeze (`_unclosed_settled_records`): a carried record holding a
turn id that also appears in any staged entry outside it (a later fork or
resume of an old session, or another record) is un-carried, repeating to a
fixpoint. It leaves the carried set and its pending update, its staged entries
are dropped, and its files go through the same per-file body. Parsing stays
newest-first for deadline progress; before freezing and reducing, staged entries
are ordered by sorted live path followed by sorted archive path, matching the
full-parse oracle. The reducer's first-seen opening ownership is order-sensitive:
appending an evicted record after its later fork could otherwise suppress an
opening and lose usage. This order applies on the eviction pass and every later
warm pass. The settle rule then applies to the record again.

Day directories are enumerated
before any settled skip, so a complete pass still prunes deleted files by
REPLACE; settled mutations (additions, evictions, `check_seq` bumps) commit
only on a complete pass and roll back otherwise. Every carried day first
passes an exact key-set check against the live enumeration, so additions and
deletions evict immediately; exactly one settled day per scan — the stalest
`check_seq` — is further verified by directory stat digest
(`dir_mtime_ns, count, sum_size, sum_mtime_ns`), and a failed or mismatched
verification evicts it to the per-file loop, which now re-reads the whole group
in full and rebuilds its memo when it settles again. A record without a memo
needs full entries to be carried; one with a memo requires slim entries for
every key. A full entry beside a memo is progress from a partial eviction and
invalidates that memo: refreshed turn ids could otherwise hide the closure
violation and reuse stale totals. The per-file retry retains that progress as
an ordinary validated cache hit and rebuilds the memo from current entries.
Track 101A adds archive groups
to the same map (see "Archived Codex rollouts"): their own stat-digest
rotation runs beside the live one, one more verification per scan, so the live
days' rotation keeps its rate. Independently of
settling, a cached rollout idle at least 24h is a stat-only cache hit (no
8 KiB fingerprint read); younger files keep the fingerprint. Shared pure
helpers (`_day_dir_date`, `_settle_date_eligible`, `_stat_digest`,
`SETTLE_DAYS`/`SETTLE_IDLE_NS`) live in `host_usage.py`; Muse's own freeze
code is untouched. The memo is additive on cache `version` 1, with no
`CACHE_VERSION` bump: that constant is shared with the Grok Build, Muse and
Antigravity caches, so a bump would cold-start all four, and `settled_days` and
earlier fields were added the same way. An older mm rejects slim entries and
re-parses a settled group's files, then writes records without a memo; the next
current read memoizes them again from full entries without a re-parse.

Push and recapture deduplicate discovered roots by common Git directory
(`_git_common_dir`, matching `git rev-parse --git-common-dir`), electing each
group's main checkout ahead of linked worktrees and walking each object store
once with `git log --no-mailmap --exclude=refs/stash --all` (plus
`--regexp-ignore-case --fixed-strings --author=<email>` when read-only author
emails are available from `[retro].author_emails`, a completed
`identity-cache.json` (`refreshed_at` set), the global gitconfig (honoring
`GIT_CONFIG_GLOBAL` and following `include`/`includeIf` files, including a
`[user] email = ...` header and a backslash-continued value), or per-repo
`.git/config`/`config.worktree` for the main and every linked checkout).
`--no-mailmap` is required: `log.mailmap` makes `--author` match the mapped
address while `%ae` stays the raw one, so a successful empty walk would
advance the cursor past the owner's commits. Author patterns keep the
configured spelling as well as its lowercase form because `LC_ALL=C` folds
ASCII only. Author filtering fails open (no `--author`) until that identity
cache has a completed refresh, because capture runs before the tail's
identity refresh and a partial or never-refreshed set would drop commits the
cursor then passes. A completed cache that has no
`<id>+<login>@users.noreply.github.com` address gets one bounded `gh api user`
lookup, remembered for the cache TTL or until a full refresh replaces the
identity baseline. A never-refreshed cache is not created to store the
check. A failed lookup keeps the configured author filter.
Push walks group representatives from their oldest effective per-group cursor
— including an older cursor left by a sibling worktree this run did not
discover, which discovery retirement folds into the retained representative
instead of deleting, and including a removed checkout whose common dir was
saved with the cursor — breaking ties by main-checkout status and path. A
sibling timestamp after now is not that floor. Each common dir is resolved
once per cursor, not once per group. Budget
aborts and errors keep the old lower bound; successful roots and benign
`no_commits` advance only after the exact event append is observed on disk.
`write_push_event` keeps its existing non-strict return contract: a `None` return
alone never proves persistence. Push confirms its terminal `mm-push` row before
committing cursor state and stamps completion no earlier than that row's timestamp.
Init and explicit recapture confirm their exact Git snapshot (compared in wire
form via `events.wire_row`); recapture uses the
requested full window rather than incremental cursors. `write_push_event`
serializes new `git-snapshot` rows through `events.wire_row`, omitting the
checkout fields `projects[].local_path` and `skipped[].path` (Track 155A).
The `projects[].remote` label can contain directory components when `origin`
is a local path. Previously published rows can carry the checkout fields
until their day files age out under the 90-day retention policy.
In-memory capture rows keep both fields for
`_apply_repo_cursors_to_cache`, `preview_pending_repositories`, and recapture
dry-run listing. Before `write_push_event` appends a push batch with git rows,
`events_tail._run_events_tail` records the batch's completed and failed root
paths in `GIT_CAPTURE_CACHE_PATH`'s `uncommitted_push_roots` journal under the
terminal `mm-push` row's `ts` (`events.record_uncommitted_push_roots`, capped at
`MAX_UNCOMMITTED_PUSH_ROOTS = 8` newest entries within `CURSOR_SCAN_DAYS` and
after `last_committed_push_ts`; cleared when `_apply_repo_cursors_to_cache`
commits at or past that `recorded` timestamp). Before the next push walk,
`reconcile_uncommitted_push_cursors` restores completed and skipped roots from a
persisted batch whose cache commit was interrupted, reading paths from that
local journal entry (or falling back to `_repo_outcomes(git_rows)` for older
rows that still carried paths on disk, and moving no repository cursor while
still advancing `last_committed_push_ts` when neither source has paths). A
failed or size-skipped append never advances cursors.

Attended push may cross the substantive-change gate when Git catch-up is pending,
including a usage-only refresh or no-content push. Dry runs and autopush retain
their existing gates. Healthy no-content attended pushes still omit activity.
`mm status` reports `catching up (N left)` for pending repositories and names the next `mm push` within the retained
90-day window; a floored incomplete cursor, older gap, empty discovery, walk errors
without budget aborts, or at least three incomplete captures uses the explicit
recapture remedy. `mm diag` exposes read-only `git_capture.fresh.pending_repos` in
both formats. On an attended push, an abort-only walk stop with pending repositories
words its degradation as `git capture catching up (N left) — the next attended mm push continues it`,
while quiet autopush tail degradation literals remain unchanged for breadcrumb consumers.
This Git-only continuation does not replace the other capture budgets or claim
complete O7.2 acceptance for session metadata or the fleet.

**Incomplete identity discovery never refreshes cache.** When the supplied `GitRootDiscovery` is incomplete, identity may return `cached identities ∪ newly gathered identities` to that event only, under the phase-3 cache lock. It MUST NOT write cache bytes or `refreshed_at`, even for `refresh_identity_cache(force=True)`: persisting that union would make identities removed from config or a repository survive as trusted local identities. A later complete refresh remains authoritative and may prune them. `mm refresh-identity` therefore runs discovery to completion first, on `RECAPTURE_DISCOVERY_BUDGET_MS` (30 s), and so reads the repository-local email of every repository a completed discovery holds; at the old 100 ms default a Codex-first pass ran only `manual, codex`, found 6 roots, and dropped a repository-local email whose repository only a later prober names (Track 106A). The version-upgrade normalization below may first mark the cache stale, retaining its old emails; incomplete discovery never persists the newly gathered union.

**No content heartbeat.** The substantive-change gate remains authoritative across UTC rollover: a no-op push without a host append or pending Git catch-up writes no `mm-push` row, does not advance the retro cursor, and must not create a daily activity row merely to express liveness. Attended host usage is a separate observation and may create its daily file. The next substantive push uses the old cursor and captures the idle interval; attended Git catch-up may also resume that interval under Track 82A. A no-op `autopush` can still refresh its local `last-autorun.json` success breadcrumb; that means the hook ran, **not** that fleet retro received activity. Liveness needs a separate signal if it is ever required.

**Forensic-only invariant, and why stderr is NOT the load-bearing signal (v0.12.16).** The whole block is wrapped in `try / except Exception`; failures emit `mm: notice: events tail failed: <type>: <safe_str(msg)>` to stderr and the push continues. `safe_str(e)` defangs peer-controlled escapes per the v0.10.1 sanitization invariant (a corrupt peer manifest could otherwise smuggle ANSI through an exception's `__str__`).

That stderr line is the *interactive* signal only. `_run_events_tail` runs from `mm autopush`, which fires unattended from a Claude Code hook, so its stderr reaches nobody — and pre-v0.12.16 `autopush` wrote `_write_autorun_breadcrumb("push", "success")` unconditionally, so `mm status` reported success no matter how badly the retro pipeline had degraded. **`_run_events_tail` therefore RETURNS `list[str]`** — one human-readable phrase per degradation, empty when healthy — which `_push_core` carries on `PushResult.events_degradations` and `autopush` turns into `_write_autorun_breadcrumb("push", "degraded", "; ".join(reasons))`. This mirrors the `degradations` list `autopull` has carried since v0.8.1, and it is the same argument [sync.md](sync.md#visible-failures-in-automatic-commands) makes for the `no-sources` breadcrumb: without it, `mm status` only ever sees `success` and monitoring built on top of it never catches the wedge. Conditions that populate the list: whole-tail exception, session-walk budget exceeded, token cache cold (tokens + skills omitted), root discovery time-budget expiry, a prober exception (`errors and not exceeded`), and complete discovery that found zero repositories (a prober ran). The budget phrase is fixed: `git repository discovery hit its time budget: this push captured an incomplete repository set. Run mm diag, then mm recapture 30d to recover the omitted commits`; it contains no paths or raw probe errors or the `; ` separator used between breadcrumb reasons. Do not widen the exceeded gate to `bool(errors)` — the budget phrase would then be a lie. An ordinary rejected candidate stays silent. Init backfill records the equivalent discovery notice in `last-init-notices.json` for `mm status` and `mm diag`. **Any new degradation detected in the tail MUST be appended to the returned list as well as printed** — a `mm: notice:` with no corresponding entry is invisible to the only surface the user actually reads. CHANGELOG v0.12.13 records the cost of getting this wrong: the unpriced-model breadcrumb "fired for four unpriced models across the whole v0.12.x line and nobody saw it." Pinned by `test_silent_failure_contract.py::test_autopush_breadcrumb_degraded_when_events_tail_fails`. `last-autorun.json` is keyed per verb (`{"push": {...}, "pull": {...}}`) so the documented autopull-at-start / autopush-at-end lifecycle cannot erase a degraded push crumb.

**Tolerant binary reads across every jsonl reader on the push path (load-bearing, v0.12.16).** `_read_cwd_from_latest_jsonl`, `_iter_mm_push_objs`, `token_usage.is_cache_cold`, and `pullhistory._yield_lines` all read BINARY and tolerate a bad line rather than a bad file. Text mode decodes in ~8 KB **chunks**, not per line, and `UnicodeDecodeError` is a `ValueError` — NOT an `OSError` — so the `except OSError` these functions carried never caught it and one invalid byte took down the entire events tail on every push. (Chunked decoding is also why a `cwd` on line 1 did not protect against a bad byte on line 2; measured, it raises at 2 lines apart and returns cleanly at 80 KB apart.) `json.loads` accepts bytes, and both malformed JSON and invalid UTF-8 surface as `ValueError`, so the guard is `except ValueError: continue` per line. Two traps:

- **A reader whose bytes can come from a peer MUST be bounded, not merely tolerant.** `open(path, "rb")` + `for line in fp:` lets Python extend its buffer to newline-or-EOF, so one pathological line kills the push — the OOM `token_usage.iter_bounded_lines` exists to prevent. Which readers need it follows from where the bytes originate, so the rule is per-corpus, not blanket:

  | Reader | Corpus | Bounded? |
  |---|---|---|
  | `_read_cwd_from_latest_jsonl` | Claude Code session jsonls | **Yes** — `iter_bounded_lines` |
  | `_iter_mm_push_objs` | `mm-events` daily files, **synced**, peer bytes arrive via the pull apply path | **Yes** — `iter_bounded_lines` |
  | `token_usage.is_cache_cold` | local token cache | N/A — whole-file `read_bytes` behind an `st_size` gate, no line iteration |
  | `pullhistory._yield_lines` | `~/.config/mind-meld/pull-history.jsonl` | No, and that is fine — the config dir is **never synced** and the file was written by pre-73B `pullhistory.append` and is now a legacy import/fallback source; new history rows go to local `state.db`. Tolerant reading is the requirement here; bounding would buy nothing and would import `token_usage` into a forensic-log reader for no gain. |

  `iter_bounded_lines` is public since v0.12.16 precisely because it grew consumers outside `token_usage`. Its `label` kwarg names a call site in the oversize notice, so do not hardcode "token walker" back into it — but note the notice is deduped by PATH ONLY, so when two sites read the same file the label shown is whichever reached it first.

- **One-shot readers MUST pass `yield_final_partial=True`.** `iter_bounded_lines` defaults to discarding a trailing chunk with no newline, because for `walk_jsonl_segment` that is a partial write to re-read on the next push. A one-shot reader has no next push: the default silently drops a complete-but-unterminated final record. Caught by Codex adversarial review during `/review`, after the first fix had already landed — porting the cwd reader without the flag made it return `None` for a session whose only line was not newline-terminated yet, where the old text-mode reader returned the cwd. Pinned by `test_unterminated_final_line_is_still_read`.
- **`resolve_push_cursor` reaching `CursorResolution.used_floor=True` despite a usable row is NOT a benign fallback.** Losing that row rewinds the cursor to `now - INITIAL_CURSOR_LOOKBACK_DAYS` and re-walks 30 days of git history on every subsequent push, forever. Its pins exercise the bounded `_iter_mm_push_objs` reader through `resolve_push_cursor` and assert the timestamp comes back, not merely that nothing raised.

**One cwd scan per project (load-bearing, v0.12.16).** `_read_cwd_from_latest_jsonl` takes the PROJECT dir and scans every jsonl in it. `_scan_one_project` calls it EXACTLY ONCE, after the `sessions == 0` early return. It previously sat inside the per-file loop guarded by `if cwd is None` with a comment claiming "first one wins" — true only when a `cwd` was actually found. When no jsonl in the project carries one, the guard never flipped and the helper rescanned the whole directory once per jsonl: N calls x N files. Measured pre-hoist: 20 jsonls → 400 file opens; 15 ms at N=10, 1.44 s at N=100, **13.2 s at N=300 for a single project** against a 250 ms autopush budget. Note the binary port makes this WORSE if the hoist is ever reverted — today's raise is what truncates the quadratic walk, so a tolerant reader without the hoist runs it to completion on every push. Pinned by call-count (`test_no_cwd_anywhere_scans_the_project_exactly_once`), not by wall clock. The measured cost of the scan itself is 0.82 ms across 37 project dirs (0.33% of the autopush budget), so it needs no deadline of its own — the per-project deadline check at the `walk_session_metadata` loop head is the bound.

**`walk_git_projects` emits each repo at most once (v0.12.16).** The `as_completed` pump and the `FuturesTimeoutError` budget-abort handler are two DIFFERENT except sites and are not interchangeable: the inner one guards `fut.result()` per future, the outer guards the pump and is the only one that marks `budget_abort`. But the abort handler iterates all of `futures.items()`, so without a `collected: set[Future]` it re-collected every future the pump had already drained — every completed repo's full commit list serialised twice into the row, then gzipped, encrypted, uploaded, and replicated to every peer. Measured pre-fix with 4 roots / 2 slow / 300 ms: 4 project rows, 2 unique. `aggregate_git` dedups on `(canonical_remote, sha)`, which is why the card never showed it. Do NOT collapse the two blocks into a shared helper without carrying the set — that refactor preserves the bug and hides it. The pre-existing budget pin makes ALL repos slow (`projects == []`) and structurally cannot catch this; the regression pin uses a MIXED fast/slow set.

**`MmPushEvent.sources` schema is `list[str]` (names only) — Codex C2 + C7.** `iter_source_diffs(skip_unchanged=True)` drops unchanged sources from the diff loop, breaking per-source counts on the no-content push path. The retro-fleet skill (Group 8) reads per-source content stats from the synced manifest at retro time, not from the event row. `make_mm_push_event` filters `MM_INTERNAL_SOURCE_NAMES` from the names list — `mm-events` is mm-owned infrastructure, not user-meaningful fleet activity.

**Fleet retention via tombstone propagation (Codex C10).** `_gc_old_event_files` reaps day files older than `EVENTS_RETENTION_DAYS` (90). The retro skill reads the synced manifest, so deletion fans out fleet-wide via the existing tombstone path: this device unlinks → next push generates a tombstone → peers suppress incoming restoration while the tombstone is unexpired. Existing peer copies remain until their own retention passes; pull does not delete them.

**`mm-events` tombstones stay suppress-only and are never followed (Track 91A).** Since Track 91A a peer's hashed tombstone deletes identical bytes in every other source, but `pullflow._deletion_candidates` skips `mm-events` (`MM_INTERNAL_SOURCE_NAMES`), and the ledger keeps no rows for it, so a retention tombstone from `_gc_old_event_files`, a hand-deleted event file or a missing mm-events root never deletes anything on a peer. Each machine's own retention deletes its own copies; Track 59A's rule (a missing default event file is a deletion, a missing custom root mints nothing) is unchanged. Nor does the scan-root anchor cover `mm-events`: a false record there could only suppress, and a tombstone that deleted a peer's usage records would make every peer print a deletion line. See sync.md, "Fast-forward, propagated deletions and anchors (Track 91A)".

**Reap by FILENAME date, NOT mtime (Codex C5, C6).** iCloud restores can rewrite mtimes back to "now" while the filename date (`<device>-YYYY-MM-DD.jsonl`) is intrinsic to the event-day boundary the file was written for. The mm-events path resolves through `get_sources(config)` so user-customized paths are honored. Always-on (no `--events` flag) — events retention is fleet policy.

**Retention dry-runs are plan-only (Track 17D).** Every retention reaper selects candidates before applying I/O. `mm gc --dry-run` uses that same selection but must not unlink a file, write a cache, or change metadata, and it prints one stable result line for every reaper it executes. The token-cache plan reads under `lockedjson`'s shared read-only snapshot; apply re-plans under the exclusive R/M/W lock so a preview never leaks a stale plan into a write. Bare GC preview labels its conflict-reaper line “deletion requires --conflicts”; passing the flag removes that label. Failed deletes count as failures, not cleanup, and one best-effort failure never prevents the other reapers or orphan-blob GC from continuing.

**Initial cursor lookback (Codex C9).** `resolve_push_cursor(events_dir, device_id).since` returns `now - INITIAL_CURSOR_LOOKBACK_DAYS` (30) when no prior `mm-push` event exists. New fleet members joining mid-quarter scan back 30 days of git history; older context is recovered with `mm recapture`. Document the bound in skill output: "First-run window: last 30 days of activity. Older history is outside the automatic window — `mm recapture 90d` on the Mac that owns the repositories."

## Git subprocess environment (load-bearing, Track 55A)

Filesystem discovery selects the repository; inherited Git environment must
not redirect the later subprocess to another repository. All five Git calls
(`events._walk_one_repo`, `projectid._origin_remote_url`, `projectid._git_origin`,
`identity._gather_global_email`, `identity._gather_per_repo_emails`) pass
`env=gitenv.scrubbed_git_env()` and explicit `encoding="utf-8"`. The helper is
a leaf importing only `os` and `collections.abc`, returns a fresh dict, reads
the environment at call time, and never mutates the caller's environment.

`GIT_REPO_LOCAL_ENV_VARS` mirrors the list `git rev-parse --local-env-vars`
prints. Remove those names plus every `GIT_CONFIG_KEY_*` / `GIT_CONFIG_VALUE_*`.
Keep PATH, HOME, GIT_EXEC_PATH, GIT_CONFIG_GLOBAL, GIT_CONFIG_SYSTEM,
GIT_CONFIG_NOSYSTEM, GIT_SSH*, and XDG_CONFIG_HOME. Global and repository
configuration (including `includeIf`) still define configured identities;
inherited `git -c`, GIT_CONFIG_PARAMETERS, and GIT_CONFIG_COUNT/KEY/VALUE
overrides do not. This deliberately differs from pre-commit's environment
policy because these reads decide fleet attribution. Use ~/.gitconfig or
GIT_CONFIG_GLOBAL for supported persistent overrides.

Pin LC_ALL and LANGUAGE to C so Git's localized empty-repository message
cannot become `git_error`. Decode the history read with `errors="replace"`
so a bad display byte cannot abort a walk. Remote URLs and configured emails
use `errors="strict"` and catch `ValueError`: an undecodable identifier is
unreadable (empty remote / absent email), never a lossy new identity.

`tests/test_gitenv.py::test_all_git_subprocesses_use_scrubbed_environment`
checks the AST of every literal Git `subprocess.run`/`Popen` call under src:
the env value must be the canonical helper call, with UTF-8 encoding.
Every subprocess in events.py and identity.py must use list-literal argv,
closing the variable-argv escape there. The detector self-tests missing env,
None, os.environ, and the valid call.
`test_repo_local_env_vars_cover_installed_git` fails when installed Git adds
a repository-local variable outside our set (skips only if Git is absent).

**Cache version is stale, not invalid.** Identity CACHE_VERSION is 2.
`locked_json_rmw` already resets non-dict JSON. `_normalize_cache` resets a
malformed email list (including non-string entries), but preserves old emails
on a version mismatch, sets version 2 and `refreshed_at=None`. Its phase-1
write-on-exit must never erase those emails before a partial gather.

```text
malformed cache -------------> empty stale v2
well-formed old version -----> stale v2, old emails retained
  incomplete discovery -----> return old union partial, keep stale cache
  complete discovery -------> replace with configured identities, fresh TTL
```

Upgrade invalidates the cache on its next identity read; the next read that
completes discovery refreshes it, and incomplete attempts are retried. The
existing one-off notice and gather timeouts apply. Concurrency is unchanged:
the lock is released during subprocess gathering. `read_cached_identities`
uses `lockedjson.locked_json_snapshot`, accepts a string list at any version,
and returns None for an unknown baseline without creating, repairing, or
re-permissioning anything. `mm refresh-identity` shows locally resolved email
changes against that snapshot, including removals before an empty-result
warning. Its JSON output remains only the email list.

**Prevents new mis-attribution; does not repair published rows.** The local
cache can refresh and future capture is corrected, but neither refresh nor
recapture retracts an existing wrong `(remote, sha)` or published identity.
Event day files become eligible for retention after 90 days by filename date,
reaped by `mm gc`, which also runs after an interactive `mm push` that uploaded
changes; never from autopush. No new retraction or generic walker is implied.

## Cursor gate + recapture (load-bearing, Track 30A)

The mm-push row is the sole carrier of `discovery_errors` and `local_emails`. Do **not** hold the cursor by suppressing that row (the CT-4 write-order trick). Keep writing it; gate on the read side via an optional nested `git_capture` key. Absence is the version discriminator (fail open: ADVANCE), same precedent as `local_emails` / `"skills_by_day" not in entry` / `offset`/`head`.

```json
"git_capture": {
  "since": "2026-08-17T02:20:00+00:00",
  "discovery": "complete",
  "walk_budget_aborts": 0,
  "walk_errors": 0
}
```

Do **not** use a single `complete` boolean: discovery and walk fail independently.

**Discovery-vs-walk asymmetry (the design's spine).** Measured 2026-08-25 at HEAD 01726ba:

| measurement | value |
|---|---|
| discovery, any budget 50 ms → 5000 ms | **3.8 ms**, 6 roots, `exceeded=False` (flat in cursor age; **linear in candidate count** — 60 candidates that day) |
| git walk, 1-day cursor, 250 ms autopush budget | **48.6 ms**, 6 projects, 0 aborts |
| git walk, 30-day cursor, 250 ms autopush budget | **251.3 ms**, 5 projects, **1 `budget_abort`** |
| git walk, 30-day cursor, 500 ms interactive budget | **335.1 ms**, 6 projects, **0 aborts** |
| git walk, 30-day cursor, **zero** roots | **0.007 ms** |
| Push cursor scan at the shipped 31-day bound | 0.30 ms |
| parsing all 34 retained daily files for the busiest device | 19.7 ms |

Git-walk cost is *monotone in cursor age*. Discovery cost and a zero-root walk are *flat* in cursor age. Holding the cursor on a walk failure creates a positive feedback loop (held cursor → longer walk → more aborts → held further back) that permanently wedges unattended autopush. Holding on discovery failure or zero-roots cannot.

`walk_session_metadata` takes no `since` cursor (`events.py`, v=2 full inventory). That is *why* holding on zero roots is free: the session walk does not grow with cursor age.

**Walk failures NEVER affect the cursor.** `capture_advances_cursor` is an allowlist on `discovery` only (`complete` / `not-run` ADVANCE; `partial` / `empty` HOLD; absent / malformed / unknown ADVANCE). A denylist would default every future value to HOLD, which is the wedge direction.

**Budget escalation is required, not optional.** When the resolved cursor is older than `WALK_BUDGET_ESCALATE_AFTER` (1 day), escalate the git walk from 250 ms to 500 ms. Without this, the recovery push that HOLD exists to enable drops a repo (251.3 ms / 1 abort) and then advances past it.

**Retention-bounded latest-row lookup.** `resolve_push_cursor` scans `CURSOR_SCAN_DAYS` (90, equal to `EVENTS_RETENTION_DAYS`) and records `git_capture.since` so a gap older than retention is still explicit. Neither alone is sufficient. Fresh install (no rows at all) returning the 30-day floor is the documented first-run state, **not** a degradation — fire the hold/coverage phrases only when an older complete row existed and was chosen over a newer incomplete one. Future / timezone-naive / malformed `ts` cannot move the cursor forward. When `cursor.held` is True on entry and the current push confirms its batch on disk (`cursors_committed`), `events.classify_discovery(capture.root_discovery) == "complete"`, `capture.walk_budget_aborts == 0`, `capture.walk_errors == 0`, and `events.read_git_capture_cache().get("pending_refresh_since") is None` (`cursor_hold_recovered`, Track 149A), every active repository has been walked across the held interval with zero missed commits and the next `resolve_push_cursor` returns `held=False`: `_run_events_tail` does not append `_CURSOR_HOLD_DEGRADATION` to `degradations` and emits only the verbose non-degraded diagnostic `mm: notice: retro cursor recovered from last complete capture`. When any of those conditions is unmet (including `discovery == "not-run"`, which advances the cursor with zero roots walked), `_CURSOR_HOLD_DEGRADATION` is appended and emitted as before.

**Git-walk repository loss is visible.** `walk_git_projects` drops repositories into `skipped` with typed reasons (`budget_abort` / `timeout` / `no_commits` / `git_error` / `raised`). Never interpolate a skip reason into a degradation phrase: git stderr carries branch names and absolute paths onto a synced row. `no_commits` (`rc=128` + "does not have any commits yet") is benign — an empty `git init` directory returns it on every push forever. The session-walk budget flag is named `session_walk_exceeded_budget` so it cannot be mistaken for git-walk loss.

The path-free `_GIT_WALK_DEGRADATION` phrase is `git walk dropped {n} repositories this push. Run mm recapture --dry-run to check current repository failures, then mm recapture 30d to recover the omitted commits`. It contains no `; ` separator. On an attended push whose git walk stopped on budget aborts with `walk_errors == 0` and `pending_left > 0` from `events.count_pending_repositories`, `_git_walk_degradation` returns `git capture catching up ({pending_left} left) — the next attended mm push continues it`; any walk error (`walk_errors > 0`), unknown/zero `pending_left`, or quiet `autopush` caller keeps `_GIT_WALK_DEGRADATION`. Status repeats the current-failures check before its `mm diag` link, and the aggregator's `git_budget` health note remedy in `skills/retro_fleet/aggregator.py` names the same `mm recapture --dry-run` and `mm recapture 30d` commands. Dry-run lists each skipped path via `safe_str` and its typed reason from the in-memory `walk_git_projects` result, labels `no_commits` benign, and links `GIT_WALK_FAILURES_URL` for non-benign skips (`write_push_event` strips `projects[].local_path` and `skipped[].path` via `events.wire_row` before writing to the synced log, and `recapture` estimates `row_bytes` from `wire_row`). The dry-run is a fresh scan on recapture's own walk budget, not evidence about an earlier push: a clean result cannot establish that the earlier capture was complete. Partial recapture gives a same-window retry for Git failures and narrower-window advice for budget aborts; mixed failures show both with separate counts.

Track 124A's two-repository fixture reproduces the loop as budget aborts despite
recapture advancing both cursors: each push still pays for `git log` per repository.
The default cap clears that fixture; the cause on the owner's machines remains unverified.

**`mm recapture [WINDOW]`** explicitly recovers historical intervals beyond automatic retained catch-up and retries persistent failures. Shape: write git-snapshot rows (marked `origin: recapture`, no mm-push) first, then run the ordinary push path. Catch ``SnapshotError`` from that push the same way interactive ``mm push`` does: print that the recapture was written locally but not synced, then the four-part refusal, exit 1, no traceback. A push that succeeds but **holds** an mm-events file because it was still changing (Track 75A, docs/invariants/sync.md "Complete snapshots") also takes the written-locally-but-not-synced exit 1, with the fix `mm push` once the file settles: any held mm-events path blocks, with no intersection refinement, and a held user file does not: recapture prints the push's `Push: N file(s) held.` outcome line just before its `Recapture:` line in both modes, or ahead of a partial run's cause lines (paths with `-v`), because its inner push prints its own detail only with `-v`. Do **not** add a `recapture_requested` disjunct to the substantive-change gate (that re-opens the v0.12.2 phantom-change path). Do **not** route through `_run_events_backfill`. Window is `Nd`, default `30d` (= init backfill), min `1d`, max `90d`. Non-partial runs end with one `Recapture: ... .` outcome line on stdout after the push, history-scope notice and upgrade nudge; `--verbose` / `-v` prints the inner push's own progress and detail, then the window, repository, record-count and size breakdown, before it, and an `mm: notice: ... Run: mm retro-fleet <N>d` line precedes it when the oldest recovered commit falls outside a 7-day retro window. Partial recovery exits 4: stdout carries one line per cause (failed Git walks with their help link, walk budget aborts, discovery incomplete or in error, each naming its own retry), then stderr carries one `mm: error: Recapture incomplete: captured <N> commit record(s) from <walked> of <found> repositories for <since> → <until>.` line and a single final `Run: <command>` (`mm recapture --dry-run` after walk failures, `mm recapture <narrower window>` after a budget abort or incomplete discovery, otherwise `mm diag`). Neither the headline nor the fix is repeated, and no completion outcome line is printed. Zero roots writes nothing and exits 1. Retros window by the COMMIT's date, not by when mm captured it: `mm recapture 90d` produces zero visible change on a `mm retro-fleet 7d` card. `_coverage_floor_from_files` still uses the event filename date by design.

**Recapture walks Git on its own budget (Track 97A).** `events.RECAPTURE_PER_REPO_TIMEOUT_MS` (30 s) and `events.RECAPTURE_WALK_BUDGET_MS` (120 s) are chosen floors, not measurements at the 90-day window. `_prepare_recapture` passes both, read at call time, for `mm recapture` and its `--dry-run`. `walk_git_projects(per_repo_timeout_ms=...)` hands that value to every repository verbatim: no `PER_REPO_TIMEOUT_FLOOR_MS`, no `PER_REPO_TIMEOUT_CAP_MS`, no division by the repository count (the budget formula falls below 30 s above 32 repositories). Autopush and init pass no override and keep their existing budget selection and the 2 s cap (`PER_REPO_TIMEOUT_CAP_MS`), while partitioned attended push extends its git walk budget and per-repo timeout cap by `E = max(0, attended_capture_cap_ms - capture_budget_ms)` (2 s when `attended_capture_cap_ms == capture_budget_ms`, 27 s under the 30 s default cap), pinned by `test_push_and_autopush_walk_budgets_and_cap_are_unchanged`; the push inside a real recapture is an ordinary attended push. Repository discovery runs on `events.RECAPTURE_DISCOVERY_BUDGET_MS` (30 s, Track 106A, read at call time) for `mm recapture`, its `--dry-run` and `mm refresh-identity`, so one run finishes a cold index that attended pushes spread over several. A dry run does not persist, so on a cold index it may spend up to 30 s and keep nothing. When discovery is still `partial` in the last recorded push, `mm status` words its recovery as `Finish repository discovery and recover this machine's last N days: mm recapture Nd`. If 30 s runs out, recapture's "Retry a narrower window" advice is wrong, because discovery is not windowed (declined scope, revisit if any run exhausts it). A repository that still outruns the budget is skipped as before: `timeout` when it alone ran past its 30 s, `budget_abort` when the walk ran past 120 s, with `Recapture incomplete` and exit 4 (preview: `Preview incomplete`, exit 0). The mm lock covers the walk and, for a real recapture, the subsequent row writes and ordinary push; `recapture` releases it in its `finally` block. While that lock is held, `mm push` refuses with the lock message and autopush records `lock-held`. Separately, interpreter shutdown joins any running worker after the lock is released: a `git log` started near the 120 s walk deadline can add about 30 s before process exit, plus its post-log work. This is not a 150 s bound on lock duration or total command time. The walk prints nothing while it runs.

## Provider and tool root probers (Track 102A)

Discovery reads the host records that name a working directory, not only Claude's
project logs. `rootprobes.py` is a leaf (standard library and `token_usage` only)
that owns the record shapes; `events._probe_host_records` owns the index, deadline
and resume protocol, one generic helper for every prober. **No usage reader
changes or is imported** (`test_events_imports_no_host_usage_reader`,
`test_rootprobes_imports_only_token_usage_and_the_standard_library`): a record is
read for its directory alone.

**Registry order and gates.** Canonical precedence is `manual`, `claude`, then
`rootprobes.PROBERS`: `paseo`, `mmm`, `agy`, `muse`, `codex`. Manual roots
always run first. A fresh automatic pass uses that order; an incomplete pass resumes
with later probers so a cold corpus cannot starve them. Duplicate roots use the
first matching prober in canonical order, regardless of resume order. A provider runs under the
consent its usage reader uses: its enabled sync source (`codex`, `muse`, `agy`; an
implicit config adds `codex` when `~/.codex` exists, as `get_sources` does). A
tool runs when its record exists (`rootprobes.installed`): `~/.paseo/projects/projects.json`,
`~/.mmm/items/`. gstack has no prober (census: `repo-mode.json`, `timeline.jsonl` and
`learnings.jsonl` carry no directory).

**Records read** (key names only; every read is bounded and opens the named file,
no symlink, regular files only):

| Prober | Record | Key | Unit and stamp |
|---|---|---|---|
| `codex` | `~/.codex/sessions/YYYY/MM/DD/rollout-*.jsonl`, `archived_sessions/rollout-YYYY-MM-DD*.jsonl` first record, a `session_meta` | `payload.cwd` | live day directory `[dir mtime_ns]`; archived date group `[count, name digest]` |
| `muse` | `~/.local/share/muse/sessions/YYYY/MM/DD/<session>/session.jsonl`, first 16 records | `payload.record.workspace_root` or `payload.record.command.session_metadata.workspace_root` | session, immutable |
| `agy` | `~/.gemini/antigravity-cli/conversation_summaries.db` | `workspace_uris` (`file://` URIs, percent-decoded) | lstat of db, `-wal` and `-journal` |
| `paseo` | `~/.paseo/projects/projects.json` | every item's `rootPath`, archived included | `[mtime_ns, size]` |
| `mmm` | `~/.mmm/items/*.json` | top-level `repo` | item file, immutable |

Recorded and not read: Codex `session_index.jsonl`, `state_5.sqlite` and Muse
`session-index.db` (a versioned, undocumented schema and a WAL read cost more than
the plain files they duplicate), Paseo
`workspaces.json`, gstack-extend `projects.json`.

**Credential neighbours are never opened:** `~/.gemini/antigravity-cli/antigravity-oauth-token`,
`~/.paseo/config.json`. Nothing lists those directories either. A new prober names
its record files exactly; `test_credential_neighbours_are_never_opened` spies on
`open`, `os.open`, `os.scandir` and `sqlite3.connect`. SQLite follows the
Antigravity reader's pattern: `mode=ro`, `immutable=1` only without a `-wal`, a
progress handler on the deadline, a lazy `import sqlite3`.

**The index (`probe_index`, local only).** `GIT_CAPTURE_CACHE_PATH` gains
`probe_index[name] = {"units": {key: [stamp, [roots]]}, "state": {}}`. A unit is
re-read only when its stamp changed (`None` means immutable once read). The deadline
is checked before every unit read; a listing the deadline cut returns the cached roots
and marks discovery incomplete, and vanished units are pruned only after a complete
listing. A unit whose read failed is a completed observation of no directories: a
stamped unit is cached under its stamp, an immutable one is retried next push (a
raised error would mark discovery partial forever on one bad record). Each named
directory is resolved and classified once and only git roots are stored. A cached
root that later stops being a git root is rejected by the registry and stripped from
its unit (`_strip_probe_roots`), with its prior stamp and root retained under
`state.retry_roots[key] = [stamp, [roots]]`. `_probe_host_records` reclassifies
those formerly known roots next push; directories that have never been roots
are never retained for retry. A changed stamp discards this old retry entry.

Listing itself resumes: `rootprobes._listing_entries` retains host-record names,
stat fields, the directory mtime observed before listing, and the next metadata-check position under `state.listing_steps`.
Completed directory steps are reused instead of reopening a costly prefix.
Archived Codex memo entries use that snapshot's mtime, so a directory changed
during a partial listing cannot make old names look current.
`_probe_host_records` holds a complete
`unit_listing` through its reading round, tracks `attempted_units`, and rotates
`unit_after` so unfinished immutable records cannot starve unread units.
`unit_remaining` acknowledges each unit after one attempt; `round_incomplete`
remembers any interrupted reader. Once every unit has had a turn, listing
snapshots and round bookkeeping are cleared even if a reader remains incomplete,
so later records enter the next round. Pending reader progress survives. **Closing round (Track 106A).** A round that ends with
no unit remaining but `round_incomplete` (from this push, or left by an earlier one)
used to cost one more push. `_probe_host_records` now runs its list, order, read and
completion round at most twice per call (nested `run_round(skip)`). The second round
runs only when the first ended with nothing remaining, discovery still incomplete and
the deadline not expired; it re-lists, prunes and orders as usual, and skips every unit
already attempted in this call (a local map of key to the stamp it was read at, nothing
persisted). That attempt counts for the closing round too. Every interrupted read is a
deadline cut and the closing round runs only before the deadline, so a cleanly read record
with nothing to cache (an immutable record naming no directory) does not
hold it open; a skipped unit whose fresh stamp differs from the one it was read at keeps
the round incomplete, so discovery never reads complete over a record it can see changed
(the next push reads it). A unit is therefore still
attempted at most once per call, and a reader that never finishes cannot loop. A
deadline-cut round or listing returns cached roots incomplete as before. Partial listings
never prune old units. Their names identify host records, not working directories.

Large Codex groups resume within a unit:
`state.pending_units[key] = {"stamp": stamp, "reader": {}, "roots": []}`.
`_probe_host_records` accumulates only classified roots; the reader owns its
cursor (`after`, the last Codex filename).
Stamp changes reset this progress. Codex's reader also keeps `waiting` filenames
for empty or unfinished first records and a `retry` flag; `retry_after` resumes a
retry round across deadlines so early unfinished files cannot starve later ones.
After a Codex unit's initial scan, `scan_complete` drops its directory listing
snapshot and retries only `waiting` filenames; a changed unit stamp resets it.
It attempts each file at most once per push, continues to later files, and retains progress for the next
push even after a complete pass. Pending metadata alone is not a deadline error.
Muse streams that end before their 16-record scan finds metadata are retried rather than frozen as empty immutable units.
Codex streams acknowledge a filename only after the
generic consumer has classified that record's cwd (including a negative result).
An interrupted record is replayed; an acknowledged prefix is not. Small atomic
JSON/SQLite results retain a numeric `classified` position in the pending unit;
unclassified working-directory strings are never persisted. Known-root retry
classification has its own `retry_classification` positions. The bounded JSON
read/decode remains a cooperative atomic operation, not an interruptible parser;
classification never starts a new filesystem check after the deadline expires.
JSONL byte caps and deadlines are enforced before the shared reader can drain an
oversized line; discovery does not print that reader's path-bearing notice.
Both state maps lose vanished units after a complete listing. A prober that no longer runs (provider disabled,
tool uninstalled) loses its index on complete discovery. `_normalize_git_capture_cache`
keeps every valid part of `probe_index`; other cache writers normalize, then mutate,
and so keep it. The Codex head scan reads the first 4 KiB and takes `payload.cwd`
from it when `type` precedes `payload` (the current key order); any other shape falls
back to parsing the whole first line.

An incomplete registry pass persists `prober_resume_after` (normalized and merged
by the discovery cache writer), so an early incomplete provider yields a turn to
later providers on the next push. A resumed pass that starts at Codex spends its
whole budget there, so the providers after it run only on the next push. `PROBERS` order and duplicate-source precedence
remain canonical; a complete pass clears the resume cursor. The registry does not
reclassify roots that the current provider already classified in this invocation.
Cached-root validation
for these host-record probers retains only its remaining known roots in
`probe_index[name].state.validation_remaining`; a deadline preserves cached roots in the explicitly partial
result and resumes their validation later, including when resolution itself
crosses the deadline. Resolution failures finish that root's validation turn and
record a typed prober error; they cannot indefinitely exempt other roots from
validation or authorize cursor retirement. Claude keeps its existing
indexed-refresh/completeness contract.

**Measured cost (Track 106A, 2026-11-03, one Mac, 4,097 live and 2,991 archived Codex
rollouts, 1,091 units of a prober Track 116A removed, 422 Claude projects).** Replaying persisted passes on a
scratch copy of the cache at 100 ms: every pass `exceeded`, roots alternating 24 and 6,
because the resume marker alternated Codex-first passes (`manual, codex` only; Codex
spent the whole 100 ms, about 20 ms per cold unit, retiring 2 to 3 of 135 units) with
Claude-first passes (Claude 6 to 17 ms, that retired prober 12 to 68 ms, Codex never reached). The
markers persisted and were never reset: that retired prober's remainder fell 630, 491, 292 and Codex's
135, 133, 131, 128. An unbounded cold pass cost 2.5 to 2.8 s (Codex 1.9 to 2.6 s, that retired prober
0.1 to 0.5 s) and its closing pass 0.1 to 0.4 s; a warm pass costs 0.07 to 0.14 s. Reading
every repository-local email over 24 to 27 roots took 1.0 to 1.7 s of the 5 s gather
budget. Classification of 6,720 cwd strings (706 distinct) is a candidate memo, declined
for now.

**Errors carry no message.** A host-record prober that raises records
`"<name> prober: <ExceptionType>"` only: a message can hold a record path, and
discovery errors reach the events wire. (Claude's and the manual prober keep their
messages.) An unreadable root directory raises rather than reading as empty.

**Working directories stay local.** Paths live in the local cache and local `mm diag`
output (text and JSON). No directory goes on the events wire, and no session is attributed to a
project from its working directory; discovery finds repositories, nothing more.

**A newly found repository needs `mm recapture`.** A root with no repository cursor
walks from the push cursor, so its commits older than that are not collected by the
next push; `mm recapture <window>` collects them
(`test_new_root_walks_from_the_push_cursor_and_recapture_reaches_history`). Discovery
does not pin new roots to a window: that would change capture semantics.

**`mm diag`** labels each root line with the prober that found it; the JSON already
carries `attribution`. Paseo worktrees under `~/.paseo/worktrees/` deduplicate to their
repository by common Git directory, unchanged.

## Host-usage snapshot capture (load-bearing, Track 19A)

The tail publishes the local Codex / Grok Build / Muse / Antigravity readers as one additive
`host-usage-snapshot` row. `hosts/codex.py` and `hosts/grok.py` own the Codex and Grok Build readers;
`host_usage` owns the shared reader kit, other readers and model-family
classification, and `host_registry` owns diagnostic and warm dispatch.
`events.make_host_usage_snapshot` is a pure
constructor; `events_tail._capture_host_usage` owns the timing and the
publication decision. Additive `tokens_by_day` (Track 33A) is `{UTC-day:
DayBucket}` — omit iff `hosts` is empty, otherwise always present, so its
absence is the mixed-fleet version discriminator. A sibling that would be
EMPTY beside non-empty `hosts` is also omitted: that shape is the one every
peer drops as `active_days_mismatch`, under a remedy blaming the writing
machine's mm version, and absence already means "pre-33A peer OR no per-model
data". No `EVENTS_SCHEMA_VERSION`
bump — legacy consumers already skip unknown types.

References below to Grok's retired `updates.jsonl` reader, its private helpers and
its historical measurements describe the pre-v1.11.8 implementation. The
[Track 110A contract](#grok-build-usage-reader-track-110a) governs the current
`usage.json` reader.

**All-or-nothing for FAILURES (premise revised Track 31A, 2026-08-27).**
Sweep-level atomicity is retired. A file/record failure still fails that
whole reader (each reader stays all-or-nothing *internally*). A reader
failure no longer discards the others: the failed reader is dropped from
`token_sources`, listed in additive `degraded_sources` (a subsequence of
`HOST_USAGE_TOKEN_SOURCES`, disjoint from `token_sources`), and named in
the tail's degradation list. A row is omitted only when *no* consulted
reader completed, or the sweep expired before any reader was invoked.
Never publish an undeclared omission. The original argument ("partial
totals are worse than no totals") predates `token_sources`; with per-reader
coverage on the wire, deleting known Codex tokens because Grok failed is
now the less truthful behaviour. An ABSENT row still means "unknown",
never zero. `no_metadata_ledger` stays a silent absence, not a dropped
failure.

**But an ABSENT source is not a failure (premise revised 2026-08-16).** The
original reading treated Grok's refusal as a failure, which meant that merely
having Grok installed made the row unpublishable — forever, on that machine.
Measured live before the revision: `read_grok_usage` returns in 0.039ms and
discarded a complete 6.4B-token Codex scan on every push, while pinning
`mm status` at `degraded` permanently and so destroying that breadcrumb as a
signal for real sync degradation — the exact failure mode the `claude_paths`
guard a few lines away exists to prevent.

`_HOST_ABSENT_REASONS` (today: `no_metadata_ledger`) marks a store that, by
design, holds no metadata-only usage ledger and never will. Grok produces
this on closed-default consent. That reader is dropped from `token_sources`
and the sweep continues. **This is deliberately not keyed on `unsupported`:**
Codex returns `unsupported` for a ledger it cannot attribute, which means
"real usage is here and I could not read it" — that keeps the veto. Getting
that distinction backwards silently under-reports the fleet.

**Host readers are consent-gated.** `HOST_READER_SOURCE_GATE` maps Codex,
Grok, Muse and Antigravity to their source names. Grok selection uses the separate
`grok_consented` verdict from `config.grok_usage_consented`, which also supports
usage-only consent; Codex, Muse and Antigravity require their source enabled.
Unknown inbound names (retired reader names
or a future reader) are retained by the aggregator, not listed here.
`_default_host_readers(sources, *, grok_consented=...)` returns only those.
A user who declined the `codex` source does not get `~/.codex/sessions`
(or the archive, `~/.codex/archived_sessions`) parsed — matching
`_enabled_claude_paths`. Antigravity is a scoped sync source (`type: "generic"`,
syncing `skills/`, `rules/`, `AGENTS.md`, `GEMINI.md` under `~/.gemini/config`)
that also derives `agy-brain` (`type: "agy-brain"`, syncing top-level documents
directly inside each `~/.gemini/antigravity-cli/brain/<conversation>/` folder;
see `docs/invariants/sync.md`).
`HOST_READER_SOURCE_GATE["agy"]` stays `"agy"`.
The callable bound into the sweep passes `read_agy_usage(..., consented=True)`.
The function itself defaults to `consented=False` and does not stat or open
`~/.gemini/antigravity-cli/conversations`. Empty sources must yield no Antigravity reader.
Antigravity gets an `AgentRow` in `skill_link.py` (maintaining `retro-fleet` links under
`~/.gemini/config/skills/`).

**Antigravity SQLite conversations reader (Track 82A).** When consented, `read_agy_usage`
scans `~/.gemini/antigravity-cli/conversations/*.db` using read-only/immutable SQLite opens:
`?mode=ro&immutable=1` when no `-wal` exists, and `?mode=ro` when `-wal` exists, setting
`PRAGMA trusted_schema=OFF`, `query_only=ON`, `cell_size_check=ON`, `mmap_size=0`, and limiting
SQL length to 16 MiB. A hot `-journal` file refuses as `"stale"`. SQLite interrupts via
`conn.set_progress_handler` map to `"deadline"`. Pre-open and post-close fingerprints
(`dev`, `ino`, `size`, `mtime_ns` for main DB and `-wal`) must match (`before_fp == after_fp`);
any concurrent change raises `_ReadFailure("stale", cause="identity_changed")`.
The reader scans `SELECT step_index, step_type, status, metadata FROM steps ORDER BY step_index`:
`step_type` 15 and 23 carry valid token usage (Tag 9 in `steps.metadata`) and are counted alike per `tests/fixtures/host_sessions/agy/CONTRACT.md`'s census.
A completed `step_type in {15, 23} AND status == 3` without Tag 9 increments `usage_less_skipped`.
Any other `step_type` carrying nonzero tokens refuses as `"unsupported"`.
Models are resolved from `gen_metadata.data` Tag 1.3 (`model_enum`) -> Tag 1.19 (`model_slug`).
Turns are deduplicated across DBs by `sha256(f"agy\0{bot_id}")`.
Cached in `~/.config/mind-meld/agy-host-tokens.json` using forensic replacement
`files = staged_files if result.complete else {**cached_files, **staged_files}`.
File entries are reusable only when the cache version, Antigravity format and
`census_host_version` match the current reader; an older or missing census pin
forces a re-read so changed step rules also update cached skipped-step counts.
Full per-DB turns remain in the cache; the wire snapshot is trimmed to
`MAX_BY_DAY_DAYS`. Antigravity models (`gemini-*`) classify as `"agy"` (`host_family()`),
rendered in the `Antigravity` agent row. Verified API pricing (`gemini-4-carbon`,
`gemini-4-argon`, `gemini-4-neon`, `gemini-3.8-flash`) is in `token_usage.py`
(`PRICING_GOOGLE_LAST_UPDATED = "2026-11-25"`).

**Muse terminal ledger (1.x minor, 2026-10-14).** When the `muse` source
is enabled, `read_muse_usage` walks
`~/.local/share/muse/sessions/YYYY/MM/DD/<id>/session.jsonl` plus literal
`subagent/` descendants, regular non-symlink files only, and accepts only
`model_completed` events under a `runtime.session` envelope. The Muse 1.4.14
contract tolerates additive top-level event keys such as
`estimated_prompt_tokens`; nested usage stays closed to
`{input_tokens, output_tokens, cached_tokens, reasoning_tokens,
cache_read_tokens, cache_write_tokens}`, with the first four required.
Missing `cache_read_tokens` defaults to `cached_tokens`; missing
`cache_write_tokens` defaults to zero. `cached_tokens` must equal
`cache_read_tokens`, `reasoning_tokens` is a bounded subset of
`output_tokens`, and counters are disjoint-normalized by the shared
three-term rule, with a nonzero cache write marking the day partial.
Validate the envelope id, recorded timestamp, usage keys and counters before
skipping a zero-token step without a non-empty model. Nonzero steps without
a non-empty string model remain unsupported. The dedup key is the
hashed envelope `id` alone, corpus-wide: not the model (one envelope is one
step, so a repeated id under another model refuses) and not the session dir
(a step restated in a second log counts once). An equal duplicate counts
once, a conflicting one refuses the reader. `goal_usage_attribution`
records restate the same steps and are never read. The private
`muse-host-tokens.json` cache reuses Grok's turns-entry shape and
resume machinery for live logs; it stores hashed keys, model IDs, days and
aggregate counters — never paths, envelope ids, or conversation bytes.

*Muse cost tracks the live window, not the history (load-bearing).* Muse
writes ~100 logs a day, and a reader that revisits every log grows past the
50 ms autopush grace within days. So: (1) an unchanged live log is a
stat-only hit (dev/ino/size/mtime equal; never reopened or fingerprinted);
(2) a `YYYY/MM/DD` directory at least `_MUSE_SETTLE_DAYS` old whose logs
have all been idle `_MUSE_SETTLE_IDLE_NS` freezes into the cache's `frozen`
map — per-day/model totals, partial days, one digest over its logs'
relative paths and stat identities, and `_MUSE_KEY_PREFIX`-hex prefixes of
its step keys — and its per-turn entries are dropped; (3) frozen days are
stat-checked least recently checked first (a `check_seq` pass counter, not
a clock; a just-frozen day is 0 and goes first; newest first among equals)
while their estimated cost (`_MUSE_VERIFY_LOG_COST_S` per log) fits the
budget left after the tail reserve (`_MUSE_TAIL_RESERVE_S` plus
`_MUSE_TAIL_STEP_COST_S` per live step); a day that does not fit is
skipped, and a deadline inside a check stops checking without failing the
pass and sends that day to the back of the queue. With enough budget every
frozen day is re-checked (about 400 ms for 90 days of ~100 logs, measured
on a synthetic corpus); an attended push checks what its share of the
sweep budget allows (500 ms when this was measured, 3000 ms since Track 101A)
and the rest over later pushes, and an autopush checks
what fits; a digest mismatch (a resumed, pruned, moved or new log)
unfreezes that day and re-reads it; (4) every day directory is listed but
only live ones are read, so there is no calendar floor: a frozen day stays
(a few hundred bytes) until its directory is gone, and a session resumed
months later is found by the check. The wire trims to its own most recent
active days. Freezing, checking and eviction commit only with a complete
pass.

*Muse copies count once or refuse (load-bearing).* Cross-log dedup covers
every live log, and a day whose steps are shared with another live day
never freezes. A frozen day keeps its step-key prefixes while a session
still being written (a live day with a log modified within
`_MUSE_SETTLE_IDLE_NS`, or one created later, dated today − 1 at the
earliest, west of UTC) could accept a copy of its steps under the step-lead
rule, and a day freezing past that point stores none; an idle live day
holds no keys open, so a copy pair that stays live cannot pin them; a live
step matching a held prefix unfreezes that day so the dedup sees both
copies. Once its newest step is older than every such session accepts, the
day drops its keys, and a copy of it breaks the step-lead rule: a step
recorded more than `_MUSE_STEP_LEAD_DAYS` before its session directory's
date refuses the reader (`unsupported`, whose generic remedy is
`mm update`; a re-census decides the real fix). Residual: a frozen session
resumed in place that copies another frozen day's history after that day
dropped its keys is not detected. The cache root carries `muse_format`;
a cache without it is rebuilt. The reader clock is `_muse_now`, so tests
pin it.

*Unconsented Muse is not walked.* `mm diag` counts session logs
(`muse_usage_diag(count_logs=True)`) only for an enabled `muse` source;
otherwise `files_on_disk` is null. Healthy `mm status` and recapture use the
cache-only view (`reader_usage_diag`), since the count walks every day
directory. Status counts an enabled Muse or Antigravity reader only when
its cached reason is `deadline`, to report scan progress. `mm status` stats `sessions/` only for
the opt-in nudge, and not at all when `muse` is in `disabled_sources` or
already enabled. No path opens a session log without consent.

The census and fatal-check list are
`tests/fixtures/host_sessions/muse/CONTRACT.md`, bound to
`MUSE_USAGE_CENSUS_HOST_VERSION`. Muse models classify as `"muse"` in
`host_usage.host_family()`, rendered in the `Muse` agent row. The `muse` *file*
walker never opens `sessions/`; the usage reader is a separate consented walk
of `session.jsonl` only. Muse gets no `AgentRow` (it discovers `~/.claude/skills`).

`HOST_READER_DIAGS` dispatches each reader to its own diagnostic and readiness
predicate, including status, recapture's reminder and diag JSON.
Older published `host-usage-snapshot` rows naming a retired reader in `token_sources`,
`partial_sources`, or `degraded_sources` stay readable as they are, with no migration.
(Track 110A restored the Grok reader's slot; see the Grok Build section below.)

**First-success carve-out (Track 21A) — retired from sweep policy in Track 31A.**
The latch's premise was already false (`complete_once` arms on an empty
`updates.jsonl`, i.e. file existence, not content), and making Grok succeed
once would have armed a permanent fleet-wide veto on the next Grok wire
drift. Reader-scoped isolation replaces it. `host_usage.grok_completed_once()`
is kept as a **diagnostic** latch (and so the three
CI-enforced doc citations to it still resolve). `mm status` / `mm diag`
prefer any standing `last_reason`, then this diagnostic latch. Do not reintroduce it as a sweep gate. Warm a warmable reader on a `deadline` in `dropped` (or on the
sweep-level `reader`/`reason` for a pre-any-reader expiry); autopush never
warms. Warm every deadline-dropped warmable reader in reader order, including
uninvoked readers. Pre-invoke sweep expiry declares every reader dropped and
warms every warmable reader. The attended warm IS the retry (Track 63A):
`warm_host_cache_inline(reader=name)` runs through `_capture_host_usage` on a
singleton reader. Only an explicit legacy interactive budget, with neither
`capture_budget_ms` nor `attended_capture_cap_ms`, uses `DEFAULT_READ_BUDGET_S`.
Otherwise the deadline is the shared host-phase cap: three fifths of the
effective attended scan cap (default 30,000 ms, or the capture budget when larger).
Init backfill passes `scan_cap=False` and keeps three fifths of `capture_budget_ms`
(default 5,000 ms; Track 101A moved the host share from half to three fifths).
Retries hold reserves: the retry names are listed first, and under a phase
deadline the k-th of n retries gets `phase_deadline - reserve_s * (n - k)`, so a
slow retry cannot spend the phase a later retry needs (the observed failure was
Codex's retry spending it while Antigravity's got 50 ms). Legacy-only keeps a
fresh `DEFAULT_READ_BUDGET_S` per retry. Merge its
result, including failures, with the first pass's completed readers — a flaky
second-pass read of an already-completed reader must never erase totals
already captured. If
the retry expires before invoking a reader, it emits no reading notice and has no replacement outcome, so
retain the initial deadline declaration.

**Grok terminal skip (Track 31A, partial discharged Track 34A, ignorable keys Track 46A).** A `turn_completed` whose `params.update`
key set, minus `_GROK_IGNORABLE_KEYS`, is exactly `_GROK_REQUIRED_KEYS - {usage}` is a zero-token skip,
counted on the Grok cache as `usage_less_skipped`. `_classify_grok_update` is the
single decision; placing a carve-out at `usage = update.get("usage")`
is dead code. The usage-less path MUST keep working with an ignorable key
present (1 of 229 live records at the 2026-09-04 census). `usage` present-but-not-a-dict stays fatal. `usageIsIncomplete`
is an `is True` identity check (never truthiness) and marks that UTC day
partial; see Coverage states below. An absent `updates.jsonl`
is not an I/O error (`FileNotFoundError` / `NotADirectoryError` → skip;
other `OSError` still `io_error`).

**`token_sources` is therefore per-push, not the constant.**
`events.HOST_USAGE_TOKEN_SOURCES` is the live reader universe and writer tuple. Unknown inbound
names are retained by the aggregator. A row carries the subset that
actually contributed. That is what lets a consumer tell "this host
reported nothing" from "this host was never consulted". A machine with no host
sources enabled still emits a row with `token_sources: []` — absence of the ROW
has to keep meaning "something failed".

**`hosts: {}` is a fact, not a fallback.** A completed scan on a machine with
no host data writes an explicit empty snapshot and emits no notice or
breadcrumb. It is the ONLY empty ``hosts`` shape on the wire, but its meaning
is always scoped by that same row's ``token_sources``: a nonempty list says
those completed sources observed no host data; an empty list says no source
contributed. Neither form is fleet-wide zero. The omission case writes nothing
at all.

**Reader emptiness (65A).** Production capture supplies `usage_days` to
`make_host_usage_snapshot`; it always writes `empty_sources`, possibly `[]`.
The optional argument defaults to None, which omits the key and makes no claim.
Each reader's own `result.hosts` day keys (even all-zero buckets) are recorded
before family merging, retained through the warm retry, and intersected with
the row's `keep` set. No model-family lookup can identify an empty reader.

### Track 20A consumer handoff: complete, coverage-aware snapshots

Track 20A locks this existing writer shape for its future consumer; it does
not add a parser, status row, schema bump, or producer-side validation. A
consumer uses only **accepted** rows and holds one complete, whole-device view
per device.

- An absent ``host-usage-snapshot`` row is no new complete observation. It is
  never zero, never a state update, and never evidence of a specific cause:
  the writer may have been incomplete, legacy, no-op, dry-run, or writing
  init backfill (which has no ``mm-push`` anchor). Do not infer a failure from
  an absent row or correlate it to a later ``mm-push``.
- A complete later row replaces the entire accepted view for that device.
  There is no per-source carry-forward: historically Codex and OpenCode
  merged into one ``codex`` family, and after 36A a legacy peer may still
  emit both, so the wire lacks the source-to-family precision required to
  merge partial observations safely.
- ``ts`` is the snapshot's sole supported ``as_of`` signal. A retained row is
  a last-known-good point-in-time view, not a claim that host state is current.
  Renderers must keep its coverage and ``as_of`` context rather than reducing
  an empty or uncovered row to a bare zero.

**Eligibility is all-or-nothing.** Track 21 accepts a row only when all known
core fields are valid:

- ``v`` is the current event-schema integer, ``type`` is
  ``host-usage-snapshot``, ``ts`` is a timezone-aware ISO-8601 timestamp, and
  ``device`` is a nonempty string. The current short-device-id convention is
  not itself a UUID-format parser requirement.
- ``token_sources`` is an order-preserving, duplicate-free list: known names
  must be a subsequence of ``HOST_USAGE_TOKEN_SOURCES``; unknown names
  (retired or future readers) are retained if they pass the identifier bound.
  A nonempty ``hosts`` payload requires a nonempty ``token_sources``;
  ``hosts == {}`` with ``token_sources == []`` is valid and means no source
  contributed.
- ``hosts`` is either ``{}`` or only canonical, nonempty host-family maps.
  Every key is a real UTC ``YYYY-MM-DD`` date; every bucket contains exactly
  the four ``TOKEN_FIELDS`` as non-boolean integers in ``[0, 2**53]``; and the
  post-cap union contains no more than ``MAX_BY_DAY_DAYS`` days.
- ``active_days`` is derived convenience metadata, not an authority: it must
  equal the sorted post-cap union of UTC-day keys in ``hosts`` exactly.

Unknown additive **top-level** fields are ignored for forward compatibility.
Unknown nested families, malformed days or buckets, invalid known core fields,
or an ``active_days`` mismatch invalidate the whole row; a consumer retains an
earlier accepted row for that device rather than salvaging partial totals.

**Deterministic selection.** For each device, compare accepted rows by parsed
UTC instant and select the greatest. On an exact instant tie, compare the
lexicographically greatest stable compact JSON serialization (sorted keys,
fixed separators) of only the normalized known-core projection: ``v``,
``type``, normalized-UTC ``ts``, ``device``, ``token_sources``, ``hosts``, and
``active_days``. **Neutral** additive top-level fields
(``skills_by_day``, ``offset``/``head``, ``tokens_by_day``, ``partial_days``,
``degraded_sources``, ``partial_sources``) are deliberately excluded from
that core projection, so they cannot change a winner they otherwise leave
semantically unchanged. **Semantic** additive siblings are different:
``counter_semantics`` (Track 35A) changes what the numbers *mean*, so it
participates in ``_sibling_tie_key`` (appended, never prepended). Two
equal-``ts`` rows that differ only in semantics must not select by
encounter order. A clock-backdated row remains older by ``as_of``; JSONL
encounter order is not a safe physical-time signal.

**Counter semantics (Track 35A).** Host readers do not share a counter
schema. Codex CLI and Grok CLI are **inclusive** (``input`` already
contains ``cache_read``; ``cache_create`` is subtracted too, because no
local corpus can prove it is outside ``input``). Claude session jsonl is
**disjoint**. OpenCode was disjoint too; its reader is gone as of v0.12.53.
Semantics is a property of the READER, not the model id — ``grok-4.6``
arrives both ways. Inclusive extractors emit disjoint buckets via
``uncached = input - cache_read - cache_create``. Do **not** call
``_normalize_inclusive_usage`` in ``_add_usage``: that is where readers
converge, and subtracting ``cache_read`` from an already-disjoint bucket
would clamp real billable tokens to zero. The extractor-merge recipe that
once threatened this path (Track 49A under the 2026-09-03 numbering) was
killed on 2026-09-05; what survives is the deferred "Share host-reader
filesystem resume primitives only after measuring duplication cost". A bare
"every current reader is inclusive" assertion still would not survive any
such merge, so keep the qualifier. Malformed inclusive counters
(``cache_read + cache_create > input``) degrade that reader (Track 31A
isolation), not a fabricated zero bucket.

The wire sibling is ``"counter_semantics": "disjoint-v1"``. Key **absent**
means legacy inclusive/unknown. Only that exact string is priceable;
unknown values fail closed. It describes both ``hosts`` and
``tokens_by_day``. Do **not** bump ``EVENTS_SCHEMA_VERSION`` for it, and
do **not** nest it inside ``hosts`` (unknown family keys reject the whole
row). A peer without the marker renders ``—`` for host token columns and
API-list-rate figures, never a number: inclusive counters would be a
ceiling up to ~2x high, the one caveat that points the wrong way.

**Agent economics rendering (1.1).** A snapshot that predates the requested
window contributes no usage to the unified rows: it contains no observation
in that window, so a confident ``~$0`` would be absence-as-zero. An
all-unpriced disjoint row retains its token volume and renders ``—`` for cost
because it has no priced basis; ``cost_unavailable`` in ``MM_HEALTH`` names
the missing basis, with ``unpriced_models`` naming unpriced volume when present.
A partly priced row renders its priced subtotal
with ``≥`` and named ``cost_floor`` causes. The old per-machine economics
table and its row cap no longer render.

### Track 22A consumer: last-known-good inventory

The aggregator is the first consumer of accepted host-usage-snapshot
rows. The acceptor lives in ``aggregator._accept_host_usage_snapshot``,
not in the writer. A complete later row replaces the entire device view;
there is no per-source carry-forward.

The winning row is kept **whole**. ``HostDeviceSnapshot.lifetime_by_family``
is inventory as of ``as_of``. The consumer retains this per-device inventory;
the 1.1 renderer sums its in-window buckets into agent rows and checks for
duplicated ledgers as described in the unified-agents contract below.

**What a day key actually is (corrected TWICE — read both corrections).** The
pre-v0.12.37 wording said "day keys are last-touch lifetime totals", which was
wrong and mis-designed Track 23A. The v0.12.37 replacement described a
CUMULATIVE terminal total per rollout file keyed to that file's last-touch UTC
day, which was accurate for the reader of its time and is **no longer true for
any reader**.

Since Track 32A every reader is per-turn. A day key is *the work actually
recorded on that UTC day*: Codex differences the host's own cumulative counter
between consecutive readings (`hosts/codex.py:_read_rollout` collects `_TurnState`
readings, `_aggregate` keys transitions by `(lineage, previous, current)` and
sums them), Grok has been per-turn since v0.12.47 (`_aggregate_grok` over
`entry["turns"]`). `_aggregate` passes those already-disjoint Grok turns
through without normalizing again; the obsolete `_Terminal` representation is gone. Buckets are therefore additive and
stable: a fixed day's value no longer moves when an old session is resumed.

**Track 32A retired three derived prohibitions.** Retired: "a window
slice over-counts at the recent edge", "active DAYS is a lower bound because
restatement erases the old key", and "never label a column spend". All three
followed from cumulative-with-restatement, which no longer exists. Migration
can still put overlapping history under two device ids. Track 67A replaced
the resulting no-sum rule with a fleet sum plus ``duplicate_ledger`` disclosure;
it did not claim that changing the counter shape made migration impossible.

**Do not compare a window that straddles v0.12.48.** Codex totals before it
double-counted work shared across forked and resumed rollout files — measured at
roughly 55% of the reported figure on a 746-rollout corpus. A trend computed
across that boundary shows a large fake decline.

- **A count of active DAYS under-counts, and is therefore a LOWER BOUND**, for a
  changed reason. Restatement no longer erases the old day key: Track 32A made
  every reader per-turn, so day keys are stable. What remains: a peer on an
  older mm still publishes the old shape, and a machine that never pushed in a
  window contributes no days at all. The unified table's ``Days`` column is an
  observation, never a census; never diff or chart it. Once ``tokens_by_day``
  is always present when ``hosts`` is non-empty, its *absence* is the mixed-fleet
  version discriminator (same pattern as ``skills_by_day`` / ``offset``/``head``).

**Migration remains a disclosure condition.** ``device_id`` lives in local
``config.toml`` while the host stores (``~/.codex/sessions``,
``~/.codex/archived_sessions``, ``~/.grok/sessions``) sit outside every mm sync source. Migrating a home
directory and running ``mm init`` fresh can put copied history under two
device ids. The renderer sums the reported usage and detects matching daily
counter tuples; ``duplicate_ledger`` warns that affected token and cost totals
may include copied history. Matching totals are evidence to inspect, not proof
of migration. A **day-set union** remains unaffected by duplicates.

**Day keys are UTC calendar days; the card header is LOCAL.**
``_render_ascii_card`` builds its date range from ``since.astimezone().date()``
while day keys are UTC, so the two disagree by a full day when the retro runs
late in the evening in a negative-offset zone (verified). The in-window day
filter is an inclusive UTC-date span, hence a strict superset of the instant
window every other card number uses, and its numerator can reach
``window_days + 1``. **Render no ratio against it** — a denominator would
visibly contradict the header. That is why v0.12.37 dropped the denominator
rather than clamping the numerator.

A snapshot cannot have observed activity later than it was taken, but **nothing
enforces that on the wire**: the acceptor validates day-key format and ``ts``
independently and never relates them, so a backdated peer can ship an ``as_of``
before the window WITH in-window day keys (verified constructible). A consumer
must clamp to ``min(until, as_of)`` rather than trusting the property; that also
subsumes the stale case.

Coverage fields are the only honest zero-prevention:
``by_device``, ``consulted``, ``as_of``, ``stale``, ``future_dated``,
``devices_without_accepted_row``, ``rejected``. There is no fleet
``consulted_sources`` union — one Grok-opted-in Mac must not mark the
fleet Grok-covered.

Host totals never mutate ``sessions.tokens_by_model`` or snapshot
``metrics.tokens_total``. Host ``claude-*`` usage does join Claude session usage
in the render-only ``FleetAgentRow`` and shares its cost calculation.

### Unified-agents renderer contract (Track 67A, supersedes 23A)

#### One table, one unit

Claude, Codex and Grok render **identically**: fleet-summed tokens, active
days, contributing machines, estimated cost, top model. The card's `AGENTS`
block and the body's `## Agents` table share that row shape, and comparing the
rows is legitimate — they share a unit, a window, and a counter basis.

The card's `N of M registered machines` scope counts currently registered
machines with observed agent usage. The table's `Machines` column counts
actual contributors: historical Claude session/token/skill data remains after
deregistration, with an `unregistered_devices` health explanation. Do not drop
that usage or reduce its contributor count to make it match the card scope.
When the registry is unavailable, the card counts all observed machines and
omits the denominator.

This replaced a split that had become indefensible. Pre-1.1 the card carried
`MODELS (Claude Code sessions)` (Claude token magnitudes) above `AGENT LOGS`
(Codex/Grok day counts), with a standing prohibition on comparing them, and
the body carried three sections describing one fleet three ways. The split
rested on a claimed asymmetry in what the data could support. There was none:
`CLAUDE_SCOPE` said out loud that Claude's tokens were a "sum of per-machine
inventories, not deduplicated (a migrated home directory can be counted
twice)", while `HOST_SCOPE` refused to sum on that exact hazard. Same risk,
opposite treatment, and the one that got a number was the one whose vendor
also wrote the tool.

#### Summing host tokens, and detecting possible overlap

`_agent_rhythm_view`'s pre-1.1 docstring justified the refusal by asserting
that a migrated home directory yields two device ids with overlapping history
and "the aggregator has no signal that could detect the overlap". Copied
ledger days do provide a signal: their counter tuples can match exactly on
both devices. The signal is not proof. Different model inventories can sum
to the same family/day tuple, and a migrated ledger can subsequently diverge.
Neither a match nor its absence proves whether all retained history overlaps.

`_detect_duplicate_ledgers` (over post-fold host day tuples and separately over
post-fold Claude session `day_tuples`, never mixing corpora) is that signal. It
reports affected FAMILIES, and `format_retro` raises health code
`duplicate_ledger` (including `mm-events` inspection in `remedy` when Claude
sessions trigger it). Probed against a real two-Mac fleet before the change: 14
shared `(family, day)` pairs, zero identical tuples. That probe exercises a
concurrent-use case; it does not establish that false positives are impossible.

Day counts remain a set union and are therefore idempotent under a duplicated
corpus, so possible copied history does not inflate the Days column.
`duplicate_ledger` means the token and cost totals may double-count. Inspect
the named families and devices before deciding whether a device was retired;
do not automatically discard a device or ledger based on equal totals.

#### Superseded-registration folding (registry rule)

An unregistered device ID (absent from the current `mm devices --format json`
registry) whose recorded device name uniquely matches one currently registered
device's normalized name (`_normalize_device_name`, matching
`devices.normalize_device_name`) is a superseded registration of that device.
Name-source precedence is deterministic:

1. Authenticated `retired/<id>.enc` (`devices.read_retirement_records`),
2. Newest non-empty `device_name` on the device's `mm-events` rows
   (`_event_device_names`; newly written `mm-push`, `sessions-snapshot`,
   `host-usage-snapshot`, and `git-snapshot` rows carry additive `device_name`
   without bumping `EVENTS_SCHEMA_VERSION`),
3. Authenticated `manifests/<id>/manifest.json.enc` (bounded by
   `DEFAULT_MAX_FILE_SIZE`, rejecting newer manifest versions, verifying
   `payload["device_id"] == id`, only read when neither 1 nor 2 supplied a name).

`get_unregistered_device_names` reads without prompting and restores
`crypto`'s session and cache even on lookup failure. It checks any configured
fleet fingerprint before decryption. Retirement and manifest reads use
`LocalBackend.get_bounded` with validated storage keys. The read stays inside
the storage directory and enforces its byte limit on the opened regular file.
A retirement record written without a name stores the device ID; that
placeholder is not a name, so the event-row and manifest sources still apply.
The lookup reports why stored names were unreadable: `passphrase` (no
passphrase was available), `passphrase-rejected` (the available passphrase did
not unlock the key header) or `storage`. A stored name outranks the event-row
name, so while the lookup fails any ID left unfolded, named or not and active
or prior-window only, might belong to a registered machine:
`unregistered_devices` and `fleet_changed` carry `names_unavailable` and a
remedy. The retro skill acts on remedies, so every passphrase or keyring step
is the owner's: they unlock the keyring in their own desktop session or run
`mm retro-fleet` from a terminal there, and they check a rejected passphrase
(`mm diag` shows the keyring backend and item). No remedy advises exporting
`MINDMELD_PASSPHRASE`, a plaintext secret every agent subprocess would
inherit. A storage failure is checked with `mm status`.
If `mm devices --format=json` warns that it dropped a registration (unreadable,
or vanished while being read), the readable entries still scope the retro:
counts, host `by_device` and the denominator are unchanged. Nothing folds,
because a partial registry cannot prove a unique match. Each active name match
is listed under `unregistered_devices`, which says the registry is incomplete.
Any blocked match, active or prior-window only, sets
`FleetState.registry_blocked`, so `fleet_changed` names the incomplete registry
too. Both remedies put the `mm devices` step before any stored-name step.
When the name is missing, matches zero
registered devices, or matches more than one registered device (ambiguous),
nothing folds for that ID: Claude retains its usage as today, host `by_device`
keeps it excluded as today, registered-machine counts exclude it, and
`unregistered_devices` in `MM_HEALTH` (plus `unregistered_devices` in
`--dump-host-usage`) names it explicitly. The `MM_HEALTH` lists
(`unregistered_ids`, `ambiguous_devices`) stop at five entries and carry an
omitted count; the forensic dump keeps every ID.

For every `(agent family, day)` on which both a superseded ID and its registered
target report, only the registered device counts (registry rule, never
equal-totals matching). Non-overlapping days reported only by a superseded ID
still count and attribute to the registered target; when multiple superseded IDs
of the same target share a non-overlapping day, only the newest superseded ID
counts. Folding applies to Claude session snapshots (tokens, skills, projects,
active days, `token_devices`), host-usage rows (`superseded_by_device`, scoped
per-model pricing and floor causes via `_windowed_host_by_model_scoped`), pushes
(`devices_with_pushes` and prior-period `fleet_changed`), and every machine
count. Git commit deduplication (`(canonical_remote, sha)`) is unchanged.
Prior-only pushes use the same name resolution for the comparison. Current
activity counts and current fold disclosures retain their own window.
Missing historical Claude detail and degraded historical host coverage stay
visible when they qualify retained usage. Their notes describe the historical
data without asking a retired registration to push again.
Each fold is disclosed in `MM_HEALTH` via `folded_registrations`
(`<machine>: folded earlier registration(s) <old_ids> into <target_id>`) and in
`--dump-host-usage` (`folded_registrations`, `superseded_by_device`,
`unregistered_devices`). Superseded IDs that sanitize to the same display
key receive distinct deterministic aliases in the forensic dump.

#### Row assembly (`aggregate_agent_usage`)

- **Claude** comes from the Claude Code session corpus, not re-bucketed by
  `host_family`. Its `tokens` derive from the same `by_model` map that prices
  it — reading volume from `SessionsAggregate.tokens_input` and cost from
  `tokens_by_model` lets the two drift.
- **Host families** come from `lifetime_by_family` (volume and days, always
  available) and `_windowed_host_by_model` (the priced basis, absent on a
  pre-33A peer). A family keeps its token volume and loses only its cost cell
  when the per-model sibling is missing.
  Missing or rejected detail identifies the contributing machine and preserves
  the acceptor's `detail_reason` when available, so an operator can distinguish
  an older peer without detail from malformed detail that was dropped.
- **Classifier disagreement preserves accepted wire totals.** Before pricing
  a host snapshot, compare locally classified per-model sums with its wire
  family totals for each day and counter. Older snapshots without a `muse`
  or `agy` family retain that family's models under their historical `other`
  bucket for both validation and pricing. Legacy `codex-*` models may share a
  snapshot with `gpt-*` already under `codex`: when the current assignment
  exceeds the wire Codex day/counter totals, keep `codex-*` in historical
  `other`, still checking the combined Other bounds. Accepted wire totals
  stay unchanged. New `codex-*` usage classifies as `codex`;
  `codex-auto-review` retains token/day activity but is cost-excluded and
  omitted from top-model and pricing-extrapolation selection.
  If a local model sum exceeds the
  corresponding wire total, suppress that snapshot's pricing detail rather
  than moving accepted tokens between families or pricing an inconsistent
  basis. Other snapshots can still supply a priced subtotal for the row.
  For a superseded snapshot, reconcile each retained family and day against
  its own wire counters. A displaced family/day cannot suppress pricing or
  add a floor to the retained history.
- **`claude` is a legal host family**, so a host ledger carrying `claude-*`
  models merges INTO the Claude row rather than being dropped. The row means
  "usage of this model family across the fleet". The two corpora cannot
  overlap: `hosts/codex.py` and `hosts/grok.py` read Codex and Grok Build
  ledgers; `host_usage` reads Muse ledgers and Antigravity databases, never
  Claude Code's own session jsonls.
- **`AGENT_ROW_ORDER` is the only label registry.** The pre-1.1 pair
  (`MODEL_FAMILY_ROWS` + `AGENT_FAMILY_ROWS`, with deliberately different
  labels like `Claude (via agents)`) existed so two adjacent card blocks could
  not be confused. With one block that distinction has no referent, and a
  second label set is drift waiting to happen. Keys must equal `_HOST_FAMILIES`.
- **Card machine scope is a device-id union.** Include both contributing host
  devices and Claude session `token_devices`; a machine present in both counts
  once. A Claude-only machine counts even when no host snapshot exists.

#### Floors are per agent, and name their cause

`FleetAgentRow.floor_causes` is the fleet-wide successor to the per-device
cause list `_device_economics_cell` built. Collapsing a per-machine table into
one row must not drop either the REASON a number is a floor or the machine
whose snapshot caused it.

- Causes are attributed **per family**, while naming the reporting machine on
  machine-specific causes. One machine running both readers publishes ONE
  snapshot; a family-blind cause list put Grok's "logs do not record
  per-request prompt sizes" onto the Codex row, which is a claim about a
  different vendor's log format.
- Reader coverage causes (`partial_sources`, `degraded_sources`) apply to
  **all families**, even families this machine contributed no data for. The
  wire carries no reader-to-model attribution, and a failed or partial reader
  cannot establish which families are missing. Do not infer ownership from
  a reader name or from the families that happened to contribute. The simple,
  conservative result is `≥` on every agent's available priced subtotal.
  Each family groups reader causes by `(kind, _reader_display_labels)` across
  contributing machines and formats the affected machine list with
  `_format_coverage_peer_names` (`"<machines>: a host declared totals
  incomplete (<readers>)"` / `"<machines>: a host reader is still catching up
  (<readers>)"` / `"<machines>: a host reader failed (<readers>)"`),
  so two machines with different failed or catching-up reader sets stay distinct while
  machines sharing the same kind and reader set merge into one bounded sentence
  per reader set without crowding `MAX_AGENT_FLOOR_CAUSES`. A reader in
  `degraded_sources` that carries a positive `pending_left` count on that
  snapshot uses the `"catching_up"` kind; degraded readers without a figure keep
  `"degraded"`.
  Only snapshots eligible for the requested window propagate reader causes;
  stale inventory remains available for diagnostics without repricing current rows.
  A superseded snapshot can qualify only the families whose history it
  contributes. A snapshot that contributes zero days adds no reader cause.
  Unusable coverage metadata is the same scope: a snapshot that carries
  `partial_reason` or `degraded_reason` but empty `partial` / `degraded` lists
  still floors every host family, including when that machine contributed no
  in-window usage. An empty reader list is not "no problem"; a healthy peer
  would otherwise render an ordinary estimate.
  Inherent pricing-tier causes remain specific to the models they describe;
  each machine's recorded-token bounds name that machine in the health payload.
- `residual` (the per-day model cap leaving unattributable tokens) is
  genuinely cross-family — `tokens_by_day` day totals are not
  family-partitioned — so it is shared across every family the snapshot
  touched, prefixed with the reporting machine's label (`"<machine>: some
  tokens were not attributed to a named model (the per-day model cap)"`).
  Claude session coverage causes also name the affected peer(s) (`"token
  coverage is incomplete on <machines>"`).
- **Legacy inclusive counters render `—`, never a number.** `counters_known`
  is False when any contributing snapshot lacks `disjoint-v1`. Inclusive
  counters run up to ~2x HIGH: the one caveat that points the wrong way, and
  therefore the one that stays a rendered marker rather than moving into the
  health payload. `legacy_counters` names the affected machine(s) and routes
  its remedy through `_attended_usage_remedy`, citing the attended-capture
  version floor only when registry evidence shows an affected peer last pushed
  below `ATTENDED_USAGE_MIN_VERSION`. Legacy rows skip numeric token/pricing
  and pricing-extrapolation health details as well.
- **Pricing health matches the visible cost cell.** Emit `cost_floor` only
  when the row has a priced subtotal rendered with `≥`. A visible non-legacy
  row with no priced basis renders `—` and emits `cost_unavailable`, retaining
  the reasons and remedies for missing, dropped, or entirely unpriced detail.
  Do not describe an unavailable cell as a priced floor.
- A priced model retained at zero tokens is not a priced basis.
  `_agent_row_cost` returns unavailable unless some non-excluded model has
  nonzero volume under a resolved card (and, when the row is a floor, under a
  non-extrapolated resolved card), so a zero-token priced id or an
  extrapolated-only floor row cannot turn an otherwise unpriced row into `≥$0`.

#### The health payload replaced the Notes section

Machine/model pricing details are bounded by `MAX_AGENT_FLOOR_CAUSES`, with
an omitted-count summary. Full causes remain in the aggregate; the skill-facing
payload must not grow one detail per device without a bound.

`_render_health_block` emits `MM_HEALTH` on the FIRST pass only — the second
pass is the shareable artifact. The body carries at most one italic line.

This is an inversion of responsibility, not a deletion. A program must
pre-render every caveat because nothing downstream can judge; this renderer
feeds an LLM skill that can. The current health-code interface preserves
diagnostic meaning and remedies; it does not promise that every old Notes
sentence survives verbatim. `pricing` provenance (vendor rate dates and URLs) rides
the same payload because a dollar column is uninterpretable without it, but it
is reference material rather than something a reader needs every run.

**Health codes are the interface, not the prose.** `test_docs_routing` walks
every `note(<code>, …)` call and requires the code appear in SKILL.md; reword a
detail freely. Two codes change what a number MEANS and must be called out by
name in the skill: `duplicate_ledger` and `zero_repo_capture`.

#### Machines are named, not hashed

`device_labels` / `device_label` resolve `device_id` to the registry's
`device_name` (set from `socket.gethostname()` at `mm init`), falling back to
the short id. The data was always on the wire and in `FleetState`; the retro
simply never used it, and every table keyed on 8-hex ids nobody can read.
Peer-controlled, so it takes the same `_safe_short` path as any wire string.
When multiple devices share a hostname, their labels include short device IDs
so a health remedy can identify the intended machine.

#### What was removed, and why it is not hiding somewhere

- `## Claude Code activity` — a Claude-only token table, session count, and
  cache-hit ratio. Session count and ephemeral-workspace counts have no
  Codex/Grok analogue; cache-hit ratio is not something the user controls.
- `## Agent activity` — per-machine `(machine, family)` inventory.
- `## API list-rate equivalent (per machine)` — per-machine dollars behind a
  `### Do not sum these values` heading and a five-line marker legend. A
  currency table keyed on unreadable ids that warns you not to add it up is a
  table that should not have been rendered.
- The commit-type mix and burst shape moved to `MM_THEMES_PROMPT`: useful for
  synthesizing a theme, near-useless to read (the mix's largest bucket is
  routinely `other`, and the burst count tracks the commit count).

Machine-level forensics belong in `mm diag` and `--dump-host-usage`.

- **Absence is never silent.** `_agent_coverage_notes` still names the cause
  with a remedy every time the block is quiet: no snapshot yet, no reader
  contributed, all snapshots stale, or nothing active. `token_sources` is
  per-push contribution state, so the second case may mean no source is enabled
  **or** that each selected reader had no attributable local ledger; the
  renderer must state that ambiguity rather than falsely diagnosing consent.
- **Two version floors, two constants.** `SKILL_MIN_VERSION` gates the
  RENDERING machine (below it there is no unified table and no `MM_HEALTH`, so
  a 1.1 SKILL.md reads for surfaces that do not exist).
  `ATTENDED_USAGE_MIN_VERSION` gates a PEER publishing a usable capture and is
  the target for peer-binary upgrades needed for host capture. Local pricing
  upgrades and diagnostics have their own remedies. Conflating these scopes
  sends a fine Mac in a circle.

### Coverage states (Track 34A)

Two additive, omit-when-empty source-name lists travel on the
`host-usage-snapshot` row. The local writer emits duplicate-free subsequences
of `HOST_USAGE_TOKEN_SOURCES`; the acceptor also retains identifier-bounded
unknown names without relaxing the known-name order. The fields have the same
shape and opposite disjointness contracts. **Do not unify them.**

- **`degraded_sources`** (shipped v0.12.47): readers that failed this sweep.
  DISJOINT from `token_sources` (enforced at `events.py` by filtering against
  the contributed set). A failed reader contributed nothing.
- **`partial_sources`**: readers that contributed usable totals, but the host
  explicitly declared those totals incomplete. INTERSECTS `token_sources`.
  A well-meant unification that filters partial the same way as degraded
  silently drops every partial signal. That is the 1-year failure mode.
- **`empty_sources`** (65A): consulted readers with no usage day in this
  snapshot's retained days. A subset of `token_sources`, disjoint from
  `partial_sources`; written even when empty when reader-day evidence is supplied.
  It is neither a lifetime claim nor a classification by model family.
- **`pending_left`** (131A): optional `dict[str, int]` mapping a deadline-dropped
  reader in `degraded_sources` to its remaining unit count (`1..MAX_PENDING_LEFT`,
  where `MAX_PENDING_LEFT == 2**31 - 1` is mirrored between `events` and
  `aggregator` and pinned by `test_writer_model_caps_mirror_the_acceptor`).
  Ordered by `HOST_USAGE_TOKEN_SOURCES` and omitted when empty. The writer
  filters keys to `degraded_sources` (never a contributor or non-degraded reader)
  and requires `type(v) is int and 1 <= v <= MAX_PENDING_LEFT`. The acceptor
  validates `pending_left` three-way after `degraded_sources`: absent → `()`,
  present and valid (`dict` with non-empty string keys that are a subset of the
  accepted `degraded` set and `type(v) is int and 1 <= v <= MAX_PENDING_LEFT`,
  canonically ordered by `degraded`) → `tuple[tuple[str, int], ...]`, and present
  but invalid → drops `pending_left` alone with `pending_left_reason =
  "invalid_coverage"` while keeping the row and `degraded`. `tie_key` excludes
  `pending_left` (coverage metadata does not change row totals); `_sibling_tie_key`
  appends `[[reader, count], ...]` and `pending_left_reason or ""`. In
  `_host_reader_coverage_notes`, degraded readers with a positive `pending_left`
  entry emit ``<Reader> on `<machine>` is catching up (N left)`` via
  `_reader_catching_up_note`, ending with the next attended `mm push` on the
  named machine(s) and "nothing else is needed". Counts are per reader and per
  machine, never summed across readers or machines or added to token totals;
  units are Codex rollouts, Grok Build sessions, Muse session logs and Antigravity
  conversation databases. Entries are bounded at 5 with `(+K more)`, while only
  the remaining degraded readers emit `"failed on the latest push"`.
  `--dump-host-usage` exposes `pending_left` and `pending_left_reason` on each
  device entry. `EVENTS_SCHEMA_VERSION` stays 2: these optional additive fields
  are ignored by older readers, whereas a version bump would reject otherwise
  valid rows on both old and new peers.

**Partial is day-scoped until the writer, then row-scoped.** The Grok reader
carries `HostUsageResult.partial_days` (UTC days that had a `usageIsIncomplete
is True` turn — identity check, never truthiness). Both merges union those
day sets beside `contributed`, never inside `_merge_host_usage_maps` (that
helper never sees reader identity). `make_host_usage_snapshot` intersects
with the same `keep` set `hosts` and `tokens_by_day` use, then reduces to
source names. Coverage fields on the wire are therefore **row-scoped, not
day-scoped**. A future day-scoped coverage map would have to join `keep` in
the same pass; a lifetime source-level boolean would let one incomplete turn
older than `MAX_BY_DAY_DAYS` mark every future snapshot partial forever.

**Cache.** `_validated_grok_entry` persists `partial_days` (possibly empty)
on the Grok cache entry. Pre-34A entries are detected by **key absence** and
re-walked once. Not a `CACHE_VERSION` bump: that constant is shared with the
Codex namespace. Track 46A was retargeted away from an encoding rewrite
(the 25 MB / 100 ms trigger does not fire; measured 4.11 MB / 23.3 ms);
`last_reason` on either cache *root* is independent of that per-file
migration: its absence is documentary, not a discriminator, and never
forces a re-walk of per-file entries. Encoding work stays deferred until
the TODOS trigger fires.

**Acceptor.** Three-way on key presence, never a falsy check, reusing
`_token_sources_subsequence`. Absent = no signal, not a broken peer — do not
nag "too old". Present-but-invalid drops the field, keeps the row, and
records the drop reason so the dump cannot read as "no known coverage
issue". `partial_sources` beside empty `hosts` is rejected as a claim.
`degraded` joins `_sibling_tie_key` (appended, never prepended) so a
degradation cannot make a row win; a malformed sibling MAY change the
winner, which is intended.

65A preserves empty-field presence at its call site, leaving
`_accept_optional_source_list` unchanged for existing consumers.
`_AcceptedHostRow.empty_sources` is None for absent or dropped metadata;
`empty_reason = invalid_coverage` distinguishes a dropped claim. Reject a bad
list, a non-subset of consulted readers, overlap with declared partial readers,
or a mismatch between `hosts == {}` and every consulted reader being listed.
Drop the field, keep the row, and include its reason in local `coverage_invalid`.
Append presence, list and reason to `_sibling_tie_key` after counter semantics.
With absent/invalid metadata, empty hosts still prove every consulted reader
empty; nonempty hosts make no per-reader claim. Local JSON `empty_readers` is
therefore null or an allowlisted, consent-intersected list (possibly empty).
The existing `empty` boolean continues to mean `hosts == {}`.

**The acceptor re-checks BOTH writer contracts against `token_sources`, not
just the pair against each other.** `degraded_sources ∩ token_sources` must
be empty and `partial_sources ⊆ token_sources`; a violation drops that field
alone with `invalid_coverage` and keeps the row. Checking only
`degraded ∩ partial` is not enough — a peer that lists a contributor in
`degraded_sources` makes the card say a reader that plainly contributed
"failed on the latest push", and a `partial_sources` entry outside
`token_sources` claims a reader nobody consulted returned incomplete totals.
Both then route the user to `mm diag` for a reader that is fine, on a surface
whose whole value is that its remedies are true. Found by Greptile on PR #151.

**Git coverage.** `git_capture.since` / `walk_budget_aborts` / `walk_errors`
on `git-snapshot` rows (Track 30A fields, now also attached to the snapshot
row itself). Uncovered `[since, ts]` intervals are clamped to
`_coverage_floor_from_files`. The open interval after a device's latest
capture is not a gap (the next `mm push` covers it). `discovery` in
`DISCOVERY_HOLD` (`partial` / `empty`) does not paint coverage — the cursor
does not advance on those walks either. **But a `partial` capture is still an
OBSERVATION, and the gap loop keys on observations, never on coverage.** The
two maps are separate on purpose: keying on `covered` dropped a held-only
device from the card entirely (no note at all, indistinguishable from a
healthy machine) and clipped `latest_end` to the last *good* capture, hiding
every held push after it — exactly the window `mm recapture` is for. The
trailing clip itself still stands, and is why `latest_end` must come from the
observation map: a held push at T does prove the device reached T. Found by
Greptile on PR #151.

**`DISCOVERY_EMPTY` is the one HOLD value excluded from the observation map**,
and the asymmetry is the whole reason it has a name. `partial` is a LOSS
(budget exceeded, or a prober raised); `empty` is a FACT (a prober ran and
found zero git roots), so there is no history to have missed and `mm recapture`
has nothing to do. Counting it would nag every repo-less Mac on every retro
forever — the idle-Mac false gap in a new costume — and that machine already
gets the zero-repo push note, whose copy is the right one. Do not collapse the
two back into a bare `DISCOVERY_HOLD` test here; the cursor policy and the
gap-reporting policy agree on `partial` and disagree on `empty` on purpose.
A device with no `git_capture` is unknown, never a gap. `origin: recapture` and
`origin: init` rows COVER their interval and are EXCLUDED from the push tally
(`snap_total` / `snap_zero`) — opposite treatment of one field; an absent or
unknown origin still counts (see "Append boundaries and non-push origins"). `walk_budget_aborts` is a budget-exhaustion note, not a gap.
When `walk_budget_aborts > 0` and `walk_errors == 0`, `git_capture` may also
carry `pending_left` (`1..MAX_PENDING_LEFT`): on attended push,
`events.preview_pending_repositories` computes the post-commit pending count in
memory before `write_push_event` so the `git-snapshot` and `mm-push` rows carry
the same figure that `count_pending_repositories` reports after
`commit_repo_cursors`; on quiet push, `_attach_git_pending_left` attaches the
carried figure from `capture-progress.json` without reading the Git capture
cache. `_project_git_capture` accepts `pending_left` only when `type(v) is int
and 1 <= v <= MAX_PENDING_LEFT`, `walk_budget_aborts` is a positive non-boolean
integer and `walk_errors` is the non-boolean integer zero. Malformed progress
drops alone with `pending_left_reason = "invalid_coverage"`; `aggregate_git`
retains each affected device in `GitAggregate.git_pending_left_rejections`,
read by `_dump_host_inventory` and exposed as a list of `{device, reason}` in
`--dump-host-usage`. This diagnostic changes no coverage or commit totals.
`aggregate_git` inspects each device's latest in-window capture in
`git_budget_aborts`: if that latest capture has a positive `pending_left`, the
device enters `GitAggregate.git_catching_up[device] = left` and `format_retro`
emits a separate `git_budget` note (``Git capture is catching up on `<machine>`
(N left) — the latest push stopped on its walk budget ...``). Its remedy is
nothing more than the next attended `mm push` there. Figures are per machine
and never summed. Devices in `git_budget_aborts` whose latest in-window capture
lacks valid `pending_left` keep the existing `git_budget` note naming
`mm recapture --dry-run` to check current repository failures, then
`mm recapture 30d` on the named machines to recover omitted commits.
The diagnostic count remains `git_capture.recorded.walk_budget_aborts`, not a `last_push` key.

**Renderer.** Two host notes and two git notes live in a flat block after
the existing `_agent_coverage_notes` tree (host) and beside the zero-repo
note (git). They aggregate across machines. Failed/partial host notes without
valid progress name `mm diag` on the affected machine inspecting
`host_usage.<reader>`; catching-up notes use the next attended `mm push` above.
Absence of the field produces no upgrade nag.

**Two-tier version floor (64A amendment, 129A evidence gate).**
`v0.12.32` is the first host-snapshot schema
release. `ATTENDED_USAGE_MIN_VERSION` (`v0.14.17`) is the first release that
refreshes usage on every attended push. A converged push below that floor
reports success while doing no capture. Every fleet remedy that calls for a
refresh uses `_attended_usage_remedy`, which gates peer-upgrade advice on
positive registry evidence (`FleetState.devices_known_list[*].last_seen_version`
parsed with `packaging.version.Version` strictly below
`ATTENDED_USAGE_MIN_VERSION`). When a peer's version is unknown, missing,
malformed, conflicting across duplicate registry records, or at/above the
floor, the remedy asks to `"run \`mm push\` on the machine"` (or, for
missing-snapshot notes, names the missing machine(s) and says `"run \`mm push\`
on the machine, or wait for Syncthing to deliver"`). Only when registry
evidence shows a target peer last pushed below `ATTENDED_USAGE_MIN_VERSION`
does the remedy instruct upgrading mind-meld to `v0.14.17+` on that machine,
verifying with `mm --version`, and running `mm push`. That remedy names the old
peers (at most five, then `(+N more)`), whether every target is old or only
some; a mixed group also names the other peers, with the push clause above. No
retro diagnostic says `"Mac"` for a machine. Tag-pinned pipx installs can
remain old after `pipx upgrade`; README supplies the force-install fallback.
Both producer and renderer must upgrade for the init-origin counting fix.

#### Acceptor and schema

- **The rejected breadcrumb counts DEVICES, not rows.** `aggregate_host_usage`
  applies no window filter to rejects (only accepted rows are compared against
  `until`), so one malformed writer 89 days ago would light a row-count
  breadcrumb on every 7d retro until retention reaped the file. Window-scoping
  the rejects themselves is impossible for a `naive_timestamp` reject, where the
  timestamp IS the malformed field.
- **Bound a peer-controlled map BEFORE copying it.** `_copy_day_bucket` checks
  `by_model`'s cardinality and validates each model id *before* allocating the
  copy, and `_accept_tokens_by_day` rejects on day COUNT before entering the
  day loop (the two day sets must match exactly and both have unique canonical
  keys, so unequal sizes can never reconcile — the check is exact and O(1)).
  Copying first and rejecting one line later does the sender's allocation for
  them. Only the row-wide distinct-model count stays in the caller, because it
  is the one bound that needs cross-day state. Found by Greptile on PR #150.
- **The sibling gets TWO reconciliations, and they are different predicates on
  purpose.** A day's four flat counters must EQUAL the sum of that day's family
  buckets across all families — `_add_usage` builds both views in one call, so
  any inequality is corruption or forgery. The nested `by_model` values must
  only be BOUNDED BY (`<=`) that day total. The asymmetry is not sloppiness:
  the writer caps `by_model` at `events.MAX_HOST_MODELS_PER_DAY` /
  `MAX_HOST_MODELS_PER_ROW` and leaves the day totals whole, so a capped
  machine's sibling legitimately under-attributes, and an equality check would
  drop exactly the rows the writer-side cap exists to make deliverable. `<=`
  is still the property that matters — without it a peer can attribute `2**53`
  tokens to one model on a day whose whole family total is 5, and Group 35
  would price it. Reconcile the running sum, not the final one.
- **The by-model cap runs AFTER the day-window trim, never before.** The host
  readers aggregate the WHOLE local corpus with no time bound, so a
  long-history machine carries models on days `max_days` is about to discard.
  Cap first and those models outrank the current day's under the row-wide cap
  and empty its `by_model` entirely — silently, and worst on exactly the
  machines whose per-model data is most worth having. `_copy_tokens_by_day`
  therefore only COPIES; `make_host_usage_snapshot` applies `_cap_by_model`
  after the `keep` filter. A per-day cap masks the naive repro (64 models on
  one day is trimmed to 32 before the row cap sees them), so the shape to test
  is N days each UNDER the per-day cap.
- **`day_total - sum(by_model)` is a RESIDUAL, not a bug.** It is usage the
  writer did not attribute to a shown model. A per-model consumer must carry
  it rather than treat the shown models as the whole day. Do not "fix" the
  gap by pruning day totals to match `by_model` — that would throw away the
  only complete number on the row.
- **The writer caps mirror the acceptor caps and cannot be shared.** `events`
  must not import the skills package, so `events.MAX_HOST_MODELS_PER_DAY` /
  `_PER_ROW` are a hand-copy of `aggregator.MAX_HOST_MODELS_PER_DAY` /
  `_PER_ROW`, pinned by
  `test_events.py::test_writer_model_caps_mirror_the_acceptor` — the same
  mirroring convention `aggregator.MAX_HOST_MODEL_ID_BYTES` already uses for
  `host_usage._MAX_MODEL_ID_BYTES`. The writer-side half exists so a truthful
  local machine can never emit a row its own fleet drops under a remedy string
  that tells the user to upgrade an already-current mm. Selection under a cap
  is by descending bucket total with the model id as an ASCENDING tie-break,
  so two machines reading one corpus emit the same row.
- **A cap that cannot fire is worse than no cap.** An explicit
  `MAX_HOST_MODEL_KEY_BYTES_PER_ROW = 16_384` shipped briefly and was removed:
  at 64 x 256 it was exactly the product of the count cap and the id-byte cap,
  so the count check always fired first and the byte check was unreachable
  while reading as protection. Re-add a byte budget only BELOW that product.
- **The detail quality rank sits STRICTLY below `tie_key`, and that placement
  is what keeps the card version-independent.** `_row_replaces` compares
  `as_of`, then `tie_key`, then `_detail_rank` (valid > absent > invalid).
  `_tie_break_key` projects `hosts` and `active_days` verbatim, so two rows can
  only reach the rank when their family totals are already byte-identical —
  the rank therefore decides which *sibling* survives and can never change a
  rendered `## Agents` number. Put it above `tie_key` and a v0.12.49
  Mac starts selecting a different winner than a v0.12.48 Mac from the same
  synced corpus, which is a cross-version rendering divergence in the product's
  headline claim of fleet accuracy. Do not "simplify" the ordering.
- **Selection must be TOTAL, and the rank is not the last word.** `tie_key`
  excludes the sibling and `_detail_rank` only grades present/absent/invalid,
  so two rows carrying different VALID siblings — or different REJECTION
  REASONS — compare equal all the way down and the winner falls out of
  file-iteration order. `_sibling_tie_key` closes both: it keys on
  `(detail_reason, tokens_by_day)`, because the reason is what the dump renders
  as the user's remedy, so order would otherwise decide whether a peer is told
  `invalid_counter` or `active_days_mismatch`.
- **The HOST acceptor reads `events.EVENTS_SCHEMA_VERSION`**, never a hardcoded
  `2` — both in `_accept_host_usage_snapshot`'s version check and in
  `_tie_break_key`'s normalized projection, so the two cannot disagree about the
  version one of them just validated. With a literal, the first bump would make
  mm reject its own freshly written rows fleet-wide and light the rejected
  breadcrumb everywhere at once.
  **Scoped to the host path on purpose.** `aggregate_sessions` still compares
  against its own local `V2_SCHEMA_VERSION = 2` literal, because the v=1 → v=2
  sessions transition has *semantics* attached (v=1 rows carry delta semantics
  and are deliberately counted as `pre_v2_peers` contributing zero, not merely
  "a different version"). Pointing it at the writer's constant would silently
  reclassify every fresh `sessions-snapshot` on the next bump. If sessions ever
  needs a v=3, that is a migration with its own compatibility decision, not a
  constant swap — do not "fix" the inconsistency by unifying them.
#### Isolation

- **Isolation, pinned by test.** Host snapshots remain separate from
  `sessions.tokens_by_model`, `PriorPeriod`, and `_aggregate_git_period_pair`.
  `aggregate_agent_usage` combines the two corpora only in render-only rows;
  host `claude-*` models join the Claude row. Every row intentionally shares
  `estimate_cost`, `_unpriced_token_summary`, and `token_usage.sum_bucket`.
  Peer validation and tolerant session parsing remain at their respective
  ingestion boundaries, before these shared helpers. Prior-period isolation
  is pinned by
  `test_host_tokens_do_not_reach_prior_period` (replaces the deleted
  `_retro_to_snapshot` pin).
- **No card trends row (Track 24B, closed).** The card remains
  width-constrained at 64 chars,
  and a down-arrow on an artifact you paste into iMessage is public
  self-flagellation. Do not add a trends line to the card.

#### Sum boundaries

The unified renderer sums in-window `lifetime_by_family[family][day]` buckets
across machines and reports duplicate-ledger evidence in `MM_HEALTH`. Day
counts use a set union; rendering any ratio against that inclusive UTC count
remains forbidden. Host per-model keys in `tokens_by_day` are never merged
into the source `sessions.tokens_by_model` aggregate. They join the matching
render-only agent row, including host `claude-*` models joining Claude session
usage. These rows do not become token trends or `PriorPeriod` fields.

#### Forensic dump

``mm retro-fleet --dump-host-usage`` is the forensic hatch. It prints
the inventory JSON and skips the markdown retro. As of v0.12.49 the dump
emits per-model ``tokens_by_day`` and a detail status per device. The card
stays family-only until the **unified-reporting** work lands (cite it by title, not by ID: it was numbered Group 36 when this was written, Group 43 until 2026-09-03, Group 50 until 2026-09-05, Group 55 / Track 55A until 2026-09-06, and Group 58 / Track 58A today; today's Group 36 is the shipped Three-hosts group, today's Group 50 is the shipped terminal-safe recovery warnings group, and today's Group 55 is the unrelated git-environment cleanup). Model ids are sanitized at DUMP time only
(``_safe_short``), never at accept — and because that truncates at 128 chars
while the acceptor admits 256 bytes, two distinct accepted ids can sanitize
to one key. `_sanitize_tokens_by_day` disambiguates with a `~N` suffix rather
than letting a dict-key collision silently drop a model from the one surface
whose job is showing what actually arrived. **Aliases are assigned once per
ROW, over the sorted raw ids** — never per day off insertion order, which
would let `a_b` mean `a/b` on Monday and `a?b` on Tuesday and read as per-day
movement that never happened.

**Equal per-provider deadlines in the initial host sweep (Track 165B).**
`HOST_USAGE_READ_BUDGET_AUTOPUSH_MS` (1000; 750 in Track 149A; 250 before) / `_INTERACTIVE_MS` (3000) set each
enabled reader's equal allowance (`allowance_s = deadline - initial_now`). Every
reader gets its own `start_i + allowance_s` deadline. Its deadline is a
cooperative wall-clock limit and readers can compete for CPU or disk bandwidth.
Under an attended shared host phase, the phase deadline caps each reader's
deadline and readers skip starting once that phase expires. Terminal progress
uses the reader's actual start time when the display switches readers.
Production multi-reader sweeps (`now is time.monotonic`)
run concurrently in a `ThreadPoolExecutor` because every enabled host reader
uses an independent source tree and private `lockedjson` cache, with thread-safe
depth-counted `host_usage._pause_gc()`, copied `contextvars` per worker,
lock-guarded `events_tail.Degradations`, `BaseException` propagation, and
canonical-order result merge. Synthetic-clock unit tests stay sequential unless
they pass `concurrent=True`. Sequential attended warm retries inside
`_capture_host_snapshot` keep an internal `_WARM_RETRY_RESERVE_MS` (300 ms, capped
at `host_budget_ms // (2 * readers)`) per later retry under the shared host
phase. Each retry records its effective cutoff measured from the start of the
host phase, after reserving time for later retries. `accumulate_budget=False`
keeps that allowance in `pushtimings.PhaseTimer` while the measured sweep
and retry durations are added together. Legacy-only independent 5 s warm
retries use `accumulate_budget=True`. The inline warmer reconstructs its
deadline from the remaining duration. A scheduling delay at the handoff can
therefore extend its cutoff, as recorded in [TODOS](../TODOS.md).
`PhaseTimer` is the single timing record for host reads (no duplicate map on
`HostUsageCapture`); `pushtimings.record_push_timings` persists `attended` and
`autopush` runs to `push-timings.json` when there are phases to record. A
failed push can record the phases it reached. Writes are best-effort and
previews skip them. Two halves remain load-bearing for host capture in the
events tail: capture begins AFTER the `walk_done` snapshot (invariant 4) so host time can never trip or
redefine the session-walk notice, and the deadline is FRESH rather than the
walk's leftovers — reusing `deadline` would make the row vanish exactly on the
busy machines where it is most interesting. No UNATTENDED caller may fall
through to `host_usage.DEFAULT_READ_BUDGET_S` (5s), which is 5x a per-provider
autopush allowance (and 20x the 250 ms walk budget) spent on optional analytics. Track 63A's attended warm
publishes its own result through the same reader failure boundary.
`resolve_host_read_budget` owns effective budgets and their `default`/`config`
source: `[retro] host_usage_autopush_budget_ms` defaults to 1000 (100–5000; 750 in Track 149A; 250 before),
`host_usage_interactive_budget_ms` to 3000 (250–5000; 500 before Track 101A).
Both reject bools,
non-integers and out-of-range values; an explicit autopush budget cannot exceed the
capture/legacy interactive ceilings (not the attended scan cap), and when
`host_usage_autopush_budget_ms` is unset `resolve_host_read_budget` clamps the
default to `min(HOST_USAGE_READ_BUDGET_AUTOPUSH_MS, ceiling)`. Capture defaults, tail, init and attended push all use this
resolver. The independent 5-second warm remains a constant when only the legacy
interactive key is configured. Setting either
capture key selects the partition (see "One capture budget" above), retaining
the legacy value as the sweep preference within its host share. With no keys,
attended push uses the 30,000 ms scan cap and init keeps the 5,000 ms capture budget.
Invalid config still stops ordinary sync.

**Same-family day collisions still sum.** Historically Codex and OpenCode
classified GPT models into the same canonical `codex` family, so two readers
could return the same `(family, UTC day)` bucket. The merge sums
`token_usage.merge_usage_bucket` at every level — a shallow update would drop
whichever reader landed first. The same rule applies one level down
on `(day, model)` in `tokens_by_day`. `_merge_warm_retry_capture` fuses both
maps, because a sibling that skipped the warm retry would diverge from
`hosts` on the largest-corpus machines and then be dropped by reconciliation.

**A reader exception is contained in `_capture_host_usage`, not at the outer
guard.** The tail's `try/except` would also discard the git and session rows
already captured and the terminal `mm-push` with them, so an unreadable host
store would cost the retro its real content AND rewind the cursor into a
30-day re-walk on every subsequent push. Reader exceptions normalize to
`unavailable` on that reader and the sweep continues.

**The notice text is a closed vocabulary.** `_host_skip_phrase` names only the
reader and the reason class — never a path, transcript, SQL, model id, or
exception string. Reasons outside `host_usage.Reason` normalize to
`unavailable`. `unsupported` says the reader wrote a record this mm cannot
read; a newer mm **may** read it (`mm update`), or the user can
`mm disable-source <reader>`. A retry alone is not a remedy. Given a cached
upgrade view that is `current` (this mm is the newest release the cached check
knows; never refreshed from any of these surfaces), every surface that prints
or stores an `unsupported` phrase replaces the `mm update` remedy with
`_no_release_reads_clause`: "<Reader> usage not captured: this mm can't read
<Reader>'s current record format, and no newer mm can yet. See `mm diag`, or
<stop step> to stop retrying." It names only reader display names, keeps the
`mm diag` pointer on every surface including diag, and the status verdict reads
`Usage not captured.` followed by it. Each surface gets the upgrade view as
follows: `statusflow.status` reads `upgrade.cached_upgrade_view(config)` once per
command (unguarded), and `statusflow._no_release_readers` turns that view into
the readers given the no-release remedy for both the verdict
(`_usage_capture_remedy`) and the blocker lines (`_host_usage_blocker`);
plain-text `mm diag` reads `cached_upgrade_view` under a `try/except Exception`
guard (while `mm diag --json` reads no view, and its `last_autorun` repeats the
stored autopush breadcrumb as written, as do status's `Last auto-push` line and
plain-text diag's breadcrumb `detail:`, so each shows the view read when the
breadcrumb was stored); attended push capture (`cli._capture_attended_usage`)
and tail degradations — the stored autopush breadcrumb and `mm recapture`'s
tail notice — (`events_tail._run_events_tail`) pass `config` to
`_capture_skip_phrase`, and the `mm init` backfill notice
(`events_tail._run_events_backfill`) computes `no_release_reads` itself; each
reads `cached_upgrade_view(config)` once per permanent skip under a
`try/except Exception` guard without network I/O or cache writes. `attemptlog.run_details` also enumerates both the default
(`no_release_reads=()`) and current-cache (`no_release_reads=(reader,)`) forms
in its closed allowlist, defensively: no current path stores a host-skip phrase
in attempt details. Its callers are `attemptlog.make_run` for attended push and
pull records and `cli.autopush` for the details its diagnostic sink collected.
Attended `mm push` suppresses the tail's host capture (the push inside
`mm recapture` passes no `attended`, so its tail still captures host usage), and
its capture warnings reach `core._sync_diagnostic` as
non-degraded, so the record keeps only the closed `usage capture ...` detail;
the tail emits its host-skip notices as non-degraded, which autopush's sink
drops, so the breadcrumb takes those phrases from `PushResult.events_degradations`
instead. A missing, malformed, contended or
skipped view, a cached newer release, or an exception reading the cached view on
guarded callers keeps `mm update`. `partial` takes
the generic retry sentence naming `mm push` and `mm diag`.
`deadline` states that this push/init's read did not finish inside its budget.
When `left = max(0, files_on_disk - files_cached)` is a positive integer — from
`evidence` on `mm status` / `mm diag`, or from a best-effort
`host_registry.reader_usage_diag(reader, count_logs=True)` lookup in
`_capture_skip_phrase` for an attended, consented capture reader — the pure
`_host_skip_phrase` formatter returns
`<reader> usage catching up (<left> left) — content sync and git/session capture unaffected. The next attended mm push continues it; see <HOST_USAGE_CAPTURE_URL>.`
(for Codex, `<left>` matches `mm diag`'s `host_usage.codex.pending`). When
`<left>` is 0 or either count is unknown, or on a quiet non-evidence caller
(`autopush` / `init`), the fallback branches apply: background failures name
attended `mm push` warming; an attended caller whose warm allowance also
expired gets that fact and an `mm diag` diagnostic; and when that line is not
replaced by the unsupported-reader remedy above, status and diag with
`left == 0` or unknown counts include the last allotted budget, last complete
read and age, and cached/on-disk counts (unknown when unavailable). That remedy
tells the owner to run `mm push` to refresh usage and warm cold readers, and names
`[retro] attended_capture_cap_ms` (host capture and warm retries get three fifths
of it, and it must be at least `capture_budget_ms`) when the last complete read is
over what an attended push allows (without telling the owner to raise
`host_usage_autopush_budget_ms`, because the 1,000 ms per-provider concurrent
default covers ordinary warm reads). That deadline remedy links to
`HOST_USAGE_CAPTURE_URL`, and on diag it does not send the user back to `mm diag`.
On status and plain-text diag, a ready capture with an unsupported reader
replaces a non-permanent line, including a sibling deadline, with the
no-release clause when the view is current, and otherwise with "A consented
reader has an unsupported record format; run mm update before refreshing
usage." The current-view replacement still says `mm diag`. A deadline
is not evidence that a cache is still warming. Attended push replaces the old
`mm recapture 1d` bridge on a converged Mac; it requires enabled, resolved
mm-events and reader consent, but no Git roots. The phrase and the joined breadcrumb
are prose, not a semicolon-delimited schema: the approved retry sentence
contains `; ` too. Nothing parses the detail by that separator. One
degradation is appended per dropped reader.

**Capture progress carry (Track 131A).** Attended capture (`_capture_host_snapshot`
when `warm_host_cache is not None`) counts remaining units once per
deadline-dropped reader via `_deadline_read_evidence` (`reader_usage_diag(name,
count_logs=True)`), stores the map on `HostUsageCapture.deadline_evidence`, and
populates `pending_left` on `make_host_usage_snapshot`. Both `_run_events_tail`
and `cli._capture_attended_usage` pass that same evidence to `_capture_skip_phrase`,
so the printed and published figures have one definition. Unattended capture
never calls `reader_usage_diag(..., count_logs=True)` or either Git pending counter.

`~/.config/mind-meld/capture-progress.json` (`CAPTURE_PROGRESS_PATH`) is
machine-local and never synced. Version 1 shape:
`{"version": 1, "device": "dev-a", "host": {"codex": {"left": N, "saved_at": "<aware UTC ISO>"}}, "git": {"left": N, "saved_at": "<aware UTC ISO>"}}`.
`version` and `device` validate the envelope; each `saved_at` bounds its entry's
age; `host` feeds `_capture_host_snapshot` and `git` feeds `_run_events_tail`.
Writers use `lockedjson.locked_json_rmw(on_contention="raise", retry_intervals=())`
(mode 0600), swallow failures and add no stderr. Previews and inspection never
write it. Every field has these readers:

- `_read_capture_progress` reads through
  `lockedjson.locked_json_snapshot(blocking=False)`. Only matching-device,
  version-1 entries with aware timestamps in `[now - CAPTURE_PROGRESS_MAX_AGE, now]`
  and non-boolean integer `left` in `1..MAX_PENDING_LEFT` survive. The age limit is
  seven days. Missing, unreadable, malformed, wrong-version, wrong-device,
  expired, future-dated, out-of-range and lock-held entries yield empty progress
  with no exception or stderr; entries are checked independently.
- `_record_host_progress` is called after persistent host capture in
  `_capture_event_snapshots` (including init backfill) and
  `cli._capture_attended_usage`. An attended capture replaces `host` with exactly
  its measured positive deadline figures and their new `saved_at`; completion,
  non-deadline failure, unknown/zero progress and readers no longer selected
  remove the old entry. Unattended captures retain only the entries for readers
  dropped with reason `deadline`, without changing counts or timestamps, and
  write only when something clears. `_capture_host_snapshot` normalizes a
  pre-invocation deadline into deadline drops for every selected reader, so
  their quiet carried figures remain. Host progress records the scan independently
  of event append confirmation. A healthy unattended machine never creates the file.
- `_record_git_progress` runs only after a confirmed append (`cursors_committed`).
  An attended push saves `git = {left, saved_at}` when its walk has budget aborts,
  no walk errors and a positive published figure, clearing it otherwise. A quiet
  push clears `git` when its walk has no budget aborts or has walk errors;
  otherwise the entry and its timestamp remain. An unconfirmed append leaves
  Git progress unchanged. Init and recapture Git rows carry no figure.

The hook adds only small nonblocking JSON reads and, when an entry clears, a
best-effort nonblocking write. It never walks directories or counts progress.


### Standing read blockers (v0.14.8)

`last_reason` is the **standing read blocker**: the reason of the most recent
read that did not complete inside its budget, retained until an in-budget
completion, with a permanent reason surviving later incomplete transient failures. It is neither the latest attempt
nor the latest publication outcome. `host_usage.PERMANENT_REASONS` owns
`{"unsupported"}`; `events_tail._HOST_PERMANENT_REASONS` derives from it.
Do not widen the set to `malformed` without evidence and a policy decision.
`PERSISTABLE_REASONS` is `Reason` minus `locked` and `no_metadata_ledger`:
contention is not evidence about the store, and no ledger is source absence.

Both roots carry `version`, `files`, `last_reason`, `last_reason_since`.
Grok additionally carries `complete_once` and `usage_less_skipped`. The shared
`_carry_reason(prior_reason, prior_since, result, now, *, over_budget=False)`
returns the new pair. A complete in-budget read clears both fields. A complete
but over-budget read records `deadline`, retaining `since` only if the prior
reason was already `deadline` with a valid date; this completion proves a
prior permanent blocker is gone. An unchanged permanent blocker
keeps its original valid date across transient failures; a changed reason
gets a fresh date. The date is this version's **first observation of the
current reason**, not the outage start. A migrated or corrupt date is unknown
until the next failing read dates it once. Never infer an earlier onset.

`_cached_last_reason` accepts only the persistable vocabulary.
`_cached_reason_since` accepts a bounded, timezone-aware ISO timestamp and
returns normalized UTC ISO text. Invalid dates never erase valid reasons;
without a valid reason, the date is always None. A version mismatch makes
root metadata absent, like `_cached_files`. **Absence is documentary**:
pre-v0.14.8 Codex roots lack `last_reason`, and both older roots lack `since`,
but absent and null mean the same thing to readers. No `CACHE_VERSION` bump
and no per-file re-walk is warranted.

Failed passes skip the unconditional locked-json write via `_NoCacheCommit`
only when no file was learned AND the validated `(reason, since)` pair AND
the persisted timing evidence are unchanged. Comparing reason alone would
leave migrated blockers undated forever, and comparing the pair alone would
keep a stale `last_deadline_allotted_ms` after the operator raised the
budget. Newly learned files still commit despite an unchanged sticky reason.
Prior metadata is read immediately after acquiring the lock, **before** the
post-lock deadline check. Expiry there skips scanning and carries `deadline`
through the same helper: one write on transition, no repeated rewrites.
Pre-lock expiry creates no cache. A completed-but-overbudget scan keeps its
file cache (including deletion pruning), records `deadline` as its blocker,
and records the last complete read before returning `deadline` to the caller.
Serialization occurs after the final deadline check, so the read budget is
not an end-to-end ceiling. Healthy passes still rewrite the cache (the
pre-existing locked-json default), now with compact JSON in both host caches.
Only these callers opt into `locked_json_rmw(compact=True)`; other caches
retain indented JSON. Both encodings remain readable without migration.

**Track 66A probe (2026-09-21, HEAD a975feb, device 889e42c0).** The real
`_capture_host_usage` → both readers ran against the real corpus (841 Codex
rollouts, 213 Grok ledgers), using copies of both caches; the originals were
unchanged. At a 43 ms budget, reader 0 produced 40 consecutive incomplete
`deadline` passes: after the first, **0 cache writes in 39 steady passes**,
with allowance fixed at 43 ms. Over 2,000 entry-latency samples, p50 was
0.5 µs, p99 0.67 µs, max 8.17 µs; none reached the ≥500 µs needed to flip
integer-ms rounding. The claim that entry jitter prevents convergence was
not reproduced. Complete passes wrote 9/9 after the first, as intended:
completed scans prune deleted files and record `last_complete_*`, including
complete-but-late scans. No reader or cache-write code changed for 66A.
Evidence: `~/.gstack/projects/kbitz-mind-meld/66a-probes/probe_failed_write.py`
and `probe-889e42c0-a975feb.json`; the measurements above are retained here
so the conclusion survives workspace and machine changes.

**Optional cache timing fields (Track 63A, no CACHE_VERSION bump).**
`last_complete_ms` is the reader-entry-to-result-ready time, before cache
serialization; `last_complete_at` is UTC ISO seconds. Every completed scan
writes both, even if late; partial writes carry validated prior values.
`last_deadline_allotted_ms` records `round((deadline - reader_entry) * 1000)`
when a written root carries `deadline` from this pass, carries while that
reason remains, and is removed when the reason clears. Millisecond fields
accept only ints in 0–86,400,000. Date validation matches `last_reason_since`;
invalid or absent values are unknown, never inferred from counts.
The initial sweep starts the enabled readers concurrently. Each gets the
resolved per-provider allowance from its own start time, subject to the
shared phase cutoff where applicable. Defaults are 1,000 ms for autopush
and 3,000 ms for attended push and init. `host_read_budgets` preserves `autopush_ms` for JSON
readers and adds `mode: "per_provider_concurrent"`. Complete passes still rewrite by design.
Diag exposes per-reader cache timings, top-level `host_read_budgets`, and
top-level `push_timings`. Its sweep estimate evaluates `max(last_complete_ms)`
across `_default_host_readers` for the resolved, consented source set (only when
config state is `ok`) against the per-provider `autopush_ms` allowance and lists
each provider's `<ms>/<budget> ms`. This same set
already supplies `host_publication.readers`; only its keys are used, never
coverage values. It excludes cache writes and cannot prove publication.

**Write failure is a separate observation.** `_write_json` returns an
`OSError` in `locked.write_error`; it does not raise into the reader's
handler. Both readers inspect it after the block, print one
`mm: notice: host token cache write failed: <ErrnoName>` without a path, and
return the scan result unchanged. Truncate-before-write can lose the prior
root: the next diag says `missing` (empty) or `unreadable` (partial JSON),
with no blocker line. This is existing forensic-cache behavior; the next
failing read can record the blocker again. Only failures before writing,
such as lock acquisition errors, preserve the old cache. The write failure
itself is a notice, not a persisted reason or a changed scan result.

Status reports any standing reason for both readers; the Codex block requires
its source enabled. Blocker, rebuilding, and warming are a strict `elif`
chain, so a blocker never shares the status line with a count-based retry.
The rebuilding and warming tails append `_usage_capture_remedy`, as does diag's
`codex awaiting re-walk` line, so a current cache uses the no-release clause there.
Healthy Codex stays silent. Diag labels inventory and blocker separately:
`<reader> cache inventory:` and `<reader> usage read blocker:`; readable
healthy caches say `none`, and a valid date renders
`(first observed YYYY-MM-DD UTC)`. Inventory `ready` plus blocker `none`
still does not prove totals were published. Diag reads cache metadata without
opening host logs or requiring a passphrase; Codex counts rollout paths under
both its live and archived roots (see "Archived Codex rollouts" below) and
Grok counts two-level `*/*/updates.jsonl` paths under `grok_sessions_root()`
via `os.scandir` (not `Path.glob`, which swallows scan errors on Python 3.13).
`grok_usage_diag.files_cached` counts entries only in a valid current-version
cache with a `files` map; missing, malformed, version-mismatched or locked
caches return None, never a synthetic zero. A missing sessions root is 0;
`files_on_disk` is None on any scan `OSError`. The text surface is `grok ledgers cached: N of M`, with `unknown`
for either missing count. Grok requests `locked_json_snapshot(blocking=False)`
so contention reports unknown immediately; other shared-snapshot callers
retain the blocking default. No ad-hoc flock path is added to the reader.

Orchestration failures (a reader exception normalized to `unavailable`, or a
sweep deadline before invocation) remain per-push stderr/breadcrumb signals.
A no-op autopush may overwrite that breadcrumb with `success` without
reading either host; a persisted blocker remains visible in status and diag.
Attended push refreshes consented host usage even with no user-content changes;
no-op autopush still performs no host reads. See README "Host usage capture (Codex,
Grok Build, Muse and Antigravity)" for remedies and the three existing deferred-work TODOs.

**`degraded_sources` is additive.** No `EVENTS_SCHEMA_VERSION` bump:
`_accept_host_usage_snapshot` does no key-set check and `_tie_break_key`
excludes unknown top-level fields. The field carries reader names only.

**Tail appends a degradation. Init records no-action capture notices (Track 156A).** Same rule as every other
tail degradation: `_run_events_tail` writes the `mm: notice:` AND appends the
phrase to its returned list, because an unattended hook's stderr reaches
nobody and `mm status` is the only surface the user reads. It is NOT
rate-limited — it describes the CURRENT state, and no-op pushes never reach
the tail at all, so a stale `success` would be the misleading outcome.
`_run_events_backfill` writes neither an `mm-push` row nor an autorun
breadcrumb. During `mm init`, non-deadline host skips and capture failures
still print. The backfill returns no-action
budget/deadline capture notices (`_INIT_BACKFILL_BUDGET_NOTICE`,
`_INIT_ROOT_DISCOVERY_NOTICE`, and `deadline` host-skip phrases) for
`initflow.init` to persist via `attemptlog.write_init_notices`
(`last-init-notices.json`, read by `mm status` and `mm diag` until an
attended push records a capture attempt at or after that timestamp).
`mm diag --json` reports these notices under `host_publication.init_notices`.
After replacement, the section reports `superseded` with its completion
timestamp and an empty notice list.

**Row order.** Tail: git rows, sessions row, optional host row, `mm-push`
LAST (CT-4 unchanged). Backfill: git, sessions, optional host, never `mm-push`.
Attended push captures one host row before building its local manifest, then
suppresses host capture in the activity tail even if that first attempt failed.
`_capture_host_snapshot` owns the single bounded sweep and warm read shared by
attended push, tail and backfill; no duplicated warm path.

**Attended push refreshes usage; previews never capture (64A amendment).**
A real attended `mm push` refreshes consented readers even when user content is
already in sync. `_push_core(attended=True)` resolves sources once under the
mm lock, recovers the prior Grok and Muse sources, then captures before `build_manifest_v2`.
The pure prerequisite check uses the final sources and keeps unavailable custom
mm-events roots distinct from disabled ones. Prerequisites unmet means skip and
continue ordinary content sync. An unreadable config or failed source scan is
still a sync failure; optional capture cannot override it. There is no opt-out
flag, alias or config key. Status, diag and push preview never scan or warm host
usage, append events, fetch an upgrade or write nudge state.

This absorbs T3-B's shared host-only capture, consent, dry-run, unresolved-writer
and autopush requirements. It deliberately **publishes** the row, whereas T3-B
proposed a blocker-only cache probe with no publication. The root-only blocker
probe is unnecessary: every ready attended push captures, not just blocked ones.
`/roadmap` must reconcile T3-B later; this Track does not edit its files.

Budgets are cooperative, not hard timeouts. Content sync follows optional
capture. Both readers can be cold. Lowering `host_usage_interactive_budget_ms`
does not cap the separate warm allowance: only that legacy key, with neither
`capture_budget_ms` nor `attended_capture_cap_ms`, keeps about five seconds of warm
scanning per cold reader. Otherwise host sweep and warm share three fifths of the
effective attended scan cap (default 30,000 ms, or the capture budget when larger).
Init backfill keeps the capture-budget host share (default 5,000 ms total).
Autopush is still change-gated, never warms, and retains its own
quiet error/lock behavior; it is not an equivalent attended no-capture command.

**Publication and content acceptance are independent.** `_capture_attended_usage`
contains exceptions from the whole optional phase, including notices, warming,
snapshot construction, serialization and strict append. A no-row, append failure
or unexpected capture error is recorded, shown with --verbose and continues content sync. The
activity tail cannot retry that failed reader. A successful append retains its
exact day path and row. At `backend.put(manifest_key, ...)`, `PushResult.content_accepted`
is recorded before any later observation/maintenance. `_report_usage_publication`
sets `host_usage_published` only if that row belongs to the accepted file revision,
preserving `as_of` freshness, `attemptlog`, `--verbose`
(`Host usage published (manifest accepted).`), and `mm status`/`mm diag`
receipts even when totals are unchanged; separately, `PushResult.usage_published`
gates `; usage published` on changed published usage totals or queued catch-up
data compared against the prior accepted manifest baseline (Track 171A).
For an already published day, only rows beyond a verified prefix or absent from
its verified prior bytes count. A rewrite can use one bounded decrypt of the
prior blob. If the prior bytes are unavailable, publication freshness is still
reported separately from whether usage changed.
The capture-specific former `on_manifest_accepted` callback is gone; 78A
uses a facts-only result observer at this boundary.

Exit 0 means content sync succeeded regardless of capture outcome; exit 1 means
sync or required maintenance stopped; exit 2 means invalid arguments. Push has
no exit 4. Recapture retains exit 4 for partial Git recovery. A captured row
excluded from a no-op push is warned as unpublished, with content already up to
date. Exclusions and include_dirs are never overridden. Successful reader output
and publication receipts are verbose-only; non-contributing readers share one
verbose diagnostic using `_host_skip_phrase`; non-publication remains in the
receipt/status/diag and is verbose during sync.

**Content gate (64A amendment).** `host_row_appended` and `capture_activity` are
separate facts. When no host row was appended, the existing activity tail stays
enabled for every substantive push, including mm-events-only recovery, internal
selection and internal mtime changes on a no-reader Mac. No capture means no
usage-only mode line. When a row was appended, `capture_activity=content_changed or retro_catchup_pending` (Track 82A).
`content_changed` comprises non-internal byte diffs from one materialization of
`core.iter_content_diffs` (Claude name-only differences removed), forward-only per-source mtime drift, and the symmetric
source-name selection difference minus `MM_INTERNAL_SOURCE_NAMES`. Removed user
sources count. Mtime is independent of `has_mtime_only`, since the host row itself
makes the substantive gate true. A missing/corrupt real manifest makes local
user files new. Upload diffs are recomputed after the activity rescan.

Known limit: a usage-only refresh republishes the complete local manifest, so a
user file whose mtime drifted BACKWARD with identical bytes (which the bare-push
gate ignores) is published at the older mtime, as any content-changing push
already does. A peer holding divergent bytes with an in-between mtime then treats
its own copy as newer instead of recording a conflict. Restoring identical bytes
with an older mtime is rare; carrying the advertised mtime forward would make the
manifest stop reflecting local truth, so it is not done.

A usage-only refresh without pending Git catch-up skips cursor lookup, Git/session walks, identity gathering,
activity rows and token-cache locks; retro push counts and cursor remain unchanged.
It has no activity degradation and writes no autorun breadcrumb. The usage-only
mode line names the unchanged cursor and `mm recapture 30d`; content-changing
pushes use their ordinary summary. `PushResult.content_files` counts user byte
changes; mtime/selection changes can have zero.

The v0.12.2 **count/cursor** guarantee survives; its no-upload behavior changes:
an appended host row normally re-encrypts/uploads the day file, refreshes last-seen
and rewrites the sidecar, even with converged user content. A Track 75A hold defers
the new row's publication and preserves only the accepted prior entry, if any.
Recovery is per invocation:
a later attended push with another appended host row remains usage-only when Git catch-up is complete;
autopush recovery still captures ordinary activity and counts once.

**Maintenance and GC cadence.** Auto-GC is gated on `result.content_changed`,
not total modified files. Usage-only obsolete blobs await the next user-content
push or explicit `mm gc`; no own-manifest decrypt/blob sweep per refresh.
Post-acceptance device/cleanup failures warn without revoking content acceptance,
including failed/skipped captures. GC's own-manifest refusal remains visible
and aborts unless a host row was proven published; only that case can say host
usage was published while GC stopped. Failed attended attempts still run the
update-or-nudge tail once after releasing the lock (an update, or the nudge when
none can run); dry-run never does. Peer corruption/newer metadata cannot veto
own-device collection. Missing own metadata visibly skips only blob collection;
explicit GC still runs local retention. See sync.md's own-device collection rule.

**Capture failures and remedies.** Verbose sync diagnostics (legacy stderr
for other callers) carry
`prerequisites`, `readers` (a row was still written), `no-row`, `capture-failed`,
`append-failed`, `max-file-size`, `not-published: <cause>`, or
`unverified: <reason>`; `push-failed` is
the content-sync stop, an `mm: error:` line with exit 1, followed by its final
`Run: <command>` line. A permanent format failure calls for
upgrade unless the cached upgrade view is `current`, when the no-release clause
above applies; a background deadline can use attended warming, while an exhausted
attended warm allowance needs an honest diagnostic, not a promise to bypass its
own budget. Include/exclude failures name the setting to change. Non-publication
requires proof: config exclusion wins before reading; an absent file in the
accepted manifest is `file-absent`; matching accepted bytes without the row are
`row-missing`. Only that last case calls for JSONL repair with a copy preserved
outside mm-events. The retired `unreadable-row` token must not return.
Missing/unreadable/oversized/changed reads, revision mismatch after acceptance,
and an evidence exception are **unverified**, never proven non-publication.
The literal remedies in `cli._publication_remedy` and the evidence-error warning
point at read-only `mm status`, not another push to verify old bytes. Missing
files additionally explain that the next attended push creates a new row;
oversized lines name the 16 MiB boundary and do not suggest repairing accepted
bytes. `PushResult.host_usage_published` stays False when unverified.
Inspection says automatic refresh is available,
not a daily imperative for an action push already performs.

Capture cadence and publication cadence are separable; the product contract
binds publication to push because manifest acceptance proves local storage acceptance,
not delivery to another Mac. A separate
`mm recapture --usage` was considered and declined; recapture stays Git recovery.
The review measured pushes on 15 of 33 device-days, so cadence limits granularity.
The measured historical miscount was one row in 94; zero observed init-origin
rows. These fixes close a class before it scales, not a claimed larger incident.

**Readiness and coherent remedies (64A).** `config.usage_capture_readiness` is
pure over already-resolved `selected`, `available`, and reader consent. Its five
verdicts are ready, disabled/not configured, unavailable custom root, no-reader,
and unknown (selection is `None` because config was unreadable). Status resolves
once with `strict=True, bootstrap=False`; diag uses `strict=False,
bootstrap=False`. A missing bootstrapable default root is available, and neither
status nor diag creates it. Push keeps its existing strict bootstrap policy
under the mm lock. `usage_capture_remedy` supplies the
prerequisite action. `_host_skip_phrase` requires an explicit readiness keyword;
tail/init pass ready because they resolved the writer and readers already.
Status/diag combine that verdict with current reader consent and permanent
blockers, so an old cache cannot grant consent, a missing folder is not called
disabled, and a screen cannot recommend both upgrade and retry. Unknown config
recommends neither enable-source nor refresh. `host_publication.readiness`
exposes the same verdict without publishing config or creating a receipt.

**Append size and boundaries (64A).** `write_push_event(max_file_size=...)`
serializes the whole batch and delegates the exact byte ceiling (including any
separator) to `flock_append_jsonl(max_bytes=...)` under its existing flock. A
size skip returns `EventAppendSkipped`, distinct from a successful strict Path
or a forensic/empty None. All four emitters pass the configured ceiling. The
tail also records the skip as a degradation; recapture refuses rather than
claiming skipped Git rows were written. Neither host nor activity batches may
create a new over-limit file. A file **already** over the limit (lowered config
or an external writer) still triggers `snapshot_refusal` if previously advertised;
shrink it outside the source, raise the limit or intentionally exclude it.
This guard is not a repair for existing oversize files.

65A enforces the row-to-file day contract: the filename day is the greater of
the current UTC date and every aware batch-row timestamp's UTC date. A clock
rollback larger than the diagnostic margin cannot put a row in a file dated
before that row. Pre-65A rows rely on capture and append sharing the same clock;
the diagnostic margin absorbs ordinary clock skew.

**Append boundaries and non-push origins (64A).** Under its existing flock,
`flock_append_jsonl` reads the last byte through an O_RDWR descriptor and prepends
a newline if necessary. This preserves an intact unterminated row and prevents
a torn suffix swallowing the next valid row. It does not reconstruct damaged
JSON, validate the manifest's source files, or promise successful rollback.
The earlier claim that `_restore_prefix` guarantees a transaction is retracted:
it catches and discards `ftruncate` OSError, so a short append plus failed rollback
can still leave a torn row that a later content push publishes as opaque bytes.
`write_push_event` rejects a git-snapshot batch without an mm-push unless each
Git row carries an origin; host-only batches are valid. Init passes
`GIT_SNAPSHOT_ORIGIN_INIT` through `_capture_event_snapshots(origin=...)`.
The aggregator excludes init and recapture from both zero-repository counters,
while retaining their commits/coverage. Absent or unknown origins still count
(pre-30A and forward fail-open); no schema version bump.

Both the **producing and rendering Macs must upgrade** for the init correction.
Older renderers count the new init origin. Historical unmarked init/refresh
rows remain indistinguishable from legacy pushes until they leave the queried
window or age past the 90-day retention. `mm recapture` cannot relabel them;
published history is not speculatively rewritten.

**When to stop reading host logs (TASTE-1).** Retire the affected host-log reader
when either a second consecutive Grok or Codex release breaks its record format
in a way requiring a census re-pin, or that vendor ships a stable machine-readable
usage command covering per-model token counts for the retained window. On either
trigger, delete the reader rather than repair it and defer to vendor reporting.
Track 36A's OpenCode reader deletion is the precedent. One format break is normal
maintenance; slow reads alone are not a trigger (the configurable budgets address
them). This is the stopping criterion for a subsystem that has consumed roughly
18 Tracks.

**Per-reader outcome labels (65A).** `_capture_attended_usage` reports dropped
readers via `_capture_skip_phrase(attended=True, config=config)`, which formats
them with `_host_skip_phrase`, then partial/absent readers in one
stderr summary. Contributed and completed-empty labels are verbose-only.
`HostUsageCapture.usage_days` replaces the lifetime `empty` field. A reader can
contribute under `other` (for example an unrecognized Codex model id), so reader
names must never be inferred from `host_family()` membership. `host_reader_outcomes`
projects the built or accepted row once for verbose push, the local attempt record,
and status/diag. A trimmed-away partial day cannot keep a reader labelled partial.
`empty` renders as `completed, no usage in snapshot`, replacing the coverage word.
Inspection JSON preserves its existing reader vocabulary; `empty_readers` carries
the separate claim. All displayed names intersect the live allowlist and consent
and go through `safe_str`.

**Local capture evidence (61A).** Status and diag share one filename-scoped,
bounded binary day-file pass for mm-push and host rows. Status uses strict manifest hashing (77A; see sync.md), so it may reread
event bytes but never adds another EventScan parsing pass. Completeness takes
precedence over diagnostic-hash reuse; the I/O cost is unmeasured. The cursor keeps its digest.
Names use
`_safe_device_filename`; row `device` never selects a local file. Cursor
fail-open physical ordering remains unchanged. The CLI injects the aggregator's
actual host acceptance/order selector into events, so events never imports the
skills package. Invalid timestamps, future rows and sibling ties agree with the
fleet consumer. The CLI also injects `_HOST_FUTURE_SKEW` as a per-type day margin.
After either an exists-probe or read error, a selector-ordered type is uncertain
when it has no winner, won in the failing file, or the failing day is on/after
the UTC date of winner `ts` minus the margin. Read `ts` from the projected row,
never the opaque selector key. Margin underflow saturates: every day may matter.
`mm-push` retains filename/line order; an irrelevant old failure cannot poison
current host evidence for 90 days. Host scans that opt into a day margin, and
the push cursor, also open the next UTC day. The writer may name a batch from
a row timestamp one day ahead of a rolled-back clock; the terminal `mm-push`
in that file still advances the cursor when its own timestamp is not after
`now`. A rollback of more than one UTC day can hide the file until the clock
catches up.
`host_publication` contains timestamp/age, allowlisted reader coverage and
publication/attempt states; never hosts, model ids, tokens or peer ids.
The accepted-manifest sidecar proves publication only for matching file bytes.
`recorded_row_revision` returns frozen `(found, digest, reason)` evidence from one
fully exhausted parser pass and compares the requested row after a JSON round-trip.
The parser distinguishes missing before open, unreadable, oversized-line and
changed (including a missing post-read stat). `EventScan.files` stays a 2-tuple;
reasons live in `file_reasons`, and projection passes explicit receipt arguments.
A winning file with a known missing revision renders `unverified (<reason>)`;
other gaps remain unknown. No row means no capture in the retained 90-day window,
not never published. Do not infer an attempt from same-day capture age.
Complete empty scans have a reader in token_sources and hosts:{}; token_sources:[]
means all consulted readers were absent. Status reminds after one day or on
absent/degraded/partial coverage. Fleet notes aggregate snapshots predating the
retro window into one staleness class. Latest-per-device supersession is unchanged.

**Local attended attempt record (65A).** The leaf `attemptlog.py` owns
`sidecar.SIDECAR_DIR / last-attended-capture.json`, resolved at call time, local
only and mode 0600. Every real attended push reaching capture installs a typed
outcome holder before invoking it. All four CLI capture gates test `appended`,
not the existence of that outcome: no-row/prerequisite outcomes must preserve
the ordinary activity walk and cursor advance. The holder records capture-start
UTC `attempted_at`, `row_ts` if appended, separate class/cause, and allowlisted
reader outcomes. A `push-failed` record carries `interrupted`, `storage-error`,
`snapshot-refused`, or `error`; legacy null causes remain readable. Only a
`storage-error` may carry `errno`, an OS errno name or null, extracted through
explicit exception causes without storing paths or messages. Status/diag project
it as `latest_attempt_errno` and render it beside the cause. Older closed-cause
validators reject a new cause as corrupt/unknown without crashing; the record is
local, not a wire-format change. Computed publication verdicts win over `push-failed`; the latter
applies only to a core failure before manifest acceptance. Post-acceptance GC
retains the verdict; evidence exceptions set `unverified: evidence-error` before
printing so stderr and the record agree.

Push writes in its finally, before releasing the mm lock, using mkdir then
`fsutil.atomic_write_bytes(fsync=True, mode=0o600)`. A separate exception guard and
outer finally always release the lock. Pre-rename failure preserves the old file;
directory-fsync failure can follow a successful rename. The notice therefore says
"could not durably record this attended capture attempt …; check mm status" and
does not promise which record survived. Record failure does not change push exit.
Dry-run/autopush never write it. Status/diag perform one bounded plain read with
no lock, creation, normalization or permission changes. Validate aware timestamps
and closed class/cause/reader vocabularies. Missing, unreadable and corrupt files
remain distinct unknown states; there is no busy state.
Missing-record advice preserves the existing readiness guards: append "run mm push"
only when ready and no consented reader has an unsupported record format. Present records show UTC
timestamp/age (including `in the future`) and non-contributing reader outcomes.
For a non-published attempt only, a capture newer than both `attempted_at` and
`row_ts` adds "a later capture has since been recorded". JSON exposes that as
`latest_attempt_superseded` beside the class/cause/time/readers/read-reason fields.

**Reader tolerance: an ordinary Codex shape must never refuse the store.**
One unreadable rollout fails the WHOLE `_scan_codex_root`, and all-or-nothing
then publishes nothing — so the blast radius of a too-strict reader is the
entire feature, on every machine, forever. Measured on a live 452-rollout
Mac before the fix: **167 rollouts (37%) failed** and `read_codex_usage`
returned `unsupported` in 5 ms, having died on the first file. Two shapes are
therefore skipped rather than refused:

- a `token_count` whose `payload.info` is null or absent — Codex's
  start-of-turn marker, present in 33% of rollouts, carrying no ledger;
- a ledger that precedes the first `turn_context` (no model yet). Live sessions
  open this way. **This is now a BUFFER, not a skip** (Track 32A): the records
  are held and attributed to the first model the file names. The old rationale
  ("totals are cumulative, so a later attributable record restates it") died
  with the cumulative reading — under per-turn accounting a dropped prefix is
  gone, measured at 1,557 records across 7 rollouts worth 209,515,399 input
  tokens. A file whose ledgers are ALL pre-context still refuses; the buffer
  must never rescue that case.

The discriminator is empty-marker vs broken-ledger, and it is load-bearing in
BOTH directions. A ledger that was seen and could not be attributed to any
model still refuses (`saw_usage_ledger`), because dropping it would
under-report real usage — pinned by `test_missing_model_before_token_is_
incomplete`. A present-but-non-dict `info` still refuses. A rollout with no
ledger at all contributes nothing to the aggregate (see the `no_ledger` cache
entry below for how it is stored). Post-fix on the same corpus: 440 OK, 15
no-ledger, 0 failures, 6.4B tokens across 37 active days. Pinned by
`test_host_usage.py::TestOrdinaryCodexShapesAreNotRefused`.

**Archived Codex rollouts are part of the same pass.** Codex `thread/archive`
moves a rollout from the date tree to the flat `~/.codex/archived_sessions/`.
Paseo archives on merge, and the Codex app and VS Code can archive too. Before
this, an archived rollout dropped out of the next complete pass, and the
complete-pass REPLACE pruned usage that had already been counted. Census
(Codex 0.160.0, 2026-10-07): 29 archived rollouts on one Mac, all flat, none
compressed. `_iter_archived_rollouts` lists direct children only. It never
recurses or follows a descendant symlink, so a future nested layout would be
missed; re-check this census on a Codex upgrade. `.zst` rollouts (Codex ships
a `rollout_compression` pass) match neither root's `_ROLLOUT_NAME` and stay
unread.

- **One pass, one verdict.** `read_codex_usage()` with no `root` lists the live
  tree, then the archive, into one staged map. The pass is complete only when
  both roots are; otherwise the REPLACE below would prune the unfinished
  root's entries. When the archive existed at scan start, a closing live
  enumeration under the same deadline rejects new paths between inventories,
  including an unarchive that the two initial listings would otherwise miss.
  There is still one cache transaction and completeness verdict. An explicit
  `root` reads that root alone.
- **Missing is different from unreadable.** `_archive_root_exists` uses an
  explicit `stat()` and treats only `FileNotFoundError` as an empty archive.
  Other root errors fail the reader with `io_error` and make diag's inventory
  unknown. Do not use `Path.exists()` here: Python 3.14 suppresses every
  `OSError`, which could turn an unreadable archive into a complete empty pass
  and prune its cached usage. Root symlinks remain allowed and use canonical keys.
- **No new dedup layer.** Copies with shared named turn ids count once through
  `_aggregate`'s lineage keys. A hard link or rename preserves the per-file
  `own` id (`dev:ino:size:mtime_ns`), so it also counts once without a turn id.
  Separate-inode copies without turn ids retain distinct lineages; this change
  adds no content-based deduplication. Cache keys stay per-root, so an archived
  file costs one re-parse under its new key, and the next complete pass prunes
  the old one.
- **A move between listings is not a failure, and the rule is asymmetric.**
  When a live path's `lstat` fails with `FileNotFoundError` and the archive
  listing holds the same filename, the live path is skipped, because its
  archived copy is read in this pass. Every other stat error, a listed archive
  path that vanishes during discovery or reading, and a new live path found by
  closing validation keep today's transient `io_error`. A live-to-archive move
  after the archive listing also fails until the next pass. These ordered
  inventories and per-file checks do not provide an atomic filesystem snapshot.
- **Discovery respects the reader deadline.** Archive discovery checks the
  shared cooperative deadline before each candidate stat. It starts no later
  candidate after expiration; an already-running filesystem call may finish.
- **Closing validation has a measured cost.** A missing archive at scan start
  needs no closing live walk. On one Mac (2026-10-07, Python 3.13.16, disposable
  caches), five warm reads of 1,739 live files had a median total elapsed time
  of 287.004 ms; the default inventory of those files plus 29 archives was
  311.982 ms. Both missed a 250 ms deadline and completed with 500 ms. The
  extra enumeration preserves the planned reverse-move failure contract;
  no budget changes are included here. These are local observations, not a
  performance floor: remeasure on each producing Mac and use the existing
  per-Mac host-read budget when its corpus outgrows the default.
- **Archived rollouts settle in name-dated groups (Track 101A).** Every observed
  archived name starts `rollout-YYYY-MM-DDT…` (all 2,813 on the owner's Mac,
  2026-11-02). `_archive_group_rel` maps such a name to `archive/YYYY-MM-DD`
  and a name with no valid date to no group, so it stays per-file as before.
  Groups live in `settled_days` as records of the live shape (the Track 105A
  memo and slim entries apply to them too), committed and
  rolled back with it, with `dir_mtime_ns: null`: the flat archive's own mtime
  changes on every archival, so only the listed files' `(size, mtime_ns)`
  digest (`_archive_group_digest`, no opens) is verified. The freeze rules are
  the live ones (date at least 2 UTC days old by `_settled_rel_date`, every
  file idle at least 24h, no `pending`, no empty `turn_id`, no `turn_id`
  shared outside the group), so a turn shared between an archive group and a
  live day blocks both. The exact key-set check stays first: an archival into,
  or an unarchival out of, a group evicts it at once. A name's date may be
  local rather than UTC, so a group can sit up to a day off; the 24h idle rule
  still guards freezing. An older mm drops these records (its
  `_validated_settled_days` rejects the `archive/` key) and scans per-file. A
  settled archived rollout changed in place, rather than moved, is caught only
  when its group's rotation comes round. Pinned by
  `test_host_usage.py::TestCodexSettledDays85A` (`test_unchanged_archived_*`,
  `test_changed_archived_*`, `test_new_rollout_with_the_same_name_date_*`,
  `test_undated_archived_name_never_settles`).
- **Diag counts both roots.** `codex_usage_diag` adds the flat archive count to
  `files_on_disk`, with the reader's predicates and no deadline. Otherwise
  cached archived entries would exceed the count and `pending` would clamp
  to 0. A listed archive candidate that disappears makes the count unknown.

Pinned by `test_host_usage.py::TestCodexArchivedRollouts`.

**Track 101A: a slow reader no longer starves the others (2026-11-02).** On the
owner's Mac the attended sweep (500 ms) always expired inside Codex, so
Antigravity and the other readers got the 50 ms grace for 100 to 236 ms reads and the warm
retry spent its half-capture phase on Codex while Antigravity's retry got 50 ms
(`last_deadline_allotted_ms` 50). T1's read-only probe (pipx 1.12.3 interpreter,
a copy of `host-tokens.json`, counts and timings only): the warm Codex read is
820 ms and a read that learns roughly 120 new rollouts in the probe is
1,803 ms; the cache is reused (the warm pass does zero full reads) and
`state: migrating` is only the count of pending rollouts (6,754 cached of 6,838
on disk). The corpus grew 25% in a week (5,481 to 6,838 rollouts), which crossed
the old budget. No reader changed in 1.12.x (`git diff --stat v1.11.20 v1.12.3`
touches none; its one `events_tail.py` change is recapture's git walk). The
exact failure onset and rollout counts between attended pushes remain unverified;
the owner accepted the narrower corpus-growth and learning-cost evidence. The
fix is arithmetic and a reserve, not a reader change: a 3,000 ms attended
default, host reads at three fifths of the capture budget, a reserve of up to
300 ms held for each later attended reader (sweep and warm retries), and
`mm status` naming `[retro] capture_budget_ms`. Track 124A now applies that host share
and the attended remedy to `attended_capture_cap_ms`. At the time of Track 101A,
autopush stayed at 250 ms with 50 ms grace (never warming) because the pre-memoization
740 to 820 ms warm Codex read exceeded any small budget; after Track 105A's
settled-aggregate memoization cut warm Codex reads to 266 ms over 7,536 rollouts
(with Antigravity at 104 ms on `mac-a` and 153 ms on `linux-a` over 500 conversation
DBs), Track 149A raised the autopush sweep default to 750 ms and `HOST_READER_GRACE_MS`
to 250 ms while keeping autopush no-warm; Track 165B replaced that shared sweep
and grace floor with an equal 1,000 ms per-provider deadline run concurrently
across enabled readers (still no-warm).

*Missed days.* A later complete read republishes the days a `deadline` read
missed: readers aggregate the whole local corpus, a row carries its last
`token_usage.MAX_BY_DAY_DAYS` (90) UTC days, and the aggregator keeps each
device's latest accepted row whole. `mm recapture` redoes Git capture only
(`cli.py`), so it cannot. The days do not return when the retro window ends
more than 24 hours before that complete read (`_HOST_FUTURE_SKEW`), when they
are older than 90 days, or when the host deleted its files. Pinned by
`test_host_usage_snapshot.py::test_complete_read_after_deadline_republishes_missed_days`.

*Before and after the archive settle* (same corpus copy, pipx 3.14 interpreter,
alternating, machine load about 12 on 12 CPUs, so compare the call counts and
the pairs): the warm Codex read, `last_complete_ms`, was 1,016 and 807 ms before
and 761 and 740 ms after; archived `_cache_hit` calls fell from 2,871 to 301 and
archived stats from 5,742 to 771 (27 archive groups settled, 2,570 keys). The
per-file part of the warm read stops growing with the archive. The rest still
does: `_aggregate` over 174,304 cached states (about 290 ms), the 11.6 MB cache
load and write (about 190 ms), entry validation of every settled key (it moved
from the loop into the carry) and listing the archive. Track 105A (below)
memoizes settled aggregates and slims settled entries.

**Track 105A: settled Codex records memoize their totals and slim their entries
(2026-11-02).** T1's baseline, read-only (pipx 1.12.5 interpreter, Python
3.14.10, a copy of the owner's `host-tokens.json`, counts, sizes and timings
only, the real cache's size and mtime unchanged before and after): the warm
Codex read held 6,916 `files` entries, 176,211 cached states, 136 settled
records (109 live days, 27 archive groups) over 6,149 keys carrying 151,970 of
those states, and 2,883 archived rollouts on disk. Its phases: `_aggregate`
about 293 to 304 ms in one call over all 176,211 states, cache load about 92 ms
and write about 96 ms for 11,719,626 bytes, validating the settled entries in
the carry about 112 ms, and `last_complete_ms` 808 and 1,106 on two runs at
load about 9 on 12 CPUs. After (same machine, a frozen snapshot of the same
cache, baseline and worktree code alternating, load about 15 on 12 CPUs, so
read the counts and the pairs): the warm read reduces 769 entries and 24,264
states, the unsettled ones, where it reduced 6,918 entries and 176,234 states.

| Warm read, two pairs | 1.12.5 | with the memo |
|---|---|---|
| `last_complete_ms` | 762, 761 | 316, 321 |
| `_aggregate` | 292, 298 ms | 35.7, 35.3 ms |
| cache load | 91, 90 ms | 17.6, 17.5 ms |
| cache write | 96, 96 ms | 23.0, 23.2 ms |
| settled-entry validation in the carry | 112, 113 ms | 1.2 ms plus 5.6, 5.8 ms (slim) |
| cache size | 11,719,626 bytes | 3,464,824 bytes |

The upgrade pass (the first read of the new code over a 1.12.5 cache) reduced
every entry once, in 137 `_aggregate` calls (136 record memos and one over the
unsettled entries), re-parsed no settled file (its 10 full reads and 9 resumes
were live rollouts that had grown since the cache was written, the same as the
baseline's first run), took 786 and 781 ms, and left all 136 records with a
memo and 6,149 slim entries. The reduction, cache load and
cache write no longer grow with archived states, and the cache is a third of its
size. The per-file loop over the 769 unsettled entries, discovery, and the
carry's key-set and digest checks still scale with the corpus. No
`CACHE_VERSION` bump, for the reason above. The cost moved to eviction: a record
evicted by a change, an addition, a removal or a closure violation re-reads its
files in full (its slim entries cannot be a hit), where it was a stat-only hit
before. On 2026-11-02 about 3 archive groups a day could evict, from archive
names and ctimes (40 of 1,931 archivals in 14 days landed two or more days after
their name date; planning probe, counts only). The re-read is deadline-bounded and partial passes keep their
progress; if later diag shows group re-reads overrunning the attended host
share, keeping the memo across a pure addition is a follow-up, not this Track.
An in-place change to a settled file is still caught only when its group's
rotation comes round: the memo adds no new stale window. Pinned by
`test_host_usage.py::TestCodexSettledMemo105A`.

**Cache persistence is DECOUPLED from result validity.** "May this scan be
published?" and "did we learn something durable about individual files?" are
different questions, and conflating them made a large corpus unable to
bootstrap: `_scan_codex_root` discarded its staged entries on any abort, so
every bounded scan re-parsed the same prefix, expired in the same place, and
threw it away — measured as six consecutive scans and **zero bytes cached** on
a 452-rollout Mac. `read_codex_usage` now commits what it staged even when the
result is incomplete. This is sound because each entry is a complete,
fingerprinted parse of ONE stable file, revalidated against dev/ino/size/mtime
plus a head+tail digest before it is ever trusted; partial-across-the-scan is
not partial-within-a-file.

Two rules make it safe, and the older `test_2am_regression_*` pin still holds
for both. A COMPLETE pass replaces the map — that is what prunes entries for
deleted rollouts. A PARTIAL pass must MERGE (`{**cached, **staged}`): replacing
would delete every entry it never reached and the cache would thrash between
prefixes instead of converging, and pruning on a directory listing it never
finished would delete entries for files that were never absent. Entries for
files deleted during a run of partial passes linger until the next complete
pass; they are inert, because aggregation walks the DISK, never the cache. A
failed scan that learned no file and kept the same blocker/date pair escapes
via `_NoCacheCommit` rather than rewriting the file (see standing read blockers above). Measured after the fix: an autopush-only machine converges
in **3 pushes** (264 → 361 → 440 files cached) with no interactive command.

**A day bucket IS a day's recorded work, since Track 32A.** It was not before:
the readers used to report a cumulative total per session file and attribute the
whole thing to the UTC day of that file's LAST record, so a bucket meant
"lifetime totals of every session that last touched this machine on that day",
63 of 440 rollouts landed on a day they did not start, and one day carried 3.4B
tokens because 91 sessions collapsed onto it. Every reader is now per-turn, so
buckets are additive and a fixed day's value no longer decreases between
snapshots. The cross-machine caution below still applies and is not affected by
this change. The only safe consumption is latest-row-per-device as a
point-in-time view; diffing, summing, or charting `active_days` as a time
series all produce wrong numbers. Track 20A locks this contract above, before
Track 21 adds the first consumer.

**The payload is capped at `MAX_BY_DAY_DAYS`, because the readers are not.**
`_iter_rollouts` has no `since` and the Grok walker has no date predicate,
so `hosts` is the machine's LIFETIME activity unless the writer bounds it —
and it would be re-serialized into a synced, content-addressed day file on
every substantive push, growing linearly with calendar time forever. Every
sibling is already bounded (git rows by `since`, `tokens_by_day` by the same
`MAX_BY_DAY_DAYS`, day files by `EVENTS_RETENTION_DAYS`); this row escaped all
three. The cap is applied to the UNION of days, not per family — a per-family
cap would give each host a different window and make cross-host day totals
incomparable — and `active_days` is derived AFTER it, so it can never
advertise a day the payload dropped.

**A ledger-less rollout is cached as identity-only, not skipped.** Caching
nothing for it looks harmless and is not: those files are then re-parsed on
EVERY scan forever, so a corpus whose ledger-less files alone outcost the
250ms budget can never reach a complete pass — the cache is fully warm and the
scan still expires, permanently. The `no_ledger` entry carries identity and
fingerprint ONLY; `_aggregate` skips it (a synthetic model would bucket `""`
into the `other` family) and `_validated_entry` strips any day/model/usage
riding along behind the flag. `_resumable_entry` refuses it too: resuming past
its offset would meet the file's first ledger with no remembered
`turn_context`, and `_read_rollout` would refuse that as unattributable —
turning a file that just gained its first response into a whole-store refusal.
Pinned by `test_uncacheable_rollouts_do_not_block_convergence`.

**The warm is gated on a FAILED bounded attempt AND on the failing reader.**
`warm_host_cache_inline(reader=...)` reads names in `WARMABLE_HOST_READERS`
(today Codex, Grok Build, Muse and Antigravity). Only `deadline` qualifies,
including a reader whose first invocation was prevented by sweep expiry.
A healthy empty scan never warms. Autopush supplies no warm callback.
All four readers continue to converge
through partial cache commits.

`warm_host_cache` is the attended-notice hook only.
`_capture_host_snapshot` runs each retry inside a singleton
`_capture_host_usage` call. That call prints
`mm: reading <reader> usage (bounded by the capture budget)...` only when the
retry reader starts, then calls `warm_host_cache_inline(reader=name)`. A retry
whose deadline has already passed prints nothing. The deadline is at most three fifths
of the effective attended scan cap (default 30,000 ms, or the capture budget when larger),
less the reserve held for later retries. Init backfill keeps three fifths of
`capture_budget_ms` (default 5,000 ms). Only an explicit legacy interactive budget,
with neither capture key, keeps the 5-second warm deadline.
The warm result merges through `_merge_warm_retry_capture(retried_names={name})`.
There is no second bounded read: a completed warm contributes its totals,
empty/partial state is preserved, `unsupported` replaces the first deadline,
exceptions become `unavailable`, and `no_metadata_ledger` silently omits that
reader. Completed first-pass siblings are never re-read or erased.

An attended capture is a one-time refresh. If all readers later fail, no host
row is written and the previous snapshot ages. A later row where another
reader completes supersedes device coverage and may omit the failed reader.
The budget lever is the lasting remedy for a warm autopush read that is too
slow. Scanning is cooperative; an in-flight filesystem call, one full
reduction, or subsequent cache serialization can exceed the allowance.

**Track 63A qualification, 2026-09-17 16:20 UTC, device `3a6c7dc9`.**
Scratch wheel built from the implementation branch using the pipx interpreter;
never installed into the live pipx environment. `sys.version`:
`3.14.7 (main, Aug  5 2026, 10:29:49) [Clang 21.0.0 (clang-2100.1.1.101)]`.
Probes: `~/.gstack/projects/kbitz-mind-meld/63a-probes/` (`mm_codex_budget_probe.py`,
`mm_codex_phase_split.py`, `mm_codex_constant_factor_proto.py`). Full logs and
the extra pre-serialization/cold/GC/differential harness are under
`~/scratch/track-63a/`. Live logs were read-only; every cache write went to scratch.

The baseline (`70abdee`, v0.14.15) missed all three warm 250 ms attempts
(365/377/380 ms end-to-end). The branch completed all three
(194/200/200 ms end-to-end). The phase probe's comparable second warm pass:

| Phase | Baseline ms | Track 63A ms |
|---|---:|---:|
| Cache load | 33.6 | 21.1 |
| Listing | 4.8 | 4.8 |
| Cache key | 11.8 | 9.1 |
| Entry validation | 106.1 | 32.8 |
| Fingerprint | 32.9 | 23.6 |
| Regular-file stat | 2.7 | 4.1 |
| Reduction | 170.1 | 70.1 |
| Cache serialization/write (outside read budget) | 28.2 | 24.8 |
| Total before serialization (approximately, rounded probe total minus write) | 369.8 | 173.2 |

The phase probe retains historical label strings (`2x open`, `indent=2`);
Track 63A actually uses one fingerprint descriptor and compact writes. The
supplied probe's first pass starts from a live-cache copy missing 13 of 1,066
rollouts: 235 ms total, about 211.9 ms before serialization. The uninstrumented
budget probe's first cold-ish pass took 509 ms, still complete within its 5 s
allowance. Filesystem coldness is not controlled by either probe.

A separate pre-write-boundary measurement on **1,066 rollouts / 84,910 states**
recorded three warm 250 ms attempts at **168.26 / 166.66 / 166.90 ms before
serialization**, all complete (196.13 / 194.52 / 194.65 ms end-to-end).
One empty-cache parse was complete at **2,949.68 ms before serialization**
(2,977.14 ms total). The resulting compact cache was 4,040,684 bytes; the
original 1,053-entry cache was 15,870,126 bytes indented / 4,027,507 compact.

The frozen-oracle live-corpus differential was **byte-identical in ordered
JSON**, both validated entries and both aggregate maps plus unattributable
days. With cyclic GC paused in both versions, validation was 68.82 → 32.60 ms
and reduction 139.81 → 70.09 ms. The unit harness also runs 200 seeded corpora,
explicit fork/resume/re-emission/zero/malformed/Grok fixtures, and tampering.
`tests/_host_usage_oracle.py` is copied verbatim from the shipped contract;
when that contract intentionally changes, delete and re-freeze it from the
new release. Never import the implementation into the oracle.

The reader's GC pause measured **242.42 / 236.62 / 231.13 ms enabled** versus
**165.67 / 165.85 / 166.27 ms paused**, before serialization (median saving
70.77 ms). This is an interpreter-specific result on Python 3.14.7; CI's
Python 3.13 must not be assumed to have the same saving. The context manager
restores the caller's GC state on return, Exception and KeyboardInterrupt.

**Cooperative reduction bound:** `_aggregate` has no deadline check. It runs
one complete reduction before the existing post-scan check can refuse a late
result. The measured phase reductions were 69.3–70.7 ms on this corpus; that
is the measured overshoot component, not a universal ceiling as data grows.
A complete-but-late read still prunes its cache and records timing/deadline.
The budget lever ships, so these measurements document headroom rather than
gate merge. Remeasure on each producing Mac/version before changing its budget.

**Tests must never read a real host store.** `conftest._isolate_host_usage`
redirects every reader root (Codex live and archived, Grok, Muse, Antigravity) and all four
caches per test; tests needing data monkeypatch the reader functions. Without
it the suite's result would depend on which agents are installed on the machine
running it — a developer
with `~/.grok/sessions` would see the healthy-tail control pin in
`test_silent_failure_contract.py` fail locally while CI stayed green.

## Init-time event backfill (v0.11.8)

`_run_events_backfill(config, sources, device_id)` runs at the END of `mm init`, AFTER `_register_and_save` and `_ensure_retro_skill_links`. Closes the gap between init and first push: retro-fleet works immediately on a fresh install instead of being empty until the first `mm push` (or autopush hook) fires. Init explicitly resolves sources with `get_sources(config, bootstrap=True)` BEFORE the call, creating the default root at 0700; the backfill writer creates `events/` only when it has rows to append.

**No `mm-push` event by design.** The backfill writes `git-snapshot` rows marked `origin: init`, `sessions-snapshot` rows, and the optional host snapshot. The init origin excludes Git rows from the zero-repository push counters as well as omitting the actual push row (64A). Two consequences:

1. **Push counts stay honest.** An init-counted-as-push would inflate the per-window mm-push count in every fresh-install retro by exactly 1. A "1 more than expected" lie everywhere is worse than the trade-off below.

2. **Cursor stays at "no prior mm-push".** The first real push's `resolve_push_cursor(...).since` is `now - 30 days` again, so the push re-walks the same 30-day window. Aggregator dedups via `(canonical_remote_url, sha)` so retro output is identical; cost is one extra ~500ms `git log` walk on the first real push, paid once per machine.

**Idempotent at the aggregator layer.** Commits dedup by `(canonical_remote_url, sha)`; sessions latest-wins per `(device, source_root, claude_dir)`. Re-running init (or invoking the backfill twice for any other reason) produces the same retro output, only slightly larger events files.

**`mm-events`-resolved gate, mirrored from `_run_events_tail`.** A user who disabled mm-events per-machine (`disabled_sources: ["mm-events"]`) gets a silent no-op — no events dir created, no rows written. Same gate covers fresh installs (mm-events auto-included via `MM_INTERNAL_SOURCE_NAMES`), un-migrated upgraders (no mm-events source in config → no-op), and explicit opt-outs uniformly.

**Forensic-only on failure.** Same `try / except Exception` wrapper as `_run_events_tail`; failures emit `mm: notice: events backfill failed: <type>: <safe_str(msg)>` to stderr. Init proceeds. A budget overrun (`_INIT_BACKFILL_BUDGET_NOTICE`), root-discovery budget hit (`_INIT_ROOT_DISCOVERY_NOTICE`), or `deadline` host-usage skip is returned from `_run_events_backfill` and persisted to `last-init-notices.json` (never printed during `mm init`), while partial events written so far stay on disk; `mm status` and `mm diag` display those recorded notices until an attended push records a capture attempt at or after the init record's `completed_at`.

**No init-time subcommand, no marker.** Init backfill stays automatic. `mm recapture [WINDOW]` (Track 30A) is the explicit recovery verb for already-orphaned intervals; it is a git-only primitive, not a wrapper around this backfill (backfill also force-refreshes identity and warms the host cache, and returns the list of no-action notices).

## Sessions snapshot v=2 full-inventory (load-bearing, v0.11.0)

This walk is Claude-only. Codex rollouts and Grok session directories are
not a metadata-only project ledger; their encoded cwd is a path and does
not go on the wire. Do not extend `walk_session_metadata` to those trees
to chase host parity. Usage interchangeability is Groups 18/21/22/23;
see `docs/archive/host-parity.md`.

`EVENTS_SCHEMA_VERSION` bumped 1 → 2 in Group 8. Pre-v0.11.0, `walk_session_metadata` filtered jsonls by `mtime >= since_ts` — each snapshot was a DELTA. Naive sum of v=1 snapshots double-counted any chat that was touched across pushes; latest-only-wins undercounted by losing prior windows. Codex outside-voice review caught the trap during `/plan-eng-review` for Group 8 (cross-model tension #1).

v=2 sessions-snapshot is FULL INVENTORY: every jsonl in the projects tree is counted regardless of mtime. The aggregator picks the LATEST v=2 snapshot per `(device, source_root, claude_dir)` — produces an accurate point-in-time sessions count for the rendering machine's view of the fleet. mm-push and git-snapshot rows keep delta semantics (commits since last push, dedup-by-sha aggregator side); only sessions-snapshot semantics changed.

**Mixed-fleet transition rule.** A retained v=1 sessions row records pre-v0.11.0 delta semantics, not the peer's current binary. The aggregator omits its session total and reports `sessions_incomplete` in `MM_HEALTH`; its refresh remedy follows the registry-evidence rule above. A new v=2 capture supplies usable totals; the legacy health marker remains while a v=1 row is in the requested window.

**No `since` parameter.** `walk_session_metadata(claude_dir, *, deadline_monotonic=..., token_cache_files=..., persist=...)` takes no `since` parameter because v=2 scans the full project inventory on every call.

**`source_root` field on `SessionMetadata` (load-bearing, post-v0.11.2 Group 8 hotfix).** Every `SessionMetadata` carries a `source_root: str` field equal to `str(claude_dir)` from the `walk_session_metadata` caller. The aggregator keys on the 3-tuple `(device, source_root, claude_dir)` instead of the original 2-tuple — pre-fix, two configured `type: claude` source roots that both contained a project encoded as e.g. `-Users-user-Documents-foo` silently overwrote each other in `latest`. The schema change is additive (`SessionMetadata` is `TypedDict, total=False` — old readers ignore unknown fields, new readers default missing field to `""`), so no v=3 bump.

**Coalesce pass for the rollout window.** Pre-fix records on synced storage have no `source_root` field (treated as `""`); post-fix records carry the populated path. During the rollout window both shapes coexist for the same project. `aggregate_sessions` runs a coalesce pass between the latest-per-tuple population and the `last_session_at` filter that drops `(device, "", claude_dir)` keys when `(device, "<root>", claude_dir)` exists for the same device. Distinct populated `source_root` values are preserved (the legitimate two-source-root case the fix is for); only the legacy empty key with a populated sibling is collapsed. Pinned by `tests/test_retro_fleet_aggregator.py::TestSessionsSourceRoot` (4 tests including the REGRESSION pin `test_two_distinct_source_roots_kept_separate`).

## Aggregator custom-path notice (post-v0.11.2 Group 8 hotfix)

`_emit_custom_path_notice_if_due(events_dir)` runs from `aggregator.main()` right after `events_dir = _resolve_events_dir()`. Library callers of `aggregate()` never see the notice — the gating is in `main()` only. Three-stage gate: (1) `MM_EVENTS_DIR` set → silent (user is overriding correctly); (2) resolved `events_dir != DEFAULT_EVENTS_DIR` → silent (already non-default via param/env); (3) `_read_mm_events_config_path()` returns the configured `mm-events` path; if it equals `DEFAULT_EVENTS_DIR.parent` → silent (config matches default), else emit one `mm: notice:` to stderr pointing at the env override. `_read_mm_events_config_path` mirrors `_read_config_author_emails` — wraps `from mind_meld.config import CONFIG_PATH, load_config` in `try/except Exception`, returns None on any failure, never raises. Pinned by `tests/test_retro_fleet_aggregator.py::TestCustomPathNotice` (5 tests).

## Group 8 retro-fleet skill — symlink installer (load-bearing, v0.11.0; store, v0.12.38)

`src/mind_meld/skills/retro_fleet/` ships via `packages = ["src/mind_meld"]`;
do not add hatchling `force-include` for it, which would double-ship the same files.

Agent links point at an mm-owned **constant** store, not at the running
package. `_skill_store_dir()` is `~/.local/share/mind-meld/agent-skills/retro-fleet/`.
`MM_SKILLS_DIR` is a test-only override, gated on `PYTEST_CURRENT_TEST`.
Set it outside a test and it is ignored, with one `mm: error:` to stderr.
`conftest.py:_isolate_skill_links` sets it via `monkeypatch.setenv`. The
user-facing `--store PATH` form is deliberately unshipped. `mm` copies **only** `SKILL.md` there via
`fsutil.atomic_write_bytes`. `aggregator.py` stays in the wheel and is imported
by `cli.py:retro_fleet_cmd`. Never symlink the store at the package — that
moves the dangle one hop.

Source dir on disk is `retro_fleet/` (underscore — Python identifier so
`mind_meld.skills.retro_fleet.aggregator` is importable); link name is
`retro-fleet` (hyphen — Claude Code skill convention).

**`AGENT_ROWS` is the one table.** Every consumer — descriptors,
`mm install-skills`, the installer, diagnosis, test isolation, and the
real-home guard — derives from it. It lists **active supported agents**;
removal is a deliberate retirement, not a reordering (Track 37C dropped
the OpenCode row). Canonical `~`-relative roots live on
the row; `_TEST_SKILL_ROOT_OVERRIDES` is empty in production and is the
only thing tests patch to redirect paths. The guard derives from
`AGENT_ROWS`, never from the override map. `_real_guard_paths` keeps
`~/.config/opencode/skills` as an explicit extra after that retirement
("retired but still guarded — the link is still on disk"). A call-time `SkillTarget`
descriptor owns each agent root. `SkillInstallResult` reports
`installed`, `unchanged`, `unavailable`, `dangling-ours`,
`dangling-ours-legacy`, `foreign`, `failed`, or `declined`. `skill_src` is provenance
(the package dir); `link_target` is the store path. `_ensure_retro_skill_links`
(plural) is the one every caller uses.

**Publish-before-link.** The link step is gated on `store/SKILL.md` being
verified present and non-empty **in this run** — normally by the publish
itself. One documented exception: when `_resolve_retro_skill_source_once()`
raises against an ALREADY-healthy store, `skill_src` goes `None`, publish is
skipped, and `_store_is_healthy` alone carries the gate (a broken package
source must not take a working store offline). Publish *failure*, and an
unhealthy store with nothing published, both ⇒ every link untouched ⇒
`failed`. Catch `(OSError, StorageError)` at the publish
site (`StorageError` is not an `OSError`). Payload then metadata; hash is
recomputed from the store file on read. Freshness is monotonic
`packaging.version` then hash: never silent-downgrade; equal-version-differing-hash
republishes with a notice. `lstat`-refuse a symlink or regular file at the
store dir and payload. A dedicated flock serializes publishers (`init` and
`install-skills` do not hold the mm lock).

**Store ownership is the `.mm-owned` sentinel or mm's namespaced
`.mm-skill.json` — NEVER the payload.** `SKILL.md` is the canonical Agent
Skills filename, so it is exactly what a user hand-authoring their own
`retro-fleet` skill at that path would name. Counting the payload as proof of
ownership made a payload-only directory read as owned, planted the sentinel,
gave `_should_publish` a `meta is None`, and published over the user's file
with no backup and no notice. A non-empty store directory with neither marker
is `FileExistsError("foreign non-empty skill store")`, which surfaces as
`failed` and leaves every link alone.

**Migration (liveness, not shape alone).**

| resolved | shape | on push | on `mm install-skills` |
|---|---|---|---|
| resolves | checkout | leave alone, notice | migrate |
| resolves | package | migrate | migrate |
| dangling | package | repair | repair |
| dangling | checkout | repair | repair |

`dangling-ours` is claimed only for `os.readlink(target)` byte-equals the store
constant. Package/checkout dangling uses `dangling-ours-legacy`. Live checkout
links are never touched on push. Re-point via `os.symlink(store, tmp)` then
`os.replace`; never `unlink` the skill link first.

**Quiet-gate.** Autopush (`quiet=True`) classifies and notices but does not
rewrite agent config. Interactive `mm push`, `init`, and `install-skills` write.

**State machine.** Consent is checked after the pytest isolation guard and
before any `stat` on that agent root: a declined row is `declined`, costs
zero I/O, and reaches neither `_failed_result` nor `_emit_status_notice`.
Absent root → `unavailable`; non-directory/I/O → `failed`; missing skills dir
under an available **and consented** root → `mkdir(mode=0o700)`. Then: store
link that resolves → `unchanged`; store link that dangles → repair if writing
else `dangling-ours`; foreign file/dir/symlink → `foreign`, never unlink;
absent target → symlink to the store → `installed`. `dry_run=True` returns full
classifications with zero writes.

**Consent (Track 25C).** Writes are gated on the same bit the host-usage read
gate already uses: the source name in `get_sources(config)`. That is symmetry
with the read gate, not ideal consent — on a non-explicit (legacy) config
`get_sources` auto-detects by directory existence, so the gate is a no-op
there and `mm disable-source` is the lever. `AgentRow.consent_source` is a
required `str` (no default, no `None`): a future row must state its policy.
`consented_agent_keys(config, sources)` is the **one derivation**. Do NOT
reintroduce a second `row.consent_source in enabled` test anywhere else.

The helper takes already-resolved sources and does not import `config` or
call `get_sources` — that keeps `skill_link` a near-leaf and keeps one
`get_sources` call per command. It catches nothing; `config.py:_validate`
owns every `[skills]` check. Config absent (`None`) → every registry key
(fresh-pipx `mm install-skills`). `[skills] maintain_links` false → empty.
`agents` present → that list ∩ known keys; use **key-absence** (`"agents"
in skills`), never a falsy check — `[]` is a `ConfigError` pointing at
`maintain_links = false`. Else derive from the passed-in source names.
Unknown names in `agents` are accepted and inert. A non-empty `agents`
list whose intersection with known keys is empty emits one `mm: notice:`
per process (`_EMPTY_AGENTS_NOTICE_EMITTED`); every link is then
`declined`. That is how `[skills] agents = ["opencode"]` behaves after
Track 37C.

`_row_is_consented(key, may_create)` is `may_create is None or key in
may_create`. `None` still means allow-all (fresh-machine intent). The
two writers (`_ensure_retro_skill_links`, `_skill_links_check_due`) take
`may_create` as a keyword-required parameter with no default: a
forgotten production call is a `TypeError` on the first test run
instead of silently authorising every row. `diagnose_skill_links` keeps
the argument optional and maps `None` to
`maintain_links: "unknown (policy not resolved)"` — a diagnostic must
not assert a policy it never resolved.

`_skill_links_check_due` and `_ensure_retro_skill_links` MUST receive the
same `may_create` in one push. A declined row never gets its success marker
touched, so an unfiltered gate stays open and runs the full installer
prologue on every push.

**Store publish is never gated on agent consent.** The store lives at
`~/.local/share/mind-meld/agent-skills/`, an mm-owned path. `_skill_links_check_due`
returns True when the owned store exists and `_store_needs_refresh()`,
independent of any row. `_ensure_retro_skill_links` publishes before its
empty-available return when the store already exists. An all-declined
machine with no store does not create one.

**`declined` is an installer status, not a diagnose `status`.** Link state
and policy are orthogonal: a declined row can still be `status: ok` when
an mm-owned link resolves. `mm diag` carries policy in `maintain_links`
(`enabled` / `disabled (not authorized by skill-link policy)` / `unknown
(config invalid: …)` / `unknown (policy not resolved)`). The renderer receives the resolved consent set, not
the original policy branch, so it must not falsely blame a disabled source
when an explicit `[skills] agents` list made the decision. Never render a
policy from a config you could not parse.
`declined` is not in `BROKEN_SKILL_STATUSES`; `mm status` stays silent for
a deliberate decline.

The one-time 0.12.42 policy-transition notice (`maybe_emit_policy_transition`,
`declined_owned_link_rows`, `policy_transition_text`,
`policy_transition_acknowledged`, `acknowledge_policy_transition`,
`_POLICY_TRANSITION_MARKER`, and the private `_join_display_names` that only it
used) was **deleted in v0.12.44**. It explained one thing: mm no longer repairs
a link whose row is unauthorized. The [README upgrade instructions](../../README.md#upgrading)
keep the remedy. The README guidance was deliberately KEPT when the code went — `docs/TODOS.md` said
to delete it too, and that was overruled, because 2 of the 3 fleet machines
(`mm devices`: 0.12.13 and 0.12.34.1) never ran a version that could emit the
notice and will upgrade straight past it. A transient notice they cannot receive
is worth less than a README entry they can. Do NOT reintroduce a one-time
stderr notice for a fleet whose machines skip releases; put it in the README.
The `~/.config/mind-meld/.skill-link-policy-v0.12.42` marker is left in place as
inert state — `mm gc` does not reap it, and a reaper for one dead marker costs
more than the byte it saves.

**`mm install-skills --agent KEY`** writes `maintain_links = true` and
the known entries from `sorted(effective_before | {KEYS})` in registry
order, preserving unknown entries from an existing explicit `agents` list,
then installs every consented row. A bare `[KEY]` would convert the
source-derived fallback into an explicit allowlist and drop the user's
other links; dropping unknown entries would erase a future-agent pre-grant.
It grants only link maintenance — not source sync, not usage reading. It
refuses and exits 1 if it cannot persist (no config, or write failure). Bare
`install-skills` with no config keeps the fresh-machine allow-all; a
present-but-broken config fails closed and exits 1.

**Deletion is intent, not damage (Track 28A, v0.12.44).** An ABSENT target
whose row has a success marker means the user removed a link mm created, and
`mm push` MUST NOT recreate it. This is the whole Track: before it, `rm
~/.codex/skills/retro-fleet` was undone by the next interactive push, which is
why a `mm uninstall-skills` verb, a `[skills] revoked` denylist, and a whole
third policy axis all looked necessary. None of them were. No normal CLI tool
needs a denylist to make `uninstall` stick; it needs an installer that does not
resurrect. Track 37C's one-shot OpenCode reaper is a different path: mm
removing a link **it** created and no longer maintains, guarded by
`readlink(target) == store`. Interactive `mm push` calls it from
`_push_core` even when the 24h skill-link gate is shut; `mm init` and
`mm install-skills` reach it through `_ensure_retro_skill_links`. An
absent link after that reaper is not user intent in the 28A sense, and
28A does not forbid mm from deleting its own retired link.

Absent-plus-marker is the ONLY state that means intent. Every other broken state
keeps the link itself — `dangling-ours` (store gone), `dangling-ours-legacy`
(old package path), `foreign` (someone else's file) are all "a link is present
and wrong", which is damage, and mm still repairs or reports each exactly as
before. A missing link is not damage.

Three load-bearing details:

* **`_marker_exists` is existence, NOT freshness.** `_marker_is_fresh` answers
  "should the gate re-check this row" and has the 24h TTL; `_marker_exists`
  answers "has mm ever resolved this target successfully" and ignores mtime.
  The marker is touched on every successful outcome including `unchanged`.
  Precisely: it records "mm looked and was satisfied", NOT "mm created this
  link" -- the live-checkout branch touches it for a dogfood link mm refuses to
  own, so a deleted checkout link is left deleted too. Defensible (you deleted
  it), but do not restate the guard as resting on a "link mm created" proof. Both **fail OPEN** on an unreadable marker dir. Fail-closed
  was tried and rejected during review: it trades a visible, recoverable
  outcome (a resurrected link you can delete again) for a silent one (self-heal
  suppressed forever with no message), which is the TODO#3 bug `_marker_is_fresh`
  was fixed for and a violation of the visible-failure contract.
* **`_skill_link_check_due_at` does ONE `lstat` and returns the absent case from
  inside its own `FileNotFoundError` handler.** Not a style choice. The gate must
  stay SHUT on an absent target, or it returns True on every push forever for a
  row whose only outcome is a no-op: the installer declines to recreate, so it
  never touches the marker, so the marker goes stale, so the gate stays hot. The
  first draft expressed this as a separate predicate placed above
  `_marker_is_fresh` — correct, but order-dependent, and a ship-review mutant
  that moved it one line down broke the feature while 2741 tests passed.
  Returning from the handler makes that mutation unrepresentable and drops one
  `lstat` per consented row per push. A non-`FileNotFoundError` `OSError` is NOT
  a removal: fail open. Store refresh is unaffected — that path in
  `_skill_links_check_due` is independent of any row. Pinned by
  `test_the_gate_stays_shut_after_the_marker_goes_stale`, which is the test that
  killed the mutant.
* **`explicit=True` skips the guard, and that is the documented undo.**
  `mm install-skills` and `mm init` rebuild. `install_skills_cmd`'s docstring
  already named this exact case as its first use ("post-cleanup recovery (link
  removed by hand...)") three releases before the Track existed.

**Consent and presence are independent switches.** Consent answers "may mm
maintain this row"; presence answers "is there a link". Re-granting consent does
NOT un-delete — otherwise flipping a source off and on would silently undo a
deliberate removal. Pinned by
`test_consent_churn_does_not_resurrect_a_deleted_link`.

**`mm diag` splits `absent` from `removed-by-user`.** Both are
working-as-intended and neither is in `BROKEN_SKILL_STATUSES`, but only one is
answerable with "run `mm install-skills`", and collapsing them left `mm diag`
unable to confirm a deliberate deletion — the read-back hole the review flagged
as the largest DX gap. This is LINK state, computed in `_diagnose_one`, so it
does not touch the `maintain_links` field or the renderer contract below.

The accepted regression: if an agent app wipes its own skills directory, mm no
longer silently heals it and the user runs `mm install-skills`. That is
normal-tool behavior (reinstall the extension) and it is the correct trade for
making deletion mean deletion.

**`BROKEN_SKILL_STATUSES` is an allowlist of broken states, never a denylist of
healthy ones.** `mm status` reads it. `ok` / `live-checkout` (the deliberate
dogfood link the installer preserves) / `foreign` (the user's own file) /
`absent` (agent not installed) are all working-as-intended and permanent, so a
denylist (`status not in ("ok", "absent")`) reported two of them as broken on
every run, forever, and pointed the user at `mm install-skills`, which would
have migrated the checkout link away. An allowlist also defaults any status a
later Track adds to not-broken rather than broken. `foreign-dangling` is split
out of `foreign` and IS in the set: a dangling link to an unrecognized path is
broken from the agent's view even though mm must not touch it.

**`diagnose_skill_links()` must never raise.** `mm status` and `mm diag` both
call it with no enclosing handler — the two commands you run to diagnose a
broken link crashed on the broken link. The per-descriptor body (`_diagnose_one`)
raises freely and the caller degrades that descriptor to an `error` row.
Escapes that got through the first version: `UnicodeDecodeError` (a
`ValueError`, not an `OSError`) from a bad byte in `.mm-skill.json`,
`RuntimeError` from a symlink loop, and `PermissionError` from `Path.exists()`
on an unreadable agent dir.

**Symlink-loop classification is normalized on errno, not exception type.**
`_symlink_lives` treats py3.11/3.12's `RuntimeError("Symlink loop from ...")`
and py3.13+'s `OSError(ELOOP)` identically as "not live". Otherwise the same
filesystem state is a repairable classification on one Python and a hard
`failed` on another — and CI runs only 3.13 (macOS) and 3.14 (Linux), so the
worse branch is invisible there.

**The push notice renders through `render_skill_status`,** so the push path and
`mm install-skills` state the SAME cause. One hardcoded string said "is not
mm's store link" for every branch, including `dangling-ours` — a link whose
`readlink` byte-equals the store constant, which is the very thing that proves
it IS mm's — and told the user to move it aside, the one action that stops mm
repairing it. `_emit_status_notice(write=False)` must NOT touch the 24h conflict
marker: a classify-only autopush would otherwise spend the notice budget that
the interactive push which could actually repair the link then goes without.

**Two-marker 24h-TTL gate (cross-model #3).** Success vs conflict-skip markers
under `~/.config/mind-meld/`. Transient failures touch neither. `_marker_is_fresh()`
fail-opens on EACCES / EIO.

**Drift-aware gate.** After a fresh success marker, the gate verifies the link
is a symlink to the store constant, is not dangling, and that the store is
not stale vs the running package (size or version). Resolver failure with a
healthy store does not fail the gate open.

**Hook positions.** `mm init` calls `_ensure_retro_skill_links(explicit=True)`.
`_push_core` calls it AFTER `_ensure_device_registered` and BEFORE
`_run_events_tail`, with `allow_mutate=not quiet`. Both call sites hoist
`get_sources` above the hook so consent is known; the hook itself does not
move relative to device registration or the events tail. That hoist also
explicitly creates the default mm-events root before the installer. `mm diag` is
passphrase-free and prints the skill-links block. `mm status` prints one
line only when a link is broken (the first broken row through
`render_skill_status`, including the restart clause). It is silent for every
working-as-intended state, including `removed-by-user` — a deliberate deletion
is not a fault. The 0.12.42 policy-transition notice that used to ride along
here was deleted in v0.12.44 (see above).

**Registry exit criterion.** mm maintains a skill link only for hosts that
do not discover `~/.claude/skills`: Claude Code, Codex and Antigravity have
registry rows. Muse discovers that directory and needs no link. The retired
Grok Build discovery probe and OpenCode reaper are removed; `mm diag` no
longer emits `host_skill_discovery`.

**`mm install-skills`.** Force-runs the installer with `explicit=True`, ignoring
the TTL gate. Renders `render_skill_status` for foreign/dangling outcomes. Exits
1 for any available foreign/failed result. Leaves user files and foreign
symlinks untouched.

**`mm retro-fleet [window]` typer wrapper (load-bearing, v0.11.22).** SKILL.md's documented invocation is `mm retro-fleet <window>`, NOT `python -m mind_meld.skills.retro_fleet.aggregator`. Reason: the prior `python -m` form failed in real fleet use (user feedback on v0.11.21) on macOS systems where only `python3` is on PATH, and is structurally impossible to fix for the dominant install path — pipx puts mm in `~/.local/pipx/venvs/mind-meld/` and nothing outside that venv can `import mind_meld`. Routing through the `mm` console-script (always on PATH wherever mm is installed) sidesteps both. The typer command is a thin shim: forward-imports `aggregator.main` lazily to keep cli.py module-load fast, builds `argv` from the typer args (positional `window` defaults to `7d`; `--no-author-filter`, `--theme`, `--noteworthy`, and `--name` flags forward verbatim; `--dump-host-usage` forwards as its own argv token; each `--set-model-price` spec forwards as one `--set-model-price=<spec>` argument; `--mark-pricing-verified` forwards when set), and `raise typer.Exit(code=...)` so non-zero aggregator exits become the CLI exit code. The aggregator's existing `argparse`-based `main()` is unchanged — direct `python -m` invocation still works from a development checkout, it's just no longer the public surface. Pinned by `tests/test_retro_fleet_cli.py` (TestRetroFleetCommand: positional window, default `7d`, `--no-author-filter` forwarded, theme/noteworthy/name forwarded, `--dump-host-usage` forwarded, pricing flags forwarded by `test_prices_and_mark_forwarded`, non-zero aggregator exit propagates).

**SKILL.md `## Step 0: preflight` (load-bearing, v0.12.41).** The binary probe sits in its OWN step above `## Step 1`, not inside it. Before v0.12.41 `command -v mm` was the first line of Step 1's four-command block, two paragraphs under prose saying "don't treat a non-zero exit as fatal here" (which is about `mm push` vs `mm autopull`), and Step 1 carried a skip clause for "stale"/"offline" requests that dropped the probe with it. A preflight that is present, discouraged, and skippable is worse than an absent one because it reads as coverage. Step 1's clause now names **Step 1** explicitly; that wording is the whole fix and is asserted positively (`"Skip Step 1 only if" in step1`) because forbidding one phrase passes if the clause is deleted.

**Two stages, and the terminal rule scopes to Step 0 ONLY.** `0A` (`command -v mm`, then `mm --version`) is the only thing that may stop the run; a resolvable-but-broken binary stops too, because later `mm` commands cannot work either. `0B` is informational. The rule must NOT be written as "everything below 0A is informational" — that scopes over Steps 1-5 and licenses an agent to continue past a failed `mm retro-fleet` in Step 2 and synthesize a card from output it never received. Step 0 is silent on a healthy machine; say so, or the agent narrates the preflight on every invocation.

**`0B` relays mm's own upgrade nudge; it does NOT compare versions.** `upgrade.update_or_nudge` already runs at the tail of interactive `mm push` and `mm pull`, checks GitHub `/tags`, and prints to stderr — which terminal collapse hides. Since v1.3.0 that tail may instead report that mm updated itself mid-run; 0B relays that too, because the session still holds the pre-update SKILL.md. That is the only network-authoritative staleness signal the skill can reach, and silence is NOT evidence of freshness (24h `DEFAULT_NUDGE_GAP`, `[upgrade] auto_check = false`, `--no-check-version`, dev-build sentinel, offline). A local `min_mm_version` / `skill_version` comparison was designed and **deliberately cut**: the field is written by the same binary whose freshness is in question (`_publish_skill_store`), it cannot know which SKILL.md the agent loaded (`live-checkout` is a supported status), and two matching stale numbers read as verification rather than as a stale pair. Do not reintroduce it; the negative assertions in the test exist to stop that.

**Every remediation string ends with "restart the agent so it reloads SKILL.md."** Republishing the store does not change instructions already in the running agent's context, so `mm install-skills` alone never fixes the current run. The [README upgrade instructions](../../README.md#upgrading) also tell the owner to restart the agent.

**Step 0 cannot reach the users it protects.** It ships through the store republish, which needs an `mm` at least as new as the store, so a user who never upgrades never receives it. Step 0 prevents future drift; it does not cure current drift. Keep the [README remedy for empty or outdated retro output](../../README.md#upgrading) for users who still load an older skill.

Pinned by `tests/test_docs_routing.py::test_skill_md_step0_preflight_contract`: both headings exist and are ordered, `mm --version` present, two `STOP`s, `Do not run Steps 1-5`, no escape hatch in Step 0, Step 1's clause present and conditional, `upgrade.INSTALL_CMD` quoted verbatim (bound to the constant so the command cannot rot the way the removed `v0.12.37` floor literals did), and `min_mm_version` / `skill_version` / `sort -V` absent. Assertions run against whitespace-normalized text — the contract is the sentence, not where the line breaks fall. Slice with `str.index` on both boundaries, never `split(heading, 1)[-1]`: that returns the whole document when the heading is missing, and `command -v mm` appears in Step 1 historically, so the naive idiom passes for a MISSING Step 0.

## Two-pass ASCII card + LLM narrative split (load-bearing, v0.12.0)

The retro-fleet output has two artifacts with different production paths:

1. **The ASCII card** — pixel-aligned screenshot artifact rendered by Python. Stats (commits, repos, machines, LOC, streak) come from `RetroData`; `--theme` (×3) and `--noteworthy` flags carry the LLM-synthesized narrative bits in. `_render_ascii_card` pads every line to `CARD_WIDTH` (64) with right border via `╔/╗/║/╝`. `--name` is optional header personalization.

2. **The narrative paragraphs** (praise / level-up / focus) — written by the LLM directly into the conversation, NOT into the card. The SKILL.md instructs one each, anchored in actual commits/stats, framed as investment-advice not criticism.

**Two-pass invocation is load-bearing.** Pass 1 (`mm retro-fleet 7d`) renders the markdown body + a fenced JSON sidecar tagged `<!-- MM_THEMES_PROMPT -->` for theme synthesis. Pass 2 (`mm retro-fleet 7d --theme A --theme B --theme C --noteworthy "..." --name user`) re-renders with the card pinned at the top. The LLM never counts characters — Python pads. The single-pass alternative (LLM pads its own card content to width) was rejected because Opus drifts by 1-2 chars often enough to ruin screenshots. Pinned by `TestAsciiCard.test_card_lines_pad_to_fixed_width`.

**Themes prompt content scope.** The JSON payload includes `window_days` / `since` / `until` / `commits` / `additions` / `deletions` / `top_repos[]` / `ship` (or null). Repo URLs and ship subject pass through `_safe_repo_url` + `_shorten_repo_url` and `_safe_prose` respectively before serialization — the same trust-boundary defenses applied to the markdown body, so a long-canonical-URL or peer-controlled subject doesn't leak into the JSON sidecar. Pinned by `TestThemesPrompt.test_long_repo_url_shortened_in_prompt`.

**`_safe_prose` vs `_safe_short` (v0.12.0).** `_safe_short` whitelists `[A-Za-z0-9._\-() ]` — fine for short identifiers (skill names, model names, sha) but mangles prose punctuation (colons, slashes, hashes, em-dashes). `_safe_prose` strips terminal escapes + Rich markup + C0 controls but preserves printable punctuation — use for commit subjects (peer-controlled) and LLM-supplied theme/noteworthy/name lines. Both call through `safety.safe_str` so the terminal-escape defense is shared.

## Trends vs prior equal period (v0.12.39)

`## Trends vs prior <N>d (A → B)` is a four-row `prior | current` table computed from the already-in-memory synced events corpus. It is fleet-deterministic for the first time: two machines that have pushed-and-pulled produce the same trends section, because the baseline is a function of the corpus, the window, and `now`, not of this machine's command history. The v0.12.0 machine-local snapshot cache (`~/.local/share/mind-meld/retros/`) is gone. Mixed-fleet window: snapshots were never synced, so an upgraded Mac and an old one produce different trend sections from the same corpus until both upgrade — that is the pre-existing non-determinism being fixed, not a new bug.

**Architecture.** `_aggregate_git_period_pair(events, prior_start, boundary, until, author_emails) -> (PriorPeriod, PriorPeriod)`, not `aggregate(compare_prior=True)`. A union scan first rejects out-of-pair occurrences, then dedups `(canonical remote, sha)` GLOBALLY across the eligible copies before updating either bucket. An out-of-window first copy must never consume the key and hide a valid in-window copy; eligible duplicates still cannot enter both periods. Do NOT call `aggregate()` twice: `get_known_devices()` shells out inside it. `aggregate` materializes `_list_event_files` / `_iter_jsonl` once, unwindowed, so the prior period is a second pass over the same in-memory list. Pinned by `test_aggregate_reads_events_dir_once_and_shells_out_once` and `test_out_of_window_duplicate_does_not_hide_current_commit`.

**Half-open periods.** Shared predicates are inclusive on both ends (`since <= x <= until`). A naive adjacent prior period double-counts the boundary. Fix at the call site with `prior_until = since - timedelta(microseconds=1)`. Do NOT edit the shared predicates — that silently moves the current window's numbers. Pinned by `test_commit_at_exactly_since_counts_once`.

**Coverage floor, not arithmetic.** `coverage_floor = min(YYYY-MM-DD parsed from the event filenames `_list_event_files` already globs)`. Gate: `coverage_floor <= prior_start.date()`. Filename date is push day, so a `git-snapshot` row can carry commits older than its file — the floor is a LOWER BOUND on coverage and fails safe (it can refuse a comparison that would have been fine, never the reverse). Do not "optimize" this into using commit dates or file mtimes. The filename proof is valid only when every globbed event file parses cleanly: any skipped event record makes Trends unavailable, because an unreadable prior record must never render as a known zero. `2 * window_days > EVENTS_RETENTION_DAYS` is off-by-one (`age_days >= 90`) and measures a max-age policy that only runs from the manual `mm gc` command; it survives only as a fast path for unavailable-message wording. Pinned by `test_prior_window_before_coverage_floor_is_unavailable`, `test_unreadable_event_records_make_trends_unavailable`, and `test_45d_window_refused_at_retention_boundary`.

**Row set.** `commits`, `additions`, `deletions`, `active_days` — four genuine flows windowed on the commit's own date. Trends use UTC day keys and UTC period labels, unlike the intentionally local streak and weekly views, so the table remains fleet-deterministic across timezones. Dropped, recorded here so nobody re-adds one:

* `streak_days` — state at `until`, not a flow over the window (`↓41` reads as "lost 41 streak days" when it means the streak broke).
* `sessions` — v=2 full inventory restricted to projects whose `last_session_at` is in-window, not a flow. Differencing two inventories is the same category error.
* `tokens` — ~99% `cache_read`; rose in 6 of 9 measured weeks regardless of whether commits rose. Also structurally biased: re-calling `aggregate_sessions` with `until=since` rejects the current snapshot on its envelope before reading `tokens_by_day` buckets that cover the prior period.
* `pushes` — measures sync cadence, not work.

`PriorPeriod` holds integers only, with no reference to the prior `GitAggregate` / `SessionsAggregate`. Pinned by `test_prior_period_holds_only_integers`.

**Render states.** Section renders only when `window_days < 14` (`_render_weekly` owns ≥14d). Below `## Code shipped`. Unavailable (coverage proof unmet **or** unreadable event records) renders the heading with the reason inline — a vanished section never encodes a data-availability state. Current-window-empty suppresses the section entirely (never itemize a week off). `0` is known-zero; `—` is unavailable. No arrow glyphs. Both windows use today's author-email union; `--no-author-filter` is consistent across both. Fleet composition change (`prior.devices_with_pushes != current`) produces the `fleet_changed` issue in `MM_HEALTH`. No card row.

**Orphan dir.** `mm gc` runs `retention._gc_orphan_retros_dir`: unlinks only `_SNAPSHOT_FILENAME_RE`-matching files, then `rmdir` if empty. Never `rm -rf`. Dry-runnable, best-effort.

## Aggregate metrics added in v0.12.0

`aggregate_git` collects four additional views in the same per-commit pass — keeping the iteration single-pass (no second walk) and the data dataclass-bound for renderer simplicity:

- **`commit_types: CommitTypes`** — conventional-commit prefix counts (`feat`/`fix`/`refactor`/`test`/`chore`/`docs`/`perf`/`style`/`build`/`ci`/`revert`/`other`). `_classify_commit_subject` slices the subject to `_CLASSIFY_LEN_CAP` (256 chars), strips/lowercases it, strips at most one leading whitespace-delimited release version prefix matching `^v[0-9]+(?:\.[0-9]+)*\s+` (`_COMMIT_VERSION_PREFIX_RE`), and then matches `^([a-z]+)(?:\([^)]*\))?!?:` (`_COMMIT_TYPE_RE`) so scoped (`fix(cli):`), breaking (`feat!:`), and version-prefixed (`v1.2.3 fix(core): y`, `v0.0.7.0 feat: ...`) subjects normalize to the bare keyword. Subjects that don't match the pattern (including bare version tags or malformed/prerelease/repeated version prefixes) bucket as `other`.
- **`hourly: dict[int, int]`** — 24-hour histogram in local time. Renderer caps at TOP_N_HOURS (5) peak rows.
- **`bursts: CommitBursts`** — 45-min-gap clustering. Naming is intentional: "commit bursts" not "sessions" — the heuristic counts commit clusters, not cognitive flow, and a real coding session that stops for lunch / debugging without commits / deep think will fragment into multiple bursts. The honest framing avoids collision with Claude Code "sessions" already counted via `SessionsAggregate.total_sessions`. Buckets: deep ≥50min, medium 20–50min, micro <20min. Single-commit bursts have span 0 and land in micro.
- **`ship: ShipOfWeek`** — single highest-LOC commit (max `add+del`). Pure data; the LLM picks up subject + repo + sha for the card synthesis.
- **`weekly: list[WeeklyBucket]`** — Monday-anchored 7-day buckets. ONLY populated when `window_days >= 14` (the 7d default path emits an empty list). `active_days` per bucket counts unique commit dates within that bucket.

`window_days` is now plumbed to `aggregate_git` (default 0 keeps the unused-by-foreign-callers path safe). The `aggregate()` orchestrator forwards it.

## Fleet-wide author email trust set (load-bearing, v0.11.17)

`mind_meld.identity` owns the running machine's locally-known author-
email set. The cache at `~/.config/mind-meld/identity-cache.json` (mode
0600, fcntl-flocked via `lockedjson.locked_json_rmw`, 7-day TTL) feeds
both push tail and retro render so they share state. Pre-v0.11.17, the
gather lived in `aggregator.py` and ran every retro — different machines
produced different filters from the same synced events, breaking
cross-fleet retro determinism.

**Push-time emit.** `_run_events_tail` calls `identity.gather_local_
identities(allow_refresh=True)` and threads the result, unioned with
`events.configured_author_emails(config, roots)`, into
`make_mm_push_event(local_emails=...)`. Every `mm-push` event row on
synced storage carries the emitting machine's identity set. Cache hit
is ~1ms; cold/stale cache runs a synchronous refresh inline and emits
`mm: notice: refreshing identity cache (one-off)` only with --verbose during sync.
**No autopush-budget contortions** — D1 from /plan-eng-review locked
"synchronous refresh on cold cache, tell the user, accept the one-off
slow path." No background threads, no empty-emit-and-self-heal-later.

**Retro-time union.** `aggregator.aggregate_local_emails_from_events`
walks every `mm-push` row in the events dir and unions every peer's
`local_emails` field into a single fleet-wide set. The aggregator
combines this with the running machine's locally-passed `author_emails`
(default: `gather_author_emails()` shim → identity cache) to build the
effective filter. `aggregate_git` filters commits against that union.
Result: machine A and machine B running the same retro after sync
produce byte-identical output (pinned by `TestFleetDeterminism`).

**`author_emails: frozenset[str] | None` semantics.** `None` = filter
explicitly disabled (`--no-author-filter` wires this). Non-None
(possibly empty `frozenset()`) = union with fleet emails, then filter.
The `None` carve-out is load-bearing: an empty `frozenset()` would
silently re-enable the filter via the union if the user's intent
"render every commit" wasn't preserved separately.

**Mixed-fleet rollout (D3 from /plan-eng-review: lockstep upgrade,
no breadcrumb).** A pre-v0.11.17 peer's `mm-push` row has no
`local_emails` key. The union step skips those rows silently — that
peer's identities aren't in the fleet trust set until they upgrade
and push. The running machine's local set still covers itself
(self-fallback). No `pre_emails_peers` Notes counter ships; the user
upgrades all peers in lockstep instead. Pinned by
`TestMixedFleetRegression` — three scenarios: legacy-rows-aggregate-
cleanly, running-machine-local-covers-self, empty-fleet-falls-back-
to-local.

**Init-time cache warm (D5).** `_run_events_backfill` calls
`identity.refresh_identity_cache(force=True)` at the end of `mm init`
so the first push after init has a hot cache and emits no slow-path
notice. Failure is forensic-only via `mm: notice:`; backfill proceeds.
Init isn't time-budgeted — extending it by ~1-5s on cold network for
`gh api user` is invisible.

**Sources unioned at refresh time** (any single source's failure
yields nothing for that source; cache still rebuilds with what was
reachable):

1. `git config --global user.email`
2. Per-repo `git config user.email` for every discovered git root and
   every linked worktree checkout of its object store (discovery elects
   one representative for the walk; identity gathering reads that
   representative's email before the next root's `git worktree list`,
   then expands the root so a sibling's `config.worktree` email still
   reaches the trust set), bounded by `_PER_REPO_BUDGET_S` total
   wall-clock (5s). A budget-truncated gather does not refresh the cache,
   and that bit is per thread so a concurrent complete gather cannot make
   the truncated one persist.
3. `[retro].author_emails` from mm `config.toml` — additive (D4 from
   /plan-eng-review: backwards compat with existing configs)
4. `<id>+<login>@users.noreply.github.com` derived from `gh api user`
   when `gh` is authenticated

**Published set equals what capture filters on (Track 104A).** The
published `local_emails` is the gathered set plus every identity the
capture walk reads from configuration: `[retro].author_emails`, the global
gitconfig `[user] email` and each discovered root's repository-local
`[user] email`. `events._configured_author_spellings` is the one reader
behind both `resolve_walk_author_emails` (the walk's `--author` filter)
and `configured_author_emails` (publication), so the two cannot drift. A
TTL-fresh cache that predates a repository-local or `[retro]` identity
therefore still publishes it on the next push, autopush included, and a
peer's retro counts those commits with no entry in its own config.
`local_emails` stays `list[str]` (sorted, lowercase); no schema change. The
tail reads these configs with file reads only, once per push.

**Input-change refresh (Track 104A).** An attended push (`quiet=False`,
which includes the push inside `mm recapture`) and `mm init`'s warm pass
`inputs_digest` to the identity cache: `events.identity_inputs_digest` is a
SHA-256 over three sorted inputs: the `[retro].author_emails` keys, the
lowercase global gitconfig emails and the discovered repositories keyed by
common Git directory (a linked worktree of a listed repository changes
nothing; a repository-local email is not an input, since publication carries
it on every push). `identity._is_cache_stale(cache, inputs_digest)` is true
when a digest is given and differs from the stored `inputs_digest`, or when
`refreshed_at` is missing, malformed or past the TTL. A cache written before
the field existed differs from every digest, so the first attended push after
the upgrade refreshes once. Phase 1 and phase 3 (`_persist_or_yield_
concurrent`) use that same test, so a concurrently written cache that is fresh
by TTL but carries another digest cannot swallow the change.

- Autopush passes no digest and keeps its budget; the TTL-only test applies.
- A partial discovery (`classify_discovery == "partial"`: budget expiry or a
  prober error) passes no digest, because it could not persist the refresh
  and would re-gather on every attended push. An incomplete gather still
  never writes cache bytes or `refreshed_at` (see below).
- `_store_refresh` stores the digest the refresh was given and pops it when
  none was given (`mm refresh-identity`, retro render, an autopush TTL refresh),
  so `inputs_digest` always describes the inputs behind `emails`. The next
  attended push then refreshes once more instead of trusting a digest that
  could match restored inputs after the emails changed.

**`[retro].author_emails` stays additive.** It unions with the gathered set
and the fleet trust set, never replaces them. Its job is identities no
configuration names, such as an ID a hosted service writes as the author
email; an address that a gitconfig already carries needs no entry.

**Checkpoint commits never count (Track 104A).** A commit whose author email
is `checkpointer@noreply` (case-insensitive, trimmed) or whose subject starts
with `checkpoint:` (exact prefix) is automation, not work.
`events.is_checkpoint_commit` is the one predicate: `_parse_git_log_numstat`
drops those records, so push, init and recapture walks never capture one,
filtered or fail-open; `aggregate_git` and `_aggregate_git_period_pair` skip
them before the author filter, so rows captured earlier and
`--no-author-filter` runs exclude them as well. The rule is literal: an
owner commit whose subject starts with `checkpoint:` is dropped too.

**Diagnosis behind Track 104A (this Mac, 2026-11-03, read-only).** The
identity cache (refreshed 2026-10-27) held two emails: the global address and
the GitHub noreply address. `[retro] author_emails` held five entries
including both missing identities, added after that refresh (config edited
2026-11-02), so the cache stayed TTL-fresh past the edit and neither the walk
(which reads `[retro]` directly) nor publication (which read only the cache)
agreed. capsule-cli's repository-local address (a discovery-sourced identity)
was likewise absent, and the Foundry ID is in no Git configuration, so only
`[retro]` can name it.
The discovery and Git-walk budgets do not explain the missing identities:
completed walks reached all 18 repository roots and `walk_budget_aborts` was 0
on every 2026-11-02 and 2026-11-03 snapshot. Discovery was `complete` on all
12 non-empty snapshots; the two partial snapshots contained no projects.
Those fields do not measure identity gathering's
separate five-second `_PER_REPO_BUDGET_S`. If that gather truncates, its
partial union is returned for the current event without persisting the gathered
emails or `refreshed_at`; it cannot make a partial identity set TTL-fresh. Cause:
discovery (an identity only a repository config names) plus the seven-day TTL
(no input change refreshed the cache). From 2026-10-14 this Mac's `mm-push`
rows carried two emails (none named either identity), while its earlier rows
(2026-08-04 to 2026-08-06, 2026-09-10 to 2026-09-14) and a peer's rows
(2026-09-07 to 2026-09-29) carried them; the fleet union keeps covering those
commits only until those rows pass the 90-day event retention (Fleet retention, above).

**Trust-rooted invariant.** Identity gather NEVER walks `git log` for
author emails. Walking commits would pull in collaborator emails on
shared repos (their PRs / pulled-in commits sit in local history) and
silently inflate the trust set. Only configured identities count.
REGRESSION pin: `tests/test_identity.py::TestGatherSources::
test_collaborator_email_in_repo_history_NOT_included` builds a real
git repo with both user and alice commits and asserts alice doesn't
leak into the gather output.

**`mm refresh-identity` user-facing CLI.** Force-runs
`refresh_identity_cache(force=True)` ignoring the TTL (it passes no digest, so
the stored one is dropped and the next attended push refreshes once more). Use after
editing `[retro].author_emails`, `gh auth login`, or
`git config --global user.email`. `--json` flag for scripting; default
output lists the resolved emails and, when the prior cache is readable, the `+`/`-` changes. Exits 1 with a `mm: warning:` when
no emails resolve. Kebab-case-plural matches `mm install-skills` /
`mm migrate-config` / `mm reconfigure-sources` precedent.

**`MmPushEvent.local_emails` schema is `list[str]` (additive on v=2,
total=False, no schema bump).** Same precedent as v0.11.14's
`tokens_by_day`. Pre-v0.11.17 readers tolerate the unknown field;
post-v0.11.17 readers extract it via `.get("local_emails")` (defensive
parse — non-list, non-string entries are silently skipped). Empty list
is emitted explicitly when the running machine has no configured
identities, distinguishable on the wire from "pre-v0.11.17 peer with
no field at all."

**`SessionMetadata.skills_by_day` schema is `dict[str, dict[str, int]]`
(additive on v=2, total=False, no schema bump).** Same additive-field
precedent as `tokens_by_day` (v0.11.14) and `local_emails` (v0.11.17).
Walked from each Claude Code session jsonl's assistant `tool_use` blocks
where `name == "Skill"`. Subagent invocations attribute to the parent
project's bucket (mirrors token attribution).

**KEY-ABSENT vs EMPTY-DICT discriminator (v0.11.27, semantic widened
v0.12.4 post-/plan-eng-review 2026-05-10).** The aggregator's
`pre_skills_peers` flag uses `"skills_by_day" not in proj`, NOT
`proj.get("skills_by_day")` falsy-check. A session can legitimately invoke
zero skills, so an empty `{}` is a content signal ("no skills used in
window"), not a version signal. Conflating the two would surface "Skills
incomplete" on every retro for users who don't lean on skills.
**Track 58A applies the same empty-map distinction to `pre_token_peers`:**
when `sessions > 0`, only an absent or non-dictionary `tokens_by_day`
counts as missing token coverage. A present `{}` is a completed
observation of zero tokens and does not increment the missing-project
or missing-session counts.

**Two populations land in `pre_skills_peers`:** (1) pre-v0.11.27 mm
peers whose code never emits the field, and (2) v0.11.27+ peers whose
skill walk was skipped this push because `events.py:_scan_one_project`
ran with `token_cache_files=None` (cold token cache + autopush gate at
`events_tail.py:_decide_token_walk_policy`, or warn-mode flock contention where
`lock_and_get_files("warn")` yields `None`). The wire genuinely can't
distinguish the two — both ship the field absent. The `skills_incomplete`
health issue, built in `aggregator.format_retro`, mirrors `pre_token_peers`'s
"OR with cold token cache" phrasing to admit the ambiguity honestly.

**Why not "always set `meta['skills_by_day'] = {}`" (rejected fix,
post-/plan-eng-review 2026-05-10).** A surface-cleaner alternative
would be to drop the `if token_cache_files is not None:` gate at
`events.py:_scan_one_project` and emit `skills_by_day = {}` on every
snapshot.
**Codex outside-voice review caught:** the aggregator picks the LATEST
sessions snapshot per `(device, source_root, claude_dir)` in
`aggregator.aggregate_sessions` (the `latest = filtered_latest`
reduction). With the always-set fix, a v0.11.27+ device that
pushes warm at T1 (populated `skills_by_day`) and then cold at T2
(synthetic `{}`) has its T1 skill data silently overwritten by T2's
empty dict, AND the `skills.available = True` assignment further down
that same function flips
on so the renderer confidently shows "0 skills" instead of the
existing "Skills incomplete" notice. Net regression — visible-
misclassification turned into invisible-data-erasure. Keeping the
absent/empty asymmetry plus the honest breadcrumb text is the correct
tradeoff while pre-v0.11.27 peers age out of the fleet. The longer-
term proper fix (explicit `skills_walk_complete: bool` schema field
that lets the aggregator preserve last-populated-skills) is captured
in `TODOS.md` for future revisit if disambiguation becomes
operationally valuable.

Pinned by `test_skills_by_day_empty_dict_when_no_skill_blocks`,
`test_d4_empty_skills_dict_does_not_flag_pre_skills_peer`, and
`test_skills_incomplete_breadcrumb_admits_cold_cache_ambiguity`
(v0.12.4).

**Cache shape upgrade gate (D2 from /plan-eng-review 2026-05-06).**
`token_usage.get_or_compute` checks `"skills_by_day" in entry` on the
size/mtime cache hit — pre-v0.11.27 entries match size/mtime but lack
the field, so they fall through to a fresh walk. NOT a `CACHE_VERSION`
bump (would invalidate token data fleet-wide unnecessarily). One-time
post-upgrade re-walk gated by the existing 5s warm budget. Token data
is preserved byte-identical because `walk_jsonl_segment` re-derives
both views from the same source. Pinned by
`test_d2_old_entry_without_skills_field_triggers_rewalk`.

**Incremental resume (v0.12.15) — read before touching
`token_usage.walk_jsonl_segment`, `iter_bounded_lines`,
`_drain_to_newline`, `_resume_plan`, `head_fingerprint`, or
`TAIL_MSG_ID_LOOKBACK`.**

A cache miss no longer means a full re-parse. Session jsonls are
append-only and routinely exceed 10 MB, so re-reading one end to end
because it grew by 300 KB made the events tail cost O(total bytes on
disk). Measured on a 107-project Mac: 56 MB across the eight largest
sessions cost 218 ms to re-walk for 1.7 MB of actual new data; the
resumed walk costs 9 ms. That gap is what produced the recurring
`mm: notice: events tail budget exceeded` — the notice was a symptom,
and raising `WALK_TIME_BUDGET_*` would have treated the symptom.

Five properties are load-bearing. Break any one and the retro silently
reports wrong token counts:

1. **The resume offset only ever advances past COMPLETE lines.** A
   trailing chunk with no newline is Claude Code mid-write:
   `iter_bounded_lines` neither yields it nor counts it (unless the
   caller passes `yield_final_partial=True`, which only one-shot readers
   do), so the next
   walk re-reads it whole. This is the entire basis for persisting an
   offset at all. A skipped OVERSIZE line is yielded as `b""` rather
   than swallowed — the caller advances its offset on every yield, and
   the parse loop already skips blanks. Without that, a trailing
   oversize line pins the offset behind itself forever and re-drains
   the same megabytes every push. Pinned by
   `test_partial_trailing_line_deferred_then_counted_once` and
   `test_resume_after_oversize_line_keeps_offset_aligned`.

2. **`tail_msg_ids` is the only cross-segment dedup state, and its
   bound is MEASURED.** No line is read by two segments. Message ids
   still need a seed: Claude Code writes one line per model iteration
   under a SHARED `message.id`, each restating the same cumulative
   usage, so a resume point landing between two iterations makes an
   unseeded second segment count the message again.

   The measurement that sets the bound (re-run it before changing
   `TAIL_MSG_ID_LOOKBACK`): across 358 live session jsonls, **26,989**
   assistant lines repeat an already-seen `message.id`, and **zero** of
   those repeats are separated by even one other distinct id. Every
   repeated run is strictly contiguous, so a lookback of 1 suffices
   today and 8 is headroom. `_carry_tail_ids` keeps the window in
   RECENCY order — a re-seen id moves to the end — so the trim can't
   evict the id whose message is still in flight. It also preserves the
   prior seed when a segment parses no assistant messages at all, so an
   append of pure user turns can't drop the guard.

   Tool_use ids deliberately get NO seed. The risk is real but
   unobserved: a retry re-emitting the same `tool_use.id` on a LATER
   line, split across a resume boundary, counts twice incrementally
   where a full walk counts once. The same corpus has **zero**
   duplicate `tool_use.id` values, so the seed would be pure cache
   weight. If duplicates ever appear, seed them exactly like
   `tail_msg_ids`. Pinned by
   `test_straddling_message_iterations_not_double_counted`,
   `test_tail_ids_survive_append_with_no_assistant_messages`, and
   `TestCarryTailIds::test_reseen_id_moves_to_the_end`.

   `_MAX_TAIL_MSG_ID_LEN = 128` caps a carried id. `message.id` is
   peer-controlled jsonl input and a line may reach
   `MAX_JSONL_LINE_BYTES`; eight huge ids would serialize a cache past
   `lockedjson`'s 64 MiB read ceiling, after which every read resets
   the cache and the fleet pays a cold walk on every push, forever.
   Over-long ids are DROPPED, never truncated — truncation could alias
   two distinct ids and silently under-count. Real ids measure 36
   chars. Pinned by `test_oversize_id_is_dropped_not_truncated`.

3. **`head_fingerprint` is not optional, and its window must not
   exceed `offset`.** Size-grew alone cannot distinguish an append from
   a rewrite that lands at or above the cached size.

   The window is `head_probe_len(offset) = min(_HEAD_PROBE_BYTES,
   offset)`, persisted per entry as `head_len`. A FIXED 4 KiB window is
   wrong and was a real bug caught pre-merge: for any file shorter than
   the window the read returns "whole file", so every append changes
   the digest, `_resume_plan` rejects, and the entry silently degrades
   to a full walk forever — correct output, none of the speedup, no
   error anywhere. Clamping to `offset` keeps the probe inside bytes
   already accounted for, which are stable under append by definition.
   `head_fingerprint` also returns `None` on a short read: fewer bytes
   present than the probe claims means the file shrank. Pinned by
   `test_short_file_still_resumes_across_appends` and
   `test_probe_len_never_exceeds_offset`.

   The probe read MUST sit between the pre-walk and post-walk stats, so
   the stat pair brackets it. Reading the fingerprint after the final
   stat leaves a window in which the file is replaced and the old
   buckets get persisted under the REPLACEMENT's fingerprint — an entry
   that later licenses a resume into a file none of its buckets ever
   saw. Pinned by
   `test_fingerprint_read_is_bracketed_by_the_stability_stat`.

   `_resume_plan` falls back to a full walk on any doubt, and it
   validates the CANONICAL persisted shape rather than a merely-plausible
   one: shrink, offset past EOF, offset past the size it was RECORDED
   against (bytes no bucket ever saw), `head_len != head_probe_len(offset)`
   (an in-range-but-shrunk probe would still "pass" while proving
   nothing), malformed buckets, and a `tail_msg_ids` that isn't at most
   `TAIL_MSG_ID_LOOKBACK` unique non-empty strings within the length cap.
   That last one is deliberately a rejection rather than a silent filter
   or an empty-seed degradation: quietly handing back a weaker seed than
   the entry claims is exactly what double-counts the straddling message
   the field exists to protect. When the fingerprint can't be read at all,
   `get_or_compute` persists the LEGACY entry shape (no `offset`)
   rather than an offset it cannot later validate. The rejection matrix
   is pinned by `TestResumePlanRejection`, which carries a
   positive-control case (`test_valid_entry_does_resume`) so the matrix
   can't quietly degenerate into "always full walk" — that control is
   what caught the fixed-window bug above.

   What the probe does NOT do, accepted rather than overlooked: it
   bounds identity, not integrity. A rewrite preserving the probed
   prefix and landing at or above the cached size still passes, and the
   ordinary size+mtime cache hit never consults it. This is a forensic
   cache; a false match costs a wrong retro number, not data.

4. **`_resume_plan` returns deep COPIES of the cached buckets, and a
   failed read persists nothing.** The concurrent-append path
   deliberately declines to persist; merging into the live cached dicts
   would leave the surviving entry double-counted anyway.
   `JsonlSegment.ok` is False when the read failed outright — the stat
   calls bracketing the walk would still AGREE in that case, so
   persisting would pin the file's current size/mtime to buckets that
   never saw its current bytes, making it a permanent cache hit that
   silently stops accounting for the session. Pinned by
   `test_concurrent_append_leaves_cached_entry_untouched` and
   `TestReadFailureDoesNotPersist`.

   Merging goes through `token_usage.merge_token_days` /
   `merge_skill_days`, NOT hand-rolled loops. `events.py`'s
   `_aggregate_jsonl_views_for_project` does the identical merge and
   was the second copy; the incremental merge would have been the
   fifth copy of the shared helpers documented here. This module has
   already shipped the
   `mirrored-predicate-drifts-when-one-side-gains-logic` bug twice
   (v0.11.23, v0.12.13). Pinned by
   `test_events_aggregator_uses_the_shared_helpers`, which fails the
   build if `events.py` regrows a local copy.

   Those helpers are VALUE-trusting but SHAPE-defensive: ints are
   assumed coerced upstream, while a non-dict day / model / skill bucket
   is skipped rather than raised. Both callers read from the on-disk
   cache, and a single malformed entry raising mid-merge would take down
   the whole events tail on EVERY push while the poisoned entry survives
   — a permanent outage from one bad key. Pinned by
   `test_malformed_nested_buckets_are_skipped_not_raised`.

5. **Pre-v0.12.15 entries are NOT force-re-walked.** Same reasoning as
   the D2 gate above: absence of `offset`/`head` is the version
   discriminator, and such an entry still HITS on matching size/mtime.
   It upgrades shape on its next real miss, so upgrade day costs one
   ordinary walk per actively-appended file — not a fleet-wide
   re-parse storm. Deliberately not a `CACHE_VERSION` bump. Pinned by
   `test_pre_v0_12_14_entry_hits_cache_without_rewalk`.

The walker reads in BINARY mode. Three reasons, all load-bearing: a
text-mode `tell()` cookie is opaque and not comparable against
`st_size`; `MAX_JSONL_LINE_BYTES` becomes a genuine byte cap rather
than a character cap; and `json.loads` on bytes raises `ValueError`
for both malformed JSON and invalid UTF-8, so one bad byte is skipped
as a line instead of raising `UnicodeDecodeError` out through the
whole events tail (a latent crash before v0.12.15). Pinned by
`test_invalid_utf8_line_is_skipped_not_fatal`.

Equivalence is the acceptance bar, not speed: `get_or_compute` trims
`walk_jsonl_segment` output on both full and resumed walks, and any change here
must keep merged-incremental output identical to a single full walk.
Verified pre-merge across 358 live session jsonls at four split points
each (1,432 cases, including mid-line cuts) and against the pre-change
walker over the same corpus — 7,848,746,853 tokens, zero drift.

One known, measured-absent divergence from a full walk: a final line
with NO trailing newline is treated as a partial write, so it is not
counted and the offset does not advance past it. If such a file is
never appended to again, that last line stays uncounted. The old
text-mode walker counted it. Under-counting one line is the safer
failure than the double-count the alternative invites, and the same
358-file corpus shows zero drift, so no live file hits it. Binary mode
likewise no longer splits on a lone `\r`; Claude Code writes `\n`.

Cold-cache walks are unaffected in shape (still O(total bytes)) and
remain owned by `_decide_token_walk_policy` + the 5s
`warm_token_cache_inline` budget.

**Cache file mode 0600 (lockedjson contract).** Identity data isn't
secret but is per-user. Mirrors `token_usage` and `upgrade-state`
cache permissions. Tests pin via `os.stat(...).st_mode & 0o777`.

**`aggregator.gather_author_emails()` is a thin shim** that delegates
to `identity.gather_local_identities()`. Backwards-compat preserved
for any out-of-tree library callers. Tests that previously
monkeypatched `aggregator._read_config_author_emails` /
`_per_repo_user_emails` / `_gh_noreply_email` now monkeypatch the
identity-side equivalents (`identity._gather_config_author_emails`,
`identity._gather_per_repo_emails`, `identity._gather_gh_noreply_email`).

**Conftest cache isolation.** `_isolate_identity_cache(monkeypatch,
tmp_path)` in `tests/conftest.py` redirects `identity.CACHE_PATH` to
a per-test temp file. Without it, test runs would pollute the user's
real `~/.config/mind-meld/identity-cache.json` AND read whatever was
previously cached there — non-deterministic. Mirrors `_isolate_pull
history` and `_isolate_devices_write_lock` pattern.

## `mm devices --format=json` (v0.11.0)

JSON formatter alongside the Rich Table renderer. Schema (stable contract for the retro-fleet aggregator's subprocess consumer):

```json
[
  {
    "device_id": "<str>",
    "device_name": "<str|null>",
    "last_seen": "<iso str|null>",
    "last_seen_version": "<str|null>",
    "is_self": <bool>
  },
  ...
]
```

Empty fleet returns `[]`. Sorted alphabetically by `device_id` for cross-platform stability (`list_devices` filesystem iteration is FS-dependent on Linux ext4 vs macOS APFS — without the sort, two peers walking the same fleet could produce different orderings). Plain `print(json.dumps(...))` — Rich injects styling that breaks the JSON contract. Pinned by `tests/test_devices_json.py`.

## Cost estimation — one predicate, honest degradation (load-bearing, v0.12.13)

**Read before touching `token_usage.PRICING`, `MODEL_FAMILY_TIERS`,
`resolve_prices`, `model_family`, `estimate_cost`, or the aggregator's
`_agent_row_cost` / `agent_row_floor_causes` / `_unpriced_token_summary` /
`_short_model_name`.**

**What went wrong.** The v0.12.12 card reported `~$3.37` for a 60-day
window whose real list cost was `~$11,015` — understated ~3,000x. Two
independent defects, which is why neither was caught by the other:

1. The entire Claude 5 family (`claude-opus-5`, `claude-sonnet-5`,
   `claude-fable-5`) plus `claude-opus-4-8` were absent from `PRICING`,
   and `estimate_cost` skipped unknown models silently. Only the Haiku
   subagent traffic was priced — that `$3` *was* the whole basis.
2. `claude-opus-4-7` / `-4-6` / `-4-5` were listed at `$15/$75`, which
   are Opus **4.1** rates. Those models are `$5/$25`. Not staleness — a
   wrong value from day one, never validated.

The two errors push in opposite directions, so whether the card was over
or under depended entirely on the window's model mix. A window heavy on
4.7 over-reported; one heavy on Claude 5 under-reported by orders of
magnitude. That is worse than being consistently wrong.

**Invariant 1 — `resolve_prices` is the ONLY predicate for "is this model
priced."** Both consumers go through it: `estimate_cost` for the rates,
`aggregator._unpriced_token_summary` for the `is None` count. Before
v0.12.13 each ran its own `model in PRICING` test. That duplication is
benign only while the answer is a plain dict lookup — the moment
family-tier fallback landed in one of them, the cost line would price
`claude-opus-6` while the Notes line two rows down still called it
unpriced. Do NOT reintroduce a second membership test. This is the same
failure shape v0.11.23 already fixed once, when top-level token totals
and `estimate_cost` computed the same basis independently and drifted.

**Invariant 2 — family-tier fallback, and the inaccuracy it accepts.**
Exact `PRICING` entry wins; otherwise the family segment resolves against
`MODEL_FAMILY_TIERS`; only genuinely unparseable ids stay unpriced. This
exists because the failure that actually happens is a model *launch*, not
a rate change. The accepted cost: tiers carry CURRENT-generation rates, so
a retired model prices wrong (Opus 3 was `$15/$75`, would resolve to
`$5/$25`). Acceptable because retired models don't appear in live session
data, and being ~3x wrong on a model nobody runs beats being infinitely
wrong on the model everybody runs. Do not "fix" this by adding retired
models to `PRICING` unless they actually show up in fleet data. Pinned by
`test_retired_model_prices_at_current_family_tier`.

**`PRICING` is an OVERRIDE table.** It shipped empty at v0.12.13's first
draft. After Tracks 58A, 128A and 167A it carries Opus 5.5 / 5.5-high, Opus 4/4.0/4.1,
Sonnet 5.5, Sonnet 4/4.0/4.5/4.6, Haiku 5.5, and Fable/Mythos 5.1/5.2 cards
whose rates differ from the family fallback. Date-suffix normalization makes
Opus/Sonnet `-4` reachable; the published `-4-0` aliases remain reachable too.
A per-model entry that *duplicates* its family recreates the
multi-site drift this release removed: an Opus rate change would need N
identical edits plus the tier, and missing one would silently price
some models at the old rate. Add an entry ONLY when a model permanently
departs from its tier; `test_pricing_holds_no_redundant_entries` fails
the build if an entry duplicates its family. Opus 5.5 and Opus 5.5-high are `$4/$20` with a 0.05x
cache read (`$0.20/MTok`); Sonnet 5.5 keeps `$2/$10` input/output with a 0.05x
cache read (`$0.10/MTok`); Haiku 5.5 is `$0.10/$0.50` (standard rate for prompts
up to 100k tokens). Requests above 100k prompt tokens (including cache reads
and writes) bill at five times every rate in that Haiku card; the retro does
not apply that tier, so its estimate understates such usage. The owner
explicitly accepted the standard-rate card on 2026-11-11 and kept tier-aware
pricing deferred to R6. Sonnet 5's `$2/$10` is now
standard pricing, verified 2026-09-14 and re-verified 2026-11-25;
the scheduled `$3/$15` increase was cancelled. Sonnet 4.x retains `$3/$15`
overrides. Fable/Mythos 5.1 (`$10/$50`) and 5.2 (`$8/$40`) use a 0.025x cache
read (`$0.25/MTok` and `$0.20/MTok`), while 5.0's family tiers remain at 0.1x
(`$1/MTok`), preserving the conservative error direction for a future
unverified id.

Host model ids (Track 35A, widened in Track 169B) do not go through `model_family`
(which preserves its positional `claude-<family>-<non-empty>` trust boundary for
Claude IDs). Host IDs resolve via the curated alias registry
`PRICING_FAMILY_BY_MODEL` (exact-key, never substring) onto `VENDOR_FAMILY_TIERS`
literal four-field cards, then through `vendor_model_family` when no curated alias
exists. `vendor_model_family` accepts lowercase dash-delimited IDs with a known
vendor prefix (`gpt`, `gemini`, `muse`), at least one tail segment, every tail
segment non-empty and matching `[a-z0-9][a-z0-9._:]*`, and **exactly one**
distinct known tier segment for that vendor: `gpt` (`astra` → `gpt-6.2-astra`,
`terra` → `gpt-5.6-terra`, `sol` → `gpt-6.2-sol`, `luna` → `gpt-6-luna`),
`gemini` (`carbon` → `gemini-4-carbon`, `argon` → `gemini-4-argon`, `neon` →
`gemini-4-neon`, `flash` → `gemini-3.8-flash`), and `muse` (`wonder` →
`muse-wonder-1.0`, `spark` → `muse-spark-1.3`). For example,
`gemini-pro-orchestrator-neon` resolves to `gemini-4-neon` and
`gemini-flash-worker-agy` resolves to `gemini-3.8-flash`. Empty segments
(`gpt--sol`, `gemini-neon-`), wrong prefixes (`x-gpt-6.1-sol`), uppercase or case
variants (`GPT-6.1-sol`, `gemini-4-Neon`), invalid characters (whitespace,
slashes, control/escape sequences), non-segment substrings (`gemini-neonic`,
`gpt-5.6-terrax`), zero-tier/unknown IDs (`gemini-2.5-pro`, `gpt-5.7-whatever`),
multi-tier/ambiguous IDs (`gemini-4-argon-flash`, `gemini-neon-flash`,
`gpt-6-astra-sol`, `muse-wonder-spark-1.0`), and Grok IDs all return `None`.
Every fallback-resolved ID stays unverified (`is_verified_model` returns `False`).
Muse's `muse-wonder-full-1.0` aliases the verified `muse-wonder-1.0` card.
Do not reach for `_tier` for non-Anthropic rates: its cache multipliers
are Anthropic-specific. `resolve_prices` stays the single priced-predicate.
Track 57A lifts the Grok hold WITH delivery: the 46A reader repair had never
delivered Grok tokens to the wire (zero across all five local host rows).
The shared deadline and one-reader warm caused starvation. The later-reader
grace floor and every-reader warm/retry ship with the rate table.

**Grok pricing floor and model-scoped ceiling (57A).** Only the exact observed
`grok-4.6-build` alias maps to `grok-4.6`. Bare `grok-4.6`, `grok-build-0.1`,
prefix/suffix variants and case variants stay unpriced. The literal base card
is $2 input / $0.50 cached input / $0 cache writes / $6 output per MTok;
the long card is $4 / $1 / $0 / $12. Requests whose prompt reaches 200k
tokens pay the higher rates for ALL tokens in that request. Aggregate
counters cannot reconstruct request sizes, so the unified row with in-window
Grok tokens renders `≥`. `_cost_under(card, usage)` owns the arithmetic;
`estimate_cost` keeps its signature, priced-predicate calls and warnings.
`resolve_long_context_prices` returns a copy through the same exact alias
registry and is not a priced-predicate; an active local override does not
remove it (Track 111B). Every xAI family must have a long card.

The inherent cause says: "Grok's logs do not record per-request prompt sizes;
no action resolves this". The base and at-most values cover **this model's
recorded tokens, in token charges; server-side tool fees excluded**. Never
average them or present a machine-level range. The agent row sums usage across
machines; the cause's at-most values describe only their stated recorded-token
basis and must not be promoted to a complete fleet billing range. Omit the at-most
figure if ANY snapshot reader is partial or degraded (the wire cannot map
readers to models), that model has nonzero `cache_create`, or an active local
override changes that model's base card (one equal to the bundled base keeps
the figure, via `long_context_ceiling_known`). A cache-write-only
bucket is still `>=` and must never claim "at most $0". Missing, stale or
legacy-counter observations retain their unavailable paths: missing or stale
snapshots contribute no usage, while a contributing legacy-counter snapshot
makes its agent row's token and cost cells `—`. No in-window Grok tokens
means no inherent cause. Unpriced models name the rendering-Mac remedy:
upgrading mm there may add a rate; republishing cannot; do not estimate.
At-most figures round upward so display rounding cannot understate the bound; `_format_usd(bound=...)` rounds floors down, ceilings up and estimates
to nearest, including on both sides of the $100 precision transition.

**Evidence, 2026-09-14.** Installed Grok 1.0.30: 188 ledgers, 390.6 MB,
312 terminal records, 308 with usage, 4 usage-less, 4 incomplete. Corpus span
2026-08-17 → 2026-09-14; separately, 33 post-1.0.25-census terminals retain
the same `elapsed_ms` shape. Four terminal key sets (126/182/3/1), two usage
key sets, one model (`grok-4.6-build`), no multi-model turns or nonzero cache
writes. The 18 August 14 records seen September 4 are gone; no retention
policy is inferred. The pin is the census host version, not a compatibility
proof across intervening releases; CONTRACT keeps earlier fixture provenance.
The real reader returned complete, 12 days, 3 partial days, 1.94s cold.
The prior 2026-09-10 census used 1.0.25 (185 ledgers).
The Build overview establishes the model identity, and xAI's pricing page
supplies the rate cards and threshold.
[Build overview](https://docs.x.ai/build/overview), [xAI pricing](https://docs.x.ai/developers/pricing).

The 303-turn `costUsdTicks` census corroborates the rate shape
(modal 1.700e9 ticks per list-USD; 77 turns exactly double), but the CLI
field is 0.17x list at the documented API unit of 1e10 ticks/USD. Never
decode it or use a census-calibrated constant to infer request tiers.
`grok-build-0.1` is a different SKU and a name trap.

**Grok 4.7 list-rate basis on xAI (67A / 109B / 116A / 167A).** The exact `grok-4.7` card is
$2 input / $0.50 cache read / $0 cache write / $6 output per MTok; when a request's
prompt reaches 200k tokens all its tokens pay $4 / $1 / $0 / $12, a tier per-turn
aggregates cannot recover, so the estimate is a floor. `grok-4.7-build` aliases in
`PRICING_FAMILY_BY_MODEL` onto `grok-4.7`. `grok-4.7-build-fast` aliases onto
`grok-4.7-fast` ($4 / $1 / $0 / $12 base; $6 / $1.50 / $0 / $18 >200k prompt).
`GROK_47_MODEL_IDS` is those three ids
(`frozenset({"grok-4.7", "grok-4.7-build", "grok-4.7-build-fast"})`), in
`VERIFIED_MODEL_IDS`, dated by `PRICING_XAI_LAST_UPDATED`
(https://docs.x.ai/developers/pricing). Bundled rates leave bare `grok-4.7-fast`
(retained Cursor) and effort ids unpriced. The dollar column is a list-rate
equivalent, **not subscription spend**. Included usage and on-demand charges cannot
be reconstructed from these counters.

`_long_context_cause` chooses its lead only from the models that produced a detail
(in-window tokens and a bundled long-context card): when any of them is in
`GROK_47_MODEL_IDS`, rows emit the "Per-turn totals cannot recover the per-request
context tier" cause, while `grok-4.6-build` alone keeps the Grok Build log-limit
cause. A zero-token Grok 4.7 id never changes another model's lead; a locally
overridden one keeps its detail and sets the lead like any other. Nonzero cache
writes remain a labelled unknown and suppress any at-most claim.

**Other vendors' context assumptions.** Codex's observed 258,400-token window
cannot reach OpenAI's >272K prompt threshold: 20,955 events across 789
rollouts, max observed input 244,361. Codex's `~` rests on that assumption;
the window is configurable and absent from the wire, so a tripwire is deferred
in TODOS. Anthropic 4.6+ bills the full 1M context at standard rates except
Haiku 5.5, whose accepted standard-rate limitation is documented above. The
Anthropic rate refresh landed in Track 58A, verified 2026-09-14; 57A's
host delivery and model-scoped at-most contract remain in force, with the
details carried by `cost_floor` in `MM_HEALTH`.

Provenance is per vendor.

- Anthropic `PRICING_LAST_UPDATED` (2026-11-25, [pricing](https://platform.claude.com/docs/en/about-claude/pricing)).
- OpenAI `PRICING_OPENAI_LAST_UPDATED` (2026-11-25, [Standard pricing](https://developers.openai.com/api/docs/pricing)).
- xAI `PRICING_XAI_LAST_UPDATED` (2026-11-25, [pricing](https://docs.x.ai/developers/pricing)).
- Google `PRICING_GOOGLE_LAST_UPDATED` (2026-11-25, [Gemini pricing](https://ai.google.dev/gemini-api/docs/pricing)).
- Muse `PRICING_MUSE_LAST_UPDATED` (2026-11-25, [pricing](https://dev.meta.ai/docs/pricing-rate-limits), also `PRICING_MUSE_SOURCE_URL`).

Each vendor's date and source URL ride in `MM_HEALTH.pricing`, including
`xai_url` (`https://docs.x.ai/developers/pricing`), `muse_verified`, and `muse_url`.
Literal four-field cards are ordered **input, cache read, cache create, output**,
in **USD per million tokens**: `gpt-6.2-astra` `(8.00, 0.40, 10.00, 40.00)`,
`gpt-6.2-sol` `(2.00, 0.10, 2.50, 10.00)`, `gpt-6.1-sol` `(2.00, 0.10, 2.50, 10.00)`,
`gpt-6-sol` `(2.00, 0.20, 2.50, 10.00)`, `gpt-6-luna` `(0.10, 0.01, 0.125, 0.50)`,
`gemini-4-carbon` and `gemini-4-argon` `(2.00, 0.10, 0.00, 10.00)`,
`gemini-4-neon` `(3.00, 0.15, 0.00, 15.00)`, `gemini-3.8-flash` `(0.75, 0.075, 0.00, 3.75)`,
`grok-4.7-fast` `(4.00, 1.00, 0.00, 12.00)` (long `(6.00, 1.50, 0.00, 18.00)`),
Muse Wonder/Wonder Full `(4.00, 0.20, 0.00, 20.00)`, and Muse Spark 1.3
`(1.25, 0.15, 0.00, 4.25)`. For models with a scheduled vendor price change,
the shipped table carries the rate in effect on the date checked. At the check
above, `gpt-5.6-sol` had promotional pricing through 2026-11-30,
`gemini-4-carbon` and `gemini-4-argon` had increases scheduled for 2026-12-01,
and `gemini-3.8-flash` had an increase scheduled for 2027-01-01.
When `/retro-fleet` checks official vendor docs before Pass 2, it uses the run's
UTC date to select the active rate and passes it via `--set-model-price`.
The CLI fetches no rates.

**Local pricing overlay.** `PRICING_CACHE_PATH` defaults to
`~/.config/mind-meld/pricing-cache.json`, with `MM_PRICING_CACHE_PATH` as the
hermetic override. This is local account state, never synced. Its version-1
schema has a `models` map keyed by model id; each card has `input`,
`cache_read`, `cache_create`, `output` and `verified_date`. Only an explicit
`--mark-pricing-verified` adds or updates the top-level `verified_date`.
Both dates are ISO `YYYY-MM-DD` and at most one day in the future (a
skewed writing clock must not pin an override or suppress refresh). IDs match
`^[a-z0-9][a-z0-9._:-]{0,127}$`; rates must be finite non-bool numbers in
`[0.0, 1000.0]`. Passive reads ignore invalid data, memoize by
`(resolved_path, st_mtime_ns, st_size)`, and never create files or locks.

Active cached cards precede `PRICING`, curated vendor aliases, Claude family
fallback and single-tier vendor family fallback. A `VERIFIED_MODEL_IDS` member's
cached card is active only when its date is **on or after**
`_builtin_verified_date(model)`, mapped across all five vendors. Other valid
cached cards are active without that gate. For Grok aliases
(`_GROK_OVERRIDE_CARD_BY_MODEL`, Track 111B / 167A), a cached card for `grok-4.7`
reaches `grok-4.7-build`, one for `grok-4.7-fast` reaches `grok-4.7-build-fast`,
and one for `grok-4.6` reaches `grok-4.6-build`; that alias-reached card is active only when it passes the
date gate of both the alias id and the card id, and an active exact-id card
takes precedence. Other curated aliases and vendor family fallback stay
exact-id. `active_cached_model_ids` and `cached_model_ids` list only cache ids
whose own card is active. `is_verified_model` accepts
built-in verified IDs and active cached IDs; `resolve_prices` remains the
sole priced-predicate. `resolve_long_context_prices` keeps returning the
bundled long card under an active override, while `long_context_ceiling_known`
permits the at-most figure only when the active override equals the bundled
base card rather than pairing a changed base price with an old ceiling.

`--set-model-price MODEL=IN,CACHE_READ,CACHE_CREATE,OUT` is repeatable and
dates each supplied card today UTC. `--mark-pricing-verified` independently
dates the whole-table check today UTC; setting cards alone cannot do that.
Writes use `locked_json_rmw(..., on_contention="block")`, the fsutil pytest
real-state guard, and oldest `(verified_date, model_id)` eviction above
128 models (cards written by the update are evicted last). An existing
malformed or non-dict cache refuses the explicit write instead of
discarding its cards (`PricingCacheUnreadableError`, exit 1 with an `rm`
fix naming the quoted, terminal-sanitized path; an `unreadable` cache stays
a plain `OSError` with a retry fix, because its cards may be intact); the
same refusal covers a present version that is not exactly integer `1`, a
non-dict `models`, a `verified_date` validation would not preserve, and
cards that would fail validation or carry fields this writer would strip
(a card the same update overwrites is exempt, so it can be repaired).
More than 128 distinct `--set-model-price` values exit 2. Other top-level keys are dropped
on write (forward compatibility is one-directional). `lockedjson`
classifies any `ValueError` or `RecursionError` from `json.loads`
(oversize int literals, pathological nesting) as `malformed`, so neither
the passive reader nor the explicit writer can crash on one. A generic
write-failure retry fix reconstructs the requested `--set-model-price` and
`--mark-pricing-verified` arguments. Invalid specifications exit 2 with sanitized input and a fixing
example; explicit lock/read/write failures exit 1 with sanitized stderr and
one fixing command. A successful `--set-model-price` and/or
`--mark-pricing-verified` write prints one `Pricing:` confirmation line to
stderr (naming the saved model IDs and/or stamped date and the cache location
class, `default location` or `set by MM_PRICING_CACHE_PATH`, never the path
itself) and nothing new to stdout; failure text is unchanged. Tests isolate the cache, including CLI subprocesses.
To reset the overlay, remove the selected cache file while no pricing update
is running, then rerun: bundled rates and verification dates apply again.

`MM_HEALTH.pricing.effective_verified_date` is
`max(min(all five bundled vendor dates), cache.verified_date)`.
`unpriced_model_ids` and `unverified_model_ids` are sorted active in-window
model IDs; override-grammar IDs are emitted as exact pricing-cache keys, and
IDs outside that grammar are sanitized diagnostic strings. Excluded cost
models are omitted. Unverified includes
both unpriced models and family extrapolations. `cached_model_ids` lists
active overrides. `refresh_due` is true when effective verification is more
than seven days before `data.until`'s UTC date or any unverified in-window
model exists. A refresh request does not itself assert that a bundled price
is wrong. Pass 2 checks official vendor docs before changing rates or marking
the table verified. Offline or inconclusive checks preserve available
fallback rates and caveats; never mark verification on a failed check.

**Publication-proof release evidence.** After merge and upgrade on the
Grok-producing Mac, use the attended recapture bridge or a substantive push;
observe the Grok warm notice when cold. On a SECOND Mac, `mm pull` then
`mm retro-fleet 7d --dump-host-usage` must show a new `as_of`, Grok in
`consulted`, and nonzero `grok-4.6-build` counters. The retro must name its
inherent floor. After the next real capture, require an advanced `as_of` with
Grok still consulted. Cache success alone never proves publication. Upgrade
the producing Mac for delivery, the rendering Mac for prices, and refresh
the agent with `mm install-skills` plus restart for the decoder.

**Track 58A presentation and floor arithmetic.** `VERIFIED_MODEL_IDS` is a
separate explicit set covering every override and currently verified family
id, plus the curated vendor ids at their respective dates. It does not gate
pricing. `is_verified_model` also recognizes active local cache cards.
A priced id outside both gets a bounded, sanitized "Models priced by
family extrapolation" detail under `pricing_extrapolated` in `MM_HEALTH`
naming each mapped rate target (`<model> → <target>` for vendor cards such as
`gemini-pro-orchestrator-neon → gemini-4-neon`, and `<model> → <family> family`
for Claude family fallback, capped at `_UNPRICED_MODEL_NOTE_CAP`), never an
unpriced label.

`floor_prices` lives beside `resolve_prices`: Anthropic uses the minimum 5m
cache-write rate (1.25x input), vendor literal cards are unchanged. One floor
condition makes **every verified priced model in that agent row** use floor cards;
`_section_costs` computes models and total from that same basis. Under a floor
(`≥`), models priced by family extrapolation (`_priced_by_extrapolation`:
`resolve_prices(m) is not None and not is_verified_model(m)`, excluding
`COST_EXCLUDED_MODELS`) are left out of `_floor_costs` and contribute nothing
to the `≥` figure, while still being named with their mapped targets under
`pricing_extrapolated` in `MM_HEALTH`; a floor row whose only priced volume is
extrapolated (or whose non-extrapolated priced models have zero volume) renders
`—` and emits `cost_unavailable`, never `≥$0`.

Since 1.1 host tokens are summed
fleet-wide per agent rather than kept as per-machine subtotals; see the
unified-agents renderer contract for the possible-overlap detector and its
limits. Floors are computed per AGENT row. Model-specific pricing causes stay
with their family; partial/failed-reader coverage applies to every family
because the missing models cannot be attributed. The markers are `~` estimate, `≥` floor of
a priced subtotal under bundled assumptions — **not a guaranteed billing
minimum** — and `—` unavailable, never zero. Estimates (`~`) may extrapolate at
the family rate; floors (`≥`) never do. Claude
coverage gaps floor the Claude row. The five-line `RATE_MARKER_LEGEND` no
longer renders; the same definitions live in `MM_HEALTH`'s `pricing.basis`.
`tokens_incomplete` names missing Claude coverage and its remedy; `cost_floor`
names an available priced lower bound, while `cost_unavailable` names a missing
priced basis. Neither claims to measure pre-v2 omissions.

**SKILL.md Step 4 bounded alias judgment (Track 169B).** When an unpriced model
ID unambiguously names a documented model or tier that the CLI's deterministic
fallback did not resolve, `/retro-fleet`'s LLM layer may apply that documented
rate to the alias's own token counts and report a separate extrapolated `~`
estimate. It names the alias-to-model mapping and preserves the CLI's floor or
unavailable cost. The `unpriced_models` remedy still applies outside this
report-only exception. `--set-model-price` and `--mark-pricing-verified` remain
strictly for rates established by official vendor pricing docs. Inferred alias
guesses must never be persisted or used to mark pricing verified. Ambiguous
model IDs and subscription prices stay unpriced.

`window_bounds` rejects instant-stale snapshots before inclusive day slicing;
`contributes_in_window` is shared by the unified rows, host-only coverage view,
and duplicate detector. `as_of` before `since` but on the first UTC day
contributes nothing to any of them. The retained inventory survives for
forensics, stale snapshots contribute no window usage, and exact
`as_of == since` plus the accepted 24h future clamp keep their semantics.

The 1.1 renderer has one `## Agents` table and one card `AGENTS` block.
Each row reports the same token basis, observed days, contributing machines,
and estimated cost; the body also names the top model. Model ids pass through
`_safe_short` and bounded labels. There are no Claude-only counter tables,
per-machine economics tables, or separate source-scope footers. Model-specific
at-most details, pricing provenance, and named floor causes live in
`MM_HEALTH`. Goldens exercise 80 and 120-column terminals.

Fast-mode turns on Opus 5 / 4.8 bill at 2x and are priced here at standard rates.
D1 = B: disclosure only. Local evidence, 2026-09-14: zero fast rows among
22,042 carrying `speed`, 4,297 lacking it (absence is not chronology). No
detector, cache field or wire flag is added; exposure elsewhere is unknown.
Producer, renderer and decoder upgrades are separate. The [README upgrade instructions](../../README.md#upgrading) cover updating the local renderer and skill.
Health issues retain the relevant caveat and remedy information. Codes are the
skill interface: the AST test requires every literal `note(<code>, ...)` code
in SKILL.md, and the skill reports an unfamiliar code verbatim rather than
inventing an interpretation. `SKILL_MIN_VERSION` gates the local
renderer separately from the peer capture floor `ATTENDED_USAGE_MIN_VERSION`.

**Invariant 3 — `model_family` matches POSITIONALLY against a literal
allowlist, never by substring.** Model ids are peer-controlled (peer's
Claude Code jsonl → mm-events → this machine's aggregator) and as of
v0.12.13 they drive a pricing decision, not just display. A substring
test would bill a planted `claude-haiku-opus-4-5` at Opus rates. This
mirrors `storage/keys.py`, which validates components at construction
rather than trusting shape. Pinned by
`test_token_usage.py::TestModelFamily::test_positional_match_not_substring`.
An id scheme that stops fitting `claude-<family>-...` degrades to
unpriced, which is the safe direction — silence is what this fixed.

**Invariant 4 — never print a confident total over incomplete data.** Any
unresolvable model in the window makes any priced subtotal a floor (`≥`);
an entirely unpriced row keeps its cost unavailable (`—`). The stderr
breadcrumb in `estimate_cost` is NOT sufficient on its
own: it fired for four unpriced models across the whole v0.12.x line and
nobody saw it. The load-bearing signals are the rendered ones — the `≥`
marker and its `MM_HEALTH` issue.

**Invariant 5 — bundled dates are provenance; refresh is a skill action.**
`PRICING_LAST_UPDATED` and the four other vendor dates describe checked
bundled cards. The CLI makes no network request. The seven-day/new-model
`refresh_due` signal asks the skill to consult official docs; it is neither
a billing guarantee nor a warning that age alone proves a wrong price.
Only a successful documented check authorizes `--mark-pricing-verified`.

**Invariant 6 — `_short_model_name` handles BOTH id shapes, gated on the
family allowlist.** The pre-v0.12.13 version required 4 dash-segments, so
every 3-segment Claude 5 id (`claude-opus-5`) fell through to the raw
string and rendered beside a prettified `Opus 4.8` on the same line.
`parts[2:4]` joined by `"."` yields `4.7` for a 4-segment id and `5` for a
3-segment one with no branch.

Relaxing the count to `>= 3` is NOT sufficient on its own, and the first
draft shipped that bug: legacy ids put the version where the family
belongs, so `claude-3-opus` rendered as `3 opus` and `claude-3-5-sonnet`
as `3 5.sonnet`. Those ids are reachable — `_normalize_model_id` strips
the `-YYYYMMDD` suffix, so `claude-3-opus-20240229` arrives 3-segment.
The prettify branch therefore also requires `token_usage.model_family(m)
is not None`, which keeps token_usage the single owner of "what is a
family" (this module owns presentation only) and makes anything
unrecognized fall through to the raw defanged string. Pinned by
`test_legacy_id_shapes_are_not_mangled`.

**`model_family` is exported for RENDERING, and is not a priced-
predicate.** `model_family(m) is not None` reads like one and is subtly
wrong — it disagrees with `resolve_prices` for any id carried by a
`PRICING` override. Invariant 1 still stands: `resolve_prices` is the
only correct answer to "is this priced."

**Known approximation (deliberate).** `_CACHE_WRITE_MULT` is `2.0` (the
1h-TTL rate). Anthropic bills 1.25x for 5m and 2x for 1h; the synced wire
format carries one `cache_create` total with no TTL split. Measured on a
24-file local sample: 83% of cache-write tokens were 1h. So 2x overstates
by ~+3.5% of a window's total where 1.25x understated by ~11%. The exact
split IS available in the jsonl
(`message.usage.cache_creation.ephemeral_{5m,1h}_input_tokens`) but
reading it is a wire-format change with a mixed-fleet discriminator —
tracked in `TODOS.md`, deliberately out of v0.12.13's scope.

**Peer token counts are clamped at the trust boundary.**
`aggregator._safe_int` bounds every synced token field to
`[0, _MAX_SAFE_TOKENS]` (`2**53`, the largest float64-exact integer).
Two distinct failures motivate it, both widened by family-tier fallback
because the reachable id set grew from five hardcoded ids to any
`claude-<family>-*`. A 400-digit integer survives `json.loads` and then
raises `OverflowError: int too large to convert to float` inside
`estimate_cost`'s multiply — nothing between there and
`cli.retro_fleet_cmd` catches it, so `mm retro-fleet` dies with a
traceback. And a negative count silently subtracts from the fleet total,
letting one bad peer shrink the cost line or push it to zero and
suppress it entirely. Do not relax these clamps to "preserve" peer
values; a token count outside this range is already garbage. Pinned by
`TestPeerTokenClamping`.

**Not fleet-skewed.** Pricing is applied locally at render time, from
`tokens_by_model` carried over the wire. Fixing the local table fixes the
card immediately, even with other machines on older mm. No peer migration.


## Attended sync-run evidence and status projection (Track 77A)

`last-attended-runs.json` is separate from `last-attended-capture.json`.
`attemptlog.write_run` stores at most one execution per push/pull; status and
diag read it. It says nothing about peer delivery or the completeness or
publication of a host snapshot. Keep capture's schema, closed causes,
readiness/remedy helpers and publication proof intact. No new catch-up,
consecutive-push or hold-escalation counter exists. Budget notices alone never
invent a future escalation policy. Source/format safety wins before conflicts,
run failure/actionable degradation or uncertain history, current capture
prerequisite/reader blockers, first push, pending content/metadata and qualified
local healthy. Advisory discovery/updates/skill drift stay in detail.

Run outcomes: success/degraded/failed/skipped. Causes: ok, no-changes,
setup-error, authentication-error, lock-held, snapshot-refused, storage-error,
crypto-error, command-refused, interrupted, unexpected-error, result-degraded.
Interrupted is failed, not an extra outcome. Bare typer.Exit without a result
is command-refused with unknown side effects; no fabricated partial counts.
Known accepted push content survives a later maintenance error. Optional
capture degradation cannot become content failure or change the primary exit.

Counts preserve existing units: push total_new/modified/deleted are file-entry
counts, content_files excludes mm-owned sources, held counts distinct held
files, events_degradations counts producer phrases, maintenance_failures counts
contained follow-up failures. Pull total_written/merged/skipped/conflicted/
failed count file outcomes, total_skipped_unknown_source counts (peer, source)
pairs, corrupt_peer_count counts peers, durability_fsync_failures counts parent
flush failures. bytes_transferred counts bytes separately. These are not
summable across categories as unique files. No paths or raw error messages are
stored in counts. The bounded schema/locking/error protocol is specified in
sync.md; completion timestamp is captured once before nonblocking RMW.

Producer detail families are append-size skips, cursor hold/coverage,
discovery budgets/errors/empty, git/session budgets and errors, locked/skipped
token cache, closed host-reader skip phrases and tail exception class. Preserve
safe reasons, count and remedy; normalize missing custom mm-events absolute
paths to the source label. Unknown or unsafe phrases and excess/overlong detail
are explicitly counted as not retained. Known host links can become the safe
mm diag reference; no host logs or local paths are copied. A generic degraded
classification remains when detail is omitted. Generated JSON <=16 KiB and
mode 0600; status/diag do not write it or create an evidence lock. Normal
missing upgrade history requires no seeding runs. Contention/damage is unknown,
not success; recovery never recommends deleting a live lock or blind sync retry.

Diag includes `last_autorun`, `last_attended_runs`, and `sync_run_projection`
in JSON and text. With valid `last-mesh.json` evidence, both formats filter
old removal-wait clauses from `last_autorun`, as `mm status` does. The on-disk
hook breadcrumb and the raw `last_attended_runs` retain historical detail.
Each auto/attended store retains only its latest record per verb. Later writes overwrite it, so
this projection cannot recover overwritten failures. Strict later completed
success can resolve an available earlier same-verb failure in either direction;
a skip cannot. Routine lock-skip alone need not block a healthy local
comparison; finding zero repositories remains advisory. Equal, invalid,
naive, future, contradictory writer/completion order or insufficient-scope
evidence cannot prove recovery. Conflicting equal or older timestamp writes
retain the newer facts with ordering uncertainty, including clock rollback.
A limited source/from-device pull labels its coverage. Status displays only the
selected execution summary per verb; independent current capture/publication
facts remain. Hide a capture attempt only when latest_attempt_superseded already
proves it, retaining the raw attempt in diag. Preserve autorun staleness meaning;
never label attended age “no autorun.”

Status verdict begins the report after required authentication; getpass remains
outside deferred post-auth notices. Emit one safe plain stdout line, no Rich
wrapping/truncation; fatal errors restore output, preserve notices and original
exit/exception, and finish with a fixing command. Inspection remains write-free
apart from the existing seen-sources exemption, with one capture parsing pass.
No live keyring, wheel, Linux Secret Service or fleet acceptance is inferred
from portable tests. This track does not complete all quiet-output acceptance
and does not claim owner/fleet quiet-output acceptance. Track 78A now owns
the attended partial-pull exit 1 and outcome-last order described above.


<a id="host-reader-adapter-contract"></a>
## Host reader adapter contract (Track 84A)

Under [docs/SPEC.md](../SPEC.md) Constraints ("Core and extensions"), host-specific
usage readers live in `src/mind_meld/hosts/<host>.py` (starting with
`src/mind_meld/hosts/codex.py` in Track 84A), while `src/mind_meld/host_registry.py`
owns the reader registry and dispatch (`HOST_READER_DIAGS`, `HostReaderDiag`,
`reader_usage_diag`, `reader_cache_cold`, `warm_host_cache_inline`) and
`src/mind_meld/host_usage.py` retains the shared reader kit (`HostUsageResult`,
`HostUsageBuckets`, `_aggregate`, `_fingerprint`, `_carry_reason`,
`_carry_read_timing`, `_cached_read_timing`, `_skip_failed_cache_write`,
`_pause_gc`, `_normalize_inclusive_counters`, `PERMANENT_REASONS`,
`PERSISTABLE_REASONS`, and the remaining in-place readers until their own moves).
The nine clauses below record the existing reader obligations and named
exceptions; they do not add a new reader API. `tests/test_host_adapter_contract.py`
qualifies the detailed runtime rows for Codex, Muse and (Track 110A) Grok Build,
while `tests/test_module_boundaries.py` enforces ownership and imports.
Antigravity remains in place until its own adapter work. Grok Build's
adapter is `src/mind_meld/hosts/grok.py` ([reader section](#grok-build-usage-reader-track-110a)).

1. **Consent gate and closed default (`events_tail.HOST_READER_SOURCE_GATE`, `_default_host_readers`).**
   Every live reader in `events.HOST_USAGE_TOKEN_SOURCES` has an entry in
   `events_tail.HOST_READER_SOURCE_GATE`. For source-gated
   readers, an absent gating source in resolved sources makes
   `_default_host_readers(sources)` omit the reader. Grok Build is selected only
   when `grok_consented` (`config.grok_usage_consented`) is true; its gate entry
   `"grok"` names the source its stop remedy disables, and every
   `_default_host_readers` call site passes the same verdict. For readers that
   carry a `consented` parameter (`read_muse_usage`,
   `read_agy_usage`, `read_grok_usage`), the default is `consented=False` and an unconsented call
   returns `_incomplete("no_metadata_ledger")` before any filesystem stat,
   directory listing, file open, or cache creation.
2. **Failure isolation (`events_tail._capture_host_usage`).**
   Each reader runs inside its own failure boundary in `_capture_host_usage`:
   an incomplete result (`reason` in `PERSISTABLE_REASONS | {"locked", "no_metadata_ledger"}`)
   or an unexpected exception from one reader records that reader's skip/degradation
   and leaves sibling consented readers' completed buckets, `tokens_by_day`, and
   publication intact.
3. **Bounded scan and deadline carry (`_expired`, `_carry_reason`, `_carry_read_timing`).**
   Pre-lock deadline expiry returns `_incomplete("deadline")` without touching or
   creating the cache file. An incomplete Codex, Grok or Muse scan preserves prior
   cached file entries and verified progress, carrying prior `last_complete_ms` /
   `last_complete_at`. A complete scan replaces the file map and prunes deleted
   entries even if the post-scan check finds it over budget; it records fresh
   completion timing but returns `deadline`. `_carry_reason` preserves permanent
   blockers across incomplete transient failures; a complete-but-late scan proves
   the old blocker gone and records `deadline`. `last_deadline_allotted_ms` exists
   only while `last_reason == "deadline"`. A scan complete within its final
   deadline check keeps its successful result if only serialization overruns.
4. **Private cache durability, permissions, and compact encoding (`lockedjson.locked_json_rmw`).**
   Reader caches live under `~/.config/mind-meld/` at mode `0600`, guarded by
   `locked_json_rmw(..., compact=True)`
   and `fsutil.refuse_real_state_write_under_pytest`. Lock contention returns
   `_incomplete("locked")` without mutating the cache. For Codex, Grok, Muse and
   Antigravity, a cache write `OSError`
   is routed through `_notice_cache_write_failure` (notice + diagnostic capture)
   and preserves the scan's in-memory `HostUsageResult`. Codex, Grok, Muse and Antigravity's
   unchanged failed sweeps do not rewrite the cache when neither the standing
   `(last_reason, last_reason_since)` pair, the deadline allotment, nor any learned file entry
   changed (for Antigravity, `learned` also covers a changed validated `last_error_detail` or
   `error_db_count`).
   See [durable-writer error policies](sync.md#atomic-write-publication-failures).
5. **GC pause restoration (`_pause_gc`).**
   Full reader passes run inside `with host_usage._pause_gc():`, disabling
   cyclic garbage collection during the scan and restoring the caller's prior
   `gc.isenabled()` state on normal return and on any exception (`RuntimeError`,
   `KeyboardInterrupt`).
6. **Disjoint counter semantics (`events.COUNTER_SEMANTICS_DISJOINT_V1`).**
   Every reader emits disjoint day and per-model buckets (`input` is uncached
   input; `input + cache_create + cache_read + output` is total tokens), with
   day keys matching `tu.TOKEN_FIELDS` on `hosts` and `tu.TOKEN_FIELDS + ("by_model",)`
   on `tokens_by_day`. Inclusive host ledgers normalize through
   `host_usage._normalize_inclusive_counters` before aggregation so
   `cache_read + cache_create > input` fails closed with `reason="malformed"`.
   Coverage is shared across `tests/test_host_usage.py:TestCounterSemantics`
   (Codex inclusive rejection and Muse disjoint passthrough) and
   `tests/test_muse_usage.py:test_fixture_totals_are_disjoint_and_attribution_is_not_counted`
   (Muse fixture totals), rather than a new row in the adapter contract suite.
7. **Registry and diagnostic completeness (`host_registry.HOST_READER_DIAGS`, `reader_usage_diag`, `reader_cache_cold`, `warm_host_cache_inline`).**
   `tuple(HOST_READER_DIAGS)` equals `events.HOST_USAGE_TOKEN_SOURCES` in order;
   `events_tail.WARMABLE_HOST_READERS` is a subset of `HOST_USAGE_TOKEN_SOURCES`.
   Each `HostReaderDiag` names its `owner` module, `function`, `ready_key`,
   `ready_value`, and `label`. Every `<reader>_usage_diag()` returns at least
   `cache_state`, `last_reason`, `last_reason_since`, `model_count`, `models`,
   and `spec.ready_key`. Codex, Muse, Antigravity and Grok Build also expose
   `files_cached` and `files_on_disk` (Grok Build adds `usage_less_skipped`). `warm_host_cache_inline`
   raises `ValueError` naming `host_registry.py` and this section anchor when
   given an unknown reader name.
8. **Call-time owner resolution (monkeypatch contract).**
   `host_registry.reader_usage_diag`, `host_registry.warm_host_cache_inline`,
   and `events_tail._default_host_readers` resolve reader and diagnostic
   callables on their owner modules (`codex_host.read_codex_usage`,
   `getattr(descriptor.owner, descriptor.function)`) at dispatch or selection
   time rather than binding function references at import time. For Codex,
   `_default_host_readers` binds the callable when selection runs, not when the
   selected callable is later invoked. `hosts/*.py` calls shared
   `host_usage` helpers module-qualified (`host_usage._expired(...)`). Patching
   the owner before the relevant dispatch or selection intercepts that call.
9. **Import boundaries and test-time path isolation.**
   `hosts/__init__.py` is empty (`hosts/codex.py` and `hosts/grok.py` are the adapters). Every `hosts/*.py` module imports only stdlib
   and `mind_meld.{host_usage, token_usage, lockedjson, fsutil, errors}` — never
   `cli`, `core`, `statusflow`, `events_tail`, `host_registry`, or sibling
   `hosts.*`. `host_usage` never imports `hosts/*` or `host_registry`;
   `host_registry` never imports `cli` or `events_tail`. Importing any
   `mind_meld.hosts.<host>` or `mind_meld.host_registry` in a fresh interpreter
   never loads `mind_meld.cli`. Under pytest, `tests/conftest.py:_isolate_host_usage`
   redirects every reader's session roots and cache paths on its owner module
   into `tmp_path`.

**Adding or extracting an adapter:**

- Put host-owned definitions in `hosts/<host>.py`; keep `hosts/__init__.py`
  empty and call shared `host_usage` helpers module-qualified.
- Register the owner and diagnostic descriptor in `host_registry.py`, wire
  call-time dispatch and the source consent gate, and keep the active-reader
  and warmable-reader inventories consistent with clause 7.
- Retarget callers and patches to the owner. When replacing `time` or
  `datetime` bindings, patch both the adapter and the shared kit.
- Redirect every session root and cache path in `tests/conftest.py` before
  enabling a contract row; test execution must not touch real host state.
- Add the reader to the parametrized contract, including the consent boundary,
  failure isolation, owner-lookup sentinel, and fresh-process import checks.
- Update the ownership inventory, seeded boundary gates, and invariant routing;
  verify fixture parity and cache compatibility before changing reader behavior.

## Grok Build usage reader (Track 110A)

`src/mind_meld/hosts/grok.py` (`read_grok_usage`, `grok_usage_diag`) reads Grok Build's
per-turn usage into the `grok` host family. It replaces the reader
retired before v1.11.8; its record shapes, census and the reasons for the source choice are in
`tests/fixtures/host_sessions/grok/CONTRACT.md` (Grok Build 1.0.70, bound to
`GROK_USAGE_CENSUS_HOST_VERSION` by `tests/test_grok_usage.py`).

- **Source choice.** The only file opened is `~/.grok/sessions/<cwd-dir>/<session-id>/usage.json`
  (the root is fixed, not `GROK_HOME`, like Codex's). `updates.jsonl` is the ACP conversation
  stream and is never opened, nor is `chat_history.jsonl` or any other session file. A session
  without `usage.json` (no `updates.jsonl`, a 1-line or a 2-line one of `hook_execution` updates,
  as Paseo leaves) is a cached zero entry (`{"absent": true}`) counted in `usage_less_skipped`;
  an unchanged `usage.json` (`dev`, `ino`, `size`, `mtime_ns`) is reused unread, so later pushes
  `lstat` each session and open nothing. Symlinked cwd or session directories, non-directory
  siblings such as `.cwd`, and a symlinked or non-regular `usage.json` are never followed.
- **Counter semantics.** Rows (`turns`) are per turn; the `session` object includes history
  inherited by resume or fork and is never read. `inputTokens` is inclusive of `cachedReadTokens`
  and `cacheCreationTokens` and goes through `host_usage._normalize_inclusive_counters`;
  `reasoningTokens` is inside `outputTokens` and is never added. Counters come from each
  `modelUsage` entry (one stored turn per row and model, disjoint). The day is `endedAt`'s UTC
  date. A nonzero `cacheCreationTokens` marks that day partial (the Codex rule). `turnNumber`
  contributes only to the hashed dedup key; `totalTokens` validates the input/output identity.
  Neither is stored directly or published. `modelCalls`, `turnCount`, `costUsdTicks`, `session`
  and `primaryModelId` are ignored entirely.
- **Dedup and subagents.** A turn key hashes `(endedAt, turnNumber, model)`; equal keys across
  files (a fork repeats its parent's rows byte-identically) count once, and the same key with
  different counters is `malformed`. Subagent usage is folded into the parent turn's row (the
  census saw no child directory); if Grok Build ever writes child sessions with their own
  `usage.json`, the contract needs a re-census.
- **Validation.** Unknown extra keys at any level are ignored. Required keys are exactly the ones
  read; a missing required key, a non-object row, or `totalTokens != inputTokens + outputTokens`
  is `unsupported` (a standing blocker with the `mm update` remedy, or the no-release clause when the cached upgrade view is `current`); bad JSON, a non-integer,
  negative or over-2^53 counter, a naive, unparseable or unrepresentable UTC `endedAt`,
  an empty, invalid-UTF-8 or oversize model id,
  `reasoning > output`, per-model sums that differ from the row, or `cachedRead + cacheCreate >
  input` is `malformed`; a file replaced mid-read is `stale`. Any of these fails this reader
  alone (clause 2): content sync keeps its own exit status, siblings publish, and `mm status` and `mm diag` name
  the failure and its remedy (`mm update` or `mm disable-source grok` for `unsupported`, as above).
- **Consent and the never-open rule.** The reader runs only when
  `config.grok_usage_consented(config)` (the `grok` source, or `[retro] grok_host_usage = true`,
  unless `grok` is in `disabled_sources`) holds. `events_tail._default_host_readers(...,
  grok_consented=...)` selects it after Codex; its five call sites (push capture, init backfill,
  `cli._capture_attended_usage`, the recapture notice, `statusflow._host_publication`) all pass the
  same verdict. `read_grok_usage(consented=False)` returns `no_metadata_ledger` before any stat or
  cache creation; `mm status` and `mm diag` list the sessions directory only when consented.
  Unconsented status says nothing about Grok; diag reports consent and mm's own cache state
  without inspecting the Grok sessions directory.
- **Cache.** `~/.config/mind-meld/grok-host-tokens.json` at 0600, compact, through
  `locked_json_rmw`, with `grok_format` 2: a cache written by the retired reader lacks it and is
  discarded on the first write. A turn reader persists a `census_host_version` pin only when cache
  reuse gates on it (Antigravity); other readers invalidate through their format marker and persist
  no census field (`GROK_USAGE_CENSUS_HOST_VERSION`, like `MUSE_USAGE_CENSUS_HOST_VERSION`, is a
  contract pin only). Keys are `host_usage._cache_key` digests of the session
  directory; entries hold identity, turn keys, day, model and disjoint counters, never paths,
  session ids or cost. A complete scan replaces and prunes the file map; an incomplete one
  (deadline) merges staged sessions over cached ones, so progress resumes without re-reading.
  Autopush never warms; the attended push warms a Grok `deadline` like the other warmable readers.
- **Wire slot.** `grok` occupies its pre-v1.11.8 slot:
  `HOST_USAGE_TOKEN_SOURCES` and `HOST_READER_DIAGS` read `("codex", "grok", "muse",
  "agy")`, because retained rows from mm 1.11.7 and earlier list `grok` before `muse` and
  `aggregator._token_sources_subsequence` rejects a known name out of order. Peers that predate
  this release show `grok` as an unknown or retired reader in coverage notes but still count the
  family.
- **Retro.** Grok Build tokens add to the Grok row (`grok-4.7-build` is
  in `token_usage.GROK_47_MODEL_IDS`, priced from the Grok 4.7 card; unknown ids remain an
  unpriced floor until a rate is available).

---

## Background capture catch-up (Track 165C)

When `mm autopush` stops at a cooperative capture deadline (`host:<name>` / `host:all`,
`git_discovery`, `git_walk`, or `session_scan`), `cli.autopush` records
`capture_deadline_only = True` on its `push` breadcrumb only when every recorded
degradation is a pure deadline notice (zero held files, mesh degradations,
maintenance/ledger/anchor/unwritable-root warnings, or walk/discovery errors),
exits `_auto_command_scope` (releasing `mind-meld.lock`), and calls
`capturecatchup.start_detached_catchup(trigger_phases)`. Previews (`--dry-run`)
never trigger catch-up, and `autopush`'s exit code and quiet output contract
never change.

- **Single-flight and lock hierarchy (`L1 < L2 < L3`).**
  `L1` is `~/.config/mind-meld/capture-catchup.lock`, `L2` is `mind-meld.lock`,
  and `L3` is individual `lockedjson` files (`capture-catchup.json`,
  `push-timings.json`, `git-capture-cache.json`, `capture-progress.json`,
  token/host caches). No command holding `L2` ever waits on `L1`, and no `L3`
  lock is held while acquiring `L1` or `L2`. `lockfile.is_lock_held` is a
  read-only probe (`O_RDONLY` + `LOCK_SH | LOCK_NB`) that never creates files.
  The launcher takes `L1` before spawning and passes its locked descriptor
  to the child. The parent closes its copy and the child holds the lock
  through process exit. When an exclusive owner already holds `L1`, the hook
  records a best-effort, nonblocking retrigger in `capture-catchup.json`.
  If a read-only probe still holds a shared lock after the launch retry,
  the hook saves the request for the next worker. A worker can run one
  bounded follow-up when a hook arrives after Step 2 begins or when a
  host warming request arrives during Step 1 and the first pass is
  unfinished. Final state writes retry briefly on contention and retain
  later retriggers for the next worker.
- **Capture-only two-step execution.**
  - **Step 1 (under `L1`, outside `L2`):** warms cold or deadline-stopped
    private host caches (`_capture_host_snapshot` with
    `warm_host_cache=_warm_host_cache_with_notice`) and cold Claude
    `session-tokens.json` (`token_usage.warm_token_cache_inline`) using
    attended budgets and per-reader/per-directory consent rechecks via
    `before_read`. Never touches `git-capture-cache.json` or `events/*.jsonl`.
  - **Step 2 (under `L1` -> `L2` with ~2 s bounded retry):** if `L2` stays
    contended, returns `result="deferred"` while keeping Step 1's warmed caches.
    Otherwise reloads `config.toml` fresh under `L2`, checks
    `lockedjson.locked_json_snapshot(GIT_CAPTURE_CACHE_PATH)` and refuses any
    state outside `{"valid", "missing"}` with `result="failed"` and
    `detail="Git capture index unreadable; run mm diag"`, runs single-phase
    attended capture (`origin=events.GIT_SNAPSHOT_ORIGIN_CATCHUP`, warm-only
    token policy, the timed host set from Step 1, and `before_read` config checks).
    Step 2 uses counts from Step 1 when the configuration still matches.
    It retains valid saved counts for readers still at deadline if a fresh
    count is unavailable. This avoids a second host-log inventory under
    `L2`. Git attribution uses one read-only identity-cache snapshot for
    both the author filter and its GitHub lookup evidence. A known noreply
    address or a recent standalone GitHub check on that baseline allows
    the walk. A full identity refresh can finish after a GitHub lookup
    failure, so its timestamp alone cannot qualify a filtered walk. If the
    cache is unreadable or the filter still needs a lookup, catch-up defers
    Git work and leaves its cursors pending for a normal push. A missing or
    never-refreshed cache follows the usual first-capture policy.
    A first-use discovery cancelled after opening the index initializes only
    its empty schema, so the worker can retry without carrying revoked roots.
    The worker
    appends `[git-snapshot(origin="catchup"), sessions-snapshot,
    host-usage-snapshot]` (no `mm-push` row) via `events.write_push_event(...,
    strict=True)`, confirms exact `git-snapshot` readback via
    `events_tail._commit_recorded_git_rows` before advancing `repo_cursors`.
    A failed cursor write remains a capture failure and preserves progress
    evidence. The worker hashes the appended day file
    (`event_file`, `event_sha256`), and stamps `finished_at` **before**
    releasing `L2` so any later hook gets `auto_push_at > finished_at`.
    Encrypted publication waits for the next push (auto or attended).
- **Origin & timings.** `events.GIT_SNAPSHOT_ORIGIN_CATCHUP = "catchup"` is
  excluded from push counts in `aggregator.py` and from push-batch cursor
  replay in `events.reconcile_uncommitted_push_cursors`, while its commits and
  coverage intervals count identically to `init` and `recapture`. Timings are
  persisted under `pushtimings.PUSH_KINDS` kind `"catchup"` in
  `push-timings.json`.
- **Status & diag (O8).** `capturecatchup.catchup_observation()` verifies
  `state == "running"` against `is_catchup_running()` (with one recheck) and
  synthesizes `state="finished", result="failed", detail="worker interrupted"`
  if a worker died without finalizing. `mm status` suppresses manual `mm push`
  advice only when a running or recent (`<= 24h`, `finished_at >= backlog_at`)
  `ok` catch-up covers a deadline-only backlog (including `mm-events`-only
  local diffs matching exact `(event_file, event_sha256)`), never hiding
  `partial`/`deferred` backlogs, user edits, or non-deadline degradations
  (`unsupported`, `errs > 0`, `incomplete_streak >= 3`, held files, independent
  attended push failures). A terminal result is visible while the worker
  still holds the launch lock during Git cleanup. `mm status` never infers or
  records catch-up resolution: while a part (host reader or Git capture) has a
  live backlog from real caches/cursors, that part's backlog line appends the
  last catch-up fact for that part (`background catch-up running`, or
  `background catch-up failed at <local time> (<detail>). Run: mm diag` with
  detail `interrupted` for an interrupted worker). If the last catch-up did not
  cover that part, nothing is appended; when a part has no backlog, nothing
  about catch-up is shown for it. `mm diag` exposes read-only `capture_catchup`
  (when, trigger parts, ok/failed/interrupted, detail) and
  `push_timings.by_kind.catchup` without creating or writing files.
