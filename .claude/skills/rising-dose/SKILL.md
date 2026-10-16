---
name: rising-dose
description: Build the RISING Dose newsletter's 60-second talking-avatar news videos (the owner's own face via Kling, their cloned voice via Fish Audio, gold captions, AMG logo cards) with the pipeline in eltesla205art/AMG-freevideo. Use this whenever the user mentions RISING Dose, The Morning Rise or Midday Dose, risingdose.substack.com, "today's video", "make the newsletter video", the AI news anchor/avatar of themselves, their Fish Audio voice clone, Kling anchor stills, or the twice-daily video automation, even if they don't name the pipeline. Also use it to set up, debug, re-run, or change any step of that pipeline (script, voiceover, captions, lip-sync, b-roll, logo cards, GitHub Actions schedule).
---

# RISING Dose video pipeline

RISING Dose (risingdose.substack.com, "presented by AMG") is a twice-daily AI news
briefing. Each edition becomes a ~60 s news short: the owner, as an AI news anchor,
speaks the condensed edition in their own cloned voice. The pipeline lives in the
`rising_dose/` folder of the GitHub repo `eltesla205art/AMG-freevideo` and runs as
`./rd`. This skill explains how to drive it safely, because several steps spend the
owner's real money (Kling and Fish Audio credits).

## 1. Find the pipeline

Look for `rising_dose/rd` in the working directory or its parents. If it is not there:

- Clone it: `git clone https://github.com/eltesla205art/AMG-freevideo.git`. Until the
  pipeline PR is merged, it only exists on branch `claude/vigilant-newton-vqnmi2`;
  check `git ls-tree -r origin/main --name-only | grep rising_dose/rd` and switch
  branches if `main` lacks it.
- Install: `pip install -r rising_dose/requirements.txt`, and make sure `ffmpeg`
  (with libass) and the Inter font exist. Everything else is inside the repo.

Read `rising_dose/README.md` and `rising_dose/config.toml` when you need detail beyond
this file; they are the source of truth for settings.

## 2. Check what is available before running

Keys come from environment variables (or `rising_dose/.env`, which is git-ignored):

| Variable | Needed for |
| - | - |
| `FISH_API_KEY` | voiceover (Fish TTS) and caption timing (Fish speech-to-text) |
| `FISH_VOICE_ID` | the owner's cloned voice: `53e36c04f1cc419babc87efdb097d4d7` ("RISING Dose Anchor") |
| `KLING_ACCESS_KEY` | talking avatar, stills, b-roll. An `api-…` key is used directly as a Bearer token; an Access Key/Secret Key pair also works with `KLING_SECRET_KEY` |
| `ANTHROPIC_API_KEY` | writing the script from the newsletter |

Report missing ones by name (never print values) and continue with what works. A key
added in a cloud environment's settings only appears in sessions started afterwards.
Never ask the user to paste a key into chat; point them to the environment settings or
GitHub repo secrets instead.

In sandboxed cloud sessions, the network policy must allow `kling.ai`,
`*.klingai.com`, `api.fish.audio` and `risingdose.substack.com`. If a call fails with
a proxy 403, tell the user which host to allow and that a new session is needed.

## 3. Make a video

```bash
cd rising_dose
./rd run --edition morning --dry-run      # always first: lists every paid call, spends nothing
./rd run --edition morning                # newest feed post -> final_9x16.mp4 + final_16x9.mp4
./rd run --edition midday --match "Midday"           # pick a specific post by title
./rd run --script-file examples/morning_rise_example.txt   # skip Claude; use a written script
./rd run --edition-file today.md          # edition text from a file instead of RSS
```

Steps, in order: `edition` → `script` (Claude, ART prompt `prompts/01`) → `voice`
(Fish TTS) → `words` (caption timing) → `avatar` (Kling lip-sync of
`assets/anchor/presenter_9x16.png`) → `broll` (Kling text-to-video, one per story) →
`assemble` (ffmpeg: logo intro, avatar, cutaways, captions, outro). Output goes to
`rising_dose/outputs/<date>-<edition>/`.

Every step caches its output, so re-running continues where it stopped. Use
`--until <step>` to stop early (for example `--until script` so the user can approve
the script before money is spent), and `--force <step>` to redo one step. Changing
only cards or captions needs just `--force assemble`, which is free.

**Spending money.** The avatar step is the expensive one: Kling bills per second of
voiceover in `pro` mode. B-roll adds roughly three 5-second clips. Before the first
paid run in a conversation, show the user the `--dry-run` plan unless they have
already asked you to build the video. Kling task IDs are saved in `manifest.json`
before waiting, so a re-run resumes the same paid job instead of paying again. Never
resubmit a failed paid job on your own; report the error and let the user decide.

