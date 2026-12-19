"""Stage BearPT Startup Splash, classic 6-tile Login UI, and Loading screens into build/phase024/assets/."""
import csv
import hashlib
import importlib.util
from pathlib import Path
import shutil

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BEAR = ROOT / "refBinaries/BearPT"
PT2026 = ROOT / "refBinaries/Priston_Tale"
OUT = ROOT / "build/phase024/assets"

LOGIN_FILES = [
    "GameLogo1.tga",
    "GameLogo2.tga",
    "GameLogo3.tga",
    "GameLogo4.tga",
    "GameLogo5.tga",
    "GameLogo6.tga",
    "priston_txt.tga",
    "S_login.tga",
    "S_login_.tga",
    "S_New.tga",
    "S_New_.tga",
    "S_Exit.tga",
    "S_Exit_.tga",
]

LOADING_FILES = [
    "Map.bmp",
    "map-ch-matial.bmp",
    "map-ch-mg.bmp",
    "map-ch-ft.bmp",
    "map-all-mrin.bmp",
    "map-all-tscr.bmp",
    "map-logo-RNS.bmp",
]


def load_review_ui():
    spec = importlib.util.spec_from_file_location("review_ui", ROOT / "tools/english-survey/review-ui.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def save_tga_32(dest: Path, im: Image.Image):
    dest.parent.mkdir(parents=True, exist_ok=True)
    rgba = im.convert("RGBA")
    w, h = rgba.size
    header = bytes([
        0, 0, 2,
        0, 0, 0, 0, 0,
        0, 0, 0, 0,
        w & 0xFF, (w >> 8) & 0xFF,
        h & 0xFF, (h >> 8) & 0xFF,
        32, 8,
    ])
    raw = rgba.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes("raw", "BGRA")
    dest.write_bytes(header + raw)
    with Image.open(dest) as check:
        assert check.size == rgba.size and check.convert("RGBA").tobytes() == rgba.tobytes(), dest


def save_bmp_24(dest: Path, im: Image.Image):
    dest.parent.mkdir(parents=True, exist_ok=True)
    rgb = im.convert("RGB")
    rgb.save(dest, format="BMP")
    with Image.open(dest) as check:
        assert check.size == rgb.size and check.convert("RGB").tobytes() == rgb.tobytes(), dest


def make_contact_sheet(items, out_path: Path, cols: int = 4):
    pad = 8
    cw, ch = 320, 210
    rows = (len(items) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cw + pad, max(1, rows) * ch + pad), "#232830")
    draw = ImageDraw.Draw(sheet)
    for idx, (caption, im) in enumerate(items):
        r, c = divmod(idx, cols)
        x0 = pad + c * cw
        y0 = pad + r * ch
        draw.text((x0 + 2, y0 + 2), caption[:48], fill="#ffe4a0")
        thumb = im.convert("RGBA")
        thumb.thumbnail((cw - 12, ch - 24))
        bg = Image.new("RGBA", thumb.size, (35, 40, 48, 255))
        bg.alpha_composite(thumb)
        sheet.paste(bg.convert("RGB"), (x0 + 2, y0 + 18))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)


