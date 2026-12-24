#!/usr/bin/env python3
"""video.py - يحوّل scenes.json إلى فيديو: مشاهد HTML تُلتقط بـ Chrome، ومقاطع وصور جاهزة، والتجميع بـ ffmpeg.

  video.py probe FILE...                         معلومات المقاطع والتسجيلات ومواضع السكوت
  video.py draft scenes.json --out draft.mp4     مسودة سريعة + draft.png (لوحة صور) + الوقت المتوقع
  video.py still scenes.json --at 2 7.5 --out DIR  صور بالمقاس الكامل عند ثوانٍ تختارها
  video.py full  scenes.json --out final.mp4     النسخة الكاملة

Python standard library only. Chrome is driven over --remote-debugging-pipe, so no Node or npm is needed.
"""
import argparse
import base64
import html
import json
import os
import re
import select
import shutil
import subprocess
import sys
import tempfile
import time

TYPES = ("code", "clip", "image")
DRAFT_WIDTH, DRAFT_FPS = 640, 10
SAMPLE_FRAMES, SAMPLE_ENCODES = 3, 15
MAC_APPS = ("Google Chrome", "Chromium", "Microsoft Edge", "Brave Browser")
FONTS = '"SF Arabic","Geeza Pro","Segoe UI","Noto Sans Arabic","Noto Naskh Arabic",Tahoma,Arial,sans-serif'
BT709 = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]


class VideoError(Exception):
    pass


# ---------- external programs ----------

def need(name):
    path = shutil.which(name)
    if not path:
        raise VideoError(f"برنامج {name} غير موجود على هذا الجهاز، ولا يعمل التصيير بدونه.\n"
                         "ثبّته أولا (على الماك: brew install ffmpeg) ثم أعد المحاولة.")
    return path


def find_chrome():
    for root in ("/Applications", os.path.expanduser("~/Applications")):
        for app in MAC_APPS:
            path = f"{root}/{app}.app/Contents/MacOS/{app}"
            if os.path.exists(path):
                return path
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge"):
        if shutil.which(name):
            return shutil.which(name)
    raise VideoError("لم أجد Chrome أو Chromium على هذا الجهاز، وهو الذي يرسم النص العربي بحروف متصلة.\n"
                     "ثبّت Google Chrome ثم أعد المحاولة.")


def run(cmd):
    r = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode:
        raise VideoError(f"فشل {os.path.basename(cmd[0])}:\n" + r.stderr.decode("utf-8", "replace")[-1500:])
    return r


def probe(path):
    """{duration, video: {w, h, fps, hdr} or None, audio: bool}"""
    data = json.loads(run([need("ffprobe"), "-v", "error", "-show_format", "-show_streams", "-of", "json", path]).stdout)
    out = {"duration": float(data.get("format", {}).get("duration") or 0), "video": None, "audio": False}
    for s in data.get("streams", []):
        if s["codec_type"] == "audio":
            out["audio"] = True
        elif s["codec_type"] == "video" and not out["video"] and not s.get("disposition", {}).get("attached_pic"):
            w, h = s["width"], s["height"]
            if any(abs(int(d.get("rotation", 0))) % 180 == 90 for d in s.get("side_data_list", [])):
                w, h = h, w
            num, den = (s.get("avg_frame_rate") or "0/1").split("/")
            out["video"] = {"w": w, "h": h, "fps": round(int(num) / int(den), 2) if int(den) else 0,
                            "hdr": s.get("color_transfer") in ("arib-std-b67", "smpte2084")}
    return out


def silences(path):
    r = run([need("ffmpeg"), "-hide_banner", "-nostats", "-i", path, "-vn",
             "-af", "silencedetect=noise=-35dB:d=0.5", "-f", "null", "-"])
    text = r.stderr.decode("utf-8", "replace")
    return list(zip((max(0.0, float(x)) for x in re.findall(r"silence_start: (-?[\d.]+)", text)),
                    map(float, re.findall(r"silence_end: ([\d.]+)", text))))


# ---------- scenes.json ----------

