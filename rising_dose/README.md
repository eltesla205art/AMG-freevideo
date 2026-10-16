# RISING Dose: automated talking-avatar video pipeline

Each RISING Dose edition becomes a 60-second news short, presented by **your
face** (Kling AI) in **your cloned voice** (Fish Audio), with brand intro/outro
cards, b-roll cutaways and word-by-word gold captions. It exports 1080×1920
(Reels / Shorts / TikTok) and 1920×1080 (YouTube).

```
Substack RSS ─► Claude (ART prompt 01) ─► script.json
                                         │
                       Fish Audio TTS ◄──┘ (your cloned voice) ─► voice.mp3
                       Fish Audio ASR ─► words.json ─► captions_*.ass
   presenter_9x16.png + voice.mp3 ─► Kling Avatar (lip-sync) ─► avatar.mp4
           script b-roll prompts ─► Kling text-to-video ─► broll_*.mp4
                                   ffmpeg ─► final_9x16.mp4, final_16x9.mp4
```

All prompts follow the **ART framework** (Act, Request, Terms) and live in `prompts/`:

| File | Purpose |
| - | - |
| `00_pipeline_master.ART.md` | Your original build brief, restructured as an ART prompt |
| `01_script_writer.ART.md` | Edition → 130–150-word anchor script (JSON), with b-roll prompts |
| `02_avatar_stills.ART.md` | The three Kling anchor stills, with the identity lock |
| `03_talking_avatar.ART.md` | Motion and lip-sync direction for Kling Avatar |
| `04_voice_recording_script.md` | What to record for the Fish Audio voice clone |

## One-time setup

1. **Install:** Python 3.11+, `ffmpeg` (with libass) and the Inter font, then run
   `pip install -r requirements.txt`. Copy `.env.example` to `.env`.
2. **Keys** (put them in `.env`):
   - Fish Audio API key: https://fish.audio/app/api-keys. API usage is billed
     separately from the app's plan credits. To run TTS for free on the
     developer tier, set `tts_model = "s2.1-pro-free"` in `config.toml`.
   - Kling developer **Access Key / Secret Key**: https://app.klingai.com/global/dev.
     API resource packs are separate from Kling app credits.
   - Anthropic API key, used to write the script.
3. **Logo:** save your two logo images in `assets/brand/` (see the README there).
4. **Voice clone (Phase 1):** record `prompts/04_voice_recording_script.md` into
   `assets/voice_samples/`, then run:
   ```
   ./rd clone-voice --i-own-this-voice
   ```
   Put the printed ID in `.env` as `FISH_VOICE_ID`. You can also create the voice
   in the Fish Audio web app and copy its ID from the voice page URL.
5. **Anchor stills (Phase 2):**
   ```
   ./rd stills --dry-run   # shows the 3 paid image jobs
   ./rd stills             # writes assets/anchor/*.png + stills.json (seeds, prompts, task ids)
   ```
   Check the faces. If one drifts, re-run it with `./rd stills --only presenter_9x16 --force`.
   Commit `assets/anchor/presenter_9x16.png` so the scheduled job can use it.

## Every edition (Phase 3)

```
./rd run --edition morning --dry-run          # lists every paid call, spends nothing
./rd run --edition morning                    # newest post in the RSS feed
./rd run --edition midday --match "Midday"    # newest post whose title contains "Midday"
./rd run --script-file examples/morning_rise_example.txt   # skip Claude, use a written script
./rd run --edition-file today.md              # edition text from a file instead of RSS
```

Output goes to `outputs/<date>-<edition>/`: `final_9x16.mp4`, `final_16x9.mp4`,
`script.json`, `voice.mp3`, `words.json`, `captions_*.ass`, `post_caption.txt` and
`manifest.json`.

- **Resumable and credit-safe:** each step is skipped when its output exists. Kling
  task IDs are saved before waiting, so a re-run resumes the same paid job instead
  of paying again. Failed paid jobs are never re-submitted automatically.
- **Edit and re-run:** change `script.json`, then
  `./rd run --edition morning --force voice --force words --force avatar`.
- **Stop early:** `--until script` writes only the script so you can review it first.
- **No b-roll:** `--no-broll`, or set `broll = false` in `config.toml`.

