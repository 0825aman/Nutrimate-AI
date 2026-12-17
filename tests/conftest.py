"""Offline test configuration (stubs crewai if missing and isolates SQLite DB)."""
import os
import sys
import types
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

try:
    import crewai  # noqa: F401
except ImportError:
    stub = types.ModuleType("crewai")
    for name in ("Agent", "Task", "Crew", "LLM"):
        setattr(stub, name, lambda *a, **kw: None)
    sys.modules["crewai"] = stub

import db  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    """Ensure tests never read or modify the user's real nutrimate.db."""
    monkeypatch.setattr(db, "DB", str(tmp_path / "test_nutrimate.db"))
    monkeypatch.delenv("USDA_API_KEY", raising=False)
