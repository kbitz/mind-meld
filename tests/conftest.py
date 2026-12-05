"""Shared pytest fixtures for Mind Meld tests.

All tests that call crypto.encrypt / crypto.decrypt need an active crypto
session. Rather than hand-wire one in every test, an autouse fixture here
sets a fixed root_salt and a low Argon2 memory cost so unit/integration tests
run fast.

Tests that specifically want to test session behavior (drift detection,
missing session, bootstrap) can call crypto.clear_crypto_session() inside
their test body and then re-configure.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from mind_meld import crypto

# Fixed, arbitrary 16-byte root_salt for the default test session. Not secret.
_TEST_ROOT_SALT = bytes(range(16))
# Low Argon2 cost so tests run in <1s per call. Production default is 65_536.
_TEST_MEMORY_KB = 1024


def pytest_sessionstart(session):
    """Run the real write guard once in the controller, before collection or workers.

    A broken real config or an unreachable protected root then fails the run
    once, naming the cause, instead of refusing every guarded write.
    """
    if hasattr(session.config, "workerinput"):
        return
    import os
    import tempfile
    from pathlib import Path

    from mind_meld import fsutil

    temp = tempfile.gettempdir()
    previous = os.environ.get("PYTEST_CURRENT_TEST")
    os.environ["PYTEST_CURRENT_TEST"] = "pytest_sessionstart preflight"
    try:
        fsutil.refuse_real_state_write_under_pytest(Path(temp) / "mm-guard-preflight" / "probe")
    except fsutil.PytestRealStateWriteError as exc:
        raise pytest.UsageError(
            f"real account write-guard preflight failed (probe under temp dir {temp!r}; "
            f"if that directory is itself protected, point TMPDIR elsewhere): {exc}"
        ) from exc
    finally:
        if previous is None:
            del os.environ["PYTEST_CURRENT_TEST"]
        else:
            os.environ["PYTEST_CURRENT_TEST"] = previous


@pytest.fixture
def synthetic_account_home(monkeypatch, tmp_path):
    """Guard regressions use account roots in tmp_path, never the actual account."""
    from types import SimpleNamespace

    from mind_meld import fsutil

    account = tmp_path / "account"
    account.mkdir()
    monkeypatch.setattr(fsutil.pwd, "getpwuid", lambda uid: SimpleNamespace(pw_dir=str(account)))

    def named_account(name):
        if name == "guard-user":
            return SimpleNamespace(pw_dir=str(account))
        raise KeyError(name)

    monkeypatch.setattr(fsutil.pwd, "getpwnam", named_account)
    monkeypatch.setenv("HOME", str(tmp_path / "different-home"))
    return account


_STATE_ROOTS = (
    ".config/mind-meld",
    "Library/Mobile Documents/com~apple~CloudDocs/mind-meld",
    "Sync/mind-meld",
    ".local/share/mind-meld",
    ".claude",
    ".codex",
    ".grok",
    ".gstack",
    ".gstack-extend",
    ".local/share/muse",
    ".gemini/config",
    ".gemini/antigravity-cli",
    "configured-storage",
    "configured-source",
)
_STATE_ROOT_IDS = (
    "config",
    "icloud",
    "syncthing",
    "events",
    "claude",
    "codex",
    "grok",
    "gstack",
    "gstack-extend",
    "muse",
    "agy-config",
    "agy-cli",
    "configured-storage",
    "configured-source",
)


def _make_state_root(name, account):
    if name.startswith("configured-"):
        import json

        root = account / name
        config = account / ".config/mind-meld/config.toml"
        config.parent.mkdir(parents=True)
        prefix = "[storage]\n" if name == "configured-storage" else "[[sync.sources]]\n"
        config.write_text(prefix + "path=" + json.dumps(str(root)))
        return root
    return account / name


@pytest.fixture(params=_STATE_ROOTS, ids=_STATE_ROOT_IDS)
def synthetic_state_root(request, synthetic_account_home):
    """Every protected root: for tests of the guard's root classification."""
    return _make_state_root(request.param, synthetic_account_home)


@pytest.fixture(params=(".claude", "configured-storage"), ids=("claude", "configured-storage"))
def writer_state_root(request, synthetic_account_home):
    """One built-in root and one real-config root: one per inventory branch.

    A writer or helper refuses (or mutates first) the same way whichever root
    matched, so writer and helper refusal tests use these two. Keep every-root
    classification on `synthetic_state_root` tests such as
    `TestRealStateWriteGuard::test_account_roots_and_normalized_paths`; a new
    protected root belongs in `_STATE_ROOTS`, not in this fixture.
    """
    return _make_state_root(request.param, synthetic_account_home)


