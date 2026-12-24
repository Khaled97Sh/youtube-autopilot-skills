# youtube-autopilot-skills: design and build rules

Approved by Khaled 2026-12-24. Arabic edition of Jake Schincariol's youtube-agent-skill (MIT),
with text handling from neel-youtube-skills by Youssef SaKran (MIT).

## Goal
15 Claude Code skills for running an Arabic YouTube channel. Order: build, test on real Arabic data,
Khaled reviews the Arabic by ear, he says yes, publish on GitHub, then he starts his own channel with it.

## Approaches considered
1. Fork Neel: fastest, but inherits 18 skills, 8 agents and Egyptian text everywhere.
2. Jake's structure + Neel's normalisation (chosen): small, and only rewrites what Arabic needs.
3. From zero: most work, no gain.

## Rules for every skill
- Folder `skills/yt-<name>-ar/`, frontmatter `name: yt-<name>-ar`. The description is mostly Arabic with the
  phrases an Arabic user would really type, plus a few English trigger words.
- Body in simple فصحى (مبسطة), written as an Arab creator would write it, never translated word by word.
  Short sentences. No filler. Keep command names, paths and flags in English.
- Scripts and replies come out in the dialect set in `~/.claude/youtube/voice-ar.md` (شامي، مصري، خليجي،
  or فصحى مبسطة when the file is missing or silent). Never mix dialects in one output.
- If the voice file is missing: offer to make it from three of the user's videos or a few questions, and
  carry on in simple فصحى if they decline. Never block on it.
- Never invent a number, result or source.
- No skill publishes or uploads, except yt-publish-ar, which uploads one video only after the user approves that exact
  video, title and time (private by default). yt-auto-ar is the one exception: the owner sets it up, and after two approvals it may upload by itself, as private, with at least 24 hours before release. Every other skill ends with a copyable block and the question: ننشره أم نعدّله؟ (or نعتمده أم نعدّله؟ when the output is not something to publish)
- Tools: Python 3 standard library only, no network (except voice.py, which calls Gemini, and publish.py, which calls Google sign-in and the YouTube API), user-facing output in Arabic, `--json` where the
  original has it, a clear Arabic error for missing files or bad flags. Read files as utf-8-sig.
- Shared code is `skills/yt-script-ar/ytar.py`. Tools elsewhere import it through
  `os.path.join(HERE, "..", "yt-script-ar")`. Do not copy word lists; reuse it.
- Every tool gets one `tests/test_<tool>.py` (unittest, run with `python3 -m unittest discover tests`).
- Commands in SKILL.md must run from any folder: `python3 ~/.claude/skills/yt-<name>-ar/<tool>.py`.
- No private data: no user names, local home paths, tokens, or third-party transcripts in the repo.

## Skills
script, package, edit, comment, plan, viral, retention, shorts, seo, chapters, audit, video, voice, sources.

`yt-video-ar` turns an approved script into a video by one of three routes, chosen by the user:
A) Claude builds it with code, B) the user generates clips in an outside tool from prompts Claude writes,
C) the user supplies finished footage. Routes can be mixed per scene.

## Scores: tested and removed (2026-12-24)
Private test set: 69 real hooks (first 15 seconds, 7 Arabic channels, 65 from automatic captions, no فصحى channel),
20 deliberately bad openings written before scoring, 380 real titles. AUC 0.50 = pure luck.
- Hook score, high-view against low-view videos of the same channel: 0.64.
- Hook score, real hooks against bad openings: 0.18 on the full 15 seconds (bad ones scored HIGHER, because real
  speech is longer than the length band), 0.69 when both are cut to 18 words. All 69 real hooks were rated weak.
- Title score, titles above against below their channel's median views: 0.48.
So both numbers were removed. The tools give notes, not scores. Do not bring a number back without a new test.

## Quran text
No letter or mark of an ayah is ever changed. Ayat are copied from the unmodified Tanzil files through `ayah.py get`,
never typed, and compared again after they are placed in a script or a scene.

## Autopilot and English (2026-12-24)
- Claude makes the draft with a tool allowlist and can only write in that video's folder. auto.py, plain code, runs the checks,
  holds the approval (tied to the file, title and description) and uploads. Claude can never approve or upload.
- The schedule runs a copy of the skills in ~/youtube-auto, because macOS blocks scheduled jobs from Documents.
- English: Jake's 11 skills unchanged, plus auto, publish, sources, video, voice, which use the tools in the -ar folders.
