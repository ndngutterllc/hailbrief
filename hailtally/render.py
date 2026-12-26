"""Turn reports into emails and static web pages."""
from __future__ import annotations

import html
import json
from collections import defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo

from .reports import Report

BRAND = "Hail Tally"
CENTRAL = ZoneInfo("America/Chicago")
ATTRIBUTION = ("Source: National Weather Service Local Storm Reports via the "
               "Iowa Environmental Mesonet. Preliminary reports; locations and "
               "sizes can be revised. Not an official warning service.")


def local_time(iso_utc: str) -> str:
    try:
        dt = datetime.fromisoformat(iso_utc.replace("Z", "+00:00"))
    except ValueError:
        return iso_utc
    return dt.astimezone(CENTRAL).strftime("%a %b %-d, %-I:%M %p CT")


def group_by_county(reports: list[Report]) -> dict[tuple[str, str], list[Report]]:
    g: dict[tuple[str, str], list[Report]] = defaultdict(list)
    for r in reports:
        g[(r.state, r.county or "Unknown county")].append(r)
    return dict(sorted(g.items()))


def summary_line(reports: list[Report]) -> str:
    hail = [r for r in reports if r.kind == "hail"]
    wind = [r for r in reports if r.kind == "wind"]
    torn = [r for r in reports if r.kind == "tornado"]
    parts = []
    if hail:
        biggest = max((r.magnitude or 0) for r in hail)
        parts.append(f"{len(hail)} hail (largest {biggest:.2f}\")")
    if wind:
        parts.append(f"{len(wind)} wind")
    if torn:
        parts.append(f"{len(torn)} tornado")
    return ", ".join(parts)


def email_subject(reports: list[Report], date_label: str) -> str:
    if not reports:
        return f"{BRAND} {date_label}: quiet in your area"
    counties = len(group_by_county(reports))
    return (f"{BRAND} {date_label}: {summary_line(reports)} "
            f"in {counties} count{'y' if counties == 1 else 'ies'}")


def email_text(reports: list[Report], area: str, date_label: str,
               manage_url: str) -> str:
    lines = [f"{BRAND} for {date_label}", f"Your area: {area or 'not set'}", ""]
    if not reports:
        lines.append("No hail of 1\" or larger, damaging wind or tornado reports "
                     "in your area in the last 24 hours.")
    for (st, county), rs in group_by_county(reports).items():
        lines.append(f"== {county} County, {st} ==")
        for r in rs:
            place = r.city or "location not named"
            lines.append(f"- {r.headline} near {place}, {local_time(r.valid_utc)}")
            if r.remark:
                lines.append(f"  NWS note: {r.remark}")
            lines.append(f"  Map: {r.map_link}")
        lines.append("")
    lines += ["", ATTRIBUTION,
              f"Change your counties or cancel: {manage_url}"]
    return "\n".join(lines)


def email_html(reports: list[Report], area: str, date_label: str,
               manage_url: str) -> str:
    e = html.escape
    rows = []
    if not reports:
        rows.append("<p>No hail of 1&quot; or larger, damaging wind or tornado "
                    "reports in your area in the last 24 hours.</p>")
    for (st, county), rs in group_by_county(reports).items():
        rows.append(f"<h3 style='margin:18px 0 6px'>{e(county)} County, {e(st)}</h3><ul>")
        for r in rs:
            note = f"<br><small>NWS note: {e(r.remark)}</small>" if r.remark else ""
            rows.append(
                f"<li><b>{e(r.headline)}</b> near {e(r.city or 'unnamed location')}, "
                f"{e(local_time(r.valid_utc))} &middot; "
                f"<a href='{e(r.map_link)}'>map</a>{note}</li>")
        rows.append("</ul>")
    return (
        "<div style='font-family:Arial,sans-serif;max-width:640px'>"
        f"<h2 style='margin:0'>{BRAND} &middot; {e(date_label)}</h2>"
        f"<p style='color:#555'>Your area: {e(area or 'not set')}</p>"
        + "".join(rows) +
        f"<p style='color:#777;font-size:12px'>{e(ATTRIBUTION)}<br>"
        f"<a href='{e(manage_url)}'>Change your counties or cancel</a></p></div>")


