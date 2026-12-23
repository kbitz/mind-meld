"""The mm-events push tail: what every push and `mm init` record for the retro.

Extracted from ``cli.py`` in Track 16A.

``_run_events_tail`` runs at the end of ``_push_core`` and writes the
``git-snapshot`` / ``sessions-snapshot`` / optional ``host-usage-snapshot`` /
``mm-push`` rows the retro-fleet aggregator later stitches across the fleet.
``_run_events_backfill`` is its ``mm init`` counterpart. Both are
FORENSIC-ONLY: they must never fail a push, and every degradation they detect
is APPENDED TO THE RETURNED LIST, not merely printed — an unattended
`mm autopush` hook's stderr goes nowhere, which is why `autopush` writes a
`degraded` breadcrumb from these reasons.

Imports nothing from ``cli`` — pinned by ``tests/test_module_boundaries.py``.
The one new dependency edge is ``events_tail -> host_usage``: this module is
the sole event producer and ``host_usage`` is the canonical local-reader and
model-family authority. There is no reverse edge.

Read ``docs/invariants/events-retro.md`` BEFORE editing: the wall-clock budget
is scoped to the walk (the ``walk_done`` snapshot precedes the identity gather
AND the host capture on purpose), `_decide_token_walk_policy` returning False
does NOT by itself mean degradation — it also returns False when no `claude`
source is enabled, which is a config shape, so the append is gated on
`claude_paths` — and the host snapshot is reader-scoped: a failed reader is
dropped and declared, other readers still publish. A row is omitted only when
no consulted reader completed, or the sweep expired before any reader ran.
Each reader stays all-or-nothing internally.
"""

from __future__ import annotations

import contextvars
import inspect
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Literal, Mapping, Sequence, get_args

from mind_meld import (
    __version__,
    events,
    host_registry,
    host_usage,
    identity,
    lockedjson,
    pushtimings,
    token_usage,
    upgrade,
)
from mind_meld import config as mm_config
from mind_meld.config import (
    DEFAULT_ATTENDED_CAPTURE_CAP_MS,
    DEFAULT_CAPTURE_BUDGET_MS,
    DEFAULT_HOST_USAGE_AUTOPUSH_BUDGET_MS,
    DEFAULT_HOST_USAGE_INTERACTIVE_BUDGET_MS,
)
from mind_meld.errors import HOST_USAGE_CAPTURE_URL
from mind_meld.hosts import codex as codex_host
from mind_meld.hosts import grok as grok_host
from mind_meld.safety import safe_str, safe_terminal_str

CacheLockMode = Literal["warn", "block"] | None
HostReader = Callable[..., host_usage.HostUsageResult]


_PROGRESS: ContextVar[Callable[..., None] | None] = ContextVar("events_progress", default=None)
_PHASE_TIMER: ContextVar[pushtimings.PhaseTimer | None] = ContextVar("phase_timer", default=None)


@contextmanager
def progress_scope(sink: Callable[..., None] | None):
    receiver = sink
    if sink is not None and not _accepted_kwargs(sink, started_at=0.0):
        # Older observers only consume the four counter fields.
        def receiver(phase: str, completed: int, total: int, unit: str, *, started_at):
            sink(phase, completed, total, unit)

    token = _PROGRESS.set(receiver)
    try:
        yield
    finally:
        _PROGRESS.reset(token)


@contextmanager
def phase_timer_scope(timer: pushtimings.PhaseTimer | None):
    token = _PHASE_TIMER.set(timer)
    try:
        yield
    finally:
        _PHASE_TIMER.reset(token)


def _record_phase(
    phase: str,
    label: str,
    elapsed_ms: int,
    *,
    budget_ms: int | None = None,
    completed: int | None = None,
    total: int | None = None,
    status: str = "ok",
    accumulate: bool = False,
    accumulate_budget: bool = False,
) -> None:
    timer = _PHASE_TIMER.get()
    if timer is None:
        return
    timer.record(
        phase,
        label,
        elapsed_ms,
        budget_ms=budget_ms,
        completed=completed,
        total=total,
        status=status,
        accumulate=accumulate,
        accumulate_budget=accumulate_budget,
    )


def _progress(
    phase: str, completed: int, total: int, unit: str, *, started_at: float | None = None
) -> None:
    sink = _PROGRESS.get()
    if sink is None:
        return
    try:
        sink(phase, completed, total, unit, started_at=started_at)
    except (Exception, SystemExit):
        pass


def _exception_detail(error: Exception) -> str:
    # Preserve legacy direct/init diagnostics, but never copy exception messages
    # into a sync invocation's newly scoped diagnostic surface.
    return (
        f"{type(error).__name__}: {safe_str(error)}"
        if token_usage._DIAGNOSTIC.get() is None
        else type(error).__name__
    )


class Degradations(list[str]):
    """Bound candidate text while keeping full occurrence and omission counts."""

    def __init__(self):
        super().__init__()
        self._lock = threading.Lock()
        self.total = 0
        self.omitted = 0
        self.deadline_phases: tuple[str, ...] = ()
        self.deadline_notices = 0
        self.recorded_push_at: datetime | None = None

    def _append_unlocked(self, detail):
        if isinstance(detail, str):
            detail = safe_terminal_str(detail)
        self.total = min(2**53, self.total + 1)
        if len(self) < 8 and isinstance(detail, str) and len(detail) <= 384 and detail not in self:
            super().append(detail)
        else:
            self.omitted = min(2**53, self.omitted + 1)

    def append(self, detail):
        with self._lock:
            self._append_unlocked(detail)

    def extend(self, details):
        with self._lock:
            for detail in details:
                self._append_unlocked(detail)
            self.total = min(2**53, self.total + getattr(details, "omitted", 0))
            self.omitted = min(2**53, self.omitted + getattr(details, "omitted", 0))
            self.deadline_notices = min(
                2**53, self.deadline_notices + getattr(details, "deadline_notices", 0)
            )
            if recorded_at := getattr(details, "recorded_push_at", None):
                self.recorded_push_at = recorded_at
            incoming_phases = getattr(details, "deadline_phases", ())
            if incoming_phases:
                self.deadline_phases = tuple(
                    dict.fromkeys((*self.deadline_phases, *incoming_phases))
                )


def deadline_stopped_phases(capture: CaptureResult) -> tuple[str, ...]:
    """Return canonical phase keys for every phase stopped at its deadline."""
    phases: list[str] = []
    if capture.host_capture.dropped:
        for reader_name, reason in capture.host_capture.dropped:
            if reason == "deadline":
                phases.append(f"host:{reader_name}" if reader_name else "host:all")
    elif not capture.host_capture.complete and capture.host_capture.reason == "deadline":
        reader_name = capture.host_capture.reader
        phases.append(f"host:{reader_name}" if reader_name else "host:all")
    if capture.root_discovery.exceeded:
        phases.append("git_discovery")
    if capture.walk_budget_aborts > 0:
        phases.append("git_walk")
    if capture.session_walk_exceeded_budget:
        phases.append("session_scan")
    return tuple(dict.fromkeys(phases))


HOST_USAGE_READ_BUDGET_INTERACTIVE_MS = DEFAULT_HOST_USAGE_INTERACTIVE_BUDGET_MS
HOST_USAGE_READ_BUDGET_AUTOPUSH_MS = DEFAULT_HOST_USAGE_AUTOPUSH_BUDGET_MS
"""Host reads get their OWN absolute deadline, deliberately separate from the
git/session walk budgets. It starts after the ``walk_done`` snapshot so host
time can never trigger or redefine the session-walk notice, and it is passed
explicitly to every reader — no unattended caller may fall through to ``host_usage``'s
5-second default, which is ~20x an autopush's entire walk budget."""

CAPTURE_PROGRESS_PATH = mm_config.CONFIG_DIR / "capture-progress.json"
CAPTURE_PROGRESS_MAX_AGE = timedelta(days=7)
"""Maximum age of an attended figure carried onto an unattended capture."""


_pending_capture_budget_ms: int | None = None
"""Capture total resolved for the next attended host snapshot (Track 85A).

``cli._capture_attended_usage`` passes only ``host_budget_ms`` into
``_capture_host_snapshot``; the ``resolve_host_read_budget`` call that
produced it stashes the configured capture total here so the snapshot can
partition host+warm inside three fifths of it. Consumed (read and cleared) by the
next ``_capture_host_snapshot`` call; ``None`` keeps legacy warm allowance."""

_attended_host_elapsed_s: float | None = None
"""Elapsed attended host+warm time, handed to the next ``_run_events_tail``.

Set by ``_capture_host_snapshot`` when an attended warm hook is present and
consumed by the attended tail in the same push process, so unused host
budget flows to discovery/git/session capture (Track 85A d5)."""


@contextmanager
def preserve_pending_capture_budget():
    """Keep a display-only resolve from planting/wiping the capture stash."""
    global _pending_capture_budget_ms
    saved = _pending_capture_budget_ms
    try:
        yield
    finally:
        _pending_capture_budget_ms = saved


def resolve_capture_budget(config: dict) -> tuple[int, str]:
    """Total attended capture budget and its source (Track 85A).

    ``[retro] capture_budget_ms`` bounds host capture + inline warm plus the
    events-tail discovery/git/session capture of one attended push
    (``build_manifest_v2`` scan time is outside it). Unset keeps the 5 s
    ``DEFAULT_CAPTURE_BUDGET_MS`` default.
    """
    retro = config.get("retro")
    if isinstance(retro, dict) and "capture_budget_ms" in retro:
        return retro["capture_budget_ms"], "config"
    return DEFAULT_CAPTURE_BUDGET_MS, "default"


def resolve_attended_capture_cap(config: dict) -> tuple[int, str]:
    """Total attended push scan cap and its source (Track 124A).

    ``[retro] attended_capture_cap_ms`` bounds the total scan time of one
    attended push (host phase + events tail). Never less than the effective
    ``capture_budget_ms``; unset keeps the 30 s ``DEFAULT_ATTENDED_CAPTURE_CAP_MS`` default
    (or the configured ``capture_budget_ms`` when larger).
    """
    capture_ms, capture_source = resolve_capture_budget(config)
    retro = config.get("retro")
    if isinstance(retro, dict) and "attended_capture_cap_ms" in retro:
        return max(capture_ms, retro["attended_capture_cap_ms"]), "config"
    if capture_ms >= DEFAULT_ATTENDED_CAPTURE_CAP_MS:
        return capture_ms, capture_source
    return DEFAULT_ATTENDED_CAPTURE_CAP_MS, "default"


