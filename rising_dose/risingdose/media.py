"""ffmpeg helpers and final assembly: intro card, avatar A-roll, b-roll cutaways,
burned-in captions, outro card, exported as 9:16 and 16:9 MP4s."""

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from .config import PipelineError, asset, log

SIZES = {"9x16": (1080, 1920), "16x9": (1920, 1080)}
ENC = ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
       "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart"]


def ffmpeg(*args: str) -> None:
    if not shutil.which("ffmpeg"):
        raise PipelineError("ffmpeg is not installed (https://ffmpeg.org/download.html).")
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode:
        raise PipelineError(f"ffmpeg failed: {proc.stderr.strip()[-1500:]}")


def duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout
    return float(json.loads(out)["format"]["duration"])


def concat_audio(parts: list[Path], out: Path) -> None:
    if len(parts) == 1:
        shutil.copyfile(parts[0], out)
        return
    inputs = [a for p in parts for a in ("-i", str(p))]
    labels = "".join(f"[{i}:a]" for i in range(len(parts)))
    codec = ["-c:a", "libmp3lame", "-b:a", "192k"] if out.suffix == ".mp3" else []
    ffmpeg(*inputs, "-filter_complex", f"{labels}concat=n={len(parts)}:v=0:a=1[a]", "-map", "[a]", *codec, str(out))


def _esc(text: str) -> str:
    """Escape text for ffmpeg drawtext inside a filtergraph."""
    return text.replace("\\", "\\\\").replace("'", "’").replace(":", "\\:").replace("%", "\\%")


def _font_file(family: str) -> str:
    """Bold face of `family` via fontconfig, as a drawtext fontfile path."""
    try:
        path = subprocess.run(["fc-match", "-f", "%{file}", f"{family}:style=Bold"],
                              capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        path = ""
    return path


def _filter_path(p: Path) -> str:
    return str(p).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def _card(out: Path, fmt: str, seconds: float, cfg: dict, outro: bool) -> None:
    """Intro or outro card from the official logo files. The logo itself is never redrawn."""
    W, H = SIZES[fmt]
    b, v = cfg["brand"], cfg["video"]
    gold = f"0x{b['gold']}"
    ff = _font_file(b["font_bold"])
    font = f"fontfile='{_filter_path(Path(ff))}'" if ff else f"font='{b['font_bold']}'"
    cover, square = asset(b["cover_16x9"]), asset(b["logo_square"])
    fade = f"fade=t=in:st=0:d=0.35,fade=t=out:st={seconds - 0.35:.2f}:d=0.35"
    texts = []
    if fmt == "16x9" and cover.exists() and not outro:
        src, base = ["-loop", "1", "-i", str(cover)], f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}"
    elif square.exists():
        logo_w = int(W * (0.62 if fmt == "9x16" else 0.34))
        y = "(H-h)/2-180" if fmt == "9x16" else "(H-h)/2-90"
        src = ["-f", "lavfi", "-i", f"color=c=black:s={W}x{H}:r={v['fps']}", "-loop", "1", "-i", str(square)]
        base = f"[1:v]scale={logo_w}:-1[l];[0:v][l]overlay=(W-w)/2:{y}"
        if fmt == "9x16" and not outro:
            texts.append(("AI NEWS, SIMPLIFIED · TWICE DAILY", 46, gold, "h*0.78"))
    else:
        if not outro:
            log(f"WARNING: {square} not found; using a text-only card. Add your logo files to assets/brand/.")
        src = ["-f", "lavfi", "-i", f"color=c=black:s={W}x{H}:r={v['fps']}"]
        base = "[0:v]null"
        texts.append((b["name"].upper(), 120 if fmt == "9x16" else 110, "white", "h*0.42"))
        texts.append((b["presented_by"].upper(), 44, gold, "h*0.52"))
    if outro:
        texts.append((b["url"], 56 if fmt == "9x16" else 48, "white", "h*0.80" if fmt == "9x16" else "h*0.86"))
    draws = "".join(
        f",drawtext={font}:text='{_esc(t)}':fontsize={s}:fontcolor={c}:x=(w-text_w)/2:y={y}"
        for t, s, c, y in texts
    )
    graph = f"{base}{draws},fps={v['fps']},format=yuv420p,{fade}[v]"
    ffmpeg(*src, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-filter_complex", graph,
           "-map", "[v]", "-map", f"{src.count('-i')}:a",
           "-t", f"{seconds}", *ENC, str(out))


