#!/usr/bin/env python3
"""publish.py - رفع فيديو إلى قناتك أو جدولته، بواجهة YouTube Data API الرسمية.

    python3 publish.py auth                  ربط القناة، والموافقة بيدك في متصفحك
    python3 publish.py check video.json      فحص كل شيء بلا إنترنت
    python3 publish.py upload video.json     يعرض ما سيُرسل ولا يرسل شيئًا
    python3 publish.py upload video.json --yes

الفيديو خاص ما لم تطلب غير ذلك. لا يحذف فيديو ولا يعدّله. يستعمل مكتبة بايثون القياسية وحدها.
"""
import argparse, base64, hashlib, hmac, http.client, http.server, json, os, random, re, secrets, shutil, socketserver
import sys, time
import urllib.error, urllib.parse, urllib.request, webbrowser
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "yt-video-ar"))
import video

CONFIG = os.path.expanduser("~/.config/yt-publish-ar")
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
CHANNEL_URL = "https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
SCOPES = ("https://www.googleapis.com/auth/youtube.upload",
          "https://www.googleapis.com/auth/youtube.readonly")  # readonly: only to show the channel name
MAX_TRIES = 8
MIN_LEAD = timedelta(minutes=15)  # YouTube publishes at once if the time passes during the upload
FIELDS = {"file", "title", "description", "tags", "madeForKids", "syntheticMedia", "paidPromotion", "privacy",
          "publishAt"}
PRIVACY = {"private": "خاص", "unlisted": "غير مدرج، يراه من عنده الرابط", "public": "عام للجميع"}
DAYS = ("الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد")


class PublishError(Exception):
    pass


# ---------- files ----------

def read_json(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
    except OSError as e:
        raise PublishError(f"تعذر فتح الملف {path}: {e.strerror}")
    except ValueError as e:
        raise PublishError(f"الملف {path} ليس JSON سليمًا: {e}")
    if not isinstance(data, dict):
        raise PublishError(f"يجب أن يبدأ الملف {path} بقوس {{ وينتهي بقوس }}.")
    return data


def write_json(path, data, mode=0o644):
    """Through a temporary file, so an interrupted write never damages the old one."""
    tmp = path + ".tmp"
    if os.path.exists(tmp):
        os.remove(tmp)
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, mode), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def write_private(name, data):
    os.makedirs(CONFIG, mode=0o700, exist_ok=True)
    os.chmod(CONFIG, 0o700)
    write_json(os.path.join(CONFIG, name), data, 0o600)


def read_private(name):
    path = os.path.join(CONFIG, name)
    if not os.path.exists(path):
        return None
    os.chmod(path, 0o600)
    return read_json(path)


