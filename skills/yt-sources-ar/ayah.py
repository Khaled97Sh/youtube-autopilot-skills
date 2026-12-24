#!/usr/bin/env python3
"""ayah.py: يطابق الآيات المقتبسة في السكريبت مع نص المصحف كلمة كلمة، بلا إنترنت.

    ayah.py check script.txt                  # يفحص كل ما بين « » و﴿ ﴾ وكل أرقام الآيات
    ayah.py check script.txt --surah الكهف    # إن لم يُذكر اسم السورة في السكريبت
    ayah.py find "ربنا آتنا من لدنك رحمة"      # أين وردت هذه العبارة؟
    ayah.py get 18:10                         # أو 18:9-26 أو الكهف:10
    ayah.py get 18:10 --part "رَبَّنَا آتِنَا"      # جزء متصل من الآية، منسوخ كما هو
    ayah.py compare scenes.json               # أو scene.html: هل نص الآية على الشاشة مطابق حرفًا وحركة؟
    أضف --json إلى check أو find أو get لتحصل على النتيجة بصيغة JSON، وفيها الرسم العثماني أيضًا.

النص من مشروع تنزيل، tanzil.net، ولا يُعدَّل. التطبيع في الذاكرة للمقارنة فقط.
"""
import argparse, html.parser, json, os, re, sys, unicodedata
from collections import namedtuple
from difflib import SequenceMatcher
from functools import lru_cache

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "yt-script-ar"))
import ytar

NAMES = """الفاتحة البقرة آل_عمران النساء المائدة الأنعام الأعراف الأنفال التوبة يونس هود يوسف الرعد إبراهيم الحجر النحل
 الإسراء الكهف مريم طه الأنبياء الحج المؤمنون النور الفرقان الشعراء النمل القصص العنكبوت الروم لقمان السجدة الأحزاب سبأ
 فاطر يس الصافات ص الزمر غافر فصلت الشورى الزخرف الدخان الجاثية الأحقاف محمد الفتح الحجرات ق الذاريات الطور النجم القمر
 الرحمن الواقعة الحديد المجادلة الحشر الممتحنة الصف الجمعة المنافقون التغابن الطلاق التحريم الملك القلم الحاقة المعارج
 نوح الجن المزمل المدثر القيامة الإنسان المرسلات النبأ النازعات عبس التكوير الانفطار المطففين الانشقاق البروج الطارق
 الأعلى الغاشية الفجر البلد الشمس الليل الضحى الشرح التين العلق القدر البينة الزلزلة العاديات القارعة التكاثر العصر
 الهمزة الفيل قريش الماعون الكوثر الكافرون النصر المسد الإخلاص الفلق الناس""".replace("\n", " ").split()
NAMES = [n.replace("_", " ") for n in NAMES]
NUMBER = {ytar.norm(n): i for i, n in enumerate(NAMES, 1)}
LABELS = {"exact": "مطابق", "spelling": "فرق إملائي فقط", "wording": "اختلاف في الألفاظ",
          "missing": "غير موجود", "short": "أقصر من أن يُحكم عليه"}

# ---------------------------------------------------------------- letters and words
MARK = "\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06DC\u06DF-\u06E8\u06EA-\u06ED\u08D3-\u08FF"
TOKEN = re.compile(f"[\u0621-\u064A\u0671{MARK}]+")
CARRIED_HAMZA = re.compile("\u0640([\u064B-\u0653]*)\u0654")
HAMZA_BELOW = re.compile("ي([\u064B-\u0653]*)\u0655")
HARAKAT = {chr(c): chr(c) for c in range(0x64B, 0x653)}
HARAKAT.update({"\u0670": "\u0670", "\u06E1": "\u0652", "\u08F0": "\u064B", "\u08F1": "\u064C", "\u08F2": "\u064D",
                "\u0657": "\u064B", "\u065E": "\u064C", "\u0656": "\u064D"})  # the King Fahd Complex font text
