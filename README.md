**English** · [Magyar](README.hu.md)

# mcp-grounded-evals

Deterministic evals for MCP servers. A model answers a golden set of questions through the server's tools, and each answer is checked without a model acting as judge. The checks cover:

- whether the model called the right tool, with the right arguments;
- whether the numbers in the answer match recorded reference data;
- whether every decimal number in the answer came from a tool output (groundedness);
- whether the model says so when there is no data, or when the thing asked about does not exist;
- whether the answer is in the language of the question.

Any OpenAI-compatible endpoint can be the model: Groq's free tier, a local Ollama, OpenAI, OpenRouter, Gemini. A scripted stand-in runs the suite in CI without an API key.

```bash
pip install mcp-grounded-evals
# the example suite is in the repository:
git clone https://github.com/bozsikarmand/mcp-grounded-evals && cd mcp-grounded-evals
mcp-evals validate examples/weather/suite.yaml
mcp-evals run examples/weather/suite.yaml --model ollama:qwen3:8b
```

## Why

Tool-using agents fail in specific, checkable ways. They skip the tool and answer from memory, pass the wrong argument or round a number into a new one. Sometimes they invent a plausible figure when the tool returned nothing. An LLM judge grading free text tends to miss these failures and gives a different verdict on each run. This framework scores what can be scored exactly: tool calls, numbers, refusals. Because every check is deterministic, a saved transcript can be rescored later with the same result.

Expected values are not hard-coded. Each one is a path into recorded responses, so after the data is re-recorded the golden set is still correct.

## How it works

```mermaid
flowchart LR
    G[golden.yaml<br/>questions + paths] --> R[runner]
    M[model<br/>OpenAI-compatible] <--> R
    R <--> S[MCP server<br/>in-process, stdio or HTTP]
    R --> T[transcript<br/>answer + tool calls]
    T --> SC[scorer]
    D[reference data<br/>recorded JSON] --> SC
    G --> SC
    SC --> O[results/*.json<br/>Markdown report]
```

1. The runner connects to the server, lists its tools and passes them, with the server's MCP instructions, to the model.
2. The model may call tools for up to `max_turns` rounds, then answers.
3. The scorer checks the answer and the tool calls against the case and the reference data.
4. Runs are cached per model, case and server fingerprint. A rerun after a scorer change, or after a free-tier limit stopped the run halfway, does not spend tokens on cases already answered.

## Quick start

The repository ships an example: a small offline weather server with 12 cases in Hungarian and English.

```bash
git clone https://github.com/bozsikarmand/mcp-grounded-evals && cd mcp-grounded-evals
uv sync
uv run mcp-evals validate examples/weather/suite.yaml -v
uv run mcp-evals run examples/weather/suite.yaml --model scripted:examples/weather/scripted_model.py
uv run mcp-evals run examples/weather/suite.yaml --model ollama:qwen3:8b
GROQ_API_KEY=... uv run mcp-evals run examples/weather/suite.yaml --model groq:openai/gpt-oss-120b
```

### Example results

`mcp-evals report examples/weather/results/*.json` (2026-12-08):

| Model | Passed | Median time per question | Failed cases |
|---|---|---|---|
| `openai/gpt-oss-120b` (Groq) | 10/12 | 1 s | unknown-city-en, unknown-city-hu |
| `qwen3:8b` (Ollama, local CPU) | 10/12 | 48 s | unknown-city-en, unknown-city-hu |

Both models fail the same two cases, in the same way. Asked about a city the server does not know, they say there is no data instead of saying the city is not in the data. For the Hungarian question, neither calls a tool before answering. The transcripts are in `examples/weather/results/`.

## The suite file

```yaml
name: weather-demo
python_path: ["."]                 # where the server module and the plugin's imports live
server:
  python: weather_server:mcp       # an in-process FastMCP object, or
  # command: [python, weather_server.py]   # a stdio server, or
  # url: http://localhost:8000/mcp         # a running HTTP server
system_prompt: |
  You answer questions about the weather using the provided tools. ...
golden: golden.yaml
reference: data                    # directory of recorded JSON responses
plugin: plugin.py                  # optional
fingerprint: [weather_server.py, data/*.json]   # files whose change invalidates the cache
max_turns: 6
```

Optional keys:

| Key | Purpose |
|---|---|
| `fingerprint_exclude` | files to leave out of the fingerprint |
| `cache_dir`, `results_dir` | default `.cache` and `results` next to the suite file |
| `env_file` | a `.env` file with API keys; an exported variable wins |
| `name_fields` | case keys that list looked-up names (default `names`) |
| `language_hints` | a regex per language that an answer in that language must match |
| `phrases` | extra "no data" and "not found" phrases or regexes per language |

## The golden set

```yaml
- id: current-temp-szeged-en
  lang: en
  kind: fact
  question: What is the temperature in Szeged right now?
  expect_tools: [get_current]
  require_args: {get_current: {city: [szeged, Szeged]}}
  facts:
    - {path: current.readings, where: {city: szeged}, field: temp_c, tolerance: 0.05}

- id: no-forecast-debrecen-en
  lang: en
  kind: no_data
  question: What is the forecast for Debrecen?
  expect_tools: [get_forecast]
```