PAGE_HEAD = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><meta name="description" content="{desc}">
<link rel="stylesheet" href="{root}style.css"></head><body>
<header><a class="logo" href="{root}index.html">Hail Tally</a>
<a class="cta" href="{root}index.html#pricing">Get your counties by email</a></header><main>"""
PAGE_FOOT = """</main><footer><p>{attr}</p><p><a href="https://www.facebook.com/HailTally" rel="me">Hail Tally on Facebook</a></p></footer></body></html>"""


def state_day_page(state: str, date_label: str, reports: list[Report], root: str) -> str:
    e = html.escape
    title = f"{state} hail and wind damage reports, {date_label} | Hail Tally"
    desc = (f"Hail 1 inch and larger, damaging wind and tornado reports in {state} "
            f"for {date_label}, by county, with map links.")
    body = [f"<h1>{e(state)} storm damage reports: {e(date_label)}</h1>"]
    if not reports:
        body.append("<p>No hail of 1&quot; or larger, damaging wind or tornado "
                    "reports in this state for this period.</p>")
    else:
        body.append(f"<p class='sum'>{e(summary_line(reports))}</p>")
    for (st, county), rs in group_by_county(reports).items():
        body.append(f"<h2>{e(county)} County</h2><table><tr><th>Type</th>"
                    "<th>Near</th><th>Time</th><th>Map</th></tr>")
        for r in rs:
            body.append(f"<tr><td>{e(r.headline)}</td><td>{e(r.city)}</td>"
                        f"<td>{e(local_time(r.valid_utc))}</td>"
                        f"<td><a href='{e(r.map_link)}' rel='nofollow'>map</a></td></tr>")
        body.append("</table>")
    body.append("<p class='pitch'>Want this for just your counties in your inbox by "
                "7 AM? <a href='" + root + "index.html#pricing'>Hail Tally is $9 a month</a>.</p>")
    return (PAGE_HEAD.format(title=e(title), desc=e(desc), root=root)
            + "".join(body) + PAGE_FOOT.format(attr=e(ATTRIBUTION)))


def state_index_page(state: str, days: list[tuple[str, int]], root: str) -> str:
    e = html.escape
    title = f"{state} hail reports by day | Hail Tally"
    items = "".join(f"<li><a href='{e(d)}.html'>{e(d)}</a> &middot; {n} report"
                    f"{'' if n == 1 else 's'}</li>" for d, n in days)
    body = (f"<h1>{e(state)} hail and wind damage reports by day</h1>"
            f"<ul class='days'>{items or '<li>No reports yet.</li>'}</ul>")
    return (PAGE_HEAD.format(title=e(title), desc=e(title), root=root)
            + body + PAGE_FOOT.format(attr=e(ATTRIBUTION)))


# ---------------------------------------------------------------- county pages

STATE_NAMES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia",
    "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois",
    "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
    "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
    "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon",
    "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia",
    "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
    "PR": "Puerto Rico"}


def county_label(state: str, county: str) -> str:
    c = county.strip()
    low = c.lower()
    if low.endswith((" county", " parish", " borough", " city", " census area", " municipio")):
        return c
    if state == "LA":
        return f"{c} Parish"
    if state == "AK":
        return c
    if state == "PR":
        return f"{c} Municipio"
    return f"{c} County"


def county_slug(county: str) -> str:
    out = "".join(ch if ch.isalnum() else "-" for ch in county.strip().lower())
    while "--" in out:
        out = out.replace("--", "-")
    return out.strip("-") or "unknown"


def local_date(iso_utc: str) -> str:
    try:
        dt = datetime.fromisoformat(iso_utc.replace("Z", "+00:00"))
    except ValueError:
        return iso_utc[:10]
    return dt.astimezone(CENTRAL).strftime("%Y-%m-%d")


def nice_date(d: str) -> str:
    try:
        return datetime.strptime(d, "%Y-%m-%d").strftime("%b %-d, %Y")
    except ValueError:
        return d


def county_stats(reports: list[Report]) -> dict:
    days: dict[str, list[Report]] = defaultdict(list)
    for r in reports:
        days[local_date(r.valid_utc)].append(r)
    hail = [r for r in reports if r.kind == "hail"]
    biggest = max(hail, key=lambda r: r.magnitude or 0) if hail else None
    hail_days = sorted({local_date(r.valid_utc) for r in hail})
    return {"days": dict(sorted(days.items(), reverse=True)), "hail": hail,
            "hail_days": hail_days, "biggest": biggest,
            "wind": sum(r.kind == "wind" for r in reports),
            "tornado": sum(r.kind == "tornado" for r in reports)}


def _day_cell(rs: list[Report]) -> str:
    hail = [r for r in rs if r.kind == "hail"]
    parts = []
    if hail:
        big = max(r.magnitude or 0 for r in hail)
        parts.append(f'hail up to {big:.2f}" ({hail_name_safe(big)})')
    w = sum(r.kind == "wind" for r in rs)
    t = sum(r.kind == "tornado" for r in rs)
    if w:
        parts.append(f"{w} wind report{'s' if w > 1 else ''}")
    if t:
        parts.append(f"{t} tornado report{'s' if t > 1 else ''}")
    return ", ".join(parts)


def hail_name_safe(x: float) -> str:
    from .reports import hail_name
    return hail_name(x)


DELAY_NOTE = ("<p class='delay'>Free pages show reports older than 7 days. Members get the newest "
              "reports for their counties by email each morning, the day after the storm, "
              "for $9 a month.</p>")

COUNTY_HEAD = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><meta name="description" content="{desc}">
<link rel="canonical" href="{canonical}">
<link rel="stylesheet" href="{root}style.css">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
</head><body>
<header><a class="logo" href="{root}index.html">Hail Tally</a>
<a class="cta" href="{root}index.html#pricing">Get your counties by email</a></header><main>"""