SUKUN = "\u0652"
HAMZA_ALEF = set("أإآ")
# Two everyday spellings of one word: مائة/مئة and السماوات/السموات. The alef is skipped when comparing.
OPTIONAL_ALEF = re.compile("(?<=م)ا(?=ءه)|(?<=سم)ا(?=وات)")

Letter = namedtuple("Letter", "raw fold marks")
Word = namedtuple("Word", "raw fold letters ayah start end")
Hit = namedtuple("Hit", "status first last source notes")


def split_words(text, ayah=0):
    """Offsets point into `text` as given, so the original can always be shown untouched."""
    out = []
    for m in TOKEN.finditer(text):
        letters = []
        # a hamza carried by a tatweel is a letter of its own, not a sign on the letter before it
        plain = CARRIED_HAMZA.sub(r"ء\1", m[0]).replace("\u0640", "").replace("أ\u0653", "ءا")
        plain = HAMZA_BELOW.sub(r"ئ\1", plain)
        for ch in unicodedata.normalize("NFC", plain):
            if ch == "\u0654":
                letters.append(("ء", "ء", set()))
            elif unicodedata.combining(ch) or ch in "\u06E5\u06E6":
                if letters and ch in HARAKAT:
                    letters[-1][2].add(HARAKAT[ch])
            else:
                letters.append((ch, "ء" if ch in "ؤئ" else ytar.norm(ch), set()))
        for a, b in zip(letters, letters[1:]):  # تسعاً and تسعًا are the same writing
            if b[0] == "ا" and "\u064B" in b[2]:
                b[2].discard("\u064B")
                a[2].add("\u064B")
        if not letters:
            continue  # a pause sign standing alone
        fold = "".join(x[1] for x in letters)
        skip = {x.start() for x in OPTIONAL_ALEF.finditer(fold)}
        kept = [Letter(*x) for i, x in enumerate(letters) if i not in skip]
        out.append(Word("".join(x[0] for x in letters), "".join(x.fold for x in kept), kept, ayah, m.start(), m.end()))
    return out


# ---------------------------------------------------------------- the text
class Quran:
    def __init__(self, name):
        path = os.path.join(HERE, name)
        self.ayat = {}
        try:
            with open(path, encoding="utf-8-sig") as f:
                for line in f:
                    m = re.match(r"(\d+)\|(\d+)\|(.+)", line)
                    if m:
                        self.ayat[int(m[1]), int(m[2])] = m[3].strip()
        except (OSError, UnicodeDecodeError):
            sys.exit(f"خطأ: تعذّرت قراءة نص القرآن: {path}\nأعد تثبيت المهارة، أو نزّل الملف كما في SOURCES.md.")
        if len(self.ayat) != 6236 or len({s for s, _ in self.ayat}) != 114:
            sys.exit(f"خطأ: ملف نص القرآن ناقص أو متغيّر: {path}\nأعد تنزيله كما في SOURCES.md.")
        # Tanzil writes the basmala in front of the first ayah; it is not part of that ayah.
        basmala = len(self.ayat[1, 1].split())
        for s in range(2, 115):
            if s != 9:
                self.ayat[s, 1] = self.ayat[s, 1].split(" ", basmala)[basmala]
        self.surah = {}
        for (s, a), text in self.ayat.items():
            self.surah.setdefault(s, []).extend(split_words(text, a))
        self.index = {}
        for s, ws in self.surah.items():
            starts, pos = {}, 0
            for i, w in enumerate(ws):
                starts[pos] = i
                pos += len(w.fold)
            starts[pos] = len(ws)
            self.index[s] = ("".join(w.fold for w in ws), starts)

    def original(self, s, i, j):
        """The untouched text of words i..j-1 of a surah."""
        ws, parts = self.surah[s][i:j], []
        for a in sorted({w.ayah for w in ws}):
            mine = [w for w in ws if w.ayah == a]
            parts.append(self.ayat[s, a][mine[0].start:mine[-1].end])
        return " * ".join(parts)


