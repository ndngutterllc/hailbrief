# What Hail Tally needs from the owner (one-time, about 45 minutes)

Nothing below has been done. Each step is either a yes from the owner or an account only he can open in his own name.

| # | Step | Who | Time |
|---|---|---|---|
| 1 | DONE Dec 25: Say yes to launching Hail Tally as written: the name, $9/month, a public website and a public code repository | Owner (a yes in chat) | 1 min |
| 2 | DONE Dec 25: Owner created the public repo (Pages on; site live at https://ndngutterllc.github.io/hailtally/) `ndngutterllc/hailtally`; Claude pushed the code | Owner + Claude | done |
| 3 | DONE Dec 25 (hailbriefinfo@gmail.com, now on the site): Make a free email account for the business (for example a new Gmail). It is the support address, the Gumroad login and the sender address | Owner | 5 min |
| 4 | Gumroad: sign up with that email, add payout and tax details, create the $9/month membership from `records/launch-kit.md`, then create an API access token (Settings > Advanced > Applications) | Owner | 15 min |
| 5 | REPLACED Dec 25 by Gmail sending (see decision log); was: PARTLY DONE Dec 25 (account + SMTP key 'hailtally'; login cacf03001@smtp-brevo.com; sender verification pending): Brevo (free plan, 300 emails a day): sign up, verify the business email as a sender, create an SMTP key | Owner | 10 min |
| 6 | In the GitHub repo, Settings > Secrets and variables > Actions, add: `GUMROAD_TOKEN`, `GUMROAD_PRODUCT_ID`, `SMTP_HOST` = smtp-relay.brevo.com, `SMTP_PORT` = 587, `SMTP_USER`, `SMTP_PASS`, `MAIL_FROM` = Hail Tally and the business email. Also add two repo variables (same page, Variables tab): `CHECKOUT_URL` = the Gumroad checkout link. Until `CHECKOUT_URL` is set the site says "Sign-ups open soon" instead of showing a Sign up button | Owner | 5 min |
| 7 | After the site is live, one post in his own words in contractor groups he already belongs to (draft in the launch kit) | Owner posts, after his yes | 5 min |

Passwords, the API token and the SMTP key go only into Gumroad, Brevo and GitHub's secrets page, never into chat.

After step 6, Claude runs a test pass that builds the emails without sending them, checks the live data and Gumroad fields, then turns on the daily job.

## Update Dec 25: email sending switched to Gmail
- Owner turns on 2-Step Verification on hailbriefinfo@gmail.com, then creates an app password (Google Account > Security > App passwords).
- GitHub secret: only `SMTP_PASS` = the app password. Host, port, user and sender are written into the workflows (not secret).
- Then Claude runs the `test-send` workflow, which emails one sample to hailbriefinfo@gmail.com.
- DONE Dec 25 23:23 UTC: SMTP_PASS added by owner; test-send workflow succeeded (Gmail accepted 1 message to hailbriefinfo@gmail.com). Inbox vs spam: owner to confirm.

## Gumroad (Dec 25)
- DONE by Claude (owner signed in himself): unpublished membership "Hail Tally: daily hail and wind reports for your counties", $9 monthly, tier "Hail Tally monthly", link hailtally.gumroad.com/l/hailtally (product id ngewdw), description, member note, required checkout field "Your counties (example: OK: Tulsa, Creek, Okmulgee; KS: all)" on all products.
- DONE Dec 25: second draft (l/pdlgke) deleted on the owner's yes; only the Hail Tally membership (l/hailtally) remains.
- DONE Dec 25: owner entered payout details (checked: bank account saved); owner said yes; Claude published the membership. Public page verified: https://hailtally.gumroad.com/l/hailtally ($9 a month).
- DONE Dec 26: owner added GUMROAD_TOKEN. Dry run read the member list (0 members) with no errors. Sign up button live on the site, verified.
- (was) LEFT for owner: Gumroad API access token (Settings > Advanced > Applications) as repo secret GUMROAD_TOKEN. Product is found by its link name 'hailtally', so no product id secret is needed. Site Sign up button stays off until a test run reads the member list.

## Still unverified
- How Gumroad returns the 'Your counties' answer through the API. First real sale will show it; check the first morning email after it.

## Next owner step (needs his yes)
- One post in his own words in contractor groups he already belongs to (draft in launch-kit.md).
