#!/usr/bin/env python3
"""Check a graphics coverage map against the pacing rules.

    check_coverage.py COVERAGE.json [--style clean|split|cinematic] [--hook-rows 1]

COVERAGE.json is a list of rows, one per script line, in order:
    [{"row": 1, "line": "Stop doing this.", "mode": "IN_BIG",
      "startSec": 0.0, "endSec": 2.5}, ...]
mode is one of IN_BIG, IN_SMALL, OUT, FULL, NONE. startSec and endSec are
optional; without them FULL length and seconds per mode cannot be checked.

Modes: IN_* keep the presenter on screen with graphics in or around the
frame, OUT is graphics only, FULL is a full-frame graphic, NONE has no
graphic.

The style comes from --style, else from my-style.json in the current folder,
else cinematic. Modes and limits for each style are in
../references/styles.json. A mode the style does not use is a hard fail.

clean: FULL and NONE only, the hook on FULL, no length limit.
split: IN_BIG, FULL and NONE, the hook on IN_BIG. A stretch of IN_BIG (NONE
rows count) lasts at most 10 s. FULL lasts at most 7 s, never two FULL rows
running, never on the hook or the row after it.

cinematic hard rules (exit 1 if broken):
  - row 1 is IN_BIG
  - the row after the hook is not FULL (--hook-rows sets how many rows
    make up the hook; default 1)
  - the same mode never runs three rows in a row (NONE excluded)
  - never two OUT rows in a row
  - a FULL row lasts at most 4 s and is never part of the hook
Warning only: OUT used 3 or 4 times is the target; other counts warn.

Why: a map that alternates modes keeps the picture changing without losing
the presenter; long full-frame graphics and runs of the same mode make the
video feel flat or hide the speaker. Prints rows and seconds per mode.
"""
import argparse
import json
import pathlib
import sys

MODES = ("IN_BIG", "IN_SMALL", "OUT", "FULL", "NONE")
STYLES = pathlib.Path(__file__).resolve().parent.parent / "references" / "styles.json"


def load_presets():
    return {p["id"]: p for p in json.loads(STYLES.read_text(encoding="utf-8"))["presets"]}


