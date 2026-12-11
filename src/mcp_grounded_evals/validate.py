"""Checking a golden set before any model sees it.

A case is only fair if a perfect model could pass it. So every path must resolve. For a fact case,
the expected number must also appear in the output of a tool the case expects; if it does not, no
answer could be both correct and grounded.
"""

from __future__ import annotations

from typing import Any

from .i18n import t
from .scoring import KINDS
from .suite import Suite, server_target
from .text import flatten_numbers


def check_schema(suite: Suite, cases: list[dict[str, Any]]) -> list[str]:
    problems: list[str] = []
    ids = [c.get("id") for c in cases]
    for dup in sorted({i for i in ids if ids.count(i) > 1}, key=str):
        problems.append(t("problem.duplicate_id", id=dup))
    for c in cases:
        cid = c.get("id", "?")
        for key in ("id", "lang", "kind", "question"):
            if key not in c:
                problems.append(t("problem.missing", id=cid, key=key))
        if c.get("kind") not in KINDS:
            problems.append(t("problem.kind", id=cid, kinds=", ".join(KINDS)))
        if c.get("kind") == "fact" and not c.get("facts"):
            problems.append(t("problem.no_facts", id=cid))
        if c.get("kind") == "lookup" and not any(
            c.get(k) for k in [*suite.name_fields, "expect_text", "text_paths", "expect_text_any"]
        ):
            problems.append(t("problem.nothing_to_look_for", id=cid))
    return problems


async def validate(suite: Suite) -> tuple[list[str], list[str]]:
    """(problems, lines to show): resolve every expectation and check that a tool can produce it."""
    from fastmcp import Client

    cases = suite.cases()
    problems = check_schema(suite, cases)
    shown: list[str] = []
    ref = suite.reference
    with suite.setup():
        async with Client(server_target(suite)) as client:
            for c in cases:
                cid = c.get("id", "?")
                try:
                    if c.get("kind") == "fact":
                        for f in c.get("facts", []):
                            alts = f.get("any_of", [f])
                            values = [ref.expected(a) for a in alts]
                            tools = c.get("expect_tools") or c.get("expect_tools_any") or []
                            found = False
                            for tool in tools:
                                res = await client.call_tool(tool, suite.evidence_args(c, tool))
                                payload = (
                                    res.structured_content if res.structured_content is not None else res.data
                                )
                                numbers: set[float] = set()
                                flatten_numbers(payload, numbers)
                                found = found or any(round(v, 1) in numbers for v in values)
                            shown.append(f"{cid}: {'/'.join(f'{v:g}' for v in values)}")
                            # a derived value (a count, a ratio) need not appear in any output
                            derived = all("compute" in a for a in alts)
                            if tools and not found and not derived:
                                problems.append(
                                    t("problem.not_in_output", id=cid, values=values, tools=tools)
                                )
                    elif c.get("kind") == "lookup":
                        names = [
                            suite.display_name(str(ref.resolve(item["path"])))
                            for k in suite.name_fields
                            for item in c.get(k, [])
                        ]
                        names += [str(ref.resolve(p)) for p in c.get("text_paths", [])]
                        shown.append(
                            f"{cid}: {', '.join(names + [str(x) for x in c.get('expect_text', [])])}"
                        )
                except Exception as e:
                    problems.append(f"{cid}: {type(e).__name__}: {e}")
    return problems, shown
