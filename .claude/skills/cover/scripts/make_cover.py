#!/usr/bin/env python3
"""Make the Reel cover from the Reel itself: the frame where the hook text is fully on screen.

    make_cover.py --video final.mp4 --hook hook.json --out cover.jpg
    make_cover.py --video final.mp4 --hook hook.json --out cover.jpg --at 2.4

What it does:
  - Reads hook.json, the file the hook-opening skill writes:
      {"lines": ["STOP DOING THIS", "IN CLAUDE"], "highlight": ["STOP"], "enter_frames": 12,
       "key_word_frame": 20, "fps": 30, "x_min": 120, "x_max": 960}
    Optional "y_min" and "y_max" give the text's top and bottom edges in 1920-high pixels, as
    built. Without them the script works the box out the way HookText.tsx lays the text out.
  - Checks the hook text sits inside the middle 1080x1440 of the frame (y 240 to 1680), which
    is the part Instagram's profile grid (3:4) keeps, and inside the readable x 120 to 960.
  - Finds the text frames: after the text has moved into place and the key word has finished
    its pop, and before the hook ends at 3 seconds. Inside that window it scores every frame
    for sharpness (variance of a Laplacian), skips near-black frames and takes the sharpest.
    --at SEC uses that second instead; it has to be inside the same window.
  - Writes that frame, untouched, as a 1080x1920 JPG. Nothing is drawn on it.
  - Writes a grid preview next to it, named *_grid.jpg: the centre crop scaled to 360x480.

Needs ffmpeg, numpy and Pillow. Exit 0 on success, 1 on any failure.
"""
import argparse
import io
import json
import math
import os
import subprocess
import sys

import numpy as np
from PIL import Image

W, H = 1080, 1920
GRID_Y0, GRID_Y1 = 240, 1680     # the centre 1080x1440 that the 3:4 grid keeps
SAFE_X0, SAFE_X1 = 120, 960      # readable area, same as the style skill
HOOK_SECONDS = 3.0               # the hook text is on screen for the first 3 seconds
POP_SECONDS = 0.4                # the key word's pop has settled this long after it starts
END_MARGIN_SECONDS = 0.2         # stay clear of the hook's last frames
BLACK_MEAN = 16                  # mean brightness (0 to 255) under this counts as near-black
TEXT_TOP, TEXT_PX, TEXT_LINE = 520, 104, 1.15   # HookText.tsx: top edge, top font size, line height


def die(msg):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def run(cmd):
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


def load_hook(path):
    """Read hook.json and return (fps, enter_frames, key_word_frame, text box x0, y0, x1, y1)."""
    try:
        with open(path) as f:
            h = json.load(f)
    except (OSError, ValueError) as e:
        die(f"cannot read {path}: {e}")
    if not isinstance(h, dict):
        die("hook.json must be an object")
    lines = h.get("lines")
    if not isinstance(lines, list) or not 1 <= len(lines) <= 2 or not all(isinstance(x, str) and x.strip() for x in lines):
        die("hook.json: lines must be a list of 1 or 2 non-empty strings")
    try:
        fps = float(h.get("fps", 30))
        enter = float(h["enter_frames"])
        key = float(h["key_word_frame"])
        x0 = float(h["x_min"])
        x1 = float(h["x_max"])
    except (KeyError, TypeError, ValueError) as e:
        die(f"hook.json: missing or non-numeric field: {e}")
    if fps <= 0:
        die("hook.json: fps must be above 0")
    if ("y_min" in h) != ("y_max" in h):
        die("hook.json: give both y_min and y_max, or neither")
    if "y_min" in h:
        try:
            y0, y1 = float(h["y_min"]), float(h["y_max"])
        except (TypeError, ValueError):
            die("hook.json: y_min and y_max must be numbers")
    else:
        longest = max(len(x.strip()) for x in lines)
        px = min(TEXT_PX, math.floor((SAFE_X1 - SAFE_X0) / (longest * 0.62)))
        y0, y1 = TEXT_TOP, TEXT_TOP + math.ceil(len(lines) * px * TEXT_LINE)
    if x0 >= x1 or y0 >= y1:
        die(f"hook.json: the text box x {x0:g} to {x1:g}, y {y0:g} to {y1:g} is empty")
    return fps, enter, key, x0, y0, x1, y1


