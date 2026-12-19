#!/usr/bin/env python3
"""Stage strings.tsv and patterns.tsv for Phase 014 Vietnamese display localization.

Outputs:
  build/phase014/stage/vi/strings.tsv
  build/phase014/stage/vi/patterns.tsv
"""
from pathlib import Path
import re
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[2]
BR_DIR = ROOT / "source/SrcGame/src/Language/Brazil"
VN_DIR = ROOT / "source/SrcGame/src/Language/vietnam"
STAGE_VI = ROOT / "build/phase014/stage/vi"

FMT_RE = re.compile(r"%(?:\d+\$)?[-+ 0#]*(?:\d+|\*)?(?:\.(?:\d+|\*))?(?:ll|l|h|I64)?([sdifuoxXc%])")
CORRUPT_Q_RE = re.compile(r"[A-Za-zÀ-ỹ]\?[A-Za-zÀ-ỹ]|\?[a-z]{1,2}\b")
STR_LIT_RE = re.compile(r'"((?:[^"\\\r\n]|\\.)*)"')


def decode_c_escapes(s: str) -> str:
    s = s.replace("\\\r\n", "").replace("\\\n", "")
    out = []
    i = 0
    while i < len(s):
        if s[i] == "\\" and i + 1 < len(s):
            n = s[i + 1]
            if n == "n":
                out.append("\n"); i += 2; continue
            if n == "r":
                out.append("\r"); i += 2; continue
            if n == "t":
                out.append("\t"); i += 2; continue
            if n in ('"', "'", "\\"):
                out.append(n); i += 2; continue
        out.append(s[i])
        i += 1
    return "".join(out)


def strip_comments_keep_strings(text: str) -> str:
    # Remove /* ... */ and // ... comments outside quotes
    out = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            out.append(text[i : j + 1])
            i = j + 1
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def parse_declarations(text: str) -> dict[str, list[str]]:
    clean = strip_comments_keep_strings(text).replace("\\\r\n", "").replace("\\\n", "")
    # Match top-level initializations with identifier = ... ;
    decls = {}
    for m in re.finditer(r'(?:^|\n)\s*(?:char\s*\*|s[A-Z0-9_]+\b)\s*([A-Za-z_]\w*)(?:\[[^\]]*\])*\s*=\s*(.*?);', clean, re.S):
        sym, body = m.group(1), m.group(2)
        # Join adjacent string literals inside each braced/comma entry
        lits = [decode_c_escapes(x) for x in STR_LIT_RE.findall(body)]
        if lits:
            decls[sym] = lits
    return decls


def printf_signature(s: str) -> list[str]:
    return [m.group(1) for m in FMT_RE.finditer(s) if m.group(1) != "%"]


def to_template(s: str) -> tuple[str, int]:
    count = 0
    parts = []
    pos = 0
    for m in FMT_RE.finditer(s):
        parts.append(s[pos : m.start()])
        if m.group(1) == "%":
            parts.append("%")
        else:
            parts.append("{}")
            count += 1
        pos = m.end()
    parts.append(s[pos:])
    return "".join(parts), count


def is_clean_vi(vi: str) -> bool:
    if not vi or not vi.strip():
        return False
    if CORRUPT_Q_RE.search(vi) or "\ufffd" in vi:
        return False
    return True


def normalize_key(s: str) -> str:
    return s.rstrip("\r").strip()


