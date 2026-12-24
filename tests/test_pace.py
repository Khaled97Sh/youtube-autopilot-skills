import os, shutil, subprocess, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "yt-auto-ar"))
import pace


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg")
class Pace(unittest.TestCase):
    def check(self, picture, sound, hook, words):
        with tempfile.TemporaryDirectory() as d:
            for x in ("text", "voice"):
                os.mkdir(os.path.join(d, x))
            with open(os.path.join(d, "text", "1.txt"), "w") as f:
                f.write("word " * words)
            ff = ["ffmpeg", "-v", "error", "-f", "lavfi", "-i"]
            subprocess.run([*ff, f"sine=d={hook}", os.path.join(d, "voice", "1.wav")], check=True)
            subprocess.run([*ff, f"{picture}=s=160x284:r=10:d=6", "-f", "lavfi", "-i", sound, "-shortest",
                            os.path.join(d, "v.mp4")], check=True)
            return " ".join(pace.problems(os.path.join(d, "v.mp4"), d, "en"))

    def test_fast_video_passes(self):
        self.assertEqual(self.check("testsrc2", "sine=d=6", 3, 18), "")

    def test_slow_video_names_every_problem(self):
        found = self.check("color", "aevalsrc='if(between(t,2,4),0,sin(2764*t))':d=6", 5, 6)
        for part in ("hook takes 5.0", "spoken words", "stands still for", "Silence for 2.0"):
            self.assertIn(part, found)


if __name__ == "__main__":
    unittest.main()
