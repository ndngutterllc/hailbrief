"""Hail Tally command line.

  python -m hailtally daily  [--fixture F] [--subscribers-csv F] [--dry-run DIR]
  python -m hailtally site   [--data data] [--static site] [--out _site]
  python -m hailtally weekly [--sales-fixture F] [--subscribers-csv F]
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import math
import os
import shutil
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import history, render
from .reports import Report, fetch_reports, parse_geojson
from .subscribers import (Subscriber, from_csv, from_gumroad,
                          gumroad_sales_between)

ROOT = Path(__file__).resolve().parent.parent
MANAGE_URL = os.environ.get("MANAGE_URL", "https://app.gumroad.com/library")
INDEXNOW_KEY = "6c9686ac79d1c51837d3a8652522b1da"  # public by design: site/6c9686ac79d1c51837d3a8652522b1da.txt proves the site is ours
FREE_DELAY_DAYS = 7  # free pages and the scanner show nothing newer; members get it by email


def load_subscribers(csv_path: str | None) -> list[Subscriber]:
    if csv_path:
        return from_csv(csv_path)
    token = os.environ.get("GUMROAD_TOKEN")
    product = os.environ.get("GUMROAD_PRODUCT_ID") or "hailtally"
    if not token:
        raise SystemExit("No subscriber source: set GUMROAD_TOKEN, or pass --subscribers-csv")
    return from_gumroad(token, product)


def cmd_daily(a) -> None:
    end = datetime.fromisoformat(a.end) if a.end else datetime.now(timezone.utc)
    if a.fixture:
        reports = parse_geojson(json.loads(Path(a.fixture).read_text()))
    else:
        reports = fetch_reports(end=end)
    date_label = end.astimezone(render.CENTRAL).strftime("%Y-%m-%d")
    data_dir = Path(a.data)
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / f"{date_label}.json").write_text(
        json.dumps([r.to_dict() for r in reports], indent=1))
    print(f"{len(reports)} roof-relevant reports saved for {date_label}")
    if not a.fixture:
        print(f"history: {history.merge(data_dir / 'history', reports)} new reports added")

    sent_marker = data_dir / "sent" / date_label
    if not a.dry_run and sent_marker.exists():
        print(f"emails for {date_label} already sent: skipping")
        return
    if not a.subscribers_csv and not os.environ.get("GUMROAD_TOKEN"):
        print("no subscriber source set yet (GUMROAD_TOKEN missing): skipping email")
        return
    subs = load_subscribers(a.subscribers_csv)
    heartbeat = end.astimezone(render.CENTRAL).weekday() == 0  # Monday
    sender = os.environ.get("MAIL_FROM", "Hail Tally <reports@example.invalid>")
    from .mailer import build, send_all
    msgs = []
    for s in subs:
        mine = [r for r in reports if s.wants(r)]
        if not mine and not heartbeat:
            continue
        msgs.append(build(
            s.email, render.email_subject(mine, date_label),
            render.email_text(mine, s.raw_area, date_label, MANAGE_URL),
            render.email_html(mine, s.raw_area, date_label, MANAGE_URL), sender))
    if a.dry_run:
        out = Path(a.dry_run)
        out.mkdir(parents=True, exist_ok=True)
        for i, m in enumerate(msgs):
            (out / f"{i:03d}-{m['To']}.eml").write_bytes(bytes(m))
        print(f"dry run: {len(msgs)} of {len(subs)} subscribers would get email -> {out}")
    else:
        print(f"sent {send_all(msgs) if msgs else 0} of {len(subs)} subscribers")
        sent_marker.parent.mkdir(parents=True, exist_ok=True)
        sent_marker.write_text(f"{len(msgs)} emails, {len(subs)} subscribers\n")


def build_test_message(to: str, sender: str):
    """Sample email from bundled test data, filtered exactly like a member's email."""
    from .mailer import build
    from .subscribers import make_subscriber
    reports = parse_geojson(json.loads((ROOT / "tests/fixtures/lsr_sample.geojson").read_text()))
    sub = make_subscriber(to, "OK: Tulsa, Creek, Okmulgee; KS: all")
    mine = [r for r in reports if sub.wants(r)]
    label = "TEST " + datetime.now(timezone.utc).strftime("%Y-%m-%d")
    area = sub.raw_area + " (sample data)"
    return build(to, render.email_subject(mine, label),
                 render.email_text(mine, area, label, MANAGE_URL),
                 render.email_html(mine, area, label, MANAGE_URL), sender)


def cmd_test_send(a) -> None:
    """Send one sample email (from the bundled test data) to the sender's own address."""
    from .mailer import build, send_all
    sender = os.environ["MAIL_FROM"]
    to = sender.split("<")[-1].rstrip(">").strip()
    msg = build_test_message(to, sender)
    print(f"test send: {send_all([msg])} message to the sender's own address")


