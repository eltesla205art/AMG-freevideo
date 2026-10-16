#!/usr/bin/env python3
"""Command-line client for the Postiz public API (https://postiz.com).

Standard library only. Configure with environment variables:

  POSTIZ_API_KEY   API key from Postiz > Settings > Developers > Public API
                   (an OAuth app token starting with ``pos_`` also works)
  POSTIZ_API_URL   backend URL; defaults to https://api.postiz.com (Postiz
                   Cloud). Self-hosted: your NEXT_PUBLIC_BACKEND_URL, e.g.
                   https://postiz.example.com/api

Every command prints JSON on stdout; errors go to stderr with exit code 1.
Run ``postiz.py <command> -h`` for the options of a command.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid

DEFAULT_URL = "https://api.postiz.com"


class PostizError(Exception):
    pass


class Client:
    def __init__(self, api_key: str, base_url: str):
        if not api_key:
            raise PostizError(
                "POSTIZ_API_KEY is not set. Create one in Postiz > Settings > "
                "Developers > Public API and export it."
            )
        self.api_key = api_key
        self.base = base_url.rstrip("/") + "/public/v1"

    def request(self, method, path, *, query=None, body=None, data=None, headers=None):
        url = self.base + path
        if query:
            query = {k: v for k, v in query.items() if v is not None}
            if query:
                url += "?" + urllib.parse.urlencode(query)
        hdrs = {"Authorization": self.api_key, "Accept": "application/json"}
        if body is not None:
            data = json.dumps(body).encode()
            hdrs["Content-Type"] = "application/json"
        hdrs.update(headers or {})
        req = urllib.request.Request(url, data=data, method=method, headers=hdrs)
        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as err:
            detail = err.read().decode(errors="replace")
            raise PostizError(f"{method} {path} -> HTTP {err.code}: {detail}") from None
        except urllib.error.URLError as err:
            raise PostizError(f"{method} {path} -> {err.reason}") from None
        if not raw:
            return {"ok": True}
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {"raw": raw.decode(errors="replace")}

    def upload_file(self, path: str):
        boundary = uuid.uuid4().hex
        name = os.path.basename(path)
        ctype = mimetypes.guess_type(name)[0] or "application/octet-stream"
        with open(path, "rb") as fh:
            content = fh.read()
        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="{name}"\r\n'
            f"Content-Type: {ctype}\r\n\r\n"
        ).encode() + content + f"\r\n--{boundary}--\r\n".encode()
        return self.request(
            "POST",
            "/upload",
            data=body,
            headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        )

    def upload_url(self, url: str):
        return self.request("POST", "/upload-from-url", body={"url": url})

    def media_ref(self, source: str):
        """Upload a local file or remote URL and return a {id, path} media item."""
        if os.path.exists(source):
            res = self.upload_file(source)
        elif source.startswith(("http://", "https://")):
            res = self.upload_url(source)
        else:
            raise PostizError(f"media not found: {source}")
        if "id" not in res or "path" not in res:
            raise PostizError(f"unexpected upload response: {json.dumps(res)}")
        return {"id": res["id"], "path": res["path"]}


def iso(value: str | None) -> str:
    """Normalise a date/time to the ISO-8601 UTC form Postiz expects."""
    if not value:
        moment = dt.datetime.now(dt.timezone.utc)
    else:
        moment = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        if moment.tzinfo is None:
            moment = moment.astimezone()  # naive input = local time
    return moment.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def load_json(value: str | None, what: str):
    if value is None:
        return None
    if value.startswith("@"):
        with open(value[1:], encoding="utf-8") as fh:
            value = fh.read()
    try:
        return json.loads(value)
    except json.JSONDecodeError as err:
        raise PostizError(f"{what} is not valid JSON: {err}") from None


def read_text(args) -> str:
    if args.text_file:
        with open(args.text_file, encoding="utf-8") as fh:
            return fh.read()
    if args.text == "-":
        return sys.stdin.read()
    return args.text or ""


# ----------------------------------------------------------------- commands


def cmd_me(c, a):
    return c.request("GET", "/me")


def cmd_check(c, a):
    return c.request("GET", "/is-connected")


def cmd_channels(c, a):
    return c.request("GET", "/integrations", query={"group": a.group})


def cmd_groups(c, a):
    return c.request("GET", "/groups")


def cmd_settings(c, a):
    return c.request("GET", f"/integration-settings/{a.channel}")


def cmd_slot(c, a):
    return c.request("GET", f"/find-slot/{a.channel}")


def cmd_upload(c, a):
    return [c.upload_file(p) if os.path.exists(p) else c.upload_url(p) for p in a.sources]


def cmd_media(c, a):
    return c.request("GET", "/media", query={"page": a.page, "search": a.search})


def cmd_list(c, a):
    start = iso(a.start) if a.start else iso(None)
    if a.end:
        end = iso(a.end)
    else:
        moment = dt.datetime.fromisoformat(start.replace("Z", "+00:00"))
        end = iso((moment + dt.timedelta(days=a.days)).isoformat())
    return c.request(
        "GET", "/posts", query={"startDate": start, "endDate": end, "customer": a.customer}
    )


def build_post(c, a):
    channels = {ch["id"]: ch for ch in c.request("GET", "/integrations")}
    missing = [cid for cid in a.channel if cid not in channels]
    if missing:
        raise PostizError(
            f"unknown channel id(s): {', '.join(missing)}. Run `postiz.py channels`."
        )

    media = [c.media_ref(m) for m in a.media]
    values = [{"content": read_text(a), "image": media}]
    for comment in a.comment:
        values.append({"content": comment, "image": []})

    common = load_json(a.settings, "--settings") or {}
    per_channel = {}
    for item in a.settings_for:
        cid, _, raw = item.partition("=")
        per_channel[cid] = load_json(raw, f"--settings-for {cid}") or {}

    if a.draft:
        kind = "draft"
    elif a.now:
        kind = "now"
    else:
        kind = "schedule"

    posts = []
    for cid in a.channel:
        settings = {"__type": channels[cid]["identifier"], **common, **per_channel.get(cid, {})}
        entry = {"integration": {"id": cid}, "value": values, "settings": settings}
        posts.append(entry)

    return {
        "type": kind,
        "date": iso(a.at),
        "shortLink": a.shortlink,
        "tags": [{"value": t, "label": t} for t in a.tag],
        "posts": posts,
    }


def cmd_post(c, a):
    if a.at is None and not (a.now or a.draft):
        raise PostizError("pass --at <datetime>, --now or --draft")
    body = build_post(c, a)
    if a.dry_run:
        return body
    return c.request("POST", "/posts", body=body)


def cmd_delete(c, a):
    return c.request("DELETE", f"/posts/{a.post}")


def cmd_delete_group(c, a):
    return c.request("DELETE", f"/posts/group/{a.group}")


def cmd_status(c, a):
    return c.request("PUT", f"/posts/{a.post}/status", body={"status": a.status})


def cmd_post_settings(c, a):
    return c.request(
        "PUT", f"/posts/{a.post}/settings", body={"settings": load_json(a.settings, "settings")}
    )


def cmd_missing(c, a):
    return c.request("GET", f"/posts/{a.post}/missing")


def cmd_release_id(c, a):
    return c.request("PUT", f"/posts/{a.post}/release-id", body={"releaseId": a.release_id})


def cmd_analytics(c, a):
    return c.request("GET", f"/analytics/{a.channel}", query={"date": a.days})


def cmd_post_analytics(c, a):
    return c.request("GET", f"/analytics/post/{a.post}", query={"date": a.days})


def cmd_notifications(c, a):
    return c.request("GET", "/notifications", query={"page": a.page})


def cmd_trigger(c, a):
    body = {"methodName": a.method, "data": load_json(a.data, "--data") or {}}
    return c.request("POST", f"/integration-trigger/{a.channel}", body=body)


def cmd_connect(c, a):
    return c.request("GET", f"/social/{a.provider}", query={"refresh": a.refresh})


def cmd_disconnect(c, a):
    return c.request("DELETE", f"/integrations/{a.channel}")


def cmd_raw(c, a):
    return c.request(a.method.upper(), a.path, body=load_json(a.json, "--json"))


# ------------------------------------------------------------------- parser


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="postiz.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)

    def add(name, func, help_):
        sp = sub.add_parser(name, help=help_)
        sp.set_defaults(func=func)
        return sp

    add("me", cmd_me, "show the organization the key belongs to")
    add("check", cmd_check, "verify the API key works")
    add("channels", cmd_channels, "list connected channels (integrations)").add_argument(
        "--group", help="only channels of this customer/group id")
    add("groups", cmd_groups, "list customer groups")
    add("settings", cmd_settings,
        "a channel's rules, max length, required settings schema and tools").add_argument("channel")
    add("slot", cmd_slot, "next free time slot for a channel").add_argument("channel")
    add("upload", cmd_upload, "upload local files or URLs to the media library").add_argument(
        "sources", nargs="+")

    sp = add("media", cmd_media, "browse the media library")
    sp.add_argument("--page", type=int, default=0)
    sp.add_argument("--search")

    sp = add("list", cmd_list, "list posts in a date window (default: next 7 days)")
    sp.add_argument("--start", help="ISO date/time, default now")
    sp.add_argument("--end", help="ISO date/time")
    sp.add_argument("--days", type=int, default=7, help="window length when --end is omitted")
    sp.add_argument("--customer", help="customer/group id")

    sp = add("post", cmd_post, "create a post on one or more channels")
    sp.add_argument("--channel", "-c", action="append", required=True,
                    help="channel id (repeat for several channels)")
    txt = sp.add_mutually_exclusive_group(required=True)
    txt.add_argument("--text", "-t", help="post body (HTML or plain text); '-' reads stdin")
    txt.add_argument("--text-file", help="read the post body from a file")
    sp.add_argument("--media", "-m", action="append", default=[],
                    help="local file or URL to attach (repeatable, uploaded automatically)")
    sp.add_argument("--comment", action="append", default=[],
                    help="follow-up thread item / first comment (repeatable, in order)")
    when = sp.add_mutually_exclusive_group()
    when.add_argument("--at", help="schedule time, ISO-8601 (naive = local time)")
    when.add_argument("--now", action="store_true", help="publish immediately")
    when.add_argument("--draft", action="store_true", help="save as draft")
    sp.add_argument("--settings", help="JSON (or @file) of provider settings for every channel")
    sp.add_argument("--settings-for", action="append", default=[], metavar="ID=JSON",
                    help="provider settings for one channel, merged over --settings")
    sp.add_argument("--tag", action="append", default=[], help="tag name (repeatable)")
    sp.add_argument("--shortlink", action="store_true", help="shorten links in the post")
    sp.add_argument("--dry-run", action="store_true", help="print the request body only")

    add("delete", cmd_delete, "delete a post (and its group)").add_argument("post")
    add("delete-group", cmd_delete_group, "delete every post in a group").add_argument("group")

    sp = add("status", cmd_status, "move a post between draft and scheduled")
    sp.add_argument("post")
    sp.add_argument("status", choices=["draft", "schedule"])

    sp = add("post-settings", cmd_post_settings, "replace a post's provider settings")
    sp.add_argument("post")
    sp.add_argument("settings", help="JSON or @file")

    add("missing", cmd_missing, "show what a post is missing before it can publish").add_argument("post")

    sp = add("release-id", cmd_release_id, "attach a platform release id to a post")
    sp.add_argument("post")
    sp.add_argument("release_id")

    sp = add("analytics", cmd_analytics, "channel analytics")
    sp.add_argument("channel")
    sp.add_argument("--days", type=int, default=7)

    sp = add("post-analytics", cmd_post_analytics, "analytics for one published post")
    sp.add_argument("post")
    sp.add_argument("--days", type=int, default=7)

    add("notifications", cmd_notifications, "recent notifications (errors, publishes)").add_argument(
        "--page", type=int, default=0)

    sp = add("trigger", cmd_trigger,
             "run a channel tool, e.g. list Pinterest boards or Discord channels")
    sp.add_argument("channel")
    sp.add_argument("method", help="methodName from `settings <channel>` tools")
    sp.add_argument("--data", help="JSON (or @file) arguments")

    sp = add("connect", cmd_connect, "get an OAuth URL to connect a new channel")
    sp.add_argument("provider", help="provider identifier, e.g. x, linkedin, youtube")
    sp.add_argument("--refresh", help="existing channel id to reconnect")

    add("disconnect", cmd_disconnect,
        "DELETE a channel and all its posts (destructive)").add_argument("channel")

    sp = add("raw", cmd_raw, "call any /public/v1 endpoint")
    sp.add_argument("method")
    sp.add_argument("path", help="path after /public/v1, e.g. /posts")
    sp.add_argument("--json", help="JSON (or @file) request body")
    return p


def main(argv=None) -> int:
    args = parser().parse_args(argv)
    try:
        client = Client(os.environ.get("POSTIZ_API_KEY", ""),
                        os.environ.get("POSTIZ_API_URL") or DEFAULT_URL)
        result = args.func(client, args)
    except PostizError as err:
        print(f"postiz: {err}", file=sys.stderr)
        return 1
    except OSError as err:
        print(f"postiz: {err}", file=sys.stderr)
        return 1
    json.dump(result, sys.stdout, indent=2, ensure_ascii=False)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
