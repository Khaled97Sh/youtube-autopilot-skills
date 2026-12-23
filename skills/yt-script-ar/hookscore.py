#!/usr/bin/env python3
"""hookscore.py - قيّم الهوك قبل أن تصوّره.

    python3 hookscore.py hooks.txt            # هوك في كل سطر، مرتبة من الأقوى
    python3 hookscore.py --hook "سطر واحد"    # هوك واحد
    python3 hookscore.py --json hooks.txt     # مخرج للأدوات

خمس خصائص، كل واحدة من ٠ إلى ١٠٠. الحكم = ٦٠٪ من المتوسط + ٤٠٪ من أضعف خاصية، لأن الهوك
يخسر الناس عند أضعف نقطة فيه، والمتوسط وحده يخفيها.

حدود الأداة: هذا تقدير بقواعد بسيطة (heuristic) وليس توقعًا للمشاهدات. نتائج اختباره على
هوكات عربية حقيقية في README. الدرجة المنخفضة سبب لتراجع الهوك، والدرجة العالية ليست وعدًا.

Adapted from youtube-agent-skill by Jake Schincariol (MIT).
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ytar

LOW, HIGH = 7, 20  # Arabic packs more into a word than English, whose band is 9-24


def die(msg):
    sys.exit(f"خطأ: {msg}")


def read(path):
    try:
        with open(path, encoding="utf-8-sig") as f:
            return f.read()
    except FileNotFoundError:
        die(f"الملف غير موجود: {path}")
    except (OSError, UnicodeDecodeError):
        die(f"تعذرت قراءة الملف (المطلوب ملف نصي بترميز UTF-8): {path}")


FORMULAS = json.loads(read(os.path.join(HERE, "hooks.json")))["hooks"]


def clamp(v):
    return max(0, min(100, v))


def specificity(t):
    if not ytar.words(t):
        return 0
    s = 34 + 22 * len(ytar.CONCRETE.findall(ytar.norm(t)))
    s -= 16 * ytar.count_in(t, ytar.VAGUE) + 5 * ytar.count_in(t, ytar.FILLER)
    # Arabic has no capitals, so only Latin names inside the line (ChatGPT, YouTube) earn this
    return clamp(s + min(18, 6 * sum("A" <= x[:1] <= "Z" for x in t.split()[1:])))


def address(t):
    first = 30 if ytar.count_you(" ".join(ytar.words(t)[:6])) else 0
    return clamp(26 + 20 * ytar.count_you(t) + first)


def stakes(t):
    return clamp(22 + 26 * ytar.count_in(t, ytar.STAKE) + (14 if ytar.CONCRETE.search(ytar.norm(t)) else 0))


def curiosity(t):
    question = 18 if t.strip().endswith(("?", "؟")) else 0
    closed = 18 if ytar.CLOSED.search(ytar.norm(t)) else 0  # it answers itself: no gap left
    return clamp(24 + 17 * ytar.count_in(t, ytar.CURIOSITY) + question - closed)


def brevity(t):
    n = len(ytar.words(t))
    if n == 0:
        return 0
    if n < LOW:
        return max(30, 100 - (LOW - n) * 11)
    return 100 if n <= HIGH else max(10, 100 - (n - HIGH) * 7)


PROPS = [("SPECIFICITY", "التحديد", specificity, "بدّل صفة برقم حقيقي أو اسم أو تاريخ"),
         ("ADDRESS", "المخاطبة", address, "خاطب المشاهد مباشرة في أول ست كلمات"),
         ("STAKES", "الثمن", stakes, "قل ماذا يخسر إذا بقي على طريقته"),
         ("CURIOSITY", "الفضول", curiosity, "احذف نصف الجملة الذي يجيب عن السؤال"),
         ("BREVITY", "الطول", brevity, f"من {LOW} إلى {HIGH} كلمة. اقرأه بصوتك وتوقف حيث ينقطع نفسك")]


def classify(text):
    """(formula or None, patterns matched). On a tie the earlier formula in hooks.json wins."""
    t, best, hits = ytar.norm(text), None, 0
    for f in FORMULAS:
        n = sum(re.search(p, t) is not None for p in f["match"])
        if n > hits:
            best, hits = f, n
    return best, hits


def band(v):
    return "قوي" if v >= 72 else "مقبول" if v >= 55 else "ضعيف"


def score(text):
    parts = {key: fn(text) for key, _, fn, _ in PROPS}
    verdict = round(0.6 * sum(parts.values()) / len(parts) + 0.4 * min(parts.values()))
    f, hits = classify(text)
    return {"hook": text.strip(), "properties": parts, "verdict": verdict, "band": band(verdict),
            "formula": f["name"] if f else "غير مصنّف", "formula_en": f["name_en"] if f else None,
            "matched": hits}


def report(r):
    print(f"\n  {r['hook']}\n  {'-' * min(72, max(20, len(r['hook'])))}")
    for key, name, _, _ in PROPS:
        v = r["properties"][key]
        print(f"    {name:<9} {v:3d}  {'#' * (v // 5)}")
    print(f"    {'الحكم':<9} {r['verdict']:3d}  {r['band']}")
    print(f"    الصيغة: {r['formula']}" + ("" if r["matched"] else " (لم تطابق أي صيغة: غالبًا هذا ملخص وليس هوكًا)"))
    key, name, _, fix = min(PROPS, key=lambda p: r["properties"][p[0]])
    print(f"    الأضعف: {name} - {fix}")


def main():
    a = sys.argv[1:]
    if not a or "-h" in a or "--help" in a:
        print(__doc__)
        sys.exit(0 if a else 1)
    as_json = "--json" in a
    a = [x for x in a if x != "--json"]
    if a and a[0] == "--hook":
        if len(a) != 2 or not a[1].strip():
            die('اكتب هوكًا واحدًا بين علامتي اقتباس بعد --hook')
        lines = [a[1]]
    elif len(a) != 1 or a[0].startswith("-"):
        die("خيار غير معروف أو ملف ناقص. جرّب --help")
    else:
        lines = [l for l in read(a[0]).splitlines() if l.strip()]
        if not lines:
            die(f"الملف فارغ: {a[0]}")
    out = sorted(map(score, lines), key=lambda r: -r["verdict"])
    if as_json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return
    for r in out:
        report(r)
    if len(out) > 1:
        print(f"\n  الأقوى: {out[0]['hook']}  ({out[0]['verdict']}، {out[0]['band']})\n")


if __name__ == "__main__":
    main()