def check(rows, hook_rows=1, preset=None):
    preset = preset or load_presets()["cinematic"]
    limits, allowed, hook = preset["limits"], preset["modes"], preset["hookMode"]
    full_max = limits.get("fullMaxSeconds")
    same_max, out_max = limits.get("sameModeMaxRun"), limits.get("outMaxRun")
    full_run, split_max = limits.get("fullMaxRun"), limits.get("inBigRunMaxSeconds")
    fails, warns = [], []
    rows = sorted(rows, key=lambda r: r["row"])
    if not rows:
        return ["no rows"], [], {}
    for r in rows:
        if r["mode"] not in MODES:
            fails.append(f"row {r['row']}: unknown mode {r['mode']!r}")
        elif r["mode"] not in allowed:
            fails.append(f"row {r['row']}: {r['mode']} is not part of the {preset['name']} style "
                         f"(it uses {', '.join(allowed)}). Change the row, or pick another style")
    if rows[0]["mode"] != hook:
        fails.append(f"row {rows[0]['row']} (first) must be {hook}, is {rows[0]['mode']}")
    if hook != "FULL" and len(rows) > hook_rows and rows[hook_rows]["mode"] == "FULL":
        fails.append(f"row {rows[hook_rows]['row']} (after the hook) must not be FULL")
    if same_max:
        for i in range(same_max, len(rows)):
            m = rows[i]["mode"]
            if m != "NONE" and all(r["mode"] == m for r in rows[i - same_max:i]):
                fails.append(f"rows {rows[i-same_max]['row']}-{rows[i]['row']}: {m} three rows running")
    if out_max:
        for i in range(1, len(rows)):
            if rows[i]["mode"] == "OUT" and rows[i - 1]["mode"] == "OUT":
                fails.append(f"rows {rows[i-1]['row']}-{rows[i]['row']}: two OUT rows running")
    if full_run:
        # NONE has nothing of its own, so it does not separate two FULL rows.
        shown = [r for r in rows if r["mode"] != "NONE"]
        for p, q in zip(shown, shown[1:]):
            if p["mode"] == q["mode"] == "FULL":
                fails.append(f"rows {p['row']}-{q['row']}: two FULL rows running")
    for i, r in enumerate(rows):
        if r["mode"] != "FULL" or full_max is None:
            continue
        if i < hook_rows:
            fails.append(f"row {r['row']}: FULL on the hook")
        if r.get("startSec") is not None and r.get("endSec") is not None:
            d = float(r["endSec"]) - float(r["startSec"])
            if d > full_max + 1e-9:
                fails.append(f"row {r['row']}: FULL lasts {d:.1f}s (max {full_max:g}s)")
        else:
            warns.append(f"row {r['row']}: FULL has no startSec/endSec, length not checked")
    if split_max:
        # Every row between two FULL rows is split screen on screen, NONE rows included.
        run = []
        for r in rows + [{"mode": "FULL"}]:
            if r["mode"] != "FULL":
                run.append(r)
                continue
            if any(x["mode"] == "IN_BIG" for x in run):
                timed = [x for x in run if x.get("startSec") is not None and x.get("endSec") is not None]
                d = sum(float(x["endSec"]) - float(x["startSec"]) for x in timed)
                span = f"rows {run[0]['row']}-{run[-1]['row']}"
                if d > split_max + 1e-6:
                    fails.append(f"{span}: split screen lasts {d:.1f}s without a break "
                                 f"(max {split_max:g}s). Put a FULL row in between")
                elif len(timed) < len(run):
                    warns.append(f"{span}: missing startSec/endSec, split screen length not checked")
            run = []
    if limits.get("outTarget"):
        lo, hi = limits["outTarget"]
        outs = sum(r["mode"] == "OUT" for r in rows)
        if not lo <= outs <= hi:
            warns.append(f"OUT used {outs} time(s); target is {lo} to {hi}")
    stats = {m: {"rows": 0, "seconds": 0.0} for m in MODES}
    for r in rows:
        s = stats.get(r["mode"])
        if s is None:
            continue
        s["rows"] += 1
        if r.get("startSec") is not None and r.get("endSec") is not None:
            s["seconds"] += float(r["endSec"]) - float(r["startSec"])
    return fails, warns, stats


def main():
    ap = argparse.ArgumentParser(description="Enforce coverage-map pacing rules (exit 1 on hard failure).")
    ap.add_argument("coverage")
    ap.add_argument("--hook-rows", type=int, default=1)
    presets = load_presets()
    ap.add_argument("--style", choices=list(presets),
                    help="default: the style in my-style.json in this folder, else cinematic")
    a = ap.parse_args()
    style = a.style
    if not style:
        style = "cinematic"
        saved = pathlib.Path("my-style.json")
        if saved.exists():
            try:
                style = json.loads(saved.read_text(encoding="utf-8"))["style"]
                presets[style]
            except Exception as ex:  # noqa: BLE001
                print(f"could not read my-style.json ({ex}). Fix it, or pass --style "
                      f"{'|'.join(presets)}", file=sys.stderr)
                return 2
    try:
        rows = json.load(open(a.coverage))
        for r in rows:
            r["row"] = int(r["row"])
            r["mode"] = str(r["mode"]).upper()
    except Exception as ex:  # noqa: BLE001
        print(f"could not read coverage: {ex}", file=sys.stderr)
        return 2
    fails, warns, stats = check(rows, a.hook_rows, presets[style])
    if style != "cinematic":
        print(f"Style: {presets[style]['name']}")
    for m, s in stats.items():
        print(f"{m:9} {s['rows']:3} rows {s['seconds']:6.1f} s")
    for w in warns:
        print("WARN", w)
    for f in fails:
        print("FAIL", f)
    print("FAIL" if fails else "PASS")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
