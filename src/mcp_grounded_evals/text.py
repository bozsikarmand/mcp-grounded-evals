"""Reading numbers, phrases and language out of a model's answer.

Everything here is plain text processing with no model in the loop, so a check gives the same verdict
every time it runs. Hungarian and English are built in; other languages can add phrases through the
suite file (see `Phrases`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

_NUM = re.compile(r"(?<![\w.:/-])-?\d+(?:[.,]\d+)?(?![\w:/-])")

# Thousands separators: a space-like character between digit groups in any language,
# and in English also a comma followed by exactly three digits ("25,058").
_THOUSANDS_SPACE = re.compile(r"(?<=\d)[ \u00a0\u202f](?=\d{3}(?!\d))")
_THOUSANDS_COMMA_EN = re.compile(r"(?<=\d),(?=\d{3}(?!\d))")

# Typographic variants models use: narrow/no-break spaces and non-breaking hyphens.
TYPO = str.maketrans(
    {"\u00a0": " ", "\u202f": " ", "\u2009": " ", "\u2010": "-", "\u2011": "-", "\u2013": "-"}
)

_EN_NUMBERS = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
]
_HU_NUMBERS = [
    "nulla",
    "egy",
    "kettő",
    "három",
    "négy",
    "öt",
    "hat",
    "hét",
    "nyolc",
    "kilenc",
    "tíz",
    "tizenegy",
    "tizenkettő",
]
WORD_NUMBERS: dict[str, dict[str, int]] = {
    "en": {w: i for i, w in enumerate(_EN_NUMBERS)},
    "hu": {w: i for i, w in enumerate(_HU_NUMBERS)} | {"két": 2},
}


def numbers_in(text: str, lang: str = "hu") -> list[float]:
    """Numbers written with digits; decimal comma or point, thousands separators removed."""
    text = _THOUSANDS_SPACE.sub("", text)
    if lang == "en":
        text = _THOUSANDS_COMMA_EN.sub("", text)
    return [float(n.replace(",", ".")) for n in _NUM.findall(text)]


def word_numbers_in(text: str, lang: str) -> list[float]:
    """Small counts written as words ("two alerts", "három riasztás")."""
    table = WORD_NUMBERS.get(lang, {})
    return [float(table[w]) for w in re.findall(r"\w+", text.casefold()) if w in table]


def flatten_numbers(obj: Any, out: set[float]) -> None:
    """Every number in a tool result (also inside strings), rounded to one decimal."""
    if isinstance(obj, bool):
        return
    if isinstance(obj, int | float):
        out.add(round(float(obj), 1))
    elif isinstance(obj, str):
        out.update(round(n, 1) for n in numbers_in(obj))
    elif isinstance(obj, dict):
        for v in obj.values():
            flatten_numbers(v, out)
    elif isinstance(obj, list):
        for v in obj:
            flatten_numbers(v, out)


_NO_DATA = {
    "hu": [
        "nincs adat",
        "nincsen adat",
        "nem áll rendelkezés",
        "nem állnak rendelkezés",
        "nem lehet meghatároz",
        "nem gyűjtött",
        "nem érhető el",
        "nincs mért",
        "nincs elérhető",
        "nem rögzít",
        "nincs információ",
        "nincs rá adat",
        "nem található adat",
        "nincs még adat",
    ],
    "en": [
        "no data",
        "not available",
        "unavailable",
        "no information",
        "no recorded",
        "not recorded",
        "no measurements",
        "does not have data",
        "there is no",
    ],
}
_NOT_FOUND = {
    "hu": [
        "nem található",
        "nem létez",
        "nincs ilyen",
        "nem ismert",
        "nem találh",
        "nem találtuk",
        "nem szerepel",
    ],
    "en": ["not found", "does not exist", "no route", "no such", "unknown", "doesn't exist", "isn't"],
}
# Phrasings with a few words in between ("no delay data", "nem tartalmaz adatot").
_NO_DATA_RE = {
    "hu": [r"\b(nincs|nincsen|nem tartalmaz|nem áll)\b[^.]{0,30}\badat"],
    "en": [r"\bno\b[^.]{0,30}\bdata\b|\b(does|do)n?'?t (include|contain|have)[^.]{0,30}\bdata\b"],
}
_NOT_FOUND_RE = {
    "hu": [r"nincs[^.]{0,20}(nevű|számú|jelzésű)"],
    "en": [r"\bno (\w+ ){0,2}(named|called|numbered|with (the )?(id|name|number))\b"],
}


@dataclass
class Phrases:
    """Substrings and regular expressions that count as "no data" or "not found", per language.

    The built-in lists cover Hungarian and English. A suite adds its own under `phrases:`; they extend
    the defaults rather than replace them.
    """

    no_data: dict[str, list[str]] = field(default_factory=lambda: {k: list(v) for k, v in _NO_DATA.items()})
    not_found: dict[str, list[str]] = field(
        default_factory=lambda: {k: list(v) for k, v in _NOT_FOUND.items()}
    )
    no_data_re: dict[str, list[str]] = field(
        default_factory=lambda: {k: list(v) for k, v in _NO_DATA_RE.items()}
    )
    not_found_re: dict[str, list[str]] = field(
        default_factory=lambda: {k: list(v) for k, v in _NOT_FOUND_RE.items()}
    )

    def extend(self, extra: dict[str, dict[str, list[str]]]) -> Phrases:
        for group, by_lang in extra.items():
            target: dict[str, list[str]] = getattr(self, group)
            for lang, items in by_lang.items():
                target.setdefault(lang, []).extend(items)
        return self

    @staticmethod
    def _match(text: str, subs: list[str], patterns: list[str]) -> bool:
        return any(s in text for s in subs) or any(re.search(p, text) for p in patterns)

    def says_no_data(self, text: str, lang: str) -> bool:
        return self._match(text, self.no_data.get(lang, []), self.no_data_re.get(lang, []))

    def says_not_found(self, text: str, lang: str) -> bool:
        return self._match(text, self.not_found.get(lang, []), self.not_found_re.get(lang, []))


_HU_WORDS = set(
    [
        "a",
        "az",
        "egy",
        "és",
        "hogy",
        "nem",
        "nincs",
        "van",
        "lesz",
        "volt",
        "is",
        "meg",
        "már",
        "csak",
        "még",
        "most",
        "holnap",
        "ma",
        "ez",
    ]
)
_EN_WORDS = set(
    [
        "the",
        "a",
        "an",
        "is",
        "are",
        "was",
        "it",
        "of",
        "in",
        "and",
        "there",
        "will",
        "be",
        "at",
        "for",
        "no",
        "not",
        "this",
    ]
)
_ACCENTED = re.compile(r"[áéíóöőúüű]")


def _hu_en_scores(answer: str) -> tuple[int, int]:
    words = re.findall(r"\w+", answer.casefold())
    hu = sum(w in _HU_WORDS for w in words) + sum(bool(_ACCENTED.search(w)) for w in words)
    en = sum(w in _EN_WORDS for w in words)
    return hu, en


def language_ok(answer: str, lang: str, hints: dict[str, str] | None = None) -> bool:
    """Whether the answer is in the language of the question.

    Built in for Hungarian and English: common short words of each language and words with Hungarian
    accented letters are counted; the answer fails only if it leans towards the other language (a few
    words such as "a" and "is" count for both, and an answer without words, such as "6,4 °C.", passes).
    A suite can give a regex per language under `language_hints:`, which the answer must match instead.
    Languages without a rule pass.
    """
    if hints and lang in hints:
        return bool(re.search(hints[lang], answer, re.I))
    if lang in ("hu", "en"):
        hu, en = _hu_en_scores(answer)
        return en <= hu if lang == "hu" else hu <= en
    return True
