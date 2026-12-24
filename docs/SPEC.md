# Mind Meld — Project spec

This is the authority for what mm is for, who it serves and how it is
released. It states current intent only; how it got here lives in git
history. The supporting documents listed at the end own only the roles named
there.

## Purpose

One person codes with several AI agents on several machines. mm makes any
supported agent on any machine feel the same:

1. **Same context everywhere.** Each agent's memory, skills, rules and
   instructions are identical on every machine, and every agent can search
   what any agent learned on any machine.
2. **One usage report.** `retro-fleet` reports LLM usage aggregated across
   every agent and every machine: tokens, cost, active days, machines and
   commits, accurate enough to trust without cross-checking.

There is no server, and nobody but the owner can read what mm stores.
Syncthing moves the files; mm encrypts, publishes and applies them.

## Audience and target

- **Users:** the owner only.
- **Audience ceiling:** potentially public. The repository is public under
  MIT and installs without a GitHub login, and the README stays readable by a
  newcomer. No alpha group or public stage is planned.
- **Selected target:** the owner's fleet, a handful of macOS and Arch-based
  Linux machines sharing one Syncthing folder, with every outcome below
  holding.
- **Supported conditions:** macOS and Arch-based Linux (Omarchy); Syncthing
  2.1 or newer; Python 3.11+ and pipx; a desktop keyring (Keychain, or an
  unlocked Secret Service collection); no always-on peer; sync sets up to
  about 40k files and 1.3 GB; attended `mm push` and `mm pull` plus the
  documented agent hooks; qmd 2.8.3 or newer (Node 22+ or Bun) where memory
  search is on. The bootstrap script installs Python, pipx, mm, Syncthing and
  qmd when they are missing.

| Stage | Outcome | Planned? |
|---|---|---|
| MVP-1 | The owner's fleet, outcomes O1 to O7 | yes (selected) |
| MVP-2 | A small alpha group runs their own fleets | no |
| Public | Public users install with support and compatibility commitments | no |

## Supported agents

mm syncs context an agent or the owner wrote to keep: memory, skills, rules,
commands and instructions. It never syncs session transcripts, credentials,
settings files that may hold credentials, caches, databases, or anything an
agent regenerates on each machine.

| Agent | Synced between machines | Usage source |
|---|---|---|
| Claude Code | Project memory and `todos/` under `~/.claude` (instructions, agents and commands stay in git) | Session logs |
| Codex | `skills/`, `plugins/`, `AGENTS.md`; each machine's memory summaries as read-only per-machine copies | Session rollouts, archived ones included |
| Grok Build | `skills/`, `commands/`, `rules/` and memory topics (global and per repository) under `~/.grok` | Session records, runs through Paseo (ACP) included |
| Muse | `memory/` | Its usage ledger |
| Antigravity | `skills/`, `rules/`, `AGENTS.md` and `GEMINI.md` under `~/.gemini/config`; the top-level files of each conversation folder under `~/.gemini/antigravity-cli/brain/` | Conversation steps |
| gstack | Project state, analytics and retros; generated and machine-local files excluded | — |
| mm | Its activity log | Git commits per machine |

The README lists each source's exact paths, which sources `mm init` offers
and how to turn one on or off later.

## Outcomes

Each outcome is proven by tests and by the owner's daily use on at least one
Mac and one Linux machine. Misbehavior in daily use is a bug to fix, not a
failed acceptance.

### O1: Every machine ends up with the same files

After a push on one machine, Syncthing delivery and a pull on another, both
hold the same synced files.

1. A file this machine has not changed since its last sync takes the peer's
   version, with no conflict. Deletions propagate, and a file removed because
   a peer deleted it stays recoverable for 30 days.
2. When two machines changed the same file, `MEMORY.md` and `.jsonl` files
   merge automatically; anything else keeps both versions until `mm resolve`.
3. Claude project memory for a repository with a network git `origin` lands
   in the same project on every machine, wherever each machine keeps its
   checkout; a project without one lands by its home-relative path. Grok
   per-repository memory follows Grok's own scope names, which it derives
   from the remote.
4. Content still arriving, and files Syncthing is replacing, read as pending,
   never as errors. Pull applies what has arrived and says what it is waiting
   for. `mm status` shows each machine's last push and whether this machine
   has applied it; anything pending for more than 24 h warns.

### O2: One push or pull finishes the job

