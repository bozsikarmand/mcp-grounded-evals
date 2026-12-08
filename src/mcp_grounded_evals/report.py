"""Turning result files into a Markdown comparison and rescoring saved transcripts."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

from .scoring import score_case
from .suite import Suite


def load_result(path: Path) -> dict[str, Any]:
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def markdown(results: list[dict[str, Any]]) -> str:
    """One row per run, then which checks failed how often."""
    lines = [
        "| Model | Passed | Errors | Median time per question | Failed cases |",
        "|---|---|---|---|---|",
    ]
    for r in results:
        failed = [c["id"] for c in r["cases"] if not c["pass"]]
        latency = r.get("median_latency_s")
        if latency is None:
            values = sorted(c["latency_s"] for c in r["cases"] if c.get("latency_s") is not None)
            latency = values[len(values) // 2] if values else None
        lines.append(
            f"| `{r['model']}` | {r['passed']}/{r['total']} | {r.get('errors', 0)} | "
            f"{f'{latency:.0f} s' if latency is not None else '–'} | {', '.join(failed) or '–'} |"
        )
    lines += [
        "",
        "| Model | " + " | ".join(_check_names(results)) + " |",
        "|---|" + "---|" * len(_check_names(results)),
    ]
    for r in results:
        fails: Counter[str] = Counter()
        for c in r["cases"]:
            fails.update(k for k, ok in c["checks"].items() if not ok)
        lines.append(f"| `{r['model']}` | " + " | ".join(str(fails[k]) for k in _check_names(results)) + " |")
    lines.append("")
    lines.append("The second table counts failed checks per model (a case can fail several).")
    return "\n".join(lines)


def _check_names(results: list[dict[str, Any]]) -> list[str]:
    order = ["tools", "args", "facts", "lookup", "refusal", "not_found", "grounded", "language"]
    seen = {k for r in results for c in r["cases"] for k in c["checks"]}
    return [k for k in order if k in seen] + sorted(seen - set(order))


def rescore(suite: Suite, result: dict[str, Any]) -> list[tuple[str, bool, bool, dict[str, bool]]]:
    """Score each saved transcript again: (id, stored pass, new pass, new checks)."""
    cases = {c["id"]: c for c in suite.cases()}
    out = []
    for row in result["cases"]:
        case = cases.get(row["id"])
        if case is None:
            continue
        new = score_case(suite, case, row["answer"], row["calls"])
        out.append((row["id"], bool(row["pass"]), bool(new["pass"]), new["checks"]))
    return out
