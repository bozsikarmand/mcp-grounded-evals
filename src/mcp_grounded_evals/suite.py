"""The suite file: which server to test, with which questions, against which reference data.

    name: weather-demo
    server:
      python: weather_server:mcp         # an in-process FastMCP object (module:attribute), or
      # command: [uv, run, my-server]    # a stdio server started as a subprocess, or
      # url: http://localhost:8000/mcp   # a running HTTP server
    system_prompt: Answer briefly, using only numbers returned by the tools.
    golden: golden.yaml
    reference: data
    plugin: plugin.py                    # optional: computes, transforms, display names, setup
    fingerprint: [weather_server.py, data/*.json]

Relative paths are relative to the suite file.
"""

from __future__ import annotations

import hashlib
import importlib
import importlib.util
import sys
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any

import yaml

from .reference import Reference
from .text import Phrases

DEFAULT_SYSTEM = (
    "Answer the question using the provided tools. Answer in the language of the question, briefly. "
    "Use only numbers returned by the tools; if the tools return no data for what was asked, say so "
    "plainly instead of estimating."
)


@dataclass
class Suite:
    path: Path
    name: str
    server: dict[str, Any]
    golden: Path
    reference: Reference
    system_prompt: str = DEFAULT_SYSTEM
    max_turns: int = 6
    cache_dir: Path | None = None
    results_dir: Path | None = None
    fingerprint: list[str] = field(default_factory=list)
    fingerprint_exclude: list[str] = field(default_factory=list)
    name_fields: list[str] = field(default_factory=lambda: ["names"])
    phrases: Phrases = field(default_factory=Phrases)
    language_hints: dict[str, str] = field(default_factory=dict)
    env_file: Path | None = None
    plugin: ModuleType | None = None

    @property
    def root(self) -> Path:
        return self.path.parent

    def cases(self) -> list[dict[str, Any]]:
        cases: list[dict[str, Any]] = yaml.safe_load(self.golden.read_text(encoding="utf-8")) or []
        return cases

    def display_name(self, value: str) -> str:
        """How a looked-up value appears in an answer (a route id may be written as its short name)."""
        fn = getattr(self.plugin, "display_name", None)
        return str(fn(value, self.reference)) if fn else value

    def evidence_args(self, case: dict[str, Any], tool: str) -> dict[str, Any]:
        """Arguments for calling `tool` to check that a case's expected value is reachable.

        Taken from the case's `evidence_args`, else the plugin's `evidence_args(case, tool)`, else the
        last allowed value of each `require_args` entry.
        """
        if tool in (case.get("evidence_args") or {}):
            return dict(case["evidence_args"][tool])
        fn = getattr(self.plugin, "evidence_args", None)
        if fn:
            return dict(fn(case, tool))
        wanted = (case.get("require_args") or {}).get(tool, {})
        return {k: v[-1] if isinstance(v, list) else v for k, v in wanted.items()}

    def setup(self) -> AbstractContextManager[Any]:
        """The plugin's `setup()` context (for example an offline data source), or nothing."""
        fn = getattr(self.plugin, "setup", None)
        return fn() if fn else nullcontext()

    def fingerprint_hash(self) -> str:
        """Hash of the server code and data; a change invalidates cached runs."""
        excluded = {p.resolve() for pat in self.fingerprint_exclude for p in self.root.glob(pat)}
        files = sorted(
            {p.resolve() for pat in self.fingerprint for p in self.root.glob(pat) if p.is_file()} - excluded
        )
        h = hashlib.sha256()
        for f in files:
            h.update(f.name.encode())
            h.update(f.read_bytes())
        return h.hexdigest()[:12]


def _load_plugin(path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"mcp_grounded_evals_plugin_{path.stem}", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load plugin {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def load_suite(path: str | Path) -> Suite:
    path = Path(path).resolve()
    raw: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    root = path.parent
    for extra in raw.get("python_path", []):  # where the server package and plugin imports live
        sys.path.insert(0, str((root / extra).resolve()))
    plugin = _load_plugin(root / raw["plugin"]) if raw.get("plugin") else None
    reference = Reference(
        root / raw.get("reference", "data"),
        computes=getattr(plugin, "COMPUTES", None),
        transforms=getattr(plugin, "TRANSFORMS", None),
    )
    phrases = Phrases()
    if raw.get("phrases"):
        phrases.extend(raw["phrases"])
    return Suite(
        path=path,
        name=raw.get("name", root.name),
        server=raw["server"],
        golden=root / raw.get("golden", "golden.yaml"),
        reference=reference,
        system_prompt=(raw.get("system_prompt") or DEFAULT_SYSTEM).strip(),
        max_turns=int(raw.get("max_turns", 6)),
        cache_dir=root / raw.get("cache_dir", ".cache"),
        results_dir=root / raw.get("results_dir", "results"),
        fingerprint=list(raw.get("fingerprint", [])),
        fingerprint_exclude=list(raw.get("fingerprint_exclude", [])),
        name_fields=list(raw.get("name_fields", ["names"])),
        phrases=phrases,
        language_hints=dict(raw.get("language_hints", {})),
        env_file=Path(raw["env_file"]).expanduser() if raw.get("env_file") else None,
        plugin=plugin,
    )


def server_target(suite: Suite) -> Any:
    """What `fastmcp.Client` connects to: a server object, a stdio transport or a URL."""
    spec = suite.server
    if "python" in spec:
        module_name, _, attr = spec["python"].partition(":")
        obj: Any = importlib.import_module(module_name)
        for part in (attr or "mcp").split("."):
            obj = getattr(obj, part)
        return obj
    if "command" in spec:
        from fastmcp.client.transports import StdioTransport

        cmd = spec["command"]
        cwd = str((suite.root / spec["cwd"]).resolve()) if spec.get("cwd") else str(suite.root)
        return StdioTransport(command=cmd[0], args=list(cmd[1:]), env=spec.get("env"), cwd=cwd)
    if "url" in spec:
        return spec["url"]
    raise ValueError("server needs one of: python, command, url")