@pytest.fixture
def forbid_fs_mutations(monkeypatch, request):
    """Install only after synthetic sentinels are prepared; permit read-only opens."""
    import builtins
    import io
    import os
    import tempfile
    from pathlib import Path

    calls = []

    def assert_no_mutations():
        assert not calls, f"denied mutation attempts before guard: {calls!r}"

    request.addfinalizer(assert_no_mutations)

    def install():
        def denied(*args, **kwargs):
            calls.append((args, kwargs))
            raise AssertionError(
                f"mutation reached before guard; denied mutation attempts: {calls!r}"
            )

        real_os_open = os.open

        def checked_os_open(path, flags, *args, **kwargs):
            if flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
                return denied(path, flags, *args, **kwargs)
            return real_os_open(path, flags, *args, **kwargs)

        def checked_open(original):
            def open_file(path, mode="r", *args, **kwargs):
                if any(flag in mode for flag in "wax+"):
                    return denied(path, mode, *args, **kwargs)
                return original(path, mode, *args, **kwargs)

            return open_file

        monkeypatch.setattr(os, "open", checked_os_open)
        monkeypatch.setattr(builtins, "open", checked_open(builtins.open))
        monkeypatch.setattr(io, "open", checked_open(io.open))
        for name in (
            "mkdir",
            "chmod",
            "fchmod",
            "umask",
            "rename",
            "replace",
            "unlink",
            "remove",
            "rmdir",
            "link",
            "symlink",
            "write",
            "ftruncate",
        ):
            monkeypatch.setattr(os, name, denied)
        monkeypatch.setattr(Path, "mkdir", denied)
        monkeypatch.setattr(tempfile, "mkstemp", denied)
        return calls

    return install


@pytest.fixture(autouse=True)
def _reset_project_names():
    """Reset the process-wide project-name context (Track 90A) around every test.

    The codec stays off under pytest unless a test opts in with ``wire_home``
    (or ``MM_TEST_WIRE_HOME``), so existing fixtures behave as before the shared
    project names and subprocess-driven tests inherit the same default.
    """
    from mind_meld import projectid

    projectid.reset()
    yield
    projectid.reset()


@pytest.fixture
def wire_home(monkeypatch):
    """Opt one test's device leg into the project-name codec.

    The leg's HOME is the test's own (set it with ``monkeypatch.setenv`` first);
    the opt-in is an environment variable, so child processes inherit it.
    """
    from mind_meld import projectid

    monkeypatch.setenv(projectid.WIRE_HOME_TEST_ENV, "1")


@pytest.fixture(autouse=True)
def _default_crypto_session() -> None:
    """Pin a default crypto session before each test; clear after.

    Ensures encrypt/decrypt work without per-test boilerplate. Tests that
    assert on fresh-session behavior should call crypto.clear_crypto_session()
    inside their test body to reset.
    """
    crypto.clear_crypto_session()
    crypto.set_crypto_session(_TEST_ROOT_SALT, _TEST_MEMORY_KB)
    yield
    crypto.clear_crypto_session()


@pytest.fixture(autouse=True)
def _isolate_keyring(monkeypatch) -> None:
    """Prevent tests from reading the real OS Keychain.

    get_passphrase() checks keyring first; a stale passphrase stored from a
    real mm session would override test env vars and make integration tests
    nondeterministic. Force keyring to report "not available" in every test.

    Track 73A's non-interactive reader walks `keyring.get_keyring()`
    members instead of calling `keyring.get_password`, so the backend is
    pinned to keyring's fail backend too. Tests that need a backend
    inject one by patching `keyring.get_keyring` themselves. A developer's
    PYTHON_KEYRING_BACKEND / KEYRING_PROPERTY_* (e.g. a KeePassXC scheme)
    would reshape backends the tests construct, so they are cleared.
    """
    import os

    import keyring.backends.fail

    for name in list(os.environ):
        if name == "PYTHON_KEYRING_BACKEND" or name.startswith("KEYRING_PROPERTY_"):
            monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr("keyring.get_password", lambda *a, **kw: None)
    monkeypatch.setattr("keyring.set_password", lambda *a, **kw: None)
    monkeypatch.setattr("keyring.get_keyring", lambda: keyring.backends.fail.Keyring())


@pytest.fixture(autouse=True)
def _isolate_devices_write_lock(monkeypatch, tmp_path) -> None:
    """Redirect devices/<id>.json write-lock to a per-test path.

    `update_last_seen` (and any future RMW mutator) routes through
    `mind_meld.devices._devices_write_lock()`, which flocks
    `DEVICES_WRITE_LOCK`. Without redirection, every test creates the
    sentinel in the real `~/.config/mind-meld/`. The flock itself is
    process-local so cross-test contention isn't a concern, but leaking
    files into the user's home dir is bad hygiene.

    Import devices explicitly so monkeypatch can resolve the dotted path
    even in tests (test_version, test_wheel) that don't otherwise touch it.
    """
    from mind_meld import devices as _devices

    monkeypatch.setattr(_devices, "DEVICES_WRITE_LOCK", tmp_path / "devices-write.lock")


@pytest.fixture(autouse=True)
def _isolate_git_capture_cache(monkeypatch, tmp_path):
    from pathlib import Path

    from mind_meld import capturecatchup, config, events, events_tail, pushtimings, rootprobes

    real_home = Path.home()
    monkeypatch.setattr(config, "GIT_CAPTURE_CACHE_PATH", tmp_path / "git-capture-cache.json")
    monkeypatch.setattr(events_tail, "CAPTURE_PROGRESS_PATH", tmp_path / "capture-progress.json")
    monkeypatch.setattr(pushtimings, "PUSH_TIMINGS_PATH", tmp_path / "push-timings.json")
    monkeypatch.setattr(capturecatchup, "CATCHUP_LOCK_PATH", tmp_path / "capture-catchup.lock")
    monkeypatch.setattr(capturecatchup, "CATCHUP_STATE_PATH", tmp_path / "capture-catchup.json")
    monkeypatch.setattr(capturecatchup, "start_detached_catchup", lambda _phases: False)
    monkeypatch.setattr(
        events,
        "_claude_projects_dir",
        lambda: (
            tmp_path / "_isolated_claude_projects"
            if Path.home() == real_home
            else Path.home() / ".claude" / "projects"
        ),
    )
    # Track 102A: the host-record probers read Codex, Muse, Antigravity,
    # Paseo and mmm records under this home, exactly as `_claude_projects_dir`
    # does for Claude. HOME is not moved suite-wide (see the isolation fixtures
    # below), so redirect the one patch point instead.
    monkeypatch.setattr(
        rootprobes,
        "_discovery_home",
        lambda: tmp_path / "_isolated_discovery_home" if Path.home() == real_home else Path.home(),
    )


