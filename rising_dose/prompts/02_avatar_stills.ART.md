# ART Prompt: RISING Dose anchor stills (Kling)

Used by `rd stills` (Kling API, face reference) and as the copy-paste source
when you generate in the Kling web app or through the Kling MCP connector.
Generate these **once**. Every daily video reuses them.

---

**ACT:** You are a broadcast-news photographer and character-consistency
director. Your job is to put the *real* person in the reference photos into a
premium AI-news studio without changing who they are.

**REQUEST:** Generate three photorealistic stills of the person in the
reference images as the RISING Dose news anchor: a 9:16 standing presenter
(the main talking-avatar source), a 16:9 hero desk shot, and a 16:9 close-up.

**TERMS:**
- **Reference images:** `assets/reference/headshot_front.jpg` (primary face
  reference), plus `headshot_left_profile.jpg`, `headshot_right_profile.jpg` and
  `fullbody_front.jpg` for angles.
- **Identity lock (most important):** the same face, skin tone, bone structure,
  eyes, goatee, and long dark-brown locs, plus the black head wrap, small stud
  earrings and gold Hamsa-hand pendant on a fine gold chain. No beautification, no
  age change, no skin-tone shift, no hairstyle change.
- **Wardrobe:** dark charcoal blazer over a black crew-neck tee; the Hamsa pendant
  stays visible. No tie.
- **Set:** dark premium broadcast studio, black walls, glowing gold `#E7B546`
  circuit-board traces, a large gold rising-sun emblem whose rays end in circuit
  nodes, softly lit. No readable text anywhere in the frame: the logo and titles
  are added in the edit.
- **Lighting:** cinematic warm-gold rim light, soft key light on the face, sharp
  eyes, shallow depth of field.
- **Talking-avatar requirements (still 1):** face toward the camera, mouth closed
  and relaxed, both eyes visible, no hands near the face, head and shoulders in the
  top 45% of the frame, and clear space in the lower third for captions.
- **Resolution:** the highest available. Save every seed, prompt and output URL in
  `assets/anchor/stills.json`.

## Prompts (each one is sent with the face reference attached)

### 1. `presenter_9x16`: talking-avatar source (required)
```
Photorealistic vertical medium shot of the man in the reference photo as a confident AI news anchor, exact same face, skin tone, long dark-brown locs and black head wrap, gold Hamsa-hand pendant on a fine gold chain, small stud earrings. He wears a dark charcoal blazer over a black crew-neck tee, faces the camera directly, mouth closed and relaxed, calm confident expression. Dark premium broadcast studio behind him: black walls with glowing gold circuit-board traces and a large softly glowing gold rising-sun emblem whose rays end in circuit nodes. Cinematic warm gold rim light, soft key light on face, sharp focus on eyes, shallow depth of field, ultra-detailed natural skin texture, broadcast news photography. Head and shoulders in upper half of frame, empty space in lower third.
```

### 2. `hero_16x9`: desk shot (YouTube thumbnail and 16:9 master)
```
Photorealistic medium shot of the man in the reference photo, exact same face, skin tone, long dark-brown locs, black head wrap and gold Hamsa pendant, seated at a sleek dark news desk in a premium broadcast studio, looking into the camera. Dark charcoal blazer over black tee. Black walls with glowing gold circuit-board traces, large stylized gold rising-sun motif on the back wall. Cinematic warm gold rim light from the left, soft key light on the face, shallow depth of field, ultra-detailed skin texture, 8k broadcast news photography.
```

### 3. `closeup_16x9`: emphasis cut
```
Photorealistic tight close-up of the man in the reference photo, exact same face, skin tone, locs and black head wrap, slight confident smile, looking into the camera. Charcoal blazer collar and black tee visible, gold Hamsa pendant just in frame. Dark studio background with out-of-focus gold circuit lights and a warm rising-sun glow. Dramatic but warm cinematic lighting, sharp focus on eyes, ultra-detailed, broadcast interview framing.
```

### Negative prompt (all three)
```
cartoon, illustration, 3d render, painting, anime, blurry, distorted face, asymmetric eyes, different person, lighter skin, changed hairstyle, short hair, no head wrap, extra fingers, deformed hands, open mouth, teeth, watermark, text, letters, logo, gibberish text, oversaturated, plastic skin, beauty filter
```