def _main(out: Path, fmt: str, avatar: Path, voice: Path, captions: Path, broll: list[tuple[Path, float]], cfg: dict) -> None:
    """Avatar A-roll + b-roll cutaways + captions, with the Fish voiceover as master audio."""
    W, H = SIZES[fmt]
    v = cfg["video"]
    length = duration(voice)
    inputs = ["-i", str(avatar), "-i", str(voice)]
    fill = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}"
    if fmt == "9x16":
        g = f"[0:v]{fill},setsar=1,fps={v['fps']},tpad=stop_mode=clone:stop_duration=30[base]"
    else:  # vertical avatar on a blurred, darkened copy of itself, so nothing is invented
        g = (f"[0:v]fps={v['fps']},tpad=stop_mode=clone:stop_duration=30,split[a][b];"
             f"[a]{fill},boxblur=40:2,eq=brightness=-0.35[bg];"
             f"[b]scale=-2:{H}[fg];[bg][fg]overlay=(W-w)/2:0,setsar=1[base]")
    last = "base"
    if v.get("caption_band", True):
        # Soft dark lower-third behind the captions. It also hides any fake subtitles the
        # avatar model burns into its output (Kling sometimes invents them).
        by, bh = int(H * 0.70) // 2 * 2, int(H * 0.20) // 2 * 2
        g += (f";[base]split[bb0][bb1];[bb1]crop={W}:{bh}:0:{by},boxblur=30:3,"
              f"drawbox=c=black@0.55:t=fill[band];[bb0][band]overlay=0:{by}[banded]")
        last = "banded"
    for i, (clip, start) in enumerate(broll):
        idx = 2 + i
        inputs += ["-i", str(clip)]
        end = start + v["broll_seconds"]
        g += (f";[{idx}:v]{fill},setsar=1,fps={v['fps']},trim=0:{v['broll_seconds']},setpts=PTS-STARTPTS+{start}/TB,"
              f"format=yuva420p,fade=t=in:st={start}:d=0.25:alpha=1,fade=t=out:st={end - 0.25}:d=0.25:alpha=1[br{i}];"
              f"[{last}][br{i}]overlay=0:0:eof_action=pass:enable='between(t,{start},{end})'[o{i}]")
        last = f"o{i}"
    g += f";[{last}]subtitles='{_filter_path(captions)}',format=yuv420p[v]"
    ffmpeg(*inputs, "-filter_complex", g, "-map", "[v]", "-map", "1:a", "-t", f"{length:.3f}", *ENC, str(out))


def assemble(work: Path, avatar: Path, voice: Path, captions_for, broll: list[tuple[Path, float]], cfg: dict) -> list[Path]:
    outputs = []
    v = cfg["video"]
    for fmt in v["formats"]:
        final = work / f"final_{fmt}.mp4"
        log(f"Assembling {final.name}")
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            _card(t / "intro.mp4", fmt, v["intro_seconds"], cfg, outro=False)
            _main(t / "main.mp4", fmt, avatar, voice, captions_for(fmt), broll, cfg)
            _card(t / "outro.mp4", fmt, v["outro_seconds"], cfg, outro=True)
            lst = t / "list.txt"
            lst.write_text("".join(f"file '{t / n}'\n" for n in ("intro.mp4", "main.mp4", "outro.mp4")))
            ffmpeg("-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(final))
        outputs.append(final)
    return outputs


def normalize_clip(src: Path, out: Path, fps: int = 25, width: int = 720) -> None:
    """A base clip as MuseTalk likes it: no audio, constant 25 fps, 9:16 at `width` px wide."""
    h = width * 16 // 9
    ffmpeg("-i", str(src), "-an", "-vf",
           f"scale={width}:{h}:force_original_aspect_ratio=increase,crop={width}:{h},setsar=1,fps={fps}",
           "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", str(out))


def loop_clip(base: Path, seconds: float, out: Path, fps: int = 25) -> None:
    """Loop the idle base clip to `seconds`, playing it forward then backward so there is no
    jump at the seam. Silent; MuseTalk gets the voiceover separately."""
    pingpong = out.with_name(out.stem + "_pingpong.mp4")
    if not pingpong.exists() or pingpong.stat().st_mtime < base.stat().st_mtime:
        ffmpeg("-i", str(base), "-an", "-filter_complex",
               f"[0:v]fps={fps},split[f][b];[b]reverse,trim=start_frame=1,setpts=PTS-STARTPTS[r];"
               f"[f][r]concat=n=2:v=1:a=0[v]", "-map", "[v]",
               "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", str(pingpong))
    ffmpeg("-stream_loop", "-1", "-i", str(pingpong), "-an", "-t", f"{seconds + 0.2:.3f}",
           "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", "-r", str(fps), str(out))
