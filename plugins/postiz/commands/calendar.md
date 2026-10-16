---
description: Show what is scheduled or recently published in Postiz
argument-hint: "[days ahead, default 7]"
---

Use the `postiz` skill. Run
`python3 "${CLAUDE_PLUGIN_ROOT}/skills/postiz/scripts/postiz.py" list --days ${ARGUMENTS:-7}`
and `... channels`, then show the posts as a table sorted by time: local time, channel
name, status (draft / scheduled / published / error), and the first line of the text.
Call out any failed posts or disabled channels, and check `... notifications` if
anything errored.
