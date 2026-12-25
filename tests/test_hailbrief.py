import email.policy, json, pathlib, subprocess, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from hailbrief.reports import parse_geojson, hail_name
from hailbrief.subscribers import parse_area, make_subscriber
from hailbrief import render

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
        subprocess.run([sys.executable, "-m", "hailbrief", "daily", "--fixture",
            str(ROOT/"tests/fixtures/lsr_sample.geojson"), "--subscribers-csv",
            str(ROOT/"tests/fixtures/subscribers.csv"), "--dry-run", str(tmp/"mail"),
            "--data", str(tmp/"data"), "--end", "2026-04-14T12:00:00+00:00"],
            cwd=ROOT, check=True)
        mails = sorted(p.name for p in (tmp/"mail").iterdir())
        self.assertEqual(len(mails), 2)  # quiet TX subscriber gets nothing (Tuesday)
        import email
        text = email.message_from_bytes((tmp/"mail"/mails[0]).read_bytes(), policy=email.policy.default).get_body(("plain",)).get_content()
        self.assertIn("Okmulgee", text); self.assertNotIn("Wichita", text)
        subprocess.run([sys.executable, "-m", "hailbrief", "site", "--data", str(tmp/"data"),
            "--out", str(tmp/"site")], cwd=ROOT, check=True)
        self.assertTrue((tmp/"site/reports/OK/2026-04-14.html").exists())

    def test_test_message_respects_area(self):
        from hailbrief.__main__ import build_test_message
        import email as em
        m = build_test_message("t@example.com", "HailBrief <t@example.com>")
        m = em.message_from_bytes(bytes(m), policy=em.policy.default)
        body = m.get_body(("plain",)).get_content()
        self.assertNotIn("Carbon County", body)
        self.assertIn("Tulsa County", body)
        self.assertIn("in 4 counties", m["Subject"])

if __name__ == "__main__":
    unittest.main()