@pytest.fixture(autouse=True)
def _isolate_syncthing(monkeypatch, tmp_path) -> None:
    """Redirect ``syncthing.config_dirs`` so no test reaches a real Syncthing."""
    from mind_meld import syncthing

    monkeypatch.setattr(syncthing, "config_dirs", lambda: [tmp_path / "_isolated_syncthing"])


@pytest.fixture
def fake_syncthing(tmp_path):
    """Run an in-process ``FakeSyncthing`` bound to the isolated config directory."""
    from tests.syncthing_folder import FakeSyncthing

    server = FakeSyncthing(tmp_path / "_isolated_syncthing", tmp_path / "storage")
    try:
        yield server
    finally:
        server.close()


@pytest.fixture
def real_syncthing_gate() -> None:
    """Opt a test into running ``initflow._check_syncthing`` without ``fake_syncthing``."""
    return None


@pytest.fixture(autouse=True)
def _default_init_syncthing(request, monkeypatch) -> None:
    """Default ``initflow._check_syncthing`` to silent owner-managed unless opted in."""
    if "fake_syncthing" in request.fixturenames or "real_syncthing_gate" in request.fixturenames:
        return
    from mind_meld import initflow

    monkeypatch.setattr(
        initflow,
        "_check_syncthing",
        lambda: initflow._SyncthingSetup(record=None, local_id=None, persisted=False),
    )


@pytest.fixture
def real_memory_setup_gate() -> None:
    """Opt a test into running ``initflow._ask_memory_setup`` instead of the default stub."""
    return None


@pytest.fixture(autouse=True)
def _default_init_memory_setup(request, monkeypatch) -> None:
    """Default ``initflow._ask_memory_setup`` to all-None answers unless opted in."""
    if "real_memory_setup_gate" in request.fixturenames:
        return
    from mind_meld import initflow

    monkeypatch.setattr(initflow, "_ask_memory_setup", lambda saved=None: (None, None, None))


@pytest.fixture(autouse=True)
def _isolate_identity_cache(monkeypatch, tmp_path) -> None:
    """Redirect ``mind_meld.identity.CACHE_PATH`` to a per-test path.

    ``identity.gather_local_identities`` writes
    ``~/.config/mind-meld/identity-cache.json`` on first read of a stale
    cache. Without isolation, every test that drives push tail / retro
    aggregator (test_events, test_init_events_backfill, test_retro_fleet_
    aggregator, test_integration) would pollute the user's real config
    dir AND read whatever was previously cached there — non-deterministic
    test runs.

    Pattern mirrors ``_isolate_pullhistory``: ``CACHE_PATH`` is module-
    level, read at call time inside ``locked_json_rmw``, so a single
    ``setattr`` suffices.
    """
    from mind_meld import identity as _identity

    monkeypatch.setattr(_identity, "CACHE_PATH", tmp_path / "identity-cache.json")


@pytest.fixture(autouse=True)
def _isolate_sidecar_and_lock(monkeypatch, tmp_path) -> None:
    """Redirect the manifest sidecar dir and the mm lockfile for EVERY test.

    ``_redirect_sidecar`` / ``_redirect_lock`` below have existed for a while as
    opt-in helpers, and most tests that need them call them — but not all.
    Instrumented during the Track 16A review: **47 tests** were writing the
    developer's real ``~/.config/mind-meld/last-push.json``, leaving it holding
    fixture values (``device_id: "dev-a"``, a ``base_path`` under
    ``/private/var/folders/.../pytest-of-*``). Others bumped the real
    ``last-autorun.json``, ``upgrade-state.json``, and ``mind-meld.lock``.

    Two concrete harms, both on the maintainer's own machine:

    * ``_recover_prior_manifest`` reads the sidecar when a remote manifest goes
      corrupt. ``sidecar.read`` scopes by device id, so a fixture-written
      sidecar is REJECTED rather than trusted — no data loss — but the device
      then falls through to peer-fallback recovery, which does not preserve
      this device's fresh local deletions. Running the suite quietly disarms
      the recovery path the subsystem exists for.
    * ``mm status``'s new staleness gate reads ``last-autorun.json``. The suite
      rewrites it to "now", so any local ``pytest`` run masks a genuinely
      wedged autopush for the next 48 hours — the suite forges the one signal
      the feature exists to produce.

    Autouse, same shape as the eight isolation fixtures above it. The opt-in
    helpers stay for tests that want the returned path.

    Imports the modules explicitly, for the same reason
    ``_isolate_devices_write_lock`` does: ``monkeypatch.setattr`` on a dotted
    string cannot resolve a module that the test never imported, and
    ``test_version`` / ``test_wheel`` touch neither sidecar nor lockfile.
    """
    _redirect_sidecar(monkeypatch, tmp_path)
    _redirect_lock(monkeypatch, tmp_path)


