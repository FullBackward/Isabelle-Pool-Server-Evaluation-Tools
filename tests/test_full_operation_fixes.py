"""The full-operation audit's merge gate (REVIEW_FULL_OPERATION.md §3), evaluation side: F6
(the small-step eval scripts decide on `success`) and the re-audit's G5 tests of F6 and F7. The
server side is in the IPS repository's tests/test_full_operation_fixes.py.
"""

from __future__ import annotations

import asyncio
from typing import Any, Dict

import pytest


# ----- F6: the small-step eval scripts decide on `success`, never on wording ---------------------

# today's failure texts (Isabelle's, Scala's step timeout, success_checker's PIDE fallback): none
# holds the word "error", so the old classifier took each for an accepted warning
_FAILED_STEP_TEXTS = [
    "Failed to finish proof⌂:\ngoal (1 subgoal):\n 1. False",
    'Undefined fact: "foo_bar"',
    "Command timed out after 30000 ms (still running) — rolled back, the document is unchanged; "
    "retry with a larger timeout",
    "a command of this step failed (PIDE status failed) without an error message",
    "Warning: introduced fixed type variable",
]


@pytest.mark.parametrize("text", _FAILED_STEP_TEXTS)
def test_f6_a_failed_step_is_never_accepted(text: str) -> None:
    from evaluation.scripts.eval_stats import step_accepted  # pylint: disable=import-outside-toplevel

    assert step_accepted({"success": False, "error": text}) is False
    assert step_accepted({"success": True, "error": None}) is True


def test_f6_the_eval_script_stops_at_a_failed_step(tmp_path) -> None:
    from evaluation.scripts import eval_smallstep_server_client_1_worker_no_reuse as ev  # pylint: disable=import-outside-toplevel

    thy = tmp_path / "T.thy"
    thy.write_text('theory T imports Main begin\nlemma a: "False" by simp\nlemma b: "True" by simp\nend\n')

    class _Client:
        def __init__(self) -> None:
            self.steps = 0

        async def create_session(self, imports: Any, field: Any) -> Dict[str, Any]:
            return {"session_id": "s", "lease_id": "l"}

        async def enter_theory(self, *a: Any, **k: Any) -> Dict[str, Any]:
            return {"success": True}

        async def execute_command(self, sid: str, command: str, **k: Any) -> Dict[str, Any]:
            self.steps += 1
            if "False" in command:
                return {"success": False, "error": _FAILED_STEP_TEXTS[0], "subgoals": []}
            return {"success": True, "error": None, "subgoals": []}

        async def close_session(self, *a: Any, **k: Any) -> Dict[str, Any]:
            return {"success": True}

    client = _Client()
    res = asyncio.run(ev.run_theory(client, thy, field="HOL", timeout=10, print_steps=False))  # type: ignore[arg-type]
    assert res.ok is False and res.accepted_steps < res.total_steps, res
    assert not res.steps[-1].accepted and "Failed to finish proof" in (res.steps[-1].error or "")


_RUNNERS = ["run_isabelle_pool_server.py", "run_isabelle_pool_server_lsp.py", "run_isabelle_mcp.py",
            "run_autocorrode_iq.py"]


@pytest.mark.parametrize("runner", _RUNNERS)
def test_g5_f7_every_runner_records_the_score_with_the_server_s_mode(runner: str) -> None:
    """Mutation M7b: a runner that set `arbiter_solved` itself dropped `ml_mode`. Each runner
    passes the arbiter's verdict to record_verdict, and sets the score nowhere else (only False,
    when there is no final file to check). Since round 4 (D1) the four runners end an attempt
    through one helper, ``common.attempt_end.finish_attempt``, which they give their own
    ``check`` and ``record_verdict``: the helper records the arbiter's verdict."""
    import ast  # pylint: disable=import-outside-toplevel
    from pathlib import Path  # pylint: disable=import-outside-toplevel

    cmp_dir = Path(__file__).resolve().parents[1] / "evaluation" / "MCP-comparison"
    tree = ast.parse((cmp_dir / runner).read_text(encoding="utf-8"))
    ends = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
            and ast.unparse(n.func) == "finish_attempt"]
    assert len(ends) == 1, f"{runner}: finish_attempt is called {len(ends)} times"
    kw = {k.arg: ast.unparse(k.value) for k in ends[0].keywords}
    assert kw.get("check") == "check" and kw.get("record_verdict") == "record_verdict", kw
    helper = ast.parse((cmp_dir / "common" / "attempt_end.py").read_text(encoding="utf-8"))
    recorded = [f for f in ast.walk(helper) if isinstance(f, ast.AsyncFunctionDef)
                and any(isinstance(n, ast.Call) and ast.unparse(n) == "record_verdict(result, verdict)"
                        for n in ast.walk(f))]
    assert len(recorded) == 1, f"record_verdict(result, verdict) is called {len(recorded)} times"
    assert any(isinstance(n, ast.Assign) and [ast.unparse(t) for t in n.targets] == ["verdict"]
               and isinstance(n.value, ast.Await) for n in ast.walk(recorded[0])), \
        "the recorded verdict is not the arbiter's"
    for t in (tree, helper):
        for n in ast.walk(t):
            if isinstance(n, (ast.Assign, ast.AnnAssign)):
                targets = n.targets if isinstance(n, ast.Assign) else [n.target]
                if any(ast.unparse(x) in ("result.arbiter_solved", "result.arbiter_ml_mode")
                       for x in targets):
                    assert ast.unparse(n.value) == "False", f"{runner}: {ast.unparse(n)}"


_ACCEPTING_ERROR_TEXTS = _FAILED_STEP_TEXTS[:3]


@pytest.mark.parametrize("text", _ACCEPTING_ERROR_TEXTS)
def test_g5_f6_the_with_reuse_script_stops_at_a_failed_step(monkeypatch, tmp_path, text: str) -> None:
    """Mutation M6a: the with-reuse script with its warning rescue put back (agent I's probe: before
    F6 it answered ok=True with every step accepted)."""
    from evaluation.scripts import eval_smallstep_server_client_with_reuse as ev  # pylint: disable=import-outside-toplevel

    class _Client:
        def __init__(self, **kw: Any) -> None:
            pass

        async def __aenter__(self) -> "_Client":
            return self

        async def __aexit__(self, *a: Any) -> None:
            return None

        async def acquire_session(self, **kw: Any) -> Dict[str, Any]:
            return {"session_id": "s", "lease_id": "l", "reused": False}

        async def enter_theory(self, *a: Any, **k: Any) -> Dict[str, Any]:
            return {"success": True}

        async def execute_command(self, sid: str, command: str, **k: Any) -> Dict[str, Any]:
            if '"False"' in command:
                return {"success": False, "error": text, "subgoals": []}
            return {"success": True, "error": None, "subgoals": []}

        async def release_session(self, *a: Any, **k: Any) -> Dict[str, Any]:
            return {"success": True}

    monkeypatch.setattr(ev, "PoolAsyncClient", _Client)
    thy = tmp_path / "T.thy"
    thy.write_text('theory T imports Main begin\nlemma b: "True" by simp\nlemma a: "False" by simp\n'
                   'lemma c: "True" by simp\nend\n', encoding="utf-8")
    res = asyncio.run(ev.run_theory("http://x", thy, field="HOL", timeout=10, print_steps=False, worker_id=0))
    assert res.ok is False and res.accepted_steps < res.total_steps, res
