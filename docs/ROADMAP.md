# Roadmap

State-organized execution plan: **In Progress** / **Current Plan** / **Future** / **Shipped**. Only shipped work has stable IDs; upcoming Groups and Tracks are regenerated whenever the roadmap is refreshed.

**mm syncs agent context and reports fleet usage for Claude Code, Codex, Grok Build, Muse and Antigravity.** [docs/SPEC.md](SPEC.md) is the product authority: its table says what each host gets, and the selected target is the owner's macOS and Linux fleet on Syncthing, reached by carrying the 1.x store onto a Syncthing folder. Each machine moves on its own schedule by reinstalling mm and joining the Syncthing fleet; a Mac not yet moved keeps running on iCloud Drive (SPEC O2). That target was achieved and released as 2.0.0 on 2026-11-28 ([PROGRESS.md](PROGRESS.md#acceptance): O1 through O4, O7 and O9 accepted, O6 through O8 holding). Version 2.0.1 retired the pre-v0.9.2 conflict format (Track 173A). Current Plan holds one Track: syncing Antigravity's conversation documents, which the developer asked for on 2026-12-04 and the spec added to the Antigravity row the same day.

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
- **Factory card conventions (2026-11-27, extended 2026-12-01 and 2026-12-04).** Every Current Plan card keeps a `_tier: routine|standard|novel_` line and an unfenced `**Problem:** <observed gap>` line; the factory refuses a card without one. Any `_blocked-by:` line in Current Plan names Track IDs (for example `_blocked-by: 169A_`), never work-item IDs (`wi-...`), or is omitted when Group order already covers the dependency. A card's numbered acceptance list follows an `**Acceptance:**` label line; the factory's ready and next-track tooling refuses a card whose numbered list has no label or whose `_blocked-by:` names a work-item ID.

---

## In Progress

None declared (2026-12-04). No branch, session or open pull request is active for any Track.

## Current Plan

_tombstone: 27, 70, 71, 72, 73, 74, 86, 87, 88, 89, 90, 91, 92, 93, 94, 97, 98, 99, 100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 112, 113, 114, 115, 116, 117, 118, 119, 120, 121, 122, 123, 124, 125, 127, 128, 129, 130, 131, 132, 133, 134, 135, 136, 137, 138, 139, 140, 141, 142, 143, 144, 145, 146, 147, 148, 149, 150, 151, 152, 153, 154, 155, 156, 157, 158, 159, 160, 161, 162, 163, 164, 165, 166, 167, 168, 169, 170, 171, 172, 173_

### Group 174: Sync Antigravity conversation documents

_Depends on: none_

**This group delivers:** the documents Antigravity writes for the owner in each conversation folder reach every machine with Antigravity enabled, while its transcripts, step outputs, scratch and uploads stay local.

#### Track 174A: Sync Antigravity conversation documents (top-level files in each brain folder)
_3 tasks . ~250 LOC . medium risk . 11 files_
_id: wi-7caaad_
_tier: standard_
**Problem:** Antigravity writes the documents it produces for the owner (for example `spec-draft.md` or `pass3.diff`) as files directly inside `~/.gemini/antigravity-cli/brain/<conversation-uuid>/`, and mm never syncs them: the `agy` source is rooted at `~/.gemini/config` and carries only `skills/`, `rules/`, `AGENTS.md` and `GEMINI.md`, so a document Antigravity wrote on one machine is missing on every other.
**Outcome:** With Antigravity enabled, the owner finds each Antigravity conversation document on every machine after push and pull, and each conversation's transcripts, step outputs, scratch files and uploads stay on the machine that wrote them.
**Supports:** [SPEC](SPEC.md) MVP-1, the Antigravity row of "What mm syncs and reports" (amended 2026-12-04), O1 (sync converges) and O6 (allowlisted scope); developer, 2026-12-04: "ok, we need mind-meld to sync that gemini folder", then "1" to "Yes, top-level files only".
**Done when:** every Acceptance item below holds, with the live check in item 5 recorded in the PR, and `./bin/check --affected` passes.

