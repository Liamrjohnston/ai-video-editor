#!/usr/bin/env python3
"""Remember which style this project uses, in my-style.json in the current folder.

    my_style.py save clean|split|cinematic   pick a style
    my_style.py show                         say the saved style in one line (exit 3 if none)
    my_style.py change "captions bigger"     keep a lasting preference
    my_style.py clear                        forget it (the file is renamed, never deleted)

Exit 0 done, 2 something is wrong (nothing was changed), 3 no style saved yet.
"""
import datetime
import json
import os
import pathlib
import sys

STYLES = pathlib.Path(__file__).resolve().parent.parent / "references" / "styles.json"
SAVED = pathlib.Path("my-style.json")
NONE_YET = "No style saved yet"


class Broken(Exception):
    pass


def presets():
    return {p["id"]: p for p in json.loads(STYLES.read_text(encoding="utf-8"))["presets"]}


def load():
    """The saved style as a dict, or None if nothing is saved."""
    if not SAVED.exists():
        return None
    try:
        data = json.loads(SAVED.read_text(encoding="utf-8"))
        if data["style"] not in presets() or not isinstance(data.get("changes", []), list):
            raise ValueError("unknown style or bad list of changes")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as ex:
        raise Broken(f"my-style.json can't be read ({ex}). It has not been changed. "
                     "Fix it or rename it, then try again.") from ex
    data.setdefault("changes", [])
    return data


def write(data):
    tmp = SAVED.with_name(SAVED.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, SAVED)


def set_aside():
    """Rename my-style.json without ever writing over an older one."""
    target, n = SAVED.with_name("my-style.old.json"), 2
    while target.exists():
        target, n = SAVED.with_name(f"my-style.old-{n}.json"), n + 1
    os.rename(SAVED, target)
    return target.name


def save(style_id):
    all_styles = presets()
    if style_id not in all_styles:
        print(f"Unknown style {style_id!r}. Use one of: {', '.join(all_styles)}", file=sys.stderr)
        return 2
    old = load()
    changes = []
    if old and old["style"] == style_id:
        changes = old["changes"]
    elif old and old["changes"]:
        print(f"Your notes for the old style are kept in {set_aside()}.")
    name = all_styles[style_id]["name"]
    write({"style": style_id, "name": name, "saved": datetime.date.today().isoformat(), "changes": changes})
    print(f"Saved your style: {name}")
    return 0


def main(argv):
    cmd, args = (argv[0], argv[1:]) if argv else ("", [])
    if (cmd, len(args)) not in (("save", 1), ("show", 0), ("change", 1), ("clear", 0)):
        print(__doc__, file=sys.stderr)
        return 2
    if cmd == "save":
        return save(args[0])
    data = load()
    if data is None:
        print(NONE_YET)
        return 3
    if cmd == "show":
        line = f"Your style: {presets()[data['style']]['name']}"
        if data["changes"]:
            line += ". Your changes: " + "; ".join(str(c) for c in data["changes"])
        print(line)
    elif cmd == "change":
        text = " ".join(args[0].split())
        if not text:
            print("Say what to change, for example: my_style.py change \"captions bigger\"", file=sys.stderr)
            return 2
        data["changes"].append(text)
        write(data)
        print(f"Saved for every video from now on: {text}")
    else:
        print(f"Style cleared. The old one is kept in {set_aside()}.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Broken as ex:
        print(ex, file=sys.stderr)
        sys.exit(2)
