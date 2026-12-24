import contextlib, io, json, os, shutil, sys, tempfile, unittest
from unittest import mock
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "yt-video-ar")
sys.path.insert(0, ROOT)
import video

HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
try:
    HAS_CHROME = bool(video.find_chrome())
except video.VideoError:
    HAS_CHROME = False

CLIP = {"duration": 6.0, "video": {"w": 1280, "h": 720, "fps": 25, "hdr": False}, "audio": True}
VOICE = {"duration": 2.4, "video": None, "audio": True}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name
        for name in ("a.html", "clip.mp4", "voice.wav", "music.mp3", "scenes.json"):
            open(os.path.join(self.dir, name), "w").close()

    def path(self, name):
        return os.path.join(self.dir, name)

    def load(self, scenes, **top):
        with open(self.path("scenes.json"), "w", encoding="utf-8") as f:
            json.dump(dict(top, scenes=scenes), f)
        return video.load(self.path("scenes.json"), probe=lambda p: CLIP if p.endswith("mp4") else VOICE)

    def bad(self, message, scenes, **top):
        with self.assertRaises(video.VideoError) as e:
            self.load(scenes, **top)
        self.assertIn(message, str(e.exception))


class Scenes(Base):
    def test_defaults_and_paths(self):
        p = self.load([{"type": "code", "src": "a.html", "duration": 2}])
        self.assertEqual((p["w"], p["h"], p["fps"]), (1920, 1080, 30))
        self.assertEqual(p["scenes"][0]["src"], self.path("a.html"))

    def test_length_follows_voice_or_clip(self):
        p = self.load([{"type": "code", "src": "a.html", "voice": "voice.wav"},
                       {"type": "clip", "src": "clip.mp4", "from": 1.5}])
        self.assertEqual([s["duration"] for s in p["scenes"]], [2.4, 4.5])

    def test_silence_around_voice(self):
        code = {"type": "code", "src": "a.html", "voice": "voice.wav", "silence_before": 0.3, "silence_after": 0.5}
        self.assertAlmostEqual(self.load([code])["scenes"][0]["duration"], 3.2)
        self.bad("سينقطع الكلام", [dict(code, duration=2.8)])
        self.bad("silence_after", [dict(code, silence_after=-1)])
        self.bad("silence_before", [{"type": "code", "src": "a.html", "duration": 2, "silence_before": 1}])

    def test_errors(self):
        code = {"type": "code", "src": "a.html", "duration": 2}
        clip = {"type": "clip", "src": "clip.mp4"}
        self.bad("قائمة", [])
        self.bad("size", [code], size="1921x1080")
        self.bad("fps", [code], fps=0)
        self.bad("type", [{"type": "gif"}])
        self.bad("غير موجود", [dict(code, src="no.html")])
        self.bad("duration", [{"type": "code", "src": "a.html"}])
        self.bad("duration", [dict(code, duration=True)])
        self.bad("سينقطع الكلام", [dict(code, voice="voice.wav", duration=1)])
        self.bad("سينقطع الكلام", [code], voice="voice.wav")
        self.bad("المتبقي", [dict(clip, **{"from": 4, "duration": 3})])
        self.bad("المتبقي", [dict(clip, **{"from": 9, "duration": 1})])
        self.bad("مصدر كلام واحدا", [dict(clip, sound=True, voice="voice.wav")])

    def test_every_error_is_reported_at_once(self):
        self.bad("المشهد 2", [{"type": "x"}, {"type": "y"}])

    def test_missing_or_broken_file(self):
        with self.assertRaises(video.VideoError):
            video.load(self.path("none.json"))
        with self.assertRaises(video.VideoError):
            video.load(self.path("a.html"))


class Timing(unittest.TestCase):
    def test_rounding_does_not_drift(self):
        counts = video.frame_counts([1.01] * 100, 30)
        self.assertEqual(sum(counts), 3030)
        self.assertLessEqual(max(counts) - min(counts), 1)

    def test_locate(self):
        self.assertEqual([video.locate([3, 2], f) for f in (0, 2, 3, 4)], [(0, 0), (0, 2), (1, 0), (1, 1)])
        with self.assertRaises(video.VideoError):
            video.locate([3, 2], 5)

    def test_sheet_has_three_stills_per_scene(self):
        for scenes, w, h, tile in ((3, 1920, 1080, "tile=3x3"), (9, 1080, 1920, "tile=6x5"), (30, 1080, 1920, "tile=12x8")):
            graph = video.sheet_cmd("v", [10] * scenes, "o", w, h)[7]
            self.assertEqual(graph.count("eq("), scenes * 3)
            self.assertIn(tile, graph)

    def test_every_scene_gets_a_frame(self):
        self.assertEqual(video.frame_counts([0.01, 1], 10), [1, 9])