def fingerprint(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


# ---------- check ----------

def tags_length(tags):
    """As YouTube counts it: a separator between tags, and two quotation marks around a tag with a space."""
    return sum(len(t) + (2 if " " in t else 0) for t in tags) + max(0, len(tags) - 1)


def when(t):
    return f"{DAYS[t.weekday()]} {t:%Y-%m-%d %H:%M}"


def looks_like_video(path):
    with open(path, "rb") as f:
        head = f.read(12)
    return head[4:8] in (b"ftyp", b"moov", b"mdat", b"wide", b"free", b"skip") or head[:4] == b"\x1a\x45\xdf\xa3"


def check_file(path, errors, warnings):
    if not os.path.isfile(path):
        errors.append(f"ملف الفيديو غير موجود: {path}")
        return None
    if not looks_like_video(path):
        errors.append(f"الملف ليس فيديو أعرفه (mp4 أو mov أو webm أو mkv): {path}")
        return None
    if not shutil.which("ffprobe"):
        warnings.append("برنامج ffprobe غير موجود، فلم أفحص المدة ولا المقاس.")
        return None
    try:
        info = video.probe(path)
    except video.VideoError:
        info = {"video": None}
    if not info["video"]:
        errors.append(f"تعذرت قراءة الفيديو، وقد يكون الملف ناقصًا: {path}")
        return None
    if not info["audio"]:
        warnings.append("الفيديو بلا صوت.")
    if info["duration"] > 900:
        warnings.append("المدة أكثر من 15 دقيقة، ولا يقبلها يوتيوب إلا من حساب موثّق برقم هاتف.")
    if info["video"]["w"] <= info["video"]["h"]:
        if info["duration"] > 180:
            warnings.append("المدة أكثر من 3 دقائق، فلن يُحسب الفيديو من Shorts.")
        elif info["duration"] > 60:
            warnings.append("مقطع Shorts أطول من دقيقة: أي مطالبة حقوق نشطة تحجبه في كل العالم. افحصها قبل موعد النشر.")
    return info


def check_time(text, errors, warnings, now):
    try:
        t = datetime.fromisoformat(re.sub("[zZ]$", "+00:00", text))
    except (TypeError, ValueError):
        errors.append('الموعد publishAt غير مفهوم. اكتبه هكذا: "2027-01-15T18:00:00+03:00"')
        return None
    if t.utcoffset() is None:
        errors.append("الموعد publishAt بلا منطقة زمنية. أضفها في آخره، مثل +03:00")
        return None
    if t <= now:
        errors.append("الموعد publishAt مضى. يوتيوب ينشر الفيديو فورًا إن كان الموعد في الماضي.")
    elif t < now + MIN_LEAD:
        errors.append("الموعد publishAt بعد أقل من 15 دقيقة. إن مضى أثناء الرفع نُشر الفيديو فورًا، فاختر موعدًا أبعد.")
    elif t < now + timedelta(hours=3):
        warnings.append("الموعد قريب، وقد لا يكفي الوقت لفحص حقوق النشر قبله.")
    return t


def validate(path, now=None):
    """Everything that can be checked without a network. Raises one PublishError with all the problems."""
    d, errors, warnings = read_json(path), [], []
    now = now or datetime.now(timezone.utc)

    for key in sorted(set(d) - FIELDS):
        errors.append(f"حقل غير معروف: {key}")
    for key in ("file", "title"):
        if not isinstance(d.get(key), str) or not d[key].strip():
            errors.append(f"الحقل {key} ناقص أو فارغ.")
    for key, name, limit in (("title", "العنوان", 100), ("description", "الوصف", 5000)):
        text = d.get(key, "")
        if not isinstance(text, str):
            errors.append(f"الحقل {key} يجب أن يكون نصًا.")
            continue
        if len(text) > limit:
            errors.append(f"{name} {len(text)} حرفًا، والحد {limit}.")
        if re.search("[<>]", text):
            errors.append(f"في {name} علامة < أو >، ويوتيوب لا يقبلها.")
    tags = d.get("tags", [])
    if not isinstance(tags, list) or not all(isinstance(t, str) and t.strip() for t in tags):
        errors.append("الوسوم tags يجب أن تكون قائمة نصوص غير فارغة.")
    else:
        if tags_length(tags) > 500:
            errors.append(f"الوسوم {tags_length(tags)} حرفًا مع الفواصل، والحد 500.")
        if len(set(tags)) < len(tags) or any(len(t) > 100 for t in tags):
            warnings.append("يوتيوب يحذف الوسم المكرر والوسم الأطول من 100 حرف من دون تنبيه.")
    for key, question in (("madeForKids", "هل الفيديو مصنوع للأطفال؟"),
                          ("syntheticMedia", "هل فيه محتوى يبدو حقيقيًا وهو مولّد أو معدّل بالذكاء الاصطناعي؟")):
        if not isinstance(d.get(key), bool):
            errors.append(f"{question} اسأل صاحب القناة، ثم اكتب {key} بقيمة true أو false.")
    if "paidPromotion" in d and not isinstance(d["paidPromotion"], bool):
        errors.append("الحقل paidPromotion يجب أن يكون true أو false.")
    privacy = d.get("privacy", "private")
    if privacy not in list(PRIVACY):
        errors.append("الحقل privacy يجب أن يكون private أو unlisted أو public.")
    t = None
    if "publishAt" in d:
        t = check_time(d["publishAt"], errors, warnings, now)
        if privacy != "private":
            errors.append("الجدولة تحتاج إلى privacy بقيمة private، ويوتيوب يجعله عامًا في الموعد.")
    file, info = "", None
    if isinstance(d.get("file"), str) and d["file"].strip():
        file = os.path.join(os.path.dirname(os.path.abspath(path)), os.path.expanduser(d["file"]))
        info = check_file(file, errors, warnings)
    if errors:
        raise PublishError("\n".join(f"- {e}" for e in errors))
    return {"data": d, "file": file, "info": info, "publish": t, "warnings": warnings, "body": body(d, t)}


def body(d, t):
    status = {"privacyStatus": d.get("privacy", "private"), "selfDeclaredMadeForKids": d["madeForKids"],
              "containsSyntheticMedia": d["syntheticMedia"]}
    if t:
        status["publishAt"] = t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = {"snippet": {"title": d["title"], "description": d.get("description", ""), "tags": d.get("tags", [])},
           "status": status}
    if "paidPromotion" in d:
        out["paidProductPlacementDetails"] = {"hasPaidProductPlacement": d["paidPromotion"]}
    return out


def summary(v):
    d, info, yes = v["data"], v["info"], {True: "نعم", False: "لا"}
    lines = [f"الملف: {v['file']}  ({os.path.getsize(v['file']) / 1e6:.1f} ميغابايت)"]
    if info:
        w, h, seconds = info["video"]["w"], info["video"]["h"], round(info["duration"])
        shape = "عمودي" if w < h else "أفقي" if w > h else "مربع"
        lines.append(f"المدة والشكل: {seconds // 60}:{seconds % 60:02d}، {w}x{h}، {shape}")
    lines += [f"العنوان: {d['title']}", f"للأطفال: {yes[d['madeForKids']]}",
              f"محتوى واقعي بالذكاء الاصطناعي: {yes[d['syntheticMedia']]}",
              f"ترويج مدفوع: {yes.get(d.get('paidPromotion'), 'غير مذكور')}"]
    if v["publish"]:
        local = v["publish"].astimezone()
        lines += ["الظهور: خاص، ثم عام في الموعد", f"الموعد بتوقيت هذا الجهاز: {when(local)} (UTC{local:%z})",
                  f"الموعد بتوقيت UTC: {when(v['publish'].astimezone(timezone.utc))}"]
    else:
        lines.append(f"الظهور: {PRIVACY[d.get('privacy', 'private')]}")
    return "\n".join(lines + [f"تنبيه: {w}" for w in v["warnings"]])


# ---------- network ----------

def send(method, url, data=None, headers=None):
    """(status, headers, bytes). Status 0 means the connection failed."""
    req = urllib.request.Request(url, data, headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return r.status, r.headers, r.read()
    except urllib.error.HTTPError as e:
        with e:
            try:
                return e.code, e.headers, e.read()
            except (OSError, http.client.HTTPException):
                return e.code, e.headers, b""
    except (OSError, http.client.HTTPException):
        return 0, {}, b""


def parse(raw):
    try:
        data = json.loads(raw)
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def explain(status, raw):
    if not status:
        return "تعذر الاتصال بالإنترنت أو بخدمة Google."
    err = parse(raw).get("error")
    err = err if isinstance(err, dict) else {}
    reason = next((e.get("reason", "") for e in err.get("errors", [])), "")
    return f"رفض يوتيوب الطلب ({status} {reason}): {str(err.get('message', ''))[:300]}"


# ---------- auth ----------

def client():
    data = read_private("client.json")
    if not data:
        raise PublishError(f"لا يوجد ملف العميل {CONFIG}/client.json. خطوات إنشائه في SKILL.md، الطريق ب.")
    if "client_id" not in data.get("installed", {}):
        raise PublishError("ملف العميل ليس من نوع Desktop app. أنشئ عميلًا من هذا النوع ونزّل ملفه.")
    c = data["installed"]
    return {k: c[k] for k in ("client_id", "client_secret") if k in c}


def token_request(fields):
    status, _, raw = send("POST", TOKEN_URL, urllib.parse.urlencode({**client(), **fields}).encode(),
                          {"Content-Type": "application/x-www-form-urlencoded"})
    data = parse(raw)
    if status == 200 and data.get("access_token"):
        return data
    # only the error name is shown: the rest of a token reply may hold secrets
    if data.get("error") == "invalid_grant":
        raise PublishError("انتهى إذن الوصول إلى القناة أو أُلغي. ما دام تطبيقك في وضع Testing فالإذن ينتهي بعد 7 أيام.\n"
                           "شغّل: publish.py auth ووافق من جديد في متصفحك.")
    raise PublishError(f"لم تعطِ Google إذن الوصول ({status or 'لا اتصال'} {str(data.get('error', ''))[:60]}).")


def access_token():
    saved = read_private("token.json")
    if not saved:
        raise PublishError("القناة غير مربوطة بعد. شغّل: publish.py auth")
    return token_request({"grant_type": "refresh_token", "refresh_token": saved["refresh_token"]})["access_token"]


def wait_for_code(server, state, seconds=300):
    """The code Google sends to the loopback address. Requests without our state are ignored."""
    got = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        timeout = 5  # a browser may open a connection and send nothing

        def do_GET(self):
            q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(self.path).query))
            ok = hmac.compare_digest(q.get("state", "").encode(), state.encode()) and ("code" in q or "error" in q)
            if ok:
                got.update(q)
            page = '<meta charset="utf-8"><p dir="rtl">' + ("وصل الرد. أغلق هذه الصفحة وارجع إلى الطرفية."
                                                            if ok else "طلب غير معروف.")
            self.send_response(200 if ok else 400)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(page.encode())

        def log_message(self, *a):  # the default log would print the code
            pass

    server.RequestHandlerClass = Handler
    end = time.monotonic() + seconds
    while not got and time.monotonic() < end:
        server.timeout = max(0.1, end - time.monotonic())
        server.handle_request()
    if "code" not in got:
        raise PublishError("لم تكتمل الموافقة في المتصفح، ولم يتغير شيء.")
    return got["code"]


