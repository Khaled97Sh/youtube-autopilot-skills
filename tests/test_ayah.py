import hashlib, json, os, re, subprocess, sys, tempfile, unittest
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills")
SKILL = os.path.join(ROOT, "yt-sources-ar")
sys.path.insert(0, SKILL)
import ayah

TOOL = os.path.join(SKILL, "ayah.py")


def one(text, surah=None):
    quotes, _, _ = ayah.check(text, surah)
    assert len(quotes) == 1, quotes
    return quotes[0]


def run(*args):
    return subprocess.run([sys.executable, TOOL, *args], capture_output=True, encoding="utf-8")


class Text(unittest.TestCase):
    def test_files_are_the_unmodified_download(self):
        with open(os.path.join(SKILL, "SOURCES.md"), encoding="utf-8") as f:
            sums = dict(re.findall(r"`(quran-\w+\.txt)`.*`([0-9a-f]{64})`", f.read()))
        self.assertEqual(len(sums), 2)
        for name, want in sums.items():
            with open(os.path.join(SKILL, name), "rb") as f:
                data = f.read()
            self.assertEqual(hashlib.sha256(data).hexdigest(), want)
            self.assertIn(b"PLEASE DO NOT REMOVE OR CHANGE THIS COPYRIGHT BLOCK", data)

    def test_counts_and_basmala(self):
        for q in ayah.texts():
            self.assertEqual((len(q.surah), len(q.ayat)), (114, 6236))
        simple = ayah.texts()[0]
        self.assertEqual(simple.ayat[2, 1], "الم")
        self.assertTrue(simple.ayat[1, 1].startswith("بِسْمِ"))
        self.assertTrue(simple.ayat[9, 1].startswith("بَرَاءَةٌ"))

    def test_every_ayah_is_an_exact_match_of_itself(self):
        for q in ayah.texts():
            for place in list(q.ayat)[::700]:
                self.assertIn((place, place, "exact"), [(h.first, h.last, h.status) for h in ayah.find(q.ayat[place])])


class Compare(unittest.TestCase):
    def status(self, text):
        return one(f"﴿{text}﴾")["status"]

    def test_exact(self):
        self.assertEqual(self.status("وَازْدَادُوا تِسْعًا"), "exact")
        self.assertEqual(self.status("وَازْدَادُوا تِسْعاً"), "exact")      # tanween typed on the alef
        self.assertEqual(self.status("وَٱزْدَادُوا۟ تِسْعًا"), "exact")      # Uthmani

    def test_spelling_only(self):
        for t in ("ولبثوا في كهفهم ثلاثمئة سنين", "وسع كرسيه السموات والأرض ولا يؤوده حفظهما",
                  "ربنا اتنا من لدنك رحمه"):
            self.assertEqual(self.status(t), "spelling", t)

    def test_wrong_vowel_is_called_out(self):
        q = one("﴿أن الله بريء من المشركين ورسولِه﴾ (التوبة: 3)")
        self.assertIn("تشكيل مخالف", q["hits"][0].notes[0][0])
        self.assertEqual(q["hits"][0].notes[0][2], "وَرَسُولُهُ")

    def test_changed_dropped_and_added_words(self):
        for t, wrote, right in (("نحن نقص عليك أجمل القصص", "أجمل", "أَحْسَنَ"),
                                ("إنهم فتية بربهم وزدناهم هدى", "", "آمَنُوا"),
                                ("إنهم فتية آمنوا جميعا بربهم وزدناهم هدى", "جميعا", "")):
            q = one(f"﴿{t}﴾")
            self.assertEqual(q["status"], "wording", t)
            self.assertEqual([n[1:] for n in q["hits"][0].notes], [(wrote, right)])

    def test_inna_and_anna_are_different_words(self):
        self.assertEqual(self.status("أنا فتحنا لك فتحا مبينا"), "wording")

    def test_part_of_a_word_is_not_a_match(self):
        self.assertNotIn(self.status("بنا آتنا من لدنك رحمة"), ("exact", "spelling"))

    def test_hadith_and_plain_speech_are_not_found(self):
        for t in ("إنما الأعمال بالنيات وإنما لكل امرئ ما نوى", "كيف حالك اليوم يا أخي وماذا تريد من السوق"):
            self.assertEqual(one(f"«{t}»")["status"], "missing")

    def test_two_ayat_in_a_row_and_ellipsis(self):
        h = one("﴿قل هو الله أحد (1) الله الصمد﴾")["hits"][0]
        self.assertEqual((h.first, h.last), ((112, 1), (112, 2)))
        quotes, _, _ = ayah.check("﴿يا أيها الذين آمنوا اصبروا ... لعلكم تفلحون﴾ [آل عمران: 200]")
        self.assertEqual([q["reference_ok"] for q in quotes], [True, True])


