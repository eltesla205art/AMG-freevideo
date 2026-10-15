# Fish Audio voice clone: recording guide and script

## Setup in the Fish Audio web app (about 5 minutes)

1. Sign in at https://fish.audio and open **Voices → Create voice** (it may be
   labelled "Clone voice" or "+ New voice").
2. Upload or record the samples below. Name the voice **RISING Dose Anchor**
   and set visibility to **Private**.
3. Confirm that you own the voice. Fish Audio may ask for a short spoken
   verification phrase.
4. Copy the voice/model ID from the voice page URL
   (`fish.audio/m/<MODEL_ID>`) into `rising_dose/.env` as `FISH_VOICE_ID`.

Alternatively, record the samples, save them in `rising_dose/assets/voice_samples/`
and run `./rd clone-voice`. It calls the Fish Audio `POST /model` API and prints
the new ID.

## Sample requirements

- **Total length:** 60–180 seconds of clean speech. 10–60 seconds is enough to
  clone, and more varied audio gives a better match.
- **Room:** a quiet room with soft surfaces (a closet of clothes works well). No
  fan, AC, music, or echo.
- **Mic:** 15–20 cm from your mouth, slightly off-axis. A phone voice memo is OK;
  a USB mic is better.
- **Format:** WAV (preferred) or high-bitrate MP3, mono, 44.1 kHz or higher.
- **Delivery:** read in the energy you want on air: confident, warm, slightly fast.
  Vary sentence types: statements, a question, an exclamation, numbers.
- One speaker only. Leave about 1 second of silence at the start and end.
  Do not edit or denoise heavily.

## Recording script (about 60 seconds; read it 2–3 times in separate takes)

> Good morning, and welcome to The Morning Rise, your twice-daily dose of AI news, simplified.
>
> Big story today: Google just dropped its most ambitious coding model yet, and early tests show it refactoring millions of lines of legacy code in weeks instead of months. That's the kind of shift that changes what a small team can build.
>
> Meanwhile, eight states are suing OpenAI over child safety, the FBI arrested an OpenAI engineer in a wild espionage case, and Apple finally entered the smart-home race with a brand-new hub.
>
> I break all of it down in under five minutes — zero fluff, just what matters. Let's get into it.

### Bonus lines (add 30 seconds of range)

> Is this the moment AI coding finally grows up? Honestly — I think it might be.
>
> Twenty-three billion dollars. Four point five million users. One hundred and twelve percent growth.
>
> That's your Midday Dose. Full breakdown in today's RISING Dose — link in bio. See you tonight.