1. One `mm push` publishes every pending change and all pending usage
   capture in that run, whether the owner or an agent runs it. The only thing
   it leaves for a later push is a file still being written when the run
   ends, such as a live session file, which keeps its last published version
   meanwhile.
2. Its time follows the amount of work. A push with nothing new finishes as
   quickly as possible, doing no work beyond confirming that nothing changed;
   a large backlog may take minutes, with a progress line on a terminal.
3. One `mm pull` applies everything that has arrived.
4. A reader that hangs is stopped by its own timeout, named in the outcome
   and in `mm status`, and does not stop the rest of the run.
5. The agent hooks (`mm autopush` and `mm autopull`) keep small time
   budgets and never make an agent session wait. Work they leave goes out
   with the next push.

### O3: Every agent can search every agent's memory

1. mm syncs each agent's own memory. Codex memories, which each machine
   regenerates, roam as read-only per-machine copies in a folder mm owns. mm
   never writes into any agent's memory store.
2. Each machine where the owner turns it on keeps one local qmd index over
   every enabled agent's memory and the Codex copies, refreshed after each
   push and pull. It covers projects present on that machine plus each
   agent's machine-wide memory. The index is derived and never synced, and a
   failed refresh never changes a sync's outcome.
3. Agents search with `qmd --index mind-meld search` or qmd's MCP server, and
   each hit names its agent (and, for Codex, its machine). With the owner's
   approval, setup adds one pointer line to the owner's global `CLAUDE.md`
   and `AGENTS.md` telling agents when to search; for an instruction file
   that is a symlink, it prints the line instead.
4. Memories that contradict each other appear side by side; the owner fixes
   the wrong one at its source. Keyword search is the baseline; semantic
   search is opt-in at `mm init`.
5. Evidence: the owner's sessions on a Mac and a Linux machine find a memory
   another agent wrote on another machine.

### O4: A machine joins with one command and one approval

1. On a machine whose Syncthing still has its default configuration, `mm
   init` sets Syncthing up and starts or joins a fleet. Joining takes one
   pasted device ID and one `mm devices approve` on any fleet machine; every
   machine where mm manages Syncthing then connects to every other with no
   further approval.
2. A stopped join resumes with the answers already given. Waiting is reported
   as waiting, not as an error.
3. Where Syncthing was already configured, mm changes nothing in it and
   points to the README guide.
4. `mm devices retire` removes a machine from every machine where mm manages
   Syncthing.
5. `mm status` and `mm diag` report Syncthing's state: connected peers, the
   folder's sync state and the folder options mm relies on.

### O5: Nothing readable or unintended reaches the folder

1. Every file list and all file content are encrypted client-side with
   AES-256-GCM. Only the key-derivation header and the device registry
   (machine names, mm versions, last-seen times) are plaintext. Evidence
   includes the owner inspecting the folder.
2. Sync scope is an allowlist (see Supported agents). Session transcripts,
   credentials and generator output (virtualenvs, app bundles, archives, QA
   evidence) never sync. A push that adds an unusually large number of files
   under one subtree names that subtree and how to exclude it.

### O6: One usage report the owner can trust

1. **Complete.** `retro-fleet` covers every agent in the table on every
   machine, however it was run: directly, through Paseo, as a subagent, or
   from an archived session. Each machine's usage is current as of its last
   push.
2. **Accurate.** Tokens are counted once, on disjoint counters (input, cache
   write, cache read, output). Commits are counted once across machines, by
   remote and SHA. Cost uses each model's own rates.
3. **Honest.** A gap (a reader that failed, a machine that has not pushed in
   the window, a model mm cannot price) is named in the report and in
   `mm status` with its fix. A missing number is shown as unavailable, never
   as zero or a guess.
4. Evidence: a `retro-fleet` run over the owner's fleet that shows every
   active machine and agent, with tests pinning the counting and pricing
   rules.

### O7: Every command says what happened, or what broke and how to fix it

1. `mm push` and `mm pull` end with one line for each thing that happened
   and nothing for what didn't. A failure ends with what broke and the
   command that fixes it, and interactive commands exit non-zero.
2. Nothing else prints unless the owner must act: data at risk, or an
   actionable warning such as O5's growth warning. Routine detail stays in
   `--verbose`, `mm status` and `mm diag`. Progress shows on a terminal
   while a command runs and clears when it is done.
3. The agent hooks stay silent unless the owner must act; their outcomes
   appear in `mm status`.
4. `mm status` opens with a one-line verdict (in sync, changes waiting, or
   the action needed) and shows only the latest run of each kind.
