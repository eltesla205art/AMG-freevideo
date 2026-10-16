---
name: postiz
description: Schedule, publish, list, delete and analyse social media posts through Postiz (postiz.com, cloud or self-hosted) on X/Twitter, LinkedIn, Instagram, TikTok, YouTube, Facebook, Threads, Bluesky, Mastodon, Pinterest, Reddit, Discord, Slack, Telegram, Medium, Dev.to, WordPress, Google Business and 15+ more. Use this whenever the user wants to post or cross-post something to social media, schedule a post or a thread, queue content for later, upload a video/image to their socials, check their content calendar, see what is scheduled or failed, pull post or channel analytics, or connect a new social account — even if they don't say "Postiz". Also use it to share RISING Dose / AMG videos once they are rendered.
---

# Postiz social media scheduler

Postiz is an open-source social media scheduler (github.com/gitroomhq/postiz-app,
AGPL-3.0). It holds the OAuth connections to the user's social accounts ("channels",
called *integrations* in the API) and publishes posts at the scheduled time. You drive
it through its public REST API with the bundled CLI, or through its MCP server when the
plugin's `postiz` MCP tools are loaded.

Posting is public and hard to undo. **Never publish (`--now`) or schedule a post the
user has not seen and approved.** Show the final text, media, channels and time first;
when in doubt, save a draft (`--draft`) and tell them it is waiting in Postiz.

## 1. Setup check

Two environment variables:

| Variable | Value |
| --- | --- |
| `POSTIZ_API_KEY` | Postiz → Settings → Developers → Public API → copy key (or an OAuth token `pos_…`) |
| `POSTIZ_API_URL` | Optional. Cloud: `https://api.postiz.com` (default). Self-hosted: the backend URL, i.e. `NEXT_PUBLIC_BACKEND_URL`, usually `https://<host>/api` |

