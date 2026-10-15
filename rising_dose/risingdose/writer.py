"""60-second anchor script from an edition, using the ART prompt in prompts/01."""

import json
import re
from pathlib import Path

import requests

from .config import PROMPTS, PipelineError, log, secret

_TAG = re.compile(r"\[[^\]]{1,30}\]")


def system_prompt(cfg: dict, edition_name: str) -> str:
    s = cfg["script"]
    text = (PROMPTS / "01_script_writer.ART.md").read_text().split("\n---\n", 1)[-1].strip()
    for k, v in {"edition_name": edition_name, "min_words": s["min_words"], "max_words": s["max_words"],
                 "max_stories": s["max_stories"], "cta": s["cta"]}.items():
        text = text.replace("{{" + k + "}}", str(v))
    return text


def write_script(edition_text: str, edition_name: str, cfg: dict) -> dict:
    s = cfg["script"]
    log(f"Writing script with {s['model']}")
    r = requests.post(
        "https://api.anthropic.com/v1/messages",
        headers={"x-api-key": secret("ANTHROPIC_API_KEY"), "anthropic-version": "2023-06-01",
                 "content-type": "application/json"},
        json={
            "model": s["model"],
            "max_tokens": 2000,
            "system": system_prompt(cfg, edition_name),
            "messages": [{"role": "user", "content": f"Today's edition ({edition_name}):\n\n{edition_text[:60000]}"}],
        },
        timeout=300,
    )
    if not r.ok:
        raise PipelineError(f"Claude API failed ({r.status_code}): {r.text[:500]}")
    raw = "".join(b.get("text", "") for b in r.json()["content"] if b.get("type") == "text").strip()
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw)
    try:
        script = json.loads(raw)
    except json.JSONDecodeError as e:
        raise PipelineError(f"Script was not valid JSON: {e}\n{raw[:800]}") from None
    validate(script, cfg)
    return script


def from_text_file(path: Path, cfg: dict) -> dict:
    """Hand-written script: paragraphs = hook, stories…, CTA (the last paragraph)."""
    paras = [" ".join(p.split()) for p in re.split(r"\n\s*\n", path.read_text()) if p.strip()]
    paras = [p.lstrip("> ").strip() for p in paras]
    if len(paras) < 2:
        raise PipelineError("A script file needs at least a hook paragraph and a closing paragraph.")
    return {
        "title": path.stem,
        "hook": paras[0],
        "stories": [{"headline": p.split(".")[0][:40], "text": p, "broll_prompt": ""} for p in paras[1:-1]],
        "cta": paras[-1],
        "caption_post": "",
    }


def spoken_text(script: dict) -> str:
    return "\n\n".join([script["hook"], *(s["text"] for s in script["stories"]), script["cta"]])


def strip_tags(text: str) -> str:
    return " ".join(_TAG.sub(" ", text).split())


def validate(script: dict, cfg: dict) -> None:
    s = cfg["script"]
    for key in ("hook", "stories", "cta"):
        if not script.get(key):
            raise PipelineError(f"Script is missing '{key}'.")
    if len(script["stories"]) > s["max_stories"]:
        raise PipelineError(f"Script has {len(script['stories'])} stories (max {s['max_stories']}).")
    words = len(strip_tags(spoken_text(script)).split())
    lo, hi = s["min_words"], s["max_words"]
    if not (lo - 15 <= words <= hi + 15):
        raise PipelineError(f"Script is {words} words; expected {lo}–{hi}. Edit script.json or re-run `rd script --force`.")
    if words < lo or words > hi:
        log(f"Note: script is {words} words (target {lo}–{hi}).")
