"""Kling AI developer API: anchor stills, talking avatar and b-roll.

Auth: a Kling API key sent as a Bearer token, or a short-lived HS256 JWT
signed with an Access Key / Secret Key pair.
Endpoint paths and model names live in config.toml [kling] so they can be
updated when Kling changes them, without touching code. Request and response
fields match the Kling API reference (kling.ai/document-api), checked 2026-10-15.
"""

import base64
import io
import os
import time
from pathlib import Path

import jwt
import requests

from .config import PipelineError, log, secret


def _token() -> str:
    """Bearer token: a Kling API key ("api-…") is sent as is; an Access Key / Secret Key
    pair is signed into a short-lived HS256 JWT."""
    api_key = os.environ.get("KLING_API_KEY", "").strip()
    access = os.environ.get("KLING_ACCESS_KEY", "").strip()
    if not api_key and access.startswith("api"):
        api_key = access
    if api_key:
        return api_key
    now = int(time.time())
    return jwt.encode(
        {"iss": secret("KLING_ACCESS_KEY"), "exp": now + 1800, "nbf": now - 5},
        secret("KLING_SECRET_KEY"),
        algorithm="HS256",
        headers={"alg": "HS256", "typ": "JWT"},
    )


def _req(method: str, url: str, **kw) -> dict:
    r = requests.request(method, url, headers={"Authorization": f"Bearer {_token()}"}, timeout=120, **kw)
    try:
        body = r.json()
    except ValueError:
        raise PipelineError(f"Kling {method} {url} -> HTTP {r.status_code}: {r.text[:300]}") from None
    if not r.ok or body.get("code", 0) != 0:
        raise PipelineError(f"Kling {method} {url} failed (HTTP {r.status_code}, code {body.get('code')}): {body.get('message')}")
    return body["data"]


def b64(path: Path) -> str:
    """Kling accepts raw base64 (no data: prefix) or a public URL for image/audio inputs."""
    return base64.b64encode(path.read_bytes()).decode()


def image_b64(path: Path, max_bytes: int = 10 * 1024 * 1024) -> str:
    """Base64 of an image, re-encoded as JPEG when it is over Kling's 10 MB image limit."""
    if path.stat().st_size <= max_bytes:
        return b64(path)
    from PIL import Image  # only needed for oversized stills
    buf = io.BytesIO()
    Image.open(path).convert("RGB").save(buf, "JPEG", quality=92)
    return base64.b64encode(buf.getvalue()).decode()


def submit(endpoint: str, payload: dict, cfg: dict) -> str:
    data = _req("POST", cfg["kling"]["api_base"] + endpoint, json=payload)
    log(f"Kling task submitted: {endpoint} -> {data['task_id']}")
    return data["task_id"]


def wait(endpoint: str, task_id: str, cfg: dict) -> dict:
    kc = cfg["kling"]
    deadline = time.time() + kc["timeout_minutes"] * 60
    while time.time() < deadline:
        try:
            data = _req("GET", f"{kc['api_base']}{endpoint}/{task_id}")
        except requests.RequestException as e:  # a dropped connection while polling is not a failed task
            log(f"Kling status check failed ({type(e).__name__}); retrying in {kc['poll_seconds']}s")
            time.sleep(kc["poll_seconds"])
            continue
        status = data.get("task_status")
        if status == "succeed":
            return data.get("task_result", {})
        if status == "failed":
            raise PipelineError(f"Kling task {task_id} failed: {data.get('task_status_msg')}. Not retrying automatically.")
        time.sleep(kc["poll_seconds"])
    raise PipelineError(f"Kling task {task_id} still running after {kc['timeout_minutes']} min. Re-run to keep waiting.")


def download(url: str, out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, stream=True, timeout=600) as r:
        r.raise_for_status()
        with open(out, "wb") as f:
            for block in r.iter_content(1 << 20):
                f.write(block)
    return out


# ---- the three jobs the pipeline uses -------------------------------------------------

def still_payload(prompt: str, negative: str, face: Path, aspect: str, cfg: dict) -> dict:
    kc = cfg["kling"]
    # With a reference image Kling rejects negative_prompt, so the exclusions go in the prompt.
    payload = {
        "model_name": kc["image_model"],
        "prompt": f"{prompt} Avoid: {negative}."[:2500],
        "image": image_b64(face),
        "image_reference": kc["image_reference"],
        "resolution": kc.get("image_resolution", "2k"),
        "aspect_ratio": aspect,
        "n": 1,
    }
    if kc["image_model"] == "kling-v2-1":
        payload["image_fidelity"] = kc["image_fidelity"]
        if kc["image_reference"] == "subject":
            payload["human_fidelity"] = kc["human_fidelity"]
    if kc.get("element_id"):
        payload["element_list"] = [{"element_id": int(kc["element_id"])}]
    return payload


def avatar_payload(still: Path, audio: Path, prompt: str, cfg: dict) -> dict:
    if audio.stat().st_size > 5 * 1024 * 1024:
        raise PipelineError(f"{audio.name} is over Kling's 5 MB audio limit; use a lower MP3 bitrate.")
    return {
        "image": image_b64(still),
        "sound_file": b64(audio),
        "prompt": prompt[:2500],
        "mode": cfg["kling"]["avatar_mode"],
    }


def broll_payload(prompt: str, aspect: str, cfg: dict) -> dict:
    kc = cfg["kling"]
    return {
        "model_name": kc["t2v_model"],
        "prompt": prompt[:2500],
        "negative_prompt": "text, letters, logo, watermark, people, faces, blurry, low quality",
        "duration": "5",
        "aspect_ratio": aspect,
        "mode": kc["t2v_mode"],
        "sound": "off",
    }


def i2v_payload(image: Path, prompt: str, negative: str, cfg: dict) -> dict:
    """Image-to-video, used once by `rd base-clip` for the idle anchor clip MuseTalk re-lips."""
    kc = cfg["kling"]
    return {
        "model_name": kc["i2v_model"],
        "image": image_b64(image),
        "prompt": prompt[:2500],
        "negative_prompt": negative[:2500],
        "duration": str(kc["i2v_seconds"]),
        "mode": kc["i2v_mode"],
    }


def result_url(result: dict, kind: str) -> str:
    items = result.get(kind) or []
    if not items or not items[0].get("url"):
        raise PipelineError(f"Kling result has no {kind}: {result}")
    return items[0]["url"]