# Curated clean Vietnamese overrides & additions (always NFC UTF-8)
CURATED_EXACT = {
    # Window / Login / Settings (HoOpening / b_TextMessage / b_HoTextFile)
    "ZeroPT - From players to players!": "ZeroPT - Của người chơi, vì người chơi!",
    "ZeroPT - By players, for players!": "ZeroPT - Của người chơi, vì người chơi!",
    "ZeroPT, by players for players!": "ZeroPT - Của người chơi, vì người chơi!",
    "Window settings": "Chế độ cửa sổ",
    "Resolution": "Độ phân giải",
    "Color depth": "Độ sâu màu",
    "Texture quality": "Chất lượng hình ảnh",
    "Camera sight": "Tầm nhìn",
    "View distance": "Tầm nhìn",
    "Sky quality": "Chất lượng bầu trời",
    "Invert camera": "Đảo ngược góc nhìn",
    "Sound effects": "Hiệu ứng âm thanh",
    "Weather effects": "Hiệu ứng thời tiết",
    "Remember your ID?": "Nhớ tài khoản?",
    "GAME SETTINGS": "CÀI ĐẶT GAME",
    "Connecting...": "Đang kết nối...",
    "Cannot connect to the server.": "Không thể kết nối tới máy chủ.",
    "Enter your ID again.": "Vui lòng nhập lại tài khoản.",
    "Enter your password again.": "Vui lòng nhập lại mật khẩu.",
    "Account blocked. Visit our website.": "Tài khoản bị khóa. Vui lòng liên hệ quản trị viên.",
    "Already logged in.": "Tài khoản này đang được đăng nhập.",
    "Client version mismatch.": "Phiên bản client không khớp.",
    "Server full.": "Máy chủ đã đầy.",
    "Connection lost.": "Mất kết nối tới máy chủ.",
    "Access period expired.": "Thời hạn truy cập đã hết.",
    "Play time expired.": "Thời gian chơi đã hết.",
    "Account deletion in progress.": "Tài khoản đang trong quá trình xóa.",
    "Server busy. Try again later.": "Máy chủ đang bận. Vui lòng thử lại sau.",
    "Please try again later.": "Vui lòng thử lại sau.",
    "Too many password attempts.": "Nhập sai mật khẩu quá nhiều lần.",
    "Invalid password characters.": "Mật khẩu chứa ký tự không hợp lệ.",
    "Age restriction.": "Tài khoản chưa đủ tuổi quy định.",
    "Consent required.": "Cần xác nhận đồng ý điều khoản.",
    "Login temporarily disabled.": "Đăng nhập tạm thời bị vô hiệu hóa.",
    "Login denied.": "Đăng nhập bị từ chối.",
    "Delete this character?": "Xóa nhân vật này?",
    "Enter the game?": "Vào trò chơi?",
    "Character limit reached.": "Đã đạt giới hạn số nhân vật.",
    "Create this character?": "Tạo nhân vật này?",
    "Enter a name.": "Vui lòng nhập tên nhân vật.",
    "Name already taken.": "Tên nhân vật đã tồn tại.",
    "Select a character": "Chọn nhân vật",
    "Select a tribe": "Chọn bộ tộc",
    "Select a class": "Chọn lớp nhân vật",
    "Select a face": "Chọn khuôn mặt",
    "Cannot delete a clan leader.": "Không thể xóa Bang chủ.",
    "Clan data unavailable.": "Không có dữ liệu Clan.",
    "Tempskron": "Tempskron",
    "Morion": "Morion",
    "The Tempskrons are masters of technology. They build and operate the most advanced machines in Priston.": "Người Tempskron tinh thông công nghệ và vận hành máy móc tối tân nhất lục địa Priston.",
    "Mechanicians use their engineering skills to bring machines into battle.": "Cơ khí dùng kỹ thuật cơ giới và máy móc trong chiến đấu.",
    "Fighters are born warriors who specialize in axes.": "Chiến binh là những dũng sĩ bẩm sinh chuyên sử dụng rìu.",
    "Pikemen use the reach of their polearms to strike from a distance.": "Thương thủ tận dụng tầm đánh xa của giáo dài để tấn công.",
    "Archers specialize in ranged attacks with bows and crossbows.": "Cung thủ chuyên tấn công tầm xa bằng cung và nỏ.",
    "The Morions live in northern Priston. They train both body and spirit and draw on magic and prayer in battle.": "Người Morion sinh sống ở phương Bắc, rèn luyện cả thể chất lẫn tinh thần với ma thuật và thánh phép.",
    "Knights wear heavy armor and wield swords imbued with holy power.": "Hiệp sĩ mặc giáp nặng và sử dụng kiếm mang sức mạnh thánh thiêng.",
    "Atalantas use their mastery of spears and javelins to strike from afar.": "Chiến nữ thành thạo lao và thương ném để hạ gục kẻ địch từ xa.",
    "Priestesses heal their allies and attack with holy magic, but need protection in battle.": "Tiên nữ hồi phục cho đồng đội và tấn công bằng phép thánh, nhưng cần được bảo vệ.",
    "Magicians channel the elements into powerful attacks, drawing on the earth and stars.": "Pháp sư vận dụng nguyên tố đất trời và tinh tú tạo ra đòn phép uy lực.",
    "Party invitation": "Lời mời tổ đội",
    "[Recent]": "[Gần đây]",

    # Class names (4 tiers)
    "Mechanician": "Cơ khí",
    "Fighter": "Chiến binh",
    "Pikeman": "Thương thủ",
    "Archer": "Cung thủ",
    "Mechanic Master": "Bậc thầy Cơ khí",
    "Warrior": "Dũng sĩ",
    "Combatant": "Đấu sĩ",
    "Hunter Master": "Bậc thầy Săn bắn",
    "Metal Leader": "Thủ lĩnh Thép",
    "Champion": "Nhà vô địch",
    "Lancer": "Kỵ thương",
    "Dion's Disciple": "Môn đồ Dion",
    "Metallion": "Chiến giáp Thép",
    "Immortal Warrior": "Chiến binh Bất tử",
    "Lancelot": "Lancelot",
    "Sagittarion": "Thần tiễn",
    "Knight": "Hiệp sĩ",
    "Atalanta": "Chiến nữ",
    "Priestess": "Tiên nữ",
    "Magician": "Pháp sư",
    "Paladin": "Thánh kỵ sĩ",
    "Valkyrie": "Nữ thần chiến tranh",
    "Saintess": "Thánh nữ",
    "Wizard": "Đại pháp sư",
    "HolyKnight": "Thánh Hiệp sĩ",
    "Holy Knight": "Thánh Hiệp sĩ",
    "Brunhild": "Nữ vương Chiến",
    "Bishop": "Giám mục",
    "RoyalWizard": "Pháp sư Hoàng gia",
    "Royal Wizard": "Pháp sư Hoàng gia",
    "SaintKnight": "Thánh Kiếm sĩ",
    "Saint Knight": "Thánh Kiếm sĩ",
    "Valhalla": "Chiến thần Valhalla",
    "Celestial": "Thiên sứ",
    "ArchMage": "Ma pháp vương",
    "Arch Mage": "Ma pháp vương",

    # Item tooltip stats (sinAbilityName / sinSpecialName / sinMsg)
    "Attack power:": "Sức tấn công:",
    "Weapon speed:": "Tốc độ đánh:",
    "Range:": "Tầm đánh:",
    "Critical chance:": "Tỉ lệ chí mạng:",
    "Defense:": "Phòng thủ:",
    "Attack rating:": "Tỉ lệ đánh:",
    "Absorption:": "Hấp thụ:",
    "Block:": "Đỡ đòn:",
    "Speed:": "Tốc độ chạy:",
    "Durability:": "Độ bền:",
    "MP recovery:": "Hồi phục MP:",
    "HP recovery:": "Hồi phục HP:",
    "Stamina recovery:": "Hồi phục Thể lực:",
    "Organic resist:": "Kháng sinh học:",
    "Nature resist:": "Kháng tự nhiên:",
    "Fire resist:": "Kháng lửa:",
    "Ice resist:": "Kháng băng:",
    "Lightning resist:": "Kháng sét:",
    "Poison resist:": "Kháng độc:",
    "Water resist:": "Kháng nước:",
    "Wind resist:": "Kháng gió:",
    "HP regen:": "Hồi HP/giây:",
    "MP regen:": "Hồi MP/giây:",
    "Stamina regen:": "Hồi Thể lực/giây:",
    "Extra HP:": "Cộng thêm HP:",
    "Extra MP:": "Cộng thêm MP:",
    "Extra stamina:": "Cộng thêm Thể lực:",
    "Potion capacity:": "Số bình mang theo:",
    "Required level:": "Yêu cầu Cấp độ:",
    "Required strength:": "Yêu cầu Sức mạnh:",
    "Required spirit:": "Yêu cầu Tinh thần:",
    "Required talent:": "Yêu cầu Thiên phú:",
    "Required agility:": "Yêu cầu Nhanh nhẹn:",
    "Required health:": "Yêu cầu Sinh lực:",
    "Spec. attack speed:": "Chuyên biệt Tốc đánh:",
    "Extra critical:": "Chuyên biệt Chí mạng:",
    "Extra defense:": "Chuyên biệt Phòng thủ:",
    "Extra absorption:": "Chuyên biệt Hấp thụ:",
    "Extra block:": "Chuyên biệt Đỡ đòn:",
    "Magic mastery:": "Tinh thông phép:",
    "Extra speed:": "Chuyên biệt Tốc độ:",
    "Extra organic resist:": "Chuyên biệt Kháng sinh:",
    "Extra nature resist:": "Chuyên biệt Kháng TN:",
    "Extra fire resist:": "Chuyên biệt Kháng lửa:",
    "Extra ice resist:": "Chuyên biệt Kháng băng:",
    "Extra lightning resist:": "Chuyên biệt Kháng sét:",
    "Extra poison resist:": "Chuyên biệt Kháng độc:",
    "Extra water resist:": "Chuyên biệt Kháng nước:",
    "Extra wind resist:": "Chuyên biệt Kháng gió:",
    "Extra attack power:": "Chuyên biệt Sức đánh:",
    "Extra attack rating:": "Chuyên biệt Tỉ lệ đánh:",
    "Extra range:": "Chuyên biệt Tầm đánh:",
    "Organic attack:": "Công sinh học:",
    "Nature attack:": "Công tự nhiên:",
    "Fire attack:": "Công hỏa:",
    "Ice attack:": "Công băng:",
    "Lightning attack:": "Công lôi:",
    "Poison attack:": "Công độc:",
    "Water attack:": "Công thủy:",
    "Wind attack:": "Công phong:",
    "Max HP bonus:": "Tăng HP tối đa:",
    "Max MP bonus:": "Tăng MP tối đa:",
    "Sell price:": "Giá bán:",
    "Price:": "Giá mua:",
    "Item Perfeito": "Vật phẩm hoàn hảo",
    "Current level": "Cấp hiện tại",
    "Next level": "Cấp tiếp theo",
    "Basic Attack": "Đánh thường",
    "(Compatible items)": "(Trang bị phù hợp)",
    "Skill points": "Điểm kỹ năng",
    "Skill point": "Điểm kỹ năng",
    "Mixing result": "Kết quả Mix",
    "Smelting result": "Kết quả Luyện kim",
    "Crafting result": "Kết quả Chế tạo",
    "Random": "Ngẫu nhiên",
    "Gold": "Vàng",
    "Potion": "Bình dược",
    "sec.": "giây",
    "min": "phút",
    "day": "ngày",
    "hr": "giờ",
    "Name": "Tên",
    "Manual": "Thủ công",
    "Automatic": "Tự động",

    # Bellatra / TextMessage / Voice
    "Water": "Nước",
    "Earth": "Đất",
    "Wind": "Gió",
    "Fire": "Lửa",
    "Sun": "Mặt trời",
    "Moon": "Mặt trăng",
    "Join the party.": "Tham gia tổ đội.",
    "Advance to the upper tower.": "Tiến lên tầng trên.",
    "Voice chat": "Thoại",
    "Microphone": "Micrô",
    "On": "Bật",
    "Off": "Tắt",
    "Volume:": "Âm lượng:",
    "Low": "Thấp",
    "High": "Cao",
    "Sim!": "Tuyệt vời!",
    "Exiting the game...": "Đang thoát trò chơi...",
    "Close all windows before exiting.": "Hãy đóng tất cả cửa sổ trước khi thoát.",
    "You cannot exit during combat.": "Không thể thoát khi đang chiến đấu.",
    "Saved successfully.": "Đã lưu thành công.",
    "Save failed.": "Lưu thất bại.",

    # Clan UI clean Vietnamese (replacing corrupted v_clanText.h)
    "Enter your clan name.\n": "Nhập tên Clan của bạn.\n",
    "Disband your clan?": "Giải tán Clan của bạn?",
    "You have no clan emblem. Read the guide.": "Bạn chưa có biểu tượng Clan. Hãy xem hướng dẫn.",
    "Register a clan emblem?": "Đăng ký biểu tượng Clan?",
    "Change your clan emblem?": "Thay đổi biểu tượng Clan?",
    "Forming a clan costs\n500,000 gold.\nContinue?\n": "Lập Clan tốn 500,000 vàng.\nBạn có muốn tiếp tục không?\n",
    "You need 500,000 gold\nto form a clan.\nCome back when you have enough.": "Bạn cần 500,000 vàng để lập Clan.\nHãy quay lại khi đủ tiền.",
    "Clan creation canceled.\n": "Đã hủy tạo Clan.\n",
    "This character is already in another clan.\n": "Nhân vật này đã thuộc về một Clan khác.\n",
    "That clan name is taken.\n": "Tên Clan này đã có người sử dụng.\n",
    "Database error. The menu will close.\n": "Lỗi cơ sở dữ liệu. Thực đơn sẽ đóng lại.\n",

    # SinMsg clean fixes (for corrupted lines in v_sinMsg.h)
    "Not enough space.": "Không đủ chỗ trống trong hành trang.",
    "Weight limit exceeded.": "Vượt quá trọng lượng cho phép.",
    "You cannot use this item.": "Không thể sử dụng vật phẩm này.",
    "Not enough gold.": "Không đủ vàng.",
    "This item cannot be mixed.": "Vật phẩm này không thể Mix.",
    "Item limit reached.": "Đã đạt giới hạn vật phẩm.",
    "Trade canceled.": "Giao dịch đã bị hủy.",
    "Potions cannot be stored.": "Không thể cất bình dược vào kho.",
    "Item mixing failed.": "Mix vật phẩm thất bại.",
    "Thank you for your donation.": "Cảm ơn bạn đã quyên góp.",
    "Warehouse full.": "Kho đồ đã đầy.",
    "This item cannot be aged.": "Vật phẩm này không thể Age.",
    "Trade changed. Check the offer.": "Giao dịch đã thay đổi. Hãy kiểm tra lại.",
    "Gold limit exceeded.": "Vượt quá giới hạn vàng.",
    "Aging failed.": "Cường hóa (Aging) thất bại.",
    "Stats reset.": "Đã đặt lại điểm chỉ số.",
    "Item image unavailable.": "Không có hình ảnh vật phẩm.",
    "You can only reset once.": "Bạn chỉ có thể đặt lại một lần.",
    "Clan members only.": "Chỉ dành cho thành viên Clan.",
    "Level too low.": "Cấp độ chưa đủ.",
    "Aging level dropped by 1.": "Cấp Aging giảm đi 1.",
    "Aging level dropped by 2.": "Cấp Aging giảm đi 2.",
    "Aging level increased by 1.": "Cấp Aging tăng thêm 1.",
    "Aging level increased by 2.": "Cấp Aging tăng thêm 2.",
    "Puzzle complete.": "Đã hoàn thành ghép hình.",
    "Puzzle incomplete.": "Chưa hoàn thành ghép hình.",
    "No items for sale.": "Không có vật phẩm nào đang bán.",
    "Item already sold.": "Vật phẩm đã được bán.",
    "Private shop closed.": "Cửa hàng cá nhân đã đóng.",
    "Seller not found.": "Không tìm thấy người bán.",
    "Invalid item quantity.": "Số lượng vật phẩm không hợp lệ.",
    "Return to Ricarten": "Quay về Ricarten",
    "Return to Navisko": "Quay về Navisko",
    "Return to Pillai": "Quay về Pillai",
    "Inventory full": "Hành trang đã đầy",
    "Free up inventory space.": "Hãy dọn trống hành trang.",
    "Expired": "Đã hết hạn",
    "Third Eye": "Con mắt thứ ba",
    "EXP Potion": "Bình tăng kinh nghiệm",
    "Vampiric Cuspid": "Răng nanh Hút máu",
    "Mana Recharge Potion": "Bình hồi năng lượng",
    "Might of Awell": "Sức mạnh của Awell",
    "Mana Reduction Potion": "Bình giảm hao MP",
    "Stamina Reduction Potion": "Bình giảm hao Thể lực",
    "Phoenix": "Phượng hoàng",

    # Quest titles (b_QuestMsg.h)
    "Rank Up": "Thăng cấp nghề",
    "Rank Up (Done)": "Thăng cấp nghề (Xong)",
    "Second Rank Up": "Thăng cấp nghề lần 2",
    "2nd Rank (Done)": "Thăng cấp lần 2 (Xong)",
    "For Her": "Vì cô ấy",
    "For Her (Done)": "Vì cô ấy (Xong)",
    "The Cave": "Hang động",
    "The Cave (Done)": "Hang động (Xong)",
    "Helping Michelle": "Giúp đỡ Michelle",
    "Michelle (Done)": "Michelle (Xong)",
    "Sealed Fury": "Phong ấn Fury",
    "Fury Seal (Done)": "Phong ấn Fury (Xong)",
    "Tears of Khalia": "Nước mắt của Khalia",
    "Khalia (Done)": "Khalia (Xong)",
    "Village of Eura": "Ngôi làng Eura",
    "Eura (Done)": "Eura (Xong)",
    "Kingdom Trial": "Thử thách Vương quốc",
    "Kingdom (Done)": "Vương quốc (Xong)",
    "Bitter Ordeal": "Thử thách Khắc nghiệt",
    "Ordeal (Done)": "Khắc nghiệt (Xong)",
    "Tired Keeper": "Người gác mệt mỏi",
    "Signs of Fear": "Dấu hiệu Sợ hãi",
    "Candy Delivery": "Giao kẹo ngọt",
    "Goblin Hill": "Đồi Goblin",
    "Undead Threat": "Mối họa Xác sống",
    "Cyclops Trial": "Thử thách Cyclops",
    "Lost Hammer": "Chiếc búa thất lạc",
    "Fury's Phantom": "Ảo ảnh của Fury",

    # Common server chat notices (fixed strings)
    "Party disbanded.": "Tổ đội đã giải tán.",
    "You left the party.": "Bạn đã rời khỏi tổ đội.",
    "Whispers disabled.": "Đã tắt tin nhắn riêng.",
    "Whispers enabled.": "Đã bật tin nhắn riêng.",
    "Cannot send whisper.": "Không thể gửi tin nhắn riêng.",
    "Level difference too high.": "Chênh lệch cấp độ quá lớn.",
    "Offline or unavailable.": "Người chơi ngoại tuyến hoặc không tồn tại.",
    "Open Beta": "Thử nghiệm Mở (Open Beta)",
    "Zero Priston Tale": "Zero Priston Tale",
    "> Welcome to Zero Priston Tale!": "> Chào mừng đến với Zero Priston Tale!",

    # Beginner Guide & Help UI (Phase 019)
    ">>more...": ">>Xem thêm...",
    "G  U  I  D  E": "H Ư Ớ N G  D Ẫ N",
    " H E L P ": "T R Ợ  G I Ú P",
}

