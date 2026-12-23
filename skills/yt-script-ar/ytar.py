#!/usr/bin/env python3
"""ytar.py - shared Arabic text helpers for every tool in this pack.

Text normalisation is adapted from neel-youtube-skills by Youssef SaKran (MIT).
Write word lists in natural spelling and wrap them in wordset(): it normalises them.
"""
import re

TASHKEEL = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
WORD = re.compile(r"[^\W_]+(?:['\u2019][^\W_]+)*")
FOLD = str.maketrans("أإآٱىةؤئ٠١٢٣٤٥٦٧٨٩٪٫", "اااايهوي0123456789%.")
PREFIXES = ("وبال", "بال", "وال", "فال", "كال", "لل", "ال", "و", "ف", "ب", "ل", "ك", "س", "ه")


def norm(s):
    """Strip tashkeel and tatweel, unify alef/ya/ta-marbuta/hamza, convert Arabic digits."""
    return TASHKEEL.sub("", s).translate(FOLD).lower()


def words(s):
    return WORD.findall(norm(s))


def has_ar(s):
    return re.search(r"[\u0621-\u064A]", s) is not None


def wordset(text):
    return frozenset(words(text))


def variants(w):
    """The word plus itself without attached prefixes: وبالفيديو -> فيديو."""
    out, todo = {w}, [w]
    while todo:
        x = todo.pop()
        for p in PREFIXES:
            if x.startswith(p) and len(x) - len(p) >= 3 and x[len(p):] not in out:
                out.add(x[len(p):])
                todo.append(x[len(p):])
    return out


def is_in(w, wanted):
    return not wanted.isdisjoint(variants(w))


def count_in(text, wanted):
    return sum(is_in(w, wanted) for w in words(text))


FILLER = wordset("""يعني طبعا بصراحة خلاص تمام طيب اوكي اوكيه امم اممم اه آه اها ايوه ايوا نعم حسنا
 هيك هيكي كده كدا هلق هلأ دلوقتي الحين يلا ماشي زين مرحبا اهلا سهلا اشتركوا اشترك القناة
 um uh so like okay basically actually just hey guys welcome subscribe""")
VAGUE = wordset("""رهيب رهيبة خرافي خرافية صادم صادمة مذهل مذهلة خطير خطيرة جبار جبارة اسطوري اسطورية
 خيالي خيالية عجيب عجيبة غريب مستحيل ضخم ضخمة افضل احسن اقوى جامد جامدة مبهر خارق فظيع
 amazing incredible insane crazy huge massive ultimate best secret powerful epic perfect""")
STOP = wordset("""في من على الى إلى عن مع هذا هذه ذلك تلك هو هي هم انا أنا انت أنت نحن احنا نحنا كان كانت يكون
 الذي التي الذين اللي يلي او أو ثم لكن بس لما لو اذا إذا كل بعد قبل بين حتى عشان علشان مشان لأن لان هنا هناك
 هون هناك ما لا لم لن قد هل يا أن ان إن كيف لماذا ليش ليه ازاي شو ايش ايه وين فين متى امتى مين ده دي دا هاد هادا هاي
 فيه فيها به بها له لها عند عندي كمان برضه ايضا جدا كتير شوي شوية
 the a an of for to in on and or is are was with this that it you your i my we how what why""")
YOU = wordset("""انت أنت انتي أنتم انتو انتوا حضرتك لك لكم الك إلك إلكم ليك ليكم عندك عندكم معك معاك فيك فيكم
 بتاعك تبعك حقك you your yours yourself""")
# shortcut: a -ك ending is read as "your"; common nouns that merely end in ك are listed, extend when one misfires
NOT_YOU = wordset("""هناك ذلك كذلك تلك اولئك فيسبوك تيك توك بنك ملك مالك سمك اشتراك محرك شريك مشترك مسك شبك ديك
 يملك يترك ترك تحرك كيك بلوك ستيك بلاستيك ميكانيك كلاسيك شباك شوك فلك هلاك ادراك مبارك تبارك فيديوك شك سلوك ملوك بنوك
 هيك كليك تحكم يتحكم متحكم تراكم اترك نترك بترك عليكم معكم""")
STAKE = wordset("""تخسر خسرت يخسر خسارة خسائر تضيع ضاع ضاعت ضيعت ضيع يضيع فشل فشلت يفشل تفشل خطر مخاطر خطأ اخطاء غلط
 غلطة اغلاط توقف وقف تموت مات تندم ندم ندمت تكلفك كلفني كلفتني افلس افلست احذر انتبه
 lose lost waste wasting quit fail failed cost risk stop never mistake wrong""")
CURIOSITY = wordset("""لماذا كيف ماذا متى ليش ليه شو ايش ازاي ايه مين وين فين لكن بس الا إلا سبب السبب سر السر الحقيقة
 حقيقة احد محدش محد ماحدا حدا وش باستثناء قبل why how what who until but nobody except reason""")
UNITS = r"ثانيه|ثواني|ثوان|دقيقه|دقايق|دقاييق|ساعه|ساعات|يوم|يوما|ايام|اسبوع|اسابيع|شهر|شهرا|شهور|اشهر|سنه|سنوات|سنين|عام|اعوام|مره|مرات|الف|الاف|مليون|ملايين|مليار|دولار|ريال|جنيه|ليره|درهم|دينار"
CONCRETE = re.compile(r"\d[\d,.]*\s?%?|(?<!\w)[بلو]?(?:نصف|نص|ربع|ثلث|تلت|عشر|عشره|عشرين|عشرون|ثلاثين|ثلاثون|تلاتين|اربعين|خمسين|ستين|تسعين|مئه|ميه|ثلاث|ثلاثه|تلات|تلاته|اربع|اربعه|خمس|خمسه|ست|سته|سبع|سبعه|ثمان|ثمانيه|ثماني|تمن|تمان|تمانيه|تسع|تسعه)\s(?:"
                      + UNITS + r")(?!\w)|(?<!\w)(?:يومين|شهرين|سنتين|ساعتين|اسبوعين|دقيقتين|الفين|مليونين|مرتين)(?!\w)")
CLOSED = re.compile(r"(?<!\w)(?:لان|لانه|لانها|لانك|(?:عشان|علشان|مشان)(?! (?:كده|كدا|كذا|هيك)(?!\w))|بسبب|وهذا يعني|because|which means)(?!\w)")


def is_you(w):
    if w in NOT_YOU:  # before YOU: كليك would otherwise be read as ك + ليك
        return False
    if is_in(w, YOU):
        return True
    return len(w) >= 4 and w.endswith(("ك", "كم")) and has_ar(w) and not is_in(w, NOT_YOU)


def count_you(text):
    return sum(map(is_you, words(text)))
