"""Render local English opening previews from ZeroPT art. Windows Pillow, no install."""
import csv
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "build/phase012/opening-en"
FONT = Path("C:/Windows/Fonts")
GOLD = "#ffe4a0"
CREAM = "#fff2d3"

# Bounds cover the existing captions. Preserve the local portrait outside them.
CARDS = {
    53: ((68, 48, 254, 118), "Archer", "Archers use their bows to\nstrike from a distance."),
    54: ((2, 107, 255, 208), "Assassin", "These Tempskron fighters wield\ntwin blades. They use stealth and\npoison to surprise their enemies."),
    55: ((6, 31, 174, 134), "Atalanta", "Atalantas enchant their\njavelins to strike foes\nfrom afar."),
    56: ((10, 125, 209, 195), "Fighter", "Fighters excel in close combat\nwith powerful melee strikes."),
    57: ((3, 75, 177, 177), "Knight", "Knights of the Morions\ndraw strength from\nprayer and courage."),
    58: ((8, 142, 202, 196), "Mechanician", "Mechanicians wield a wide\nrange of weapons and gear."),
    59: ((2, 8, 210, 159), "Magician", "Magicians command the\nforces of nature. Masters of\ntheir craft can call upon the\nearth and stars in battle."),
    60: ((59, 105, 251, 176), "Pikeman", "Pikemen use stealth and\nstrike with deadly scythes."),
    61: ((6, 98, 208, 184), "Priestess", "Priestesses channel spiritual\npower to heal allies and wield\nthe forces of nature."),
    62: ((42, 101, 254, 205), "Shaman", "Shamans draw power from\ndark magic and the spirits\nthat follow them."),
}


@lru_cache(None)
def face(font, size):
    return ImageFont.truetype(str(FONT / (font + ".ttf")), size)