def cmd_site(a) -> None:
    out, static, data = Path(a.out), Path(a.static), Path(a.data)
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(static, out)
    by_state: dict[str, dict[str, list[Report]]] = defaultdict(dict)
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=FREE_DELAY_DAYS)
    free_before = cutoff.astimezone(render.CENTRAL).strftime("%Y-%m-%d")
    days = [d for d in sorted(p.stem for p in data.glob("*.json")) if d < free_before][-a.keep_days:]
    states_seen: set[str] = set()
    for day in days:
        rows = [Report(**d) for d in json.loads((data / f"{day}.json").read_text())]
        per: dict[str, list[Report]] = defaultdict(list)
        for r in rows:
            per[r.state].append(r)
        states_seen |= set(per)
        for st, rs in per.items():
            by_state[st][day] = rs
    base = os.environ.get("SITE_URL", "https://ndngutterllc.github.io/hailtally/")
    checkout = (os.environ.get("CHECKOUT_URL") or "https://hailtally.gumroad.com/l/hailtally").strip()
    county_urls = build_county_pages(out, data / "history", base, checkout, states_seen, by_state, a,
                                     cutoff)
    write_scanner_data(out, data / "history", cutoff)
    write_lookup_tiles(out, data / "history", cutoff, a.history_years)
    states_seen |= {st for st, _ in county_urls}
    for st in sorted(states_seen):
        d = out / "reports" / st
        d.mkdir(parents=True, exist_ok=True)
        for day in sorted(by_state[st], reverse=True):
            rs = by_state[st][day]
            (d / f"{day}.html").write_text(render.state_day_page(st, day, rs, "../../"))
    links = "".join(f"<a href='reports/{s}/index.html'>{s}</a> " for s in sorted(states_seen))
    idx = out / "index.html"
    page = idx.read_text().replace("<!--STATE_LINKS-->", links or "Coming soon.")
    if checkout.startswith("https://"):
        page = page.replace("CHECKOUT_LINK", html.escape(checkout, quote=True))
    else:  # no checkout yet: no dead Sign up button
        page = page.replace('<a class="button" href="CHECKOUT_LINK">Sign up</a>',
                            '<p><b>Sign-ups open soon.</b></p>')
        page = page.replace('<a class="button" href="#pricing">Start for $9 a month</a>',
                            '<a class="button" href="#pricing">See pricing</a>')
    contact = (os.environ.get("CONTACT_EMAIL") or "hailbriefinfo@gmail.com").strip()
    page = page.replace("<p>Questions: CONTACT_EMAIL</p>",
                        f"<p>Questions: {html.escape(contact)}</p>" if contact else "")
    idx.write_text(page)
    urls = [base, f"{base}lookup/", f"{base}app/"] + [f"{base}reports/{st}/index.html" for st in sorted(states_seen)]
    urls += [u for _, u in sorted(county_urls)]
    urls += [f"{base}reports/{st}/{day}.html" for st in sorted(states_seen) for day in sorted(by_state[st])]
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"<url><loc>{html.escape(u)}</loc></url>\n" for u in urls)
        + "</urlset>\n")
    gv = os.environ.get("GOOGLE_SITE_VERIFICATION", "").strip()
    if gv and gv.replace("-", "").replace("_", "").isalnum():
        page = idx.read_text().replace(
            "<head>", f'<head>\n<meta name="google-site-verification" content="{gv}">', 1)
        idx.write_text(page)
    print(f"site built: {len(states_seen)} states, {len(county_urls)} county pages, "
          f"{len(days)} days, {len(urls)} urls -> {out}")


def county_qualifies(stats: dict) -> bool:
    """Skip thin pages: need two hail days, or three days with any damage report."""
    return len(stats["hail_days"]) >= 2 or len(stats["days"]) >= 3


