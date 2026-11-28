#!/usr/bin/env python3
"""Put one music bed under the voice, then check the result.

    mix_music.py mix --video IN.mp4 --music TRACK --out OUT.mp4
    mix_music.py mix --video IN.mp4 --music A.mp3 --music2 B.mp3 --switch-at 20 --out OUT.mp4 --start 3 --music-db -18
    mix_music.py audit OUT.mp4 [--reference IN.mp4] [--start 3]

What mix does:
  - The music starts after the hook (--start, default 3.0 s), fades in over 0.5 s and fades out
    over the last 1.5 s of the video. It is trimmed, or looped, to fit the video length.
  - The music is ducked under speech with ffmpeg's sidechaincompress, keyed on the voice, so
    the voice always stays on top.
  - An optional second track (--music2) takes over at --switch-at seconds with a 1 s crossfade.
  - The final mix is normalised to about -14 LUFS integrated with a true peak of -1 dBTP or
    lower (loudnorm, two passes).
  - The video stream is copied, never re-encoded. Only the audio is made new.

What audit does: measures integrated loudness and true peak of the finished file, checks it is
not louder than the target, and checks the music does not bury the voice (the level after the
music starts must not be more than 3 LU above the level of the voice alone before it starts;
with --reference, the voice-only original is used to measure what the music added).

Needs ffmpeg and ffprobe. Standard library only. Exit 0 on success, 1 on any failure.
"""
import argparse
import json
import math
import os
import re
import subprocess
import sys

TARGET_LUFS = -14.0
TARGET_TP = -1.0          # the limit the audit enforces
MIX_TP = -1.5             # what loudnorm aims for, so the encoded file stays under the limit
LOUDNESS_TOLERANCE = 1.5  # LU either side of target
MAX_MUSIC_ADD_LU = 3.0    # the music may raise the level by at most this much over the bare voice
FADE_IN = 0.5
FADE_OUT = 1.5
CROSSFADE = 1.0


def die(msg):
    print(f"ERROR: {msg}", file=sys.stderr)
    sys.exit(1)


def run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True)
    except FileNotFoundError:
        die(f"{cmd[0]} not found. Install ffmpeg and ffprobe first.")


def probe(path):
    if not os.path.isfile(path):
        die(f"file not found: {path}")
    p = run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type",
             "-of", "json", path])
    if p.returncode != 0:
        die(f"ffprobe could not read {path}: {p.stderr.strip()[-200:]}")
    info = json.loads(p.stdout)
    kinds = [s.get("codec_type") for s in info.get("streams", [])]
    try:
        dur = float(info["format"]["duration"])
    except (KeyError, ValueError):
        die(f"no duration found in {path}")
    return dur, kinds


def music_chain(label_in, label_out, seg_dur, gain_db, fade_in, fade_out, delay):
    """Trim or loop one track to seg_dur seconds, set its level, fade it, and delay it."""
    parts = [
        f"[{label_in}]aresample=48000,aformat=channel_layouts=stereo",
        f"aloop=loop=-1:size=2147483647",
        f"atrim=0:{seg_dur:.3f}",
        "asetpts=PTS-STARTPTS",
        f"volume={gain_db}dB",
    ]
    if fade_in > 0:
        parts.append(f"afade=t=in:st=0:d={fade_in:.3f}")
    if fade_out > 0:
        parts.append(f"afade=t=out:st={max(seg_dur - fade_out, 0):.3f}:d={fade_out:.3f}")
    if delay > 0:
        ms = int(round(delay * 1000))
        parts.append(f"adelay={ms}|{ms}")
    return ",".join(parts) + f"[{label_out}]"


def build_graph(dur, start, music_db, has_second, switch_at):
    g = []
    g.append("[0:a]aresample=48000,aformat=channel_layouts=stereo,asplit=2[vkey][vmix]")
    seg = dur - start
    if not has_second:
        g.append(music_chain("1:a", "bed", seg, music_db, FADE_IN, FADE_OUT, start))
    else:
        rel = switch_at - start               # switch time measured from where the music starts
        # Track 1 plays until the switch point and fades out over the crossfade.
        g.append(music_chain("1:a", "m1", rel + CROSSFADE, music_db, FADE_IN, CROSSFADE, start))
        # Track 2 fades in over the crossfade and runs to the end, with the closing fade.
        g.append(music_chain("2:a", "m2", dur - switch_at, music_db, CROSSFADE, FADE_OUT, switch_at))
        g.append("[m1][m2]amix=inputs=2:duration=longest:normalize=0[bed]")
    # Duck the bed under the voice. The voice is the key, so the bed drops whenever someone speaks.
    g.append("[bed][vkey]sidechaincompress=threshold=0.02:ratio=10:attack=15:release=350:makeup=1[ducked]")
    g.append("[vmix][ducked]amix=inputs=2:duration=first:normalize=0[premix]")
    return ";".join(g)