**Delivering.** The finished MP4s exist only in the session that made them. Send
`final_9x16.mp4` (Reels/Shorts/TikTok) and, if wanted, `final_16x9.mp4` (YouTube) to
the user with the file-sharing tool. Before sending, extract a few frames with ffmpeg
and look at them: the face should match the owner, captions should sit below the face,
and the intro/outro should show the real logo. Mention `post_caption.txt` if present.

**Sharing on social media (Postiz).** `./rd post --edition <e>` sends the finished
MP4s to the owner's Postiz channels (TikTok, YouTube Shorts, Instagram, X by default;
see `[social]` in `config.toml`) with the caption trimmed to each platform's limit, the
link kept, and AI-generated labels on. It needs `POSTIZ_API_KEY` (and `POSTIZ_API_URL`
when self-hosted). Posting is public, so:

- Run `./rd post --dry-run` first and show the owner the channels, text and time.
- The default mode is `draft` (the owner reviews in Postiz). Use `--mode schedule`
  (now + 15 min, or `--at <ISO time>`) or `--mode now` only when the owner asks.
- Posted channels are recorded in `social.json`; a re-run skips them, so a partial
  failure can simply be re-run. `--force` posts again, only on request.
- `./rd run ... --post` shares automatically once the video is assembled.

For anything else on Postiz (calendar, deleting, analytics), use the `postiz` skill.

## 4. One-time assets (already done; redo only when asked)

- **Voice clone**: recordings go in `rising_dose/assets/voice_samples/` (git-ignored),
  then `./rd clone-voice --i-own-this-voice`. Clone only the owner's own voice.
- **Anchor stills**: `assets/anchor/presenter_9x16.png` (required avatar source),
  `hero_16x9.png`, `closeup_16x9.png`, with prompts and IDs in `stills.json`.
  `./rd stills --only <name> --force` regenerates one. Prompts are in
  `prompts/02_avatar_stills.ART.md`. The owner's Kling character is element
  `324057672304532`. Keep the identity exact: long dark-brown locs, black head wrap,
  goatee, stud earrings, gold Hamsa pendant, charcoal blazer over a black tee.
- **Logos**: `assets/brand/logo_square.png` and `assets/brand/cover_16x9.png` are the
  official files. Never redraw or regenerate the logo.

## 5. Known failures and their fixes

| Symptom | Cause | What to do |
| - | - | - |
| Fish `402` on TTS | No Fish API credit | `tts_model = "s2.1-pro-free"` in `config.toml` (already the default) |
| Fish `402` on speech-to-text | No Fish API credit | The pipeline falls back to estimating word timings from the script; say captions may be slightly off until the owner adds Fish API credit |
| Kling `1002 access key not found` | Key type mismatch | `api-…` keys are sent directly; check `KLING_ACCESS_KEY` holds that key |
| Kling `429 / 1102 Account balance not enough` | The Kling **API** balance is empty (separate from Kling app credits) | Nothing was charged. Ask the owner to buy an API resource pack, then re-run |
| Proxy `403` / `CONNECT tunnel failed` | Sandbox network policy | Ask the owner to allow the host, then start a new session |
| Script word-count error | Claude's script is outside 130–150 words | Re-run with `--force script`, or edit `script.json` |
| Plain text cards | Logo files missing | Add them to `assets/brand/` and `--force assemble` |
| Postiz `401 Invalid API key` / `No subscription found` | Wrong key, or no Postiz Cloud plan | Ask the owner for a new key from Postiz → Settings → Developers |
| Postiz `400` naming a channel | That platform rejected a setting or the text | Fix `[social.settings.<provider>]` or the caption, re-run `./rd post` (done channels are skipped) |
| Postiz channel "disabled" | Its OAuth token expired | Owner reconnects it in Postiz |

## 6. Automation

`.github/workflows/rising-dose.yml` runs the pipeline at 08:20 and 12:20 New York time
(morning / midday) and on demand, and attaches the MP4s to the run. GitHub only runs
schedules from the default branch, and scheduled runs only fire when the repository
variable `RISING_DOSE_AUTORUN` is `true`. The repo secrets it needs are the four
variables in section 2. Social posting is a separate step that runs only when asked:
the **post** input on a manual run, or the variable `RISING_DOSE_POST_MODE`
(`draft` / `schedule` / `now`) for scheduled runs, with the secret `POSTIZ_API_KEY`
(and variable `POSTIZ_API_URL` if self-hosted). `social.json` is in the run artifact.

## Brand and tone (for any script, prompt or visual you write)

- **Colours:** pure black `#000000`, gold `#E7B546`, white text.
- **Motif:** a gold rising sun whose rays are circuit traces.
- **Voice:** confident, warm and fast; plain English with zero fluff.
- **Script:** hook in the first 5 seconds, at most 3 stories, using only facts from
  the edition, ending "Full breakdown in today's RISING Dose — link in bio."
- **Prompts:** use the ART structure (Act, Request, Terms) when writing or revising
  prompts, matching the files in `rising_dose/prompts/`.