@lru_cache(None)
def texts():
    return Quran("quran-simple.txt"), Quran("quran-uthmani.txt")


# ---------------------------------------------------------------- comparing
def shown(text, ws):
    return " ".join(text[w.start:w.end] for w in ws)


def compare(q, src, text, quran, s, i):
    """q and src hold the same folded letters. Say what still differs."""
    ql = [(x, n) for n, w in enumerate(q) for x in w.letters]
    sl = [(x, n) for n, w in enumerate(src) for x in w.letters]
    hamza, clash, partial = [], [], False
    for (a, qn), (b, sn) in zip(ql, sl):
        pair = (text[q[qn].start:q[qn].end], quran.original(s, i + sn, i + sn + 1))
        if a.raw != b.raw and a.raw in HAMZA_ALEF and b.raw in HAMZA_ALEF:
            hamza.append(pair)
        extra = a.marks - b.marks
        # a sukun on a bare letter, or a vowel on a connecting alef, is a way of writing and not another vowel
        if extra and not (not b.marks and (extra == {SUKUN} or b.raw in "اٱ")):
            clash.append(pair)
        partial = partial or a.marks != b.marks
    if hamza:  # أن and إن are two words, so this is not spelling
        return "wording", [("لفظ مختلف", *p) for p in dict.fromkeys(hamza)]
    notes = [("تشكيل مخالف، وقد يغيّر المعنى", *p) for p in dict.fromkeys(clash)]
    if [w.raw for w in q] != [w.raw for w in src]:
        ops = SequenceMatcher(None, [w.raw for w in q], [w.raw for w in src], autojunk=False).get_opcodes()
        notes += [("رسم مختلف", shown(text, q[a:b]), quran.original(s, i + c, i + d))
                  for op, a, b, c, d in ops if op != "equal"]
    if partial and not clash:
        notes.append(("تشكيل ناقص" if any(x.marks for x, _ in ql) else "بلا تشكيل", "", ""))
    return ("spelling" if notes else "exact"), notes


def find(text):
    """Every place where the words of `text` occur in a row, on whole words, best agreement first."""
    q, hits = split_words(text), {}
    key = "".join(w.fold for w in q)
    if not key:
        return []
    for quran in texts():
        for s, (letters, starts) in quran.index.items():
            pos = letters.find(key)
            while pos >= 0:
                i, j = starts.get(pos), starts.get(pos + len(key))
                if i is not None and j is not None:
                    ws = quran.surah[s][i:j]
                    status, notes = compare(q, ws, text, quran, s, i)
                    h = Hit(status, (s, ws[0].ayah), (s, ws[-1].ayah), quran.original(s, i, j), notes)
                    old = hits.get((h.first, h.last))
                    if old is None or rank(h) < rank(old):
                        hits[h.first, h.last] = h
                pos = letters.find(key, pos + 1)
    return sorted(hits.values(), key=lambda h: (rank(h), h.first))


def rank(h):
    return (list(LABELS).index(h.status), len([n for n in h.notes if n[1]]), len(h.notes))