def auth():
    ident = client()
    verifier, state = secrets.token_urlsafe(64), secrets.token_urlsafe(32)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    # not HTTPServer: it looks up the machine name first, which can hang for seconds
    with socketserver.TCPServer(("127.0.0.1", 0), http.server.BaseHTTPRequestHandler) as server:
        redirect = f"http://127.0.0.1:{server.server_address[1]}"
        url = AUTH_URL + "?" + urllib.parse.urlencode({
            "client_id": ident["client_id"], "redirect_uri": redirect, "response_type": "code",
            "scope": " ".join(SCOPES), "code_challenge": challenge, "code_challenge_method": "S256", "state": state})
        print("افتح هذا الرابط في متصفحك، واختر قناتك، ووافق بنفسك:\n" + url, flush=True)
        webbrowser.open(url)
        code = wait_for_code(server, state)
    data = token_request({"grant_type": "authorization_code", "code": code, "code_verifier": verifier,
                          "redirect_uri": redirect})
    if not set(SCOPES) <= set(data.get("scope", "").split()) or not data.get("refresh_token"):
        raise PublishError("الإذن ناقص. أعد الأمر ووافق على الإذنين: رفع الفيديو، وعرض اسم القناة.")
    status, _, raw = send("GET", CHANNEL_URL, headers={"Authorization": "Bearer " + data["access_token"]})
    if status != 200:
        raise PublishError(explain(status, raw))
    items = parse(raw).get("items")
    if not items:
        raise PublishError("لا توجد قناة يوتيوب في الحساب الذي اخترته. أعد الأمر واختر حساب القناة.")
    channel = items[0]["snippet"]["title"]
    write_private("token.json", {"refresh_token": data["refresh_token"], "channel": channel})
    print(f"تم ربط القناة: {channel}")


