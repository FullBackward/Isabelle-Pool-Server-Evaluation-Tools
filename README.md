# Isabelle Pool Server: evaluation and experiments

The benchmarks, harnesses and experiments of the [Isabelle Pool Server](../Isabelle-Pool-Server)
(IPS): the small-step and big-step benchmark scripts with their consolidated results, the cross-MCP
comparison harness, the memory-scaling experiments (IPS against PIDE MCP) and the training-metrics
experiments. They were split out of the IPS repository on 2026-11-27 (round E), with their history:
`git log -- evaluation` here holds every commit of IPS that touched `evaluation/` and the moved tests
(the commits were rewritten by the split, so their hashes differ from IPS's; the subjects are the
same).

The evaluation imports IPS's **client** only (`tests/test_dependency_rules.py`). It talks to an IPS
server over HTTP, starts IPS's server and MCP servers as processes in an **IPS checkout**, and reads
a few files of that checkout.

## Layout

| Path | What |
|---|---|
| `evaluation/scripts/` | small-step and big-step benchmark scripts (`eval_*`), the theory splitter, `server_mode.py` (the scripts stop on a server that is not strict), `consolidate_runs.py` |
| `evaluation/results/` | consolidated benchmark runs (`benchmark_runs.json`/`.csv`, its README); `evaluation/runs_analysis.ipynb` reads them |
| `evaluation/MCP-comparison/` | the cross-MCP harness (four runners, the arbiter, the preflight, `analyze.py`); its README |
| `evaluation/memory_scaling/` | `memscale`: IPS against PIDE MCP with many sessions; README and SERVER_GUIDE |
| `evaluation/training_metrics/` | `trainmetrics`: T1–T6 on the HOL-Analysis corpus; README and SERVER_GUIDE |
| `evaluation/Server_Concurrency.thy` | a formal concurrency proof for acquire/release |
| `evaluation/ips_checkout.py` | the one setting that names the IPS checkout |
| `tests/` | the unit tests of this code (no Isabelle, no server process) |
| `compose.evaluation.yml` | a compose override that mounts this repository into the IPS container |
| `ISSUES.md` | the open findings of the evaluation, moved from IPS's tracker |

The folder READMEs were written while the evaluation lived in IPS: a path such as `docs/…`,
`deploy/…`, `server/…`, `mcp_servers/…` or `claude-work/…` in them is a path of the IPS repository.

## The IPS checkout (`IPS_CHECKOUT`)

One setting names the IPS checkout: the environment variable `IPS_CHECKOUT`; unset, it is
`../Isabelle-Pool-Server` beside this repository (`evaluation/ips_checkout.py`). It is used where
the evaluation needs IPS beyond HTTP:

- the MCP-comparison harness starts IPS's two MCP servers with `PYTHONPATH: $IPS_CHECKOUT`
  (`evaluation/MCP-comparison/config.yaml`);
- memscale and the training metrics start a fresh IPS server (`python -m server.app.main`) with the
  checkout as its working directory, and record the checkout's commit (`ips_commit`) beside this
  repository's (`evaluation_commit`; the census journal keys both);
- the training-metrics local smoke reads `$IPS_CHECKOUT/examples/mcp_lsp_demo.thy`.

No IPS code is copied here. Two test helpers are copies of IPS's (`tests/conftest.py`, and
`tests/ips_app_world.py` from IPS's `tests/test_isolation_round.py`); the server code they drive is
the checkout's.

## Setup