def nearest(text, ayat=()):
    """The closest passage when the words are not in the Quran as written, or None. Never a match."""
    q = split_words(text)
    n, best = len(q), None
    need = max(2, 0.5 * n) if ayat else max(3, 0.6 * n)
    have = {w.fold for w in q}
    for quran in texts():
        for s in ({a[0] for a in ayat} if ayat else quran.surah):
            ws = quran.surah[s]
            total = [0]
            for w in ws:
                total.append(total[-1] + (w.fold in have and (not ayat or (s, w.ayah) in ayat)))
            top = max(range(len(ws)), key=lambda i: total[min(i + n, len(ws))] - total[i])
            if total[min(top + n, len(ws))] - total[top] < need:
                continue
            lo, hi = max(0, top - 3), min(len(ws), top + n + 3)
            ops = SequenceMatcher(None, [w.fold for w in q], [w.fold for w in ws[lo:hi]], autojunk=False).get_opcodes()
            same = sum(b - a for op, a, b, _, _ in ops if op == "equal")
            if same < need:
                continue
            ops = [list(o) for o in ops]
            # words around the passage are not part of the difference
            ops[0][3] = max(ops[0][3], ops[0][4] - (ops[0][2] - ops[0][1])) if ops[0][0] != "equal" else ops[0][3]
            ops[-1][4] = min(ops[-1][4], ops[-1][3] + (ops[-1][2] - ops[-1][1])) if ops[-1][0] != "equal" else ops[-1][4]
            notes = [("لفظ مختلف", shown(text, q[a:b]), quran.original(s, lo + c, lo + d))
                     for op, a, b, c, d in ops if op != "equal" and (a < b or c < d)]
            i, j = lo + ops[0][3], lo + ops[-1][4]
            hit = Hit("wording", (s, ws[i].ayah), (s, ws[j - 1].ayah), quran.original(s, i, j), notes)
            score = (same, -sum(o[4] - o[3] for o in ops if o[0] != "equal"), -len(notes))
            if best is None or score > best[0]:
                best = (score, hit)
    return best and best[1]


# ---------------------------------------------------------------- references in a script
def loose(name):
    out = re.sub("[اأإآ]", "[اأإآٱ]", name)
    return out.replace("ة", "[ةه]").replace("ى", "[ىي]").replace(" ", r"\s+")


NAME = "(?:" + "|".join(loose(n) for n in sorted(NAMES, key=len, reverse=True)) + r")(?!\w)"
NUMS = r"\d+(?:\s*(?:[-–—،,]|إلى|الى|و)\s*\d+)*(?!\d)"
SURAH = re.compile(rf"سور[ةه]\s+({NAME})")
REF = re.compile(
    rf"(?:سور[ةه]\s+)?(?:(?P<n1>(?<!\w){NAME})\s*[:،,]?\s*)?\(?(?<!\w)(?:و|ف)?(?:ال|لل|بال)?[آا]ي(?:[ةه]|ات|تان|تين)\s*(?:رقم\s*)?[:(]?\s*"
    rf"(?P<a1>{NUMS})\)?(?:\s*من\s+سور[ةه]\s+(?P<n2>{NAME}))?"
    rf"|سور[ةه]\s+(?P<n3>{NAME})\s*[:،,(]?\s*(?P<a3>{NUMS})"
    rf"|[\[(]\s*(?P<n4>{NAME})\s*[:،,]?\s*(?P<a4>{NUMS})\s*[\])]"
    rf"|[\[(]\s*(?P<s5>\d{{1,3}}):(?P<a5>{NUMS})\s*[\])]")


def ayah_numbers(text):
    out, parts = [], re.split(r"\s*([-–—]|إلى|الى|[،,]|و)\s*", text)
    for i in range(0, len(parts), 2):
        n = int(parts[i])
        if i and parts[i - 1] not in ("،", ",", "و"):
            a, b = sorted((out.pop(), n))
            # capped so a typo such as 9-99999999 stays small; 287 is already past the longest surah
            out.extend(range(a, min(b, a + 287) + 1))
        else:
            out.append(n)
    return out


def surah_number(name):
    name = re.sub(r"\s+", " ", name.strip())
    if name.isdigit():
        return int(name) if 1 <= int(name) <= 114 else None
    return NUMBER.get(ytar.norm(name))


def surah_at(text, pos):
    """The surah named last before this point, or the first one named after it."""
    named = [(m.start(), surah_number(m[1])) for m in SURAH.finditer(text)]
    before = [s for p, s in named if p < pos]
    return before[-1] if before else named[0][1] if named else None


