from __future__ import annotations

import json
from pathlib import Path

import pytest

from mcp_grounded_evals.reference import Reference


@pytest.fixture
def ref(tmp_path: Path) -> Reference:
    (tmp_path / "overview.json").write_text(
        json.dumps({"kpis": {"median_s": 150}, "top": [{"route": "7"}, {"route": "4-6"}], "ok": 9, "n": 12})
    )
    (tmp_path / "line_3060.json").write_text(json.dumps({"daily": [{"p90": 4.2}, {"p90": 5.5}]}))
    (tmp_path / "map.json").write_text(json.dumps([{"route": "7"}, {"route": "7"}, {"route": None}]))
    return Reference(tmp_path, computes={"double": lambda raw, fact: 2 * float(raw)})


def test_resolve(ref: Reference) -> None:
    assert ref.resolve("overview.kpis.median_s") == 150
    assert ref.resolve("overview.top|1.route") == "4-6"
    assert ref.resolve("line/3060.daily|-1.p90") == 5.5
    assert ref.resolve("map|0.route") == "7"


def test_expected_with_where_compute_transform(ref: Reference) -> None:
    assert ref.expected({"path": "overview.kpis.median_s", "transform": "minutes"}) == 2.5
    assert ref.expected({"path": "overview.top", "where": {"route": "7"}, "field": "route"}) == 7.0
    assert ref.expected({"path": "map", "compute": "count_where", "match": {"route": "7"}}) == 2.0
    assert ref.expected({"path": "map", "compute": "count_truthy", "key": "route"}) == 2.0
    assert ref.expected({"path": "map", "compute": "length"}) == 3.0
    assert ref.expected({"path": "overview", "compute": "ratio_pct", "num": "ok", "den": "n"}) == 75.0
    assert ref.expected({"path": "overview.kpis.median_s", "compute": "double"}) == 300.0


def test_unknown_compute(ref: Reference) -> None:
    with pytest.raises(KeyError, match="unknown compute"):
        ref.expected({"path": "map", "compute": "nope"})
