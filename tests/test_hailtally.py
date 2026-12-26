import email.policy, json, pathlib, subprocess, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from hailtally.reports import parse_geojson, hail_name
from hailtally.subscribers import parse_area, make_subscriber
from hailtally import render

FIX = json.loads((ROOT / "tests/fixtures/lsr_sample.geojson").read_text())

class T(unittest.TestCase):
    def test_filters(self):
        rs = parse_geojson(FIX)
        kinds = sorted((r.city, r.kind) for r in rs)
        # penny hail, 52 mph gust and heavy rain are dropped
        # marine zone dropped; Wyoming gusts collapse to the strongest one (81 mph)
        self.assertEqual(kinds, [("2 SE Tulsa", "hail"), ("5 W Wichita", "tornado"),
                                 ("Arlington", "wind"), ("Kellyville", "wind"), ("Okmulgee", "wind")])
        self.assertEqual([r.magnitude for r in rs if r.city == "Arlington"], [81.0])
    def test_area(self):
        whole, c = parse_area("OK: Tulsa, Creek County; ks: all; garbage")
        self.assertEqual(whole, {"KS"})
        self.assertEqual(c, {("OK", "tulsa"), ("OK", "creek")})
    def test_nationwide(self):
        whole, c = parse_area("Nationwide")
        self.assertIn("OK", whole); self.assertIn("WY", whole); self.assertEqual(len(c), 0)

    def test_matching(self):
        rs = parse_geojson(FIX)
        s = make_subscriber("a@x.com", "OK: Tulsa, Okmulgee")
        self.assertEqual(sorted(r.city for r in rs if s.wants(r)), ["2 SE Tulsa", "Okmulgee"])
    def test_render(self):
        rs = parse_geojson(FIX)
        subj = render.email_subject([r for r in rs if r.kind == "hail"], "2026-04-13")
        self.assertIn('1.75"', subj)
        self.assertIn("golf ball", render.email_text(rs, "OK", "2026-04-13", "u"))
        self.assertEqual(hail_name(2.75), "baseball")
    def test_end_to_end(self):
        tmp = ROOT / "tests/_tmp"
        subprocess.run([sys.executable, "-m", "hailtally", "daily", "--fixture",
            str(ROOT/"tests/fixtures/lsr_sample.geojson"), "--subscribers-csv",
            str(ROOT/"tests/fixtures/subscribers.csv"), "--dry-run", str(tmp/"mail"),
            "--data", str(tmp/"data"), "--end", "2026-04-14T12:00:00+00:00"],
            cwd=ROOT, check=True)
        mails = sorted(p.name for p in (tmp/"mail").iterdir())
        self.assertEqual(len(mails), 2)  # quiet TX subscriber gets nothing (Tuesday)
        import email
        text = email.message_from_bytes((tmp/"mail"/mails[0]).read_bytes(), policy=email.policy.default).get_body(("plain",)).get_content()
        self.assertIn("Okmulgee", text); self.assertNotIn("Wichita", text)
        subprocess.run([sys.executable, "-m", "hailtally", "site", "--data", str(tmp/"data"),
            "--out", str(tmp/"site")], cwd=ROOT, check=True)
        self.assertTrue((tmp/"site/reports/OK/2026-04-14.html").exists())

    def test_test_message_respects_area(self):
        from hailtally.__main__ import build_test_message
        import email as em
        m = build_test_message("t@example.com", "Hail Tally <t@example.com>")
        m = em.message_from_bytes(bytes(m), policy=em.policy.default)
        body = m.get_body(("plain",)).get_content()
        self.assertNotIn("Carbon County", body)
        self.assertIn("Tulsa County", body)
        self.assertIn("in 4 counties", m["Subject"])

    def test_sent_marker_skips_second_run(self):
        tmp = ROOT / "tests/_tmp2"
        (tmp/"data"/"sent").mkdir(parents=True, exist_ok=True)
        (tmp/"data"/"sent"/"2026-04-14").write_text("x")
        out = subprocess.run([sys.executable, "-m", "hailtally", "daily", "--fixture",
            str(ROOT/"tests/fixtures/lsr_sample.geojson"), "--subscribers-csv",
            str(ROOT/"tests/fixtures/subscribers.csv"), "--data", str(tmp/"data"),
            "--end", "2026-04-14T12:00:00+00:00"], cwd=ROOT, check=True,
            capture_output=True, text=True).stdout
        self.assertIn("already sent", out)
        import shutil; shutil.rmtree(tmp)

    def test_site_has_signup_link(self):
        tmp = ROOT / "tests/_tmp3"
        (tmp/"data").mkdir(parents=True, exist_ok=True)
        subprocess.run([sys.executable, "-m", "hailtally", "site", "--data", str(tmp/"data"),
            "--out", str(tmp/"site")], cwd=ROOT, check=True, capture_output=True)
        page = (tmp/"site"/"index.html").read_text()
        self.assertIn('href="https://hailtally.gumroad.com/l/hailtally">Sign up', page)
        self.assertNotIn("CHECKOUT_LINK", page)
        import shutil; shutil.rmtree(tmp)

    def test_county_pages(self):
        from hailtally import history
        tmp = ROOT / "tests/_tmp4"
        rows = json.loads((ROOT / "tests/fixtures/history_sample.json").read_text())
        self.assertEqual(history.merge(tmp/"data"/"history", rows), 6)
        self.assertEqual(history.merge(tmp/"data"/"history", rows), 0)  # no duplicates
        out = subprocess.run([sys.executable, "-m", "hailtally", "site", "--data", str(tmp/"data"),
            "--out", str(tmp/"site")], cwd=ROOT, check=True, capture_output=True, text=True).stdout
        self.assertIn("2 county pages", out)
        okm = (tmp/"site"/"reports"/"OK"/"okmulgee.html").read_text()
        self.assertIn("Did it hail in Okmulgee County, Oklahoma?", okm)
        self.assertIn("<b>2 days</b>", okm)
        self.assertIn("1.75&quot; (golf ball)", okm)
        self.assertNotIn("<b>x</b>", okm)  # report text is escaped
        self.assertIn("hailtally.gumroad.com/l/hailtally", okm)
        self.assertFalse((tmp/"site"/"reports"/"OK"/"tulsa.html").exists())  # one day: too thin
        self.assertIn("Calcasieu Parish", (tmp/"site"/"reports"/"LA"/"index.html").read_text())
        sm = (tmp/"site"/"sitemap.xml").read_text()
        self.assertIn("reports/OK/okmulgee.html", sm)
        import shutil; shutil.rmtree(tmp)

    def test_free_pages_hold_back_7_days(self):
        from datetime import datetime, timedelta, timezone
        from hailtally import history
        tmp = ROOT / "tests/_tmp5"
        def row(days_ago, city):
            t = (datetime.now(timezone.utc) - timedelta(days=days_ago)).strftime("%Y-%m-%dT%H:%M:00Z")
            return dict(kind="hail", valid_utc=t, magnitude=1.5, city=city, county="Creek", state="OK",
                        lat=35.9, lon=-96.4, remark="", source="Public")
        history.merge(tmp/"data"/"history", [row(2, "FRESHTOWN"), row(10, "Sapulpa"), row(20, "Bristow")])
        subprocess.run([sys.executable, "-m", "hailtally", "site", "--data", str(tmp/"data"),
            "--out", str(tmp/"site")], cwd=ROOT, check=True, capture_output=True)
        page = (tmp/"site"/"reports"/"OK"/"creek.html").read_text()
        self.assertIn("Sapulpa", page)
        self.assertNotIn("FRESHTOWN", page)
        self.assertIn("older than 7 days", page)
        scan = json.loads((tmp/"site"/"app"/"reports.json").read_text())
        cities = {f["properties"]["city"] for f in scan["features"]}
        self.assertEqual(cities, {"Sapulpa", "Bristow"})
        self.assertNotIn("mesonet", (tmp/"site"/"app"/"index.html").read_text())
        tiles = [json.loads(f.read_text()) for f in (tmp/"site"/"lookup"/"t").glob("*_*.json")]
        places = {r[5] for t in tiles for r in t}
        self.assertEqual(places, {"Sapulpa", "Bristow"})
        self.assertIn("since", json.loads((tmp/"site"/"lookup"/"t"/"meta.json").read_text()))
        import shutil; shutil.rmtree(tmp)

if __name__ == "__main__":
    unittest.main()