# Dynamic template overrides (exact placeholder count must match)
CURATED_PATTERNS = {
    "Game Version: {}": "Phiên bản: {}",
    "> Boss spawn time: xx:{}.": "> Giờ xuất hiện Boss: xx:{}.",
    "> Boss spawn time is: xx:{}": "> Giờ xuất hiện Boss: xx:{}",
    "System> {}": "Hệ thống> {}",
    "System initializing ( {} )": "Hệ thống đang khởi tạo ( {} )",
    "> Earned {} experience!": "> Nhận được {} điểm kinh nghiệm!",
    "[Friends] {}/{}": "[Bạn bè] {}/{}",
    "[Ignored] {}/{}": "[Chặn] {}/{}",
    "{} +": "{} (Chuyên)",
    "{} (Lv. {})": "{} (Cấp {})",
    "(Required level: {})": "(Yêu cầu cấp: {})",
    "(Required level:{})": "(Yêu cầu cấp:{})",
    "Skill points: {}": "Điểm kỹ năng: {}",
    "Elite skill points: {}": "Điểm kỹ năng cấp cao: {}",
    "{} gold": "{} vàng",
    "Time left: {} minutes": "Thời gian còn lại: {} phút",
    "Drop rate +{}%": "Tỉ lệ rớt đồ +{}%",
    "EXP +{}%": "Kinh nghiệm +{}%",
    "Attack +{}%": "Sức tấn công +{}%",
    "Carrying capacity +{}": "Sức mang +{}",
    "MP cost reduced by {}%": "Giảm tiêu hao MP {}%",
    "Stamina cost reduced by {}%": "Giảm tiêu hao Thể lực {}%",
    "{} is now the party leader.": "{} đã trở thành nhóm trưởng.",
    "{} joined the party.": "{} đã gia nhập tổ đội.",
    "{} left the party.": "{} đã rời khỏi tổ đội.",
    "Party invitation sent to {}.": "Đã gửi lời mời tổ đội tới {}.",
    "{} is already in your party.": "{} đã ở trong tổ đội của bạn.",
    "{} is in another party.": "{} đang ở trong tổ đội khác.",
    "{} is online.": "{} đang trực tuyến.",
    "{} is offline or unavailable.": "{} hiện ngoại tuyến.",
    "Sent {} to {}.": "Đã gửi {} tới {}.",
    "Created {}.": "Đã tạo {}.",
    "Kicked {}.": "Đã đuổi {} khỏi máy chủ.",
    "Removed {} from the party.": "Đã mời {} rời khỏi tổ đội.",
    "> {} won {}": "> {} đã nhận được {}",
    "Trade request sent to {}.": "Đã gửi yêu cầu giao dịch tới {}.",
    "{} is too far away to trade.": "{} ở quá xa để giao dịch.",
    "You received {}.": "Bạn đã nhận được {}.",
    "{} expired and was removed.": "{} đã hết hạn và bị xóa.",
    "You earned {} gold!": "Bạn nhận được {} vàng!",
    "Round {}": "Vòng {}",
    "Score {}": "Điểm {}",
    "<Quest> {} defeated: {}": "<Nhiệm vụ> Đã hạ {}: {}",
    "<Quest> Hunt {} of the following: {}": "<Nhiệm vụ> Tiêu diệt {} quái vật: {}",
    "<Quest> Collect items from {}.": "<Nhiệm vụ> Thu thập vật phẩm từ {}.",
    "<Quest> Hunt complete ({}): {}": "<Nhiệm vụ> Hoàn thành săn ({}): {}",
    "Level {}": "Cấp {}",
    "Your reward is {}.": "Phần thưởng của bạn là {}.",
}


