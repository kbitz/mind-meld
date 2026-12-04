# Shipped

<!-- Frozen shipped history. Append-only. IDs never recycle. Maintained by /roadmap. -->

## Shipped

### Phase 1: v0.x → v1.0 cleanup sweep ✓ Shipped (v0.11.24)

**End-state:** Decomposition + DRY, init flow, test hygiene, release infra, conflict UX, mm-events foundation, retro-fleet skill, post-1.0 polish — all shipped through v0.11.24.
**Groups:** 1, 2, 3, 4, 5, 6, 7, 8, 9, 10

#### Group 1: Decomposition + DRY ✓ Shipped (v0.8.4–v0.8.6)

The proposed `constants.py` extraction preflight was dropped on 2026-04-24 after a `/plan-eng-review` cohesion check: only `FORMAT_VERSION` and `CONFLICT_INFIX` are genuinely cross-module of the four candidates, and even those pair tightly with siblings the original task missed.

- Track 1A — **ID:** wi-dce55e — _shipped (v0.8.4): decompose `_pull_core` + `_apply_incoming_file`. 2 tasks shipped._
- Track 1B — **ID:** wi-416311 — _shipped (v0.8.5): walker + manifest + merge DRY. 3 tasks + 1 contract-change cleanup shipped._
- Track 1C — **ID:** wi-da41e3 — _shipped (v0.8.6): post-1A cli.py follow-ups — diff-call-site DRY, GC blob-shape validation, autopull degraded breadcrumb. 3 tasks shipped._

#### Group 2: Init flow + sync_log generalization + config polish ✓ Shipped (v0.8.7–v0.8.8)

Multi-source assumption lag resolved — `init` no longer hardcodes `~/.claude` and `write_sync_log` is type-keyed instead of name-keyed.

- Track 2A — **ID:** wi-8cae11 — _shipped (v0.8.7): init decomposition + DEFAULT_SOURCES reuse + sync_log generalization. 5 tasks + refinements shipped._
- Track 2B — **ID:** wi-97bf34 — _shipped (v0.8.8): config polish — backfill path preservation + ConfigError prefix rename. 2 tasks shipped._

#### Group 3: Test hygiene + style polish ✓ Shipped (v0.8.10)

Pre-flight style polish (type hints, optional syntax, placeholderless f-strings, keyring except-narrowing) + Track 3A test improvements all landed together. Codex `/review` caught a P0 keyring-propagation gap during review.

- Track 3A — **ID:** wi-e95d68 — _shipped (v0.8.10): CliRunner migration + combined push/pull/conflict E2E + 86 lazy-import hoists. 3 tasks shipped + 3 codex-follow-through pins._

#### Group 4: Release infrastructure ✓ Shipped (v0.8.11)

Single `macos-latest` + Python 3.13 GitHub Actions workflow runs `ruff check`, `ruff format --check`, `pytest tests/`, wheel build + install + `mm --version` smoke, and asserts the real Keychain backend loads.

- Track 4A — **ID:** wi-810731 — _shipped (v0.8.11): GitHub Actions CI + ruff pin + README badge + 113-violation drift sweep. 1 task shipped._

#### Group 5: Conflict UX & first-pull polish ✓ Shipped (v0.8.15–v0.9.4)

Surfaced 2026-04-24 from a fresh-Mac first-pull session. Tracks 5A/5B/5C/5E shipped through v0.9.2 (plus a v0.9.3 hotfix patch); Track 5D shipped as v0.9.4.

- Track 5A — **ID:** wi-11f49f — _shipped (v0.8.15): auto-command silent-mode + scope bugs + Group 5 preflight. 3 tasks + 1 preflight._
- Track 5B — **ID:** wi-3152c8 — _shipped (v0.9.0): pull / resolve / conflicts UX surfaces. 4 tasks + scope expansions. **BREAKING.** 14 new tests._
- Track 5C — **ID:** wi-15417f — _shipped (v0.9.1): exclude_patterns + log + migration UX. 38 tests + 5 IRON RULE pins. Pivoted via /plan-ceo-review from conflict inversion + real-merge backends._
- Track 5D — **ID:** wi-c24854 — _shipped (v0.9.4): Track 5A adversarial-review follow-ups — `_find_conflict_files` dedup, `_register_and_save` order swap with cleanup, push-time self-heal. 15 new tests._
- Track 5E — **ID:** wi-58d663 — _shipped (v0.9.2): conflict default inversion. **BREAKING.** Added `packaging>=21.0`. 11 tests in `TestInversion5E`._
- _v0.9.3 hotfix patch (post-Track-5C): added `config.yaml` to gstack source's default `exclude_patterns`._

#### Group 6: Release infrastructure polish ✓ Shipped (2026-04-27)

Single-track Group bundling release-discipline polish. Independent of the auto-upgrade code path.

- Track 6A — **ID:** wi-d5da97 — _shipped: GitHub Releases backfill — 36 release entries created via `gh release create`, one per existing tag v0.1.0..v0.10.0. 0 source LOC._

#### Group 7: mm-events foundation (event capture) ✓ Shipped (v0.10.1–v0.10.3)

Implements the foundation for the fleet-aware retro per `docs/archive/fleet-retro.md`: per-device JSONL event log written on every push.

- Group 7 preflight — _shipped (v0.10.1): security/concurrency/correctness sweep + mm-events default source. 8 items shipped._
- Track 7A — **ID:** wi-e31b78 — _shipped (v0.10.2): events.py module — canonicalize_remote_url, walk_git_projects budget+concurrency, walk_session_metadata Conductor-ephemeral detection, cursor + write_push_event under flock. 4 tasks shipped._
- Track 7B — **ID:** wi-d1f57a — _shipped (v0.10.3): _push_core wiring + gc retention. 3 tasks shipped._

**Hotfix:** `get_sources` bootstrap fires on every read-only command — _shipped v0.11.2 (2026-04-29). Module-level `_BOOTSTRAP_WARNED_PATHS` short-circuits subsequent calls in same process; pinned by regression test._

#### Group 8: retro-fleet skill (consumer) ✓ Shipped (v0.11.0)

User-facing surface of the fleet-aware retro: a Claude Code skill shipped in the mm wheel and symlinked into `~/.claude/skills/` at `mm init`.

- Track 8A — **ID:** wi-d34834 — _shipped (v0.11.0): SKILL.md + aggregator + symlink installer + CI smoke test. ~1100 LOC; 1107/1107 tests pass; 13 review-applied lock-ins from /plan-eng-review._

**Hotfix** (post-ship; serial):
- _Aggregator `mm-events` custom-path notice [adversarial 2026-04-28]: print `mm: notice:` from aggregator when default events dir is empty but config has non-default `mm-events` path._
- _Aggregator memory: streams + filters per-file rather than slurping entire corpus [adversarial 2026-04-28]._
- _walk_session_metadata budget: pin benchmark + bump budget OR reintroduce mtime fast-path [adversarial 2026-04-28]._
- _Sessions dedup key: include source root path to avoid encoded-name collisions across multiple Claude source roots [adversarial 2026-04-28]._
- _Mid-upgrade peer pre-v0.11.0 breadcrumb persists after upgrade [adversarial 2026-04-28]: window naturally moves past v=1 snapshots within 7-30 days._

#### Group 9: Pull performance + fresh-Mac onboarding ✓ Shipped (v0.11.23)

Surfaced 2026-04-27 from a pull-perf dogfood session on one of the owner's Macs. Scope reduced via /plan-eng-review (2026-05-06) from a 2-task plan paired with 150-line parallel-fetch optimization to a 5-line auto-pin nudge — once storage is pinned, `mm pull` reads resident blobs and is already fast (<5s on 1449-blob workload).

- Track 9A — **ID:** wi-154b8f — _shipped (v0.11.23): auto-pin iCloud storage on `mm init` via `brctl download`. 1 task shipped._

#### Group 10: Token-usage post-ship cleanup ✓ Shipped (v0.11.24)

Four DRY + perf items deferred from /ship pre-landing reviews of the v0.11.14+ token-usage work. All scoped to internal hygiene — no public-API change, no user-visible behavior change.

- Track 10A — **ID:** wi-a36d95 — _shipped (v0.11.24): token-usage DRY + perf polish. Consolidated 4 bucket-merge sites behind `merge_usage_bucket` / `merge_by_model` + `TOKEN_FIELDS` constant + `zero_day_bucket` / `zero_model_bucket` factories. 4 tasks shipped._

#### Group 11: Token-cache + cold-cache correctness fixes ✓ Shipped (v0.12.4–v0.12.5)

The two `necessary` correctness fixes from /full-review 2026-05-10. Loose Group — post-1.0, outside the v0.x → v1.0 sweep above.

- Track 11A — **ID:** wi-526f56 — _shipped (v0.12.5): token-cache invariant ownership consolidation — autouse `_isolate_token_cache` fixture + `gc_cache_entries` routed through `lock_and_get_files`. Cross-model HIGH unknown-top-level-key-stripping regression caught and fixed during /review. 5 new pinning tests._
- Track 11B — **ID:** wi-cb733d — _shipped (v0.12.4): cosmetic-only Skills incomplete breadcrumb admits cold-cache push as a second cause. Original Option B 3-LOC events.py fix rejected during /plan-eng-review — would cause latest-snapshot-wins data erasure on warm-then-cold push ordering._

#### Group 12: inline keep-canonical mtime bump ✓ Shipped (v0.12.7)

Deferred the inline `keep-canonical` mtime bump to end-of-pull-batch so `mm pull --conflict-mode prompt` choosing local propagates across the fleet without mid-walk later-peer skip.

- Track 12A — **ID:** wi-592df1 — _shipped (v0.12.7): `pending_inline_bumps` drained after all peer walks. 13 tests in `TestResolveLocalMtimeBump`._

#### Group 14: Symlink policy on both push and apply paths ✓ Shipped (v0.12.17)

Child symlinks are now local routing rather than sync content: generic walkers omit them, pull preserves live and dangling local links, and source roots may still be symlinked. Prior-manifest filtering prevents this policy change from generating deletion tombstones; generated Codex/OpenCode skill trees are excluded without excluding hand-authored skills.

- Track 14A — **ID:** wi-362fa6 — _shipped (v0.12.17): tombstone-safe child-symlink suppression, pull-time link preservation, generated-skill exclusions, invariant documentation, and regression coverage._

#### Group 13: Hotfix: events-tail malformed-byte resilience ✓ Shipped (v0.12.16)

- Track 13A — **ID:** wi-f57621 — _shipped (v0.12.16): binary-safe session reads, degradation breadcrumb, and regression coverage._

#### Group 15: Post-ship cleanup sweep ✓ Shipped (v0.12.18–v0.12.20)

- Track 15A — **ID:** wi-fdcd57 — _shipped (v0.12.18): remove obsolete token-usage exports and migrate their test coverage._
- Track 15B — **ID:** wi-a15123 — _shipped (v0.12.20): remove frozen state-path constants and the dead upgrade import._
- Track 15C — **ID:** wi-042432 — _shipped (v0.12.19): make retro-aggregator imports explicit and remove the obsolete importer._

#### Group 16: cli.py decomposition ✓ Shipped (v0.12.21)

- Track 16A — **ID:** wi-659eed — _shipped (v0.12.21): remove the unused collector, extract six cohesive modules, tighten isolation and routing gates, and update release documentation._

#### Group 17: Post-extraction and host-reader foundations ✓ Shipped (v0.12.22–v0.12.25)

- Track 17A — **ID:** wi-3d09b7 — _shipped (v0.12.24): descriptor-driven Claude/Codex/OpenCode skill installation with truthful partial results._
- Track 17B — **ID:** wi-b897ec — _shipped (v0.12.25): one private event-capture path shared by push and init while retaining their separate policies, writes, and budgets._
- Track 17C — **ID:** wi-07c3c2 — _shipped (v0.12.24): canonical host-family classification, isolated incremental Codex usage cache, and bounded local reader._
- Track 17D — **ID:** wi-2fe7c0 — _shipped (v0.12.23): retention reapers plan before mutation, including byte/metadata-preserving dry-run coverage._
- Track 17E — **ID:** wi-fef176 — _shipped (v0.12.22): distinct repository-qualified GitHub PR identity in retro aggregation._

#### Group 19: Host snapshot writer and resolver hygiene ✓ Shipped (v0.12.32–v0.12.33)

- Track 19A — **ID:** wi-3ebfcc — _shipped (v0.12.33): additive, all-or-nothing host-usage snapshots from the event tail and init backfill._
- Track 19B — **ID:** wi-994459 — _shipped (v0.12.32): resolver continuation and skip-default cleanup following the rendering seam._

#### Group 20: Host snapshot wire contract ✓ Shipped (unreleased)

- Track 20A — **ID:** wi-cfa3ed — _shipped: documented and pinned the complete, coverage-aware snapshot contract that distinguishes omission from an explicit empty observation._

#### Group 18: Finish the non-Claude host-usage foundation ✓ Shipped (v0.12.26–v0.12.34)

The host reader, model-family card baseline, root budgets, CLI safety work,
and the Grok v1 terminal-usage reader have landed.

- Track 18A — **ID:** wi-11fb3d — _shipped (v0.12.26): post-decomposition CLI safety sweep._
- Track 18B — **ID:** wi-acb715 — _shipped (v0.12.31): centralize conflict diff rendering and choice normalization._
- Track 18C — **ID:** wi-04fa51 — _shipped (v0.12.28): budget root discovery and no-op heartbeat behavior._
- Track 18E — **ID:** wi-c27633 — _shipped (v0.12.29): render model-family rows from existing data._
- Track 18D — **ID:** wi-4f4ade — _shipped (v0.12.34): read Grok Build's v1 terminal usage ledger._

#### Group 21: Opt in and publish Grok usage snapshots ✓ Shipped (v0.12.34)

- Track 21A — **ID:** wi-9bdc93 — _shipped (v0.12.34): gate and publish trusted Grok usage. At 21A, `mm enable-source grok` was usage-only; Track 22B later added its scoped sync source._

#### Group 22: Host snapshot merge ∥ Grok customization source ✓ Shipped (v0.12.35–v0.12.36)

- Track 22A — **ID:** wi-bd4129 — _shipped (v0.12.36): retain each device's latest complete host-usage snapshot as last-known-good inventory. Host-family day maps stay whole, never sliced or summed into fleet window spend. Hidden `mm retro-fleet --dump-host-usage` for forensics._
- Track 22B — **ID:** wi-f562ec — _shipped (v0.12.35): `mm enable-source grok` adds the one scoped `type = "grok"` source and retains the 21A host-usage consent bit. The walker syncs only `skills/`, `commands/`, and `rules/`; sessions, credentials, config, bundled files, and child links remain local._

#### Group 23: MODELS card coverage ✓ Shipped (v0.12.37)

- Track 23A — **ID:** wi-66856c — _shipped (v0.12.37): the `AGENT LOGS` block reports per-model-family activity rhythm and never magnitude, `MODELS` states its own provenance in the header, and an absent block always names its cause._

_Track 23B ("Install retro-fleet into Grok skills") was dissolved on 2026-08-20
after failing its `/autoplan` premise gate 6/6 across two models: the installer's
mkdir would have manufactured the Grok consent signal, the 4-file scope estimate
ran against an 11-file empirical baseline, and its `blocked-by` edge on 22A was
fabricated. Its intent survives as Track 27A; the prerequisites it was missing are
Groups 24 through 26. Review:
`~/.gstack/projects/kbitz-mind-meld/kbitz-track-23b-autoplan-phase1-ceo-20260820.md`.
Lineage ends there: Track 27A was itself killed on 2026-08-25 — see the Group 27
tombstone below. 23B's premise gate was right for a reason neither run saw at the
time, which is that Grok never needed a link at all._

#### Group 24: Durable skill store ∥ Deterministic retro trends ✓ Shipped (v0.12.38–v0.12.39)

- Track 24A — **ID:** wi-b13781 — _shipped (v0.12.38): published the mm-owned `retro-fleet` skill store at `~/.local/share/mind-meld/agent-skills/`, migrated live links safely, and made a wedged link diagnosable in one `mm diag` step without touching an ephemeral checkout._
- Track 24B — **ID:** wi-b2b4f8 — _shipped (v0.12.39): replaced the machine-local snapshot trends with a prior equal-period comparison computed from the synced event corpus in one in-memory pass. `--no-save` became a hidden compatible no-op, safe snapshot leftovers are reaped, and coverage is derived from the earliest event-file date rather than the retention constant._

#### Group 25: Registry hygiene ∥ SKILL.md preflight ∥ Install consent ✓ Shipped (v0.12.40–v0.12.42)

Never marked at the time. The Group's own regeneration ran *inside* the v0.12.41
PR, ahead of that PR's feature commit, so 25B shipped unmarked and 25C shipped
unmarked behind it. Both were reconciled from git on 2026-08-25, three releases
late. Track 28B exists to gate that recurrence.

- Track 25A — **ID:** wi-e4cd7d — _shipped (v0.12.40): derived the skill links from an agent registry; `AGENT_ROWS` became canonical and policy-ready, replacing seven ad-hoc per-agent enumerations at this site. 2 tasks shipped._
- Track 25B — **ID:** wi-9c7066 — _shipped (v0.12.41): an unskippable Step 0 preflight for `retro-fleet` (one terminal rule, a standalone `command -v mm` gate that also catches a resolvable-but-broken binary, upgrade-notice relay) plus the README troubleshooting rewrite. No version comparison, deliberately. 2 tasks shipped._
- Track 25C — **ID:** wi-20dd08 — _shipped (v0.12.42): gated the writes the way the reads were already gated. `[skills] maintain_links` and the optional exhaustive `[skills] agents` allowlist, `consented_agent_keys` as the one derivation, `AgentRow.consent_source`, the installer `declined` status, `mm install-skills --agent KEY`, and a one-time transition notice. Fixed unconsented writes into `~/.codex/skills/` and `~/.config/opencode/skills/`. 2 tasks shipped._

#### Group 26: Grok skill discovery, resolved without a registry row ✓ Shipped (v0.12.43)

Unplanned — this was on no card before it shipped. Minted here at the first free
integer after shipped history so that the kill of Track 27A has a visible cause
rather than looking like scope that quietly evaporated.

- Track 26A — **ID:** wi-a2f9a3 — _shipped (v0.12.43): `mm diag --json` gained the `host_skill_discovery` sibling key — a 2s `grok inspect --json` probe (argv, no shell, capped stdout) with five explicit failure states, `mm diag` only. Also made `may_create` keyword-required on the writers so a forgotten kwarg is a `TypeError`, and removed two zero-caller installer helpers. Established the registry exit criterion: **mm maintains a skill link only for hosts that do not discover `~/.claude/skills`** — verified 2026-08-24 against Grok 1.0.5, which discovers that directory at the same documented priority tier as `~/.grok/skills` via its default-on Claude compatibility layer._

#### Group 27 — tombstoned, never shipped

"Grok row" / Track 27A, killed 2026-08-25. Group 26 above shipped the opposite
conclusion and a written exit criterion that refuses the row, so the Track was
killed rather than discharged: the row was never added and now never will be.
Phase 2's end-state clause it served is met by other means and was restated
rather than dropped. The number is retired so that anyone re-anchoring on
"Group 27: Grok row" does not land on Group 28's uninstall work.

#### Group 28: Symmetric uninstall ✓ Shipped (v0.12.44)

- Track 28A — **ID:** wi-040c10 — _shipped (v0.12.44): deleting a `retro-fleet` skill link now sticks. `mm push` stops treating an absent target as damage when a success marker proves mm installed there, so `rm ~/.codex/skills/retro-fleet` is the whole procedure and no config edit is involved. Damage — `dangling-ours`, `dangling-ours-legacy`, `foreign` — still repairs exactly as before; only an ABSENT link counts as intent. `mm install-skills` (`explicit=True`) is the undo. `mm diag` splits `removed-by-user` from `absent`, closing the read-back gap. Shell completion enabled (`add_completion=True`). The one-time 0.12.42 policy-transition machinery was deleted in the same PR — 7 symbols (the TODO named 6; `_join_display_names` was found during the Track), 5 stale `__all__` entries, 3 `cli.py` call sites, 5 test sites — while its README troubleshooting entry was deliberately KEPT._

  **The promised `mm uninstall-skills` command was refused, not deferred.** `/autoplan` established that a revoke command, a `[skills] revoked` denylist, and a third policy axis were all downstream of one defect: the installer resurrected a link the user deleted. No normal CLI tool needs a denylist to make removal stick — it needs an installer that does not resurrect. `README.md`'s forward reference was retired. The `CHANGELOG.md` and `docs/PROGRESS.md` mentions sit inside the shipped 0.12.42 rows and were left verbatim — release history is append-only, so the v0.12.44 rows supersede the promise rather than rewriting the release that made it. Full design record, including the four rejected command shapes and the two outside voices that rejected all of them: `~/.gstack/projects/kbitz-mind-meld/kbitz-installer-uninstall-autoplan-plan-20260825-090506.md`.

- Track 28B — **ID:** wi-3699a2 — killed 2026-08-25, never shipped. Roadmap-staleness gate (a release drift budget parsing `✓ Shipped (vX.Y.Z)` markers against `CHANGELOG.md` releases, failing when drift exceeds N). Sixth occurrence of the underlying problem, and killed anyway on the user's call: with Group 28 closed and the Current Plan empty, there is no in-flight work left to drift, so the condition that generated six occurrences is removed rather than guarded. The concrete design is recorded here so a seventh occurrence — once new Groups are in flight — can pick it up instead of re-deriving it.

Phase 2 (Durable agent skill links) completes here: Groups 24, 25, 26, 28.
Group 27 stays tombstoned.

#### Group 29: Repository discovery ✓ Shipped (v0.12.45)

Phase 3 (Retro fidelity) opens here. The Phase exists because the shipped card was
not merely incomplete, it was confidently wrong: measured 2026-08-25 for a 7-day
window, `mm retro-fleet 7d` reported 4 commits / 1 repo / 1 PR reference against a
ground truth on one device of 41 commits / 4 repos / 26 PR references, with
mind-meld's own ten in-window commits absent from its own retro.

- Track 29A — **ID:** wi-85bd4e — _shipped (v0.12.45): git-root discovery finds the repositories that are actually on the machine. `_is_git_toplevel`'s per-candidate `git rev-parse` subprocess (7.84 ms live, 7.11 ms for a path that no longer exists, against 0.0061 ms for a `.git` stat — a 1300x ratio) was replaced by a `.git` + `HEAD` / `gitdir:` sniff, keeping the `.git`-file case that Conductor worktrees need. A `~/conductor/workspaces/*/*` prober was added as a third source, because `_probe_claude` structurally cannot see a workspace with no `~/.claude/projects` entry — four such workspaces had in-window commits. The dead `_probe_gstack` prober was deleted. `ROOT_DISCOVERY_BUDGET_*` was re-tuned from the post-fix measurement and recorded in the invariant doc. Codex `turn_context.cwd` and Grok's URL-encoded session dir names were refused: they would yield more roots but put an encoded cwd on the wire._

#### Group 30: Cursor integrity ✓ Shipped (v0.12.46)

- Track 30A — **ID:** wi-aef465 — _shipped (v0.12.46): a push whose discovery was incomplete can no longer silently orphan that interval's commits. Of six `git-snapshot` rows in the measured window, three captured zero projects. Incomplete discovery now HOLDS the git cursor, but the mm-push row is still written so diagnosis and author attribution survive. Walk failures never hold the cursor — git-walk cost grows with cursor age (48.6 ms at 1 day, 251.3 ms at 30 days against a 250 ms autopush budget), so holding on a walk abort would wedge unattended autopush. `git_capture` was added to the mm-push row (`since`, `discovery`, `walk_budget_aborts`, `walk_errors`; absence is the version discriminator, fail-open). `mm recapture [WINDOW]` shipped as the dedicated recovery command — deliberately NOT `mm push --recapture`, which would have re-opened the v0.12.2 phantom-change gate. The degradation reaches the autopush `degraded` breadcrumb, satisfying the AGENTS.md rule that a new tail degradation must be appended to the list, not merely printed._

#### Group 31: Grok reader tolerance ✓ Shipped (v0.12.47)

- Track 31A — **ID:** wi-6f8b5e — _shipped (v0.12.47): enabling the Grok source stopped advertising a feature guaranteed to publish nothing. Two unmodeled-but-benign wire variants were fatal to the whole scan: one session dir without `updates.jsonl` (`_is_regular_non_symlink` converted `FileNotFoundError` into `io_error`, and 1 of 79 dirs zeroed everything), and four usage-less cancelled `turn_completed` records out of 193 (2% of records destroying 100% of reporting). The absent-file tolerance was narrowed to `FileNotFoundError` / `NotADirectoryError` and shared with the Codex walker, closing an `iterdir()`-then-`lstat()` TOCTOU there too. The usage-less carve-out had to be inserted BEFORE the exact key-set check — placed at the usage site it would have been dead code, which both outside voices caught independently. Reader-scoped failure isolation shipped alongside: a Grok format change drops Grok, declared in additive `degraded_sources`, and Codex still publishes. `mm diag` gained a `host_usage` block and a Grok wire-contract census landed at `tests/fixtures/host_sessions/grok/CONTRACT.md`._

  **Caveat carried forward:** `degraded_sources` reaches the wire and the autopush breadcrumb, but the retro card never reads it — zero references in `aggregator.py`. Found during Track 32A `/review` on 2026-08-28 and placed as Track 34A.

#### Group 32: Codex per-turn reader ✓ Shipped (v0.12.48)

- Track 32A — **ID:** wi-e4e6a3 — _shipped (v0.12.48): Codex usage is now counted per turn and no longer counted twice. The card that reached this Group proposed summing `info.last_token_usage` and blamed the non-reconciling files on resumed sessions; `/autoplan` measured that central premise FALSE against the live 746-rollout corpus. Actual cause: duplicate `token_count` records (183 files, 414 records) where the total stays flat and `last` repeats — only 4 files are resumes, and the card proposed the estimator that causes the larger error. The bigger omission the card never named: **a rollout file is not a session.** 195 `turn_id` values span 244 of 746 files sharing 85% of their ledger before diverging, so per-file summing double-counted over half the reported total; fixing the estimator alone would have made a ~2x-wrong number precise. Shipped: a per-turn estimator differencing `total_token_usage` between consecutive readings (reconciles exactly on 480 of 480 non-forked rollouts across all four counters), cross-file turn dedup keyed by `(lineage, previous, current)` over connected components of `turn_id`, an interned cache shape with a key-absence migration gate (NOT a `CACHE_VERSION` bump — that constant is shared with the Grok and OpenCode namespaces), and the 8 documentation locations that asserted the cumulative premise, one already false for Grok as of v0.12.47._

#### Group 33: Per-model host wire ✓ Shipped (v0.12.49)

- Track 33A — **ID:** wi-374297 — _shipped (v0.12.49): the host-usage snapshot carries per-model per-day buckets, derived from the existing v0.12.48 cache with no re-walk. The load-bearing constraint was that the map ship as an ADDITIVE SIBLING key rather than by widening `hosts`: `aggregator._copy_usage_bucket` validates a day bucket with an exact key-set match and a rejected bucket fails the WHOLE row, so an extra key would have made every older peer drop the row and keep a stale one, fleet-wide. Bumping `EVENTS_SCHEMA_VERSION` does not rescue that — the acceptor compares against the current constant and would then reject the rows it had retained. The card also revised the Track 23A renderer contract explicitly, stating which prohibitions the new premise retires and which one SURVIVES (the cross-machine disjointness argument is independent of the counter shape)._

#### Group 34: Coverage reporting ✓ Shipped (v0.12.50)

- Track 34A — **ID:** wi-7bd10b — _shipped (v0.12.50): the retro card reports coverage the wire had been carrying unread. Three signals were connected: `degraded_sources` (on the wire since v0.12.47 with zero readers), `git_capture` (shipped in Track 30A, unread by the aggregator — which discharged the separately-filed E6), and `usageIsIncomplete` (thrown away at Grok cache normalization). A new coverage state landed between `complete=True` and `complete=False` on `HostUsageResult`: 3 of 200 Grok turns carry `usageIsIncomplete: true` and drop `costUsdTicks`, one of them the largest turn in the corpus, and the reader had been validating counter presence inside `usage` without ever inspecting the key set — accepting those as complete accounting. The first `mm push` after upgrading re-walks already-cached Grok `updates.jsonl` files once via key-absence of `partial_days`. Coverage notes name a machine the reader may have to walk over to; the remedy is `mm diag` on that machine, never a bare `mm push`._

  **Caveat resolved:** Group 31's carried-forward caveat (`degraded_sources` reaching the wire but never the card) closes here.

#### Group 35: Host pricing ✓ Shipped (v0.12.52)

