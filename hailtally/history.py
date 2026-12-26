"""Multi-year storm report history, for the free county pages.

Stored as one compact JSON file per year in data/history/, so the repo keeps a
plain-text record and the site build needs no network. `backfill` fills any
missing whole months from the IEM archive (one request per month, run once),
and `refresh` re-reads the last few days so late NWS reports and missed daily
runs get picked up.
"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from .reports import IEM_LSR_URL, USER_AGENT, Report, parse_geojson

REMARK_MAX = 200


def _fetch(start: datetime, end: datetime, timeout: int = 180) -> list[Report]:
    q = {"sts": start.strftime("%Y-%m-%dT%H:%MZ"), "ets": end.strftime("%Y-%m-%dT%H:%MZ")}
    url = IEM_LSR_URL + "?" + urllib.parse.urlencode(q)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        doc = json.load(resp)
    # parse_geojson dedupes measured gusts per place over the whole span; for a
    # month that would merge different days, so dedupe again day by day below.
    by_day: dict[str, list[dict]] = defaultdict(list)
    for f in doc.get("features", []):
        v = str((f.get("properties") or {}).get("valid") or "")[:10]
        by_day[v].append(f)
    out: list[Report] = []
    for feats in by_day.values():
        out += parse_geojson({"features": feats})
    return out


def compact(r: Report) -> dict:
    d = r.to_dict()
    d["remark"] = (d.get("remark") or "")[:REMARK_MAX]
    d.pop("unit", None)
    d.pop("wfo", None)
    return d


def load_year(hdir: Path, year: int) -> list[dict]:
    p = hdir / f"{year}.json"
    return json.loads(p.read_text()) if p.exists() else []


def save_year(hdir: Path, year: int, rows: list[dict]) -> None:
    hdir.mkdir(parents=True, exist_ok=True)
    rows.sort(key=lambda d: (d["valid_utc"], d["state"], d["county"]))
    (hdir / f"{year}.json").write_text(
        "[\n" + ",\n".join(json.dumps(d, separators=(",", ":")) for d in rows) + "\n]\n")


def _key(d: dict) -> tuple:
    return (d["kind"], d["valid_utc"], round(d["lat"], 3), round(d["lon"], 3))


def merge(hdir: Path, reports: list[Report] | list[dict]) -> int:
    """Add reports to the yearly files; returns how many were new."""
    by_year: dict[int, list[dict]] = defaultdict(list)
    for r in reports:
        d = r if isinstance(r, dict) else compact(r)
        if d.get("valid_utc"):
            by_year[int(d["valid_utc"][:4])].append(d)
    added = 0
    for year, rows in by_year.items():
        have = load_year(hdir, year)
        seen = {_key(d) for d in have}
        for d in rows:
            if _key(d) not in seen:
                have.append(d)
                seen.add(_key(d))
                added += 1
        save_year(hdir, year, have)
    return added


def months_between(first: date, last: date) -> list[date]:
    out, m = [], date(first.year, first.month, 1)
    while m <= last:
        out.append(m)
        m = date(m.year + (m.month == 12), m.month % 12 + 1, 1)
    return out


def backfill(hdir: Path, years: int, today: date | None = None, pause: float = 2.0) -> int:
    """Fetch every whole month in the window that has not been fetched yet."""
    today = today or datetime.now(timezone.utc).date()
    done_file = hdir / "months-done.txt"
    done = set(done_file.read_text().split()) if done_file.exists() else set()
    first = date(today.year - years, today.month, 1)
    last_whole = date(today.year, today.month, 1) - timedelta(days=1)
    added = 0
    for m in months_between(first, last_whole):
        tag = m.strftime("%Y-%m")
        if tag in done:
            continue
        nxt = date(m.year + (m.month == 12), m.month % 12 + 1, 1)
        rows = _fetch(datetime(m.year, m.month, 1, tzinfo=timezone.utc),
                      datetime(nxt.year, nxt.month, 1, tzinfo=timezone.utc))
        added += merge(hdir, rows)
        done.add(tag)
        hdir.mkdir(parents=True, exist_ok=True)
        done_file.write_text("\n".join(sorted(done)) + "\n")
        print(f"history {tag}: {len(rows)} reports")
        time.sleep(pause)
    return added


def refresh(hdir: Path, days: int = 7) -> int:
    end = datetime.now(timezone.utc)
    return merge(hdir, _fetch(end - timedelta(days=days), end))


def load_window(hdir: Path, since: date) -> list[Report]:
    out = []
    for p in sorted(hdir.glob("*.json")):
        if int(p.stem) < since.year:
            continue
        for d in json.loads(p.read_text()):
            if d["valid_utc"][:10] >= since.isoformat():
                out.append(Report(unit="", wfo="", **d))
    return out
