#!/usr/bin/env bash
# End-to-end test of the music, hook-opening and cover skills with tiny synthetic media.
# music: mix (one track, then two) and audit must pass; a too-quiet file must fail the audit.
# hook-opening: a good hook.json must pass, a bad one must exit non-zero.
# cover: the cover (the hook text frame) must be 1080x1920 and the grid preview 360x480; a second outside
# the hook, hook text above the grid crop and a missing hook file must each be refused.
# Needs ffmpeg, ffprobe, numpy, scipy and Pillow (10 or newer). Uses .venv/bin/python if it exists,
# or $AVE_VENV/bin/python, else python3.
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SK="$REPO/.claude/skills"
if [ -x "$REPO/.venv/bin/python" ]; then PY="$REPO/.venv/bin/python"
elif [ -n "${AVE_VENV:-}" ] && [ -x "$AVE_VENV/bin/python" ]; then PY="$AVE_VENV/bin/python"
else PY="python3"; fi
"$PY" -c "import numpy, scipy, PIL" 2>/dev/null || { echo "FAIL: $PY needs numpy, scipy and Pillow (pip install -r requirements.txt)"; exit 1; }

WORK="$(mktemp -d "${TMPDIR:-/tmp}/ave-newskills.XXXXXX")"
# Temp files are small. Clean up with trash when it exists (macOS), else with Python.
cleanup() {
  if command -v trash >/dev/null 2>&1; then trash "$WORK" 2>/dev/null || true
  else "$PY" -c "import shutil,sys; shutil.rmtree(sys.argv[1], ignore_errors=True)" "$WORK"; fi
}
trap cleanup EXIT

step() { printf '\n== %s\n' "$*"; }
expect_fail() {   # run a command that must exit non-zero
  local label="$1"; shift
  if "$@" >"$WORK/expect_fail.log" 2>&1; then
    echo "FAIL: '$label' should have been refused but succeeded"; tail -10 "$WORK/expect_fail.log"; exit 1
  fi
  echo "ok: '$label' was refused"; tail -2 "$WORK/expect_fail.log" | sed 's/^/    /'
}
dims() { ffprobe -v error -select_streams v:0 -show_entries stream=width,height -of csv=s=x:p=0 "$1"; }

step "make a 10 s 1080x1920 picture with a bursty voice, and a 30 s music tone"
# Voice: 220 Hz with a harmonic, on for 0.8 s and off for 0.4 s, speech-like level.
ffmpeg -y -v error -f lavfi -i "testsrc2=s=1080x1920:r=30:d=10" \
  -f lavfi -i "aevalsrc=exprs='(0.25*sin(2*PI*220*t)+0.10*sin(2*PI*660*t))*lt(mod(t\,1.2)\,0.8)':s=48000:d=10" \
  -ac 2 -c:v libx264 -preset ultrafast -pix_fmt yuv420p -c:a aac -b:a 192k -shortest "$WORK/voice.mp4"
ffmpeg -y -v error -f lavfi -i "aevalsrc=exprs='0.3*sin(2*PI*330*t)+0.15*sin(2*PI*495*t)':s=48000:d=30" -ac 2 "$WORK/music.wav"
ffmpeg -y -v error -f lavfi -i "aevalsrc=exprs='0.3*sin(2*PI*392*t)+0.15*sin(2*PI*588*t)':s=48000:d=30" -ac 2 "$WORK/music2.wav"

step "music: mix one track, audit against the reference"
"$PY" "$SK/music/scripts/mix_music.py" mix --video "$WORK/voice.mp4" --music "$WORK/music.wav" --out "$WORK/mixed.mp4" --start 3 --music-db -18
test -s "$WORK/mixed.mp4"
"$PY" "$SK/music/scripts/mix_music.py" audit "$WORK/mixed.mp4" --reference "$WORK/voice.mp4"
"$PY" "$SK/music/scripts/mix_music.py" audit "$WORK/mixed.mp4"
test "$(dims "$WORK/mixed.mp4")" = "1080x1920"
V1="$(ffmpeg -v error -i "$WORK/voice.mp4" -map 0:v -c copy -f md5 -)"
V2="$(ffmpeg -v error -i "$WORK/mixed.mp4" -map 0:v -c copy -f md5 -)"
test "$V1" = "$V2" && echo "ok: video stream is identical (copied, not re-encoded)"

