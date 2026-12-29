#!/usr/bin/env python3
"""List the sound bank or prove it is intact.

The bank is the only source of sound effects. Every file is listed in bank.json with its sha256, and the mix
builder and auditor refuse anything that does not match. `verify` re-hashes every file so a swapped, edited or
missing file is caught before it can reach a mix. An optional banned.json next to bank.json (a list of bank
numbers or sha256 strings) removes sounds from use without deleting them.

  bank.py list [--type swoosh]
  bank.py verify
  bank.py new sounds/
  bank.py add FILE --name "Door knock" --type click --job "best job"

`add` puts your own sound in the bank (numbers 900 and up). `new` lists the files in a folder that are not in
the bank yet.
"""
import argparse
import json
import os
import pathlib
import re
import shutil
import sys
import tempfile

import sfxlib as S

OWN_FROM = 900


def add(bank, a) -> int:
    src = pathlib.Path(a.file)
    name, job = " ".join(a.name.split()), " ".join(a.job.split())
    if not name or not job:
        print("Give the sound a name and a job")
        return 1
    if not src.is_file():
        print(f"No such file: {src}")
        return 1
    try:
        clip = S.prepare_clip(src, S.ROLE_OF_TYPE[a.type])
        sha = S.sha256_file(src)
    except Exception as ex:  # noqa: BLE001
        print(f"Could not read {src.name} as a sound, so nothing was added: {ex}")
        return 1
    if sha in bank.by_sha:
        print(f"Already in the bank as #{bank.by_sha[sha]}: {bank.entries[bank.by_sha[sha]]['name']}")
        return 1

    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:40] or "sound"
    ext = re.sub(r"[^a-z0-9]", "", src.suffix.lower())[:5] or "wav"
    folder = bank.root / "sounds"
    n = OWN_FROM
    while n in bank.entries or (folder / f"{n}-{slug}.{ext}").exists():
        n += 1
    dest = folder / f"{n}-{slug}.{ext}"

    data = S.read_json(bank.path)
    data["entries"].append({
        "n": n, "name": name, "file": f"sounds/{dest.name}", "sha256": sha, "type": a.type,
        "audibleSec": round(clip["lengthSec"], 3), "description": f"Your own sound: {name}.",
        "bestJob": job, "own": True,
    })
    made, tmp = False, None
    try:
        folder.mkdir(exist_ok=True)
        shutil.copyfile(src, dest)
        made = True
        fd, tmp = tempfile.mkstemp(dir=bank.root, prefix="bank-", suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1, ensure_ascii=False)
        shutil.copymode(bank.path, tmp)
        os.replace(tmp, bank.path)
    except BaseException:
        # take back only what this run made; bank.json was never written to directly
        if tmp and os.path.exists(tmp):
            os.unlink(tmp)
        if made:
            dest.unlink(missing_ok=True)
        raise
    print(f"Added #{n} {name} ({a.type}, {clip['lengthSec']:.2f}s): {job}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bank", help="path to bank.json (default: ../bank/bank.json next to this script)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    ls = sub.add_parser("list", help="print every usable sound")
    ls.add_argument("--type", help="only this type (click, pop, press, swoosh, typing, riser, camera, sequence, blip, sweep, tonal, tick, other)")
    ls.add_argument("--all", action="store_true", help="include banned sounds (marked)")
    sub.add_parser("verify", help="re-hash every file; exit 1 on any mismatch or missing file")
    new = sub.add_parser("new", help="list the files in a folder that are not in the bank yet")
    new.add_argument("folder")
    ad = sub.add_parser("add", help="add your own sound to the bank")
    ad.add_argument("file")
    ad.add_argument("--name", required=True)
    ad.add_argument("--type", required=True, choices=sorted(S.ROLE_OF_TYPE))
    ad.add_argument("--job", required=True, help="the one thing this sound is best at")
    a = ap.parse_args(argv)
    bank = S.Bank(a.bank)

    if a.cmd == "add":
        return add(bank, a)
    if a.cmd == "new":
        folder = pathlib.Path(a.folder)
        files = sorted(p for p in folder.iterdir() if p.is_file() and not p.name.startswith(".")) if folder.is_dir() else []
        fresh = [p for p in files if S.sha256_file(p) not in bank.by_sha]
        for p in fresh:
            print(p)
        print(f"{len(fresh)} not in the bank yet")
        return 0

    if a.cmd == "list":
        rows = 0
        for n in sorted(bank.entries):
            e = bank.entries[n]
            banned = bank.is_banned(n)
            if banned and not a.all:
                continue
            if a.type and e.get("type") != a.type:
                continue
            rows += 1
            print(f"#{n:<4d} {e.get('type', '?'):9s} {e.get('audibleSec', 0):6.3f}s  {e['name']:28s} {e.get('description', '')}" + ("  [BANNED]" if banned else "") + ("  [YOURS]" if e.get("own") else ""))
        print(f"{rows} sounds")
        return 0

    bad = 0
    for n in sorted(bank.entries):
        e = bank.entries[n]
        p = bank.file_of(n)
        if not p.exists():
            print(f"MISSING  #{n} {e['file']}")
            bad += 1
        elif bank.hash_now(p) != e["sha256"]:
            print(f"MISMATCH #{n} {e['file']} (file is not the approved one)")
            bad += 1
        elif bank.is_banned(n):
            print(f"banned   #{n} {e['file']} (intact, but refused by banned.json)")
    seen: dict[str, int] = {}
    for n, e in bank.entries.items():
        if e["sha256"] in seen:
            print(f"note: #{n} and #{seen[e['sha256']]} are the same file")
        seen[e["sha256"]] = n
    print(f"{len(bank.entries)} entries checked, {bad} problems")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
