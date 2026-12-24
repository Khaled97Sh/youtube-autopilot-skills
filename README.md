# Arabic YouTube skills for Claude

**[العربية في الأسفل](#arabic)**

Fifteen Claude Code skills for running an **Arabic** YouTube channel, from the idea to the script, voice, video and title, and
then to where viewers leave. Free and open source. Everything they write is in Arabic: simple فصحى, Levantine, Egyptian or Gulf.

**Nothing is published without you.** The skills write and prepare. You upload by hand, or approve each video before
`/yt-publish-ar` uploads it.

| Command | What it does |
|---|---|
| `/yt-plan-ar` | A week or month that fits your hours, aware of your audience's country, Ramadan and Eid |
| `/yt-viral-ar` | What works in your niche, measured against each channel's own median |
| `/yt-script-ar` | Five hooks from 21 formulas, then the full script with on-screen notes |
| `/yt-sources-ar` | Checks Quran quotes, hadith and historical claims before you record |
| `/yt-voice-ar` | Arabic narration with a Gemini voice |
| `/yt-video-ar` | Turns the script into a video |
| `/yt-edit-ar` | Cut list: silences, fillers and retakes |
| `/yt-package-ar` | Title and thumbnail text together |
| `/yt-seo-ar` | Description, tags and the words Arabs really search for |
| `/yt-chapters-ar` | Chapters, checked against YouTube's rules |
| `/yt-shorts-ar` | Shorts from a long video |
| `/yt-publish-ar` | Prepares the upload for YouTube Studio, or uploads and schedules it after you approve that video |
| `/yt-comment-ar` | Replies in the commenter's own dialect |
| `/yt-retention-ar` | Where people leave, and what you were saying |
| `/yt-audit-ar` | A full channel check that ends in one fix |

## Install

Paste this into Claude Code:

```
https://github.com/Khaled97Sh/youtube-agent-skill-ar

Install these skills, then confirm /yt-script-ar works.
```

Or do it yourself:

```bash
git clone https://github.com/Khaled97Sh/youtube-agent-skill-ar.git
mkdir -p ~/.claude/skills ~/.claude/youtube
cp -r youtube-agent-skill-ar/skills/yt-* ~/.claude/skills/
cp -n youtube-agent-skill-ar/templates/voice-ar.md ~/.claude/youtube/voice-ar.md
```

Copy all the folders together, because some tools use each other, then
start a new session. Fill in `~/.claude/youtube/voice-ar.md` first: it holds your dialect, words and audience, and stays on your
computer.

## What you need

- Python 3 for the tools, with no extra packages.
- For video: `ffmpeg` and Chrome or Chromium. Tested on macOS only. It does not work on Windows and is untested on Linux.
- For automatic upload (optional): your own Google Cloud project. Setup steps are in the skill.
- For generated voice: a Gemini key. Your script text is sent to Google, and the free plan has a small daily limit.

## What we tested, and what failed

The English original scores hooks and titles. We tested Arabic versions of both scores on real data. **They failed, so we
removed them:**

- **Hooks:** on 69 real openings from 7 Arabic channels, it called every one weak and scored deliberately bad openings higher.
- **Titles:** on 380 real titles it did no better than a coin flip (0.48, where 0.50 is chance).

Both tools now give notes to review, not a number. The sample had no فصحى channel, and most transcripts were automatic captions.
Not tested yet: a real YouTube Studio retention export, real phone footage, or a real upload with `/yt-publish-ar`
(tested only against a local fake server).

## Quran and hadith

The Quran text comes unmodified from the [Tanzil Project](https://tanzil.net), and every ayah in a script is compared with it
letter by letter. The skills do not generate AI recitation. A hadith whose source cannot be opened is marked unverified. This is
a source check, not a fatwa.

## Credits and licence

- Based on [youtube-agent-skill](https://github.com/Jakeschincariol/youtube-agent-skill) by Jake Schincariol.
- Arabic text handling adapted from [neel-youtube-skills](https://github.com/YoussefSaKran22/neel-youtube-skills) by Youssef SaKran.
- Code and text: MIT. The two Quran files are **not** covered by MIT; Tanzil's terms apply, see
  [`SOURCES.md`](skills/yt-sources-ar/SOURCES.md).

An independent project, not affiliated with YouTube, Google or Anthropic.

---

<a id="arabic"></a>

<div dir="rtl">

# مهارات يوتيوب بالعربي لـ Claude

خمس عشرة مهارة لـ Claude Code تساعدك على إدارة قناة يوتيوب عربية: من الفكرة إلى السكريبت والصوت والفيديو والعنوان، ثم فهم
أين يخرج المشاهد. مجانية ومفتوحة المصدر.

**لا شيء يُنشر من دونك.** المهارات تكتب وتجهّز. ترفع الفيديو بيدك، أو توافق على كل فيديو قبل أن ترفعه `/yt-publish-ar`.

## المهارات

| الأمر | ماذا يفعل |
|---|---|
| `/yt-plan-ar` | خطة أسبوع أو شهر على قدر وقتك، مع مراعاة بلد جمهورك ورمضان والأعياد |
| `/yt-viral-ar` | ما الذي ينجح في مجالك، مقارنةً بوسيط كل قناة لا بعدد المشاهدات |
| `/yt-script-ar` | خمسة هوكات من 21 صيغة، ثم السكريبت كاملًا مع ما يظهر على الشاشة |
| `/yt-sources-ar` | فحص الآيات والأحاديث والروايات ومصادرها قبل التسجيل |
| `/yt-voice-ar` | تعليق صوتي عربي بصوت Gemini، لمن لا يريد أن يسجل بصوته |
| `/yt-video-ar` | تحويل السكريبت إلى فيديو |
| `/yt-edit-ar` | قائمة قص: السكتات والحشو والجمل المعادة |
| `/yt-package-ar` | العنوان ونص الصورة المصغّرة معًا |
| `/yt-seo-ar` | الوصف والوسوم وكلمات البحث كما يكتبها العرب |
| `/yt-chapters-ar` | فصول الفيديو، مع فحص شروط يوتيوب |
| `/yt-shorts-ar` | مقاطع قصيرة من فيديو طويل |
| `/yt-publish-ar` | تجهيز الفيديو للرفع من YouTube Studio، أو رفعه وجدولته بعد موافقتك عليه |
| `/yt-comment-ar` | ردود على التعليقات بلهجة المعلّق |
| `/yt-retention-ar` | أين يخرج الناس، وماذا كنت تقول عندها |
| `/yt-audit-ar` | فحص القناة كلها، ثم إصلاح واحد تبدأ به |

## التثبيت

الصق هذا في Claude Code:

</div>

```
https://github.com/Khaled97Sh/youtube-agent-skill-ar

ثبّت هذه المهارات، ثم تأكد أن /yt-script-ar يعمل.
```

<div dir="rtl">

أو ثبّتها بنفسك:

</div>

```bash
git clone https://github.com/Khaled97Sh/youtube-agent-skill-ar.git
mkdir -p ~/.claude/skills ~/.claude/youtube
cp -r youtube-agent-skill-ar/skills/yt-* ~/.claude/skills/
cp -n youtube-agent-skill-ar/templates/voice-ar.md ~/.claude/youtube/voice-ar.md
```

<div dir="rtl">

انسخ المجلدات كلها معًا، لأن بعض الأدوات تستعمل أدوات أخرى. ثم افتح محادثة جديدة.

**ابدأ بملف صوتك:** املأ `~/.claude/youtube/voice-ar.md`. فيه لهجتك (شامي أو مصري أو خليجي أو فصحى مبسطة) وكلماتك وجمهورك.
كل مهارات الكتابة تقرؤه، ويبقى على جهازك.

## ماذا تحتاج

- Python 3 لكل الأدوات، بلا أي مكتبة إضافية.
- للفيديو: `ffmpeg` وChrome أو Chromium. جرّبناه على ماك فقط. لا يعمل على ويندوز، ولم نجرّبه على لينكس.
- للرفع الآلي (اختياري): مشروع خاص بك في Google Cloud، وخطواته في المهارة.
- للصوت المولّد: مفتاح Gemini. نص السكريبت يُرسل عندها إلى Google، وللخطة المجانية حد يومي صغير.

## الفيديو: ثلاث طرق

لكل مشهد تختار: يصممه Claude بالكود، أو تولّده أنت في أداة أخرى ببرومبت يكتبه لك Claude، أو تضيف مقطعًا جاهزًا عندك. ترى
مسودة سريعة أولًا، ولا تبدأ النسخة الكاملة إلا بعد موافقتك.

## ماذا اختبرنا، وماذا لم ينجح

في النسخة الإنجليزية الأصلية درجة للهوك ودرجة للعنوان. جرّبنا النسخة العربية منهما على بيانات حقيقية **فلم تنجحا، فحذفناهما**:

- **الهوك:** على 69 بداية حقيقية من 7 قنوات عربية، سمّت الأداة الهوكات كلها «ضعيفة»، وأعطت بدايات سيئة كتبناها عمدًا درجة
  أعلى منها.
- **العنوان:** على 380 عنوانًا حقيقيًا، كانت النتيجة مثل رمي قطعة نقود (0.48، والتخمين 0.50).

الأداتان الآن تعطيان ملاحظات تراجعها بنفسك، بلا رقم. لم يكن في العينة قناة بالفصحى، وأغلب النصوص من الترجمة التلقائية.

لم نجرّب بعد: ملف احتفاظ حقيقيًا من YouTube Studio، ولا تصويرًا حقيقيًا من هاتف، ولا رفعًا حقيقيًا بـ `/yt-publish-ar`
(جرّبناها على خادم محلي وهمي فقط).

## القرآن والحديث

- نص القرآن من [مشروع تنزيل](https://tanzil.net)، بلا أي تعديل. الأداة تقارن كل آية في السكريبت به، حرفًا بحرف.
- لا نولّد تلاوة بصوت آلي.
- الحديث الذي لا يُفتح مصدره يُكتب بجانبه «غير محقق».
- هذا فحص مصادر. ليس فتوى، ولا يغني عن سؤال عالم.

## الشكر والترخيص

- الأصل: [youtube-agent-skill](https://github.com/Jakeschincariol/youtube-agent-skill) لـ Jake Schincariol.
- معالجة النص العربي مبنية على [neel-youtube-skills](https://github.com/YoussefSaKran22/neel-youtube-skills) لـ Youssef SaKran.
- الكود والنصوص برخصة MIT. ملفا القرآن **ليسا** تحت MIT، ولهما شروط تنزيل، وهي في
  [`SOURCES.md`](skills/yt-sources-ar/SOURCES.md).

هذا مشروع مستقل، ولا علاقة له بيوتيوب ولا Google ولا Anthropic.

</div>