def build_status_header(out_root: Path):
    bak_status = ROOT / "build/phase024/backup/client/image/Sinimage/Status/Status.bmp"
    src_status = bak_status if bak_status.is_file() else (ROOT / "client/image/Sinimage/Status/Status.bmp")
    src_inven = ROOT / "client/game/GUI/Inventory/Inven.bmp"
    src_skill = ROOT / "client/image/Sinimage/skill/Skil24.bmp"
    assert src_status.is_file() and src_inven.is_file(), "Missing Status.bmp or Inven.bmp"

    status_im = Image.open(src_status).convert("RGB")
    inven_im = Image.open(src_inven).convert("RGB")
    skill_im = Image.open(src_skill).convert("RGB")

    # 1. Extract the golden-scroll header tab (x=666..799, y=0..26) from Inven.bmp.
    tab_x0, tab_x1, tab_h = 666, 799, 26
    tab = inven_im.crop((tab_x0, 0, tab_x1, tab_h)).copy()
    tpx = tab.load()

    # Erase "Inventory" inside the scroll interior (including 'y' descender through y=23) using x=786.
    clean_col = [tpx[786 - tab_x0, y] for y in range(tab_h)]
    for x in range(696 - tab_x0, 785 - tab_x0):
        for y in range(9, 25):
            tpx[x, y] = clean_col[y]

    # Render "Character" in warm bold gold italic matching Skil24 ("Skills") and Inven ("Inventory").
    font = None
    for fpath in [
        "C:/Windows/Fonts/georgiaz.ttf",
        "C:/Windows/Fonts/georgiai.ttf",
        "C:/Windows/Fonts/timesbi.ttf",
        "C:/Windows/Fonts/arialbi.ttf",
    ]:
        if Path(fpath).is_file():
            font = ImageFont.truetype(fpath, 13)
            break
    if font is None:
        font = ImageFont.load_default()

    draw = ImageDraw.Draw(tab)
    text = "Character"
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    box_left, box_right = 696 - tab_x0, 790 - tab_x0
    tx = box_left + (box_right - box_left - tw) // 2 - bbox[0]
    ty = 9 + (11 - th) // 2 - bbox[1]
    for ox, oy in [(-1, 0), (1, 0), (0, -1), (0, 1), (1, 1)]:
        draw.text((tx + ox, ty + oy), text, font=font, fill=(22, 16, 10))
    draw.text((tx, ty), text, font=font, fill=(247, 214, 114))

    # 2. Clean old bronze pill tab on Status.bmp (x=666..800, y=0..28) & extend top border.
    spx = status_im.load()
    for x in range(666, 800):
        for y in range(0, 15):
            spx[x, y] = (0, 0, 0)
        # Replicate clean top frame / panel fill from x=650 across x=666..797.
        src_x = 650 if x < 797 else 799
        for y in range(15, 29):
            spx[x, y] = spx[src_x, y]
    # Preserve clean right edge pixel column (x=797..799) below border
    for y in range(16, 29):
        spx[798, y] = (86, 79, 64)
        spx[799, y] = (0, 0, 0)

    # Composite non-black colorkey pixels of the golden-scroll tab onto Status.bmp.
    for x in range(tab.width):
        for y in range(tab_h):
            rgb = tpx[x, y]
            if rgb != (0, 0, 0):
                spx[tab_x0 + x, y] = rgb

    dest = out_root / "image/Sinimage/Status/Status.bmp"
    save_bmp_24(dest, status_im)

    # Save 3x zoomed comparison preview for visual check.
    zoom = Image.new("RGB", (600, 306), (20, 20, 20))
    zoom.paste(status_im.crop((600, 0, 800, 34)).resize((600, 102), Image.Resampling.NEAREST), (0, 0))
    zoom.paste(skill_im.crop((600, 0, 800, 34)).resize((600, 102), Image.Resampling.NEAREST), (0, 102))
    zoom.paste(inven_im.crop((600, 0, 800, 34)).resize((600, 102), Image.Resampling.NEAREST), (0, 204))
    zoom.save(out_root.parent / "status_header_preview.png")
    return dest, status_im


def main():
    review_ui = load_review_ui()
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True, exist_ok=True)

    manifest = []
    sheet_items = []

    def stage(src_rel: str, dest_rel: str, is_tga: bool, src_root: Path = BEAR, tag: str = "bearpt"):
        src = src_root / src_rel
        assert src.is_file(), f"Missing {tag} source: {src}"
        im = review_ui.read(src)
        dest = OUT / dest_rel
        if is_tga:
            save_tga_32(dest, im)
        else:
            save_bmp_24(dest, im)
        digest = hashlib.sha256(dest.read_bytes()).hexdigest()
        manifest.append([dest_rel, f"{im.width}x{im.height}", f"{tag}:{src_rel}", digest])
        sheet_items.append((f"{dest_rel} ({im.width}x{im.height})", im))

    # 1. Startup splash (500x300).
    stage("image/logo.bmp", "image/logo.bmp", is_tga=False)

    # 2. Classic 6-tile Login UI (13 files).
    for fn in LOGIN_FILES:
        stage(f"StartImage/Opening/{fn}", f"StartImage/Opening/{fn}", is_tga=True)

    # 3. Full-frame text-free Loading screens from Priston_Tale 2026 (7 unique 800x600 BMPs).
    for fn in LOADING_FILES:
        stage(f"StartImage/Login/Loading/{fn}", f"StartImage/Login/Loading/{fn}", is_tga=False, src_root=PT2026, tag="pt2026")

    # 4. Opening 3D NPC & Babel textures relocated under StartImage/Opening/{npc,babel}.
    for sub in ("npc", "babel"):
        src_dir = ROOT / "client/StartImage" / sub
        assert src_dir.is_dir(), f"Missing Opening sub-asset dir: {src_dir}"
        for src in sorted(src_dir.iterdir()):
            if src.is_file():
                dest_rel = f"StartImage/Opening/{sub}/{src.name}"
                dest = OUT / dest_rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest)
                digest = hashlib.sha256(dest.read_bytes()).hexdigest()
                manifest.append([dest_rel, f"{dest.stat().st_size}B", f"client:StartImage/{sub}/{src.name}", digest])

    # 5. Status.bmp ornate golden-scroll "Character" header tab matching Skills & Inventory.
    status_dest, status_im = build_status_header(OUT)
    status_rel = "image/Sinimage/Status/Status.bmp"
    manifest.append([status_rel, f"{status_im.width}x{status_im.height}", "patched:Inven_scroll+Status", hashlib.sha256(status_dest.read_bytes()).hexdigest()])

    with (OUT / "manifest.tsv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(["path", "size", "source", "sha256"])
        writer.writerows(sorted(manifest))

    contact_path = OUT.parent / "contact-phase024.png"
    make_contact_sheet(sheet_items, contact_path)
    print(f"Staged {len(manifest)} Phase 024 assets into {OUT} and wrote {contact_path}")


if __name__ == "__main__":
    main()