def build_county_pages(out: Path, hdir: Path, base: str, checkout: str,
                       states_seen: set, by_state: dict, a, cutoff: datetime) -> list[tuple[str, str]]:
    today = datetime.now(timezone.utc).date()
    since = today.replace(year=today.year - a.history_years)
    cut = cutoff.strftime("%Y-%m-%dT%H:%M")
    rows = [r for r in (history.load_window(hdir, since) if hdir.exists() else [])
            if r.valid_utc[:16] < cut]
    # Same county can arrive as "Tulsa", "TULSA" or "Tulsa County": one page each.
    groups: dict[tuple[str, str], list[Report]] = defaultdict(list)
    names: dict[tuple[str, str], Counter] = defaultdict(Counter)
    for r in rows:
        name = r.county.strip()
        for suffix in (" County", " COUNTY", " county", " Parish", " PARISH"):
            if name.endswith(suffix):
                name = name[: -len(suffix)]
        if not name:
            continue
        k = (r.state, render.county_slug(name))
        groups[k].append(r)
        names[k][name] += 1
    def display(k):
        mixed = [n for n, _ in names[k].most_common() if not n.isupper()]
        return mixed[0] if mixed else names[k].most_common(1)[0][0].title()
    groups = {(st, display((st, slug))): rs for (st, slug), rs in groups.items()}
    hubs: dict[str, list] = defaultdict(list)
    urls: list[tuple[str, str]] = []
    fresh: list[str] = []  # pages that gained reports since yesterday's build
    fresh_lo = (cutoff - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
    for (st, county), rs in sorted(groups.items()):
        stats = render.county_stats(rs)
        if not county_qualifies(stats):
            continue
        slug = render.county_slug(county)
        url = f"{base}reports/{st}/{slug}.html"
        d = out / "reports" / st
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{slug}.html").write_text(render.county_page(
            st, county, rs, since.isoformat(), "../../", url, checkout))
        last = max(stats["days"]) if stats["days"] else ""
        hubs[st].append((render.county_label(st, county), slug, len(stats["hail_days"]), last))
        urls.append((st, url))
        if any(r.valid_utc[:16] >= fresh_lo for r in rs):
            fresh.append(url)
            fresh.append(f"{base}reports/{st}/index.html")
    (out / "indexnow-fresh.txt").write_text("\n".join(sorted(set(fresh))) + "\n")
    for st in sorted(set(hubs) | states_seen):
        d = out / "reports" / st
        d.mkdir(parents=True, exist_ok=True)
        days = [(day, len(by_state[st][day])) for day in sorted(by_state.get(st, {}), reverse=True)]
        (d / "index.html").write_text(render.state_hub_page(st, hubs.get(st, []), days,
                                                            "../../", since.isoformat()))
    return urls


def write_scanner_data(out: Path, hdir: Path, cutoff: datetime, window_days: int = 30) -> None:
    """The free scanner reads this delayed file, never the live feed."""
    start = cutoff - timedelta(days=window_days - FREE_DELAY_DAYS)
    lo, hi = start.strftime("%Y-%m-%dT%H:%M"), cutoff.strftime("%Y-%m-%dT%H:%M")
    rows = history.load_window(hdir, start.date()) if hdir.exists() else []
    label = {"hail": "HAIL", "wind": "TSTM WND", "tornado": "TORNADO"}
    feats = [{"type": "Feature",
              "geometry": {"type": "Point", "coordinates": [round(r.lon, 4), round(r.lat, 4)]},
              "properties": {"typetext": label[r.kind], "magnitude": r.magnitude or "",
                             "valid": r.valid_utc, "city": r.city, "county": r.county,
                             "state": r.state, "source": r.source, "remark": r.remark[:160]}}
             for r in rows if lo <= r.valid_utc[:16] < hi]
    (out / "app" / "reports.json").write_text(json.dumps(
        {"cutoff": cutoff.strftime("%Y-%m-%dT%H:%MZ"), "features": feats}, separators=(",", ":")))
    print(f"scanner data: {len(feats)} reports, {start:%b %d} to {cutoff:%b %d}")


def write_lookup_tiles(out: Path, hdir: Path, cutoff: datetime, years: int) -> None:
    """Address lookup data: reports in 1x1 degree tiles, older than the free delay."""
    since = cutoff.date().replace(year=cutoff.year - years)
    hi = cutoff.strftime("%Y-%m-%dT%H:%M")
    rows = history.load_window(hdir, since) if hdir.exists() else []
    tiles: dict[str, list] = defaultdict(list)
    code = {"hail": "h", "wind": "w", "tornado": "t"}
    for r in rows:
        if r.valid_utc[:16] >= hi or not (r.lat or r.lon):
            continue
        day = render.local_date(r.valid_utc).replace("-", "")
        mag = round(r.magnitude, 2) if r.magnitude else 0
        tiles[f"{math.floor(r.lat)}_{math.floor(r.lon)}"].append(
            [round(r.lat, 3), round(r.lon, 3), code[r.kind], mag, int(day), r.city[:40]])
    d = out / "lookup" / "t"
    d.mkdir(parents=True, exist_ok=True)
    for k, v in tiles.items():
        (d / f"{k}.json").write_text(json.dumps(v, separators=(",", ":")))
    through = (cutoff - timedelta(days=1)).astimezone(render.CENTRAL)
    (d / "meta.json").write_text(json.dumps({"since": since.strftime("%Y%m%d"),
                                             "through": through.strftime("%Y%m%d")}))
    print(f"lookup data: {sum(map(len, tiles.values()))} reports in {len(tiles)} tiles")