Verify with `python3 scripts/postiz.py check` (path relative to this skill's
directory). `HTTP 401 No API Key found / Invalid API key` means the key is missing or
wrong; `No subscription found` means the cloud account has no plan. If the key is
missing, ask the user to create one and add it to their environment (or their cloud
environment's secrets) — never ask them to paste it into chat if you can avoid it.

The public API is rate limited per hour (`API_LIMIT`: 90 by default in code, 30 in the
stock docker-compose), so cache the channel list within a task instead of re-fetching
it. `HTTP 429` means wait for the hour window to reset.

## 2. Two ways in

- **CLI (`scripts/postiz.py`)** — stdlib Python, works anywhere, uploads local files.
  Prefer it in Claude Code. Every command prints JSON.
- **MCP tools (`mcp__postiz__*` or `mcp__plugin_postiz_postiz__*`)** — Postiz's own MCP
  server at `$POSTIZ_API_URL/mcp`, configured by this plugin. Its tools mirror the API
  (`integrationList`, `integrationSchema`, `schedulePostTool`, `postsListTool`,
  `deletePostTool`, `postSettingsTool`, `uploadFromUrlTool`, `mediaListTool`,
  `triggerTool`, `generateImageTool`, `generateVideoTool`, `clippingTool`, …). Use them when they are loaded and the media is already a URL.

## 3. Workflow for a post

1. **Find channels**: `postiz.py channels` → `id`, `name`, `identifier` (provider, e.g.
   `x`, `linkedin-page`, `youtube`), `disabled`. Skip disabled channels and tell the user
   they need reconnecting (`postiz.py connect <identifier> --refresh <id>` returns an
   OAuth URL for them to open).
2. **Read the channel's rules**: `postiz.py settings <channel-id>` returns `maxLength`,
   free-text `rules`, the JSON schema of required `settings`, and `tools` (helpers
   like listing Pinterest boards or Discord channels, run with
   `postiz.py trigger <channel-id> <methodName> --data '{…}'`). Do this once per
   provider type before the first post to it. Field cheat sheet:
   `references/providers.md`.
3. **Write the content per platform**: respect `maxLength` (X 280 unless verified,
   Bluesky 300, Threads/Mastodon 500, LinkedIn 3000…). Content may be plain text or simple HTML
   (`<p>`, `<b>`, `<i>`, `<u>`, `<ul>`, `<li>`, `<a>`); Postiz converts it per platform.
   When the platforms need different text, make one `post` call per variant.
4. **Pick a time**: an explicit `--at` (ISO-8601; a naive time is the machine's local
   time — confirm the user's time zone), `postiz.py slot <channel-id>` for the next free
   slot, `--now`, or `--draft`.
5. **Dry run, show, then send**:

```bash
S=scripts/postiz.py
python3 $S post -c <x-id> -c <linkedin-id> \
  -t "New episode is live 🎙️" -m ./thumb.png \
  --comment "Listen here: https://example.com/ep12" \
  --at 2026-10-17T09:00:00-04:00 \
  --settings-for '<x-id>={"who_can_reply_post":"everyone"}' \
  --dry-run          # prints the request; drop --dry-run after approval
```

`-m` takes local files or URLs and uploads them first (repeat for a carousel).
`--comment` adds thread items / first comments in order. Put provider-specific fields
in `--settings-for ID=JSON`; `--settings` applies to every channel, so only use it for
fields every selected provider shares. The CLI fills `settings.__type` from the
channel's provider for you. JSON values accept `@file.json`.

6. **Confirm**: the response lists the created posts (`postId`, `integration`). Report
   them, then `postiz.py list --days 7` if the user wants to see the calendar. Failed
   validation comes back as HTTP 400 naming the provider and the problem — fix the
   setting or text and retry; drafts skip most validation.

## 4. Other tasks

| Task | Command |
| --- | --- |
| What's scheduled | `list --start 2026-10-16 --days 14` (`--customer <group-id>` to filter) |
| Delete a post | `delete <post-id>` (removes the whole cross-post group; confirm first) |
| Unschedule / reschedule as draft | `status <post-id> draft` / `status <post-id> schedule` |
| Fix a post's settings | `post-settings <post-id> '{"__type":"youtube","title":"…","type":"public"}'` |
| What blocks a post | `missing <post-id>` |
| Analytics | `analytics <channel-id> --days 30`, `post-analytics <post-id> --days 7` |
| Errors / publish events | `notifications` |
| Media library | `upload <file-or-url>…`, `media --search logo` |
| Customer groups | `groups`, then `channels --group <id>` |
| Connect a new account | `connect <provider>` → give the user the URL |
| Anything else | `raw GET /me`, `raw POST /generate-video --json @body.json` |

`disconnect <channel-id>` deletes the channel **and every post on it** — only on an
explicit request.

## 5. Sharing a RISING Dose / AMG video

The RISING Dose pipeline has this built in: `cd rising_dose && ./rd post --edition
<morning|midday> --dry-run`, then without `--dry-run` (mode from `[social]` in
`rising_dose/config.toml`, `draft` by default; `--mode schedule|now` to override).
It picks the channels, trims the caption per platform, sets the provider settings and
records posts in `social.json` so nothing is posted twice. Prefer it over hand-built
posts for an edition. For any other video, post it as a vertical short: TikTok
(`privacy_level`, `duet`, `stitch`, `comment`, `autoAddMusic`, `brand_content_toggle`,
`brand_organic_toggle`, `content_posting_method`), YouTube Shorts (`title`,
`type: public`), Instagram (`post_type: post`, reels from video) and X. Upload the
video once with `upload final.mp4`, then reuse the returned `{id, path}` — or just pass
`-m final.mp4` per call. Use the edition headline for the caption and add
`risingdose.substack.com`. Ask before publishing; scheduling to the edition's time is
the safe default.

## 6. Reference

- `references/api.md` — every `/public/v1` endpoint and the post body format.
- `references/providers.md` — required `settings` per provider.
- Upstream source: the Postiz repo's
  `apps/backend/src/public-api/routes/v1/public.integrations.controller.ts` and
  `libraries/nestjs-libraries/src/dtos/posts/` are the source of truth if the API
  changes.
