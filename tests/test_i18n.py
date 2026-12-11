from __future__ import annotations

from pathlib import Path

import pytest

from mcp_grounded_evals import i18n
from mcp_grounded_evals.cli import main
from mcp_grounded_evals.validate import check_schema

from .conftest import EXAMPLE

SUITE = str(EXAMPLE / "suite.yaml")
SCRIPT = f"scripted:{EXAMPLE / 'scripted_model.py'}"


def test_default_lang_from_locale() -> None:
    assert i18n.default_lang({"LANG": "hu_HU.UTF-8"}) == "hu"
    assert i18n.default_lang({"LANG": "en_GB.UTF-8"}) == "en"
    assert i18n.default_lang({"LC_ALL": "hu_HU.UTF-8", "LANG": "en_US.UTF-8"}) == "hu"
    assert i18n.default_lang({"LC_ALL": "C", "LANG": "hu_HU.UTF-8"}) == "en"
    assert i18n.default_lang({}) == "en"


def test_lang_from_argv() -> None:
    env = {"LANG": "hu_HU.UTF-8"}
    assert i18n.lang_from_argv(["report", "r.json", "--lang", "en"], env) == "en"
    assert i18n.lang_from_argv(["--lang=hu", "validate", "s.yaml"], {}) == "hu"
    assert i18n.lang_from_argv(["validate", "s.yaml"], env) == "hu"


def test_catalogues_have_the_same_keys() -> None:
    assert i18n.MESSAGES["en"].keys() == i18n.MESSAGES["hu"].keys()


def test_help_in_hungarian(capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LANG", "hu_HU.UTF-8")
    with pytest.raises(SystemExit) as e:
        main(["run", "--help"])
    assert e.value.code == 0
    out = capsys.readouterr().out
    assert out.startswith("használat: mcp-evals run") and "kapcsolók:" in out
    assert "nem ír eredményfájlt" in out


def test_validate_in_hungarian(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["validate", SUITE, "--lang", "hu"]) == 0
    assert "12 eset, 0 probléma" in capsys.readouterr().out


def test_schema_problems_in_hungarian(suite) -> None:  # type: ignore[no-untyped-def]
    i18n.set_lang("hu")
    problems = check_schema(suite, [{"id": "a", "lang": "hu", "kind": "fact", "question": "?"}] * 2)
    assert problems == ["ismétlődő azonosító: a", "a: fact eset facts nélkül", "a: fact eset facts nélkül"]


def test_run_rescore_report_in_hungarian(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    import mcp_grounded_evals.cli as cli

    real = cli.load_suite

    def isolated(path: str):  # type: ignore[no-untyped-def]
        s = real(path)
        s.cache_dir, s.results_dir = tmp_path / "cache", tmp_path / "results"
        return s

    monkeypatch.setattr(cli, "load_suite", isolated)
    assert main(["--lang", "hu", "run", SUITE, "--model", SCRIPT]) == 0
    result = next((tmp_path / "results").glob("*.json"))
    assert main(["rescore", SUITE, str(result), "--lang", "hu"]) == 0
    assert main(["report", str(result), "--lang", "hu"]) == 0
    out = capsys.readouterr().out
    assert "12/12 sikeres, 0 hiba" in out and "most 12/12 sikeres, 0 változott" in out
    assert "| Modell | Sikeres | Hiba |" in out and "A második táblázat" in out
    # the result file is the same whatever the language
    assert '"passed": 12' in result.read_text(encoding="utf-8")
