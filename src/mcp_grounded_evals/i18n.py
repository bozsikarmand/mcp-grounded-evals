"""English and Hungarian text for the command line and the Markdown report.

Only text a person reads is here. Result files (JSON), case ids, check names, the PASS / FAIL /
ERROR status words and everything sent to the model (system prompt, tool descriptions) stay as
they are: translating what the model sees would change the eval.
"""

from __future__ import annotations

import argparse
import os
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

LANGS = ("en", "hu")
_current = "en"


def default_lang(environ: Mapping[str, str] | None = None) -> str:
    """`hu` if the locale (LC_ALL, LC_MESSAGES, then LANG) is Hungarian, otherwise `en`."""
    env = os.environ if environ is None else environ
    for var in ("LC_ALL", "LC_MESSAGES", "LANG"):
        value = env.get(var)
        if value:
            return "hu" if value.lower().startswith("hu") else "en"
    return "en"


def lang_from_argv(argv: Sequence[str], environ: Mapping[str, str] | None = None) -> str:
    """The `--lang` value anywhere on the command line, else the locale default.

    Read before the parser is built, so that `--help` is already in that language. An invalid
    value is left to the parser to report.
    """
    for i, arg in enumerate(argv):
        if arg == "--":
            break
        value = None
        if arg == "--lang" and i + 1 < len(argv):
            value = argv[i + 1]
        elif arg.startswith("--lang="):
            value = arg.split("=", 1)[1]
        if value in LANGS:
            return value
    return default_lang(environ)


def set_lang(lang: str) -> None:
    global _current
    if lang not in LANGS:
        raise ValueError(f"unknown language {lang!r}; known: {', '.join(LANGS)}")
    _current = lang


def get_lang() -> str:
    return _current


def t(key: str, /, lang: str | None = None, **values: Any) -> str:
    """The text for `key` in `lang` (default: the current language), formatted with `values`."""
    text = MESSAGES[lang or _current].get(key) or MESSAGES["en"][key]
    return text.format(**values) if values else text


class _Formatter(argparse.HelpFormatter):
    def add_usage(
        self, usage: str | None, actions: Iterable[Any], groups: Iterable[Any], prefix: str | None = None
    ) -> None:
        super().add_usage(usage, actions, groups, t("cli.usage") if prefix is None else prefix)


def add_lang_option(parser: argparse.ArgumentParser) -> None:
    """Add `--lang` to the parser and every subcommand, and translate argparse's own headings.

    argparse's error messages stay in English: Python ships no Hungarian catalogue for them.
    """
    parser.formatter_class = _Formatter
    parser._positionals.title = t("cli.positionals")
    parser._optionals.title = t("cli.options")
    parser.add_argument("--lang", choices=LANGS, default=_current, help=t("cli.lang"))
    for action in parser._actions:
        if isinstance(action, argparse._HelpAction):
            action.help = t("cli.help")
        elif isinstance(action, argparse._SubParsersAction):
            for sub in set(action.choices.values()):
                add_lang_option(sub)


COMMON: dict[str, dict[str, str]] = {
    "en": {
        "cli.usage": "usage: ",
        "cli.positionals": "positional arguments",
        "cli.options": "options",
        "cli.help": "show this help message and exit",
        "cli.lang": "language of the messages and reports (default: hu if LC_ALL, LC_MESSAGES or LANG "
        "starts with hu, otherwise en)",
    },
    "hu": {
        "cli.usage": "használat: ",
        "cli.positionals": "pozicionális argumentumok",
        "cli.options": "kapcsolók",
        "cli.help": "ez a súgó, majd kilépés",
        "cli.lang": "az üzenetek és a jelentések nyelve (alapértelmezés: hu, ha az LC_ALL, az LC_MESSAGES "
        "vagy a LANG hu-val kezdődik, egyébként en)",
    },
}

