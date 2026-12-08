"""Plugin of the weather example: how a looked-up city id appears in an answer."""

from __future__ import annotations

from typing import Any


def display_name(value: str, reference: Any) -> str:
    """`szeged` is written as `Szeged`."""
    return str(reference.load("cities").get(value, {}).get("name", value))