# ---------- upload ----------

def ledgers(path):
    """One record beside video.json for the user, one in CONFIG so another folder cannot upload the same file."""
    return os.path.join(os.path.dirname(os.path.abspath(path)), "uploaded.json"), os.path.join(CONFIG, "uploaded.json")


def refuse_duplicate(path, sha):
    for ledger in ledgers(path):
        old = read_json(ledger).get(sha) if os.path.exists(ledger) else None
        if old:
            raise PublishError(f"هذا الملف مرفوع من قبل: {old['url']}\nالتعديل أو الحذف من YouTube Studio.")


def pause(tries, headers):
    if tries > MAX_TRIES:
        raise PublishError("انقطع الرفع بعد عدة محاولات. أعد الأمر نفسه لاحقًا، وسيكمل من حيث توقف.")
    after = headers.get("Retry-After") or ""
    time.sleep(int(after) if after.isdigit() else min(64, 2 ** tries) + random.random())


def start_session(sent, size, token):
    parts = ",".join(sent)
    for tries in range(1, MAX_TRIES + 2):
        status, headers, raw = send("POST", f"{UPLOAD_URL}?uploadType=resumable&part={urllib.parse.quote(parts)}",
                                    json.dumps(sent, ensure_ascii=False).encode(),
                                    {"Authorization": "Bearer " + token,
                                     "Content-Type": "application/json; charset=UTF-8",
                                     "X-Upload-Content-Length": str(size),
                                     "X-Upload-Content-Type": "application/octet-stream"})
        if status == 200 and headers.get("Location"):
            return headers["Location"]
        if status not in (0, 500, 502, 503, 504):
            raise PublishError(explain(status, raw))
        pause(tries, headers)


