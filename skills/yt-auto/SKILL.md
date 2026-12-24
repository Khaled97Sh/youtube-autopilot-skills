---
name: yt-auto
description: >-
  YouTube autopilot: links the user's channel, learns its topic and style, then makes a new video every day from idea to
  scheduled upload, asking before each one or publishing by itself after the first two approvals. Use for "run my channel",
  "post a video every day", "auto publish", "schedule daily videos", "approve the video", "pause autopilot".
---

# yt-auto

```bash
python3 ~/.claude/skills/yt-auto-ar/auto.py status            # state, and what waits for approval
python3 ~/.claude/skills/yt-auto-ar/auto.py approve ID        # only after the user said yes
python3 ~/.claude/skills/yt-auto-ar/auto.py reject ID "reason"
python3 ~/.claude/skills/yt-auto-ar/auto.py mode always       # or first2
python3 ~/.claude/skills/yt-auto-ar/auto.py next long short   # format of the next videos, in order
python3 ~/.claude/skills/yt-auto-ar/auto.py on                # or off
python3 ~/.claude/skills/yt-auto-ar/auto.py run               # one cycle now
```

The tool is shared with the Arabic skill. Run `status` first. If a video is waiting, go to "Approval". If nothing is set up,
start there.

## Set up once

1. **Language:** ask: English or العربية? For Arabic, continue with `/yt-auto-ar`.
2. **Channel:** ask for its link, like `https://www.youtube.com/@name`.
3. Ask the rest in one message:
   - Voice: generated with Gemini, or their own recording every day? Gemini needs a key; see `/yt-voice`.
   - Approval: `first2` (they approve the first two, then it publishes by itself) or `always` (it asks every time).
   - The usual format: `long` (horizontal 16:9) or `short` (reel or Short, vertical 9:16).
   - The publishing hour and the making hour, at least three hours apart.
   - Are the channel's videos made for kids? Do they show AI content that **looks real**? Never answer for them. The answers
     are used for every video. `/yt-publish` explains both.
4. Save:

   ```bash
   python3 ~/.claude/skills/yt-auto-ar/auto.py init --channel URL --lang en --voice gemini --voice-name Charon \
     --approval first2 --format short --publish-at 18:00 --run-at 10:00 --made-for-kids no --synthetic no
   ```

5. **Style:** run `auto.py channel`, and read the titles and `~/.claude/youtube/voice.md` if it exists. Write
   `~/youtube-auto/channel.md`: topic and its limits, audience, tone, style, length of long and short videos, colours and font,
   and what never to publish. Titles do not show the whole style, so say what you could not tell and ask. Get their approval.
6. **Link the channel:** the one-time setup in `/yt-publish`, done by the user. Then, in Google Auth Platform, Audience, they
   choose **Publish app**. In Testing the permission ends every 7 days and publishing stops. After the change they run
   `publish.py auth` again. The permission covers uploading, scheduling and reading the channel name. It cannot delete or edit.
7. Explain "What they must know" below, then ask: **turn on the daily schedule?** After a yes, run `auto.py on`.

## Every day

A new idea on the channel's topic, then script, sources, voice, scenes and title. The program itself then checks that every claim
has a source, that any ayah matches letter by letter, and that each voice clip fits its text, and renders the full video and checks its
pace: a hook within 4 seconds, quick speech without gaps, and no picture standing still for more than 1.5 seconds (3 in a long video). A slow video goes
back to Claude once before it reaches the user. If a check fails, nothing is uploaded and a notification says why.

- No new video starts while one is waiting for approval.
- With no good idea, the day is skipped.
- If the free voice limit ends, the next cycle continues the same video.
- **Own voice:** it writes the script and notifies. The user records each file in `text/` into `voice/` with the same number,
  like `voice/1.m4a`. The next cycle, or `run`, finishes the video.
- Images and music the user has rights to go in `media` inside the video's folder.

## Approval

1. Give the user the `final.mp4` path from `status`, the title, the description, and the kids and AI answers.
2. Ask them to watch **and listen** to all of it. Nobody else has heard the pronunciation.
3. Ask: **approve and schedule this video?** Run `approve` only after a yes to this video. Never approve for them, even if told
   to handle everything. Publishing without asking is what `mode first2` is for.
4. It is uploaded as private and goes public at its time, at least three hours later.

5. After each approval or rejection ask: **next video: long 16:9, or a reel/Short 9:16?** Accept an answer for several videos at once
   and save it with `next`. With no answer the usual format is used. `next` replaces the old list, so look at `status` first.

After two approvals in `first2`, each video is uploaded as private and goes public at least **24 hours** later, with a
notification and link. To stop one, the user cancels its schedule in YouTube Studio.

## What they must know

- Autopilot can publish a mistake nobody saw. The checks cannot hear a mispronounced word or judge a weak claim. Suggest `always`
  for religious, health or money channels.
- The tool cannot see copyright claims. Check Studio before the publish time.
- YouTube may stop paying channels that repeat similar AI-made videos. One good video beats seven alike.
- The Mac must be on and the user logged in. If it was asleep at the hour, the cycle starts when it wakes.
- Every cycle uses their Claude plan's limits, and with a generated voice the script is sent to Google.
- If the Claude sign-in expires, the cycle stops with a notification. Fix: `claude auth login`.
- After updating the skills run `on` again: the schedule uses a copy in `~/youtube-auto/skills`.

Never edit `state.json` by hand. To stop everything: `auto.py off`.
