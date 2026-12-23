#!/usr/bin/env python3
"""title.py - يفحص عنوان الفيديو مع نص الصورة المصغّرة قبل النشر.

    python3 title.py --title "..." --thumb "نص الصورة"
    python3 title.py titles.txt            # عنوان في كل سطر، والنتيجة مرتّبة
    python3 title.py --title "..." --json

العنوان والصورة وحدة واحدة: إن كرّرت الصورة كلام العنوان ضاع نصف المساحة.
الطول: يُقصّ العنوان عند نحو 60 حرفًا في بحث الحاسوب ونحو 40 على الجوال، وهما رقمان تقريبيان.
أما 100 حرف فهو الحد الأقصى في يوتيوب. الدرجة لترتيب عناوينك فقط، ولا تتوقّع عدد النقرات.
"""
# Adapted from youtube-agent-skill by Jake Schincariol (MIT) and neel-youtube-skills by Youssef SaKran (MIT).
import argparse, json, os, re, sys, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "yt-script-ar"))
from ytar import CONCRETE, STOP, TASHKEEL, VAGUE, WORD, is_in, norm, variants, words

DESKTOP, MOBILE, HARD, THUMB_WORDS = 60, 40, 100, 3
# The lookahead spares real words such as تتتبع, where three ت in a row is correct spelling.
STRETCH = re.compile(r"(?!ت{3}(?!ت)\w)([\u0621-\u064A])\1{2,}")
STACKED = re.compile(r"([!؟?])\1|[!؟?]{3,}")
PICTURE = r"[\U0001F000-\U0001F1E5\U0001F200-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\u231A-\u23FF]"
EMOJI = re.compile(r"[\U0001F1E6-\U0001F1FF]{2}|[0-9#*]\uFE0F?\u20E3|"
                   + PICTURE + r"[\uFE0F\U0001F3FB-\U0001F3FF]*(?:\u200D" + PICTURE + r"[\uFE0F\U0001F3FB-\U0001F3FF]*)*")


def visible(s):
    """Drop tashkeel and other zero-width marks; tatweel stays because it takes up space."""
    return "".join(c for c in s if unicodedata.category(c) not in ("Mn", "Cf"))


def same(a, b):
    """الفيديو = فيديو = بالفيديو. A shared base under 4 letters is too weak: سكرة and بكرة both give كرة."""
    va, vb = variants(a), variants(b)
    return a in vb or b in va or any(len(x) >= 4 for x in va & vb)


def check(title, thumb=None):
    t = title.strip()
    seen = visible(t)
    bare = TASHKEEL.sub("", t)
    calm = STRETCH.sub(r"\1", bare)
    n, ws = len(seen), words(calm)
    issues, good = [], []
    if len(t) > HARD:
        issues.append(("length", f"{len(t)} حرفًا مع التشكيل والرموز، والحد الأقصى في يوتيوب {HARD}"))
    elif n > DESKTOP:
        issues.append(("length", f"{n} حرفًا، وبحث الحاسوب يقصّ العنوان عند نحو {DESKTOP}"))
    else:
        good.append(f"الطول {n} حرفًا، ضمن حد الحاسوب التقريبي ({DESKTOP})")
    if n > MOBILE:
        head = seen[:MOBILE].rsplit(" ", 1)[0]
        issues.append(("mobile", f"قد لا يظهر على الجوال إلا «{head}...»، فتأكد أن الموضوع واضح فيه"))

    stretched = [w for w in bare.split() if STRETCH.search(w)]
    if stretched:
        issues.append(("shouting", f"حروف مكرّرة للصراخ: {'، '.join(stretched)}"))
    if STACKED.search(t):
        issues.append(("shouting", "علامات تعجب أو استفهام متراكمة، وواحدة تكفي"))
    if "ــ" in t or t.count("ـ") > 2:
        issues.append(("shouting", "تطويل زائد (ـــ)، احذفه"))
    emoji = len(EMOJI.findall(t))
    if emoji > 2:
        issues.append(("shouting", f"{emoji} رموز تعبيرية، والحد الأعلى اثنان"))

    vague = list(dict.fromkeys(w for w in WORD.findall(calm) if is_in(norm(w), VAGUE)))
    if vague:
        issues.append(("vague", f"كلام عام: {'، '.join(vague)}. ضع مكانه رقمًا أو اسمًا أو تاريخًا"))
    # norm() keeps the length of bare text, so spans map back to the user's own spelling
    nums = [bare[m.start():m.end()].strip() for m in CONCRETE.finditer(norm(bare))]
    if nums:
        good.append(f"فيه شيء محدد ({'، '.join(nums[:3])})")
    else:
        issues.append(("no-number", "لا رقم فيه ولا مدة. إن كان فيه اسم شخص أو أداة فتجاهل هذه الملاحظة"))
    if t.endswith(("?", "؟")):
        good.append("سؤال مفتوح في العنوان")
    if all(w in STOP for w in ws[:3]):
        issues.append(("front-load", "أول ثلاث كلمات لا تقول شيئًا، فقدّم الموضوع"))

    if thumb:
        hs = WORD.findall(STRETCH.sub(r"\1", TASHKEEL.sub("", thumb)))
        shared = list(dict.fromkeys(h for h in hs if norm(h) not in STOP
                                    and any(same(norm(h), w) for w in ws if w not in STOP)))
        if shared:
            issues.append(("duplicate", f"الصورة تكرّر من العنوان: {'، '.join(shared)}. اجعلها تقول ما لا يقوله"))
        else:
            good.append("كلام الصورة مختلف عن كلام العنوان")
        if len(hs) > THUMB_WORDS:
            issues.append(("thumb-length", f"عدد كلمات الصورة {len(hs)}، والحد الأعلى {THUMB_WORDS}"))
    score = max(0, min(100, 100 - 14 * len(issues) + 4 * len(good)))
    return {"title": t, "chars": n, "score": score, "issues": issues, "good": good}


def show(r):
    print(f"\n  «{r['title']}»")
    print(f"  الطول {r['chars']}   الدرجة {r['score']}/100")
    for _, m in r["issues"]:
        print(f"    ✗ {m}")
    for m in r["good"]:
        print(f"    ✓ {m}")


class Parser(argparse.ArgumentParser):
    def format_help(self):
        return __doc__

    def error(self, message):
        sys.exit("خطأ: الأمر غير صحيح. اكتب --title \"العنوان\" أو مسار ملف واحد، ومعه --thumb و--json عند الحاجة.")


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    p = Parser(allow_abbrev=False)
    p.add_argument("file", nargs="?")
    p.add_argument("--title")
    p.add_argument("--thumb")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    if (a.file is None) == (a.title is None):
        p.error("")
    if a.file is None:
        lines = [a.title]
    else:
        try:
            with open(a.file, encoding="utf-8-sig") as f:
                lines = f.read().splitlines()
        except FileNotFoundError:
            sys.exit(f"خطأ: الملف غير موجود: {a.file}")
        except (OSError, UnicodeDecodeError):
            sys.exit(f"خطأ: تعذّرت قراءة الملف. تأكد أنه ملف نصي بترميز UTF-8: {a.file}")
    rows = [check(x, a.thumb) for x in lines if x.strip()]
    if not rows:
        sys.exit("خطأ: لا يوجد عنوان لفحصه.")
    rows.sort(key=lambda r: -r["score"])
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
        return
    for r in rows:
        show(r)
    print()


if __name__ == "__main__":
    main()