5. Every command the owner runs by hand uses one output style: the same
   spinner, outcome lines, warnings, errors and fix-command form.

## Laws

- End-to-end encryption is mandatory; no plaintext sync data reaches storage.
- Sync scope is allowlisted (O5).
- Push and pull are explicit; mm watches no files. mm configures Syncthing
  only on a machine where it found Syncthing's default configuration.
- No storage file is written by more than one machine.
- Usage capture reads agent data without changing it and publishes only
  usage metadata (tokens, models, times, commit counts), never prompts,
  transcripts or filesystem paths.
- Sync comes first: usage capture and memory indexing never change a sync's
  outcome and never make an agent hook wait.

## Accepted limitations

- **Manual steps:** pasting a device ID and approving a join; configuring an
  already-configured Syncthing with the README guide; `mm resolve` for real
  conflicts; unlocking the Linux keyring before hooks run; re-joining a
  machine restored from backup or cloned; removing retired devices where the
  owner manages Syncthing; turning on Codex's `memories` feature on each
  machine whose Codex memory should be searchable; adding O3's pointer line
  by hand to a symlinked instruction file.
- **Known limits:**
  - A project outside the home folder with no network `origin` stays on its
    machine.
  - Grok memory for a repository without a network `origin`, or for a folder
    that is not a repository, arrives on other machines only as an inert
    copy, because Grok names those scopes from the checkout path.
  - Grok's pending observations stay on the machine that captured them until
    a Dream folds them into topics; the README gives the routine for
    switching machines.
  - mm does not detect a restored or cloned machine, which can republish
    stale files until it is re-joined.
  - Content blob names are content hashes: they show whether two machines
    hold identical bytes, not the bytes.
  - Auto-update upgrades a pipx `@latest` install at most once a day at the
    end of a push, pull or hook run. It misses a machine that runs none of
    them, is pinned to a tag, or has `auto_install` off; `mm devices` shows
    each machine's version.

## Non-goals

Permanent: multi-user collaboration, a GUI, real-time file watching, syncing
session transcripts, and walking an agent's whole home folder.

Deferred, each with its revisit trigger:

- Windows and non-Arch Linux. Revisit when such a machine needs to join.
- Syncthing management beyond O4 (invite codes, relays, changing an existing
  configuration, scan requests after push). Revisit when the fleet grows past
  a handful of machines, or pairing or folder settings cause a missed sync.
- Detecting restored, cloned or forked machines. Revisit when one damages
  fleet data in real use.
- Per-path conflict policies or a richer resolver. Revisit when conflicts
  become a recurring manual burden.
- Syncing Grok plugins and hooks. Revisit when the owner keeps one there that
  other machines need.
- Writing one agent's memory into another's store, syncing the search index,
  or detecting contradictions automatically. Revisit when contradictions are
  too many to fix by hand.
- Semantic search as a requirement. Revisit when keyword search misses
  memories the owner expected to find.
- Feeding other agents' memories into Codex's own memory consolidation.
  Revisit when Codex ships `external_agent_memory_import` as stable.
- A public beta. Revisit when a second person asks to run mm.

## Release policy

- Owner-only before any public stage. Ordinary releases are PATCH;
  documentation-only changes take no bump.
- A change that needs every machine upgraded before it syncs (a storage
  format change) is at least a MINOR and says so in the README Upgrading
  notes.
- The only compatibility promise: mm refuses storage written in a format it
  cannot read, with an upgrade remedy. Commands, flags, config keys and output
  may change in any release, noted in the README Upgrading notes and
  CHANGELOG.
- The version lives in `pyproject.toml`, mirrored by `VERSION`; a release
  bumps both and adds a CHANGELOG entry. Release mechanics:
  [release discipline](invariants/auto-upgrade.md#release-discipline-enforced-by-mm-auto-upgrade).

## Deferred work

Deferred work is a GitHub issue that states where it came from, why it
waits and its revisit trigger. It is promoted when the trigger is observed,
after reassessment against the selected target.

## Supporting documents

- [README](../README.md): commands, configuration, setup, per-agent source
  details and troubleshooting.
- Root [`SPEC.md`](../SPEC.md): architecture, data model and storage format.
- [Invariants](invariants/README.md): module map and the rules code changes
  must keep.
- [Cross-model memory](designs/cross-model-memory.md): O3's design.
- `docs/archive/`: history only, never a source of scope.