def _host_phase_ms(capture_ms: int) -> int:
    """Host phase (sweep + inline warm) share of an attended capture budget.

    Three fifths (Track 101A; Track 85A used half). At the 5 s default this is
    3 s, which the 3 s attended default fills, and the events tail keeps the
    other two fifths plus whatever the host phase leaves unused (one shared
    capture budget).
    """
    return max(1, capture_ms * 3 // 5)


def resolve_host_read_budget(
    config: dict, *, interactive: bool, scan_cap: bool = True
) -> tuple[int, str]:
    """Effective per-Mac budget and its source, from an already validated config.

    Attended: a configured ``capture_budget_ms`` or ``attended_capture_cap_ms``
    takes precedence over the legacy interactive key and the host phase (sweep
    + inline warm) gets at most three fifths of the total attended scan limit
    (``resolve_attended_capture_cap`` when ``scan_cap`` is True, else
    ``resolve_capture_budget`` for ``mm init`` backfill); the tail keeps the
    rest plus whatever the host phase leaves unused. The return value is the
    host SWEEP budget: the legacy interactive value (or its 3000 ms default)
    capped at that share. With only the legacy key configured, legacy
    sweep/warm behavior applies unchanged; with no key set, the attended scan
    cap (or 5000 ms capture default when ``scan_cap`` is False) partitions the
    phase. Autopush always keeps its own small fixed share.
    """
    global _pending_capture_budget_ms
    retro = config.get("retro")
    if not interactive:
        # An autopush resolve never feeds an attended snapshot; do not let a
        # stale stash survive into an unrelated later capture.
        _pending_capture_budget_ms = None
    if (
        interactive
        and isinstance(retro, dict)
        and ("capture_budget_ms" in retro or (scan_cap and "attended_capture_cap_ms" in retro))
    ):
        total_ms = (
            resolve_attended_capture_cap(config)[0]
            if scan_cap
            else resolve_capture_budget(config)[0]
        )
        _pending_capture_budget_ms = total_ms
        sweep_ms = retro.get(
            "host_usage_interactive_budget_ms", HOST_USAGE_READ_BUDGET_INTERACTIVE_MS
        )
        return max(1, min(sweep_ms, _host_phase_ms(total_ms))), "config"
    if interactive:
        _pending_capture_budget_ms = (
            None
            if isinstance(retro, dict) and "host_usage_interactive_budget_ms" in retro
            else (
                resolve_attended_capture_cap(config)[0] if scan_cap else DEFAULT_CAPTURE_BUDGET_MS
            )
        )
    setting_name = (
        "host_usage_interactive_budget_ms" if interactive else "host_usage_autopush_budget_ms"
    )
    if isinstance(retro, dict) and setting_name in retro:
        return retro[setting_name], "config"
    if interactive:
        # Neither key set: the default sweep may not exceed the host phase of
        # the default total limit, whatever either default is.
        default_total_ms = (
            resolve_attended_capture_cap(config)[0] if scan_cap else DEFAULT_CAPTURE_BUDGET_MS
        )
        return (
            max(
                1,
                min(
                    HOST_USAGE_READ_BUDGET_INTERACTIVE_MS,
                    _host_phase_ms(default_total_ms),
                ),
            ),
            "default",
        )
    ceilings: list[int] = []
    if isinstance(retro, dict):
        if "capture_budget_ms" in retro:
            ceilings.append(retro["capture_budget_ms"])
        if "host_usage_interactive_budget_ms" in retro:
            ceilings.append(retro["host_usage_interactive_budget_ms"])
    ceiling = min(ceilings) if ceilings else HOST_USAGE_READ_BUDGET_INTERACTIVE_MS
    return min(HOST_USAGE_READ_BUDGET_AUTOPUSH_MS, ceiling), "default"


_WARM_RETRY_RESERVE_MS = 300
"""Internal reserve held per later sequential attended warm retry inside
``_capture_host_snapshot``, so one slow cold warm retry cannot starve a sibling
retry under the shared attended host phase."""

_ROOT_DISCOVERY_DEGRADATION = (
    "git repository discovery hit its time budget: this push captured an incomplete "
    "repository set. Run mm diag, then mm recapture 30d to recover the omitted commits"
)
_ROOT_DISCOVERY_ERROR_DEGRADATION = (
    "git repository discovery failed: probe error(s) recorded. Run mm diag"
)
_ROOT_DISCOVERY_EMPTY_DEGRADATION = (
    "git repository discovery completed and found 0 repositories — "
    "no commits will be captured from this machine. Run mm diag"
)
_GIT_WALK_DEGRADATION = (
    "git walk dropped {n} repositories this push. "
    "Run mm recapture --dry-run to check current repository failures, "
    "then mm recapture 30d to recover the omitted commits"
)
_CURSOR_HOLD_DEGRADATION = (
    "retro cursor held at last complete capture. "
    "Run mm diag, then mm recapture 30d to recover the omitted commits"
)
_CURSOR_COVERAGE_DEGRADATION = (
    "retro cursor floored: no complete capture found in the retained event log. "
    "Run mm diag, then mm recapture 30d to recover older commits"
)
_INIT_BACKFILL_BUDGET_NOTICE = "events backfill budget exceeded"
_INIT_ROOT_DISCOVERY_NOTICE = (
    "git repository discovery hit its time budget: "
    "initial retro capture may omit repositories. Run mm diag"
)

_HOST_READ_REASONS = frozenset(get_args(host_usage.Reason))
"""Reason classes a reader may report, taken from ``host_usage`` so the two
cannot drift. Anything outside the set is reported as ``_HOST_UNKNOWN_REASON``
— the reason lands in a user-visible notice and breadcrumb, so it stays a
closed vocabulary rather than a pass-through string."""

_HOST_UNKNOWN_REASON = "unavailable"

_HOST_ABSENT_REASONS = frozenset({"no_metadata_ledger"})
"""Reasons that mean "this source is not installed", not "this read failed".

A store that exposes no metadata-only usage ledger (closed-default Grok
consent) can never produce data on this machine. That is a known, permanent
ABSENCE — categorically unlike a failed read — so the sweep drops the
reader from ``token_sources`` and carries on with the rest rather than
vetoing the whole snapshot.

This is deliberately NOT keyed on ``unsupported``. Codex returns
``unsupported`` when it finds a ledger it cannot attribute: that means
"real usage exists here that I could not read". Track 31A isolates that
to the failing reader (dropped and declared); it is still not treated as
absence.

Pinned as a SUBSET of ``_HOST_READ_REASONS`` by
``test_absent_reasons_are_real_reader_reasons``: a rename on the
``host_usage.Reason`` side would otherwise empty this set silently and treat
an honest absence as a failed read."""

_HOST_PERMANENT_REASONS = frozenset(host_usage.PERMANENT_REASONS)
"""Derived from the reader's standing-blocker policy."""

HOST_READER_SOURCE_GATE: dict[str, str | None] = {
    "codex": "codex",
    # Muse is a scoped sync source too (``type: "muse"``, hardcoded
    # ``memory/``). Source-enabled is consent, matching Codex;
    # there is no separate retro bit.
    "muse": "muse",
    "agy": "agy",
    # Grok Build is a sync source (``type: "grok"``) but its usage consent is the
    # ``config.grok_usage_consented`` verdict, passed as ``grok_consented``; this
    # entry names the source its stop remedy disables.
    "grok": "grok",
}
"""Which enabled sync source each reader's consent derives from.

A reader that parses a host's local store only runs when the user enabled that
host as a source. The Claude session walk has always been gated this way
(``_enabled_claude_paths``); the host readers shipped without it, which meant a
user who declined the ``codex`` source still had `~/.codex/sessions` parsed and
their totals published to the fleet. Only aggregates ever crossed the boundary,
but "we read it unless you read the README" is the wrong default for a tool
whose whole premise is scoped, opt-in sync."""

WARMABLE_HOST_READERS: frozenset[str] = frozenset({"codex", "grok", "muse", "agy"})
"""Readers with cached totals an attended warm can populate.

A future reader whose cache stores no totals must not be added here.
Every current live reader is warmable; that is not the contract — the
useful pin is that every warmable name is a live reader."""


@dataclass(frozen=True)
class HostUsageCapture:
    """The outcome of one host-reader sweep.

    ``hosts is None`` means NO consulted reader completed (or the sweep expired
    before any reader was invoked) and the caller must omit the whole snapshot:
    no invented zero. An empty dict (``complete`` True) is a real completed
    empty scan and is healthy — a machine with no host data, or whose enabled
    readers were all absent sources.

    A reader that failed is listed in ``dropped`` as ``(reader, reason)`` and
    is not in ``token_sources``. Other readers still contribute. ``reader`` /
    ``reason`` remain the sweep-level labels for the no-row case (pre-invoke
    deadline, or every reader failed — then they mirror the first dropped
    pair). Never a path, transcript excerpt, SQL fragment, or raw exception.
    """

    hosts: dict[str, dict[str, token_usage.Usage]] | None
    reader: str = ""
    reason: str = ""
    token_sources: tuple[str, ...] = ()
    """The readers that actually CONTRIBUTED to ``hosts`` this sweep.

    Per-push, not a constant: a host the user has not enabled as a source is
    never invoked, and one whose store can never hold a ledger is dropped. Both
    are honest absences, and the row says so rather than implying every built-in
    reader was consulted."""
    dropped: tuple[tuple[str, str], ...] = ()
    """``(reader, reason)`` pairs for readers that failed this sweep.

    Order is invocation order so Codex-first vs Grok-first does not change
    what is observable. Reasons are the closed vocabulary; never a path.
    Absent sources (``no_metadata_ledger``) are not listed here.
    """
    invoked: bool = True
    """False when the sweep expired before calling any reader."""
    tokens_by_day: dict[str, token_usage.DayBucket] | None = None
    """Per-model day buckets, same work as ``hosts``. None iff ``hosts`` is None."""
    partial_days: dict[str, frozenset[str]] = field(default_factory=dict)
    """Reader name → UTC days that reader flagged incomplete this sweep.

    Accumulated beside ``contributed`` in ``_capture_host_usage``, never
    inside ``_merge_host_usage_maps`` (that helper never sees reader
    identity). Day-scoped so ``make_host_usage_snapshot`` can intersect
    with the same ``keep`` set ``hosts`` uses.
    """
    partial: tuple[str, ...] = ()
    """Canonical-order reader names with a nonempty partial-day set.

    Set-union then ``readers``-order rebuild, copying the shipped
    ``token_sources`` idiom. A naive concatenation produces duplicates,
    the acceptor drops the field, and the card silently renders nothing.
    """
    usage_days: dict[str, frozenset[str]] = field(default_factory=dict)
    """Each reader's own day keys, including all-zero buckets, before merging.

    The writer intersects these with its retained days to prove emptiness.
    Model-family membership cannot identify a reader's contribution.
    """
    deadline_evidence: Mapping[str, HostReadEvidence] = field(default_factory=dict)

    @property
    def complete(self) -> bool:
        return self.hosts is not None


@dataclass
class CaptureResult:
    """Data produced by the shared event-capture path.

    This contract intentionally excludes token-cache warming, identity work,
    notices, terminal events, and writes. Push and init have different policy
    for each of those concerns; sharing them here would reintroduce the
    coupling this helper is meant to remove. ``host_capture`` is carried as
    data for the same reason: the tail turns an incomplete sweep into a notice
    plus a returned degradation, init into a notice alone.
    """

    git_rows: list[dict]
    session_rows: list[dict]
    host_rows: list[dict]
    host_capture: HostUsageCapture
    root_discovery: events.GitRootDiscovery
    discovery_errors: list[str]
    session_walk_exceeded_budget: bool
    warn_lock_unavailable: bool
    token_cache_requested: bool
    walk_budget_aborts: int = 0
    walk_errors: int = 0


def _enabled_claude_paths(sources: list[dict]) -> list[Path]:
    """Return the base directory of each ``type=claude`` source resolved by
    ``get_sources()``. Used by ``_run_events_tail`` to feed Track 7B's
    ``walk_session_metadata`` once per claude dir; aggregated into a single
    sessions-snapshot row so pull-merge set-union semantics stay stable
    regardless of how many claude sources are configured."""
    return [Path(s["path"]).expanduser() for s in sources if s.get("type") == "claude"]


def _accepted_kwargs(fn: Callable, **kwargs: object) -> dict[str, object]:
    """Subset of ``kwargs`` the (possibly test-patched) ``fn`` accepts.

    Warmer budget kwargs (Track 85A d9) must not break one-arg monkeypatches
    of ``warm_host_cache_inline`` / ``warm_token_cache_inline``.
    """
    try:
        params = inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return {}
    if any(p.kind is inspect.Parameter.VAR_KEYWORD for p in params.values()):
        return dict(kwargs)
    return {key: value for key, value in kwargs.items() if key in params}


def _identity_inputs_digest_for_push(
    config: Mapping[str, object] | None,
    discovery: events.GitRootDiscovery,
    *,
    quiet: bool,
) -> str | None:
    """Input digest for an attended push over a complete root set, else None.

    Autopush (``quiet``) keeps its budget and never refreshes early. A partial
    discovery (budget expiry or a prober error) cannot persist a refresh, so
    passing a digest would re-gather on every attended push.
    """
    if quiet or events.classify_discovery(discovery) == "partial":
        return None
    return events.identity_inputs_digest(config, discovery.roots)


def _decide_token_walk_policy(
    claude_paths: list[Path],
    *,
    quiet: bool,
    warm_deadline_s: float | None = None,
) -> bool:
    """Return True if the events tail should aggregate token data this push.

    Side effect: when cold cache + (interactive OR detected upgrade
    transition), runs ``warm_token_cache_inline`` to populate the cache
    BEFORE the tail walk starts. False return means cold cache + no warm
    eligibility (autopush, no transition) — emit a notice and skip.

    Four policies:

    1. **Cache already warm**: return True. Tail walk picks up cache hits
       on every existing jsonl, walks only newly-touched ones.

    2. **Cold + interactive (``quiet=False``)**: telegraph one-time warm
       cost, run ``warm_token_cache_inline``, return True.

    3. **Cold + autopush + transition fired**: warm silently using the
       ``warm_token_cache_inline`` default budget. The transition flag is
       set by the call to ``upgrade.run_transition_hook`` earlier in the
       same process — its presence (not a budget bump) is what unlocks
       this path on autopush.

    4. **Cold + autopush + no transition**: emit ``mm: notice: token cache
       not warm; run 'mm push' to populate`` and return False (skip token
       aggregation this push).
    """
    if not claude_paths:
        return False
    try:
        is_cold = token_usage.is_cache_cold()
    except OSError:
        return False
    if not is_cold:
        return True
    transition = upgrade.last_transition_seen()
    if quiet and transition is None:
        # The tail records the corresponding token-walk omission below; this
        # explanatory notice must not count the same skipped work a second time.
        token_usage._diagnostic("mm: notice: token cache not warm; run 'mm push' to populate\n")
        return False
    if not quiet:
        token_usage._diagnostic("mm: warming token cache (one-time, ~3s)...\n")
    try:
        warm_kwargs = (
            _accepted_kwargs(token_usage.warm_token_cache_inline, deadline_s=warm_deadline_s)
            if warm_deadline_s is not None
            else {}
        )
        token_usage.warm_token_cache_inline(claude_paths, **warm_kwargs)
    except Exception as e:
        token_usage._diagnostic(f"mm: notice: token cache warm failed: {_exception_detail(e)}\n")
        return False
    return True


def _default_host_readers(
    sources: list[dict],
    *,
    grok_consented: bool = False,
) -> tuple[tuple[str, HostReader], ...]:
    """The built-in readers the user has CONSENTED to, in their fixed order.

    A reader whose host is not an enabled sync source is not invoked at all —
    see ``HOST_READER_SOURCE_GATE``. Grok Build is selected only when
    ``grok_consented`` is true (``config.grok_usage_consented``, which honors both the
    ``grok`` source and ``[retro] grok_host_usage``); every caller passes the same verdict
    so push capture, status, diag and the recapture notice agree.

    Module-qualified lookups on purpose (docs/invariants/README.md's
    dead-alias rule in reverse): a from-import would bind this module's own global, so a test
    patching ``hosts/codex.py`` would never reach it.
    """
    enabled = {s.get("name") for s in sources if isinstance(s.get("name"), str)}
    chosen: list[tuple[str, HostReader]] = []
    if HOST_READER_SOURCE_GATE["codex"] in enabled:
        chosen.append(("codex", codex_host.read_codex_usage))
    if grok_consented:

        def _read_grok(
            *, deadline: float, progress: Callable[[int, int], None] | None = None
        ) -> host_usage.HostUsageResult:
            extra = (
                _accepted_kwargs(grok_host.read_grok_usage, progress=progress)
                if progress is not None
                else {}
            )
            return grok_host.read_grok_usage(deadline=deadline, consented=True, **extra)

        chosen.append(("grok", _read_grok))
    if HOST_READER_SOURCE_GATE["muse"] in enabled:

        def _read_muse(
            *, deadline: float, progress: Callable[[int, int], None] | None = None
        ) -> host_usage.HostUsageResult:
            extra = (
                _accepted_kwargs(host_usage.read_muse_usage, progress=progress)
                if progress is not None
                else {}
            )
            return host_usage.read_muse_usage(deadline=deadline, consented=True, **extra)

        chosen.append(("muse", _read_muse))
    if HOST_READER_SOURCE_GATE["agy"] in enabled:

        def _read_agy(
            *, deadline: float, progress: Callable[[int, int], None] | None = None
        ) -> host_usage.HostUsageResult:
            extra = (
                _accepted_kwargs(host_usage.read_agy_usage, progress=progress)
                if progress is not None
                else {}
            )
            return host_usage.read_agy_usage(deadline=deadline, consented=True, **extra)

        chosen.append(("agy", _read_agy))
    return tuple(chosen)


_HOST_PROGRESS_LABELS: dict[str, str] = {
    "codex": "Codex",
    "grok": "Grok Build",
    "muse": "Muse",
    "agy": "Antigravity",
}


def _host_progress_label(name: str) -> str:
    if name in _HOST_PROGRESS_LABELS:
        return _HOST_PROGRESS_LABELS[name]
    descriptor = host_registry.HOST_READER_DIAGS.get(name)
    return descriptor.label if descriptor is not None else name


def consented_host_readers(
    config: dict,
    sources: Sequence[dict],
) -> list[tuple[str, HostReader]]:
    """Return consented host readers using the shared Grok consent verdict."""
    return _default_host_readers(
        sources,
        grok_consented=mm_config.grok_usage_consented(config),
    )


def _capture_host_usage(
    readers: Sequence[tuple[str, HostReader]],
    *,
    deadline: float,
    now: Callable[[], float] = time.monotonic,
    concurrent: bool | None = None,
    phase_deadline: float | None = None,
    budget_ms_override: int | None = None,
    accumulate_budget: bool = False,
    before_read: Callable[[], None] | None = None,
    preserve_budget_for: frozenset[str] = frozenset(),
) -> HostUsageCapture:
    """Read consented hosts with an equal per-provider deadline, concurrently when safe.

    Every enabled reader receives its own ``allowance_s = deadline - initial_now``
    deadline from its own start time; an early-finishing reader returns immediately
    without holding unused time, and a slow reader never shrinks a sibling's
    deadline. Production multi-reader sweeps (``now is time.monotonic``) run in a
    thread pool with copied ``contextvars`` and canonical-order merging; synthetic
    clocks stay sequential unless ``concurrent=True``. An attended shared phase
    also caps each reader's deadline and vetoes starts after expiry.

    Reader-scoped for FAILURES (Track 31A): a file/record failure still fails
    that whole reader, but a reader failure no longer discards the others.
    Publish no row only when no reader completed, or the sweep expired before any
    reader was invoked.

    A source that can never hold a ledger is NOT a failure (see
    ``_HOST_ABSENT_REASONS``). It is omitted from ``token_sources`` and from
    ``dropped``.

    A reader that raises ``Exception`` is caught here and normalized to
    ``unavailable``; ``BaseException`` propagates to the caller.
    """
    merged: dict[str, dict[str, token_usage.Usage]] = {}
    merged_by_day: dict[str, token_usage.DayBucket] = {}
    contributed: list[str] = []
    usage_days: dict[str, frozenset[str]] = {}
    dropped: list[tuple[str, str]] = []
    partial_days: dict[str, frozenset[str]] = {}
    names_in_order = tuple(name for name, _ in readers)
    total_readers = len(readers)
    if total_readers == 0:
        return HostUsageCapture(
            merged,
            token_sources=(),
            dropped=(),
            tokens_by_day=merged_by_day,
            partial_days={},
            partial=False,
            usage_days={},
        )
    if phase_deadline is not None:
        deadline = min(deadline, phase_deadline)
    initial_now = now()
    if initial_now >= deadline:
        return HostUsageCapture(None, names_in_order[0], "deadline", invoked=False)

    allowance_s = deadline - initial_now
    use_concurrent = (
        (total_readers > 1 and now is time.monotonic)
        if concurrent is None
        else (bool(concurrent) and total_readers > 1)
    )

    progress_enabled = _PROGRESS.get() is not None
    progress_lock = threading.Lock()
    unfinished: list[str] = list(names_in_order)
    latest_counts: dict[str, tuple[int, int]] = {}
    reader_starts: dict[str, float] = {}
    completed_readers = 0
    if progress_enabled:
        _progress("Capturing host usage", 0, total_readers, "readers")

    def _make_item_progress(reader_name: str) -> Callable[[int, int], None]:
        def _on_item(done: int, total: int) -> None:
            with progress_lock:
                latest_counts[reader_name] = (done, total)
                if unfinished and unfinished[0] == reader_name:
                    _progress(
                        f"Reading {_host_progress_label(reader_name)} usage",
                        done,
                        total,
                        "",
                        started_at=reader_starts[reader_name],
                    )

        return _on_item

    def _finish_progress(reader_name: str) -> None:
        nonlocal completed_readers
        if not progress_enabled:
            return
        with progress_lock:
            completed_readers += 1
            if reader_name in unfinished:
                unfinished.remove(reader_name)
            if latest_counts:
                if unfinished:
                    nxt = unfinished[0]
                    done, total = latest_counts.get(nxt, (0, 0))
                    _progress(
                        f"Reading {_host_progress_label(nxt)} usage",
                        done,
                        total,
                        "",
                        started_at=reader_starts.get(nxt),
                    )
            else:
                _progress("Capturing host usage", completed_readers, total_readers, "readers")

    def _run_one(
        name: str, read: HostReader
    ) -> tuple[host_usage.HostUsageResult | None, int, int, bool]:
        call_kwargs = (
            _accepted_kwargs(read, progress=_make_item_progress(name)) if progress_enabled else {}
        )
        if progress_enabled:
            with progress_lock:
                start = now()
                reader_starts[name] = start
        else:
            start = now()
        reader_deadline = start + allowance_s
        if phase_deadline is not None:
            reader_deadline = min(reader_deadline, phase_deadline)
        budget_ms = (
            budget_ms_override
            if budget_ms_override is not None
            else max(0, round((reader_deadline - start) * 1000))
        )
        if before_read is not None:
            before_read()
        try:
            if start >= reader_deadline:
                return None, 0, budget_ms, False
            result = read(deadline=reader_deadline, **call_kwargs)
            elapsed_ms = max(0, round((now() - start) * 1000))
            return result, elapsed_ms, budget_ms, True
        except Exception as e:
            elapsed_ms = max(0, round((now() - start) * 1000))
            # The breadcrumb reason stays a closed vocabulary, but the TYPE
            # goes to stderr like every other swallow in this module. Without
            # it a `TypeError` regression inside a reader is indistinguishable
            # from a benign transient and can crash-loop on every push while
            # the breadcrumb calmly promises a retry.
            token_usage._diagnostic(
                f"mm: notice: host reader {name} raised: {_exception_detail(e)}\n"
            )
            return None, elapsed_ms, budget_ms, True
        finally:
            _finish_progress(name)

    if use_concurrent:
        with ThreadPoolExecutor(max_workers=total_readers, thread_name_prefix="mm-host") as pool:
            futures = [
                (name, pool.submit(contextvars.copy_context().run, _run_one, name, read))
                for name, read in readers
            ]
            raw_outcomes = [(name, fut.result()) for name, fut in futures]
    else:
        raw_outcomes = [(name, _run_one(name, read)) for name, read in readers]

    invoked = False
    for name, (result, elapsed_ms, budget_ms, ran) in raw_outcomes:
        invoked |= ran
        label = f"{_host_progress_label(name)} usage"
        counts = latest_counts.get(name)
        done, total = counts if counts is not None else (None, None)
        if not ran:
            status = "deadline"
            dropped.append((name, "deadline"))
        elif result is None:
            status = "error"
            dropped.append((name, _HOST_UNKNOWN_REASON))
        elif not result.complete:
            reason = result.reason if result.reason in _HOST_READ_REASONS else _HOST_UNKNOWN_REASON
            if reason in _HOST_ABSENT_REASONS:
                # Not installed, in effect. Drop it silently and keep going —
                # the row will name only the sources that actually contributed.
                status = "skipped"
            else:
                status = "deadline" if reason == "deadline" else "error"
                dropped.append((name, reason))
        else:
            status = "ok"
            contributed.append(name)
            usage_days[name] = frozenset(day for days in result.hosts.values() for day in days)
            if result.partial_days:
                partial_days[name] = frozenset(result.partial_days)
            _merge_host_usage_maps(merged, result.hosts, merged_by_day, result.tokens_by_day)
        _record_phase(
            f"host:{name}",
            label,
            elapsed_ms,
            budget_ms=None if name in preserve_budget_for else budget_ms,
            completed=done,
            total=total,
            status=status,
            accumulate=True,
            accumulate_budget=accumulate_budget,
        )
    if contributed or not dropped:
        return HostUsageCapture(
            merged,
            token_sources=tuple(contributed),
            dropped=tuple(dropped),
            tokens_by_day=merged_by_day,
            partial_days=dict(partial_days),
            partial=_canonical_partial(names_in_order, partial_days),
            usage_days=usage_days,
        )
    first_reader, first_reason = dropped[0]
    return HostUsageCapture(
        None, first_reader, first_reason, dropped=tuple(dropped), invoked=invoked
    )


def _merge_host_usage_maps(
    target: dict[str, dict[str, token_usage.Usage]],
    source: dict[str, dict[str, token_usage.Usage]],
    target_by_day: dict[str, token_usage.DayBucket],
    source_by_day: dict[str, token_usage.DayBucket] | None,
) -> None:
    """Add a completed reader's buckets to ``target`` without aliasing it.

    A (family, UTC day) collision is possible because classification follows
    model IDs, not reader identity: different readers can share a canonical
    family, including ``other`` for unrecognized models. The merge sums
    TOKEN_FIELDS at every level so a shallow map update cannot silently drop
    whichever reader landed first. The same collision rule applies one level
    down on model id.
    """
    for family, days in source.items():
        target_days = target.setdefault(family, {})
        for day, usage in days.items():
            bucket = target_days.setdefault(day, token_usage.zero_model_bucket())
            token_usage.merge_usage_bucket(bucket, usage)
    if source_by_day:
        token_usage.merge_token_days(target_by_day, source_by_day)


def _merge_partial_days(
    *maps: dict[str, frozenset[str]],
) -> dict[str, frozenset[str]]:
    """Set-union per reader, copying so mutating an input cannot alias out."""
    days: dict[str, set[str]] = {}
    for mapping in maps:
        for name, values in mapping.items():
            days.setdefault(name, set()).update(values)
    return {name: frozenset(values) for name, values in days.items() if values}


def _canonical_partial(
    names_in_order: Sequence[str],
    partial_days: dict[str, frozenset[str]],
) -> tuple[str, ...]:
    """Rebuild the partial reader list in ``readers`` order. No duplicates."""
    return tuple(name for name in names_in_order if name in partial_days)


def _merge_warm_retry_capture(
    initial: HostUsageCapture,
    retry: HostUsageCapture,
    *,
    readers: Sequence[tuple[str, HostReader]],
    retried_names: set[str],
) -> HostUsageCapture:
    """Preserve completed first-pass readers while replacing retried outcomes.

    A warm retry only re-runs readers that were dropped for ``deadline``. Its
    output is therefore disjoint from the first pass's contributors, so the two
    host maps can be safely added. Replacing the entire capture would let a
    flaky already-completed reader erase truthful first-pass totals.
    """
    merged: dict[str, dict[str, token_usage.Usage]] = {}
    merged_by_day: dict[str, token_usage.DayBucket] = {}
    if initial.hosts is not None:
        _merge_host_usage_maps(merged, initial.hosts, merged_by_day, initial.tokens_by_day)
    if retry.hosts is not None:
        _merge_host_usage_maps(merged, retry.hosts, merged_by_day, retry.tokens_by_day)

    names_in_order = tuple(name for name, _ in readers)
    contributed = set(initial.token_sources) | set(retry.token_sources)
    dropped_by_name = {
        name: reason
        for name, reason in initial.dropped
        if name not in retried_names or not retry.invoked
    }
    dropped_by_name.update(retry.dropped)
    token_sources = tuple(name for name in names_in_order if name in contributed)
    dropped = tuple(
        (name, dropped_by_name[name])
        for name in names_in_order
        if name in dropped_by_name and name not in contributed
    )
    partial_days = _merge_partial_days(initial.partial_days, retry.partial_days)
    partial = _canonical_partial(names_in_order, partial_days)
    usage_days = {**initial.usage_days, **retry.usage_days}

    if initial.complete or retry.complete:
        return HostUsageCapture(
            merged,
            token_sources=token_sources,
            dropped=dropped,
            invoked=True,
            tokens_by_day=merged_by_day,
            partial_days=partial_days,
            partial=partial,
            usage_days=usage_days,
        )
    if dropped:
        first_reader, first_reason = dropped[0]
        return HostUsageCapture(
            None,
            first_reader,
            first_reason,
            dropped=dropped,
            invoked=True,
        )
    return HostUsageCapture(None, invoked=True)


def _warm_host_cache_with_notice(reader: str = "codex") -> None:
    """Attended notice only; the capture core contains and publishes the read."""
    token_usage._diagnostic(f"mm: reading {reader} usage (bounded by the capture budget)...\n")


@dataclass(frozen=True)
class HostReadEvidence:
    last_deadline_allotted_ms: int | None = None
    last_complete_ms: int | None = None
    last_complete_at: str | None = None
    files_cached: int | None = None
    files_on_disk: int | None = None


def host_read_age(timestamp: str | None) -> str:
    """Age of validated local cache metadata; future clocks are not fresh reads."""
    if timestamp is None:
        return "unknown"
    try:
        when = datetime.fromisoformat(timestamp)
        seconds = (datetime.now(timezone.utc) - when).total_seconds()
    except (TypeError, ValueError, OverflowError):
        return "unknown"
    if seconds < 0:
        return "in the future"
    for unit, width in (("d", 86400), ("h", 3600), ("m", 60)):
        if seconds >= width:
            return f"{int(seconds // width)} {unit} ago"
    return f"{int(seconds)} s ago"


_HOST_DISPLAY_NAMES = {
    "codex": "Codex",
    "grok": "Grok Build",
    "muse": "Muse",
    "agy": "Antigravity",
}
"""Closed display names for the no-release clause; an unknown reader shows its id."""


def _host_stop_remedy(reader: str) -> str:
    """The step that stops mm retrying a reader, lower-cased to follow ``or``."""
    if HOST_READER_SOURCE_GATE.get(reader) is None:
        return mm_config.host_usage_consent_remedy(reader, enabled=False).removesuffix(".").lower()
    return f"run `mm disable-source {reader}`"


def _no_release_reads_clause(readers: Sequence[str]) -> str:
    """What to say when this mm is the newest known and still cannot read a format.

    Names only closed-vocabulary readers, carries no ``; `` (the notice is prose,
    not a delimited schema) and never the token ``mm update``: updating cannot
    help until a release reads the format.
    """
    names = " and ".join(_HOST_DISPLAY_NAMES.get(reader, reader) for reader in readers)
    if len(readers) == 1:
        owned = f"{_HOST_DISPLAY_NAMES.get(readers[0], readers[0])}'s current record format"
        reads = f"this mm can't read {owned}"
    else:
        reads = "this mm can't read their current record formats"
    stop = ", or ".join(_host_stop_remedy(reader) for reader in readers)
    return (
        f"{names} usage not captured: {reads}, and no newer mm can yet. "
        f"See `mm diag`, or {stop} to stop retrying."
    )


def _deadline_read_evidence(reader: str) -> HostReadEvidence:
    """Count on-disk and cached items for a deadline-stopped reader."""
    try:
        locked = False
        if reader == "codex":
            with codex_host.locked_json_snapshot(codex_host.CACHE_PATH, blocking=False) as snap:
                locked = snap.state == "lock_failed"
        diag = {} if locked else host_registry.reader_usage_diag(reader, count_logs=True)
    except Exception:
        diag = {}
    if isinstance(diag, Mapping):
        return HostReadEvidence(
            files_on_disk=diag.get("files_on_disk"),
            files_cached=diag.get("files_cached"),
        )
    return HostReadEvidence()


def _evidence_left(evidence: HostReadEvidence | None) -> int | None:
    """Return ``max(0, files_on_disk - files_cached)`` when both counts are ints."""
    if (
        evidence is not None
        and type(evidence.files_on_disk) is int
        and type(evidence.files_cached) is int
    ):
        return max(0, evidence.files_on_disk - evidence.files_cached)
    return None


@dataclass(frozen=True)
class CaptureProgress:
    """Validated machine-local progress figures carried to unattended captures."""

    host: Mapping[str, int] = field(default_factory=dict)
    git: int | None = None


def _valid_progress_entry(entry: object, *, now: datetime) -> int | None:
    if not isinstance(entry, Mapping):
        return None
    left = entry.get("left")
    raw_ts = entry.get("saved_at")
    if type(left) is not int or not (1 <= left <= events.MAX_PENDING_LEFT):
        return None
    if not isinstance(raw_ts, str):
        return None
    try:
        saved_at = datetime.fromisoformat(raw_ts)
    except ValueError:
        return None
    if saved_at.tzinfo is None or saved_at.utcoffset() is None:
        return None
    if not (now - CAPTURE_PROGRESS_MAX_AGE <= saved_at <= now):
        return None
    return left


def _read_capture_progress(
    device_id: str,
    *,
    now: datetime | None = None,
) -> CaptureProgress:
    """Read carried progress figures without walking or counting anything."""
    current = now or datetime.now(timezone.utc)
    try:
        with lockedjson.locked_json_snapshot(CAPTURE_PROGRESS_PATH, blocking=False) as snap:
            if snap.state != "valid" or not isinstance(snap.data, Mapping):
                return CaptureProgress()
            data = snap.data
            if (
                type(data.get("version")) is not int
                or data.get("version") != 1
                or not isinstance(device_id, str)
                or not device_id
                or data.get("device") != device_id
            ):
                return CaptureProgress()
            raw_host = data.get("host")
            host: dict[str, int] = {}
            if isinstance(raw_host, Mapping):
                for name in events.HOST_USAGE_TOKEN_SOURCES:
                    left = _valid_progress_entry(raw_host.get(name), now=current)
                    if left is not None:
                        host[name] = left
            git = _valid_progress_entry(data.get("git"), now=current)
            return CaptureProgress(host=host, git=git)
    except Exception:
        return CaptureProgress()


def _record_host_progress(
    capture: HostUsageCapture,
    *,
    device_id: str,
    attended: bool,
    now: datetime | None = None,
) -> None:
    """Persist or prune host-reader progress figures after a host capture."""
    if not isinstance(device_id, str) or not device_id:
        return
    current = now or datetime.now(timezone.utc)
    current_iso = current.isoformat()
    deadline_readers = {
        name
        for name, reason in capture.dropped
        if reason == "deadline" and name in events.HOST_USAGE_TOKEN_SOURCES
    }
    desired_counts: dict[str, dict[str, object]] = {}
    for name in events.HOST_USAGE_TOKEN_SOURCES:
        if name not in deadline_readers:
            continue
        left = _evidence_left(capture.deadline_evidence.get(name))
        if type(left) is int and 1 <= left <= events.MAX_PENDING_LEFT:
            desired_counts[name] = {"left": left, "saved_at": current_iso}
    try:
        with lockedjson.locked_json_snapshot(CAPTURE_PROGRESS_PATH, blocking=False) as snap:
            if not attended and not desired_counts:
                if (
                    snap.state != "valid"
                    or not isinstance(snap.data, Mapping)
                    or type(snap.data.get("version")) is not int
                    or snap.data.get("version") != 1
                    or snap.data.get("device") != device_id
                ):
                    return
                raw_host = snap.data.get("host")
                if raw_host is None or (
                    isinstance(raw_host, Mapping)
                    and all(
                        isinstance(k, str) and k in deadline_readers and isinstance(v, Mapping)
                        for k, v in raw_host.items()
                    )
                ):
                    return
            elif not desired_counts:
                if snap.state == "missing":
                    return
                if (
                    snap.state == "valid"
                    and isinstance(snap.data, Mapping)
                    and type(snap.data.get("version")) is int
                    and snap.data.get("version") == 1
                    and snap.data.get("device") == device_id
                    and "host" not in snap.data
                ):
                    return
        with lockedjson.locked_json_rmw(
            CAPTURE_PROGRESS_PATH,
            on_contention="raise",
            retry_intervals=(),
        ) as ljson:
            same_envelope = (
                ljson.read_state == "valid"
                and type(ljson.data.get("version")) is int
                and ljson.data.get("version") == 1
                and ljson.data.get("device") == device_id
            )
            other_git = (
                ljson.data.get("git")
                if same_envelope and isinstance(ljson.data.get("git"), Mapping)
                else None
            )
            if attended:
                new_host = desired_counts
            else:
                existing_host = (
                    ljson.data.get("host")
                    if same_envelope and isinstance(ljson.data.get("host"), Mapping)
                    else {}
                )
                new_host = {
                    k: v
                    for k, v in existing_host.items()
                    if isinstance(k, str) and k in deadline_readers and isinstance(v, Mapping)
                }
                new_host.update(desired_counts)
            target: dict[str, object] = {"version": 1, "device": device_id}
            if new_host:
                target["host"] = new_host
            if other_git is not None:
                target["git"] = other_git
            if ljson.read_state == "valid" and ljson.data == target:
                ljson.write_on_exit = False
            else:
                ljson.data.clear()
                ljson.data.update(target)
    except Exception:
        pass


def _record_git_progress(
    *,
    device_id: str,
    published: int | None,
    clear: bool,
    now: datetime | None = None,
) -> None:
    """Persist or clear the Git repositories-left figure after a confirmed append."""
    if not isinstance(device_id, str) or not device_id:
        return
    valid_published = (
        published if type(published) is int and 1 <= published <= events.MAX_PENDING_LEFT else None
    )
    if valid_published is None and not clear:
        return
    current = now or datetime.now(timezone.utc)
    current_iso = current.isoformat()
    try:
        if valid_published is None:
            with lockedjson.locked_json_snapshot(CAPTURE_PROGRESS_PATH, blocking=False) as snap:
                if (
                    snap.state != "valid"
                    or not isinstance(snap.data, Mapping)
                    or type(snap.data.get("version")) is not int
                    or snap.data.get("version") != 1
                    or snap.data.get("device") != device_id
                    or "git" not in snap.data
                ):
                    return
        with lockedjson.locked_json_rmw(
            CAPTURE_PROGRESS_PATH,
            on_contention="raise",
            retry_intervals=(),
        ) as ljson:
            same_envelope = (
                ljson.read_state == "valid"
                and type(ljson.data.get("version")) is int
                and ljson.data.get("version") == 1
                and ljson.data.get("device") == device_id
            )
            other_host = (
                ljson.data.get("host")
                if same_envelope
                and isinstance(ljson.data.get("host"), Mapping)
                and ljson.data.get("host")
                else None
            )
            target: dict[str, object] = {"version": 1, "device": device_id}
            if other_host is not None:
                target["host"] = other_host
            if valid_published is not None:
                target["git"] = {"left": valid_published, "saved_at": current_iso}
            if ljson.read_state == "valid" and ljson.data == target:
                ljson.write_on_exit = False
            else:
                ljson.data.clear()
                ljson.data.update(target)
    except Exception:
        pass


def _attach_git_pending_left(
    capture: CaptureResult,
    mm_event: dict,
    left: int | None,
) -> int | None:
    """Attach a positive ``pending_left`` count to ``mm_event`` and ``capture.git_rows``."""
    if type(left) is not int or not (1 <= left <= events.MAX_PENDING_LEFT):
        return None
    git_capture = mm_event.get("git_capture")
    if isinstance(git_capture, dict):
        git_capture["pending_left"] = left
    for row in capture.git_rows:
        row_capture = row.get("git_capture")
        if isinstance(row_capture, dict):
            row_capture["pending_left"] = left
    return left


def _capture_skip_phrase(
    reader: str,
    reason: str,
    *,
    attended: bool,
    evidence: HostReadEvidence | None = None,
    config: dict | None = None,
) -> str:
    """Build a notice for a reader the capture caller already consented to.

    Keep inventory reads here, outside the pure formatter also used by run
    evidence to enumerate its closed vocabulary without any host consent.
    """
    if evidence is None and attended and reason == "deadline" and reader in HOST_READER_SOURCE_GATE:
        evidence = _deadline_read_evidence(reader)
    no_release_reads: tuple[str, ...] = ()
    if reason in _HOST_PERMANENT_REASONS and config is not None:
        try:
            view = upgrade.cached_upgrade_view(config)
        except Exception:
            pass
        else:
            if view.state == "current":
                no_release_reads = (reader,)
    return _host_skip_phrase(
        reader,
        reason,
        readiness="ready",
        no_release_reads=no_release_reads,
        evidence=evidence,
        attended=attended,
    )


def _host_skip_phrase(
    reader: str,
    reason: str,
    *,
    readiness: mm_config.UsageCaptureReadiness,
    upgrade_required: bool = False,
    no_release_reads: Sequence[str] = (),
    verb: Literal["push", "init"] = "push",
    evidence: HostReadEvidence | None = None,
    in_diag: bool = False,
    attended: bool = False,
) -> str:
    """Closed-vocabulary reader remedy; callers escape at their display sink.

    ``no_release_reads`` names the unsupported readers whose format no release
    reads yet, decided by status/diag, by ``_capture_skip_phrase`` when its
    caller supplies ``config`` (attended push and the events tail), and by
    ``_run_events_backfill`` under the same guarded cached-upgrade-view read.
    """
    phrase = (
        f"host-usage snapshot skipped ({reader} {reason}) — "
        "content sync and git/session capture unaffected"
    )
    if readiness != "ready":
        return f"{phrase}. {mm_config.usage_capture_remedy(readiness, reader=reader)}"
    if no_release_reads and reason not in _HOST_PERMANENT_REASONS:
        return f"{phrase}. {_no_release_reads_clause(no_release_reads)}"
    if upgrade_required and reason not in _HOST_PERMANENT_REASONS:
        return (
            f"{phrase}. A consented reader has an unsupported record format; "
            "run mm update before refreshing usage."
        )
    if reason in _HOST_PERMANENT_REASONS:
        if reader in no_release_reads:
            return f"{phrase}. {_no_release_reads_clause((reader,))}"
        return (
            f"{phrase}. {reader} wrote a record this version cannot read. "
            f"A newer mm may read it: run `mm update`, or {_host_stop_remedy(reader)} "
            "to stop retrying."
        )
    if reason == "deadline":
        left = _evidence_left(evidence)
        if type(left) is int and left > 0:
            return (
                f"{reader} usage catching up ({left} left) — "
                "content sync and git/session capture unaffected. "
                f"The next attended mm push continues it; see {HOST_USAGE_CAPTURE_URL}."
            )
        if attended:
            return (
                f"{phrase}. Attended warming also exhausted its allowance. "
                "Check mm diag for cached progress and the last complete read; the next "
                f"attended mm push retries automatically. See {HOST_USAGE_CAPTURE_URL}."
            )
        if evidence is not None:

            def shown(value: int | None) -> str:
                return "unknown" if value is None else str(value)

            unit = {"muse": "session logs", "agy": "conversation DBs", "grok": "sessions"}.get(
                reader, "rollouts"
            )
            progress = (
                f"{shown(evidence.files_cached)} of {shown(evidence.files_on_disk)} {unit} cached"
            )
            return (
                f"{phrase}. Last read allowed {shown(evidence.last_deadline_allotted_ms)} ms; "
                f"last complete read {shown(evidence.last_complete_ms)} ms "
                f"({host_read_age(evidence.last_complete_at)}); "
                f"{progress}. "
                "Run `mm push` to refresh usage and warm cold readers. "
                "If the last complete read is over what an attended push allows, raise "
                "`[retro] attended_capture_cap_ms`; keep it at least `capture_budget_ms`. "
                "Host capture and warm retries get three fifths of that cap; "
                f"see {HOST_USAGE_CAPTURE_URL}."
            )
        compare = (
            "; compare the last complete read with the budget"
            if in_diag
            else ", then `mm diag` to compare the last complete read with the budget"
        )
        return (
            f"{phrase}. The {reader} read did not finish inside this {verb}'s read budget. "
            f"An attended mm push can warm cold readers{compare}; "
            f"see {HOST_USAGE_CAPTURE_URL}."
        )
    diag = "" if in_diag else "; `mm diag` shows the reader's state"
    return f"{phrase}. Attended mm push refreshes usage automatically{diag}."


def _configured_device_name(config: dict) -> str | None:
    """Return the trimmed local device name from config, or None when absent/blank."""
    if not isinstance(config, dict):
        return None
    dev = config.get("device")
    if not isinstance(dev, dict):
        return None
    raw = dev.get("name")
    if not isinstance(raw, str):
        return None
    cleaned = raw.strip()
    return cleaned or None


def _capture_host_snapshot(
    device_id: str,
    host_readers: Sequence[tuple[str, HostReader]],
    *,
    host_budget_ms: int,
    warm_host_cache: Callable[[str], None] | None = None,
    before_read: Callable[[], None] | None = None,
    preserve_budget_for: frozenset[str] = frozenset(),
    warm_deadline_evidence: Mapping[str, HostReadEvidence] | None = None,
    device_name: str | None = None,
) -> tuple[HostUsageCapture, list[dict]]:
    """One bounded sweep, one warm/retry, at most one row. No writes.

    tail ─────┐
    backfill ─┼─> shared event capture ─> this helper
    attended push ────────────────────> this helper

    Wrappers own notices and persistence; autopush supplies no warm callback.

    Tracks 85A/124A: the total stashed by ``resolve_host_read_budget`` is the
    attended scan cap, or the capture budget for init. Sweep + inline warm
    share one phase deadline of at most three fifths of that total;
    legacy-key-only configs instead keep a fresh allowance per warm retry.
    Sequential warm retries hold a reserve for each later retry. Elapsed
    attended time is recorded for the events tail.
    """
    global _attended_host_elapsed_s, _pending_capture_budget_ms
    started = time.monotonic()
    _attended_host_elapsed_s = None
    capture_ms = _pending_capture_budget_ms
    _pending_capture_budget_ms = None
    phase_deadline = (
        started + _host_phase_ms(capture_ms) / 1000.0 if capture_ms is not None else None
    )
    sweep_extra: dict[str, object] = {}
    if phase_deadline is not None:
        sweep_extra["phase_deadline"] = phase_deadline
    if before_read is not None:
        sweep_extra["before_read"] = before_read
    if preserve_budget_for:
        sweep_extra["preserve_budget_for"] = preserve_budget_for
    sweep_kwargs = _accepted_kwargs(_capture_host_usage, **sweep_extra) if sweep_extra else {}
    host_capture = _capture_host_usage(
        host_readers, deadline=started + host_budget_ms / 1000.0, **sweep_kwargs
    )
    if not host_capture.invoked and host_capture.reason == "deadline":
        # No reader ran: declare every omission so a failed warm cannot vanish
        # when a sibling's retry succeeds. Non-warmable readers stay declared.
        host_capture = HostUsageCapture(
            None,
            host_capture.reader,
            "deadline",
            dropped=tuple((name, "deadline") for name, _ in host_readers),
            invoked=False,
        )
    deadline_names = {name for name, reason in host_capture.dropped if reason == "deadline"}
    if warm_host_cache is not None:
        # The attended warm IS the retry. Contain it through the same reader
        # boundary, then replace only that reader's first-pass outcome.
        retry_names = [
            name
            for name, _read in host_readers
            if name in deadline_names and name in WARMABLE_HOST_READERS
        ]
        retry_reserve_s = (
            min(_WARM_RETRY_RESERVE_MS, host_budget_ms // (2 * len(host_readers))) / 1000.0
            if len(retry_names) >= 2 and len(host_readers) >= 2
            else 0.0
        )
        for position, name in enumerate(retry_names):

            def warm_read(
                *,
                deadline: float,
                progress: Callable[[int, int], None] | None = None,
            ) -> host_usage.HostUsageResult:
                if before_read is not None:
                    before_read()
                warm_host_cache(name)
                if before_read is not None:
                    before_read()
                remaining = max(0.0, deadline - time.monotonic())
                return host_registry.warm_host_cache_inline(
                    reader=name,
                    **_accepted_kwargs(
                        host_registry.warm_host_cache_inline,
                        budget_s=remaining,
                        **({"progress": progress} if progress is not None else {}),
                    ),
                )

            retry_deadline = (
                # Each retry holds a reserve for the retries after it.
                phase_deadline - retry_reserve_s * (len(retry_names) - position - 1)
                if phase_deadline is not None
                else time.monotonic() + host_usage.DEFAULT_READ_BUDGET_S
            )
            retry_extra: dict[str, object] = (
                {
                    "phase_deadline": retry_deadline,
                    "budget_ms_override": max(0, round((retry_deadline - started) * 1000)),
                    "accumulate_budget": False,
                }
                if phase_deadline is not None
                else {"accumulate_budget": True}
            )
            if before_read is not None:
                retry_extra["before_read"] = before_read
            retry_kwargs = _accepted_kwargs(_capture_host_usage, **retry_extra)
            retry_capture = _capture_host_usage(
                ((name, warm_read),),
                deadline=retry_deadline,
                **retry_kwargs,
            )
            host_capture = _merge_warm_retry_capture(
                host_capture,
                retry_capture,
                readers=host_readers,
                retried_names={name},
            )
    pending_left: dict[str, int] = {}
    if warm_host_cache is not None or warm_deadline_evidence:
        deadline_evidence: dict[str, HostReadEvidence] = {}
        for name, reason in host_capture.dropped:
            if reason == "deadline" and name in HOST_READER_SOURCE_GATE:
                if warm_host_cache is not None:
                    if before_read is not None:
                        before_read()
                    evidence = _deadline_read_evidence(name)
                else:
                    # Catch-up inventories logs only before acquiring the sync lock.
                    evidence = (warm_deadline_evidence or {}).get(name)
                if evidence is None:
                    continue
                deadline_evidence[name] = evidence
                left = _evidence_left(evidence)
                if type(left) is int and 1 <= left <= events.MAX_PENDING_LEFT:
                    pending_left[name] = left
        if deadline_evidence:
            host_capture = HostUsageCapture(
                host_capture.hosts,
                host_capture.reader,
                host_capture.reason,
                token_sources=host_capture.token_sources,
                dropped=host_capture.dropped,
                invoked=host_capture.invoked,
                tokens_by_day=host_capture.tokens_by_day,
                partial_days=host_capture.partial_days,
                partial=host_capture.partial,
                usage_days=host_capture.usage_days,
                deadline_evidence=deadline_evidence,
            )
    if (
        warm_host_cache is None
        and host_capture.hosts is not None
        and any(reason == "deadline" for _name, reason in host_capture.dropped)
    ):
        progress = _read_capture_progress(device_id)
        for name, reason in host_capture.dropped:
            if reason == "deadline" and name in progress.host:
                pending_left.setdefault(name, progress.host[name])
    host_rows: list[dict] = []
    if host_capture.hosts is not None:
        host_rows.append(
            events.make_host_usage_snapshot(
                device=device_id,
                hosts=host_capture.hosts,
                token_sources=host_capture.token_sources,
                degraded_sources=tuple(name for name, _ in host_capture.dropped),
                tokens_by_day=host_capture.tokens_by_day or {},
                partial_days=host_capture.partial_days,
                usage_days=host_capture.usage_days,
                pending_left=pending_left or None,
                **_accepted_kwargs(
                    events.make_host_usage_snapshot,
                    device_name=device_name,
                ),
            )
        )

    if warm_host_cache is not None:
        _attended_host_elapsed_s = time.monotonic() - started
    return host_capture, host_rows


def _capture_event_snapshots(
    config: dict,
    claude_paths: list[Path],
    device_id: str,
    *,
    since: datetime,
    budget_ms: int,
    prepare_token_cache: Callable[[], CacheLockMode],
    host_readers: Sequence[tuple[str, HostReader]],
    root_discovery_budget_ms: int | None = None,
    host_budget_ms: int | None = None,
    git_budget_ms: int | None = None,
    warm_host_cache: Callable[[str], None] | None = None,
    suppress_host_capture: bool = False,
    origin: str | None = None,
    persist: bool = False,
    use_repo_cursors: bool = False,
    session_deadline: float | None = None,
    per_repo_cap_ms: int | None = None,
    before_read: Callable[[], None] | None = None,
    preserve_budget_for: frozenset[str] = frozenset(),
    warm_deadline_evidence: Mapping[str, HostReadEvidence] | None = None,
) -> CaptureResult:
    """Capture device-stamped snapshots; persist discovery only when requested.

    Callers retain token-cache policy in ``prepare_token_cache``; it runs after
    the bounded git walk and returns whether token data is available and, when
    it is, whether contention should warn or block. The cache context stays
    open for every Claude root, preserving the token cache's read/modify/write
    lock contract without holding it across git subprocess work. The session
    deadline begins after caller-owned preparation.

    Host capture runs last, on its own ``host_budget_ms`` deadline started
    after the session walk (``walk_done`` is taken before the token-cache
    write, Track 85A), and yields at most one
    optional row. Its outcome is returned as data — the notice and the
    ``autopush`` breadcrumb are wrapper policy. ``warm_host_cache`` is the
    attended notice hook only: its presence gates the core warm, which always
    calls ``host_usage.warm_host_cache_inline``. Autopush omits it so an
    unattended hook never warms. The attended warm result is published
    directly. On 2026-09-17, device 3a6c7dc9 / Python 3.14.7 measured warm
    Codex at 166.66–168.26 ms before serialization and an empty-cache parse
    at 2,949.68 ms; see events-retro.md for the full interpreter/phase split.
    """
    global _pending_capture_budget_ms
    if root_discovery_budget_ms is None:
        root_discovery_budget_ms = (
            events.ROOT_DISCOVERY_BUDGET_AUTOPUSH_MS
            if budget_ms <= events.WALK_TIME_BUDGET_AUTOPUSH_MS
            else events.ROOT_DISCOVERY_BUDGET_INTERACTIVE_MS
        )
    if host_budget_ms is None:
        # A suppressed snapshot never consumes the resolver's capture stash.
        host_budget_ms = (
            0
            if suppress_host_capture
            else resolve_host_read_budget(
                config, interactive=budget_ms > events.WALK_TIME_BUDGET_AUTOPUSH_MS
            )[0]
        )
    git_walk_budget_ms = git_budget_ms if git_budget_ms is not None else budget_ms
    # No staged state from an earlier in-process capture may ride along.
    events.discard_pending_session_state()
    try:
        git_rows, root_discovery, walk_budget_aborts, walk_errors = _capture_git_rows(
            config,
            device_id,
            since=since,
            persist=persist,
            use_repo_cursors=use_repo_cursors,
            walk_budget_ms=git_walk_budget_ms,
            root_discovery_budget_ms=root_discovery_budget_ms,
            origin=origin,
            deadline_monotonic=session_deadline,
            per_repo_cap_ms=per_repo_cap_ms,
            **(
                _accepted_kwargs(_capture_git_rows, before_read=before_read)
                if before_read is not None
                else {}
            ),
        )
    except BaseException:
        _pending_capture_budget_ms = None
        raise
    _roots, discovery_errors = root_discovery

    try:
        token_cache_mode = prepare_token_cache()
    except BaseException:
        _pending_capture_budget_ms = None
        raise
    # Track 85A: an attended tail passes ONE absolute deadline shared by
    # git walk, token warm (in prepare) and this session walk, so the tail
    # share is spent once, not once per phase. Legacy callers keep the
    # fresh post-preparation deadline.
    session_started = time.monotonic()
    deadline = (
        session_deadline if session_deadline is not None else session_started + budget_ms / 1000.0
    )
    session_budget_ms = (
        max(0, round((deadline - session_started) * 1000))
        if session_deadline is not None
        else budget_ms
    )
    projects: list[dict] = []
    warn_lock_unavailable = False

    def walk_sessions(token_cache_files: dict | None) -> None:
        progress_cb = (
            (lambda done, total: _progress("Scanning sessions", done, total, ""))
            if _PROGRESS.get() is not None
            else None
        )
        for claude_dir in claude_paths:
            if before_read is not None:
                before_read()
            extra_kwargs = _accepted_kwargs(
                events.walk_session_metadata,
                persist=persist,
                **({"progress": progress_cb} if progress_cb is not None else {}),
            )
            for row in events.walk_session_metadata(
                claude_dir,
                deadline_monotonic=deadline,
                token_cache_files=token_cache_files,
                **extra_kwargs,
            ):
                projects.extend(row.get("projects", []))

    # Track 85A d9: walk_done is bound in every branch BEFORE the token
    # cache context writes on exit, so cache serialization never masquerades
    # as walk time; staged session state flushes only after that exit.
    try:
        if token_cache_mode is None:
            walk_sessions(None)
            walk_done = time.monotonic()
        elif claude_paths:
            with token_usage.lock_and_get_files(token_cache_mode) as files_dict:
                # Only warn-mode contention is a caller-visible fact. A blocking
                # lock normally cannot yield None, and init has no degradation
                # breadcrumb to return even if a defensive implementation does.
                warn_lock_unavailable = token_cache_mode == "warn" and files_dict is None
                walk_sessions(files_dict)
                walk_done = time.monotonic()
        else:
            walk_done = time.monotonic()
    except BaseException:
        # An unconsumed capture stash must not leak into a later capture.
        # Staged session records are complete-only by construction, so
        # flush them (the token lock has unwound by here) instead of
        # discarding earlier roots' finished work.
        _pending_capture_budget_ms = None
        if persist:
            try:
                events.flush_pending_session_state()
            except Exception:
                events.discard_pending_session_state()
        raise
    if claude_paths:
        _record_phase(
            "session_scan",
            "Session scan",
            max(0, round((walk_done - session_started) * 1000)),
            budget_ms=session_budget_ms,
            status="deadline" if walk_done > deadline else "ok",
        )
    if persist:
        events.flush_pending_session_state()
    device_name = _configured_device_name(config)
    session_rows: list[dict] = []
    if claude_paths:
        session_row: dict = {
            "v": events.EVENTS_SCHEMA_VERSION,
            "type": "sessions-snapshot",
            "ts": datetime.now(timezone.utc).isoformat(),
            "device": device_id,
            "projects": projects,
        }
        if device_name is not None:
            session_row["device_name"] = device_name
        session_rows.append(session_row)

    # Host capture starts only AFTER the `walk_done` snapshot, on a fresh
    # absolute deadline of its own. Both halves matter: reading the hosts
    # before the snapshot would let a slow host store trip the session-walk
    # notice, and reusing `deadline` would silently spend whatever the walk
    # left over (usually nothing on a busy machine, so the row would vanish
    # exactly when it is most interesting).
    if suppress_host_capture:
        host_capture, host_rows = HostUsageCapture({}), []
    else:
        host_snap_extra: dict[str, object] = {}
        if before_read is not None:
            host_snap_extra["before_read"] = before_read
        if preserve_budget_for:
            host_snap_extra["preserve_budget_for"] = preserve_budget_for
        if warm_deadline_evidence:
            host_snap_extra["warm_deadline_evidence"] = warm_deadline_evidence
        if device_name is not None:
            host_snap_extra["device_name"] = device_name
        host_capture, host_rows = _capture_host_snapshot(
            device_id,
            host_readers,
            host_budget_ms=host_budget_ms,
            warm_host_cache=warm_host_cache,
            **(
                _accepted_kwargs(_capture_host_snapshot, **host_snap_extra)
                if host_snap_extra
                else {}
            ),
        )
        if persist:
            _record_host_progress(
                host_capture,
                device_id=device_id,
                attended=warm_host_cache is not None,
            )

    return CaptureResult(
        git_rows=git_rows,
        session_rows=session_rows,
        host_rows=host_rows,
        host_capture=host_capture,
        root_discovery=root_discovery,
        discovery_errors=discovery_errors,
        session_walk_exceeded_budget=walk_done > deadline,
        warn_lock_unavailable=warn_lock_unavailable,
        token_cache_requested=token_cache_mode is not None,
        walk_budget_aborts=walk_budget_aborts,
        walk_errors=walk_errors,
    )


CATCHUP_GIT_IDENTITY_PENDING = "Git author identity check pending"


def _capture_git_rows(
    config: dict,
    device_id: str,
    *,
    since: datetime,
    walk_budget_ms: int,
    root_discovery_budget_ms: int,
    origin: str | None = None,
    persist: bool = False,
    use_repo_cursors: bool = False,
    deadline_monotonic: float | None = None,
    per_repo_timeout_ms: int | None = None,
    per_repo_cap_ms: int | None = None,
    before_read: Callable[[], None] | None = None,
) -> tuple[list[dict], events.GitRootDiscovery, int, int]:
    """Discover roots and walk git, optionally persisting the local project index.

    Shared by the push tail, init backfill, and recapture. ``origin`` marks
    non-push rows (init and recapture) so the aggregator can exclude them
    from push counts. Only recapture passes ``per_repo_timeout_ms``; the
    other callers keep the walker's budget-derived, capped limit.
    """
    discovery_started = time.monotonic()
    discovery_deadline = discovery_started + root_discovery_budget_ms / 1000.0
    if deadline_monotonic is not None:
        discovery_deadline = min(discovery_deadline, deadline_monotonic)
    discovery_budget_ms = max(0, round((discovery_deadline - discovery_started) * 1000))
    discovery_progress = (
        (lambda done, total: _progress("Discovering repositories", done, total, ""))
        if _PROGRESS.get() is not None
        else None
    )
    discovery_extra: dict[str, object] = {}
    if discovery_progress is not None:
        discovery_extra["progress"] = discovery_progress
    if before_read is not None:
        discovery_extra["before_read"] = before_read
    root_discovery = events.discover_git_roots(
        config,
        deadline_monotonic=discovery_deadline,
        persist=persist,
        since=since,
        **(
            _accepted_kwargs(events.discover_git_roots, **discovery_extra)
            if discovery_extra
            else {}
        ),
    )
    _record_phase(
        "git_discovery",
        "Git discovery",
        max(0, round((time.monotonic() - discovery_started) * 1000)),
        budget_ms=discovery_budget_ms,
        status=(
            "deadline" if root_discovery.exceeded else "error" if root_discovery.errors else "ok"
        ),
    )
    root_discovery = events.dedup_git_root_discovery(root_discovery)
    roots, _discovery_errors = root_discovery
    if before_read is not None:
        before_read()
    if use_repo_cursors:
        since = events.effective_capture_since(roots, since)
    walk_kwargs = (
        {} if token_usage._DIAGNOSTIC.get() is None else {"diagnostic": token_usage._diagnostic}
    )
    if _PROGRESS.get() is not None:
        walk_kwargs.update(
            _accepted_kwargs(
                events.walk_git_projects,
                progress=lambda _phase, done, total, _unit: _progress(
                    "Walking repositories", done, total, ""
                ),
            )
        )
    if use_repo_cursors and roots:
        walk_kwargs["use_repo_cursors"] = True
    if per_repo_timeout_ms is not None:
        walk_kwargs["per_repo_timeout_ms"] = per_repo_timeout_ms
    if per_repo_cap_ms is not None:
        walk_kwargs.update(
            _accepted_kwargs(events.walk_git_projects, per_repo_cap_ms=per_repo_cap_ms)
        )
    if roots:
        if origin == events.GIT_SNAPSHOT_ORIGIN_CATCHUP:
            author_emails = events.resolve_catchup_walk_author_emails(config, roots)
            if author_emails is None:
                # Keep the known author filter and let push resolve the
                # missing identity before this interval's Git cursors move.
                pending = replace(
                    root_discovery,
                    errors=(*root_discovery.errors, CATCHUP_GIT_IDENTITY_PENDING),
                )
                return [], pending, 0, 0
        else:
            author_emails = identity.union_checked_github_noreply(
                events.resolve_walk_author_emails(config, roots)
            )
        walk_kwargs.update(_accepted_kwargs(events.walk_git_projects, author_emails=author_emails))
    if deadline_monotonic is not None:
        # The git walk gets what discovery actually left of the tail
        # deadline; at <=0 walk_git_projects records budget_abort skips
        # without spawning worker threads.
        walk_budget_ms = min(
            walk_budget_ms, max(0, int((deadline_monotonic - time.monotonic()) * 1000))
        )
    walk_started = time.monotonic()
    if before_read is not None:
        before_read()
    git_rows = events.walk_git_projects(
        roots,
        since=since,
        total_budget_ms=walk_budget_ms,
        **walk_kwargs,
    )
    skipped = git_rows[0].get("skipped") or [] if git_rows else []
    aborts, errs = events.walk_skip_counts(skipped)
    _record_phase(
        "git_walk",
        "Git walk",
        max(0, round((time.monotonic() - walk_started) * 1000)),
        budget_ms=walk_budget_ms,
        status="deadline" if aborts > 0 else "error" if errs > 0 else "ok",
    )
    capture = events.make_git_capture(
        since=since,
        discovery=events.classify_discovery(root_discovery),
        walk_budget_aborts=aborts,
        walk_errors=errs,
    )
    device_name = _configured_device_name(config)
    for row in git_rows:
        row["device"] = device_id
        if device_name is not None:
            row["device_name"] = device_name
        row["git_capture"] = capture
        if origin is not None:
            row["origin"] = origin
    return git_rows, root_discovery, aborts, errs


def _git_walk_degradation(
    aborts: int,
    errors: int,
    *,
    attended: bool = False,
    pending_left: int | None = None,
) -> str | None:
    n = aborts + errors
    if n <= 0:
        return None
    if attended and aborts > 0 and errors == 0 and type(pending_left) is int and pending_left > 0:
        return (
            f"git capture catching up ({pending_left} left) — "
            "the next attended mm push continues it"
        )
    return _GIT_WALK_DEGRADATION.format(n=n)


def _run_events_tail(
    config: dict,
    sources: list[dict],
    device_id: str,
    *,
    dry_run: bool,
    quiet: bool,
    suppress_host_capture: bool = False,
    capture_activity: bool = True,
) -> list[str]:
    """Capture fleet-retro events after ``_push_core``'s substantive-change gate.

    Returns bounded human-readable candidates with full occurrence/omission
    counts on Degradations. Automatic callers retain the existing degraded
    breadcrumb. A scoped diagnostic sink controls rendering only; init and
    direct callers keep stderr defaults. Record facts before optional output.

    See docs/invariants/events-retro.md "Events tail in `_push_core`" for
    the load-bearing invariants: head-position single-call-site (Codex C4
    — branch-fragility-free, one-push-lag-free), dry_run no-op (preview
    contract), mm-events-resolved gate (covers fresh / migrated / un-
    migrated configs uniformly, Codex C1), the independent 50ms autopush /
    100ms interactive root-discovery budget, and (Track 85A) the one
    ``[retro] capture_budget_ms`` partition for attended pushes with autopush
    keeping its fixed 250ms walk/share budgets. The "budget exceeded"
    notice reports on the session-metadata walk (the git walk self-bounds via
    its own total_budget_ms); the snapshot is taken before the self-bounded
    identity gather AND before host capture, so neither a cold 7d-TTL identity
    refresh nor a slow host store masquerades as a slow walk (v0.12.9).

    Forensic-only invariant: any failure in this block is swallowed and
    breadcrumbed via ``mm: notice:``. The push proceeds.
    Attended push captures first through ``_capture_host_snapshot`` with strict
    append, then suppresses this tail's host capture even on capture failure. A usage-only
    refresh also skips all activity work before any walk or cache lock. A
    content-carrying refresh records one push and can advance the Git cursor.
    Unattended no-op pushes still do zero host work.
    """
    global _attended_host_elapsed_s
    degradations: list[str] = Degradations()
    if dry_run or not capture_activity:
        _attended_host_elapsed_s = None
        return degradations
    mm_events_src = next((s for s in sources if s.get("name") == "mm-events"), None)
    if mm_events_src is None:
        _attended_host_elapsed_s = None
        return degradations
    try:
        events_dir = Path(mm_events_src["path"]).expanduser() / "events"
        events.reconcile_uncommitted_push_cursors(events_dir, device_id)
        cursor = events.resolve_push_cursor(events_dir, device_id)
        since = events.effective_capture_since([], cursor.since)
        # Session-walk budget stays the quiet/interactive pair. Git-walk
        # budget escalates independently when the cursor is old — mixing
        # the two would make a first-run 30-day cursor silently raise the
        # session-walk notice threshold (and break the AUTOPUSH=0 pin).
        # Attended (Track 85A): one capture budget partitions across the
        # pre-scan host phase and this tail. The tail keeps at least two fifths,
        # plus whatever the host phase left unused; autopush keeps its
        # fixed 250 ms walk / 50 ms discovery shares.
        tail_deadline: float | None = None
        extension_ms = 0
        if quiet:
            budget_ms = events.WALK_TIME_BUDGET_AUTOPUSH_MS
            git_budget_ms = events.git_walk_budget_ms(quiet=True, since=since)
            _attended_host_elapsed_s = None
        else:
            retro = config.get("retro")
            legacy_only = (
                isinstance(retro, dict)
                and "host_usage_interactive_budget_ms" in retro
                and "capture_budget_ms" not in retro
                and "attended_capture_cap_ms" not in retro
            )
            if legacy_only:
                # Only the legacy key configured: legacy tail budgets and
                # legacy warm allowance apply unchanged (Track 85A d6).
                budget_ms = events.WALK_TIME_BUDGET_INTERACTIVE_MS
                git_budget_ms = events.git_walk_budget_ms(quiet=False, since=since)
                _attended_host_elapsed_s = None
            else:
                capture_ms, _capture_source = resolve_capture_budget(config)
                total_ms, _cap_source = resolve_attended_capture_cap(config)
                extension_ms = max(0, total_ms - capture_ms)
                elapsed_ms = int((_attended_host_elapsed_s or 0.0) * 1000)
                _attended_host_elapsed_s = None
                if suppress_host_capture:
                    budget_ms = max(total_ms - _host_phase_ms(total_ms), total_ms - elapsed_ms)
                else:
                    budget_ms = max(1, total_ms - _host_phase_ms(total_ms))
                git_budget_ms = min(
                    events.git_walk_budget_ms(quiet=False, since=since) + extension_ms,
                    budget_ms,
                )
                # One absolute deadline for git + warm + session walk.
                tail_deadline = time.monotonic() + budget_ms / 1000.0

        claude_paths = _enabled_claude_paths(sources)

        def prepare_tail_token_cache() -> CacheLockMode:
            # Token cache wiring (v0.11.14+). This remains wrapper policy:
            # cold-cache warming and its notices must happen after the git
            # walk, just as they did before extraction. Partitioned attended
            # warming gets only the time left before the tail deadline
            # (Track 85A d4/d9); legacy/autopush keep their former behavior.
            warm_kwargs = (
                _accepted_kwargs(
                    _decide_token_walk_policy,
                    warm_deadline_s=max(0.0, tail_deadline - time.monotonic()),
                )
                if tail_deadline is not None
                else {}
            )
            do_token_walk = _decide_token_walk_policy(
                claude_paths,
                quiet=quiet,
                **warm_kwargs,
            )
            if not do_token_walk:
                return None
            return "warn" if quiet else "block"

        capture = _capture_event_snapshots(
            config,
            claude_paths,
            device_id,
            since=since,
            budget_ms=budget_ms,
            git_budget_ms=git_budget_ms,
            persist=True,
            use_repo_cursors=True,
            root_discovery_budget_ms=(
                events.ROOT_DISCOVERY_BUDGET_AUTOPUSH_MS
                if quiet
                else events.ROOT_DISCOVERY_BUDGET_ATTENDED_MS + extension_ms
                if tail_deadline is not None
                else events.ROOT_DISCOVERY_BUDGET_INTERACTIVE_MS
            ),
            host_budget_ms=(
                0
                if suppress_host_capture
                else resolve_host_read_budget(config, interactive=not quiet)[0]
            ),
            session_deadline=tail_deadline,
            per_repo_cap_ms=(
                events.PER_REPO_TIMEOUT_CAP_MS + extension_ms if tail_deadline is not None else None
            ),
            # Only the attended path may spend seconds warming each cold reader. On autopush a
            # cold corpus instead converges across pushes, because an aborted
            # scan now keeps its per-file progress.
            warm_host_cache=None if quiet else _warm_host_cache_with_notice,
            suppress_host_capture=suppress_host_capture,
            prepare_token_cache=prepare_tail_token_cache,
            host_readers=consented_host_readers(config, sources),
        )

        if capture.git_rows:
            since = datetime.fromisoformat(capture.git_rows[0]["git_capture"]["since"])
        source_names = [s["name"] for s in sources if isinstance(s.get("name"), str)]
        # Fleet-wide author-email trust set (v0.11.17). gather_local_identities
        # is cache-first: hot path is ~1ms; cold/stale path emits a single
        # `mm: notice: refreshing identity cache (one-off)` line and runs a
        # synchronous refresh inline (D1 from /plan-eng-review — the user
        # accepted the one-off slow path over budget contortions). Emitted
        # as `local_emails: []` (explicit empty) when this machine has no
        # configured identities — distinguishable from "pre-v0.11.17 peer
        # with no field at all" so the aggregator can choose its fallback.
        #
        # Track 104A: publish every identity the capture walk filters on. The
        # cache can predate a repository-local or ``[retro].author_emails``
        # identity, so the configured set is unioned in from the same file
        # reads the walk uses. An attended push over a complete root set also
        # passes the inputs digest, so a changed input refreshes the cache now
        # rather than at the TTL; autopush and a partial root set pass none.
        configured = events.configured_author_emails(config, capture.root_discovery.roots)
        gathered = identity.gather_local_identities(
            allow_refresh=True,
            root_discovery=capture.root_discovery,
            **(
                {"diagnostic": token_usage._DIAGNOSTIC.get()}
                if token_usage._DIAGNOSTIC.get() is not None
                else {}
            ),
            **_accepted_kwargs(
                identity.gather_local_identities,
                inputs_digest=_identity_inputs_digest_for_push(
                    config, capture.root_discovery, quiet=quiet
                ),
            ),
        )
        local_emails = sorted({*gathered, *configured})
        mm_event = events.make_mm_push_event(
            device=device_id,
            mm_version=__version__,
            sources=source_names,
            discovery_errors=capture.discovery_errors,
            local_emails=local_emails,
            git_capture=events.make_git_capture(
                since=since,
                discovery=events.classify_discovery(capture.root_discovery),
                walk_budget_aborts=capture.walk_budget_aborts,
                walk_errors=capture.walk_errors,
            ),
            **_accepted_kwargs(
                events.make_mm_push_event,
                device_name=_configured_device_name(config),
            ),
        )
        mm_event_ts = datetime.fromisoformat(mm_event["ts"])
        published_git_left: int | None = None
        if capture.walk_budget_aborts > 0 and capture.walk_errors == 0:
            if not quiet:
                try:
                    preview_left = events.preview_pending_repositories(
                        capture.root_discovery.roots,
                        capture.git_rows,
                        since=since,
                        cursor_ts=mm_event_ts,
                    )
                except Exception:
                    preview_left = None
                published_git_left = _attach_git_pending_left(capture, mm_event, preview_left)
            else:
                carried_git_left = _read_capture_progress(device_id, now=mm_event_ts).git
                published_git_left = _attach_git_pending_left(capture, mm_event, carried_git_left)
        # CT-4 invariant: mm-push event LAST so a partial write doesn't
        # advance the next-push cursor. The optional host row sits between the
        # session rows and it — it is capture data like the others, and must
        # not displace the terminal row.
        if capture.git_rows:
            events.record_uncommitted_push_roots(
                capture.git_rows,
                push_ts=mm_event["ts"],
            )
        append_result = events.write_push_event(
            events_dir,
            device_id,
            [
                *capture.git_rows,
                *capture.session_rows,
                *capture.host_rows,
                mm_event,
            ],
            max_file_size=config.get("sync", {}).get(
                "max_file_size", mm_config.DEFAULT_MAX_FILE_SIZE
            ),
        )
        cursors_committed = False
        if isinstance(append_result, events.EventAppendSkipped):
            degradations.append("event append skipped (max-file-size)")
        elif events.latest_mm_push_row(events_dir, device_id) == mm_event:
            cursors_committed = True
            if events.commit_repo_cursors(
                capture.git_rows,
                since=since,
                cursor_ts=mm_event_ts,
                recorded_ts=mm_event["ts"],
                complete=(
                    events.classify_discovery(capture.root_discovery) not in {"partial", "empty"}
                    and not capture.walk_budget_aborts
                    and not capture.walk_errors
                ),
            ):
                degradations.recorded_push_at = mm_event_ts
            if not quiet:
                _record_git_progress(
                    device_id=device_id,
                    published=published_git_left,
                    clear=published_git_left is None,
                    now=mm_event_ts,
                )
            elif capture.walk_budget_aborts == 0 or capture.walk_errors > 0:
                _record_git_progress(
                    device_id=device_id,
                    published=None,
                    clear=True,
                    now=mm_event_ts,
                )

        cursor_hold_recovered = (
            cursors_committed
            and events.classify_discovery(capture.root_discovery) == "complete"
            and not capture.walk_budget_aborts
            and not capture.walk_errors
            and events.read_git_capture_cache().get("pending_refresh_since") is None
        )
        if cursor.held:
            if cursor_hold_recovered:
                token_usage._diagnostic(
                    "mm: notice: retro cursor recovered from last complete capture\n"
                )
            else:
                degradations.append(_CURSOR_HOLD_DEGRADATION)
                token_usage._diagnostic(f"mm: notice: {_CURSOR_HOLD_DEGRADATION}\n")
        elif cursor.floored_after_incomplete:
            degradations.append(_CURSOR_COVERAGE_DEGRADATION)
            token_usage._diagnostic(f"mm: notice: {_CURSOR_COVERAGE_DEGRADATION}\n")
        if capture.root_discovery.exceeded:
            degradations.append(_ROOT_DISCOVERY_DEGRADATION)
            if set(capture.root_discovery.errors) <= {events.GIT_ROOT_DISCOVERY_BUDGET_ERROR}:
                degradations.deadline_notices += 1
            token_usage._diagnostic(f"mm: notice: {_ROOT_DISCOVERY_DEGRADATION}\n")
        elif capture.root_discovery.errors:
            degradations.append(_ROOT_DISCOVERY_ERROR_DEGRADATION)
            token_usage._diagnostic(f"mm: notice: {_ROOT_DISCOVERY_ERROR_DEGRADATION}\n")
        elif not capture.root_discovery.roots and capture.root_discovery.probers_ran:
            degradations.append(_ROOT_DISCOVERY_EMPTY_DEGRADATION)
            token_usage._diagnostic(f"mm: notice: {_ROOT_DISCOVERY_EMPTY_DEGRADATION}\n")
        pending_left = None
        if not quiet and capture.walk_budget_aborts > 0 and capture.walk_errors == 0:
            pending_since = datetime.fromisoformat(mm_event["ts"]) if cursors_committed else since
            pending_left = events.count_pending_repositories(
                capture.root_discovery.roots, pending_since
            )
            if pending_left == 0 and cursors_committed:
                pending_left = events.count_pending_repositories(
                    capture.root_discovery.roots, since
                )
        walk_phrase = _git_walk_degradation(
            capture.walk_budget_aborts,
            capture.walk_errors,
            attended=not quiet,
            pending_left=pending_left,
        )
        if walk_phrase is not None:
            degradations.append(walk_phrase)
            if capture.walk_budget_aborts > 0 and capture.walk_errors == 0:
                degradations.deadline_notices += 1
            token_usage._diagnostic(f"mm: notice: {walk_phrase}\n")
        if capture.session_walk_exceeded_budget:
            degradations.append(f"events walk exceeded its {budget_ms}ms budget")
            degradations.deadline_notices += 1
            token_usage._diagnostic("mm: notice: events tail budget exceeded\n")
        if capture.warn_lock_unavailable:
            degradations.append("token cache was locked, so tokens and skills are missing")
        # `claude_paths` gate is load-bearing: `_decide_token_walk_policy`
        # ALSO returns False when there is no enabled claude source at all
        # (`if not claude_paths: return False`). That is a config shape, not
        # a degradation — a gstack-only or codex-only machine has no tokens
        # or skills to collect, and reporting it would pin `mm status` at
        # `degraded` forever while blaming a cache that isn't the cause.
        # Reproduced during /review before this guard existed. The remaining
        # False causes (cold cache on autopush, cache stat/parse OSError,
        # inline warm raised) all mean the same thing to the user: this
        # push published no token or skill data.
        if claude_paths and not capture.token_cache_requested:
            degradations.append("token walk skipped, so tokens and skills are missing")
        # A COMPLETED empty host scan is healthy and stays silent. A dropped
        # reader is declared (one degradation per dropped reader) even when
        # other readers still published a row — AGENTS.md: any new degradation
        # detected in the tail MUST be appended to this list, not merely
        # printed. `no_metadata_ledger` is never in `dropped`. Sweep-level
        # veto (no reader completed, or expired before any ran) still uses
        # reader/reason when `dropped` is empty.
        if capture.host_capture.dropped:
            for dropped_reader, dropped_reason in capture.host_capture.dropped:
                phrase = _capture_skip_phrase(
                    dropped_reader,
                    dropped_reason,
                    attended=not quiet,
                    evidence=capture.host_capture.deadline_evidence.get(dropped_reader),
                    config=config,
                )
                degradations.append(phrase)
                if dropped_reason == "deadline":
                    degradations.deadline_notices += 1
                token_usage._diagnostic(f"mm: notice: {phrase}\n")
        elif not capture.host_capture.complete:
            phrase = _capture_skip_phrase(
                capture.host_capture.reader,
                capture.host_capture.reason,
                attended=not quiet,
                evidence=capture.host_capture.deadline_evidence.get(capture.host_capture.reader),
                config=config,
            )
            degradations.append(phrase)
            if capture.host_capture.reason == "deadline":
                degradations.deadline_notices += 1
            token_usage._diagnostic(f"mm: notice: {phrase}\n")
        degradations.deadline_phases = deadline_stopped_phases(capture)
    except Exception as e:
        _attended_host_elapsed_s = None
        degradations.append(f"events tail failed ({type(e).__name__})")
        token_usage._diagnostic(f"mm: notice: events tail failed: {_exception_detail(e)}\n")
    return degradations


def _run_events_backfill(
    config: dict,
    sources: list[dict],
    device_id: str,
) -> list[str]:
    """Init-time backfill of git+sessions events for the past 30 days, plus
    the optional host-usage row.

    Mirrors ``_run_events_tail`` but writes only ``git-snapshot``,
    ``sessions-snapshot`` and (when the host sweep completed)
    ``host-usage-snapshot`` rows — NO ``mm-push`` row. The host row is the one
    exception to "for the past 30 days": the readers aggregate the whole local
    corpus, so it carries the most recent ``MAX_BY_DAY_DAYS`` days no matter
    what window the git and session walks used. Two consequences:

    * Push-count semantics stay honest: an init-counted-as-push would
      inflate the per-window mm-push count in the retro by 1 on every
      fresh-install machine.
    * The cursor (``resolve_push_cursor``) stays at "no prior mm-push" so the
      first real push walks the same 30-day range. Aggregator dedups via
      ``(canonical_remote_url, sha)`` so retro output is unchanged; cost
      is one extra ~500ms ``git log`` walk on the first push, paid once
      per machine.

    Idempotent at the aggregator layer (commits dedup; sessions latest-
    per-tuple wins). Forensic-only on failure: stderr breadcrumb, init
    proceeds. No-action budget/deadline capture notices are returned for
    ``mm status`` and ``mm diag`` instead of printing during ``mm init``.
    """
    notices: list[str] = Degradations()
    mm_events_src = next((s for s in sources if s.get("name") == "mm-events"), None)
    if mm_events_src is None:
        return notices
    try:
        budget_ms = events.WALK_TIME_BUDGET_INTERACTIVE_MS
        events_dir = Path(mm_events_src["path"]).expanduser() / "events"

        # Explicit 30-day window. resolve_push_cursor() returns the same value
        # on first run, but stating intent at the call site makes the
        # backfill semantics legible without chasing a default.
        since = datetime.now(timezone.utc) - timedelta(days=events.INITIAL_CURSOR_LOOKBACK_DAYS)

        claude_paths = _enabled_claude_paths(sources)

        def prepare_backfill_token_cache() -> CacheLockMode:
            # Warm the token cache inline at init (v0.11.14+). One-time cost
            # at init time — the owner already accepts init takes a few seconds.
            # Subsequent pushes inherit a warm cache. Keep this after the git
            # walk so a discovery failure retains its former no-warm behavior.
            if not claude_paths:
                return None
            try:
                token_usage.warm_token_cache_inline(claude_paths)
            except Exception as e:
                token_usage._diagnostic(
                    f"mm: notice: token cache warm at init failed: {_exception_detail(e)}\n"
                )
            return "block"

        capture = _capture_event_snapshots(
            config,
            claude_paths,
            device_id,
            since=since,
            budget_ms=budget_ms,
            root_discovery_budget_ms=events.ROOT_DISCOVERY_BUDGET_INTERACTIVE_MS,
            host_budget_ms=resolve_host_read_budget(config, interactive=True, scan_cap=False)[0],
            # Init already warms the token cache inline and is attended; paying
            # the host warm here means the first push after install inherits a
            # hot cache, exactly as it does for tokens.
            warm_host_cache=_warm_host_cache_with_notice,
            prepare_token_cache=prepare_backfill_token_cache,
            origin=events.GIT_SNAPSHOT_ORIGIN_INIT,
            persist=True,
            host_readers=_default_host_readers(
                sources,
                grok_consented=mm_config.grok_usage_consented(config),
            ),
        )

        rows_to_write = [*capture.git_rows, *capture.session_rows, *capture.host_rows]
        if rows_to_write:
            appended = events.write_push_event(
                events_dir,
                device_id,
                rows_to_write,
                max_file_size=config.get("sync", {}).get(
                    "max_file_size", mm_config.DEFAULT_MAX_FILE_SIZE
                ),
            )
            if not isinstance(appended, events.EventAppendSkipped):
                _commit_recorded_git_rows(
                    events_dir,
                    device_id,
                    capture.git_rows,
                    since=since,
                    complete=(
                        events.classify_discovery(capture.root_discovery)
                        not in {"partial", "empty"}
                        and not capture.walk_budget_aborts
                        and not capture.walk_errors
                    ),
                )

        # Warm the identity cache at init (v0.11.17, D5 from /plan-eng-review).
        # First push after init then has hot identity data and emits no
        # slow-path notice. Failure is forensic-only — backfill proceeds.
        try:
            identity.refresh_identity_cache(
                force=True,
                root_discovery=capture.root_discovery,
                **_accepted_kwargs(
                    identity.refresh_identity_cache,
                    inputs_digest=_identity_inputs_digest_for_push(
                        config, capture.root_discovery, quiet=False
                    ),
                ),
            )
        except Exception as e:
            token_usage._diagnostic(
                f"mm: notice: identity cache warm at init failed: {_exception_detail(e)}\n"
            )

        if capture.session_walk_exceeded_budget:
            notices.append(_INIT_BACKFILL_BUDGET_NOTICE)
        if capture.root_discovery.exceeded:
            notices.append(_INIT_ROOT_DISCOVERY_NOTICE)

        # Actionable reader notices print live during init; deadline skips
        # need no owner action and are returned for mm status and mm diag.
        def _init_no_release_reads(reader: str | None, reason: str | None) -> tuple[str, ...]:
            if reader is not None and reason in _HOST_PERMANENT_REASONS:
                try:
                    if upgrade.cached_upgrade_view(config).state == "current":
                        return (reader,)
                except Exception:
                    pass
            return ()

        if capture.host_capture.dropped:
            for dropped_reader, dropped_reason in capture.host_capture.dropped:
                phrase = _host_skip_phrase(
                    dropped_reader,
                    dropped_reason,
                    verb="init",
                    readiness="ready",
                    no_release_reads=_init_no_release_reads(dropped_reader, dropped_reason),
                    attended=True,
                )
                if dropped_reason == "deadline":
                    notices.append(phrase)
                else:
                    token_usage._diagnostic(f"mm: notice: {phrase}\n")
        elif not capture.host_capture.complete:
            phrase = _host_skip_phrase(
                capture.host_capture.reader,
                capture.host_capture.reason,
                verb="init",
                readiness="ready",
                no_release_reads=_init_no_release_reads(
                    capture.host_capture.reader, capture.host_capture.reason
                ),
                attended=True,
            )
            if capture.host_capture.reason == "deadline":
                notices.append(phrase)
            else:
                token_usage._diagnostic(f"mm: notice: {phrase}\n")
    except Exception as e:
        token_usage._diagnostic(f"mm: notice: events backfill failed: {_exception_detail(e)}\n")
    return notices


def _commit_recorded_git_rows(
    events_dir: Path,
    device_id: str,
    git_rows: list[dict],
    *,
    since: datetime,
    complete: bool,
) -> bool:
    """Advance local progress only after observing the exact persisted snapshot."""
    if not git_rows:
        return True
    scan = events.latest_event_rows(events_dir, device_id, {"git-snapshot"})
    if scan.rows.get("git-snapshot") != events.wire_row(git_rows[-1]):
        return False
    return events.commit_repo_cursors(
        git_rows,
        since=since,
        cursor_ts=datetime.fromisoformat(git_rows[-1]["ts"]),
        complete=complete,
    )


@dataclass
class RecaptureCapture:
    """Git-only recapture observation. No writes. No mm-push row."""

    git_rows: list[dict]
    root_discovery: events.GitRootDiscovery
    walk_budget_aborts: int
    walk_errors: int
    events_dir: Path
    since: datetime
    until: datetime


def _prepare_recapture(
    config: dict,
    sources: list[dict],
    device_id: str,
    *,
    since: datetime,
    persist: bool = False,
) -> RecaptureCapture | None:
    """Git-only capture on recapture's own budgets (``events.RECAPTURE_*``).

    Repository discovery runs on ``RECAPTURE_DISCOVERY_BUDGET_MS`` too, so one
    run finishes a discovery that attended pushes only spread over several.
    ``None`` if mm-events is unresolved."""
    mm_events_src = next((s for s in sources if s.get("name") == "mm-events"), None)
    if mm_events_src is None:
        return None
    events_dir = Path(mm_events_src["path"]).expanduser() / "events"
    # ``write_push_event`` creates this parent only when there are rows to
    # append. Preparing a dry-run or a zero-root recapture is read-only.
    until = datetime.now(timezone.utc)
    git_rows, root_discovery, aborts, errors = _capture_git_rows(
        config,
        device_id,
        since=since,
        walk_budget_ms=events.RECAPTURE_WALK_BUDGET_MS,
        root_discovery_budget_ms=events.RECAPTURE_DISCOVERY_BUDGET_MS,
        origin=events.GIT_SNAPSHOT_ORIGIN_RECAPTURE,
        persist=persist,
        per_repo_timeout_ms=events.RECAPTURE_PER_REPO_TIMEOUT_MS,
    )
    return RecaptureCapture(
        git_rows=git_rows,
        root_discovery=root_discovery,
        walk_budget_aborts=aborts,
        walk_errors=errors,
        events_dir=events_dir,
        since=since,
        until=until,
    )


__all__ = [
    "_decide_token_walk_policy",
    "_enabled_claude_paths",
    "_run_events_backfill",
    "_run_events_tail",
]
