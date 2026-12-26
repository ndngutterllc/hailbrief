"""Turn reports into emails and static web pages."""
from __future__ import annotations

import html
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
PAGE_FOOT = """</main><footer><p>{attr}</p></footer></body></html>"""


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
