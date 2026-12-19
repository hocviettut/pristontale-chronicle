"""Compare local UI images offline. Run inventory.py first. Requires Pillow."""
from collections import Counter
import csv
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "build/phase012"
ZERO = ROOT / "client"
BEAR = ROOT / "refBinaries/BearPT"
VI = ROOT / "refBinaries/Priston_Tale"


def read(path):
    data = path.read_bytes()
    # The legacy loader restores 14 BMP or 18 TGA header bytes.
    # Two guide labels retain BM with the legacy offset. Two BearPT drops
    # have a second header transform. Only normalize recognized signatures.
    if data[:2] == b"BM" and data[10:14] == bytes.fromhex("9a7990a9"):
        data = b"A8" + data[2:]
    if data[:2] in (b"A8", b"G8"):
        n = 14 if data[:2] == b"A8" else 18
        signature = b"BM" if n == 14 else b"\0\0"
        passes = 2 if data[:4] == b"G8\x0a\x12" else 1
        data = signature + bytes((data[i] - passes*i*i) % 256 for i in range(2, n)) + data[n:]
    with Image.open(BytesIO(data)) as image:
        return image.convert("RGBA")


def candidate(row, key, root):
    if row[key + "_path"]:
        return row[key + "_path"]
    if row[key + "_status"] == "ambiguous":
        path = row["path"].replace("game/gui/interface/", "image/sinimage/inter/")
        path = path.replace("game/gui/inventory/", "image/sinimage/inven/")
        if (root / path).is_file():
            return path
    return ""


def properties(image):
    if image is None:
        return "", "", ""
    alpha = image.getchannel("A")
    lo, hi = alpha.getextrema()
    mode = "opaque" if lo == 255 else "empty" if hi == 0 else "alpha"
    return "%dx%d" % image.size, mode, sha256(image.tobytes()).digest()


def main():
    with (OUT / "ui.csv").open(encoding="utf-8") as stream:
        source = list(csv.DictReader(stream))
    if not source or not any(row["survey_label"] for row in source):
        raise ValueError("Missing reviewed paths. Check the client and rerun inventory.py.")
    output = []
    count = 0
    for row in source:
        path = row["path"]
        if Path(path).suffix not in (".bmp", ".tga", ".png", ".jpg", ".dds"):
            continue
        bear = candidate(row, "bear", BEAR)
        vi = candidate(row, "priston", VI)
        images = []
        errors = []
        for label, root, key in (("zero", ZERO, path), ("bear", BEAR, bear), ("2026", VI, vi)):
            try:
                images.append(read(root / key) if key else None)
            except (OSError, ValueError, SyntaxError):
                images.append(None)
                errors.append(label)
        zero, eng, other = map(properties, images)
        if errors:
            action = "inspect-format"
        elif not bear:
            action = "no-match"
        elif zero[:2] != eng[:2]:
            action = "adapt-layout"
        elif zero[2] == eng[2]:
            action = "same-pixels"
        elif path != bear:
            action = "review-relocated"
        else:
            action = "review-in-place"
        index = ""
        if row["survey_label"]:
            index = count + 1
            if count % 25 == 0:
                sheet = Image.new("RGB", (760, 25*84), "#39414a")
                draw = ImageDraw.Draw(sheet)
            y = count % 25 * 84
            draw.text((4, y), f"{index}  {path}", fill="white")
            for x, image in zip((4, 256, 508), images):
                if image is not None:
                    image.thumbnail((246, 66))
                    sheet.paste(image, (x, y+16), image)
            count += 1
            if count % 25 == 0:
                sheet.save(OUT / f"ui-review-{count//25}.png")
        output.append([index, path, bear, vi, *zero[:2], *eng[:2], *other[:2], action,
                       eng == other if eng[2] and other[2] else "", ",".join(errors)])
    if count % 25:
        sheet.crop((0, 0, 760, count % 25 * 84)).save(OUT / f"ui-review-{count//25+1}.png")
    with (OUT / "ui-review.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow("review_id path bear vi zero_size zero_alpha bear_size bear_alpha vi_size vi_alpha action references_equal errors".split())
        writer.writerows(output)
    reviewed = {r[1]: r for r in output if r[0]}
    snapshot = Path(__file__).with_name("ui-012-11.tsv")
    with snapshot.open(encoding="utf-8") as stream:
        baseline = list(csv.DictReader(stream, delimiter="\t"))
    if set(reviewed) != {r["path"] for r in baseline}:
        raise ValueError("Reviewed paths differ from the 012-11 snapshot")
    with Path(__file__).with_name("ui-vi-overrides.tsv").open(encoding="utf-8") as stream:
        exceptions = {row["path"]: row for row in csv.DictReader(stream, delimiter="\t")}
    for row in baseline:
        current = reviewed[row["path"]]
        if current[11] is True or not current[3]:
            if row["path"] not in exceptions:
                raise ValueError(f"Check Vietnamese wording for {row['path']}")
        for index, key in ((2, "bear"), (3, "vi"), (4, "zero_size"), (6, "bear_size"),
                           (8, "vi_size"), (10, "action")):
            if current[index] != row[key]:
                raise ValueError(f"Review {key} for {row['path']}")
    for rows in (output, [r for r in output if r[0]]):
        print(len(rows), Counter(r[10] for r in rows), Counter(r[11] for r in rows))


if __name__ == "__main__":
    main()
