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
    size, margin_v = (84, int(H * 0.24)) if fmt == "9x16" else (64, 80)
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
