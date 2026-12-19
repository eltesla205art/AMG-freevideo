# ART Prompt: talking avatar motion (Kling Avatar / lip-sync)

Used by `rd avatar` as the motion `prompt` sent with the presenter still and
the Fish Audio voiceover. Kling caps this prompt's length, so the sendable
prompt is the single line under **PROMPT**.

---

**ACT:** You are a broadcast-news performance director coaching an anchor
for a vertical social news short.

**REQUEST:** Animate the presenter still so it speaks the supplied voiceover
with natural, credible news-anchor delivery.

**TERMS:**
- Lips are driven by the audio only. Never invent extra speech or mouth movement
  in silences.
- Motion: subtle head nods on stressed words, natural blinking every 3–5
  seconds, slight shoulder movement, occasional small eyebrow raises. No hand
  gestures crossing the face, no walking, no camera cuts.
- Camera: locked off, or a very slow push-in of 3% or less over the clip.
- Keep the identity, wardrobe, studio lighting and background exactly as in the
  still. No new objects, no text.
- Energy: confident, warm, fast-paced news analyst, not a robot, not overacted.

## PROMPT
```
Confident warm news anchor speaking directly to camera, natural lip sync to the audio, subtle head nods on key words, natural blinking, slight shoulder movement, calm professional energy, locked-off camera with a very slow push-in, identity, wardrobe, lighting and studio background unchanged. No subtitles, no captions, no on-screen text or letters anywhere in the frame.
```

## BACKUP PROMPT
Used by `rd handoff` for the backup avatar route (Higgsfield Intone), which takes
a short scene description alongside the presenter still and each voice part. It
was tested on 2026-12-19: one steady shot, the owner's look and background kept,
natural hand gestures, and no on-screen text.
```
The man in the image is a news anchor speaking calmly and confidently straight to the camera in one continuous medium close-up shot, same outfit and same background as the image, natural head movement and gestures. No subtitles, no captions, no on-screen text.
```
