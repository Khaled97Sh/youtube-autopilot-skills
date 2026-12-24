#!/usr/bin/env python3
"""hookcheck.py - راجع الهوك قبل أن تصوّره.

    python3 hookcheck.py hooks.txt            # هوك في كل سطر
    python3 hookcheck.py --hook "سطر واحد"    # هوك واحد
    python3 hookcheck.py --json hooks.txt     # مخرج للأدوات

ست ملاحظات واسم الصيغة، بلا درجة. جرّبنا الدرجة على 69 هوكًا عربيًا حقيقيًا فلم تميّز القوي من الضعيف،
فحذفناها. التفاصيل في README. الملاحظة سؤال تراجعه بنفسك، وليست حكمًا على الهوك.

Adapted from youtube-agent-skill by Jake Schincariol (MIT).
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ytar

LOW, HIGH = 7, 20  # words a speaker gets through in about ten seconds
OPENER = re.compile(r"(?<!\w)(?:مرحبا|اهلا|يا هلا|هلا والله|السلام عليكم|صباح الخير|مساء الخير|فيديو جديد|حلقه جديده"
                    r"|اشتركوا|اشترك في|لا تنسوا الاشتراك|الجرس|قبل (?:ان|ما) (?:نبدا|نبلش)|(?:نتكلم|نتحدث|نحكي) عن)(?!\w)")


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


# (key, True when fine, what to look at otherwise)
CHECKS = [
    ("opening", lambda t: not OPENER.search(" ".join(ytar.words(t)[:12])),
     "يبدأ بترحيب أو تمهيد أو طلب اشتراك. ادخل في الموضوع من أول جملة"),
    ("concrete", lambda t: bool(ytar.CONCRETE.search(ytar.norm(t))),
     "لا رقم فيه ولا مدة. إن كان فيه اسم أو مكان أو شيء محدد فتجاهل هذا"),
    ("address", lambda t: ytar.count_you(t) > 0, "لا يخاطب المشاهد. مقبول في القصص"),
    ("plain", lambda t: not ytar.count_in(t, ytar.VAGUE), "فيه كلام عام مثل «رهيب» أو «صادم». ضع مكانه شيئًا محددًا"),
    ("open", lambda t: not ytar.CLOSED.search(ytar.norm(t)), "قد يجيب عن سؤاله بنفسه. هل بقي سبب للمتابعة؟"),
    ("length", lambda t: LOW <= len(ytar.words(t)) <= HIGH,
     f"خارج {LOW} إلى {HIGH} كلمة. اقرأه بصوت عالٍ وانظر أين ينقطع نفسك"),
]


def classify(text):
    """(formula or None, patterns matched). On a tie the earlier formula in hooks.json wins."""
    t, best, hits = ytar.norm(text), None, 0
    for f in FORMULAS:
        n = sum(re.search(p, t) is not None for p in f["match"])
        if n > hits:
            best, hits = f, n
    return best, hits


def check(text):
    checks = {key: fn(text) for key, fn, _ in CHECKS}
    f, hits = classify(text)
    return {"hook": text.strip(), "checks": checks, "notes": [n for key, _, n in CHECKS if not checks[key]],
            "formula": f["name"] if f else "غير مصنّف", "formula_en": f["name_en"] if f else None, "matched": hits}


def report(r):
    print(f"\n  {r['hook']}\n    الصيغة: {r['formula']}")
    for n in r["notes"] or ["لا ملاحظات"]:
        print(f"    - {n}")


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
    out = [check(l) for l in lines]
    if as_json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return
    for r in out:
        report(r)
    print()


if __name__ == "__main__":
    main()
