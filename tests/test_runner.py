from __future__ import annotations

import asyncio
import json
import sys

from mcp_grounded_evals import ScriptedModel, Suite
from mcp_grounded_evals.runner import run_suite, write_result

from .conftest import EXAMPLE


def run(suite: Suite, model: ScriptedModel, **kw: object) -> dict[str, object]:
    return asyncio.run(run_suite(suite, "scripted:test", model, "scripted", log=lambda _: None, **kw))  # type: ignore[arg-type]


def test_example_passes_with_scripted_model(suite: Suite) -> None:
    result = run(suite, ScriptedModel.from_file(EXAMPLE / "scripted_model.py"))
    assert result["passed"] == result["total"] == 12
    assert write_result(suite, result).exists()


def test_bad_answers_are_caught(suite: Suite) -> None:
    script = {
        "What is the temperature in Szeged right now?": [{"answer": "About 6 degrees."}],  # no tool call
        "What is the forecast for Debrecen?": [
            {"tool": "get_forecast", "args": {"city": "debrecen"}},
            {"answer": "Mild, around 7.5 °C."},  # invents a number instead of saying no data
        ],
    }
    ids = ["current-temp-szeged-en", "no-forecast-debrecen-en"]
    result = run(suite, ScriptedModel(script), ids=ids)
    rows = {r["id"]: r for r in result["cases"]}  # type: ignore[union-attr]
    assert rows["current-temp-szeged-en"]["checks"]["tools"] is False
    assert rows["no-forecast-debrecen-en"]["checks"]["refusal"] is False
    assert rows["no-forecast-debrecen-en"]["ungrounded"] == [7.5]


def test_second_run_comes_from_cache(suite: Suite) -> None:
    model = ScriptedModel.from_file(EXAMPLE / "scripted_model.py")
    run(suite, model, ids=["wind-vienna-en"])
    model.chat.completions.create = None  # a second model call would fail
    result = run(suite, model, ids=["wind-vienna-en"])
    assert result["passed"] == 1 and result["cases"][0]["cached"]  # type: ignore[index]


def test_stdio_server(suite: Suite) -> None:
    suite.server = {"command": [sys.executable, "weather_server.py"]}
    result = run(suite, ScriptedModel.from_file(EXAMPLE / "scripted_model.py"), ids=["wind-vienna-en"])
    assert result["passed"] == 1, json.dumps(result["cases"], default=str)[:500]