class References(unittest.TestCase):
    def test_forms(self):
        for t in ("(الكهف: 10)", "[الكهف ١٠]", "(سورة الكهف، الآية 10)", "(18:10)", "(الآية 10 من سورة الكهف)",
                  "(الآيتان 9 و10)", "(الآيات 9 - 12)"):
            q = one(f"سورة الكهف. «ربنا آتنا من لدنك رحمة» {t}")
            self.assertIs(q["reference_ok"], True, t)

    def test_wrong_number(self):
        q = one("«ربنا آتنا من لدنك رحمة» (الكهف: 13)")
        self.assertIs(q["reference_ok"], False)
        self.assertEqual(q["hits"][0].first, (18, 10))

    def test_reference_belongs_to_its_own_quote(self):
        quotes, alone, _ = ayah.check("آمنوا (الآية 13). وقالوا: «ربنا رب السماوات والأرض» (الآية 14).", 18)
        self.assertEqual(quotes[0]["cited"], [(18, 14)])
        self.assertEqual(alone, [(18, 13)])

    def test_warnings(self):
        for t, word in (("(الكهف: 111)", "لا توجد آية"), ("(الآية 5)", "بلا اسم سورة"), ("﴿قل هو الله", "لم يُفحص")):
            self.assertTrue(any(word in w for w in ayah.check(t)[2]), t)
        self.assertEqual(ayah.check("الموسيقى تبدأ (1:20)")[1:], ([], []))

    def test_reversed_brackets(self):
        self.assertEqual(one("﴾قل هو الله أحد﴿")["status"], "spelling")


class Cli(unittest.TestCase):
    def test_check_json(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "s.txt")
            with open(path, "w", encoding="utf-8-sig") as f:
                f.write("«ربكم أعلم بما لبثتم» (الآية 19)")
            r = run("check", path, "--surah", "الكهف", "--json")
        self.assertEqual(r.returncode, 0, r.stderr)
        q = json.loads(r.stdout)["quotes"][0]
        self.assertIs(q["reference_ok"], True)
        self.assertIn(q["hits"][0]["quran"], ayah.texts()[0].ayat[18, 19])  # shown exactly as in the file

    def test_get_and_errors(self):
        self.assertIn("ثَلَاثَ مِائَةٍ", run("get", "الكهف:25").stdout)
        for args in (("get", "18:111"), ("get", "x"), ("find", "abc"), ("check", "/no/file"), ("compare", "/no/file"), ("bad", "x"), ()):
            r = run(*args)
            self.assertNotEqual(r.returncode, 0)
            self.assertTrue(r.stderr.startswith("خطأ"), r.stderr)

    def test_get_part(self):
        full = ayah.texts()[0].ayat[18, 25]
        words = full.split(" ")
        part = " ".join(words[3:6])
        r = run("get", "18:25", "--part", part, "--json")
        self.assertEqual(json.loads(r.stdout)[0]["text"], part)
        marks = part.replace("\u064E", "", 1)
        for wrong in (marks, part[1:], " ".join(words[::2]), "", part + " "):
            self.assertFalse(ayah.is_part(wrong, full), wrong)
        r = run("get", "18:25", "--part", marks)
        self.assertTrue(r.returncode and r.stderr.startswith("خطأ"), r.stderr)


class Screen(unittest.TestCase):
    FULL = ayah.texts()[0].ayat[18, 25]

    def compare(self, scenes, page=""):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "a.html"), "w", encoding="utf-8") as f:
                f.write(page)
            path = os.path.join(d, "scenes.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"scenes": [dict(s, type="code", src="a.html") for s in scenes]}, f)
            return ayah.compare_screen(path)

    def passes(self, *args):
        results = self.compare(*args)
        return bool(results) and all(ok for ok, _, _ in results)

    def test_same_text_passes(self):
        lines = self.FULL.replace(" ", "\n", 1)
        for text in (self.FULL, lines, f"﴿{self.FULL}﴾", self.FULL.rsplit(" ", 2)[0]):
            self.assertTrue(self.passes([{"text": text, "ayah": "18:25"}, {"text": "عنوان عادي"}]), text)

    def test_any_difference_fails(self):
        f = self.FULL
        for text in (f.replace("\u064E", "", 1), f.replace("\u064E", "\u0650", 1), f.replace("ث", "ت", 1), f[:-1], f[1:],
                     f + " نص", f.replace(" ", "\u00A0", 1), f.replace(" ", "", 1), ""):
            self.assertFalse(self.passes([{"text": text, "ayah": "18:25"}]), text)
        self.assertIn("U+", self.compare([{"text": f.replace("ث", "ت", 1), "ayah": "18:25"}])[0][2])

    def test_ayah_without_number_and_empty_file(self):
        self.assertFalse(self.passes([{"text": self.FULL}]))
        self.assertFalse(self.passes([{"text": "﴿نص﴾"}]))
        self.assertFalse(self.passes([{"text": "عنوان"}]))

    def test_exit_code(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "a.html")
            for text, code in ((self.FULL, 0), (self.FULL.replace("\u064E", "", 1), 1)):
                with open(path, "w", encoding="utf-8") as f:
                    f.write(f'<p data-ayah="18:25">{text}</p>')
                self.assertEqual(run("compare", path).returncode, code)

    def test_html(self):
        a, b = self.FULL.split(" ", 1)
        good = f'<style>p{{}}</style><p data-ayah="18:25"><span>{a}</span><br>\n{b}</p><small>سورة الكهف</small>'
        self.assertTrue(self.passes([{}], good))
        self.assertFalse(self.passes([{}], good.replace("\u0650", "", 1)))
        self.assertFalse(self.passes([{}], good + f"<p>﴿{self.FULL}﴾</p>"))


if __name__ == "__main__":
    unittest.main()
