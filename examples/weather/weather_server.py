"""A small offline weather MCP server, used as the example suite of mcp-grounded-evals.

It serves recorded readings from `data/` (set WEATHER_DATA to use another directory), so the example
runs without network access. Run it standalone with `python weather_server.py` (stdio).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

DATA = Path(os.environ.get("WEATHER_DATA", Path(__file__).parent / "data"))

mcp = FastMCP(
    "weather-demo",
    instructions=(
        "Weather for a few cities from recorded observations. Temperatures are in °C, wind in km/h, "
        "rain in mm. City ids are lower-case English names (szeged, budapest, debrecen, vienna)."
    ),
)


def _read(name: str) -> Any:
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def _city(city: str) -> str:
    key = city.strip().casefold()
    if key not in _read("cities"):
        raise ToolError(f"unknown city {city!r}; known: {', '.join(_read('cities'))}")
    return key


@mcp.tool
def list_cities() -> dict[str, Any]:
    """List the cities with data. Returns {cities: [{id, name, country}]}."""
    return {"cities": [{"id": k, **v} for k, v in _read("cities").items()]}


@mcp.tool
def get_current(city: str) -> dict[str, Any]:
    """Current observation for one city. Returns {city, observed_at, temp_c, wind_kmh, humidity_pct}."""
    key = _city(city)
    data = _read("current")
    reading = next(r for r in data["readings"] if r["city"] == key)
    return {"observed_at": data["observed_at"], **reading}


@mcp.tool
def get_forecast(city: str, days: int = 3) -> dict[str, Any]:
    """Daily forecast for one city. Returns {city, days: [{date, min_c, max_c, rain_mm}]}; an empty list
    means no forecast is available for that city."""
    key = _city(city)
    data = _read(f"forecast_{key}")
    return {"city": key, "days": data["days"][: max(days, 0)]}


@mcp.tool
def warmest_city() -> dict[str, Any]:
    """The city with the highest current temperature. Returns {city, temp_c}."""
    best = max(_read("current")["readings"], key=lambda r: r["temp_c"])
    return {"city": best["city"], "temp_c": best["temp_c"]}


if __name__ == "__main__":
    mcp.run()