def label(im, box, text, size, color=CREAM, font="tahomabd", stroke=0, align="center"):
    x, y, right, bottom = box
    draw = ImageDraw.Draw(im)
    for pt in range(size, 7, -1):
        f = face(font, pt)
        a, b, c, d = draw.multiline_textbbox((0, 0), text, f, spacing=2, stroke_width=stroke)
        if c-a <= right-x and d-b <= bottom-y:
            break
    else:
        raise ValueError((text, box))
    dx = (right-x-c+a)//2 if align == "center" else 0
    draw.multiline_text((x+dx-a, y+(bottom-y-d+b)//2-b), text, font=f, fill=color,
                        spacing=2, align=align, stroke_width=stroke, stroke_fill="#120c09")


def strip(im, box, axis=0):
    # Interpolate the clean edges across a short run of baked lettering.
    x, y, r, b = box
    if axis:
        first, last = (x, y-1, r, y), (x, b, r, b+1)
    else:
        first, last = (x-1, y, x, b), (r, y, r+1, b)
    size = (r-x, b-y)
    start, end = (im.crop(q).resize(size) for q in (first, last))
    ramp = Image.linear_gradient("L")
    if not axis:
        ramp = ramp.transpose(Image.Transpose.ROTATE_90)
    im.paste(Image.composite(end, start, ramp.resize(size)), (x, y))


def clean_caption(im):
    # Legacy captions have bright cream or cyan fill with a dark outline.
    # Fill just those strokes from the nearest intact pixels above and below.
    from PIL import ImageFilter
    mask = Image.new("L", im.size)
    mask.putdata([255 if min(r, g, b) >= 144 and max(r, g, b)-min(r, g, b) <= 26
                  and a > 160 else 0 for r, g, b, a in im.getdata()])
    mask = mask.filter(ImageFilter.MaxFilter(7))
    cross = im.load()
    for x in range(im.width):
        y = 0
        while y < im.height:
            if not mask.getpixel((x, y)):
                y += 1
                continue
            start = y
            while y < im.height and mask.getpixel((x, y)):
                y += 1
            top = cross[x, start-1] if start else (0, 0, 0, 0)
            bottom = cross[x, y] if y < im.height else top
            for j in range(start, y):
                weight = (j-start+1)/(y-start+1)
                cross[x, j] = tuple(round(a*(1-weight)+b*weight) for a, b in zip(top, bottom))
    smooth = im.filter(ImageFilter.GaussianBlur(2))
    return Image.composite(smooth, im, mask)


def card(im, box, title, body):
    x, y, r, b = box
    if im.getbbox():
        im.paste(clean_caption(im.crop(box)), box)
    panel = Image.new("RGBA", (r-x, b-y))
    draw = ImageDraw.Draw(panel)
    for j in range(panel.width):
        strength = 1 - (j/panel.width)**3 * .7
        draw.line((j, 0, j, panel.height), fill=(13, 12, 17, int(190*strength)))
        draw.point((j, 0), fill=(216, 175, 102, int(245*strength)))
    im.alpha_composite(panel, (x, y))
    label(im, (x+6, y+3, r-3, y+20), title, 15, GOLD, "georgiab", 1, align="left")
    label(im, (x+6, y+20, r-3, min(y+82, b-2)), body, 13, font="tahoma", stroke=1, align="left")


def render(i, im, override=None):
    if i in (19, 21, 27):
        strip(im, (31, 7, 80, 17))
        label(im, (27, 5, 84, 19), override or {19: "QUIT", 21: "HELP", 27: "SETTINGS"}[i], 10, GOLD)
    elif i == 20:
        # Drawn at 128x64. Only Help and Quit have hit regions at offsets 0 and 31.
        old = im.copy()
        im.paste((0, 0, 0, 0), (0, 0, 128, 98))
        titles = override.split("|") if override else ("Help", "Quit")
        for y, title in zip((0, 47), titles, strict=True):
            row = old.crop((0, 0, 128, 29))
            strip(row, (31, 9, 80, 19))
            label(row, (25, 6, 85, 22), title.upper(), 12, GOLD)
            im.paste(row, (0, y))
    elif i in (33, 34, 95):
        im.paste((23, 16, 15, 255), (3, 2, im.width-3, 20))
        label(im, (3, 2, im.width-3, 20), override, 11)
    elif i in (76, 77):
        im.paste((0, 0, 0, 255), (34, 0, 120, 30))
        label(im, (35, 1, 119, 29), override, 15, "#ffe44a" if i == 76 else "#aba086")
    elif i == 143:
        im.paste((0, 0, 0, 255), (0, 0, 57, 14))
        label(im, (0, 0, 57, 14), override, 12, "#31f8da")
    elif i == 41:
        for y, title in ((9, "ID"), (58, "PASSWORD")):
            im.paste(im.getpixel((2, y)), (9, y, 86, y+11))
            label(im, (12, y, 86, y+11), title, 11, font="georgia", align="left")
    elif i == 42:
        im.paste((0, 0, 0, 0), (49, 8, 105, 113))
        for j, name in enumerate(("Clan", "Name", "Level", "Tribe", "Class")):
            label(im, (42, 11+j*20, 102, 31+j*20), name, 15, font="georgiaz", stroke=1)
    elif 43 <= i <= 49:
        title, cx = [("Create", 72), ("Back", 64), ("No", 32), ("Delete", 54),
                     ("Exit", 54), ("Yes", 32), ("Confirm", 72)][i-43]
        width = 17 if i in (45, 48) else 28
        strip(im, (cx-width, 8, cx+width, 23))
        label(im, (cx-width, 9, cx+width, 23), title, 12, GOLD, stroke=1)
    elif i == 50:
        strip(im, (46, 21, 210, 39), axis=1)
        label(im, (47, 20, 209, 41), "Create Character", 16, font="georgiab", stroke=1)
    elif i in (51, 52):
        im.paste((0, 0, 0, 0), (0, 0, *im.size))
        if i == 51:
            card(im, (4, 6, 252, 118), "Morion", "The Morions live in northern Priston.\nThey train both body and spirit,\ncalling on magic and prayer to aid\nthem in battle.")
        else:
            card(im, (4, 6, 252, 96), "Tempskron", "The Tempskrons live in southern\nPriston. Their skill with technology\nlets them wield machines in battle.")
    elif i in CARDS:
        card(im, *CARDS[i])
    elif 63 <= i <= 66:
        strip(im, (21, 7, 106, 25), axis=1)
        color = {63: "#bff899", 64: "#799769", 65: "#baf8ff", 66: "#789599"}[i]
        label(im, (21, 6, 107, 26), "Assassin" if i < 65 else "Shaman", 16, color, "georgiaz", 1)
    elif i == 67:
        im.paste((0, 0, 0, 0), (0, 0, *im.size))
        for j, title in enumerate(("Select Character", "Select Tribe", "Select Class", "Select Face")):
            label(im, (1, j*30, 127, j*30+30), title, 15, "#ffce69", "georgiaz", 1)
    elif i == 68:
        strip(im, (11, 23, 235, 41), axis=1)
        label(im, (14, 17, 232, 45), "GAME SETTINGS", 20, GOLD, "georgiab", 1)
    elif i == 69:
        strip(im, (250, 9, 310, 24), axis=1)
        label(im, (246, 8, 314, 24), "SETTINGS", 12, font="georgia")
    else:
        raise ValueError(i)


def save(src, dest, im):
    data = src.read_bytes()
    bmp = data[:2] == b"BM"
    start = 54 if bmp else 18
    if bmp:
        assert data[28:30] == b"\x18\x00" and data[10:14] == (54).to_bytes(4, "little")
    else:
        assert data[:3] == b"\0\0\2" and data[16:18] in (b" \0", b" \x08")
    pixels = im.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    raw = pixels.convert("RGB").tobytes("raw", "BGR") if bmp else pixels.tobytes("raw", "BGRA")
    if bmp:
        stride = im.width * 3
        pad = -stride % 4
        raw = b"".join(raw[y*stride:(y+1)*stride] + bytes(pad) for y in range(im.height))
    end = start + len(raw)
    assert len(data) - end in (0, 2, 26)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data[:start] + raw + data[end:])
    with Image.open(dest) as check:
        assert check.size == im.size and check.convert("RGBA").tobytes() == im.tobytes(), dest


