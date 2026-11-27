"""The IPS checkout the evaluation uses (the one setting, ``IPS_CHECKOUT``).

The evaluation imports only IPS's client (installed from that checkout, README.md); it starts
IPS's server and its MCP servers as processes in the checkout and reads a few of its files (the
training-metrics smoke theory, its git commit for the run records). ``IPS_CHECKOUT`` names the
checkout; unset, it is the ``Isabelle-Pool-Server`` folder beside this repository.

:func:`ips_checkout` puts the value in the environment, so that ``$IPS_CHECKOUT`` in a config
(the MCP-comparison launch, the training-metrics smoke files) and every child process name the
same checkout.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Optional

ENV = "IPS_CHECKOUT"
REPOSITORY = Path(__file__).resolve().parents[1]  # this repository
DEFAULT = REPOSITORY.parent / "Isabelle-Pool-Server"


def ips_checkout() -> Path:
    """The IPS checkout: ``$IPS_CHECKOUT``, else :data:`DEFAULT`; set in ``os.environ``."""
    path = Path(os.environ.get(ENV) or DEFAULT).expanduser().resolve()
    os.environ[ENV] = str(path)
    return path


def git_head(repo: Path, short: bool = False) -> Optional[str]:
    """HEAD of the git repository at ``repo`` (None without git or outside a repository)."""
    args = ["git", "-C", str(repo), "rev-parse", *(["--short"] if short else []), "HEAD"]
    try:
        res = subprocess.run(args, capture_output=True, text=True, timeout=30, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    return (res.stdout.strip() or None) if res.returncode == 0 else None
