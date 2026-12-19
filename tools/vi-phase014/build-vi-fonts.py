#!/usr/bin/env python3
"""Generate UTF-8 Vietnamese Tahoma BMFont atlases (.fnt + _0.tga) for ZeroPT.

Writes to:
  build/phase014/stage/vi/game/Font/normal.fnt
  build/phase014/stage/vi/game/Font/normal_0.tga
  build/phase014/stage/vi/game/Font/bold.fnt
  build/phase014/stage/vi/game/Font/bold_0.tga
  build/phase014/font-preview.png
"""
from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
OUT_FONT = ROOT / "build/phase014/stage/vi/game/Font"
OUT_PREVIEW = ROOT / "build/phase014/font-preview.png"


def collect_codepoints() -> list[int]:
    cps = set(range(0x20, 0x7F))
    cps.update(range(0xA0, 0x100))
    # Latin Extended-A / B letters used in Vietnamese:
    cps.update([0x0102, 0x0103, 0x0110, 0x0111, 0x0128, 0x0129, 0x0168, 0x0169, 0x01A0, 0x01A1, 0x01AF, 0x01B0])
    # Latin Extended Additional (Vietnamese stacked diacritics 1EA0..1EF9)
    cps.update(range(0x1EA0, 0x1EFA))
    # Common typography & game UI symbols
    cps.update([0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D, 0x2022, 0x2026, 0x20AB, 0x20AC,
                0x2190, 0x2191, 0x2192, 0x2193])
    return sorted(cps)


def build_atlas(ttf_path: Path, bold: bool, fnt_name: str, tga_name: str) -> None:
    font = ImageFont.truetype(str(ttf_path), 13)
    cps = collect_codepoints()

    # Probe vertical bounds so no stacked accent is ever clipped.
    min_top = 0
    max_bot = 0
    for cp in cps:
        ch = chr(cp)
        bb = font.getbbox(ch, anchor="ls")
        if bb:
            min_top = min(min_top, bb[1])
            max_bot = max(max_bot, bb[3])

    baseline = max(13, -min_top)
    cell_h = max(16, baseline + max_bot)
    y_shift = 13 - baseline  # Keep baseline visually aligned with EN normal.fnt (base=13)

    atlas_w, atlas_h = 512, 512
    # Start alpha=0 white pixels so RGB channels match normal_0.tga / bold_0.tga
    atlas = Image.new("RGBA", (atlas_w, atlas_h), (255, 255, 255, 0))
    alpha_mask = Image.new("L", (atlas_w, atlas_h), 0)
    mask_draw = ImageDraw.Draw(alpha_mask)

    entries = []
    cur_x, cur_y = 1, 1
    row_h = cell_h + 1
    for cp in cps:
        ch = chr(cp)
        x_adv = max(1, int(round(font.getlength(ch))))
        bb = font.getbbox(ch, anchor="ls")
        if bb:
            x0, _, x1, _ = bb
            xoff = min(0, x0)
            glyph_w = max(x_adv, x1 - xoff)
        else:
            xoff = 0
            glyph_w = x_adv

        if cur_x + glyph_w + 1 >= atlas_w:
            cur_x = 1
            cur_y += row_h
        assert cur_y + cell_h + 1 < atlas_h, f"Atlas overflow at codepoint U+{cp:04X}"

        if ch != " ":
            mask_draw.text((cur_x - xoff, cur_y + baseline), ch, fill=255, font=font, anchor="ls")

        entries.append((cp, cur_x, cur_y, glyph_w, cell_h, xoff, y_shift, x_adv))
        cur_x += glyph_w + 1

    # Transfer rendered grayscale coverage directly into alpha channel over pure white RGB
    r, g, b, _ = atlas.split()
    atlas = Image.merge("RGBA", (r, g, b, alpha_mask))

    OUT_FONT.mkdir(parents=True, exist_ok=True)
    tga_path = OUT_FONT / tga_name
    atlas.save(tga_path, format="TGA", compression=None)

    lines = [
        f'info face="Tahoma" size=16 bold={1 if bold else 0} italic=0 charset="UNICODE" unicode=1 stretchH=100 smooth=0 aa=1 padding=0,0,0,0 spacing=1,1 outline=0',
        f"common lineHeight=16 base=13 scaleW={atlas_w} scaleH={atlas_h} pages=1 packed=0 alphaChnl=2 redChnl=4 greenChnl=4 blueChnl=4",
        f'page id=0 file="{tga_name}"',
        f"chars count={len(entries)}",
    ]
    for cp, x, y, w, h, xoff, yoff, xadv in entries:
        lines.append(f"char id={cp}   x={x}     y={y}     width={w}     height={h}    xoffset={xoff}     yoffset={yoff}     xadvance={xadv}     page=0  chnl=15")

    fnt_path = OUT_FONT / fnt_name
    fnt_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Built {fnt_name} + {tga_name}: {len(entries)} glyphs, cell_h={cell_h}, baseline={baseline}, yoffset={y_shift}")


def render_preview() -> None:
    def load_fnt(path: Path):
        chars = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.startswith("char "):
                continue
            kv = dict(tok.split("=", 1) for tok in line.split()[1:])
            chars[int(kv["id"])] = {k: int(v) for k, v in kv.items()}
        return chars

    samples = [
        ("normal", "Sức mạnh: 113  Nhanh nhẹn: 35  Sinh lực: 246/246"),
        ("bold",   "Chào mừng đến với Zero Priston Tale - Phiên bản Tiếng Việt!"),
        ("normal", "Nhiệm vụ Thử thách cấp 100: Tiêu diệt Ác ma Fury tại Thung lũng!"),
        ("bold",   "Giáp Hoàng Gia (+12) | Tấn công: 45-68 | Tỉ lệ đỡ đòn: 18%"),
    ]
    n_chars = load_fnt(OUT_FONT / "normal.fnt")
    b_chars = load_fnt(OUT_FONT / "bold.fnt")
    n_img = Image.open(OUT_FONT / "normal_0.tga")
    b_img = Image.open(OUT_FONT / "bold_0.tga")

    prev = Image.new("RGBA", (620, 110), (24, 24, 30, 255))
    y = 14
    for kind, text in samples:
        cmap = b_chars if kind == "bold" else n_chars
        src = b_img if kind == "bold" else n_img
        x = 14
        for ch in text:
            g = cmap.get(ord(ch), cmap[ord("?")])
            crop = src.crop((g["x"], g["y"], g["x"] + g["width"], g["y"] + g["height"]))
            prev.alpha_composite(crop, (x + g["xoffset"], y + g["yoffset"]))
            x += g["xadvance"]
        y += 22
    OUT_PREVIEW.parent.mkdir(parents=True, exist_ok=True)
    prev.save(OUT_PREVIEW)
    print(f"Saved preview -> {OUT_PREVIEW}")


def main() -> int:
    build_atlas(Path("C:/Windows/Fonts/tahoma.ttf"), False, "normal.fnt", "normal_0.tga")
    build_atlas(Path("C:/Windows/Fonts/tahomabd.ttf"), True, "bold.fnt", "bold_0.tga")
    render_preview()
    return 0


if __name__ == "__main__":
    sys.exit(main())
