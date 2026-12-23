#!/usr/bin/env python3
"""deadair.py - قائمة قص من نص فيه توقيتات (srt أو vtt أو json من whisper).

    python3 deadair.py transcript.srt
    python3 deadair.py transcript.srt --floor 0.35 --json

  DEAD    سكتة أطول من الحد (--floor، والافتراضي 0.45 ثانية)
  FILLER  مقطع كل كلماته حشو (اممم، يعني)
  REPEAT  جملة بدأتها ثم أعدتها: تُقص المحاولة الأولى وتبقى الأخيرة

الأداة لا تلمس الفيديو. تطبع القائمة فقط، والقص عليك في برنامج المونتاج.
"""
# Adapted from youtube-agent-skill by Jake Schincariol (MIT).
import argparse, json, math, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "yt-script-ar"))
import ytar  # noqa: E402

# Filler inside a sentence, but alone in a cue these can be an answer, a pointer or a real line: never auto-cut.
CARRIES_MEANING = ytar.wordset("""نعم ايوه ايوا طيب تمام خلاص حسنا اوكي اوكيه ماشي زين طبعا يلا
 هيك هيكي كده كدا هلق هلأ دلوقتي الحين مرحبا اهلا اشتركوا اشترك القناة
 okay just hey guys welcome subscribe""")
NOISE = ytar.FILLER - CARRIES_MEANING
STRETCHED = re.compile(r"ا+م{2,}|[هم]م+م|ا+ه+|u+[hm]+|a+h+|e+r+|h+m+")  # اممممم، آآآه، ummm
QUESTION = re.compile(r"[؟?][\W_]*$")


class Parser(argparse.ArgumentParser):
    """argparse with Arabic errors; the other transcript tools use it too."""
    AR = (("unrecognized arguments", "خيار غير معروف"), ("the following arguments are required", "ينقص الأمر"),
          ("expected one argument", "يحتاج إلى قيمة بعده"), ("argument ", "الخيار "))

    def __init__(self, doc):
        super().__init__(description=doc, allow_abbrev=False,
                         formatter_class=argparse.RawDescriptionHelpFormatter)

    def error(self, message):
        for en, ar in self.AR:
            message = message.replace(en, ar)
        self.exit(2, f"الأمر غير صحيح. {message}\nاكتب --help لترى طريقة الاستخدام.\n")


def positive(s):
    try:
        n = float(s)
    except ValueError:
        n = 0
    if not (n > 0 and math.isfinite(n)):
        raise argparse.ArgumentTypeError(f"«{s}» ليس رقمًا أكبر من صفر")
    return n


def read(path):
    if not os.path.isfile(path):
        sys.exit(f"الملف غير موجود: {path}")
    try:
        with open(path, encoding="utf-8-sig") as fh:
            return fh.read()
    except UnicodeDecodeError:
        sys.exit(f"ترميز الملف ليس UTF-8: {path}\nاحفظه بترميز UTF-8 ثم أعد المحاولة.")
    except OSError as e:
        sys.exit(f"لم أستطع فتح الملف: {path} ({e.strerror})")


def parse_ts(s):
    p = s.strip().replace(",", ".").split(":")
    return sum(float(x) * 60 ** n for n, x in enumerate(reversed(p)))


def from_captions(raw):
    lines, cues, cur = raw.splitlines(), [], None
    # YouTube's automatic vtt repeats the previous line in every cue; its inline word times give it away
    rolling, last = re.search(r"<\d\d:\d\d:", raw), None
    for n, line in enumerate(lines):
        m = re.match(r"\s*(\d[\d:.,]+)\s*-->\s*(\d[\d:.,]+)", line)
        if m:
            cur = [parse_ts(m.group(1)), parse_ts(m.group(2)), []]
            cues.append(cur)
            continue
        if not line:
            cur = None
        text = re.sub(r"<[^>]*>", "", line).strip()
        if cur is None or not text:
            continue
        if text.isdigit() and n + 1 < len(lines) and "-->" in lines[n + 1]:
            continue  # srt cue number; a digit line anywhere else is speech
        if rolling and text == last:
            continue
        last = text
        cur[2].append(text)
    return [(a, b, " ".join(t)) for a, b, t in cues]