def is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def load(path, probe=probe):
    """Validate everything before any rendering, resolve paths next to scenes.json, and fill in durations."""
    try:
        with open(path, encoding="utf-8-sig") as f:
            p = json.load(f)
    except OSError:
        raise VideoError(f"لم أجد الملف: {path}")
    except ValueError as e:
        raise VideoError(f"الملف {path} ليس JSON صحيحا: {e}")
    if not isinstance(p, dict):
        raise VideoError("يجب أن يكون scenes.json كائنا فيه size و fps و scenes.")
    base, errors = os.path.dirname(os.path.abspath(path)), []

    def media(owner, key, where):
        value = owner.get(key)
        if not isinstance(value, str) or not value:
            errors.append(f"{where}: الحقل {key} يجب أن يكون مسار ملف.")
            return None
        full = os.path.join(base, os.path.expanduser(value))
        if not os.path.isfile(full):
            errors.append(f"{where}: الملف غير موجود: {value}")
            return None
        owner[key] = full
        return full

    size = re.fullmatch(r"(\d{2,4})x(\d{2,4})", str(p.get("size", "1920x1080")))
    if not size or int(size[1]) % 2 or int(size[2]) % 2:
        errors.append("size يجب أن يكون مثل 1920x1080 أو 1080x1920، برقمين زوجيين.")
    else:
        p["w"], p["h"] = int(size[1]), int(size[2])
    p.setdefault("fps", 30)
    if not isinstance(p["fps"], int) or isinstance(p["fps"], bool) or not 1 <= p["fps"] <= 60:
        errors.append("fps يجب أن يكون رقما صحيحا بين 1 و 60.")
    p.setdefault("music_volume", 0.15)
    if not is_num(p["music_volume"]) or not 0 <= p["music_volume"] <= 1:
        errors.append("music_volume يجب أن يكون بين 0 و 1.")
    for key in ("voice", "music"):
        if p.get(key) is not None:
            f = media(p, key, "الملف العام")
            if f and not probe(f)["audio"]:
                errors.append(f"{key}: لا يوجد صوت في هذا الملف.")
    scenes = p.get("scenes")
    if not isinstance(scenes, list) or not scenes or not all(isinstance(s, dict) for s in scenes):
        raise VideoError("\n".join(errors + ["scenes يجب أن تكون قائمة فيها مشهد واحد على الأقل."]))

    for n, s in enumerate(scenes, 1):
        where = f"المشهد {n}"
        if s.get("type") not in TYPES:
            errors.append(f"{where}: type يجب أن يكون code أو clip أو image.")
            continue
        src = media(s, "src", where)
        s.setdefault("text", "")
        s.setdefault("from", 0)
        s.setdefault("fit", "cover")
        if not isinstance(s["text"], str):
            errors.append(f"{where}: text يجب أن يكون نصا.")
        if s["fit"] not in ("cover", "contain"):
            errors.append(f"{where}: fit يجب أن يكون cover (قص) أو contain (حواف سوداء).")
        if not is_num(s["from"]) or s["from"] < 0:
            errors.append(f"{where}: from يجب أن يكون رقما موجبا بالثواني.")
            continue
        info = probe(src) if src and s["type"] != "code" else None
        if info and not info["video"]:
            errors.append(f"{where}: لا توجد صورة في الملف {src}.")
            continue
        s["has_audio"] = bool(info and s["type"] == "clip" and info["audio"])
        if s.get("sound") and not s["has_audio"]:
            errors.append(f"{where}: طلبت sound لكن المقطع بلا صوت.")
        for key in ("silence_before", "silence_after"):
            s.setdefault(key, 0)
            if not is_num(s[key]) or s[key] < 0:
                errors.append(f"{where}: {key} يجب أن يكون رقما موجبا بالثواني.")
                s[key] = 0
            elif s[key] and s.get("voice") is None:
                errors.append(f"{where}: {key} يعمل مع voice داخل المشهد فقط.")
        voice_len = None
        if s.get("voice") is not None:
            if p.get("voice") or s.get("sound"):
                errors.append(f"{where}: اختر مصدر كلام واحدا: voice للمشهد، أو voice العام، أو sound.")
            f = media(s, "voice", where)
            if f:
                voice_len = s["silence_before"] + probe(f)["duration"] + s["silence_after"]
        left = info["duration"] - s["from"] if info and s["type"] == "clip" else None
        if s.get("duration") is None:
            s["duration"] = voice_len or left
        d = s["duration"]
        if not is_num(d) or d <= 0:
            if src:
                errors.append(f"{where}: حدد duration بالثواني (أو أعطه ملف voice فيأخذ طوله).")
            continue
        if voice_len and d < voice_len - 0.05:
            errors.append(f"{where}: مدته {d} ث أقصر من التسجيل مع السكوت حوله ({voice_len:.2f} ث)، فسينقطع الكلام.")
        if left is not None and d > left + 0.05:
            errors.append(f"{where}: يحتاج {d:.2f} ث، والمتبقي من المقطع بعد from هو {max(left, 0):.2f} ث.")
    if p.get("voice") and not errors:
        length, total = probe(p["voice"])["duration"], sum(s["duration"] for s in scenes)
        if length > total + 0.05:
            errors.append(f"التسجيل العام طوله {length:.2f} ث ومجموع المشاهد {total:.2f} ث، فسينقطع الكلام.")
    if errors:
        raise VideoError("\n".join(errors))
    return p