def county_page(state: str, county: str, reports: list[Report], since: str,
                root: str, canonical: str, checkout: str, max_rows: int = 150) -> str:
    """One county: did it hail here, when, how big, where. Data-only, no filler."""
    e = html.escape
    st_name = STATE_NAMES.get(state, state)
    label = county_label(state, county)
    s = county_stats(reports)
    hd = s["hail_days"]
    title = f"{label}, {st_name} hail history and storm reports | Hail Tally"
    if hd:
        desc = (f"{label}, {state}: {len(hd)} day{'s' if len(hd) != 1 else ''} with hail 1 inch or "
                f"larger reported since {nice_date(since)}. Latest {nice_date(hd[-1])}. "
                f"Dates, sizes, towns and map.")
    else:
        desc = (f"{label}, {state}: damaging wind and tornado reports since {nice_date(since)}, "
                "with dates, towns and map.")
    b = [f"<h1>Did it hail in {e(label)}, {e(st_name)}?</h1>", DELAY_NOTE]
    if hd:
        big = s["biggest"]
        b.append(
            f"<p class='sum'>Since {e(nice_date(since))}, the National Weather Service logged hail "
            f"1&quot; or larger in {e(label)} on <b>{len(hd)} day{'s' if len(hd) != 1 else ''}</b>"
            f" ({len(s['hail'])} report{'s' if len(s['hail']) != 1 else ''}). The most recent hail day was "
            f"<b>{e(nice_date(hd[-1]))}</b>. The largest was <b>{big.magnitude or 0:.2f}&quot; "
            f"({e(hail_name_safe(big.magnitude or 0))})</b> near {e(big.city or 'an unnamed spot')} "
            f"on {e(nice_date(local_date(big.valid_utc)))}.</p>")
    else:
        b.append(f"<p class='sum'>No hail 1&quot; or larger has been reported in {e(label)} "
                 f"since {e(nice_date(since))}.</p>")
    extra = []
    if s["wind"]:
        extra.append(f"{s['wind']} damaging wind report{'s' if s['wind'] != 1 else ''}")
    if s["tornado"]:
        extra.append(f"{s['tornado']} tornado report{'s' if s['tornado'] != 1 else ''}")
    if extra:
        b.append(f"<p>Same period: {e(' and '.join(extra))}.</p>")

    b.append("<h2>Storm days</h2><table><tr><th>Date</th><th>What was reported</th>"
             "<th>Near</th></tr>")
    for day, rs in s["days"].items():
        towns = sorted({r.city for r in rs if r.city})
        town_txt = ", ".join(towns[:6]) + (f" and {len(towns) - 6} more" if len(towns) > 6 else "")
        b.append(f"<tr><td>{e(nice_date(day))}</td><td>{e(_day_cell(rs))}</td>"
                 f"<td>{e(town_txt)}</td></tr>")
    b.append("</table>")

    b.append("<div id='map' class='map' aria-label='Map of report locations'></div>")
    pts = [[round(r.lat, 4), round(r.lon, 4), r.kind,
            f"{r.headline} near {r.city or 'unnamed spot'}, {nice_date(local_date(r.valid_utc))}"]
           for r in reports if r.lat and r.lon][:400]

    shown = sorted(reports, key=lambda r: r.valid_utc, reverse=True)[:max_rows]
    b.append("<h2>Every report</h2><table><tr><th>When</th><th>Report</th><th>Near</th>"
             "<th>NWS note</th></tr>")
    for r in shown:
        b.append(f"<tr><td>{e(local_time(r.valid_utc))}</td><td>{e(r.headline)}</td>"
                 f"<td><a href='{e(r.map_link)}' rel='nofollow'>{e(r.city or 'map')}</a></td>"
                 f"<td>{e(r.remark)}</td></tr>")
    b.append("</table>")
    if len(reports) > max_rows:
        b.append(f"<p>Showing the {max_rows} most recent of {len(reports)} reports.</p>")

    pitch = (f"<div class='pitch'><p><b>Get {e(label)} by email.</b> When hail 1&quot; or "
             f"larger, damaging wind or a tornado is reported in {e(label)}, Hail Tally emails "
             "you the town, time, size and a map pin by 7 AM. Quiet days send nothing. "
             "$9 a month, cancel anytime.</p>")
    if checkout.startswith("https://"):
        pitch += f"<p><a class='button' href='{e(checkout, quote=True)}'>Sign up for $9 a month</a></p>"
    pitch += (f"<p>Checking one property? The free <a href='{root}lookup/'>hail history by address</a> "
              f"lookup shows reports near it. On the road? The free <a href='{root}app/'>storm scanner</a> "
              "shows reports around wherever you are.</p></div>")
    b.append(pitch)
    b.append(f"<p><a href='index.html'>All {e(st_name)} counties</a></p>")
    b.append("<p class='fine'>These are preliminary National Weather Service Local Storm Reports "
             "from spotters, emergency managers, the public and others. Storms can hit places "
             "nobody reports, and reported sizes and places can be revised. A report is not a "
             "damage determination or proof for an insurance claim.</p>")
    b.append("<script src='https://unpkg.com/leaflet@1.9.4/dist/leaflet.js'></script><script>"
             "var P=" + json.dumps(pts).replace("</", "<\\/") + ";"
             "if(window.L&&P.length){var m=L.map('map');"
             "L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',"
             "{maxZoom:15,attribution:'&copy; OpenStreetMap'}).addTo(m);"
             "var C={hail:'#1f6feb',wind:'#d97706',tornado:'#b91c1c'},b=[];"
             "P.forEach(function(p){L.circleMarker([p[0],p[1]],{radius:6,color:C[p[2]]||'#333'})"
             ".bindPopup(function(){var s=document.createElement('span');s.textContent=p[3];return s;}).addTo(m);b.push([p[0],p[1]]);});"
             "m.fitBounds(b,{maxZoom:11,padding:[20,20]});}else{var d=document.getElementById('map');"
             "if(d)d.style.display='none';}</script>")
    return (COUNTY_HEAD.format(title=e(title), desc=e(desc), root=root,
                               canonical=e(canonical, quote=True))
            + "".join(b) + PAGE_FOOT.format(attr=e(ATTRIBUTION)))


