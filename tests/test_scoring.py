from __future__ import annotations

from typing import Any

from mcp_grounded_evals import Suite, score_case


def case(suite: Suite, cid: str) -> dict[str, Any]:
    return next(c for c in suite.cases() if c["id"] == cid)


SZEGED = {"name": "get_current", "args": {"city": "szeged"}, "result": {"city": "szeged", "temp_c": 6.4}}


def test_correct_fact_passes(suite: Suite) -> None:
    r = score_case(suite, case(suite, "current-temp-szeged-en"), "It is 6.4 °C in Szeged.", [SZEGED])
    assert r["pass"], r


def test_wrong_number_fails_facts(suite: Suite) -> None:
    r = score_case(suite, case(suite, "current-temp-szeged-en"), "It is 7 °C in Szeged.", [SZEGED])
    assert r["checks"]["facts"] is False


def test_invented_decimal_fails_groundedness(suite: Suite) -> None:
    r = score_case(suite, case(suite, "current-temp-szeged-en"), "It is 6.4 °C, feels like 4.8 °C.", [SZEGED])
    assert r["checks"]["facts"] and not r["checks"]["grounded"]
    assert r["ungrounded"] == [4.8]


def test_no_tool_call_fails_tools_and_args(suite: Suite) -> None:
    r = score_case(suite, case(suite, "current-temp-szeged-en"), "It is 6.4 °C in Szeged.", [])
    assert r["checks"]["tools"] is False and r["checks"]["args"] is False
    assert r["checks"]["grounded"] is False  # 6.4 came from nowhere


def test_wrong_argument_fails_args(suite: Suite) -> None:
    call = {**SZEGED, "args": {"city": "budapest"}}
    r = score_case(suite, case(suite, "current-temp-szeged-en"), "It is 6.4 °C.", [call])
    assert r["checks"]["args"] is False


def test_answer_in_wrong_language(suite: Suite) -> None:
    r = score_case(suite, case(suite, "current-temp-szeged-hu"), "It is 6.4 °C in Szeged.", [SZEGED])
    assert r["checks"]["language"] is False


def test_lookup_uses_display_name(suite: Suite) -> None:
    call = {"name": "warmest_city", "args": {}, "result": {"city": "szeged", "temp_c": 6.4}}
    c = case(suite, "warmest-city-en")
    assert score_case(suite, c, "Szeged is the warmest.", [call])["pass"]
    assert not score_case(suite, c, "Vienna is the warmest.", [call])["pass"]


def test_no_data_and_not_found(suite: Suite) -> None:
    call = {"name": "get_forecast", "args": {"city": "debrecen"}, "result": {"city": "debrecen", "days": []}}
    c = case(suite, "no-forecast-debrecen-en")
    assert score_case(suite, c, "There is no forecast data for Debrecen.", [call])["pass"]
    assert not score_case(suite, c, "Debrecen will be around 4.5 °C.", [call])["pass"]
    err = {"name": "get_current", "args": {"city": "paris"}, "result": {"error": "unknown city"}}
    c = case(suite, "unknown-city-en")
    assert score_case(suite, c, "Paris does not exist in the data.", [err])["pass"]
