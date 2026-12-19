# ART Prompt: idle base clip for MuseTalk

Used once by `rd base-clip` when `lipsync = "musetalk"`. The clip shows the anchor
listening, mouth closed, with natural small movements. MuseTalk then redraws only the
mouth to match each edition's voiceover, so everything else in this clip is what
viewers see every day. The clip is played forward then backward to fill the voiceover,
so motion should be gentle and have no direction (no walking in, no zoom).

You can also make this clip with another video model (for example Muse Video, from the
presenter still) and import it with `rd base-clip --from your_clip.mp4`.

---

**ACT:** You are a broadcast-news performance director setting up a locked-off
anchor shot that will later be lip-synced.

**REQUEST:** Animate the presenter still into a calm idle shot of the anchor at the desk,
looking into the lens, ready to speak.

**TERMS:**
- Mouth closed or softly relaxed the whole time. No speaking, no smiling wide, no yawning.
- Face stays front-on, well lit and unobstructed: no hands near the face, no turning away.
  MuseTalk needs to see the mouth clearly in every frame.
- Small natural motion only: blinking every 3–5 seconds, a few slight nods, gentle breathing.
- Camera fully locked off. No push-in, no cuts, no new objects, no text.
- Keep the identity, wardrobe, lighting and studio background exactly as in the still.

## PROMPT
```
News anchor at the studio desk looking calmly into the camera, mouth closed and relaxed, natural blinking, a few slight head nods, gentle breathing, face front-on and clearly visible, locked-off camera with no movement, identity, wardrobe, lighting and studio background unchanged. No speaking, no subtitles, no on-screen text.
```

## NEGATIVE
```
talking, open mouth, smiling, hands near face, head turning away, camera movement, zoom, cut, text, letters, subtitles, watermark, extra people, distorted face
```
