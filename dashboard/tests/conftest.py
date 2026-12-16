"""Shared pytest setup for the dashboard tests.

Keeps pytest temporary directories out of /tmp : /tmp is wiped at reboot on
the maintainer machines and must not hold test fixtures. When the run does
not choose ``--basetemp`` itself, the base becomes
``<repo>/.swarm-fixtures/pytest-dashboard`` (gitignored, mode 0700), or the
path in ``JUICELAB_PYTEST_BASETEMP`` when set.

Effects : pytest empties that directory at the start of each run, so two
concurrent runs must not share it (give each its own ``--basetemp`` or
``JUICELAB_PYTEST_BASETEMP``). Code that calls ``tempfile`` directly is not
covered : set ``TMPDIR`` for that.
"""
from __future__ import annotations

import os
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BASETEMP = REPO_ROOT / ".swarm-fixtures" / "pytest-dashboard"


@pytest.hookimpl(tryfirst=True)
def pytest_configure(config: pytest.Config) -> None:
    """Default ``--basetemp`` to a private directory inside the repository.

    An explicit ``--basetemp`` wins. The parent directory is created with
    mode 0700 ; creation errors propagate (no silent fallback to /tmp).
    """
    if config.option.basetemp:
        return
    base = Path(os.environ.get("JUICELAB_PYTEST_BASETEMP") or DEFAULT_BASETEMP)
    base.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    config.option.basetemp = str(base)