Python 3.10 or later (IPS's container uses 3.12). Install the IPS packages from the checkout first,
then this repository:

```bash
git clone https://github.com/FullBackward/Isabelle-Pool-Server-Evaluation-Tools.git
cd Isabelle-Pool-Server-Evaluation-Tools
python -m venv .venv && source .venv/bin/activate
IPS="${IPS_CHECKOUT:-../Isabelle-Pool-Server}"
pip install -e "$IPS/client"      # the IPS client (import name `client`)
pip install -e "$IPS[mcp]"        # IPS's server package and the MCP servers' dependencies
pip install -e ".[dev]"           # this repository's dependencies and pytest
```

The IPS server package is needed by the experiments that start an IPS server (memscale, the
training metrics), by the MCP-comparison runs that start IPS's MCP servers, and by the tests that
drive IPS's FastAPI app in-process or pin a copy to the server's code. A run that only talks to a
running server over HTTP needs the client alone.

The client can also come from a git URL at a commit instead of the path (the same for the server
package, without `#subdirectory=client`):

```bash
pip install "isabelle-pool-server-client @ git+https://github.com/Deep-LCF/Isabelle-Pool-Server@<commit>#subdirectory=client"
```

`pyproject.toml` names the two IPS packages by name only, so `pip install -e ".[dev]"` takes the
ones installed before it. A pinned commit is the reproducible choice for a published run; the path
is the one for working on both repositories at once.

## Tests

```bash
python -m pytest tests          # about 470 tests, no Isabelle; one live test skips without a server
```

The tests that drive IPS's app (`tests/ips_app_world.py`) import the server from the installed IPS
package, so they test against that checkout's server. The tests that read `/proc` run only on Linux.

## Running against the IPS container

The training-metrics `--local-smoke` (three Main-only theories on the HOL heap) used to run inside
the IPS container from IPS's `/app`. Two ways now:

1. **From the host, against the container's server.** Every script takes `--ips-external` (the
   running server at `http://127.0.0.1:8000`, which the container publishes on the host): from
   `evaluation/training_metrics/`, `scripts/02_smoke.sh --local`. The IPS rows send the theories
   to the server as text; `ISABELLE="docker exec isabelle-pool-server isabelle"` makes the run's
   environment block record the container's Isabelle (`scripts/00_check_env.sh`). A step that
   starts Isabelle itself (the PIDE MCP row) needs an Isabelle where it runs.
2. **Inside the container, with this repository mounted.** `compose.evaluation.yml` mounts this
   repository read-only at `/evaluation`, its training-metrics `results/` writable, and sets
   `IPS_CHECKOUT=/app`:

   ```bash
   cd ../Isabelle-Pool-Server
   docker compose -f docker-compose.yml -f ../Isabelle-Pool-Server-Evaluation-Tools/compose.evaluation.yml \
     up -d isabelle-pool-server
   docker compose exec isabelle-pool-server bash -lc \
     'cd /evaluation/evaluation/training_metrics && PYTHON=python scripts/02_smoke.sh --local'
   ```

   Compose resolves the override's paths against the IPS checkout; `IPS_EVALUATION` names this
   repository when it is not beside the checkout. A plain `docker compose up -d` in IPS recreates
   the container without the mount.

## Evaluation workflow

**No automatic retry (owner, 2026-11-20, round 2 decision 3):** no harness here sends a refused or
failed IPS call again on its own. It records the server's `status`, `error`, `detail`, `state`,
`retry` (`trainmetrics.replay.refusal_of`; fields `acquire_refusal`, `create_refusal`, `refusal`,
`recovery_refusal`) and goes on; the retry count fields stay, always 0. Whether to retry is the
caller's choice. Kept: polls of a running call, waits for a process to come up, T5's budget ladder
(the measurement itself). memscale E3's recovery and T6's larger-budget advance wait for
`GET /api/v1/memory` to say the call would be admitted (`memscale/admission.py`: poll every 5 s, at
most 600 s; a bound reached is not tried), then try once (round 2 fixes B6); both series differ
from the runs before `f74d582` (an IPS commit). E3 reads `admission.sessions[<heap>].admit` (a heap
with no row uses the `HOL` row, else `admission.build`; `recovery_gate.fact` names the row); T6's
gate admits whenever the server gives its facts: a step is never refused for memory (IPS's memory
round, sub-decision ①; before it, T6 waited for a suspended session at critical). No word, no try:
an IPS server without `admission` is refused before a T6 cell, an E3 run and an MCP-comparison
run; a system with no memory endpoint gets one try, recorded `ungated` (D4).

