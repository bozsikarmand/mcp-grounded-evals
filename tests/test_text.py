from __future__ import annotations

import pytest

from mcp_grounded_evals.text import Phrases, flatten_numbers, language_ok, numbers_in, word_numbers_in


@pytest.mark.parametrize(
    ("text", "lang", "expected"),
    [
        ("6,4 °C és 18 km/h", "hu", [6.4, 18.0]),
        ("25 058 jármű", "hu", [25058.0]),
        ("25,058 vehicles, 3.5 mm", "en", [25058.0, 3.5]),
        ("line M2 at 12:30, route 3060/a", "en", []),
        ("-0.6 degrees", "en", [-0.6]),
    ],
)
def test_numbers_in(text: str, lang: str, expected: list[float]) -> None:
    assert numbers_in(text, lang) == expected


def test_word_numbers() -> None:
    assert word_numbers_in("Two alerts and one delay", "en") == [2.0, 1.0]
    assert word_numbers_in("két riasztás", "hu") == [2.0]
    assert word_numbers_in("zwei", "de") == []


def test_flatten_numbers_ignores_bools_and_reads_strings() -> None:
    out: set[float] = set()
    flatten_numbers({"a": 1.04, "b": [True, "max 7,6 fok"], "c": {"d": 3}}, out)
    assert out == {1.0, 7.6, 3.0}


def test_phrases_defaults_and_extension() -> None:
    p = Phrases()
    assert p.says_no_data("there is no forecast data for it.", "en")
    assert p.says_no_data("erre nincs előrejelzési adat.", "hu")
    assert p.says_not_found("paris is not found.", "en")
    assert not p.says_not_found("keine daten", "de")
    p.extend({"no_data": {"de": ["keine daten"]}})
    assert p.says_no_data("keine daten", "de")


def test_language() -> None:
    assert language_ok("Holnap legfeljebb 6,2 °C lesz.", "hu")
    assert not language_ok("It will be 6.2 °C tomorrow.", "hu")
    assert not language_ok("Az idő hűvös.", "en")
    assert language_ok("Es ist kalt.", "de")
    assert language_ok("6,4\u202f°C.", "hu") and language_ok("6.4 °C.", "en")
    assert language_ok("Es ist kalt.", "de", {"de": r"\b(ist|und|der)\b"})
    assert not language_ok("It is cold.", "de", {"de": r"\b(ist|und|der)\b"})
