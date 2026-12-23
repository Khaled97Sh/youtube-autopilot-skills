#!/usr/bin/env python3
"""retention.py - يقرأ ملف الاحتفاظ بالجمهور من YouTube Studio ويحدد أين يخرج الناس.

    python3 retention.py retention.csv --duration 600
    python3 retention.py retention.csv --duration 600 --transcript transcript.srt
    python3 retention.py retention.csv --json

  --duration     مدة الفيديو بالثواني. ضرورية لمعرفة الثانية إذا كان الموضع في الملف نسبة مئوية
  --transcript   نص الفيديو بتوقيتاته، ليظهر ما كنت تقوله عند كل هبوط

  HOOK LEAK   ما خسرته في أول 30 ثانية
  CLIFFS      هبوط حاد في لحظة محددة
  SLIDE       النزول البطيء في بقية الفيديو
"""
# Adapted from youtube-agent-skill by Jake Schincariol (MIT).
import csv, json, os, re, sys
from statistics import median
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "yt-edit-ar"))
sys.path.insert(0, os.path.join(HERE, "..", "yt-script-ar"))
import ytar  # noqa: E402
from deadair import Parser, load, positive, read, tc  # noqa: E402

# Matched against ytar.norm() text, so spelled the way it folds: ة -> ه, ئ -> ي
POSITION = re.compile(r"موضع|موقع|وقت|زمن|منقض|ثاني|ثواني|position|elapsed|second")
RETENTION = re.compile(r"احتفاظ|مشاهد|retention|watch")
RELATIVE = re.compile(r"نسبي|relative")
IS_SECONDS = re.compile(r"ثاني|ثواني|second")
IS_PERCENT = re.compile(r"%|نسبه|ميوي|percent|ratio")


def number(cell):
    """'٧٨٫٥٪' -> 78.5; None when the cell is not a number."""
    s = re.sub(r"[%\s\u200e\u200f\u202a-\u202e\u066c]", "", ytar.norm(cell))
    s = re.sub(r",(?=\d{3}(?:\D|$))", "", s).replace(",", ".")  # 1,000 is thousands; 78,5 is a decimal
    return float(s) if re.fullmatch(r"-?\d+(?:\.\d+)?", s) else None


def load_csv(path):
    """(points sorted by position, position header). Columns are found by name, else the first two numbers."""
    lines = read(path).splitlines()
    first = next((x for x in lines if x.strip()), "")
    delim = next((d for d in ";\t" if d in first), ",")
    rows, pos, ret, header = [], None, None, ""
    for r in csv.reader(lines, delimiter=delim):
        nums = [number(c) for c in r]
        if not rows and all(n is None for n in nums):
            names = [ytar.norm(c) for c in r]
            p = next((i for i, c in enumerate(names) if POSITION.search(c)), None)
            q = next((i for i, c in enumerate(names)
                      if i != p and RETENTION.search(c) and not RELATIVE.search(c)), None)
            if p is not None and q is not None:
                pos, ret, header = p, q, names[p]
            continue
        if pos is not None:
            pair = [nums[i] if i < len(nums) else None for i in (pos, ret)]
        else:
            pair = [n for n in nums if n is not None][:2]
        if len(pair) == 2 and None not in pair:
            rows.append(tuple(pair))
    return sorted(rows, key=lambda r: r[0]), header


