"""Command line: `mcp-evals run | validate | rescore | report`."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from . import __version__, i18n
from .i18n import t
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
    summary = t(
        "msg.run_summary",
        model=args.model,
        passed=result["passed"],
        total=result["total"],
        errors=result["errors"],
    )
    print(f"\n{summary}{where}")
    return 0 if result["passed"] == result["total"] or not args.strict else 1


def _validate(args: argparse.Namespace) -> int:
    from .validate import validate

    suite = load_suite(args.suite)
    problems, shown = asyncio.run(validate(suite))
    if args.verbose:
        print("\n".join(shown))
    for p in problems:
        print(t("msg.problem", problem=p))
    print(t("msg.validate_summary", cases=len(suite.cases()), problems=len(problems)))
    return 1 if problems else 0


def _rescore(args: argparse.Namespace) -> int:
    suite = load_suite(args.suite)
    changed = 0
    for f in args.results:
        rows = rescore(suite, load_result(Path(f)))
        diff = [(cid, old, new, checks) for cid, old, new, checks in rows if old != new]
        changed += len(diff)
        passing = sum(new for *_, new, _ in rows)
        print(t("msg.rescore_summary", file=f, passing=passing, total=len(rows), changed=len(diff)))
        for cid, old, new, checks in diff:
            print(f"   {cid}: {'PASS' if old else 'FAIL'} -> {'PASS' if new else 'FAIL'} {checks}")
    return 1 if changed and args.strict else 0


def _report(args: argparse.Namespace) -> int:
    print(markdown([load_result(Path(f)) for f in args.results]))
    return 0


def build_parser() -> argparse.ArgumentParser:
    """The argument parser, with help texts in the current language (see `i18n.set_lang`)."""
    ap = argparse.ArgumentParser(prog="mcp-evals", description=t("cli.description"))
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}", help=t("cli.version"))
    sub = ap.add_subparsers(dest="command", required=True)

    p = sub.add_parser("run", help=t("cli.run"), description=t("cli.run"))
    p.add_argument("suite", help=t("cli.suite"))
    p.add_argument("--model", required=True, help=t("cli.run.model"))
    p.add_argument("--base-url", help=t("cli.run.base_url"))
    p.add_argument("--ids", nargs="*", help=t("cli.run.ids"))
    p.add_argument("--no-cache", action="store_true", help=t("cli.run.no_cache"))
    p.add_argument("--no-save", action="store_true", help=t("cli.run.no_save"))
    p.add_argument("--strict", action="store_true", help=t("cli.run.strict"))
    p.set_defaults(fn=_run)

    p = sub.add_parser("validate", help=t("cli.validate"), description=t("cli.validate"))
    p.add_argument("suite", help=t("cli.suite"))
    p.add_argument("-v", "--verbose", action="store_true", help=t("cli.validate.verbose"))
    p.set_defaults(fn=_validate)

    p = sub.add_parser("rescore", help=t("cli.rescore"), description=t("cli.rescore"))
    p.add_argument("suite", help=t("cli.suite"))
    p.add_argument("results", nargs="+", help=t("cli.results"))
    p.add_argument("--strict", action="store_true", help=t("cli.rescore.strict"))
    p.set_defaults(fn=_rescore)

    p = sub.add_parser("report", help=t("cli.report"), description=t("cli.report"))
    p.add_argument("results", nargs="+", help=t("cli.results"))
    p.set_defaults(fn=_report)

    i18n.add_lang_option(ap)
    return ap


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    i18n.set_lang(i18n.lang_from_argv(argv))
    ap = build_parser()
    args = ap.parse_args(argv)
    code: int = args.fn(args)
    return code


if __name__ == "__main__":
    sys.exit(main())
