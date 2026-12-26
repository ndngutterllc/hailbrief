# HailBrief decision log

Newest first. Each entry: date, decision, why, evidence, how we'd know it was wrong.

## 2026-12-26 — Free storm scanner web app at /app/ (no Play Store)
- **Owner asked:** could his storm scanner be a Play Store app? Chose the free step: an installable web app on the HailBrief site.
- **Built from** his storm_scanner.html: HailBrief branding, home base set by location, typed town (OpenStreetMap lookup) or map tap, saved on the device; nationwide feed with radius filter; report text escaped; manifest, icons and service worker so phones offer "Add to Home screen". Linked from the main site and the sitemap.
- **Verified:** live page loaded, a typed town (Denver, CO) set the home base, and the feed returned 30 reports within 75 miles.
- **Why free:** a Play developer account costs $25 and new personal accounts need a 12-tester, 14-day closed test. Revisit once there is revenue.
- **Role:** a free tool that brings storm crews to the site, where the $9 email is offered.

## 2026-12-26 — Price positioning: about 90% less than a paid hail map
- **Owner's idea:** "80% of possible outcome for 90% reduction in cost."
- **How it's worded:** only claims we can back. $108 a year vs. paid hail maps at about $1,000 to $2,000 a year (Interactive Hail Maps' published plan totals). The "80% of outcome" part is not stated as a number; the site lists plainly what HailBrief does and does not include. No competitor is named.

## 2026-12-26 — Add paintless dent repair (PDR) and auto glass as buyers; nationwide option
- **Evidence:** NPR (2014) on PDR techs who travel state to state for hail, one "on the road for 6 - 7 months of the year", finding storms by watching weather reports. Interactive Hail Maps says its subscribers are "Mostly roofing and exterior contractors, public adjusters, paintless dent repair (PDR) companies", on plans of $999 to $1,999 a year (read Dec 26, 2026).
- **Decision:** members can type "Nationwide" for every state. Same $9 price for now. Not yet decided whether PDR is a better first market than roofers: they travel and pay for data, but likely already use paid maps.
- **Possible later change:** a hail-only option, since wind reports matter little for car dents.

## 2026-12-26 — Target buyer is roofers, siding and storm restoration contractors, not gutter crews
- **Evidence:** the owner, who runs a gutter business and is in many gutter groups, says gutter crews don't storm chase; roofers do.
- **Decision:** lead the site and outreach with roofing, siding and storm restoration contractors (ABC Supply: "Hail can cause extensive damage to roofing and siding"). Public adjusters are a possible later buyer, not yet checked. Gutter groups are not the first channel. The owner made a HailBrief Facebook business page (he owns it). First outreach: roofers he already works with.
- **Wrong if:** roofers he knows say they already get this free or don't want it. Then revisit the business choice.

## 2026-12-26 — Two daily runs, off the top of the hour
- **Evidence:** the 12:00 UTC scheduled run on Dec 26 never started (Actions history shows no scheduled run). GitHub can delay or drop scheduled runs, most often at the top of the hour.
- **Decision:** run at 11:23 UTC with a backup at 12:53 UTC. The backup skips sending when data/sent/<date> shows the first run already sent.
- **Wrong if:** both runs miss on the same day. Then add an outside trigger.

## 2026-12-25 — Send email through Gmail itself, not Brevo
- **Evidence:** Brevo verified hailbriefinfo@gmail.com but flags "Freemail domain is not recommended" for DMARC. Brevo's help page says it "replaces any free email address used for sending" with a brevosend.com address, and that sending from a free address "will cause your emails to be rejected or filtered to spam" (help.brevo.com article 14925263522578, read Dec 25, 2026).
- **Decision:** send through smtp.gmail.com with an app password on the HailBrief Gmail account. Mail then comes from Gmail's own servers, so it passes Gmail's DMARC. Cost $0. Limit: 500 emails a day on a personal Gmail account (Nylas Gmail SMTP guide, read Dec 25, 2026).
- **Revisit when:** daily sends near 400, or if the owner wants a custom domain (that costs money, so it needs his yes). Brevo stays as the fallback once a domain exists.