def text_window(fps, enter, key, dur):
    """First and last frame where the hook text is fully on screen."""
    last = round(HOOK_SECONDS * fps) - round(END_MARGIN_SECONDS * fps)
    first = max(round(enter), round(key) + round(POP_SECONDS * fps))
    if first > last:
        first = min(max(round(enter), 0), last)
    video_last = max(0, math.ceil(dur * fps) - 1)
    if first > video_last:
        die(f"the video is {dur:.1f} s long, shorter than the hook: the text is not fully on screen until {first / fps:.1f} s")
    return first, min(last, video_last)


def pick_frame(video, fps, first, last):
    """Score every frame from first to last, return (frame, score) of the sharpest non-black one."""
    gw, gh = 270, 480
    count = last - first + 1
    p = run(["ffmpeg", "-v", "error", "-ss", f"{first / fps:.4f}", "-i", video, "-an", "-frames:v", str(count),
             "-vf", f"fps={fps:g},scale={gw}:{gh},format=gray", "-f", "rawvideo", "-"])
    if p.returncode != 0:
        die("ffmpeg could not read the video: " + p.stderr.decode()[-300:])
    n = len(p.stdout) // (gw * gh)
    if n == 0:
        die("no frames could be read from the hook")
    frames = np.frombuffer(p.stdout[: n * gw * gh], dtype=np.uint8).reshape(n, gh, gw)
    best = None
    for i in range(n):
        if frames[i].mean() < BLACK_MEAN:
            continue
        s = laplacian_var(frames[i])
        if best is None or s > best[1]:
            best = (first + i, s)
    if best is None:
        die("every text frame is near-black, so there is no frame to use (try --at)")
    return best


def grab(video, t):
    vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}"
    p = run(["ffmpeg", "-v", "error", "-ss", f"{t:.4f}", "-i", video, "-frames:v", "1", "-vf", vf,
             "-f", "image2pipe", "-vcodec", "png", "-"])
    if p.returncode != 0 or not p.stdout:
        die(f"could not read a frame at {t:.2f} s: " + p.stderr.decode()[-300:])
    return Image.open(io.BytesIO(p.stdout)).convert("RGB")


def main():
    ap = argparse.ArgumentParser(description="Make the Reel cover from the hook text frame, with its grid preview.")
    ap.add_argument("--video", required=True)
    ap.add_argument("--hook", required=True, help="hook.json from the hook-opening skill")
    ap.add_argument("--out", required=True, help="cover JPG; the grid preview is saved beside it as *_grid.jpg")
    ap.add_argument("--at", type=float, help="use the frame at this second instead of picking one")
    a = ap.parse_args()

    if not os.path.isfile(a.video):
        die(f"video not found: {a.video}")
    if not os.path.isfile(a.hook):
        die(f"hook file not found: {a.hook}")
    fps, enter, key, x0, y0, x1, y1 = load_hook(a.hook)

    problems = []
    if x0 < SAFE_X0 or x1 > SAFE_X1:
        problems.append(f"hook text x {x0:g} to {x1:g} is outside the readable area {SAFE_X0} to {SAFE_X1}")
    if y0 < GRID_Y0 or y1 > GRID_Y1:
        problems.append(f"hook text y {y0:g} to {y1:g} is outside the grid-safe area {GRID_Y0} to {GRID_Y1}")
    if problems:
        die("; ".join(problems) + ". The profile grid would cut it off: move the text and render the hook again")

    dur = duration(a.video)
    first, last = text_window(fps, enter, key, dur)
    if a.at is not None:
        frame = round(a.at * fps)
        if not first <= frame <= last:
            die(f"--at {a.at:g} is outside the part of the hook where the text is fully on screen "
                f"({first / fps:.1f} to {last / fps:.1f} s)")
        score = None
    else:
        frame, score = pick_frame(a.video, fps, first, last)
    t = frame / fps
    img = grab(a.video, t)
    if np.asarray(img.convert("L")).mean() < BLACK_MEAN:
        die(f"the frame at {t:.2f} s is near-black; pick another with --at")

    out = os.path.abspath(a.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    stem, _ = os.path.splitext(out)
    grid_path = stem + "_grid.jpg"
    img.save(out, "JPEG", quality=95)
    img.crop((0, GRID_Y0, W, GRID_Y1)).resize((360, 480), Image.LANCZOS).save(grid_path, "JPEG", quality=92)

    how = f"sharpness {score:.0f}" if score is not None else "from --at"
    print(f"Frame: {t:.2f} s (frame {frame}, {how})")
    print(f"Hook text: x {x0:g}-{x1:g}, y {y0:g}-{y1:g}, inside the grid crop (y {GRID_Y0}-{GRID_Y1})")
    print(f"Wrote {out} (1080x1920)")
    print(f"Wrote {grid_path} (360x480)")


if __name__ == "__main__":
    main()
