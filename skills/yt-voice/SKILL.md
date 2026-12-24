---
name: yt-voice
description: >-
  Turn a script into a voiceover with a Gemini voice, one file per scene, for people who do not want to record. Use for
  "generate the voice", "voiceover", "text to speech", "narrate my script", "change the voice".
---

# yt-voice

```bash
python3 ~/.claude/skills/yt-voice-ar/voice.py text/1.txt --voice Charon --style calmly --out voice/1.wav
```

The tool is shared with the Arabic skill and prints Arabic. Explain its output in English.

1. It needs a Gemini key from Google AI Studio in `GEMINI_API_KEY` or `~/.config/gemini/api_key`. Never ask for it in the chat or
   print it. Tell the user the **script text is sent to Google** and that the free plan has a small daily limit.
2. Read `~/.claude/youtube/voice.md`. If it names a voice, use it. Otherwise make three samples of one sentence and let them
   choose. Men: Charon, Orus, Algenib. Women: Leda, Kore, Aoede.
3. Start after the script and its facts are approved. One text file per scene, spoken words only, numbers written as words, and
   unusual names spelled the way they sound.
4. `--style` is one word, like `calmly` or `warmly`. A longer one may be read aloud, and sometimes even one word is, so ask the
   user to listen to the first second of each file.
5. You cannot hear. Give them the files and ask about pronunciation and endings. Redo only the scene they reject, and never touch
   an approved file. If the limit ends, say how many scenes are left.

Never generate Quran recitation, and never imitate a real person's voice. Test a recording by someone else in a **private** upload
before building a video on it: a source that allows use can still be claimed.

Approved files go in `voice` in the scenes of `/yt-video`. End with a table: scene, file, length, status. Then ask: **keep it, or
change it?**
