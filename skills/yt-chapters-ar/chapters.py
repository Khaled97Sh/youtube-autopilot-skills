#!/usr/bin/env python3
"""chapters.py - فصول يوتيوب من نص فيه توقيتات (srt أو vtt أو json من whisper).

    python3 chapters.py transcript.srt
    python3 chapters.py transcript.srt --target 8 --json

شروط يوتيوب التي تفحصها الأداة: البداية عند 00:00، وثلاثة فصول على الأقل، و10 ثوانٍ على الأقل لكل فصل.
مكان الفصل يأتي من السكتات ومن تغيّر الكلمات حولها. العناوين مسودة من كلمات الموضوع، فأعد كتابتها.
"""
# Adapted from youtube-agent-skill by Jake Schincariol (MIT).
import json, os, sys
from collections import Counter
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "yt-edit-ar"))
sys.path.insert(0, os.path.join(HERE, "..", "yt-script-ar"))
import ytar  # noqa: E402
from deadair import Parser, is_noise, load, positive  # noqa: E402  (same parser, one implementation)

MIN = 10.0
# Said in every section of every video, so they never name one.
COMMON = ytar.wordset("""رح راح سوف لازم ممكن يمكن شي شيء اشياء حاجة حاجات اليوم النهارده فيديو نحكي احكي نتكلم اتكلم
 نتحدث بدي بدك بدنا عايز عاوز ابغى تبغى نبدأ نشوف اول ثاني تاني ليس صار صارت video today thing things going""")
SKIP = ytar.STOP | ytar.FILLER | ytar.YOU | COMMON
ARTICLES = [p for p in ytar.PREFIXES if p.endswith(("ال", "لل"))]


def topics(text):
    """[(key, spelling)]: والمونتاج and المونتاج share the key مونتاج; the spelling keeps ة and همزة for titles."""
    out = []
    for word in ytar.WORD.findall(ytar.TASHKEEL.sub("", text)):
        key = ytar.norm(word)
        if len(key) < 3 or key.isdigit() or is_noise(key) or ytar.is_in(key, SKIP):
            continue
        if key[0] == "و" and key[1:] in SKIP:  # ytar.variants() leaves two-letter words alone: وفي، ومن
            continue
        for p in ARTICLES:
            if key.startswith(p) and len(key) - len(p) >= 3:
                key = key[len(p):]
                word = word[len(p):] if p == "لل" else word[len(p) - 2:]
                break
        out.append((key, word))
    return out


def keys(cues):
    return {k for c in cues for k, _ in topics(c[2])}


def mmss(t):
    h, m, s = int(t) // 3600, int(t) % 3600 // 60, int(t) % 60
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def problems(chapters):
    """What YouTube would reject, in Arabic. Empty means the list is valid."""
    out = []
    if not chapters or int(chapters[0]["start"]) != 0:
        out.append("الفصل الأول لا يبدأ عند 00:00")
    if len(chapters) < 3:
        out.append(f"عدد الفصول {len(chapters)}، والمطلوب 3 على الأقل")
    out += [f"الفصل {c['label']} أقصر من 10 ثوانٍ" for c in chapters if c["seconds"] < MIN]
    return out


def build(cues, target=7):
    dur = max(c[1] for c in cues)
    cand = []
    for i in range(1, len(cues)):
        kb, ka = keys(cues[max(0, i - 12):i]), keys(cues[i:i + 12])
        shift = 1 - len(kb & ka) / len(kb | ka) if kb | ka else 0
        cand.append(((cues[i][0] - cues[i - 1][1]) * 1.6 + shift * 3.2, cues[i][0]))
    picked = [0.0]
    for _, t in sorted(cand, reverse=True):
        if len(picked) >= target:
            break
        if dur - t >= MIN and all(abs(t - p) >= MIN for p in picked):
            picked.append(t)
    picked.sort()
    ends = picked[1:] + [dur]
    found = [topics(" ".join(c[2] for c in cues if t <= c[0] < end)) for t, end in zip(picked, ends)]
    total = Counter(k for f in found for k, _ in f)
    chapters = []
    for n, (t, end, f) in enumerate(zip(picked, ends, found), 1):
        here = Counter(k for k, _ in f)
        # frequent here and rare in the other chapters; equal scores keep spoken order
        top = sorted(here, key=lambda k: -here[k] ** 2 / total[k])[:3]
        title = " ".join(Counter(w for k, w in f if k == key).most_common(1)[0][0] for key in here if key in top)
        chapters.append({"start": round(t, 2), "label": mmss(t), "draft_title": title or f"القسم {n}",
                         "seconds": round(end - t, 2)})
    return chapters


def main():
    p = Parser(__doc__)
    p.add_argument("transcript")
    p.add_argument("--target", type=positive, default=7)
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    chapters = build(load(a.transcript), int(a.target))
    bad = problems(chapters)
    if a.json:
        print(json.dumps({"valid": not bad, "problems": bad, "chapters": chapters}, indent=1, ensure_ascii=False))
        return
    print()
    for c in chapters:
        print(f"{c['label']} {c['draft_title']}")
    print()
    if bad:
        print("  القائمة غير صالحة، ولن يحوّلها يوتيوب إلى فصول:")
        for b in bad:
            print(f"    - {b}")
    else:
        print(f"  القائمة صالحة. عدد الفصول: {len(chapters)}")
    print("  العناوين مسودة من كلمات الموضوع. أعد كتابة كل عنوان قبل اللصق.\n")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
