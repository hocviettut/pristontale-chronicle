#!/usr/bin/env python3
"""Stage Vietnamese UI sprites for Phase 014 into build/phase014/stage/vi/.

Reads refBinaries/Priston_Tale and client/ read-only (D023).
Applies all ui-vi-overrides.tsv rules (render, redraw, relabel), preserves Phase 024
dimensions and hitboxes (Status.bmp, ExitMenu.tga 128x64, Login 64x32 buttons), and
saves valid uncompressed BMP/TGA files verified pixel-for-pixel via Pillow.
"""
import csv
import hashlib
import importlib.util
from pathlib import Path
import shutil
import sys
import unicodedata

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
SURVEY = ROOT / "tools/english-survey"
CLIENT = ROOT / "client"
PT2026 = ROOT / "refBinaries/Priston_Tale"
OUT = ROOT / "build/phase014/stage/vi"
FONT = Path("C:/Windows/Fonts")


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


FIELD_TITLES_VI = {
    "ancientwt.tga": "VŨ KHÍ CỔ ĐẠI",
    "ba1t.tga": "ĐẤU TRƯỜNG",
    "boss.tga": "HANG KELVEZU",
    "castlet.tga": "BLESS CASTLE",
    "dc1t.tga": "HANG TỐI",
    "dcavet.tga": "THÁNH ĐƯỜNG TỐI",
    "de-1t.tga": "ĐẤT BỊ QUÊN",
    "de-2t.tga": "ỐC ĐẢO",
    "de-3t.tga": "CHIẾN TRƯỜNG CỔ",
    "de-4t.tga": "ĐẤT CẤM",
    "dun-1t.tga": "HẦM NGỤC CỔ 1",
    "dun-2t.tga": "HẦM NGỤC CỔ 2",
    "dun-3t.tga": "HẦM NGỤC CỔ 3",
    "dun-4t.tga": "ĐỀN NGUYỀN RỦA 1",
    "dun-5t.tga": "ĐỀN NGUYỀN RỦA 2",
    "dun-6t.tga": "ĐỀN NGUYỀN RỦA 3",
    "dun-7t.tga": "THÁP VÔ TẬN 1",
    "dun-8t.tga": "THÁP VÔ TẬN 2",
    "dun-9t.tga": "THÁP VÔ TẬN 3",
    "fore-1t.tga": "VƯỜN TỰ DO",
    "fore-2t.tga": "RỪNG ACACIA",
    "fore-3t.tga": "RỪNG TRÚC",
    "forever-fall-01t.tga": "ĐƯỜNG TỚI GIÓ",
    "forever-fall-02t.tga": "THUNG LŨNG YÊN",
    "forever-fall-03t.tga": "RỪNG HOÀNG HÔN",
    "forever-fall-04t.tga": "RỪNG LINH HỒN",
    "greedyt.tga": "HỒ THAM LAM",
    "ice1t.tga": "THUNG LŨNG BĂNG",
    "ice2t.tga": "THÁNH ĐƯỜNG BĂNG",
    "iron-1t.tga": "ĐƯỜNG RAY HỖN LOẠN",
    "iron-2t.tga": "TRÁI TIM PERUM",
    "iron3t.tga": "LÕI SẮT",
    "lost3t.tga": "ĐẢO TỬ THẦN",
    "lostt.tga": "ĐẢO THẤT LẠC",
    "losttemplet.tga": "ĐỀN THẤT LẠC",
    "mart.tga": "TÀN TÍCH VỰC",
    "mcavet.tga": "HANG TỔ ONG",
    "mine-1t.tga": "MỎ BĂNG TẦNG 1",
    "old_dun-1t.tga": "HANG CỔ 1",
    "old_dun-2t.tga": "HANG CỔ 2",
    "old_dun-3t.tga": "HANG CỔ 3",
    "old_fore-1t.tga": "RỪNG BÍ ẨN 1",
    "old_fore-2t.tga": "RỪNG BÍ ẨN 2",
    "old_fore-3t.tga": "RỪNG BÍ ẨN 3",
    "ruin-1t.tga": "ĐẤT NGUYỀN RỦA",
    "ruin-2t.tga": "LÀNG RUINEN",
    "ruin-3t.tga": "LÂU ĐÀI MẤT TÍCH",
    "ruin-4t.tga": "NƠI ẨN NÁU CỔ",
    "sanc1t.tga": "LÃNG QUÊN 1",
    "sanc2t.tga": "LÃNG QUÊN 2",
    "slabt.tga": "PHÒNG THÍ NGHIỆM",
    "sod-2t.tga": "ĐỀN NHIỆT HUYẾT",
    "tcavet.tga": "HANG NẤM",
}

VI_CARDS = {
    53: ((68, 48, 254, 118), "Cung thủ", "Cung thủ dùng cung nỏ để\ntấn công chính xác từ xa."),
    54: ((2, 107, 255, 208), "Sát thủ", "Chiến binh Tempskron sử dụng\nsong đao, ẩn thân và độc\nđể hạ gục kẻ địch."),
    55: ((6, 31, 174, 134), "Chiến nữ", "Chiến nữ cường hóa lao\nđể tấn công từ khoảng cách xa."),
    56: ((10, 125, 209, 195), "Chiến binh", "Chiến binh nổi bật ở cận chiến\nvới những đòn rìu uy lực."),
    57: ((3, 75, 177, 177), "Hiệp sĩ", "Hiệp sĩ tộc Morion rèn\nsức mạnh từ đức tin và\nlòng quả cảm."),
    58: ((8, 142, 202, 196), "Cơ khí", "Cơ khí sử dụng đa dạng\nvũ khí và trang bị cơ giới."),
    59: ((2, 8, 210, 159), "Pháp sư", "Pháp sư điều khiển nguyên tố,\ntriệu hồi sức mạnh đất trời\nvà tinh tú trong chiến trận."),
    60: ((59, 105, 251, 176), "Thương thủ", "Thương thủ ẩn mình và ra\nđòn chí mạng bằng lưỡi hái."),
    61: ((6, 98, 208, 184), "Tiên nữ", "Tiên nữ dùng phép thánh\nhồi phục đồng đội và điều\nkhiển sức mạnh tự nhiên."),
    62: ((42, 101, 254, 205), "Thầy cúng", "Thầy cúng mượn sức mạnh\nhắc ám và linh hồn hộ mệnh."),
}


