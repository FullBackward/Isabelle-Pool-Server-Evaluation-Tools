"""Memory-scaling experiments: IPS vs PIDE MCP with many sessions (plan
2026-10-20). One external /proc sampler for both tools, deterministic
workloads, no LLM. Imports `client` and `mcp` only — never server code.

The repository root is put on ``sys.path`` here, for ``evaluation.ips_checkout``
(the IPS checkout the IPS server is started in)."""

import sys
from pathlib import Path

_REPOSITORY = Path(__file__).resolve().parents[3]
if str(_REPOSITORY) not in sys.path:
    sys.path.insert(0, str(_REPOSITORY))
