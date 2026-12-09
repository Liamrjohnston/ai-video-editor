---
name: cover
description: "Make the Reel cover from the Reel itself: find the frame in the first 3 seconds where the big hook text is fully on screen, use that exact frame as the cover, and check the text sits inside the area that survives Instagram's 3:4 profile-grid crop. Nothing is drawn on top: no new title, no boxes, no badges. Writes a 1080x1920 JPG and a 360x480 grid preview, and fails if the hook text would be cut off on the grid. Use last, on the finished video, after hook-opening."
---

# Cover

The best cover is already in your Reel. The hook-opening skill puts big text on screen in the first 3 seconds, over a picture that matches the words. That frame tells people what the video is about before they tap it, so it is the cover. This skill finds it and checks it against the profile grid.

On the profile grid, Instagram shows every Reel cover cropped to 3:4. Anything in the top or bottom of a 9:16 cover gets cut off, so text near the edge disappears. The check here makes sure the hook text stays inside the part the grid keeps.

## Rules

- **The cover is the hook text frame.** A real frame from the finished Reel, with the hook text fully in place. Not a new title laid over a frame of you talking.
- **Text fully on screen.** The frame is taken after the text has finished moving into place and the key word has finished its pop, and before the hook ends at 3 seconds. Inside that window the sharpest frame wins; near-black frames are skipped.
- **Inside the grid-safe area.** The grid keeps the centre 1080x1440 of the 1080x1920 cover, which is y 240 to 1680. The hook text has to sit there, and inside x 120 to 960 so it also clears the sides.
- **Nothing added.** No extra title, no gradient, no boxes, badges, stickers or logos stuck on. The frame is saved as it is.
- **A different moment for every post.** If you post the same Reel again, or another version of it, give each post its own cover with `--at`.

## Step 1: make it

```bash
.venv/bin/python .claude/skills/cover/scripts/make_cover.py --video edits/<video>/final.mp4 --hook edits/<video>/hook.json --out edits/<video>/cover.jpg
```

`hook.json` is the file from the hook-opening skill. The script reads when the text lands (`enter_frames`), when the key word pops (`key_word_frame`) and where the text sits (`x_min`, `x_max`), so it knows which frames are text frames. If you moved the text away from HookText's default spot, add `y_min` and `y_max` (its top and bottom edges, in 1920-high pixels) so the grid check uses the real position.

It writes:

- `cover.jpg`, 1080x1920, for the Reel's cover.
- `cover_grid.jpg`, 360x480, the centre crop scaled down, which is what the profile grid will show.

To choose the moment yourself, add `--at SEC`. It has to be inside the part of the hook where the text is fully on screen; the script tells you that range if you miss it.

## Step 2: check

The script exits 1 if the hook text would leave the grid-safe area, if the chosen second is outside the hook, or if the frame is near-black. Then look at both images yourself, at phone size: can you read the text in the grid preview, is anything important cut off, does the picture match the words? If not, try another `--at` second, or fix the hook and render again.

## Rules to keep

- The cover is a real frame of the Reel with the hook text on it. Nothing drawn on top.
- Text inside y 240 to 1680 and x 120 to 960.
- Sharp frame, no black frames.
- Show the user the cover and the grid preview before calling it done.