## 2026-12-25 — Tighter wind filter after the first live run
- **Evidence:** the first live run (GitHub Actions, Dec 25) pulled 553 "roof-relevant" reports, all wind: 333 from Wyoming, mostly repeated mountain-sensor gusts, plus marine zones (state codes AN, LS).
- **Decision:** drop anything outside the 50 states, DC and PR; non-thunderstorm gusts need 70 mph (thunderstorm gusts still 58); keep only the strongest measured gust per town per day; keep every damage report.
- **Wrong if:** customers ask for the gusts we now leave out.

## 2026-12-25 — Price at $9/month, one plan
- **Why:** The closest paid tool found, Hail Drive, charges $29.99/month or $249.98/year (haildrive.com/pricing, read Dec 25, 2026). HailBrief does far less (email only, no map app), so it should sit well under that. $9 keeps it an easy yes for a one-truck crew.
- **Wrong if:** fewer than 1 in 20 people who reach the checkout page buy, or several buyers say it's worth more. Revisit after the first 10 customers.

## 2026-12-25 — Gumroad for payments, checkout and tax
- **Why:** No monthly fee; 10% + $0.50 per direct sale; Gumroad acts as merchant of record and handles sales tax (gumroad.com/pricing and gumroad.com/taxes, read Dec 25, 2026). Supports memberships and checkout custom fields, so the customer types their counties at signup and nothing else is needed.
- **Cost:** about $1.40 of each $9 charge.
- **Wrong if:** Gumroad's API can't return the custom field per active member. Fallback: Stripe Payment Links plus a form.

## 2026-12-25 — Data source: NWS Local Storm Reports via Iowa Environmental Mesonet
- **Why:** NWS data is public domain. IEM's API page says its services may be used "for any lawful purpose". It covers hail, wind and tornado reports nationwide with lat/lon.
- **Not used:** SPC's storm report CSV files. Their site's robots rules turned away an automated fetch, so we stay off them.
- **Wrong if:** IEM is down often or asks us to stop. Fallback: the NWS API (api.weather.gov) LSR products.

## 2026-12-25 — Chosen business: HailBrief, daily storm damage report email for exterior contractors
- **Why this one:**
  - Real demand: roofing and exterior contractors already pay for hail data (Hail Drive at $30/month; HailTrace, Interactive Hail Maps, HailWATCH and others sell to the same buyers).
  - Runs itself: one scheduled job a day, no AI in the loop, no stock, no shipping, no labor.
  - $0 to run: GitHub Actions and GitHub Pages (free), Gumroad (fees only on sales), free SMTP tier (Brevo free plan, 300 emails/day).
  - Recurring revenue by design.
  - The owner knows the buyer: he runs a seamless gutter business in Oklahoma, the center of US hail season.
  - Timing: Oklahoma hail season starts in March, which gives the free public pages about 2 months to get indexed by search engines first.
- **Risks:** Free sources exist (anyone can read NWS reports), so the value is convenience and filtering. Winter months are slow. First sales depend on getting in front of contractors without spam.
- **Wrong if:** no paying customer by May 31, 2027 after the site and group posts are live. Then pivot or stop.

## 2026-12-25 — Models considered and set aside
- **Gutter pricing templates / digital kits (Gumroad):** a $5 seamless gutter pricing workbook already exists on Payhip with no visible sales or reviews, and big software companies (ServiceTitan, ArcSite, Projul) give estimate templates away free. Weak demand, low price ceiling.
- **Freelance services (Fiverr/Upwork) run by AI:** needs continuous AI and owner attention, and selling AI output as personal work risks platform terms.
- **Local lead-gen ("rank and rent") site:** needs a domain (costs money), months of SEO and sales calls to contractors.
- **Downspout+ growth:** already exists as its own business and needs field labor; outside this experiment's "no owner operator" goal.
- **Print-on-demand / Etsy:** Etsy charges listing fees ($0 capital rule) and crowded markets.

