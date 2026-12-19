---
name: rising-dose
description: Build the RISING Dose newsletter's 60-second talking-avatar news videos (the owner's own face via Kling, their cloned voice via Fish Audio, gold captions, AMG logo cards) with the pipeline in eltesla205art/AMG-freevideo. Use this whenever the user mentions RISING Dose, The Morning Rise or Midday Dose, risingdose.substack.com, "today's video", "make the newsletter video", the AI news anchor/avatar of themselves, their Fish Audio voice clone, Kling anchor stills, or the twice-daily video automation, even if they don't name the pipeline. Also use it to set up, debug, re-run, or change any step of that pipeline (script, voiceover, captions, lip-sync, b-roll, logo cards, GitHub Actions schedule), and when the Kling API balance is empty and the avatar should be made on Higgsfield instead.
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
| Kling `429 / 1102 Account balance not enough` | The Kling **API** balance is empty (separate from Kling app credits) | Nothing was charged. Offer two options: the owner tops up the API, then re-run; or use the Higgsfield backup (section 5a) |
| Proxy `403` / `CONNECT tunnel failed` | Sandbox network policy | Ask the owner to allow the host, then start a new session |
| Captions show misheard words, or a story gets no b-roll | Speech-to-text misheard a name (e.g. "Nvidia's" as "in videos") | Already handled: captions take the script's spelling with speech-to-text timing (`words_heard.json` keeps the raw transcript). For runs made before this fix, `--force words --force assemble` |
| Script word-count error | Claude's script is outside 130–150 words | Re-run with `--force script`, or edit `script.json` |
| Plain text cards | Logo files missing | Add them to `assets/brand/` and `--force assemble` |

## 5a. Backup avatar on Higgsfield

Use this when the Kling API can't make the avatar and the owner chooses Higgsfield.
Higgsfield is reached through its MCP connection (`mcp__higgsfield__*` tools), not
from the pipeline. Every generation spends the owner's Higgsfield credits, so quote
the cost first and never resubmit a failed job on your own.

1. `./rd run … --out DIR --until words`, then `./rd handoff --out DIR`. This writes
   `DIR/handoff/`: `voice_part1.mp3`, `voice_part2.mp3`, …, `presenter.jpg` and
   `plan.json`, which holds the prompts, model, resolution and b-roll prompts.
2. Check the balance with `balance`. If the owner hasn't said which resolution they
   want, ask: about 210 credits per clip at 720p, 480 at 1080p, plus about 28 per
   b-roll clip.
3. Upload the files: `media_upload` with all of them, `curl -X PUT` each file to its
   `upload_url` with the given Content-Type, then `media_confirm`. The network
   allowlist needs `upload.higgsfield.ai`, `d2ol7oe51mr4n9.cloudfront.net` (uploads)
   and `d8j0ntlcm91z4.cloudfront.net` (results). If a host is refused, propose adding
   it with `update_environment`.
4. Price one part with `estimate_video_cost` (model `intone`, `aspect_ratio` "9:16",
   `resolution` from the plan, `prompt` from the plan, medias `character_images` =
   the presenter id and `audio_references` = that part's id). Then generate part 1
   from the `quote_ref` with `use_unlim: false`.
5. Wait with `jobs_wait` (use a background `sleep` between checks; a clip takes about
   5–10 minutes). Download the result and check it before making the rest:
   transcribe its audio with `fish.transcribe_words` and make sure it says the script
   in the owner's voice. Send it to the owner and ask if the voice sounds right.
6. Make the remaining parts the same way. If the owner wants b-roll, use one
   `generate_video_batch` call: model `auto`, `mode` "t2v", `duration` 4, "9:16",
   the plan's resolution, `generate_audio` false, one request per b-roll prompt.
7. `./rd import --out DIR part1.mp4 part2.mp4 [--broll b0.mp4 b1.mp4 b2.mp4]`, then
   `./rd run --edition <name> --out DIR`. Check frames around each join (listed as
   `joins` in `manifest.json`, plus the intro length): a cutaway should cover it.

Intone re-performs the voice a little slower than the Fish voiceover, so the final
video runs about 10% longer (about 65 s for a 54 s script). That is expected; `import`
already uses the clips' own audio, so the lips match.

## 6. Automation

`.github/workflows/rising-dose.yml` runs the pipeline at 08:20 and 12:20 New York time
(morning / midday) and on demand, and attaches the MP4s to the run. GitHub only runs
schedules from the default branch, and scheduled runs only fire when the repository
variable `RISING_DOSE_AUTORUN` is `true`. The repo secrets it needs are the four
variables in section 2.

## Brand and tone (for any script, prompt or visual you write)

- **Colours:** pure black `#000000`, gold `#E7B546`, white text.
- **Motif:** a gold rising sun whose rays are circuit traces.
- **Voice:** confident, warm and fast; plain English with zero fluff.
- **Script:** hook in the first 5 seconds, at most 3 stories, using only facts from
  the edition, ending "Full breakdown in today's RISING Dose — link in bio."
- **Prompts:** use the ART structure (Act, Request, Terms) when writing or revising
  prompts, matching the files in `rising_dose/prompts/`.
