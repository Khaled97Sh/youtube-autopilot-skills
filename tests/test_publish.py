"""No Google address is ever contacted: every URL points at a local fake server, and the browser is a function."""
import contextlib, http.server, io, json, os, socketserver, stat, sys, tempfile, threading, unittest
import urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "skills", "yt-publish-ar"))
import publish

MP4 = b"\0\0\0\x18ftypmp42" + bytes(range(256)) * 4000
NOW = datetime(2027, 1, 10, 12, 0, tzinfo=timezone.utc)
INFO = {"duration": 58.0, "video": {"w": 1080, "h": 1920, "fps": 30, "hdr": False}, "audio": True}


class Fake(http.server.BaseHTTPRequestHandler):
    """Plays Google. server.script: what each upload PUT with data does, 'ok' when it runs out."""

    def reply(self, status, data=None, **headers):
        raw = json.dumps(data or {}).encode()
        self.send_response(status)
        for k, v in headers.items():
            self.send_header(k.replace("_", "-"), v)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        self.reply(200, {"items": [{"snippet": {"title": "قناة تجريبية"}}]})

    def do_POST(self):
        s, raw = self.server, self.rfile.read(int(self.headers["Content-Length"]))
        if self.path == "/token":
            s.tokens.append(dict(urllib.parse.parse_qsl(raw.decode())))
            return self.reply(*s.token_reply)
        s.starts.append((self.path, json.loads(raw), dict(self.headers)))
        if s.start_errors:
            return self.reply(s.start_errors.pop(0), {"error": {"message": "no", "errors": [{"reason": "why"}]}})
        s.got = b""
        self.reply(200, Location=f"http://127.0.0.1:{s.server_address[1]}/session")

    def do_PUT(self):
        s, n, span = self.server, int(self.headers["Content-Length"]), self.headers.get("Content-Range", "")
        s.puts.append((n, span))
        if n:
            step = s.script.pop(0) if s.script else "ok"
            if span:  # the resumed part must start exactly where we stopped
                assert int(span.split()[1].split("-")[0]) == len(s.got), span
            if step == "cut":  # half arrives, then the connection dies
                s.got += self.rfile.read(n // 2)
                self.close_connection = True
                return self.connection.close()
            if step == "lost":  # everything arrives, the reply does not
                s.got += self.rfile.read(n)
                self.close_connection = True
                return self.connection.close()
            data = self.rfile.read(n)
            if step != "ok":
                return self.reply(step, {"error": {"message": "no", "errors": [{"reason": "why"}]}})
            s.got += data
        if s.gone:
            return self.reply(404)
        if len(s.got) < len(MP4):
            return self.reply(308, **({"Range": f"bytes=0-{len(s.got) - 1}"} if s.got else {}))
        sent = s.starts[-1][1]
        self.reply(201, {"id": "VID1", "snippet": {"channelTitle": "قناة تجريبية"}, "status": sent["status"]})

    def log_message(self, *a):
        pass


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir, self.conf = os.path.join(tmp.name, "v"), os.path.join(tmp.name, "conf")
        os.makedirs(self.dir)
        with open(os.path.join(self.dir, "final.mp4"), "wb") as f:
            f.write(MP4)
        s = self.server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Fake)
        s.tokens, s.starts, s.puts, s.script, s.start_errors, s.got, s.gone = [], [], [], [], [], b"", False
        s.token_reply = (200, {"access_token": "ACCESS", "refresh_token": "REFRESH", "scope": " ".join(publish.SCOPES)})
        threading.Thread(target=s.serve_forever, args=(0.01,), daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        base = f"http://127.0.0.1:{s.server_address[1]}"
        self.sleep = mock.Mock()
        for name, value in {"CONFIG": self.conf, "AUTH_URL": base + "/auth", "TOKEN_URL": base + "/token",
                            "CHANNEL_URL": base + "/channels", "UPLOAD_URL": base + "/upload",
                            "webbrowser": mock.Mock(), "time": mock.Mock(sleep=self.sleep, monotonic=publish.time.monotonic)
                            }.items():
            p = mock.patch.object(publish, name, value)
            p.start()
            self.addCleanup(p.stop)
        for p in (mock.patch.object(publish.shutil, "which", return_value="ffprobe"),
                  mock.patch.object(publish.video, "probe", side_effect=lambda path: INFO)):
            p.start()
            self.addCleanup(p.stop)

    def write(self, **changes):
        d = {"file": "final.mp4", "title": "عنوان", "description": "وصف", "tags": ["شرح"], "madeForKids": False,
             "syntheticMedia": True, **changes}
        path = os.path.join(self.dir, "video.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump({k: v for k, v in d.items() if v is not ...}, f, ensure_ascii=False)
        return path

    def check(self, **changes):
        return publish.validate(self.write(**changes), NOW)

    def run_main(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            try:
                publish.main(list(args))
            except SystemExit as e:
                out.write(str(e.code))
        for secret in ("ACCESS", "REFRESH", "SECRET", "THECODE"):
            self.assertNotIn(secret, out.getvalue())
        return out.getvalue()

    def link(self):
        publish.write_private("client.json", {"installed": {"client_id": "ID", "client_secret": "SECRET"}})
        publish.write_private("token.json", {"refresh_token": "REFRESH", "channel": "قناة تجريبية"})

    def pending(self):
        return [f for f in os.listdir(self.conf) if f.startswith("pending")]


class Check(Base):
    def test_default_is_private_and_answers_are_sent(self):
        v = self.check()
        self.assertEqual(v["body"], {
            "snippet": {"title": "عنوان", "description": "وصف", "tags": ["شرح"]},
            "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}})
        self.assertEqual(self.check(paidPromotion=False)["body"]["paidProductPlacementDetails"],
                         {"hasPaidProductPlacement": False})

    def test_problems(self):
        bad = [dict(title="ع" * 101), dict(title="a<b"), dict(title=" "), dict(title=...), dict(description="ع" * 5001),
               dict(description="->"), dict(tags="شرح"), dict(tags=["ع" * 100] * 5), dict(madeForKids=...),
               dict(madeForKids="false"), dict(syntheticMedia=...), dict(syntheticMedia=0), dict(paidPromotion="no"),
               dict(privacy="Public"), dict(privacy=["private"]), dict(privcy="public"), dict(file="no.mp4"),
               dict(file="video.json"), dict(publishAt="2027-01-12T18:00:00"), dict(publishAt="2027-01-12"),
               dict(publishAt="غدًا"), dict(publishAt=5), dict(publishAt="2027-01-10T14:59:00+03:00"),
               dict(publishAt="2027-01-10T12:10:00Z"), dict(publishAt="2027-01-12T18:00:00+03:00", privacy="public")]
        for change in bad:
            with self.subTest(change), self.assertRaises(publish.PublishError):
                self.check(**change)
        self.check(title="ع" * 100, description="ع" * 5000, tags=["ع" * 99] * 5)  # 495 + 4 separators

    def test_tags_length(self):
        self.assertEqual(publish.tags_length(["ab", "a b", "c"]), 2 + 5 + 1 + 2)

    def test_time_zones(self):
        v = self.check(publishAt="2027-01-15T01:30:00+03:00")
        self.assertEqual(v["body"]["status"]["publishAt"], "2027-01-14T22:30:00Z")
        self.assertEqual(v["body"]["status"]["privacyStatus"], "private")
        text = publish.summary(v)
        self.assertIn("UTC: الخميس 2027-01-14 22:30", text)
        self.assertIn(f"{v['publish'].astimezone():%Y-%m-%d %H:%M}", text)

    def test_shape_warnings(self):
        def warned(w, h, seconds):
            info = {"duration": seconds, "video": {"w": w, "h": h}, "audio": True}
            with mock.patch.object(publish.video, "probe", return_value=info):
                return " ".join(self.check()["warnings"])
        self.assertIn("3 دقائق", warned(1080, 1920, 181))
        self.assertIn("حقوق", warned(1080, 1920, 61))
        self.assertEqual(warned(1080, 1920, 58), "")
        self.assertEqual(warned(1920, 1080, 300), "")
        with mock.patch.object(publish.shutil, "which", return_value=None):
            self.assertIn("ffprobe", " ".join(self.check()["warnings"]))

    def test_check_uses_no_network(self):
        with mock.patch.object(publish, "send", side_effect=AssertionError):
            self.assertIn("الفحص سليم", self.run_main("check", self.write()))


class Upload(Base):
    def setUp(self):
        super().setUp()
        self.link()

    def test_without_yes_nothing_is_sent(self):
        with mock.patch.object(publish, "send", side_effect=AssertionError):
            out = self.run_main("upload", self.write())
        self.assertIn("لم يُرسل شيء", out)
        self.assertIn('"privacyStatus": "private"', out)
        self.assertIn("قناة تجريبية", out)

    def test_upload_then_refuse_duplicate(self):
        when = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
        out = self.run_main("upload", self.write(publishAt=when), "--yes")
        self.assertIn("https://youtu.be/VID1", out)
        self.assertNotIn("تنبيه", out)
        path, sent, headers = self.server.starts[0]
        self.assertEqual(path, "/upload?uploadType=resumable&part=snippet%2Cstatus")
        self.assertEqual((sent["status"]["privacyStatus"], sent["snippet"]["title"]), ("private", "عنوان"))
        self.assertTrue(sent["status"]["publishAt"].endswith("Z"))
        self.assertEqual(headers["X-Upload-Content-Length"], str(len(MP4)))
        self.assertEqual(self.server.got, MP4)
        self.assertEqual(self.pending(), [])
        record = publish.read_json(os.path.join(self.dir, "uploaded.json"))
        self.assertEqual([r["id"] for r in record.values()], ["VID1"])
        # a new title, and even a lost local record, do not allow a second copy
        os.remove(os.path.join(self.dir, "uploaded.json"))
        self.assertIn("مرفوع من قبل", self.run_main("upload", self.write(title="آخر"), "--yes"))
        self.assertEqual(len(self.server.starts), 1)

    def test_public_needs_both_flags(self):
        path = self.write(privacy="public")
        self.assertIn("--public-now", self.run_main("upload", path, "--yes"))
        self.assertIn("لم يُرسل شيء", self.run_main("upload", path, "--public-now"))
        self.assertEqual(self.server.starts, [])
        self.run_main("upload", path, "--yes", "--public-now")
        self.assertEqual(self.server.starts[0][1]["status"]["privacyStatus"], "public")

    def test_resumes_after_errors(self):
        self.server.start_errors = [503]
        self.server.script = [503, "cut", 401]
        self.assertIn("VID1", self.run_main("upload", self.write(), "--yes"))
        self.assertEqual(self.server.got, MP4)
        self.assertEqual(len(self.server.tokens), 2)  # refreshed after the 401
        self.assertTrue(any(span.startswith("bytes ") and not span.startswith("bytes *")
                            for n, span in self.server.puts if n))

    def test_lost_reply_does_not_upload_twice(self):
        self.server.script = ["lost"]
        self.assertIn("VID1", self.run_main("upload", self.write(), "--yes"))
        self.assertEqual([bool(n) for n, _ in self.server.puts], [True, False])

    def test_gives_up_then_a_new_run_continues(self):
        self.server.script = ["cut"] + [503] * 20
        self.assertIn("سيكمل من حيث توقف", self.run_main("upload", self.write(), "--yes"))
        self.assertEqual(len(self.pending()), 1)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.join(self.conf, self.pending()[0])).st_mode), 0o600)
        self.server.script = []
        self.assertIn("VID1", self.run_main("upload", self.write(), "--yes"))
        self.assertEqual((len(self.server.starts), self.server.got), (1, MP4))

    def test_changed_title_never_continues_the_old_session(self):
        self.server.script = ["cut"] + [503] * 20
        self.run_main("upload", self.write(), "--yes")
        self.server.script = []
        self.run_main("upload", self.write(title="جديد"), "--yes")
        self.assertEqual([s[1]["snippet"]["title"] for s in self.server.starts], ["عنوان", "جديد"])

    def test_rejection_and_dead_session(self):
        self.server.start_errors = [403]
        self.assertIn("403 why", self.run_main("upload", self.write(), "--yes"))
        self.server.script = [400]
        self.assertIn("400 why", self.run_main("upload", self.write(), "--yes"))
        self.assertEqual(self.sleep.call_count, 0)
        self.server.gone = True
        self.assertIn("YouTube Studio", self.run_main("upload", self.write(), "--yes"))
        self.assertEqual(self.pending(), [])
        self.assertFalse(os.path.exists(os.path.join(self.dir, "uploaded.json")))

    def test_expired_token(self):
        self.server.token_reply = (400, {"error": "invalid_grant", "error_description": "SECRET"})
        self.assertIn("7 أيام", self.run_main("upload", self.write(), "--yes"))
        self.assertEqual(self.server.starts, [])


class Auth(Base):
    def browser(self, **answer):
        """Stands in for the user's browser: a forged reply first, then the real one."""
        def open_url(url):
            q = self.query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))

            def go():
                for reply in ({"state": "forged", "code": "EVIL"}, {"state": q["state"], **answer}):
                    try:
                        urllib.request.urlopen(q["redirect_uri"] + "/?" + urllib.parse.urlencode(reply)).close()
                    except urllib.error.HTTPError as e:
                        e.close()
            threading.Thread(target=go, daemon=True).start()
        publish.webbrowser.open.side_effect = open_url

    def test_pkce_state_and_private_files(self):
        publish.write_private("client.json", {"installed": {"client_id": "ID", "client_secret": "SECRET"}})
        os.chmod(os.path.join(self.conf, "client.json"), 0o644)
        self.browser(code="THECODE")
        self.assertIn("قناة تجريبية", self.run_main("auth"))
        sent, q = self.server.tokens[0], self.query
        self.assertEqual(sent["code"], "THECODE")
        self.assertTrue(q["redirect_uri"].startswith("http://127.0.0.1:"))
        digest = publish.hashlib.sha256(sent["code_verifier"].encode()).digest()
        self.assertEqual(q["code_challenge"], publish.base64.urlsafe_b64encode(digest).decode().rstrip("="))
        self.assertEqual((q["code_challenge_method"], q["scope"]), ("S256", " ".join(publish.SCOPES)))
        for name in ("client.json", "token.json"):
            self.assertEqual(stat.S_IMODE(os.stat(os.path.join(self.conf, name)).st_mode), 0o600)
        self.assertNotIn("ACCESS", json.dumps(publish.read_private("token.json")))

    def test_refusals_save_nothing(self):
        self.assertIn("client.json", self.run_main("auth"))
        publish.write_private("client.json", {"web": {"client_id": "ID"}})
        self.assertIn("Desktop", self.run_main("auth"))
        publish.write_private("client.json", {"installed": {"client_id": "ID"}})
        self.browser(error="access_denied")
        self.assertIn("لم تكتمل", self.run_main("auth"))
        self.server.token_reply[1]["scope"] = publish.SCOPES[0]
        self.browser(code="THECODE")
        self.assertIn("الإذن ناقص", self.run_main("auth"))
        self.assertFalse(os.path.exists(os.path.join(self.conf, "token.json")))


if __name__ == "__main__":
    unittest.main()
