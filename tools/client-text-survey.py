"""Compare loose client resources without running clients or exporting their text."""

from collections import Counter
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
CLIENTS = ("client", "refBinaries/BearPT", "refBinaries/Priston_Tale")
AUTO = "image/clanimage/help/autohelp/"
PET = "image/sinimage/petdata/petmessage.txt"
VI_MARK = re.compile("[ĐđĂăƠơƯư\u1ea0-\u1ef9]")


def classify(data):
    if not data.strip():
        return "empty"
    if data.isascii():
        return "ascii"
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return "other-bytes"
    return "vi-mark" if VI_MARK.search(text) else "other-utf8"


def inventory(client, baseline=None):
    root = ROOT / client
    files = {p.relative_to(root).as_posix().lower(): p
             for p in (root / "image").rglob("*") if p.is_file()}
    groups = {ext: {k for k in files if k.endswith("." + ext)}
              for ext in ("msg", "sin", "bmp", "tga")}
    groups["auto"] = {k for k in files if k.startswith(AUTO)}
    groups["auto-msg"] = {k for k in groups["auto"] if k.endswith(".msg")}
    if baseline is None:
        baseline = groups
    print(client)
    for label, paths in groups.items():
        print(label, len(paths), "shared", len(paths & baseline[label]))
        if label in ("msg", "sin") and baseline[label] - paths:
            print("  missing", sorted(baseline[label] - paths))
        if label in ("msg", "sin", "auto-msg"):
            print(" ", sorted(Counter(classify(files[k].read_bytes()) for k in paths).items()))
    config = files[AUTO + "levelup_content.ini"].read_bytes()
    links = re.findall(rb"(?im)^\s*(?:Key|Guide)\d+\s*=\s*([^\r\n]+)", config)
    targets = {re.sub(r"[\\/]+", "/", s.decode("ascii").strip().lower()) for s in links}
    print("INI targets", len(targets), "missing", sorted(targets - files.keys()))
    pet = files[PET].read_bytes()
    keys = set(re.findall(rb"(?m)^\*[^\s]+", pet))
    groups["pet"] = keys
    print("pet", classify(pet), len(keys), "shared", len(keys & baseline["pet"]))
    print("  missing tokens", sorted(baseline["pet"] - keys))
    return groups


if __name__ == "__main__":
    zero = inventory(CLIENTS[0])
    for client in CLIENTS[1:]:
        inventory(client, zero)