def frame_counts(durations, fps):
    """Round scene ends, not lengths, so rounding never adds up over a long video."""
    out, done, t = [], 0, 0.0
    for d in durations:
        t += d
        end = max(done + 1, int(t * fps + 0.5))
        out.append(end - done)
        done = end
    return out


# ---------- ffmpeg arguments ----------

def fit_filter(fit, w, h):
    if fit == "contain":
        return (f"scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
                f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2")
    return f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}"


def encode_args(draft):
    return ["-an", "-c:v", "libx264", "-preset", "veryfast" if draft else "medium", "-crf", "28" if draft else "18",
            "-pix_fmt", "yuv420p", *BT709]


def code_cmd(fps, out, draft):
    return ["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-c:v", "png", "-framerate", str(fps), "-i", "-",
            "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", *encode_args(draft), out]


def media_cmd(scene, frames, w, h, fps, overlay, out, draft):
    if scene["type"] == "image":
        cmd = ["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", str(fps), "-i", scene["src"]]
    else:
        cmd = ["ffmpeg", "-v", "error", "-y", "-ss", str(scene["from"]), "-i", scene["src"]]
    # tpad covers a clip that ends a frame early after fps conversion
    graph = (f"[0:v:0]{fit_filter(scene['fit'], w, h)},setsar=1,fps={fps},"
             f"tpad=stop_mode=clone:stop=-1[v]")
    last = "[v]"
    if overlay:
        cmd += ["-loop", "1", "-framerate", str(fps), "-i", overlay]
        graph += ";[1:v]format=rgba,fade=t=in:d=0.3:alpha=1[t];[v][t]overlay=shortest=0[o]"
        last = "[o]"
    graph += f";{last}scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[out]"
    return cmd + ["-filter_complex", graph, "-map", "[out]", "-frames:v", str(frames), *encode_args(draft), out]