def measure_pass(inputs, graph, dur):
    fg = graph + f";[premix]loudnorm=I={TARGET_LUFS}:TP={MIX_TP}:LRA=11:print_format=json[out]"
    p = run(["ffmpeg", "-hide_banner", "-nostats", "-y", *inputs, "-filter_complex", fg,
             "-map", "[out]", "-t", f"{dur:.3f}", "-f", "null", "-"])
    if p.returncode != 0:
        die("ffmpeg failed while measuring loudness:\n" + p.stderr.strip()[-600:])
    blocks = re.findall(r"\{[^{}]*\}", p.stderr, re.S)
    if not blocks:
        die("could not read the loudness measurement from ffmpeg")
    m = json.loads(blocks[-1])
    for k in ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset"):
        if m.get(k) in (None, "-inf", "inf"):
            die("the mix has no measurable loudness (is the video's audio silent?)")
    return m


def cmd_mix(a):
    dur, kinds = probe(a.video)
    if "video" not in kinds:
        die(f"{a.video} has no video stream")
    if "audio" not in kinds:
        die(f"{a.video} has no audio, so there is no voice to put music under")
    if a.start < 0 or a.start >= dur - 2:
        die(f"--start {a.start} leaves no room for music in a {dur:.1f} s video")
    for t in (a.music, a.music2):
        if t:
            _, k = probe(t)
            if "audio" not in k:
                die(f"{t} has no audio stream")
    if bool(a.music2) != (a.switch_at is not None):
        die("--music2 and --switch-at go together: give both or neither")
    if a.music2 and not (a.start + 2 <= a.switch_at <= dur - 2):
        die(f"--switch-at {a.switch_at} must sit between {a.start + 2:.1f} and {dur - 2:.1f} seconds")
    if a.music_db > 0:
        die("--music-db should be negative (the bed sits under the voice)")

    inputs = ["-i", a.video, "-i", a.music]
    if a.music2:
        inputs += ["-i", a.music2]
    graph = build_graph(dur, a.start, a.music_db, bool(a.music2), a.switch_at)

    m = measure_pass(inputs, graph, dur)
    ln = (f"loudnorm=I={TARGET_LUFS}:TP={MIX_TP}:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}"
          f":measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}"
          ":linear=true:print_format=summary")
    fg = graph + f";[premix]{ln},aresample=48000[out]"
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-y", *inputs, "-filter_complex", fg,
           "-map", "0:v:0", "-map", "[out]", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k",
           "-ar", "48000", "-t", f"{dur:.3f}", "-movflags", "+faststart", a.out]
    p = run(cmd)
    if p.returncode != 0 or not os.path.isfile(a.out):
        die("ffmpeg failed while mixing:\n" + p.stderr.strip()[-600:])
    print(f"Wrote {a.out}")
    print(f"Music from {a.start:.1f} s, bed {a.music_db} dB before ducking"
          + (f", second track at {a.switch_at:.1f} s" if a.music2 else "") + ".")
    print("Next: mix_music.py audit " + a.out + " --reference " + a.video)


def ebur(path, ss=None, t=None):
    """Return (integrated LUFS, true peak dBTP) for a file or a window of it. None when silent."""
    pre = []
    if ss is not None:
        pre += ["-ss", f"{ss:.3f}"]
    if t is not None:
        pre += ["-t", f"{t:.3f}"]
    p = run(["ffmpeg", "-hide_banner", "-nostats", *pre, "-i", path, "-vn",
             "-af", "ebur128=peak=true", "-f", "null", "-"])
    if p.returncode != 0:
        die(f"ffmpeg could not measure {path}:\n" + p.stderr.strip()[-400:])
    tail = p.stderr[p.stderr.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+|-?inf)\s+LUFS", tail)
    pk = re.search(r"Peak:\s+(-?[\d.]+|-?inf)\s+dBFS", tail)
    if not i:
        die(f"could not read loudness from {path}")
    def num(x):
        return None if x is None or "inf" in x.group(1) else float(x.group(1))
    return num(i), num(pk)


