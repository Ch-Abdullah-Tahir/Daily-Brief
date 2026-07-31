import json
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
import os

# ---------------------------------------------------------------
# CONFIG — you can hardcode values here, or set them as Lambda
# environment variables (Configuration > Environment variables)
# ---------------------------------------------------------------
CITY_NAME = os.environ.get("CITY_NAME", "Lahore")
LATITUDE = os.environ.get("LATITUDE", "31.5497")
LONGITUDE = os.environ.get("LONGITUDE", "74.3436")
NEWS_RSS_URL = os.environ.get("NEWS_RSS_URL", "http://feeds.bbci.co.uk/news/world/rss.xml")

# Add/edit deadlines here, or override via DEADLINES_JSON env var
DEADLINES = json.loads(os.environ.get(
    "DEADLINES_JSON",
    '[{"name": "Assignment Due", "date": "2026-08-15"}, '
    '{"name": "Semester Exam", "date": "2026-09-01"}]'
))

MAX_HEADLINES = 5

WEATHER_CODES = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Depositing rime fog", 51: "Light drizzle", 61: "Slight rain",
    63: "Moderate rain", 65: "Heavy rain", 71: "Slight snow", 73: "Moderate snow",
    80: "Rain showers", 95: "Thunderstorm",
}


def get_weather():
    """Free, no-API-key weather from Open-Meteo."""
    url = (
        f"https://api.open-meteo.com/v1/forecast?latitude={LATITUDE}"
        f"&longitude={LONGITUDE}&current=temperature_2m,weather_code,wind_speed_10m"
    )
    try:
        with urllib.request.urlopen(url, timeout=5) as resp:
            data = json.loads(resp.read().decode())
        current = data.get("current", {})
        return {
            "temp": current.get("temperature_2m"),
            "wind": current.get("wind_speed_10m"),
            "code": current.get("weather_code"),
        }
    except Exception as e:
        return {"error": str(e)}


def get_headlines():
    """Pulls top headlines from a public RSS feed (no API key needed)."""
    try:
        req = urllib.request.Request(NEWS_RSS_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            xml_data = resp.read()
        root = ET.fromstring(xml_data)
        items = root.findall(".//item")[:MAX_HEADLINES]
        headlines = []
        for item in items:
            title_el = item.find("title")
            link_el = item.find("link")
            headlines.append({
                "title": title_el.text if title_el is not None else "Untitled",
                "link": link_el.text if link_el is not None else "#",
            })
        return headlines
    except Exception as e:
        return [{"title": f"Could not load news ({e})", "link": "#"}]


def get_deadline_countdowns():
    today = datetime.now(timezone.utc).date()
    countdowns = []
    for d in DEADLINES:
        try:
            due = datetime.strptime(d["date"], "%Y-%m-%d").date()
            days_left = (due - today).days
            countdowns.append({"name": d["name"], "date": d["date"], "days_left": days_left})
        except Exception:
            continue
    return countdowns


def build_html(weather, headlines, countdowns):
    weather_desc = WEATHER_CODES.get(weather.get("code"), "Unknown")
    if "error" not in weather:
        weather_html = f"<p>{weather_desc}, {weather.get('temp')}&deg;C, wind {weather.get('wind')} km/h</p>"
    else:
        weather_html = f"<p>Weather unavailable: {weather['error']}</p>"

    headlines_html = "".join(
        f'<li><a href="{h["link"]}" target="_blank" rel="noopener">{h["title"]}</a></li>'
        for h in headlines
    )

    countdowns_html = "".join(
        f"<li><strong>{c['name']}</strong>: {c['days_left']} day(s) left ({c['date']})</li>"
        for c in countdowns
    )

    now = datetime.now(timezone.utc).strftime("%A, %d %B %Y — %H:%M UTC")

    return f"""<html>
<head>
  <meta charset="utf-8">
  <title>DailyBrief</title>
  <style>
    body {{ font-family: -apple-system, Arial, sans-serif; max-width: 700px; margin: 40px auto; padding: 0 20px; color: #222; }}
    h1 {{ margin-bottom: 0; }}
    .timestamp {{ color: #777; font-size: 0.9em; margin-top: 0; }}
    section {{ margin-top: 28px; }}
    h2 {{ font-size: 1.1em; border-bottom: 2px solid #eee; padding-bottom: 6px; }}
    li {{ margin-bottom: 6px; }}
    a {{ color: #0a5; text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
  </style>
</head>
<body>
  <h1>📋 DailyBrief — {CITY_NAME}</h1>
  <p class="timestamp">Generated {now}</p>

  <section>
    <h2>🌤️ Weather</h2>
    {weather_html}
  </section>

  <section>
    <h2>📰 Top Headlines</h2>
    <ul>{headlines_html}</ul>
  </section>

  <section>
    <h2>⏳ Deadlines</h2>
    <ul>{countdowns_html if countdowns_html else "<li>No deadlines configured.</li>"}</ul>
  </section>
</body>
</html>"""


def lambda_handler(event, context):
    weather = get_weather()
    headlines = get_headlines()
    countdowns = get_deadline_countdowns()
    html = build_html(weather, headlines, countdowns)

    return {
        "statusCode": 200,
        "headers": {"Content-Type": "text/html; charset=utf-8"},
        "body": html,
    }
