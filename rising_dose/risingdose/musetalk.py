"""MuseTalk lip-sync on Replicate: an idle video of the anchor + the voiceover -> lip-synced video.

MuseTalk (github.com/TMElyralab/MuseTalk) redraws only the mouth region of an existing
face video so it matches new audio. It cannot animate a still, so the pipeline feeds it
the reusable base clip from `rd base-clip`, looped to the voiceover's length.

It needs an NVIDIA GPU, which GitHub's runners do not have, so it runs on Replicate.
The model and version live in config.toml [musetalk]. The input field names are read
from the version's own schema, so a community model that names them "video_input" /
"audio_input" or "video" / "audio" works without code changes.
"""

import time
from pathlib import Path

import requests

from .config import PipelineError, log, secret

API = "https://api.replicate.com/v1"


def _headers() -> dict:
    return {"Authorization": f"Bearer {secret('REPLICATE_API_TOKEN')}"}


def _req(method: str, path: str, **kw) -> dict:
    r = requests.request(method, API + path, headers=_headers(), timeout=300, **kw)
    if not r.ok:
        raise PipelineError(f"Replicate {method} {path} -> HTTP {r.status_code}: {r.text[:300]}")
    return r.json()


def _version(mc: dict) -> dict:
    """The model version record (id + openapi_schema). An empty `version` means the latest."""
    model = mc["model"]
    if mc.get("version"):
        return _req("GET", f"/models/{model}/versions/{mc['version']}")
    latest = _req("GET", f"/models/{model}").get("latest_version")
    if not latest:
        raise PipelineError(f"Replicate model {model} has no published version.")
    return latest


def input_fields(schema: dict, mc: dict) -> tuple[str, str]:
    """(video_field, audio_field): from config if set, else the version schema's file inputs."""
    video, audio = mc.get("video_field", ""), mc.get("audio_field", "")
    if video and audio:
        return video, audio
    props = (schema.get("components", {}).get("schemas", {}).get("Input", {}).get("properties", {}))
    files = [k for k, p in props.items() if p.get("format") == "uri"]
    audio = audio or next((k for k in files if "audio" in k.lower()), "")
    video = video or next((k for k in files if k != audio and any(w in k.lower() for w in ("video", "image", "face", "source"))), "")
    if not (video and audio):
        raise PipelineError(f"Could not tell MuseTalk's video/audio inputs apart from {files}. "
                            "Set video_field and audio_field in config.toml [musetalk].")
    return video, audio


def upload(path: Path) -> str:
    """Upload a local file to Replicate's file store; returns a URL usable as a prediction input."""
    with open(path, "rb") as f:
        data = _req("POST", "/files", files={"content": (path.name, f)})
    return data["urls"]["get"]


def submit(video: Path, audio: Path, cfg: dict) -> str:
    mc = cfg["musetalk"]
    ver = _version(mc)
    vfield, afield = input_fields(ver.get("openapi_schema") or {}, mc)
    inputs = {vfield: upload(video), afield: upload(audio), **mc.get("extra_inputs", {})}
    pred = _req("POST", "/predictions", json={"version": ver["id"], "input": inputs})
    log(f"MuseTalk prediction submitted: {mc['model']} -> {pred['id']}")
    return pred["id"]


def wait(pred_id: str, cfg: dict) -> str:
    """Poll until done; returns the output video URL."""
    mc = cfg["musetalk"]
    deadline = time.time() + mc["timeout_minutes"] * 60
    while time.time() < deadline:
        try:
            pred = _req("GET", f"/predictions/{pred_id}")
        except requests.RequestException as e:  # a dropped connection is not a failed prediction
            log(f"Replicate status check failed ({type(e).__name__}); retrying in {mc['poll_seconds']}s")
            time.sleep(mc["poll_seconds"])
            continue
        status = pred.get("status")
        if status == "succeeded":
            out = pred.get("output")
            url = out[-1] if isinstance(out, list) and out else out
            if not isinstance(url, str):
                raise PipelineError(f"MuseTalk prediction {pred_id} returned no video: {out}")
            return url
        if status in ("failed", "canceled"):
            raise PipelineError(f"MuseTalk prediction {pred_id} {status}: {pred.get('error')}. Not retrying automatically.")
        time.sleep(mc["poll_seconds"])
    raise PipelineError(f"MuseTalk prediction {pred_id} still running after {mc['timeout_minutes']} min. Re-run to keep waiting.")