def redirect_skill_paths(monkeypatch, tmp_path, *, extra_rows=()) -> None:
    """Redirect every ``AGENT_ROWS`` skills root (plus ``extra_rows``) to tmp.

    Patches ``AGENT_ROWS`` and ``_TEST_SKILL_ROOT_OVERRIDES`` together so they
    are never observable in a mismatched state. Ordinary isolation calls this
    with no extras; the synthetic-row test passes ``extra_rows=(_SYNTHETIC,)``.

    Load-bearing layout, preserved:

    * the agent dir exists, the skills dir does NOT — keeps the installer's
      ``agent_dir.exists()`` pre-check and the ``skills_dir.mkdir(mode=0o700)``
      branch reachable.
    * one agent dir per agent — sharing one would make ``agent_dir.exists()``
      and ``target.parent.exists()`` agree unconditionally, which is exactly
      the predicate mismatch Track 17A exists to fix.
    """
    from mind_meld import skill_link as _skill_link

    rows = (*_skill_link.AGENT_ROWS, *extra_rows)
    monkeypatch.setattr(_skill_link, "AGENT_ROWS", rows)
    overrides: dict[str, str] = {}
    for row in rows:
        agent_dir = tmp_path / "agents" / row.key
        agent_dir.mkdir(parents=True, exist_ok=True)
        overrides[row.key] = str(agent_dir / "skills")
    monkeypatch.setattr(_skill_link, "_TEST_SKILL_ROOT_OVERRIDES", overrides)
    monkeypatch.setattr(_skill_link, "_marker_dir", lambda: tmp_path / "skill-markers")
    monkeypatch.setenv("MM_SKILLS_DIR", str(tmp_path / "agent-skills" / "retro-fleet"))


@pytest.fixture(autouse=True)
def _isolate_skill_links(monkeypatch, tmp_path, request) -> None:
    """Redirect the retro-fleet skill installer's targets to a tmp path.

    The installer mkdirs and symlinks into each ``AgentRow.skills_root`` and
    touches marker files in ``~/.config/mind-meld``. Every test that drove
    ``_push_core`` past its TTL gate, or ``init``, without stubbing the
    installer was mutating the developer's REAL agent config dirs. Measured
    when Track 16A added ``skill_link._refuse_real_home_under_pytest``:
    **67 tests** were reaching them. This is a pre-existing leak the
    extraction merely made visible.

    Redirects the roots rather than moving ``$HOME``. A suite-wide
    ``monkeypatch.setenv("HOME", ...)`` looks simpler and is a trap:
    ``importlib.metadata.version("mind-meld")`` resolves from the HOME-derived
    user site-packages, so a moved HOME degrades ``__version__`` to
    ``0.0.0+dev``.

    ``test_skill_link.py`` owns its own ``_isolate_paths`` fixture (it moves
    HOME deliberately, because it is testing the installer's real path
    resolution), so this one steps aside there to avoid fighting it.
    """
    if request.node.get_closest_marker("owns_skill_paths"):
        return

    redirect_skill_paths(monkeypatch, tmp_path)


@pytest.fixture(autouse=True)
def _isolate_upgrade_cache(monkeypatch, tmp_path) -> None:
    """Redirect ``upgrade.CACHE_PATH`` to a per-test path.

    ``upgrade.py:50`` freezes ``CACHE_PATH`` at import from the real HOME, so
    every test that reaches ``check_for_upgrade`` / ``emit_nudge_if_due`` /
    ``append_self_upgrade`` wrote the developer's real
    ``~/.config/mind-meld/upgrade-state.json``. Measured on the maintainer's
    machine: a bare ``pytest tests/test_silent_failure_contract.py`` moved its
    mtime.

    ``_isolate_sidecar_and_lock``'s docstring above already NAMES this file as a
    known harm -- it just never redirected it, because that fixture only owns
    ``SIDECAR_DIR`` and ``LOCK_PATH``. Two harms, same shape as the ones that
    fixture lists: the suite can spend the real 24h nudge gate (so a genuine
    "new version available" notice is suppressed on the maintainer's machine),
    and it can leave fixture version strings in a cache that ``mm status``
    reads.

    Imports the module explicitly rather than patching a dotted string, for the
    reason stated in ``_isolate_devices_write_lock``.
    """
    from mind_meld import upgrade as _upgrade

    cache_dir = tmp_path / "upgrade-cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(_upgrade, "CACHE_DIR", cache_dir)
    monkeypatch.setattr(_upgrade, "CACHE_PATH", cache_dir / "upgrade-state.json")


@pytest.fixture(autouse=True)
def _isolate_token_cache(monkeypatch, tmp_path) -> None:
    """Redirect ``mind_meld.token_usage.CACHE_PATH`` to a per-test path
    and reset all per-process warning sets.

    ``warm_token_cache_inline`` / ``reap_cache_entries`` /
    ``lock_and_get_files`` all read/write
    ``~/.config/mind-meld/session-tokens.json`` by default. Without
    isolation, every test that drives ``mm push`` / ``_run_events_tail``
    (test_integration, test_init_events_backfill, test_silent_failure_
    contract, etc.) pollutes the user's real config dir AND inherits
    whatever was cached there — non-deterministic.

    Also resets the two ``warn-once`` per-process state sets so a test
    that triggers a breadcrumb doesn't silently mute the same breadcrumb
    in a later test:
      - ``_WARNED_UNKNOWN_MODELS`` (estimate_cost path)
      - ``_WARNED_OVERSIZE_PATHS`` (iter_bounded_lines path; shared by the
        token walker and events.py's cwd + cursor readers)

    Pattern mirrors ``_isolate_identity_cache``: lazy-import inside the
    fixture body, single setattr per state.
    """
    from mind_meld import token_usage as _token_usage

    monkeypatch.setattr(_token_usage, "CACHE_PATH", tmp_path / "session-tokens.json")
    pricing_path = tmp_path / "pricing-cache.json"
    monkeypatch.setattr(_token_usage, "PRICING_CACHE_PATH", pricing_path)
    monkeypatch.setattr(_token_usage, "_PRICING_CACHE_MEMO", None)
    monkeypatch.setenv("MM_PRICING_CACHE_PATH", str(pricing_path))
    monkeypatch.setattr(_token_usage, "_WARNED_UNKNOWN_MODELS", set())
    monkeypatch.setattr(_token_usage, "_WARNED_OVERSIZE_PATHS", set())