def cmd_audit(a):
    dur, kinds = probe(a.file)
    if "audio" not in kinds:
        die(f"{a.file} has no audio")
    lufs, tp = ebur(a.file)
    fails = []
    print(f"Integrated loudness: {lufs:.1f} LUFS (target {TARGET_LUFS:.0f}, allowed {TARGET_LUFS - LOUDNESS_TOLERANCE:.1f} to {TARGET_LUFS + LOUDNESS_TOLERANCE:.1f})")
    print(f"True peak: {tp:.1f} dBTP (limit {TARGET_TP:.0f})")
    if lufs > TARGET_LUFS + LOUDNESS_TOLERANCE:
        fails.append(f"too loud: {lufs:.1f} LUFS is above {TARGET_LUFS + LOUDNESS_TOLERANCE:.1f}")
    if lufs < TARGET_LUFS - LOUDNESS_TOLERANCE:
        fails.append(f"too quiet: {lufs:.1f} LUFS is below {TARGET_LUFS - LOUDNESS_TOLERANCE:.1f}")
    if tp > TARGET_TP:
        fails.append(f"true peak {tp:.1f} dBTP is above {TARGET_TP:.0f}")

    # Does the music bury the voice? Compare the voice alone (before the music starts) with after.
    if a.start >= 0.8 and dur - a.start >= 1.0:
        pre, _ = ebur(a.file, 0, a.start)
        post, _ = ebur(a.file, a.start, dur - a.start)
        if pre is None or post is None:
            print("Voice vs music: skipped (a window was silent)")
        elif a.reference:
            rdur, rk = probe(a.reference)
            if "audio" not in rk:
                die(f"{a.reference} has no audio")
            rpre, _ = ebur(a.reference, 0, a.start)
            rpost, _ = ebur(a.reference, a.start, rdur - a.start)
            if rpre is None or rpost is None:
                print("Voice vs music: skipped (the reference window was silent)")
            else:
                gain = pre - rpre                  # what the mix did to the bare voice
                added = (post - rpost) - gain      # extra level after the music starts
                print(f"Music added {added:+.1f} LU over the bare voice (limit +{MAX_MUSIC_ADD_LU:.1f})")
                if added > MAX_MUSIC_ADD_LU:
                    fails.append(f"the music raises the level by {added:.1f} LU, so it is burying the voice")
        else:
            added = post - pre
            print(f"Level after the music starts is {added:+.1f} LU against before (limit +{MAX_MUSIC_ADD_LU:.1f})")
            if added > MAX_MUSIC_ADD_LU:
                fails.append(f"the level after the music starts is {added:.1f} LU above the bare voice")
    else:
        print("Voice vs music: skipped (the hook is too short to compare)")

    if fails:
        print("\nFAIL")
        for f in fails:
            print("  - " + f)
        print("Fix at the cause (lower --music-db, change the track), mix again and re-audit.")
        sys.exit(1)
    print("\nPASS (checked by measurement; listening is still PENDING until a person has heard it)")


def main():
    ap = argparse.ArgumentParser(description="Music bed under the voice, and its audit.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("mix", help="mix a music bed under the video's voice")
    m.add_argument("--video", required=True)
    m.add_argument("--music", required=True, help="your own licensed track")
    m.add_argument("--music2", help="optional second track")
    m.add_argument("--switch-at", type=float, help="seconds into the video where track 2 takes over")
    m.add_argument("--out", required=True)
    m.add_argument("--start", type=float, default=3.0, help="seconds where the music starts (after the hook)")
    m.add_argument("--music-db", type=float, default=-18.0, help="bed level before ducking, in dB")
    m.set_defaults(fn=cmd_mix)
    u = sub.add_parser("audit", help="measure the finished file")
    u.add_argument("file")
    u.add_argument("--reference", help="the voice-only video the mix was made from")
    u.add_argument("--start", type=float, default=3.0, help="seconds where the music starts")
    u.set_defaults(fn=cmd_audit)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
