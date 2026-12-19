"""Stage all active English UI images into build/phase012/ui-en/."""
import csv
import hashlib
import importlib.util
from pathlib import Path
import shutil

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CLIENT = ROOT / "client"
BEAR = ROOT / "refBinaries/BearPT"
OUT = ROOT / "build/phase012/ui-en"
OPENING_EN = ROOT / "build/phase012/opening-en"
BACKUP_CLIENT = ROOT / "build/phase012/backup/client"
FONT = Path("C:/Windows/Fonts")


def orig_client_file(actual_rel: str) -> Path:
    bak = BACKUP_CLIENT / actual_rel
    return bak if bak.is_file() else CLIENT / actual_rel

EXTRA_BEARPT = [
    "image/party/buttoninfo-1.bmp",
    "image/party/buttoninfo-2.bmp",
    "image/party/buttoninfo-3.bmp",
    "image/party/buttoninfo-4.bmp",
    "image/party/buttoninfo-c2.bmp",
    "image/party/buttoninfo-c3.bmp",
    "image/party/buttoninfo-c4.bmp",
    "image/party/buttoninfo-c6.bmp",
    "image/party/buttoninfo-c7.bmp",
    "image/party/buttoninfo-c8.bmp",
    "image/party/buttoninfo-q0.bmp",
    "image/party/buttoninfo-q1.bmp",
    "image/party/buttoninfo-q2.bmp",
    "image/party/buttoninfo-q3.bmp",
    "image/party/buttoninfo-q4.bmp",
    "image/party/buttoninfo-qc.bmp",
    "image/party/buttoninfo-qc-nxt.bmp",
    "image/party/buttoninfo-qc-pre.bmp",
    "image/sinimage/help/sod_list.bmp",
    "image/sinimage/help/wg_map.tga",
    "image/sinimage/help/chatting06.tga",
    "image/sinimage/help/chattap_01.bmp",
    "image/sinimage/help/chattap_02.bmp",
    "image/sinimage/help/chattap_03.bmp",
    "image/sinimage/help/chattap_04.bmp",
    "image/sinimage/help/chattap_05.bmp",
    "image/sinimage/help/bltr_list-title.tga",
    "image/sinimage/indishop/close.bmp",
    "image/sinimage/indishop/inven-buyt.bmp",
    "image/sinimage/indishop/inven-salet.bmp",
    "image/sinimage/indishop/indishop_title.bmp",
    "image/sinimage/shopall/title-tabpackman.bmp",
    "image/sinimage/shopall/title-trade.bmp",
    "image/bellatra/ar_loding.bmp",
    "image/bellatra/bl_loding.bmp",
    "image/sinimage/player/ha01.bmp",
    "image/sinimage/player/ha02.bmp",
    "image/sinimage/player/ha_s1.bmp",
    "image/sinimage/player/ha_s1_.bmp",
    "image/sinimage/player/ha_s2.bmp",
    "image/sinimage/player/ha_s2_.bmp",
    "image/sinimage/player/ha_s3.bmp",
    "image/sinimage/player/ha_s3_.bmp",
]