def transfer(session, file, size, token, offset=None, ask_only=False):
    """Send the file and return YouTube's reply. offset None: ask first how much has arrived.
    Returns (status, reply); with ask_only, (308, {}) means the upload is not complete."""
    best = tries = 0
    while True:
        asking = offset is None
        headers = {"Authorization": "Bearer " + token, "Content-Type": "application/octet-stream"}
        if asking:
            headers.update({"Content-Length": "0", "Content-Range": f"bytes */{size}"})
            status, reply, raw = send("PUT", session, b"", headers)
        else:
            headers["Content-Length"] = str(size - offset)
            if offset:
                headers["Content-Range"] = f"bytes {offset}-{size - 1}/{size}"
            with open(file, "rb") as f:
                f.seek(offset)
                status, reply, raw = send("PUT", session, f, headers)
        if status == 308:
            if ask_only:
                return status, {}
            got = re.search(r"-(\d+)$", reply.get("Range") or "")
            arrived = int(got.group(1)) + 1 if got else 0
            if arrived > best:
                best, tries = arrived, 0
            elif not asking or arrived >= size:
                tries += 1
                pause(tries, reply)
            offset = arrived if arrived < size else None
        elif status in (0, 401, 500, 502, 503, 504):
            tries += 1
            pause(tries, reply)
            if status == 401:  # an access token lives about an hour, a long upload may outlast it
                token = access_token()
            offset = None
        else:
            return status, parse(raw) if status in (200, 201) else {"message": explain(status, raw)}


