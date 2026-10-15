"""Fish Audio: voice clone, text-to-speech and word-level speech-to-text.

API reference: https://docs.fish.audio/api-reference (POST /model, POST /v1/tts, POST /v1/asr).
"""

import re
import tempfile
from pathlib import Path

import requests

from .config import PipelineError, log, secret
from .media import concat_audio


def _headers(model: str | None = None) -> dict:
    h = {"Authorization": f"Bearer {secret('FISH_API_KEY')}"}
    if model:
        h["model"] = model
    return h


def _check(resp: requests.Response, what: str) -> requests.Response:
    if resp.status_code == 402:
        raise PipelineError(f"Fish Audio {what}: out of API credit (402). Top up at https://fish.audio/app/billing")
    if not resp.ok:
        raise PipelineError(f"Fish Audio {what} failed ({resp.status_code}): {resp.text[:500]}")
    return resp


def split_text(text: str, max_bytes: int) -> list[str]:
    """Split on sentence boundaries so every chunk fits the per-call byte budget."""
    sentences = re.split(r"(?<=[.!?…])\s+", " ".join(text.split()))
    chunks, cur = [], ""
    for s in sentences:
        if len(s.encode()) > max_bytes:  # one very long sentence: split on commas
            parts = re.split(r"(?<=[,;:—])\s+", s)
        else:
            parts = [s]
        for p in parts:
            cand = f"{cur} {p}".strip()
            if len(cand.encode()) <= max_bytes:
                cur = cand
            else:
                if cur:
                    chunks.append(cur)
                if len(p.encode()) > max_bytes:
                    raise PipelineError(f"Sentence longer than {max_bytes} bytes cannot be split: {p[:80]}…")
                cur = p
    if cur:
        chunks.append(cur)
    return chunks


def tts(text: str, out: Path, cfg: dict) -> Path:
    """Speak `text` with the cloned voice and write one audio file."""
    fc = cfg["fish"]
    voice = secret("FISH_VOICE_ID")
    chunks = split_text(text, int(fc["max_bytes_per_call"]))
    log(f"Fish TTS: {len(text.encode())} bytes in {len(chunks)} call(s), model {fc['tts_model']}")
    with tempfile.TemporaryDirectory() as tmp:
        parts = []
        for i, chunk in enumerate(chunks):
            body = {
                "text": chunk,
                "reference_id": voice,
                "format": fc["format"],
                "normalize": True,
                "temperature": fc.get("temperature", 0.7),
                "prosody": {"speed": fc.get("speed", 1.0), "volume": 0},
            }
            r = _check(
                requests.post(f"{fc['api_base']}/v1/tts", json=body, headers=_headers(fc["tts_model"]), timeout=300),
                "TTS",
            )
            p = Path(tmp) / f"part{i:02d}.{fc['format']}"
            p.write_bytes(r.content)
            parts.append(p)
        concat_audio(parts, out)
    return out


def transcribe_words(audio: Path, cfg: dict) -> list[dict]:
    """Word-level timestamps [{text, start, end}] for burned-in captions."""
    fc = cfg["fish"]
    with open(audio, "rb") as f:
        r = _check(
            requests.post(
                f"{fc['api_base']}/v1/asr",
                headers=_headers(fc["asr_model"]),
                files={"audio": (audio.name, f)},
                data={"language": "en", "ignore_timestamps": "false", "tag_audio_events": "false", "diarize": "false"},
                timeout=600,
            ),
            "speech-to-text",
        )
    segments = r.json().get("segments") or []
    if not segments:
        raise PipelineError("Fish speech-to-text returned no word timestamps; captions cannot be timed.")
    return [{"text": s["text"].strip(), "start": float(s["start"]), "end": float(s["end"])} for s in segments if s["text"].strip()]


def clone_voice(samples: list[Path], title: str, cfg: dict) -> str:
    """Create a private TTS voice model from the owner's recordings. Returns the model id."""
    fc = cfg["fish"]
    files = [("voices", (p.name, p.open("rb"))) for p in samples]
    try:
        r = _check(
            requests.post(
                f"{fc['api_base']}/model",
                headers=_headers(),
                data={"type": "tts", "title": title, "train_mode": "fast", "visibility": "private",
                      "enhance_audio_quality": "true", "description": "RISING Dose news anchor voice"},
                files=files,
                timeout=600,
            ),
            "voice clone",
        )
    finally:
        for _, (_, fh) in files:
            fh.close()
    data = r.json()
    model_id = data.get("_id") or data.get("id")
    if not model_id:
        raise PipelineError(f"Fish Audio voice clone returned no id: {data}")
    return model_id