FIELD_TITLES = {
    "ancientwt.tga": "ANCIENT WEAPON",
    "ba1t.tga": "BATTLE ARENA",
    "boss.tga": "KELVEZU LAIR",
    "castlet.tga": "BLESS CASTLE",
    "dc1t.tga": "DARK CAVERN",
    "dcavet.tga": "DARK SANCTUARY",
    "de-1t.tga": "FORGOTTEN LAND",
    "de-2t.tga": "OASIS",
    "de-3t.tga": "ANCIENTS FIELD",
    "de-4t.tga": "FORBIDDEN LAND",
    "dun-1t.tga": "ANCIENT DUN 1F",
    "dun-2t.tga": "ANCIENT DUN 2F",
    "dun-3t.tga": "ANCIENT DUN 3F",
    "dun-4t.tga": "CURSED TEMPLE 1",
    "dun-5t.tga": "CURSED TEMPLE 2",
    "dun-6t.tga": "CURSED TEMPLE 3",
    "dun-7t.tga": "ENDLESS TOWER 1",
    "dun-8t.tga": "ENDLESS TOWER 2",
    "dun-9t.tga": "ENDLESS TOWER 3",
    "fore-1t.tga": "FREEDOM GARDEN",
    "fore-2t.tga": "ACACIA GROVE",
    "fore-3t.tga": "BAMBOO FOREST",
    "forever-fall-01t.tga": "ROAD TO WIND",
    "forever-fall-02t.tga": "TRANQUIL VALLEY",
    "forever-fall-03t.tga": "ILLUSION FOREST",
    "forever-fall-04t.tga": "SPIRIT FOREST",
    "greedyt.tga": "GREEDY LAKE",
    "ice1t.tga": "GALLUBIA VALLEY",
    "ice2t.tga": "FROZEN SANCTUM",
    "iron-1t.tga": "CHAOS RAILWAY",
    "iron-2t.tga": "HEART OF PERUM",
    "iron3t.tga": "IRON CORE",
    "lost3t.tga": "ISLE OF DEATH",
    "lostt.tga": "LOST ISLAND",
    "losttemplet.tga": "LOST TEMPLE",
    "mart.tga": "ABYSS RUINS",
    "mcavet.tga": "BEEHIVE CAVE",
    "mine-1t.tga": "ICE MINE 1F",
    "old_dun-1t.tga": "ANCIENT CAVE 1",
    "old_dun-2t.tga": "ANCIENT CAVE 2",
    "old_dun-3t.tga": "ANCIENT CAVE 3",
    "old_fore-1t.tga": "MYSTERY WOOD 1",
    "old_fore-2t.tga": "MYSTERY WOOD 2",
    "old_fore-3t.tga": "MYSTERY WOOD 3",
    "ruin-1t.tga": "CURSED LAND",
    "ruin-2t.tga": "RUINEN VILLAGE",
    "ruin-3t.tga": "CASTLE OF LOST",
    "ruin-4t.tga": "ANCIENTS REFUGE",
    "sanc1t.tga": "FORGOTTEN 1F",
    "sanc2t.tga": "FORGOTTEN 2F",
    "slabt.tga": "SECRET LAB",
    "sod-2t.tga": "ARDOR TEMPLE",
    "tcavet.tga": "MUSHROOM CAVE",
}

JOB_TITLE_CLASSES = (
    "archer",
    "atalanta",
    "fighter",
    "knight",
    "magician",
    "mecha",
    "pikeman",
    "priestess",
)
JOB_TITLES = [
    f"image/sinimage/skill/{cls}/jobtitle/{n}.bmp"
    for cls in JOB_TITLE_CLASSES
    for n in range(1, 6)
]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_case_map(root):
    mapping = {}
    for p in root.rglob("*"):
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            mapping[rel.lower()] = rel
    return mapping


def render_bellatra_ok(im):
    bg = im.crop((10, 5, 13, 15)).resize((56, 10))
    im.paste(bg, (10, 5))
    draw = ImageDraw.Draw(im)
    font = ImageFont.truetype(str(FONT / "georgiab.ttf"), 11)
    text = "ENTER"
    a, b, c, d = draw.textbbox((0, 0), text, font=font, stroke_width=1)
    x = (im.width - (c - a)) // 2 - a
    y = (im.height - (d - b)) // 2 - b
    draw.text((x, y), text, font=font, fill="#f3ebd8", stroke_width=1, stroke_fill="#1c150c")
    return im


