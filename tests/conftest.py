import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import pytest

from shared.barrier_store import barrier_store


@pytest.fixture(autouse=True)
def clean_barrier_store():
    barrier_store._entries.clear()
    yield
    barrier_store._entries.clear()
