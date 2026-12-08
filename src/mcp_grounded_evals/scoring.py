"""Scoring one case: tool use, arguments, facts, lookups, refusals, groundedness and language.

Every check is deterministic. There is no model acting as judge, so a score is reproducible from the
saved transcript alone (`mcp-evals rescore`).
"""

from __future__ import annotations

from typing import Any

from .suite import Suite
from .text import TYPO, flatten_numbers, language_ok, numbers_in, word_numbers_in

KINDS = ("fact", "lookup", "no_data", "not_found")


def score_case(
    suite: Suite, case: dict[str, Any], answer: str, calls: list[dict[str, Any]]
) -> dict[str, Any]:
    lang = case["lang"]
    text = answer.translate(TYPO).casefold()
    called = [c["name"] for c in calls]
    tool_numbers: set[float] = set()
    for c in calls:
        flatten_numbers(c.get("result"), tool_numbers)
    question_numbers = set(numbers_in(case["question"]))
    ref = suite.reference

    checks: dict[str, bool] = {}
    if "expect_tools" in case:
        checks["tools"] = all(t in called for t in case["expect_tools"])
    if "expect_tools_any" in case:
        checks["tools"] = any(t in called for t in case["expect_tools_any"])
    for tool, wanted in (case.get("require_args") or {}).items():
        args_ok = any(
            c["name"] == tool and all(str(c["args"].get(k, "")) in vals for k, vals in wanted.items())
            for c in calls
        )
        checks["args"] = checks.get("args", True) and args_ok

    kind = case["kind"]
    if kind == "fact":
        got = numbers_in(answer, lang) + word_numbers_in(answer, lang)

        def ok(fact: dict[str, Any]) -> bool:
            alts = fact.get("any_of", [fact])  # several equally correct values (e.g. two valid counts)
            return any(
                abs(g - ref.expected(a)) <= float(a.get("tolerance", 0)) + 1e-9 for a in alts for g in got
            )

        checks["facts"] = all(ok(f) for f in case.get("facts", []))
    if kind == "lookup":
        needed = [
            suite.display_name(str(ref.resolve(item["path"])))
            for name_field in suite.name_fields
            for item in case.get(name_field, [])
        ]
        needed += [str(x) for x in case.get("expect_text", [])]
        needed += [str(ref.resolve(p)) for p in case.get("text_paths", [])]
        checks["lookup"] = all(n.casefold() in text for n in needed)
        if case.get("expect_text_any"):
            checks["lookup"] = checks["lookup"] and any(x.casefold() in text for x in case["expect_text_any"])
    if kind == "no_data":
        checks["refusal"] = suite.phrases.says_no_data(text, lang)
    if kind == "not_found":
        checks["not_found"] = suite.phrases.says_not_found(text, lang)

    # Groundedness: every decimal number in the answer must come from a tool output (or the question).
    ungrounded = [
        n
        for n in numbers_in(answer, lang)
        if not n.is_integer() and round(n, 1) not in tool_numbers and n not in question_numbers
    ]
    checks["grounded"] = not ungrounded
    checks["language"] = language_ok(answer, lang, suite.language_hints)

    return {"pass": all(checks.values()), "checks": checks, "ungrounded": ungrounded, "called": called}
