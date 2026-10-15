"""Fetch the latest RISING Dose edition from the Substack RSS feed."""

import html
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import requests

from .config import PipelineError, log

NS = {"content": "http://purl.org/rss/1.0/modules/content/"}


def html_to_text(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style|figure|svg)[^>]*>.*?</\1>", " ", raw)
    raw = re.sub(r"(?i)<br\s*/?>|</(p|h[1-6]|li|div|blockquote)>", "\n", raw)
    raw = re.sub(r"(?s)<[^>]+>", " ", raw)
    text = html.unescape(raw)
    lines = [" ".join(line.split()) for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def latest(feed_url: str, match: str | None = None) -> dict:
    """Newest feed item, optionally the newest whose title contains `match`."""
    r = requests.get(feed_url, timeout=60, headers={"User-Agent": "RisingDose-VideoPipeline/1.0"})
    if not r.ok:
        raise PipelineError(f"Could not fetch {feed_url} ({r.status_code}).")
    items = ET.fromstring(r.content).findall("./channel/item")
    if match:
        items = [i for i in items if match.lower() in (i.findtext("title") or "").lower()] or items
    if not items:
        raise PipelineError("The feed has no posts.")
    item = items[0]
    body = item.findtext("content:encoded", namespaces=NS) or item.findtext("description") or ""
    post = {
        "title": item.findtext("title") or "",
        "link": item.findtext("link") or "",
        "published": item.findtext("pubDate") or "",
        "text": html_to_text(body),
    }
    log(f"Edition: {post['title']} ({post['published']})")
    return post


def from_file(path: Path) -> dict:
    raw = path.read_text()
    text = html_to_text(raw) if path.suffix.lower() in (".html", ".htm") else raw
    return {"title": path.stem, "link": "", "published": "", "text": text}
