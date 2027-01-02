"""Publish only source-attributed public observations. No keys or AI calls."""
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import json
import math
import re

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    "BRENT": ("https://www.eia.gov/dnav/pet/hist/rbrteD.htm", "USD/barrel"),
    "NATGAS_US": ("https://www.eia.gov/dnav/ng/hist/RNGWHHDD.htm", "USD/MMBtu"),
}
MONTHS = dict(zip("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), range(1, 13)))

class Rows(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows, self.row, self.cell = [], None, None
    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row, self.cell = [], None
        elif tag in ("td", "th") and self.row is not None:
            self.cell = []
    def handle_data(self, text):
        if self.cell is not None:
            self.cell.append(text)
    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None:
            self.row.append(" ".join("".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            self.rows.append(self.row)
            self.row, self.cell = None, None

def parse_daily(html, today):
    parser = Rows()
    parser.feed(html)
    observations = {}
    for row in parser.rows:
        if len(row) != 6:
            continue
        m = re.fullmatch(r"(\d{4})\s+([A-Z][a-z]{2})\s*-\s*(\d{1,2})\s+to\s+([A-Z][a-z]{2})\s*-\s*(\d{1,2})", row[0])
        if not m:
            continue
        year, month, day, end_month, end_day = m.groups()
        try:
            start = date(int(year), MONTHS[month], int(day))
        except (ValueError, KeyError):
            continue
        end = start + timedelta(days=4)
        if start.weekday() != 0 or end.month != MONTHS.get(end_month) or end.day != int(end_day):
            continue
        for i, raw in enumerate(row[1:]):
            d = start + timedelta(days=i)
            if d > today or d < today - timedelta(days=180):
                continue
            try:
                value = float(raw.replace(",", ""))
            except ValueError:
                continue
            if math.isfinite(value) and value > 0:
                observations[d.isoformat()] = value
    if len(observations) < 2:
        raise ValueError("No usable daily time series")
    return [{"date": key, "value": observations[key]} for key in sorted(observations)]

def fetch(url, today):
    request = Request(url, headers={"User-Agent": "FutureInvestingPublicFeed/1.0"})
    with urlopen(request, timeout=30) as response:
        return parse_daily(response.read(8_000_000).decode("utf-8", errors="replace"), today)

def timestamp():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def valid_day(value, today):
    return isinstance(value, str) and date.fromisoformat(value).isoformat() == value and date.fromisoformat(value) <= today

def research_notes(path, today):
    notes = json.loads(path.read_text())
    if not isinstance(notes, list) or len(notes) > 200:
        raise ValueError("Invalid research list")
    seen = set()
    for row in notes:
        symbol, note = row["symbol"], row["note"]
        if not re.fullmatch(r"[A-Z0-9._-]{1,24}", symbol) or symbol in seen:
            raise ValueError("Invalid or duplicate research symbol")
        seen.add(symbol)
        if not valid_day(note["as_of"], today) or not valid_day(row["updated_at"], today):
            raise ValueError("Invalid research date")
        if set(note) != {"as_of", "headline", "facts", "thesis", "risk", "sources"}:
            raise ValueError("Unexpected research fields")
        for k in ("headline", "thesis", "risk"):
            if not isinstance(note[k], str) or not 0 < len(note[k]) <= 2000:
                raise ValueError("Invalid text")
        facts = note["facts"]
        if not isinstance(facts, dict) or not 1 <= len(facts) <= 20 or any(not isinstance(v, str) or len(v)>500 for v in facts.values()):
            raise ValueError("Invalid facts")
        if not isinstance(note["sources"], list) or not 1 <= len(note["sources"]) <= 3:
            raise ValueError("Invalid sources")
        for source in note["sources"]:
            if not source["url"].startswith("https://") or not valid_day(source["date"], today) or not source["name"]:
                raise ValueError("Invalid source")
    return notes

def run():
    path = ROOT / "data/latest.json"
    previous = json.loads(path.read_text())
    responses = dict(previous["responses"])
    now = timestamp()
    today = datetime.now(timezone.utc).date()
    notes = research_notes(ROOT / "data/research.json", today)
    errors = []
    for symbol, (url, unit) in SOURCES.items():
        try:
            rows = fetch(url, today)
            prior = responses.get(symbol, {}).get("payload", {}).get("data", [])
            if prior and rows[-1]["date"] < prior[-1]["date"]:
                raise ValueError("Older series rejected")
            if rows != prior:
                responses[symbol] = {"source_url": url, "fetched_at": now,
                                     "unit": unit, "payload": {"data": rows}}
            print(symbol, rows[-1]["date"], len(rows), "observations")
        except Exception as exc:
            errors.append(symbol)
            failure = f"HTTP {exc.code}" if isinstance(exc, HTTPError) else type(exc).__name__
            print(symbol, failure, "- last good data preserved")
    if responses != previous["responses"] or notes != previous.get("research", []):
        snapshot = {"schema":1, "kind":"RESEARCH_SNAPSHOT", "published_at":now,
                    "source":"Official EIA observations and primary-source research",
                    "production_scores":False, "responses":responses, "research":notes}
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2, allow_nan=False)+"\n")
        temp.replace(path)
    if errors:
        raise SystemExit("Source refresh incomplete: " + ", ".join(errors))

if __name__ == "__main__":
    run()