def vi_label(im: Image.Image, box: tuple[int, int, int, int], text: str, size: int,
             color: str = "#fff2d3", bold: bool = True, stroke: int = 0, align: str = "center") -> None:
    x, y, right, bottom = box
    font_file = FONT / ("tahomabd.ttf" if bold else "tahoma.ttf")
    draw = ImageDraw.Draw(im)
    text = unicodedata.normalize("NFC", text)
    f = None
    a = b = c = d = 0
    for pt in range(size, 6, -1):
        cand = ImageFont.truetype(str(font_file), pt)
        a, b, c, d = draw.multiline_textbbox((0, 0), text, cand, spacing=2, stroke_width=stroke)
        if c - a <= right - x and d - b <= bottom - y:
            f = cand
            break
    if f is None:
        f = ImageFont.truetype(str(font_file), 7)
        a, b, c, d = draw.multiline_textbbox((0, 0), text, f, spacing=2, stroke_width=stroke)
    dx = (right - x - c + a) // 2 if align == "center" else 0
    draw.multiline_text(
        (x + dx - a, y + (bottom - y - d + b) // 2 - b),
        text,
        font=f,
        fill=color,
        spacing=2,
        align=align,
        stroke_width=stroke,
        stroke_fill="#120c09",
    )


def render_vi_opening_item(i: int, im: Image.Image, preview_mod, override_txt: str | None = None) -> None:
    strip = preview_mod.strip
    GOLD = "#ffe4a0"
    if i in (19, 21, 27):
        strip(im, (27, 6, 84, 18))
        txt = override_txt or {19: "THOÁT", 21: "HỖ TRỢ", 27: "Cài đặt"}[i]
        vi_label(im, (22, 4, 88, 19), txt, 10, GOLD, bold=True)
    elif i in (33, 34, 95):
        im.paste((23, 16, 15, 255), (3, 2, im.width - 3, 20))
        vi_label(im, (3, 2, im.width - 3, 20), override_txt or "", 11, bold=False)
    elif i in (76, 77):
        im.paste((0, 0, 0, 255), (34, 0, 120, 30))
        vi_label(im, (35, 1, 119, 29), override_txt or "Rời clan", 14, "#ffe44a" if i == 76 else "#aba086", bold=True)
    elif i == 143:
        im.paste((0, 0, 0, 255), (0, 0, 57, 14))
        vi_label(im, (0, 0, 57, 14), override_txt or "Lính thuê", 11, "#31f8da", bold=True)
    elif i == 41:
        for y, title in ((9, "TÀI KHOẢN"), (58, "MẬT KHẨU")):
            im.paste(im.getpixel((2, y)), (9, y, 104, y + 12))
            vi_label(im, (10, y, 112, y + 12), title, 10, bold=False, align="left")
    elif i == 42:
        im.paste((0, 0, 0, 0), (49, 8, 112, 113))
        for j, name in enumerate(("Bang hội", "Tên", "Cấp độ", "Bộ tộc", "Lớp")):
            vi_label(im, (42, 11 + j * 20, 108, 31 + j * 20), name, 13, bold=True, stroke=1)
    elif 43 <= i <= 49:
        title, cx = [("Tạo mới", 72), ("Quay lại", 64), ("Không", 32), ("Xóa", 54),
                     ("Thoát", 54), ("Có", 32), ("Xác nhận", 72)][i - 43]
        width = 18 if i in (45, 48) else 32
        # Fill interior with smooth dark-bronze button gradient matching the original button center
        # instead of stretching the gold scroll border into horizontal stripes.
        draw_b = ImageDraw.Draw(im)
        x0, y0, x1, y1 = cx - width, 8, cx + width, 23
        for row_y in range(y0, y1):
            t = (row_y - y0) / max(1, (y1 - y0 - 1))
            r = int(68 * (1 - t) + 34 * t)
            g = int(43 * (1 - t) + 19 * t)
            b = int(20 * (1 - t) + 9 * t)
            draw_b.line((x0, row_y, x1 - 1, row_y), fill=(r, g, b, 255))
        vi_label(im, (x0, y0, x1, y1), title, 11, GOLD, bold=True, stroke=1)
    elif i == 50:
        strip(im, (46, 21, 210, 39), axis=1)
        vi_label(im, (44, 20, 212, 41), "Tạo nhân vật", 15, bold=True, stroke=1)
    elif i in (51, 52):
        im.paste((0, 0, 0, 0), (0, 0, *im.size))
        if i == 51:
            box, title, body = (4, 6, 252, 118), "Morion", "Người Morion sống ở phương Bắc.\nHọ rèn luyện thể chất và tinh\nthần, dùng phép thuật và cầu\nnguyện trong chiến đấu."
        else:
            box, title, body = (4, 6, 252, 96), "Tempskron", "Người Tempskron sống ở phương\nNam, tinh thông công nghệ và\nvận hành máy móc chiến đấu."
        x, y, r, b = box
        panel = Image.new("RGBA", (r - x, b - y))
        pdraw = ImageDraw.Draw(panel)
        for j in range(panel.width):
            strength = 1 - (j / panel.width) ** 3 * 0.7
            pdraw.line((j, 0, j, panel.height), fill=(13, 12, 17, int(190 * strength)))
            pdraw.point((j, 0), fill=(216, 175, 102, int(245 * strength)))
        im.alpha_composite(panel, (x, y))
        vi_label(im, (x + 6, y + 3, r - 3, y + 20), title, 14, GOLD, bold=True, stroke=1, align="left")
        vi_label(im, (x + 6, y + 20, r - 3, b - 2), body, 12, bold=False, stroke=1, align="left")
    elif i in VI_CARDS:
        box, title, body = VI_CARDS[i]
        x, y, r, b = box
        if im.getbbox():
            im.paste(preview_mod.clean_caption(im.crop(box)), box)
        panel = Image.new("RGBA", (r - x, b - y))
        pdraw = ImageDraw.Draw(panel)
        for j in range(panel.width):
            strength = 1 - (j / panel.width) ** 3 * 0.7
            pdraw.line((j, 0, j, panel.height), fill=(13, 12, 17, int(190 * strength)))
            pdraw.point((j, 0), fill=(216, 175, 102, int(245 * strength)))
        im.alpha_composite(panel, (x, y))
        vi_label(im, (x + 6, y + 3, r - 3, y + 20), title, 14, GOLD, bold=True, stroke=1, align="left")
        vi_label(im, (x + 6, y + 20, r - 3, min(y + 84, b - 2)), body, 12, bold=False, stroke=1, align="left")
    elif 63 <= i <= 66:
        strip(im, (21, 7, 106, 25), axis=1)
        color = {63: "#bff899", 64: "#799769", 65: "#baf8ff", 66: "#789599"}[i]
        vi_label(im, (18, 6, 110, 26), "Sát thủ" if i < 65 else "Thầy cúng", 14, color, bold=True, stroke=1)
    elif i == 67:
        im.paste((0, 0, 0, 0), (0, 0, *im.size))
        for j, title in enumerate(("Chọn Nhân vật", "Chọn Bộ tộc", "Chọn Lớp", "Chọn Mặt")):
            vi_label(im, (1, j * 30, 127, j * 30 + 30), title, 14, "#ffce69", bold=True, stroke=1)
    elif i == 68:
        strip(im, (11, 23, 235, 41), axis=1)
        vi_label(im, (12, 17, 234, 45), "CÀI ĐẶT TRÒ CHƠI", 17, GOLD, bold=True, stroke=1)
    elif i == 69:
        strip(im, (240, 9, 320, 24), axis=1)
        vi_label(im, (236, 8, 324, 24), "CÀI ĐẶT", 12, bold=True)


def render_vi_main_panel(rel_lower: str, im: Image.Image, preview_mod) -> Image.Image:
    strip = preview_mod.strip
    if rel_lower == "game/gui/inventory/inven.bmp":
        bg = im.crop((774, 12, 777, 25)).resize((96, 14))
        im.paste(bg, (682, 11))
        vi_label(im, (682, 10, 778, 25), "Hành trang", 12, "#ffd76e", bold=True, stroke=1)
    elif rel_lower in ("image/sinimage/skill/skil24.bmp", "image/sinimage/skill/skil25.bmp"):
        bg = im.crop((780, 12, 783, 25)).resize((96, 14))
        im.paste(bg, (686, 11))
        vi_label(im, (686, 10, 782, 25), "Kỹ năng", 12, "#ffd76e", bold=True, stroke=1)
    elif rel_lower in ("image/sinimage/shopall/shop-1.bmp", "image/sinimage/shopall/shop-2.bmp"):
        title = "KHO ĐỒ" if rel_lower.endswith("shop-1.bmp") else "CỬA HÀNG CÁ NHÂN"
        im.paste((24, 19, 15, 255), (100, 17, 244, 33))
        vi_label(im, (96, 16, 248, 32), title, 11, "#e8dcc4", bold=True, stroke=1)
    elif rel_lower == "image/sinimage/shopall/title_trade.bmp":
        im.paste((24, 19, 15, 255), (14, 7, 97, 21))
        vi_label(im, (14, 7, 97, 21), "GIAO DỊCH", 11, "#e8dcc4", bold=True, stroke=1)
    elif rel_lower == "image/sinimage/shopall/craftitem/mresetmain.bmp":
        strip(im, (195, 31, 275, 46), axis=1)
        vi_label(im, (180, 29, 288, 47), "ĐÁ PHÉP", 11, "#d8cfbc", bold=False, stroke=1)
    elif rel_lower == "image/sinimage/shopall/manufacture/manufacturemain.bmp":
        strip(im, (34, 31, 116, 46), axis=1)
        vi_label(im, (24, 29, 124, 47), "CÔNG THỨC", 11, "#d8cfbc", bold=False, stroke=1)
        strip(im, (195, 31, 275, 46), axis=1)
        vi_label(im, (180, 29, 288, 47), "NGỌC", 11, "#d8cfbc", bold=False, stroke=1)
    elif rel_lower == "image/sinimage/shopall/smeltingitem/smeltingmain.bmp":
        strip(im, (34, 31, 116, 46), axis=1)
        vi_label(im, (24, 29, 124, 47), "TINH THỂ", 11, "#d8cfbc", bold=False, stroke=1)
    elif rel_lower == "image/sinimage/status/status.bmp":
        bg = im.crop((780, 12, 783, 25)).resize((96, 14))
        im.paste(bg, (686, 11))
        vi_label(im, (686, 10, 782, 25), "Nhân vật", 12, "#ffd76e", bold=True, stroke=1)
        for box, txt in (
            ((12, 46, 62, 60), "DANH HIỆU"),
            ((12, 66, 62, 80), "TÊN"),
            ((12, 86, 62, 100), "BANG"),
            ((12, 106, 62, 120), "CẤP ĐỘ"),
        ):
            strip(im, box, axis=1)
            vi_label(im, box, txt, 9, "#b8b09c", bold=False, stroke=1)
        strip(im, (8, 156, 64, 195), axis=1)
        vi_label(im, (8, 158, 63, 192), "CẤP SAU", 9, "#b8b09c", bold=False, stroke=1)
        strip(im, (186, 104, 236, 118), axis=1)
        vi_label(im, (184, 104, 238, 118), "CHÍ MẠNG", 9, "#b8b09c", bold=False, stroke=1)
        strip(im, (186, 124, 236, 138), axis=1)
        vi_label(im, (184, 124, 238, 138), "ĐỠ ĐÒN", 9, "#b8b09c", bold=False, stroke=1)
        strip(im, (186, 144, 236, 158), axis=1)
        vi_label(im, (184, 144, 238, 158), "NÉ TRÁNH", 9, "#b8b09c", bold=False, stroke=1)
        strip(im, (336, 85, 372, 100), axis=1)
        vi_label(im, (332, 84, 376, 100), "THỂ LỰC", 9, "#b8b09c", bold=False, stroke=1)
        for box, txt in (
            ((486, 35, 562, 50), "SỨC MẠNH"),
            ((486, 55, 562, 70), "TINH THẦN"),
            ((486, 75, 562, 90), "TÀI NĂNG"),
            ((486, 95, 562, 110), "NHANH NHẸN"),
            ((486, 115, 562, 130), "SINH LỰC"),
            ((486, 135, 562, 150), "ĐIỂM DƯ"),
        ):
            strip(im, box, axis=1)
            vi_label(im, box, txt, 9, "#b8b09c", bold=False, stroke=1)
        for box, txt in (
            ((636, 55, 710, 70), "TỈ LỆ ĐÁNH"),
            ((636, 75, 710, 90), "SỨC ĐÁNH"),
            ((636, 95, 710, 110), "PHÒNG THỦ"),
            ((636, 115, 710, 130), "HẤP THỤ"),
            ((636, 135, 710, 150), "TỐC ĐỘ"),
        ):
            strip(im, box, axis=1)
            vi_label(im, box, txt, 9, "#b8b09c", bold=False, stroke=1)
    elif rel_lower == "image/sinimage/status/statuspoint.bmp":
        strip(im, (2, 2, 47, 17), axis=1)
        vi_label(im, (1, 1, 47, 18), "ĐIỂM DƯ", 9, "#b8b09c", bold=False, stroke=1)
    elif rel_lower == "image/sinimage/shopall/tradebutton/tradebuttonmain.tga":
        bg = im.getpixel((10, 34))
        im.paste(bg, (8, 36, 168, 59))
        vi_label(im, (8, 37, 168, 57), "Đề nghị giao dịch", 11, "#b8b09c", bold=False, stroke=1)
    elif rel_lower == "image/party/tittle-clan.tga":
        im.paste((36, 30, 24, 255), (65, 6, 120, 26))
        vi_label(im, (65, 7, 120, 25), "TỔ ĐỘI", 10, "#d8cfbc", bold=False, stroke=1)
        im.paste((36, 30, 24, 255), (125, 6, 180, 26))
        vi_label(im, (125, 7, 180, 25), "BẠN BÈ", 10, "#d8cfbc", bold=False, stroke=1)
    elif rel_lower == "image/sinimage/indishop/indishop_expt2.bmp":
        im.paste((23, 16, 15, 255), (3, 2, 80, 20))
        vi_label(im, (3, 2, 80, 20), "Sửa thông báo", 9, "#fff2d3", bold=False)
    return im


def render_login_btn_vi(im: Image.Image, label_txt: str, hover: bool, preview_mod) -> Image.Image:
    im = im.convert("RGBA")
    preview_mod.strip(im, (5, 7, 59, 25), axis=1)
    color = "#ffe488" if hover else "#f2ead6"
    vi_label(im, (3, 6, 61, 26), label_txt, 11, color, bold=True, stroke=1)
    return im


def render_vi_bellatra_ok(im: Image.Image) -> Image.Image:
    bg = im.crop((10, 5, 13, 15)).resize((56, 10))
    im.paste(bg, (10, 5))
    vi_label(im, (4, 2, im.width - 4, im.height - 2), "VÀO", 11, "#f3ebd8", bold=True, stroke=1)
    return im


def render_vi_bellatra_window(im: Image.Image, ok_im: Image.Image) -> Image.Image:
    tile = im.crop((14, 160, 301, 180))
    for y in range(178, 348, tile.height):
        h = min(tile.height, 348 - y)
        im.paste(tile.crop((0, 0, tile.width, h)), (14, y))
    draw = ImageDraw.Draw(im)
    f = ImageFont.truetype(str(FONT / "tahoma.ttf"), 11)
    lines = [
        (185, "Bellatra là đấu trường sinh tồn đồng đội,\nđưa bạn đến vùng đất phía bắc thị trấn Navisko.", "#c2c2c2"),
        (231, "Đấu trường S.o.D sẽ đóng đúng giờ, hãy nhanh chân!", "#b53c34"),
        (277, "Phí tham dự được tính theo công thức:\nPhí vào = Cấp nhân vật x 2,500 vàng.", "#c2c2c2"),
    ]
    for y, text, color in lines:
        a, b, c, d = draw.multiline_textbbox((0, 0), text, font=f, spacing=4, align="center")
        x = (im.width - (c - a)) // 2 - a
        draw.multiline_text((x, y - b), text, font=f, fill=color, spacing=4, align="center")
    bx = (im.width - ok_im.width) // 2
    im.alpha_composite(ok_im, (bx, 323))
    return im


def render_vi_field_title(base_im: Image.Image, blank_strip: Image.Image, label: str) -> Image.Image:
    im = base_im.convert("RGBA")
    for x in range(17, 111, blank_strip.width):
        w = min(blank_strip.width, 111 - x)
        im.paste(blank_strip.crop((0, 0, w, blank_strip.height)), (x, 2))
    draw = ImageDraw.Draw(im)
    font = ImageFont.truetype(str(FONT / "tahoma.ttf"), 9)
    a, b, c, d = draw.textbbox((0, 0), label, font=font, stroke_width=1)
    if c - a > 92:
        font = ImageFont.truetype(str(FONT / "tahoma.ttf"), 8)
        a, b, c, d = draw.textbbox((0, 0), label, font=font, stroke_width=1)
    x = 17 + (94 - (c - a)) // 2 - a
    y = 3 + (11 - (d - b)) // 2 - b
    draw.text((x, y), label, font=font, fill="#e8e2d5", stroke_width=1, stroke_fill="#181512")
    return im


def main() -> int:
    review_mod = load_module("review_ui", SURVEY / "review-ui.py")
    preview_mod = load_module("preview_opening", SURVEY / "preview-opening.py")
    stage_en_mod = load_module("stage_ui_en", SURVEY / "stage-ui-en.py")

    client_map = stage_en_mod.build_case_map(CLIENT)
    with (SURVEY / "ui-012-11.tsv").open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    with (SURVEY / "ui-vi-overrides.tsv").open(encoding="utf-8") as stream:
        ovr = {int(r["id"]): r for r in csv.DictReader(stream, delimiter="\t")}

    manifest = []

    def emit(rel_lower: str, im: Image.Image, source_desc: str, allow_diff_size: bool = False) -> None:
        actual_rel = client_map[rel_lower]
        src = CLIENT / actual_rel
        dest = OUT / actual_rel
        if not allow_diff_size:
            with review_mod.read(src) as orig:
                assert orig.size == im.size, (actual_rel, orig.size, im.size)
        if src.suffix.lower() == ".bmp":
            stage_en_mod.save_resized_bmp(dest, im)
        else:
            stage_en_mod.save_resized_tga(dest, im)
        digest = hashlib.sha256(dest.read_bytes()).hexdigest()
        manifest.append([actual_rel, f"{im.width}x{im.height}", source_desc, digest])

    # 1. All 012-11 rows (opening renders + 41 override rules + PT2026 same-size Vietnamese sprites)
    ok_rendered = None
    c_opening = c_render = c_pt2026 = 0

    for row in rows:
        i = int(row["id"])
        batch = row["batch"]
        rel_lower = row["path"].lower()
        actual_rel = client_map[rel_lower]
        src = CLIENT / actual_rel
        rule = ovr.get(i)

        if i == 20:
            # ExitMenu.tga 128x64 built below from Option.bmp + Exit.bmp
            continue

        if batch == "opening" or i == 19:
            im = review_mod.read(src)
            txt = rule["vi"] if (rule and rule["action"] in ("render", "redraw")) else None
            render_vi_opening_item(i, im, preview_mod, txt)
            emit(rel_lower, im, f"vi-render:id={i}")
            c_opening += 1
            continue

        if rule and rule["action"] == "render":
            im = review_mod.read(src)
            render_vi_opening_item(i, im, preview_mod, rule["vi"])
            emit(rel_lower, im, f"vi-override-render:{rule['vi']}")
            c_render += 1
            continue

        if i == 1:
            im = review_mod.read(src)
            ok_rendered = render_vi_bellatra_ok(im)
            emit(rel_lower, ok_rendered, "vi-render:BellatraOK")
            c_render += 1
            continue

        if i == 2:
            if ok_rendered is None:
                ok_rendered = render_vi_bellatra_ok(review_mod.read(CLIENT / client_map["game/gui/bellatra/ok.tga"]))
            im = render_vi_bellatra_window(review_mod.read(src), ok_rendered)
            emit(rel_lower, im, "vi-render:BellatraWindow")
            c_render += 1
            continue

        # Relabel items in ui-vi-overrides where PT2026 retained English artwork:
        if rule and rule["action"] == "relabel":
            im = review_mod.read(src)
            if rel_lower in ("image/sinimage/status/regiinfo/bioinfo.bmp", "image/sinimage/status/regiinfo/fireinfo.bmp",
                             "image/sinimage/status/regiinfo/iceinfo.bmp", "image/sinimage/status/regiinfo/lightinfo.bmp",
                             "image/sinimage/status/regiinfo/poisoninfo.bmp"):
                im.paste((18, 16, 14, 255), (0, 0, im.width, im.height))
                vi_label(im, (1, 1, im.width - 1, im.height - 1), rule["vi"], 11, "#fff2d3", bold=False)
                emit(rel_lower, im, f"vi-relabel:{rule['vi']}")
                c_render += 1
                continue
            if rel_lower in ("image/sinimage/shopall/tabattack.bmp", "image/sinimage/shopall/tabattack0.bmp",
                             "image/sinimage/shopall/tabdefense.bmp", "image/sinimage/shopall/tabdefense0.bmp"):
                col = "#ffe4a0" if rel_lower.endswith("0.bmp") else "#d4c8ae"
                # Keep the axe/armor icon (y=0..30) intact; replace only the WEP/AMR text band below it.
                im.paste((24, 19, 15, 255), (3, 31, im.width - 3, im.height - 2))
                vi_label(im, (2, 30, im.width - 2, im.height - 2), rule["vi"], 10, col, bold=True, stroke=1)
                emit(rel_lower, im, f"vi-relabel:{rule['vi']}")
                c_render += 1
                continue
            if rel_lower in ("image/sinimage/help/g_help-off.bmp", "image/sinimage/help/g_help-on.bmp"):
                col = "#90ff90" if rel_lower.endswith("-on.bmp") else "#d0c8b0"
                preview_mod.strip(im, (3, 2, im.width - 3, im.height - 2), axis=1)
                vi_label(im, (2, 1, im.width - 2, im.height - 1), rule["vi"], 10, col, bold=True)
                emit(rel_lower, im, f"vi-relabel:{rule['vi']}")
                c_render += 1
                continue
            if rel_lower == "image/sinimage/skill/skilldown.bmp":
                preview_mod.strip(im, (2, 2, im.width - 2, im.height - 2), axis=1)
                vi_label(im, (2, 1, im.width - 2, im.height - 1), rule["vi"], 10, "#ffe4a0", bold=True)
                emit(rel_lower, im, f"vi-relabel:{rule['vi']}")
                c_render += 1
                continue

        # Copy PT2026 artwork when dimensions match client/
        vi_rel = row["vi"]
        if batch != "trace" and vi_rel and (PT2026 / vi_rel).is_file():
            im = review_mod.read(PT2026 / vi_rel)
            orig = review_mod.read(src)
            if im.size == orig.size:
                emit(rel_lower, im, f"pt2026:{vi_rel}")
                c_pt2026 += 1

    # 2. 128x64 ExitMenu.tga aligned with Option.bmp + Exit.bmp
    with Image.open(OUT / client_map["game/gui/interface/option.bmp"]) as opt_im, \
         Image.open(OUT / client_map["game/gui/interface/exit.bmp"]) as exit_im:
        exitmenu_im = stage_en_mod.render_exit_menu(opt_im, exit_im)
    dest_em = OUT / client_map["game/gui/interface/exitmenu.tga"]
    stage_en_mod.save_resized_tga(dest_em, exitmenu_im)
    manifest.append([client_map["game/gui/interface/exitmenu.tga"], "128x64", "vi-render:ExitMenu-128x64",
                     hashlib.sha256(dest_em.read_bytes()).hexdigest()])

    # 3. PT2026 Vietnamese Main Panels & HUD Theme (same-size copy + Status.bmp ZeroPT sub-panel blend)
    emitted_lower = {m[0].lower() for m in manifest}

    # Build case-insensitive PT2026 image lookup
    pt_img_map: dict[str, Path] = {}
    for p in PT2026.rglob("*"):
        if p.is_file() and p.suffix.lower() in (".bmp", ".tga", ".png"):
            pt_img_map[p.relative_to(PT2026).as_posix().lower()] = p

    def find_pt2026_img(rel_l: str) -> Path | None:
        cands = [rel_l]
        if rel_l.startswith("game/gui/interface/"):
            cands.append("image/sinimage/inter/" + rel_l[len("game/gui/interface/"):])
        elif rel_l.startswith("game/gui/inventory/"):
            cands.append("image/sinimage/inven/" + rel_l[len("game/gui/inventory/"):])
        for c in cands:
            if c in pt_img_map:
                return pt_img_map[c]
        return None

    # 3a. PT2026 Status.bmp (800x200) with ZeroPT resistance + Critical/Block/Evade sub-panel cleanly tinted
    status_rel = "image/sinimage/status/status.bmp"
    pt_status = review_mod.read(PT2026 / "image/Sinimage/Status/Status.bmp").convert("RGBA")
    cl_status = review_mod.read(CLIENT / client_map[status_rel]).convert("RGBA")
    # Fill PT2026 resistance area (178..316, 40..160) with PT2026 warm stone background,
    # then graft ZeroPT's compact 5-resistance + 3-stat-box region with localized Vietnamese labels.
    stone_tile = pt_status.crop((330, 115, 390, 155))
    for ty in range(40, 162, stone_tile.height):
        for tx in range(178, 318, stone_tile.width):
            tw = min(stone_tile.width, 318 - tx)
            th = min(stone_tile.height, 162 - ty)
            pt_status.paste(stone_tile.crop((0, 0, tw, th)), (tx, ty))
    # Copy ZeroPT's 5 small resistance icons + value boxes (y=40..98) and 3 Critical/Block/Evade value boxes (x=242..314, y=100..158)
    pt_status.paste(cl_status.crop((182, 42, 315, 96)), (182, 42))
    pt_status.paste(cl_status.crop((242, 102, 315, 159)), (242, 102))
    for box, txt in (
        ((182, 104, 240, 118), "CHÍ MẠNG"),
        ((182, 124, 240, 138), "ĐỠ ĐÒN"),
        ((182, 144, 240, 158), "NÉ TRÁNH"),
    ):
        vi_label(pt_status, box, txt, 9, "#f0e8d4", bold=False, stroke=1)
    emit(status_rel, pt_status, "pt2026-hybrid:Status.bmp")
    emitted_lower.add(status_rel)

    # 3b. StatusPoint.bmp (115x19): crop directly from PT2026 Status.bmp at (520, 131, 635, 150)
    # so it aligns with 0.0px shift over Status.bmp at DrawSprite(520, 531) (zero "TThống Kê" ghosting).
    sp_rel = "image/sinimage/status/statuspoint.bmp"
    pt_sp_exact = pt_status.crop((520, 131, 635, 150))
    emit(sp_rel, pt_sp_exact, "pt2026-exact-crop:StatusPoint.bmp")
    emitted_lower.add(sp_rel)

    # 3b2. PT2026 Inven.bmp (800x200): keep bag icon + relabel "Item" -> "Hành trang"
    inv_rel = "game/gui/inventory/inven.bmp"
    pt_inv = review_mod.read(PT2026 / "image/Sinimage/Inven/Inven.bmp").convert("RGBA")
    inv_bg = pt_inv.crop((710, 11, 714, 24)).resize((74, 15))
    pt_inv.paste(inv_bg, (710, 10))
    vi_label(pt_inv, (708, 9, 786, 25), "Hành trang", 11, "#f2e8d2", bold=True, stroke=1)
    emit(inv_rel, pt_inv, "pt2026-relabel:Inven.bmp")
    emitted_lower.add(inv_rel)

    # 3c. Explicit Vietnamese panel renders where PT2026 lacks Vietnamese text
    explicit_panels = [
        "image/sinimage/shopall/tradebutton/tradebuttonmain.tga",
        "image/party/tittle-clan.tga",
        "image/sinimage/indishop/indishop_expt2.bmp",
    ]
    for rel_lower in explicit_panels:
        if rel_lower in emitted_lower:
            continue
        im = review_mod.read(CLIENT / client_map[rel_lower])
        im = render_vi_main_panel(rel_lower, im, preview_mod)
        emit(rel_lower, im, "vi-render:main-panel")
        emitted_lower.add(rel_lower)

    # 3c2. Crisp Tahoma hover-tooltip BMPs (replaces PT2026 jagged condensed serif bitmap text)
    tooltip_bmps_vi = {
        "game/gui/interface/buttoninfo/camera_auto.bmp": "Góc nhìn Tự động",
        "game/gui/interface/buttoninfo/camera_fix.bmp": "Góc nhìn Cố định",
        "game/gui/interface/buttoninfo/camera_hand.bmp": "Góc nhìn Tự do",
        "game/gui/interface/buttoninfo/inveninfo.bmp": "Hành trang (V)",
        "game/gui/interface/buttoninfo/mapoff.bmp": "Tắt Bản đồ",
        "game/gui/interface/buttoninfo/mapon.bmp": "Bật Bản đồ",
        "game/gui/interface/buttoninfo/partyinfo.bmp": "Tổ đội (D)",
        "game/gui/interface/buttoninfo/questinfo.bmp": "Nhiệm vụ (Q)",
        "game/gui/interface/buttoninfo/run.bmp": "Chạy",
        "game/gui/interface/buttoninfo/skillinfo.bmp": "Kỹ năng (S)",
        "game/gui/interface/buttoninfo/statusinfo.bmp": "Nhân vật (C)",
        "game/gui/interface/buttoninfo/systeminfo.bmp": "Hệ thống (X)",
        "game/gui/interface/buttoninfo/walk.bmp": "Đi bộ",
        "game/gui/inventory/infobox/buttona.bmp": "Trang bị A",
        "game/gui/inventory/infobox/buttonb.bmp": "Trang bị B",
        "game/gui/inventory/infobox/buttonexit.bmp": "Đóng",
        "game/gui/inventory/infobox/buttonitema.bmp": "Túi 1",
        "game/gui/inventory/infobox/buttonitemb.bmp": "Túi 2",
        "game/gui/inventory/infobox/buttonweight.bmp": "Sức mang",
        "game/gui/inventory/infobox/close.bmp": "Đóng",
        "game/gui/inventory/infobox/inven-buyt.bmp": "Mua đồ",
        "game/gui/inventory/infobox/inven-salet.bmp": "Bán đồ",
        "game/gui/inventory/infobox/questitem.bmp": "Đồ nhiệm vụ",
        "image/sinimage/shopall/buttoninfo/buyinfo.bmp": "Mua",
        "image/sinimage/shopall/buttoninfo/repairallinfo.bmp": "Sửa tất cả",
        "image/sinimage/shopall/buttoninfo/repairinfo.bmp": "Sửa đồ",
        "image/sinimage/shopall/buttoninfo/sellinfo.bmp": "Bán",
    }
    for rel_lower, lbl in tooltip_bmps_vi.items():
        if rel_lower not in client_map:
            continue
        im = review_mod.read(CLIENT / client_map[rel_lower]).convert("RGBA")
        # Clear only inner text box while preserving the tooltip frame and bottom arrow
        im.paste((24, 19, 15, 255), (3, 3, im.width - 3, min(19, im.height - 6)))
        vi_label(im, (2, 2, im.width - 2, min(20, im.height - 5)), lbl, 10, "#fff2d3", bold=False, stroke=1)
        emit(rel_lower, im, f"vi-render:TooltipTahoma:{lbl}")
        emitted_lower.add(rel_lower)

    # 3c3. Crisp Tahoma Chat tabs (using "Clan" instead of "Gia Tộc")
    chat_tab_labels = [
        ("game/gui/interface/chat/chattap_01.bmp", "Tất cả", "#ffe066"),
        ("game/gui/interface/chat/chattap_02.bmp", "Clan", "#ffe066"),
        ("game/gui/interface/chat/chattap_03.bmp", "Tổ đội", "#ffe066"),
        ("game/gui/interface/chat/chattap_04.bmp", "Giao dịch", "#ffe066"),
        ("game/gui/interface/chat/chattap_05.bmp", "Mật", "#ffe066"),
        ("game/gui/interface/chat/chattap_n11.bmp", "Thông báo", "#b8b4ac"),
        ("game/gui/interface/chat/chattap_n12.bmp", "Thông báo", "#ffe066"),
        ("game/gui/interface/chat/chattap_n22.bmp", "Thông báo", "#ffe066"),
    ]
    for rel_lower, lbl, col in chat_tab_labels:
        if rel_lower not in client_map:
            continue
        im = review_mod.read(CLIENT / client_map[rel_lower]).convert("RGBA")
        bg = (42, 36, 28, 255) if col == "#ffe066" else (30, 30, 32, 255)
        im.paste(bg, (2, 2, im.width - 2, im.height - 2))
        vi_label(im, (1, 1, im.width - 1, im.height - 1), lbl, 9, col, bold=False, stroke=1)
        emit(rel_lower, im, f"vi-render:ChatTab:{lbl}")
        emitted_lower.add(rel_lower)

    chat06_rel = "game/gui/interface/chat/chatting06.tga"
    if chat06_rel in client_map:
        im = review_mod.read(CLIENT / client_map[chat06_rel]).convert("RGBA")
        for idx, lbl in enumerate(("Tất cả", "Clan", "Tổ đội", "Giao dịch", "Mật")):
            x0 = idx * 40
            im.paste((30, 30, 32, 255), (x0 + 2, 2, x0 + 38, 14))
            vi_label(im, (x0 + 1, 1, x0 + 39, 15), lbl, 9, "#c4c0b8", bold=False, stroke=1)
        emit(chat06_rel, im, "vi-render:Chatting06")
        emitted_lower.add(chat06_rel)

    # 3c4. Crisp Tahoma Party / Friend / Clan / Quest right-panel title tabs
    party_titles = {
        "image/party/title-noclan_party.tga": [(64, 119, "Tổ đội", True), (127, 182, "Bạn bè", False)],
        "image/party/title-noclan_chatting.tga": [(64, 119, "Tổ đội", False), (127, 182, "Bạn bè", True)],
        "image/party/title-party.tga": [(64, 119, "Tổ đội", True), (127, 182, "Bạn bè", False), (190, 242, "Clan", False)],
        "image/party/title-chatting.tga": [(64, 119, "Tổ đội", False), (127, 182, "Bạn bè", True), (190, 242, "Clan", False)],
        "image/party/title-clan.tga": [(64, 119, "Tổ đội", False), (127, 182, "Bạn bè", False), (190, 242, "Clan", True)],
        "image/party/title-quest.tga": [(162, 242, "Nhiệm vụ", True)],
    }
    for rel_lower, tabs in party_titles.items():
        if rel_lower not in client_map:
            continue
        im = review_mod.read(CLIENT / client_map[rel_lower]).convert("RGBA")
        for x0, x1, lbl, active in tabs:
            bg = (68, 52, 30, 255) if active else (38, 32, 26, 255)
            col = "#ffe680" if active else "#c8c0b0"
            im.paste(bg, (x0, 14, x1, 27))
            vi_label(im, (x0 - 1, 13, x1 + 1, 28), lbl, 10, col, bold=active, stroke=1)
        emit(rel_lower, im, "vi-render:PartyTitleTahoma")
        emitted_lower.add(rel_lower)

    # 3d. Full PT2026 Vietnamese UI theme across all UI directories (excluding item icons, Loading BMPs,
    # widescreen-transparent inter_01..03.bmp, ZeroPT horizontal-EXP Menu-1/2.tga, and explicit overrides).
    skip_theme = {
        "game/gui/interface/inter_01.bmp",
        "game/gui/interface/inter_02.bmp",
        "game/gui/interface/inter_03.bmp",
        "game/gui/interface/exitmenu.tga",
        "game/gui/interface/menu-1.tga",
        "image/sinimage/skill/magician/3.bmp",
        "image/sinimage/skill/mecha/4.bmp",
    }
    skip_prefixes = (
        "image/sinimage/items/",
        "startimage/login/loading/",
        "game/gui/opening/",
    )
    theme_roots = (
        "game/gui/",
        "image/sinimage/",
        "image/party/",
        "image/clanimage/",
        "image/bellatra/",
        "startimage/messagebox/",
        "startimage/login/",
        "field/title/",
        "image/guidemap/",
    )
    c_theme = 0
    for rel_lower, actual_rel in sorted(client_map.items()):
        if not rel_lower.startswith(theme_roots) or rel_lower.startswith(skip_prefixes):
            continue
        if rel_lower in emitted_lower or rel_lower in skip_theme:
            continue
        if Path(rel_lower).suffix.lower() not in (".bmp", ".tga", ".png"):
            continue
        pt_src = find_pt2026_img(rel_lower)
        if not pt_src:
            continue
        cl_im = review_mod.read(CLIENT / actual_rel)
        pt_im = review_mod.read(pt_src)
        is_guidemap_label = rel_lower.startswith("image/guidemap/") and rel_lower != "image/guidemap/_afull.bmp"
        if cl_im.size != pt_im.size and not is_guidemap_label:
            continue
        emit(
            rel_lower,
            pt_im,
            f"pt2026-theme:{pt_src.relative_to(PT2026).as_posix()}",
            allow_diff_size=is_guidemap_label,
        )
        emitted_lower.add(rel_lower)
        c_theme += 1

    # 4. 6 Classic 64x32 Login Buttons (StartImage/Opening/)
    login_btns = [
        ("startimage/opening/s_login.tga", "Đăng nhập", False),
        ("startimage/opening/s_login_.tga", "Đăng nhập", True),
        ("startimage/opening/s_new.tga", "Đăng ký", False),
        ("startimage/opening/s_new_.tga", "Đăng ký", True),
        ("startimage/opening/s_exit.tga", "Thoát", False),
        ("startimage/opening/s_exit_.tga", "Thoát", True),
    ]
    for rel_lower, lbl, hover in login_btns:
        im = render_login_btn_vi(review_mod.read(CLIENT / client_map[rel_lower]), lbl, hover, preview_mod)
        emit(rel_lower, im, f"vi-render:LoginBtn:{lbl}")

    # 5. StartImage/login/CharSelect face_bigbox2.tga Name: label (#158 override)
    fb_rel = "startimage/login/charselect/face_bigbox2.tga"
    if fb_rel in client_map:
        im = review_mod.read(CLIENT / client_map[fb_rel])
        bg = im.crop((120, 58, 160, 73)).resize((56, 15))
        im.paste(bg, (30, 58))
        vi_label(im, (32, 57, 86, 73), "Tên:", 12, "#d4cfc2", bold=False, align="left")
        emit(fb_rel, im, "vi-override:Name")

    # 6. 53 Field/title/*.tga Vietnamese map banners (exact 128x16)
    pilai_im = review_mod.read(CLIENT / client_map["field/title/pilait.tga"]).convert("RGBA")
    blank_strip = pilai_im.crop((19, 2, 34, 15))
    for fname, lbl in sorted(FIELD_TITLES_VI.items()):
        rel_lower = f"field/title/{fname}"
        rendered = render_vi_field_title(review_mod.read(CLIENT / client_map[rel_lower]), blank_strip, lbl)
        emit(rel_lower, rendered, f"vi-render:FieldTitle:{lbl}")

    # 7. Skill tier titles (Magician/3.bmp, Mecha/4.bmp)
    for rel_lower, lbl in (("image/sinimage/skill/magician/3.bmp", "Pháp sư Hoàng gia"),
                           ("image/sinimage/skill/mecha/4.bmp", "Chiến giáp Thép")):
        im = Image.new("RGBA", (100, 20), (0, 0, 0, 255))
        vi_label(im, (2, 1, 98, 19), lbl, 11, "#ffffff", bold=True)
        emit(rel_lower, im, f"vi-render:{lbl}")

    manifest_path = OUT / "manifest-ui.tsv"
    with manifest_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(["path", "size", "source", "sha256"])
        writer.writerows(sorted(manifest))

    print(
        f"Staged {len(manifest)} Vietnamese UI sprites -> {OUT} "
        f"(opening={c_opening}, render={c_render}, pt2026={c_pt2026}, pt2026_theme={c_theme}, exitmenu=1, "
        f"login_btns={len(login_btns)}, field_titles={len(FIELD_TITLES_VI)})"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