def references(text, surah=None):
    refs = []
    for m in REF.finditer(text):
        name = m["n1"] or m["n2"] or m["n3"] or m["n4"] or m["s5"]
        s = surah_number(name) if name else surah
        if m["s5"] and s is None:
            continue  # (0:15) is a time
        s = s or surah_at(text, m.start())
        nums = ayah_numbers(m["a1"] or m["a3"] or m["a4"] or m["a5"])
        refs.append({"start": m.start(), "end": m.end(), "text": m[0].strip(" ()[]"), "surah": s, "bare": bool(m["s5"]),
                     "ayat": [(s, a) for a in nums] if s else [], "used": False})
    return refs


def check(text, surah=None):
    """-> (quotes, ayat cited without a quote, warnings)"""
    warnings = []
    if 0 <= text.find("﴾") < text.find("﴿"):
        text = text.translate(str.maketrans("﴾﴿", "﴿﴾"))
        warnings.append("القوسان ﴿ ﴾ معكوسان في الملف، فقرأتهما بالاتجاه الصحيح.")
    for a, b in ("﴿﴾", "«»"):
        if text.count(a) != text.count(b):
            warnings.append(f"عدد {a} لا يساوي عدد {b}، فقد يكون في الملف اقتباس لم يُفحص.")
    refs = references(text, surah)
    known = texts()[0].ayat
    quotes, last = [], 0
    for m in re.finditer("﴿([^﴿﴾]*)﴾|«([^«»﴿﴾]*)»", text):
        strong, body, at = m[1] is not None, m[1] if m[1] is not None else m[2], m.start() + 1
        gap = r"[^\w«»﴿﴾]{0,8}" if strong else r"[^\w«»﴿﴾\n]{0,8}"
        inside = [r for r in refs if m.start() < r["start"] and r["end"] <= m.end()]
        after = [r for r in refs if r["start"] >= m.end() and re.fullmatch(gap, text[m.end():r["start"]])]
        before = [r for r in refs if last <= r["start"] and r["end"] <= m.start() and not r["used"] and not r["bare"]
                  and m.start() - r["end"] <= 40 and "\n" not in text[r["end"]:m.start()]]
        last = m.end()
        for r in reversed(inside):
            r["used"] = True
            body = body[:r["start"] - at] + " " + body[r["end"] - at:]
        ref = (after or inside or before[-1:] or [None])[0]
        if ref:
            ref["used"] = True
        cited = ref["ayat"] if ref else []
        for part in re.split(r"…|\.{2,}", body):
            n = len(split_words(part))
            if not n or (inside and not strong and n < 2):
                continue  # «سورة الكهف: الآيات 9 - 26» is a caption, not a quote
            context = surah or surah_at(text, m.start())
            hits = sorted(find(part), key=lambda h: (rank(h), h.first[0] != context))
            here = [h for h in hits if all((h.first[0], a) in cited for a in range(h.first[1], h.last[1] + 1))]
            real = [h for h in hits if h.status != "wording"]
            if n < 3 and not strong and not here and not (ref and real):
                status, hits = "short", hits
            elif hits:
                # the cited place wins, unless only another place has the same words
                hits = here if here and (here[0].status != "wording" or not real) else hits
                status = hits[0].status
            else:
                near = nearest(part, [a for a in cited if a in known]) if cited else None
                near = near or nearest(part)
                hits, status = ([near], "wording") if near else ([], "missing")
            right = None
            if ref and cited and hits and status != "short":
                right = any(all((h.first[0], a) in cited for a in range(h.first[1], h.last[1] + 1)) for h in hits)
            quotes.append({"line": text.count("\n", 0, m.start()) + 1, "quote": " ".join(part.split()).strip(" -–—:،"),
                           "status": status, "marked_quran": strong, "reference": ref and ref["text"],
                           "reference_ok": right, "cited": cited, "hits": hits})
    alone = []
    for r in refs:
        if r["bare"] and not r["used"]:
            continue  # (18:10) away from a quote may be a time
        line = text.count("\n", 0, r["start"]) + 1
        if not r["surah"]:
            warnings.append(f"السطر {line}: «{r['text']}» بلا اسم سورة. أضف --surah.")
        if len(r["ayat"]) > 8 and not r["used"] and all(a in known for a in r["ayat"]):
            warnings.append(f"السطر {line}: «{r['text']}» نطاق طويل لم أطبعه. استعمل get لقراءته.")
            continue
        for a in r["ayat"]:
            if a not in known:
                warnings.append(f"السطر {line}: «{r['text']}»: لا توجد آية {place(a)}.")
            elif not r["used"]:
                alone.append(a)
    return quotes, sorted(set(alone)), list(dict.fromkeys(warnings))


