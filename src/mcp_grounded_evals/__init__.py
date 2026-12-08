"""Grounded, deterministic evals for MCP servers driven by any OpenAI-compatible model."""

from .reference import Reference
from .scoring import score_case
from .scripted import ScriptedModel
from .suite import Suite, load_suite

__version__ = "0.1.0"
__all__ = ["Reference", "ScriptedModel", "Suite", "__version__", "load_suite", "score_case"]
