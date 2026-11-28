#!/usr/bin/env python3
"""Make the Reel cover: the best speaker frame with a short title that survives the grid crop.

    make_cover.py --video final.mp4 --title "STOP DOING THIS" --out cover.jpg
    make_cover.py --video final.mp4 --title "Claude does the edit" --out cover.jpg --font Font.ttf --at 4.5

What it does:
  - Picks the frame: samples one frame every 0.5 s, scores sharpness (variance of a Laplacian),
    skips near-black frames and takes the sharpest. --at SEC uses that second instead.
  - Writes a 1080x1920 JPG with the title in large clean text, centred inside the middle
    1080x1440 of the frame (y 240 to 1680), which is the part Instagram's profile grid (3:4)
    keeps. A soft dark gradient sits behind the text for contrast. No boxes, no badges.
  - Writes a grid preview next to it, named *_grid.jpg: that centre crop scaled to 360x480.
  - Checks: at most 5 title words, and the text box inside the grid-safe area (also inside the
    readable x 120 to 960). Exit 1 if either fails.

--font takes a TTF or OTF file. Without it the script uses Pillow's built-in font and warns.
Needs ffmpeg, numpy and Pillow (10 or newer). Exit 0 on success, 1 on any failure.
"""
import argparse
import io
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
GRID_Y0, GRID_Y1 = 240, 1680     # the centre 1080x1440 that the 3:4 grid keeps
SAFE_X0, SAFE_X1 = 120, 960      # readable area, same as the style skill
MAX_WORDS = 5
BLACK_MEAN = 16                  # mean brightness (0 to 255) under this counts as near-black
MIN_PX, MAX_PX = 56, 170


def die(msg):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def run(cmd, binary=False):
    try:
        return subprocess.run(cmd, capture_output=True)
    except FileNotFoundError:
        die(f"{cmd[0]} not found. Install ffmpeg first.")


def duration(path):
    p = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path])
    try:
        return float(p.stdout.decode().strip())
    except ValueError:
        die(f"ffprobe could not read {path}")


def laplacian_var(g):
    g = g.astype(np.float32)
    lap = g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:] - 4 * g[1:-1, 1:-1]
    return float(lap.var())


def pick_frame(video, dur):
    """Sample every 0.5 s, return (time, score) of the sharpest non-black frame."""
    gw, gh = 270, 480
    p = run(["ffmpeg", "-v", "error", "-i", video, "-an", "-vf", f"fps=2,scale={gw}:{gh},format=gray",
             "-f", "rawvideo", "-"])
    if p.returncode != 0:
        die("ffmpeg could not read the video: " + p.stderr.decode()[-300:])
    n = len(p.stdout) // (gw * gh)
    if n == 0:
        die("no frames could be read from the video")
    frames = np.frombuffer(p.stdout[: n * gw * gh], dtype=np.uint8).reshape(n, gh, gw)
    best = None
    for i in range(n):
        if frames[i].mean() < BLACK_MEAN:
            continue
        s = laplacian_var(frames[i])
        if best is None or s > best[1]:
            best = (i * 0.5, s)
    if best is None:
        die("every sampled frame is near-black, so there is no frame to use (try --at)")
    return best


def grab(video, t):
    vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}"
    p = run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", video, "-frames:v", "1", "-vf", vf,
             "-f", "image2pipe", "-vcodec", "png", "-"])
    if p.returncode != 0 or not p.stdout:
        die(f"could not read a frame at {t:.2f} s: " + p.stderr.decode()[-300:])
    return Image.open(io.BytesIO(p.stdout)).convert("RGB")


def load_font(path, px):
    if path:
        try:
            return ImageFont.truetype(path, px)
        except OSError:
            die(f"cannot open the font {path}")
    try:
        return ImageFont.load_default(size=px)
    except TypeError:
        die("this Pillow is too old for its built-in font at a set size; install Pillow 10.1 or newer, or pass --font")


def layouts(words):
    """One line, then every two-line split."""
    out = [[" ".join(words)]]
    for i in range(1, len(words)):
        out.append([" ".join(words[:i]), " ".join(words[i:])])
    return out