# ---------------------------------------------------------------- output
def place(first, last=None):
    s, a = first
    end = f"-{last[1]}" if last and last != first else ""
    return f"{NAMES[s - 1]} {s}:{a}{end}"


def as_dict(h):
    simple, uthmani = texts()
    ayat = [(h.first[0], a) for a in range(h.first[1], h.last[1] + 1)]
    return {"status": h.status, "place": place(h.first, h.last), "surah": h.first[0], "from": h.first[1], "to": h.last[1],
            "quran": h.source, "differences": [{"kind": k, "written": w, "quran": t} for k, w, t in h.notes],
            "ayah": " * ".join(simple.ayat[a] for a in ayat), "uthmani": " * ".join(uthmani.ayat[a] for a in ayat)}


def show(h):
    print(f"      في المصحف: {h.source}   [{place(h.first, h.last)}]")
    for kind, written, right in h.notes:
        if not written and not right:
            print(f"      - {kind}")
        else:
            print(f"      - {kind}: كتبت «{written or 'لا شيء'}» وفي المصحف «{right or 'لا شيء'}»")


def label(status, notes=()):
    if status == "spelling" and [n[0] for n in notes] in (["بلا تشكيل"], ["تشكيل ناقص"]):
        return "الحروف مطابقة"
    if status == "spelling" and any(n[0].startswith("تشكيل مخالف") for n in notes):
        return "تشكيل مخالف"
    return LABELS[status]


def show_quote(q):
    print(f"\n  السطر {q['line']}  {label(q['status'], q['hits'][0].notes if q['hits'] else ())}: «{q['quote']}»" + (f"  ({q['reference']})" if q["reference"] else ""))
    hits = q["hits"]
    if q["status"] == "missing":
        print("      لا يوجد هذا اللفظ في القرآن ولا ما يقاربه." if q["marked_quran"] or q["reference"] else
              "      ليس من القرآن. إن كان كلامًا عاديًا أو حديثًا فلا بأس، وإن قصدت آية فراجعه.")
    elif q["status"] == "short":
        print(f"      وردت حروفه في القرآن في {len(hits)} من المواضع. إن قصدت آية فاكتب رقمها بعده." if hits else
              "      لم يرد في القرآن بهذا اللفظ.")
    else:
        show(hits[0])
        if len(hits) > 1:
            print("      وورد أيضًا في: " + "، ".join(place(h.first, h.last) for h in hits[1:6])
                  + (f" ومواضع أخرى عددها {len(hits) - 6}" if len(hits) > 6 else ""))
    if q["reference_ok"] is False:
        print("      رقم الآية المكتوب لا يوافق هذا الموضع.")


# ---------------------------------------------------------------- ayat on screen
def is_part(text, full):
    """A continuous run of whole words, every letter and mark the same."""
    return bool(text) and f" {text} " in f" {full} "


def first_difference(text, full):
    k = next(k for k in range(len(text), -1, -1) if text[:k] in full)
    if k == len(text):
        return "النص يبدأ أو ينتهي في وسط كلمة"
    return f"أول اختلاف عند الحرف {k + 1}: U+{ord(text[k]):04X} في كلمة «{text[:k].split(' ')[-1]}{text[k:].split(' ')[0]}»"


