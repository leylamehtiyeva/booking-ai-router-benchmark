"""Test configuration (NEW). Makes the repository importable and blocks Python-level network access
for the whole test session. Importing offline_repro.core itself has no side effects; the guard is
installed here explicitly (it is an in-process safeguard, not an operating-system sandbox)."""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from offline_repro import core  # noqa: E402

core.enable_offline_guard()
