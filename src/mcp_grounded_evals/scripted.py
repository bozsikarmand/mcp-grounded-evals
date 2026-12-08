"""A scripted stand-in for a chat model, for tests and for CI without an API key.

It answers `chat.completions.create` like the OpenAI client. Its replies come from a script: a
mapping from question to steps. A step is a tool call (`{"tool": name, "args": {...}}`) or the final
answer. The answer is a string or a function of the tool results returned so far.

    SCRIPT = {
        "What is the temperature in Szeged?": [
            {"tool": "get_weather", "args": {"city": "Szeged"}},
            {"answer": lambda results: f"It is {results[0]['temp_c']} °C in Szeged."},
        ],
    }

Use it from the command line with `--model scripted:path/to/script.py` (the module defines SCRIPT).
"""

from __future__ import annotations

import importlib.util
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

Step = dict[str, Any]


@dataclass
class _Function:
    name: str
    arguments: str


@dataclass
class _ToolCall:
    id: str
    function: _Function
    type: str = "function"


@dataclass
class _Message:
    content: str | None = None
    tool_calls: list[_ToolCall] | None = None
    role: str = "assistant"

    def model_dump(self, exclude_none: bool = False) -> dict[str, Any]:
        out: dict[str, Any] = {"role": self.role, "content": self.content}
        if self.tool_calls:
            out["tool_calls"] = [
                {
                    "id": t.id,
                    "type": t.type,
                    "function": {"name": t.function.name, "arguments": t.function.arguments},
                }
                for t in self.tool_calls
            ]
        return {k: v for k, v in out.items() if v is not None} if exclude_none else out


@dataclass
class _Choice:
    message: _Message


@dataclass
class _Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0


@dataclass
class _Response:
    choices: list[_Choice]
    usage: _Usage = field(default_factory=_Usage)


class _Completions:
    def __init__(self, script: dict[str, list[Step]]) -> None:
        self.script = script

    def create(self, *, messages: list[dict[str, Any]], **_: Any) -> _Response:
        question = next(m["content"] for m in messages if m["role"] == "user")
        steps = self.script.get(question)
        if steps is None:
            return _Response([_Choice(_Message(content="I have no scripted answer for this question."))])
        results = [json.loads(m["content"]) for m in messages if m["role"] == "tool"]
        done = sum(1 for m in messages if m["role"] == "assistant")
        step = steps[min(done, len(steps) - 1)]
        if "tool" in step:
            call = _ToolCall(
                id=f"call_{done}", function=_Function(step["tool"], json.dumps(step.get("args", {})))
            )
            return _Response([_Choice(_Message(tool_calls=[call]))])
        answer: str | Callable[[list[Any]], str] = step["answer"]
        text = answer(results) if callable(answer) else answer
        return _Response([_Choice(_Message(content=text))])


class _Chat:
    def __init__(self, script: dict[str, list[Step]]) -> None:
        self.completions = _Completions(script)


class ScriptedModel:
    """Duck-types the `openai.OpenAI` client for the runner."""

    def __init__(self, script: dict[str, list[Step]]) -> None:
        self.chat = _Chat(script)

    @classmethod
    def from_file(cls, path: str | Path) -> ScriptedModel:
        path = Path(path).resolve()
        spec = importlib.util.spec_from_file_location(f"scripted_{path.stem}", path)
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load script {path}")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return cls(module.SCRIPT)