def load_atlas_codepoints(fnt_path: Path) -> set[int]:
    cps = set()
    for line in fnt_path.read_text(encoding="utf-8").splitlines():
        if line.startswith("char "):
            for tok in line.split()[1:]:
                if tok.startswith("id="):
                    cps.add(int(tok.split("=", 1)[1]))
    return cps


def escape_field(s: str) -> str:
    return s.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n").replace("\r", "\\r")


def main() -> int:
    header_pairs = [
        ("b_HoTextFile.h", "v_HoTextFile.h"),
        ("b_PartyMsg.h", "v_PartyMsg.h"),
        ("b_QuestMsg.h", "v_QuestMsg.h"),
        ("b_ServerMsg.h", "v_ServerMsg.h"),
        ("b_TalkText.h", "v_TalkText.h"),
        ("b_TextMessage.h", "v_TextMessage.h"),
        ("b_sinMsg.h", "v_sinMsg.h"),
        ("b_sinSkill_Info.h", "v_sinSkill_Info.h"),
    ]

    exact: dict[str, str] = {}
    patterns: dict[str, str] = {}

    for bname, vname in header_pairs:
        bt = (BR_DIR / bname).read_bytes().decode("latin-1")
        vt = unicodedata.normalize("NFC", (VN_DIR / vname).read_bytes().decode("cp1258", errors="replace"))
        bd = parse_declarations(bt)
        vd = parse_declarations(vt)
        for sym, blist in bd.items():
            vlist = vd.get(sym)
            if not vlist:
                continue
            for en_raw, vi_raw in zip(blist, vlist):
                en = normalize_key(en_raw)
                vi = normalize_key(vi_raw)
                if not en or not vi or en == vi or not is_clean_vi(vi):
                    continue
                if printf_signature(en) != printf_signature(vi):
                    continue
                if "%" in en and printf_signature(en):
                    en_t, c1 = to_template(en)
                    vi_t, c2 = to_template(vi)
                    if c1 == c2 and c1 >= 1:
                        patterns.setdefault(en_t, vi_t)
                else:
                    exact.setdefault(en, vi)

    # Pair skill descriptions from b_sinSkill_Info.h vs v_sinSkill_Info.h by skill name
    skill_pat = re.compile(r'\{\s*"([^"]+)"\s*,\s*"([^"]+)"\s*,')
    b_sk = (BR_DIR / "b_sinSkill_Info.h").read_bytes().decode("latin-1")
    v_sk = unicodedata.normalize("NFC", (VN_DIR / "v_sinSkill_Info.h").read_bytes().decode("cp1258", errors="replace"))
    v_sk_map = {}
    for m in skill_pat.finditer(v_sk):
        sname, sdoc = normalize_key(m.group(1)), normalize_key(m.group(2))
        if sname and sdoc and is_clean_vi(sdoc):
            v_sk_map[sname.lower()] = sdoc
    for m in skill_pat.finditer(b_sk):
        sname, bdoc = normalize_key(m.group(1)), normalize_key(m.group(2))
        vdoc = v_sk_map.get(sname.lower())
        if bdoc and vdoc and bdoc != vdoc:
            exact.setdefault(bdoc, vdoc)

    # Apply curated exact & pattern translations cleanly on top
    for k, v in CURATED_EXACT.items():
        exact[normalize_key(k)] = unicodedata.normalize("NFC", v.rstrip("\r"))
    for k, v in CURATED_PATTERNS.items():
        patterns[unicodedata.normalize("NFC", k)] = unicodedata.normalize("NFC", v)

    STAGE_VI.mkdir(parents=True, exist_ok=True)
    strings_out = STAGE_VI / "strings.tsv"
    patterns_out = STAGE_VI / "patterns.tsv"

    s_lines = ["# EN\tVI"]
    for k in sorted(exact):
        s_lines.append(f"{escape_field(k)}\t{escape_field(exact[k])}")
    strings_out.write_text("\n".join(s_lines) + "\n", encoding="utf-8")

    p_lines = ["# EN_TEMPLATE\tVI_TEMPLATE"]
    for k in sorted(patterns):
        assert k.count("{}") == patterns[k].count("{}"), f"Placeholder count mismatch: {k} vs {patterns[k]}"
        p_lines.append(f"{escape_field(k)}\t{escape_field(patterns[k])}")
    patterns_out.write_text("\n".join(p_lines) + "\n", encoding="utf-8")

    # Verify font glyph coverage across staged TSVs
    n_cps = load_atlas_codepoints(STAGE_VI / "game/Font/normal.fnt")
    b_cps = load_atlas_codepoints(STAGE_VI / "game/Font/bold.fnt")
    missing = set()
    for val in list(exact.values()) + list(patterns.values()):
        for ch in val:
            if ord(ch) >= 0x20 and (ord(ch) not in n_cps or ord(ch) not in b_cps):
                missing.add((ch, f"U+{ord(ch):04X}"))
    assert not missing, f"Missing glyphs in Tahoma atlas: {sorted(missing)}"

    print(f"Staged {len(exact)} exact translations -> {strings_out}")
    print(f"Staged {len(patterns)} pattern rules -> {patterns_out}")
    print("Glyph check: 0 missing codepoints across normal.fnt & bold.fnt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
