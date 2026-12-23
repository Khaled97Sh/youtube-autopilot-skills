#!/usr/bin/env python3
"""swipe.py - رتّب الفيديوهات بحسب تفوقها على قناتها هي، ثم سمِّ صيغة العنوان.

    python3 swipe.py collected.json
    python3 swipe.py collected.json --min 2.0 --json

الملف قائمة جمعتها أنت، عنصر لكل فيديو:

    [{"channel": "اسم القناة", "title": "...", "views": 412000, "url": "...", "duration": 613}, ...]

عدد المشاهدات وحده يرتب القنوات بحسب حجمها. لذلك نقسم مشاهدات كل فيديو على وسيط قناته.
الوسيط يحتاج أربعة فيديوهات على الأقل من كل قناة، والقناة الأقل من ذلك تُستبعد ويُذكر اسمها.

الصيغة تأتي من ../yt-script-ar/hooks.json وتصف كلمات العنوان فقط، ولا تفسر سبب النجاح.

Adapted from youtube-agent-skill by Jake Schincariol (MIT).
"""
import collections, json, math, os, statistics, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "yt-script-ar"))
from hookscore import classify, die, read

MIN_VIDEOS, SHOWN = 4, 25


def number(v, what):
    try:
        n = float(v)
    except (TypeError, ValueError):
        n = -1
    if not math.isfinite(n) or n < 0:
        die(f"{what} يجب أن يكون رقمًا موجبًا، والموجود: {v}")
    return n


def load(path):
    try:
        rows = json.loads(read(path))
    except ValueError:
        die(f"الملف ليس JSON سليمًا: {path}")
    if isinstance(rows, dict):
        rows = rows.get("videos")
    if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) for r in rows):
        die("المطلوب قائمة فيديوهات: [{...}, {...}]. الشكل الكامل في --help")
    return rows


def rank(rows, least=1.5):
    """(outliers, skipped channels) - each video as a multiple of its own channel's median."""
    by = collections.defaultdict(list)
    for r in rows:
        by[r.get("channel") or "؟"].append((r, number(r.get("views") or 0, "عدد المشاهدات")))
    out, thin = [], []
    for ch, vids in by.items():
        if len(vids) < MIN_VIDEOS:
            thin.append((ch, len(vids)))
            continue
        med = statistics.median(v for _, v in vids)
        for r, views in vids:
            multiple = views / med if med else 0
            if multiple >= least:
                title = r.get("title") or ""
                f, _ = classify(title)
                out.append({"channel": ch, "title": title, "views": int(views), "median": int(med),
                            "multiple": round(multiple, 2), "formula": f["name"] if f else "غير مصنّف",
                            "formula_en": f["name_en"] if f else None, "url": r.get("url") or ""})
    return sorted(out, key=lambda r: -r["multiple"]), thin


def main():
    a = sys.argv[1:]
    if not a or "-h" in a or "--help" in a:
        print(__doc__)
        sys.exit(0 if a else 1)
    as_json = "--json" in a
    a = [x for x in a if x != "--json"]
    least = 1.5
    if "--min" in a:
        i = a.index("--min")
        if i + 1 == len(a):
            die("اكتب رقمًا بعد --min، مثل: --min 2.0")
        least = number(a[i + 1], "--min")
        del a[i:i + 2]
    if len(a) != 1 or a[0].startswith("-"):
        die("خيار غير معروف أو ملف ناقص. جرّب --help")
    rows = load(a[0])
    out, thin = rank(rows, least)
    if as_json:
        print(json.dumps({"outliers": out, "skipped_thin_channels": thin}, ensure_ascii=False, indent=1))
        return
    print(f"\n  فيديوهات: {len(rows)}، ومنها {len(out)} حققت {least:g}x أو أكثر من وسيط قناتها\n")
    for r in out[:SHOWN]:
        print(f"  {r['multiple']:.2f}x  {r['title']}")
        print(f"         {r['channel']} | {r['views']:,} مشاهدة، والوسيط {r['median']:,} | الصيغة: {r['formula']}")
    if len(out) > SHOWN:
        print(f"\n  عُرض أول {SHOWN} فقط. القائمة كاملة مع --json")
    if not out:
        print("  لم يصل أي فيديو إلى هذا الحد. اجمع فيديوهات أكثر من كل قناة أو خفّض --min")
    if thin:
        print(f"\n  قنوات مستبعدة لأن فيها أقل من {MIN_VIDEOS} فيديوهات: " + "، ".join(f"{c} ({n})" for c, n in thin))
    if out:
        print("\n  الصيغ في الفيديوهات المتفوقة:")
        for name, n in collections.Counter(r["formula"] for r in out).most_common():
            print(f"    {n}x  {name}")
    print()


if __name__ == "__main__":
    main()