def render_bellatra_window(im, ok_im):
    tile = im.crop((14, 160, 301, 180))
    for y in range(178, 348, tile.height):
        h = min(tile.height, 348 - y)
        im.paste(tile.crop((0, 0, tile.width, h)), (14, y))
    draw = ImageDraw.Draw(im)
    font = ImageFont.truetype(str(FONT / "tahoma.ttf"), 11)
    p1 = "Bellatra is a team survival game that takes\nyou to places north of Navisko Town."
    p2 = "S.o.D has a closing time, hurry up."
    p3 = "The fee is determined by the following formula\nEntry Fee: Character Level * 2,500."
    for y, text, color in (
        (185, p1, "#c2c2c2"),
        (231, p2, "#b53c34"),
        (277, p3, "#c2c2c2"),
    ):
        a, b, c, d = draw.multiline_textbbox((0, 0), text, font=font, spacing=4, align="center")
        x = (im.width - (c - a)) // 2 - a
        draw.multiline_text((x, y - b), text, font=font, fill=color, spacing=4, align="center")
    bx = (im.width - ok_im.width) // 2
    by = 323
    im.alpha_composite(ok_im, (bx, by))
    return im


def render_face_bigbox2(im):
    bg = im.crop((120, 58, 160, 73)).resize((56, 15))
    im.paste(bg, (30, 58))
    draw = ImageDraw.Draw(im)
    font = ImageFont.truetype(str(FONT / "tahoma.ttf"), 12)
    draw.text((34, 58), "Name:", font=font, fill="#d4cfc2")
    return im


def render_exit_menu(opt_im: Image.Image, exit_im: Image.Image) -> Image.Image:
    # Build exact 128x64 TGA matching dsDrawTexImage(..., 128, 64) and hover sprites at (0, 0) and (0, 31).
    canvas = Image.new("RGBA", (128, 64), (0, 0, 0, 0))
    for y_off, src_im in ((0, opt_im), (31, exit_im)):
        btn = src_im.convert("RGBA")
        px = list(btn.getdata())
        btn.putdata([
            (0, 0, 0, 0) if (r <= 2 and g <= 2 and b <= 2) else (int(r * 0.82), int(g * 0.82), int(b * 0.82), 255)
            for r, g, b, _ in px
        ])
        canvas.alpha_composite(btn, (0, y_off))
    return canvas


