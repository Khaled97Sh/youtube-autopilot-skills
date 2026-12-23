import json, os, subprocess, sys, tempfile, unittest
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills")
sys.path.insert(0, os.path.join(ROOT, "yt-edit-ar"))
import deadair

TOOL = os.path.join(ROOT, "yt-edit-ar", "deadair.py")
SRT = """1
00:00:00,000 --> 00:00:02,000
اليوم رح نحكي

2
00:00:03,000 --> 00:00:04,000
اممممم يعني

3
00:00:05,000 --> 00:00:09,000
اليَوم رح نحكي عن الإضاءة

4
00:00:09,100 --> 00:00:10,000
٣٠

5
00:00:12,000 --> 00:00:13,000
آآآه

6
00:00:13,000 --> 00:00:15,000
هاي أهم نقطة بالموضوع
"""


def write(text, ext, **kw):
    fd, path = tempfile.mkstemp(suffix=ext)
    with os.fdopen(fd, "w", encoding=kw.get("encoding", "utf-8")) as fh:
        fh.write(text)
    return path


def run(*args):
    return subprocess.run([sys.executable, TOOL, *args], capture_output=True, encoding="utf-8")


class DeadAir(unittest.TestCase):
    def test_cuts_do_not_overlap_or_double_count(self):
        d = json.loads(run(write(SRT, ".srt"), "--json").stdout)
        self.assertEqual([c["kind"] for c in d["cuts"]], ["REPEAT", "DEAD", "FILLER"])
        self.assertEqual((d["cuts"][0]["start"], d["cuts"][0]["end"]), (0, 5))
        for a, b in zip(d["cuts"], d["cuts"][1:]):
            self.assertLessEqual(a["end"], b["start"])
        self.assertAlmostEqual(d["removed"], 5 + 1.55 + 1)
        self.assertAlmostEqual(d["out"], 15 - 7.55)

    def test_filler_is_conservative(self):
        for t in ("اممم", "يعني، آه", "um, so", "بصراحة يعني"):
            self.assertTrue(deadair.is_filler(t), t)
        for t in ("نعم", "طيب", "يعني طيب", "هيك", "تمام", "هم", "أم", "يعني الإضاءة أهم", "♪", "يعني؟"):
            self.assertFalse(deadair.is_filler(t), t)
        self.assertFalse(deadair.is_filler("آه", "جربتها قبل؟"))

    def test_retake_must_contain_the_first_try(self):
        kinds = lambda a, b: [c["kind"] for c in deadair.find_cuts([(0, 2, a), (2, 4, b)])]
        self.assertEqual(kinds("يعني أول شي لازم", "أول شي لازم تعرفه"), ["REPEAT"])
        self.assertEqual(kinds("أول شي لازم تعرفه اليوم", "أول شي لازم"), [])
        self.assertEqual(kinds("نعم أكيد", "نعم أكيد طبعا"), [])

    def test_overlapping_cues_never_cut_speech(self):
        cues = [(0, 10, "جملة طويلة فيها كلام"), (2, 3, "اممم"), (10.2, 12, "جملة ثانية")]
        self.assertEqual(deadair.find_cuts(cues), [])

    def test_formats(self):
        self.assertEqual(deadair.load(write(SRT, ".srt"))[3], (9.1, 10.0, "٣٠"))
        seg = [{"start": 0, "end": 1, "text": " أهلا "}, {"start": 1, "end": 2, "text": ""}]
        for d in (seg, {"segments": seg}):
            self.assertEqual(deadair.load(write(json.dumps(d), ".json")), [(0, 1, "أهلا")])
        vtt = ("WEBVTT\n\n00:01.000 --> 00:03.000 align:start\n \nأول<00:00:02.000><c> سطر</c>\n\n"
               "00:03.000 --> 00:03.010\nأول سطر\n \n\n00:03.010 --> 00:05.000\nأول سطر\nثاني<00:00:04.000><c> سطر</c>\n")
        self.assertEqual(deadair.load(write(vtt, ".vtt")), [(1, 3, "أول سطر"), (3.01, 5, "ثاني سطر")])

    def test_errors_are_arabic(self):
        good = write(SRT, ".srt")
        for args, msg in ((["/no/such.srt"], "غير موجود"), ([good, "--flor", "1"], "خيار غير معروف"),
                          ([good, "--floor", "x"], "ليس رقمًا"), ([good, "--floor"], "يحتاج إلى قيمة"),
                          ([write("{}", ".json")], "لم أفهم"), ([write("نص", ".srt")], "لا يوجد كلام"),
                          ([write("اليوم رح نحكي", ".srt", encoding="cp1256")], "UTF-8")):
            r = run(*args)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn(msg, r.stderr)
            self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
