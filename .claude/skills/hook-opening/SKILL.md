---
name: hook-opening
description: "Design the first 3 seconds of a talking-head Reel: the topic is clear in the first 1 to 2 seconds with the sound off, and big on-screen text (3 to 5 words, at most 2 lines, inside the safe zone, one or two words in an accent colour) replaces the captions for the whole hook. The text makes one real move into place in the first second and one word pops on the spoken key word. The opening picture must match the words. Includes a Remotion component and a checker. Use after the cut and the coverage map, alongside the graphics."
---

# Hook opening

Most people decide in the first second or two whether to keep watching, and many watch with the sound off. A hook that only works when you hear it loses them. This skill makes the opening readable on its own: the topic is on screen, big, in the first 1 to 2 seconds, over a picture that matches the words.

## Rules

- **Topic clear in the first 1 to 2 seconds with the sound off.** Cover the audio and look at it. If you can't tell what the video is about, the hook fails.
- **The layout under the hook comes from the saved style:** FULL for Clean and simple, IN BIG for Split screen and Full cinematic.
- **Big text replaces the captions for the whole hook** (the first 3 seconds). No small captions underneath it.
- **3 to 5 words on screen, at most 2 lines.** Say the idea, not the whole sentence. Short words read faster.
- **Inside the safe zone, x 120 to 960 of 1080.** The phone's full-screen view crops the sides, so a word near the edge gets cut off. This is the same zone the style skill uses.
- **One or two words highlighted in an accent colour.** The word that carries the promise or the surprise. Everything else white.
- **One real move into place within the first second.** A spring scale or a slide, finished by frame 30 at 30 fps. Not a fade alone, and not constant wobble.
- **One word pops on the spoken key word.** A small scale pop on the highlighted word at the frame it's said, so the eye lands where the ear does.
- **The opening picture matches the words.** No abstract text over an unrelated shot. If the text says "your inbox", the first frame shows an inbox, the speaker with the inbox, or the speaker pointing at it.
- Never place the text over the speaker's face. Keep it in the upper part of the frame, above the head.

## Step 1: write the hook

Take the first spoken line from the cut. Cut it down to 3 to 5 words that say what the video is about. Find the one or two words that carry the promise and mark them for the accent colour. Note the frame (at your fps) where the key word is spoken, from the cut's word timings.

Show the user the words under the coverage table, so they approve both at once, before building.

## Step 2: write hook.json

```json
{"lines": ["STOP DOING THIS", "IN CLAUDE"], "highlight": ["STOP"], "enter_frames": 12,
 "key_word_frame": 20, "fps": 30, "x_min": 120, "x_max": 960}
```

`enter_frames` is how many frames the move into place takes. `x_min` and `x_max` are the text's left and right edges as built.

## Step 3: check

```bash
.venv/bin/python .claude/skills/hook-opening/scripts/hook_check.py hook.json
```

It prints PASS, or every failure: more than 2 lines, not 3 to 5 words, a highlight that isn't in the lines, a move longer than a second, a key word frame outside the first 3 seconds, or text outside x 120 to 960. Fix each one and run it again.

## Step 4: build it

Copy `references/HookText.tsx` into the Remotion project and render it as the top layer for the first 3 seconds, outside any zoomed container:

```tsx
<Sequence from={0} durationInFrames={90}>
  <HookText lines={hook.lines} highlight={hook.highlight} keyWordFrame={hook.key_word_frame} />
</Sequence>
```

Props: `lines`, `highlight`, `keyWordFrame`, optional `accent` (default a warm yellow), `fontFamily` (default Departure Mono, to match the captions) and `top`, the y of the words' top edge (default 520). Set `top` for the take, so the words never touch the face or the picture: on FULL put them above the highest hair (about 200 when the hair starts near y 475), on IN BIG put them under the main thing in the picture and above the head (about 700). Start the captions after the hook ends. Then look at encoded frames at phone size: frame 0, the end of the move, the pop, and the last frame of the hook. Turn the sound off and read it again.

## Rules to keep

- Topic obvious in 1 to 2 seconds, sound off.
- 3 to 5 words, 2 lines at most, x 120 to 960.
- One real move in the first second, one pop on the key word.
- Picture matches the words. The hook replaces captions until it ends.