def render_main_panel(rel_lower, im, preview_mod):
    if rel_lower == "game/gui/inventory/inven.bmp":
        bg = im.crop((774, 12, 777, 25)).resize((88, 14))
        im.paste(bg, (688, 11))
        preview_mod.label(im, (688, 10, 776, 25), "Inventory", 13, "#ffd76e", "georgiaz", stroke=1)
    elif rel_lower in ("image/sinimage/skill/skil24.bmp", "image/sinimage/skill/skil25.bmp"):
        bg = im.crop((780, 12, 783, 25)).resize((94, 14))
        im.paste(bg, (688, 11))
        preview_mod.label(im, (688, 10, 782, 25), "Skills", 13, "#ffd76e", "georgiaz", stroke=1)
    elif rel_lower in ("image/sinimage/shopall/shop-1.bmp", "image/sinimage/shopall/shop-2.bmp"):
        title = "WAREHOUSE" if rel_lower.endswith("shop-1.bmp") else "PERSONAL SHOP"
        # Clean dark banner across the lettering zone while keeping the upper crest tips.
        im.paste((24, 19, 15, 255), (100, 17, 244, 33))
        preview_mod.label(im, (96, 16, 248, 32), title, 12, "#e8dcc4", "georgiab", stroke=1)
    elif rel_lower == "image/sinimage/shopall/title_trade.bmp":
        im.paste((24, 19, 15, 255), (14, 7, 97, 21))
        preview_mod.label(im, (14, 7, 97, 21), "TRADE", 12, "#e8dcc4", "georgiab", stroke=1)
    elif rel_lower == "image/sinimage/shopall/craftitem/mresetmain.bmp":
        preview_mod.strip(im, (195, 31, 275, 46), axis=1)
        preview_mod.label(im, (180, 29, 288, 47), "STONE", 12, "#d8cfbc", "georgia", stroke=1)
    elif rel_lower == "image/sinimage/shopall/manufacture/manufacturemain.bmp":
        preview_mod.strip(im, (34, 31, 116, 46), axis=1)
        preview_mod.label(im, (24, 29, 124, 47), "RECIPE", 12, "#d8cfbc", "georgia", stroke=1)
        preview_mod.strip(im, (195, 31, 275, 46), axis=1)
        preview_mod.label(im, (180, 29, 288, 47), "RUNE", 12, "#d8cfbc", "georgia", stroke=1)
    elif rel_lower == "image/sinimage/shopall/smeltingitem/smeltingmain.bmp":
        preview_mod.strip(im, (34, 31, 116, 46), axis=1)
        preview_mod.label(im, (24, 29, 124, 47), "CRYSTAL", 12, "#d8cfbc", "georgia", stroke=1)
    elif rel_lower == "image/sinimage/status/status.bmp":
        # Top-right Character ribbon.
        bg = im.crop((660, 10, 664, 23)).resize((114, 15))
        im.paste(bg, (664, 9))
        preview_mod.label(im, (664, 8, 778, 24), "Character", 13, "#e6dec8", "georgiaz", stroke=1)
        # Left info column (right-aligned against x=62).
        for box, txt in (
            ((12, 46, 62, 60), "TITLE"),
            ((12, 66, 62, 80), "NAME"),
        ):
            preview_mod.strip(im, box, axis=1)
            preview_mod.label(im, box, txt, 10, "#b8b09c", "georgia", stroke=1)
        preview_mod.strip(im, (8, 156, 64, 195), axis=1)
        preview_mod.label(im, (8, 158, 63, 192), "NEXT LV.", 9, "#b8b09c", "georgia", stroke=1)
        # Second column (Crit) and third column (Stamina).
        preview_mod.strip(im, (186, 104, 236, 118), axis=1)
        preview_mod.label(im, (186, 104, 236, 118), "CRITICAL", 9, "#b8b09c", "georgia", stroke=1)
        preview_mod.strip(im, (336, 85, 372, 100), axis=1)
        preview_mod.label(im, (336, 84, 372, 100), "STM", 12, "#b8b09c", "georgia", stroke=1)
        # Base stats column (left of ^ buttons ending at x=562).
        for box, txt in (
            ((490, 35, 562, 50), "STRENGTH"),
            ((490, 55, 562, 70), "SPIRIT"),
            ((490, 75, 562, 90), "TALENT"),
            ((490, 95, 562, 110), "AGILITY"),
            ((490, 115, 562, 130), "HEALTH"),
        ):
            preview_mod.strip(im, box, axis=1)
            preview_mod.label(im, box, txt, 10, "#b8b09c", "georgia", stroke=1)
        # Combat stats column (left of value boxes ending at x=710).
        for box, txt in (
            ((640, 55, 710, 70), "ATK RATE"),
            ((640, 75, 710, 90), "ATK POW"),
            ((640, 95, 710, 110), "DEFENSE"),
            ((640, 115, 710, 130), "ABSORB"),
            ((640, 135, 710, 150), "SPEED"),
        ):
            preview_mod.strip(im, box, axis=1)
            preview_mod.label(im, box, txt, 10, "#b8b09c", "georgia", stroke=1)
    elif rel_lower == "image/sinimage/shopall/tradebutton/tradebuttonmain.tga":
        bg = im.getpixel((10, 34))
        im.paste(bg, (8, 36, 168, 59))
        preview_mod.label(im, (8, 37, 168, 57), "Wishes to trade", 12, "#b8b09c", "tahoma", stroke=1)
    elif rel_lower == "image/party/tittle-clan.tga":
        im.paste((36, 30, 24, 255), (65, 6, 120, 26))
        preview_mod.label(im, (65, 7, 120, 25), "PARTY", 11, "#d8cfbc", "georgia", stroke=1)
        im.paste((36, 30, 24, 255), (125, 6, 180, 26))
        preview_mod.label(im, (125, 7, 180, 25), "FRIEND", 11, "#d8cfbc", "georgia", stroke=1)
    elif rel_lower == "image/sinimage/indishop/indishop_expt2.bmp":
        im.paste((23, 16, 15, 255), (3, 2, 80, 20))
        preview_mod.label(im, (3, 2, 80, 20), "Edit Notice", 10, "#fff2d3")
    else:
        raise ValueError(rel_lower)
    return im


