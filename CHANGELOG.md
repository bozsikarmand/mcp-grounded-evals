# Changelog

## 0.2.0 (2026-12-11)

- `--lang en|hu` on every command: help texts, progress and summary lines, `validate` problems and
  the `report` table in English or Hungarian. The default follows `LC_ALL`, `LC_MESSAGES` or `LANG`
  (Hungarian if it starts with `hu`). Result files are unchanged.

## 0.1.0 (2026-12-08)

First release. The evaluation harness of
[budapest-transit-delays-mcp](https://github.com/bozsikarmand/budapest-transit-delays-mcp),
made generic:

- suite files: in-process, stdio or HTTP servers, reference data, plugins;
- deterministic checks: tool choice, arguments, facts against recorded data, lookups, refusals,
  "not found" answers, groundedness of decimal numbers, answer language;
- runner for any OpenAI-compatible endpoint, with a per-case cache;
- `validate`, `run`, `rescore` and `report` commands;
- a scripted model for CI without an API key, and an offline weather example.