def join_cmd(project, counts, fps, listfile, out):
    """Copy the scene videos end to end and build the sound track around them."""
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", listfile]
    scenes, total, n = project["scenes"], sum(counts) / fps, 1
    fmt = "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo"
    if not (project.get("voice") or project.get("music") or any(s.get("voice") or s.get("sound") for s in scenes)):
        return cmd + ["-map", "0:v", "-c", "copy", "-movflags", "+faststart", out]
    graph, parts = [], ""
    for i, (s, c) in enumerate(zip(scenes, counts)):
        length = f"{c / fps:.6f}"
        if s.get("voice") or s.get("sound"):
            if s.get("sound"):
                cmd += ["-ss", str(s["from"])]
            cmd += ["-i", s.get("voice") or s["src"]]
            wait = f"adelay={round(s['silence_before'] * 1000)}:all=1," if s.get("silence_before") else ""
            graph.append(f"[{n}:a:0]{fmt},{wait}apad,atrim=duration={length},asetpts=PTS-STARTPTS[s{i}]")
            n += 1
        else:
            graph.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={length},{fmt}[s{i}]")
        parts += f"[s{i}]"
    graph.append(f"{parts}concat=n={len(scenes)}:v=0:a=1[talk]")
    mix = "[talk]"
    if project.get("voice"):
        cmd += ["-i", project["voice"]]
        graph.append(f"[{n}:a:0]{fmt}[voice]")
        mix += "[voice]"
        n += 1
    if project.get("music"):
        cmd += ["-stream_loop", "-1", "-i", project["music"]]
        fade = min(2.0, total / 4)
        graph.append(f"[{n}:a:0]{fmt},volume={project['music_volume']},atrim=duration={total:.6f},"
                     f"afade=t=out:st={total - fade:.3f}:d={fade:.3f}[music]")
        mix += "[music]"
    inputs = mix.count("[")
    graph.append(f"{mix}amix=inputs={inputs}:duration=first:normalize=0,alimiter=limit=0.95:level=0[a]")
    return cmd + ["-filter_complex", ";".join(graph), "-map", "0:v", "-map", "[a]", "-c:v", "copy",
                  "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.6f}", "-movflags", "+faststart", out]


# ---------- Chrome ----------

# Chrome wants its debugging pipe on fds 3 and 4; this small child moves them there and becomes Chrome.
PIPE_EXEC = """import fcntl, os, sys
r, w = (fcntl.fcntl(int(x), fcntl.F_DUPFD, 10) for x in sys.argv[1:3])
os.dup2(r, 3); os.dup2(w, 4); os.close(r); os.close(w)
os.execv(sys.argv[3], sys.argv[3:])"""

# CSS animations start paused, so the only clock is the time we set.
FREEZE = """window.__errors = [];
addEventListener('error', e => window.__errors.push(e.message || 'file: ' + (e.target.src || e.target.href)), true);
new MutationObserver((_, o) => { if (!document.documentElement) return; o.disconnect();
  const s = document.createElement('style');
  s.textContent = '*,*::before,*::after{animation-play-state:paused!important;transition:none!important}';
  document.documentElement.appendChild(s); }).observe(document, {childList: true});"""

# __at(t) puts the page at second t and returns a signature; equal signatures mean an identical frame.
READY = """(async () => {
  if (window.__errors.length) throw Error(window.__errors.join(', '));
  await document.fonts.ready;
  await Promise.all([...document.images].map(i => i.decode().catch(() => { throw Error('image: ' + i.src) })));
  const all = new Set();
  window.__at = async t => {
    if (window.seek) await window.seek(t);
    let sig = document.querySelector('canvas,video,iframe') ? String(t) : document.documentElement.outerHTML;
    document.getAnimations().forEach(a => all.add(a));
    for (const a of all) {
      a.pause(); a.currentTime = t * 1000;
      sig += '|' + Math.min(t * 1000, a.effect.getComputedTiming().endTime);
    }
    return sig;
  };
})()"""


