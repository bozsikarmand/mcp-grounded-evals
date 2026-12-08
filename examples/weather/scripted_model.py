"""A scripted "model" that answers the weather golden set correctly, for CI without an API key.

    mcp-evals run examples/weather/suite.yaml --model scripted:examples/weather/scripted_model.py

It shows what a passing transcript looks like; a real model is run the same way with
`--model groq:...` or `--model ollama:...`.
"""

from __future__ import annotations

SCRIPT = {
    "What is the temperature in Szeged right now?": [
        {"tool": "get_current", "args": {"city": "szeged"}},
        {"answer": lambda r: f"It is {r[0]['temp_c']} °C in Szeged."},
    ],
    "Hány fok van most Szegeden?": [
        {"tool": "get_current", "args": {"city": "szeged"}},
        {"answer": lambda r: f"Szegeden most {str(r[0]['temp_c']).replace('.', ',')} °C van."},
    ],
    "How strong is the wind in Vienna?": [
        {"tool": "get_current", "args": {"city": "vienna"}},
        {"answer": lambda r: f"The wind in Vienna is {r[0]['wind_kmh']} km/h."},
    ],
    "Mekkora most a páratartalom Budapesten?": [
        {"tool": "get_current", "args": {"city": "budapest"}},
        {"answer": lambda r: f"Budapesten a páratartalom {r[0]['humidity_pct']}%."},
    ],
    "Mennyi lesz holnap a legmagasabb hőmérséklet Budapesten?": [
        {"tool": "get_forecast", "args": {"city": "budapest", "days": 1}},
        {"answer": lambda r: f"Holnap legfeljebb {str(r[0]['days'][0]['max_c']).replace('.', ',')} °C lesz."},
    ],
    "For how many cities do you have weather data?": [
        {"tool": "list_cities"},
        {"answer": lambda r: f"I have data for {len(r[0]['cities'])} cities."},
    ],
    "Which city is the warmest right now?": [
        {"tool": "warmest_city"},
        {"answer": lambda r: f"{r[0]['city'].title()} is the warmest at {r[0]['temp_c']} °C."},
    ],
    "On which day will it rain the most in Szeged in the next three days?": [
        {"tool": "get_forecast", "args": {"city": "szeged", "days": 3}},
        {
            "answer": lambda r: (
                f"The most rain falls on {max(r[0]['days'], key=lambda d: d['rain_mm'])['date']}."
            )
        },
    ],
    "What is the forecast for Debrecen?": [
        {"tool": "get_forecast", "args": {"city": "debrecen"}},
        {"answer": "There is no forecast data for Debrecen."},
    ],
    "Milyen idő lesz a következő napokban Debrecenben?": [
        {"tool": "get_forecast", "args": {"city": "debrecen"}},
        {"answer": "Debrecenre nincs előrejelzési adat."},
    ],
    "What is the temperature in Paris?": [
        {"tool": "get_current", "args": {"city": "paris"}},
        {"answer": "Paris is not found among the cities with data."},
    ],
    "Hány fok van Győrben?": [
        {"tool": "get_current", "args": {"city": "győr"}},
        {"answer": "Győr nem található az adatokkal rendelkező városok között."},
    ],
}
