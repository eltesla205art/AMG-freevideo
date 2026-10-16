---
description: Draft, schedule or publish a social media post through Postiz
argument-hint: "[what to post, where and when]"
---

Use the `postiz` skill to turn this request into a Postiz post: $ARGUMENTS

The CLI is `python3 "${CLAUDE_PLUGIN_ROOT}/skills/postiz/scripts/postiz.py"`.

1. List the channels and pick the ones the request names (ask if it is unclear).
2. Read each provider's settings once, then write platform-appropriate text that fits
   each channel's `maxLength`.
3. Run the post with `--dry-run` and show me the text, media, channels, settings and
   the time in my time zone.
4. Only after I approve, send it for real. Default to scheduling (or `--draft`) rather
   than `--now` unless I asked to publish immediately. Report the returned post ids.