def vietnamese(rows):
    # Never fall back to reference pixels for these known semantic mismatches.
    target = OUT.parent / "vi-corrections"
    gallery = Image.new("RGB", (420, 260), "#303643")
    draw = ImageDraw.Draw(gallery)
    with (HERE / "ui-vi-overrides.tsv").open(encoding="utf-8") as stream:
        rules = list(csv.DictReader(stream, delimiter="\t"))
    indexed = {int(rule["id"]): rule for rule in rules}
    assert len(indexed) == len(rules)
    for i, rule in indexed.items():
        assert rows[i]["path"] == rule["path"] and (rows[i]["vi"] or "-") == rule["reference"]
        assert rule["action"] in ("render", "relabel", "redraw", "trace")
    fixes = [rule for rule in rules if rule["action"] == "render"]
    assert {int(f["id"]) for f in fixes} == {19, 20, 21, 33, 34, 76, 77, 95, 143}
    for j, fix in enumerate(fixes):
        i = int(fix["id"])
        row = rows[i]
        path = Path(row["path"])
        assert not path.is_absolute() and ".." not in path.parts
        src = ROOT / "client" / path
        with Image.open(src) as old:
            im = old.convert("RGBA")
        render(i, im, fix["vi"])
        save(src, target / path, im)
        x, y = (j % 3)*140, (j // 3)*100
        draw.text((x+3, y), path.name, fill=GOLD)
        if i == 20:
            im = im.resize((128, 64))
        gallery.paste(im, (x+3, y+20), im)
    gallery.save(target / "contact.png")
    with (target / "port-plan.tsv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(["id", "path", "reference", "action", "preview", "label"])
        for i, row in rows.items():
            rule = indexed.get(i, {})
            action = rule.get("action", "trace" if row["batch"] == "trace" else "review")
            preview = row["path"] if action == "render" else ""
            writer.writerow([i, row["path"], row["vi"], action, preview, rule.get("vi", "")])
    print(f"Verified {len(fixes)} Vietnamese corrections in {target}")


def main():
    with (HERE / "ui-012-11.tsv").open(encoding="utf-8") as stream:
        rows = {int(r["id"]): r for r in csv.DictReader(stream, delimiter="\t")}
    vietnamese(rows)
    batch = {i: r for i, r in rows.items() if r["batch"] == "opening" or i == 19}
    assert set(batch) == {19, 20, 21, 27, *range(41, 70)}
    gallery = Image.new("RGB", (1100, 2000), "#303643")
    draw = ImageDraw.Draw(gallery)
    x = y = height = 0
    for i, row in batch.items():
        path = Path(row["path"])
        assert not path.is_absolute() and ".." not in path.parts
        src = ROOT / "client" / path
        with Image.open(src) as original:
            im = original.convert("RGBA")
        w, h = im.size
        assert row["zero_size"] == f"{w}x{h}"
        old = im.copy()
        render(i, im)
        assert old.tobytes() != im.tobytes()
        if i in CARDS:
            test = im.copy()
            box = CARDS[i][0]
            test.paste(old.crop(box), box)
            assert test.tobytes() == old.tobytes()
        if i == 67:
            for y in range(0, 120, 30):
                assert im.crop((0, y, 128, y+30)).getbbox()
                assert not im.crop((0, y, 128, y+1)).getbbox()
        if i == 41:
            for y in (20, 69):
                assert im.crop((0, y, w, y+20)).tobytes() == old.crop((0, y, w, y+20)).tobytes()
        if i == 20:
            menu = im.resize((128, 64))
            assert not menu.crop((0, 22, 128, 28)).getbbox()
            for y in (0, 31):
                assert menu.crop((0, y, 96, y+19)).getbbox()
        save(src, OUT / path, im)
        if x+w+12 > gallery.width:
            x, y, height = 0, y+height+26, 0
        draw.text((x, y), str(i), fill=GOLD)
        gallery.paste(im, (x, y+16), im)
        x += w+12
        height = max(height, h)
    gallery.crop((0, 0, gallery.width, y+height+20)).save(OUT / "contact.png")
    print(f"Verified {len(batch)} local previews in {OUT}")


if __name__ == "__main__":
    main()
