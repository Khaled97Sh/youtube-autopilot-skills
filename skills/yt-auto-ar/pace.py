#!/usr/bin/env python3
"""pace.py - هل الفيديو سريع بما يكفي؟ Is the video fast enough? Checks the hook, the speech and frozen pictures.

    python3 pace.py draft.mp4 --folder videos/ID --lang ar|en [--format short|long] [--own-voice]

Expects text/N.txt and voice/N.* in the folder. Scene 1 is the hook. Exit code 1 when something is too slow.
"""
import argparse, glob, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "yt-video-ar"))
import video

HOOK_SECONDS = 4.0
FROZEN_SECONDS = {"short": 1.5, "long": 3.0}
SILENT_SECONDS = 0.8
WORDS = {"ar": 2.0, "en": 2.4}  # a second, over the whole video
AUDIO = (".wav", ".m4a", ".mp3", ".aac", ".flac")


def clip(folder, n):
    return next((p for p in (os.path.join(folder, "voice", n + e) for e in AUDIO) if os.path.exists(p)), None)


def frozen(path, limit):
    """[(start, seconds)] where the picture stands still. A freeze that lasts to the end has no duration line."""
    r = video.run([video.need("ffmpeg"), "-hide_banner", "-nostats", "-i", path, "-an", "-vf",
                   f"freezedetect=n=0.001:d={limit}", "-f", "null", "-"])
    log, total = r.stderr.decode("utf-8", "replace"), video.probe(path)["duration"]
    starts = [float(x) for x in re.findall(r"freeze_start: ([\d.]+)", log)]
    lengths = [float(x) for x in re.findall(r"freeze_duration: ([\d.]+)", log)]
    return [(s, lengths[i] if i < len(lengths) else total - s) for i, s in enumerate(starts)]


def problems(path, folder, lang, form="short", own_voice=False):
    """shortcut: finds slow and still videos, not boring ones; compare with yt-retention once there are real viewers."""
    out, total, words = [], video.probe(path)["duration"], 0
    for file in glob.glob(os.path.join(folder, "text", "*.txt")):
        with open(file, encoding="utf-8-sig") as f:
            words += len(f.read().split())
    hook = clip(folder, "1")
    if not hook:
        out.append("Scene 1 must be the spoken hook: text/1.txt and voice/1.*")
    elif video.probe(hook)["duration"] > HOOK_SECONDS:
        out.append(f"The hook takes {video.probe(hook)['duration']:.1f} s, the limit is {HOOK_SECONDS:g} s. Shorten text/1.txt.")
    if not own_voice and words / max(total, 0.1) < WORDS[lang]:
        out.append(f"{words / max(total, 0.1):.1f} spoken words a second, the minimum is {WORDS[lang]}. "
                   "Use --style quickly and cut pauses.")
    out += [f"The picture stands still for {n:.1f} s from {s:.1f} s, the limit is {FROZEN_SECONDS[form]:g} s. Add a new beat there."
            for s, n in frozen(path, FROZEN_SECONDS[form])]
    out += [f"Silence for {b - a:.1f} s from {a:.1f} s, the limit is {SILENT_SECONDS:g} s."
            for a, b in video.silences(path) if b - a > SILENT_SECONDS]
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("video")
    p.add_argument("--folder", required=True)
    p.add_argument("--lang", choices=tuple(WORDS), required=True)
    p.add_argument("--format", choices=tuple(FROZEN_SECONDS), default="short")
    p.add_argument("--own-voice", action="store_true")
    a = p.parse_args()
    try:
        found = problems(a.video, a.folder, a.lang, a.format, a.own_voice)
    except video.VideoError as e:
        sys.exit(f"خطأ / Error: {e}")
    print("\n".join(f"- {x}" for x in found) or "OK")
    sys.exit(bool(found))


if __name__ == "__main__":
    main()
