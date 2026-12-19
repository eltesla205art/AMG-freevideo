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
     or base_clip_9x16.mp4 (looped) + voice.mp3 ─► MuseTalk on Replicate ─► avatar.mp4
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
| `05_base_clip.ART.md` | The idle anchor clip MuseTalk re-lips (only for `lipsync = "musetalk"`) |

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

6. **Optional: MuseTalk lip-sync instead of Kling Avatar.** Kling Avatar is the largest cost
   per video. [MuseTalk](https://github.com/TMElyralab/MuseTalk) can replace it: it redraws only
   the mouth of an existing video, so you make one idle clip of the anchor once and MuseTalk
   re-lips it to every voiceover (about $0.05 a run on Replicate).
   ```
   ./rd base-clip --dry-run            # one Kling image-to-video job from presenter_9x16.png
   ./rd base-clip                      # writes assets/anchor/base_clip_9x16.mp4
   ./rd base-clip --from my_clip.mp4 --force   # or import a clip made elsewhere (e.g. Muse Video)
   ```
   The clip should show you calm and front-on with your mouth closed (see `prompts/05_base_clip.ART.md`).
   It is played forward then backward to fill each voiceover. Commit it, add `REPLICATE_API_TOKEN`
   to `.env`, and try one edition with `./rd run --edition morning --lipsync musetalk`. When you like
   the result, set `lipsync = "musetalk"` in `config.toml`.

   Trade-offs: MuseTalk redraws the mouth at 256×256, so lips can look a little softer than Kling's
   and may jitter slightly. Its code is MIT; its FAQ asks that commercial use of the 1.5 weights be
   confirmed with the maintainers of the HDTF dataset they were trained on.

## Every edition (Phase 3)

```
./rd run --edition morning --dry-run          # lists every paid call, spends nothing
./rd run --edition morning                    # newest post in the RSS feed
./rd run --edition midday --match "Midday"    # newest post whose title contains "Midday"
./rd run --script-file examples/morning_rise_example.txt   # skip Claude, use a written script
./rd run --edition-file today.md              # edition text from a file instead of RSS
./rd run --edition morning --lipsync musetalk # MuseTalk instead of Kling Avatar for this run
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

## Backup avatar: Higgsfield (when the Kling API can't make it)

The Kling API has its own balance, separate from Kling app credits. When it is empty
(`429 / 1102 Account balance not enough`), the avatar can be made with **Higgsfield
Intone** instead, which lip-syncs a photo to a voice recording, up to 30 s per clip.
Higgsfield has no API key this pipeline can use, so those generations are run by hand
on higgsfield.ai, or by an AI assistant with a Higgsfield connection. Two commands
wrap that step:

```
./rd run --edition morning --until words            # script, voiceover, caption timing
./rd handoff --out outputs/<date>-morning           # voice parts + presenter.jpg + plan.json
#   make one Intone clip per voice part (photo = presenter.jpg, audio = voice_partN.mp3,
#   9:16, 720p, prompt from plan.json), and optionally one b-roll clip per story
./rd import --out outputs/<date>-morning avatar_1.mp4 avatar_2.mp4 --broll b0.mp4 b1.mp4 b2.mp4
./rd run --edition morning --out outputs/<date>-morning   # captions, b-roll, assembly
```

- `handoff` cuts the voiceover into the fewest parts of at most 27 s, at a pause
  between words (after a full sentence where it can), and writes them to `handoff/`.
- Intone **re-performs** the voice it is given: the same words in your voice, but at a
  slightly slower pace (a 54 s voiceover became about 60 s). The lips follow that new
  performance, so `import` uses the clips' own audio as the voiceover. It keeps the Fish
  version as `voice_fish.mp3` and redoes the caption timing from the new audio.
- `import` trims the silence at each join, and `run` moves the nearest b-roll cutaway
  over each join so the switch between clips isn't visible.
- Cost, checked 2026-12-19: about 210 Higgsfield credits per 30 s clip at 720p (480 at
  1080p), and about 28 per 4 s b-roll clip. A ~60 s video is two clips plus three b-roll
  clips, about 500 credits. Settings are in `[backup]` in `config.toml`.
- The Kling **app** (as opposed to the API) was tried too: its Omni-Reference video
  ignored the supplied voice and invented its own speech, so it is not a backup route.

## Full automation (GitHub Actions)

`.github/workflows/rising-dose.yml` runs twice daily (08:20 and 12:20 New York time)
and on demand (**Actions → RISING Dose video → Run workflow**). The finished MP4s are
attached to the run as an artifact.

1. Add repository secrets: `FISH_API_KEY`, `FISH_VOICE_ID`, `KLING_ACCESS_KEY`,
   `KLING_SECRET_KEY`, `ANTHROPIC_API_KEY` (and `REPLICATE_API_TOKEN` for MuseTalk).
   To use MuseTalk on scheduled runs, set `lipsync = "musetalk"` in `config.toml` or the repository
   variable `RISING_DOSE_LIPSYNC = musetalk`. Manual runs also have a lip-sync choice.
2. Commit `assets/anchor/presenter_9x16.png` and your logo files.
3. Run it manually once and check the result.
4. Turn on the schedule: add the repository **variable** `RISING_DOSE_AUTORUN = true`.

## Approximate cost per 60-second video

| Step | Service | Approx. |
| - | - | - |
| Script | Claude API | a few cents |
| Voiceover (~700 bytes) | Fish Audio `s2.1-pro` | ~$0.01 (free on `s2.1-pro-free`) |
| Captions (~60 s) | Fish Audio `transcribe-1-pro` | <$0.01 |
| Talking avatar (~60 s) | Kling Avatar | the largest cost; see your Kling API pricing |
| or lip-sync (~60 s) | MuseTalk on Replicate | ~$0.05 per run (plus one Kling base clip, once) |
| B-roll (3 × 5 s) | Kling text-to-video | optional |
| Backup avatar + b-roll | Higgsfield Intone / text-to-video | ~500 credits at 720p (see Backup avatar) |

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
