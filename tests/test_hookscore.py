import json, os, re, subprocess, sys, tempfile, unittest

SKILL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "yt-script-ar")
sys.path.insert(0, SKILL)
import hookscore, ytar

EXAMPLES = ("example", "example_shami", "example_masri", "example_khaleeji")
GREETINGS = ("مرحبا يا جماعة، أهلًا وسهلًا فيكم بفيديو جديد على القناة",
             "السلام عليكم ورحمة الله وبركاته، معكم أحمد في فيديو جديد",
             "أهلًا بكم، اليوم سنتحدث عن موضوع رهيب ومذهل جدًا")


def run(*args):
    return subprocess.run([sys.executable, os.path.join(SKILL, "hookscore.py"), *args], capture_output=True,
                          text=True, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})


class Formulas(unittest.TestCase):
    def test_21_complete_formulas(self):
        self.assertEqual(len({f["id"] for f in hookscore.FORMULAS}), 21)
        for f in hookscore.FORMULAS:
            for key in ("name", "name_en", "shape", "fails_when", "match", *EXAMPLES):
                self.assertTrue(f.get(key), (f["id"], key))

    def test_examples_match_and_classify_as_their_own_formula(self):
        for f in hookscore.FORMULAS:
            for key in EXAMPLES:
                with self.subTest(f["id"], example=key):
                    self.assertTrue(any(re.search(p, ytar.norm(f[key])) for p in f["match"]))
                    self.assertEqual(hookscore.classify(f[key])[0]["id"], f["id"])

    def test_greetings_match_nothing(self):
        for t in GREETINGS:
            self.assertEqual(hookscore.classify(t), (None, 0), t)


class Score(unittest.TestCase):
    def test_direct_hook_beats_greeting(self):
        direct = ("هذا الخطأ يجعلك تخسر نصف مشاهديك قبل الثانية ٣٠، لكن إصلاحه سهل",
                  "ليش عم تخسر مشاهدينك بأول ٣٠ ثانية من الفيديو؟",
                  "ليه بتخسر مشاهدينك في أول ٣٠ ثانية من الفيديو؟",
                  "ليش تخسر مشاهدينك في أول ٣٠ ثانية من الفيديو؟")
        worst = min(hookscore.score(t)["verdict"] for t in direct)
        self.assertGreater(worst, 10 + max(hookscore.score(t)["verdict"] for t in GREETINGS))

    def test_verdict_formula(self):
        r = hookscore.score("ليه بتخسر مشاهدينك في أول ٣٠ ثانية من الفيديو؟")
        v = list(r["properties"].values())
        self.assertEqual(len(v), 5)
        self.assertEqual(r["verdict"], round(0.6 * sum(v) / 5 + 0.4 * min(v)))

    def test_length_band(self):
        self.assertEqual([hookscore.brevity("كلمة " * n) for n in (0, 6, 7, 20, 21)], [0, 89, 100, 100, 93])

    def test_dialects_score_alike(self):
        for f in hookscore.FORMULAS:
            v = [hookscore.score(f[k])["verdict"] for k in EXAMPLES]
            self.assertLessEqual(max(v) - min(v), 10, f["id"])

    def test_word_lists(self):
        self.assertEqual(ytar.count_you("وهيك لهيك كليك التحكم عليكم معكم"), 0)
        self.assertEqual(ytar.count_you("قناتك إلك وعندكم"), 3)
        for so in ("وعشان كده", "وعشان كذا", "مشان هيك"):
            self.assertFalse(ytar.CLOSED.search(ytar.norm(so)), so)
        self.assertTrue(ytar.CLOSED.search(ytar.norm("عشان تكبر قناتك")))
        for t in ("بست دقايق", "ثلاثين يومًا", "تلاتين ثانية"):
            self.assertTrue(ytar.CONCRETE.search(ytar.norm(t)), t)


class Cli(unittest.TestCase):
    def test_ranked_json_from_bom_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "hooks.txt")
            with open(p, "w", encoding="utf-8-sig") as f:
                f.write(GREETINGS[0] + "\n\nليه بتخسر مشاهدينك في أول ٣٠ ثانية؟\n")
            rows = json.loads(run("--json", p).stdout)
            self.assertEqual([r["hook"][:2] for r in rows], ["لي", "مر"])
            self.assertIn("الأقوى", run(p).stdout)

    def test_errors_are_arabic(self):
        for args in (("missing.txt",), ("--hook",), ("--hook", " "), ("--bad",)):
            r = run(*args)
            self.assertEqual(r.returncode, 1, args)
            self.assertIn("خطأ", r.stderr)


if __name__ == "__main__":
    unittest.main()
