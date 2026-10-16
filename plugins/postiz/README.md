# Postiz plugin for Claude Code

Lets Claude schedule, publish and track social media posts through
[Postiz](https://github.com/gitroomhq/postiz-app) — X, LinkedIn, Instagram, TikTok,
YouTube, Facebook, Threads, Bluesky, Mastodon, Pinterest, Reddit, Discord, Slack,
Telegram, Medium, Dev.to, WordPress, Google Business and more — on Postiz Cloud or a
self-hosted instance.

It contains:

| Piece | What it does |
| --- | --- |
| `skills/postiz/` | The skill: workflow, safety rules, API and per-provider references |
| `skills/postiz/scripts/postiz.py` | Stdlib-only Python CLI for the Postiz public API (channels, upload, post, list, delete, analytics, …) |
| `.mcp.json` | Connects Postiz's own MCP server (`$POSTIZ_API_URL/mcp`) |
| `commands/post.md`, `commands/calendar.md` | `/postiz:post` and `/postiz:calendar` |

## Install

```text
/plugin marketplace add eltesla205art/AMG-freevideo
/plugin install postiz@amg
```

Inside this repository the skill is also available without installing, through
`.claude/skills/postiz` (a symlink to `skills/postiz`).

## Configure

1. In Postiz open **Settings → Developers → Public API** and copy the API key.
2. Export it before starting Claude Code (or add it to your cloud environment's
   variables):

```bash
export POSTIZ_API_KEY=...                         # required
export POSTIZ_API_URL=https://postiz.example.com/api   # only for self-hosted
```

3. Check: `python3 plugins/postiz/skills/postiz/scripts/postiz.py check`.

## Examples

```bash
P=plugins/postiz/skills/postiz/scripts/postiz.py
python3 $P channels
python3 $P settings <youtube-channel-id>
python3 $P post -c <youtube-id> -t "Today's Morning Rise" -m final.mp4 \
  --settings-for '<youtube-id>={"title":"The Morning Rise","type":"public"}' \
  --at 2026-10-17T07:00:00-04:00 --dry-run
python3 $P list --days 14
```

Or just ask Claude: *"schedule this clip to TikTok and YouTube Shorts for 7am
tomorrow"*.

## License

Postiz is AGPL-3.0. This plugin talks to its API and does not include Postiz source
code; it is published under the same license for compatibility.
