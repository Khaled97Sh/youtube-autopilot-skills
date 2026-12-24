---
name: yt-publish
description: >-
  Prepare a finished video for YouTube Studio, or upload and schedule it through the official API after the user approves that
  exact video. Use for "upload my video", "schedule this", "publish it", "connect my channel".
---

# yt-publish

```bash
python3 ~/.claude/skills/yt-publish-ar/publish.py check video.json         # offline check
python3 ~/.claude/skills/yt-publish-ar/publish.py upload video.json        # shows what would be sent, sends nothing
python3 ~/.claude/skills/yt-publish-ar/publish.py upload video.json --yes  # uploads, only after approval
```

The tool is shared with the Arabic skill and prints Arabic. Explain its output in English.

## Rule one: approval for this exact video

1. Run `upload` without `--yes`. Show the user the channel, file, title, description, kids answer, AI answer, and the time in
   their zone and in UTC.
2. Ask: **upload this video, with this title, at this time?** Wait.
3. Use `--yes` only after a yes that came after that. An earlier "upload everything" is not enough. The only exception is
   `/yt-auto`, which the user sets up separately.
4. If the file, title, time or file fingerprint changes, ask again. One yes covers one video.
5. Add `--public-now` only if they clearly asked for immediate public release.

## video.json

Put it beside the video. The values here are not ready answers.

```json
{
  "file": "final.mp4",
  "title": "A title the owner approved",
  "description": "First line\nSecond line\n#tag",
  "tags": ["word", "two words"],
  "madeForKids": false,
  "syntheticMedia": true,
  "publishAt": "2027-01-15T18:00:00+03:00"
}
```

- `madeForKids`: ask. Never answer it yourself.
- `syntheticMedia`: ask if it shows AI-made or altered content that **looks real**. Unrealistic animation and script help do not
  need it. [YouTube's page](https://support.google.com/youtube/answer/14328491) has the rule.
- `publishAt`: date, time and offset. Leave it out to keep the video private.
- Optional: `paidPromotion` (true or false), `privacy` (`private` is the default, `unlisted`, `public`).

## Route A: by hand in YouTube Studio (start here)

After `check` passes, give the user the file path, title, description, tags, both answers and the time to paste. Then: Create,
Upload videos, paste, wait for the copyright check, save as **Private**, watch it once, and schedule it if there is no claim.

## Route B: the tool

One-time setup, done by the user. Never ask for a password, never read the client or token file, and never click the consent
screen for them.

1. In console.cloud.google.com, with the channel's account, create a project. Under APIs & Services, Library, enable
   **YouTube Data API v3**.
2. In Google Auth Platform set up the consent screen: External, with their email in Test users.
3. In Clients create a **Desktop app** client and download the JSON. Do not paste it in the chat.
4. Move it, with its real name:

   ```bash
   mkdir -p ~/.config/yt-publish-ar && mv ~/Downloads/client_secret_XXXX.json ~/.config/yt-publish-ar/client.json
   ```

5. Run `python3 ~/.claude/skills/yt-publish-ar/publish.py auth`, choose the channel and accept both permissions: upload, and
   view the channel. Google warns that the app is unverified: they check that it is the name they created, then decide.

In Testing the permission ends after **7 days**. To revoke it: myaccount.google.com/connections.

- If an upload is cut, run the same command again and it continues.
- If the tool says to check YouTube Studio, let the user check before any retry.
- It refuses to upload the same file twice. Do not delete `uploaded.json` to get around that. It cannot delete or edit videos.

## After the upload

Remind the user to check copyright in Studio **before** the publish time. A Short over one minute with an active claim is
[blocked worldwide](https://support.google.com/youtube/answer/15424877). Test third-party audio in a private upload before
building a video on it. Say "uploaded as private, scheduled for ...", not "published".
