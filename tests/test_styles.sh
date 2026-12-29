#!/usr/bin/env bash
# Tests for the three styles: check_coverage per style, my_style.py, adding your own sound (on a copy of the
# bank), the examples page and the skill count. Needs ffmpeg, numpy and scipy.
# Uses .venv/bin/python if it exists, or $AVE_VENV/bin/python, else python3.
set -u
export PYTHONDONTWRITEBYTECODE=1
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if [ -x "$ROOT/.venv/bin/python" ]; then PY="$ROOT/.venv/bin/python"
elif [ -n "${AVE_VENV:-}" ] && [ -x "$AVE_VENV/bin/python" ]; then PY="$AVE_VENV/bin/python"
else PY="python3"; fi
"$PY" -c "import numpy, scipy" 2>/dev/null || { echo "FAIL  $PY needs numpy and scipy (pip install -r requirements.txt)"; exit 1; }
STY="$ROOT/.claude/skills/style/scripts"
SFX="$ROOT/.claude/skills/sound-effects"
TMP="$(mktemp -d)"
cleanup() { command -v trash >/dev/null && trash "$TMP" 2>/dev/null; return 0; }
trap cleanup EXIT
FAILS=0
ok()   { echo "PASS  $1"; }
bad()  { echo "FAIL  $1"; FAILS=$((FAILS+1)); }
expect() { # name expected_rc cmd...
  local name="$1" want="$2"; shift 2
  "$@" >"$TMP/out.txt" 2>&1; local rc=$?
  if [ "$rc" = "$want" ]; then ok "$name (exit $rc)"; else bad "$name (exit $rc, wanted $want)"; sed 's/^/      /' "$TMP/out.txt" | tail -8; fi
}
says() { grep -qF -- "$1" "$TMP/out.txt" && ok "  says: $1" || { bad "  missing: $1"; sed 's/^/      /' "$TMP/out.txt" | tail -8; }; }
quiet_about() { grep -qF -- "$1" "$TMP/out.txt" && bad "  should not say: $1" || ok "  does not say: $1"; }

mkdir -p "$TMP/empty" "$TMP/proj"
cd "$TMP/empty" || exit 1

# coverage maps: "MODE:seconds" per row
cov() { # name row...
  local f="$TMP/$1.json"; shift
  "$PY" - "$f" "$@" <<'PYEOF'
import json, sys
rows, t = [], 0.0
for i, spec in enumerate(sys.argv[2:], 1):
    mode, sec = spec.split(":")
    rows.append({"row": i, "line": f"line {i}", "mode": mode, "startSec": round(t, 3), "endSec": round(t + float(sec), 3)})
    t += float(sec)
json.dump(rows, open(sys.argv[1], "w"))
PYEOF
}
cov clean_ok FULL:9 FULL:12 NONE:3 FULL:20 FULL:5
cov clean_bad FULL:3 IN_BIG:3
cov split_ok IN_BIG:3 IN_BIG:3 IN_BIG:4 FULL:7 IN_BIG:5 NONE:2 IN_BIG:3 FULL:2 IN_BIG:3
cov split_10_1 IN_BIG:5 NONE:2 IN_BIG:3.1 FULL:2 IN_BIG:3
cov split_twofull IN_BIG:3 IN_BIG:3 FULL:2 FULL:2 IN_BIG:3
cov split_nonefull IN_BIG:3 IN_BIG:3 FULL:2 NONE:1 FULL:2
cov split_longfull IN_BIG:3 IN_BIG:3 FULL:7.1
cov split_fullafterhook IN_BIG:3 FULL:2 IN_BIG:3
cov split_fullhook FULL:3 IN_BIG:3
cov split_mode IN_BIG:3 IN_SMALL:3
cov cine_ok IN_BIG:3 IN_SMALL:3 OUT:3 IN_BIG:3 IN_SMALL:3 FULL:3 IN_BIG:3 OUT:3 IN_SMALL:3 OUT:3 IN_BIG:3
cov cine_bad IN_BIG:3 IN_BIG:3 IN_BIG:3 FULL:5
CHK=("$PY" "$STY/check_coverage.py")

expect "clean passes (long FULL is fine)" 0 "${CHK[@]}" "$TMP/clean_ok.json" --style clean
quiet_about "OUT used"
expect "clean refuses a split row" 1 "${CHK[@]}" "$TMP/clean_bad.json" --style clean
says "IN_BIG is not part of the Clean and simple style"
expect "split passes (three IN_BIG running, FULL 7 s, run of 10 s)" 0 "${CHK[@]}" "$TMP/split_ok.json" --style split
expect "split fails a 10.1 s run" 1 "${CHK[@]}" "$TMP/split_10_1.json" --style split
says "split screen lasts 10.1s"
expect "split fails two FULL running" 1 "${CHK[@]}" "$TMP/split_twofull.json" --style split
says "two FULL rows running"
expect "split fails FULL, NONE, FULL" 1 "${CHK[@]}" "$TMP/split_nonefull.json" --style split
expect "split fails a 7.1 s FULL" 1 "${CHK[@]}" "$TMP/split_longfull.json" --style split
says "FULL lasts 7.1s (max 7s)"
expect "split fails FULL after the hook" 1 "${CHK[@]}" "$TMP/split_fullafterhook.json" --style split
says "(after the hook) must not be FULL"
expect "split fails FULL on the hook" 1 "${CHK[@]}" "$TMP/split_fullhook.json" --style split
says "FULL on the hook"
expect "split refuses a disallowed mode" 1 "${CHK[@]}" "$TMP/split_mode.json" --style split
says "IN_SMALL is not part of the Split screen style"
expect "cinematic passes" 0 "${CHK[@]}" "$TMP/cine_ok.json" --style cinematic
quiet_about "Style:"
expect "cinematic fails" 1 "${CHK[@]}" "$TMP/cine_bad.json" --style cinematic
says "three rows running"
says "FULL lasts 5.0s (max 4s)"
expect "no --style and no my-style.json means cinematic" 1 "${CHK[@]}" "$TMP/clean_ok.json"
says "(first) must be IN_BIG"