class Page(html.parser.HTMLParser):
    """Collects the text of each element with data-ayah="18:10", and all other visible text."""
    VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}

    def __init__(self, source):
        super().__init__()
        self.found, self.rest, self.depth, self.hidden = [], "", 0, False
        self.feed(source)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag in self.VOID:
            self.handle_data(" " if tag == "br" else "")
        elif self.depth:
            self.depth += 1
        elif "data-ayah" in dict(attrs):
            self.depth = 1
            self.found.append([dict(attrs)["data-ayah"] or "", ""])
        self.hidden = tag in ("script", "style")

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        self.hidden = False
        if self.depth and tag not in self.VOID:
            self.depth -= 1

    def handle_data(self, data):
        if self.hidden:
            return
        if self.depth:
            self.found[-1][1] += data
        else:
            self.rest += data


def screen_texts(path):
    """[(where, reference or None, text)] from a scenes.json with its code scenes, or from one HTML scene."""
    with open(path, encoding="utf-8-sig") as f:
        source = f.read()
    if not path.lower().endswith(".json"):
        page, name = Page(source), os.path.basename(path)
        return [(name, ref, text) for ref, text in page.found] + [(name, None, page.rest)]
    out, pages = [], []
    for n, s in enumerate(json.loads(source)["scenes"], 1):
        out.append((f"المشهد {n}", s.get("ayah"), s.get("text", "")))
        if s.get("type") == "code" and s["src"] not in pages:
            pages.append(s["src"])
    for src in pages:
        out += screen_texts(os.path.join(os.path.dirname(os.path.abspath(path)), os.path.expanduser(src)))
    return out


def compare_screen(path):
    """[(ok, where, message)]. shortcut: text that a script builds or changes in the page is not seen; look at the still."""
    out = []
    for where, ref, text in screen_texts(path):
        text = re.sub("[ \\t\\r\\n]+", " ", text).strip(" ")  # line breaks are layout, everything else counts
        if ref is None:
            quoted = re.search("[﴿﴾]", text)
            if quoted or len(split_words(text)) > 2 and find(text):
                out.append((False, where, "فيه نص آية بلا رقمها. أضف ayah إلى المشهد أو data-ayah إلى العنصر."))
            continue
        full = " ".join(texts()[0].ayat[a] for a in parse_place(ref))
        text = re.sub("^﴿ ?| ?﴾$", "", text)
        ok = is_part(text, full)
        out.append((ok, where, f"{ref}: " + (("الآية كاملة" if text == full else "جزء متصل من الآية") if ok
                                               else first_difference(text, full) if text else "لا يوجد نص")))
    return out


class Parser(argparse.ArgumentParser):
    def format_help(self):
        return __doc__

    def error(self, message):
        sys.exit("خطأ: الأمر غير صحيح. اكتب check ومسار ملف، أو find ونصًا بين علامتي تنصيص، أو get ورقم الآية مثل 18:10، أو compare ومسار scenes.json.")


