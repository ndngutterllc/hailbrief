# Hail Tally operating procedures

## How it runs (once set up)
1. **Daily, 12:00 UTC (6 AM CT in winter, 7 AM CT in summer):** GitHub Action `daily.yml`
   - pulls the last 24 hours of NWS Local Storm Reports from IEM
   - keeps hail 1" and up, damaging wind or gusts 58 mph and up, and tornadoes
   - saves them to `data/YYYY-MM-DD.json` and commits that file
   - reads active members from Gumroad and emails each one their counties' reports (no email on quiet days except Mondays)
   - rebuilds the public site and deploys it to GitHub Pages
2. **Weekly, Monday 13:00 UTC:** GitHub Action `weekly.yml` writes `records/weekly/<date>.md` with revenue, fees, customers and owner time.
3. **Billing, refunds, cancellations, receipts, sales tax:** Gumroad handles them. Customer emails go to the seller email on the Gumroad account.

## Owner's weekly routine (target: under 10 minutes)
- Glance at the weekly report.
- Forward any customer email that needs an answer to Claude, or answer it.
- Log any time spent in `records/owner-time.csv`.

## First live run (one time)
- Run `daily` with `--dry-run` from Actions (workflow_dispatch input `dry_run: true`) and check:
  - the IEM response really uses the fields `valid, type, typetext, magnitude, city, county, state, lat, lon, remark`
  - Gumroad's subscribers and sales endpoints return `status`, `user_email`, `subscription_id` and `custom_fields` as the code expects
- Fix field names if needed before the first real send.

## When something breaks
- A failed Action emails the repo owner (GitHub default). Re-run it from the Actions tab. If it fails twice, hand the log to Claude.
- If IEM is down, the day's email is skipped; nothing is sent wrong.

## Rules
- No cold email or DMs to strangers. Marketing is the free public pages, search, and the owner's own posts in groups he already belongs to, within each group's rules.
- No made-up reviews or testimonials. The sample email on the site is labeled as test data.
- Never claim a system is running unless a log shows it ran.
- Spending any earned money needs the owner's yes first.
