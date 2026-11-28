#!/usr/bin/env python3
"""Check the hook text plan for the first 3 seconds of a Reel.

    hook_check.py hook.json

hook.json:
  {"lines": ["STOP DOING THIS", "IN CLAUDE"], "highlight": ["STOP"], "enter_frames": 12,
   "key_word_frame": 20, "fps": 30, "x_min": 120, "x_max": 960}

Checks (every failure is printed; exit 1 if any fail, otherwise PASS and exit 0):
  - at most 2 lines
  - 3 to 5 words in total
  - every highlighted word appears in the lines (one or two highlights)
  - enter_frames is no more than one second (enter_frames <= fps)
  - key_word_frame sits inside the 3 second hook (0 to 3 * fps)
  - the text area stays inside the safe zone, x 120 to 960 of 1080
Standard library only.
"""
import json
import re
import sys

SAFE_MIN, SAFE_MAX = 120, 960


def words_of(text):
    return re.findall(r"[^\s]+", str(text))


def norm(w):
    return re.sub(r"^\W+|\W+$", "", w).lower()


def check(h):
    fails = []
    lines = h.get("lines")
    if not isinstance(lines, list) or not lines or not all(isinstance(x, str) and x.strip() for x in lines):
        return ["lines must be a list of 1 or 2 non-empty strings"]
    if len(lines) > 2:
        fails.append(f"{len(lines)} lines: use at most 2")
    words = [w for l in lines for w in words_of(l)]
    if not 3 <= len(words) <= 5:
        fails.append(f"{len(words)} words: use 3 to 5 words on screen")
    spoken = {norm(w) for w in words}
    hl = h.get("highlight", [])
    if not isinstance(hl, list):
        fails.append("highlight must be a list of words")
        hl = []
    if not hl:
        fails.append("highlight one or two words in the accent colour")
    if len(hl) > 2:
        fails.append(f"{len(hl)} highlighted words: use one or two")
    for w in hl:
        if norm(str(w)) not in spoken:
            fails.append(f"highlight '{w}' does not appear in the lines")
    try:
        fps = float(h.get("fps", 30))
        enter = float(h["enter_frames"])
        key = float(h["key_word_frame"])
        xmin = float(h["x_min"])
        xmax = float(h["x_max"])
    except (KeyError, TypeError, ValueError) as e:
        fails.append(f"missing or non-numeric field: {e}")
        return fails
    if fps <= 0:
        fails.append("fps must be above 0")
    if enter <= 0 or enter > fps:
        fails.append(f"enter_frames {enter:g} must be 1 to {fps:g}: the text moves into place within the first second")
    if not 0 <= key <= 3 * fps:
        fails.append(f"key_word_frame {key:g} must be 0 to {3 * fps:g} (inside the 3 second hook)")
    if xmin < SAFE_MIN or xmax > SAFE_MAX or xmin >= xmax:
        fails.append(f"x range {xmin:g} to {xmax:g} must sit inside {SAFE_MIN} to {SAFE_MAX}")
    return fails


def main():
    if len(sys.argv) != 2:
        print("usage: hook_check.py hook.json", file=sys.stderr)
        sys.exit(1)
    try:
        h = json.load(open(sys.argv[1]))
    except (OSError, ValueError) as e:
        print(f"FAIL: cannot read {sys.argv[1]}: {e}")
        sys.exit(1)
    if not isinstance(h, dict):
        print("FAIL: hook.json must be an object")
        sys.exit(1)
    fails = check(h)
    if fails:
        for f in fails:
            print("FAIL: " + f)
        sys.exit(1)
    print("PASS")


if __name__ == "__main__":
    main()
