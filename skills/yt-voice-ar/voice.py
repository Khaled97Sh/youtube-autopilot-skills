#!/usr/bin/env python3
"""voice.py - تعليق صوتي عربي من نص، بصوت Gemini.

    python3 voice.py scene-1.txt --voice Charon --out voice/1.wav
    python3 voice.py scene-1.txt --voice Charon --style calmly --out voice/1.wav

يرسل النص إلى خدمة Gemini من Google. المفتاح من المتغير GEMINI_API_KEY أو من الملف ~/.config/gemini/api_key
لا يقرأ القرآن: النص الذي فيه ﴿ ﴾ مرفوض، والتلاوة تكون بصوت قارئ حقيقي.
"""
import argparse, array, base64, json, os, re, sys, urllib.error, urllib.request, wave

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
    """(pcm bytes, sample rate)"""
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
    rate = re.search(r"rate=(\d+)", part.get("mimeType", ""))
    return base64.b64decode(part["data"]), int(rate.group(1)) if rate else 24000


def cut_burst(pcm, rate):
    """(pcm, seconds removed). Gemini often ends a clip with a loud hiss that runs into the last sample.

    Real speech dies away before the file ends, so only a clip that is still loud at its end is cut.
    shortcut: a burst over 0.4 s or one joined to the last word is left in; listen to every clip.
    """
    s, n = array.array("h", pcm[:len(pcm) // 2 * 2]), rate // 100
    level = [(sum(x * x for x in s[i:i + n]) / n) ** 0.5 for i in range(0, len(s) - n + 1, n)]
    if len(level) < 60:
        return pcm, 0.0
    tail = max(level[-15:])
    if level[-1] < 0.3 * tail or tail < 1.2 * max(level[:-40]):
        return pcm, 0.0
    # the burst dips in the middle, so look for where it starts, not for the last quiet moment
    first = len(level) - 40
    i = next(k for k in range(first, len(level)) if level[k] > 0.5 * tail)
    while i > first and level[i] > 0.1 * tail:
        i -= 1
    if level[i] > 0.1 * tail:
        return pcm, 0.0
    keep = s[:i * n]
    for k in range(min(n, len(keep))):  # 10 ms fade, so the cut does not click
        keep[-1 - k] = keep[-1 - k] * k // n
    return keep.tobytes(), (len(s) - len(keep)) / rate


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
    pcm, rate = fetch(body, a.model)
    pcm, cut = cut_burst(pcm, rate)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with wave.open(a.out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    print(f"{a.out}  {len(pcm) / 2 / rate:.1f} ثانية  {a.voice}" + (f"  (حُذفت خشخشة {cut:.2f} ثانية من النهاية)" if cut else ""))


if __name__ == "__main__":
    main()