def fit(draw, words, font_path):
    """The largest size where the title sits inside the safe width, as few lines as fit."""
    max_w = SAFE_X1 - SAFE_X0
    for px in range(MAX_PX, MIN_PX - 1, -4):
        font = load_font(font_path, px)
        best = None
        for lines in layouts(words):
            widths = [draw.textbbox((0, 0), l, font=font)[2] for l in lines]
            if max(widths) <= max_w:
                score = (len(lines), max(widths))
                if best is None or score < best[0]:
                    best = (score, lines)
        if best:
            return font, px, best[1]
    return None, None, None


def main():
    ap = argparse.ArgumentParser(description="Make the Reel cover and its grid preview.")
    ap.add_argument("--video", required=True)
    ap.add_argument("--title", required=True, help="3 to 5 words")
    ap.add_argument("--out", required=True, help="cover JPG; the grid preview is saved beside it as *_grid.jpg")
    ap.add_argument("--at", type=float, help="use the frame at this second instead of picking one")
    ap.add_argument("--font", help="TTF or OTF file for the title")
    a = ap.parse_args()

    if not os.path.isfile(a.video):
        die(f"video not found: {a.video}")
    words = a.title.split()
    if not words:
        die("the title is empty")
    if len(words) > MAX_WORDS:
        die(f"the title has {len(words)} words: use {MAX_WORDS} or fewer")
    if len(words) < 3:
        print("Note: titles work best at 3 to 5 words.", file=sys.stderr)
    if a.font and not os.path.isfile(a.font):
        die(f"font file not found: {a.font}")
    if not a.font:
        print("WARNING: no --font given, using Pillow's built-in font. Pass --font PATH for a cleaner title.", file=sys.stderr)

    dur = duration(a.video)
    if a.at is not None:
        if not 0 <= a.at < dur:
            die(f"--at {a.at} is outside the video (0 to {dur:.1f} s)")
        t, score = a.at, None
    else:
        t, score = pick_frame(a.video, dur)
    img = grab(a.video, t)
    if np.asarray(img.convert("L")).mean() < BLACK_MEAN:
        die(f"the frame at {t:.1f} s is near-black; pick another with --at")

    # Dark gradient: clear at y 900, building to 72% black by the bottom of the grid area.
    ys = np.arange(H, dtype=np.float32)
    alpha = np.clip((ys - 900) / (GRID_Y1 - 900), 0, 1) ** 1.5 * 0.72
    shade = Image.fromarray((np.repeat(alpha[:, None], W, axis=1) * 255).astype(np.uint8), "L")
    img = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), img, shade)

    draw = ImageDraw.Draw(img)
    font, px, lines = fit(draw, words, a.font)
    if font is None:
        die("the title does not fit inside the safe width even at the smallest size; shorten it")

    line_h = int(px * 1.18)
    block_h = line_h * len(lines)
    bottom = GRID_Y1 - 150                      # sits low in the grid area, clear of the very edge
    top = bottom - block_h
    boxes = []
    for i, line in enumerate(lines):
        l, tp, r, b = draw.textbbox((0, 0), line, font=font)
        x = (W - (r - l)) // 2 - l
        y = top + i * line_h - tp
        draw.text((x + 3, y + 4), line, font=font, fill=(0, 0, 0))   # soft drop shadow for contrast
        draw.text((x, y), line, font=font, fill=(255, 255, 255))
        boxes.append((x + l, y + tp, x + r, y + b))
    x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
    x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)

    problems = []
    if x0 < SAFE_X0 or x1 > SAFE_X1:
        problems.append(f"text x {x0} to {x1} is outside the readable area {SAFE_X0} to {SAFE_X1}")
    if y0 < GRID_Y0 or y1 > GRID_Y1:
        problems.append(f"text y {y0} to {y1} is outside the grid-safe area {GRID_Y0} to {GRID_Y1}")
    if problems:
        die("; ".join(problems))

    out = os.path.abspath(a.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    stem, _ = os.path.splitext(out)
    grid_path = stem + "_grid.jpg"
    img.save(out, "JPEG", quality=95)
    img.crop((0, GRID_Y0, W, GRID_Y1)).resize((360, 480), Image.LANCZOS).save(grid_path, "JPEG", quality=92)

    when = f"{t:.1f} s" + (f" (sharpness {score:.0f})" if score is not None else " (from --at)")
    print(f"Frame: {when}")
    print(f"Title: {len(words)} words, {len(lines)} line(s), {px} px, text box x {x0}-{x1}, y {y0}-{y1}")
    print(f"Wrote {out} (1080x1920)")
    print(f"Wrote {grid_path} (360x480)")


if __name__ == "__main__":
    main()