@pytest.fixture(autouse=True)
def _isolate_host_usage(monkeypatch, tmp_path) -> None:
    """Point every host-usage reader root and cache at a per-test path.

    Since Track 19A the events tail reads the built-in Codex / Grok
    sources on every substantive push and init backfill, so without this every
    test that drives ``mm push`` / ``mm init`` would parse the DEVELOPER'S REAL
    ``~/.codex/sessions`` and write the real ``~/.config/mind-meld/*host-
    tokens.json`` caches. Same class of leak as ``_isolate_token_cache`` and
    ``_isolate_identity_cache``, with a sharper edge: the suite's own result
    would depend on which agents happen to be installed on the machine running
    it. A developer with a ``~/.grok/sessions`` directory gets the (correct)
    ``unsupported`` omission, which turns the healthy-tail control pin in
    ``test_silent_failure_contract.py`` into a ``degraded`` failure on their
    Mac while CI, where the directory does not exist, stays green.

    The redirected roots do not exist, so every reader returns a COMPLETED
    EMPTY scan — the healthy default, and the same thing CI would see. Tests
    that need populated or incomplete host data monkeypatch the reader
    function itself (``host_usage.read_codex_usage`` and friends), which is
    also what keeps them off real host logs.
    """
    from mind_meld import config as _config
    from mind_meld import host_usage as _host_usage
    from mind_meld.hosts import codex as _codex_host
    from mind_meld.hosts import grok as _grok_host

    root = tmp_path / "_isolated_hosts"
    monkeypatch.setattr(_codex_host, "CODEX_SESSIONS_PATH", root / "codex" / "sessions")
    monkeypatch.setattr(
        _codex_host, "CODEX_ARCHIVED_SESSIONS_PATH", root / "codex" / "archived_sessions"
    )
    monkeypatch.setattr(_codex_host, "CACHE_PATH", root / "host-tokens.json")
    monkeypatch.setattr(_grok_host, "GROK_SESSIONS_PATH", root / "grok" / "sessions")
    monkeypatch.setattr(_grok_host, "CACHE_PATH", root / "grok-host-tokens.json")
    monkeypatch.setattr(_host_usage, "MUSE_SESSIONS_PATH", root / "muse" / "sessions")
    monkeypatch.setattr(_host_usage, "MUSE_CACHE_PATH", root / "muse-host-tokens.json")
    monkeypatch.setattr(
        _host_usage, "AGY_CONVERSATIONS_PATH", root / "gemini" / "antigravity-cli" / "conversations"
    )
    monkeypatch.setattr(_host_usage, "AGY_CACHE_PATH", root / "agy-host-tokens.json")
    monkeypatch.setattr(
        _config, "DEFAULT_AGY_BRAIN_DIR", str(root / "gemini" / "antigravity-cli" / "brain")
    )


@pytest.fixture(autouse=True)
def _isolate_sync_observations(monkeypatch, tmp_path) -> None:
    """Give every simulated machine a local observation cache, never the account's."""
    from mind_meld import config, syncdiag

    configs: dict[str, int] = {}

    def cache_path():
        index = configs.setdefault(str(config.CONFIG_PATH), len(configs))
        name = "sync-observations.json" if index == 0 else f"sync-observations-{index}.json"
        return tmp_path / name

    monkeypatch.setattr(syncdiag, "cache_path", cache_path)


@pytest.fixture(autouse=True)
def _isolate_statedb(monkeypatch, tmp_path) -> None:
    """Every test database stays beside its isolated legacy history."""
    from mind_meld import config as _config
    from mind_meld import statedb

    monkeypatch.setattr(statedb, "DB_DIR", tmp_path / "mm_state")

    # Track 91A: the pull ledger lives in state.db and is per machine. A test that
    # runs two "machines" in one process switches `config.CONFIG_PATH` between
    # them; each distinct config gets its own database, the first keeping the
    # usual name. Without this the second machine would read the first one's
    # held versions and treat every peer edit as already seen.
    configs: dict[str, int] = {}

    def db_path():
        bound = statedb._bound_path.get()
        if bound is not None:
            return bound
        index = configs.setdefault(str(_config.CONFIG_PATH), len(configs))
        return statedb.DB_DIR / ("state.db" if index == 0 else f"state-{index}.db")

    monkeypatch.setattr(statedb, "db_path", db_path)


@pytest.fixture(autouse=True)
def _isolate_pullhistory(monkeypatch, tmp_path) -> None:
    """Keep legacy history inputs beside the isolated state.db.

    HISTORY_DIR is resolved at call time. New writers use statedb.DB_DIR;
    import/fallback must still never read the developer's real JSONL.
    Explicit per-test overrides remain possible (last patch wins).
    """
    from mind_meld import pullhistory as _pullhistory

    monkeypatch.setattr(_pullhistory, "HISTORY_DIR", tmp_path / "mm_state")