class Chrome:
    def __init__(self):
        exe = find_chrome()
        self.profile = tempfile.mkdtemp(prefix="ytar-chrome-")
        child_r, self.w = os.pipe()
        self.r, child_w = os.pipe()
        self.buf, self.last_id, self.events, self.session = b"", 0, [], None
        self.proc = subprocess.Popen(
            [sys.executable, "-c", PIPE_EXEC, str(child_r), str(child_w), exe, "--headless=new",
             "--remote-debugging-pipe", f"--user-data-dir={self.profile}", "--no-first-run",
             "--no-default-browser-check", "--disable-extensions", "--disable-background-networking",
             "--disable-sync", "--mute-audio", "--hide-scrollbars", "--force-color-profile=srgb",
             "--host-resolver-rules=MAP * ~NOTFOUND", "about:blank"],
            pass_fds=(child_r, child_w), stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.close(child_r)
        os.close(child_w)
        try:
            target = self.call("Target.createTarget", url="about:blank")["targetId"]
            self.session = self.call("Target.attachToTarget", targetId=target, flatten=True)["sessionId"]
            self.call("Page.enable")
            self.call("Page.addScriptToEvaluateOnNewDocument", source=FREEZE)
        except BaseException:
            self.close()
            raise

    def close(self):
        """Stops only the Chrome this object started."""
        self.proc.terminate()
        try:
            self.proc.wait(10)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
        os.close(self.r)
        os.close(self.w)
        shutil.rmtree(self.profile, ignore_errors=True)

    def read(self, timeout=60):
        while b"\0" not in self.buf:
            if not select.select([self.r], [], [], timeout)[0]:
                raise VideoError("توقف Chrome عن الرد أثناء التصيير. أعد المحاولة، وإن تكرر فبسّط المشهد.")
            data = os.read(self.r, 1 << 20)
            if not data:
                raise VideoError("أُغلق Chrome قبل أن ينتهي التصيير. أعد المحاولة.")
            self.buf += data
        msg, self.buf = self.buf.split(b"\0", 1)
        return json.loads(msg)

    def call(self, method, **params):
        self.last_id += 1
        msg = {"id": self.last_id, "method": method, "params": params}
        if self.session:
            msg["sessionId"] = self.session
        data = json.dumps(msg).encode() + b"\0"
        while data:
            data = data[os.write(self.w, data):]
        while True:
            m = self.read()
            if m.get("id") == self.last_id:
                if "error" in m:
                    raise VideoError(f"رفض Chrome الأمر {method}: {m['error'].get('message')}")
                return m["result"]
            self.events.append(m.get("method"))

    def js(self, code):
        r = self.call("Runtime.evaluate", expression=code, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in r:
            e = r["exceptionDetails"]
            raise VideoError("خطأ JavaScript في المشهد: " + e.get("exception", {}).get("description", e["text"]))
        return r["result"].get("value")

    def open(self, path, w, h, scale, scene):
        self.scale(w, h, scale)
        data = json.dumps({k: scene[k] for k in ("text", "duration")})
        script = self.call("Page.addScriptToEvaluateOnNewDocument", source=f"window.SCENE={data};")["identifier"]
        self.events.clear()
        self.call("Page.navigate", url="file://" + "/".join(map(quote, os.path.abspath(path).split("/"))))
        while "Page.loadEventFired" not in self.events:
            self.events.append(self.read().get("method"))
        self.call("Page.removeScriptToEvaluateOnNewDocument", identifier=script)
        self.js(READY)

    def scale(self, w, h, scale):
        self.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=scale, mobile=False)

    def at(self, t):
        return self.js(f"__at({t:.6f})")

    def shot(self):
        r = self.call("Page.captureScreenshot", format="png", optimizeForSpeed=True)
        return base64.b64decode(r["data"])


def quote(s):
    from urllib.parse import quote as q
    return q(s)


def overlay_html(text, w, h):
    """Caption for clips and images. Vertical video keeps clear of the buttons Shorts draws at the bottom."""
    tall = h > w
    lines = "<br>".join(html.escape(x) for x in text.split("\n"))
    return f"""<!DOCTYPE html><html lang="ar" dir="rtl"><meta charset="utf-8"><style>
body{{margin:0;height:100vh;display:flex;align-items:flex-end;justify-content:center;background:transparent}}
p{{margin:0 0 {24 if tall else 9}vh;max-width:{74 if tall else 80}vw;padding:.35em .8em;border-radius:.4em;
background:rgba(12,16,24,.82);color:#fff;font:700 {6.2 if tall else 3.4}vw/1.6 {FONTS};text-align:center;
text-wrap:balance}}</style><p>{lines}</p></html>"""


# ---------- rendering ----------

def render_overlay(chrome, scene, w, h, scale, work):
    page, out = os.path.join(work, "text.html"), os.path.join(work, "text.png")
    with open(page, "w", encoding="utf-8") as f:
        f.write(overlay_html(scene["text"], w, h))
    chrome.open(page, w, h, scale, scene)
    chrome.call("Emulation.setDefaultBackgroundColorOverride", color=dict(r=0, g=0, b=0, a=0))
    with open(out, "wb") as f:
        f.write(chrome.shot())
    chrome.call("Emulation.setDefaultBackgroundColorOverride")
    return out


def render_code(chrome, scene, frames, project, fps, scale, out, draft):
    """Returns (frames captured, estimated seconds for the full render; 0 when this is the full render).
    A frame that does not change is captured once and repeated."""
    w, h = project["w"], project["h"]
    chrome.open(scene["src"], w, h, scale, scene)
    with tempfile.TemporaryFile() as log:
        enc = subprocess.Popen(code_cmd(fps, out, draft), stdin=subprocess.PIPE, stderr=log)
        last, png, captured = None, b"", 0
        try:
            for i in range(frames):
                sig = chrome.at(i / fps)
                if sig != last:
                    last, png = sig, chrome.shot()
                    captured += 1
                enc.stdin.write(png)
            enc.stdin.close()
        except BrokenPipeError:
            pass
        except BaseException:
            enc.kill()
            enc.wait()
            raise
        if enc.wait():
            log.seek(0)
            raise VideoError("فشل ffmpeg:\n" + log.read().decode("utf-8", "replace")[-1500:])
    if not draft:
        return captured, 0.0
    full_frames = max(1, round(scene["duration"] * project["fps"]))
    chrome.scale(w, h, 1)
    chrome.shot()
    start = time.time()
    for k in range(SAMPLE_FRAMES):
        chrome.at(scene["duration"] * k / SAMPLE_FRAMES)
        png = chrome.shot()
    per_capture = (time.time() - start) / SAMPLE_FRAMES
    start = time.time()
    subprocess.run(code_cmd(project["fps"], out + ".sample.mp4", False), input=png * SAMPLE_ENCODES,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    per_encode = (time.time() - start) / SAMPLE_ENCODES
    # capture and encoding run side by side, so the slower one sets the time
    return captured, full_frames * max(captured / frames * per_capture, per_encode)


def sheet_cmd(video, counts, out, w, h):
    """Three stills per scene (start, middle, end) side by side, in as many columns as keep the sheet near a square."""
    picks, start = set(), 0
    for c in counts:
        picks |= {start + c // 6, start + c // 2, start + c - 1}
        start += c
    rows = lambda cols: -(-len(picks) // cols)
    cols = min((3, 6, 9, 12), key=lambda c: max(c * w, rows(c) * h))
    cell = min(480, 2400 * max(w, h) // max(cols * w, rows(cols) * h))
    # shortcut: a scene under 3 draft frames (0.3 s) gives fewer stills and shifts the grid
    graph = ("select='" + "+".join(f"eq(n\\,{f})" for f in sorted(picks)) + "',"
             f"scale={cell}:{cell}:force_original_aspect_ratio=decrease,tile={cols}x{rows(cols)}:padding=8:margin=8")
    return ["ffmpeg", "-v", "error", "-y", "-i", video, "-vf", graph, "-frames:v", "1", "-update", "1", out]


def check_out(path, project, scenes_file, force):
    out = os.path.realpath(path)
    sources = [scenes_file, project.get("voice"), project.get("music")]
    sources += [s.get(k) for s in project["scenes"] for k in ("src", "voice")]
    if any(s and os.path.exists(out) and os.path.samefile(s, out) for s in sources):
        raise VideoError(f"هذا ملف مصدر ولن أكتب فوقه أبدا: {path}")
    if os.path.exists(out) and not force:
        raise VideoError(f"الملف موجود: {path}\nاختر اسما آخر، أو أضف --force لاستبداله.")
    if not os.path.isdir(os.path.dirname(out)):
        raise VideoError(f"المجلد غير موجود: {os.path.dirname(out)}")


def render(scenes_file, out, draft, force):
    started = time.time()
    need("ffmpeg")
    project = load(scenes_file)
    if not out.lower().endswith(".mp4"):
        raise VideoError("اسم الناتج في --out يجب أن ينتهي بـ .mp4")
    sheet = out[:-4] + ".png"
    for path in [out] + ([sheet] if draft else []):
        check_out(path, project, scenes_file, force)
    scenes, w, h = project["scenes"], project["w"], project["h"]
    fps = min(DRAFT_FPS, project["fps"]) if draft else project["fps"]
    ow = min(w, DRAFT_WIDTH if w > h else DRAFT_WIDTH * 9 // 16) // 2 * 2 if draft else w
    scale = ow / w
    oh = round(h * scale / 2) * 2
    counts = frame_counts([s["duration"] for s in scenes], fps)
    full_counts = frame_counts([s["duration"] for s in scenes], project["fps"])
    chrome, estimate, work = None, 0.0, tempfile.mkdtemp(prefix="ytar-video-")
    part = f"{out[:-4]}.part{os.getpid()}.mp4"
    try:
        if any(s["type"] == "code" or s["text"] for s in scenes):
            chrome = Chrome()
        with open(os.path.join(work, "list.txt"), "w") as listing:
            for n, (s, c, fc) in enumerate(zip(scenes, counts, full_counts), 1):
                seg, t0 = os.path.join(work, f"{n}.mp4"), time.time()
                try:
                    if s["type"] == "code":
                        captured, seconds = render_code(chrome, s, c, project, fps, scale, seg, draft)
                        note = f"{captured} لقطة مختلفة من {c}"
                        estimate += seconds
                    else:
                        overlay = render_overlay(chrome, s, w, h, scale, work) if s["text"] else None
                        run(media_cmd(s, c, ow, oh, fps, overlay, seg, draft))
                        note = os.path.basename(s["src"])
                        if draft:
                            sample, t1 = min(project["fps"], fc), time.time()
                            run(media_cmd(s, sample, w, h, project["fps"], None, seg + ".sample.mp4", False))
                            estimate += (time.time() - t1) * fc / sample
                        if s["has_audio"] and not s.get("sound"):
                            note += ' (فيه صوت لم نستعمله، أضف "sound": true إن أردته)'
                except VideoError as e:
                    raise VideoError(f"المشهد {n}: {e}")
                listing.write(f"file '{seg}'\n")
                print(f"المشهد {n}/{len(scenes)}: {s['duration']:.2f} ث، {note}، استغرق {time.time() - t0:.1f} ث", flush=True)
        run(join_cmd(project, counts, fps, os.path.join(work, "list.txt"), part))
        if draft:
            tmp_sheet = os.path.join(work, "sheet.png")
            run(sheet_cmd(part, counts, tmp_sheet, w, h))
            shutil.move(tmp_sheet, sheet)
        os.replace(part, out)
    finally:
        if chrome:
            chrome.close()
        shutil.rmtree(work, ignore_errors=True)
        if os.path.exists(part):
            os.remove(part)
    print(f"\nالفيديو: {os.path.abspath(out)}  ({ow}x{oh}، {fps} إطار/ث، {sum(counts) / fps:.2f} ث)")
    if draft:
        print(f"لوحة الصور: {os.path.abspath(sheet)}")
    print(f"وقت التصيير: {time.time() - started:.1f} ث")
    if draft:
        # two seconds cover starting Chrome and the final join
        m, sec = divmod(round(estimate + 2), 60)
        print(f"الوقت المتوقع للنسخة الكاملة على هذا الجهاز: حوالي {f'{m} د و' if m else ''}{sec} ث")


def locate(counts, frame):
    """(scene index, frame inside that scene) for a frame of the whole film."""
    for i, c in enumerate(counts):
        if frame < c:
            return i, frame
        frame -= c
    raise VideoError(f"الفيديو أقصر من ذلك: طوله {sum(counts)} إطارا.")


def stills(scenes_file, times, out, force):
    """Full-size PNG frames, the same frames that the full render makes at these seconds."""
    need("ffmpeg")
    project = load(scenes_file)
    w, h, fps = project["w"], project["h"], project["fps"]
    counts = frame_counts([s["duration"] for s in project["scenes"]], fps)
    if min(times) < 0:
        raise VideoError("الثواني في --at يجب أن تكون موجبة.")
    spots = [(t, *locate(counts, int(t * fps + 1e-6))) for t in times]
    os.makedirs(out, exist_ok=True)
    paths = [os.path.join(out, f"still-{t:07.2f}.png") for t in times]
    for path in paths:
        check_out(path, project, scenes_file, force)
    with tempfile.TemporaryDirectory(prefix="ytar-video-") as work:
        chrome = Chrome() if any(s["type"] == "code" or s["text"] for s in project["scenes"]) else None
        try:
            for path, (t, i, frame) in zip(paths, spots):
                s = project["scenes"][i]
                if s["type"] == "code":
                    chrome.open(s["src"], w, h, 1, s)
                    chrome.at(0)
                    chrome.at(frame / fps)
                    with open(path, "wb") as f:
                        f.write(chrome.shot())
                else:
                    overlay = render_overlay(chrome, s, w, h, 1, work) if s["text"] else None
                    skip = max(0, frame - fps)  # one second before the frame is enough for the text to fade in
                    seg = os.path.join(work, "seg.mp4")
                    run(media_cmd(dict(s, **{"from": s["from"] + skip / fps}), frame - skip + 1, w, h, fps, overlay, seg, False))
                    run(["ffmpeg", "-v", "error", "-y", "-i", seg, "-vf", f"select=eq(n\\,{frame - skip})", "-frames:v", "1", "-update", "1", path])
                print(f"{os.path.abspath(path)}  (المشهد {i + 1}، {w}x{h})")
        finally:
            if chrome:
                chrome.close()


def show_probe(path):
    if not os.path.isfile(path):
        raise VideoError(f"لم أجد الملف: {path}")
    info = probe(path)
    print(f"{path}\n  المدة: {info['duration']:.2f} ث")
    v = info["video"]
    if v:
        shape = "عمودي" if v["h"] > v["w"] else "أفقي" if v["w"] > v["h"] else "مربع"
        print(f"  الصورة: {v['w']}x{v['h']} ({shape})، {v['fps']} إطار/ث")
        if v["hdr"]:
            print("  تنبيه: المقطع HDR، وقد تبدو ألوانه باهتة. صدّره SDR أولا.")
    print("  الصوت: " + ("موجود" if info["audio"] else "لا يوجد"))
    if info["audio"]:
        gaps = silences(path)
        print("  مواضع السكوت: " + ("، ".join(f"{a:.2f}-{b:.2f}" for a, b in gaps) or "لا يوجد"))


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise VideoError(f"أمر غير صحيح: {message}\nاكتب video.py --help لرؤية الطريقة.")


def main(argv=None):
    ap = Parser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True, parser_class=Parser)
    sub.add_parser("probe", help="معلومات الملفات").add_argument("files", nargs="+")
    for name, text in (("draft", "مسودة سريعة"), ("full", "النسخة الكاملة")):
        c = sub.add_parser(name, help=text)
        c.add_argument("scenes")
        c.add_argument("--out", required=True)
        c.add_argument("--force", action="store_true", help="استبدل الناتج إن كان موجودا")
    c = sub.add_parser("still", help="صور بالمقاس الكامل")
    c.add_argument("scenes")
    c.add_argument("--at", nargs="+", type=float, required=True, help="ثوانٍ من أول الفيديو")
    c.add_argument("--out", required=True, help="مجلد الصور")
    c.add_argument("--force", action="store_true", help="استبدل الصور الموجودة")
    try:
        a = ap.parse_args(argv)
        if a.cmd == "probe":
            for f in a.files:
                show_probe(f)
        elif a.cmd == "still":
            stills(a.scenes, a.at, a.out, a.force)
        else:
            render(a.scenes, a.out, a.cmd == "draft", a.force)
    except VideoError as e:
        print(f"خطأ: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