## 2026-12-26: Renamed HailBrief to Hail Tally
- Why: hailbrief.io is an existing hail product (Keystone Systems LLC) with a free hail map, a free ZIP check, free morning hail email alerts and $12.99 address reports. Same name in the same market risks confusion and a trademark claim, so the name had to go. My miss: I did not search the name before launch.
- Checked: "Hail Tally" and "HailTally" return no product on a web search or on GitHub; hailtally.com does not answer. Ruled out Storm Ledger (GitHub has a snow-contractor and a Florida insurance-claim project under it), Storm Roster (a storm-restoration staffing service), Storm Tally (a storm scoreboard app placeholder). USPTO was not searched.
- What changed: brand in code, emails, site, scanner app and icons; Python package hailbrief -> hailtally; repo and Pages address; Gumroad product name and link. Kept: hailbriefinfo@gmail.com (Gmail address change is optional), the app's saved-data keys, all secrets and payout setup.
- Positioning vs hailbrief.io's free alerts: theirs is radar-estimated hail by ZIP radius, hail only. Ours is NWS ground reports (spotters, law enforcement, public) with the reporter's remarks, plus damaging wind and tornado reports, filtered by county, plus the canvass scanner. Hail-only roofers can get a close substitute free, so marketing leads with wind and tornado reports for siding and restoration crews. Price stays $9 until there is data.

## 2026-12-26: No second business; Hail Tally in watch mode
- Checked for a second business that needs no posting, texting or calls from the owner. Every channel found (Apify Store with 161,085 tools, gutter estimating software, Oklahoma oil and gas data) is crowded with existing or AI-built copies, so none passed a competitor check plus a no-outreach path to first dollars within weeks.
- The owner's gutter Facebook groups are for knowledge sharing, not ads, so no posting there.
- Decision: no second launch. Hail Tally keeps running at $0 (daily job, site, Gumroad) with no more owner time. Watch for the first sale and for the scheduled runs.

## 2026-12-26: Free county hail history pages (owner said "Build them")
- Buyers search "hail map [city]", "hail history by address", "did it hail in [county]", not product names. Free county pages answer that and offer the $9 county email on each one.
- Built from 3 years of NWS Local Storm Reports (79,505 hail 1"+, damaging wind and tornado reports, Dec 2023 to now), stored in data/history/ and refreshed by the daily job.
- 2,916 county pages plus 52 state pages, all in the sitemap. A county gets a page only with 2+ hail days or 3+ storm days, so no one-line thin pages. Each page states that reports are preliminary and not a damage determination.
- Expect Google to take weeks to months to send visitors.

## 2026-12-26: Free tier holds back the newest 7 days (owner: "Gate it and leave it")
- The free pages and scanner were showing the same fresh reports as the $9 email, so the email had little reason to exist. Now county pages, state pages and daily pages show only reports older than 7 days, and the scanner reads a delayed file (8 to 30 days ago) built by the daily job instead of the live NWS feed.
- Members still get each morning's reports for their counties by email.
- Plan from here: leave it alone in watch mode. If there is no sale by Jan 9, 2027, shut it down on the owner's word.

## 2026-12-26: Address lookup and Bing/DuckDuckGo via IndexNow (owner: "yes to all of it just do it for me")
- Free "hail history by address" lookup at /lookup/: geocodes with OpenStreetMap Nominatim in the visitor's browser and reads pre-built 1-degree tiles of reports older than 7 days. Addresses are not stored.
- Bing and DuckDuckGo: used IndexNow instead of a Bing Webmaster Tools account. A public key file on the site proves ownership, and the daily job tells IndexNow (Bing, Yandex, Seznam, Naver; DuckDuckGo uses Bing's index) about the whole sitemap once and then only about pages with new reports. No account or sign-in for the owner.

## 2026-12-26: Facebook page renamed by the owner
- Owner renamed the Facebook page to Hail Tally at facebook.com/HailTally. Linked from the site footer on every page and added to the listing kit.

## 2026-12-26 — AlternativeTo listing
Submitted Hail Tally to AlternativeTo's free review queue (no paid priority). No genuine alternatives exist on the site, so none were linked. SaaSHub blocked automated sign-up; Capterra/G2 needs a business email or LinkedIn; Product Hunt held pending owner.
