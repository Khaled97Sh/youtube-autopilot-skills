#!/usr/bin/env python3
"""voice.py - تعليق صوتي عربي من نص، بصوت Gemini.

    python3 voice.py scene-1.txt --voice Charon --out voice/1.wav
    python3 voice.py scene-1.txt --voice Charon --style calmly --out voice/1.wav

يرسل النص إلى خدمة Gemini من Google. المفتاح من المتغير GEMINI_API_KEY أو من الملف ~/.config/gemini/api_key
لا يقرأ القرآن: النص الذي فيه ﴿ ﴾ مرفوض، والتلاوة تكون بصوت قارئ حقيقي.
"""
import argparse, base64, io, json, os, re, sys, urllib.error, urllib.request, wave

MODEL = "gemini-3.8-flash-lite-tts"
URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"
KEY_FILE = os.path.expanduser("~/.config/gemini/api_key")


def payload(text, voice, style=""):
    if re.search("[﴿﴾]", text):
        raise ValueError("في النص آية بين ﴿ ﴾. احذفها، وضع مكانها تسجيل قارئ حقيقي.")
    if not text.strip():
        raise ValueError("النص فارغ.")
    # a long style instruction gets read aloud, so only a short [tag] is sent
    said = f"[{style}] {text.strip()}" if style else text.strip()
    return {"contents": [{"parts": [{"text": said}]}],
            "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {
                "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}


def api_key():
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key and os.path.isfile(KEY_FILE):
        with open(KEY_FILE, encoding="utf-8") as f:
            key = f.read().strip()
    if not key:
        sys.exit(f"لا يوجد مفتاح Gemini. ضعه في GEMINI_API_KEY أو في الملف {KEY_FILE}")
    return key


def fetch(body, model):
    """The bytes of a WAV file."""
    req = urllib.request.Request(URL.format(model), json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "x-goog-api-key": api_key()})
    try:
        with urllib.request.urlopen(req, timeout=100) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 429:
            sys.exit("انتهى الحد المجاني لهذا النموذج الآن. جرّب لاحقًا، والملفات الجاهزة لا تُعاد.")
        sys.exit(f"رفض Gemini الطلب ({e.code}): {e.read().decode(errors='replace')[:300]}")
    except OSError as e:
        sys.exit(f"تعذر الاتصال بخدمة Gemini: {e}")
    try:
        part = next(p["inlineData"] for p in data["candidates"][0]["content"]["parts"] if "inlineData" in p)
    except (KeyError, IndexError, StopIteration):
        sys.exit("لم يرجع Gemini صوتًا. أعد المحاولة أو قصّر النص.")
    return as_wav(base64.b64decode(part["data"]), part.get("mimeType", ""))


def as_wav(data, mime):
    """Gemini sends a whole WAV file, or bare 16-bit samples. A WAV is kept as it came: its header and the C2PA chunk
    after the sound (Google's "made with AI" mark) are heard as a click and a loud hiss if treated as samples."""
    if data[:4] == b"RIFF":
        return data
    rate, out = re.search(r"rate=(\d+)", mime), io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(rate.group(1)) if rate else 24000)
        w.writeframes(data)
    return out.getvalue()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("text", help="ملف نصي فيه كلام مشهد واحد")
    p.add_argument("--voice", default="Charon")
    p.add_argument("--style", default="", help="كلمة إنجليزية واحدة مثل calmly")
    p.add_argument("--model", default=MODEL)
    p.add_argument("--out", required=True)
    p.add_argument("--force", action="store_true", help="استبدل الملف الموجود")
    a = p.parse_args()
    if os.path.exists(a.out) and not a.force:
        sys.exit(f"الملف موجود: {a.out}. استعمل اسمًا آخر أو --force")
    try:
        with open(a.text, encoding="utf-8-sig") as f:
            body = payload(f.read(), a.voice, a.style)
    except (OSError, ValueError) as e:
        sys.exit(f"خطأ: {e}")
    data = fetch(body, a.model)
    with wave.open(io.BytesIO(data)) as w:
        seconds = w.getnframes() / w.getframerate()
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "wb") as f:
        f.write(data)
    print(f"{a.out}  {seconds:.1f} ثانية  {a.voice}")


if __name__ == "__main__":
    main()
