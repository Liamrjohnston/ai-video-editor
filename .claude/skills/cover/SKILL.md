---
name: cover
description: "Make the Reel cover: pick the sharpest speaker frame (sampled every 0.5 s, near-black frames skipped), add a 3 to 5 word title in large clean text inside the area that survives Instagram's 3:4 profile-grid crop, with a soft dark gradient behind it and no boxes or badges. Writes a 1080x1920 JPG and a 360x480 grid preview, and fails if the title is too long or leaves the safe area. Use last, on the finished video."
---

# Cover

On the profile grid, Instagram shows every Reel cover cropped to 3:4. Anything in the top or bottom of a 9:16 cover gets cut off, so a title near the edge disappears. This skill picks a good frame and puts the title where the grid crop keeps it.

## Rules

- **Best speaker frame.** One frame every 0.5 s, scored for sharpness (variance of a Laplacian). Near-black frames are skipped. Use `--at SEC` to choose a second yourself, for example a frame with a clear face and a closed mouth.
- **Title: 3 to 5 words, never more than 5.** Say what the video gives, not a sentence. The user supplies it.
- **Inside the grid-safe area.** The grid keeps the centre 1080x1440 of the 1080x1920 cover, which is y 240 to 1680. The title sits there, and inside x 120 to 960 so it also clears the sides.
- **Large clean text, one font.** White, big enough to read at thumbnail size. Pass `--font` with a TTF or OTF file. Without one, the script uses Pillow's built-in font and warns, and the title will look plain.
- **A subtle dark gradient behind the text** for contrast. No boxes, no badges, no stickers, no logos stuck on.
- **Never cover the face.** The title sits low in the grid area, under the head. If the framing puts the head low, choose another frame with `--at`.

## Step 1: make it

```bash
.venv/bin/python .claude/skills/cover/scripts/make_cover.py --video edits/<video>/final.mp4 --title "Claude edits for you" --out edits/<video>/cover.jpg --font remotion/public/fonts/Font.ttf
```

It writes:

- `cover.jpg`, 1080x1920, for the Reel's cover.
- `cover_grid.jpg`, 360x480, the centre crop scaled down, which is what the profile grid will show.

## Step 2: check

The script checks the number of words and that the text box sits inside the grid-safe area, and exits 1 if either fails. Then look at both images yourself, at phone size: can you read the title in the grid preview, is the face clear, is anything cut off? If not, try another `--at` frame or a shorter title.

## Rules to keep

- 5 words or fewer, inside y 240 to 1680 and x 120 to 960.
- Sharp frame, no black frames, no boxes or badges.
- Show the user the cover and the grid preview before calling it done.
