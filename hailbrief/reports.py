"""Fetch and normalize NWS Local Storm Reports (LSRs).

Source: Iowa Environmental Mesonet (IEM) GeoJSON LSR service, which republishes
National Weather Service Local Storm Reports. NWS data is public domain; IEM
states its services may be used "for any lawful purpose".

Endpoint: https://mesonet.agron.iastate.edu/geojson/lsr.py
Parameters used: sts, ets (UTC, ISO 8601), states (comma list).

NOTE: the exact property names below were written from the documented IEM
format and checked only against a hand-made fixture. The first live run must
confirm them (see records/operating-procedures.md, "First live run").
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone

IEM_LSR_URL = "https://mesonet.agron.iastate.edu/geojson/lsr.py"
USER_AGENT = "HailBrief/0.1 (daily storm report digest)"

# Thresholds for a report to count as "roof-relevant".
HAIL_MIN_INCHES = 1.0      # quarter size; common threshold for shingle damage
WIND_GUST_MIN_MPH = 58.0   # NWS severe thunderstorm wind threshold
HIGH_WIND_MIN_MPH = 70.0   # non-thunderstorm gusts (winter wind events, mountain sensors)
US_STATES = set("""AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN
MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY PR""".split())


@dataclass
class Report:
    kind: str            # "hail" | "wind" | "tornado"
    valid_utc: str       # ISO 8601, UTC
    magnitude: float | None
    unit: str
    city: str
    county: str
    state: str
    lat: float
    lon: float
    remark: str
    source: str
    wfo: str

    def to_dict(self) -> dict:
        return asdict(self)

    @property
    def headline(self) -> str:
        if self.kind == "hail":
            size = f'{self.magnitude:.2f}" hail' if self.magnitude else "Hail"
            return f"{size} ({hail_name(self.magnitude)})" if self.magnitude else size
        if self.kind == "tornado":
            return "Tornado"
        if self.magnitude:
            return f"Wind {self.magnitude:.0f} mph"
        return "Wind damage"

    @property
    def map_link(self) -> str:
        return f"https://www.google.com/maps?q={self.lat:.4f},{self.lon:.4f}"


def hail_name(inches: float | None) -> str:
    if not inches:
        return "size unknown"
    table = [(4.5, "softball"), (4.0, "grapefruit"), (2.75, "baseball"),
             (2.5, "tennis ball"), (1.75, "golf ball"), (1.5, "ping pong ball"),
             (1.25, "half dollar"), (1.0, "quarter"), (0.88, "nickel"),
             (0.75, "penny")]
    for size, name in table:
        if inches >= size:
            return name
    return "small"


def classify(props: dict) -> str | None:
    """Map an IEM/NWS LSR to hail | wind | tornado, or None to skip."""
    code = (props.get("type") or "").upper()
    text = (props.get("typetext") or "").upper()
    if code == "H" or text == "HAIL":
        return "hail"
    if code == "T" or "TORNADO" in text:
        return "tornado"
    if code in ("G", "D") or text.startswith("TSTM WND") or text in (
            "NON-TSTM WND GST", "NON-TSTM WND DMG", "HIGH SUST WINDS"):
        return "wind"
    return None


def is_roof_relevant(r: Report, raw_text: str = "") -> bool:
    if r.kind == "tornado":
        return True
    if r.kind == "hail":
        return (r.magnitude or 0) >= HAIL_MIN_INCHES
    if r.kind == "wind":
        t = raw_text.upper()
        if "DMG" in t:
            return True  # damage report, magnitude often blank
        floor = WIND_GUST_MIN_MPH if t.startswith("TSTM") else HIGH_WIND_MIN_MPH
        return (r.magnitude or 0) >= floor
    return False


def _f(v, default=None):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def parse_geojson(doc: dict) -> list[Report]:
    out: list[Report] = []
    for feat in doc.get("features", []):
        p = feat.get("properties") or {}
        kind = classify(p)
        if not kind:
            continue
        geom = (feat.get("geometry") or {}).get("coordinates") or [None, None]
        lat = _f(p.get("lat"), _f(geom[1], 0.0))
        lon = _f(p.get("lon"), _f(geom[0], 0.0))
        r = Report(
            kind=kind,
            valid_utc=str(p.get("valid") or ""),
            magnitude=_f(p.get("magnitude")),
            unit=str(p.get("unit") or ""),
            city=str(p.get("city") or "").strip(),
            county=str(p.get("county") or "").strip(),
            state=str(p.get("state") or "").strip().upper(),
            lat=lat or 0.0,
            lon=lon or 0.0,
            remark=str(p.get("remark") or "").strip(),
            source=str(p.get("source") or "").strip(),
            wfo=str(p.get("wfo") or "").strip(),
        )
        if r.state not in US_STATES:  # marine zones (AN, LS, ...) and the like
            continue
        if is_roof_relevant(r, str(p.get("typetext") or "")):
            out.append(r)
    return dedupe(out)


def dedupe(reports: list[Report]) -> list[Report]:
    """Keep one measured gust per place (the strongest); keep every other report."""
    best: dict[tuple, Report] = {}
    rest: list[Report] = []
    for r in reports:
        if r.kind == "wind" and r.magnitude is not None:
            k = (r.state, r.county, r.city)
            if k not in best or (r.magnitude or 0) > (best[k].magnitude or 0):
                best[k] = r
        else:
            rest.append(r)
    out = rest + list(best.values())
    out.sort(key=lambda r: (r.state, r.county, r.valid_utc))
    return out


def fetch_reports(end: datetime | None = None, hours: int = 24,
                  states: list[str] | None = None, timeout: int = 60) -> list[Report]:
    end = end or datetime.now(timezone.utc)
    start = end - timedelta(hours=hours)
    q = {"sts": start.strftime("%Y-%m-%dT%H:%MZ"),
         "ets": end.strftime("%Y-%m-%dT%H:%MZ")}
    if states:
        q["states"] = ",".join(sorted(set(s.upper() for s in states)))
    url = IEM_LSR_URL + "?" + urllib.parse.urlencode(q)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return parse_geojson(json.load(resp))


def county_key(state: str, county: str) -> tuple[str, str]:
    c = county.strip().lower()
    for suffix in (" county", " parish", " co."):
        if c.endswith(suffix):
            c = c[: -len(suffix)]
    return state.strip().upper(), c.strip()