def parse_place(text):
    m = re.fullmatch(rf"\s*(.+?)\s*[:\s]\s*({NUMS})\s*", text)
    s = m and surah_number(re.sub(r"^سور[ةه]\s+", "", m[1]))
    if not s:
        sys.exit(f"خطأ: لم أفهم الموضع: {text}. اكتبه هكذا: 18:10 أو 18:9-26 أو الكهف:10")
    ayat = [(s, a) for a in ayah_numbers(m[2])]
    for a in ayat:
        if a not in texts()[0].ayat:
            sys.exit(f"خطأ: لا توجد آية {place(a)}. عدد آيات السورة {sum(x == s for x, _ in texts()[0].ayat)}.")
    return ayat


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    p = Parser(allow_abbrev=False)
    p.add_argument("command", choices=("check", "find", "get", "compare"))
    p.add_argument("value")
    p.add_argument("--surah")
    p.add_argument("--part")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    simple, uthmani = texts()
    if a.command == "get":
        ayat = parse_place(a.value)
        if a.part is not None:
            if len(ayat) != 1 or not is_part(a.part, simple.ayat[ayat[0]]):
                sys.exit("خطأ: هذا ليس جزءًا متصلًا مطابقًا من الآية. انسخه من مخرجات get نفسها، بكل حركاته، ومن آية واحدة.")
            print(json.dumps([{"surah": ayat[0][0], "ayah": ayat[0][1], "name": NAMES[ayat[0][0] - 1], "text": a.part}],
                             ensure_ascii=False, indent=1) if a.json else f"  [{place(ayat[0])}] {a.part}")
            return
        if a.json:
            print(json.dumps([{"surah": s, "ayah": n, "name": NAMES[s - 1], "text": simple.ayat[s, n],
                               "uthmani": uthmani.ayat[s, n]} for s, n in ayat], ensure_ascii=False, indent=1))
            return
        for x in ayat:
            print(f"  [{place(x)}] {simple.ayat[x]}")
    elif a.command == "compare":
        try:
            results = compare_screen(a.value)
        except (OSError, UnicodeDecodeError) as e:
            sys.exit(f"خطأ: تعذّرت قراءة الملف: {getattr(e, 'filename', None) or a.value}")
        except (ValueError, KeyError, TypeError, AttributeError):
            sys.exit(f"خطأ: ملف المشاهد غير صحيح: {a.value}")
        for ok, where, message in results:
            print(f"  {'مطابق' if ok else 'مختلف'}  {where}  {message}")
        if not results:
            sys.exit("خطأ: لم أجد آية للمقارنة. اكتب رقمها في ayah داخل المشهد، أو في data-ayah داخل الصفحة.")
        if not all(r[0] for r in results):
            sys.exit("خطأ: راجع كل سطر «مختلف» أعلاه. انسخ نص الآية من get كما هو.")
    elif a.command == "find":
        if not split_words(a.value):
            sys.exit("خطأ: لا توجد كلمات عربية للبحث عنها.")
        hits = find(a.value)
        if not hits:
            near = nearest(a.value)
            hits = [near] if near else []
        if a.json:
            print(json.dumps([as_dict(h) for h in hits], ensure_ascii=False, indent=1))
            return
        if not hits:
            print("  غير موجود في القرآن بهذا اللفظ، ولا ما يقاربه.")
        for h in hits:
            print(f"\n  {label(h.status, h.notes)}")
            show(h)
    else:
        surah = a.surah and surah_number(re.sub(r"^سور[ةه]\s+", "", a.surah))
        if a.surah and not surah:
            sys.exit(f"خطأ: لا أعرف سورة بهذا الاسم: {a.surah}")
        try:
            with open(a.value, encoding="utf-8-sig") as f:
                text = f.read()
        except FileNotFoundError:
            sys.exit(f"خطأ: الملف غير موجود: {a.value}")
        except (OSError, UnicodeDecodeError):
            sys.exit(f"خطأ: تعذّرت قراءة الملف. تأكد أنه ملف نصي بترميز UTF-8: {a.value}")
        quotes, alone, warnings = check(text, surah)
        if a.json:
            print(json.dumps({"quotes": [{**q, "hits": [as_dict(h) for h in q["hits"]]} for q in quotes],
                              "cited_without_quote": [{"place": place(x), "text": simple.ayat[x]} for x in alone],
                              "warnings": warnings}, ensure_ascii=False, indent=1))
            return
        print(f"\n  {a.value}\n  عدد الاقتباسات: {len(quotes)}")
        for q in quotes:
            show_quote(q)
        if not quotes:
            print("  لا يوجد نص بين « » أو ﴿ ﴾. ضع كل آية بينهما ثم أعد الفحص.")
        if alone:
            print("\n  آيات ذُكر رقمها بلا اقتباس. قارن معناها بكلام السكريبت بنفسك:")
            for x in alone:
                print(f"    [{place(x)}] {simple.ayat[x]}")
        for w in warnings:
            print(f"\n  تنبيه: {w}")
    print("\n  نص القرآن: مشروع تنزيل، https://tanzil.net\n")


if __name__ == "__main__":
    main()