step "music: two tracks with a crossfade"
"$PY" "$SK/music/scripts/mix_music.py" mix --video "$WORK/voice.mp4" --music "$WORK/music.wav" --music2 "$WORK/music2.wav" --switch-at 6 --out "$WORK/mixed2.mp4"
"$PY" "$SK/music/scripts/mix_music.py" audit "$WORK/mixed2.mp4" --reference "$WORK/voice.mp4"

step "music: bad input is refused, and a mix that is far too quiet fails the audit"
expect_fail "music2 without switch-at" "$PY" "$SK/music/scripts/mix_music.py" mix --video "$WORK/voice.mp4" --music "$WORK/music.wav" --music2 "$WORK/music2.wav" --out "$WORK/x.mp4"
expect_fail "missing music file" "$PY" "$SK/music/scripts/mix_music.py" mix --video "$WORK/voice.mp4" --music "$WORK/nope.mp3" --out "$WORK/x.mp4"
ffmpeg -y -v error -i "$WORK/mixed.mp4" -c:v copy -af "volume=-12dB" "$WORK/quiet.mp4"
expect_fail "audit of a mix 12 dB too quiet" "$PY" "$SK/music/scripts/mix_music.py" audit "$WORK/quiet.mp4"

step "hook-opening: one passing and one failing hook"
cat > "$WORK/hook_ok.json" <<'JSON'
{"lines": ["STOP DOING THIS", "IN CLAUDE"], "highlight": ["STOP"], "enter_frames": 12, "key_word_frame": 20, "fps": 30, "x_min": 120, "x_max": 960}
JSON
cat > "$WORK/hook_bad.json" <<'JSON'
{"lines": ["ONE", "TWO", "THREE FOUR FIVE SIX"], "highlight": ["MISSING"], "enter_frames": 45, "key_word_frame": 200, "fps": 30, "x_min": 40, "x_max": 1040}
JSON
"$PY" "$SK/hook-opening/scripts/hook_check.py" "$WORK/hook_ok.json"
expect_fail "a hook with 3 lines, 7 words, bad highlight, slow move, late key word and edge text" "$PY" "$SK/hook-opening/scripts/hook_check.py" "$WORK/hook_bad.json"

step "cover: the hook text frame, checked against the grid crop"
"$PY" "$SK/cover/scripts/make_cover.py" --video "$WORK/voice.mp4" --hook "$WORK/hook_ok.json" --out "$WORK/cover.jpg"
test "$(dims "$WORK/cover.jpg")" = "1080x1920"
test "$(dims "$WORK/cover_grid.jpg")" = "360x480"
echo "ok: cover 1080x1920, grid preview 360x480"
"$PY" "$SK/cover/scripts/make_cover.py" --video "$WORK/voice.mp4" --hook "$WORK/hook_ok.json" --out "$WORK/cover_at.jpg" --at 2
test "$(dims "$WORK/cover_at.jpg")" = "1080x1920"
expect_fail "a frame outside the hook" "$PY" "$SK/cover/scripts/make_cover.py" --video "$WORK/voice.mp4" --hook "$WORK/hook_ok.json" --out "$WORK/cover_bad.jpg" --at 6
cat > "$WORK/hook_high.json" <<'JSON'
{"lines": ["STOP DOING THIS", "IN CLAUDE"], "highlight": ["STOP"], "enter_frames": 12, "key_word_frame": 20, "fps": 30, "x_min": 120, "x_max": 960, "y_min": 100, "y_max": 340}
JSON
expect_fail "hook text above the grid crop" "$PY" "$SK/cover/scripts/make_cover.py" --video "$WORK/voice.mp4" --hook "$WORK/hook_high.json" --out "$WORK/cover_bad.jpg"
expect_fail "no hook file given" "$PY" "$SK/cover/scripts/make_cover.py" --video "$WORK/voice.mp4" --out "$WORK/cover_bad.jpg"

printf '\nALL NEW-SKILL TESTS PASSED\n'