**Acceptance:**
1. With `agy` enabled, push publishes each regular file directly inside `~/.gemini/antigravity-cli/brain/<uuid>/` (any extension), and pull writes it to the same path on a peer, creating the conversation folder when the peer has none. Files directly in `brain/` itself, symlinks and other non-regular entries are not published.
2. Nothing under a conversation's `.system_generated/`, `scratch/`, `.user_uploaded/` or any other subfolder is published, and the push does not descend into those folders: a test shows a conversation's subfolders are neither listed nor read during the scan (`.system_generated/` holds nearly all of the 3.1 GB measured on a Linux machine on 2026-12-04, single files up to 29 MB).
3. The brain documents follow `agy`'s opt-in (`OPT_IN_SOURCE_NAMES`): enabling Antigravity in `mm init` or with `mm enable-source agy` turns them on, `mm disable-source agy` turns them off, and a machine whose config already enables `agy` gets them after upgrading with no new question. A machine with no `brain/` folder publishes nothing for it and reports no error.
4. Deleting a conversation folder or one of its documents on one machine deletes those documents on peers at their next pull, each kept as a 30-day local recovery copy (SPEC O1.1); a test pins the deletion and its recovery copy, and the README says that pruning old Antigravity conversations on one machine removes their documents fleet-wide and how to recover one.
5. Live check on one machine with Antigravity installed: a conversation folder that holds only a synced document, with no matching conversation on that machine, is still present after Antigravity restarts and opens a conversation, so mm never reads an Antigravity cleanup as a deletion and sends it back to the machine that wrote the document. The PR records the Antigravity version and the result; if Antigravity removes such folders, stop and ask the owner before merging.
6. `docs/invariants/events-retro.md` (Antigravity sync scope), `docs/invariants/sync.md` (the walker's new one-level rule) and the invariants module map describe the change.

_touches: src/mind_meld/config.py, src/mind_meld/manifest.py, src/mind_meld/core.py, src/mind_meld/sourceflow.py, tests/test_manifest.py, tests/test_config.py, tests/test_integration.py, README.md, docs/invariants/events-retro.md, docs/invariants/sync.md, docs/invariants/README.md_
_read-first: docs/SPEC.md (Antigravity row), docs/invariants/sync.md, docs/invariants/README.md, src/mind_meld/config.py (`DEFAULT_SOURCES` `agy` entry, `OPT_IN_SOURCE_NAMES`), src/mind_meld/manifest.py (`walk_generic_source`, `_collect_regular_files_scandir`, `_dir_is_policy_skipped`, `matches_include_patterns`; the Codex memory second root `walk_codex_memory_source` / `CODEX_MEMORY_SOURCE_NAME` is a precedent for a second root carried by an existing source), src/mind_meld/core.py (`_configure_codex_memory`, `_compute_recommended_includes_diff`)_
_verify: ./bin/check --affected_

_Source: developer decision, 2026-12-04 (verbatim above), from the manager's probe of a Linux machine on 2026-12-04: `brain/` held 3,398 conversation folders (3.1 GB), nearly all of it under `.system_generated/`. Verified at `c9a9faa`: the `agy` source (`config.DEFAULT_SOURCES`) is `type: "generic"` with `path` `~/.gemini/config`, `include_dirs` `skills`, `rules` and `include_files` `AGENTS.md`, `GEMINI.md`, so the documents need a second root at `~/.gemini/antigravity-cli/brain`. `walk_generic_source` walks each `include_dirs` entry recursively, and its per-source `include_patterns` / `exclude_patterns` filter files without pruning descent (`_dir_is_policy_skipped` prunes only `.git`, built-in excluded folders and marker prefixes), so "files exactly one level below each child folder" needs a walker change. The sync set is small: 1 top-level document across 3,399 conversation folders on this Linux machine on 2026-12-04; the owner's example `spec-draft.md` is on a Mac. The `agy` sync source has no code in `cli.py` or `host_usage.py` (only display names and help text), so the core-and-extensions move-only prerequisite does not apply._

- **Walk one level below each conversation folder.** Define the brain root for `agy` and give the walker a rule that lists regular files directly inside each child folder of the root without descending further, with unit tests for criteria 1 and 2. _src/mind_meld/config.py, src/mind_meld/manifest.py, tests/test_manifest.py, tests/test_config.py, ~140 lines._ (M)
- **Carry the root with `agy`'s enablement and pin deletion.** Enable, disable and upgrade behavior (criterion 3) and an end-to-end push, pull and deletion test with the recovery copy (criterion 4). _src/mind_meld/core.py, src/mind_meld/sourceflow.py, tests/test_integration.py, ~90 lines._ (M)
- **Live check and docs.** Run and record criterion 5; update the README and invariants (criteria 4 and 6). _README.md, docs/invariants/events-retro.md, docs/invariants/sync.md, docs/invariants/README.md, ~30 lines._ (S)

### Execution Map

A Track may start once every Track its `_blocked-by:` names has landed, whatever its Group or document order; a Group's ← set is display and adds no wait, and document order is priority, not a gate.

Group display adjacency (from the packer / GROUP_DEPS — display only, not a launch gate):
```
- Group 174 ← {}
```

Track detail per group:
```
Group 174: Sync Antigravity conversation documents
  +-- Track 174A ........... ~L . 3 tasks
```

**Total: 1 group . 1 track remaining.**

---

## Future

Deferred: docs/roadmap-future.md (8 items)

## Shipped

<a id="track-68a-qualify-codex-memory-portability-and-recall"></a>
History: docs/roadmap-shipped.md
