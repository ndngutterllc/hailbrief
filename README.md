# Hail Tally

A $9/month morning email for roofing, gutter and siding contractors: the hail reports 1" and larger, damaging wind reports and tornado reports from the last 24 hours, only in the counties they work. Plus free public daily report pages by state that bring in search traffic.

## Status (Dec 25, 2026)

**Built and tested here (with made-up test data only):**
- `hailtally/` program: pulls NWS storm reports, filters to roof-damaging ones, matches each member's counties, writes and sends the emails, builds the public site, writes the weekly report.
- `tests/`: 5 automated tests, all passing.
- `site/`: landing page and styles. Checkout link and support email are placeholders.
- `.github/workflows/`: daily job, weekly report job, test job. Written, never run.
- `records/`: decision log, operating procedures, ledger, owner-time log, weekly report template, launch kit, approvals list.

**Not done and not running:**
- No accounts, repo, website, payments or email sending exist yet. See `records/approvals-needed.md`.
- The live storm-data feed and the Gumroad API have not been called from code yet (this workspace can't reach the data host). The first run is a dry run that checks both.

## Commands
```
python -m hailtally daily  --fixture tests/fixtures/lsr_sample.geojson --subscribers-csv tests/fixtures/subscribers.csv --dry-run out/mail
python -m hailtally site
python -m hailtally weekly --sales-fixture tests/fixtures/sales.json --subscribers-csv tests/fixtures/subscribers.csv
python -m unittest discover -s tests
```

## Costs
$0 fixed. Gumroad keeps 10% + $0.50 per charge (about $1.40 of $9). GitHub Actions and Pages are free for public repos. Brevo's free plan covers 300 emails a day.

## Data
NWS Local Storm Reports (public domain) via the Iowa Environmental Mesonet API. Preliminary reports; Hail Tally is a lead tool, not a warning service.