def save_resized_tga(dest: Path, im: Image.Image):
    # Write standard uncompressed 32-bit bottom-up TGA when dimensions intentionally differ (bltr_list-title 512x32).
    dest.parent.mkdir(parents=True, exist_ok=True)
    w, h = im.size
    header = bytes([
        0, 0, 2,
        0, 0, 0, 0, 0,
        0, 0, 0, 0,
        w & 0xFF, (w >> 8) & 0xFF,
        h & 0xFF, (h >> 8) & 0xFF,
        32, 8,
    ])
    raw = im.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes("raw", "BGRA")
    dest.write_bytes(header + raw)
    with Image.open(dest) as check:
        assert check.size == im.size and check.convert("RGBA").tobytes() == im.tobytes(), dest


def save_resized_bmp(dest: Path, im: Image.Image):
    # Write standard uncompressed 24-bit BMP when FullZoomMap reads g_DibLastReadWidth/Height dynamically.
    dest.parent.mkdir(parents=True, exist_ok=True)
    rgb = im.convert("RGB")
    rgb.save(dest, format="BMP")
    with Image.open(dest) as check:
        assert check.size == rgb.size and check.convert("RGB").tobytes() == rgb.tobytes(), dest


def render_field_title(base_im: Image.Image, blank_strip: Image.Image, label: str) -> Image.Image:
    im = base_im.convert("RGBA")
    for x in range(17, 111, blank_strip.width):
        w = min(blank_strip.width, 111 - x)
        im.paste(blank_strip.crop((0, 0, w, blank_strip.height)), (x, 2))
    draw = ImageDraw.Draw(im)
    font = ImageFont.truetype(str(FONT / "tahoma.ttf"), 9)
    a, b, c, d = draw.textbbox((0, 0), label, font=font, stroke_width=1)
    if (c - a) > 92:
        font = ImageFont.truetype(str(FONT / "tahoma.ttf"), 8)
        a, b, c, d = draw.textbbox((0, 0), label, font=font, stroke_width=1)
    x = 17 + (94 - (c - a)) // 2 - a
    y = 3 + (11 - (d - b)) // 2 - b
    draw.text((x, y), label, font=font, fill="#e8e2d5", stroke_width=1, stroke_fill="#181512")
    return im


def make_contact_sheet(items, out_path, cols=4):
    pad = 8
    cell_w = 260
    cell_h = 90
    if any(im.height > 120 or im.width > 240 for _, im in items):
        cols = 1 if any(im.width >= 600 for _, im in items) else 2
        cell_w = 820 if cols == 1 else 360
        cell_h = 240 if cols == 1 else 360
    rows = (len(items) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell_w + pad, max(1, rows) * cell_h + pad), "#2b323b")
    draw = ImageDraw.Draw(sheet)
    for idx, (caption, im) in enumerate(items):
        r, c = divmod(idx, cols)
        x0 = pad + c * cell_w
        y0 = pad + r * cell_h
        draw.text((x0, y0), caption[:64], fill="#ffe4a0")
        thumb = im.copy()
        thumb.thumbnail((cell_w - 12, cell_h - 22))
        sheet.paste(thumb, (x0, y0 + 16), thumb)
    sheet.save(out_path)


