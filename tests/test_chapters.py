import json, os, subprocess, sys, tempfile, unittest
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills")
sys.path.insert(0, os.path.join(ROOT, "yt-chapters-ar"))
import chapters

SECTIONS = [["الإضاءة أهم من الكاميرا", "حط الإضاءة قدامك", "والإضاءة الطبيعية مجانية"],
            ["الصوت بيخرب التصوير", "اشتري ميكروفون رخيص", "الميكروفون قريب من الصوت"],
            ["المونتاج بياخد وقت", "ابدأ المونتاج بالقص", "وبالمونتاج شيل السكتات"]]
# each section: three 5-second cues, then a 3-second pause
CUES = [(n * 18 + i * 5, n * 18 + i * 5 + 5, t) for n, s in enumerate(SECTIONS) for i, t in enumerate(s)]


class Chapters(unittest.TestCase):
    def test_boundaries_and_arabic_titles(self):
        c = chapters.build(CUES, 3)
        self.assertEqual([x["label"] for x in c], ["00:00", "00:18", "00:36"])
        for x, word in zip(c, ("الإضاءة", "الصوت", "المونتاج")):
            self.assertIn(word, x["draft_title"].split())
        self.assertEqual(chapters.problems(c), [])

    def test_minimum_length_holds_for_any_target(self):
        c = chapters.build(CUES, 50)
        self.assertGreaterEqual(min(x["seconds"] for x in c), 10)
        self.assertEqual(chapters.problems(c), [])

    def test_invalid_lists_are_reported(self):
        self.assertEqual(len(chapters.problems([])), 2)
        self.assertEqual(len(chapters.problems(chapters.build(CUES[:3], 7))), 1)
        bad = [{"start": 5, "label": "00:05", "seconds": 4}] + [{"start": 9, "label": "00:09", "seconds": 20}] * 2
        self.assertEqual(len(chapters.problems(bad)), 2)

    def test_no_topic_words(self):
        self.assertEqual(chapters.build([(0, 30, "يعني هذا هو اممممم وفي ومن")], 3)[0]["draft_title"], "القسم 1")

    def test_cli(self):
        fd, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump([{"start": a, "end": b, "text": t} for a, b, t in CUES], fh)
        tool = os.path.join(ROOT, "yt-chapters-ar", "chapters.py")
        r = subprocess.run([sys.executable, tool, path, "--target", "3", "--json"], capture_output=True, encoding="utf-8")
        d = json.loads(r.stdout)
        self.assertTrue(d["valid"])
        self.assertEqual(len(d["chapters"]), 3)


if __name__ == "__main__":
    unittest.main()