**MCP-comparison runs (decision 9, round 2 fixes D1–D6):** each runner start is a run in
`runs/<system>[/<variant>]/<run_id>/` (`manifest.json` with status, stop reason, `GET /` facts,
`ml_mode`, arbiter rule and config hash; `results.jsonl`, the final files, `logs/`). A preflight
(`common/preflight.py`) checks the arbiter server once before the first attempt (`GET /` with
`ml_mode`, a known-bad and a known-good probe, one build per distinct problem header) and refuses
to start otherwise (exit 3). It asks the build host which heaps exist
(`GET /api/v1/heaps/available`; `ARBITER_LIGHT_HOST=1|0` overrides, set `1` for a server in the
Mac's container), reads that listing once, after the two contract probes and before any header
probe (HOL counts as there whatever the listing says, EVAL5-1), and on a light host leaves out each
problem whose heap is absent there (owner, 2026-11-23, Q4): recorded in the manifest
(`preflight.left_out`: problem, imports, heaps, reason; a resume in its own entry), the run goes on
with the rest, `analyze.py` counts it apart (`left out`), never in pass@1, and a run with no problem
left is refused (exit 3). Today's default problems: `imo_2019_p1` imports `Complex_Main`,
`numbertheory_x5neqy2p4` also `HOL-Computational_Algebra`, whose heap a light host may lack
(EVAL5-4). The final file is deleted when an attempt starts, and an attempt that crashes before the
agent's first round is `setup_failed` (out of pass@1, counted apart). The arbiter stops a run
(exit 2) only on a setup fault: no `retry`, a body that is not JSON, `retry: never`, a 422 on its
own input (any error `loc` but `body.theory`), `theory_name_refused`; the stopped attempt is kept
unscored (`pending.jsonl`) and `--resume <run_id>` scores it and runs only the missing attempts
(refused when the server's facts or the config changed, unless `--allow-changed`; the config hash
covers a prompt variant's text and the MCP launch config, hash only, D6), and runs again the
attempts recorded `setup_failed` (their rows go to `setup_failed.jsonl`; D3). `analyze.py` shows
one row per run and refuses an incomplete run unless `--include-incomplete`; rows with no manifest
are "legacy". T4's cold verdict reads `retry` as the arbiter does; a cold `larger_timeout` counts in
its own column (`cold_timed_out`), not as a rejection (D5). The arbiter scores a big-step answer by
its `retry` (solved: `theory_verified`; unsolved: `change_input`, `larger_timeout`; no verdict: any
other word, `unknown` included, or no answer) and records the server's `ml_mode` with every score.

### The benchmark scripts

From this repository's root, with an IPS server running (`docker compose up -d` in the IPS
checkout, or `python -m server.app.main` there):

```bash
mkdir -p evaluation/results
CORPUS="evaluation/HOL_corpus/Examples/processed"  # a small example corpus (not tracked, see below)
OUT="evaluation/results"

# small-step, session reuse, parallel workers
python -m evaluation.scripts.eval_smallstep_server_client_with_reuse \
  --corpus "$CORPUS" --server http://localhost:8000 --field HOL --num-workers 4 \
  --output "$OUT/smallstep_server_with_reuse.json"

# small-step, a fresh session per theory
python -m evaluation.scripts.eval_smallstep_server_client_1_worker_no_reuse \
  --corpus "$CORPUS" --server http://localhost:8000 --field HOL \
  --output "$OUT/smallstep_server_no_reuse.json"

# big-step, local isabelle build (baseline)
python -m evaluation.scripts.eval_bigstep_isabelle_build \
  --corpus "$CORPUS" --isabelle-bin "$(which isabelle)" --parent-session HOL --jobs 4 \
  --output "$OUT/bigstep_isabelle_build.json"

# big-step, the server
python -m evaluation.scripts.eval_bigstep_server_client_ver \
  --corpus "$CORPUS" --server http://localhost:8000 --timeout 1800 --field HOL \
  --output "$OUT/bigstep_server_client.json"
```

The small-step scripts stop on a server that is not strict (`ISABELLE_ALLOW_ML_COMMANDS=false`)
unless given `--allow-permissive`. For the HOL-Analysis corpus use `--field HOL-Analysis` and
normalise the imports with `evaluation/scripts/process.py`; `clean_example_dir.py` strips the
document keywords.

## Data that is not in the repository

These were never tracked (`.gitignore`). The published results are in
[Isabelle-Pool-Server-results](https://github.com/FullBackward/Isabelle-Pool-Server-results): the
memory-scaling cells, tables and plots (its `results/`, the layout of `evaluation/memory_scaling/results/`) and
the training-metrics runs on the server (its `training-metrics/`). The rest stays local, in this checkout on the
machine where the split was made, at the same paths: the corpora (`evaluation/HOL_corpus/`, `evaluation/benchmark/`),
`evaluation/qIsabelle/` (a copy of an external tool, for an archived benchmark), the MCP-comparison runs
(`evaluation/MCP-comparison/runs/`) and the local training-metrics smoke runs
(`evaluation/training_metrics/results/`). Copy what a run needs into the same path in another clone. The model
API key and the I/Q token of the MCP comparison are never stored in the repository: give the key through the
environment (`DEEPSEEK_API_KEY`) and the token through `IQ_AUTH_TOKEN` or a local
`evaluation/MCP-comparison/iq_token.txt` (ignored).
