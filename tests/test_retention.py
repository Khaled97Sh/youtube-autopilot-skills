import json, os, subprocess, sys, tempfile, unittest
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills")
sys.path.insert(0, os.path.join(ROOT, "yt-retention-ar"))
import retention

TOOL = os.path.join(ROOT, "yt-retention-ar", "retention.py")
# a 600-second video: 20 points lost in the first 30 s, a 10-point cliff at 50%, otherwise -0.2 per 1%
YS = [100, 96, 92, 88, 84, 80] + [round(80 - 0.2 * i - (10 if i > 45 else 0), 1) for i in range(1, 96)]
AR = str.maketrans("0123456789.", "٠١٢٣٤٥٦٧٨٩٫")
ARABIC = "موضع الفيديو (٪),نسبة الاحتفاظ بالجمهور (٪)\n" + "".join(
    f"{x}٪,{y}٪\n".translate(AR) for x, y in enumerate(YS))
SRT = "1\n00:04:50,000 --> 00:05:04,000\nوقبل ما نكمل كلمة من الراعي\n\n2\n00:06:00,000 --> 00:06:05,000\nنرجع للموضوع\n"


def write(text, ext=".csv"):
    fd, path = tempfile.mkstemp(suffix=ext)
    with os.fdopen(fd, "w", encoding="utf-8-sig") as fh:
        fh.write(text)
    return path


def run(*args):
    return subprocess.run([sys.executable, TOOL, *args], capture_output=True, encoding="utf-8")


class Retention(unittest.TestCase):
    def test_arabic_csv_with_transcript(self):
        # flags before the file: the value of --duration must not be taken for the csv
        d = json.loads(run("--duration", "600", "--transcript", write(SRT, ".srt"), write(ARABIC), "--json").stdout)
        self.assertEqual((d["points"], d["axis"], d["hook_leak"]), (101, "percent", 20))
        self.assertEqual(len(d["cliffs"]), 2)
        cliff = [c for c in d["cliffs"] if not c["in_hook"]]
        self.assertEqual(len(cliff), 1)
        self.assertEqual((cliff[0]["at_seconds"], cliff[0]["lost"]), (300, 10.2))
        self.assertEqual(cliff[0]["said"], "وقبل ما نكمل كلمة من الراعي")
        self.assertAlmostEqual(d["slide_per_unit"], 0.2, places=2)
        self.assertAlmostEqual(d["slide_per_minute"], 2, places=1)

    def test_no_duration_says_so(self):
        r = run(write(ARABIC), "--transcript", write(SRT, ".srt"))
        self.assertIn("--duration", r.stdout)
        self.assertIn("أول 10%", r.stdout)

    def test_numbers(self):
        for s, n in (("٧٨٫٥٪", 78.5), ("78,5", 78.5), ("1,000", 1000), ("١٬٢٠٠", 1200), ("\u200f٥", 5), ("نص", None)):
            self.assertEqual(retention.number(s), n, s)

    def test_columns_found_by_name(self):
        rows, _ = retention.load_csv(write("الاحتفاظ النسبي;نسبة الاحتفاظ المطلقة;الموضع بالثواني\n1;90,5;10\n1;100;0\n"))
        self.assertEqual(rows, [(0, 100), (10, 90.5)])

    def test_axis(self):
        line = [(x, 100 - x / 2) for x in range(0, 61, 5)]
        self.assertEqual(retention.analyse(line)["axis"], "percent")
        self.assertEqual(retention.analyse(line, dur=60)["axis"], "seconds")
        self.assertEqual(retention.analyse(line, "الموضع بالثواني")["axis"], "seconds")
        ratio = retention.analyse([(x / 10, 1 - x / 20) for x in range(11)], dur=300)
        self.assertEqual((ratio["axis"], ratio["start"], ratio["hook_leak"]), ("percent", 100, 5))

    def test_steady_slide_has_no_cliffs(self):
        self.assertEqual(retention.analyse([(x, 100 - x * 0.9) for x in range(101)], dur=600)["cliffs"], [])

    def test_long_video_hook_is_between_points(self):
        # one point per minute: 30 seconds falls halfway down the first 40-point drop
        rows = [(0, 100)] + [(x, 60) for x in range(60, 6000, 60)]
        self.assertEqual(retention.analyse(rows)["hook_leak"], 20)

    def test_errors_are_arabic(self):
        for args, msg in ((["/no/such.csv"], "غير موجود"), ([write("a,b\n1,2\n")], "8 على الأقل"),
                          ([write(ARABIC), "--duration", "abc"], "ليس رقمًا"),
                          ([write(ARABIC), "--transcript", "/no/such.srt"], "غير موجود")):
            r = run(*args)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn(msg, r.stderr)
            self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