class Args(Base):
    def test_fit(self):
        self.assertIn("crop=1080:1920", video.fit_filter("cover", 1080, 1920))
        self.assertIn("pad=1080:1920", video.fit_filter("contain", 1080, 1920))

    def test_clip_is_trimmed_before_input(self):
        s = {"type": "clip", "src": "/x/my clip.mp4", "from": 2.5, "fit": "cover"}
        cmd = video.media_cmd(s, 90, 1920, 1080, 30, "/x/t.png", "/x/o.mp4", False)
        self.assertLess(cmd.index("-ss"), cmd.index("/x/my clip.mp4"))
        self.assertEqual(cmd[cmd.index("-frames:v") + 1], "90")
        self.assertIn("overlay", cmd[cmd.index("-filter_complex") + 1])

    def test_silent_video_has_no_audio_graph(self):
        cmd = video.join_cmd({"scenes": [{}, {}]}, [30, 30], 30, "l", "o.mp4")
        self.assertNotIn("-filter_complex", cmd)

    def test_sound_inputs_line_up(self):
        p = {"scenes": [{"voice": "v1"}, {}, {"sound": True, "src": "c.mp4", "from": 1}],
             "music": "m", "music_volume": 0.2}
        cmd = video.join_cmd(p, [30, 60, 30], 30, "l", "o.mp4")
        self.assertEqual([cmd[i + 1] for i, x in enumerate(cmd) if x == "-i"], ["l", "v1", "c.mp4", "m"])
        graph = cmd[cmd.index("-filter_complex") + 1]
        for part in ("[1:a:0]", "[2:a:0]", "[3:a:0]", "concat=n=3", "amix=inputs=2", "volume=0.2"):
            self.assertIn(part, graph)

    def test_silence_before_delays_only_its_scene(self):
        p = {"scenes": [{"voice": "a", "silence_before": 0.3}, {"voice": "b", "silence_before": 0}]}
        graph = video.join_cmd(p, [30, 30], 30, "l", "o.mp4")
        graph = graph[graph.index("-filter_complex") + 1]
        self.assertEqual(graph.count("adelay"), 1)
        self.assertIn("adelay=300:all=1,apad", graph)

    def test_output_protection(self):
        p = {"scenes": [{"src": self.path("clip.mp4")}]}
        with self.assertRaises(video.VideoError):
            video.check_out(self.path("clip.mp4"), p, self.path("scenes.json"), True)
        with self.assertRaises(video.VideoError):
            video.check_out(self.path("music.mp3"), p, self.path("scenes.json"), False)
        video.check_out(self.path("music.mp3"), p, self.path("scenes.json"), True)
        video.check_out(self.path("new.mp4"), p, self.path("scenes.json"), False)

    def test_overlay_text_is_escaped(self):
        page = video.overlay_html("أ < ب\nج", 1080, 1920)
        self.assertIn("أ &lt; ب<br>ج", page)
        self.assertIn('dir="rtl"', page)


class Cli(Base):
    def run_cli(self, *args):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            return video.main(list(args)), err.getvalue()

    def test_bad_command(self):
        code, err = self.run_cli("nope")
        self.assertEqual(code, 1)
        self.assertIn("أمر غير صحيح", err)

    def test_missing_programs(self):
        with mock.patch.object(video.shutil, "which", return_value=None):
            code, err = self.run_cli("draft", "x.json", "--out", "o.mp4")
            self.assertEqual(code, 1)
            self.assertIn("ffmpeg", err)
            with mock.patch.object(video.os.path, "exists", return_value=False):
                with self.assertRaises(video.VideoError) as e:
                    video.find_chrome()
        self.assertIn("Chrome", str(e.exception))

    @unittest.skipUnless(HAS_FFMPEG and HAS_CHROME, "ffmpeg أو Chrome غير موجود")
    def test_render_example_draft(self):
        out = self.path("d.mp4")
        code, err = self.run_cli("draft", os.path.join(ROOT, "example", "scenes.json"), "--out", out)
        self.assertEqual((code, err), (0, ""))
        info = video.probe(out)
        self.assertAlmostEqual(info["duration"], 6, places=1)
        self.assertEqual((info["video"]["w"], info["video"]["h"]), (640, 360))
        self.assertTrue(os.path.getsize(self.path("d.png")) > 10000)

    @unittest.skipUnless(HAS_FFMPEG and HAS_CHROME, "ffmpeg أو Chrome غير موجود")
    def test_stills_are_full_size(self):
        video.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=red:s=320x180:r=25:d=3", self.path("clip.mp4")])
        with open(self.path("a.html"), "w") as f:
            f.write("<style>body{background:#00f}</style>")
        with open(self.path("scenes.json"), "w") as f:
            json.dump({"size": "640x360", "scenes": [{"type": "code", "src": "a.html", "duration": 1},
                                                     {"type": "clip", "src": "clip.mp4", "text": "نص"}]}, f)
        args = ("still", self.path("scenes.json"), "--out", self.path("s"), "--at")
        self.assertEqual(self.run_cli(*args, "0.5", "3"), (0, ""))
        colours = []
        for name in ("still-0000.50.png", "still-0003.00.png"):
            info = video.probe(os.path.join(self.dir, "s", name))["video"]
            self.assertEqual((info["w"], info["h"]), (640, 360))
            colours.append(video.run(["ffmpeg", "-v", "error", "-i", os.path.join(self.dir, "s", name), "-vf", "crop=2:2:0:0,scale=1:1",
                                      "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]).stdout)
        self.assertGreater(colours[0][2], 200)
        self.assertGreater(colours[1][0], 200)
        self.assertEqual(self.run_cli(*args, "0.5")[0], 1)  # never overwrites without --force
        self.assertEqual(self.run_cli(*args, "9")[0], 1)

    @unittest.skipUnless(HAS_FFMPEG and HAS_CHROME, "ffmpeg أو Chrome غير موجود")
    def test_broken_scene_stops_and_leaves_nothing(self):
        with open(self.path("a.html"), "w") as f:
            f.write("<script>oops()</script>")
        with open(self.path("scenes.json"), "w") as f:
            json.dump({"scenes": [{"type": "code", "src": "a.html", "duration": 1}]}, f)
        before = set(os.listdir(self.dir))
        code, err = self.run_cli("draft", self.path("scenes.json"), "--out", self.path("d.mp4"))
        self.assertEqual(code, 1)
        self.assertIn("المشهد 1", err)
        self.assertEqual(set(os.listdir(self.dir)), before)


if __name__ == "__main__":
    unittest.main()