def history_rows() -> list[dict]:
    """Return every state.db history row in insertion (id) order, or ``[]``."""
    from mind_meld import pullhistory

    rows = pullhistory._read_table()
    return [] if rows is None else list(rows)


def import_history() -> None:
    """Create state.db and import legacy JSONL rows into the history table."""
    from mind_meld import pullhistory, statedb

    with statedb.connect(read_only=False) as conn, statedb.transaction(conn):
        pullhistory.import_if_needed(conn)


@pytest.fixture(autouse=True)
def _isolate_seen_sources(monkeypatch, tmp_path) -> None:
    """Redirect seen_sources.SEEN_DIR to a per-test path.

    Source-enable flows acknowledge sources in
    `~/.config/mind-meld/seen-sources.json`. Without this autouse, CLI-driven
    tests rewrite the user's real tracker (observed 2026-10-08), and a
    sandboxed run fails with PermissionError instead. `seen_sources` reads
    `SEEN_DIR` at call time; per-test overrides still win.
    """
    from mind_meld import seen_sources as _seen_sources

    monkeypatch.setattr(_seen_sources, "SEEN_DIR", tmp_path / "seen_sources")


@pytest.fixture(autouse=True)
def _isolate_mm_events_path(request, monkeypatch, tmp_path) -> None:
    """Redirect DEFAULT_SOURCES['mm-events'].path to a per-test directory.

    `mm init` (TestInitFlow + any future runner-driven test) calls
    `_run_events_backfill` -> `get_sources(config)`, which expands the
    mm-events source path. Without this isolation, every successful init
    writes backfilled events to the user's real
    `~/.local/share/mind-meld/events/<random-id>-<date>.jsonl`. Observed
    as 30+ phantom device-id files accumulating from local pytest runs
    after v0.11.8 added the init backfill — those phantom devices then
    inflate retro-fleet's "M of N known machines" header.

    `setitem` mutates the existing dict in place so consumers that did
    `from mind_meld.config import DEFAULT_SOURCES` (cli.py at module
    import time) see the patched path through their existing binding.
    Replacing the list via `setattr` would only update `config`'s
    namespace and leave `cli`'s stale reference to the original list.

    Opt-out: tests that assert on the canonical `~/.local/share/mind-meld`
    default value (e.g. `tests/test_config.py::TestMmEventsSource::
    test_mm_events_default_shape`) can decorate themselves with
    `@pytest.mark.no_mm_events_isolation` to skip the patch.
    """
    if request.node.get_closest_marker("no_mm_events_isolation"):
        return
    from mind_meld import config as _config

    target = next(
        (s for s in _config.DEFAULT_SOURCES if s.get("name") == "mm-events"),
        None,
    )
    if target is None:
        return
    isolated = str(tmp_path / "_isolated_mm_events")
    monkeypatch.setitem(target, "path", isolated)
    real = _config._is_default_mm_events_path

    def is_default(path: str, _real=real, _iso=isolated) -> bool:
        return _real(path) or _config._normalized_mm_events_path(
            path
        ) == _config._normalized_mm_events_path(_iso)

    monkeypatch.setattr(_config, "_is_default_mm_events_path", is_default)


def pytest_configure(config) -> None:
    """Register the `no_mm_events_isolation` marker so pytest doesn't
    warn about unknown markers."""
    config.addinivalue_line(
        "markers",
        "no_mm_events_isolation: opt out of the autouse "
        "_isolate_mm_events_path fixture (for tests that assert on "
        "DEFAULT_SOURCES['mm-events'].path canonical value)",
    )


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addini(
        "mm_group_check_tests",
        "Keep check-runner tests together in the default parallel run",
        type="bool",
        default=False,
    )


@pytest.hookimpl(tryfirst=True, optionalhook=True)
def pytest_xdist_make_scheduler(config: pytest.Config, log):
    if (
        config.getoption("dist") != "load"
        or config.getoption("maxschedchunk", default=None) is not None
        or not config.getini("mm_group_check_tests")
    ):
        return None

    import os
    import shlex

    configured_args = config.getini("addopts")
    environment_args = shlex.split(os.environ.get("PYTEST_ADDOPTS", ""))
    if any(
        arg in ("-d", "--dist") or arg.startswith("--dist=")
        for arg in (*configured_args, *environment_args)
    ):
        return None

    from xdist.scheduler import LoadScheduling

    class CheckRunnerScheduling(LoadScheduling):
        def _send_tests(self, node, num: int) -> None:
            batch = self.pending[:num]
            if not batch:
                return
            collection = self.collection
            assert collection is not None
            prefix = "tests/test_bin_check.py::"
            grouped_in_batch = sum(collection[index].startswith(prefix) for index in batch)
            if grouped_in_batch:
                # Keep the runner tests together using collection indices.
                # LoadScheduling still owns dispatch and worker recovery.
                runner_tests = []
                other_tests = []
                for index in self.pending:
                    if collection[index].startswith(prefix):
                        runner_tests.append(index)
                    else:
                        other_tests.append(index)
                self.pending[:] = runner_tests + other_tests
                num = len(runner_tests) + len(batch) - grouped_in_batch
            super()._send_tests(node, num)

    return CheckRunnerScheduling(config, log)


@pytest.fixture
def test_root_salt() -> bytes:
    """Exported for tests that need the fixture's root_salt explicitly."""
    return _TEST_ROOT_SALT


