#!/usr/bin/env python3
"""Stage Vietnamese client text files (.msg, .sin, LevelSubj.ini, PetMessage.txt) from PT2026 into build/phase014/stage/vi/.

Reads refBinaries/Priston_Tale read-only (D023).
Normalizes UTF-8 NFC without BOM, CRLF line endings, word-wraps lines <= 120 UTF-8 bytes,
replaces corrupted replacement chars / EM spaces cleanly, and checks all Tahoma glyphs.
"""
from pathlib import Path
import re
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[2]
PT2026 = ROOT / "refBinaries/Priston_Tale"
CLIENT = ROOT / "client"
STAGE_VI = ROOT / "build/phase014/stage/vi"

SKIP_PREFIXES = ("image/sinimage/effect/", "image/sinimage/petdata/mesh/", "image/clanimage/help/autohelp/levelup_content.ini")
MAX_LINE_BYTES = 115

TRANSLATED_LOCAL = {
    "image/sinimage/help/battlepointsexp.sin": (
        "Xin chào Chiến binh, tôi là người thu thập Điểm Chiến Đấu (BP)!\r\n"
        "\r\n"
        "Tôi rất đam mê chiến trận nên luôn sưu tầm điểm BP.\r\n"
        "Chúng ta trao đổi nhé? Bạn mang Điểm Chiến Đấu tới đây\r\n"
        "và tôi sẽ đổi cho bạn phần trăm Kinh Nghiệm,\r\n"
        "rất công bằng phải không nào? ^.^\r\n"
        "\r\n"
        "                        Quy Đổi BP\r\n"
        "\r\n"
        "                         120 - 130 = 2%\r\n"
        "\r\n"
        "        Bạn có muốn đổi 50 Điểm Chiến Đấu lấy 2% EXP không?\r\n"
        "\r\n"
        "         [ -- Nhấn vào đây để đổi BP lấy EXP -- ]\r\n"
    ),
    "image/sinimage/help/labteleport.sin": (
        "Ta là Người Canh Gác Phòng Thí Nghiệm Bí Mật.\r\n"
        "\r\n"
        "Lũ tay sai của Midranda đã xâm nhập vào nơi này.\r\n"
        "Phòng Thí Nghiệm Bí Mật là vùng đất trọng yếu\r\n"
        "cất giữ bí mật về các loại vũ khí cổ đại.\r\n"
        "Ta sẽ cho phép ngươi tiến vào Phòng Thí Nghiệm\r\n"
        "trong thời gian diễn ra sự kiện.\r\n"
    ),
    "image/sinimage/quest/canivalevent.sin": (
        "Chào bạn! Mình là Vũ nữ Samba. Mình rất thích\r\n"
        "Lễ hội Carnival! Mọi bản đồ ở Priston đều đang\r\n"
        "tưng bừng ăn mừng.\r\n"
        "\r\n"
        "Hãy mang về đủ 7 chữ cái ghép thành chữ PRISTON,\r\n"
        "mình sẽ tặng bạn một phần quà đặc biệt.\r\n"
        "Nhớ chừa chỗ trống trong hành trang nhé.\r\n"
        "Mình sẽ đứng đây chờ bạn!\r\n"
    ),
    "image/sinimage/quest/clanchiefring.sin": (
        "Đây có phải lục địa Priston không? Ta đang\r\n"
        "tìm kiếm các tinh thể quái vật. Ta đã học được\r\n"
        "cách chế tạo nhẫn đặc biệt từ chúng,\r\n"
        "nhưng vẫn còn thiếu vài nguyên liệu.\r\n"
        "\r\n"
        "Hãy mang về 7 loại tinh thể khác nhau và ta\r\n"
        "sẽ rèn cho ngươi chiếc nhẫn mang sức mạnh đặc biệt.\r\n"
    ),
    "image/sinimage/help/research.sin": (
        "* Theo ý kiến đóng góp của người chơi,\r\n"
        "chúng tôi đề xuất phương án mới cho việc gộp máy chủ.\r\n"
        "\r\n"
        "* Khi gộp máy chủ, các kênh phụ A và B vẫn được duy trì.\r\n"
        "* Bổ sung thêm bãi luyện tương đương Thánh Điện tầng 1, 2.\r\n"
        "* Trạng thái máy chủ sẽ ổn định hơn hiện tại.\r\n"
        "\r\n"
        "1> Bạn nghĩ sao về đề xuất gộp máy chủ này?\r\n"
        "1) Đồng ý\r\n"
        "2) Không đồng ý\r\n"
    ),
    "image/sinimage/help/research1.sin": (
        "* Khảo sát chỉ thực hiện một lần cho mỗi tài khoản.\r\n"
        "Vui lòng lựa chọn cẩn thận.\r\n"
        "1> Bạn nghĩ gì về việc gộp với máy chủ khác?\r\n"
        "1) Đồng ý\r\n"
        "2) Phản đối\r\n"
    ),
    "image/sinimage/help/research2.sin": (
        "* Theo ý kiến đóng góp của người chơi,\r\n"
        "chúng tôi đề xuất phương án mới cho việc gộp máy chủ.\r\n"
        "\r\n"
        "* Khi gộp máy chủ, các kênh phụ A và B vẫn được duy trì.\r\n"
        "* Bổ sung thêm bãi luyện tương đương Thánh Điện tầng 1, 2.\r\n"
    ),
    "image/clanimage/help/autohelp/levelsubj.ini": (
        "[Level_1]\r\nSubj=Chào mừng đến với Priston Tale.\r\n"
        "[Level_2]\r\nSubj=Cách phân phối điểm tiềm năng\r\n"
        "[Level_3]\r\nSubj=Cách sử dụng bình dược\r\n"
        "[Level_4]\r\nSubj=Cách xem bản đồ nhỏ\r\n"
        "[Level_5]\r\nSubj=Cách trang bị 2 bộ vũ khí\r\n"
        "[Level_6]\r\nSubj=Cách lập tổ đội (Party)\r\n"
        "[Level_7]\r\nSubj=Tự động tấn công\r\n"
        "[Level_8]\r\nSubj=Cách dùng Cổng Dịch Chuyển\r\n"
        "[Level_9]\r\nSubj=Vật phẩm chuyên biệt (Spec)\r\n"
        "[Level_10]\r\nSubj=Cách học kỹ năng\r\n"
        "[Level_11]\r\nSubj=Hệ thống Lực lượng (Force Orb)\r\n"
        "[Level_12]\r\nSubj=Hệ thống Mix nâng cấp vật phẩm\r\n"
        "[Level_15]\r\nSubj=Hệ thống Cường hóa (Aging)\r\n"
        "[Level_17]\r\nSubj=Hệ thống Clan gắn kết mọi người\r\n"
        "[Level_20]\r\nSubj=Thăng cấp nghề học kỹ năng mới\r\n"
        "[Level_22]\r\nSubj=Navisko - Thành phố bị nguyền rủa\r\n"
        "[Level_25]\r\nSubj=Tham gia Tháp Thử Thách (Bellatra)\r\n"
        "[Level_30]\r\nSubj=Vùng đất giới hạn cấp độ cho chiến binh\r\n"
        "[Level_39]\r\nSubj=Đây là thử thách ở cấp độ 40.\r\n"
        "[Level_40]\r\nSubj=Tiến vào Tầng 1 Hầm Ngục Cổ và lập Clan.\r\n"
        "[Level_50]\r\nSubj=Tiến vào Tầng 2 Hầm Ngục Cổ.\r\n"
        "[Level_55]\r\nSubj=Khám phá sa mạc và hang động sâu hơn.\r\n"
        "[Level_60]\r\nSubj=Tiến vào Tầng 3 Hầm Ngục Cổ.\r\n"
        "[Level_65]\r\nSubj=Lối vào Đền Thờ Bóng Tối đã mở.\r\n"
        "[Level_70]\r\nSubj=Tiến vào Tầng 1 Đền Thờ Bóng Tối.\r\n"
        "[Level_75]\r\nSubj=Tiến vào Tầng 2 Đền Thờ Bóng Tối.\r\n"
        "[Level_79]\r\nSubj=Chuẩn bị tiến tới Đường Ray Hỗn Loạn.\r\n"
        "[Level_80]\r\nSubj=Tới Đường Ray Hỗn Loạn và đối mặt Babel.\r\n"
    ),
    "image/clanimage/help/autohelp/0.msg": (
        "Chào mừng đến thế giới 'PristonTale'.\r\n"
        "Bạn đang ở Ricarten, thị trấn nằm ở phía Nam\r\n"
        "lục địa Priston. Tại Ricarten, bạn có thể tìm\r\n"
        "Thợ Rèn và các cửa hàng để mua trang bị săn bắn\r\n"
        "cùng nhiều vật phẩm cần thiết khác.\r\n"
        "Đây là nơi khởi đầu rất phù hợp cho tân thủ.\r\n"
        "Hãy dạo quanh thị trấn và trò chuyện với\r\n"
        "người dân ở đây nhé.\r\n"
    ),
    "image/clanimage/help/autohelp/1.msg": (
        "Chào mừng đến thế giới 'PristonTale'.\r\n"
        "Bạn đang ở Pillai, thị trấn nằm ở phía Bắc\r\n"
        "lục địa Priston. Tại Pillai, bạn có thể tìm\r\n"
        "Thợ Rèn và các cửa hàng để mua trang bị săn bắn\r\n"
        "cùng nhiều vật phẩm cần thiết khác.\r\n"
        "Đây là nơi khởi đầu rất phù hợp cho tân thủ.\r\n"
        "Hãy dạo quanh thị trấn và trò chuyện với\r\n"
        "người dân ở đây nhé.\r\n"
    ),
    "image/clanimage/help/autohelp/9.msg": (
        "Chúc mừng!!\r\n"
        "Bạn đã đạt Lv10. Giờ bạn có thể học kỹ năng mới.\r\n"
        "Hãy đến gặp Pháp Sư Trưởng ở Pillai. Bạn sẽ\r\n"
        "nhận được 1 điểm Kỹ Năng mỗi khi tăng 2 cấp.\r\n"
        "Mỗi khi có điểm Kỹ Năng, hãy quay lại gặp\r\n"
        "Pháp Sư Trưởng để nâng cấp chiêu thức của mình.\r\n"
        "Kỹ năng càng cao thì uy lực càng mạnh.\r\n"
    ),
    "image/sinimage/help/help.sin": (
        "\r\n"
        "*Bàn phím\r\n"
        "1, 2, 3 : Dùng bình dược ở ô phím tắt nhanh.\r\n"
        "   W    : Đổi giữa 2 bộ vũ khí.\r\n"
        "   E    : Bật/tắt chế độ hành trang.\r\n"
        "   R    : Chuyển chế độ Chạy/Đi bộ.\r\n"
        "   S    : Mở/đóng bảng Kỹ năng.\r\n"
        "   C    : Mở/đóng Thông tin Nhân vật.\r\n"
        "   V    : Mở/đóng Hành trang.\r\n"
        "   D    : Mở/đóng bảng Tổ đội.\r\n"
        "   Q    : Mở/đóng nhật ký Nhiệm vụ.\r\n"
        "   M    : Mở/đóng Bản đồ lớn.\r\n"
        "   X    : Mở/đóng thực đơn Hệ thống.\r\n"
        "   Z    : Đổi góc nhìn camera.\r\n"
        "  Tab   : Hiện/ẩn bản đồ nhỏ.\r\n"
        " F1~F8  : Chọn nhanh Kỹ năng (Ctrl+Nhấn: gán).\r\n"
        "  F10   : Mở cửa sổ Cài đặt game.\r\n"
        "[Trái] [Phải] [Lên] [Xuống] : Thu phóng và xoay góc nhìn.\r\n"
        "Ctrl+[Lên] [Xuống] : Ngẩng/cúi góc camera.\r\n"
        " Enter  : Bật khung chat (nhấn lại để gửi/đóng).\r\n"
        " Space  : Đóng cửa sổ hiện tại.\r\n"
        "Ctrl+Home : Chụp ảnh màn hình (.jpg).\r\n"
        "Ctrl+End  : Chụp ảnh màn hình (.bmp).\r\n"
        "Page Up   : Góc nhìn từ trên xuống.\r\n"
        "Page Down : Góc nhìn từ dưới lên.\r\n"
        "  ESC     : Hủy thao tác hoặc mở thoát game.\r\n"
        "\r\n"
        "*Chuột\r\n"
        "Chuột trái : Di chuyển nhân vật, nhặt đồ, nói chuyện NPC,\r\n"
        "             kéo vật phẩm, bấm nút, dùng kỹ năng trái.\r\n"
        "Chuột phải : Chọn và thi triển kỹ năng chuột phải.\r\n"
        "Lăn chuột  : Phóng to / thu nhỏ tầm nhìn camera.\r\n"
        "Giữ lăn    : Kéo Lên/Xuống, Trái/Phải để xoay camera.\r\n"
        "\r\n"
        "* Lệnh\r\n"
        "/:tên nhân vật         : Tìm kiếm vị trí người chơi.\r\n"
        "/:tên nhân vật lời nhắn: Nhắn tin thì thầm (Whisper).\r\n"
        "Phím Lên/Xuống         : Chọn lại người vừa thì thầm.\r\n"
        "//tên nhân vật         : Mời vào tổ đội.\r\n"
        "/pet [on|off]          : Bật hoặc tắt Rồng nhỏ hướng dẫn.\r\n"
        "\r\n"
        "* Giao dịch\r\n"
        "1: Nhấp vào nhân vật bạn muốn giao dịch.\r\n"
        "2: Nhấn nút Giao dịch để gửi yêu cầu.\r\n"
        "3: Khi đối phương đồng ý, đặt vật phẩm (hoặc vàng).\r\n"
        "4: Xác nhận và nhấn nút Giao dịch để hoàn tất.\r\n"
        "\r\n"
        "* Tổ đội\r\n"
        "1: Nhấp vào nhân vật bạn muốn tổ đội.\r\n"
        "2: Nhấn nút Tổ đội ở góc trên để gửi lời mời.\r\n"
        "\r\n"
        "* Thêm vào danh sách bạn\r\n"
        "1: Nhấp vào nhân vật bạn muốn kết bạn.\r\n"
        "2: Nhấn nút Kết bạn ở góc trên để đăng ký.\r\n"
        "3: Sau khi thêm, nhấp đúp tên bạn bè để thì thầm.\r\n"
    ),
}


