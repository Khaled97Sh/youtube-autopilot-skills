import json, os, subprocess, sys, tempfile, unittest

SKILL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "yt-viral-ar")
sys.path.insert(0, SKILL)
import swipe


def videos(channel, *views, title="فيديو عادي"):
    return [{"channel": channel, "title": title, "views": v} for v in views]


class Rank(unittest.TestCase):
    def test_multiple_of_own_channel_not_raw_views(self):
        rows = videos("كبيرة", 400000, 400000, 400000, 410000) + videos("صغيرة", 100, 100, 100, 500)
        out, thin = swipe.rank(rows)
        self.assertEqual([(r["channel"], r["multiple"]) for r in out], [("صغيرة", 5.0)])
        self.assertEqual(thin, [])

    def test_thin_channel_is_named_not_ranked(self):
        self.assertEqual(swipe.rank(videos("قليلة", 1, 1, 900)), ([], [("قليلة", 3)]))

    def test_zero_median_and_missing_views(self):
        self.assertEqual(swipe.rank(videos("صفر", 0, 0, None, 9))[0], [])

    def test_titles_classified_after_normalising(self):
        for title, want in (("لِمَاذَا لا تكبر قناتك؟", "the-question"), ("٧ أخطاء تقتل قناتك", "the-list"),
                            ("الفرق بين الآيفون والسامسونج", "the-comparison"),
                            ("جربت الصيام ٣٠ يوم", "i-tried-it"), ("متشتريش الموبايل ده قبل ما تشوف الفيديو", "the-warning")):
            self.assertEqual(swipe.classify(title)[0]["id"], want, title)
        self.assertIsNone(swipe.classify("رحلتي إلى إسطنبول")[0])


class Cli(unittest.TestCase):
    def run_on(self, content, *args):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "c.json")
            with open(p, "w", encoding="utf-8-sig") as f:
                f.write(content)
            return subprocess.run([sys.executable, os.path.join(SKILL, "swipe.py"), p, *args], capture_output=True,
                                  text=True, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})

    def test_json_and_text(self):
        rows = json.dumps({"videos": videos("ق", 100, 100, 100, 300, title="٧ أخطاء تقتل قناتك")})
        r = json.loads(self.run_on(rows, "--json").stdout)
        self.assertEqual((r["outliers"][0]["multiple"], r["outliers"][0]["formula"]), (3.0, "القائمة"))
        self.assertIn("3.00x", self.run_on(rows).stdout)
        self.assertIn("لم يصل", self.run_on(rows, "--min", "4").stdout)

    def test_errors_are_arabic(self):
        good = json.dumps(videos("ق", 1, 1, 1, 1))
        for content, args in (("not json", ()), ("[]", ()), ("[1]", ()), (good, ("--min",)), (good, ("--min", "x")),
                              (good, ("--bad",)), (json.dumps(videos("ق", "كثير")), ())):
            r = self.run_on(content, *args)
            self.assertEqual(r.returncode, 1, (content, args))
            self.assertIn("خطأ", r.stderr)


if __name__ == "__main__":
    unittest.main()
