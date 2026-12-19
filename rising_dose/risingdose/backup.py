"""Backup avatar route for when the Kling API can't make the talking avatar
(for example "1102 Account balance not enough").

The backup provider (Higgsfield Intone by default) is driven by hand or by an AI
assistant with a Higgsfield connection, because it has no API key this pipeline
can use. These two steps wrap that hand-off:

  rd handoff  splits voice.mp3 into parts the provider accepts (Intone: <= 30 s of
              output per clip), copies the presenter still, and writes plan.json
              with the prompts for the avatar clips and the b-roll cutaways.
  rd import   joins the finished avatar clips into avatar.mp4 and takes their
              audio as the voiceover. Intone re-performs the voice it is given
              (same words, slightly different pace), so the clips' own audio is
              the only track the lips match. Caption timing is then redone from
              that audio, and b-roll is moved so a cutaway hides each join.
"""

import datetime as dt
import math
import re
import shutil
import subprocess
from pathlib import Path

from . import media
from .config import PROMPTS, PipelineError, asset, log, read_json, write_json

_SENTENCE_END = re.compile(r"[.!?:;—]$")
_CLAUSE_END = re.compile(r"[,]$")


def _cut_points(words: list[dict], total: float, max_part: float) -> list[float]:
    """Cut times splitting the voiceover into the fewest parts of at most max_part
    seconds each, cut in a pause between words and, where possible, after a full
    sentence close to an even split."""
    n = max(1, math.ceil(total / max_part))
    gaps = []  # (time, quality): quality 0 = sentence end, 1 = clause, 2 = any word gap
    for prev, nxt in zip(words, words[1:]):
        t = round((prev["end"] + nxt["start"]) / 2, 3)
        q = 0 if _SENTENCE_END.search(prev["text"]) else 1 if _CLAUSE_END.search(prev["text"]) else 2
        gaps.append((t, q))
    cuts, last = [], 0.0
    for k in range(1, n):
        ideal = last + (total - last) / (n - k + 1)
        # a cut must leave both this part and everything after it within reach of max_part
        lo, hi = total - (n - k) * max_part, last + max_part
        ok = [(t, q) for t, q in gaps if max(lo, last + 2.0) <= t <= hi]
        if not ok:
            raise PipelineError(f"No pause between words to cut at near {ideal:.1f}s; "
                                f"raise [backup] max_part_seconds or shorten the script.")
        # prefer a sentence end within 4 s of the even split, then a clause end, then the nearest gap
        t, _ = min(ok, key=lambda g: (abs(g[0] - ideal) > 4.0 or g[1] > 0, abs(g[0] - ideal) > 3.0 or g[1] > 1,
                                       abs(g[0] - ideal)))
        cuts.append(t)
        last = t
    return cuts


def handoff(work: Path, script: dict, cfg: dict) -> Path:
    bc = cfg["backup"]
    voice = work / f"voice.{cfg['fish']['format']}"
    words = read_json(work / "words.json")
    if not voice.exists() or words is None:
        raise PipelineError("Run `rd run … --until words` first: the hand-off needs voice.mp3 and words.json.")
    out = work / "handoff"
    out.mkdir(exist_ok=True)
    total = media.duration(voice)
    cuts = _cut_points(words, total, bc["max_part_seconds"])
    bounds = [0.0, *cuts, total]
    parts = []
    for i, (a, b) in enumerate(zip(bounds, bounds[1:]), 1):
        part = out / f"voice_part{i}.mp3"
        media.ffmpeg("-ss", f"{a:.3f}", "-i", str(voice), "-t", f"{b - a:.3f}",
                     "-ac", "1", "-ar", "44100", "-c:a", "libmp3lame", "-b:a", "192k", str(part))
        parts.append({"file": part.name, "start": round(a, 3), "end": round(b, 3), "seconds": round(b - a, 2)})
    still = asset(cfg["video"]["presenter_still"])
    if not still.exists():
        raise PipelineError(f"{still} is missing.")
    media.ffmpeg("-i", str(still), "-q:v", "2", str(out / "presenter.jpg"))  # smaller upload than the PNG
    prompt = re.search(r"## BACKUP PROMPT\n.*?```\n(.*?)\n```",
                       (PROMPTS / "03_talking_avatar.ART.md").read_text(), re.S).group(1)
    plan = {
        "provider": bc["provider"],
        "avatar": {"model": bc["avatar_model"], "aspect_ratio": "9:16", "resolution": bc["resolution"],
                   "image": "presenter.jpg", "image_role": "character_images", "audio_role": "audio_references",
                   "prompt": prompt, "parts": parts},
        "broll": {"model": bc["broll_model"], "aspect_ratio": "9:16", "resolution": bc["resolution"],
                  "duration": bc["broll_seconds"], "audio": False,
                  "prompts": [s.get("broll_prompt") for s in script["stories"]]},
        "then": "rd import --out <work dir> avatar_1.mp4 … [--broll broll_0.mp4 …]",
    }
    write_json(out / "plan.json", plan)
    log(f"Hand-off ready in {out}: {len(parts)} voice part(s) "
        + ", ".join(f"{p['seconds']:.1f}s" for p in parts) + ", presenter.jpg, plan.json")
    return out


