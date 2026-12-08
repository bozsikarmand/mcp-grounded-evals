"""Reference data: the recorded responses that expected values point into.

A golden case never hard-codes an expected number. It names a path into a JSON file of the reference
directory, so re-recording the data keeps every expectation correct:

    overview.kpis.median            -> overview.json, ["kpis"]["median"]
    overview.top|0.route            -> overview.json, ["top"][0]["route"]
    line_3060.daily|-1.p90          -> line_3060.json, ["daily"][-1]["p90"]

A file name may contain "/" (`line/3060`), which maps to `line_3060.json`.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from functools import cache
from pathlib import Path
from typing import Any

Compute = Callable[[Any, dict[str, Any]], float]
Transform = Callable[[float], float]


def _length(raw: Any, fact: dict[str, Any]) -> float:
    return float(len(raw))


def _count_where(raw: Any, fact: dict[str, Any]) -> float:
    """Items of a list whose fields equal all `match` pairs (`{route: "3060"}`)."""
    match = fact.get("match", {})
    return float(sum(1 for x in raw if all(x.get(k) == v for k, v in match.items())))


def _count_truthy(raw: Any, fact: dict[str, Any]) -> float:
    """Items of a list where the field named by `key` is set."""
    return float(sum(1 for x in raw if x.get(fact["key"])))


def _sum(raw: Any, fact: dict[str, Any]) -> float:
    return float(sum(x[fact["key"]] if "key" in fact else x for x in raw))


def _ratio_pct(raw: Any, fact: dict[str, Any]) -> float:
    """100 * raw[num] / raw[den], one decimal."""
    return round(100 * float(raw[fact["num"]]) / float(raw[fact["den"]]), 1)


BUILTIN_COMPUTES: dict[str, Compute] = {
    "length": _length,
    "count_where": _count_where,
    "count_truthy": _count_truthy,
    "sum": _sum,
    "ratio_pct": _ratio_pct,
}
BUILTIN_TRANSFORMS: dict[str, Transform] = {
    "minutes": lambda v: round(v / 60, 1),
    "hours": lambda v: round(v / 3600, 1),
    "round1": lambda v: round(v, 1),
    "round0": lambda v: float(round(v)),
    "percent": lambda v: round(100 * v, 1),
}


class Reference:
    """A directory of JSON files plus the computes and transforms used to derive expected values."""

    def __init__(
        self,
        directory: Path,
        computes: dict[str, Compute] | None = None,
        transforms: dict[str, Transform] | None = None,
    ) -> None:
        self.directory = directory
        self.computes = BUILTIN_COMPUTES | (computes or {})
        self.transforms = BUILTIN_TRANSFORMS | (transforms or {})
        self._load = cache(self._read)

    def _read(self, name: str) -> Any:
        return json.loads((self.directory / (name.replace("/", "_") + ".json")).read_text(encoding="utf-8"))

    def load(self, name: str) -> Any:
        return self._load(name)

    def resolve(self, path: str) -> Any:
        head, *rest = path.split(".")
        name, _, idx = head.partition("|")
        value: Any = self.load(name)
        if idx:
            value = value[int(idx)]
        for part in rest:
            key, _, idx = part.partition("|")
            value = value[key]
            if idx:
                value = value[int(idx)]
        return value

    def expected(self, fact: dict[str, Any]) -> float:
        """The expected number of one fact: resolve the path, then `where`, `compute`, `transform`."""
        raw = self.resolve(fact["path"])
        if "where" in fact:  # first list item matching all pairs, then one field of it
            raw = next(x for x in raw if all(x.get(k) == v for k, v in fact["where"].items()))[fact["field"]]
        if "compute" in fact:
            name = fact["compute"]
            if name not in self.computes:
                raise KeyError(f"unknown compute {name!r}; known: {', '.join(sorted(self.computes))}")
            value = self.computes[name](raw, fact)
        else:
            value = float(raw)
        if "transform" in fact:
            value = self.transforms[fact["transform"]](value)
        return value
