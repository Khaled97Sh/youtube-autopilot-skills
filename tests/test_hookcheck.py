import json, os, re, subprocess, sys, tempfile, unittest

SKILL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "yt-script-ar")
sys.path.insert(0, SKILL)
import hookcheck, ytar

EXAMPLES = ("example", "example_shami", "example_masri", "example_khaleeji")
NO_SHAMI = {"the-comparison", "the-list", "the-statistic"}  # removed by the owner; the فصحى example is used
GREETINGS = ("مرحبا يا جماعة، أهلًا وسهلًا فيكم بفيديو جديد على القناة",
             "السلام عليكم ورحمة الله وبركاته، معكم أحمد في فيديو جديد",
             "أهلًا بكم، اليوم سنتحدث عن موضوع رهيب ومذهل جدًا")


def run(*args):
    return subprocess.run([sys.executable, os.path.join(SKILL, "hookcheck.py"), *args], capture_output=True,
                          text=True, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})


class Formulas(unittest.TestCase):
    def test_21_complete_formulas(self):
        self.assertEqual(len({f["id"] for f in hookcheck.FORMULAS}), 21)
        for f in hookcheck.FORMULAS:
            for key in ("name", "name_en", "shape", "fails_when", "match", *EXAMPLES):
                if key == "example_shami" and f["id"] in NO_SHAMI:
                    continue
                self.assertTrue(f.get(key), (f["id"], key))

    def test_examples_match_and_classify_as_their_own_formula(self):
        for f in hookcheck.FORMULAS:
            for key in filter(f.get, EXAMPLES):
                with self.subTest(f["id"], example=key):
                    self.assertTrue(any(re.search(p, ytar.norm(f[key])) for p in f["match"]))
                    self.assertEqual(hookcheck.classify(f[key])[0]["id"], f["id"])

    def test_examples_are_not_all_about_youtube(self):
        about = ytar.wordset("يوتيوب قناة قناتك قناتي مشترك مشتركين مشاهدات شورتس مونتاج")
        hits = [f["id"] for f in hookcheck.FORMULAS if any(ytar.count_in(f.get(k, ""), about) for k in EXAMPLES)]
        self.assertLessEqual(len(hits), 3, hits)

    def test_unseen_hooks_from_other_niches(self):
        for t, want in (("كل إمبراطورية كبيرة بدأت من قرية صغيرة", "the-origin"),
                        ("هذه فاتورة الكهرباء في بيتي بعد التغيير", "the-receipt"),
                        ("خمس مدن لازم تزورها بالشتا", "the-list"),
                        ("المطعم ده وصل من طاولة واحدة لعشر فروع", "someone-elses-result"),
                        ("لو ابنك بيكره المذاكرة اسمع الكلام ده", "the-direct-address"),
                        ("اشتغلت بالبنك سنين، وما حدا بيقلك هالشي عن القرض", "the-insider"),
                        ("محد يقول لك وش يصير داخل الورشة", "the-insider")):
            self.assertEqual((hookcheck.classify(t)[0] or {}).get("id"), want, t)

    def test_greetings_match_nothing(self):
        for t in GREETINGS:
            self.assertEqual(hookcheck.classify(t), (None, 0), t)


class Checks(unittest.TestCase):
    def test_no_number_and_expected_notes(self):
        r = hookcheck.check("ليه بتخسر مشاهدينك في أول ٣٠ ثانية من الفيديو؟")
        self.assertEqual(r["notes"], [])
        self.assertNotIn("verdict", r)
        for t in GREETINGS:
            self.assertFalse(hookcheck.check(t)["checks"]["opening"], t)
        self.assertFalse(hookcheck.check(GREETINGS[2])["checks"]["plain"])

    def test_length_band(self):
        self.assertEqual([hookcheck.check("كلمة " * n)["checks"]["length"] for n in (6, 7, 20, 21)],
                         [False, True, True, False])

    def test_word_lists(self):
        self.assertEqual(ytar.count_you("وهيك لهيك كليك التحكم عليكم معكم"), 0)
        self.assertEqual(ytar.count_you("قناتك إلك وعندكم"), 3)
        for so in ("وعشان كده", "وعشان كذا", "مشان هيك"):
            self.assertFalse(ytar.CLOSED.search(ytar.norm(so)), so)
        self.assertTrue(ytar.CLOSED.search(ytar.norm("عشان تكبر قناتك")))
        for t in ("بست دقايق", "ثلاثين يومًا", "تلاتين ثانية"):
            self.assertTrue(ytar.CONCRETE.search(ytar.norm(t)), t)


class Cli(unittest.TestCase):
    def test_json_keeps_order_from_bom_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "hooks.txt")
            with open(p, "w", encoding="utf-8-sig") as f:
                f.write(GREETINGS[0] + "\n\nليه بتخسر مشاهدينك في أول ٣٠ ثانية؟\n")
            rows = json.loads(run("--json", p).stdout)
            self.assertEqual([r["hook"][:2] for r in rows], ["مر", "لي"])
            self.assertIn("الصيغة", run(p).stdout)

    def test_errors_are_arabic(self):
        for args in (("missing.txt",), ("--hook",), ("--hook", " "), ("--bad",)):
            r = run(*args)
            self.assertEqual(r.returncode, 1, args)
            self.assertIn("خطأ", r.stderr)


if __name__ == "__main__":
    unittest.main()