@pytest.fixture
def test_memory_kb() -> int:
    """Exported for tests that need the fixture's memory_kb explicitly."""
    return _TEST_MEMORY_KB


# ─── Shared CLI integration helpers ──────────────────────────────────────
#
# Plain module-level functions imported by tests that drive the CLI via
# CliRunner. Canonical home for these so multiple test modules can pull from
# a single location.

PASSPHRASE = "shared-cli-test-passphrase"
MEMORY_KB = 1024


def _make_config(tmp_path, storage_dir, claude_dir, device_id="dev-a", device_name="Mac A"):
    """Write a valid config.toml for a single-claude-source setup."""
    from mind_meld.config import save_config

    config_path = tmp_path / "config.toml"
    config = {
        "device": {"id": device_id, "name": device_name},
        "storage": {"path": str(storage_dir)},
        "sync": {
            "max_file_size": 52_428_800,
            "sources": [
                {"name": "claude", "path": str(claude_dir), "type": "claude"},
            ],
        },
        "crypto": {"argon2_memory_kb": MEMORY_KB},
    }
    save_config(config, config_path)
    return config_path, config


def _populate_claude(claude_dir, contents: str = "Data scientist") -> None:
    """Populate a claude_dir with a single memory file so push has work to do."""
    memory = claude_dir / "projects" / "-Users-user-myapp" / "memory"
    memory.mkdir(parents=True)
    (memory / "role.md").write_text(contents)


def _redirect_sidecar(monkeypatch, tmp_path):
    """Redirect SIDECAR_DIR to a tmp path so log writes are hermetic.

    `_auto_log_path` reads `sidecar.SIDECAR_DIR` at call time, so patching
    the one constant is sufficient — no `mind_meld.cli._AUTO_LOG_DIR` alias
    to keep in sync.
    """
    from mind_meld import sidecar as _sidecar

    iso = tmp_path / "sidecar"
    iso.mkdir(parents=True, exist_ok=True)
    # setattr on the MODULE OBJECT, not a dotted string: the string form does
    # `getattr(mind_meld, "sidecar")`, which raises AttributeError in tests that
    # never imported the submodule (test_version, test_wheel). Same reason
    # `_isolate_devices_write_lock` imports `devices` explicitly.
    monkeypatch.setattr(_sidecar, "SIDECAR_DIR", iso)
    return iso


def _redirect_lock(monkeypatch, tmp_path):
    from mind_meld import config as _config
    from mind_meld import lockfile as _lockfile

    lp = tmp_path / "test.lock"
    monkeypatch.setattr(_config, "LOCK_PATH", lp)
    monkeypatch.setattr(_lockfile, "LOCK_PATH", lp)
    return lp


def _setup_real_config(tmp_path, monkeypatch):
    """Full working config so we reach _pull_core / _push_core."""
    from mind_meld.crypto import bootstrap_crypto_init
    from mind_meld.devices import register_device
    from mind_meld.storage.local import LocalBackend

    storage_dir = tmp_path / "storage"
    claude_dir = tmp_path / ".claude"
    _populate_claude(claude_dir)
    config_path, _ = _make_config(tmp_path, storage_dir, claude_dir)

    backend = LocalBackend(storage_dir)
    bootstrap_crypto_init(backend, PASSPHRASE, argon2_memory_kb=MEMORY_KB)
    register_device(backend, "dev-a", "Mac A")

    monkeypatch.setattr("mind_meld.config.CONFIG_PATH", config_path)
    _redirect_lock(monkeypatch, tmp_path)
    monkeypatch.setenv("MINDMELD_PASSPHRASE", PASSPHRASE)
    return claude_dir


def make_git_checkout(directory: Path) -> Path:
    """Create a `.git/` directory with `HEAD` inside `directory`."""
    git_dir = directory / ".git"
    git_dir.mkdir(parents=True, exist_ok=True)
    (git_dir / "HEAD").write_text("ref: refs/heads/main\n")
    return git_dir


# ─── Track 73A non-interactive keyring fakes ─────────────────────────────
#
# Shared by tests/test_crypto.py (unit) and
# tests/test_silent_failure_contract.py (CliRunner end-to-end). The fake
# `secretstorage` module family is installed in sys.modules per test;
# prompt surfaces are spies that fail the test if reached.


class _FakeBackend:
    """Non-Secret-Service keyring backend with a scripted get_password."""

    def __init__(self, value=None, error=None):
        self.value = value
        self.error = error
        self.calls = 0
        self.seen: list[tuple[str, str]] = []

    def get_password(self, service, username):
        self.calls += 1
        self.seen.append((service, username))
        if self.error is not None:
            raise self.error
        return self.value


class _FakeDBusError(Exception):
    """Stand-in for jeepney's DBusErrorResponse: carries a `.name`."""

    def __init__(self, name: str):
        super().__init__(name)
        self.name = name