## Sharing on social media (Postiz)

The finished video can go straight to your socials through [Postiz](https://postiz.com),
using the Postiz plugin in `plugins/postiz/`. Add `POSTIZ_API_KEY` (Postiz → Settings →
Developers → Public API) to `.env`, plus `POSTIZ_API_URL` if you self-host, then:

```
./rd post --edition morning --dry-run        # channels, text and time; posts nothing
./rd post --edition morning                  # [social] mode, "draft" by default
./rd post --edition morning --mode schedule --at 2026-10-17T08:45:00-04:00
./rd run --edition morning --post            # build, then share
```

- **Channels:** every connected channel of the providers in `[social] providers`
  (TikTok, YouTube, Instagram, X by default), or exact channel ids in `ids`. Disabled
  channels are skipped with a note. `[social.format]` picks the 9:16 or 16:9 render.
- **Text:** `caption_post` from the script plus the newsletter link, trimmed per channel
  to its character limit; YouTube gets the title `"{edition} | {headline}"`.
- **Settings:** `[social.settings.<provider>]` (TikTok privacy, YouTube visibility, …).
  The AI-generated labels are on for TikTok and X because the anchor is an AI avatar.
- **Modes:** `draft` waits in Postiz for you to approve; `schedule` posts at
  now + `schedule_delay_minutes` (or `--at`); `now` publishes immediately.
- **No double posts:** each post is saved in `social.json`; re-running skips channels
  already done, so a partial failure is fixed by re-running. `--force` posts again.

## Full automation (GitHub Actions)

`.github/workflows/rising-dose.yml` runs twice daily (08:20 and 12:20 New York time)
and on demand (**Actions → RISING Dose video → Run workflow**). The finished MP4s are
attached to the run as an artifact.

1. Add repository secrets: `FISH_API_KEY`, `FISH_VOICE_ID`, `KLING_ACCESS_KEY`,
   `KLING_SECRET_KEY`, `ANTHROPIC_API_KEY`.
2. Commit `assets/anchor/presenter_9x16.png` and your logo files.
3. Run it manually once and check the result.
4. Turn on the schedule: add the repository **variable** `RISING_DOSE_AUTORUN = true`.
5. Optional, social posting: add the secret `POSTIZ_API_KEY` (and the variable
   `POSTIZ_API_URL` when self-hosted). Pick **post** on a manual run, or set the variable
   `RISING_DOSE_POST_MODE` to `draft`, `schedule` or `now` for the scheduled runs.

## Approximate cost per 60-second video

| Step | Service | Approx. |
| - | - | - |
| Script | Claude API | a few cents |
| Voiceover (~700 bytes) | Fish Audio `s2.1-pro` | ~$0.01 (free on `s2.1-pro-free`) |
| Captions (~60 s) | Fish Audio `transcribe-1-pro` | <$0.01 |
| Talking avatar (~60 s) | Kling Avatar | the largest cost; see your Kling API pricing |
| B-roll (3 × 5 s) | Kling text-to-video | optional |

## Kling API notes (checked against kling.ai/document-api on 2026-10-15)

- **Talking avatar:** `POST /v1/videos/avatar/image2video` takes `image`, `sound_file`, `prompt`
  and `mode` (`std` or `pro`). Audio must be 2–300 s and at most 5 MB; the image at most 10 MB
  (oversized stills are re-encoded to JPEG automatically).
- **Stills:** `POST /v1/images/generations` with `kling-v3` (or `kling-v2-1`). When a reference
  image is sent, Kling rejects `negative_prompt`, so the exclusions are added to the prompt.
  `element_list` binds your "RISING Dose Anchor" character (`element_id` in `config.toml`).
- **B-roll:** `POST /v1/videos/text2video` with `kling-v2-5-turbo`, `kling-v2-6` or `kling-v3`.
- Results are polled at `GET <endpoint>/{task_id}` until `task_status` is `succeed`; the file
  URL is in `task_result.videos[0].url` or `task_result.images[0].url`. Kling deletes results
  after 30 days, and the pipeline downloads them immediately.

The character element was created in the Kling app account. If your API key belongs to a
different Kling account, set `element_id = ""` in `config.toml`.
