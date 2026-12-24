"""Claude, YouTube, the renderer and launchd are all replaced: nothing leaves this computer."""
import contextlib, io, json, os, sys, tempfile, unittest
from datetime import datetime, timedelta
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "yt-auto-ar"))
import auto

GOOD = {"status": "ready", "topic": "موضوع", "sources": [{"claim": "c", "url": "https://example.org", "verified": True}]}
INFO = {"duration": 5.0, "video": {"w": 1080, "h": 1920, "fps": 30, "hdr": False}, "audio": True}


class Auto(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.slow, self.fixes, self.size = [], [], None
        self.uploads, self.said, self.result, self.scene = [], [], dict(GOOD), {"type": "code", "text": "نص", "src": "a.html"}
        for name, value in (("ROOT", tmp.name), ("PLIST", tmp.name + "/x.plist"), ("make", self.make),
                            ("tell", self.said.append), ("channel_videos", lambda url: [])):
            p = mock.patch.object(auto, name, value)
            p.start()
            self.addCleanup(p.stop)
        for obj, name, value in ((auto.video, "main", self.render), (auto.video, "probe", lambda p: INFO),
                                 (auto.publish, "upload", self.upload),
                                 (auto.pace, "problems", lambda *a: self.slow.pop(0) if self.slow else [])):
            p = mock.patch.object(obj, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.cli("init", "--channel", "https://www.youtube.com/@test", "--lang", "en", "--voice", "gemini", "--approval",
                 "first2", "--format", "short", "--publish-at", "18:00", "--run-at", "10:00", "--made-for-kids", "no", "--synthetic", "yes")

    def cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            auto.main(list(args))
        return out.getvalue()

    def make(self, vid, fix=""):
        self.fixes.append(fix)
        folder = auto.path("videos", vid)
        for d in ("text", "voice"):
            os.makedirs(os.path.join(folder, d), exist_ok=True)
        with open(os.path.join(folder, "text", "1.txt"), "w") as f:
            f.write("one two three four five six seven eight")
        open(os.path.join(folder, "voice", "1.wav"), "w").close()
        open(os.path.join(folder, "a.html"), "w").close()
        auto.publish.write_json(os.path.join(folder, "scenes.json"), {
            "size": self.size or auto.SIZE[auto.state()["videos"][vid]["format"]],
            "scenes": [{**self.scene, "voice": "voice/1.wav"}]})
        # Claude tries to choose what only the owner may choose
        auto.publish.write_json(os.path.join(folder, "video.json"), {
            "file": "other.mp4", "title": "T", "description": "D", "privacy": "public", "madeForKids": True})
        return self.result

    def render(self, args):
        with open(args[args.index("--out") + 1], "wb") as f:
            f.write(b"\0\0\0\x18ftypmp42" + os.urandom(20))
        return 0

    def upload(self, file, yes=False, public_now=False):
        v = auto.publish.validate(file)
        self.uploads.append(v["body"])
        sha = auto.publish.fingerprint(v["file"])
        auto.publish.write_json(os.path.join(os.path.dirname(file), "uploaded.json"), {sha: {"url": "https://youtu.be/x"}})

    def videos(self):
        return auto.state()["videos"]

    def last(self):
        return list(self.videos())[-1]

    def test_first_two_wait_then_it_publishes_alone(self):
        for n in (1, 2):
            self.cli("run")
            self.assertEqual((self.videos()[self.last()]["status"], len(self.uploads)), ("waiting", n - 1))
            self.cli("run")  # still waiting: no upload and no second video
            self.assertEqual((len(self.videos()), len(self.uploads)), (n, n - 1))
            self.cli("approve", self.last())
            self.assertEqual(len(self.uploads), n)
        self.cli("run")
        self.assertEqual((len(self.videos()), len(self.uploads)), (3, 3))
        times = [datetime.fromisoformat(v["publishAt"]) for v in self.videos().values()]
        self.assertEqual(len({x.date() for x in times}), 3)
        self.assertGreater(times[2], datetime.now().astimezone() + timedelta(hours=23))

    def test_always_mode_never_publishes_alone(self):
        self.cli("mode", "always")
        for _ in range(3):
            self.cli("run")
            self.cli("approve", self.last())
        self.cli("run")
        self.assertEqual((self.videos()[self.last()]["status"], len(self.uploads)), ("waiting", 3))

    def test_owner_settings_win_over_claude(self):
        self.cli("run")
        self.cli("approve", self.last())
        s = self.uploads[0]["status"]
        self.assertEqual((s["privacyStatus"], s["selfDeclaredMadeForKids"], s["containsSyntheticMedia"]),
                         ("private", False, True))
        self.assertIn("publishAt", s)

    def test_changed_video_loses_its_approval(self):
        self.cli("run")
        with open(auto.path("videos", self.last(), "final.mp4"), "ab") as f:
            f.write(b"x")
        with self.assertRaises(SystemExit):
            self.cli("approve", self.last())
        self.assertEqual(self.uploads, [])

    def test_failed_upload_is_retried_next_cycle(self):
        self.cli("run")
        with mock.patch.object(auto.publish, "upload", side_effect=auto.publish.PublishError("no network")):
            with self.assertRaises(SystemExit):
                self.cli("approve", self.last())
        first = self.last()
        self.cli("run")
        self.assertEqual((self.videos()[first]["status"], len(self.uploads)), ("uploaded", 1))

    def blocked(self):
        with self.assertRaises(SystemExit):
            self.cli("run")
        self.assertEqual((self.videos()[self.last()]["status"], self.uploads), ("stopped", []))

    def test_unverified_or_missing_sources_stop_it(self):
        for sources in ([], None, [{"claim": "c", "url": "https://e.org", "verified": False}], [{"claim": "c", "verified": True}]):
            self.result = {**GOOD, "sources": sources}
            self.blocked()

    def test_cut_voice_stops_it(self):
        with mock.patch.object(auto.video, "probe", lambda p: {**INFO, "duration": 1.0}):
            self.blocked()

    def test_slow_video_is_fixed_once_then_stopped(self):
        self.slow = [["frozen"]]
        self.cli("run")
        self.assertEqual((self.videos()[self.last()]["status"], len(self.fixes)), ("waiting", 2))
        self.assertIn("frozen", self.fixes[1])
        self.cli("reject", self.last(), "x")
        self.slow = [["frozen"], ["frozen"]]
        self.blocked()

    def test_next_videos_take_the_chosen_format_then_the_default(self):
        self.cli("next", "long", "short")
        for _ in range(3):
            self.cli("run")
            self.cli("reject", self.last(), "x")
        self.assertEqual([v["format"] for v in self.videos().values()], ["long", "short", "short"])
        self.size = "1920x1080"  # a horizontal video where a reel was asked for
        self.blocked()

    def test_ayah(self):
        ok = auto.ayah.texts()[0].ayat[(18, 25)]
        self.scene = {**self.scene, "text": ok, "ayah": "18:25"}
        self.cli("run")
        self.cli("reject", self.last(), "too slow")
        with open(auto.path("feedback.md")) as f:
            self.assertIn("too slow", f.read())
        self.scene = {**self.scene, "text": ok.replace("تِسْعًا", "سَبْعًا")}
        self.blocked()

    def test_unfinished_video_continues_and_skip_is_quiet(self):
        self.result = {"status": "later", "reason": "quota"}
        self.cli("run")
        first = self.last()
        self.result = dict(GOOD)
        self.cli("run")
        self.assertEqual((self.last(), self.videos()[first]["status"]), (first, "waiting"))
        self.cli("reject", first, "x")
        self.result = {"status": "skip", "reason": "no idea"}
        self.cli("run")
        self.assertEqual(self.videos()[self.last()]["status"], "skip")

    def test_bad_channel_is_refused(self):
        for bad in ("https://evil.example/@x", "--exec=x", "https://www.youtube.com/@a --exec x"):
            with self.assertRaises(auto.argparse.ArgumentTypeError):
                auto.channel_url(bad)


class Command(unittest.TestCase):
    def test_claude_cannot_approve_upload_or_read_outside(self):
        with tempfile.TemporaryDirectory() as root, mock.patch.object(auto, "ROOT", root), \
                mock.patch.object(auto, "copy_skills"), mock.patch.object(auto.subprocess, "run") as run:
            auto.save("config.json", {"lang": "ar", "voice": "gemini", "voiceName": "Charon"})
            auto.update("v", format="long", status="making")
            os.makedirs(auto.path("videos", "v"))
            run.return_value = mock.Mock(returncode=0, stdout="", stderr="")
            with self.assertRaises(auto.publish.PublishError):  # Claude left no result.json
                auto.make("v")
            cmd = run.call_args[0][0]
            self.assertIn("1920x1080", cmd[cmd.index("-p") + 1])
            allowed = cmd[cmd.index("--allowedTools") + 1:]
            self.assertFalse([x for x in allowed if "publish" in x or "auto.py" in x or x == "Bash"])
            self.assertEqual([x for x in allowed if x.startswith("Edit")], ["Edit(./videos/v/**)"])
            self.assertEqual(cmd[cmd.index("--permission-mode") + 1], "dontAsk")


if __name__ == "__main__":
    unittest.main()
