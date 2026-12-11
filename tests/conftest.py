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


@pytest.fixture(autouse=True)
def english_locale(monkeypatch: pytest.MonkeyPatch) -> None:
    """Tests expect English unless they ask for Hungarian, whatever the developer's locale."""
    from mcp_grounded_evals import i18n

    for var in ("LC_ALL", "LC_MESSAGES"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("LANG", "C.UTF-8")
    i18n.set_lang("en")
