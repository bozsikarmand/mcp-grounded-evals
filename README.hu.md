[English](README.md) · **Magyar**

# mcp-grounded-evals

Determinisztikus mérőkeret (eval) MCP-szerverekhez. Egy modell a szerver eszközein keresztül válaszol egy rögzített kérdéssorra (golden set), és minden válaszát bíráló modell nélkül ellenőrizzük. Az ellenőrzések:

- a megfelelő eszközt hívta-e, a megfelelő argumentumokkal;
- a válaszban szereplő számok egyeznek-e a rögzített referenciaadatokkal;
- a válasz minden tizedes törtje egy eszköz kimenetéből származik-e (groundedness);
- kimondja-e, ha nincs adat, vagy ha a kérdezett dolog nem létezik;
- a kérdés nyelvén válaszol-e.

Modellként bármely OpenAI-kompatibilis végpont használható: a Groq ingyenes szintje, egy helyi Ollama, az OpenAI, az OpenRouter vagy a Gemini. Egy szkriptelt helyettesítő modell API-kulcs nélkül is lefuttatja a kérdéssort a CI-ban.

```bash
pip install mcp-grounded-evals
# a példa-kérdéssor a repóban van:
git clone https://github.com/bozsikarmand/mcp-grounded-evals && cd mcp-grounded-evals
mcp-evals validate examples/weather/suite.yaml
mcp-evals run examples/weather/suite.yaml --model ollama:qwen3:8b
```

## Miért

Az eszközhasználó ügynökök jól körülhatárolható, ellenőrizhető módokon hibáznak. Kihagyják az eszközt, és emlékezetből válaszolnak; rossz argumentumot adnak át; egy számot új számmá kerekítenek. Néha hihető értéket találnak ki, amikor az eszköz nem adott vissza semmit. Egy szabad szöveget pontozó LLM-bíró ezeket gyakran nem veszi észre, és futtatásonként mást mond. Ez a keret azt pontozza, ami pontosan pontozható: az eszközhívásokat, a számokat és az elutasításokat. Mivel minden ellenőrzés determinisztikus, egy elmentett átirat később ugyanazzal az eredménnyel újrapontozható.

A várt értékek nincsenek beégetve. Mindegyik egy útvonal a rögzített válaszokba, így az adatok újrafelvétele után is helyes marad a kérdéssor.

## Működés

```mermaid
flowchart LR
    G[golden.yaml<br/>kérdések + útvonalak] --> R[futtató]
    M[modell<br/>OpenAI-kompatibilis] <--> R
    R <--> S[MCP-szerver<br/>folyamaton belül, stdio vagy HTTP]
    R --> T[átirat<br/>válasz + eszközhívások]
    T --> SC[pontozó]
    D[referenciaadatok<br/>rögzített JSON] --> SC
    G --> SC
    SC --> O[results/*.json<br/>Markdown-jelentés]
```

1. A futtató csatlakozik a szerverhez, lekéri az eszközeit, és a szerver MCP-utasításaival együtt átadja őket a modellnek.
2. A modell legfeljebb `max_turns` körön át hívhat eszközöket, aztán válaszol.
3. A pontozó a választ és az eszközhívásokat az esethez és a referenciaadatokhoz méri.
4. A futások modellenként, esetenként és szerver-ujjlenyomatonként gyorsítótárba kerülnek. Ha a pontozó változik, vagy egy ingyenes szint korlátja félúton megállította a futást, az újrafuttatás a már megválaszolt esetekre nem költ tokent.

## Gyors kezdés

A repóban van egy példa: egy kis, offline időjárás-szerver 12 magyar és angol esettel.

```bash
git clone https://github.com/bozsikarmand/mcp-grounded-evals && cd mcp-grounded-evals
uv sync
uv run mcp-evals validate examples/weather/suite.yaml -v
uv run mcp-evals run examples/weather/suite.yaml --model scripted:examples/weather/scripted_model.py
uv run mcp-evals run examples/weather/suite.yaml --model ollama:qwen3:8b
GROQ_API_KEY=... uv run mcp-evals run examples/weather/suite.yaml --model groq:openai/gpt-oss-120b
```

### Példaeredmények

`mcp-evals report examples/weather/results/*.json` (2026-12-08):

| Modell | Megfelelt | Medián idő kérdésenként | Bukott esetek |
|---|---|---|---|
| `openai/gpt-oss-120b` (Groq) | 10/12 | 1 s | unknown-city-en, unknown-city-hu |
| `qwen3:8b` (Ollama, helyi CPU) | 10/12 | 48 s | unknown-city-en, unknown-city-hu |