class _SecretStorageHarness:
    """Fake secretstorage module family with scripted collection state."""

    def __init__(self) -> None:
        self.items: list = []
        self.locked = False
        self.collection_error: BaseException | None = None
        self.is_locked_error: BaseException | None = None
        self.dbus_init_error: BaseException | None = None
        self.searches: list[dict] = []
        self.collection_paths: list[str] = []
        self.prompt_calls: list[str] = []
        self.dbus_init_calls = 0
        # Exception classes are (re)created by install().
        self.SecretStorageException: type[Exception] | None = None
        self.ItemNotFoundException: type[Exception] | None = None
        self.LockedException: type[Exception] | None = None
        self.NotAvailable: type[Exception] | None = None

    def make_item(self, secret: bytes = b"stored-pw", error: BaseException | None = None):
        harness = self

        class _Item:
            def get_secret(self):
                if error is not None:
                    raise error
                return secret

            def unlock(self):
                harness.prompt_calls.append("item.unlock")
                raise AssertionError("non-interactive read called item.unlock()")

        return _Item()

    def install(self, monkeypatch) -> None:
        import sys
        import types

        harness = self

        class SecretStorageException(Exception):
            pass

        class ItemNotFoundException(SecretStorageException):
            pass

        class LockedException(SecretStorageException):
            pass

        class SecretServiceNotAvailableException(SecretStorageException):
            pass

        self.SecretStorageException = SecretStorageException
        self.ItemNotFoundException = ItemNotFoundException
        self.LockedException = LockedException
        self.NotAvailable = SecretServiceNotAvailableException

        def prompt_spy(name):
            def _spy(*a, **kw):
                harness.prompt_calls.append(name)
                raise AssertionError(f"non-interactive read reached {name}()")

            return _spy

        class _Conn:
            def close(self):
                pass

        class _Collection:
            def __init__(self, conn, path="/org/freedesktop/secrets/aliases/default"):
                if harness.collection_error is not None:
                    raise harness.collection_error
                self.connection = conn
                harness.collection_paths.append(path)

            def is_locked(self):
                if harness.is_locked_error is not None:
                    raise harness.is_locked_error
                return harness.locked

            def unlock(self):
                return prompt_spy("collection.unlock")()

            def search_items(self, attributes):
                harness.searches.append(dict(attributes))
                return iter(list(harness.items))

        def dbus_init():
            harness.dbus_init_calls += 1
            if harness.dbus_init_error is not None:
                raise harness.dbus_init_error
            return _Conn()

        ss = types.ModuleType("secretstorage")
        coll_mod = types.ModuleType("secretstorage.collection")
        exc_mod = types.ModuleType("secretstorage.exceptions")
        exc_mod.SecretStorageException = SecretStorageException
        exc_mod.ItemNotFoundException = ItemNotFoundException
        exc_mod.LockedException = LockedException
        exc_mod.SecretServiceNotAvailableException = SecretServiceNotAvailableException
        coll_mod.DEFAULT_COLLECTION = "/org/freedesktop/secrets/aliases/default"
        coll_mod.Collection = _Collection
        coll_mod.create_collection = prompt_spy("create_collection")
        coll_mod.get_default_collection = prompt_spy("get_default_collection")
        ss.Collection = _Collection
        ss.dbus_init = dbus_init
        ss.create_collection = prompt_spy("create_collection")
        ss.get_default_collection = prompt_spy("get_default_collection")
        ss.collection = coll_mod
        ss.exceptions = exc_mod
        # secretstorage.util holds the prompt runner; crypto never imports
        # it, so reaching it means a regression routed through a prompt.
        util_mod = types.ModuleType("secretstorage.util")
        util_mod.exec_prompt = prompt_spy("exec_prompt")
        util_mod.unlock_objects = prompt_spy("unlock_objects")
        ss.util = util_mod
        # keyring's SecretService module binds secretstorage at import (the
        # real one on Linux, none on macOS). Import it BEFORE the fakes enter
        # sys.modules, so it never binds a fake that undo would then keep;
        # then rebind it so a regression that routes a Secret Service member
        # through keyring's own read hits the spies, not a session keyring.
        import keyring.backends.SecretService as _keyring_ss

        monkeypatch.setitem(sys.modules, "secretstorage", ss)
        monkeypatch.setitem(sys.modules, "secretstorage.collection", coll_mod)
        monkeypatch.setitem(sys.modules, "secretstorage.exceptions", exc_mod)
        monkeypatch.setitem(sys.modules, "secretstorage.util", util_mod)
        monkeypatch.setattr(_keyring_ss, "secretstorage", ss, raising=False)
        monkeypatch.setattr(_keyring_ss, "exceptions", exc_mod, raising=False)


def _ss_member(scheme: str | None = None, preferred_collection: str | None = None):
    """A real keyring Secret Service backend object (constructs anywhere)."""
    from keyring.backends.SecretService import Keyring as _SSKeyring

    member = _SSKeyring()
    if scheme is not None:
        member.scheme = scheme
    if preferred_collection is not None:
        member.preferred_collection = preferred_collection
    return member


def _chainer(members: list):
    """(ChainerBackend instance, backends-access log) over fixed members."""
    from keyring.backends.chainer import ChainerBackend

    calls: list[int] = []

    class _Chainer(ChainerBackend):
        @property
        def backends(self):  # noqa: D102 - counting test double
            calls.append(1)
            return list(members)

    return _Chainer(), calls


def _use_backend(monkeypatch, backend) -> None:
    import keyring

    monkeypatch.setattr(keyring, "get_keyring", lambda: backend)

    def _no_global_get_password(*a, **kw):
        raise AssertionError("non-interactive read called keyring.get_password()")

    monkeypatch.setattr(keyring, "get_password", _no_global_get_password)


@pytest.fixture
def ss_harness(monkeypatch) -> _SecretStorageHarness:
    harness = _SecretStorageHarness()
    harness.install(monkeypatch)
    monkeypatch.delenv("MINDMELD_PASSPHRASE", raising=False)
    return harness
