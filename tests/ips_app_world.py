"""The IPS app with a faked backend, for the tests that drive the arbiter or a harness against the
real routes: the real ``SessionManager``, the real routes through FastAPI's ``TestClient``, a real
``MemoryAwareSession`` whose backend calls are faked. No Isabelle, no server process.

A copy of the ``world`` fixture of the IPS repository's tests/test_isolation_round.py; the server
code comes from the IPS checkout (its ``server`` package installed from the checkout, README.md)."""

from __future__ import annotations

import contextlib
import time
import uuid
from typing import Any

import pytest

from server.app.api.v1.deps import get_heap_pool, get_session_manager
from server.app.main import app
from server.app.sessions.session_class import MemoryAwareSession
from server.app.sessions.session_manager import SessionManager

SORRY_REPORT = {
    "success": True,
    "commands": [
        {"i": 2, "kind": "lemma", "line": 1, "node_line": 2,
         "range": {"start": {"line": 2, "col": 1}, "end": {"line": 2, "col": 22}}},
        {"i": 4, "kind": "sorry", "line": 1, "node_line": 2,
         "range": {"start": {"line": 2, "col": 24}, "end": {"line": 2, "col": 29}}},
    ],
}
NO_SORRY_REPORT = {"success": True, "commands": [SORRY_REPORT["commands"][0]]}


class _Backend:
    """Runs each call at once in the caller's thread; ``raw`` records the resets."""

    def __init__(self) -> None:
        self.resets = 0
        self.raw = type("Raw", (), {"reset": lambda _self: self._reset(),
                                    "current_thy_name_string": lambda _self: "T"})()

    def _reset(self) -> None:
        self.resets += 1

    def submit(self, fn: Any) -> Any:
        import concurrent.futures  # pylint: disable=import-outside-toplevel
        fut: Any = concurrent.futures.Future()
        try:
            fut.set_result(fn())
        except Exception as e:  # noqa: BLE001  pylint: disable=broad-exception-caught
            fut.set_exception(e)
        return fut

    def close(self) -> None:
        pass


def _session(sm: SessionManager) -> MemoryAwareSession:
    key = sm.build_dependency_key(["Main"], "HOL")
    s = MemoryAwareSession(session_id=uuid.uuid4(), session_theories=["Main"], loaded_theories=["Main"],
                           dependency_key=key, wrapper_theory=None, session_field="HOL",
                           backend=_Backend(), task_group="default")

    def load_document(text: str, *_a: Any, **_k: Any) -> Any:
        rep = SORRY_REPORT if "sorry" in text else NO_SORRY_REPORT
        s.last_chunk_report = {"report": rep, "execution_time": 0.01, "timestamp": time.time()}
        s.command_history.append({"type": "document_load", "command": text[:40], "success": True})
        return type("R", (), {"success": True, "error": None})()

    s.load_document = load_document  # type: ignore[method-assign]
    s.fill_queries.sledgehammer_at_command = lambda *a, **k: {  # type: ignore[method-assign]
        "found": True, "subgoals": 1, "results": ["Try this: by (simp add: A_private_fact) (1 ms)"]}
    s.prover.check_prover_dead = lambda *a, **k: False  # type: ignore[method-assign]
    s.prover.read_memory = lambda *a, **k: False  # type: ignore[method-assign]
    s.fill_queries.fill_check_at_command = lambda *a, **k: {"checked": True, "skip_proof": False, "oracles": [], "rests_on": [], "error": None}  # type: ignore[method-assign]  # FILL2-10
    with sm._lock:  # pylint: disable=protected-access
        sm._lru[s.session_id] = s  # pylint: disable=protected-access
    return s


@contextlib.asynccontextmanager
async def _no_lifespan(_app: Any) -> Any:
    yield


@pytest.fixture()
def world() -> Any:
    saved = app.router.lifespan_context
    app.router.lifespan_context = _no_lifespan
    sm = SessionManager()
    sm.memory_management_enabled = False
    sess = _session(sm)
    app.dependency_overrides[get_session_manager] = lambda: sm
    app.dependency_overrides[get_heap_pool] = lambda: object()
    try:
        yield sm, sess
    finally:
        app.dependency_overrides.pop(get_session_manager, None)
        app.dependency_overrides.pop(get_heap_pool, None)
        app.router.lifespan_context = saved

