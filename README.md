# YouTube skills for Claude, in Arabic and English

**[العربية في الأسفل](#arabic)**

Sixteen Claude Code skills for running a YouTube channel, from the idea to the script, voice, video, title and upload, and then
to where viewers leave. Each one comes in **Arabic** (`/yt-script-ar`) and **English** (`/yt-script`). Free and open source.
The Arabic ones write in simple فصحى, Levantine, Egyptian or Gulf.

## Autopilot: a video every day

`/yt-auto` (or `/yt-auto-ar`) asks for your channel, learns its topic and style, and then makes a new video every day: idea,
script, sources, voice, scenes, title, upload and schedule.

- **You choose the control:** it asks before every video, or publishes by itself after you approve the first two.
- **Format:** long 16:9 or a 9:16 Short. It asks you for the next videos.
- **Hook and pace:** a hook within 4 seconds, quick speech, and no frozen picture. A slow video is sent back once, then stopped.
- **Voice:** generated, or your own recordings.
- **Checks before any upload:** a source for every claim, ayat letter by letter, voice clips that were cut. If one fails, nothing
  is uploaded and you get a notification.
- **Limited access:** it can upload and schedule. It cannot delete or edit your videos.
- **Time to stop it:** a video you did not review is uploaded as private and goes public at least 24 hours later.

It runs on your Mac, which must be on. The checks cannot hear a mispronounced word or judge a religious opinion, so keep the
"always ask" mode for channels where a mistake matters. YouTube may stop paying channels that repeat similar AI-made videos.

**Without autopilot, nothing is published unless you approve that video.**

## Skills

Add `-ar` for Arabic.

| Command | What it does |
|---|---|
| `/yt-auto` | Autopilot: a video every day, from idea to schedule |
| `/yt-plan` | A week or month that fits your hours, and in Arabic, around Ramadan and Eid |
| `/yt-viral` | What works in your niche, measured against each channel's own median |
| `/yt-script` | Five hooks from 21 formulas, then the full script |
| `/yt-sources` | Checks facts, Quran quotes and hadith before you record |
| `/yt-voice` | Narration with a Gemini voice |
| `/yt-video` | Turns the script into a video |
| `/yt-edit` | Cut list: silences, fillers and retakes |
| `/yt-package` | Title and thumbnail text together |
| `/yt-seo` | Description, tags and the words people really search for |
| `/yt-chapters` | Chapters, checked against YouTube's rules |
| `/yt-shorts` | Shorts from a long video |
| `/yt-publish` | Prepares the upload for YouTube Studio, or uploads and schedules it after you approve that video |
| `/yt-comment` | Replies to comments, in Arabic in the commenter's own dialect |
| `/yt-retention` | Where people leave, and what you were saying |
| `/yt-audit` | A full channel check that ends in one fix |

## Install

Paste this into Claude Code:

```
https://github.com/Khaled97Sh/youtube-agent-skill-ar

Install these skills, then confirm /yt-auto and /yt-script-ar work.
```

Or do it yourself:

```bash
git clone https://github.com/Khaled97Sh/youtube-agent-skill-ar.git
mkdir -p ~/.claude/skills ~/.claude/youtube
cp -r youtube-agent-skill-ar/skills/yt-* ~/.claude/skills/
cp -n youtube-agent-skill-ar/templates/voice*.md ~/.claude/youtube/
```

Copy all the folders together, because some tools use each other, then
start a new session. Fill in `~/.claude/youtube/voice.md` (English) or `voice-ar.md` (Arabic) first: it holds your
words and audience, and stays on your computer.

## What you need

- Python 3 for the tools, with no extra packages.
- For video: `ffmpeg` and Chrome or Chromium. Tested on macOS only. It does not work on Windows and is untested on Linux.
- For autopilot: a Mac, `yt-dlp`, and Claude Code signed in. Each video uses your Claude plan's limits.
- For automatic upload (optional): your own Google Cloud project. Setup steps are in the skill.
- For generated voice: a Gemini key. Your script text is sent to Google, and the free plan has a small daily limit.

## What we tested, and what failed

The English original scores hooks and titles. We tested Arabic versions of both scores on real data. **They failed, so we
removed them:**

- **Hooks:** on 69 real openings from 7 Arabic channels, it called every one weak and scored deliberately bad openings higher.
- **Titles:** on 380 real titles it did no better than a coin flip (0.48, where 0.50 is chance).

Both tools now give notes to review, not a number. The sample had no فصحى channel, and most transcripts were automatic captions.
The English skills keep the original scores, which we did not test on English videos.
The tools for video, voice, sources, upload and autopilot are shared by both languages, and most of their messages are in Arabic;
Claude explains them in English.

Autopilot was tested on macOS with one real cycle, from idea to a finished 25-second Arabic video waiting for approval. Uploading
was turned off in that test.

Not tested yet: a real YouTube Studio retention export, real phone footage, or a real upload with `/yt-publish-ar`
(tested only against a local fake server).

## Quran and hadith

The Quran text comes unmodified from the [Tanzil Project](https://tanzil.net), and every ayah in a script is compared with it
letter by letter. The skills do not generate AI recitation. A hadith whose source cannot be opened is marked unverified. This is
a source check, not a fatwa.

## Credits and licence

- Eleven of the English skills are [youtube-agent-skill](https://github.com/Jakeschincariol/youtube-agent-skill) by Jake
  Schincariol, unchanged, and the Arabic ones are based on it.
- Arabic text handling adapted from [neel-youtube-skills](https://github.com/YoussefSaKran22/neel-youtube-skills) by Youssef SaKran.
- Code and text: MIT. The two Quran files are **not** covered by MIT; Tanzil's terms apply, see
  [`SOURCES.md`](skills/yt-sources-ar/SOURCES.md).

An independent project, not affiliated with YouTube, Google or Anthropic.

---

<a id="arabic"></a>

<div dir="rtl">

# مهارات يوتيوب لـ Claude، بالعربية والإنجليزية

ست عشرة مهارة لـ Claude Code تساعدك على إدارة قناتك على يوتيوب: من الفكرة إلى السكريبت والصوت والفيديو والعنوان والرفع، ثم فهم
أين يخرج المشاهد. كل مهارة **بالعربية** (`/yt-script-ar`) و**بالإنجليزية** (`/yt-script`). مجانية ومفتوحة المصدر.

## الوضع التلقائي: فيديو كل يوم

`/yt-auto-ar` تطلب رابط قناتك، وتتعلم موضوعها وأسلوبها، ثم تجهّز كل يوم فيديو جديدًا: الفكرة والسكريبت والمصادر والصوت والمشاهد
والعنوان والرفع والجدولة.

- **أنت تختار:** تسألك قبل كل فيديو، أو تنشر وحدها بعد أن توافق على أول فيديوهين.
- **الشكل:** فيديو طويل 16:9 أو ريلز/شورتس 9:16، ويسألك عن الفيديوهات القادمة.
- **الهوك والسرعة:** هوك في أول 4 ثوانٍ، وكلام سريع، ولا صورة جامدة. الفيديو البطيء يُعاد مرة، ثم يُوقف.
- **الصوت:** مولّد، أو تسجيلك بصوتك.
- **فحص قبل الرفع:** مصدر لكل معلومة، والآيات حرفًا بحرف، والمقاطع الصوتية المقطوعة. إن فشل فحص فلا يُرفع شيء ويصلك تنبيه.
- **إذن محدود:** ترفع وتجدول فقط. لا تحذف فيديوهاتك ولا تعدّلها.
- **وقت لإيقافه:** الفيديو الذي لم تراجعه يُرفع خاصًا، ويصير عامًا بعد 24 ساعة على الأقل.

تعمل على جهاز ماك، ويجب أن يكون مفتوحًا. الفحص لا يسمع كلمة نُطقت خطأ ولا يحكم على رأي ديني، فاختر أن تسألك كل مرة إن كان الخطأ في
قناتك مؤثرًا. وقد يوقف يوتيوب أرباح القنوات التي تكرر فيديوهات متشابهة بالذكاء الاصطناعي.

**ومن دون الوضع التلقائي لا يُنشر شيء إلا بعد موافقتك على الفيديو نفسه.**

## المهارات

| الأمر | ماذا يفعل |
|---|---|
| `/yt-auto-ar` | الوضع التلقائي: فيديو كل يوم، من الفكرة إلى الجدولة |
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
cp -n youtube-agent-skill-ar/templates/voice*.md ~/.claude/youtube/
```

<div dir="rtl">

انسخ المجلدات كلها معًا، لأن بعض الأدوات تستعمل أدوات أخرى. ثم افتح محادثة جديدة.

**ابدأ بملف صوتك:** املأ `~/.claude/youtube/voice-ar.md`. فيه لهجتك (شامي أو مصري أو خليجي أو فصحى مبسطة) وكلماتك وجمهورك.
كل مهارات الكتابة تقرؤه، ويبقى على جهازك.

## ماذا تحتاج

- Python 3 لكل الأدوات، بلا أي مكتبة إضافية.
- للفيديو: `ffmpeg` وChrome أو Chromium. جرّبناه على ماك فقط. لا يعمل على ويندوز، ولم نجرّبه على لينكس.
- للوضع التلقائي: جهاز ماك، و`yt-dlp`، وتسجيل دخول إلى Claude Code. كل فيديو يستهلك من حد اشتراكك.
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

جرّبنا الوضع التلقائي على ماك في دورة حقيقية واحدة، من الفكرة إلى فيديو عربي من 25 ثانية ينتظر الموافقة، وكان الرفع موقوفًا في
التجربة.

لم نجرّب بعد: ملف احتفاظ حقيقيًا من YouTube Studio، ولا تصويرًا حقيقيًا من هاتف، ولا رفعًا حقيقيًا بـ `/yt-publish-ar`
(جرّبناها على خادم محلي وهمي فقط).

## القرآن والحديث

- نص القرآن من [مشروع تنزيل](https://tanzil.net)، بلا أي تعديل. الأداة تقارن كل آية في السكريبت به، حرفًا بحرف.
- لا نولّد تلاوة بصوت آلي.
- الحديث الذي لا يُفتح مصدره يُكتب بجانبه «غير محقق».
- هذا فحص مصادر. ليس فتوى، ولا يغني عن سؤال عالم.

## الشكر والترخيص

- إحدى عشرة مهارة من النسخة الإنجليزية، بلا تغيير، وأصل المهارات العربية: [youtube-agent-skill](https://github.com/Jakeschincariol/youtube-agent-skill) لـ Jake Schincariol.
- معالجة النص العربي مبنية على [neel-youtube-skills](https://github.com/YoussefSaKran22/neel-youtube-skills) لـ Youssef SaKran.
- الكود والنصوص برخصة MIT. ملفا القرآن **ليسا** تحت MIT، ولهما شروط تنزيل، وهي في
  [`SOURCES.md`](skills/yt-sources-ar/SOURCES.md).

هذا مشروع مستقل، ولا علاقة له بيوتيوب ولا Google ولا Anthropic.

</div>
