# Roadmap

State-organized execution plan: **In Progress** / **Current Plan** / **Future** / **Shipped**. Only shipped work has stable IDs; upcoming Groups and Tracks are regenerated whenever the roadmap is refreshed.

**mm syncs agent context and reports fleet usage for Claude Code, Codex, Grok Build, Muse and Antigravity.** [docs/SPEC.md](SPEC.md) is the product authority: its table says what each host gets, and the selected target is the owner's macOS and Linux fleet on Syncthing, reached by carrying the 1.x store onto a Syncthing folder. Each machine moves on its own schedule by reinstalling mm and joining the Syncthing fleet; a Mac not yet moved keeps running on iCloud Drive (SPEC O2). That target was achieved and released as 2.0.0 on 2026-11-28 ([PROGRESS.md](PROGRESS.md#acceptance): O1 through O4, O7 and O9 accepted, O6 through O8 holding). Current Plan is empty: the developer, 2026-12-01: "roadmap regen is fine, but otherwise don't think we have any work to do at this point".

Standing constraints are admission criteria for new Tracks. Apply the [planning rules](../AGENTS.md#planning) when drafting or draining work; the [constraint history](roadmap-shipped.md#planning-constraint-history) records their rationale.

- **A reproducible bug the owner actually encountered is admitted, not deferred (owner, 2026-11-09).** After the manager said the codex `skills/gstack/*` exclusion was not in the two Tracks being carded, the owner asked "why isn't that fix in our current roadmap? Anything that is a reproducible bug we actually encountered should be current". A Future entry that records a bug seen on the owner's machines, with a cause found in the code, goes to Current Plan on the next regeneration; deferral is for work nobody has hit, design questions and claims nobody verified, and the manifestation gate still prunes defects nobody has hit.
- **Host integrations require measured demand and live qualification.** A host usage reader's CONTRACT.md must record a real corpus census and the observed host version. Synthetic test cases can extend coverage but cannot supply that qualification.
- **Skill links require a discovery gap.** Before adding an agent row, prove the host does not already discover ~/.claude/skills.
- **Coordinate release versions and landing.** Implementation may proceed in parallel. Reconcile version bumps against the latest main and serialize release-bearing merges so two changes cannot claim the same release version. Keep pyproject.toml outside [shared infrastructure](shared-infra.txt).
- **Host discovery must not publish filesystem paths or transcripts.** Local discovery may read host logs, but encoded cwd paths never go on the events wire. Codex session attribution from decoded cwd remains refused; reconsider only with a metadata-only project index.
- **Explicit scope refusals remain in force.** OpenCode integrations and the roadmap-staleness gate remain dropped by user decision. Reopening any of them requires a new user scope decision. Standalone Grok Build support, dropped on 2026-10-19, was reopened by such a decision on 2026-11-05 (docs/SPEC.md). Cursor support, removed by the owner on 2026-11-07, is refused the same way: reopening it needs a new owner decision (docs/SPEC.md).
- **Publication-status precision requires an observed user problem.** A status/diag publication-evidence Track needs a wrong or permanently unknown status line a user actually saw. A synthetic probe alone does not admit that work.
- **Syncthing stays owner-managed outside O2 (spec, 2026-11-07).** mm discovers Syncthing and reads its state for `mm status` and `mm diag`, and changes Syncthing's configuration only for O2's setup, approval and mesh step (adding a device a fleet member's encrypted record names, clearing stale introducer flags on existing fleet peers mm paired, removing retired devices and correcting fleet device names; spec amended 2026-11-18 and 2026-11-27 to drop introducer marks on mm-managed machines) on a machine where it found the default configuration. Invite codes, relays, changing a pre-existing configuration and scan requests are refused until the spec's revisit trigger is observed. Track 154A shipped retirement removal and fleet-name correction on mm-managed machines.
- **One user, no compatibility work (spec, 2026-10-19).** Commands, config, output and host families may change with a README Upgrading note; only the storage-format refusal gates are kept. A Track that exists only to preserve compatibility is refused.
- **Output earns its line and uses the shared style (spec O8, amended 2026-11-10).** A Track that adds output to push or pull must show it is something that actually happened, a failure with its fix, data at risk or an actionable warning; routine detail (timings, counts of skipped or unchanged items, capture internals) goes to `--verbose`, `mm status` or `mm diag`. The auto commands stay silent unless the owner must act. Any new output on a hand-run command uses the shared style (O8.6) documented in the shared output helpers.
- **Core and extensions (spec, 2026-10-23).** Before a Track changes a host adapter or command group that still lives in `cli.py` or `host_usage.py`, a move-only Track just before it moves that piece into its own module behind a contract test, with no behavior change. No Track moves code that no planned Track changes; there is no one-shot rewrite.
- **Factory card conventions (2026-11-27, extended 2026-12-01).** Every Current Plan card keeps a `_tier: routine|standard|novel_` line. Any `_blocked-by:` line in Current Plan names Track IDs (for example `_blocked-by: 169A_`), never work-item IDs (`wi-...`), or is omitted when Group order already covers the dependency. A card's numbered acceptance list follows an `**Acceptance:**` label line; the factory's ready and next-track tooling refuses a card whose numbered list has no label or whose `_blocked-by:` names a work-item ID.

---

## In Progress

None declared (2026-12-01). No branch, session or open pull request is active for any Track.

## Current Plan

_tombstone: 27, 70, 71, 72, 73, 74, 86, 87, 88, 89, 90, 91, 92, 93, 94, 97, 98, 99, 100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 112, 113, 114, 115, 116, 117, 118, 119, 120, 121, 122, 123, 124, 125, 127, 128, 129, 130, 131, 132, 133, 134, 135, 136, 137, 138, 139, 140, 141, 142, 143, 144, 145, 146, 147, 148, 149, 150, 151, 152, 153, 154, 155, 156, 157, 158, 159, 160, 161, 162, 163, 164, 165, 166, 167, 168, 169, 170, 171, 172_

### Group 173: Retire the pre-v0.9.2 conflict era

_Depends on: none_

**This group delivers:** one conflict direction everywhere: pull stops sweeping for pre-v0.9.2 conflict copies, `mm resolve` loses its second label set, and a rerun after a failed promote can no longer show a newly created file as the remote side.

#### Track 173A: Retire pre-v0.9.2 conflict-format support
_3 tasks . ~150 LOC . medium risk . 23 files_
_id: wi-06a869_
_tier: standard_
**Outcome:** Pull and `mm resolve` carry only the post-v0.9.2 conflict format. Each pull skips the pre-inversion sweep and fleet version floor, `mm resolve` dispatches one way, and no leftover pre-v0.9.2 copy can be reaped or mislabelled.
**Supports:** [SPEC](SPEC.md) O1 (sync converges) and the "One user, no compatibility contract" constraint; developer (verbatim), 2026-12-01: "yes let's do the retirement".
**Done when:** every Acceptance item below holds, with the owner's per-machine `mm conflicts` results recorded in the PR, and `./bin/check --affected` passes.

**Acceptance:**
1. Before any code is removed, `mm conflicts` on every fleet machine lists no pre-v0.9.2 (`v0-`) conflict copy. The PR records each machine by role with its result; a copy found is resolved with `mm resolve` first.
2. The pre-inversion era is gone: the `v0-` migration on pull and resolve discovery (`_migrate_pre_inversion_conflict`, the inversion marker, `_INVERSION_SHIPPED_AT`), the `INVERSION_MIN_VERSION` floor in `_check_fleet_version_or_refuse` (its unreadable-`device.json` refusal is a separate decision the plan states), the pre-v0.9.0 `c`/`f` letter rejection, and the pre-inversion branches of resolve's dispatch, the conflict diff and the `mm conflicts` listing.
3. `_apply_conflict`'s stale-copy cleanup is checked against the removal: it still reaps only same-peer post-inversion copies. A test shows that a leftover `v0-` copy (for example from a restored backup) is never reaped by that cleanup or `mm gc`, never overwritten and never pushed as ordinary content; mm leaves it in place and the output says how to handle it.
4. A rerun after a failed promote never shows pre-inversion labels for a file another writer created at the original's name (Future entry wi-ac59dd, folded in). A test pins it.
5. Tests and docs describing the pre-inversion era are removed or updated: `docs/invariants/conflicts.md`, `sync.md` and `README.md`, the AGENTS.md conflict-invariants pointer, and a README Upgrading note.

_touches: src/mind_meld/resolveflow.py, src/mind_meld/pullflow.py, src/mind_meld/manifest.py, src/mind_meld/cli.py, src/mind_meld/conflictdiff.py, src/mind_meld/retention.py, src/mind_meld/devices.py, src/mind_meld/synclog.py, tests/test_conflict_copy.py, tests/test_integration.py, tests/test_conflictdiff.py, tests/test_manifest.py, tests/test_pullflow.py, tests/test_compat_contract.py, tests/test_codex_memory_source.py, tests/test_write_guard_inventory.py, tests/test_docs_routing.py, tests/test_module_boundaries.py, docs/invariants/conflicts.md, docs/invariants/sync.md, docs/invariants/README.md, AGENTS.md, README.md_
_read-first: docs/invariants/conflicts.md, docs/invariants/README.md, src/mind_meld/resolveflow.py (`_find_conflict_files`, `_migrate_pre_inversion_conflict`, `_resolve_interactive_loop`), src/mind_meld/pullflow.py (`_apply_conflict`, `_check_fleet_version_or_refuse`), src/mind_meld/retention.py_
_verify: ./bin/check --affected_

_Source: Future wi-06a869 ("Retire pre-v0.9.2 conflict-format support in 2.0": /full-review at `3289de2`, drained 2026-11-15; the developer approved retiring it in the 2.0 line), with wi-ac59dd folded in ("A rerun after a failed promote of a v0- conflict copy shows pre-inversion labels": Track 132D review, drained 2026-11-15). Trigger met by the 2.0.0 release (PR #401). Verified at `12a57d6`: about 335 pre-inversion references across `src/`, `tests/` and `docs/invariants/`, most in `resolveflow.py`, `pullflow.py`, `tests/test_conflict_copy.py` and `tests/test_integration.py`._

- **Confirm no machine holds a `v0-` copy and pin the cleanup.** The owner runs `mm conflicts` on each fleet machine before removal (criterion 1); add the leftover-`v0-` and failed-promote rerun tests (criteria 3 and 4). _tests/test_conflict_copy.py, tests/test_pullflow.py, ~40 lines._ (S)
- **Remove the pre-inversion code paths and rewrite their callers.** Migration, inversion marker, version floor, `c`/`f` rejection and the pre-inversion dispatch branches (criterion 2), ~450 lines removed plus ~80 lines of caller rewrites. _src/mind_meld/resolveflow.py, src/mind_meld/pullflow.py, src/mind_meld/manifest.py, src/mind_meld/cli.py, src/mind_meld/conflictdiff.py, src/mind_meld/retention.py, src/mind_meld/devices.py, src/mind_meld/synclog.py._ (M)
- **Remove pre-inversion tests and update the docs.** Criterion 5. _tests/test_conflict_copy.py, tests/test_integration.py, tests/test_conflictdiff.py, tests/test_manifest.py, tests/test_compat_contract.py, tests/test_codex_memory_source.py, tests/test_write_guard_inventory.py, tests/test_docs_routing.py, tests/test_module_boundaries.py, docs/invariants/conflicts.md, docs/invariants/sync.md, docs/invariants/README.md, AGENTS.md, README.md, ~350 lines (del)._ (S)

### Execution Map

A Track may start once every Track its `_blocked-by:` names has landed, whatever its Group or document order; a Group's ← set is display and adds no wait, and document order is priority, not a gate.

Group display adjacency (from the packer / GROUP_DEPS — display only, not a launch gate):
```
- Group 173 ← {}
```

Track detail per group:
```
Group 173: Retire the pre-v0.9.2 conflict era
  +-- Track 173A ........... ~M . 3 tasks
```

**Total: 1 group . 1 track remaining.**

---

## Future

Deferred: docs/roadmap-future.md (8 items)

## Shipped

<a id="track-68a-qualify-codex-memory-portability-and-recall"></a>
History: docs/roadmap-shipped.md