cd "$TMP/proj" || exit 1
MY=("$PY" "$STY/my_style.py")
expect "show with nothing saved" 3 "${MY[@]}" show
says "No style saved yet"
expect "change with nothing saved" 3 "${MY[@]}" change "captions bigger"
expect "clear with nothing saved" 3 "${MY[@]}" clear
expect "save an unknown id" 2 "${MY[@]}" save fancy
says "clean, split, cinematic"
[ ! -e my-style.json ] && ok "nothing written for an unknown id" || bad "wrote a file for an unknown id"
expect "save clean" 0 "${MY[@]}" save clean
expect "no --style uses my-style.json" 0 "${CHK[@]}" "$TMP/clean_ok.json"
says "Style: Clean and simple"
expect "--style beats my-style.json" 1 "${CHK[@]}" "$TMP/clean_ok.json" --style cinematic
expect "change" 0 "${MY[@]}" change "captions bigger"
expect "save the same id again" 0 "${MY[@]}" save clean
expect "show" 0 "${MY[@]}" show
says "Your style: Clean and simple. Your changes: captions bigger"
[ "$(wc -l < "$TMP/out.txt" | tr -d ' ')" = 1 ] && ok "show is one line" || bad "show is not one line"
"$PY" -c "import json,datetime; d=json.load(open('my-style.json')); assert d['style']=='clean' and d['name']=='Clean and simple' and d['changes']==['captions bigger']; datetime.date.fromisoformat(d['saved'])" \
  && ok "file has style, name, date and changes" || bad "file contents"
expect "change with empty text" 2 "${MY[@]}" change "  "
expect "save a different id" 0 "${MY[@]}" save split
grep -q "captions bigger" my-style.old.json && ok "old notes kept when the style changes" || bad "old notes lost"
expect "clear" 0 "${MY[@]}" clear
[ ! -e my-style.json ] && [ -e my-style.old.json ] && [ -e my-style.old-2.json ] && ok "clear renames and keeps the older one" || bad "clear"
echo '{not json' > my-style.json
cp my-style.json broken.copy
for c in "show" "save clean" "change bigger" "clear"; do
  # shellcheck disable=SC2086
  expect "broken file: $c" 2 "${MY[@]}" $c
done
cmp -s my-style.json broken.copy && ok "broken file left untouched" || bad "broken file was changed"
expect "check_coverage with a broken my-style.json" 2 "${CHK[@]}" "$TMP/clean_ok.json"

# adding your own sound, on a copy of the bank
mkdir -p "$TMP/bankcopy" "$TMP/proj/sounds"
cp -R "$SFX/bank/." "$TMP/bankcopy/"
# start from the shipped 45, whatever sounds of their own the user has added
"$PY" - "$TMP/bankcopy" <<'PYEOF'
import json, pathlib, sys
root = pathlib.Path(sys.argv[1]); d = json.loads((root / "bank.json").read_text())
for e in d["entries"]:
    if e.get("own"):
        (root / e["file"]).rename(root.parent / pathlib.Path(e["file"]).name)
