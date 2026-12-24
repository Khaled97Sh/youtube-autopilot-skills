import json, os, subprocess, sys, tempfile, unittest
TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "yt-package-ar", "title.py")
sys.path.insert(0, os.path.dirname(TOOL))
import title


def kinds(t, thumb=None):
    return [k for k, _ in title.check(t, thumb)["issues"]]


def run(*args):
    return subprocess.run([sys.executable, TOOL, *args], capture_output=True, encoding="utf-8")


class Title(unittest.TestCase):
    def test_clean_title(self):
        self.assertEqual(kinds("جرّبت Claude لمدة 30 يومًا", "النتيجة؟"), [])

    def test_shouting(self):
        for t in ("فيديو رهييييب", "شوف النتيجة!!!", "معقول؟؟؟", "معقول؟!؟", "خبـــر اليوم", "مـحـمـد هنا", "ربح 🔥🔥🔥"):
            self.assertIn("shouting", kinds(t), t)

    def test_not_shouting(self):
        for t in ("كيف تتتبع مصاريفك", "معقول؟!", "رمضان 1447هـ", "عادات سيئين", "ربح 🔥👨‍👩‍👧", "علم 🇸🇾 🇪🇬", "الله"):
            self.assertNotIn("shouting", kinds(t), t)

    def test_stretched_word_is_still_vague(self):
        self.assertIn("vague", kinds("فيديو رهييييب"))

    def test_duplicate_ignores_prefix_tashkeel_and_spelling(self):
        for a, b in (("الفيديو الأول", "فيديو"), ("والفيديو", "بالفيديو"), ("القناة ماتت", "قناه"), ("الحَقِيقَة", "حقيقة")):
            self.assertIn("duplicate", kinds(a, b), (a, b))
        for a, b in (("بكرة نبدأ", "سكرة"), ("نبدأ من الصفر", "من هنا")):
            self.assertNotIn("duplicate", kinds(a, b), (a, b))

    def test_messages_keep_the_users_spelling(self):
        r = title.check("أفضل خطة في ثلاث دقائق", "الخطة")
        text = str(r["issues"] + r["good"])
        for w in ("أفضل", "الخطة", "ثلاث دقائق"):
            self.assertIn(w, text)

    def test_length_skips_tashkeel(self):
        self.assertEqual(title.check("الحَقِيقَةُ")["chars"], 7)
        self.assertNotIn("mobile", kinds("بَ" * 40))
        self.assertIn("mobile", kinds("با" * 20 + "ب"))
        self.assertNotIn("length", kinds("با" * 30))
        self.assertIn("length", kinds("با" * 30 + "ب"))

    def test_hard_limit_counts_what_youtube_receives(self):
        self.assertIn("length", kinds("بَ" * 51))

    def test_thumb_words(self):
        self.assertNotIn("thumb-length", kinds("عنوان", "كلام ثلاث كلمات"))
        self.assertIn("thumb-length", kinds("عنوان", "هنا أربع كلمات كاملة"))

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "t.txt")
            with open(path, "w", encoding="utf-8-sig") as f:
                f.write("أفضل فيديو رهييييب!!!\n\nخسرت 40% من قناتي\n")
            r = run(path, "--json")
            rows = json.loads(r.stdout)
            self.assertEqual([x["title"] for x in rows], ["أفضل فيديو رهييييب!!!", "خسرت 40% من قناتي"])
            self.assertNotIn("score", rows[0])
            for bad in ([], ["--bad"], ["--title"], ["--title", " "], [path, "--title", "x"], [d], [path + "x"]):
                r = run(*bad)
                self.assertEqual(r.returncode, 1, bad)
                self.assertTrue(r.stderr.startswith("خطأ:"), (bad, r.stderr))


if __name__ == "__main__":
    unittest.main()