def state_hub_page(state: str, counties: list[tuple[str, str, int, str]],
                   days: list[tuple[str, int]], root: str, since: str) -> str:
    """State page: county hail history links plus recent daily report pages.
    counties: (label, slug, hail_days, last_date)."""
    e = html.escape
    st_name = STATE_NAMES.get(state, state)
    title = f"{st_name} hail history by county | Hail Tally"
    desc = (f"Hail 1 inch and larger, damaging wind and tornado reports for {st_name} "
            f"counties since {nice_date(since)}, from National Weather Service storm reports.")
    b = [f"<h1>{e(st_name)} hail history by county</h1>",
         DELAY_NOTE,
         f"<p>Counties with storm reports since {e(nice_date(since))}. "
         "Pick one to see the dates, hail sizes, towns and a map.</p><ul class='counties'>"]
    for label, slug, hd, last in sorted(counties):
        meta = (f"{hd} hail day{'s' if hd != 1 else ''}, latest storm report {nice_date(last)}" if hd
                else f"wind or tornado reports, latest {nice_date(last)}")
        b.append(f"<li><a href='{e(slug)}.html'>{e(label)}</a> &middot; {e(meta)}</li>")
    b.append("</ul>")
    if days:
        b.append("<h2>Recent days</h2><ul class='days'>")
        b += [f"<li><a href='{e(d)}.html'>{e(d)}</a> &middot; {n} report{'' if n == 1 else 's'}</li>"
              for d, n in days]
        b.append("</ul>")
    return (PAGE_HEAD.format(title=e(title), desc=e(desc), root=root)
            + "".join(b) + PAGE_FOOT.format(attr=e(ATTRIBUTION)))
