"""Share the finished video on social media through Postiz (plugins/postiz in this repo).

Reuses the Postiz plugin's API client, so the pipeline and Claude talk to Postiz the same
way. Every post is recorded in social.json in the work dir, and a channel that already has
a post there is skipped, so re-running never posts the same edition twice.
"""

import datetime as dt
import importlib.util
import os

from .config import ROOT, PipelineError, log, read_json, write_json

CLIENT = ROOT.parent / "plugins" / "postiz" / "skills" / "postiz" / "scripts" / "postiz.py"
MODES = ("draft", "schedule", "now")


def _client():
    if not CLIENT.exists():
        raise PipelineError(f"Postiz client not found at {CLIENT}. Check out the whole AMG-freevideo repo.")
    spec = importlib.util.spec_from_file_location("postiz_client", CLIENT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    try:
        return mod, mod.Client(os.environ.get("POSTIZ_API_KEY", "").strip(),
                               os.environ.get("POSTIZ_API_URL", "").strip() or mod.DEFAULT_URL)
    except mod.PostizError as e:
        raise PipelineError(str(e)) from None


def fit(text: str, limit: int) -> str:
    """Trim text to `limit` characters at a word boundary."""
    if not limit or len(text) <= limit:
        return text
    cut = text[: limit - 1].rsplit(" ", 1)[0].rstrip(" ,;:—-")
    return cut + "…"


def compose(caption: str, link: str, template: str, limit: int) -> str:
    """Fill the post template, shortening only the caption so the link always survives."""
    full = template.format(caption=caption, link=link)
    if not limit or len(full) <= limit:
        return full
    room = limit - (len(full) - len(caption))
    if room < 20:
        return fit(full, limit)
    return template.format(caption=fit(caption, room), link=link)


def pick_channels(channels: list[dict], sc: dict) -> list[dict]:
    ids, providers = sc.get("ids") or [], sc.get("providers") or []
    chosen = [c for c in channels if c["id"] in ids or (not ids and c["identifier"] in providers)]
    for c in chosen:
        if c.get("disabled"):
            log(f"Postiz channel {c['name']} ({c['identifier']}) is disabled; reconnect it in Postiz. Skipping.")
    missing = [p for p in providers if not ids and not any(c["identifier"] == p for c in channels)]
    if missing:
        log(f"No connected Postiz channel for: {', '.join(missing)}")
    return [c for c in chosen if not c.get("disabled")]


def _caption(work, script: dict, edition_name: str) -> str:
    caption = (script.get("caption_post") or "").strip()
    if not caption and (work / "post_caption.txt").exists():
        caption = (work / "post_caption.txt").read_text().strip()
    if not caption:
        caption = f"{edition_name}: " + " · ".join(s["headline"] for s in script["stories"])
    return caption


def share(work, edition_name: str, cfg: dict, *, mode: str, at: str | None = None,
          dry: bool = False, force: bool = False) -> dict:
    if mode not in MODES:
        raise PipelineError(f"Postiz mode must be one of {', '.join(MODES)}, not {mode!r}.")
    sc = cfg["social"]
    script = read_json(work / "script.json")
    if not script:
        raise PipelineError(f"{work / 'script.json'} is missing; build the video first.")
    record_path = work / "social.json"
    record = read_json(record_path, {"posts": {}, "media": {}})

    mod, client = _client()
    targets = pick_channels(client.request("GET", "/integrations"), sc)
    if not targets:
        raise PipelineError("No Postiz channels to post to. Set [social] providers or ids in config.toml.")

    if mode == "now":
        when = None
    elif at:
        when = at
    else:
        when = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=sc["schedule_delay_minutes"])).isoformat()
    date = mod.iso(when)

    caption = _caption(work, script, edition_name)
    link = "https://" + cfg["brand"]["url"].removeprefix("https://")
    headline = script["stories"][0]["headline"] if script["stories"] else script.get("title", "")
    title_vars = {"edition": edition_name, "headline": headline, "date": dt.date.today().isoformat()}

    errors = []
    for ch in targets:
        if ch["id"] in record["posts"] and not force:
            log(f"Already shared to {ch['name']} ({ch['identifier']}); skipping (use --force to post again)")
            continue
        provider = ch["identifier"]
        fmt = sc.get("format", {}).get(provider, "9x16")
        video = work / f"final_{fmt}.mp4"
        if not video.exists():
            errors.append(f"{ch['name']}: {video.name} not found")
            continue

        limit = client.request("GET", f"/integration-settings/{ch['id']}").get("output", {}).get("maxLength") or 0
        text = compose(caption, link, sc["text"], limit)
        settings = {"__type": provider, **sc.get("settings", {}).get(provider, {})}
        if provider == "youtube" and "title" not in settings:
            settings["title"] = fit(sc["youtube_title"].format(**title_vars), 100)

        if dry:
            log(f"[dry-run] Postiz {mode} {ch['name']} ({provider}) at {date}: {video.name}, "
                f"{len(text)}/{limit or '∞'} chars: {text[:80]!r}…")
            continue

        try:
            if fmt not in record["media"]:
                log(f"Uploading {video.name} to Postiz")
                record["media"][fmt] = client.media_ref(str(video))
                write_json(record_path, record)
            body = {
                "type": mode, "date": date, "shortLink": False,
                "tags": [{"value": t, "label": t} for t in sc.get("tags", [])],
                "posts": [{"integration": {"id": ch["id"]},
                           "value": [{"content": text, "image": [record["media"][fmt]]}],
                           "settings": settings}],
            }
            result = client.request("POST", "/posts", body=body)
        except mod.PostizError as e:
            errors.append(f"{ch['name']} ({provider}): {e}")
            continue
        post_id = result[0]["postId"] if isinstance(result, list) and result else None
        record["posts"][ch["id"]] = {"name": ch["name"], "provider": provider, "mode": mode, "date": date,
                                     "format": fmt, "post_id": post_id, "text": text}
        write_json(record_path, record)
        log(f"Postiz: {mode} {ch['name']} ({provider}) for {date} -> post {post_id}")

    if errors:
        raise PipelineError("Postiz posting failed for:\n  " + "\n  ".join(errors))
    return record