def load(path):
    """[(start, end, text)] sorted by start, without empty cues. Exits with an Arabic message if unreadable."""
    raw = read(path)
    try:
        if path.lower().endswith(".json"):
            d = json.loads(raw)
            segs = d if isinstance(d, list) else d["segments"]
            cues = [(float(s["start"]), float(s["end"]), (s.get("text") or "").strip()) for s in segs]
        else:
            cues = from_captions(raw)
    except (ValueError, KeyError, TypeError, AttributeError):
        sys.exit(f"لم أفهم محتوى الملف: {path}\nالأنواع المقبولة: srt أو vtt أو json من whisper.")
    cues = sorted(c for c in cues if c[2])
    if not cues:
        sys.exit(f"لا يوجد كلام بتوقيتات في الملف: {path}\nالأنواع المقبولة: srt أو vtt أو json من whisper.")
    return cues


def is_noise(w):
    return w in NOISE or STRETCHED.fullmatch(w) is not None


def is_filler(text, before=""):
    """Every word is noise, and it neither asks nor answers a question ("جاهز؟" "آه")."""
    w = ytar.words(text)
    return bool(w) and all(map(is_noise, w)) and not QUESTION.search(text) and not QUESTION.search(before)


def find_cuts(cues, floor=0.45):
    """Cuts sorted by start. They never overlap, so their lengths can be summed."""
    cuts, heard = [], []   # heard: (cut start, opening words) of each cue that was real speech
    spoken_to = cues[0][0]  # captions can overlap: silence starts after the latest end so far
    for i, (s, e, t) in enumerate(cues):
        if s - spoken_to > floor:
            cuts.append({"kind": "DEAD", "start": spoken_to + floor / 2, "end": s - floor / 2,
                         "why": f"صمت {s - spoken_to:.2f} ثانية"})
        start = max(s, spoken_to)
        if is_filler(t, cues[i - 1][2] if i else ""):
            nxt = cues[i + 1][0] if i + 1 < len(cues) else e
            cuts.append({"kind": "FILLER", "start": start, "end": min(e, nxt), "why": t[:48]})
        else:
            w = ytar.words(t)
            opening = ([x for x in w if not is_noise(x)] or w)[:5]
            if heard:
                was_at, was = heard[-1]
                # the first try may stop early, so the retake only has to begin with all of it
                if len(was) >= 3 and opening[:len(was)] == was:
                    cuts.append({"kind": "REPEAT", "start": was_at, "end": s, "why": f"أُعيدت: «{' '.join(was)}»"})
            if opening:
                heard.append((start, opening))
        spoken_to = max(spoken_to, e)
    # A REPEAT spans the whole failed try, so any silence or filler inside it is dropped here.
    out, done = [], 0.0
    for c in sorted(cuts, key=lambda c: (c["start"], -c["end"])):
        c["start"], c["end"] = round(max(c["start"], done), 3), round(c["end"], 3)
        if c["end"] > c["start"]:
            out.append(c)
            done = c["end"]
    return out


def tc(t):
    cs = round(t * 100)
    return f"{cs // 6000:02d}:{cs % 6000 // 100:02d}.{cs % 100:02d}"


def main():
    p = Parser(__doc__)
    p.add_argument("transcript")
    p.add_argument("--floor", type=positive, default=0.45)
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    cues = load(a.transcript)
    dur = max(c[1] for c in cues)
    cuts = find_cuts(cues, a.floor)
    removed = sum(c["end"] - c["start"] for c in cuts)
    if a.json:
        print(json.dumps({"source": a.transcript, "duration": dur, "cuts": cuts, "removed": round(removed, 3),
                          "out": round(dur - removed, 3)}, indent=1, ensure_ascii=False))
        return
    print(f"\n  {a.transcript}\n  المدة {tc(dur)}، عدد المقاطع {len(cues)}، حد السكتة {a.floor} ثانية\n")
    for c in cuts:
        print(f"    {c['kind']:<7} {tc(c['start'])} -> {tc(c['end'])}  {c['end'] - c['start']:6.2f}s   {c['why']}")
    if not cuts:
        print("    لا يوجد ما يستحق القص.")
    print(f"\n  عدد القصّات: {len(cuts)}\n  المحذوف: {removed:.2f} ثانية ({removed / dur * 100 if dur else 0:.1f}%)"
          f"\n  المدة بعد القص: {tc(dur - removed)}\n")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