def wrap_line_utf8(line: str, limit: int = MAX_LINE_BYTES) -> list[str]:
    if len(line.encode("utf-8")) <= limit:
        return [line]
    # Preserve leading indentation if small
    indent = ""
    stripped = line.lstrip(" ")
    lead = len(line) - len(stripped)
    if 0 < lead <= 8:
        indent = " " * lead
    words = stripped.split(" ")
    out = []
    cur = indent
    for w in words:
        cand = (cur + w) if (cur == indent) else (cur + " " + w)
        if len(cand.encode("utf-8")) <= limit:
            cur = cand
        else:
            if cur.strip():
                out.append(cur)
                cur = indent + w
            else:
                out.append(cand)
                cur = indent
    if cur != indent or not out:
        out.append(cur)
    return out


def clean_pt2026_text(rel: str, raw: bytes) -> str:
    txt = unicodedata.normalize("NFC", raw.decode("utf-8-sig"))
    txt = txt.replace("\u2003", "  ").replace("\u00a0", " ")
    if rel.endswith("petmessage.txt"):
        txt = txt.replace("‘\ufffd\ufffdPunch\ufffd\ufffd’", "'Punch'")
        txt = txt.replace("\ufffd\ufffd_\ufffd\ufffd", ">_<")
        txt = txt.replace("\ufffd\ufffd.\ufffd\ufffd", "...")
        txt = txt.replace("\ufffd\ufffd", "^^")
        txt = txt.replace("\ufffd", "")
        remap = {
            "*Special_Message8_Đấu Sĩ": "*Special_Message8_Fighter",
            "*Special_Message8_Giáo Binh": "*Special_Message8_Pikeman",
            "*Special_Message8_Cung Thủ": "*Special_Message8_Archer",
            "*Special_Message8_Hiệp Sĩ": "*Special_Message8_Knight",
            "*Special_Message8_Nữ Tu": "*Special_Message8_Priestess",
        }
        drop_cmds = {"*Special_Message8_Sát Thủ", "*Special_Message8_Shaman", "*Special_Message8_MartialArtist"}
        out_lines = []
        skip_block = False
        cur_cmd = ""
        for line in txt.splitlines():
            s = line.strip()
            if s.startswith("*"):
                if s in drop_cmds:
                    skip_block = True
                    continue
                s = remap.get(s, s)
                cur_cmd = s
                out_lines.append(s)
            elif skip_block:
                if s == "end":
                    skip_block = False
                continue
            else:
                if s == "Kết thúc":
                    line = "end"
                elif cur_cmd == "*Special_Message8_Archer":
                    line = line.replace("ở Pillai", "ở Ricarten")
                out_lines.append(line)
        txt = "\r\n".join(out_lines) + "\r\n"
    elif rel.endswith("babelevent.sin"):
        txt = txt.replace("\ufffd\ufffd", "\"")
        txt = txt.replace("\ufffd", "")
    return txt