def analyse(rows, header="", dur=None):
    xs, ys = [r[0] for r in rows], [r[1] for r in rows]
    if max(ys) <= 3:  # the API gives 0..1 ratios; real percentages start near 100
        ys = [y * 100 for y in ys]
    if IS_SECONDS.search(header) and not IS_PERCENT.search(header):
        pct = False
    elif max(xs) <= 1.05:
        xs, pct = [x * 100 for x in xs], True
    elif IS_PERCENT.search(header):
        pct = True
    else:  # a short video's seconds also fit under 100, so trust a duration that matches the last point
        pct = max(xs) <= 100.5 and not (dur and max(xs) < 98 and abs(max(xs) - dur) <= max(2, dur * 0.02))
    per_unit = 1 if not pct else dur / 100 if dur else None  # seconds in one step of the axis
    cutoff = 30 / per_unit if per_unit else 10.0

    steps = [(xs[i - 1], xs[i], ys[i - 1] - ys[i]) for i in range(1, len(xs)) if xs[i] > xs[i - 1]]
    inside = [y for x, y in zip(xs, ys) if x <= cutoff] or ys[:1]
    for a, b, lost in steps:  # points can be further apart than 30 seconds: read the line between them
        if a < cutoff < b:
            inside.append(ys[xs.index(b)] + lost * (b - cutoff) / (b - a))
    # A cliff must stand out from this video's usual step, or a steady slide would read as five cliffs.
    usual = median(max(d, 0) / (b - a) for a, b, d in steps) if steps else 0
    steep = sorted((s for s in steps if s[2] > 0.8 and s[2] / (s[1] - s[0]) >= 2 * usual),
                   key=lambda s: -s[2] / (s[1] - s[0]))
    # HOOK LEAK already covers the opening: list only its worst step, so it cannot crowd out later cliffs
    steep = [s for s in steep if s[0] < cutoff][:1] + [s for s in steep if s[0] >= cutoff][:5]
    cliffs = [{"from": round(a, 2), "to": round(b, 2), "lost": round(d, 2), "in_hook": a < cutoff,
               "at_seconds": round(a * per_unit, 1) if per_unit else None,
               "to_seconds": round(b * per_unit, 1) if per_unit else None} for a, b, d in steep]
    rest = [s for s in steps if s[0] >= cutoff and s not in steep]
    span = sum(b - a for a, b, _ in rest)
    slide = sum(d for *_, d in rest) / span if span else 0
    return {"points": len(rows), "axis": "percent" if pct else "seconds", "start": round(ys[0], 2),
            "end": round(ys[-1], 2), "hook_window": "30s" if per_unit else "10%",
            "hook_leak": round(ys[0] - min(inside), 2), "cliffs": cliffs, "slide_per_unit": round(slide, 3),
            "slide_per_minute": round(slide / per_unit * 60, 2) if per_unit else None}


def add_said(cliffs, cues):
    for c in cliffs:
        if c["at_seconds"] is not None:
            c["said"] = " ".join(t for s, e, t in cues if s <= c["to_seconds"] and e >= c["at_seconds"] - 4)[:140]


def main():
    p = Parser(__doc__)
    p.add_argument("csv")
    p.add_argument("--transcript")
    p.add_argument("--duration", type=positive)
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    rows, header = load_csv(a.csv)
    if len({x for x, _ in rows}) < 8:
        sys.exit(f"وجدت {len(rows)} نقطة صالحة فقط، والمطلوب 8 على الأقل: {a.csv}\n"
                 "تأكد أن الملف فيه عمود لموضع الفيديو وعمود لنسبة الاحتفاظ.")
    out = analyse(rows, header, a.duration)
    if a.transcript:
        add_said(out["cliffs"], load(a.transcript))
    if a.json:
        print(json.dumps(out, indent=1, ensure_ascii=False))
        return
    leak = out["hook_leak"]
    verdict = "جيد" if leak < 25 else "فيه تسريب" if leak < 40 else "تسريب كبير"
    window = "أول 30 ثانية" if out["hook_window"] == "30s" else "أول 10% من الفيديو"
    print(f"\n  {a.csv}\n  عدد النقاط {out['points']}، من {out['start']:.1f}% إلى {out['end']:.1f}%")
    print(f"  قرأت الموضع على أنه {'نسبة مئوية' if out['axis'] == 'percent' else 'ثوانٍ'}\n")
    print(f"  HOOK LEAK   خسرت {leak:.1f} نقطة في {window}   [{verdict}]\n")
    print("  CLIFFS      اللحظات التي خرج عندها الناس")
    for c in out["cliffs"]:
        where = tc(c["at_seconds"]).split(".")[0] if c["at_seconds"] is not None else f"{c['from']:g}%"
        print(f"    -{c['lost']:.1f}  عند {where}{' (ضمن البداية)' if c['in_hook'] else ''}"
              + (f"   «{c['said']}»" if c.get("said") else ""))
    if not out["cliffs"]:
        print("    لا يوجد هبوط حاد. الخسارة موزعة على الفيديو.")
    if out["hook_window"] == "10%":
        print("\n  أضف --duration ومعها مدة الفيديو بالثواني، لتعرف الثانية"
              + (" وما كنت تقوله عندها." if a.transcript else "."))
    rate = (f"{out['slide_per_minute']:.2f} نقطة في الدقيقة" if out["slide_per_minute"] is not None
            else f"{out['slide_per_unit']:.2f} نقطة لكل 1% من الفيديو")
    print(f"\n  SLIDE       {rate}، بعد البداية ومن دون الهبوطات الحادة\n")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