def _speech_bounds(clip: Path) -> tuple[float, float]:
    """First and last moment of speech in a clip's audio (ffmpeg silencedetect)."""
    total = media.duration(clip)
    err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(clip), "-vn",
                          "-af", "silencedetect=n=-35dB:d=0.2", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    first = ends[0] if starts and starts[0] <= 0.05 and ends else 0.0
    last = starts[-1] if starts and (len(ends) < len(starts) or ends[-1] >= total - 0.05) else total
    return first, max(last, first + 0.5)


def import_clips(work: Path, clips: list[Path], brolls: list[Path], cfg: dict) -> None:
    bc = cfg["backup"]
    for c in [*clips, *brolls]:
        if not c.exists():
            raise PipelineError(f"{c} not found.")
    voice = work / f"voice.{cfg['fish']['format']}"
    # keep the original Fish voiceover and its timings once, before they are replaced
    for name in (voice.name, "words.json"):
        src, keep = work / name, work / f"{Path(name).stem}_fish{Path(name).suffix}"
        if src.exists() and not keep.exists():
            shutil.move(src, keep)
    for stale in ("words.json", "words_heard.json", "captions_9x16.ass", "captions_16x9.ass"):
        (work / stale).unlink(missing_ok=True)

    # trim each clip's lead-in and tail silence so the joins sound like one take
    pad_in, pad_out = bc["join_pad_seconds"], bc["join_pad_seconds"]
    trims, joins, t = [], [], 0.0
    for i, clip in enumerate(clips):
        first, last = _speech_bounds(clip)
        a = 0.0 if i == 0 else max(0.0, first - pad_in)
        b = media.duration(clip) if i == len(clips) - 1 else min(media.duration(clip), last + pad_out)
        trims.append((a, b))
        t += b - a
        if i < len(clips) - 1:
            joins.append(round(t, 3))
    inputs = [x for c in clips for x in ("-i", str(c))]
    chains = "".join(f"[{i}:v]trim={a:.3f}:{b:.3f},setpts=PTS-STARTPTS,fps=24,format=yuv420p[v{i}];"
                     f"[{i}:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,aresample=44100[a{i}];"
                     for i, (a, b) in enumerate(trims))
    pairs = "".join(f"[v{i}][a{i}]" for i in range(len(clips)))
    avatar = work / "avatar.mp4"
    media.ffmpeg(*inputs, "-filter_complex", f"{chains}{pairs}concat=n={len(clips)}:v=1:a=1[v][a]",
                 "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "16", "-preset", "medium",
                 "-c:a", "aac", "-b:a", "192k", str(avatar))
    media.ffmpeg("-i", str(avatar), "-vn", "-ac", "1", "-ar", "44100", "-c:a", "libmp3lame", "-b:a", "192k", str(voice))
    for i, b in enumerate(brolls):
        shutil.copyfile(b, work / f"broll_{i}.mp4")

    man = read_json(work / "manifest.json", {"steps": {}})
    now = dt.datetime.now().isoformat(timespec="seconds")
    man["steps"].pop("words", None)
    man["steps"]["voice"] = {"at": now, "seconds": round(media.duration(voice), 2),
                             "source": f"{bc['provider']} avatar clips' audio"}
    man["steps"]["avatar"] = {"at": now, "source": f"{bc['provider']} {bc['avatar_model']}",
                              "clips": [c.name for c in clips]}
    man["joins"] = joins
    if brolls:
        man["steps"]["broll"] = {"at": now, "source": f"{bc['provider']} {bc['broll_model']}", "clips": len(brolls)}
    write_json(work / "manifest.json", man)
    log(f"Imported {len(clips)} clip(s) -> avatar.mp4 ({media.duration(avatar):.1f}s)"
        + (f", joins at {', '.join(f'{j:.1f}s' for j in joins)}" if joins else "")
        + (f", {len(brolls)} b-roll clip(s)" if brolls else ""))


def cover_joins(placements: list[tuple[Path, float]], joins: list[float], secs: float, cfg: dict) -> list[tuple[Path, float]]:
    """Move the b-roll cutaway nearest each avatar-clip join so it plays over the join."""
    length = cfg["video"]["broll_seconds"]
    placed = list(placements)
    for j in joins:
        if not placed:
            break
        i = min(range(len(placed)), key=lambda k: abs(placed[k][1] + length / 2 - j))
        start = placed[i][1]
        if not (start + 0.4 <= j <= start + length - 0.4):
            start = round(min(max(0.0, j - length / 2), secs - length - 0.5), 2)
        placed[i] = (placed[i][0], start)
    return placed