def upload(path, yes=False, public_now=False):
    v = validate(path)
    sent, size, sha = v["body"], os.path.getsize(v["file"]), fingerprint(v["file"])
    refuse_duplicate(path, sha)
    saved = read_private("token.json")
    print(f"القناة: {saved['channel'] if saved else 'غير مربوطة بعد'}\n{summary(v)}\nبصمة الملف: {sha[:12]}")
    public = sent["status"]["privacyStatus"] == "public"
    if not yes:
        print(f"\nما سيُرسل إلى {UPLOAD_URL}:\n{json.dumps(sent, ensure_ascii=False, indent=2)}")
        print("\nلم يُرسل شيء. بعد موافقة صاحب القناة على هذا الفيديو بعينه أضف --yes"
              + (" و --public-now" if public else ""))
        return
    if public and not public_now:
        raise PublishError("النشر العام الفوري يحتاج إلى --public-now مع --yes. والأسلم أن ترفعه خاصًا أولًا.")

    token, name = access_token(), f"pending-{sha[:16]}.json"
    pending, status, reply = read_private(name), 308, {}
    if pending:
        same = pending["body"] == sent
        print("وجدت رفعًا سابقًا لم يكتمل. أسأل يوتيوب أين توقف.", flush=True)
        # an old session keeps its old title and time, so it is only continued when nothing changed
        status, reply = transfer(pending["session"], v["file"], size, token, ask_only=not same)
        if not same and status in (200, 201):
            print("تنبيه: كان الفيديو قد رُفع بالبيانات القديمة، لا بالبيانات أعلاه. عدّلها من YouTube Studio.")
            sent = pending["body"]
    if status == 308:
        session = start_session(sent, size, token)
        write_private(name, {"session": session, "body": sent})
        print("بدأ الرفع. لا تغلق الجهاز.", flush=True)
        status, reply = transfer(session, v["file"], size, token, offset=0)
    if status not in (200, 201):
        os.remove(os.path.join(CONFIG, name))
        if status in (404, 410):
            raise PublishError("انتهت جلسة الرفع. افتح YouTube Studio وتأكد أن الفيديو ليس هناك، ثم أعد الأمر من البداية.")
        raise PublishError(reply["message"])
    if not reply.get("id"):
        raise PublishError("لم يرجع يوتيوب رقم الفيديو. تأكد منه في YouTube Studio قبل أي محاولة جديدة.")
    finish(path, sha, v["file"], sent, reply)
    os.remove(os.path.join(CONFIG, name))


def finish(path, sha, file, sent, reply):
    vid, now = reply["id"], reply.get("status", {})
    print(f"تم الرفع: https://youtu.be/{vid}\nالقناة: {reply.get('snippet', {}).get('channelTitle', 'غير مذكورة')}")
    if now.get("privacyStatus") != sent["status"]["privacyStatus"]:
        print(f"تنبيه: الظهور في رد يوتيوب ({now.get('privacyStatus')}) غير ما طلبناه. راجعه في Studio الآن.")
    if "publishAt" in sent["status"] and not now.get("publishAt"):
        print("تنبيه: لم يؤكد يوتيوب موعد النشر. راجعه في Studio الآن.")
    entry = {"id": vid, "url": f"https://youtu.be/{vid}", "file": os.path.basename(file), "sent": sent["status"],
             "title": sent["snippet"]["title"], "uploadedAt": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    for ledger in ledgers(path):
        try:
            write_json(ledger, {**(read_json(ledger) if os.path.exists(ledger) else {}), sha: entry})
        except (OSError, PublishError) as e:
            print(f"تنبيه: لم أستطع تسجيل الرفع في {ledger}: {e}")
    print(f"افحص حقوق النشر الآن، قبل أن يصير عامًا: https://studio.youtube.com/video/{vid}/edit")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("auth", help="ربط القناة")
    sub.add_parser("check", help="فحص بلا إنترنت").add_argument("video")
    u = sub.add_parser("upload", help="عرض ما سيُرسل، أو رفعه مع --yes")
    u.add_argument("video")
    u.add_argument("--yes", action="store_true", help="ارفع فعلًا، بعد موافقة صاحب القناة على هذا الفيديو")
    u.add_argument("--public-now", action="store_true", help="اسمح بالنشر العام الفوري")
    a = p.parse_args(argv)
    try:
        if a.cmd == "auth":
            auth()
        elif a.cmd == "check":
            print(summary(validate(a.video)) + "\nالفحص سليم.")
        else:
            upload(a.video, a.yes, a.public_now)
    except PublishError as e:
        sys.exit(f"خطأ:\n{e}")
    except OSError as e:
        sys.exit(f"خطأ: {e}")
    except KeyboardInterrupt:
        sys.exit("\nتوقف الأمر. إن كان الرفع قد بدأ فأعد الأمر نفسه، وسيكمل من حيث توقف.")


if __name__ == "__main__":
    main()