- Track 35A — **ID:** wi-6a62ed — _shipped (v0.12.52): Codex tokens are counted without double-counting the cache, and the retro prices them as an API list-rate equivalent per machine. Host readers had been mixing two counter schemas — Codex and Grok CLI report inclusive `input` (cache-read already inside it), OpenCode and Claude are disjoint — which priced naively was a 7.40x overstatement, and had made `## Agent activity` ~1.97x high since v0.12.36. Inclusive extractors now emit disjoint buckets and mark them with an additive `counter_semantics: "disjoint-v1"` sibling; key-absence means legacy, and only the exact known value is priceable, so a legacy peer renders `—` rather than a confident wrong number. `PRICING_FAMILY_BY_MODEL` + `VENDOR_FAMILY_TIERS` add literal four-field OpenAI cards for the four observed `gpt-*` families with `resolve_prices` gaining exactly one branch, deliberately NOT derived from `_tier` (whose cache multiples are an Anthropic billing property). `PRICING_LAST_UPDATED` split per vendor with the authoritative URL recorded beside each table._

  **xAI rates were HELD by gate decision, not omitted** — Grok had never completed a scan on this fleet. Of the two blockers named at the time, one (the OpenCode `$.id` defect) was **dissolved rather than fixed**: Group 36 removed OpenCode entirely on 2026-09-01. The remaining blocker is the `_validated_grok_entry` `offset == size` wedge, owned by Track 46A (the cache-encoding card — numbered 37A at `727f9cd`, 40A after the 2026-09-01 regen; this entry's original "Track 38A" was wrong at birth, colliding with the then-forensics card).

#### Group 36: Three hosts ✓ Shipped (v0.12.53 + #156)

- Track 36A — **ID:** wi-9844cf — _shipped (v0.12.53): the OpenCode usage reader is deleted rather than repaired. The reader had never returned a row against a live census (0 of 42 assistant rows — `$.id` projected via `json_extract` while OpenCode keeps `id` as a table column) and was the only reader built against a synthetic fixture. `ACTIVE_HOST_READERS` split from the wire tuple; the generic multi-reader isolation/merge/expiry contracts were ported onto a synthetic third reader so Codex and Grok keep their protection; the OpenCode fixture tree and its CONTRACT.md went with it. Net -475 lines._
- Track 36B — **ID:** wi-1b4e04 — _shipped (#156 `999d54b`, deliberately not release-bearing, riding the v0.12.53 train — it landed 18 minutes before that release's commit): a legacy peer keeps publishing accepted host rows after OpenCode is gone — but NOT by the card's mechanism. The card pinned `"opencode"` inside `HOST_USAGE_TOKEN_SOURCES` forever; what shipped instead makes the acceptor tolerate ANY unknown source name: `_token_sources_subsequence` retains names outside the live universe when they pass an explicit identifier bound (`_TOKEN_SOURCE_ID_RE` — needed once the closed vocabulary stopped bounding strings for free), while duplicates and known-name-out-of-order stay fatal, and `_accept_optional_source_list` applies the same rule to `degraded_sources` and `partial_sources`. That generalization also pre-discharged the tolerance-widening instruction Track 50A used to carry. The wire tuple is now honestly `("codex", "grok")`. Prose swept across README, SPEC, AGENTS.md, host-parity, grok-build-usage-reader and the retro SKILL.md; the surviving OpenCode mentions are deliberate (legacy-peer explanations and README's link-check loop, annotated in place as an explicit exception)._

#### Group 37: Verification contract ✓ Shipped (v0.12.54)

- Track 37A — **ID:** wi-5dd388 — _shipped (v0.12.54): mind-meld has one portable verification command. `./bin/check` (POSIX launcher + 586-line stdlib driver `bin/_check.py`) selects a supported interpreter (prefer 3.13, notice otherwise, never `xcode-select`), bootstraps only virtualenvs it owns (owned-venv marker + fcntl lock + content-hash dependency freshness, `MM_PYTHON` / `MM_VENV` / `VIRTUAL_ENV` handling), runs Ruff before pytest, and uses pytest-xdist when available with serial/debug escape hatches. CI runs the same command via `--no-bootstrap`; macOS Keychain validation and the isolated wheel smoke stay CI-only. `release.yml` advances `latest` only when the version tag resolves to the pushed commit, closing the untagged-`pyproject.toml`-edit hole. Width-coupled Rich test assertions fixed rather than pinning `COLUMNS`. Optional Conductor setup hook pre-warms the lint env in the background and exits 0 on failure. User decision 2026-09-02: one Track / one PR, superseding the six-Track split; review residue in `docs/designs/track-37A.md`. Shipped at 1,716 insertions against the card's ~800 — the M estimate had been carried through two reshapes while the requirement list grew to 14 items, and the PROGRESS row convention held (row in the PR, CI-enforced)._

#### Group 44: Source retirement ✓ Shipped (v0.12.55 + v0.13.0)

- Track 44A — **ID:** wi-2616c7 — _(carded as Track 37B until the 2026-09-02 split from Group 37) shipped as two PRs after review (2026-09-01) rejected the carded `load_config` injection on three proofs and reused `mm migrate-config` instead — the "retired third source state" and the injected-`disabled_sources` machinery were never built. **v0.12.55 (#157)** retires the sync source: the `opencode` entry left `DEFAULT_SOURCES` and init's auto-detect; the next interactive push/pull/recapture offers `mm migrate-config`, which removes a leftover `[[sync.sources]]` opencode block and records the name in `disabled_sources` in one patch so the following push mints NO deletion tombstones (the `_filter_disabled_sources` P0 footgun honoured); auto-commands never mutate config; `mm enable-source opencode` refuses through the ordinary unknown-name path; `mm status` dropped the un-actionable "run mm enable-source" breadcrumb. A user who wants to keep syncing the directory renames the source (`name = "opencode-local"`), documented in README. **v0.13.0 (#158)** drops the `opencode` row from `skill_link.AGENT_ROWS` (the card's "BREAKING marker + `### Migration` CHANGELOG section" landed differently: the breaking signal is the MINOR bump itself, and the interactive `mm migrate-config` prompt stands in for a Migration section — a deliberate deviation, like the never-built third state): mm removes the `~/.config/opencode/skills/retro-fleet` link **it** created (a `readlink` equal to the mm-owned store) and leaves user-made files, dirs, and foreign links alone — the Track 28A deletion-guard distinction held; `_real_guard_paths` still refuses test writes to the retired path; a `[skills] agents` naming only retired agents emits a notice instead of silently declining; interactive `mm push` runs the reaper even when the 24h drift gate is shut (autopush does not). The two derived `next()` marker constants that would have raised `StopIteration` at import were dissolved with the row, as the card required._

#### Group 45: Conflict sidecar clock and era safety ✓ Shipped (v0.14.0)

- Track 45A — **ID:** wi-970137 — _shipped at f2624fb (v0.14.0, #161), re-scoped from the 2026-09-03 forensics card: sidecar birth and era come from the filename, while st_mtime remains the peer clock. The suffix carries v1 after the UTC timestamp; migration uses the final infix and does not reinterpret peer age as era. GC preserves live, missing-canonical and v0 copies; only a redundant converged copy is reapable. Bare --dry-run previews conflicts, deletion lists paths, status reports unresolved conflicts, README states the post-inversion direction, and pull rejects conflict-shaped names from peers._

  **Scope reconciliation (2026-09-05):** this records the fix that actually shipped, not proof of which process removed all 25 historical copies. The original immediate post-write exists() warning did not ship and is retired: it cannot detect a later deletion or prevent either newly reproduced failure. Full-review found two still-open replacement defects — cross-canonical prefix matching and deleting old copies before a failed write — now Track 48A (2026-09-05 numbering). The old card's assertion that the prefix glob could not touch another canonical was false. No claim that all sidecar-loss mechanisms are fixed.

#### Group 46: Grok ingestion recovery ✓ Shipped (v0.14.1)

- Track 46A — **ID:** wi-db609c — _shipped at 8be81ce (v0.14.1), re-scoped from the 2026-09-03 cache-encoding card: the reader recognizes the observed harmless elapsed_ms key and preserves its latest failure reason for cache-only status/diag, so a successful historical scan no longer hides a current permanent Grok read failure. Successful recovery clears the reason; a transient failure does not erase an earlier permanent one._

  **Scope reconciliation (2026-09-05):** neither per-state increment encoding nor an entry cap shipped. The 2026-09-04 live probe measured 4.11 MB / 23.3 ms, below the original 25 MB / 100 ms trigger, and found no live entry rejected by the alleged offset-equals-size wedge. Cache encoding, intra-file resume, states caps and reader-wide quarantine remain explicit Future work with their own triggers. Grok pricing remains open; the actual ingestion repair removes the false cache-rewrite prerequisite.

#### Group 47: Sync surface ✓ Shipped (v0.14.0)

- Track 47A — **ID:** wi-720421 — _both tasks shipped at f2624fb (v0.14.0, #161): .extend-root-aware traversal skips generated directories using normalized path prefixes, preserves configured include roots, and suppresses deletion tombstones for skipped paths. The gstack source excludes projects/*/pair-review/session.yaml while keeping cross-machine prose artifacts in scope. Pull strips .extend-root and conflict-shaped paths independently of configured excludes. Marker-skip and tombstone behavior are pinned in manifest and integration tests._

#### Group 48: Hotfix: Preserve conflict copies ✓ Shipped (v0.14.2)

- Track 48A — **ID:** wi-b7bff8 — _shipped at 09d98ab (v0.14.2): conflict reuse, replacement and explicit-file discovery match the exact original filename (repeated conflict markers, literal glob characters, differing extensions), so a conflict for one file can no longer hide or delete another file's copy or route its bytes to the wrong resolver target. Failed replacement writes leave the local file and the previous peer copy intact; older same-peer copies are removed only after the new copy is saved and their contents were read. Replacement names are checked against files, directories and dangling links across each of five random fallback attempts. Sidecars whose names reconstruct to an empty filename or a `.`/`..` component are ownerless and preserved by listing, resolver and GC; an unreadable candidate no longer aborts discovery. `_canonical_for_conflict` moved into `manifest.py` as the card required, and the module-boundary test gained the pin. Shipped at 1,481 insertions against the card's ~140 LOC, widening onto SPEC, README, AGENTS.md, `tests/test_module_boundaries.py` and `tests/test_silent_failure_contract.py`._

#### Group 49: Snapshot integrity ✓ Shipped (v0.14.3)

- Track 49A — **ID:** wi-9f7490 — _shipped at 0c1a969 (v0.14.3, #165): pushes publish complete snapshots or refuse. Publishing scans enumerate selected sources strictly; a permission, I/O, vanished-entry, descriptor-identity or marker-discovery failure refuses the whole push and keeps the previous encrypted manifest, recovery sidecar and last_seen. A still-present file omitted only for `max_file_size` or an inode alias refuses instead of minting a tombstone. `_upload_changed_blobs` verifies digest, size and mtime against the scanned revision before encrypting; missing input raises instead of counting as a skip. Pull hashes decrypted plaintext after the path/symlink guards and before apply, failing the one file and continuing. Interactive push reports `SnapshotError` with source, cause, "Previous snapshot kept" and a next action (exit 1); autopush keeps exit 0 with a typed stderr line and a failed breadcrumb. Removing a source from selection no longer invents removal tombstones. `mm push --dry-run` is a strict scan and deletion-proof preview only. Shipped at 3,168 insertions against the card's ~200 LOC: `config.py` (a shared `resolve_sources` helper), `errors.py` (`SnapshotError`, `snapshot_refusal`) and six test modules outside the declared footprint (test_config.py, test_safe_str.py, test_silent_failure_contract.py, test_skill_link.py, test_source_toggle.py, test_track_30a.py; corrected 2026-09-06 /ship review — `git show --stat 0c1a969` lists 9 changed test modules against 3 declared, not 7 undeclared)._

#### Group 50: Terminal-safe recovery warnings ✓ Shipped (v0.14.4)

- Track 50A — **ID:** wi-981454 — _shipped at cc22b6c (v0.14.4, #166): both rejection warnings in `LocalBackend.find_conflict_copies` (validator false, validator raised) sanitize the full candidate path and the `ClassName: message` text before stderr, and `mm gc`'s malformed-blob-key and verbose-orphan warnings escape nonprintables first and Rich markup second; the original `Path` and key still drive validation, recovery and deletion. Added `safety.safe_terminal_str`, the single-line plain-stderr helper (strip, then `ascii()`-escape every non-printable). Warnings carry the `mm: warning:` prefix, say the file was left in place, and stop pointing at `mm gc --conflicts`, which never reaped rejected siblings. Widened onto `cli.py` and `safety.py` beyond the declared `storage/local.py`. Left behind as a recorded follow-up (the "Terminal-control postcondition" Track, 52A in the 2026-09-06 plan): one strip pass is not a no-control guarantee for the Rich and multiline sinks._

#### Group 51: Deterministic JSONL merge ✓ Shipped (v0.14.5)

- Track 51A — **ID:** wi-53cac4 — _shipped at 38222ac (v0.14.5, #167): `merge_jsonl` sorts only records whose decoded JSON is an object with a string `ts` (the empty string included), by `(ts, original line)`; numbers, bools, null, arrays, non-object JSON, missing keys, malformed text, decoder `ValueError` and `RecursionError` all keep the original normalized line in a whole-line lexical fallback after the string bucket, and lines are never reserialized. An identical retry takes the merge no-op path (bytes and mtime untouched, no second `merged` row). Numeric-only `ts` files now sort as text, and an old client still crashes on mixed types, so a mixed-version fleet can rewrite such a file on each pull until every Mac is upgraded; README's troubleshooting section walks through `mm --version` / `pipx upgrade mind-meld`. README, SPEC and conflicts.md state the ordering contract; `MEMORY.md` is documented as a plain lexical line-union. Shipped close to the card: merge.py, two test modules, and docs._

#### Group 52: Terminal-control postcondition ✓ Shipped (v0.14.6)

- Track 52A — **ID:** wi-4238ec — _shipped at bb39230 (v0.14.6, #169): `strip_terminal_escapes`, `safe_str` and `safe_text` strip the known CSI / OSC / DCS / C1 grammars and then delete every leftover ESC (`U+001B`) and C1 (`U+0080`–`U+009F`) code point, so a nested sequence cannot reassemble into a fresh introducer; line feeds and tabs still pass for diff bodies, and the guarantee is ESC/C1, not all-control. Grammar removal lives in a private `_strip_terminal_grammar` shared by both policies; `safe_terminal_str` keeps its visible notation so a diagnostic never silently loses a byte. The three named plain-stderr sites (retention.py's token-cache GC notice, token_usage.py's oversize-line and unknown-model notices) moved to `safe_terminal_str`; the RIS (`ESC c`) comment that claimed single-byte coverage was corrected. init-devices.md and the module map state the postcondition. Shipped at 624 insertions against the card's ~80 LOC, widening onto AGENTS.md and `tests/test_conflictdiff.py`. Left as recorded follow-ups: the other nine plain-stderr `safe_str` sites and any broader C0 policy (roadmap-future.md)._

#### Group 53: Pull isolation ✓ Shipped (v0.14.7)

- Track 53A — **ID:** wi-e2c9e5 — _shipped at fe21a57 (v0.14.7, #170): `_download_and_apply` catches exactly `(OSError, MindMeldError)` per file; `Abort`, `SystemExit`, `KeyboardInterrupt` and programming errors still propagate. A new `_ApplyReporter` records each file's outcome at the moment of successful atomic write, before any fallible follow-up, so a crash in stale-copy cleanup, a notice or the mtime restore can no longer erase a completed publication from history or the sync log. Mkdir failures name the blocking collider and its peer and register every created ancestor for fsync; an `OSError` from the final `os.close` inside directory fsync no longer replaces the original exception; the `--conflict-mode fail` preflight and the mtime gate tolerate malformed peer mtimes; `load_manifest` rejects a non-string `sha256` and coerces a non-string `mtime` to `None`. Interactive `mm pull` exits 0 for contained per-file failures, matching autopull, and both print `Pull incomplete: N file(s) failed` plus one `mm: warning:` line per file through the same stderr formatter; the `degraded` breadcrumb covers per-file failures. Shipped at 1,790 insertions against the card's ~150 LOC (cli.py alone +498/-211), widening onto README.md, AGENTS.md, `errors.py`, `manifest.py`, `tests/test_conflict_copy.py` and `tests/test_manifest.py`. Two accepted residual interrupt windows are recorded in sync.md and conflicts.md. The interactive exit-code question was put to the user at the gate and the exit-0 contract kept (roadmap-future.md)._

#### Group 54: Honest Codex diagnostics ✓ Shipped (v0.14.8)

- Track 54A — **ID:** wi-e8a167 — _shipped at 735ed02 (v0.14.8, #171): Codex and Grok share one standing-blocker policy — `unsupported` survives transient failures, a completed read clears it, migrated undated blockers are dated once, and post-lock deadline expiry records the blocker without scanning. Both readers keep `last_reason` and `last_reason_since`; `mm status` reports any standing reason before inventory-based remedies (Codex advice source-gated) and `mm diag` labels cache inventory separately and says `none` for a readable healthy cache. Cache-write errors emit one notice while retaining the scan result; repeated unchanged failures avoid rewriting the cache. `_model_id`, the test-only `_terminal_from_record` / `_Terminal` path and their tests were removed; the production `_TurnState` cumulative union is unchanged and pinned through cold, warm and appended reads. README gained host-usage troubleshooting, diagnostic keys, source-disable consequences and a rollback command. Shipped at 1,077 insertions against the card's ~120 LOC + ~60 deleted, widening onto AGENTS.md, `events_tail.py`, `tests/test_host_usage_snapshot.py`, `tests/test_init_events_backfill.py` and `tests/test_source_toggle.py`. Deferred at the gate by user decision: the automatic no-op-push re-read of a standing blocker (T3-B, roadmap-future.md); the shipped wording says "the next push that uploads a change retries" instead._

#### Group 55: Git capture integrity and cleanup ✓ Shipped (v0.14.9)

- Track 55A — **ID:** wi-92fd8f — _shipped at d85e504 (v0.14.9, #172): all four git subprocesses (history, origin, and both identity reads) run under one scrubbed environment from the new leaf `gitenv.py` — repository-redirection and command-scoped configuration variables can no longer substitute another repository's history, origin or configured identity; global and repository config remain supported; a drift check against `git rev-parse --local-env-vars` and an AST gate protect future call sites; Git's message locale is pinned to C so a localized no-commits message is not classified `git_error`, and an undecodable byte skips an identifier instead of aborting the walk. The identity cache refreshes once after an upgrade when discovery completes; an incomplete attempt keeps the prior emails in a stale cache and retries. `_last_mm_push_ts` and `_run_events_recapture` were deleted and their invariant facts re-pointed to `_iter_mm_push_objs` and `resolve_push_cursor`; `mm recapture --dry-run` names skipped repositories and benign empty repos, and partial recapture distinguishes Git failures from budget aborts. Shipped at 1,020 insertions against the card's ~40 LOC + ~50 deleted, widening onto README.md, `cli.py`, `errors.py`, `identity.py`, the new `gitenv.py` / `tests/test_gitenv.py`, `tests/test_identity.py`, `tests/test_docs_routing.py` and `tests/test_silent_failure_contract.py` — the /autoplan settled plan (2026-09-10) added the gitenv leaf, the AST gate and the identity-cache version rule to the card. Left deferred: a `mm diag` line listing the ignored variables (E6, roadmap-future.md)._

#### Group 56: Dry-run honesty ✓ Shipped (v0.14.10)

- Track 56A — **ID:** wi-e585af — _shipped at dbc926e (v0.14.10, #173): `mm push --dry-run` changes nothing except the local lock file. It no longer writes a config migration, persists a missing crypto fingerprint, records a pull-history row, or creates the mm-events directory; it prints what a real push would still set up, and refuses (exit 1) with a remedy when the mm-events directory is missing but this Mac previously published files from it, instead of silently proving an empty deletion. New seams: `_get_config(read_only=)`, `_init_crypto_session(read_only=, pending=)`, `resolve_sources(bootstrap=False)` with `SourceResolution.would_create`, `crypto.fetch_crypto_init(repair=False)` with `CryptoInitRepairPlan`, and a nudge gate. `mm recapture --dry-run`'s completion message was corrected to "no commits written or uploaded" — its own writes were not fixed. Help text and README document what stays untouched and the exit codes (0 / 1 / 2). Shipped at 915 insertions against the card's ~110 LOC, widening onto `crypto.py`, `tests/test_crypto.py`, SPEC.md, AGENTS.md, four invariant docs (`auto-upgrade.md`, `events-retro.md`, `init-devices.md`, `sync.md`), and one-line mock-signature fallout in `tests/test_pull_helpers.py`, `tests/test_safe_str.py`, `tests/test_skill_link.py` and `tests/test_track_30a.py`; `upgrade.py` and `tests/test_upgrade.py` were declared but untouched (the nudge was gated at the call site). The /autoplan review (2026-09-10) filed four follow-ups: E4, E7, E3b and 56B are Tracks 59A, 60A and 62A in the 2026-09-14 plan._

#### Group 57: Grok pricing ✓ Shipped (v0.14.11)

- Track 57A — **ID:** wi-f83ba3 — _shipped at a7d9bca (v0.14.11, #174), re-scoped by /autoplan (2026-09-11, decision D1 = A): Grok had never reached the wire — the reader repair in v0.14.1 counted tokens locally, but the autopush host budget let Codex's warm read (~186 ms of 250) starve Grok's — so delivery and pricing shipped together. Later readers get a 50 ms grace floor (`HOST_READER_GRACE_MS`); attended captures warm every deadline-dropped warmable reader before retrying each successful warm on its own budget. `grok-4.6-build` prices by exact alias onto the verified grok-4.6 card (xAI and OpenAI provenance 2026-09-10); `grok-build-0.1` stays unpriced; Grok always renders `>=`, with a model-scoped at-most figure only when coverage allows it, and no billed-tick decoding (the 303-turn `costUsdTicks` census fits the rate shape exactly but sits at 0.17x list under xAI's documented unit, so it is recorded on the Future bullet and not used). `gpt-6-astra` is priced. `mm diag` reports `grok ledgers cached: N of M` without fabricating zeros; README documents `mm recapture 1d` as the attended refresh bridge. Shipped at 1,169 insertions against the card's ~100 LOC, widening onto `cli.py`, `events_tail.py`, `host_usage.py`, `lockedjson.py`, SKILL.md, AGENTS.md and seven test modules beyond the two declared. The census ran on Grok 1.0.25 but the contract pin still says 1.0.13 — Track 58A (2026-09-14 plan) moves it._

Phase 3 (Retro fidelity) continues: Group 57 closes here. Group 58 in the 2026-09-14 plan carries the rest — the 2026-09-06 plan's 58A (usage presentation) absorbed the Anthropic rate refresh and the Grok census re-pin on 2026-09-14 by user decision (D1 = A), so one PR closes the Phase.

#### Group 58: Verified rates and usage presentation ✓ Shipped (v0.14.12)

- Track 58A — **ID:** wi-872f70 — _shipped at dfc7a09 (v0.14.12, #176), settled by /autoplan on 2026-09-14 (D1 = B: disclose fast mode, defer the detector): the retro shows input, cache-write, cache-read and output tokens together with per-model dollars; per-machine model subtotals sit in the economics section, scope lines name the source logs, observation dates and coverage, and Claude and host-log figures are never added together. Anthropic cards were re-read and verified on 2026-09-14 — Sonnet 5 at $2/$10, the Sonnet 4.x ids kept at $3/$15, Fable 5.1 and Mythos 5.1 cache reads at $0.25 — family-extrapolated rates are named in Notes, and floors price cache writes at the minimum rate so `>=` is arithmetically a floor. One window-eligibility rule now covers agent activity and economics (a stale snapshot no longer contributes on the first UTC day), a present empty token map is an observed zero, and one machine-label format serves activity, economics and model subtotals. Three card premises were corrected at review: the Grok census was re-run and pinned to 1.0.30, the installed host, not the carded 1.0.25 (zero drift, sanitized fixture and reproduction recipe added); `claude-opus-4-0` is Anthropic's published alias and was kept, with `claude-opus-4` added because the dated id priced 3x low; and the carded `_read_events` deletion landed with the renderer work. Fast-mode turns stay priced at standard rates with the 2x limitation disclosed. Shipped at 1,753 insertions against the card's ~275 LOC across 26 files, widening onto `docs/designs/grok-build-usage-reader.md`, five `tests/fixtures/retro_usage/` goldens, the new `tests/test_retro_usage_presentation.py`, `tests/test_docs_routing.py`, `tests/test_integration.py` and two other test modules. Left deferred: the fast-mode detector and shared-prefix device labels (roadmap-future.md)._

Phase 3 (Retro fidelity) ✓ complete at v0.14.12: Groups 57 and 58.

#### Group 59: mm-events root ownership ✓ Shipped (v0.14.13)

- Track 59A — **ID:** wi-8dee11 — _shipped at e7eb301 (v0.14.13, #177), settled by /autoplan on 2026-09-15 with Track 60A folded into the same PR by user decision: source resolution defaults to read-only, and only the writers create the default mm-events root at 0700 — init, real push and autopush, recapture, and a pull applying mm-events files (skill installation creates the shared root at 0700 too). **The card's second task was reversed at the gate (D2 = A):** a missing default event file means it was deleted, so push publishes the deletion with no loss check and no refusal, and v0.14.10's preview refusal was removed so preview matches the real push, including when only `events/` is gone. The reversal rested on a read-only check that found 0 of 54 published event files missing and all 61 mm-events tombstones explained by gc retention. No automatic restoration runs; README documents restoring before the next push. A missing custom mm-events folder is warned about and skipped for that push with no new tombstones and a degraded autopush breadcrumb; recapture refuses before writing rows and pull skips the source with a warning. Pull checks case collisions on the nearest existing ancestor when the destination root is missing, and a symlinked root's case-sensitivity probe follows the link. Shipped with 60A at 1,793 insertions across 29 files against two cards of ~120 LOC each, widening onto `retention.py`, `skill_link.py`, `storage/local.py`, `aggregator.py`, `tests/conftest.py` and six test modules beyond those declared._

#### Group 60: Inspection without repair ✓ Shipped (v0.14.13)

- Track 60A — **ID:** wi-994142 — _shipped at e7eb301 (v0.14.13, #177), inside Track 59A's PR: `fetch_crypto_init` is a pure fetch, and shared crypto-init repair runs only after the drift check and passphrase verification, for mutating commands only. `mm status`, `mm diag`, `mm diff` and the pull, gc and recapture previews open read-only crypto sessions, report pending repair as counts, and never persist a missing fingerprint. Verified repair deletes only byte-identical conflict copies and durably preserves distinct bytes (same-salt copies with different parameters or keychecks included) as `mm-crypto-init.preserved-*`; symlinked conflict names are treated as unreadable; the canonical rewrite is fsynced before any copy is touched; a winner that changes mid-command aborts before publication or init registration; and a copy is deleted only while the canonical still holds its exact bytes at the last possible moment, so two concurrent repairs cannot erase the only verified copy. `mm status` reads the upgrade cache with no HTTP request and no write, reports unknown cache states and stale check age, and leaves pending upgrade transitions for the next mutating command. Filed as follow-ups and drained 2026-09-17: the `_open_crypto_session` helper extraction (roadmap-future.md); the redundant re-read cleanup was killed._

#### Group 61: Attended host-usage refresh ✓ Shipped (v0.14.14)

- Track 61A — **ID:** wi-eb4b93 — _shipped at 5079b3f (v0.14.14, #178): `mm push --capture-usage` refreshes host usage on an attended push even on a converged Mac. It shares one host-only capture helper (`_capture_host_snapshot`) with the tail and the init backfill, performs one bounded sweep with a single warm/retry, writes no `mm-push` row, and refuses incompatible flags and missing source or consent before the Keychain. Success requires the requested row's file revision in the accepted manifest — append errors, short writes (`flock_append_jsonl(strict=True)`), source exclusions and size limits cannot produce a false success — and post-publication maintenance failures are reported separately. Exit codes: 0 published, 4 capture missing or unpublished, 1 stopped before acceptance, 2 incompatible with `--dry-run`. `mm status` and top-level `diag.host_publication` separate the last recorded capture, per-reader coverage, manifest-backed publication and the unknown latest attempt, using the fleet's own acceptance and ordering (`latest_event_rows`, `local_host_capture_candidate`); fleet retros carry one aggregated staleness note. `mm enable-source` and `mm reconfigure-sources` materialize default sources from an explicitly empty list, and `mm recapture` points cold or blocked host caches at the flag. The /ship review found the per-reader outcome label keyed on whole-sweep state; a first fix keyed on family names was itself wrong (`host_family()` classifies by model-id prefix) and a later adversarial pass replaced it with the reader-identity-scoped `HostUsageCapture.empty`. Shipped at 2,108 insertions across 28 files against a card re-sized at review to ~1,850 diff lines. Follow-ups drained 2026-09-17: the same whole-row emptiness on the status/diag read path, the claimed digest race and three scan costs (the "Reader-scoped publication evidence" Track), and git/session rows still written under the flag plus the exit-4 wording (the "A usage refresh is not a push" Track), both in the 2026-09-17 plan._

#### Group 62: Write-free previews ✓ Shipped (v0.14.15)

- Track 62A — **ID:** wi-e601d9 — _shipped at 66b5293 (v0.14.15, #179), settled by /autoplan with the user overriding the recommended split so the multi-peer predictor shipped in the same PR: pull, gc and recapture previews change nothing except the local lock file, and `migrate-config --dry-run` and `mm diff` take no lock at all. Previews skip config migration, version-transition records, upgrade checks, pre-v0.9.2 conflict-file migration and excluded-path history. Every `_get_config` and `_maybe_prompt_migration` call states `read_only=` explicitly (AST-enforced, no default), and `COMMAND_INTENTS62` classifies all 23 commands and audits each preview and inspection for in-process mutation, worker threads included; status reads seen-sources state without writes and preserves concurrent acknowledgments during seed recovery. The new leaf `pullplan.py` tracks virtual canonical state across successive peers — symlinks, unreadable files, tombstones, exclusions and file/directory collisions — so two peers changing a mergeable file no longer cause a false `--conflict-mode fail` exit 3; merges remain an upper bound and blob or decrypt failures are not previewed. Fail-mode treats FIFOs, sockets and other non-regular files as predicted failures, and `mm diff` applies local exclusions to either comparison target. Shipped at 2,019 insertions across 22 files against the card's ~250 LOC, widening onto `pullplan.py`, `seen_sources.py`, `retention.py`, SPEC.md, AGENTS.md, `init-devices.md` and five test modules beyond those declared; `resolveflow.py` was declared but untouched. Follow-ups drained 2026-09-17 to roadmap-future.md: pull-history rotation, gc and recapture parity tests, and the README walkthrough; SPEC.md's missing `mm recapture` and `mm push --capture-usage` entries ride the "A usage refresh is not a push" Track in the 2026-09-17 plan._

#### Group 63: Codex read headroom ✓ Shipped (v0.14.16)

- Track 63A — **ID:** wi-aaa1b4 — _shipped at 77338bd (v0.14.16, #181), from the 2026-09-17 effective spec (UC1/UC2, TASTE-1 through TASTE-6): the Codex validator and reducer were rewritten behind a frozen v0.14.15 oracle (`tests/_host_usage_oracle.py`; 200 seeded lineages and the live corpus, byte-identical ordered totals), both readers pause cyclic GC and restore the caller's state on every exit, both host caches write compact JSON without a version bump, and `[retro] host_usage_autopush_budget_ms` / `host_usage_interactive_budget_ms` give each Mac a read-budget lever. Attended captures publish the completed warm read itself with no second bounded read; a complete-but-late read records `deadline`, its allotted time and its last complete read while still committing the cache and pruning deleted files. `mm diag` shows each reader's last complete read and age, the effective budget sources and a consent-scoped sweep estimate; `diag --json` gains `host_read_budgets`, `last_complete_ms`, `last_complete_at` and `last_deadline_allotted_ms`. Qualification on device `3a6c7dc9`, Python 3.14.7: three warm 250 ms reads at 168.26 / 166.66 / 166.90 ms before serialization over 1,066 rollouts, against 384 ms and 3 of 3 deadlines at 70abdee. Shipped at 2,465 insertions across 25 files. The implementation commit hand-edited this card against the plan's own acceptance criterion; this entry is the formal re-card (drained 2026-09-21). Follow-ups drained 2026-09-21: the deadline-allotment jitter rides Track 66A; the lineage tier, the compact-cache measurement and the `token_usage_record` tripwire went to roadmap-future.md; the read-budget predictor was killed._

#### Group 64: Usage-only capture ✓ Shipped (v0.14.17)

- Track 64A — **ID:** wi-50ded1 — _shipped at a12096c (v0.14.17, #182), **re-scoped past the card at review:** the card kept `mm push --capture-usage` and corrected its exit-4 wording; what shipped removed the flag without an alias, and every attended `mm push` now captures consented host usage under the lock after final source resolution, converged tree included. Usage-only publication appends one host row, preserves activity counts and the Git cursor, and skips automatic fleet GC; a content-carrying push captures activity once. Exit 0 means content sync succeeded regardless of capture outcome (capture failures warn and continue, with no second reader attempt); exit 4 is recapture-only. Init Git rows carry `origin=init` and renderers exclude them from push counts; JSONL appends separate a torn prior suffix and refuse non-regular targets before chmod. SPEC.md gained `mm recapture` and the attended-capture contract, status and diag name `mm enable-source mm-events` instead of a command that would refuse, and the skill preflight pins the v0.14.17 binary floor. Shipped at 2,825 insertions across 31 files against the card's ~150 LOC. Absorbed the Future bullet "Re-read standing host-usage blockers on an interactive no-op push (T3-B)", discharged 2026-09-21._

#### Group 65: Reader-scoped publication evidence ✓ Shipped (v0.14.18)

- Track 65A — **ID:** wi-0c064c — _shipped at cdffc34 (v0.14.18, #183), settled by /autoplan on 2026-09-21 with a fifth task added at the gate: host snapshots carry per-reader `empty_sources` from each reader's own usage days within the retained snapshot, and verbose push, status and diag share the label `completed, no usage in snapshot`; publication verification uses one fully consumed parser pass, so configuration exclusion, an absent manifest file or accepted bytes missing the row prove `not-published` while unreadable, oversized, changed or post-acceptance-mismatched reads are `unverified` (the `unreadable-row` token is retired for `row-missing`); local host selection bounds an unreadable day file's uncertainty by the winning timestamp and allowed clock skew; and the diagnostic hash cache keys by file identity so a `resolve()` failure cannot drop a file. The added task is a private mode-0600 `last-attended-capture.json` written under the push lock (`attemptlog.py`) and rendered on status and diag as the latest attended attempt, separately from the last recorded capture; it consumed the only reader the Future bullet "Say on the wire whether a host capture was requested" had, so that bullet is discharged. A pre-landing fix opens the next UTC day for the cursor so a clock rollback cannot hide a push row. Shipped at 1,981 insertions across 20 files against the card's ~200 LOC. Its /autoplan filed the publication-evidence standing constraint now recorded at the top of ROADMAP.md._

#### Group 66: The 1.0 compatibility contract ✓ Shipped (v1.0.0)

- Track 66A — **ID:** wi-ff016d — shipped at `2ddaa39` (v1.0.0, #185), re-scoped at implementation: `b` / `both` became ordinary unknown conflict-prompt input, and unsupported newer crypto-init or manifest formats refuse repair, overwrite, misleading inspection and GC. Pull skips a peer manifest in a newer format and GC refuses; push rewrites only this Mac's own manifest and stops if that copy is in a newer format. The card's cache-jitter premise was not reproduced for reader 0: the live probe recorded zero writes in 39 steady failed passes, and the later-reader allowance mechanism is documented but unobserved, so no reader/cache-write change shipped. See `docs/invariants/events-retro.md`, “Track 66A probe.” The old task is killed, not claimed as an implemented optimization.

#### Group 67: Unified agent reporting and Cursor usage ✓ Shipped (v1.1.0–v1.2.0)

Historical ID collision, recorded 2026-09-30: both releases below independently used **Track 67A** in their invariant documentation before this roadmap regeneration. They are separate shipped PRs, qualified here by version/title; this record does not retroactively rename either release or assert they were one session. Use the version or commit alongside 67A when citing them. New work starts at Group 68.

- Track 67A / v1.1.0 — **Unified agent reporting**, shipped at `c76f41d` (#186): a common Agents table and card with fleet-summed tokens, active days, contributing machines, estimated cost and top model; bounded `MM_HEALTH` issue codes carry machine/cause details and remedies, replacing the Notes prose interface. Legacy counters, incomplete coverage, duplicate ledgers, zero-token pricing and missing prices retain explicit limitations. The skill and doc tests consume the code interface.
- Track 67A / v1.2.0 — **Cursor usage from Conductor**, shipped at `c43b777` (#187): explicitly consented reads of Conductor's `cursor-sdk-store/*/runs.ndjson`, a private 90-day accumulated history, independent status/diag remedies, and preservation on partial or failed scans. Bare Cursor CLI usage is outside the measured persistence contract. No Cursor sync source or skill-link row was added; Grok Fast remains deliberately unpriced and auto/composer classification waits for observed use.


## Additional release history

### v1.3.0: pipx self-updates

- 2026-10-01: merged [PR #189](https://github.com/kbitz/mind-meld/pull/189) (commit `3642f6f50baddd6e90f7756378aa41810e2ebc99`). This release had no declared roadmap Track; no retrospective Track ID is assigned. S01–S12 are verified in the attributable preparation/scope receipt; S13 is explicitly user-deferred, required post-release and unpassed. Its remaining foreground, detached and explicit real-upgrade checks are carried by the regenerated Current Plan. Release implementation is delivered; a bootstrap or current installed version is not live self-update qualification.

## Individual Track history
_tombstone: 68_

### Track 68A: Qualify Codex memory portability and recall ✓ Shipped (v1.4.0)
_id: wi-8cf84f_

- 2026-10-02: merged [PR #190](https://github.com/kbitz/mind-meld/pull/190) (commit `a3c5050ee34ad4c077469e036ab25808bbe519fb`); verified land-time Track 68A, original/current Group 68. Introduced by the 2026-09-30 roadmap commit `5b5fe1a`; no intervening ID rename. Approved scope SHA-256: `e63fc9dbbbc013776a7a69d553ef2c71369b4b75ad4ea0ae979288271197f28c`.
- Closure evidence: the [attributable 88-row preparation receipt](https://github.com/kbitz/mind-meld/pull/190#issuecomment-5955570730) records 87 VERIFIED and A39 DEFERRED BY USER (D8). Native VERIFIED rows attest the approved INCONCLUSIVE record, not native qualification. D3 kept production fsutil untouched and filed its docstring follow-up; D7 retained the six reviewed model limitations with owners in the source contract. The merged tests/fixtures are byte-identical to prepared `331d1ae`; the accepted documentation/release delta changes no prototype implementation. These approved limits take precedence over the original card's stronger live-result wording.
- Delivered: the versioned [Codex source contract](designs/codex-memory-contract.md), sanitized exact-build structural fixtures, tests-only reference adapter, F/E/H conformance and eight deliberate mutants, and the integration decision **NO QUALIFIED ROUTE**. Native trials remain **0/48 UNSTARTED/INCONCLUSIVE**. No production transport, native recall, user authority or actual mm receiving route is proven. Q1–Q18 and all known model limits remain promotion gates; live qualification and the D8 cold-reader timing retain their follow-up owners in Future. Group 68 is retired without declaring those follow-ons complete.


## Planning constraint history

### 2026-10-03: Consolidated admission gates and planning rules

The user approved shortening the standing constraints from roadmap commit
2c877a5, moving reusable checks to AGENTS.md and retaining the rationale here.
Current gates live in ROADMAP.md; this record describes earlier incidents and
observations, rather than asserting their defects still exist.

| Earlier rule | Rationale and current disposition |
|---|---|
| Skill-link discovery | Track 26A measured Grok 1.0.5 discovering ~/.claude/skills on 2026-08-24; this killed Track 27A on 2026-08-25. The 2026-10-03 read-only probe of Grok 1.0.46 again resolved retro-fleet from that directory. The old claim that Grok has no sync source was incorrect: config.DEFAULT_SOURCES and manifest.GROK_SYNCED_SUBDIRS support the narrow skills/commands/rules source; config.get_sources conditionally activates the default when those directories exist. They were absent on this Mac at the new probe. Discovery remains an admission gate; local absence is not a ban on customization sync. |
| Verify premises at drain time | The earlier preamble reported seven Tracks built on falsified premises. AGENTS.md now requires verification against current HEAD and distinguishes a delivered approved goal from a disproved work order. |
| Investigate automatic actions before adding inverses | v0.12.44 / Track 28A fixed the installer resurrecting deleted links; mm uninstall-skills, a revoked denylist and a third policy axis were refused because they treated that defect as a feature. The investigation rule survives in AGENTS.md without a blanket prohibition on useful removal controls. |
| Release serialization | Two cleanly merging version claims can still target one tag. The release workflow checks that the tag resolves to HEAD before advancing latest, so the later same-version commit is not published as that release. Keep pyproject.toml outside shared infrastructure and coordinate version allocation, reconciliation and release-bearing merges; implementation can proceed in parallel. |
| Refuse the roadmap-staleness gate | Track 28B was killed on 2026-08-25 when Current Plan was empty. The question was put again that day with seven Groups in flight and the user still refused it. This remains an explicit scope decision, independent of whether active work exists. The original design remains in the Group 28 history. |
| Keep discovery paths off the wire | Track 29A's Conductor workspace scan published canonical remote URLs rather than local paths. The user refused Codex/Grok sessions attribution by decoding cwd/session-directory paths. The privacy gate and metadata-only project-index reconsideration trigger remain; see host-parity's “What we still do not walk.” |
| Name field consumers | Track 34A review found four missing-consumer paths: degraded_sources, git_capture, usageIsIncomplete through cache normalization, and the skill decoder's fallback. The v0.12.51 conflict-log correction also exposed a deletion premise nobody had checked and stale synclog direction text. Require named consumers in AGENTS.md; these are historical findings, not claims that the current readers are absent. |
| Check cache shape | Track 34A's six premises were verified or known-false, yet the card was under-priced 2.5x because _validated_grok_entry normalized turns to key/day/model/usage. AGENTS.md requires tracing normalization and migration before pricing a reader change. |
| Prove source counter semantics | Track 35A avoided a 7.40x pricing error: Codex/Grok CLI input included cached input, while Claude input was disjoint; grok-4.6 could arrive through either reader. The reader-specific schema check now lives in AGENTS.md and the events/retro invariant. |
| Probe demand before repairing | On 2026-09-01 the OpenCode database was 19 days cold and its config three weeks stale, mostly symlinks into version control. The user chose retirement in Groups 36 and 44. OpenCode remains out of scope; the general AGENTS.md rule now requires measured need without equating one cold installation with universal non-use. |
| Qualify readers with real corpora | OpenCode's removed CONTRACT.md admitted a minimal synthetic schema because no live data directory was available; its reader returned zero of 42 real assistant rows. Track 36A deleted it in v0.12.53. A live, version-pinned census remains a host-reader admission gate; synthetic regression cases may supplement that evidence. |
| Require observed publication-status problems | Four releases worked on host-usage publication evidence: v0.14.14, v0.14.16, v0.14.17 and v0.14.18. Track 65A /autoplan decision 16 (2026-09-21) required a wrong or permanently unknown line actually seen by a user; two proposed tasks needed synthetic unreadable-day/resolve-failure setups. The user-observation gate remains in ROADMAP.md. |
| Read local audit configuration | The retired paragraph recorded different caps across Macs: 16 files / weight 6 and 24 files / weight 5 in the September plans. Its claim that defaults fail every current card is obsolete for 69A/69B. AGENTS.md retains the operational rule to inspect current machine-local configuration; historical caps do not define this project's permanent limits. |


## Individual Track history
_tombstone: 69_

### Track 69A: Qualify real mm-driven self-updates ✓ Shipped
_id: wi-f25f22_

- 2026-10-06: merged [PR #194](https://github.com/kbitz/mind-meld/pull/194) (commit `b70f70dcc483cb2efbfaf9c234f4008aab5b641e`); verified land-time Track 69A, original/current Group 69. Introduced by `e9e56db` on 2026-10-03; no intervening ID rename. Documentation-only merge; no separate release version (release version unknown for this receipt).
- Approved scope SHA-256 `c9a0d72e9184a0f0a4fc411ffefe771386901b92b9d78a04f17f5d3fe95b41a3`, user option A on 2026-10-04. The [35-item preparation receipt](https://github.com/kbitz/mind-meld/pull/194#issuecomment-5982237099) verifies the one-document deliverable and the explicitly authorized pending fallback for ineligible live arms. The merged guide retains the three S13 checks, five command rows, eligibility/observer/lock/target recipes, private evidence boundaries, owner/retry and honest pending/inconclusive outcomes; later release observations do not overwrite the dated baseline. The accepted evidence-root correction keeps raw trial data outside mm's gstack source.
- Delivered: [the qualification guide](designs/self-update-qualification.md) and separately filed lock/pin diagnostic follow-ups. **S13 remains REQUIRED / PENDING, 0/3; no real self-update is qualified.** The remaining execution obligation stays in Future, triggered by a naturally-behind eligible install at a newer agreeing release. The 2026-10-06 read-only pipx inventory found local 1.5.1 with the exact own @latest spec; this is eligibility context, not trial evidence. Guide regression checks and helper validation prove neither native execution nor operator timing.

### Track 69B: Clarify atomic-write publication failures ✓ Shipped
_id: wi-364b99_

- 2026-10-04: merged [PR #193](https://github.com/kbitz/mind-meld/pull/193) (commit `95e02d26c140896471eb0f08d7fd9bed4ef43a0f`); verified land-time Track 69B, original/current Group 69. Introduced by `e9e56db` on 2026-10-03; no intervening ID rename. Documentation/test-only merge; no separate release version (release version unknown for this receipt).
- Approved scope SHA-256 `9f2e61c60b46393fce07a03eb590a24748718e744c80d4070f30187de0112b2f`. The [22-item completion receipt](https://github.com/kbitz/mind-meld/pull/193#issuecomment-5980469105), corroborated by merged content, covers helper publication/flush/exception/cleanup guarantees, every durable writer family and its handler/next-reader verdict, exclusions, navigation, retained regressions and separate defect filing. The final documentation audit also aligned SPEC and init-devices with the same boundary; no runtime consumer repair was claimed.
- Delivered: truthful `fsutil.atomic_write_bytes` documentation, the dated symbol inventory and [durable-caller audit](invariants/sync.md#atomic-write-publication-failures), corrected related documentation and strengthened Darwin fallback coverage. Init's published-config cleanup defect and the backfill/quarantine exception mismatches remain separate repair work. Unknown physical durability, cloud behavior and untested caller outcomes remain qualified as unknown. Group 69 is retired without marking those repairs or S13 complete.

## Individual Track history
_tombstone: 70_

### Track 70A: Read Cursor usage from Conductor SQLite ✓ Shipped (v1.7.0)
_id: wi-dfbe4a_

- 2026-10-10: merged [PR #201](https://github.com/kbitz/mind-meld/pull/201) (commit `a8afa88f95c59a172ab2723c9d6d841982f62517`); verified land-time Track 70A, original/current Group 70. Introduced by the 2026-10-06 roadmap commit `6763dd1`; no intervening ID rename. MINOR release: `mm diag --json` gained `unsupported_sqlite_stores` and `last_reason_detail`.
- Closure evidence: the PR's ship-and-land record cites the preparation receipt for `2abcdc1` and a 43-item completion matrix (41 verified, 2 deferred by the user). Item 13D (version, CHANGELOG, PROGRESS) landed in the merge. Item 14B, the two-Mac post-release acceptance (`mm update`, publication, matching producing and receiving deltas, an idempotent second push, two timestamped time-to-first-output values, a live push without a deadline), was deferred by the user to after release and is **not waived**: it is retained in Future as REQUIRED / PENDING with the owner and trigger, following the Track 69A / S13 precedent. The 2026-10-09 /autoplan decisions stay in force: cause detail kept, overdue tracking and the SQLite authorizer cut, store-scoped drift never reader-wide `unsupported`, retire the adapter by default on the next Conductor store-format change unless Cursor runs appear on 3 or more days in the prior 30.
- Delivered: the read-only Conductor SQLite adapter under the open rule, request-ID deduplication against legacy `runs.ndjson` and standalone captures, retained counters, unread-store, drift and closed-cause reporting in status and diag, the updated Cursor CONTRACT.md, and the macOS updater cleanup-race repair found in CI. Group 70 is retired without declaring 14B complete.

### Track 70B: Correct lock and install guidance ✓ Shipped (v1.5.2)
_id: wi-01a34e_

- 2026-10-07: merged [PR #199](https://github.com/kbitz/mind-meld/pull/199) (commit `b9af1eda`); verified land-time Track 70B, original/current Group 70. Introduced by `6763dd1` on 2026-10-06; no intervening ID rename. PATCH release.
- Closure evidence: both card tasks are present at `a8afa88`: `lockfile._contention_message` tells the operator to wait or resolve the holder and never to remove the lockfile, with the `ps -p` line, pinned by the inode-preserving contention test in `tests/test_lockfile.py`; `docs/invariants/auto-upgrade.md` distinguishes an immutable tag pin, a moving ref, a bare repository URL and pipx's own hold flag, and `cli._print_update_current` says which spec mm will not move. The README troubleshooting anchor the DX review asked for was filed separately and is now part of the regenerated remedy Track.
- Delivered: safe contention guidance and accurate pinned-install prose. Group 70 is retired.

## Individual Track history
_tombstone: 71_

### Track 71A: Stop the 1.x GC hazard and correct remedies ✓ Shipped (v1.7.2)
_id: wi-526ab5_

- 2026-10-12: merged [PR #205](https://github.com/kbitz/mind-meld/pull/205) (commit `451511bc6a3a359914a89265c3bde988d18c6ada`); verified land-time Track 71A, original/current Group 71. Introduced by the 2026-10-11 roadmap commit `643e467` (PR #202); no intervening ID rename. PATCH release, per docs/SPEC.md ("the 1.x GC repair and remedy corrections are a patch").
- Closure evidence: approved plan `wretched-toad-track-71a-plan-20261011.md` (SHA-256 `4850f83034b3cfadd3a8a3a386640378835f40f1ac8d5c4c106b61dd30c42520`, HOLD SCOPE, file fence extended from 18 to 25 with the owner's approval); the [preparation receipt](https://github.com/kbitz/mind-meld/pull/205#issuecomment-6116475377) records 35/35 VERIFIED with no deferral of card scope. Every Done-when clause is present at `573fb12`: `_do_gc` reads only this device's manifest and lists only `storage.keys.data_prefix(device_id)`; `test_gc_never_deletes_referenced_blobs` covers a peer's blobs arriving before its manifest on both the `gc` and `push` paths; the root-salt drift error says to let `mm-crypto-init` finish syncing and inspect with `mm diag`; `unsupported` reader remedies say `mm update`; `errors.LOCK_HELD_URL` links the README entry "Another mm operation is running".
- Delivered: own-device GC that is safe under out-of-order delivery and three corrected remedies. The owner's per-Mac rollout check (`which -a mm`, then `<path> gc --help` must say "this device's") stays an operator step in the README Upgrading notes. The PR's review backlog (heal hardening, own-GC in autopush, pull conflict-copy cleanup, crypto-init and corrupt-manifest remedies, own-manifest diag status, coverage gaps G1 and G2) concerns 1.x code and was killed under the 1.x freeze by the 2026-10-15 regeneration.

### Track 71C: Store format: fleet header, envelope 0x03 and codecs ✓ Shipped (v1.7.3)
_id: wi-d0f7a3_

- 2026-10-12: merged [PR #203](https://github.com/kbitz/mind-meld/pull/203) (commit `0e24bac5495d8ec62a802686567e7fee9a00bb4d`); verified land-time Track 71C, original/current Group 71. Introduced by `643e467` on 2026-10-11; no intervening ID rename. PATCH release chosen by the owner; the code is inert, with no caller in `mm`.
- Closure evidence: approved plan `track-71c-autoplan-20261011.md` (SHA-256 `80508613732d7fe090132994b0023dfcbe7cad308a3ed7f4dfd0d976fcee8fb5`, gate reply `all`, HOLD SCOPE); the [preparation receipt](https://github.com/kbitz/mind-meld/pull/203#issuecomment-6113860053) records 42/42 VERIFIED. Approved amendments take precedence over the card: a strict RFC 3339 timestamp profile (D1), 8 MiB as the uncompressed chunk with a 40-byte SHA-256/length wrapper per part (E1/E2), forks limited to conflict copies of `fleet.json` and commits, and a documented same-slot replay limit (C3; `docs/invariants/store.md`).
- Delivered: `fleet.json` format 3 with keycheck, envelope 0x03 under four HKDF subkeys with bound associated data, commit, snapshot and presence codecs, multipart records and the strict layout parser, all in `src/mind_meld/store/` with no CLI import (T17). Its 16-item D3 backlog was dispositioned on 2026-10-15: the three wire decisions moved to Track 80A, the Syncthing marker and `syncthing_id` items to Track 82A, the part-family and torn-publish items to Track 73C, the documentation debt to Track 84A, and the rest were killed.

### Track 71D: Fake Syncthing transport and device harness ✓ Shipped
_id: wi-3a7396_

- 2026-10-12: merged [PR #206](https://github.com/kbitz/mind-meld/pull/206) (commit `cdda3bad4d9d780e838c40691366e547db0749c3`); verified land-time Track 71D, original/current Group 71. Introduced by `643e467` on 2026-10-11; no intervening ID rename. Test-only merge; no separate release version (release version unknown for this receipt).
- Closure evidence: approved plan `autoplan-track-71d-fake-syncthing-harness.md` (SHA-256 `31635135ac58637385fa84616e6d24c418f53e7d69aef57041c059819e0d9c9a`, gate reply `all`, HOLD SCOPE `tests/sim` only); the [preparation receipt](https://github.com/kbitz/mind-meld/pull/206#issuecomment-6127159106) records 60/60 VERIFIED. Every Done-when clause is covered by a named test: seeded random whole-file delivery on a virtual clock, the replace window, deletions, offline peers, saved and current restore policies, a cloned config, conflict copies, independent per-device roots, and the two-device smoke test through the real 1.x CLI seam.
- Delivered: `tests/sim/` transport and harness, reused by Track 72A. The plan's own non-goals stay open and are not claimed: Track 71B's C1 remainder (now Track 74A), native Syncthing conformance (deferred to Future), hardware restore and clone (Track 76A), Linux (Track 73A) and the soak. Group 71 is retired; its unfinished Track 71B continues as Track 74A.

## Individual Track history
_tombstone: 72_

### Track 72A: Replication state machine and invariants ✓ Shipped (v1.8.1)
_id: wi-9ce98b_

- 2026-10-14: merged [PR #208](https://github.com/kbitz/mind-meld/pull/208) (commit `42f4f575e3b2fed5a36ca77e14d4f6d34d571bf2`); verified land-time Track 72A, original/current Group 72. Introduced by `643e467` on 2026-10-11; no intervening ID rename. PATCH release; test-only, no `mm` behavior change.
- Closure evidence: approved plan `72a-plan.md` (SHA-256 `bb387d815b71f600913381672d9906e32e52da576bffb763bbd380869ecc6d11`, owner answers UC1=a and UC2=a). UC1 replaced the card's thin stubs with an executable store-v2 model behind a `StoreAdapter` registry; UC2 made invariant 6 checkable and pinned both restore counterexamples as known design gaps; d1 added invariant 7; C3 superseded the card's `ci.yml` edit because the portable job already runs `tests/sim`. The [completion matrix](https://github.com/kbitz/mind-meld/pull/208#issuecomment-6171793738) records 72 VERIFIED and 1 DEFERRED BY USER (row 46, isolated `tests/sim` under 180 s, carried by Track 75A). `MM_SIM_DEEP=1` runs the deep profile; the receipt records no current-code combined deep pass.
- Delivered: the model, invariants 1 to 7, scenario and mutant suites, and five strict `KNOWN_DESIGN_GAPS` pins that block their owning Tracks and 2.0.0 until a design fix or an explicit owner disposition (Tracks 73C and 74B). All twelve registry pieces remain model implementations; their replacement obligations are carried by Tracks 75A to 81A. Model evidence does not accept SPEC O1, O3 or O5.

### Track 72B: Trim sync scope with default generator exclusions ✓ Shipped (v1.8.0)
_id: wi-6af3e2_

- 2026-10-14: merged [PR #207](https://github.com/kbitz/mind-meld/pull/207) (commit `c7444d5f85898a90bd53f18c873b6fb625ce1f75`); verified land-time Track 72B, original/current Group 72. Introduced by `643e467` on 2026-10-11; no intervening ID rename. MINOR release, per docs/SPEC.md ("the scope trim (O6) is a minor").
- Closure evidence: the resolved spec `72b-resolved-spec.md` (SHA-256 `9182044ef896dcdb4481f25773019729308b04babbfa4cd85ef1b31ea610a843`, approved 2026-10-13 by gate reply `all`) supersedes the card: the `tools/`, `fixture/` and `fixtures/` globs were dropped (0.9% of sealed bytes and real copied source), `*/node_modules/*` was dropped as already globally excluded, `*.tar*` became an anchored tar family, directory globs are anchored under `projects/*/`, and review receipts stay in scope (store-v2 decision 6). The [preparation receipt](https://github.com/kbitz/mind-meld/pull/207#issuecomment-6148233864) and merged content show the 16 `_GSTACK_GENERATOR_GLOBS`, `mm migrate-config` adoption with no tombstones, the 2026-10-13 re-measurement in `docs/invariants/sync.md` ("Bulk generator output") and the README.
- Delivered: about 30% of the gstack set's sealed bytes leave sync before the first 2.0 snapshot, plus a macOS installer cleanup-race repair found in CI. **O6 acceptance is not recorded**: it waits for every active Mac and the owner's direct confirmation, and is held in Future as REQUIRED / PENDING. Group 72 is retired.

## Additional release history

### v1.8.2: update activity without an invented progress bar

- 2026-10-14: merged [PR #209](https://github.com/kbitz/mind-meld/pull/209) (commit `8feabbb33905357381f10846196a982d9a6eb714`). No declared roadmap Track; no retrospective Track ID is assigned. `mm update` in a terminal shows a spinner and the current installer step; a real pip percentage still appears beside the step. The related Future bullets "A paused terminal pauses a streaming mm update" and "Teach the mm update progress parser uv's wording" were killed by the 2026-10-15 regeneration's manifestation gate (constructed repro only; display only).

### v1.9.0: Muse host support

- 2026-10-15: merged [PR #210](https://github.com/kbitz/mind-meld/pull/210) (commit `573fb1243b38e82f80614615d1e8aaaeed1b2d89`). No declared roadmap Track; this is the owner-approved 1.x exception in docs/SPEC.md (a minor with a new reader name and sync source, no new host family). `mm enable-source muse` syncs `~/.local/share/muse/memory/` and reads completed model-step usage; Muse is never enabled automatically. The `muse` host family waits in Future for the 2.x compatibility contract (Track 84A). The PR's backlog (a)–(h), all review or probe findings, was killed by the 2026-10-15 regeneration's manifestation gate.

### v1.9.1: keep the update spinner moving

- 2026-10-16: merged [PR #212](https://github.com/kbitz/mind-meld/pull/212) (commit `dc5a5926cd2cb0151d16f90964e74935b09be452`). No declared roadmap Track; no retrospective Track ID is assigned. The terminal `mm update` spinner keeps animating while the installer is silent, without inventing progress; the paused-terminal limit is recorded as accepted.

## Individual Track history
_tombstone: 73_

### Track 73A: Linux as a first-class platform ✓ Shipped (v1.11.0)
_id: wi-d06a09_

- 2026-10-17: merged [PR #213](https://github.com/kbitz/mind-meld/pull/213) (commit `2f703190edec92e322de6d5dae2f9ff175af7e23`); verified land-time Track 73A, original/current Group 73. Introduced by the 2026-10-11 roadmap commit `643e467` (PR #202); no intervening ID rename. MINOR release, confirmed by the owner in the landing session as a 1.x exception (recorded in docs/SPEC.md by the 2026-10-18 amendment).
- Closure evidence: the [preparation receipt](https://github.com/kbitz/mind-meld/pull/213#issuecomment-6227419963) records a 52-row completion matrix, 50 VERIFIED and 2 out of preparation scope. Owner gate answers at /autoplan (2026-10-16) amended the card: UC1 moved the `~/Sync/mind-meld` 2.0 default path to the fleet-creation Track (80A) and UC2 moved the `pyproject.toml` description, keywords and classifiers to the documentation Track (now 83A). The remaining Done-when clauses are present at `223f1b8`: auto commands never open a Secret Service unlock prompt and record `keyring-locked` or `keyring-no-collection`; backend errors are caught; remedies name `secret-tool` (`errors.py`); `tests/test_fsutil.py` sets `F_FULLFSYNC` with `raising=False`; `~/Sync` is in the memory-contract harness's protected paths; CI gained `portable-linux` (Ubuntu, Python 3.14) and `secret-service-live`, with the Keychain and wheel smokes still on macOS.
- Delivered: Linux auto commands that skip a locked or missing keyring collection and say why, a `keyring` object in `mm diag`, and portable Linux CI. The proposed owner acceptance for locked-keyring recovery at the soak was never confirmed by the owner and was killed on 2026-10-18; the soak's O1.2 record covers any manual keyring step on the Linux machine.

### Track 73B: Local state database ✓ Shipped (v1.10.0)
_id: wi-d0eb78_

- 2026-10-16: merged [PR #214](https://github.com/kbitz/mind-meld/pull/214) (commit `397c9aa836ffc112e9440c50a06ab3d670e1f0cd`); verified land-time Track 73B, original/current Group 73. Introduced by `643e467` on 2026-10-11; no intervening ID rename. MINOR release under the owner-approved 1.x exception line in docs/SPEC.md (decision D5, 2026-10-16).
- Closure evidence: binding spec `73b-resolved-spec.md`, approved at the /autoplan gate on 2026-10-16 with all 23 contracts in scope; the [preparation receipt](https://github.com/kbitz/mind-meld/pull/214#issuecomment-6226310231) verifies them. Approved amendments take precedence over the card: a rollback journal (`journal_mode=DELETE`, owner decision uc1a) replaces the card's WAL, and `meta.compat_version` gates migrations. Present at `223f1b8`: `statedb.py` as a leaf module with mode 0600 and migration 1's six-table DDL (`meta`, `ledger`, `cursors`, `own_log`, `displaced`, `history`), the one-time all-or-nothing legacy JSONL import, per-class retention so upload rows no longer crowd out pull outcomes, `mm log` on the table, and the module boundary test.
- Delivered: pull and push history in a private local database, plus the provisional 2.0 tables that the publish Track extends. Its four review follow-ups were dispositioned on 2026-10-18: the INV7 and state.db remedy note and the dead `on_locked` parameter were placed in Tracks 75A and 74A; the diag health line and the locked legacy import were killed as unobserved.

### Track 73C: Settle restore and partial-commit recovery in the store design ✓ Shipped (v1.11.1)
_id: wi-5585cf_

- 2026-10-17: merged [PR #215](https://github.com/kbitz/mind-meld/pull/215) (commit `223f1b811d8952869560959ccd88b69d5a9fb081`); verified land-time Track 73C, original/current Group 73. Introduced by the 2026-10-15 roadmap commit `1d2b297` (PR #211); no intervening ID rename. PATCH release; the only product code is the unreleased layout family grammar, with no caller in `mm`.
- Closure evidence: approved plan `73c-plan.md` (SHA-256 `b74295e8dfadc1f2917daadadceb5c1eb144d9cfc40beee3b3ba1239ce6d6855`); the [preparation receipt](https://github.com/kbitz/mind-meld/pull/215#issuecomment-6239987153) and PR body record the completion matrix, with the restore drill and native Syncthing experiment deferred by the plan. Store-v2 §4, §5 and §9 state the restore, torn-publish and heal rules, and the model implements them. At `223f1b8` the `restore-saved` and `partial-own-commit` rows are gone from `KNOWN_DESIGN_GAPS`; the `restore-current` and `fresh-replica-unreplicated` rows stay with the owner's recorded dispositions, as the card allowed. A deep run found and fixed an invariant 6 defect and was not re-run after the final fix (owner time-box, [comment](https://github.com/kbitz/mind-meld/pull/215#issuecomment-6230336918)); a later lifecycle deep run on `f544844` stopped at 638 examples on the `clone_rule` harness assertion (4515 s, exit 1) with the harness fix withheld (PR #215 verification record). The 2026-10-18 spec amendment moves deep runs to the 2.0 release candidate, and the harness fix is carded on Track 80A.
- Delivered: recovery rules the publish, snapshot and reader Tracks implement. Its twelve inbox follow-ups were dispositioned on 2026-10-18: card amendments, restored-device detection, the family AAD binding and backup exclusion were placed in Tracks 75A to 81A; the drill, the native restore experiment, the relay rollback item, counter-dominance modeling, reader refinements and simulator hardening were killed under the amended spec; the two owner-accepted gap rows were discharged as already recorded. Group 73 is retired.

## Individual Track history
_tombstone: 74_

### Track 74A: Guard raw test writes to real account state ✓ Shipped (v1.11.2)
_id: wi-ed4190_

- 2026-10-19: merged [PR #217](https://github.com/kbitz/mind-meld/pull/217) (commit `408766d4570df82e3074a5d90dd21ac0ddce1974`); verified land-time Track 74A, original/current Group 74. Lineage: the carried remainder of Track 71B (introduced by `643e467` on 2026-10-11; its shared-helper half shipped in v1.7.1, PR #204, without acceptance), renumbered 74A by the 2026-10-15 regeneration `1d2b297` (PR #211) and kept by `7040a6d` on 2026-10-18 (PR #216). PATCH release.
- Closure evidence: approved plan `74a-plan.md` (SHA-256 `fb5bf70e4f86f7467dce65261d208c47b0a99c36954bc2403f72a7737dbd9711`); the [preparation receipt](https://github.com/kbitz/mind-meld/pull/217#issuecomment-6266833316) records 30 of 30 rows VERIFIED. The owner's UC2 decision at the 2026-10-18 /autoplan gate narrowed the card: the guard covers the named raw-writer inventory under an active pytest guard, backed by a static census, and claims neither suite-wide nor simulator safety (TODOS `[roadmap:track=74A]`, drained 2026-10-19).
- Delivered: each named raw writer refuses the real account trees, agent trees, configured `storage.path` and source paths under pytest before its first mutation, which closes the 2026-10-08 `_log_unexpected` leak path and Track 71B's carried obligation; `fsutil.flock_append_jsonl(on_locked=)` is removed.
## Individual Track history
_tombstone: 75_

### Track 75A: Hold a file that changes during push instead of refusing the push ✓ Shipped (v1.11.3)
_id: wi-60db54_

- 2026-10-20: merged [PR #219](https://github.com/kbitz/mind-meld/pull/219) (commit `e013df3e85c7b797fe0aeb351da0e5695e000c7a`); verified land-time Track 75A, original/current Group 75. Introduced by the 2026-10-19 regeneration `e32da01` (PR #218). PATCH release.
- Closure evidence: the PR records 62 plan rows verified with the gate green; row 75A-63 (the owner's attended push) was explicitly deferred until after deploy and is soak evidence for the O8 checkpoint, not a Track obligation. Hold escalation for a file held on every push was deferred at /autoplan and killed by the 2026-10-21 regeneration (unobserved; publication-status standing constraint); marker discovery (`_collect_marker_files`) still refuses on a vanished entry by the same decision.
- Delivered: `SnapshotChanged` re-reads once at scan and upload, then holds a still-changing file at its accepted published entry (never-published files are omitted, no tombstone) while the rest of the push publishes; `PushResult.held` names the count on the outcome line and in the autopush breadcrumb; recovery from a sidecar, peers or conflict copies still refuses.

## Individual Track history
_tombstone: 76_

### Track 76A: Delete the abandoned store-v2 code and simulator ✓ Shipped (v1.11.4)
_id: wi-e7b32c_

- 2026-10-20: merged [PR #220](https://github.com/kbitz/mind-meld/pull/220) (commit `ab811f9df72f7726b7754f9bf6af6e532a0c63ed`); verified land-time Track 76A, original/current Group 76. No version bump in the PR; first released in v1.11.4.
- Closure evidence: `src/mind_meld/store/`, `tests/sim/`, `tests/test_store_format.py` and `docs/invariants/store.md` are deleted, the conftest and module-boundary hooks and README's `MM_SIM_DEEP` note are gone, and the design is archived at `docs/archive/store-v2.md`. One recorded deviation: a "# Moved" redirect remains at `docs/designs/store-v2.md` so the then-current ROADMAP pointers kept resolving; the 2026-10-21 regeneration repointed those cards at the archive. The release-note line for the removal rides Track 79A's CHANGELOG entry.
- Delivered: the repository no longer carries the store-v2 package, its ~12k-line simulator or its invariant doc as live authority; the existing `state.db` tables stay.

## Individual Track history
_tombstone: 77_

### Track 77A: Open mm status with a verdict ✓ Shipped (v1.11.4)
_id: wi-213023_

- 2026-10-21: merged [PR #221](https://github.com/kbitz/mind-meld/pull/221) (commit `34bc6fc86aaf34bfe28aa6dc5b7322dbf9e6cc18`); verified land-time Track 77A, original/current Group 77. PATCH release; the PR explicitly does not accept the quiet-output checkpoint.
- Closure evidence: `./bin/check` green in the PR (8,328 tests); `_status_verdict` opens the post-authentication report, attended push and pull write bounded run records (`attemptlog.make_run` / `write_run`), superseded autorun breadcrumbs move to `mm diag`, and per-item listings fold into counts. The PR's scope note excludes hold escalation, which the 2026-10-21 regeneration killed as unobserved.
- Delivered: the first line of `mm status` says whether local content matches this device's last push, the exact pending counts, or the one fixing command; a later attended success clears an older automatic failure of the same verb.

## Individual Track history
_tombstone: 78_

### Track 78A: End push and pull with one outcome line ✓ Shipped (v1.11.5)
_id: wi-d080b2_

- 2026-10-21: merged [PR #222](https://github.com/kbitz/mind-meld/pull/222) (commit `be13eababce64232611e510ea808d1856fc34449`); verified land-time Track 78A, original/current Group 78. PATCH release; the quiet-output checkpoint stays unclaimed.
- Closure evidence: `./bin/check` green in the PR (8,407 tests); capture, cache and budget notices moved to `--verbose` and the run record, the update tail and history notice run before the final line, attended `mm pull` exits 1 on failed files while autopull keeps 0, and successful autopush and autopull print nothing. Known residual: the success line can append `; usage published`, which docs/SPEC.md O8.2's "prints nothing during a push" does not clearly allow — deferred in Future until the checkpoint decision.
- Delivered: attended `mm push` and `mm pull` end with one outcome line (success on stdout, failure last on stderr with its `Run:` command).

## Additional release history

### v1.11.6: segment-aware include_patterns allowlist for gstack sync

- 2026-10-22: merged [PR #224](https://github.com/kbitz/mind-meld/pull/224) (commit `5dc484b0b3296a882638d43acbb13a405336e81d`). No declared roadmap Track; no retrospective Track ID is assigned. PATCH release. Generic sync sources gain a segment-aware `include_patterns` allowlist (`*` and `?` within a path segment, `**` across segments, evaluated after global `EXCLUDED`, `.extend-root` skip prefixes and `exclude_patterns`), and `DEFAULT_SOURCES["gstack"]` configures `_GSTACK_INCLUDE_PATTERNS` to narrow `~/.gstack/projects/*` sync from about 43,705 files / 1.5 GB to about 3,421 files / 41 MB while keeping per-run review-prep trees, loop state, gate diffs and defect candidates local. Consumer-boundary inverse filtering at push, pull, status and diff mints zero deletion tombstones and deletes nothing on any Mac; `mm migrate-config` offers the allowlist on existing configs.

### v1.11.7: transient terminal progress for push and pull

- 2026-10-22: merged [PR #225](https://github.com/kbitz/mind-meld/pull/225) (commit `02d671fac265f56fbbce032a3600c18408e8150e`). No declared roadmap Track; no retrospective Track ID is assigned. PATCH release. Attended `mm push` and `mm pull` on a real terminal show a transient Rich spinner (`_SyncProgress`) with phase and cross-source upload or per-source pull counters, pause for warnings and conflict prompts, and clear before the final outcome line; redirected output, `--verbose`, previews and auto-commands keep their existing output, and display errors preserve the sync outcome.

## Individual Track history
_tombstone: 79_

### Track 79A: Retire the 1.x compatibility contract and give Muse its own family ✓ Shipped (v1.11.8)
_id: wi-18cd12_

- 2026-10-22: merged [PR #226](https://github.com/kbitz/mind-meld/pull/226) (commit `fb0e12daf50ba541b61d698a6b9b19dc8f01fbdb`); verified land-time Track 79A, original/current Group 79. Introduced by the 2026-10-19 regeneration `e32da01` (PR #218) and amended by `7999368` (PR #223). PATCH release, combined in one owner-approved PR with Tracks 80A and 81A and full Antigravity (`agy`) host parity (`add-antigravity-agy-host-remove-grok-opencode-autoplan-20261022.md`, SHA-256 `4510d8b0eadc2553d665b6a7ef0a1147b6a0378b54db02301b07d3943f388b00`).
- Closure evidence: the [PR #226 completion receipt](https://github.com/kbitz/mind-meld/pull/226#issuecomment-6354026489) records all three final-head CI jobs passing (macOS 8,440, Linux 8,451, live Secret Service 4; local gate 7,238 passed, 32 skipped), and `warm-cobra-resume-20261022/completion-matrix.md` (SHA-256 `eb2264c8e31a034295c4bf1c0b8ab0700d649c25658f98d68828a3a2e1256b52`) records 46/46 rows VERIFIED. `test_closed_vocabularies`, `tests/fixtures/cli_surface_1_x.json`, `EXIT_EVIDENCE`, `test_exit_code_ast_all_modules` and `test_resolve_help_and_skill_step4` are deleted from `tests/test_compat_contract.py`; the three behavioral exit checks live in `tests/test_integration.py` and the storage-format tripwires stay in `tests/test_compat_contract.py` (`test_format_constants`, `test_device_registry_writer_fields`, and the frozen 1.0 readers). `host_usage.HostFamily` and `aggregator.AGENT_ROW_ORDER` gain `muse` (`Muse`) and `agy` (`Antigravity`), `muse-*` and `gemini-*` models classify into their families while preserving historical `"other"` snapshots for pricing, and verified Google Gemini rates (`gemini-4-argon`, `gemini-3.8-flash`) join `token_usage.py`. Two doc stragglers from the card (`auto-upgrade.md`'s remaining `cli_surface_1_x.json` release-tripwire bullet and `CHANGELOG.md`'s Track 76A store/simulator removal note) are cleaned up immediately after this regeneration.
- Delivered: storage-only compatibility gates, first-class `Muse` and `Antigravity` (`agy`) families in `retro-fleet` with verified Gemini pricing, and full `agy` host support (`~/.gemini/config` sync source, `retro-fleet` skill link, and read-only SQLite+protobuf `read_agy_usage` / `agy_usage_diag` over `~/.gemini/antigravity-cli/conversations/*.db`). Live Antigravity corpus provenance and multi-machine operation were not independently qualified; the complete-usage checkpoint (O7) remains unclaimed.

## Individual Track history
_tombstone: 80_

### Track 80A: Remove the Grok Build usage reader ✓ Shipped (v1.11.8)
_id: wi-c443cd_

- 2026-10-22: merged [PR #226](https://github.com/kbitz/mind-meld/pull/226) (commit `fb0e12daf50ba541b61d698a6b9b19dc8f01fbdb`); verified land-time Track 80A, original/current Group 80. Introduced by `e32da01` on 2026-10-19. Shipped in the combined v1.11.8 PR.
- Closure evidence: rows 1b.1–1b.3 of `warm-cobra-resume-20261022/completion-matrix.md` and the [PR #226 completion receipt](https://github.com/kbitz/mind-meld/pull/226#issuecomment-6354026489), verified at `fb0e12d`: `read_grok_usage`, `grok_usage_diag`, `grok_completed_once`, `grok_sessions_root`, `GROK_SESSIONS_PATH`, `GROK_CACHE_PATH`, `[retro] grok_host_usage`, `src/mind_meld/host_skill_discovery.py`, `tests/test_host_skill_discovery.py` and `tests/fixtures/host_sessions/grok/` are deleted; shared turn-cache helpers are renamed to neutral `_turn_*` names; `HostFamily` `"grok"`, `grok-` prefix classification, Cursor's `grok-4.7` model refiners and xAI pricing in `token_usage.py` stay for Cursor-hosted Grok runs and retained historical rows.
- Delivered: standalone Grok Build usage reading, diagnostics and skill-discovery probing are gone from `mm`, while Cursor's Grok runs and historical rows still classify and price under `Grok`.

## Individual Track history
_tombstone: 81_

### Track 81A: Remove the Grok Build sync source ✓ Shipped (v1.11.8)
_id: wi-e8e132_

- 2026-10-22: merged [PR #226](https://github.com/kbitz/mind-meld/pull/226) (commit `fb0e12daf50ba541b61d698a6b9b19dc8f01fbdb`); verified land-time Track 81A, original/current Group 81. Introduced by `e32da01` on 2026-10-19. Shipped in the combined v1.11.8 PR.
- Closure evidence: rows 2c.11–2c.13 and 2d.1–2d.2 of `warm-cobra-resume-20261022/completion-matrix.md` and the [PR #226 completion receipt](https://github.com/kbitz/mind-meld/pull/226#issuecomment-6354026489), verified at `fb0e12d`: `DEFAULT_GROK_DIR`, the `grok` default source, `walk_grok_source`, `GROK_SYNCED_SUBDIRS`, `GROK_EXCLUDE_PATTERNS`, `_include_prior_grok_if_needed` and leftover `_reap_retired_opencode_skill_link` are deleted; `config.RETIRED_SOURCE_NAMES = frozenset({"grok", "opencode"})` skips `_validate_sources` type restrictions on un-migrated configs, drops retired entries from `_configured_sources`, peer manifests on pull and unselected remote manifests before `generate_tombstones` on push, rejects `mm enable-source grok` before `--force` with a pointer to `mm migrate-config`, and strips leftover `grok` or `opencode` `[[sync.sources]]` blocks in `mm migrate-config`; `docs/designs/grok-build-usage-reader.md` is archived at `docs/archive/grok-build-usage-reader.md` with its superseded notice.
- Delivered: standalone Grok Build source sync and the leftover OpenCode skill-link reaper are removed without minting remote deletion tombstones or breaking un-migrated configs.
## Individual Track history
_tombstone: 82_

### Track 82A: Let git capture catch up across pushes ✓ Shipped (v1.11.9)
_id: wi-98b31b_

- 2026-10-23: merged [PR #229](https://github.com/kbitz/mind-meld/pull/229) (commit `f53524000171f65b660f1199a41d36f13fc995c1`); verified land-time Track 82A, original/current Group 82. Card as regenerated by `98af0f1` (PR #228, 2026-10-23); its In Progress pin (branch `autoplan-track-82a-git-capture-catch-up`) is released by this shipment. PATCH release; no acceptance checkpoint claimed.
- Closure evidence: the PR records plan SHA-256 `523edc841da46cedc3f14f46af41474e4f64ad24221b79564c31bab78f29a621` at 23/23 VERIFIED, 0 deferred, with CI green (8,476 passed). Attended pushes resume unfinished discovery even with no user-file change. One footprint note against the card: `identity.py` needed no change — the persistent index lives in the events git-capture cache (`GIT_CAPTURE_CACHE_PATH` schema in `docs/invariants/events-retro.md`) and the verified plan covers the identity-cache outcome without that edit.
- Delivered: a persistent Claude-project index re-probes only new or changed project directories and resumes where a budget stopped it; per-repository git cursors walk stalest roots first and survive a cut-off push; discovery completes once every listed directory is indexed so the retro cursor advances; `mm status` counts repositories still catching up, with `mm recapture` reserved for repeated failures and gaps beyond the 90-day window.

### Track 82B: Run only the tests a change reaches ✓ Shipped (v1.11.10)
_id: wi-ae759c_

- 2026-10-24: merged [PR #230](https://github.com/kbitz/mind-meld/pull/230) (commit `df567e6afd47226dc274e3f87b3ab5a0cc95d286`); verified land-time Track 82B, original/current Group 82. Introduced by `98af0f1` (PR #228, 2026-10-23) under the owner's core-and-extensions decision. PATCH release.
- Closure evidence: the PR records Track 82B acceptance AC1–AC6, decisions d1–d18 and scenarios T01–T13 verified on the prepared head (completion matrix SHA-256 `79ffbc161b05d412391cbe6f7be56f5902be58038a8fd07fabcb3ce45af5f592`); full suite 8,564 passed. The coverage-tool probe the card required is part of that verified acceptance; the shipped selector records its own coverage under `.mm-test-selection/`.
- Delivered: `./bin/check --affected` runs the tests whose recorded coverage reaches files changed since the merge base (plus new/changed test files), prints the selected count, and falls back to the full suite with a stated reason when no usable record exists; plain `./bin/check` and CI still run everything; pytest runs in its own process group which `bin/check` ends whole on exit, error and interrupt, pinned by `tests/test_bin_check.py`; AGENTS.md Testing and `./bin/check --help` direct work and review to `--affected`.

## Individual Track history
_tombstone: 83_

### Track 83A: Move status and diag out of cli.py ✓ Shipped (v1.11.11)
_id: wi-5011d7_

- 2026-10-24: merged [PR #231](https://github.com/kbitz/mind-meld/pull/231) (commit `aefc435fabbfbaf3e55bc049e0a4b1cc5d6ea077`); verified land-time Track 83A, original/current Group 83. Card as regenerated by `98af0f1` (PR #228). PATCH release; behavior unchanged.
- Closure evidence: plan `track-83a-move-status-diag.md` (SHA-256 `014d863f12570ee5fe2afc74a0f0216cdde0cd13d635c7a5c4e2f7dcab45f4bc`) at 10/10 addressed, none deferred ([preparation receipt](https://github.com/kbitz/mind-meld/pull/231#issuecomment-6389633628)); `./bin/check --affected` ran the full suite (8,597 passed). Shared command helpers live in the new `core.py` and status/diag in the new `statusflow.py`, neither importing `cli`; `tests/test_statusflow.py` pins the contract without importing `cli` and `tests/test_module_boundaries.py` lists both modules.
- Delivered: `mm status` and `mm diag` bodies and their exclusive helpers moved to `statusflow.py`, shared helpers to `core.py`, `cli.py` keeps the command shells calling both module-qualified; no output, flag or exit-code change, so Tracks 87A and 92A now change `statusflow.py` instead of `cli.py`.

## Individual Track history
_tombstone: 84_

### Track 84A: Move the Codex usage reader into its own adapter module ✓ Shipped (v1.11.12)
_id: wi-7f3e32_

- 2026-10-25: merged [PR #232](https://github.com/kbitz/mind-meld/pull/232) (commit `41393261c8a96bccc60d4430affc7930f0599813`); verified land-time Track 84A, original/current Group 84. Card as regenerated by `98af0f1` (PR #228). PATCH release; not an O7 or O8 checkpoint.
- Closure evidence: plan `track-84a-codex-adapter.md` (SHA-256 `93431dda127183acb250992e8167af96dbead4e712314a66b787f8654748c4cb`) at 35/35 VERIFIED, none deferred ([preparation receipt](https://github.com/kbitz/mind-meld/pull/232#issuecomment-6397169160)); 8,703 passed. An independent live differential over 4,898 rollouts / 106 UTC days matched base and head cold and warm, with zero full rewalks over the base cache. The approved plan adds `host_registry.py` (reader diagnostics and warming) beyond the card's touch list; an unknown reader name — which production dispatch never uses — now raises `ValueError` instead of reading as Codex.
- Delivered: the Codex reader (`read_codex_usage`, `codex_usage_diag`, `_scan_codex_root` and its exclusive helpers) moved to `hosts/codex.py` behind the parametrized adapter contract in `tests/test_host_adapter_contract.py`; `hosts/` modules import neither `cli` nor each other under `tests/test_module_boundaries.py`; totals and cache schema unchanged. The PR filed the settled-day question Track 85A then resolved (see the 2026-10-27 drain record in `docs/TODOS.md`).

## Individual Track history
_tombstone: 85_

### Track 85A: Fit the session walk and Codex reads in one capture budget ✓ Shipped (v1.11.13)
_id: wi-dc2874_

- 2026-10-26: merged [PR #233](https://github.com/kbitz/mind-meld/pull/233) (commit `beb4cb005a83acec457baf1168be49bedd2dab8b`); verified land-time Track 85A, original/current Group 85. Card as regenerated by `98af0f1` (PR #228). PATCH release; explicitly not an O7 or O8 acceptance checkpoint.
- Closure evidence: plan `track-85a-one-capture-budget.md` (SHA-256 `c30d69206a68…`, decisions d1–d9, HOLD SCOPE) at M1–M14 VERIFIED; `./bin/check --affected` ran the full suite (8,760 passed). Approved refinements inside that scope: `[retro] capture_budget_ms` accepts 250–60,000 (default 5,000), the host sweep plus inline warm take at most half while the events tail keeps the rest on one absolute deadline, legacy-only configs keep legacy per-reader behavior, autopush keeps fixed 250/50 ms shares and never warms; Codex settled days are `files`-backed inside `hosts/codex.py` (the drained `[plan-eng-review:track=84A]` item) so `_aggregate` `turn_id` deduplication across days and `archived_sessions/` stays intact, with rollouts idle ≥24 h as stat-only cache hits.
- Delivered: one configured capture budget bounds attended-push usage and activity capture; the Claude session walk rotates its start per root and reuses unchanged projects' complete `session_meta` by stat digest; the Codex adapter scans newest-first and freezes settled days, so warm pushes read only recent days; `events-retro.md` and README describe the budget. The PR's mid-rollout checkpointing follow-up was killed unobserved at the 2026-10-27 regeneration.

## Individual Track history
_tombstone: 86_

### Track 86A: Move pull and apply out of cli.py ✓ Shipped (v1.11.14)
_id: wi-e8f1a8_

- 2026-10-28: merged [PR #235](https://github.com/kbitz/mind-meld/pull/235) (commit `4e553cec585135d9f02e5d44d544da05de228440`); verified land-time Track 86A, original/current Group 86. Card as regenerated by `892de54` (PR #234). PATCH release; behavior unchanged.
- Closure evidence: plan `track-86a-move-pull-apply.md` (SHA-256 `c9c74efcab2b26de655d8a5210b9b0f408a115fbedff474b694fc8d53b92d256`) at 12/12 VERIFIED, none deferred (ship receipt in the PR body); review COMPLETE, 2 cycles converged, 0 unresolved findings.
- Delivered: pull planning, download and apply live in `pullflow.py`, shared recovery, migration and progress helpers in `core.py`; `mm pull` and `mm autopull` stay thin shells in `cli.py`; flags, exit codes, conflict copies, previews and written files unchanged, so Tracks 87A, 90A and 91A change `pullflow.py`.

## Individual Track history
_tombstone: 87_

### Track 87A: Make storage reads tolerate Syncthing ✓ Shipped (v1.11.17)
_id: wi-65559a_

- 2026-10-29: merged [PR #239](https://github.com/kbitz/mind-meld/pull/239) (commit `6a49f666040223cab0412e189174856ae4e33b03`); verified land-time Track 87A, original/current Group 87. Card as regenerated by `892de54` (PR #234). PATCH release; not an O3 acceptance record (no live Syncthing run).
- Closure evidence: the PR's review-and-prep receipt stopped at the cycle cap at `8618356` with two reproduced defects (F1 vanished-file-as-corrupt, F2 misnamed device file blocking the fleet gate) fixed and no outstanding product finding; four test-expression exceptions approved by the owner; the merge carries the 1.11.17 CHANGELOG, `VERSION` and `pyproject.toml` bump. Re-checked at `6a49f66`: `LocalBackend` recognizes `*.sync-conflict-*`, `pullflow` has a `waiting` outcome, and `mm diag` counts ignored storage files.
- Delivered: listing skips dot-prefixed, Syncthing temporary and `.stversions` names and counts a device file only when its name matches its id; a replaced or vanished file is retried, then reads as missing; a missing blob is `waiting`, pull ends `; waiting for N files from <peer>` and exits 0, and autopull stays `success`; a vanishing device entry or peer manifest is reported as waiting instead of refusing the pull.

## Additional release history

### v1.11.15: walk each Git object store once across worktrees

- 2026-10-28: merged [PR #236](https://github.com/kbitz/mind-meld/pull/236) (commit `f332ad643afffbbe5ad90a60fe3649b4e1cf1132`). No declared roadmap Track; no retrospective Track ID is assigned. PATCH release. `mm push` and `mm recapture` walk each Git object store once across linked worktrees and filter commits by configured authors during `git log`.

### v1.11.16: retro-fleet Muse and Codex parity and a pricing refresh

- 2026-10-28: merged [PR #237](https://github.com/kbitz/mind-meld/pull/237) (commit `d7b0e5fbf0a6f66d8b7066e1e3449c82d1d14db7`). No declared roadmap Track; no retrospective Track ID is assigned. PATCH release. `mm retro-fleet` shows Muse usage and keeps Codex review traffic out of the cost, and adds `--set-model-price` and `--mark-pricing-verified`.

## Individual Track history
_tombstone: 88_

### Track 88A: Move init out of cli.py ✓ Shipped (v1.11.18)
_id: wi-4713e5_

- 2026-10-29: merged [PR #240](https://github.com/kbitz/mind-meld/pull/240) (commit `c3f174e9d81ac7cd9da160e0c16c709c432329dc`); verified land-time Track 88A, original/current Group 88, declared active by the factory on 2026-10-29. Card as regenerated by `892de54` (PR #234). PATCH release; behavior unchanged.
- Closure evidence: the PR's completion matrix records 17 of 17 VERIFIED against plan SHA-256 `9786a7b25e024221c2ead0f460f066ffa8b4673bd9a4da1d7270232e04fb3a0f`, none deferred, including 15 AST-identical definitions and 10 identical output baselines; `./bin/check` 9,105 passed.
- Delivered: `init`'s body and the helpers only it calls live in `initflow.py`; `cli.py` keeps the command shell; `initflow` never imports `cli`; a contract test runs init against empty and populated folders.

## Individual Track history
_tombstone: 94_

### Track 94A: Keep machine-local gstack files and browser profiles out of sync ✓ Shipped (v1.11.19)
_id: wi-dae289_

- 2026-10-30: merged [PR #242](https://github.com/kbitz/mind-meld/pull/242) (commit `56f83ea154edc2d6595e7b311d9b5ca676ae1c31`); verified land-time Track 94A, original/current Group 94. Card as regenerated by `e48e3bd` (PR #241). PATCH release; tag `v1.11.19` is this commit.
- Closure evidence: the PR scopes itself to Track 94A, plan SHA-256 `208a0452645e62571d2343dded258abb9066d3240e90e266bbd923a8a59ed2e4`; 21 plan items, 20 done and 1 changed (upgrade cleanup keeps an exact exclude and `mm push` on every Mac before deletion), none missing; AC1 to AC8 VERIFIED. Two branches of `manifest._local_state_parent_prefix` stayed untested, filed in docs/TODOS.md on 2026-11-01.
- Delivered: a directory holding a regular `Local State` file is skipped in every generic source; manager files, evidence ledgers and the live driver handoff leave the gstack list; `pair-review` narrows to its three prose files and artifact directories to document types; question history, the taste profile and analytics keep syncing; `mm migrate-config` offers the narrowed lists to a config pinning the old ones.

## Individual Track history
_tombstone: 89_

### Track 89A: Let only a new fleet create the key header, and drop iCloud defaults ✓ Shipped (v1.11.20)
_id: wi-7f491f_

- 2026-10-30: merged [PR #243](https://github.com/kbitz/mind-meld/pull/243) (commit `22fa3cf3b636587cab2b0dba230a50329d4d38d7`); verified land-time Track 89A, original/current Group 89. Card as regenerated by `e48e3bd` (PR #241). PATCH release; not an O2.1 acceptance record (no fleet join observed).
- Closure evidence: the PR's completion matrix records 47 of 47 requirements VERIFIED, none deferred, and `./bin/check` on the final head. Owner challenges on the record: UC2 (stop and rerun) was settled by the O2.1 wording in `937f327` (PR #244); UC1 and UC3 took the plan's option a. Follow-ups FU1, FU4 and FU7 went to Track 93A and FU3 and FU5 to docs/TODOS.md on 2026-11-01; `.stignore` reaches only a `--new-fleet` machine, so the runbook writes it on the others.
- Delivered: `mm init --new-fleet` creates `mm-crypto-init` and `.stignore` only in an empty folder; plain `mm init` stops without writes until the key header arrives, then verifies and pulls; repair never rewrites the canonical header; the default storage path is `~/Sync/mind-meld` on macOS and Linux, and the iCloud auto-pin is gone.

## Individual Track history
_tombstone: 90_

### Track 90A: Share Claude project memory across machines by git remote ✓ Shipped (v1.12.0)
_id: wi-b683a3_

- 2026-10-31: merged [PR #245](https://github.com/kbitz/mind-meld/pull/245) (commit `b4990df2bb7a1f7e6a1cef1545e74ef2a8b4f04d`); verified land-time Track 90A, original/current Group 90. Approved scope amendment: the card regenerated by `e48e3bd` (PR #241), "Share Claude project memory between macOS and Linux paths", specified home-relative wire paths; the owner approved the plan by git remote, home-relative only for a project with no network `origin`, and removed the fleet gate on 2026-10-31. MINOR release, since a change every machine must take before it syncs is at least a MINOR. Not an O1.2 acceptance record.
- Closure evidence: the PR's completion matrix records 84 of 84 in-scope rows VERIFIED, none deferred, against plan SHA-256 `b8a4dbd5a4245b9ddbe96210d7d55bb968774354440711ec7b5d0a93151348bc`; `./bin/check` 9,746 passed. The documentation audit finished blocked and the owner accepted it as a named risk. The post-merge Linux check L1 passed on 2026-11-01 on Omarchy with Claude Code 2.1.316 (manager's record).
- Delivered: a project with a network `origin` publishes as `@git-<identity>` and lands in whichever folder this machine uses for that remote; a project under home with none publishes as `@home-<rest>`; manifest first byte 0x03 with `projectid.py` as the leaf; unplaced and old-form memory reported in `mm status`; a machine switches at its first push after updating, with no fleet gate; a changed home or moved checkout mints no tombstone. Actual files: `projectid.py` and `statusflow.py`, `crypto.py`, `core.py`, `errors.py` and `events.py` joined the card's list, and `synclog.py` did not change.

### Track 90B: Move the source commands out of cli.py ✓ Shipped (v1.12.1)
_id: wi-0aed69_

- 2026-11-01: merged [PR #246](https://github.com/kbitz/mind-meld/pull/246) (commit `33e91a1acba8ba27745b9762e6a53d7debc5649e`); verified land-time Track 90B, original/current Group 90. Card as regenerated by `e48e3bd` (PR #241). PATCH release; behavior unchanged.
- Closure evidence: the PR's completion matrix records 17 of 17 VERIFIED against plan SHA-256 `dbec83f91407ee34e6ba02740c327c13f45d3f2f4e9d5c92efe328a1d63f121b`, none deferred, with 8 AST-identical definitions and a 33-step differential against base; `./bin/check` 9,784 passed.
- Delivered: the four source commands' bodies and helpers live in `sourceflow.py`, so Track 95A adds the `mmm` source there; `cli.py` keeps the shells. Actual files differ from the card's `_touches`: `core.py` and `tests/test_muse_source.py` did not change (no shared helper needed to move); `tests/test_integration.py`, `tests/test_safe_str.py` and `docs/invariants/sync.md` did.

## Individual Track history
_tombstone: 97_

### Track 97A: Give mm recapture a budget that can walk busy repositories ✓ Shipped (v1.12.2)
_id: wi-e42119_

- 2026-11-01: merged [PR #249](https://github.com/kbitz/mind-meld/pull/249) (commit `c4e658b059bfcddb121623ee1fd11b8d2e9679d1`); verified land-time Track 97A, original/current Group 97, declared active by the factory on 2026-11-01 as item 9dd967eb on branch `mmm/9dd967eb`. Card as regenerated by `2a44c1a` (PR #250). PATCH release.
- Closure evidence: the PR's completion matrix records AC1 to AC7 VERIFIED against plan SHA-256 `5c3bb0eb4996937a5111b3a7dc15af136113e9ee9738ce18751cdfb42df2456f`, none deferred; `./bin/check --affected` 9,796 passed.
- Delivered: `mm recapture` and its preview walk git with `events.RECAPTURE_PER_REPO_TIMEOUT_MS` (30 s) and `events.RECAPTURE_WALK_BUDGET_MS` (120 s), bypassing the push formula and `PER_REPO_TIMEOUT_CAP_MS`; push, autopush, init and discovery keep their budgets; README and `docs/invariants/events-retro.md` describe the budget.

## Individual Track history

### Track 91A: Fast-forward peer edits and propagate deletions ✓ Shipped (v1.12.3)
_id: wi-b14248_

- 2026-11-02: merged [PR #251](https://github.com/kbitz/mind-meld/pull/251) (commit `5a814c3d2279d9d1f40f8001611ef32e37d74db7`); verified land-time Track 91A, original/current Group 91 (Group 91 stays active for Track 91B, so it is not tombstoned). Card as regenerated by `2a44c1a` (PR #250); the approved plan (SHA-256 `d69bc21de01db6f22507c83bff379926b4d30b535a0e1cda3061ace63c2d3bda`) added criteria C18 to C23: hashed tombstones; mint only for a file this machine held, under a scan root it can list and that was not recreated (the `.mind-meld-anchor` generation token); delete only bytes equal to the tombstone hash; a same-named file with different bytes survives; a local recovery copy independent of store blobs; no mass-deletion stop. PATCH release.
- Closure evidence: the PR's completion matrix (SHA-256 `ed348c0faa8b0b95d8f7d9f34a1247927812f1630066e8cf793b0966051b4445`) records 34 of 35 rows VERIFIED, C1 to C23 and E1 to E11; full `./bin/check` 10,771 passed, 34 skipped. the owner's decisions on the record (2026-11-02): one PR; no recovery copy on fast-forward; a deletion record suppresses its whole path for 30 days; timestamps decide exact reverts ("Accept timestamp arbitration as intended behavior."); the documentation audit finished blocked and he accepted the named risk. Row D1, the manual check on both active Macs (deletion previews, recovery on the origin, verbose flush timing), was deferred by the owner ("Explicitly defer the manual check.") and is carried by Track 93A's cutover runbook.
- Delivered: a `state.db` per-peer base; a peer's edit to an untouched file fast-forwards, and a conflict needs edits on both sides; a hashed peer tombstone deletes identical local bytes and keeps a 30-day recovery copy outside the store; a kept conflict copy is no longer re-reported on every pull; existing conflicts clear through `mm resolve`.

## Individual Track history
_tombstone: 91, 101_

### Track 91B: Stop telling the owner to update when the newest mm cannot read a host's records ✓ Shipped (v1.12.4)
_id: wi-2de46f_

- 2026-11-02: merged [PR #254](https://github.com/kbitz/mind-meld/pull/254) (commit `501c9197a8abe605705e89adc1915d1c301a2a48`); verified land-time Track 91B, original/current Group 91, declared active by the factory on 2026-11-02 as item 53b6eda2 on branch `mmm/53b6eda2`. Card introduced by `2a44c1a` (PR #250), unchanged through `83fd856` (PR #256), the roadmap the PR cites. Approved scope amendment: the owner set the exact wording (verdict `Usage not captured.` and the reader clause naming `mm diag` and `mm disable-source <reader>`), kept push, init and attempt-record phrases and `mm diag --json` on the update advice, and treated any cache state other than current as "keep `mm update`". PATCH release (owner answer "patch").
- Closure evidence: the PR's completion matrix records 14 of 14 VERIFIED, none deferred, against plan SHA-256 `24f924e399a8eee8f3f9736ccc2e2ed069a64e3b584ca31947e5f5f72ec94658`; full `./bin/check` 10,783 passed, 34 skipped, on the release head. `./bin/check --affected` was satisfied by that full run under the caller's full-suite policy. The documentation audit finished blocked after planning-only base movement, and the owner accepted the named risk.
- Delivered: `mm status` and plain-text `mm diag` read the cached upgrade view once, without refreshing it; a cached newer release, or none known, keeps `mm update`; this release being the newest known names the reader, says no newer mm reads its format yet and gives the stop step and `mm diag`. Actual files: README and `docs/invariants/events-retro.md` joined the card's three.

### Track 101A: Stop one slow usage reader from starving the others, and size the attended budget for the real corpus ✓ Shipped (v1.12.5)
_id: wi-1fba1c_

- 2026-11-03 (UTC; 2026-11-02 local): merged [PR #257](https://github.com/kbitz/mind-meld/pull/257) (commit `3cd462c208c5a61f05b8c265a30d6cdffb791027`); verified land-time Track 101A, original/current Group 101, factory branch `mmm/ba813342`. Card introduced by `5115bb1` (PR #255). Approved scope amendments by the owner: the cause is named with narrower evidence (corpus growth from 5,481 to 6,838 rollouts with the cache reused; reader code unchanged between v1.11.20 and v1.12.3; exact onset unverified); criterion 9 narrowed to the per-file part of the warm read, with aggregate and cache-wide archive cost carded as Track 105A; the full-suite superset accepted for `./bin/check --affected`. PATCH release.
- Closure evidence: the PR's completion matrix records 55 VERIFIED and 6 DEFERRED BY USER, none unresolved; full `./bin/check` 10,815 passed, 34 skipped. The deferred rows (C3b, C6, PM1 to PM3) were the post-release live checks; the manager recorded them on 2026-11-02 on this Mac at 1.12.5 with the workaround line removed: `mm diag --json` after the owner's attended push shows `codex.last_reason` null (826 ms, 6,908 of 6,908 files cached), `agy` null (98 ms), `muse` null (72 ms, 1,038 of 1,038), `cursor` null and `interactive_ms` 3000 from the default. The peer Mac is not yet upgraded.
- Delivered: the attended default is 3,000 ms; host sweep plus inline warm get three fifths of `capture_budget_ms`; each later attended reader keeps up to a 300 ms reserve; autopush stays at 250 ms and never warms; Codex settles unchanged archived rollouts in name-date groups with independent live and archive verification rotations; a later complete attended read republishes missed days, and `mm status` names `[retro] capture_budget_ms` as the lever.

## Individual Track history
_tombstone: 102, 103, 104, 105, 106_

### Track 105A: Memoize settled Codex records' totals and slim their cache entries, so the warm read stops growing with the archive ✓ Shipped (v1.12.6)
_id: wi-d5d294_

- 2026-11-03: merged [PR #259](https://github.com/kbitz/mind-meld/pull/259) (commit `6c3aa10f27a73c62c569ecd2a5de491923772b3b`); verified land-time Track 105A, original/current Group 105, factory branch `mmm/8c588e99`. Card introduced by `2111184` (PR #258). Approved plan SHA-256 `25a58a5d70f0630c843b3ea6a1c552aa89c79f94606617fd279f207b43e68c9e`, tasks T1 to T5 and criteria 1 to 10; owner amendments: one machine active at a time, repair clear totals mismatches, ordinary PATCH release.
- Closure evidence: the PR's completion matrix records 10 of 10 VERIFIED, none deferred; full `./bin/check` 10,880 passed, 34 skipped (caller-attested external gate).
- Delivered: a later `mm push` reuses Codex totals for days it has already settled, and a push that stops early keeps the last complete totals instead of publishing a partial one.

### Track 102A: Find projects in every enabled provider's logs, then in gstack, Paseo and mmm when installed ✓ Shipped (v1.12.7)
_id: wi-3c9fa8_

- 2026-11-03: merged [PR #260](https://github.com/kbitz/mind-meld/pull/260) (commit `fbac38f1d90a340c931c868412b5d622b2ff3e92`); verified land-time Track 102A, original/current Group 102, factory branch `mmm/cbd97d44`. Card introduced by `5115bb1` (PR #255).
- Closure evidence: the PR's plan completion records 19 verified and 1 deferred by the user (PM1, the installed-release six-pin removal and live `mm diag`, moved after merge on 2026-11-03); full `./bin/check` 10,983 passed, 34 skipped. PM1 was observed post-merge by manager Ephesus 8 on this Mac at 1.12.8 on 2026-11-03: with the six `[retro] repo_roots` pins removed, `mm diag` attributes capsule-cli, agent-config, paseo, gkg-stewardship and both paseo-plugins to the `paseo` prober (recorded in Track 106A's card).
- Delivered: git-root probers for Codex, Cursor, Muse and Antigravity records when each is enabled, and for installed Paseo projects and mmm factory items; `mm diag` names the prober behind each root.

### Track 104A: Publish every identity capture uses, so retro-fleet's author filter needs no per-machine upkeep ✓ Shipped (v1.12.8)
_id: wi-b418e6_

- 2026-11-03: merged [PR #261](https://github.com/kbitz/mind-meld/pull/261) (commit `a4584b007c3f28df88fe0942a342ebc35ad2a307`); verified land-time Track 104A, original/current Group 104, factory branch `mmm/38b593f5` (work item 38b593f5). Card introduced by `83fd856` (PR #256). PATCH release.
- Closure evidence: the PR's matrix records 11 VERIFIED and 1 DEFERRED BY USER (C9, the installed `mm refresh-identity --json` check without the alias, placed after merge by the owner's 2026-11-03 instruction). C9 failed post-merge on this Mac (the owner's work address missing with its alias removed; manager Ephesus 8, 2026-11-03); the owner's "go" the same day carried that obligation into Track 106A's criterion 4, which passed live on 2026-11-04 (see Track 106A below).
- Delivered: each machine publishes the identities capture uses, attended pushes refresh the identity cache when its inputs change, and checkpoint commits are left out of capture and rendering.

### Track 106A: Make git-root discovery finish across attended pushes, so the retro cursor advances again ✓ Shipped (v1.12.9)
_id: wi-d560de_

- 2026-11-04 (UTC; 2026-11-03 local): merged [PR #262](https://github.com/kbitz/mind-meld/pull/262) (commit `9bc8e5cdbc3394485eb515c008e28a834f1cd79f`); verified land-time Track 106A, factory branch `mmm/60394b0f`. Never in a roadmap Group: carded by manager Ephesus 8 from the owner's 2026-11-03 "go" (urgent fix ahead of Track 103A) at `~/.mmm/projects/kbitz-mind-meld/cards/track-106A.md`, under an ID no earlier Track used. Plan SHA-256 `d9d69a3173aa7353fbbb4c9946062caf12afb0f708f886850e559d4dc72d5fdf`; owner decisions relayed by the manager on 2026-11-03 (budgets, status wording, two changed assertions, live checks moved after merge).
- Closure evidence: the PR's matrix records 19 rows, 17 VERIFIED and 2 DEFERRED BY USER (C2e, three live attended pushes, and C4c, the live unpinned `mm refresh-identity`), both owner-deferred to the PR's post-merge rows. Both passed post-merge, observed by manager Ephesus 8 on this Mac at 1.12.9 on 2026-11-04 after the owner's attended pushes: `mm diag --json` `git_capture.fresh` reads `discovery: complete, status: complete` with 27 roots, every prober ran including codex, and `recorded.advances_cursor` is true; with the owner's work address removed from `[retro] author_emails`, `mm refresh-identity --json` listed the owner's work address, and the entry was then restored.
- Open observation (2026-11-04, same run): the refreshed identity list also held `probe@localhost`; its source is not yet found.
- Delivered: attended pushes get a 1,500 ms discovery budget on the partitioned tail and close a stale round in the same call; `mm recapture`, its dry run and `mm refresh-identity` discover on a 30 s budget; autopush stays at 50 ms by the owner's decision.

### Track 103A: Find a source for Paseo-driven and interactive Cursor usage and wire the best one into retro-fleet ✓ Shipped (v1.12.10)
_id: wi-c017bb_

- 2026-11-04 (UTC; 2026-11-03 local): merged [PR #263](https://github.com/kbitz/mind-meld/pull/263) (commit `d3828c02cc20261aa357e859b937980d35197224`); verified land-time Track 103A, original/current Group 103, factory branch `mmm/2ac42551`. Card introduced by `5115bb1` (PR #255). Plan SHA-256 `5815c30e7ba2a096a988782fff0fa8aeab0cd964c4e805edc19fd5d1a6dc9272`, with the owner's 2026-11-04 answers: nothing reads a credential and no credentialed reader is built in this Track.
- Closure evidence: the PR's matrix records 20 of 20 VERIFIED, none deferred; the card's conditional reader task (T2) took its stop branch because no credential-free source gives per-request tokens; full `./bin/check` 11,036 passed, 34 skipped (caller-attested). Survey: `~/.gstack/projects/kbitz-mind-meld/103A-cursor-usage-survey.md`.
- Delivered: `mm status` and `retro-fleet` name Cursor ACP sessions as uncounted. The owner then called a Track that only names the gap the wrong outcome and approved the account reader as Track 107A (2026-11-04).

## Individual Track history
_tombstone: 92, 98, 108_

### Track 108A: Drop dangling and duplicate MEMORY.md pointers after a line-union merge ✓ Shipped (v1.12.11)
_id: wi-fec02d_

- 2026-11-04: merged [PR #266](https://github.com/kbitz/mind-meld/pull/266) (commit `e845db73e1654eb3f633df8c7c32e7d8ddceb5de`); verified land-time Track 108A, original/current Group 108, factory branch `mmm/b2c1ce32`. Card introduced by `c04febb` (PR #265). Plan SHA-256 `668b3e2a258e29b480240256ae3cc40af13fcaaf73c18b81dac44339710b7c57`, with Ephesus 8's D1 to D12 resolutions. PATCH release.
- Closure evidence: the PR's completion matrix records 15 VERIFIED, none partial, missing or deferred; caller-attested full `./bin/check` 11,099 passed, 34 skipped on `fe336005`.
- Delivered: after a pull line-merges a Claude memory index, lines pointing at memory files that no longer exist are dropped once applies and deletions finish (except targets still waiting to arrive), one line per file is kept with the local wording preferred, and only the index changes.

### Track 98A: Add a bootstrap script that readies a machine for mm and Syncthing ✓ Shipped (v1.12.12)
_id: wi-c9fb5e_

- 2026-11-04: merged [PR #267](https://github.com/kbitz/mind-meld/pull/267) (commit `cfc94c27fbeab2cc3d9b3bce95e1320b06e55830`); verified land-time Track 98A, original/current Group 98, factory branch `mmm/7060eb2f`. Card at `e845db7`. Plan SHA-256 `6f8fbab0b7a4d5723a51ce4b117399247263164ef40b433ed8a1c920041f4b19`, with Ephesus 8's challenge resolutions. PATCH release.
- Closure evidence: the PR's completion matrix records 16 of 16 VERIFIED; attested full `./bin/check` 11,129 passed, 34 skipped. The live run on real machines belongs to Track 93A's runbook by the approved plan; the 14 Low hardening findings were filed for it and deferred to that runbook at the 2026-11-05 regeneration.
- Delivered: `bin/bootstrap` installs what is missing of Python, pipx, mm and Syncthing through Homebrew or pacman, checks versions and that `mm` on `PATH` is pipx's, changes nothing on a rerun, and README gives the one-line install from the `latest` tag.

### Track 92A: Report Syncthing state and each machine's latest push ✓ Shipped (v1.12.13)
_id: wi-852260_

- 2026-11-05 (UTC; 2026-11-04 local): merged [PR #268](https://github.com/kbitz/mind-meld/pull/268) (commit `027840b512da2ec279de1bb73d6e33d363c5fedd`); verified land-time Track 92A, original/current Group 92, factory branch `mmm/757c13b0`. Plan SHA-256 `26290932459eee05bf1a63cc8c6713b2da2014a8444c8e012a767b9ad0cdf2b0`; criterion 1's wording accepted by the factory manager for the owner's veto at merge. PATCH release.
- Closure evidence: the PR's completion matrix records 62 VERIFIED and 3 DEFERRED BY USER (P1 to P3, the real-Syncthing checks the approved plan places after merge); caller-attested full `./bin/check` 11,216 passed, 34 skipped. The three deferred checks move to Track 93A's runbook as owner steps at cutover (2026-11-05 regeneration).
- Delivered: a read-only Syncthing client with timeouts; `mm status` shows connected peers, folder state and each peer's latest push and whether it is applied, warning after 24 h; `mm diag` lints the folder options and `.stignore`; mm never writes Syncthing's configuration.

## Individual Track history
_tombstone: 109, 110_

### Track 109B: Price Grok 4.7 effort and Fast variants and Grok Build's model id ✓ Shipped (v1.12.14)
_id: wi-96b759_

- 2026-11-05: merged [PR #271](https://github.com/kbitz/mind-meld/pull/271) (commit `b0c3c49a25a7664bc1c8f179a2da58fd89704bdb`); verified land-time Track 109B, original/current Group 109, factory branch `mmm/177822fc`. Card introduced by `106b7a0` (PR #270). Plan SHA-256 `f4576ff7212ac9711dee91ce9b52ba390ca0aea09e98888589dc871024885183`; the owner decided on 2026-11-05 that `grok-4.7-build` is priced as plain `grok-4.7`, since its rate is unpublished. PATCH release.
- Closure evidence: the PR's completion matrix records 11 of 11 VERIFIED, none deferred, partial or missing; `./bin/check --affected` on the final content 11,247 passed, 34 skipped. Two review findings went to the inbox (a pricing-override defect and a test gap) and were deferred at the 2026-11-05 record pass.
- Delivered: `retro-fleet` prices Cursor's Grok 4.7 effort and Fast ids and Grok Build's `grok-4.7-build` from rate cards verified on 2026-11-05 (Fast as a `grok-4.7-fast` pseudo-id card), so the Grok row shows a cost instead of a floor and push stops logging "unknown model in pricing" for them.

### Track 109A: Bring back the scoped grok source and its consent ✓ Shipped (v1.12.15)
_id: wi-794ae7_

- 2026-11-05: merged [PR #272](https://github.com/kbitz/mind-meld/pull/272) (commit `ca3faadbdd166801e76b249b5ed65e2e1c70aea2`); verified land-time Track 109A, original/current Group 109, factory branch `mmm/a5256b92`. Card introduced by `106b7a0` (PR #270). Plan SHA-256 `e0756d59865be3075266844f4e13ef58cfbc285aac1daead441ce2915db92097`. PATCH release.
- Closure evidence: the PR's completion matrix records all 13 criteria and tasks T1 to T8 VERIFIED; caller-attested full `./bin/check` 11,395 passed, 36 skipped. `tests/test_bin_check.py::TestAffectedSelection::test_xdist_record_and_selection` timed out at 180 s twice in this release's suite on a heavily loaded Mac and passed alone (manager, 2026-11-05); deferred at the 2026-11-05 record pass.
- Delivered: `mm enable-source grok` (or an explicit choice at `mm init` or `mm reconfigure-sources`) syncs only Grok Build's `skills/`, `commands/` and `rules/` under `~/.grok`, refusing links and every other path; `mm migrate-config` no longer retires `grok`; the enabled source is the Grok usage consent that `config.grok_usage_consented` reports.

### Track 110A: Read Grok Build usage into retro-fleet, Paseo runs included ✓ Shipped (v1.12.16)
_id: wi-66971a_

- 2026-11-05: merged [PR #273](https://github.com/kbitz/mind-meld/pull/273) (commit `580cd1ced124508a74375e1ba2484ad3ed7f247f`); verified land-time Track 110A, original/current Group 110, factory branch `mmm/9b239798`. Card introduced by `106b7a0` (PR #270). Factory item `9b239798` was recreated from item `3e17fefe`'s stored plan after an Antigravity launch failure: same plan, same Track. Plan SHA-256 `7e01b5a2f48f6c2c2599e931f5aef1a8dbd73d06d879e372b75d11ff5d4744e0`. PATCH release.
- Closure evidence: the PR's completion matrix records 17 of 17 VERIFIED, none partial, missing or deferred, including the live run on this Mac (consent on, push exit 0, Grok 87 of 87 sessions complete, Grok Build use in `retro-fleet`); caller-attested full `./bin/check` 11,547 passed, 36 skipped. The documentation audit went stale after a tested directory-deadline repair; the owner accepted that specific risk on 2026-11-05 ("Accept this specific documentation risk"). The live push also logged the Antigravity reader as `dropped: unsupported` (pre-existing), and `mm status` hung inside an agent session while `mm diag` did not; both deferred at the 2026-11-05 record pass.
- Delivered: with the grok source enabled, a reader in `hosts/grok.py` reads only Grok Build's `usage.json` metadata, counts each turn once across resumes and forks, caches empty Paseo sessions as zero, resumes within the attended budget and fails closed for itself alone; `retro-fleet` adds Grok Build tokens to the Grok row beside Cursor's Grok runs, and `mm status` and `mm diag` report the reader.

## Individual Track history
_tombstone: 111_

### Track 111B: Apply local pricing overrides to every Grok alias and keep the long-context floor ✓ Shipped (v1.12.17)
_id: wi-6e5fdf_

- 2026-11-06: merged [PR #276](https://github.com/kbitz/mind-meld/pull/276) (commit `533df896277f97f1f54b75ffd8251b842d9e8ad1`); verified land-time Track 111B, original/current Group 111, factory branch `mmm/2b29138f`. Card introduced by `64339f2` (PR #275). Plan SHA-256 `85b258f4fc5ca174953c9aff1b6671dac1cd53c353502bcac9ad8c89bcb56b36` (the owner, 2026-11-06). PATCH release.
- Closure evidence: the PR's completion matrix records 13 of 13 VERIFIED (AC1 to AC7, T1 to T6), none partial, missing or deferred; caller-attested full `./bin/check` 11,568 passed, 32 skipped. One test gap went to the inbox (a complete Grok row with cache writes) and was deferred at the 2026-11-06 record pass.
- Delivered: a local pricing override for a Grok card now prices every id that aliases to that card under both ids' date gates, an exact-id override still wins, and the Grok row keeps its `≥` floor and long-context cause detail while an override is active; an override that changes the base rates hides the unsupported "at most" ceiling.

### Track 111A: Sync Grok Build memory between machines ✓ Shipped (v1.12.18)
_id: wi-a3f887_

- 2026-11-06 (UTC 2026-11-07): merged [PR #277](https://github.com/kbitz/mind-meld/pull/277) (commit `065e9cb0c1a1135c65ab42c3f9197eef6757abeb`); verified land-time Track 111A, original/current Group 111, factory branch `mmm/3b48ea48`. Card introduced by `106b7a0` (PR #270). Plan SHA-256 `935ee32d71f079dafd63dc07afdeb74144dd2002e942f8f63e803678aafd98a1`, amended by two owner scope decisions from the live checks on Grok Build 1.0.77 (the owner, 2026-11-06): no-origin repositories and non-repository folders reach other machines only as inert copies ("go ahead"), and only topics sync, so observation sync and cross-machine Dream adoption were removed from scope ("1"). docs/SPEC.md records both as of the 2026-11-06 amendment. PATCH release.
- Closure evidence: the [PR's receipt](https://github.com/kbitz/mind-meld/pull/277#issuecomment-6701088637) records 24 of 24 in-scope matrix rows VERIFIED against the amended scope, none pending or deferred, including the recorded root-stat test gap (C6) and the live topic evidence in `docs/designs/host-parity.md`; caller-attested full `./bin/check` 11,654 passed, 32 skipped. Its documentation audit was accepted with the owner's named exception that docs/SPEC.md stay untouched in that PR and be corrected in the next record PR.
- Delivered: with the grok source enabled, `mm` syncs Grok Build's memory topic Markdown (`memory-v2/global/topics/` and each `memory-v2/workspaces/<scope>/topics/`) under Grok's own remote-derived scope names; observations, `MEMORY.md`, SQLite files and `archive/` stay local; topic updates, deletions, conflicts and recovery follow the usual rules, and README documents enabling Grok memory per machine and the `/flush`, `/dream`, `mm push` handoff.

## Individual Track history
_tombstone: 112_

### Track 112A: Scrub the owner's machine hostnames from the public repository ✓ Shipped (v1.12.19)
_id: wi-3f4330_

- 2026-11-07: merged [PR #281](https://github.com/kbitz/mind-meld/pull/281) (commit `ffbfaa77867c4e9ddb59697a20a128ccc6d0e217`); verified land-time Track 112A, factory item `aacb33eb`, branch `mmm/aacb33eb`. An out-of-roadmap Track: it was never on a card, and the owner's instruction authorized it directly (the owner, 2026-11-06: "yes, they need to be scrubbed -- that's not great"); manager Ephesus 9 ran it. Its ID is the first free integer after shipped history. Plan SHA-256 `9c287464613ff805da466a7311d4c2ca6ea1f7152ed2bacd72b976a532198831`. PATCH release.
- Closure evidence: the PR's completion matrix records 11 of 11 VERIFIED (AC1 to AC7, T1 to T4) with one explicit deferral: the release script refuses a head that already changes CHANGELOG.md, so the CHANGELOG half of AC1, AC3, AC6, T3 and T4 moved to the 2026-11-07 record PR, which applies the manager's saved CHANGELOG patch. Caller-attested full `./bin/check` 11,654 passed, 32 skipped; outside the deferred CHANGELOG the hostname search printed nothing.
- Delivered: documentation, test fixtures and one helper docstring use neutral machine names (`mac-a`, `mac-b` and the like) in place of the owner's machine hostnames, with every distinct name still distinct and no behavior change; the record PR gives old CHANGELOG entries neutral placeholders that keep each entry's meaning. Past commits still contain the hostnames; rewriting history is deferred in docs/roadmap-future.md.

## Individual Track history
_tombstone: 93_

### Track 93A: Write the cutover runbook and the Syncthing documentation ✓ Shipped (v1.12.20)
_id: wi-1fc3d8_

- 2026-11-07: merged [PR #280](https://github.com/kbitz/mind-meld/pull/280) (commit `fd23f2500711e85245a62b32633b1babbf4c5691`); verified land-time Track 93A, original/current Group 93, factory branch `mmm/394439aa`. Card introduced by `98af0f1` (PR #228, 2026-10-23) and amended by later regenerations under the same ID. Plan SHA-256 `4609e0c63c10c18e30b266618d3ea20f4e1ff8cc4875b9b0f16fc1f0ed2adbad`. PATCH release.
- Closure evidence: the PR's completion matrix records 17 of 17 VERIFIED (G1, G2, AC1a to AC12, C1), with no deferrals or unresolved rows; caller-attested full `./bin/check` 11,655 passed, 32 skipped, and the observed final pregate passed 6,598 selected tests. The card's owner checks (Track 91A's deletion and recovery recipe, Track 92A's live Syncthing checks) are written into the runbook as owner steps; running them is the owner's cutover, outside this Track's acceptance.
- Delivered: README's onboarding for macOS and Arch-based Linux with the bootstrap script, pairing and the five Syncthing folder options, an optional isolated rehearsal, and the nine-step role-named cutover runbook (update, push and stop hooks, copy the store out of iCloud Drive, switch `storage.path`, the per-machine `.stignore` rule, Linux joins one at a time, the owner checks, retiring a dead machine, and deleting the iCloud folder last after convergence); AGENTS.md, root SPEC.md and the sync and init invariants describe the Syncthing folder; package metadata names Syncthing; `tests/test_version.py` fails when `VERSION` and `pyproject.toml` differ.

## Individual Track history
_tombstone: 113, 114, 115, 116_

### Track 113A: Sync gstack-extend's per-host run history ✓ Shipped (v1.12.21)
_id: wi-2b0ab4_

- 2026-11-07: merged [PR #284](https://github.com/kbitz/mind-meld/pull/284) (commit `d4a104ba0d3aad70e93500ae2f7481493d0d0afa`); verified land-time Track 113A, original/current Group 113, factory branch `mmm/ec2ff4e3`. Card placed by the 2026-11-07 regeneration (`569777c`, PR #283) from the manager's launch card. Plan SHA-256 `1b17d909454cb7c52187c65860949b39bf639399213e4d28349e023b23cb57b2`. PATCH release.
- Closure evidence: the PR's completion matrix (SHA-256 `4aa6144b7b66449d1f48cc8c6c8034c72f194c4a6c02818de47af14516b60e12`) records all eight acceptance items VERIFIED, no user-deferred scope and nothing unresolved. One test gap went to the inbox (unrecognized migration directory shapes), deferred to Future by the next regeneration.
- Delivered: the default `gstack-extend` source syncs `analytics/stage-runs/*.jsonl` (one file per machine) alongside `projects/**`; the historical `analytics/stage-runs.jsonl`, other analytics files and symlinks stay local; `mm migrate-config` adds the path to old-default entries and preserves custom directories and explicit allowlists; README and the sync invariants document the boundary.

### Track 114A: Remove `mm cursor-agent`, Cursor's hook command and Cursor usage consent ✓ Shipped (v1.12.22)
_id: wi-3d6dfc_

- 2026-11-07: merged [PR #285](https://github.com/kbitz/mind-meld/pull/285) (commit `4b36180e46e055421914231aff9ef41a2135a015`); verified land-time Track 114A, original/current Group 114, factory branch `mmm/f6e65ebe`. Card placed by the 2026-11-07 regeneration (`569777c`, PR #283). Plan SHA-256 `65e57f8164726f0577b441f64bae7189e8f8179bf8892962e88b45de61dadd4a`. PATCH release.
- Closure evidence: the PR's completion matrix records 16 of 16 VERIFIED, none partial, missing, unverifiable or deferred, including the recorded test gap "reconfigure re-enrolls disabled Grok". Three review leftovers went to the inbox for Tracks 115A and 116A.
- Delivered: `mm cursor-agent`, the hidden `mm capture-cursor-usage` hook command and the `cursor` source alias are gone; a leftover `[retro] cursor_host_usage` key loads without error and selects no usage reader; `mm status`, `mm diag` and every capture path stop reporting Cursor; README's Upgrading note tells the owner to delete mm's stop hook from `~/.cursor/hooks.json` and the legacy key.

### Track 115A: Remove the Cursor usage reader ✓ Shipped (v1.12.23)
_id: wi-a9b097_

- 2026-11-07: merged [PR #286](https://github.com/kbitz/mind-meld/pull/286) (commit `488094e6172547a9e74bb8e504cc19366b2b5b4a`); verified land-time Track 115A, original/current Group 115, factory branch `mmm/b5023320`. Card placed by the 2026-11-07 regeneration (`569777c`, PR #283). Plan SHA-256 `a2ccf84d9416e17206110e757c7f46d7f7f198bbf5d00dd1516fc8b57c290d36`. PATCH release.
- Closure evidence: the PR's completion matrix records 19 of 19 VERIFIED (criteria 1 to 12, T1 to T7), none partial, missing, unverifiable or deferred; caller-attested full `./bin/check` 11,269 passed, 32 skipped. The plan kept the git push cursor's hold and coverage warnings, which the card had misnamed as Cursor symbols (criterion 3). Two test gaps went to the inbox.
- Delivered: the Cursor reader, its SQLite adapter, hook editor, spool, caches, registry entries, diagnostics and fixtures are gone; Codex, Grok Build, Muse and Antigravity readers remain; older published Cursor rows keep their totals and render with the generic retired-reader label; the recorded test gap "Grok diagnostic unknown-state branches" has its tests.

### Track 116A: Remove Cursor from git-root discovery, pricing provenance and retro-fleet ✓ Shipped (v1.12.24)
_id: wi-b9ed4d_

- 2026-11-07 (UTC 2026-11-08): merged [PR #287](https://github.com/kbitz/mind-meld/pull/287) (commit `7ea2cc0660b80d8b04feac17e703447da043cdd4`); verified land-time Track 116A, original/current Group 116, factory branch `mmm/fc43e378`. Card placed by the 2026-11-07 regeneration (`569777c`, PR #283); the inbox item "Cursor leftovers after Track 114A" was added to it by the next regeneration (PR #288) and drained by this Track. Plan SHA-256 `15b39ea8e2fa2960c811941611737576cf10f4c2588a6be34592c4defbf11efe`. PATCH release.
- Closure evidence: the PR's completion matrix records 15 of 17 rows VERIFIED (C1 to C6, C8 to C10 and T1 to T6), with C7 and T7, the full suite, awaiting the external gate; `./bin/check` then passed on the release head `cb1527a9c358`, which covers them. The review stopped at its cycle cap and was released under the capped-release rule with the owner's go ("1a"), all findings fixed and nothing unresolved. No test gap recorded.
- Delivered: git-root discovery no longer reads Cursor's ACP sessions or Conductor's Cursor store, and the legacy `[retro] cursor_host_usage` key has no reader left; Grok pricing cites xAI rather than Cursor, and `MM_HEALTH.pricing` drops the Cursor fields; retro-fleet and its SKILL.md drop Cursor and the ACP gap note, and the no-reader note names `codex`, `grok`, `muse` and `agy`; invariants, the host-parity design and README match.

## Individual Track history
_tombstone: 117, 118, 119, 120_

### Track 117A: Detect Syncthing's default configuration and give mm a Syncthing writer ✓ Shipped (v1.12.25)
_id: wi-48f2e1_

- 2026-11-08: merged [PR #289](https://github.com/kbitz/mind-meld/pull/289) (commit `3a76b91fb9a37986ebb18e561a64372c32071cbb`); verified land-time Track 117A, original/current Group 117, factory branch `mmm/347df673`. Card placed by the 2026-11-07 regeneration (`3f0210f`, PR #288). Plan SHA-256 `52dda58dee9c54452631722626a233182ec4a64401a2294580a3cdfb22439b69`. PATCH release.
- Closure evidence: the PR records the full review and repair chain with no unresolved demonstrated defect, caller-attested full suite 11,357 passed (31 skipped), and the one Greptile finding (malformed folder device lists) fixed; three optional writer test gaps went to the inbox. Recorded as shipped by the 2026-11-08 cleanup regeneration on the owner's instruction.
- Delivered: `syncthing.py` classifies a configuration as default or pre-existing over REST or offline XML and gains a writer limited to O2's operations, gated on mm's record that it manages Syncthing on this machine; the existing read-only functions are unchanged; the sync invariants and routing rows state the writer's limits.

### Track 118A: Set Syncthing up from the bootstrap script and `mm init` on a default configuration ✓ Shipped (v1.12.26)
_id: wi-612a4c_

- 2026-11-08: merged [PR #291](https://github.com/kbitz/mind-meld/pull/291) (commit `92d27634f60bf11dee7bea3eb0f607f7dc615780`); verified land-time Track 118A, original/current Group 118, factory branch `mmm/c58912d3`. Card placed by the 2026-11-07 regeneration (`3f0210f`, PR #288). Plan SHA-256 `007ad7b8cbccaff7cd711f6c9bae94f10fd0496553182fb1cee8ada0581fa952` (AC1 to AC16, T1 to T8). PATCH release.
- Closure evidence: the PR reports managed setup, safety corrections, review, documentation and verification complete, with no demonstrated defect deferred; the Greptile finding (exact-folder option bypass) fixed with regression cases; six optional test gaps went to the inbox. Recorded as shipped by the 2026-11-08 cleanup regeneration on the owner's instruction.
- Delivered: on a default Syncthing configuration `mm init --new-fleet` creates the shared folder with mm's options and a joining `mm init` pairs with one pasted fleet device ID as introducer, accepts the fleet folder and prints this machine's device ID for approval; setup is saved while a join waits and recovers from partial steps; a pre-existing configuration gets the README guide and no Syncthing write; the bootstrap script starts Syncthing at login only on a default configuration.

### Track 119A: Move `mm devices` into its own module, then approve a joining machine with `mm devices approve <device-id>` ✓ Shipped (v1.12.28)
_id: wi-4031f6_

- 2026-11-08: merged [PR #292](https://github.com/kbitz/mind-meld/pull/292) (commit `0dad4337f97ebf67453d37f704a3a310d7187f24`); verified land-time Track 119A, original/current Group 119, factory branch `mmm/999957e9`. Card placed by the 2026-11-07 regeneration (`3f0210f`, PR #288). Plan revision 2 SHA-256 `d7e8d30f156fbf8c3bdd0e9f51b66c806a39f1b7d1bc860298ae464f581462aa`. PATCH release.
- Closure evidence: the PR's completion matrix records 23 of 23 VERIFIED (C1 to C17, T1 to T5 and the C13 plan check), none partial, missing, unverifiable or deferred; unresolved: none. Two review deferrals and recorded test gaps went to the inbox. Recorded as shipped by the 2026-11-08 cleanup regeneration on the owner's instruction.
- Delivered: the `mm devices` body moved byte for byte to `devicesflow.py` behind a contract test, then `mm devices approve <device-id>` accepts only an exact pending match, shares the fleet folder and marks the device introducer; malformed, non-pending and near-match IDs change nothing (exit 1) and a repeat reports already approved (exit 0).

### Track 120A: Replace the cutover runbook with the per-machine move, and prove a move loses no file ✓ Shipped (v1.12.29)
_id: wi-4238ff_

- 2026-11-08: merged [PR #294](https://github.com/kbitz/mind-meld/pull/294) (commit `5eba9e4a0e0ab1ee8a6c760e5a001a6fe16e1c96`); verified land-time Track 120A, original/current Group 120, factory branch `mmm/aa7576f8`. Card placed by the 2026-11-07 regeneration (`3f0210f`, PR #288). Plan SHA-256 `01156ca2f4b9475d4dca21577d41f340355ff3ade9bacee5631f013549db17a1`. PATCH release.
- Closure evidence: the PR's completion matrix records 13 of 13 VERIFIED, none partial, missing, unverifiable or deferred; Greptile 0 actionable findings; caller-attested full suite 8,875 passed (30 skipped). Recorded as shipped by the 2026-11-08 cleanup regeneration on the owner's instruction.
- Delivered: README's cutover runbook is replaced by a per-machine move section; AGENTS.md and root SPEC.md stop calling iCloud Drive the pre-cutover path; `tests/test_move_join.py` proves a machine with prior-store state joins a fresh fleet without losing a local file, including files excluded from its share.

## Individual Track history
_tombstone: 122_

### Track 122A: Replace personal identifiers in the tree with placeholders, and stop defaulting the device name to the hostname ✓ Shipped (v1.12.30)
_id: wi-fe41dd_

- 2026-11-09: merged [PR #298](https://github.com/kbitz/mind-meld/pull/298) (commit `92bdb49af8884d636985850baac1912b439d2d62`); verified land-time Track 122A, original/current Group 122, factory branch `mmm/8ee9ceab`. Card placed by the 2026-11-08 regeneration (`cf2e127`, PR #296). Plan SHA-256 `6783e11788a108363a3ad733c2810e2df5e6733bdbdebfd37dc452bb57901f68`. PATCH release (PROGRESS.md dates the v1.12.30 row 2026-11-08).
- Scope reductions, both attributable: the owner dropped the card's device-name change on 2026-11-09 ("why not default to the device's existing hostname (and give you the option to accept or change)?"), so `initflow._default_device_name` still returns the hostname and the card's acceptance for it (the no-hostname default, its test and the init-devices and README wording) was not delivered; and the PR's scope override deferred the CHANGELOG portions of the scrub to a docs-only PR, which landed as PR #299 (`98a9131`).
- Closure evidence: the PR's completion matrix records every other obligation VERIFIED (the placeholder substitutions with test meaning preserved, LICENSE, `pyproject.toml` and PROGRESS.md `## Acceptance` left untouched, six init integration tests) and the two reductions above as deferred by the owner; caller-attested full suite 8,887 passed (30 skipped). Recorded as shipped by the 2026-11-09 regeneration (PR #300) on the manager's instruction; verified at `98a9131` that `_default_device_name` is unchanged and `tests/test_initflow.py` carries the added cases.
- Delivered: source examples, fixtures, tests, docs, history records and the approval file use placeholders in place of the owner's personal identifiers; six `mm init` Syncthing setup paths (twelve cases) have integration tests that pin their stops and the absence of writes; six recorded test gaps closed.

## Individual Track history
_tombstone: 123, 124, 127_

### Track 123B: Read the Antigravity step type that refuses its usage reader ✓ Shipped (v1.12.31)
_id: wi-2f6802_

- 2026-11-10: merged [PR #304](https://github.com/kbitz/mind-meld/pull/304) (commit `0880fff2cb40a890f8391501e6764569f236229e`); verified land-time Track 123B, original/current Group 123, factory branch `mmm/38593a3b`. Card placed by the 2026-11-09 promotion (`409998d`, PR #301). Plan SHA-256 `5f00e83bdf0f37b53d023c75be61f9a7dd700748b048d7863b408ea4136c083b`. PATCH release.
- Closure evidence: the review receipt's completion matrix records all 12 preparation obligations VERIFIED, no user deferrals; caller-attested full suite 8,897 passed (30 skipped). Recorded as shipped by the 2026-11-10 regeneration.
- Delivered: Antigravity usage counts step 23 and refreshes from older censuses; one cross-type deduplication test gap went to Future.

### Track 123A: Make the bootstrap upgrade an outdated mm and keep Syncthing starting at login ✓ Shipped (v1.12.32)
_id: wi-78d359_

- 2026-11-10: merged [PR #305](https://github.com/kbitz/mind-meld/pull/305) (commit `b6c45540a5d8e2b6eed50c54d501f64bb89522a0`); verified land-time Track 123A, original/current Group 123, factory branch `mmm/ae578399`. Card placed by the 2026-11-09 promotion (`409998d`, PR #301). Plan SHA-256 `d1463d621361f48f6134ad9b6a6bfe98de72cbc04f6e4ce3487fed6827162036`. PATCH release.
- Closure evidence: the review receipt's completion matrix records 22 obligations VERIFIED and one DEFERRED BY USER: the plan's live check on a Mac (M1), which the owner waived on 2026-11-10 ("Waive it for now, we have one more Mac to add to the fleet eventually, so we can test then"), to run the next time a Mac joins the fleet through bootstrap. Every card acceptance criterion (1 to 8) is VERIFIED. Recorded as shipped by the 2026-11-10 regeneration.
- Delivered: bootstrap upgrades an outdated mm before checking Syncthing and registers a running default Syncthing for login without launching another instance; two bootstrap test gaps went to Future.

### Track 124A: Let an attended push finish its capture scans within a cap, and stop the recapture advice from looping ✓ Shipped (v1.12.33)
_id: wi-698904_

- 2026-11-10: merged [PR #306](https://github.com/kbitz/mind-meld/pull/306) (commit `987f78a83eb9ce17d1a03dd5356b1fd29d9c75da`); verified land-time Track 124A (named in the PR body), original/current Group 124, factory branch `mmm/4dbde89e`. Card placed by the 2026-11-09 promotion (`409998d`, PR #301). Plan SHA-256 `2fe33f2f1058d84000e90e6cfda32373a5c3cc13dc049e7d7bfdc07f69492c2b`. PATCH release.
- Closure evidence: the final completion matrix records 10 acceptance rows VERIFIED, none partial, missing, unverifiable or deferred; manual testing not required. The PR leaves the quiet-output checkpoint unclaimed and `docs/SPEC.md` unedited, as criterion 7 requires. Recorded as shipped by the 2026-11-10 regeneration.
- Delivered: attended `mm push` finishes capture within `[retro] attended_capture_cap_ms` (default 30,000 ms) with no new flag; a reproduced slow-Git recapture advice loop clears; one config-combination test gap went to Track 131A.

### Track 127A: Keep gstack's generated Codex install out of sync, and let a managed join wait for the key header ✓ Shipped (v1.12.35)
_id: wi-86be01_

- 2026-11-11: merged [PR #308](https://github.com/kbitz/mind-meld/pull/308) (commit `a6f3e73c47c38cad101b21ef4b62aa39fa210e81`); verified land-time Track 127A, original/current Group 127, factory branch `mmm/316ac594`. Card placed by the 2026-11-09 promotion (`409998d`, PR #301). Plan SHA-256 `466145df42de1d9a4e2810e15f925e815dc14fd4301486aa51a9697c88457ce5`. PATCH release (PROGRESS.md dates the v1.12.35 row 2026-11-10).
- Closure evidence: the review receipt's completion matrix records 13 obligations VERIFIED, none partial, missing, unverifiable or deferred by the user. It landed before Tracks 125A and 126A, which its `_blocked-by: Track 126A` had ordered for collision only. Recorded as shipped by the 2026-11-10 regeneration.
- Delivered: a joining machine no longer copies gstack's generated Codex install (`skills/gstack/`) from peers, and a managed `mm init` waits for the key header after accepting the fleet; four managed-join test gaps went to Track 130B.

## Individual Track history

_tombstone: 125, 128, 129, 130, 131_

### Track 125A: Resume stopped scans, show progress, and word a deadline stop "catching up (N left)" on the push and in status ✓ Shipped (v1.12.36)
_id: wi-4a88c9_
- 2026-11-11: merged PR #310 (`9778834`); verified land-time Track 125A, original Group 125. Introduction/lineage: 2026-11-10 plan at `a198f69` (125A introduced in 2026-11-09 plan at `409998d`; 131A relabeled from 126A on 2026-11-10).
- Approved-scope evidence: merged PR review/prep receipt and ship receipt, merged implementation/tests and release row; full portable check passed at release head. Resumable capture, delayed measured progress, catch-up push/status and saved-run advice; review fixed consent and display race defects.

### Track 129B: Name the shared output style, and end push and pull with one line per thing that happened ✓ Shipped (v1.12.37)
_id: wi-ddcab2_
- 2026-11-11: merged PR #311 (`82652b2`); verified land-time Track 129B, original Group 129. Introduction/lineage: 2026-11-10 plan at `a198f69` (125A introduced in 2026-11-09 plan at `409998d`; 131A relabeled from 126A on 2026-11-10).
- Approved-scope evidence: merged PR review/prep receipt and ship receipt, merged implementation/tests and release row; full portable check passed at release head. Shared diagnostics and push/pull outcomes; usage suffix moved behind verbose/status. Quiet-output checkpoint remains owner-unaccepted.

### Track 128A: Price the Claude 5.5 models and keep an extrapolated rate out of the retro's `≥` floor ✓ Shipped (v1.12.38)
_id: wi-d2ac9d_
- 2026-11-11: merged PR #312 (`70b02b5`); verified land-time Track 128A, original Group 128. Introduction/lineage: 2026-11-10 plan at `a198f69` (125A introduced in 2026-11-09 plan at `409998d`; 131A relabeled from 126A on 2026-11-10).
- Approved-scope evidence: merged PR review/prep receipt and ship receipt, merged implementation/tests and release row; full portable check passed at release head. Claude 5.5 cards, honest priced floors and save confirmations. Owner accepted standard-rate Haiku card with long-context tier limitation deferred.

### Track 129A: Name the machine in the retro's floor causes and peer remedy, and classify version-prefixed commits ✓ Shipped (v1.12.39)
_id: wi-63b469_
- 2026-11-12: merged PR #313 (`11f20cc`); verified land-time Track 129A, original Group 129. Introduction/lineage: 2026-11-10 plan at `a198f69` (125A introduced in 2026-11-09 plan at `409998d`; 131A relabeled from 126A on 2026-11-10).
- Approved-scope evidence: merged PR review/prep receipt and ship receipt, merged implementation/tests and release row; full portable check passed at release head. Named coverage causes, peer-version remedy gates and version-prefixed commit classification; real corpus reclassified 40 commits. Follow-up wording defects are new Track 132C.

### Track 130A: Give push, pull and update one progress display, and show an update that runs during a push or pull ✓ Shipped (v1.12.40)
_id: wi-a1ec05_
- 2026-11-12: merged PR #315 (`9025dd9`); verified land-time Track 130A, original Group 130. Introduction/lineage: 2026-11-10 plan at `a198f69` (125A introduced in 2026-11-09 plan at `409998d`; 131A relabeled from 126A on 2026-11-10).
- Approved-scope evidence: merged PR review/prep receipt and ship receipt, merged implementation/tests and release row; full portable check passed at release head. Shared push/pull/update transient progress, foreground attended updates and deferred update outcomes.

### Track 130B: Bring init, devices, sources, conflicts and resolve, and pull's own warnings, to the shared style ✓ Shipped (v1.12.41)
_id: wi-2fad78_
- 2026-11-12: merged PR #314 (`94b3e25`); verified land-time Track 130B, original Group 130. Introduction/lineage: 2026-11-10 plan at `a198f69` (125A introduced in 2026-11-09 plan at `409998d`; 131A relabeled from 126A on 2026-11-10).
- Approved-scope evidence: merged PR review/prep receipt and ship receipt, merged implementation/tests and release row; full portable check passed at release head. Setup/source/resolve outcomes, pull stderr diagnostics and all four managed-join test cases. Approved scope excluded empty CLI outcomes (now 134A); pre-existing settlement defect is 132D.

### Track 131A: Carry a reader's progress to the retro and word it "catching up (N left)" in `MM_HEALTH` ✓ Shipped (v1.12.42)
_id: wi-4475c9_
- 2026-11-13: merged PR #316 (`bbbe943`); verified land-time Track 131A, original Group 131. Introduction/lineage: 2026-11-10 plan at `a198f69` (125A introduced in 2026-11-09 plan at `409998d`; 131A relabeled from 126A on 2026-11-10).
- Approved-scope evidence: merged PR review/prep receipt and ship receipt, merged implementation/tests and release row; full portable check passed at release head. Additive reader/Git progress, fleet catching-up wording and legacy fallback; attended-cap precedence test included. Historical abort accounting preserved by approved scope.

## Individual Track history

_tombstone: 133, 134_

### Track 132A: Keep recapture's own push quiet about nested repositories, and give the push and status the same Antigravity advice ✓ Shipped (v1.12.43)
_id: wi-cc1ff5_
- 2026-11-13: merged [PR #318](https://github.com/kbitz/mind-meld/pull/318) (commit `3b84432d21c6869215907488a56ce28958fa3049`); verified land-time Track 132A (named in the PR body), original Group 132, factory branch `mmm/ef28cccb`. Introduction/lineage: carded by the 2026-11-13 regeneration (`fb2ef59`, PR #317), declared active there.
- Approved-scope evidence: merged PR review/prep and ship receipts, merged implementation/tests and the v1.12.43 release row. Recapture's push prints no nested-repository notices; verbose push reads the cached upgrade view, so its Antigravity advice matches `mm status`. The remaining surfaces (autopush breadcrumb, diag, recapture's tail) and two test gaps went to the inbox and are now Track 135A.

### Track 133A: Bring status, gc, diff, log, recapture and the update notices to the shared style ✓ Shipped (v1.12.44)
_id: wi-a20782_
- 2026-11-13: merged [PR #319](https://github.com/kbitz/mind-meld/pull/319) (commit `c6a6335fb0614b00b67993ac21e631305d768a8f`); verified land-time Track 133A (named in the PR body), original Group 133, factory branch `mmm/6fd9bd47`. Introduction/lineage: carded by the 2026-11-10 regeneration (`a198f69`), relabeled 133A by the 2026-11-13 regeneration (`fb2ef59`).
- Approved-scope evidence: merged PR review/prep and ship receipts, merged implementation/tests and the v1.12.44 release row. gc, diff and recapture moved to `gcflow.py`, `diffflow.py` and `recaptureflow.py`; the shared `outputstyle.py` leaf; `Gc:` and `Recapture:` outcome lines; both recorded test gaps (deferred update stream failures, zero pending capture) closed. Two pre-existing issues and two test gaps went to the inbox (gc's kept copies and recapture's inner block are now Tracks 136A and 135A; the diff gaps are deferred).

### Track 132E: Wait for the detached pipx test child to finish writing ✓ Shipped (v1.12.45)
_id: wi-547c99_
- 2026-11-14: merged [PR #320](https://github.com/kbitz/mind-meld/pull/320) (commit `a45e3c438c426bd0b58feda5f07e7f25b6a18d61`); verified land-time Track 132E (named in the PR body), original Group 132, factory branch `mmm/d2f93b78`. Introduction/lineage: carded by the 2026-11-13 regeneration (`fb2ef59`).
- Approved-scope evidence: merged PR review/prep and ship receipts, merged test change and the v1.12.45 release row. The detached case parses complete JSON under the same 5 s deadline, keeps every subprocess-contract assertion and fails with path, last error, last text and `spawn.log`; test-only.

### Track 134A: Use shared outcomes when conflicts and resolve find nothing ✓ Shipped (v1.12.46)
_id: wi-57095f_
- 2026-11-14: merged [PR #322](https://github.com/kbitz/mind-meld/pull/322) (commit `6793b43e50c5d2ec3161180f4185807b44ac1e2c`); verified land-time Track 134A (named in the PR body), original Group 134, factory branch `mmm/dc4c6cab`. Introduction/lineage: carded by the 2026-11-13 regeneration (`fb2ef59`).
- Approved-scope evidence: merged PR review/prep and ship receipts, merged implementation/tests and the v1.12.46 release row. Empty `mm conflicts` and `mm resolve` print `Conflicts:` / `Resolve: no conflict files.`; on the developer's decision `mm resolve ""` fails like an unmatched path. Four pre-existing review findings and one test gap went to the inbox (two lines and the test gap are now Track 136A; the walk-all decision is deferred; two unobserved defects were killed).

### Track 132C: Name every old peer in retro recovery advice ✓ Shipped (v1.12.47)
_id: wi-e77a8b_
- 2026-11-14: merged [PR #323](https://github.com/kbitz/mind-meld/pull/323) (commit `888ada2b8bd80c5bbeab9769626469e02f75d0c1`); verified land-time Track 132C (named in the PR body), original Group 132, factory branch `mmm/6e947e30`. Introduction/lineage: carded by the 2026-11-13 regeneration (`fb2ef59`).
- Approved-scope evidence: merged PR review/prep and ship receipts, merged implementation/tests and the v1.12.47 release row. Recovery advice names every peer below v0.14.17, including all-old; unidentified rejected rows get their own `mm push` advice; malformed registry inputs stay unknown. One test gap went to the inbox (deferred).

### Track 132D: Settle resolved conflicts before reporting to stdout ✓ Shipped (v1.12.48)
_id: wi-d4d801_
- 2026-11-15: merged [PR #324](https://github.com/kbitz/mind-meld/pull/324) (commit `c0158f0522bfdbcd40d3e385cbb7541fedfc8578`); verified land-time Track 132D (named in the PR body), original Group 132, factory branch `mmm/e01a68d2`. Introduction/lineage: carded by the 2026-11-13 regeneration (`fb2ef59`), declared active by the 2026-11-15 regeneration (PR #325).
- Approved-scope evidence: merged PR review/prep and ship receipts (release head `4a3ca6c`, full `./bin/check` passed there), merged implementation/tests and the v1.12.48 release row. Each completed choice is settled and counted before its outcome prints, and an `OSError` from that print (BrokenPipeError, EIO) skips neither (`TestResolveOutputFailureAfterMutation`); the nested Grok directory-link case is pinned (`test_skips_nested_symlinked_dir_inside_real_skills_dir`). Scope grew by the developer's decisions recorded in the PR: promotes never overwrite or follow a symlinked copy (ADV-3, D1, D2), a same-file pair is refused (D3) and `mm gc --conflicts` keeps it (D4); D5 backlogged the unreadable-copy advice. Twelve review entries went to the inbox and were drained by the 2026-11-15 follow-up regeneration.

## Individual Track history

_tombstone: 132_

### Track 132G: Keep the manifest property tests from failing on a loaded host ✓ Shipped (v1.12.49)
_id: wi-cc1d78_
- 2026-11-15: merged [PR #326](https://github.com/kbitz/mind-meld/pull/326) (commit `6ab7ab7284a84ce247341fe09f47ef99ac30e251`); verified land-time Track 132G (named in the PR body), original Group 132, factory branch `mmm/99dba031`. Introduction/lineage: carded by the 2026-11-15 regeneration (`54ab4cd`, PR #325) from that day's brief (encountered bug 2).
- Approved-scope evidence: merged PR review/prep and ship receipts (release head `5096b57`, full `./bin/check` passed there), the merged test change and the v1.12.49 release row. Every Hypothesis test in `tests/test_manifest_fuzz.py` inherits one file-local settings object (`deadline=None`, `HealthCheck.too_slow` suppressed) and keeps its own `max_examples`; no strategy, assertion or test changed (acceptance 1 to 3).

### Track 132F: Stop an empty `.git` directory from freezing a synced folder (gstack-extend run history stopped syncing) ✓ Shipped (v1.12.50)
_id: wi-72c7c9_
- 2026-11-15: merged [PR #327](https://github.com/kbitz/mind-meld/pull/327) (commit `3289de2fd7468cbe4a42f847cd9969243f3f73b5`); verified land-time Track 132F (named in the PR body), original Group 132, factory branch `mmm/631b9cf6`. Introduction/lineage: carded by the 2026-11-15 regeneration (`54ab4cd`, PR #325) from that day's brief (encountered bug 1).
- Approved-scope evidence: merged PR review/prep and ship receipts (release head `e89bb0f`, full `./bin/check` passed there), merged implementation/tests and the v1.12.50 release row. A `.git` directory counts as a nested checkout only when `lstat` finds `HEAD` in it, a `.git` file still counts, strict scans refuse a failed `HEAD` probe, fixtures build real markers through `tests.conftest.make_git_checkout`, and sync.md, README and SPEC.md state the rule; sync.md's resolution-ledger writers name only `(l)ocal`, `(r)emote` and `(m)erge`. Scope grew by an auto-chosen review fix recorded in the PR: push skips a `.git` path segment in any letter case. Two test gaps went to the inbox (deferred by the second 2026-11-15 regeneration).

## Individual Track history

_tombstone: 135, 136, 137, 138, 139, 140, 141, 142, 143, 144, 145, 146, 147, 148_

Recorded by the 2026-11-17 regeneration at `c55d103`. Identity for each Track comes from its factory item: the PR's head branch `mmm/<item>` matches the item the factory's advance records for that Track (`adv-<track>-*.json`) and its review-and-prep receipts name the Track; PR #330 also names Track 135A in its body. Scope evidence is the merged PR's review-and-prep and ship receipts, the merged content and the release row in docs/PROGRESS.md. The literal dead-symbol acceptance lines of Tracks 141A to 147A were re-grepped at `c55d103`: every named symbol is gone from `src/`, `tests/` and `docs/invariants/` except live, differently scoped names (`events._read_gitconfig_user_emails`, `pullflow._print_preflight_conflicts`, the retro aggregator's own `_parse_aware_ts`) and tests that assert absence or rejection.

### Track 135A: Quiet recapture's inner push, and give status, diag and recapture the push's Antigravity advice ✓ Shipped (v1.12.51)
_id: wi-5f367e_
- 2026-11-15: merged [PR #330](https://github.com/kbitz/mind-meld/pull/330) (commit `c10aafe01b13e7dab9a74d06d487411dae73fb85`); verified land-time Track 135A (named in the PR body), original Group 135, factory branch `mmm/1f4ea780`. Introduction/lineage: carded by the 2026-11-15 regeneration (`54ab4cd`, PR #325), declared active by the second 2026-11-15 regeneration (`bad70b7`, PR #329).
- Approved-scope evidence: recapture's inner push is quiet unless `-v`, with a held file shown as `Push: N files held.` before `Recapture:`; the autopush breadcrumb, `mm diag`'s last autorun and the recapture and init notices follow the cached upgrade view; README and the sync, events/retro and auto-upgrade invariants state the rules; v1.12.51 release row. Two test gaps and one base issue went to the inbox (the gaps are deferred; the base issue was killed by the 2026-11-17 regeneration as unobserved).

### Track 135B: Observe one automatic update on a real machine (Track 124B's post-merge check) ✓ Shipped
_id: wi-a12785_
- 2026-11-17: merged [PR #341](https://github.com/kbitz/mind-meld/pull/341) (commit `fa7f1c9e86882b5aa8c03f490e9c85377800a304`); verified land-time Track 135B, original Group 132 (as Track 132B), factory branch `mmm/49d7e2ab`. Introduction/lineage: carded as Track 132B by the 2026-11-13 regeneration (`fb2ef59`, PR #317), relabeled 135B by the second 2026-11-15 regeneration (`bad70b7`, PR #329). Documentation-only merge; no release version (VERSION stayed 1.12.61).
- Approved-scope evidence: docs/invariants/auto-upgrade.md records Track 124B's criterion 9 on `linux-a`: a plain attended `mm push` on 1.12.53 upgraded mm to 1.12.60 at its tail with no `mm update` (`auto-update.log` and the `upgrade-state.json` fields before and after). Scope amendment recorded in the merged text: the machine was seven releases behind, not one, and no `mm --version` or `mm status` output was captured; the developer accepted it as criterion 9's observation. Track 124B has no open obligation left.

### Track 135C: Warn on stderr for every pull apply failure, and recheck the file before the inline conflict prompt overwrites it ✓ Shipped (v1.12.52)
_id: wi-da09df_
- 2026-11-15: merged [PR #331](https://github.com/kbitz/mind-meld/pull/331) (commit `0e7ef2258a0a48ba3e7b0edb504c5714174715e9`); verified land-time Track 135C, original Group 135, factory branch `mmm/c448e589`. Introduction/lineage: carded by the second 2026-11-15 regeneration (`bad70b7`, PR #329) from /full-review findings C1 and C2.
- Approved-scope evidence: every pull apply failure prints one `mm: warning:` line with its cause in attended and automatic pulls; inline keep-remote and merge recheck the canonical file after the prompt, so a concurrent edit survives with the peer's copy beside it; the prefetch-publication and late tidy-flush test gaps have tests; invariants updated; v1.12.52 release row.

### Track 136A: Make gc's conflict reaper and the conflict commands' last two lines tell the truth in the shared style ✓ Shipped (v1.12.53)
_id: wi-223a85_
- 2026-11-16: merged [PR #332](https://github.com/kbitz/mind-meld/pull/332) (commit `fab4ef4266ad1bf5679672abbcf72c9d0a7f1775`); verified land-time Track 136A, original Group 136, factory branch `mmm/a5e88aa4`. Introduction/lineage: carded by the 2026-11-15 regeneration (`54ab4cd`, PR #325), kept as 136A by the second 2026-11-15 regeneration (`bad70b7`).
- Approved-scope evidence: `mm gc --conflicts` stops calling kept copies a failure and always prints its `Gc:` line; an unmatched `mm resolve` path ends with `Run: mm conflicts` and `mm conflicts` with `Run: mm resolve`; an unreadable same-file copy gets a repair chosen from the original; v1.12.53 release row. Three test gaps went to the inbox (deferred by the 2026-11-17 regeneration).

### Track 137A: Bring the migration, gc, backfill, init and source warnings to the shared style ✓ Shipped (v1.12.54)
_id: wi-e08729_
- 2026-11-16: merged [PR #333](https://github.com/kbitz/mind-meld/pull/333) (commit `37380a7d8b7092609da8617d5fe2b92f221cfba4`); verified land-time Track 137A, original Group 137, factory branch `mmm/609ffe81`. Introduction/lineage: carded by the second 2026-11-15 regeneration (`bad70b7`, PR #329).
- Approved-scope evidence: migration and maintenance warnings use the shared stderr forms, gc refusals put the fix command last, malformed-blob summaries move to stderr, source outcomes name the verb once; README notes the script impact; v1.12.54 release row.

### Track 138A: Bring mm update, mm log and the autorun breadcrumbs to the shared style ✓ Shipped (v1.12.56)
_id: wi-52c6fc_
- 2026-11-16: merged [PR #335](https://github.com/kbitz/mind-meld/pull/335) (commit `75680a27971aa72886d4a4b3fa41136cc593480a`); verified land-time Track 138A, original Group 138, factory branch `mmm/b042ec4e`. Introduction/lineage: carded by the second 2026-11-15 regeneration (`bad70b7`, PR #329).
- Approved-scope evidence: `mm update` success is an `Update:` line and its errors end with `Run:` fixes; `mm log`, the autorun breadcrumbs and `mm status` share the maintenance-failure phrase; v1.12.56 release row. One test gap went to the inbox (deferred by the 2026-11-17 regeneration).

### Track 138B: Give the Antigravity reader the shared failed-pass guard, and drop dead reader exceptions and fields ✓ Shipped (v1.12.55)
_id: wi-ef589c_
- 2026-11-16: merged [PR #334](https://github.com/kbitz/mind-meld/pull/334) (commit `abe26d889c3cc0c21506306a83513aecd8bc9923`); verified land-time Track 138B, original Group 138, factory branch `mmm/cc18ddfd`. Introduction/lineage: carded by the second 2026-11-15 regeneration (`bad70b7`, PR #329).
- Approved-scope evidence: an unchanged failed Antigravity pass skips its cache rewrite while keeping learned progress; `locked_json_durable_rmw`, `InvalidJsonCache` and `_utc_day` are gone (re-grepped at `c55d103`), with Grok's unread census field; v1.12.55 release row. Two test gaps went to the inbox (deferred by the 2026-11-17 regeneration).

### Track 139A: Keep one opt-in host set, one diagnostic sink and one host reader list ✓ Shipped (v1.12.57)
_id: wi-d705b5_
- 2026-11-16: merged [PR #336](https://github.com/kbitz/mind-meld/pull/336) (commit `4887e7cf16a1ca86e2b99eab1ecb8d5b53187757`); verified land-time Track 139A, original Group 139, factory branch `mmm/038ab664`. Introduction/lineage: carded by the second 2026-11-15 regeneration (`bad70b7`, PR #329).
- Approved-scope evidence: one opt-in host set, one diagnostic sink and `ACTIVE_HOST_READERS` gone (re-grepped at `c55d103`), with the plan-approved Codex count retry; invariant docs name the owners; v1.12.57 release row. Three test gaps went to the inbox (deferred by the 2026-11-17 regeneration).

### Track 140A: Print outcome lines through one helper, call the output builders directly, and record the leaf convention ✓ Shipped (v1.12.58)
_id: wi-a490eb_
- 2026-11-16: merged [PR #337](https://github.com/kbitz/mind-meld/pull/337) (commit `e3a3a3bec1225bfc9e354363cff95c6bb2c2a5aa`); verified land-time Track 140A, original Group 140, factory branch `mmm/f217399b`. Introduction/lineage: carded by the second 2026-11-15 regeneration (`bad70b7`, PR #329).
- Approved-scope evidence: one `core` printer that tolerates an `OSError` after completed work; no `console.print(core._outcome_line(` call and no `_error_line`, `_fix_line`, `_outcome_line` or `_fix_for` in `core` (re-grepped at `c55d103`); v1.12.58 release row. Two guard test gaps went to the inbox (deferred by the 2026-11-17 regeneration).

### Track 141A: Delete dead events, devices and storage helpers ✓ Shipped (v1.12.59)
_id: wi-a0c963_
- 2026-11-16: merged [PR #338](https://github.com/kbitz/mind-meld/pull/338) (commit `f4504023d3d8a0c03883fb46031e3c8a3f4856bc`); verified land-time Track 141A, original Group 141, factory branch `mmm/937b7cbf`. Introduction/lineage: carded by the second 2026-11-15 regeneration (`bad70b7`, PR #329).
- Approved-scope evidence: the named helpers are gone and device listing goes through the existing inventory with sanitized drop warnings; v1.12.59 release row.

### Track 142A: Delete dead pull and pull-plan helpers, and keep one content-hash check ✓ Shipped (v1.12.60)
_id: wi-4a3618_
- 2026-11-17: merged [PR #339](https://github.com/kbitz/mind-meld/pull/339) (commit `95cbae07348c432a31d7e9968d7ba47b6335db8a`); verified land-time Track 142A, original Group 142, factory branch `mmm/7ba84812`. Introduction/lineage: carded by the second 2026-11-15 regeneration (`bad70b7`, PR #329).
- Approved-scope evidence: the dead pull and planner helpers are gone, one lowercase SHA-256 shape check lives in the storage-key leaf, and the placed memory-index tidy-output test gap has tests; v1.12.60 release row.

### Track 143A: Delete dead history and spool helpers, and drop state.db's unread tables ✓ Shipped (v1.12.61)
_id: wi-42f75e_
- 2026-11-17: merged [PR #340](https://github.com/kbitz/mind-meld/pull/340) (commit `9573882317c2680aaae20b7b4cc11726586681eb`); verified land-time Track 143A, original Group 143, factory branch `mmm/06284e76`. Introduction/lineage: carded by the second 2026-11-15 regeneration (`bad70b7`, PR #329).
- Approved-scope evidence: the history and spool helpers are gone; migration 5 drops the three unread tables while keeping history, cursors and compatibility version 1 (the owner's "143A -- B, no bump" for schema compatibility); v1.12.61 release row. One test gap went to the inbox (deferred by the 2026-11-17 regeneration).

### Track 144A: Delete token-usage and skill-link compatibility leftovers ✓ Shipped (v1.12.62)
_id: wi-282514_
- 2026-11-17: merged [PR #343](https://github.com/kbitz/mind-meld/pull/343) (commit `a64f598fff21c05475ac877a2a8c042f983e7121`); verified land-time Track 144A, original Group 144, factory branch `mmm/5d20637c`. Introduction/lineage: carded by the second 2026-11-15 regeneration (`bad70b7`, PR #329).
- Approved-scope evidence: nine unused token-usage and skill-link symbols removed, tests moved to production APIs, invariant references updated; v1.12.62 release row.

### Track 145A: Retire `retro-fleet --no-save`, and delete retro, seen-sources and test-helper leftovers ✓ Shipped (v1.12.63)
_id: wi-c01a48_
- 2026-11-17: merged [PR #344](https://github.com/kbitz/mind-meld/pull/344) (commit `2442cb939d4b4640b50c552bd0589fb2aaa01f2f`); verified land-time Track 145A, original Group 145, factory branch `mmm/5822756d`. Introduction/lineage: carded by the second 2026-11-15 regeneration (`bad70b7`, PR #329).
- Approved-scope evidence: `--no-save` is rejected by both parsers (`tests/test_retro_fleet_cli.py`, `tests/test_retro_fleet_aggregator.py`) and README's Upgrading section gives the remedy; the retro, seen-sources and test leftovers are gone; v1.12.63 release row.

### Track 146A: Drop dead parameters and the test-only `anchor_pending`, and name the Track-named test files by topic ✓ Shipped (v1.12.64)
_id: wi-c97f8a_
- 2026-11-17: merged [PR #345](https://github.com/kbitz/mind-meld/pull/345) (commit `ad06efcd05a545cfd22ee9d5f47728f8798a63a0`); verified land-time Track 146A, original Group 146, factory branch `mmm/452eb1c1`. Introduction/lineage: carded by the second 2026-11-15 regeneration (`bad70b7`, PR #329).
- Approved-scope evidence: the ignored parameters and `anchor_pending` are gone (`tests/test_push_anchors.py` asserts its absence), no test file is named after a Track or review, quiet-mode recovery warnings are kept and both placed test gaps have tests; v1.12.64 release row.

### Track 147A: Delete cli's compatibility re-exports ✓ Shipped (v1.12.65)
_id: wi-4d8c6c_
- 2026-11-17: merged [PR #346](https://github.com/kbitz/mind-meld/pull/346) (commit `93bf5203a96448a1958a0802a6af6a4c0e77ecd2`); verified land-time Track 147A, original Group 147, factory branch `mmm/1fed90d5`. Introduction/lineage: carded by the second 2026-11-15 regeneration (`bad70b7`, PR #329).
- Approved-scope evidence: `cli.py` has no `noqa: F401` import and `_read_autorun_breadcrumbs` is gone (`tests/test_module_boundaries.py` guards both); tests reach names through their owning modules; v1.12.65 release row.

### Track 148A: Show a pending Syncthing join request in mm status and an attended mm pull ✓ Shipped (v1.12.66)
_id: wi-f2e9f0_
- 2026-11-17: merged [PR #347](https://github.com/kbitz/mind-meld/pull/347) (commit `c55d103c4360b99df303bce5fb2d77c40cdc2835`); verified land-time Track 148A, original Group 148, factory branch `mmm/75dc278f`. Introduction/lineage: carded by the 2026-11-17 inbox drain (`f87db09`, PR #342) on the developer's word on that PR.
- Approved-scope evidence: on a machine where mm manages Syncthing, `mm status` and an attended `mm pull` report pending join requests by count with the `mm devices approve` command; pending IDs and names stay unprinted; previews, automatic commands and owner-managed machines stay quiet; v1.12.66 release row. Three test gaps went to the inbox (deferred by the 2026-11-17 regeneration).

## Individual Track history

_tombstone: 149_

Recorded by the 2026-11-18 inbox drain at `6431854`. Identity: PR #350's body names Track 149A, and its head branch `mmm/2ddc7a0f` matches the factory item the factory's advance records for 149A (`adv-149a-2.json`). Scope evidence is the merged PR's review-and-prep and ship receipts, the merged content and the release row in docs/PROGRESS.md.

### Track 149A: Size autopush host reads from measured reads, print attended owner actions, and name machines rather than Macs ✓ Shipped (v1.12.67)
_id: wi-66a234_
- 2026-11-18: merged [PR #350](https://github.com/kbitz/mind-meld/pull/350) (commit `6431854452e48ed045dac5e53131b743a7dd499c`); verified land-time Track 149A, original Group 149, factory branch `mmm/2ddc7a0f`. Introduction/lineage: carded by the 2026-11-18 drain (`c4bb3d8`, PR #349) from that day's acceptance-check bugs on `mac-a` and `linux-a`.
- Approved-scope evidence: merged PR review/prep and ship receipts (release head `9fdf6fe`, full `./bin/check` passed there; CI passed on its rerun and on `main`), merged implementation/tests and the v1.12.67 release row. The autopush sweep default is 750 ms with a 250 ms later-reader grace (`config.DEFAULT_HOST_USAGE_AUTOPUSH_BUDGET_MS`, `events_tail.HOST_READER_GRACE_MS`), and `tests/test_host_usage_snapshot.py` completes the measured Codex 266 ms and Antigravity 153 ms reads under it; an attended push prints a recorded owner action as a `mm: notice:` line, and a held cursor whose run records automatic Git catch-up omits the recapture remedy (an auto-chosen review decision recorded in the PR); `rg -n "this Mac|other Macs|every Mac|another Mac" src/` finds only code comments and internal docstrings (re-grepped at `6431854`). Two test gaps went to the inbox (deferred by the 2026-11-18 drain).

## Individual Track history

_tombstone: 150_

Recorded by the 2026-11-18 regeneration at `8bf0020`. Identity: PR #352's body names Track 150A, and its head branch `mmm/73235cfa` is the factory item for 150A. Scope evidence is the merged PR's review-and-prep and ship receipts, the merged content and the release row in docs/PROGRESS.md.

### Track 150A: Make the `--affected` refresh test and the release check's grandchild-kill test deterministic ✓ Shipped (v1.12.68)
_id: wi-049fbf_
- 2026-11-18: merged [PR #352](https://github.com/kbitz/mind-meld/pull/352) (commit `8bf002047cf1b3c37b99cba6ad839f6f3f11308b`); verified land-time Track 150A, original Group 150, factory branch `mmm/73235cfa`. Introduction/lineage: carded by the 2026-11-18 inbox drain (`3e18673`, PR #351) from the two tests that failed intermittently that day.
- Approved-scope evidence: merged PR review/prep and ship receipts (release head `13cc848`, full `./bin/check` passed there), merged changes to `bin/_check.py`, `tests/test_bin_check.py` and `tests/test_upgrade.py` (plus a matching installer timeout test in `tests/test_self_update.py`), no change to `src/mind_meld/upgrade.py`, and the v1.12.68 release row. Four test gaps went to the inbox (deferred by this regeneration).

## Individual Track history

_tombstone: 151_

Recorded by the 2026-11-19 card run at `0bec1e4`. Identity: PR #354's body names Track 151B and PR #355's body names Track 151A; their head branches `mmm/206ebef1` and `mmm/19bf6e16` are the factory items for those Tracks. Scope evidence is each merged PR's review-and-prep and ship receipts, the merged content and the release rows in docs/PROGRESS.md.

### Track 151B: Merge older peer edits to line-merged files and name held edits in verbose pull output ✓ Shipped (v1.12.69)
_id: wi-e392a3_
- 2026-11-19: merged [PR #354](https://github.com/kbitz/mind-meld/pull/354) (commit `3d3f37095e77c53e7deb74bea29510330adf550e`); verified land-time Track 151B, original Group 151, factory branch `mmm/206ebef1`. Introduction/lineage: carded by the 2026-11-18 SPEC O2 amendment run (`4db36b7`, PR #353) from the held `.jsonl` edits on the newly joined `mac-c`.
- Approved-scope evidence: merged PR review/prep and ship receipts (release head `b195f40`, full `./bin/check` passed there; the PR body reports all 15 plan items verified), merged changes to `pullflow.py`, `pullplan.py`, their tests and docs/invariants/sync.md, and the v1.12.69 release row. An older peer edit to a `.jsonl` or `MEMORY.md` file built on the local version now merges by line union, and each pull line names its peer and source. Four test gaps went to the inbox.

### Track 151A: Join the fleet in one `mm init` run that waits for the approval and resumes with saved answers ✓ Shipped (v1.12.70)
_id: wi-fce3b3_
- 2026-11-19: merged [PR #355](https://github.com/kbitz/mind-meld/pull/355) (commit `0bec1e445c431a2517c1b7cd28395cb1062dc0fe`); verified land-time Track 151A, original Group 151, factory branch `mmm/19bf6e16`. Introduction/lineage: carded by the 2026-11-18 SPEC O2 amendment run (`4db36b7`, PR #353).
- Approved-scope evidence: merged PR review/prep and ship receipts (release head `b7c4db9`, full `./bin/check` passed there), merged changes to `initflow.py`, `config.py`, their tests, README, root SPEC.md and docs/invariants/init-devices.md, and the v1.12.70 release row. The introducer task's three-instance Syncthing 2.1.7 probe found that the joiner learns introduced devices only after it reconnects to the introducer; docs/invariants/init-devices.md records this and hands mesh convergence to Track 152A, as the card allowed. Six test gaps went to the inbox.

## Individual Track history

_tombstone: 152, 153_

Recorded by the 2026-11-19 regeneration at `13ae374`. Identity: PR #357's head branch `mmm/4244da2d` is the factory branch the 2026-11-19 card run's In Progress section declared for Track 152A, and PR #358's body names Track 153A from head branch `mmm/aec12ec6`. Scope evidence is each merged PR's review-and-prep and ship receipts (both `Unresolved: none recorded`), the approved plans they cite, the merged content and the release rows in docs/PROGRESS.md.

### Track 152A: Publish each machine's Syncthing device ID encrypted, and add knocking fleet devices on mm-managed machines ✓ Shipped (v1.12.71)
_id: wi-deb240_
- 2026-11-19: merged [PR #357](https://github.com/kbitz/mind-meld/pull/357) (commit `3904c1aec291a85b97a59fd1b1f663892f94e484`); verified land-time Track 152A, original Group 152, factory branch `mmm/4244da2d`. Introduction/lineage: carded by the 2026-11-18 SPEC O2 amendment run (`4db36b7`, PR #353); moved to In Progress by the 2026-11-19 card run (`47e6b1d`, PR #356).
- Approved-scope evidence: merged PR review/prep and ship receipts (prepared head `bd58492`, release head `236c0c7`, full `./bin/check` passed there), merged changes adding `meshflow.py` and `tests/test_mesh.py` and changing `devices.py`, `storage/keys.py`, `initflow.py`, `cli.py`, `syncthing.py`, `tests/test_devices_approve.py` (the never-auto-accept gate rewritten to the record rule, with alias, `from`-import and attribute-chain reach checks), README, root SPEC.md and docs/invariants/init-devices.md, and the v1.12.71 release row. Live fleet timing stays part of the owner's O2 acceptance check. Four test gaps went to the inbox.

### Track 153A: Give each machine mm sets up its mm device name in Syncthing, and count only join requests that still need approval ✓ Shipped (v1.12.72)
_id: wi-6c80ad_
- 2026-11-19: merged [PR #358](https://github.com/kbitz/mind-meld/pull/358) (commit `13ae3745834177b849fecdec3d6af84b269f1273`); verified land-time Track 153A, original Group 153, factory branch `mmm/aec12ec6`. Introduction/lineage: carded by the 2026-11-19 card run (`47e6b1d`, PR #356) from the developer's report that Syncthing named `mac-a` "Mac".
- Approved-scope evidence: merged PR review/prep and ship receipts (prepared head `53f6bc2`, release head `430e8c7`, full `./bin/check` passed there; the PR body reports all eight plan acceptance criteria verified, the card's six plus two the plan added), merged changes to `initflow.py`, `syncthing.py`, `meshflow.py`, `statusflow.py`, `pullflow.py`, `cli.py`, their tests, README and docs/invariants/init-devices.md, and the v1.12.72 release row. Syncthing's name propagation was checked against upstream source; live fleet validation stays part of the 2.0 checkpoint. Six test gaps went to the inbox.

## Individual Track history

_tombstone: 154, 155_

Recorded by the 2026-11-21 regeneration at `cf5edc0` (the cross-model memory `/project-spec` run). Identity: PR #362's head branch `mmm/0b1d7ffb` carries Track 154A's review evidence (its documentation audit is named `track154a`), and PROGRESS.md `## Acceptance` records the O2 join of `mac-b` "on PR #362's build (Track 154A)". Scope evidence is the merged PR's review, prep and ship receipts and the merged diff.

### Track 154A: Approve and retire fleet machines by name, make prompts consistent, explain join requests and keep Syncthing names current ✓ Shipped (v1.12.73)
_id: wi-fca371_
- 2026-11-21: merged [PR #362](https://github.com/kbitz/mind-meld/pull/362) (commit `cf5edc09c6ed282448b63494c39b0de2e395396b`); verified land-time Track 154A, original Group 154, factory branch `mmm/0b1d7ffb`. Introduction/lineage: carded by the 2026-11-20 card run (`ab86b98`, PR #360), with the developer's overrule of challenge (c) on that PR.
- Approved-scope evidence: the merged PR's review/prep and ship receipts (release head `876ab11`, full `./bin/check` passed there; external full portable suite 9,620 passed; one Greptile review with no actionable issue), a two-machine review confirming the one-run join, the retirement hold and eventual removal, and a live peer rename, and merged changes to `devicesflow.py`, `initflow.py`, `core.py`, `meshflow.py`, `syncthing.py`, `devices.py`, `storage/keys.py`, their tests, README, root SPEC.md and docs/SPEC.md O2 (criterion 11), with the v1.12.73 release row. Its review backlog's stale retirement-hold warning and init capture notices are carded as Track 156A by this regeneration.

### Track 155A: Keep edits made during `mm resolve`, keep repository paths off the synced git rows, and save an absolute new-fleet storage path ✓ Shipped (v1.12.74)
_id: wi-e62051_
- 2026-11-21: merged [PR #364](https://github.com/kbitz/mind-meld/pull/364) (commit `ee5741a398e614b24ceb6198ca3edc6dfea76f35`); verified land-time Track 155A, original Group 155, factory item `008f1cf4` on branch `mmm/008f1cf4`, declared to this regeneration by the Factory Manager. Introduction/lineage: carded by the 2026-11-20 deepsec card run (`1ba7fa1`, PR #361).
- Approved-scope evidence: the merged PR's review/prep and ship receipts (release head `8998c62`, `./bin/check` passed there; external full suite 9,662 passed; one Greptile review with its finding dispositioned; the coverage audit notes that the approved criteria have assertions), merged changes to `resolveflow.py`, `conflictmtime.py`, `events.py`, `events_tail.py`, `recaptureflow.py`, `initflow.py` and `pullflow.py`, their tests and docs/invariants/conflicts.md, events-retro.md and init-devices.md, and the v1.12.74 release row. Its 12 review items were drained into Future by this regeneration.

## Individual Track history

_tombstone: 156, 157, 158, 159, 160_

Recorded by the 2026-11-21 card run at `91fa6bf` (Codex memory folded into the `codex` source; affected-selection tests carded). Identity: the PR bodies of #366, #367, #368 and #370 name Tracks 156A, 156B, 157A and 159A; PR #369's and #371's factory plans carry the exact card titles of Tracks 158A and 160A, and the inbox test gaps filed from PR #369 cite "Track 158A coverage audit at `ccb3565`", a commit of that PR. All six were carded by the 2026-11-21 regeneration (`40c3bd4`, PR #365). Scope evidence is each merged PR's review, prep and ship receipts and the merged diff. Dates are UTC merge dates.

### Track 156A: Reinstall through pipx's uv backend, clear resolved removal waits from `mm status`, and keep init's capture notices out of its output ✓ Shipped (v1.12.75)
_id: wi-c36447_
- 2026-11-21: merged [PR #366](https://github.com/kbitz/mind-meld/pull/366) (commit `9671d2d97442f14adf1e14b82056c86ef4b8becf`); verified land-time Track 156A, original Group 156, factory branch `mmm/ad6882ad`.
- Approved-scope evidence: the merged PR's review/prep and ship receipts (release head `fc51203`, `./bin/check` passed there; external full suite 9,696 passed; one Greptile review with both findings dispositioned): pinned pipx reinstalls on the uv backend, resolved Syncthing removal waits cleared across commands, and init's routine capture notices kept for `mm status` and `mm diag`, with the v1.12.75 release row. The direct oversized and contended evidence-reader tests it filed are in Future.

### Track 156B: Qualify cross-model memory through qmd in isolated homes ✓ Shipped
_id: wi-df8f81_
- 2026-11-21: merged [PR #367](https://github.com/kbitz/mind-meld/pull/367) (commit `50802065c76e1b5d026e462e8977088569d4f44b`); verified land-time Track 156B, original Group 156, factory branch `mmm/d11e4316`. Documentation only, no release (it landed between v1.12.75 and v1.12.76).
- Approved-scope evidence: the merged PR's review/prep and ship receipts (head `40b5dc7`, `./bin/check` passed there; external full suite 9,696 passed): docs/designs/cross-model-memory.md records Q1 (cross-agent recall through qmd) and Q2 (both agents surfaced the seeded contradiction) as passed, and Q3 kept the default copy set, observed with Codex 0.171.0 in a fresh isolated home on Linux, handing the directory resolution to Track 157A.

### Track 157A: Publish each machine's Codex memory as per-machine copies ✓ Shipped (v1.12.76)
_id: wi-8c54b0_
- 2026-11-21: merged [PR #368](https://github.com/kbitz/mind-meld/pull/368) (commit `cd4439624bd126d888ec7f61d6b7226e2a58801b`); verified land-time Track 157A, original Group 157, factory branch `mmm/f5bb08f0`.
- Approved-scope evidence: the merged PR's review/prep and ship receipts (release head `385de2c`, `./bin/check` passed there; full suite 9,723 passed; one Greptile review, its finding fixed), which report all nine plan acceptance criteria verified: the opt-in `codex-memory` source, per-publisher copies under `~/.local/share/mind-meld/codex-memory/`, deletion propagation and retired-machine copies moved into 30-day recovery, with the v1.12.76 release row. Track 161A folds this source into `codex` on the developer's decision of 2026-11-22.

### Track 158A: Tell the owner when Syncthing is still delivering a peer's push instead of reporting nothing to pull ✓ Shipped (v1.12.77)
_id: wi-76d349_
- 2026-11-21: merged [PR #369](https://github.com/kbitz/mind-meld/pull/369) (commit `230fac57886ed4f93bf8a00260d258a87cb143a2`); verified land-time Track 158A, original Group 158, factory branch `mmm/83e2af03`.
- Approved-scope evidence: the merged PR's review/prep and ship receipts (release head `ff14ee9`, `./bin/check` passed there; full portable suite 9,768 passed; one Greptile review, its finding fixed): an attended terminal pull waits up to 15 s by default for Syncthing's delivery, `mm autopull` probes once and stays quiet, and `mm status` separates live delivery from the last hook observation, with README, root SPEC.md, docs/invariants/sync.md and the v1.12.77 release row.

### Track 159A: Keep one local qmd index over every provider's memory, refreshed after each sync ✓ Shipped (v1.12.78)
_id: wi-a9f66c_
- 2026-11-21: merged [PR #370](https://github.com/kbitz/mind-meld/pull/370) (commit `a0ae0122cb85f56ac976ee5e7906de143b884994`); verified land-time Track 159A, original Group 159, factory branch `mmm/2726e49b`.
- Approved-scope evidence: the merged PR's review/prep and ship receipts (release head `d2f2ba3`, `./bin/check` passed there; external full suite 9,785 passed; one Greptile review): the opt-in qmd index over enabled Claude, Grok Build, Muse and Codex sources and the per-machine copies, refreshed after completed syncs and detached from the hooks, `mm memory-index [on|off]`, the status line and the read-only diag view, with the v1.12.78 release row.

### Track 160A: Set up qmd and the memory index from bootstrap and `mm init`, and recommend the pointer line ✓ Shipped (v1.12.79)
_id: wi-9d1ec1_
- 2026-11-22: merged [PR #371](https://github.com/kbitz/mind-meld/pull/371) (commit `91fa6bf5195530190bbbc66fe265164022e3b39e`); verified land-time Track 160A, original Group 160, factory branch `mmm/799450fa`.
- Approved-scope evidence: the merged PR's review/prep and ship receipts (release head `f680cd7`, `./bin/check` passed there; full suite 9,825 passed; Greptile's one finding fixed in `2c95032`): bootstrap installs qmd when missing, `mm init` offers the index, the embeddings download and the pointer line, and a resumed join reuses the answers, with README, docs/invariants/init-devices.md and the v1.12.79 release row. Its review backlog (installer and init coverage, root SPEC.md's older init sequence) is in the PR body.

## Individual Track history

_tombstone: 161_

Tracks 161A and 161B were introduced in Group 161 by [PR #372](https://github.com/kbitz/mind-meld/pull/372) (`7c95e07`, 2026-11-22). No ID moves or active pins were declared.

### Track 161A: Sync Codex memory as part of the `codex` source, with no separate source or init question ✓ Shipped (v1.12.80)
_id: wi-5b7fe8_
- 2026-11-22: merged [PR #374](https://github.com/kbitz/mind-meld/pull/374) (`b74b3afe2c5a34c996615880885a8c2d47041f00`), land-time Track 161A, Group 161, branch `mmm/463d14ed`.
- Approved-scope evidence: the merged config, migration, source-command, init and two-device tests cover automatic publication and receipt, the existing wire keys and legacy peer data, migration without deletion records, and the single Codex source choice. The merged index test covers a Codex-only selection. The published README, SPEC and sync invariant explain the fold. The [review receipt](https://github.com/kbitz/mind-meld/pull/374#issuecomment-7075094071) records 9,852 portable passes; the ship receipt records a passing `./bin/check` at release head `274c25c27101`.

### Track 161B: Make the `--affected` selection tests deterministic under machine load ✓ Shipped (v1.12.81)
_id: wi-ef9385_
- 2026-11-22: merged [PR #373](https://github.com/kbitz/mind-meld/pull/373) (`301a4207d9a16f638bca03f420558eb5048f7dbc`), land-time Track 161B, Group 161, branch `mmm/47eeb539`.
- Approved-scope evidence: the merged runner and tests group nested checks on one worker by default, retain caller scheduling controls, strengthen the selection assertions with nested output and exit status, and cover worker crash reporting. The [review receipt](https://github.com/kbitz/mind-meld/pull/373#issuecomment-7080433720) records three 16-worker passes (9,858 passed and 30 skipped per run) with load averages and a passing serial runner check. The ship receipt records a passing `./bin/check` at release head `51a7514d9d6a`.
- The developer explicitly deferred the historical attribution in acceptance criteria 1 and 2 on 2026-11-22. The review injected a merge-base timeout and reproduced the assertion failures. The original logs leave the SIGKILL sender, worker disconnects and timeout attribution unresolved. The recurrence trigger is recorded in Future.

## Individual Track history

_tombstone: 162_

Tracks 162A and 162B were introduced in Group 162 by [PR #375](https://github.com/kbitz/mind-meld/pull/375) (`5d2a063`, 2026-11-22). No ID moves or active pins were declared.

### Track 162A: Print the qmd upgrade command when memory-index enablement refuses an old version ✓ Shipped (v1.12.83)
_id: wi-f2ad70_
- 2026-11-22: merged [PR #377](https://github.com/kbitz/mind-meld/pull/377) (`9050040`), land-time Track 162A, Group 162.
- The merged CLI uses the existing runtime-specific install hint on refusal. Tests cover the exact command and preserved state, working enablement and init, malformed collection output, and disable after lock release. The PR's review receipt and hosted checks passed. The version-probe test gap was filed separately.

### Track 162B: Make the attended-capture and usage-merge tests stable under CI load ✓ Shipped (v1.12.82)
_id: wi-82373d_
- 2026-11-22: merged [PR #376](https://github.com/kbitz/mind-meld/pull/376) (`01d0d40`), land-time Track 162B, Group 162.
- The merged tests use controlled time for both capture budgets and per-thread CPU time for the 10 µs usage-merge guard. Hosted macOS CI passed. At `9050040`, both targeted nodes passed with 16 workers and passed again twice with the same worker count confined to two CPUs.

## Individual Track history

_tombstone: 163, 164_

Track 163A was introduced in Group 163 by [PR #378](https://github.com/kbitz/mind-meld/pull/378) (`0402cc4`, 2026-11-22). Tracks 164A (`item c859ca5c`, branch `mmm/c859ca5c`) and 165B (`item 534535cc`, branch `mmm/534535cc`) were carded off-roadmap on 2026-11-24 and verified from their merged PRs, receipts, diffs and `docs/PROGRESS.md` release rows. Track 165A ("Complete push capture without slow hooks, and show where push time goes", `item 67e29a92`, draft [PR #382](https://github.com/kbitz/mind-meld/pull/382) on branch `mmm/67e29a92`) was dropped and split on the developer's word, 2026-11-24: "split is fine". Its timing and per-provider deadline half shipped as Track 165B below; its background catch-up half is pinned in `## In Progress` as Track 165C (Group 165, `item 715b9168`, branch `mmm/715b9168`), and draft PR #382 stays open as reference material. Prefix `165` stays un-tombstoned while Group 165 is pinned active.

### Track 163A: Give Mind Meld its own qmd index and qualify agent recall ✓ Shipped (v1.12.84)
_id: wi-161dae_
- 2026-11-23: merged [PR #379](https://github.com/kbitz/mind-meld/pull/379) (`e66ea68fe354f34f3e08f5ceff19403cc88a0787`), land-time Track 163A, Group 163, branch `mmm/e9a0bdcf` (release row dated 2026-11-22).
- Approved-scope evidence: merged `memoryindex.py`, `tests/test_memory_index.py`, `tests/test_initflow.py`, `README.md` (`#### Agent setup`), `docs/SPEC.md` O9.3 (developer approved at merge gate), `docs/designs/cross-model-memory.md` (2026-11-22 isolated Codex sandbox probe and Q1/Q2 rerun passing in both directions), `docs/invariants/sync.md` and the v1.12.84 release row. The [review receipt](https://github.com/kbitz/mind-meld/pull/379#issuecomment-7090534207) (`7a44a67`, `Unresolved: none recorded`) records 9,864 external portable passes and a 5/5 Greptile review with no actionable findings; the ship receipt records a passing `./bin/check` at release head `e7e739b2fd81`. Separate O9.6 owner-fleet acceptance was subsequently recorded in `docs/PROGRESS.md` by [PR #380](https://github.com/kbitz/mind-meld/pull/380) (`e12f181`, 2026-11-24). Two coverage gaps went to the inbox and were deferred on 2026-11-24.

### Track 164A: Name each peer in the pull outcome line ✓ Shipped (v1.12.85)
_id: wi-893d52_
- 2026-11-24: merged [PR #381](https://github.com/kbitz/mind-meld/pull/381) (`f1d35d0f042c6471710b7629fe8f439c4bb2fffd`), land-time Track 164A, Group 164, branch `mmm/c859ca5c`.
- Approved-scope evidence: carded off-roadmap on 2026-11-24 on the developer's request (`item c859ca5c`). Merged `pullflow.py`, `cli.py`, `tests/test_pullflow.py`, `tests/test_pull_result.py`, `tests/test_integration.py`, `tests/test_silent_failure_contract.py`, `README.md`, `docs/invariants/README.md`, `docs/invariants/sync.md` and the v1.12.85 release row: attended `mm pull` reports `<n> content change(s) from <device>` per applying peer in sorted display-name order with device-ID fallback while preserving all other clauses and autopull's quiet path. The [review receipt](https://github.com/kbitz/mind-meld/pull/381#issuecomment-7140148648) (`3697cff`) records 9,872 external portable passes, 80% coverage, a current documentation audit and a 5/5 Greptile review with no actionable issues; the ship receipt records a passing `./bin/check` at release head `aeaff099c5e8`. Six coverage gaps went to the inbox and were deferred on 2026-11-24.

### Track 165B: Show where push time goes, and give each host reader its own deadline ✓ Shipped (v1.12.86)
_id: wi-8e2959_
- 2026-11-25: merged [PR #383](https://github.com/kbitz/mind-meld/pull/383) (`cf73e4827ffb3de66d65906ef6064ad18dee37b4`), land-time Track 165B, Group 165, branch `mmm/534535cc` (release row dated 2026-11-24).
- Approved-scope evidence: split from Track 165A on the developer's word, 2026-11-24 ("split is fine"), and carded off-roadmap (`item 534535cc`). Merged `pushtimings.py`, `cli.py`, `core.py`, `config.py`, `events.py`, `events_tail.py`, `host_registry.py`, `host_usage.py`, `hosts/codex.py`, `hosts/grok.py`, `statusflow.py`, tests, `README.md`, root `SPEC.md` (both reference corrections developer-approved), `docs/invariants/README.md`, `docs/invariants/events-retro.md`, `docs/invariants/sync.md` and the v1.12.86 release row: attended push shows live counts and elapsed time, `mm push --verbose` and `mm diag` (`push_timings`) report recorded timings, and `mm autopush` runs enabled host readers concurrently with independent 1,000 ms default deadlines, with no background catch-up code (Track 165C). The [review receipt](https://github.com/kbitz/mind-meld/pull/383#issuecomment-7148136879) (`e05472b`) records 9,885 external portable passes, 90% coverage and Greptile's one Muse progress-count finding fixed before release; the ship receipt records a passing `./bin/check` at release head `7de912257f77`. Three coverage gaps were deferred and one unobserved base issue was killed on 2026-11-24.

## Individual Track history

_tombstone: 165, 166, 167_

Recorded by the 2026-11-25 regeneration at `8b98a49` (v1.12.89). Tracks 164A (v1.12.85, [PR #381](https://github.com/kbitz/mind-meld/pull/381)) and 165B (v1.12.86, [PR #383](https://github.com/kbitz/mind-meld/pull/383)) already have independent receipts above (recorded by [PR #384](https://github.com/kbitz/mind-meld/pull/384), `7095113`). Track 165C (pinned in Group 165 by PR #384) shipped below; old Track 165A (`item 67e29a92`, draft [PR #382](https://github.com/kbitz/mind-meld/pull/382) on branch `mmm/67e29a92`, split into 165B and 165C on 2026-11-24 on the developer's word `"split is fine"`) was closed unmerged on 2026-11-25 on the owner's word, completing Group 165's retirement. Tracks 166A (`item 070f6f05`, branch `mmm/070f6f05`) and 167A (`item 3122aa11`, branch `mmm/3122aa11`) were carded off-roadmap on 2026-11-25 and verified from their merged PRs, receipts, diffs, and `docs/PROGRESS.md` release rows. Historical note on Track 121A ("Rewrite the git history to remove the owner's machine hostnames"): killed by the owner on 2026-11-08 ([PR #296](https://github.com/kbitz/mind-meld/pull/296), `cf2e127`; drain record in `docs/TODOS.md`; [PR #295](https://github.com/kbitz/mind-meld/pull/295) closed unmerged; `docs/SPEC.md` amended the same day because GitHub keeps pull-request refs and cached views that a force-push cannot clean); Group 121 stays tombstoned in `docs/ROADMAP.md` and was never shipped.

### Track 165C: Finish deadline-stopped autopush capture in the background (re-plan) ✓ Shipped (v1.12.87)
_id: wi-cbd297_
- 2026-11-25: merged [PR #385](https://github.com/kbitz/mind-meld/pull/385) (`2c4f3cecd26282e5541f267bd2cb2840bc7c362f`), land-time Track 165C, Group 165, branch `mmm/715b9168` (`item 715b9168`). Introduction/lineage: split from Track 165A on the developer's word, 2026-11-24 (`"split is fine"`), and pinned in `## In Progress` by [PR #384](https://github.com/kbitz/mind-meld/pull/384) (`7095113`).
- Approved-scope evidence: merged `capturecatchup.py`, `cli.py`, `events.py`, `events_tail.py`, `identity.py`, `lockfile.py`, `pushtimings.py`, `statusflow.py`, `token_usage.py`, `skills/retro_fleet/aggregator.py`, `tests/test_capture_catchup.py` and companion boundary/guard tests, `README.md`, `SPEC.md`, `docs/invariants/README.md`, `docs/invariants/events-retro.md`, `docs/invariants/sync.md`, and the v1.12.87 release row: capture-only single-flight detached catch-up hands off deadline-stopped `mm autopush` work using Track 165B timing records without prompting, printing, or changing hook exit codes, leaving encrypted publication to the next push, and `mm status` / `mm diag` derive catch-up lines from live backlog counts. The seventh review continuation stopped at its cycle cap on `9038098` with F36 (P2) open; `006f40d` fixed F36 with `test_git_backlog_cleared_before_host_reader_failure` (9,958 passed, 30 skipped reported on `006f40d`); the owner approved capped release on 2026-11-25 ([comment](https://github.com/kbitz/mind-meld/pull/385#issuecomment-7172084942)); the ship receipt records `./bin/check` passing on release head `4ba8562cd179` and hosted CI passed on rerun. Of its 11 inbox entries, 5 were deferred to Future, 1 was killed as obsolete after PR #385's live-backlog refactor removed `resolved_by`, and 5 unobserved defect probes were killed by the manifestation gate on 2026-11-25.

### Track 166A: Fold superseded device registrations into their current device in retro-fleet ✓ Shipped (v1.12.88)
_id: wi-377ac1_
- 2026-11-26: merged [PR #386](https://github.com/kbitz/mind-meld/pull/386) (`db24d83c1bd9f88933021729e1daed8c7533a5de`), land-time Track 166A, Group 166, branch `mmm/070f6f05` (`item 070f6f05`; `docs/PROGRESS.md` release row dated 2026-11-25).
- Approved-scope evidence: carded off-roadmap on 2026-11-25. Merged `skills/retro_fleet/aggregator.py`, `skills/retro_fleet/SKILL.md`, `storage/local.py` (`LocalBackend.get_bounded`), `devices.py` (targeted `read_retirement_records(device_ids=...)`), `devicesflow.py`, `core.py`, `cli.py`, `events.py`, `events_tail.py`, `tests/test_retro_fleet_aggregator.py`, `tests/test_events.py`, `tests/test_docs_routing.py`, `tests/test_write_guard_inventory.py`, `README.md`, `docs/invariants/README.md`, `docs/invariants/events-retro.md`, `docs/invariants/init-devices.md`, `docs/invariants/sync.md`, and the v1.12.88 release row: `mm retro-fleet` folds superseded registrations of a re-registered machine into its current device per (agent family, day), discloses folds under `folded_registrations` in `MM_HEALTH` and `--dump-host-usage`, explains unreadable stored names and incomplete registries with owner-only fixes, and records additive `device_name` on new `mm-events` rows. The [review receipt](https://github.com/kbitz/mind-meld/pull/386#issuecomment-7176931555) (`956c253`, `Unresolved: none recorded`) records external `./bin/check` passing (9,985 passed, 30 skipped), pregate passing, documentation audit current, and Greptile 5/5 with no actionable findings; the ship receipt records `./bin/check` passing on release head `9acf0874c18a`. Of its 13 inbox entries, 2 owner-decision items (`wi-330c1d`, `wi-cf4c62`) were closed on the developer's word (`"2 - close"`), 7 were deferred to Future (5 test gaps, 2 contract/cleanup ideas), and 4 unobserved defect clusters (`wi-67acb1`, `wi-7da076`, `wi-e60b6b`, `wi-487c8a`) were killed by the manifestation gate on 2026-11-25.

### Track 167A: Say what push published, and refresh model rates ✓ Shipped (v1.12.89)
_id: wi-cea7d7_
- 2026-11-26: merged [PR #387](https://github.com/kbitz/mind-meld/pull/387) (`8b98a4931ebceacd90d57c445eecd47f050ce5f4`), land-time Track 167A, Group 167, branch `mmm/3122aa11` (`item 3122aa11`; `docs/PROGRESS.md` release row dated 2026-11-25).
- Approved-scope evidence: carded off-roadmap on 2026-11-25. Merged `cli.py`, `token_usage.py`, `skills/retro_fleet/SKILL.md`, `skills/retro_fleet/aggregator.py`, `tests/test_integration.py`, `tests/test_token_usage.py`, `tests/test_retro_fleet_aggregator.py`, `tests/test_docs_routing.py`, `tests/test_recapture.py`, `README.md`, `docs/invariants/README.md`, `docs/invariants/events-retro.md`, `docs/invariants/sync.md`, and the v1.12.89 release row: attended `mm push` reports accepted usage and deadline-stopped readers on its `Push:` line, `mm retro-fleet` refreshes vendor pricing dates and bundled model cards (including `claude-fable-5-2` and `claude-mythos-5-2`, discharging the Future entry for those cards), and `/retro-fleet` applies scheduled rate changes on or after their UTC effective date. The [review receipt](https://github.com/kbitz/mind-meld/pull/387#issuecomment-7177135021) (`a75e48d`, `Unresolved: none recorded`) records full portable `./bin/check` passing (9,999 passed, 30 skipped), pregate passing, 86% coverage (25 of 29 value paths), and Greptile 5/5 with no actionable findings; the ship receipt records base carry onto `db24d83` with unchanged product patch-id and `./bin/check` passing on release head `c1f6896f3ed1`. Its 4 recorded test gaps (`wi-9bd775`, `wi-dd9352`, `wi-90be55`, `wi-4dcf5a`) were deferred to Future on 2026-11-25.

## Individual Track history

_tombstone: 168_

Recorded by the 2026-11-25 regeneration at `73cb0cf` (v1.12.90). Track 168A was introduced in Group 168 by [PR #388](https://github.com/kbitz/mind-meld/pull/388) (`2f479eb`, 2026-11-25) and verified from its merged PR, receipts, diff, hosted CI checks, and `docs/PROGRESS.md` release row.

### Track 168A: Make the upgrade interrupt process-group cleanup test wait for grandchild reaping ✓ Shipped (v1.12.90)
_id: wi-22388c_
- 2026-11-26: merged [PR #389](https://github.com/kbitz/mind-meld/pull/389) (`73cb0cf9028a8cbeb38994af54257800fc7406c7`), land-time Track 168A, Group 168, branch `mmm/6ca87e90` (`item 6ca87e90`; `docs/PROGRESS.md` release row dated 2026-11-25).
- Approved-scope evidence: merged `tests/test_upgrade.py` (replacing immediate `os.kill(..., 0)` assertions in `TestFetchTagsGitAdapter124B` with `_run_interrupt_process_group_check` using bounded `_wait_pid_gone` reap waits, readiness-timeout failure guard `test_keyboard_interrupt_check_fails_clearly_when_pids_file_missing`, escaped-grandchild failure test `test_keyboard_interrupt_check_fails_when_grandchild_calls_setsid`, and `finally` reap cleanup without real `git` calls or process-listing utilities; `src/mind_meld/upgrade.py` unchanged) and the v1.12.90 release row (`CHANGELOG.md`, `VERSION`, `pyproject.toml`, `bin/bootstrap`, `docs/PROGRESS.md`). The [review receipt](https://github.com/kbitz/mind-meld/pull/389#issuecomment-7181827599) (`93df94b`, `Unresolved: none recorded`) records the external portable suite passing (10,028 passed, 30 skipped), affected tests and mechanical pregate passing, documentation audit current (`track-168a-docs-1`), coverage skipped (no new application executable paths), and Greptile 5/5 with zero actionable findings; the ship receipt records `./bin/check` passing on release head `2a912289564b`, and all three hosted CI jobs (`ci`, `portable-linux`, `secret-service-live`) passed. Track 168A's review filed zero TODOs in `docs/TODOS.md`.

## Individual Track history

_tombstone: 169, 170_

Recorded by the 2026-11-27 regeneration at `86e1bcd` (v1.12.93). Track 169A was introduced in Group 169 by [PR #391](https://github.com/kbitz/mind-meld/pull/391) (`d24568b`, 2026-11-27; updated with `_tier: standard_` and `_out: 169B_` by [PR #393](https://github.com/kbitz/mind-meld/pull/393), `ff40afd`, 2026-11-27). Tracks 169B (Group 169) and 170A (Group 170) were introduced by [PR #393](https://github.com/kbitz/mind-meld/pull/393) (`ff40afd`, 2026-11-27). All three were verified from their merged PRs, receipts, diffs, hosted CI checks, and `docs/PROGRESS.md` release rows.

### Track 169B: Price unambiguous vendor model aliases by family extrapolation in retro-fleet ✓ Shipped (v1.12.91)
_id: wi-e13cc6_
- 2026-11-27: merged [PR #394](https://github.com/kbitz/mind-meld/pull/394) (`4562a8cd557b281307e9c6e734b65e75bf1f4176`), land-time Track 169B, Group 169, branch `mmm/f3d5248e` (`item f3d5248e`).
- Approved-scope evidence: merged `token_usage.py` (widened `vendor_model_family` to resolve lowercase OpenAI, Gemini, and Muse dash-delimited aliases containing exactly one distinct known tier as unverified family extrapolations while rejecting multi-tier, substring, wrong-prefix, uppercase, empty-segment, and non-string inputs), `skills/retro_fleet/aggregator.py` (`_extrapolation_target`, `_format_extrapolated_model_ids`, `~` estimate rendering, `pricing_extrapolated` disclosure naming mapped rate cards, and `≥` floor exclusion while keeping ambiguous/unknown IDs unpriced), `skills/retro_fleet/SKILL.md` (Step 4 report-only disclosed `~` alias estimate preserving CLI cost and forbidding inferred overrides or `--mark-pricing-verified`), `tests/test_token_usage.py`, `tests/test_retro_fleet_aggregator.py`, `tests/test_docs_routing.py`, `README.md`, `docs/invariants/events-retro.md`, and the v1.12.91 release row (`CHANGELOG.md`, `VERSION`, `pyproject.toml`, `bin/bootstrap`, `docs/PROGRESS.md`). The [review receipt](https://github.com/kbitz/mind-meld/pull/394#issuecomment-7224141294) (`0767651`, `Unresolved: none recorded`) records the external full suite passing (10,051 passed, 30 skipped), pregate passing, coverage 77% (23 of 30 paths; 7 test gaps recorded in `docs/todos/`), documentation audit current (`track169b-docs-1`), and Greptile 5/5 with zero actionable findings; the ship receipt records `./bin/check` passing on release head `0caa1ed246ce`, and all three hosted CI jobs (`ci`, `portable-linux`, `secret-service-live`) succeeded. Its 7 recorded test gaps (`wi-2c3fc3`, `wi-48b660`, `wi-511004`, `wi-5a97d7`, `wi-635e34`, `wi-84e85d`, `wi-c1ecff`) were killed on 2026-11-27 under the PR #391 prune rule (no demonstrated defect outside data-at-risk, crypto, or storage-format paths).

### Track 169A: Keep pull progress live to completion and show scanned projects during push ✓ Shipped (v1.12.92)
_id: wi-cbceba_
- 2026-11-27: merged [PR #395](https://github.com/kbitz/mind-meld/pull/395) (`5957cef691a16ce1bcb57345111542e8d32151e5`), land-time Track 169A, Group 169, branch `mmm/6abfc874` (`item 6abfc874`).
- Approved-scope evidence: merged `core.py`, `cli.py`, `pullflow.py`, `manifest.py`, `pullhistory.py`, `upgrade.py`, `tests/test_integration.py`, `tests/test_pullflow.py`, `tests/test_manifest.py`, `tests/test_codex_memory_source.py`, `tests/test_self_update.py`, `tests/test_module_boundaries.py`, `README.md`, `docs/invariants/README.md`, `docs/invariants/auto-upgrade.md`, `docs/invariants/sync.md`, and the v1.12.92 release row (`CHANGELOG.md`, `VERSION`, `pyproject.toml`, `bin/bootstrap`, `docs/PROGRESS.md`): enabled live per-step elapsed time for attended `mm pull`, kept `_SyncProgress` live through post-apply finishing and the post-pull/post-push tail (`meshflow.run`, `notice_pending_syncthing_join`, `_sync_memory_index`, `_sync_update`, pausing for notices and stopping before update installer output with cursor restoration and dumb-terminal/probe-error guards), added sanitized throttled `on_progress` per-project scan display on `"Scanning sources"`, and preserved silent hooks and non-terminal/verbose contracts. The [review receipt](https://github.com/kbitz/mind-meld/pull/395#issuecomment-7225092038) (`0f6008e`, `Unresolved: none recorded`) records the external portable suite passing (10,074 passed, 30 skipped), pregate passing, coverage 87% (4 test gaps recorded in `docs/todos/`), documentation audit updated (`track169a-cont2`), and Greptile completed (its sole finding withdrawn); the ship receipt records `./bin/check` passing on release head `d8a9923fc5ae`, and all three hosted CI jobs (`ci`, `portable-linux`, `secret-service-live`) succeeded. Its 4 recorded test gaps (`wi-b1340a`, `wi-bfbccc`, `wi-ca1a22`, `wi-fbd327`) were killed on 2026-11-27 under the PR #391 prune rule (no demonstrated defect outside data-at-risk, crypto, or storage-format paths).

### Track 170A: Stop marking Syncthing introducers on mm-managed machines and clear stale flags ✓ Shipped (v1.12.93)
_id: wi-4361c6_
- 2026-11-27: merged [PR #396](https://github.com/kbitz/mind-meld/pull/396) (`86e1bcdb4455428470fbacc729b1b25b8b633d85`), land-time Track 170A, Group 170, branch `mmm/9e323bf7` (`item 9e323bf7`).
- Approved-scope evidence: merged `syncthing.py` (replaced `mark_introducer` with `ManagedRecord`-gated `clear_introducer` that rechecks live folder shares before sending `PATCH` with `{"introducer": False}`), `initflow.py`, `devicesflow.py`, `meshflow.py`, `cli.py`, `attemptlog.py`, `tests/syncthing_folder.py`, `tests/test_syncthing_write.py`, `tests/test_initflow.py`, `tests/test_devices_approve.py`, `tests/test_mesh.py`, `tests/test_pullflow.py`, `README.md`, `SPEC.md`, `docs/invariants/README.md`, `docs/invariants/init-devices.md`, `docs/invariants/sync.md`, and the v1.12.93 release row (`CHANGELOG.md`, `VERSION`, `pyproject.toml`, `bin/bootstrap`, `docs/PROGRESS.md`): stopped setting `introducer: True` across managed join, approval, and mesh pairing, preserved one-approval joins by having the authenticated managed joiner initiate connections to vouched peers and retry registrations visible during init, cleared stale introducer flags on qualifying fleet-only peers before retirement removals (reporting confirmed clears even on partial pulls), and narrowed retirement's introducer hold to active local introducers (`introducer: True`). The [review receipt](https://github.com/kbitz/mind-meld/pull/396#issuecomment-7227399721) (`81d8184`, `Unresolved: none recorded`) records the external full suite passing (10,079 passed, 30 skipped), pregate preflight passing, coverage 70% (9 test gaps recorded in `docs/todos/`), documentation audit updated (`track-170a-amend-docs-2`), and Greptile's one live folder-share recheck finding fixed before merge; the ship receipt records `./bin/check` passing on release head `5372157bba99`, and all three hosted CI jobs (`ci`, `portable-linux`, `secret-service-live`) succeeded. Of its 9 recorded test gaps, 7 on Syncthing write-safety and encrypted retirement-guard paths (`wi-00fd83`, `wi-51f542`, `wi-598095`, `wi-774e2d`, `wi-7a1bf7`, `wi-a0a7c5`, `wi-d6fc37`) were deferred to Future and 2 non-data-at-risk continuity gaps (`wi-282b7e`, `wi-fe12c4`) were killed on 2026-11-27 under the PR #391 prune rule.

## Individual Track history

_tombstone: 171, 172_

Recorded by the 2026-12-01 regeneration at `b1bbaa8` (v2.0.0). Tracks 171A (Group 171) and 172A (Group 172) were introduced by [PR #398](https://github.com/kbitz/mind-meld/pull/398) (`8e9ec39`, 2026-11-27). Both were verified from their merged PRs, receipts, diffs, hosted CI checks, and `docs/PROGRESS.md` release rows. They were the last two Tracks before the 2.0.0 stage release ([PR #401](https://github.com/kbitz/mind-meld/pull/401), `b1bbaa8`, 2026-11-28: MVP-1 on Syncthing for macOS and Linux, recorded in `docs/PROGRESS.md` `## Acceptance` with the owner's word "Go."; version files, `CHANGELOG.md` and the PROGRESS release row only, no code changes). The release is a stage release, not a Track, so it has no receipt of its own.

### Track 171A: Report `; usage published` on attended `mm push` only when usage totals changed ✓ Shipped (v1.12.94)
_id: wi-57dfef_
- 2026-11-28: merged [PR #399](https://github.com/kbitz/mind-meld/pull/399) (`ca1e3d5363f4c5d7beb9a3a4d0c61be0404c5ff4`), land-time Track 171A, Group 171, branch `mmm/38c32a57` (`item 38c32a57`).
- Approved-scope evidence: merged `cli.py` (published usage baseline from this machine's prior accepted manifest via `_read_published_usage_baseline` and the bounded `_read_published_event_blob` fallback, so `; usage published` prints only for verified changes to this device's usage totals or queued catch-up rows while idle pushes still refresh the host publication receipt), `events.py` (snapshot comparison helpers), `crypto.py` (bounded plaintext decryption for the prior-blob read), `tests/test_integration.py`, `tests/test_events.py`, `tests/test_reader_publication.py`, `tests/test_crypto.py`, `tests/test_write_guard_inventory.py`, `README.md`, `docs/invariants/README.md`, `docs/invariants/events-retro.md`, `docs/invariants/sync.md`, and the v1.12.94 release row (`CHANGELOG.md`, `VERSION`, `pyproject.toml`, `bin/bootstrap`, `docs/PROGRESS.md`). `events_tail.py` was carded but needed no change. The [review receipt](https://github.com/kbitz/mind-meld/pull/399#issuecomment-7234184808) records the external `./bin/check` passing (10,098 passed, 30 skipped), seven mechanical pregate checks passing, and Greptile run once with both findings fixed; the ship receipt records `./bin/check` passing on release head `675055188aa6`, and all three hosted CI jobs (`ci`, `portable-linux`, `secret-service-live`) passed. Its 2 recorded test gaps (`wi-cfb1fe`, `wi-f86bd5`) were killed on 2026-12-01 under the PR #391 prune rule (no demonstrated defect on a report-only usage-clause path; the bounded decryption itself has direct assertions).

### Track 172A: Complete the 2.0 documentation pass (README hard pass, archive old designs, tighten AGENTS.md) ✓ Shipped (v1.12.95)
_id: wi-88c669_
- 2026-11-28: merged [PR #400](https://github.com/kbitz/mind-meld/pull/400) (`2d42509d3dde983d533da38e0b2cbe7f05aeaee7`), land-time Track 172A, Group 172, branch `mmm/f085951e` (`item f085951e`).
- Approved-scope evidence: `README.md` cut from 3,096 to 301 lines, leading with setup and including `syncthing cli operations restart` troubleshooting, with the 1.x upgrade history moved to `docs/archive/upgrading-1x.md`; `codex-memory-contract.md`, `host-parity.md`, `memory-continuity.md` and `sync-gstack-context.md` moved from `docs/designs/` to `docs/archive/`, `docs/archive/track-37A.md` added with `docs/designs/track-37A.md` kept as a redirect, and active links updated in `docs/SPEC.md`, `SPEC.md`, `docs/invariants/` and `docs/designs/cross-model-memory.md`; `AGENTS.md` cut to 10,643 bytes (from 12,208) with the `CLAUDE.md` symlink kept; `tests/test_docs_routing.py`, `tests/test_reader_publication.py`, `tests/test_events.py`, `tests/test_memory_index.py` and `tests/test_root_probers.py` updated for the new pins. The PR also made the Arch bootstrap install missing gnome-keyring and libsecret packages (`bin/bootstrap`, `tests/test_bootstrap.py`), which the developer took with the approved guide; the card's "developer reviews the README diff before merge" obligation is met by that approval. Released as v1.12.95 (`CHANGELOG.md`, `VERSION`, `pyproject.toml`, `bin/bootstrap`, `docs/PROGRESS.md`). The review receipt ([comment](https://github.com/kbitz/mind-meld/pull/400#issuecomment-7240915962)) records the external full suite passing (10,097 passed, 30 skipped) and Greptile run once with both findings fixed; the ship receipt records `./bin/check` passing on release head `a9809d8360cc`, and all three hosted CI jobs (`ci`, `portable-linux`, `secret-service-live`) passed. A fresh-desktop-login check of the keyring install remains unverified (noted in the PR). Its 2 recorded test gaps (`wi-55e24b`, `wi-74f26a`) were killed on 2026-12-01 under the PR #391 prune rule (no demonstrated defect on bootstrap package-selection paths, not data-at-risk, crypto, or storage-format handling).

## Individual Track history

_tombstone: 173_

Recorded by the 2026-12-04 regeneration at `c9a9faa` (v2.0.1). Track 173A (Group 173) was introduced by [PR #403](https://github.com/kbitz/mind-meld/pull/403) (`52c369b`, 2026-12-01) and verified from its merged PR, receipts, diff, hosted CI checks and the `docs/PROGRESS.md` release row.

### Track 173A: Retire pre-v0.9.2 conflict-format support ✓ Shipped (v2.0.1)
_id: wi-06a869_
- 2026-12-02: merged [PR #404](https://github.com/kbitz/mind-meld/pull/404) (`c9a9faa86d1717ebf2c4b53c37ed0bf5bf9c9dec`), land-time Track 173A, Group 173, branch `mmm/7bfbc426` (`item 7bfbc426`).
- Approved-scope evidence: the PR's pre-edit fleet check records `mm conflicts` reporting no conflict files and no `v0-` copies on all five fleet machines by role (criterion 1); merged `resolveflow.py`, `pullflow.py`, `manifest.py`, `cli.py`, `conflictdiff.py`, `retention.py`, `devices.py` and `synclog.py` (with small `skill_link.py` and `upgrade.py` follow-ons and 18 test files) remove the `v0-` migration, inversion marker, `_INVERSION_SHIPPED_AT`, the `INVERSION_MIN_VERSION` fleet floor and the pre-inversion resolve, diff and listing branches, with pull still refusing unreadable device records before applying files (criterion 2; none of those symbols remains under `src/`); `test_pull_leaves_leftover_v0_copy_and_creates_no_marker`, `test_v0_copy_matching_canonical_bytes_is_kept_by_gc` and `test_conflicts_and_resolve_cli_warn_on_leftovers_without_prompting` pin that a leftover `v0-` copy stays in place with one safe warning per copy (criterion 3); `test_rerun_after_failed_promote_never_shows_pre_inversion_labels_for_v0_copy` pins criterion 4 (folded-in wi-ac59dd); `docs/invariants/conflicts.md`, `sync.md`, `README.md`, `init-devices.md`, `auto-upgrade.md`, root `SPEC.md`, the AGENTS.md conflict pointer and a README Upgrading note cover criterion 5. Released as v2.0.1 (`CHANGELOG.md`, `VERSION`, `pyproject.toml`, `bin/bootstrap`, `docs/PROGRESS.md`; tag `v2.0.1` and its GitHub Release published 2026-12-02). The [review receipt](https://github.com/kbitz/mind-meld/pull/404#issuecomment-7346334786) records the external full suite passing (10,065 passed, 30 skipped) and Greptile run once with its finding fixed; the ship receipt reused the review gate's `./bin/check` pass on `83ade018ad94` because the release commit changed only release files, and all three hosted CI jobs (`ci`, `portable-linux`, `secret-service-live`) passed. The developer kept one limitation: restoring a backup older than a machine's first v0.9.2+ pull can bring back an unprefixed pre-`20260425` conflict copy that a later pull from the same peer may remove (restore detection is a SPEC non-goal). Its 4 recorded test gaps (`wi-a3d759`, `wi-d1eb3f`, `wi-d3442d`, `wi-fe6161`) were killed on 2026-12-04 under the PR #391 prune rule (no demonstrated defect on warning-text, listing-column and leftover-lookup paths that write nothing; leftover copies are never modified).
