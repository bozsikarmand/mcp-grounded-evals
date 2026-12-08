from __future__ import annotations

from pathlib import Path

import pytest

from mcp_grounded_evals.cli import main

from .conftest import EXAMPLE

SUITE = str(EXAMPLE / "suite.yaml")
SCRIPT = f"scripted:{EXAMPLE / 'scripted_model.py'}"


def test_validate(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["validate", SUITE]) == 0
    assert "12 cases, 0 problems" in capsys.readouterr().out


def test_run_rescore_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    import mcp_grounded_evals.cli as cli

    real = cli.load_suite

    def isolated(path: str):  # type: ignore[no-untyped-def]
        s = real(path)
        s.cache_dir, s.results_dir = tmp_path / "cache", tmp_path / "results"
        return s

    monkeypatch.setattr(cli, "load_suite", isolated)
    assert main(["run", SUITE, "--model", SCRIPT, "--strict"]) == 0
    result = next((tmp_path / "results").glob("*.json"))
    assert main(["rescore", SUITE, str(result), "--strict"]) == 0
    assert main(["report", str(result)]) == 0
    out = capsys.readouterr().out
    assert "12/12 passed" in out and "0 changed" in out and "| Model | Passed |" in out