d["entries"] = [e for e in d["entries"] if not e.get("own")]
(root / "bank.json").write_text(json.dumps(d, indent=1, ensure_ascii=False))
PYEOF
BANK=("$PY" "$SFX/scripts/bank.py" --bank "$TMP/bankcopy/bank.json")
before="$(shasum -a 256 "$SFX/bank/bank.json")"
ffmpeg -v error -y -f lavfi -i "sine=frequency=700:duration=0.2" "$TMP/proj/sounds/My Knock!.wav"
echo "not a sound" > "$TMP/proj/broken.wav"
expect "new lists the unadded file" 0 "${BANK[@]}" new "$TMP/proj/sounds"
says "1 not in the bank yet"
expect "add" 0 "${BANK[@]}" add "$TMP/proj/sounds/My Knock!.wav" --name "My knock" --type click --job "Something landing"
says "Added #900"
"$PY" - "$TMP/bankcopy" <<'PYEOF' && ok "entry has number 900, safe name, sha256 and own" || bad "new entry wrong"
import hashlib, json, pathlib, sys
root = pathlib.Path(sys.argv[1]); e = json.loads((root / "bank.json").read_text())["entries"]
x = e[-1]
assert len(e) == 46 and x["n"] == 900 and x["own"] is True and x["file"] == "sounds/900-my-knock.wav"
assert x["sha256"] == hashlib.sha256((root / x["file"]).read_bytes()).hexdigest()
PYEOF
expect "new is empty after adding" 0 "${BANK[@]}" new "$TMP/proj/sounds"
says "0 not in the bank yet"
cp "$TMP/bankcopy/bank.json" "$TMP/bank.after"
expect "add the same sound twice is refused" 1 "${BANK[@]}" add "$TMP/proj/sounds/My Knock!.wav" --name "Again" --type click --job "x"
says "Already in the bank as #900"
expect "add a broken file is refused" 1 "${BANK[@]}" add "$TMP/proj/broken.wav" --name "Broken" --type click --job "x"
expect "add a missing file is refused" 1 "${BANK[@]}" add "$TMP/proj/nope.wav" --name "Nope" --type click --job "x"
expect "add an unknown type is refused" 2 "${BANK[@]}" add "$TMP/proj/broken.wav" --name "B" --type boom --job "x"
cmp -s "$TMP/bankcopy/bank.json" "$TMP/bank.after" && ok "bank.json untouched after errors" || bad "bank.json changed on error"
[ "$(ls "$TMP/bankcopy/sounds" | wc -l | tr -d ' ')" = 46 ] && ok "no stray files copied" || bad "stray files in the bank"
ffmpeg -v error -y -f lavfi -i "sine=frequency=900:duration=0.2" "$TMP/proj/second.wav"
expect "second add" 0 "${BANK[@]}" add "$TMP/proj/second.wav" --name "Second" --type pop --job "x"
says "Added #901"
expect "verify after adding" 0 "${BANK[@]}" verify
says "47 entries checked, 0 problems"
expect "list after adding" 0 "${BANK[@]}" list
says "[YOURS]"
[ "$before" = "$(shasum -a 256 "$SFX/bank/bank.json")" ] && ok "the shipped bank is unchanged" || bad "shipped bank changed"

# captions never hang over a layout change
cat > "$TMP/w.json" <<'JSON'
[{"word":"eleven","start":0.5,"end":0.8},{"word":"of","start":0.8,"end":0.9},{"word":"them,","start":0.9,"end":1.0},{"word":"so","start":1.02,"end":1.2},{"word":"once","start":1.2,"end":1.5},{"word":"you","start":1.5,"end":1.7},{"word":"set.","start":1.7,"end":1.9}]
JSON
echo '{"segments": [[0, "IN_BIG"], [30, "FULL"]]}' > "$TMP/m.json"
expect "captions with a layout change" 0 "$PY" "$ROOT/.claude/skills/captions/scripts/make_captions.py" "$TMP/w.json" --out "$TMP/c.json" --modes "$TMP/m.json" --fps 30
"$PY" - "$TMP/c.json" <<'PYEOF' && ok "no caption stays at the old height after the change" || bad "a caption hangs over the layout change"
import json, sys
cues = json.load(open(sys.argv[1]))
shown = lambda f: [c for c in cues if c["start"] <= f / 30 < c["end"]]
assert shown(29) and shown(29)[0]["y"] == 962, shown(29)
assert all(c["y"] == 1489 for f in range(30, 57) for c in shown(f)), [shown(f) for f in range(30, 34)]
PYEOF
echo '{"segments": [[0, "IN_BIG"], [22, "FULL"]]}' > "$TMP/m2.json"
expect "a caption right across a change is reported" 0 "$PY" "$ROOT/.claude/skills/captions/scripts/make_captions.py" "$TMP/w.json" --out "$TMP/c2.json" --modes "$TMP/m2.json" --fps 30
says "LOOK"

# the examples page and the skill count
PAGE="$ROOT/examples/examples.html"
for f in clean.mp4 split.mp4 cinematic.mp4; do
  grep -q "src=\"$f\"" "$PAGE" && ok "examples page names $f" || bad "examples page is missing $f"
done
grep -qiE "https?://" "$PAGE" && bad "examples page has a web link" || ok "examples page has no web links"
"$PY" - "$ROOT" <<'PYEOF' && ok "names and lines match styles.json in the page and CLAUDE.md" || bad "style wording differs"
import html, json, pathlib, sys
r = pathlib.Path(sys.argv[1])
page = html.unescape((r / "examples/examples.html").read_text())
claude = (r / "CLAUDE.md").read_text()
for p in json.loads((r / ".claude/skills/style/references/styles.json").read_text())["presets"]:
    for text in (p["name"], p["oneLine"]):
        assert text in page and text in claude, text
PYEOF
n="$(find "$ROOT/.claude/skills" -name SKILL.md | wc -l | tr -d ' ')"
[ "$n" = 11 ] && ok "exactly 11 skills" || bad "$n SKILL.md files, wanted 11"

echo
if [ $FAILS = 0 ]; then echo "ALL STYLE TESTS PASSED"; exit 0; else echo "$FAILS FAILED"; exit 1; fi
