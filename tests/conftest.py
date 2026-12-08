from __future__ import annotations

from pathlib import Path

import pytest

from mcp_grounded_evals import Suite, load_suite

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "weather"


@pytest.fixture
def suite(tmp_path: Path) -> Suite:
    s = load_suite(EXAMPLE / "suite.yaml")
    s.cache_dir = tmp_path / "cache"  # never touch the example's own cache
    s.results_dir = tmp_path / "results"
    return s
