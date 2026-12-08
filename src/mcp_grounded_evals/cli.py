"""Command line: `mcp-evals run | validate | rescore | report`."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from . import __version__
from .report import load_result, markdown, rescore
from .runner import ChatClient, make_client, run_suite, write_result
from .scripted import ScriptedModel
from .suite import load_suite


def _run(args: argparse.Namespace) -> int:
    suite = load_suite(args.suite)
    if suite.env_file and suite.env_file.is_file():
        from dotenv import load_dotenv

        load_dotenv(suite.env_file)  # an exported variable wins
    llm: ChatClient
    if args.model.startswith("scripted:"):
        llm, model = ScriptedModel.from_file(args.model.removeprefix("scripted:")), "scripted"
    else:
        llm, model = make_client(args.model, args.base_url)
    result = asyncio.run(run_suite(suite, args.model, llm, model, ids=args.ids, use_cache=not args.no_cache))
    path = write_result(suite, result) if not args.no_save else None
    where = f"  ->  {path}" if path else ""
    print(f"\n{args.model}: {result['passed']}/{result['total']} passed, {result['errors']} errors{where}")
    return 0 if result["passed"] == result["total"] or not args.strict else 1


def _validate(args: argparse.Namespace) -> int:
    from .validate import validate

    suite = load_suite(args.suite)
    problems, shown = asyncio.run(validate(suite))
    if args.verbose:
        print("\n".join(shown))
    for p in problems:
        print(f"PROBLEM {p}")
    print(f"{len(suite.cases())} cases, {len(problems)} problems")
    return 1 if problems else 0


def _rescore(args: argparse.Namespace) -> int:
    suite = load_suite(args.suite)
    changed = 0
    for f in args.results:
        rows = rescore(suite, load_result(Path(f)))
        diff = [(cid, old, new, checks) for cid, old, new, checks in rows if old != new]
        changed += len(diff)
        print(f"{f}: {sum(new for *_, new, _ in rows)}/{len(rows)} pass now, {len(diff)} changed")
        for cid, old, new, checks in diff:
            print(f"   {cid}: {'PASS' if old else 'FAIL'} -> {'PASS' if new else 'FAIL'} {checks}")
    return 1 if changed and args.strict else 0


def _report(args: argparse.Namespace) -> int:
    print(markdown([load_result(Path(f)) for f in args.results]))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="mcp-evals", description="Grounded evals for MCP servers.")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = ap.add_subparsers(dest="command", required=True)

    p = sub.add_parser("run", help="let a model answer the golden set through the server's tools")
    p.add_argument("suite", help="suite file (suite.yaml)")
    p.add_argument(
        "--model",
        required=True,
        help="provider:model (groq:openai/gpt-oss-120b, ollama:qwen3:8b, scripted:path.py)",
    )
    p.add_argument("--base-url", help="OpenAI-compatible endpoint; the key is read from <PROVIDER>_API_KEY")
    p.add_argument("--ids", nargs="*", help="run only these case ids")
    p.add_argument("--no-cache", action="store_true", help="ask the model again even if a cached run exists")
    p.add_argument("--no-save", action="store_true", help="do not write a result file")
    p.add_argument("--strict", action="store_true", help="exit 1 unless every case passes")
    p.set_defaults(fn=_run)

    p = sub.add_parser("validate", help="check that every expectation resolves and is reachable by a tool")
    p.add_argument("suite")
    p.add_argument("-v", "--verbose", action="store_true", help="print the resolved expected values")
    p.set_defaults(fn=_validate)

    p = sub.add_parser("rescore", help="score saved transcripts again with the current scorer and golden set")
    p.add_argument("suite")
    p.add_argument("results", nargs="+")
    p.add_argument("--strict", action="store_true", help="exit 1 if any verdict changed")
    p.set_defaults(fn=_rescore)

    p = sub.add_parser("report", help="Markdown table comparing result files")
    p.add_argument("results", nargs="+")
    p.set_defaults(fn=_report)

    args = ap.parse_args(argv)
    code: int = args.fn(args)
    return code


if __name__ == "__main__":
    sys.exit(main())
