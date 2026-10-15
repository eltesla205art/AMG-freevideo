"""Settings (config.toml), secrets (.env / environment) and shared helpers."""

import json
import os
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROMPTS = ROOT / "prompts"


class PipelineError(RuntimeError):
    """A step failed in a way the user needs to act on."""


def load_config(path: Path | None = None) -> dict:
    with open(path or ROOT / "config.toml", "rb") as f:
        return tomllib.load(f)


def load_env() -> None:
    """Read rising_dose/.env into os.environ without overriding real env vars."""
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def secret(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise PipelineError(f"{name} is not set. Add it to rising_dose/.env (see .env.example).")
    return value


def asset(rel: str) -> Path:
    p = Path(rel)
    return p if p.is_absolute() else ROOT / p


def read_json(path: Path, default=None):
    return json.loads(path.read_text()) if path.exists() else default


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def log(msg: str) -> None:
    print(f"[rd] {msg}", flush=True)
