"""Attended pushes drain capture work while retaining each Git call's timeout."""

from concurrent.futures import Future
from functools import partial
from types import SimpleNamespace

import pytest

from mind_meld import (
    events,
    events_tail,
    host_registry,
    host_usage,
    identity,
    pushtimings,
    token_usage,
)
from tests import test_events_budget_scope as budgets
from tests import test_integration as integration


@pytest.fixture
def fleet(tmp_path, monkeypatch):
    helper = integration.TestHeldFiles75A()
    source = helper._events_source(tmp_path)
    env = helper._prepare(tmp_path, monkeypatch, extra_sources=[source])
    roots = [budgets._cursor_repo(tmp_path, f"repo-{i}") for i in range(4)]
    env["config"]["retro"] = {"repo_roots": list(map(str, roots))}
    integration.save_config(env["config"], env["config_path"])
    monkeypatch.setattr(events, "resolve_walk_author_emails", lambda *_: {"user@example.com"})
    monkeypatch.setattr(identity, "gather_local_identities", lambda **kw: ["user@example.com"])
    seen = helper._spy_core(monkeypatch)

    def push():
        result = helper._push("--verbose")
        assert result.exit_code == 0, result.output
        assert "catching up" not in helper._text(result)
        rows = events.latest_event_rows(
            tmp_path / "mm-events/events",
            "dev-a",
            {"git-snapshot", "sessions-snapshot", "host-usage-snapshot"},
        ).rows
        assert seen[0].capture_deadline_phases == ()
        return rows, seen[0]

    return roots, push


def _project(root):
    return {
        "project": root.name,
        "local_path": str(root),
        "remote_url": None,
        "commits": [],
        "branches": ["main"],
    }, None


def test_attended_push_finishes_a_backlog_beyond_the_old_cap_in_one_run(fleet, monkeypatch):
    roots, push = fleet
    elapsed = 0

    def advance(seconds):
        nonlocal elapsed
        elapsed += seconds

    clock = SimpleNamespace(monotonic=lambda: elapsed)
    monkeypatch.setattr(events_tail, "time", clock)
    monkeypatch.setattr(events, "time", clock)
    monkeypatch.setattr(
        events_tail,
        "_capture_host_usage",
        partial(events_tail._capture_host_usage, now=clock.monotonic, concurrent=False),
    )

    def cold(*, deadline):
        advance(10)
        return host_usage.HostUsageResult({}, complete=False, reason="deadline")

    def warm(*, reader, budget_s):
        advance(35)
        if budget_s < 35:
            return host_usage.HostUsageResult({}, complete=False, reason="deadline")
        return host_usage.HostUsageResult(
            {reader: {"2026-12-01": host_usage.zero_model_bucket()}}, complete=True
        )

    monkeypatch.setattr(events_tail, "_default_host_readers", lambda *a, **kw: (("codex", cold),))
    monkeypatch.setattr(host_registry, "warm_host_cache_inline", warm)
    discover = events.discover_git_roots

    def slow_discovery(*args, **kwargs):
        advance(35)
        return discover(*args, **kwargs)

    monkeypatch.setattr(events, "discover_git_roots", slow_discovery)

    class Executor:
        def __init__(self, **kwargs):
            pass

        def submit(self, fn, *args):
            future = Future()
            advance(5)
            future.set_result(fn(*args))
            return future

        def shutdown(self, **kwargs):
            pass

    monkeypatch.setattr(events, "ThreadPoolExecutor", Executor)
    monkeypatch.setattr(events, "_walk_one_repo", lambda root, *args: _project(root))
    warmed = []

    def warm_tokens(paths, *, deadline_s):
        advance(35)
        if deadline_s >= 35:
            warmed.extend(paths)

    def sessions(path, *, deadline_monotonic, **kwargs):
        for root in roots:
            advance(5)
            if clock.monotonic() >= deadline_monotonic:
                break
            yield {"projects": [{"project": root.name, "sessions": 1}]}

    monkeypatch.setattr(token_usage, "is_cache_cold", lambda: True)
    monkeypatch.setattr(token_usage, "warm_token_cache_inline", warm_tokens)
    monkeypatch.setattr(events, "walk_session_metadata", sessions)
    rows, result = push()
    assert elapsed >= 120 and warmed
    git = rows["git-snapshot"]
    assert git["git_capture"]["discovery"] == "complete"
    assert git["skipped"] == []
    for row in (git, rows["sessions-snapshot"]):
        assert {p["project"] for p in row["projects"]} == {r.name for r in roots}
    assert rows["host-usage-snapshot"]["token_sources"] == ["codex"]
    assert result.host_usage_published
    recorded = pushtimings.read_push_timings()["by_kind"]["attended"]
    phases = {p["phase"]: p for p in recorded["phases"]}
    for name in ("host:codex", "git_discovery", "git_walk", "session_scan"):
        assert phases[name]["budget_ms"] is None
        assert phases[name]["status"] == "ok"
    cache = events.read_git_capture_cache()
    assert cache["discovery_resume_after"] is None
    assert cache["prober_resume_after"] is None
    assert cache["session_resume_after"] == {}
    assert cache["pending_refresh_since"] is None
    assert cache["incomplete_streak"] == 0
    assert set(cache["repo_cursors"]) == {str(r.resolve()) for r in roots}
    assert events_tail._read_capture_progress("dev-a") == events_tail.CaptureProgress()


def test_attended_push_drains_session_only_resume_then_skips_idle_walk(tmp_path, monkeypatch):
    helper = integration.TestHeldFiles75A()
    source = helper._events_source(tmp_path)
    env = helper._prepare(tmp_path, monkeypatch, extra_sources=[source])
    monkeypatch.setattr(events_tail, "_default_host_readers", lambda *a, **kw: ())
    monkeypatch.setattr(identity, "gather_local_identities", lambda **kw: [])
    assert helper._push().exit_code == 0
    root = str(env["claude"])
    budgets._write_git_cursor_cache({"session_resume_after": {root: str(env["memory"].parent)}})
    walk = events.walk_session_metadata
    calls = []

    def record(path, **kwargs):
        calls.append(path)
        return walk(path, **kwargs)

    monkeypatch.setattr(events, "walk_session_metadata", record)
    assert helper._push().exit_code == 0
    assert calls == [env["claude"]]
    assert events.read_git_capture_cache()["session_resume_after"] == {}
    assert helper._push().exit_code == 0
    assert calls == [env["claude"]]


def test_attended_push_bounds_each_repository_by_its_safety_timeout(fleet, monkeypatch):
    roots, push = fleet
    calls = []

    def walk(root, since_iso, timeout_ms, author_emails=None):
        calls.append((root, timeout_ms))
        if root == roots[0]:
            return None, events.WALK_SKIP_TIMEOUT
        return _project(root)

    monkeypatch.setattr(events, "_walk_one_repo", walk)
    rows, result = push()
    assert sorted(calls) == [(root, events.RECAPTURE_PER_REPO_TIMEOUT_MS) for root in roots]
    assert events_tail._GIT_WALK_DEGRADATION.format(n=1) in result.events_degradations
    git = rows["git-snapshot"]
    assert [s["reason"] for s in git["skipped"]] == [events.WALK_SKIP_TIMEOUT]
    assert {p["project"] for p in git["projects"]} == {r.name for r in roots[1:]}