_TEXT: dict[str, dict[str, str]] = {
    "en": {
        "cli.description": "Grounded evals for MCP servers.",
        "cli.version": "show the version and exit",
        "cli.run": "let a model answer the golden set through the server's tools",
        "cli.suite": "suite file (suite.yaml)",
        "cli.run.model": "provider:model (groq:openai/gpt-oss-120b, ollama:qwen3:8b, scripted:path.py)",
        "cli.run.base_url": "OpenAI-compatible endpoint; the key is read from <PROVIDER>_API_KEY",
        "cli.run.ids": "run only these case ids",
        "cli.run.no_cache": "ask the model again even if a cached run exists",
        "cli.run.no_save": "do not write a result file",
        "cli.run.strict": "exit 1 unless every case passes",
        "cli.validate": "check that every expectation resolves and is reachable by a tool",
        "cli.validate.verbose": "print the resolved expected values",
        "cli.rescore": "score saved transcripts again with the current scorer and golden set",
        "cli.results": "result files (results/*.json)",
        "cli.rescore.strict": "exit 1 if any verdict changed",
        "cli.report": "Markdown table comparing result files",
        "msg.run_summary": "{model}: {passed}/{total} passed, {errors} errors",
        "msg.problem": "PROBLEM {problem}",
        "msg.validate_summary": "{cases} cases, {problems} problems",
        "msg.rescore_summary": "{file}: {passing}/{total} pass now, {changed} changed",
        "msg.unknown_provider": "unknown provider {provider!r}; known: {known} (or pass --base-url)",
        "msg.key_not_set": "{key} is not set",
        "problem.duplicate_id": "duplicate id {id}",
        "problem.missing": "{id}: missing {key}",
        "problem.kind": "{id}: kind must be one of {kinds}",
        "problem.no_facts": "{id}: fact case without facts",
        "problem.nothing_to_look_for": "{id}: lookup case without anything to look for",
        "problem.not_in_output": "{id}: {values} not in the output of {tools}",
        "report.header": "| Model | Passed | Errors | Median time per question | Failed cases |",
        "report.model": "Model",
        "report.legend": "The second table counts failed checks per model (a case can fail several).",
    },
    "hu": {
        "cli.description": "Adatokhoz kötött (grounded) értékelés MCP-szerverekhez.",
        "cli.version": "a verziószám kiírása, majd kilépés",
        "cli.run": "a modell a szerver eszközeivel megválaszolja a kérdéssort",
        "cli.suite": "a suite-fájl (suite.yaml)",
        "cli.run.model": "szolgáltató:modell (groq:openai/gpt-oss-120b, ollama:qwen3:8b, scripted:út.py)",
        "cli.run.base_url": "OpenAI-kompatibilis végpont; a kulcsot a <PROVIDER>_API_KEY változóból olvassa",
        "cli.run.ids": "csak ezek az esetazonosítók",
        "cli.run.no_cache": "a modell újra válaszol akkor is, ha van tárolt futás",
        "cli.run.no_save": "nem ír eredményfájlt",
        "cli.run.strict": "1-es kilépési kód, ha nem minden eset felel meg",
        "cli.validate": "ellenőrzi, hogy minden elvárás feloldható és egy eszközzel elérhető",
        "cli.validate.verbose": "a feloldott elvárt értékek kiírása",
        "cli.rescore": "a mentett átiratok újrapontozása a jelenlegi pontozóval és kérdéssorral",
        "cli.results": "eredményfájlok (results/*.json)",
        "cli.rescore.strict": "1-es kilépési kód, ha bármely ítélet megváltozott",
        "cli.report": "Markdown-táblázat az eredményfájlok összevetéséhez",
        "msg.run_summary": "{model}: {passed}/{total} sikeres, {errors} hiba",
        "msg.problem": "PROBLÉMA {problem}",
        "msg.validate_summary": "{cases} eset, {problems} probléma",
        "msg.rescore_summary": "{file}: most {passing}/{total} sikeres, {changed} változott",
        "msg.unknown_provider": "ismeretlen szolgáltató: {provider!r}; ismertek: {known} "
        "(vagy adja meg a --base-url kapcsolót)",
        "msg.key_not_set": "a(z) {key} nincs beállítva",
        "problem.duplicate_id": "ismétlődő azonosító: {id}",
        "problem.missing": "{id}: hiányzik a(z) {key} mező",
        "problem.kind": "{id}: a kind értéke csak ezek egyike lehet: {kinds}",
        "problem.no_facts": "{id}: fact eset facts nélkül",
        "problem.nothing_to_look_for": "{id}: lookup eset, amelyben nincs mit keresni",
        "problem.not_in_output": "{id}: {values} nem szerepel a(z) {tools} kimenetében",
        "report.header": "| Modell | Sikeres | Hiba | Medián idő kérdésenként | Sikertelen esetek |",
        "report.model": "Modell",
        "report.legend": "A második táblázat modellenként a sikertelen ellenőrzéseket számolja "
        "(egy eset több ellenőrzésen is elbukhat).",
    },
}

MESSAGES: dict[str, dict[str, str]] = {lang: {**COMMON[lang], **_TEXT[lang]} for lang in LANGS}
