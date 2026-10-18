"""Word-by-word burned-in captions (ASS): white words, the spoken word in brand gold."""

import re
from pathlib import Path

from .media import SIZES


def _ts(t: float) -> str:
    t = max(t, 0.0)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def _ass_color(hex_rgb: str) -> str:
    r, g, b = hex_rgb[0:2], hex_rgb[2:4], hex_rgb[4:6]
    return f"&H00{b}{g}{r}".upper()


def _clean(word: str) -> str:
    return word.replace("{", "").replace("}", "").replace("\\", "")


def build_ass(words: list[dict], fmt: str, cfg: dict, out: Path) -> Path:
    W, H = SIZES[fmt]
    b = cfg["brand"]
    per_line = int(cfg["video"]["captions_words_per_line"])
    # Bottom margin centres the line in media.py's caption band (70-90% of the height).
    size, margin_v = (84, int(H * 0.175)) if fmt == "9x16" else (64, int(H * 0.17))
    gold, white = _ass_color(b["gold"]), _ass_color(b["white"])
    lines = [
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 2",
        "ScaledBorderAndShadow: yes", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
        "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
        "MarginR, MarginV, Encoding",
        f"Style: Cap,{b['font_bold']},{size},{white},{white},&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,5,2,2,60,60,{margin_v},1",
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for g in range(0, len(words), per_line):
        group = words[g:g + per_line]
        for i, w in enumerate(group):
            start = w["start"]
            nxt = words[g + i + 1]["start"] if g + i + 1 < len(words) else w["end"] + 0.4
            end = nxt if i < len(group) - 1 else min(nxt, w["end"] + 0.4)
            text = " ".join(
                (f"{{\\c{gold}}}{_clean(x['text']).upper()}{{\\c{white}}}" if j == i else _clean(x["text"]).upper())
                for j, x in enumerate(group)
            )
            # Long words ("CONVERSATIONS") would run off a 9:16 frame: shrink that line to fit.
            chars = len(" ".join(_clean(x["text"]) for x in group))
            fit = int(size * (W - 160) / (chars * size * 0.52)) if chars * size * 0.52 > W - 160 else 0
            text = (f"{{\\fs{fit}}}" if fit else "") + text
            lines.append(f"Dialogue: 0,{_ts(start)},{_ts(max(end, start + 0.05))},Cap,,0,0,0,,{text}")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


_norm = re.compile(r"[^a-z0-9]+")


def find_story_starts(words: list[dict], stories: list[str]) -> list[float]:
    """Time (s) where each story's first words are spoken, for b-roll cut points."""
    toks = [_norm.sub("", w["text"].lower()) for w in words]
    starts, pos = [], 0
    for story in stories:
        head = [t for t in (_norm.sub("", x.lower()) for x in story.split()) if t][:3]
        found = None
        for i in range(pos, len(toks) - len(head) + 1):
            if toks[i:i + len(head)] == head:
                found = i
                break
        if found is None:
            starts.append(None)
            continue
        starts.append(words[found]["start"])
        pos = found + 1
    return starts


def _speech_spans(audio: Path) -> list[tuple[float, float]]:
    """Non-silent stretches of the voiceover, from ffmpeg silencedetect."""
    import subprocess

    from .media import duration

    total = duration(audio)
    log = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(audio), "-af", "silencedetect=n=-35dB:d=0.12", "-f", "null", "-"],
        capture_output=True, text=True,
    ).stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", log)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]
    spans, cur = [], 0.0
    for s, e in zip(starts, ends + [total] * (len(starts) - len(ends))):
        if s - cur > 0.05:
            spans.append((cur, s))
        cur = e
    if total - cur > 0.05:
        spans.append((cur, total))
    return spans or [(0.0, total)]


def estimate_words(text: str, audio: Path) -> list[dict]:
    """Word timings without speech-to-text: words are spread over the voiceover's
    speaking time (pauses skipped) in proportion to their length."""
    words = [w for w in text.split() if _norm.sub("", w.lower())]  # drop bare dashes
    weights = [len(_norm.sub("", w.lower())) + 2 + (3 if w[-1] in ".!?…—" else 1 if w[-1] in ",;:" else 0) for w in words]
    spans = _speech_spans(audio)
    talk = sum(e - s for s, e in spans)
    scale = talk / sum(weights)

    def at(t: float) -> float:  # speaking-time offset -> wall-clock time
        for s, e in spans:
            if t <= e - s:
                return s + t
            t -= e - s
        return spans[-1][1]

    out, pos = [], 0.0
    for w, wt in zip(words, weights):
        start, pos = at(pos), pos + wt * scale
        out.append({"text": w, "start": round(start, 3), "end": round(at(pos), 3)})
    return out


def align_to_script(text: str, heard: list[dict]) -> list[dict]:
    """Caption words spelled exactly as in the script, timed by speech-to-text.

    Speech-to-text can mishear names ("Nvidia's" -> "in videos") and rewrite numbers
    ("fifty" -> "50"). Matching runs of words take the heard timings; words in between
    share the time of the heard words they replace, in proportion to their length."""
    from difflib import SequenceMatcher

    script = [w for w in text.split() if _norm.sub("", w.lower())]
    if not heard:
        return []
    a = [_norm.sub("", w.lower()) for w in script]
    b = [_norm.sub("", w["text"].lower()) for w in heard]
    out: list[dict | None] = [None] * len(script)
    for op, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            for k in range(i2 - i1):
                out[i1 + k] = {"text": script[i1 + k], "start": heard[j1 + k]["start"], "end": heard[j1 + k]["end"]}
        elif i2 > i1:  # script words with no exact match: spread over the heard span
            if j2 > j1:
                t0, t1 = heard[j1]["start"], heard[j2 - 1]["end"]
            else:  # nothing heard here: squeeze between neighbours
                t0 = heard[j1 - 1]["end"] if j1 > 0 else heard[0]["start"]
                t1 = heard[j1]["start"] if j1 < len(heard) else heard[-1]["end"]
            weights = [len(x) + 1 for x in a[i1:i2]]
            step, t = (t1 - t0) / sum(weights), t0
            for k, wt in enumerate(weights):
                out[i1 + k] = {"text": script[i1 + k], "start": round(t, 3), "end": round(t + wt * step, 3)}
                t += wt * step
    return [w for w in out if w]
