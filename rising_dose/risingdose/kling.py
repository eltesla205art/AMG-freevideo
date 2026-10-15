"""Kling AI developer API: anchor stills, talking avatar and b-roll.

Auth is a short-lived HS256 JWT signed with your Access Key / Secret Key.
Endpoint paths and model names live in config.toml [kling] so they can be
updated when Kling changes them, without touching code.
"""

import base64
import time
from pathlib import Path

import jwt
import requests

from .config import PipelineError, log, secret


def _token() -> str:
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


def submit(endpoint: str, payload: dict, cfg: dict) -> str:
    data = _req("POST", cfg["kling"]["api_base"] + endpoint, json=payload)
    log(f"Kling task submitted: {endpoint} -> {data['task_id']}")
    return data["task_id"]


def wait(endpoint: str, task_id: str, cfg: dict) -> dict:
    kc = cfg["kling"]
    deadline = time.time() + kc["timeout_minutes"] * 60
    while time.time() < deadline:
        data = _req("GET", f"{kc['api_base']}{endpoint}/{task_id}")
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
    return {
        "model_name": kc["image_model"],
        "prompt": prompt,
        "negative_prompt": negative,
        "image": b64(face),
        "image_reference": kc["image_reference"],
        "image_fidelity": kc["image_fidelity"],
        "human_fidelity": kc["human_fidelity"],
        "aspect_ratio": aspect,
        "n": 1,
    }


def avatar_payload(still: Path, audio: Path, prompt: str, cfg: dict) -> dict:
    return {
        "image": b64(still),
        "sound_file": b64(audio),
        "prompt": prompt,
        "mode": cfg["kling"]["avatar_mode"],
    }


def broll_payload(prompt: str, aspect: str, cfg: dict) -> dict:
    kc = cfg["kling"]
    return {
        "model_name": kc["t2v_model"],
        "prompt": prompt,
        "negative_prompt": "text, letters, logo, watermark, people, faces, blurry, low quality",
        "duration": "5",
        "aspect_ratio": aspect,
        "mode": kc["t2v_mode"],
    }


def result_url(result: dict, kind: str) -> str:
    items = result.get(kind) or []
    if not items or not items[0].get("url"):
        raise PipelineError(f"Kling result has no {kind}: {result}")
    return items[0]["url"]