Mindkét modell ugyanazon a két eseten, ugyanúgy bukik. Ha olyan városról kérdezik őket, amelyet a szerver nem ismer, azt mondják, hogy nincs adat, ahelyett hogy a város nem szerepel az adatok között. A magyar kérdésnél egyik sem hív eszközt a válasz előtt. Az átiratok az `examples/weather/results/` mappában vannak.

## A suite-fájl

```yaml
name: weather-demo
python_path: ["."]                 # itt van a szervermodul és a plugin importjai
server:
  python: weather_server:mcp       # folyamaton belüli FastMCP-objektum, vagy
  # command: [python, weather_server.py]   # stdio-szerver, vagy
  # url: http://localhost:8000/mcp         # futó HTTP-szerver
system_prompt: |
  You answer questions about the weather using the provided tools. ...
golden: golden.yaml
reference: data                    # a rögzített JSON-válaszok mappája
plugin: plugin.py                  # nem kötelező
fingerprint: [weather_server.py, data/*.json]   # ezek változása érvényteleníti a gyorsítótárat
max_turns: 6
```

Nem kötelező kulcsok:

| Kulcs | Szerepe |
|---|---|
| `fingerprint_exclude` | az ujjlenyomatból kihagyott fájlok |
| `cache_dir`, `results_dir` | alapértelmezés: `.cache` és `results` a suite-fájl mellett |
| `env_file` | API-kulcsokat tartalmazó `.env`-fájl; az exportált változó erősebb |
| `name_fields` | az esetek azon kulcsai, amelyek keresett neveket sorolnak fel (alapértelmezés: `names`) |
| `language_hints` | nyelvenként egy regex, amelyre az adott nyelvű válasznak illeszkednie kell |
| `phrases` | további „nincs adat” és „nem található” kifejezések vagy regexek nyelvenként |

## A kérdéssor (golden set)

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

Minden eset négy fajta valamelyike:

| Fajta | Akkor felel meg, ha a válasz |
|---|---|
| `fact` | tartalmazza az összes várt számot, a tűréshatáron belül |
| `lookup` | tartalmazza az összes várt nevet vagy szöveget |
| `no_data` | kimondja, hogy nincs adat (és nem talál ki számot) |
| `not_found` | kimondja, hogy a kérdezett dolog nem létezik |

### Útvonalak

Egy útvonal a referenciamappa egy fájljába mutat:

- `current.readings|0.temp_c` a `current.json` fájlt olvassa, azon belül a `["readings"][0]["temp_c"]` értéket;
- `line/3060.daily|-1.p90` a `line_3060.json` fájlt olvassa.

Egy tény (fact) finomíthatja az értéket:

- `where` + `field`: a lista első illeszkedő eleme, annak egy mezője;
- `compute`: származtatott szám. Beépített: `length`, `count_where` (`match`-csel), `count_truthy` (`key`-jel), `sum` és `ratio_pct` (`num`-mal és `den`-nel); plugin továbbiakat adhat hozzá;
- `transform`: átváltás. Beépített: `minutes`, `hours`, `round0`, `round1` és `percent`;
- `any_of`: több, egyformán helyes érték.

### Ellenőrzések

| Ellenőrzés | Akkor bukik, ha |
|---|---|
| `tools` | egy várt eszközt nem hívott meg (`expect_tools`: mindet; `expect_tools_any`: legalább egyet) |
| `args` | az eszköz egyetlen hívása sem kapta meg a megkövetelt argumentumértékeket (`require_args`) |
| `facts`, `lookup`, `refusal`, `not_found` | a válaszból hiányzik, amit az eset fajtája megkövetel (lásd a fenti táblázatot) |
| `grounded` | a válasz egy tizedes törtje sem az eszközök kimenetében, sem a kérdésben nem szerepel |
| `language` | a válasz nem a kérdés nyelvén van |

Egy eset akkor felel meg, ha minden ellenőrzése megfelel. A számokat tizedesvesszővel és -ponttal, valamint ezres tagolással is felismeri. A tényeknél a betűvel írt kis darabszámok („two”, „három”) is számítanak. A beépített kifejezések a magyart és az angolt fedik; más nyelvek a suite-fájlban adhatják meg a sajátjukat.

## Pluginok

A plugin egy Python-fájl, amely az alábbi nevek bármelyikét definiálhatja:

```python
COMPUTES = {"count_route": lambda raw, fact: float(sum(x["route"] == fact["route"] for x in raw))}
TRANSFORMS = {"fahrenheit": lambda c: round(c * 9 / 5 + 32, 1)}


def display_name(value, reference):  # hogyan jelenik meg egy keresett azonosító a válaszban
    return reference.load("routes")[value]["short"]


def evidence_args(case, tool):  # milyen argumentumokkal hívja a `validate` az eszközt
    return {"route": "3060"}


@contextmanager
def setup():  # pl. a szerver a rögzített adatokból dolgozzon
    server.set_api(offline_api())
    yield
```

## Parancsok

| Parancs | Mit csinál |
|---|---|
| `mcp-evals validate suite.yaml [-v]` | Feloldja az összes útvonalat, és ellenőrzi, hogy a várt szám megjelenik-e az eset által várt eszköz kimenetében. Hibaként jelzi azt az esetet, amelyen egyetlen modell sem mehetne át. |
| `mcp-evals run suite.yaml --model szolgáltató:modell` | Lefuttatja a kérdéssort. Kapcsolók: `--ids`, `--no-cache`, `--strict` (1-es kilépési kód, ha nem minden eset felel meg), `--base-url` bármely más végponthoz. |
| `mcp-evals rescore suite.yaml results/*.json` | A mentett átiratokat újrapontozza a jelenlegi pontozóval és kérdéssorral, és felsorolja, melyik eredmény változott. |
| `mcp-evals report results/*.json` | Markdown-táblázat a futások összevetéséhez, a bukott ellenőrzésekkel modellenként. |

Szolgáltatók: `groq`, `ollama`, `gemini`, `openai`, `openrouter`, valamint `scripted:útvonal.py`. A `--base-url` mellett a szolgáltató neve csak a kulcs környezeti változóját adja meg: `<SZOLGÁLTATÓ>_API_KEY`.

**Nyelv.** A súgó, a folyamat- és összesítő sorok, a `validate` problémái és a `report` táblázata angolul vagy magyarul jelennek meg: bármely parancsnál `--lang en|hu`. Enélkül magyar, ha az `LC_ALL`, az `LC_MESSAGES` vagy a `LANG` `hu`-val kezdődik, egyébként angol. Az eredményfájlok, az esetazonosítók, az ellenőrzések nevei, a `PASS`/`FAIL`/`ERROR` állapotszavak és mindaz, amit a modell lát, nem fordulnak le. Az argparse saját hibaüzenetei angolok maradnak.

## Éles használatban: kesesfigyelo-mcp

A [budapest-transit-delays-mcp](https://github.com/bozsikarmand/budapest-transit-delays-mcp) (Python-csomagként kesesfigyelo-mcp) ezzel a kerettel méri magát. A suite egy suite-fájlból és egy rövid pluginból áll (offline adatforrás, négy `compute`, vonalnevek), 46 magyar és angol esettel. Eredmények a 2026-12-01-én rögzített fixture-ökön:

| Modell | Megfelelt |
|---|---|
| `qwen/qwen3.8-27b` (Groq) | 44/46 (a nap első futása; az újrafuttatás elérte az ingyenes szint napi korlátját) |
| `openai/gpt-oss-120b` (Groq) | 42/46 |
| `qwen3:8b` (Ollama, helyi CPU) | 41/46 |

Ezeket az eredményeket a projekt még a saját futtatójával és pontozójával kapta, mielőtt erre a keretre állt át. Az átállást kétféleképpen ellenőriztem:

- a `rescore` minden tárolt eredményt reprodukál;
- a gyorsítótár ujjlenyomata megegyezik a régi futtatóéval.

## Korlátok

- A groundedness csak a tizedes törteket vizsgálja. Az egész számok túl gyakran ártalmatlanok (darabszám, évszám, vonalszám) ahhoz, hogy hibának számítsanak.
- A „nincs adat” és a „nem található” kifejezéslistái heurisztikák. Egy váratlanul megfogalmazott elutasítás addig bukik, amíg a suite fel nem veszi a megfogalmazását.
- A nyelvellenőrzés a magyarra és az angolra heurisztika. Más nyelvek átmennek, hacsak a suite nem ad meg `language_hints` regexet.
- A futtató a chat completions eszközhívási formátumát használja. Eszközhívást nem támogató modell nem mérhető.

## Fejlesztés

```bash
uv sync
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest -q
```

## Licenc

MIT. Lásd: [LICENSE](LICENSE).