def cmd_indexnow(a) -> None:
    """Tell Bing (and through it DuckDuckGo, Yandex and others) which pages changed.
    First run sends the whole sitemap once; later runs send only pages with new reports."""
    import re
    import urllib.request
    base = os.environ.get("SITE_URL", "https://ndngutterllc.github.io/hailtally/")
    marker = Path(a.data) / "indexnow-full-sent.txt"
    site = Path(a.site)
    if marker.exists():
        urls = [u for u in (site / "indexnow-fresh.txt").read_text().split() if u]
        urls += [base, f"{base}lookup/"] if urls else []
    else:
        urls = re.findall(r"<loc>([^<]+)</loc>", (site / "sitemap.xml").read_text())
    if not urls:
        print("indexnow: nothing new to send")
        return
    host = base.split("/")[2]
    body = json.dumps({"host": host, "key": INDEXNOW_KEY,
                       "keyLocation": f"{base}{INDEXNOW_KEY}.txt",
                       "urlList": urls[:10000]}).encode()
    req = urllib.request.Request("https://api.indexnow.org/indexnow", data=body, method="POST",
                                 headers={"Content-Type": "application/json; charset=utf-8"})
    import urllib.error
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            print(f"indexnow: sent {len(urls[:10000])} urls, HTTP {resp.status}")
    except urllib.error.HTTPError as err:
        raise SystemExit(f"indexnow: HTTP {err.code} {err.read()[:300]!r}")
    if not marker.exists():
        marker.write_text(datetime.now(timezone.utc).isoformat() + "\n")


def cmd_history(a) -> None:
    hdir = Path(a.data) / "history"
    added = history.backfill(hdir, a.years)
    added += history.refresh(hdir, a.refresh_days)
    print(f"history: {added} new reports")


def cmd_weekly(a) -> None:
    end = datetime.now(timezone.utc).date()
    start = end - timedelta(days=7)
    if a.sales_fixture:
        sales = json.loads(Path(a.sales_fixture).read_text())
    else:
        sales = gumroad_sales_between(os.environ["GUMROAD_TOKEN"],
                                      os.environ.get("GUMROAD_PRODUCT_ID") or "hailtally",
                                      start.isoformat(), end.isoformat())
    gross = sum(int(s.get("price", 0)) for s in sales) / 100
    fees = sum(int(s.get("gumroad_fee", 0) or 0) for s in sales) / 100
    customers = len(load_subscribers(a.subscribers_csv))

    rec = ROOT / "records"
    ledger = rec / "ledger.csv"
    expenses = 0.0
    with ledger.open(newline="") as fh:
        for row in csv.DictReader(fh):
            if row["type"] == "expense" and start.isoformat() <= row["date"] <= end.isoformat():
                expenses += float(row["amount"])
    owner_min = 0
    with (rec / "owner-time.csv").open(newline="") as fh:
        for row in csv.DictReader(fh):
            if start.isoformat() <= row["date"] <= end.isoformat():
                owner_min += int(row["minutes"])
    tpl = (rec / "weekly-report-template.md").read_text()
    body = tpl.format(
        week_start=start, week_end=end, revenue=f"{gross:.2f}",
        expenses=f"{expenses + fees:.2f}", fees=f"{fees:.2f}",
        net=f"{gross - fees - expenses:.2f}", customers=customers,
        owner_minutes=owner_min)
    out = rec / "weekly" / f"{end.isoformat()}.md"
    out.write_text(body)
    print(f"weekly report -> {out}")


def main() -> None:
    p = argparse.ArgumentParser(prog="hailtally")
    sub = p.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("daily")
    d.add_argument("--fixture"); d.add_argument("--subscribers-csv")
    d.add_argument("--dry-run"); d.add_argument("--end")
    d.add_argument("--data", default=str(ROOT / "data"))
    s = sub.add_parser("site")
    s.add_argument("--data", default=str(ROOT / "data"))
    s.add_argument("--static", default=str(ROOT / "site"))
    s.add_argument("--out", default=str(ROOT / "_site"))
    s.add_argument("--keep-days", type=int, default=90)
    s.add_argument("--history-years", type=int, default=3)
    n = sub.add_parser("indexnow")
    n.add_argument("--data", default=str(ROOT / "data"))
    n.add_argument("--site", default=str(ROOT / "_site"))
    h = sub.add_parser("history")
    h.add_argument("--data", default=str(ROOT / "data"))
    h.add_argument("--years", type=int, default=3)
    h.add_argument("--refresh-days", type=int, default=7)
    sub.add_parser("test-send")
    w = sub.add_parser("weekly")
    w.add_argument("--sales-fixture"); w.add_argument("--subscribers-csv")
    a = p.parse_args()
    {"daily": cmd_daily, "site": cmd_site, "weekly": cmd_weekly, "history": cmd_history, "indexnow": cmd_indexnow,
     "test-send": cmd_test_send}[a.cmd](a)


if __name__ == "__main__":
    main()