def main():
    preview_mod = load_module("preview_opening", HERE / "preview-opening.py")
    review_mod = load_module("review_ui", HERE / "review-ui.py")
    opening_files = [p for p in OPENING_EN.rglob("*") if p.is_file() and p.name != "contact.png"] if OPENING_EN.exists() else []
    if len(opening_files) != 33:
        preview_mod.main()

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True, exist_ok=True)

    client_map = build_case_map(CLIENT)
    bear_map = build_case_map(BEAR)
    with (HERE / "ui-012-11.tsv").open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))

    manifest = []
    sheets = {
        "hud": [], "panels": [], "bellatra": [], "main-panels": [],
        "extra-bear": [], "jobtitles": [], "guidemap": [], "fieldtitles": [], "startlogin": [],
    }

    def stage_image(rel_lower, im, source_desc, batch_key=None, label_id="", allow_resize_tga=False, allow_resize_bmp=False):
        actual_rel = client_map[rel_lower]
        src = orig_client_file(actual_rel)
        dest = OUT / actual_rel
        if allow_resize_tga:
            save_resized_tga(dest, im)
        elif allow_resize_bmp:
            save_resized_bmp(dest, im)
        else:
            with Image.open(src) as orig:
                assert orig.size == im.size, (actual_rel, orig.size, im.size)
            if src.suffix.lower() == ".bmp":
                im = im.convert("RGB").convert("RGBA")
            preview_mod.save(src, dest, im)
        digest = hashlib.sha256(dest.read_bytes()).hexdigest()
        manifest.append([actual_rel, f"{im.width}x{im.height}", source_desc, digest])
        if batch_key in sheets:
            sheets[batch_key].append((f"{label_id} {actual_rel}", im))

    # 1. Copy opening-en files into ui-en with exact ZeroPT casing (ExitMenu.tga rendered at 128x64 below).
    opening_count = 0
    for p in sorted(OPENING_EN.rglob("*")):
        if p.is_file() and p.name != "contact.png":
            rel_lower = p.relative_to(OPENING_EN).as_posix().lower()
            if rel_lower == "game/gui/interface/exitmenu.tga":
                continue
            actual_rel = client_map[rel_lower]
            dest = OUT / actual_rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dest)
            with Image.open(dest) as check:
                w, h = check.size
                im_rgba = check.convert("RGBA")
            digest = hashlib.sha256(dest.read_bytes()).hexdigest()
            manifest.append([actual_rel, f"{w}x{h}", "opening-en-local", digest])
            if rel_lower == "game/gui/interface/exit.bmp":
                sheets["hud"].append(("19 exit.bmp", im_rgba))
            opening_count += 1

    # 2. Process 012-11 active rows (hud, panels, bellatra).
    ok_rendered = None
    hud_count = panel_count = bellatra_count = 0
    for row in rows:
        i = int(row["id"])
        batch = row["batch"]
        rel_lower = row["path"].lower()
        if batch in ("trace", "opening") or i == 19:
            continue
        actual_rel = client_map[rel_lower]
        src = orig_client_file(actual_rel)

        if i == 95:
            with Image.open(src) as orig:
                im = orig.convert("RGBA")
            preview_mod.render(95, im, "Sound")
            stage_image(rel_lower, im, "local-render:Sound", "panels", str(i))
            panel_count += 1
        elif i == 143:
            with Image.open(src) as orig:
                im = orig.convert("RGBA")
            preview_mod.render(143, im, "Mercenary")
            stage_image(rel_lower, im, "local-render:Mercenary", "bellatra", str(i))
            bellatra_count += 1
        elif i == 1:
            with Image.open(src) as orig:
                im = orig.convert("RGBA")
            ok_rendered = render_bellatra_ok(im)
            stage_image(rel_lower, ok_rendered, "local-render:ENTER", "bellatra", str(i))
            bellatra_count += 1
        elif i == 2:
            if ok_rendered is None:
                with Image.open(orig_client_file(client_map["game/gui/bellatra/ok.tga"])) as ok_orig:
                    ok_rendered = render_bellatra_ok(ok_orig.convert("RGBA"))
            with Image.open(src) as orig:
                im = render_bellatra_window(orig.convert("RGBA"), ok_rendered)
            stage_image(rel_lower, im, "local-render:BellatraWindow", "bellatra", str(i))
            bellatra_count += 1
        else:
            bear_rel = row["bear"]
            assert bear_rel, f"Missing BearPT candidate for id={i} {rel_lower}"
            im = review_mod.read(BEAR / bear_rel)
            stage_image(rel_lower, im, f"bearpt:{bear_rel}", batch, str(i))
            if batch == "hud":
                hud_count += 1
            elif batch == "panels":
                panel_count += 1
            elif batch == "bellatra":
                bellatra_count += 1

    # 3. CharSelect Name box.
    fb_lower = "game/gui/opening/select/ui/charselect/face_bigbox2.tga"
    with Image.open(orig_client_file(client_map[fb_lower])) as orig:
        fb_im = render_face_bigbox2(orig.convert("RGBA"))
    stage_image(fb_lower, fb_im, "local-render:Name", "bellatra", "extra-fb")

    # 4. 012-17: 13 local custom panel/title renders.
    main_panel_paths = [
        "game/gui/inventory/inven.bmp",
        "image/sinimage/shopall/shop-1.bmp",
        "image/sinimage/shopall/shop-2.bmp",
        "image/sinimage/shopall/craftitem/mresetmain.bmp",
        "image/sinimage/shopall/manufacture/manufacturemain.bmp",
        "image/sinimage/shopall/smeltingitem/smeltingmain.bmp",
        "image/sinimage/status/status.bmp",
        "image/sinimage/skill/skil24.bmp",
        "image/sinimage/skill/skil25.bmp",
        "image/sinimage/shopall/tradebutton/tradebuttonmain.tga",
        "image/party/tittle-clan.tga",
        "image/sinimage/indishop/indishop_expt2.bmp",
        "image/sinimage/shopall/title_trade.bmp",
    ]
    for idx, rel_lower in enumerate(main_panel_paths, 1):
        with Image.open(orig_client_file(client_map[rel_lower])) as orig:
            im = render_main_panel(rel_lower, orig.convert("RGBA"), preview_mod)
        stage_image(rel_lower, im, "local-render:panel", "main-panels", f"mp-{idx}")

    # 5. 012-17 / 012-19: BearPT exact-layout English images (34 + 8 Player buttons).
    for idx, rel_lower in enumerate(EXTRA_BEARPT, 1):
        bear_rel = bear_map[rel_lower]
        im = review_mod.read(BEAR / bear_rel)
        is_bltr = rel_lower == "image/sinimage/help/bltr_list-title.tga"
        stage_image(rel_lower, im, f"bearpt:{bear_rel}", "extra-bear", f"eb-{idx}", allow_resize_tga=is_bltr)

    # 6. 012-18: 40 BearPT skill tier heading images (JobTitle/1..5.bmp).
    for idx, rel_lower in enumerate(JOB_TITLES, 1):
        bear_rel = bear_map[rel_lower]
        im = review_mod.read(BEAR / bear_rel)
        stage_image(rel_lower, im, f"bearpt:{bear_rel}", "jobtitles", f"jt-{idx}")

    # 7. 012-18: 128x64 ExitMenu.tga aligned with Option.bmp (0, 0) and Exit.bmp (0, 31).
    with Image.open(OUT / client_map["game/gui/interface/option.bmp"]) as opt_im, \
         Image.open(OUT / client_map["game/gui/interface/exit.bmp"]) as exit_im:
        exitmenu_im = render_exit_menu(opt_im, exit_im)
    stage_image(
        "game/gui/interface/exitmenu.tga",
        exitmenu_im,
        "local-render:ExitMenu-128x64",
        "hud",
        "exitmenu-128x64",
        allow_resize_tga=True,
    )

    # 8. 012-19: 63 active BearPT GuideMap BMPs (skipping unused legacy de-NVY20.bmp & lost-2.bmp).
    gm_keys = sorted(
        k for k in client_map
        if k.startswith("image/guidemap/") and k.endswith(".bmp") and k in bear_map
    )
    for idx, rel_lower in enumerate(gm_keys, 1):
        bear_rel = bear_map[rel_lower]
        im = review_mod.read(BEAR / bear_rel)
        stage_image(rel_lower, im, f"bearpt:{bear_rel}", "guidemap", f"gm-{idx}", allow_resize_bmp=True)

    # 9. 012-19: 53 Portuguese Field/title/*.tga banners rendered locally onto ZeroPT's 128x16 ornate frame.
    pilai_im = review_mod.read(orig_client_file(client_map["field/title/pilait.tga"])).convert("RGBA")
    blank_strip = pilai_im.crop((19, 2, 34, 15))
    for idx, (fname, label) in enumerate(sorted(FIELD_TITLES.items()), 1):
        rel_lower = f"field/title/{fname}"
        base_im = review_mod.read(orig_client_file(client_map[rel_lower]))
        rendered = render_field_title(base_im, blank_strip, label)
        stage_image(rel_lower, rendered, f"local-render:FieldTitle:{label}", "fieldtitles", f"ft-{idx}", allow_resize_tga=True)

    # 10. 012-20: 42 BearPT English StartImage/login/ & CharSelect/*.tga textures (all G8 in ZeroPT).
    sl_items = []
    for rel_lower in sorted(client_map):
        if not rel_lower.startswith("startimage/login/") or rel_lower.startswith("startimage/login/loading/"):
            continue
        if not rel_lower.endswith((".tga", ".bmp")) or rel_lower not in bear_map:
            continue
        orig_im = review_mod.read(orig_client_file(client_map[rel_lower])).convert("RGBA")
        bear_rel = bear_map[rel_lower]
        bear_im = review_mod.read(BEAR / bear_rel).convert("RGBA")
        if orig_im.size != bear_im.size or orig_im.tobytes() != bear_im.tobytes():
            assert orig_im.size == bear_im.size, (rel_lower, orig_im.size, bear_im.size)
            sl_items.append((rel_lower, bear_rel, bear_im))
    assert len(sl_items) == 42, f"Expected 42 StartImage/login diffs, got {len(sl_items)}"
    for idx, (rel_lower, bear_rel, bear_im) in enumerate(sl_items, 1):
        stage_image(rel_lower, bear_im, f"bearpt:{bear_rel}", "startlogin", f"sl-{idx}", allow_resize_tga=True)

    # 11. 012-20: 2 legacy Shift-JIS skill title BMPs (Magician/3.bmp, Mecha/4.bmp).
    skill_titles = [
        ("image/sinimage/skill/magician/3.bmp", "Royal Wizard"),
        ("image/sinimage/skill/mecha/4.bmp", "Metalion"),
    ]
    for idx, (rel_lower, title_txt) in enumerate(skill_titles, 1):
        im = Image.new("RGBA", (100, 20), (0, 0, 0, 255))
        preview_mod.label(im, (2, 1, 98, 19), title_txt, 12, "#ffffff", "tahomabd")
        stage_image(rel_lower, im, f"local-render:{title_txt}", "extra-bear", f"st-{idx}")

    for key in ("hud", "panels", "bellatra", "main-panels", "extra-bear", "jobtitles", "guidemap", "fieldtitles", "startlogin"):
        make_contact_sheet(sheets[key], OUT / f"contact-{key}.png")

    manifest_path = OUT / "manifest.tsv"
    with manifest_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(["path", "size", "source", "sha256"])
        writer.writerows(sorted(manifest))

    print(
        f"Staged {len(manifest)} UI images into {OUT} "
        f"(opening={opening_count}, hud={hud_count}, panels={panel_count}, "
        f"bellatra={bellatra_count}, extra_fb=1, main_panels={len(main_panel_paths)}, "
        f"extra_bear={len(EXTRA_BEARPT)}, jobtitles={len(JOB_TITLES)}, exitmenu=1, "
        f"guidemap={len(gm_keys)}, fieldtitles={len(FIELD_TITLES)}, "
        f"startlogin={len(sl_items)}, skilltitles={len(skill_titles)})"
    )


if __name__ == "__main__":
    main()
