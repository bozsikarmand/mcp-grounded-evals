"""Running a suite: a model answers each question through the MCP server's tools.

Any OpenAI-compatible chat endpoint can drive the tools. A run is cached per (model, case,
fingerprint), so a rerun after a scorer change, or after a free-tier limit stopped it halfway, costs no
tokens for the cases already answered.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import statistics
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from . import i18n
from .scoring import score_case
from .suite import Suite, server_target

PROVIDERS: dict[str, tuple[str, str | None]] = {
    "groq": ("https://api.groq.com/openai/v1", "GROQ_API_KEY"),
    "ollama": ("http://localhost:11434/v1", None),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/", "GEMINI_API_KEY"),
    "openai": ("https://api.openai.com/v1", "OPENAI_API_KEY"),
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
}


class ChatClient(Protocol):
    """The part of `openai.OpenAI` the runner uses (`client.chat.completions.create`)."""

    @property
    def chat(self) -> Any: ...


def make_client(model_spec: str, base_url: str | None = None) -> tuple[ChatClient, str]:
    """`provider:model` -> (client, model name). `--base-url` turns any provider name into a custom one."""
    from openai import OpenAI

    provider, _, model = model_spec.partition(":")
    if base_url:
        key_env: str | None = f"{provider.upper()}_API_KEY"
    elif provider in PROVIDERS:
        base_url, key_env = PROVIDERS[provider]
    else:
        raise SystemExit(i18n.t("msg.unknown_provider", provider=provider, known=", ".join(PROVIDERS)))
    api_key = os.environ.get(key_env, "") if key_env else "none"
    if key_env and not api_key and provider != "ollama" and not base_url.startswith("http://localhost"):
        raise SystemExit(i18n.t("msg.key_not_set", key=key_env))
    client: ChatClient = OpenAI(base_url=base_url, api_key=api_key or "none", max_retries=8, timeout=600)
    return client, model


def _tool_schema(tool: Any) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description or "",
            "parameters": tool.inputSchema,
        },
    }


async def run_case(suite: Suite, llm: ChatClient, model: str, case: dict[str, Any]) -> dict[str, Any]:
    """One question: the model may call tools for up to `max_turns` rounds, then answers."""
    from fastmcp import Client

    calls: list[dict[str, Any]] = []
    usage = {"prompt_tokens": 0, "completion_tokens": 0}
    async with Client(server_target(suite)) as mcp:
        tools = [_tool_schema(t) for t in await mcp.list_tools()]
        init = mcp.initialize_result
        instructions = (init.instructions if init else None) or ""
        messages: list[dict[str, Any]] = [
            # an MCP client passes the server's instructions to the model; so does the runner
            {"role": "system", "content": f"{suite.system_prompt}\n\n{instructions}".strip()},
            {"role": "user", "content": case["question"]},
        ]
        started = time.perf_counter()
        answer = ""
        for _ in range(suite.max_turns):
            resp = await asyncio.to_thread(
                llm.chat.completions.create, model=model, messages=messages, tools=tools, temperature=0
            )
            if resp.usage:
                usage["prompt_tokens"] += resp.usage.prompt_tokens or 0
                usage["completion_tokens"] += resp.usage.completion_tokens or 0
            msg = resp.choices[0].message
            if not msg.tool_calls:
                answer = msg.content or ""
                break
            messages.append(msg.model_dump(exclude_none=True))
            for tc in msg.tool_calls:
                args = json.loads(tc.function.arguments or "{}")
                try:
                    res = await mcp.call_tool(tc.function.name, args)
                    payload = res.structured_content if res.structured_content is not None else res.data
                    content = json.dumps(payload, ensure_ascii=False)
                except Exception as e:  # tool errors are shown to the model, as in a real client
                    payload, content = {"error": str(e)}, json.dumps({"error": str(e)})
                calls.append({"name": tc.function.name, "args": args, "result": payload})
                messages.append({"role": "tool", "tool_call_id": tc.id, "content": content})
        latency = round(time.perf_counter() - started, 2)
    return {"answer": answer, "calls": calls, "usage": usage, "latency_s": latency}


def cache_key(model_spec: str, case: dict[str, Any], fingerprint: str) -> str:
    return hashlib.sha256(
        f"{model_spec}|{json.dumps(case, sort_keys=True)}|{fingerprint}".encode()
    ).hexdigest()[:16]


async def run_suite(
    suite: Suite,
    model_spec: str,
    llm: ChatClient,
    model: str,
    ids: list[str] | None = None,
    use_cache: bool = True,
    log: Callable[[str], None] = print,
) -> dict[str, Any]:
    cases = suite.cases()
    if ids:
        cases = [c for c in cases if c["id"] in set(ids)]
    fp = suite.fingerprint_hash()
    cache_dir = suite.cache_dir or suite.root / ".cache"
    cache_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    with suite.setup():
        for case in cases:
            cache_file = cache_dir / f"{cache_key(model_spec, case, fp)}.json"
            if use_cache and cache_file.exists():
                run = json.loads(cache_file.read_text(encoding="utf-8"))
                run["cached"] = True
            else:
                try:
                    run = await run_case(suite, llm, model, case)
                except Exception as e:  # e.g. a free-tier request limit: scored as failed, not cached
                    run = {"answer": "", "calls": [], "usage": {}, "latency_s": None, "error": str(e)[:300]}
                else:
                    cache_file.write_text(json.dumps(run, ensure_ascii=False, indent=1), encoding="utf-8")
            score = score_case(suite, case, run["answer"], run["calls"])
            rows.append({"id": case["id"], "kind": case["kind"], "lang": case["lang"], **score, **run})
            err = f"  ERROR {run['error'][:80]}" if run.get("error") else ""
            log(f"{'PASS' if score['pass'] else 'FAIL'} {case['id']:<28} {score['checks']}{err}")

    return summarise(model_spec, fp, rows)


def summarise(model_spec: str, fingerprint: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
    latencies = [r["latency_s"] for r in rows if r.get("latency_s") is not None]
    return {
        "model": model_spec,
        "fixtures": fingerprint,
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "passed": sum(r["pass"] for r in rows),
        "total": len(rows),
        "errors": sum(1 for r in rows if r.get("error")),
        "median_latency_s": round(statistics.median(latencies), 1) if latencies else None,
        "cases": rows,
    }


def write_result(suite: Suite, result: dict[str, Any]) -> Path:
    out_dir = suite.results_dir or suite.root / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    safe = result["model"].replace("/", "_").replace(":", "_")
    path = out_dir / f"{datetime.now(UTC):%Y-%m-%d}-{safe}.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    return path