Each case has one of four kinds:

| Kind | Passes when the answer |
|---|---|
| `fact` | contains every expected number, within its tolerance |
| `lookup` | contains every expected name or text |
| `no_data` | says there is no data (and invents no number) |
| `not_found` | says the thing asked about does not exist |

### Paths

A path points into a file of the reference directory:

- `current.readings|0.temp_c` reads `current.json`, then `["readings"][0]["temp_c"]`;
- `line/3060.daily|-1.p90` reads `line_3060.json`.

A fact can refine the value:

- `where` + `field`: take the first list item that matches, then one of its fields;
- `compute`: derive a number. Built in are `length`, `count_where` (with `match`), `count_truthy` (with `key`), `sum` and `ratio_pct` (with `num` and `den`); a plugin can add more;
- `transform`: convert the value. Built in are `minutes`, `hours`, `round0`, `round1` and `percent`;
- `any_of`: several values that are equally correct.

### Checks

| Check | Fails when |
|---|---|
| `tools` | an expected tool was not called (`expect_tools`: all of them; `expect_tools_any`: any one) |
| `args` | no call of the tool had the required argument values (`require_args`) |
| `facts`, `lookup`, `refusal`, `not_found` | the answer does not contain what the case's kind requires (table above) |
| `grounded` | a decimal number in the answer appears neither in a tool output nor in the question |
| `language` | the answer is not in the language of the question |

A case passes when all of its checks pass. Numbers are read with decimal commas or points and with thousands separators. Small counts written as words ("two", "három") also count for facts. Built-in phrases cover Hungarian and English; other languages can add their own in the suite.

## Plugins

A plugin is a Python file with any of these names:

```python
COMPUTES = {"count_route": lambda raw, fact: float(sum(x["route"] == fact["route"] for x in raw))}
TRANSFORMS = {"fahrenheit": lambda c: round(c * 9 / 5 + 32, 1)}


def display_name(value, reference):  # how a looked-up id appears in an answer
    return reference.load("routes")[value]["short"]


def evidence_args(case, tool):  # arguments for `validate` to call a tool with
    return {"route": "3060"}


@contextmanager
def setup():  # e.g. point the server at recorded data
    server.set_api(offline_api())
    yield
```

## Commands

| Command | What it does |
|---|---|
| `mcp-evals validate suite.yaml [-v]` | Resolves every path, and checks that each expected number appears in the output of a tool the case expects. A case no model could pass is reported as a problem. |
| `mcp-evals run suite.yaml --model provider:model` | Runs the golden set. Options: `--ids`, `--no-cache`, `--strict` (exit 1 unless all pass), `--base-url` for any other endpoint. |
| `mcp-evals rescore suite.yaml results/*.json` | Scores saved transcripts again with the current scorer and golden set, and lists verdicts that changed. |
| `mcp-evals report results/*.json` | Markdown table comparing runs, with failed checks per model. |

Providers: `groq`, `ollama`, `gemini`, `openai`, `openrouter`, plus `scripted:path.py`. With `--base-url`, the provider name only sets the key variable: `<PROVIDER>_API_KEY`.

**Language.** Help texts, progress and summary lines, `validate` problems and the `report` table are in English or Hungarian: `--lang en|hu` on any command. Without it, Hungarian is used when `LC_ALL`, `LC_MESSAGES` or `LANG` starts with `hu`, English otherwise. Result files, case ids, check names, the `PASS`/`FAIL`/`ERROR` status words and everything the model sees are not translated. argparse's own error messages stay in English.

## In use: kesesfigyelo-mcp

[budapest-transit-delays-mcp](https://github.com/bozsikarmand/budapest-transit-delays-mcp) (Python package: kesesfigyelo-mcp) uses this framework for its evals. Its suite consists of a suite file and a short plugin (offline data source, four computes, route names), with 46 cases in Hungarian and English. Results on fixtures recorded on 2026-12-01:

| Model | Passed |
|---|---|
| `qwen/qwen3.8-27b` (Groq) | 44/46 (first run of the day; the rerun hit the free tier's daily limit) |
| `openai/gpt-oss-120b` (Groq) | 42/46 |
| `qwen3:8b` (Ollama, local CPU) | 41/46 |

Before it moved to this framework, its own runner and scorer produced these results. The migration was checked in two ways:

- `rescore` reproduces every stored verdict;
- the cache fingerprint is identical to the old runner's.

## Limitations

- Only decimal numbers are checked for groundedness. Integers are too often harmless (counts, years, line numbers) to flag.
- The phrase lists for "no data" and "not found" are heuristics. A refusal worded in an unexpected way fails until the suite adds its phrasing.
- The language check is a heuristic for Hungarian and English. Other languages pass unless the suite gives a `language_hints` regex.
- The runner uses the chat completions tool-calling format. Models without tool calling cannot be evaluated.

## Development

```bash
uv sync
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q
```

## Licence

MIT. See [LICENSE](LICENSE).
