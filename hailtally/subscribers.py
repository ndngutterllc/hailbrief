"""Subscriber list: who gets which counties.

Two sources:
  * Gumroad (production): active members of the Hail Tally membership product,
    with their service area taken from a checkout custom field.
  * CSV (testing / manual fallback): email,area

Service-area format typed by the customer at checkout, for example:
    OK: Tulsa, Creek, Okmulgee; KS: all
"all" (or a bare state code) means every county in that state.

NOTE: the Gumroad field names used here (subscribers: id, user_email, status;
sales: subscription_id, custom_fields, email) follow Gumroad's public API v2
docs as understood at build time. Confirm on the first live run.
"""
from __future__ import annotations

import csv
import json
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

from .reports import US_STATES, Report, county_key

GUMROAD_API = "https://api.gumroad.com/v2"
AREA_FIELD_HINTS = ("count", "area", "state")  # matches e.g. "Your counties"


@dataclass
class Subscriber:
    email: str
    whole_states: set[str] = field(default_factory=set)
    counties: set[tuple[str, str]] = field(default_factory=set)
    raw_area: str = ""

    def wants(self, r: Report) -> bool:
        if r.state in self.whole_states:
            return True
        return county_key(r.state, r.county) in self.counties

    @property
    def states(self) -> set[str]:
        return self.whole_states | {s for s, _ in self.counties}


def parse_area(text: str) -> tuple[set[str], set[tuple[str, str]]]:
    whole: set[str] = set()
    counties: set[tuple[str, str]] = set()
    for chunk in (text or "").replace("\n", ";").split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        if chunk.upper().replace(".", "") in ("ALL", "US", "USA", "NATIONWIDE", "US: ALL", "USA: ALL"):
            whole.update(US_STATES)  # nationwide, for crews that travel (PDR, restoration)
            continue
        if ":" in chunk:
            st, rest = chunk.split(":", 1)
        else:
            st, rest = chunk, "all"
        st = st.strip().upper()
        if st not in US_STATES:
            continue
        names = [n.strip() for n in rest.split(",") if n.strip()]
        if not names or any(n.lower() in ("all", "*", "statewide") for n in names):
            whole.add(st)
        else:
            counties.update(county_key(st, n) for n in names)
    return whole, counties


def make_subscriber(email: str, area: str) -> Subscriber:
    whole, counties = parse_area(area)
    return Subscriber(email=email.strip(), whole_states=whole,
                      counties=counties, raw_area=area.strip())


def from_csv(path: str) -> list[Subscriber]:
    with open(path, newline="", encoding="utf-8") as fh:
        return [make_subscriber(row["email"], row["area"])
                for row in csv.DictReader(fh) if row.get("email")]


def _get(path: str, params: dict, timeout: int = 60) -> dict:
    url = f"{GUMROAD_API}{path}?{urllib.parse.urlencode(params)}"
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return json.load(resp)


def _area_from_custom_fields(cf) -> str:
    if isinstance(cf, dict):
        items = cf.items()
    elif isinstance(cf, list):  # some responses use [{"name":..,"value":..}]
        items = [(d.get("name", ""), d.get("value", "")) for d in cf if isinstance(d, dict)]
    else:
        return ""
    for k, v in items:
        if any(h in str(k).lower() for h in AREA_FIELD_HINTS):
            return str(v or "")
    return ""


def resolve_product_id(token: str, key: str) -> str:
    """Accept a Gumroad product id, permalink or custom permalink; return the API id."""
    products = _get("/products", {"access_token": token}).get("products", [])
    for p in products:
        names = {p.get("id"), p.get("permalink"), p.get("custom_permalink")}
        if key in names or str(p.get("short_url", "")).rstrip("/").endswith("/" + key):
            return p["id"]
    if len(products) == 1:  # the account sells one product: use it, whatever its link is now
        return products[0]["id"]
    raise SystemExit(f"Gumroad product '{key}' not found for this token")


def from_gumroad(token: str, product_id: str) -> list[Subscriber]:
    """Active members, joined to the area they typed at checkout."""
    product_id = resolve_product_id(token, product_id)
    subs = _get(f"/products/{product_id}/subscribers", {"access_token": token})
    active = {s["id"]: s.get("user_email", "") for s in subs.get("subscribers", [])
              if s.get("status") == "alive"}
    areas: dict[str, str] = {}
    params = {"access_token": token, "product_id": product_id}
    while True:
        page = _get("/sales", params)
        for sale in page.get("sales", []):
            sid = sale.get("subscription_id")
            if sid in active and sid not in areas:
                areas[sid] = _area_from_custom_fields(sale.get("custom_fields"))
                if not active[sid]:
                    active[sid] = sale.get("email", "")
        nxt = page.get("next_page_key")
        if not nxt:
            break
        params["page_key"] = nxt
    return [make_subscriber(email, areas.get(sid, "")) for sid, email in active.items() if email]


def gumroad_sales_between(token: str, product_id: str, after: str, before: str) -> list[dict]:
    """Sales (including recurring charges) in a date range, YYYY-MM-DD."""
    product_id = resolve_product_id(token, product_id)
    out: list[dict] = []
    params = {"access_token": token, "product_id": product_id,
              "after": after, "before": before}
    while True:
        page = _get("/sales", params)
        out.extend(page.get("sales", []))
        nxt = page.get("next_page_key")
        if not nxt:
            return out
        params["page_key"] = nxt
