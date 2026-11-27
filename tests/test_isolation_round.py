"""The isolation and results round (reviewer's brief 2026-11-20, Part B), evaluation side: B2.
The server side is in the IPS repository's tests/test_isolation_round.py."""

from __future__ import annotations

import asyncio
import importlib.util
from pathlib import Path
from typing import Any


# --- B2 (M-N3): an arbiter failure is no verdict, not "unsolved" ------------------------------

_MCP_CMP = Path(__file__).resolve().parents[1] / "evaluation" / "MCP-comparison"


def test_b2_an_arbiter_failure_is_left_out_of_pass_at_1(monkeypatch: Any, tmp_path: Path,
                                                         capsys: Any) -> None:
    monkeypatch.syspath_prepend(str(_MCP_CMP))
    from common import arbiter  # pylint: disable=import-outside-toplevel
    from common.metrics import AttemptResult  # pylint: disable=import-outside-toplevel
    from common.problems import Problem  # pylint: disable=import-outside-toplevel

    class _Refused:
        def raise_for_status(self) -> None:
            raise RuntimeError("Server error '503 Service Unavailable'")  # httpx raises so

    class _Client:
        def __init__(self, **kw: Any) -> None:
            pass

        async def __aenter__(self) -> "_Client":
            return self

        async def __aexit__(self, *a: Any) -> None:
            return None

        async def verify_bigstep_text(self, **kw: Any) -> Any:
            return _Refused()

    monkeypatch.setattr(arbiter, "PoolAsyncClient", _Client)
    final = tmp_path / "P.thy"
    final.write_text('theory P imports Main begin\ntheorem t: "True" by simp\nend\n', encoding="utf-8")
    problem = Problem(name="P", theorem_name="t", imports=["Main"], statement='"True"',
                      full_text="", path=final)
    verdict = asyncio.run(arbiter.check(problem, final, gym_url="http://x"))
    failed = AttemptResult(system="isabelle_pool_server", problem="P", repeat=0)
    arbiter.record_verdict(failed, verdict)
    assert failed.arbiter_solved is False and failed.arbiter_no_verdict is True

    solved = AttemptResult(system="isabelle_pool_server", problem="P", repeat=1)
    arbiter.record_verdict(solved, {"solved": True, "ml_mode": "permissive"})
    assert solved.arbiter_no_verdict is False
    runs = tmp_path / "runs" / "isabelle_pool_server"
    runs.mkdir(parents=True)
    (runs / "results.jsonl").write_text(failed.to_json() + "\n" + solved.to_json() + "\n")
    spec = importlib.util.spec_from_file_location("mcp_cmp_analyze_b2", _MCP_CMP / "analyze.py")
    analyze = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(analyze)  # type: ignore[union-attr]
    analyze.summarize(tmp_path / "runs")
    out = capsys.readouterr().out
    row = next(l for l in out.splitlines() if l.startswith("| isabelle_pool_server |"))
    cells = [c.strip() for c in row.strip("|").split("|")]
    assert cells[2:6] == ["2", "1", "1.00", "1"]  # attempts, no verdict, pass@1, solved
    assert "P: isabelle_pool_server/.=1/1" in out
    assert "no verdict" in out