def load_atlas_codepoints(fnt_path: Path) -> set[int]:
    cps = set()
    for line in fnt_path.read_text(encoding="utf-8").splitlines():
        if line.startswith("char "):
            for tok in line.split()[1:]:
                if tok.startswith("id="):
                    cps.add(int(tok.split("=", 1)[1]))
    return cps


def main() -> int:
    cl_map = {p.relative_to(CLIENT).as_posix().lower(): p
              for p in (CLIENT / "image").rglob("*")
              if p.is_file() and p.suffix.lower() in (".msg", ".sin", ".ini", ".txt")}
    vi_map = {p.relative_to(PT2026).as_posix().lower(): p
              for p in (PT2026 / "image").rglob("*")
              if p.is_file() and p.suffix.lower() in (".msg", ".sin", ".ini", ".txt")}

    n_cps = load_atlas_codepoints(STAGE_VI / "game/Font/normal.fnt")
    b_cps = load_atlas_codepoints(STAGE_VI / "game/Font/bold.fnt")

    staged = 0
    wrapped_lines = 0

    for rel_l in sorted(cl_map):
        if any(rel_l.startswith(p) for p in SKIP_PREFIXES):
            continue
        if rel_l == "image/clanimage/help/clantext.msg":
            # PT2026 copy has Korean lines; skip so client falls back / uses strings.tsv cleanly.
            continue

        # Preserve exact case of ZeroPT relative path so resolvePath matches on Windows cleanly
        cl_rel = cl_map[rel_l].relative_to(CLIENT)
        dest = STAGE_VI / cl_rel
        dest.parent.mkdir(parents=True, exist_ok=True)

        if rel_l in TRANSLATED_LOCAL:
            content = unicodedata.normalize("NFC", TRANSLATED_LOCAL[rel_l])
        elif rel_l in vi_map:
            raw = vi_map[rel_l].read_bytes()
            try:
                txt = clean_pt2026_text(rel_l, raw)
            except UnicodeDecodeError:
                continue
            lines = txt.splitlines()
            if rel_l.endswith((".sin", ".msg")):
                new_lines = []
                for line in lines:
                    wlines = wrap_line_utf8(line)
                    if len(wlines) > 1:
                        wrapped_lines += 1
                    new_lines.extend(wlines)
                lines = new_lines
            content = "\r\n".join(lines) + "\r\n"
        else:
            continue

        for ch in content:
            if ord(ch) >= 0x20 and (ord(ch) not in n_cps or ord(ch) not in b_cps):
                raise AssertionError(f"Unsupported glyph U+{ord(ch):04X} ({ch}) in {rel_l}")

        raw_out = content.encode("utf-8")
        if rel_l.startswith("image/party/"):
            assert len(raw_out) < 3190, f"{rel_l} exceeds QuestReadBuf (3200B): {len(raw_out)}"
        elif rel_l.endswith(".sin"):
            assert len(raw_out) < 10200, f"{rel_l} exceeds szFileReadBuf2 (10240B): {len(raw_out)}"

        dest.write_bytes(raw_out)
        staged += 1

    # Verify PetMessage command markers and exact sequential order match client baseline
    cl_pet = cl_map["image/sinimage/petdata/petmessage.txt"].read_bytes()
    vi_pet = (STAGE_VI / cl_map["image/sinimage/petdata/petmessage.txt"].relative_to(CLIENT)).read_bytes()
    cl_cmds = re.findall(rb"(?m)^\*[^\s]+", cl_pet)
    vi_cmds = re.findall(rb"(?m)^\*[^\s]+", vi_pet)
    assert cl_cmds == vi_cmds, f"PetMessage command order/keys mismatch:\n  missing={set(cl_cmds)-set(vi_cmds)}\n  extra={set(vi_cmds)-set(cl_cmds)}"

    print(f"Staged {staged} Vietnamese client text files ({wrapped_lines} long lines wrapped <= {MAX_LINE_BYTES}B)")
    print(f"PetMessage commands verified in exact sequence: {len(cl_cmds)}/{len(cl_cmds)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
