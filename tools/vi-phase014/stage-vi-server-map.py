"""Stage server-sent display translation maps (items.tsv, names.tsv, npc_chats.tsv) for Phase 014.

Reads English server item/monster/NPC `.zhoon` files and `source/Shared/items.h` /
`source/SrcGame/src/sinbaram/sinItem.h` (server stays shared English per D045) and writes
UTF-8 NFC TSV tables into `build/phase014/stage/vi/` with 100% Tahoma BMFont glyph coverage.
"""

from __future__ import annotations

import pathlib
import re
import sys
import unicodedata

ROOT = pathlib.Path(__file__).resolve().parents[2]
STAGE_VI = ROOT / "build" / "phase014" / "stage" / "vi"
SERVER_ROOT = ROOT / "server" / "GameServer"
SINITEM_H = ROOT / "source" / "SrcGame" / "src" / "sinbaram" / "sinItem.h"
SHARED_ITEMS_H = ROOT / "source" / "Shared" / "items.h"

PAT_JNAME = re.compile(r'^\s*\*J_NAME\s+"([^"]+)"', re.I | re.M)
PAT_JCHAT = re.compile(r'^\s*\*J_CHAT\s+"([^"]+)"', re.I | re.M)
PAT_CODE_BYTES = re.compile(b'^\\s*\\*\xc4\xda\xb5\xe5\\s+"([^"]+)"', re.I | re.M)


def escape_tsv(s: str) -> str:
    s = unicodedata.normalize("NFC", s)
    return (
        s.replace("\\", "\\\\")
        .replace("\t", "\\t")
        .replace("\r", "\\r")
        .replace("\n", "\\n")
    )


def load_font_codepoints(fnt_path: pathlib.Path) -> set[int]:
    txt = fnt_path.read_text(encoding="utf-8")
    return {int(x) for x in re.findall(r"^char id=(\d+)", txt, re.M)}


def parse_sin_codes() -> tuple[dict[str, int], dict[str, tuple[str, str]]]:
    sin_h = SINITEM_H.read_bytes().decode("latin1")
    sin_defs = {
        k: int(v, 16)
        for k, v in re.findall(
            r"^\s*#define\s+(sin[A-Za-z0-9_]+)\s+(0x[0-9A-Fa-f]+)", sin_h, re.M
        )
    }
    items_h = SHARED_ITEMS_H.read_bytes().decode("latin1", errors="replace")
    row_pat = re.compile(
        r'\{\s*(sin[A-Za-z0-9_]+)\s*\|\s*(sin[A-Za-z0-9_]+)\s*,\s*"([^"]*)"\s*,\s*"([^"]*)"'
    )
    code5_to_hex: dict[str, int] = {}
    code5_to_client: dict[str, tuple[str, str]] = {}
    for m in row_pat.finditer(items_h):
        a, b, cname, c5 = m.groups()
        if a in sin_defs and b in sin_defs:
            val = sin_defs[a] | sin_defs[b]
            key = c5.strip().upper()
            code5_to_hex[key] = val
            code5_to_client[key] = (f"0x{val:08X}", cname.strip())
    return code5_to_hex, code5_to_client


NPC_NAMES: dict[str, str] = {
    "Lynn's Shop": "Cửa hàng của Lynn",
    "Arcane Moriph": "Phù thủy Moriph",
    "Craftsman Fizk": "Thợ thủ công Fizk",
    "Blacksmith Joao": "Thợ rèn Joao",
    "Blacksmith Pedro": "Thợ rèn Pedro",
    "Atlantis Guard": "Lính gác Atlantis",
    "Imprisoned Valento": "Valento bị giam cầm",
    "Jasmine the Stylist": "Nhà tạo mẫu Jasmine",
    "Merchant Ascam": "Thương nhân Ascam",
    "Stella's Shop": "Cửa hàng của Stella",
    "Hannah's Shop": "Cửa hàng của Hannah",
    "Keeper Aljet": "Thủ kho Aljet",
    "Merchant Rose": "Thương nhân Rose",
    "Alchemist Dingo": "Nhà giả kim Dingo",
    "Blacksmith Max": "Thợ rèn Max",
    "Arad the Crystal Master": "Bậc thầy Pha lê Arad",
    "Trader Gurf": "Thương nhân Gurf",
    "Son of Battle": "Chiến binh Chiến trận",
    "Alchemist Dindo": "Nhà giả kim Dindo",
    "Mr. Hobgoblin": "Ngài Hobgoblin",
    "Bless Castle Reporter": "Phóng viên Lâu đài Phù hộ",
    "Castle Kiosk": "Quầy hàng Lâu đài",
    "Merchant Selbi": "Thương nhân Selbi",
    "Merchant Sosarine": "Thương nhân Sosarine",
    "Merchant Rosa": "Thương nhân Rosa",
    "Albus P.W.B Dumbledore": "Albus P.W.B Dumbledore",
    "Castle Warehouse": "Thủ kho Lâu đài",
    "Bless Castle Guard": "Lính gác Lâu đài Phù hộ",
    "Allya's Shop": "Cửa hàng của Allya",
    "Bridge Guard": "Lính gác Cầu",
    "Master Wolverine": "Bậc thầy Người sói",
    "Mr. Buma": "Ngài Buma",
    "Priestess": "Nữ Tư Tế",
    "Daemon the Wise": "Nhà thông thái Daemon",
    "Knight Commander Derik": "Chỉ huy Kỵ sĩ Derik",
    "Desert Guard": "Lính gác Sa mạc",
    "Santa Maria": "Santa Maria",
    "Dungeon Keeper": "Người gác Ngục tối",
    "Lord Rudolf": "Lãnh chúa Rudolf",
    "Merchant Della": "Thương nhân Della",
    "Force Master": "Bậc thầy Lực lượng",
    "Fury": "Fury",
    "Enzo the Item Master": "Bậc thầy Trang bị Enzo",
    "Ticket Seller": "Người bán Vé",
    "Salon the Specialist": "Chuyên gia Salon",
    "Item Distributor": "Người phát Vật phẩm",
    "Kadomatsu": "Kadomatsu",
    "Lake Guard": "Lính gác Hồ",
    "Disabled": "Đã khóa",
    "Cursed Milter": "Milter bị nguyền rủa",
    "Cave Guard": "Lính gác Hang",
    "Civilian Minuren": "Thường dân Minuren",
    "Navisko Guard": "Lính gác Navisko",
    "Blacksmith Umph": "Thợ rèn Umph",
    "Maron's Shop": "Cửa hàng của Maron",
    "Byant's Shop": "Cửa hàng của Byant",
    "Praya": "Praya",
    "Grandma Molly": "Bà Molly",
    "Newter the Wise": "Nhà thông thái Newter",
    "Arcane's Deputy Newter": "Phó phù thủy Newter",
    "Pillai Guard": "Lính gác Pillai",
    "Blacksmith Dfrain": "Thợ rèn Dfrain",
    "Vay the Collector": "Nhà sưu tầm Vay",
    "Prison Guard": "Lính gác Ngục",
    "Marina the Helper": "Người hướng dẫn Marina",
    "Magic Master Raymon": "Bậc thầy Ma pháp Raymon",
    "Phillya's Shop": "Cửa hàng của Phillya",
    "Warehouse Keeper Lavendar": "Thủ kho Lavendar",
    "King Hopy": "Vua Hopy",
    "Quest Manager": "Quản lý Nhiệm vụ",
    "Royal Mage Ray": "Pháp sư Hoàng gia Ray",
    "Clan Master": "Trưởng Hội",
    "Guide Ran": "Người dẫn đường Ran",
    "Blacksmith Goden": "Thợ rèn Goden",
    "Blacksmith Gus": "Thợ rèn Gus",
    "Mars the Unique": "Mars Độc Tôn",
    "Ricarten Guard": "Lính gác Ricarten",
    "Mixing Craftsman Morald": "Nghệ nhân Pha trộn Morald",
    "Skill Master Verkan": "Bậc thầy Kỹ năng Verkan",
    "Warehouse Keeper Arent": "Thủ kho Arent",
    "Event Girl Rosemary": "Cô gái Sự kiện Rosemary",
    "Lost Onlooker": "Người qua đường lạc lối",
    "Blacksmith Ruga": "Thợ rèn Ruga",
    "Maron's Second Shop": "Chi nhánh 2 của Maron",
    "Rune's Kiosk": "Quầy hàng của Rune",
    "John the Pirate": "Hải tặc John",
    "Casa": "Casa",
    "Ariel": "Ariel",
    "Sylpi": "Sylpi",
    "Noas": "Noas",
    "Secretary Karina": "Thư ký Karina",
    "Buma": "Buma",
    "Hobgoblin": "Yêu tinh Hobgoblin",
    "Temple Priestess": "Nữ Tư tế Đền thờ",
    "Cave Guardian": "Người bảo vệ Hang",
    "Research Buma": "Nghiên cứu sinh Buma",
    "Survey Helper": "Trợ lý Khảo sát",
    "Warp Gate Inventor": "Người phát minh Cổng Dịch chuyển",
    "Hardworking Rombo": "Rombo Chăm chỉ",
    "Eura Guard": "Lính gác Eura",
    "Lauren's Shop": "Cửa hàng của Lauren",
    "Keeper Eura": "Thủ kho Eura",
    "Zinjya": "Zinjya",
}


MONSTER_BASE: dict[str, str] = {
    "LEEch": "Đỉa khổng lồ",
    "Haunting Plant": "Cây Ma ám",
    "Vega Demir": "Vega Demir",
    "Mighty Goblin": "Yêu tinh Hùng mạnh",
    "HellSing": "HellSing",
    "Slayon": "Slayon",
    "Avelisk-S": "Avelisk-S",
    "Greven": "Greven",
    "Vermun Actarun": "Vermun Actarun",
    "Avelisk-L": "Avelisk-L",
    "SandLem": "Quái cát SandLem",
    "Stone Giant": "Người đá Khổng lồ",
    "Vega Demitri": "Vega Demitri",
    "Skeleton Warrior": "Chiến binh Xương",
    "Unholy Knight": "Kỵ sĩ Tà ác",
    "Bloody Rose": "Hoa hồng Máu",
    "Illusion Knight": "Kỵ sĩ Ảo ảnh",
    "King Hopy": "Vua Hopy",
    "Beedog": "Ong chó",
    "Corrupt": "Kẻ tha hóa",
    "Devilish Tree": "Cây Ác quỷ",
    "Mutant Plant": "Cây Đột biến",
    "Eed": "Eed",
    "Nymph": "Nữ thần Nymph",
    "Rabie": "Quái vật Rabie",
    "Zeldy": "Zeldy",
    "Avelisk Lord": "Chúa tể Avelisk",
    "Naz": "Naz",
    "Stygian": "Ác linh Stygian",
    "Succubus": "Mị ma Succubus",
    "Typhoon": "Cuồng phong Typhoon",
    "RaSha's": "RaSha",
    "Dark Specter": "Bóng ma Bóng tối",
    "Dusk": "Hoàng hôn Dusk",
    "Incubus": "Ác mộng Incubus",
    "Omicron": "Omicron",
    "Ratoo": "Ratoo",
    "Evil Snail": "Ốc sên Tà ác",
    "Muffin": "Muffin",
    "Vampiric Bat": "Dơi Hút máu",
    "BeEvil": "Ác linh BeEvil",
    "Dire Bee": "Ong Hung dữ",
    "Muddy Golem": "Người bùn Golem",
    "Solid Snail": "Ốc sên Đá",
    "Doom Guard": "Vệ binh Diệt vong",
    "Heavy Goblin": "Yêu tinh Trọng giáp",
    "Nightmare": "Ác mộng",
    "Stone Golem": "Người đá Golem",
    "Witch": "Phù thủy",
    "Avelin": "Avelin",
    "Chain Golem": "Người máy Xích",
    "DeadZone": "Vùng Chết DeadZone",
    "Grotesque": "Quái dị Grotesque",
    "Hyper Machine": "Siêu Cỗ máy",
    "Iron Guard": "Vệ binh Sắt",
    "Rampage": "Cuồng nộ Rampage",
    "Vampiric Bee": "Ong Hút máu",
    "Vampiric Machine": "Cỗ máy Hút máu",
    "D-Machine": "Cỗ máy D",
    "Iron Fist": "Thiết Quyền",
    "Metron": "Metron",
    "Morgon": "Morgon",
    "Mountain": "Người Núi",
    "Omega": "Omega",
    "Runic Guardian": "Vệ binh Cổ ngữ",
    "Sadnesst": "Nỗi buồn Sadness",
    "Zzangpy": "Zzangpy",
    "ZZangPy": "Zzangpy",
    "Cuepy": "Cuepy",
    "Hopy": "Hopy",
    "Hopy Kid": "Hopy Nhỏ",
    "Chaos Cara": "Chaos Cara",
    "Cold Eye": "Mắt Băng",
    "Frost": "Băng giá Frost",
    "Frozen Mist": "Sương Băng",
    "Ice Goblin": "Yêu tinh Băng",
    "Ice Golem": "Người băng Golem",
    "Mystic Spinel": "Pha lê Huyền bí",
    "Great Greven": "Đại Greven",
    "Lizardfolk": "Thằn lằn Nhân",
    "Mummy Lord": "Chúa tể Xác ướp",
    "Omu": "Omu",
    "Spider Trooper": "Chiến binh Nhện",
    "Stingray": "Cá đuối Gai",
    "Strider": "Kẻ sải bước",
    "Blizzard Giant": "Người khổng lồ Bão tuyết",
    "Cyclops Warrior": "Chiến binh Một mắt",
    "Devil Bird": "Chim Ác quỷ",
    "Incubus Summoner": "Triệu hồi sư Incubus",
    "Turtle Cannon": "Rùa Pháo",
    "Bloody Knight": "Kỵ sĩ Máu",
    "Chimera": "Quái thú Chimera",
    "Dark Guard": "Vệ binh Bóng tối",
    "Dark Mage": "Pháp sư Bóng tối",
    "Dark Phalanx": "Đội hình Bóng tối",
    "Fire Worm": "Sâu Lửa",
    "Hell Hound": "Chó săn Địa ngục",
    "Red Gladiator": "Đấu sĩ Đỏ",
    "King Spider": "Vua Nhện",
    "Mokova": "Mokova",
    "Seto": "Seto",
    "Temple Guard": "Vệ binh Đền thờ",
    "Revived Archer": "Xạ thủ Hồi sinh",
    "Hobogolem": "Người máy Hobogolem",
    "Revived Fighter": "Chiến binh Hồi sinh",
    "Revived Mechanician": "Cơ khí Hồi sinh",
    "Revived Pikeman": "Thương thủ Hồi sinh",
    "Gorgon": "Quỷ đầu rắn Gorgon",
    "Revived Atalanta": "Atalanta Hồi sinh",
    "Revived Knight": "Kỵ sĩ Hồi sinh",
    "Revived Magician": "Pháp sư Hồi sinh",
    "Revived Priestess": "Tư tế Hồi sinh",
    "GoblinShaman": "Yêu tinh Pháp sư",
    "Hest": "Hest",
    "King Bat": "Vua Dơi",
    "Mimic": "Rương Quái Mimic",
    "Niken": "Niken",
    "Devil Shy": "Ác quỷ Devil Shy",
    "Igolation": "Igolation",
    "Kakoa": "Kakoa",
    "Naz Senior": "Naz Trưởng lão",
    "Ruca": "Ruca",
    "Sprin": "Sprin",
    "Undead Maple": "Phong Linh Hồn",
    "Xetan": "Xetan",
    "Cokris": "Cokris",
    "Fright Nemyun": "Nỗi sợ Nemyun",
    "El Rasi Kun": "El Rasi Kun",
    "Apostasy": "Kẻ bội đạo Apostasy",
    "Armored Beetle": "Bọ cánh cứng Giáp sắt",
    "Fire Colossus": "Khổng lồ Lửa",
    "Babel": "Ác thần Babel",
    "Bauton": "Bauton",
    "Cyclops": "Quái vật Một mắt",
    "Valento": "Chúa tể Băng Valento",
    "Grave Shakins": "Bóng ma Mộ cổ",
    "Kelvezu": "Hắc long Kelvezu",
    "Mekhist": "Mekhist",
    "Guilty Gorden": "Gorden Tội lỗi",
    "King Rabie": "Vua Rabie",
    "Platin Mav": "Platin Mav",
    "Castle Door": "Cổng Lâu đài",
    "Bargon": "Bargon",
    "Dark Phantom": "Bóng ma Bóng đêm",
    "Decoy": "Hình nhân",
    "Maximum Decoy": "Hình nhân Tối thượng",
    "Figon": "Figon",
    "Guardian Saint": "Thánh Hộ mệnh",
    "Head Cutter": "Đồ tể Chặt đầu",
    "Hobgoblin": "Yêu tinh Hobgoblin",
    "Wild Goblin": "Yêu tinh Hoang dã",
    "Hulk": "Người khổng lồ Hulk",
    "Imitir Guard": "Vệ binh Imitir",
    "Horropion": "Horropion",
    "Ricarten Militia": "Dân quân Ricarten",
    "Ricarten Guard": "Lính gác Ricarten",
    "Imperial Guard": "Vệ binh Hoàng gia",
    "Cursed Web": "Mạng nhện Nguyền rủa",
    "Web": "Nhện tơ",
    "Zombie": "Xác sống",
    "Lava Golem": "Người dung nham",
    "Wanted Wolf": "Sói Truy nã",
    "Wanted Morif": "Morif Truy nã",
    "Fury": "Ác thần Fury",
    "Hybrid Fury": "Fury Lai tạo",
    "Defensive Fury": "Fury Phòng thủ",
    "Offensive Fury": "Fury Tấn công",
    "Tulla": "Ác thần Băng Tulla",
    "Ice Serpent": "Rắn Băng",
    "Ice Worm": "Sâu Băng",
    "Minebat": "Dơi Hầm mỏ",
    "MineGolem": "Người máy Hầm mỏ",
    "Seal Crasher": "Kẻ phá Phong ấn",
    "Tarantulika": "Nhện Chúa Tarantulika",
    "Undead Manager": "Quản ngục Bất tử",
    "Undead Miner": "Thợ mỏ Bất tử",
    "Master Raymon": "Bậc thầy Raymon",
    "Arma": "Arma",
    "Buma": "Buma",
    "Crypt": "Bóng ma Mộ địa",
    "Cyclops Knight": "Kỵ sĩ Một mắt",
    "Dawlin": "Dawlin",
    "Doral": "Doral",
    "Egan": "Egan",
    "Evil Plant": "Cây Tà ác",
    "Ghost": "Hồn ma",
    "Ghoul": "Ngạ quỷ Ghoul",
    "Haunting Maple": "Cây Phong Ma ám",
    "Mephit": "Mephit",
    "Minigue": "Minigue",
    "Silver Minigue": "Minigue Bạc",
    "Mire Keeper": "Người giữ Đầm lầy",
    "Mummy": "Xác ướp",
    "Mush": "Nấm độc",
    "Mushroom Ghost": "Hồn ma Nấm",
    "Mutant Rabie": "Rabie Đột biến",
    "Mutant Tree": "Cây Đột biến",
    "North Goblin": "Yêu tinh Phương Bắc",
    "PlantLord": "Chúa tể Thực vật",
    "Scorpion": "Bọ cạp",
    "Sen": "Sen",
    "Shadow": "Bóng đêm",
    "Skeleton": "Bộ xương",
    "Skeleton Archer": "Cung thủ Xương",
    "Skeleton Knight": "Kỵ sĩ Xương",
    "Skeleton Ranger": "Thợ săn Xương",
    "Slaughter": "Đồ tể",
    "Sliver": "Sliver",
    "Thorn Crawler": "Quái Gai bò",
    "Titan": "Người khổng lồ Titan",
    "Tobie": "Tobie",
    "Fire Elemental": "Nguyên tố Lửa",
    "Metal Golem": "Người máy Kim loại",
    "Wolverine": "Người sói Wolverine",
    "Master Verkan": "Bậc thầy Verkan",
    "Ice Crystal": "Pha lê Băng",
    "Lightning Crystal": "Pha lê Sét",
    "Tower Crystal": "Pha lê Tháp",
    "Fire Crystal": "Pha lê Lửa",
    "Tower of Valhalla": "Tháp Valhalla",
    # SOD extra base names (after stripping "SOD_")
    "Avelin Queen": "Nữ hoàng Avelin",
    "Dark Knight": "Kỵ sĩ Bóng đêm",
    "Doom Lord": "Chúa tể Diệt vong",
    "Morgonyte": "Morgonyte",
    "Shadow Phalanx": "Đội hình Bóng tối",
    "Unseen": "Vô hình Unseen",
}


NPC_CHATS: dict[str, str] = {
    "Welcome. This is a refreshing area in the Acacia Grove.": "Chào mừng. Đây là khu vực thoáng đãng trong Rừng Keo.",
    "At the entrance of the Acacia Grove,there is a place called Goblin Hill where are many Hobgoblins rover.": "Ngay lối vào Rừng Keo có Đồi Yêu Tinh, nơi rất nhiều Hobgoblin đang lang thang.",
    "The Mushroom Cave is on the westsideof the Acacia Grove, but only strongwarriors can pass.": "Hang Nấm nằm ở phía tây Rừng Keo, nhưng chỉ chiến binh mạnh mẽ mới có thể đi qua.",
    "Be careful of Cyclops here.They are stronger than other monsters.": "Hãy cẩn thận với Quái Một Mắt ở đây. Chúng mạnh hơn hẳn các quái vật khác.",
    "Any useless stone can be turned intocrystal through smelting.": "Mọi viên đá vô dụng đều có thể luyện thành pha lê qua quá trình nung chảy.",
    "A crystal turns to very useful rune for item making by infusing the power of sheltoms.": "Pha lê khi thấm nhuần sức mạnh của Sheltom sẽ hóa thành Cổ ngữ rất hữu ích để chế tạo trang bị.",
    "All runes used for item making can only be made by me on the continent of Priston.": "Tất cả Cổ ngữ dùng để chế tạo trang bị trên lục địa Priston chỉ có ta mới tạo ra được.",
    "Hey you.. I will give you a great item if you bring me the Babel's Horn": "Này bạn... Tôi sẽ tặng bạn một món đồ tuyệt vời nếu mang cho tôi Sừng của Babel.",
    "I want the Babel's horn.. There's something special about it...": "Tôi muốn có Sừng của Babel... Ở nó có thứ gì đó rất đặc biệt...",
    "I am tired of Goblin's clothes and I think the Babel's Horn looks good on a person like me": "Tôi chán ngấy bộ đồ Yêu tinh rồi và nghĩ Sừng của Babel sẽ hợp với một người như tôi.",
    "I cannot sleep because of the Babel's Horn. Can you bring me the Babel's Horn?": "Tôi mất ngủ vì nghĩ đến Sừng của Babel. Bạn có thể mang nó về cho tôi không?",
    "Who will become a winner this weekend?": "Ai sẽ là người chiến thắng vào cuối tuần này?",
    "Bless Castle starts one a week,and if a clan is broken Tower of Valhalla,the clan get the ownership.": "Công thành Lâu đài Phù hộ diễn ra mỗi tuần một lần; Hội nào phá hủy được Tháp Valhalla sẽ giành quyền sở hữu.",
    "If you win the battle, get a great reward. Do you want to try?": "Nếu thắng trận, phần thưởng sẽ vô cùng hậu hĩnh. Bạn có muốn thử sức không?",
    "Watch over the live battle game online easily.": "Bạn có thể dễ dàng theo dõi trực tiếp trận chiến công thành.",
    "You do better talk with Uncle Damon in Bamboo Forest if you want to go Bless Castle.": "Nếu muốn đến Lâu đài Phù hộ, bạn nên nói chuyện với Bác Damon ở Rừng Trúc.",
    "I think the next seige is going to be a deadly battle.": "Tôi nghĩ trận công thành sắp tới sẽ vô cùng khốc liệt.",
    "What do you need?": "Bạn cần gì nào?",
    "I am the first of Vender Sisters.": "Tôi là chị cả trong Ba Chị Em Thương Nhân.",
    "Rozalin, Rossa and I would like to open big street vendor in Ricarten.": "Rozalin, Rossa và tôi muốn mở một sạp hàng lớn ở thành Ricarten.",
    "Someone said you should use a core if you want to go return to town.": "Nghe nói bạn nên dùng Đá Dịch chuyển nếu muốn quay về thành.",
    "Shellbi, Rossa and I would like to open big street vendor in Ricarten.": "Shellbi, Rossa và tôi muốn mở một sạp hàng lớn ở thành Ricarten.",
    "If you were teleported to this place, you'll need a core to leave.": "Nếu bạn dịch chuyển đến đây, bạn sẽ cần Đá Dịch chuyển để rời đi.",
    "Sometimes, you can see the light of Valhalla tower here.": "Đôi khi từ đây bạn có thể thấy ánh sáng của Tháp Valhalla.",
    "I am the youngest sister of the Vendor Sisters.": "Tôi là em út trong Ba Chị Em Thương Nhân.",
    "My sisters and I manage hope to open a street vendor in big town!": "Chị em tôi mong sẽ mở được một cửa hàng ở thành phố lớn!",
    "I have many things for sale. Here, have a look.": "Tôi có nhiều món đồ muốn bán. Mời bạn xem qua.",
    "Come here to buy again!": "Nhớ ghé mua tiếp nhé!",
    "Crystal Towers have three different attribute types: fire, ice, and electric. Use them well.": "Tháp Pha lê có ba thuộc tính: Lửa, Băng và Sét. Hãy tận dụng chúng thật khéo léo.",
    "The taxes are now being paid by every town.": "Thuế từ các thị trấn hiện đang được thu đầy đủ.",
    "I've been spending all my life advising you on finance and defence of the Tower.": "Cả đời ta chỉ cống hiến để cố vấn tài chính và phòng thủ cho Tòa tháp.",
    "Yes, Master, how may I serve you?": "Vâng thưa Chủ nhân, tôi có thể phục vụ ngài điều gì?",
    "I wish to be Verkan's pupil someday and fight as one of the mercenary.": "Ước gì một ngày nào đó tôi được làm đệ tử của Verkan và chiến đấu như một lính đánh thuê.",
    "Your warehouses in every town are being shared with each other.": "Kho đồ của bạn ở mọi thị trấn đều được liên thông với nhau.",
    "Sometimes I just want to rest, but it takes away my fatigue when I see you happy to get items back from me.": "Đôi lúc tôi chỉ muốn nghỉ ngơi, nhưng nhìn thấy bạn vui vẻ nhận lại đồ là tôi hết mệt ngay.",
    "Bless Castle has tall and solid walls to protect itself well.": "Lâu đài Phù hộ có tường thành cao và kiên cố để bảo vệ vững chắc.",
    "I have just joined a militia. How could they order me around like a guard! It doesn't make sense!": "Tôi mới gia nhập dân quân mà họ sai bảo như lính gác thực thụ vậy! Thật vô lý!",
    "When Bless Castle opens, many warriors do a battle here.": "Khi Lâu đài Phù hộ mở cửa, rất nhiều chiến binh tới đây giao tranh.",
    "You cannot enter this castle right now!": "Lúc này bạn không thể vào trong lâu đài!",
    "Don't bother me, or I'll call the royal guards to remove you.": "Đừng làm phiền tôi, không tôi gọi cận vệ hoàng gia đuổi bạn đi đấy.",
    "Hey yo! Don't point your weapon at me like that.": "Này! Đừng chĩa vũ khí về phía tôi như thế.",
    "If you see my Cecillia, please tell her I am fine.": "Nếu gặp Cecillia của tôi, nhắn với cô ấy rằng tôi vẫn bình an.",
    "Watch out. There are strong monstersbehind this bridge.": "Coi chừng đấy. Phía sau cây cầu này có rất nhiều quái vật mạnh.",
    "Be careful. Walk slowly! This bridgecould collapse at any time.": "Cẩn thận, đi chậm thôi! Cây cầu này có thể sập bất cứ lúc nào.",
    "Stay here. Something dangerous is waiting for you behind this bridge.": "Đừng qua đó. Thứ gì đó rất nguy hiểm đang chờ phía bên kia cầu.",
    "Going to Navisko? Be sure to say hello to the Desert Guard!": "Bạn đi Navisko à? Nhớ gửi lời chào tới Lính gác Sa mạc nhé!",
    "Khaaaaaooooooooo! Grrrrrrrrrrrrrreeeeeeeeeeeeeerrrrrr...": "Khààààoooo! Gừừừừừrrrr...",
    "Woooooooooooowwwwwwww~~": "Woooooooooooowwwwwwww~~",
    "Call me genius clan 'Mr.Buma.' cough.. cough..": "Hãy gọi ta là thiên tài Hội 'Ngài Buma.' Khụ... khụ...",
    "The only way to go to Bless Island is by teleportation.": "Cách duy nhất đến Đảo Phù hộ là thông qua dịch chuyển.",
    "I'm the only person who can teleportpeople to Bless Castle.": "Ta là người duy nhất có thể dịch chuyển mọi người tới Lâu đài Phù hộ.",
    "If you are a skilled worrior, you better join the Knight's Kingdom.": "Nếu là chiến binh lão luyện, ngươi nên gia nhập Vương quốc Kỵ sĩ.",
    "In order to join the Royal Court, look for Royalmage Ray in Pillia.": "Để gia nhập Hoàng triều, hãy tìm Pháp sư Hoàng gia Ray tại Pillai.",
    "I learned from the best... Verkan, skill master of Tempskron.": "Ta đã học từ người giỏi nhất... Verkan, bậc thầy kỹ năng của Tempskron.",
    "Stay away. This is area is highly dangerous and only nationally certified strong warriors can pass.": "Tránh xa ra. Khu vực này cực kỳ nguy hiểm, chỉ những chiến binh tinh nhuệ được công nhận mới được qua.",
    "Warriors at level 50 may pass here.": "Chiến binh từ cấp 50 trở lên mới được đi qua đây.",
    "This is a restricted area because many deadly monsters wander about inthe desert.": "Đây là khu vực cấm vì rất nhiều quái vật chết người đang lảng vảng ngoài sa mạc.",
    "A Cursed Temple is in the eastern part of the Battlefield of the Ancients behind me.": "Ngôi Đền Bị Nguyền nằm ở phía đông Chiến Trường Cổ Phía Sau lưng tôi.",
    "I heard many people from this town are warm-hearted.": "Tôi nghe nói rất nhiều người ở thị trấn này có tấm lòng nhân hậu.",
    "King Hopy broke the wall in the dungeon and a hidden room was discovered. What's the room's purpose?": "Vua Hopy đã phá bức tường trong ngục tối làm lộ ra một căn phòng bí mật. Căn phòng đó dùng để làm gì nhỉ?",
    "This is the dungeon constructed by the ancient to imprison something.": "Đây là ngục tối do người cổ đại xây dựng để giam cầm một thế lực nào đó.",
    "Warriors at level 40 may pass here.": "Chiến binh từ cấp 40 trở lên mới được đi qua đây.",
    "King Hopy, captain of the Hopy unit,appears in the Ancient Dungeon.": "Vua Hopy, thủ lĩnh đội quân Hopy, xuất hiện tại Hầm Ngục Cổ Đại.",
    "This potion is made from natural spring water. Priestesses wash themselves in the spring from time to time.": "Loại bình này được làm từ nước suối tự nhiên, nơi các Nữ Tư Tế thỉnh thoảng ghé tắm.",
    "Vital water from this spring is for sale. If you need vital water or have items to sell, let me know.": "Nước suối sinh lực ở đây có bán sẵn. Nếu cần mua nước hoặc bán đồ, cứ bảo tôi.",
    "Not everyone can enter the Beehive Cave in the westside of the Land of Dusk.": "Không phải ai cũng vào được Hang Ong ở phía tây Vùng Đất Hoàng Hôn.",
    "Beedogs and Devilish Tree in the Forest of Spirits outh of here, produce honey and mysterious oil.": "Ong Chó và Cây Ác Quỷ ở Rừng Linh Hồn phía nam tạo ra mật ong và dầu huyền bí.",
    "Sheltom pieces which have inherited invisible power are called Force orbs.": "Những mảnh Sheltom chứa nguồn sức mạnh vô hình được gọi là Ngọc Lực.",
    "This technique is from a different culture, apart from Tempskron and Morion.": "Kỹ thuật này bắt nguồn từ một nền văn hóa khác, tách biệt với Tempskron và Morion.",
    "Please note that Force orbs will be expended when used.": "Lưu ý rằng Ngọc Lực sẽ bị tiêu hao khi sử dụng.",
    "You may have unbelievable attacking power during the use of Force Orbs.": "Bạn sẽ sở hữu sức tấn công phi thường trong thời gian kích hoạt Ngọc Lực.",
    "Khaaaaaaaaaaaaaooooooooooooo": "Khààààaaaaaaaaaoooooooooo",
    "Khhhhhhhhhhhhuuuuuuaaaaaaaaa": "Khùùùùùuuuuuuaaaaaaaaa",
    "Phhhhhuuuuuuuurrrrrrrrrrr..": "Phùùùùùuuurrrrrrrrr..",
    "Khhhhhhhaaaaaaaaaaaaaaooooo..!": "Khààààaaaaaaaaaooooo..!",
    "Grrrrrrrrrrrrrrr..": "Gừừừừừrrrr..",
    "Welcome to the monsters' den!! Ohhhhhhhhhoooo..": "Chào mừng đến hang ổ quái vật!! Ồhhhhhhồồ...",
    "Lets see if I have something under your name to pick up.": "Để xem có món đồ nào gửi dưới tên bạn không nhé.",
    "OKay. Let me see. Hmmm. Hmmmm. What is your name again?": "Được rồi, để tôi xem. Hừm... Tên bạn là gì nhỉ?",
    "I don't think I have anything new for you. Let me check again.": "Hình như chưa có món nào mới gửi cho bạn. Để tôi kiểm tra lại.",
    "Did you order something? If you do not see it, you may need to login tothe world again!": "Bạn có nhận đặt hàng gì không? Nếu chưa thấy, thử đăng nhập lại vào thế giới nhé!",
    "The tower is full of tortured souls.Please, free us...": "Ngọn tháp đầy rẫy những linh hồn bị dày vò. Xin hãy giải thoát cho chúng tôi...",
    "The curse of Igolanos is powerful. We are forever chained here...": "Lời nguyền của Igolanos quá mạnh. Chúng tôi bị giam cầm vĩnh viễn nơi đây...",
    "It was called Beehive Cave before, but now it turned into monsters' denbecause the wall leading to the Sanctuary...": "Trước đây nơi này gọi là Hang Ong, nhưng nay đã thành hang quái vật vì bức tường dẫn sang Thánh Địa...",
    "This is Beehive Cave. Only trained warriors can pass here.": "Đây là Hang Ong. Chỉ những chiến binh đã rèn luyện mới được qua đây.",
    "You can go to the Mushroom Cave in the land of Tempskron, which is alsolinked to the Santuary of Darkness.": "Bạn có thể tới Hang Nấm bên vùng đất Tempskron, nơi cũng thông sang Thánh Địa Bóng Tối.",
    "There is a passage deep down in the cave, which leads to the Santuary ofDarkness.": "Có một lối đi sâu dưới đáy hang dẫn thẳng tới Thánh Địa Bóng Tối.",
    "Please, bring a mixed item to me.": "Xin hãy mang cho tôi một trang bị đã pha trộn.",
    "Let me exchange an unmixed item to random.": "Để tôi đổi một món chưa pha trộn sang món ngẫu nhiên.",
    "If grandpa Morald knows, he would be disappointed.": "Nếu ông Morald mà biết, chắc ông ấy sẽ thất vọng lắm.",
    "Navisko is a small city located in the Center of Tempskron.": "Navisko là một thị trấn nhỏ nằm ở trung tâm vùng Tempskron.",
    "Your muscles will be sore when you wake up in the morning.": "Sáng mai thức dậy hẳn cơ bắp của bạn sẽ đau nhừ đấy.",
    "Last night I dreamt a mechanician attacked me. It hurt me so badly andfelt so real. It feels so real even now.": "Đêm qua tôi mơ thấy một Cơ khí sĩ tấn công mình. Đau đến mức bây giờ nghĩ lại vẫn thấy như thật.",
    "After SOD ampitheater opened, many warriors vist Navisko. It become oneof the attractions in Priston Land.": "Từ khi đấu trường SOD mở cửa, nhiều chiến binh tới thăm Navisko khiến nơi đây trở thành điểm đến nổi tiếng.",
    "Did you see the Warp Gate at the center of the village?": "Bạn có thấy Cổng Dịch chuyển ở giữa làng không?",
    "There is rumour about a bunch of monsters wandering in the village, but I've never seen any of them. How strange..!": "Có tin đồn lũ quái vật lảng vảng trong làng, nhưng tôi chưa bao giờ thấy con nào. Thật kỳ lạ...!",
    "I think I saw a bunch of Bargons last night. I forgot what happened after. Something must be wrong here.": "Hình như đêm qua tôi thấy cả bầy Bargon. Sau đó thế nào tôi quên sạch rồi. Chắc chắn có chuyện bất thường.",
    "Many people come in and out to visitthe SOD amphitheater. It's not easy to guard the city all by myself.": "Rất nhiều người ra vào đấu trường SOD. Một mình tôi canh gác cả thị trấn không hề dễ chút nào.",
    "People coming through the Warp Gate gives me a headache. I can't controlthem unless they pass the official gateway.": "Người đi qua Cổng Dịch chuyển khiến tôi đau đầu quá. Không đi qua cổng chính thì tôi chẳng thể kiểm soát hết.",
    "These are Navisko's specialties. Only I can produce them. Take a lookat my precious products.": "Đây là đặc sản của Navisko, chỉ có tôi mới rèn được. Hãy xem qua những món đồ quý giá này.",
    "There is no one who manufactures stronger weapons and armory than me in this continent.": "Trên lục địa này không ai chế tạo vũ khí và áo giáp mạnh hơn tôi đâu.",
    "SOD warriors never show up here. Does it mean that they don't care for my weapons? How strong are they?": "Các chiến binh SOD chẳng bao giờ ghé qua đây. Họ không thèm để mắt tới vũ khí của tôi sao? Họ mạnh cỡ nào chứ?",
    "If you have something to sell, take them out. If you need something, this is the place for the strongest...": "Có đồ muốn bán cứ lấy ra. Còn nếu cần mua, đây chính là nơi có những trang bị mạnh nhất...",
    "This is the third branch of Sir. Maron's Witchcraft Store. We ensure the same quality as the main branch.": "Đây là chi nhánh thứ 3 cửa hàng Phép thuật của Ngài Maron. Chất lượng hoàn toàn tương đương cửa hàng chính.",
    "The quality is same. The only difference is that these items are made in Pillai.": "Chất lượng y hệt nhau, chỉ khác là các món này được chế tác tại Pillai.",
    "sir. Maron is the only person who can make such equipment in the wholecontinent.": "Trên toàn lục địa, Ngài Maron là người duy nhất chế tạo được loại trang bị như vậy.",
    "If you need to buy witchcraft equipments, take a close look at ourproducts.": "Nếu cần mua trang bị phép thuật, hãy xem kỹ các sản phẩm của chúng tôi.",
    "Potions for emergency treatment are as important as water in the desert.": "Thuốc hồi phục khẩn cấp cũng quý giá như nước uống giữa sa mạc vậy.",
    "This is the only place where you canpurchase potions around here.": "Đây là nơi duy nhất quanh đây mà bạn có thể mua được bình hồi phục.",
    "People want to buy large amount of potions as monsters get more furious.": "Quái vật ngày càng hung hãn nên ai cũng muốn mua thật nhiều bình thuốc.",
    "Make sure to keep enough potions to cross the desert. I'm sure you can'tafford to return here to buy more.": "Hãy mang đủ bình thuốc trước khi vượt sa mạc. Bạn không muốn phải quay lại mua thêm giữa chừng đâu.",
    "I came all the way to look for a pair of Amulets.": "Tôi lặn lội đường xa tới đây để tìm một cặp Bùa hộ mệnh.",
    "He was a monster but we loved each other so much.": "Chàng tuy là quái vật nhưng chúng tôi từng yêu nhau sâu đậm.",
    "A pair of Amulets was a seal of our love and I will never forgive who stole them.": "Cặp Bùa là tín vật tình yêu của chúng tôi; tôi sẽ không bao giờ tha thứ cho kẻ đánh cắp nó.",
    "Finally, Midranda has come to this place": "Cuối cùng thì Midranda cũng đã đặt chân tới nơi này...",
    "Please take back our Pillai, Brave warrior.": "Xin hãy giành lại thành Pillai cho chúng tôi, chiến binh dũng cảm.",
    "This old man became a mess because of Midranda.": "Ông già này đã tan nát hết cả vì tên Midranda.",
    "Will I ever be able to see Pillai intact again before I die?": "Trước khi nhắm mắt, liệu tôi có còn được thấy thành Pillai nguyên vẹn như xưa?",
    "I have researched and studied for the prosperity of Pillai all my life.": "Cả đời tôi đã nghiên cứu không ngừng vì sự phồn vinh của thành Pillai.",
    "I keep thinking about what I can do to get Pillai back.": "Tôi luôn trăn trở xem mình có thể làm gì để giành lại Pillai.",
    "Please use the Teleport Core when you go to battle, it is the crystal I have studied.": "Khi ra trận hãy mang theo Đá Dịch chuyển, đó là viên pha lê mà tôi đã nghiên cứu.",
    "Brave warrior. Please take our Pillai back.": "Chiến binh dũng cảm, xin hãy giải phóng Pillai cho chúng tôi.",
    "Morif has not returned since he has gone out to find new sheltoms. I will do the aging for time being.": "Từ lúc đi tìm Sheltom mới tới giờ Morif vẫn chưa về. Tạm thời tôi sẽ đảm nhận việc cường hóa.",
    "Please tell Morif to come back once you see him. I hope he is not in anytrouble.": "Nếu gặp Morif nhớ bảo ông ấy về nhé. Mong là ông ấy không gặp rắc rối gì.",
    "I am not as experienced as Morif so there is risk of failure. But I willdo my best.": "Tôi chưa có kinh nghiệm như Morif nên vẫn có rủi ro thất bại, nhưng tôi sẽ cố hết sức.",
    "The city of Pillai is floating in the air but you don't have to worry about falling down.": "Thành phố Pillai lơ lửng giữa không trung nhưng bạn đừng lo bị rơi xuống.",
    "Pillai is safe from outside threats because it's drifting in the air.": "Pillai được an toàn trước hiểm họa bên ngoài nhờ lơ lửng trên bầu trời.",
    "Please keep quiet when you stay in the city because most warriors here are in Meditation.": "Xin hãy giữ trật tự khi ở trong thành vì đa phần các chiến binh ở đây đang tu luyện thiền định.",
    "Everything floating in the air in the city is controlled by the magical power, in which Morions take a pride.": "Mọi thứ trôi nổi trong thành đều nhờ nguồn ma lực mà người Morion luôn tự hào.",
    "The path ends here. If you want to go to the forest, you can use the Warp Gate in the south of the city.": "Đường đến đây là hết. Nếu muốn vào rừng, bạn có thể dùng Cổng Dịch chuyển ở phía nam thành.",
    "Behind me, there is the Warp Gate that teleports you everywhere. You need to a wing to use the Warp Gate.": "Phía sau tôi là Cổng Dịch chuyển đi khắp mọi nơi. Bạn cần có Đôi cánh để sử dụng cổng.",
    "If you need to make a wing, or upgrade your old one, you can use the warp now to visit the inventor of the Warp...": "Nếu cần chế tạo hoặc nâng cấp Cánh, hãy dùng cổng ngay để tới gặp người phát minh Cổng Dịch chuyển...",
    "Teleportation is free for Ricarten and Pillai. You need a wing for gainaccess to other areas.": "Dịch chuyển giữa Ricarten và Pillai được miễn phí. Để đến vùng khác bạn cần có Cánh.",
    "I didn't expect Midranda to invade Pillai...": "Tôi không ngờ Midranda lại dám tấn công vào tận Pillai...",
    "I always thought that Pillai is safe, but this thought is now broken.": "Tôi luôn tin Pillai bất khả xâm phạm, giờ niềm tin ấy đã sụp đổ rồi.",
    "My body is injured, but I can still make good weapons.": "Thân thể tuy bị thương nhưng tôi vẫn có thể rèn ra những vũ khí tốt.",
    "I can't believe that prosperous Pillai just became ashes in such a short time.": "Thật không thể tin Pillai trù phú lại hóa thành tro tàn chỉ trong chốc lát.",
    "This is the Tower Shield I made. Nobody can make such things.": "Đây là Khiên Tháp do chính tay tôi rèn. Không ai làm được cái thứ hai đâu.",
    "Well, I can easily make much better armor than this. But why bother? There is no one to buy them, anyway.": "Tôi làm giáp xịn hơn thế này dư sức, nhưng làm để làm gì khi chẳng có ai mua?",
    "What? I'm a clumsy blacksmith? What about my great Tower Shield, Huh?": "Cái gì? Bảo tôi là thợ rèn vụng về ư? Thế Khiên Tháp tuyệt tác của tôi thì sao hả?",
    "You're not supposed to look for the weapons here. Go and see Mr.Bartz atthe next store. Don't bother me...": "Đừng tìm vũ khí ở đây. Sang gặp ông Bartz ở tiệm bên cạnh đi. Đừng làm phiền tôi...",
    "I don't deserved to be honored as a guard of Pillai...": "Tôi không xứng đáng mang danh lính gác của thành Pillai...",
    "I'm just a sinner, I couldn't defend Pillai, the city of Moraion.": "Tôi chỉ là kẻ tội đồ, đã không thể bảo vệ Pillai - thành phố của người Morion.",
    "Midranda and its subordinates have burned this city into ashes.": "Midranda và lũ tay sai đã thiêu rụi thành phố này thành tro bụi.",
    "I can still remember the beatiful scenery of Pillai.": "Tôi vẫn nhớ mãi khung cảnh tuyệt đẹp của Pillai ngày nào.",
    "Monsters sneak in through the Warp Gate from time to time.": "Thỉnh thoảng quái vật lại lẻn vào qua Cổng Dịch chuyển.",
    "The city of Pillai is a serene and simple place. Try not to make a scene and get yourself in trouble.": "Thành Pillai vốn yên bình và giản dị. Đừng gây náo loạn kẻo tự chuốc lấy rắc rối.",
    "You must not get in the way of otherwarriors just for your own benefit.": "Tuyệt đối không được cản trở chiến binh khác chỉ vì lợi ích cá nhân.",
    "It seems that the guard over there is dozing off. Wake him up! I've never seen him awake... tut tut...": "Hình như tên lính đằng kia lại ngủ gật rồi. Đánh thức hắn dậy đi! Chưa bao giờ thấy hắn tỉnh táo cả...",
    "This is the jail to imprison criminals. Behave yourself if you donot to get confined here.": "Đây là nhà ngục giam giữ tội phạm. Hãy cư xử đàng hoàng nếu không muốn bị tống vào đây.",
    "Some people out there try to get in the jail to attract other people's attention. What a shame!": "Có những kẻ cố tình vào tù chỉ để gây chú ý. Thật đáng xấu hổ!",
    "I heard Tempskrons confine Wolves in jail. What a waste!": "Nghe nói người Tempskron nhốt cả Sói vào ngục. Thật lãng phí!",
    "It is very boring to guard the jail by myself. Just drop by when you have time. Yawnnnn...": "Một mình canh ngục chán chết đi được. Rảnh rỗi nhớ ghé nói chuyện cho vui nhé. Ngáp...",
    "Items can be lost during reinforcement session.": "Trang bị có thể bị mất trong quá trình cường hóa (Aging).",
    "The Aging system is designed to draw maximum capacity of the items ,and there is a possibility to lose the items...": "Hệ thống Aging giúp khai phá tối đa sức mạnh trang bị, nhưng luôn tồn tại nguy cơ mất đồ...",
    "You can use the Aging System any time if you have needed Sheltoms and required money.": "Bạn có thể dùng Aging bất cứ lúc nào khi có đủ Sheltom và tiền vàng cần thiết.",
    "Are you ready? Now let's start the Aging!": "Sẵn sàng chưa? Hãy bắt đầu cường hóa thôi!",
    "We sell witchcraft equipments here. If you are a magician, you can find many useful things in here.": "Ở đây bán trang bị phép thuật. Nếu là Pháp sư, bạn sẽ tìm được nhiều món rất hữu dụng.",
    "Welcome. We deal with equipments formages and priestess (Witchcraft!). Take a look at our products.": "Chào mừng. Chúng tôi bán trang bị phép thuật cho Pháp sư và Tư tế. Mời bạn xem qua.",
    "We have the 2nd branch store in Ruinen and the 3rd branch store in Navisko.": "Chúng tôi có chi nhánh 2 ở Ruinen và chi nhánh 3 tại Navisko.",
    "Most of witchcraft equipments in thecontinent are designed and built by me.": "Phần lớn trang bị phép thuật trên lục địa đều do tay tôi thiết kế và chế tác.",
    "The Energy that transforms MP into physical power, is called a magic!": "Nguồn năng lượng chuyển hóa MP thành sức mạnh thực chiến được gọi là ma pháp!",
    "Only Morions can study at the Academy of Witchcraft.": "Chỉ người Morion mới có thể theo học tại Học viện Phép thuật.",
    "You have to be careful how to distribute skill points because you only have one chance!": "Hãy phân bổ điểm kỹ năng thật cẩn thận vì bạn chỉ có một cơ hội thôi!",
    "You can learn the 2nd skills only ifyour rank-up is done.": "Bạn chỉ có thể học kỹ năng bậc 2 sau khi hoàn thành thăng cấp.",
    "Strong or weak, you have to carry these potions with you.": "Dù mạnh hay yếu, bạn cũng luôn phải mang theo bình hồi phục bên mình.",
    "Even the strongest warrior will get beaten up by monsters without thesepotions.": "Ngay cả chiến binh mạnh nhất cũng sẽ bị quái vật đánh bại nếu thiếu những bình thuốc này.",
    "We're not able to manufacture Mana potions with current technology.": "Với kỹ thuật hiện tại chúng tôi chưa thể tự chế tạo bình Mana.",
    "It is the golden rule for warriors to bring potions in person.": "Luôn tự mang theo bình hồi phục bên người là nguyên tắc vàng của mọi chiến binh.",
    "If you have too many things to hold,you can leave them to me. I'll keep them safe.": "Nếu mang quá nhiều đồ, cứ gửi lại cho tôi giữ giúp an toàn.",
    "You have to rearrange items occasionally because of the space limit of the warehouse.": "Thỉnh thoảng bạn nên sắp xếp lại đồ vì sức chứa kho có giới hạn.",
    "I feel exhausted after a long day's work. Can you come again later?": "Sau một ngày làm việc dài tôi thấy rã rời quá. Lát nữa bạn quay lại được không?",
    "There is nothing to worry about because this warehouse is connected to the warehouse in Tempskron.": "Không cần phải lo đâu, kho này được kết nối trực tiếp với kho bên Tempskron.",
    "The city of Pillai is a serene and simple place. Try not to make a scene and calm down around here.": "Thành Pillai vốn yên bình và giản dị. Hãy giữ bình tĩnh và đừng gây ồn ào quanh đây.",
    "You must not get in the way of otherwarriors for your own good.": "Đừng cản đường các chiến binh khác vì lợi ích của chính bạn.",
    "It seems that the guard over there is dozing off. Wake him up! I've never seen him awake! Tut tut...": "Hình như tên lính đằng kia lại ngủ gật rồi. Đánh thức hắn dậy đi! Chưa bao giờ thấy hắn tỉnh cả!",
    "I will give you an item if you match the 8 pieces of the picture.": "Nếu bạn ghép đủ 8 mảnh ghép bức tranh, tôi sẽ tặng bạn một món đồ.",
    "I have almost found all of them. I am planning to find the rest by July 26th, so please bring me the rest by then.": "Tôi gần như tìm đủ hết rồi. Dự kiến sẽ xong vào ngày 26/7, nhớ mang số còn lại tới trước hôm đó nhé.",
    "If you bring me the picture of Priestess/Mechanician, I will give you an item.": "Nếu mang bức tranh Tư tế / Cơ khí sĩ tới, tôi sẽ tặng bạn một vật phẩm.",
    "I think most of the parts are found. I am looking for the complete picture until July 26th.": "Phần lớn các mảnh ghép đã tìm thấy. Tôi đang chờ hoàn thiện bức tranh trước ngày 26/7.",
    "Give me any quest...": "Hãy giao cho tôi bất kỳ nhiệm vụ nào...",
    "Knight's Kingdom and Royal Court. They are the few selected people.": "Vương quốc Kỵ sĩ và Hoàng triều là nơi quy tụ số ít những người tinh túy nhất.",
    "Too noisy here for me to perform my mind training. Please be quiet!": "Ở đây ồn quá tôi không thể tập trung rèn luyện tâm trí. Xin hãy giữ yên lặng!",
    "Royal mages are having a difficult battle in some places. we need to think about how to help them.": "Các Pháp sư Hoàng gia đang gặp nhiều trận đánh cam go. Chúng ta cần tìm cách chi viện cho họ.",
    "I think royal mages are only ones who can fight against Igolanos.": "Tôi nghĩ chỉ các Pháp sư Hoàng gia mới đủ sức chống lại Igolanos.",
    "I'm responsible for all the things regarding clans.": "Tôi phụ trách toàn bộ mọi vấn đề liên quan đến Hội (Clan).",
    "You need to reach to level 50 or higher and pay 500,000 gold to make a clan.": "Bạn cần đạt cấp 50 trở lên và trả 500.000 Vàng để lập Hội.",
    "The higher level a clan chief is, the more clan members he can have.": "Cấp độ Hội trưởng càng cao thì Hội càng tuyển được nhiều thành viên.",
    "You can use a clan mark and board service in the Priston Tale website.": "Bạn có thể thiết lập biểu tượng Hội và sử dụng bảng tin trên trang chủ Priston Tale.",
    "Everything has changed in one night.My legs got longer. My face became different. Besides, the whole town changed.": "Chỉ sau một đêm mọi thứ đã thay đổi. Chân tôi dài ra, mặt mũi khác hẳn, và cả thị trấn cũng đổi thay.",
    "There used be a huge statue here. I would take a nap leaning on it... Those were the days.": "Ở đây từng có một bức tượng lớn. Tôi hay dựa vào đó chợp mắt... Ôi những ngày xưa ấy.",
    "Have you heard of the Sanctary of Darkness? It is located between Beehive Cave and Mushroom Cave.": "Bạn từng nghe tới Thánh Địa Bóng Tối chưa? Nó nằm giữa Hang Ong và Hang Nấm đấy.",
    "I heard there is the Cursed Temple in the middle of desert. I've never been there before myself.": "Nghe nói có Đền Thờ Bị Nguyền nằm giữa sa mạc, nhưng chính tôi cũng chưa từng đặt chân tới.",
    "There is a city called Navisko wherecivilians turn into monsters at night. The city is cursed by an evilspirit.": "Có một thành phố tên Navisko nơi dân làng hóa quái vật vào ban đêm vì bị lời nguyền ác linh.",
    "Do you know about the Warp Gate? An inventor made it for teleportation.": "Bạn biết Cổng Dịch chuyển chứ? Một nhà phát minh đã tạo ra nó để đi lại tức thời.",
    "I heard that war match called SOD is held in Navisko.": "Tôi nghe nói giải đấu mang tên SOD được tổ chức tại Navisko.",
    "I became a good boy, but people usedto call me Longbo the obnoxious. People got terrified of me.": "Giờ tôi ngoan rồi, chứ trước đây người ta gọi tôi là Longbo ngỗ ngược, ai gặp cũng khiếp sợ.",
    "Welcome to Goden's. We deal with equipment for novice warriors.": "Chào mừng tới tiệm Goden. Chúng tôi bán trang bị cho tân binh.",
    "Here are various equipments suitablefor novice warriors.": "Ở đây có nhiều loại trang bị phù hợp cho các chiến binh mới nhập môn.",
    "I just made some new items today. The quality is top notch!": "Hôm nay tôi vừa rèn vài món mới. Chất lượng miễn chê luôn!",
    "Are you looking for something else? If so, please see Blacksmith Gus. He's on the west side of town.": "Bạn tìm món khác à? Vậy qua gặp Thợ rèn Gus ở phía tây thị trấn nhé.",
    "We have a large selection of items for novice warriors. Come on in!": "Chúng tôi có rất nhiều trang bị cho chiến binh mới. Mời vào xem!",
    "Our products ranges from novice weapons to armory. Take a look.": "Hàng hóa đủ cả từ vũ khí tân binh đến áo giáp. Cứ xem tự nhiên nhé.",
    "Can't find what you're looking for? Then go to Blacksmith Goden. He is just on the East side of town.": "Không tìm thấy thứ mình cần à? Ghé sang Thợ rèn Goden ở phía đông thị trấn xem sao.",
    "I don't make the same spears that the town guards use, but I do have other items that you might like.": "Tôi không rèn loại giáo giống lính gác thị trấn, nhưng có nhiều món khác có thể bạn sẽ thích.",
    "Don't feed them or bully them from the outside. We don't know what theywould do if they get mad.": "Đừng cho chúng ăn hay chọc phá từ bên ngoài. Chẳng biết chúng sẽ làm gì khi nổi giận đâu.",
    "These fellahs disappear at night andshow up again in the morning. They are weird creatures, you know.": "Mấy sinh vật này biến mất vào ban đêm rồi sáng lại xuất hiện. Thật kỳ quái.",
    "Tempskron's rank-up quest is to catch 3 of these fellahs and bring back 3 tokens.": "Nhiệm vụ thăng cấp của Tempskron là bắt 3 con này và mang về 3 tín vật.",
    "Don't get too close to the cage! I'mscared to think what might happen!": "Đừng đứng quá sát lồng sắt! Tôi sợ không dám nghĩ chuyện gì sẽ xảy ra đâu!",
    "This is the city of Ricarten locatedin the south of Tempskron Land.": "Đây là thành phố Ricarten nằm ở phía nam vùng đất Tempskron.",
    "Many people pass by the city, which makes our city the mecca of businessand trade in the entire continent.": "Rất đông người qua lại nơi đây, biến thành phố của chúng tôi thành trung tâm giao thương sầm uất nhất lục địa.",
    "What's the name of this city? This is Ricarten, the capital city of Tempskron. Remember that!": "Tên thành phố này là gì ư? Ricarten, thủ phủ của Tempskron. Hãy nhớ lấy!",
    "Many people live in this city, yet it's a peaceful place to be.": "Tuy đông đúc dân cư nhưng nơi đây vẫn là một thành phố thanh bình.",
    "If it's your 1st time to go hunting,you may want to go after Hoppies.": "Nếu là lần đầu đi săn, bạn nên thử săn lũ Hopy trước.",
    "Keep in mind that interfering other warriors' training or deceiving themis shameful thing to do.": "Hãy nhớ rằng cản trở người khác luyện tập hay lừa gạt đồng đội là việc đáng xấu hổ.",
    "Wake up the guard next you if he dozes off.": "Nếu thấy người lính bên cạnh ngủ gật, nhớ đánh thức cậu ta dậy nhé.",
    "Ricarten lies on the southmost of the Priston Land.": "Ricarten nằm ở cực nam của vùng đất Priston.",
    "Beware! Monsters will attack you beyond the bridge.": "Coi chừng! Ra khỏi cây cầu là quái vật sẽ tấn công bạn đấy.",
    "What is the purpose of Mixture? Well, you can maximize the capacity of equipments through one-time reinforcement.": "Pha trộn (Mix) dùng để làm gì ư? Bạn có thể tối ưu sức mạnh trang bị chỉ qua một lần cường hóa.",
    "Mixture is not only highly-developedtechnology but also the safest way to upgrade equipment.": "Pha trộn không chỉ là kỹ thuật tiên tiến mà còn là cách nâng cấp trang bị an toàn nhất.",
    "Mixing basically differs from Aging system with which you can lose the items during reinforcement.": "Pha trộn khác hẳn Aging ở chỗ bạn sẽ không bị mất trang bị trong lúc nâng cấp.",
    "Mixture system was introduced a few of millenniums ago and yet only halfof the system has been discovered.": "Kỹ thuật Pha trộn ra đời từ hàng thiên niên kỷ trước nhưng đến nay mới khám phá được một nửa.",
    "Stout body and noble mind are the key factors that reinforces skill ability.": "Thể chất cường tráng và tinh thần cao thượng là chìa khóa giúp phát huy tối đa kỹ năng.",
    "Tempskron's strength comes from the stout body. Now, discipline yourselffor better physical condition.": "Sức mạnh của Tempskron nằm ở thể lực phi thường. Hãy rèn luyện bản thân thật tốt.",
    "As you accumlate more skill points, your abilities will become stronger.": "Càng tích lũy nhiều điểm kỹ năng, năng lực của bạn sẽ càng mạnh mẽ.",
    "You have to train your skills harderin order to use them with great easeany time you want.": "Bạn phải khổ luyện kỹ năng nhiều hơn để sử dụng thành thục bất cứ lúc nào.",
    "Red potions restore HP and green potions is for STM. Be sure to have them with you always.": "Bình đỏ hồi HP còn bình xanh lá hồi Thể lực (STM). Nhớ luôn mang theo bên mình.",
    "Even the strongest warrior can't maintain his strength without my instant healing potions!": "Ngay cả chiến binh mạnh nhất cũng không thể trụ vững nếu thiếu bình hồi máu tức thì của tôi!",
    "I made all the potions that sell in this store on my own. What kind of potion do you need?": "Tất cả thuốc ở tiệm này đều do tự tay tôi điều chế. Bạn cần loại bình nào?",
    "You must select the potion that goeswith your HP.": "Bạn cần chọn loại bình phù hợp với lượng HP của mình.",
    "Here is the key. Just take it and donot touch my belongings!": "Chìa khóa đây. Cầm lấy và đừng đụng vào đồ đạc của tôi nhé!",
    "Being a warehouse keeper is much more complicated than you think. Trynot to visit me too often.": "Làm thủ kho phức tạp hơn bạn tưởng nhiều đấy. Đừng ghé làm phiền tôi nhiều quá nhé.",
    "You can deposit something here in Ricarten and take it back from the warehouse in Pillai becasue these...": "Bạn có thể gửi đồ ở Ricarten rồi sang Pillai rút ra vì hai kho đồ...",
    "What are these people doing in frontof me? I need room to breathe!": "Sao mọi người cứ đứng hết trước mặt tôi thế? Cho tôi chút không gian để thở đi!",
    "During special event, you can use star points to see a movie or redeem for gifts.": "Trong các sự kiện đặc biệt, bạn có thể dùng Điểm Sao để đổi nhiều phần quà hấp dẫn.",
    "What is star point? It's a bonus point that you can redeem for various gifts.": "Điểm Sao là gì ư? Đó là điểm thưởng giúp bạn quy đổi các phần quà khác nhau.",
    "I don't see why only Ruinen has not been changed at all...": "Tôi chẳng hiểu sao chỉ có làng Ruinen là chẳng thay đổi chút nào...",
    "We're originally nomads, but now we run a store in the around the borderof Tempskron and Morion.": "Vốn là dân du mục, nay chúng tôi mở tiệm ở vùng giáp ranh giữa Tempskron và Morion.",
    "Someday, I'll establish a decent village here. I will!": "Một ngày nào đó tôi nhất định sẽ gây dựng một ngôi làng khang trang ở đây!",
    "Monsters often come inside the village. There is nothing to stop them because this village is locatedin the middle...": "Quái vật thường tràn vào tận làng. Chẳng có gì ngăn cản được vì ngôi làng nằm ngay giữa...",
    "I don't have the best equipment but you may find them useful here and there.": "Tôi không có đồ xịn nhất nhưng chắc chắn sẽ có món hữu ích cho bạn lúc cần.",
    "Take a look at my inventory. There are equipments that both Tempskrons and Morions can use.": "Xem qua hàng của tôi đi. Có đủ trang bị cho cả người Tempskron lẫn Morion dùng đấy.",
    "I don't have fancy smithery, but my equipments are good enough to sell.": "Tuy lò rèn không hào nhoáng nhưng trang bị của tôi đủ tốt để tin dùng.",
    "I've been putting aside gold to helpestablish huge village here.": "Tôi đang tích góp tiền vàng để xây dựng một thị trấn lớn ở đây.",
    "This is the second branch of Sir. Maron's Witchcraft Store. Of course, Sir.": "Đây là chi nhánh thứ 2 cửa hàng Phép thuật của Ngài Maron. Chắc chắn rồi, thưa Ngài.",
    "We are selling witchcraft equipmentsmade by Sir. Maron. Have a look.": "Chúng tôi bán các trang bị phép thuật do Ngài Maron chế tác. Mời xem qua.",
    "See? Every equipment here has Sir. Maron's autograph on it.": "Thấy chứ? Mọi trang bị ở đây đều có dấu ấn riêng của Ngài Maron.",
    "It's not well-established village here, but we manage to earn some money thanks to the travelers.": "Ngôi làng chưa thật phát triển nhưng chúng tôi vẫn kiếm sống được nhờ khách lữ hành.",
    "Hi I'm Rune. I'm the only one you can buy potions from around here.": "Xin chào, tôi là Rune. Quanh đây chỉ có mình tôi bán bình hồi phục thôi.",
    "It's very dangerous in the ruins. Make sure to take vital potions at all times.": "Khu di tích rất nguy hiểm. Nhớ luôn mang đủ bình sinh lực bên mình nhé.",
    "I've been saving money to establish decent village here in Ruinen.": "Tôi đang tiết kiệm tiền để phát triển Ruinen thành ngôi làng khang trang hơn.",
    "Welcome to Rune's Shop! We deal witha variety of potions and Cores.": "Chào mừng tới tiệm Rune! Chúng tôi bán đủ loại bình hồi phục và Đá Dịch chuyển.",
    "You need a recipe and three types ofrune to make an item.": "Bạn cần có công thức và ba loại Cổ ngữ để chế tạo một trang bị.",
    "Please check on item mixture recipe before you make one as the produced item depends on the rune used to make an...": "Hãy kiểm tra kỹ công thức chế tạo trước khi ghép, vì món đồ tạo thành phụ thuộc vào loại Cổ ngữ...",
    "For future, the force of fire and bravery be with you...": "Nguyện sức mạnh của ngọn lửa và lòng dũng cảm luôn đồng hành cùng bạn...",
    "The Tower of Tribulation, Bellatra is managed by Clan 'XXX'": "Tháp Thử Thách Bellatra hiện do Hội 'XXX' quản lý.",
    "You're late! Bellatra has begun.": "Bạn đến muộn rồi! Bellatra đã bắt đầu.",
    "Which team is going to win?": "Đội nào sẽ giành chiến thắng đây?",
    "You look very strong too.": "Trông bạn cũng rất mạnh đấy.",
    "Sorry, You cannot join in Bellatra right now.": "Xin lỗi, hiện tại bạn chưa thể tham gia Bellatra.",
    "Rewards are handed and the stadium is cleaned and under maintenance at this time of day.": "Khung giờ này đấu trường đang trao thưởng, dọn dẹp và bảo trì.",
    "Please come back later.": "Vui lòng quay lại sau.",
    "We wish the force of water and wisdom and grace to be with you...": "Nguyện sức mạnh của dòng nước, trí tuệ và ân sủng luôn bên bạn...",
    "I pray that Freedom of wind would follow your eyes...": "Ta cầu nguyện sự tự do của làn gió luôn dẫn lối cho đôi mắt bạn...",
    "I wish the Wealth of Ground and lovewill follow your life...": "Ta chúc sự trù phú của đất mẹ và tình yêu thương luôn theo suốt đời bạn...",
    "Hello, How may I help you? My name is Karina. I manage Bellatra!": "Xin chào, tôi giúp gì được cho bạn? Tôi là Karina, người quản lý Bellatra!",
    "Bellatra was incredible last month. Powerful warriors from all over the continent have participated.": "Giải Bellatra tháng trước thật ngoạn mục với sự góp mặt của các cao thủ khắp lục địa.",
    "Bellatra's committee will be set by the senate after the decision.": "Hội đồng Bellatra sẽ được Thượng viện chỉ định sau khi có quyết định.",
    "Only the clan chief managing Bellatra can receive income.": "Chỉ Hội trưởng của Hội đang nắm giữ Bellatra mới được nhận nguồn thu.",
    "I need a strong clan to me manage the Belletra rooms!": "Tôi cần một Hội đủ mạnh để cùng quản lý các đấu trường Bellatra!",
    "Do not spank me. Cough cough": "Đừng đánh tôi mà. Khụ khụ",
    "SOD starts at every dawn. Arrive on time.": "SOD bắt đầu vào mỗi rạng sáng. Nhớ đến đúng giờ nhé.",
    "You can be rewarded the points for Gold by SOD matches.Try to get points as many as you can.": "Bạn có thể quy đổi điểm SOD thành Vàng. Hãy cố ghi thật nhiều điểm nhé.",
    "There is level-restriction when you enter SOD Amphitheater. After level 10, you can be entering the SOD by BUMA.": "Đấu trường SOD có giới hạn cấp độ. Từ cấp 10 trở lên bạn có thể vào qua Buma.",
    "Thank you for attending SOD.The time is for SOD term.Everyday: 01:00 am ~06:00 am (GMT+09:00). Have a fun!": "Cảm ơn đã tham gia SOD. Giờ mở cửa hằng ngày: 01:00 ~ 06:00 sáng (GMT+09:00). Chúc vui vẻ!",
    "Thank you for attending SOD. The time is for SOD term. Everyday: 01:00 am ~06:00 am (GMT+09:00). Have a fun!": "Cảm ơn đã tham gia SOD. Giờ mở cửa hằng ngày: 01:00 ~ 06:00 sáng (GMT+09:00). Chúc vui vẻ!",
    "Please keep the line.": "Vui lòng xếp hàng ngay ngắn.",
    "Hey there! Don't cut in the line. Please behave yourself.": "Này! Đừng chen hàng chứ. Giữ trật tự nào.",
    "Thank you for attending SOD. The time is for SOD term. Everyday: 01:00 am ~ 06:00 am (GMT+09:00). Have a fun!": "Cảm ơn đã tham gia SOD. Giờ mở cửa hằng ngày: 01:00 ~ 06:00 sáng (GMT+09:00). Chúc vui vẻ!",
    "Ghost Castle turned into 'Crossways Scroll' field.": "Lâu đài Ma đã biến thành khu vực 'Cuộn giấy Giao lộ'.",
    "Please, save priston Continent from evil!": "Xin hãy giải cứu Lục địa Priston khỏi thế lực tà ác!",
    "The first floor of the Temple is nowunsealed. Never go in there. It's very dangerous.": "Tầng một của Ngôi Đền vừa được mở phong ấn. Đừng vào đó, cực kỳ nguy hiểm.",
    "Watch your back! Even more deadly monsters appear on the second floor.": "Cẩn thận sau lưng! Tầng hai còn xuất hiện nhiều quái vật chết chóc hơn nữa.",
    "Only warriors whose level is 70 or higher may enter. That is the law!": "Chỉ chiến binh từ cấp 70 trở lên mới được vào. Đó là luật!",
    "Only level 75 or higher can enter the second floor of the Temple.": "Chỉ cấp 75 trở lên mới được vào tầng hai của Ngôi Đền.",
    "This is the entrance to the MushroomCave leading to the Santuary of Darkness.": "Đây là lối vào Hang Nấm dẫn tới Thánh Địa Bóng Tối.",
    "You can go to the Beehive Cave in the land of Morion, which is also linked to the Santuary of Darkness.": "Bạn cũng có thể qua Hang Ong bên đất Morion để thông tới Thánh Địa Bóng Tối.",
    "Only level 55 or higher level can pass in here.": "Chỉ cấp 55 trở lên mới được phép đi qua đây.",
    "You should concentrate while in the Santuary of Darkness because the evil can absorb your power.": "Hãy giữ tập trung khi ở trong Thánh Địa Bóng Tối vì tà khí nơi đó có thể hút cạn sức mạnh của bạn.",
    "Waiting for your previous opinion.": "Đang chờ ý kiến phản hồi trước đó của bạn.",
    "The message will be sent by the last": "Tin nhắn sẽ được gửi ở lượt cuối.",
    "Do you know Newter in Pillai? I think he took my skill...": "Bạn biết Newter ở Pillai chứ? Tôi nghi ông ta học lỏm kỹ năng của tôi...",
    "Are you really going to Pillai village to experience the teleport?": "Bạn thực sự muốn sang làng Pillai để thử trải nghiệm dịch chuyển à?",
    "Teleport can only move you to four places, but Warpgates can take you much farther!": "Dịch chuyển thường chỉ đưa tới 4 điểm, nhưng Cổng Dịch chuyển có thể đưa bạn đi xa hơn nhiều!",
    "Once technology is improved, variousforce orb alchemy is possible.": "Khi kỹ thuật cải tiến hơn, ta có thể luyện chế nhiều loại Ngọc Lực khác nhau.",
    "The cold weather dose not affect theperformance of Force Orbs.": "Thời tiết giá lạnh không làm giảm uy lực của Ngọc Lực đâu.",
    "Please say hello to Force Master in Ricarten and Pillai?": "Nhớ gửi lời hỏi thăm tới Bậc thầy Lực lượng ở Ricarten và Pillai giúp tôi nhé.",
    "I suggest you use Force Orbs to fight stronger monsters.": "Tôi khuyên bạn nên dùng Ngọc Lực khi đối đầu với quái vật mạnh.",
    "Due to heavy snow, you can not go further. I have orders to restrict entry into the area.": "Do tuyết rơi dày đặc, bạn không thể đi tiếp. Tôi có lệnh hạn chế người vào khu vực này.",
    "You are a great warrior who made this far but due to heavy snow, you cannot go further.": "Bạn thật bản lĩnh khi đi được tới tận đây, nhưng vì bão tuyết bạn không thể tiến xa hơn.",
    "Go back to Eura village, you could be trapped by snow.": "Hãy quay về làng Eura đi, kẻo bị tuyết vùi mất đấy.",
    "They say that the monsters in the ice fields are much stronger than in the iron fields.": "Nghe nói quái vật ở vùng băng giá mạnh hơn nhiều so với vùng đồng sắt.",
    "There is heavy snow in the ice field and it may damage Eura village.": "Bão tuyết ngoài cánh đồng băng đang rất lớn, có thể đe dọa đến làng Eura.",
    "Because of heavy snow, mosters are moving slowly, but Eura village still restricts entry.": "Nhờ tuyết dày mà quái vật di chuyển chậm lại, nhưng làng Eura vẫn phải giới nghiêm lối vào.",
    "You look so strong, I would like to challenge you one day.": "Trông bạn rất mạnh, ước gì một ngày nào đó được giao đấu với bạn.",
    "Priston continent is getting weak, something is gonna happen.": "Lục địa Priston đang suy yếu dần, chắc chắn sắp có biến cố lớn xảy ra.",
    "I have orders to allow entry, only to those who are more than level 85": "Tôi nhận lệnh chỉ cho phép những người từ cấp 85 trở lên đi qua.",
    "Look at your armor that looks great, can i try on?": "Bộ giáp của bạn trông ngầu quá, cho tôi mặc thử chút được không?",
    "There are strong monsters around this area, but many warriors have passed so you will have many company": "Quanh đây có nhiều quái vật mạnh, nhưng rất đông chiến binh đã qua nên bạn sẽ không đơn độc đâu.",
    "Please tell Allya in Ricarten that I miss her so much": "Nếu gặp Allya ở Ricarten, hãy nhắn rằng tôi nhớ cô ấy rất nhiều.",
    "Having enough potions before hunting is standard preparation.": "Chuẩn bị đủ bình hồi phục trước khi đi săn là thói quen cơ bản nhất.",
    "We are a little far from a big town but we have everything you need.": "Nơi đây hơi xa thành phố lớn nhưng chúng tôi có đủ mọi thứ bạn cần.",
    "It's so cold today, you may rest here for a while and before leaving.": "Hôm nay trời lạnh buốt, bạn có thể nghỉ ngơi một lát trước khi lên đường.",
    "Potions can freeze in cold weather, but they're just as effective.": "Thời tiết lạnh có thể làm bình thuốc hơi đông lại, nhưng công hiệu vẫn nguyên vẹn.",
    "I am worried about storing items. They may be frozen by this weather!": "Tôi lo giữ đồ trong kho bị thời tiết giá rét làm đóng băng mất!",
    "Well, here is your stuff.": "Đây, đồ đạc của bạn đây.",
    "You come this far, are you famous warrior in the continent?": "Đi được xa tới tận đây, hẳn bạn là chiến binh lừng danh khắp lục địa rồi?",
    "It's even colder to the north. Are you going there now?": "Phía bắc còn lạnh hơn nữa đấy. Bây giờ bạn định lên đó sao?",
}


SHELTOMS = [
    "Lucidy",
    "Sereneo",
    "Fadeo",
    "Sparky",
    "Raident",
    "Transparo",
    "Murky",
    "Devine",
    "Celesto",
    "Mirage",
    "Inferna",
    "Enigma",
    "Bellum",
    "Ordo",
    "Gemma",
    "Sapphire",
]


EXACT_ITEMS: dict[str, str] = {
    # Unique / Quest / Named weapons
    "Demon Hunter": "Thợ Săn Ác Quỷ",
    "Ancient Revenge": "Báo Thù Cổ Đại",
    "Meteorite": "Thiên Thạch",
    "Ghost": "Hồn Ma Trượng",
    "Devil Scythe": "Lưỡi Hái Ác Quỷ",
    "Mist": "Sương Mù",
    "Platinum Sword": "Kiếm Bạch Kim",
    "Anaconda": "Mãnh Xà Anaconda",
    "Vega": "Giáp Vega",
    "Transcendence": "Giáp Siêu Việt",
    "Defender of Royal": "Khiên Hộ Vệ Hoàng Gia",
    "Ancient Rage": "Cuồng Nộ Cổ Đại",
    "Curio": "Kỳ Bảo Curio",
    "Dragon Bone Hammer": "Búa Xương Rồng",
    "Extreme Talon": "Vuốt Cực Hạn",
    "Gothic Staff": "Trượng Gothic",
    "Hellfire Scythe": "Lưỡi Hái Địa Ngục",
    "Immortal sword": "Kiếm Bất Tử",
    "Injustice": "Bất Công",
    "Minotaur Axe": "Rìu Ngưu Ma Vương",
    "Octopus": "Bạch Tuộc",
    "Revenge Bow": "Cung Báo Thù",
    "Full Plate Armor": "Giáp Toàn Thân",
    "Salamander Javelin": "Lao Hỏa Kỳ Lân",
    "Shark": "Cá Mập",
    "Bone Crasher": "Nghiền Xương",
    "Destroyer": "Kẻ Hủy Diệt",
    "Arch Metal": "Vuốt Siêu Kim",
    "Brutal Hand": "Bàn Tay Tàn Bạo",
    "Rule": "Quyền Trượng Thống Trị",
    "Revenge": "Báo Thù",
    "Justice": "Công Lý",
    "Dion's Bow": "Cung của Dion",
    "Bone Age": "Thời Đại Xương",
    "Astral Sword": "Kiếm Tinh Tú",
    "Majesty": "Uy Nghi",
    "Wind": "Ngọn Gió",
    # BC Bless Castle & Boosters
    "Athanasia": "Bùa Bất Tử Athanasia",
    "Deadly Edge": "Lưỡi Dao Chí Mạng",
    "Avail of Evade": "Bùa Né Tránh",
    "Bolster Recovery": "Ngọc Tăng Hồi Phục",
    "Restoration": "Ngọc Phục Hồi",
    "Defiance Stone": "Đá Kháng Cự",
    "Might Stone": "Đá Sức Mạnh",
    "HP Booster (1h)": "Tăng Sinh Lực (1 giờ)",
    "HP Booster (3h)": "Tăng Sinh Lực (3 giờ)",
    "HP Booster (1d)": "Tăng Sinh Lực (1 ngày)",
    "Mana Booster(1H)": "Tăng Năng Lượng (1 giờ)",
    "MP Booster (3h)": "Tăng Năng Lượng (3 giờ)",
    "MP Booster (1d)": "Tăng Năng Lượng (1 ngày)",
    "Stamina Booster(1H)": "Tăng Thể Lực (1 giờ)",
    "Stamina Booster (3h)": "Tăng Thể Lực (3 giờ)",
    "Stamina Booster (1d)": "Tăng Thể Lực (1 ngày)",
    # BI Consumables & Shop items
    "Blue Stone": "Đá Xanh",
    "Red Stone": "Đá Đỏ",
    "Green Stone": "Đá Lục",
    "Rebirth Scroll": "Cuộn Giấy Tái Sinh",
    "Eternal Life": "Bùa Trường Sinh",
    "Fatal Edge": "Lưỡi Kiếm Tử Thần",
    "Avert Scroll": "Cuộn Giấy Hộ Mệnh",
    "Teleport Core": "Đá Dịch Chuyển",
    "Bighead Potion": "Thuốc Đầu To",
    "Aging Stone": "Đá Cường Hóa",
    "Magic Gold": "Vàng Ma Thuật",
    "Third Eyes (6h)": "Thiên Nhãn (6 giờ)",
    "EXP +30% Potion (6h)": "Thuốc EXP +30% (6 giờ)",
    "Third Eyes (12h)": "Thiên Nhãn (12 giờ)",
    "EXP +30% Potion (12h)": "Thuốc EXP +30% (12 giờ)",
    "Vampiric Cuspid(3H)": "Nanh Hút Máu (3 giờ)",
    "Vampiric Cuspid (6h)": "Nanh Hút Máu (6 giờ)",
    "Mana Recharging Potion(3H)": "Thuốc Hồi Mana (3 giờ)",
    "Mana Recharge Potion (6h)": "Thuốc Hồi Mana (6 giờ)",
    "Firecracker": "Pháo Hoa",
    "EXP +50% Potion (3h)": "Thuốc EXP +50% (3 giờ)",
    "EXP +50% Potion (12h cap)": "Thuốc EXP +50% (tối đa 12 giờ)",
    "Might of Awell (7d, 12h cap)": "Quyền Năng Awell (7 ngày, tối đa 12 giờ)",
    "Might of Awell (30d, 12h cap)": "Quyền Năng Awell (30 ngày, tối đa 12 giờ)",
    "Mana Reduce Potion (6h)": "Thuốc Giảm Tiêu Hao Mana (6 giờ)",
    "Mana Reduce Potion (12h)": "Thuốc Giảm Tiêu Hao Mana (12 giờ)",
    "Might of Awell II (12h cap)": "Quyền Năng Awell II (tối đa 12 giờ)",
    "Phoenix (6h)": "Phượng Hoàng (6 giờ)",
    "Phoenix (12h)": "Phượng Hoàng (12 giờ)",
    "Phoenix(3Hours)": "Phượng Hoàng (3 giờ)",
    "Open Blacksmith Shop": "Mở Tiệm Thợ Rèn",
    "Strength Stone": "Đá Sức Mạnh",
    "Spirit Stone": "Đá Tinh Thần",
    "Talent Stone": "Đá Thiên Phú",
    "Agile Stone": "Đá Nhanh Nhẹn",
    "Health Stone": "Đá Sinh Lực",
    "EXP +100% Potion (12h cap)": "Thuốc EXP +100% (tối đa 12 giờ)",
    "HEAD1": "Kiểu Tóc 1",
    "Gravity Stone": "Đá Trọng Lực",
    "Mixture Reset Stone": "Đá Hủy Pha Trộn",
    "Respec Stone": "Đá Tẩy Điểm",
    "Smile Potion": "Thuốc Nụ Cười",
    "Love Potion": "Thuốc Tình Yêu",
    "Sad Potion": "Thuốc Nỗi Buồn",
    "Cute Potion": "Thuốc Dễ Thương",
    "Moriph Stone (+22)": "Đá Moriph (+22)",
    "Awell's Earring(1Day)": "Khuyên Tai Awell (1 ngày)",
    "G-Zone Ring": "Nhẫn G-Zone",
    # Cores / Chocolate / Candy / Materials / Quests / Wings / Event
    "Dark Chocolate": "Sô-cô-la Đen",
    "Milk Chocolate": "Sô-cô-la Sữa",
    "Heart Candy": "Kẹo Trái Tim",
    "Stick Candy": "Kẹo Que",
    "Ether Core": "Đá Không Gian",
    "Union Core": "Đá Hội Hợp",
    "Atlantis Core": "Đá Atlantis",
    "Stick Core": "Đá Khởi Điểm",
    "Star Gift": "Quà Ngôi Sao",
    "Horn of Babel": "Sừng của Babel",
    "Nine Amulet": "Bùa Số Chín",
    "Tail Amulet": "Bùa Đuôi Hồ Ly",
    "Bottle": "Lọ Thủy Tinh",
    "Honey": "Mật Ong",
    "Mystic Oil": "Dầu Huyền Bí",
    "Mini Life Potion": "Bình Máu Nhỏ",
    "Medium Life Potion": "Bình Máu Vừa",
    "Great Life Potion": "Bình Máu Lớn",
    "Mystic Life Potion": "Bình Máu Thần Bí",
    "Mini Mana Potion": "Bình Mana Nhỏ",
    "Medium Mana Potion": "Bình Mana Vừa",
    "Great Mana Potion": "Bình Mana Lớn",
    "Mystic Mana Potion": "Bình Mana Thần Bí",
    "Mini Stamina Potion": "Bình Thể Lực Nhỏ",
    "Medium Stamina Potion": "Bình Thể Lực Vừa",
    "Great Stamina Potion": "Bình Thể Lực Lớn",
    "Mystic Stamina Potion": "Bình Thể Lực Thần Bí",
    "Small Songpyun": "Bánh Trăng Nhỏ",
    "Medium Songpyun": "Bánh Trăng Vừa",
    "Small Songpyeon": "Bánh Trăng Nhỏ",
    "Medium Songpyeon": "Bánh Trăng Vừa",
    "Large Songpyun": "Bánh Trăng Lớn",
    "Claw": "Móng Vuốt",
    "Tail": "Đuôi Quái",
    "Horn": "Sừng Quái",
    "Royal Jelly": "Sữa Ong Chúa",
    "Hair Oil": "Dầu Dưỡng Tóc",
    "Vamp": "Răng Nanh",
    "Roitra": "Thảo Dược Roitra",
    "Khalia's Tear": "Giọt Nước Mắt Khalia",
    "Golden Vamp": "Răng Nanh Vàng",
    "Silver Vamp": "Răng Nanh Bạc",
    "Bronze Vamp": "Răng Nanh Đồng",
    "Recommendation": "Thư Tiến Cử",
    "Royal Amulet": "Bùa Hoàng Gia",
    "Candy": "Kẹo Ngọt",
    "Cake": "Bánh Kem",
    "Umph's Hammer": "Búa của Umph",
    "Metal Wing": "Cánh Kim Loại",
    "Silver Wing": "Cánh Bạc",
    "Gold Wing": "Cánh Vàng",
    "Diamond Wing": "Cánh Kim Cương",
    "Chaos Wing": "Cánh Hỗn Mang",
    "Extreme Wing": "Cánh Cực Hạn",
    "Death Stone": "Đá Tử Thần",
    "Sun Stone": "Đá Mặt Trời",
    "Divine Candy": "Kẹo Thần Thánh",
    "Quake Seal": "Ấn Địa Chấn",
    "Stun Seal": "Ấn Choáng",
    "Freeze Seal": "Ấn Đóng Băng",
    "Rabie Seal": "Ấn Rabie",
    "Stygian Seal": "Ấn Stygian",
    "Guardian Saint Seal": "Ấn Thánh Hộ Mệnh",
    "+5000 PT UP": "+5000 Điểm",
    "Jera": "Cổ Ngữ Jera",
    "Nied": "Cổ Ngữ Nied",
    "Gyfu": "Cổ Ngữ Gyfu",
    "Teiwaz": "Cổ Ngữ Teiwaz",
    # Specific weapons / armors / shields / misc edge names
    "Holloween Costume": "Trang Phục Halloween",
    "Halloween Costume": "Trang Phục Halloween",
    "Vampire Armor": "Giáp Ma Cà Rồng",
    "Halloween 2H Bow": "Cung Đôi Halloween",
    "Overwhelming Sword": "Kiếm Áp Đảo",
    "Battle Suit": "Chiến Giáp Tân Binh",
    "Leather Armor": "Giáp Da",
    "Brigandine": "Giáp Xích Vảy",
    "Rounded Armor": "Giáp Tròn",
    "Breast Plate": "Giáp Ngực Thép",
    "Ring Armor": "Giáp Vòng",
    "Scale Armor": "Giáp Vảy Rồng",
    "Synthetic Armor": "Giáp Tổng Hợp",
    "Full Metal Armor": "Giáp Kim Loại Toàn Thân",
    "Robe": "Áo Choàng",
    "Enhanced Robe": "Áo Choàng Cường Hóa",
    "Battle Robe": "Chiến Bào",
    "Elven Robe": "Áo Choàng Tiên Tộc",
    "Drayd Robe": "Áo Choàng Dryad",
    "Nymph Robe": "Áo Choàng Nymph",
    "Apprentice Robe": "Áo Choàng Học Đồ",
    "Disciple Robe": "Áo Choàng Môn Đồ",
    "Master Robe": "Áo Choàng Đại Sư",
    "Arch Robe": "Áo Choàng Pháp Sư",
    "Saint Robe": "Thánh Bào",
    "Mystic Robe": "Áo Choàng Huyền Bí",
    "Devine Robe": "Thần Bào",
    "Bishop Robe": "Áo Choàng Giám Mục",
    "Celestial Robe": "Thiên Bào",
    "Salvation Robe": "Áo Choàng Cứu Rỗi",
    "Alchemist Robe": "Áo Choàng Giả Kim",
    "Astral Robe": "Tinh Tú Bào",
    "Archon Robe": "Áo Choàng Chấp Chính",
    "Ruah Robe": "Áo Choàng Ruah",
    "Archangel Robe": "Áo Choàng Tổng Lãnh Thiên Thần",
    "Freyja Robe": "Áo Choàng Freyja",
    "Wood Shield": "Khiên Gỗ",
    "Targe": "Khiên Tròn Nhỏ",
    "Steel Buckler": "Khiên Thép Nhỏ",
    "Kite Shield": "Khiên Diều",
    "Tower Shield": "Khiên Tháp",
    "Scutum": "Khiên La Mã",
    "Aegis Shield": "Khiên Thánh Aegis",
    "Pearl Beads": "Chuỗi Ngọc Trai",
    "Crystal Sphere": "Cầu Pha Lê",
    "Prizm Sphere": "Cầu Lăng Kính",
    "Bone Beads": "Chuỗi Hạt Xương",
    "Skull Beads": "Chuỗi Hạt Đầu Lâu",
    "Orb": "Quả Cầu Ma Pháp",
    "Dark Moon": "Trăng Đen",
    "Ceremonial Sphere": "Quả Cầu Nghi Lễ",
    "Orbital Beads": "Chuỗi Hạt Quỹ Đạo",
    "Harmony Sphere": "Quả Cầu Hài Hòa",
    "Angel": "Thiên Sứ Cầu",
    "Lucifer": "Quỷ Vương Lucifer",
    "Rune Beads": "Chuỗi Cổ Ngữ",
    "Creation Beads": "Chuỗi Sáng Tạo",
    "Orbitron": "Quả Cầu Orbitron",
    "Leather Gloves": "Găng Da",
    "Leather Half Gloves": "Găng Da Hở Ngón",
    "Steel Half Gauntlets": "Găng Thép Hở Ngón",
    "Clamshell Gauntletss": "Găng Vỏ Sò",
    "Finger Gauntlets": "Găng Ngón Sắt",
    "Leather Armlets": "Vòng Tay Da",
    "Long Armlets": "Vòng Tay Dài",
    "Wide Armlets": "Vòng Tay Rộng",
    "Fold Armlets": "Vòng Tay Gấp",
    "Scale Armlets": "Vòng Tay Vảy",
    "Leather Boots": "Giày Da",
    "Long Boots": "Giày Cao Cổ",
    "Club": "Chùy Gỗ",
    "War Mace": "Chùy Chiến",
    "Pole Mace": "Chùy Cán Dài",
    "Gothic Mace": "Chùy Gothic",
    "Star": "Chùy Sao Mai",
    "Maximum": "Chùy Tối Thượng",
    "Meditation": "Chùy Thiền Định",
    "Solar": "Chùy Thái Dương",
    "War Maul": "Búa Chiến Nặng",
    "Titan Maul": "Búa Titan",
    "Wand": "Đũa Phép",
    "Sphere Wand": "Đũa Phép Cầu",
    "Obi Wand": "Đũa Phép Obi",
    "Root Staff": "Trượng Rễ Cây",
    "Poly Staff": "Trượng Đa Năng",
    "Elven Wand": "Đũa Tiên Tộc",
    "Dryad Wand": "Đũa Dryad",
    "Meditation staff": "Trượng Thiền Định",
    "Skull Staff": "Trượng Đầu Lâu",
    "Mage Staff": "Trượng Pháp Sư",
    "Faith Wand": "Đũa Đức Tin",
    "Lofty Staff": "Trượng Cao Quý",
    "Arch Wand": "Đũa Đại Pháp Sư",
    "Rune Wand": "Đũa Cổ Ngữ",
    "Apostle Wand": "Đũa Tông Đồ",
    "Pole": "Trường Thương Gỗ",
    "Spear": "Thương Sắt",
    "Bill": "Đại Đao Cán Dài",
    "Halberd": "Kích Chiến",
    "Horn Scythe": "Liềm Sừng",
    "Trident": "Đinh Ba",
    "Enriched Scythe": "Liềm Cường Hóa",
    "Double Scythe": "Song Liềm",
    "Evil Scythe": "Liềm Tà Ác",
    "Silver Bird": "Thương Ngân Điểu",
    "STYX Scythe": "Liềm Minh Hà STYX",
    "Dragon Wing": "Thương Cánh Rồng",
    "Butterfly": "Liềm Hồ Điệp",
    "Double Sided War Axe": "Rìu Chiến Hai Lưỡi",
    "DoubleSidedWarAxe": "Rìu Chiến Hai Lưỡi",
    "Double Headed Axe": "Rìu Hai Đầu",
    "Double Head Axe": "Rìu Hai Đầu",
    "Cleaver": "Dao Phay Chiến",
    "Tomahawk": "Rìu Chiến Tomahawk",
    "Gigantic Axe": "Rìu Khổng Lồ",
    "Gigantifc Axe": "Rìu Khổng Lồ",
    "Meditaition": "Chùy Thiền Định",
    "SinBaRam Axe": "Rìu SinBaRam",
    "SinBaRam Claw": "Vuốt SinBaRam",
    "SinBaRam Mace": "Chùy SinBaRam",
    "Pharaoh": "Vuốt Pharaoh",
    "Leviathan": "Vuốt Leviathan",
    "Fingered Edge": "Vuốt Lưỡi Dao",
    "Hand Blade": "Lưỡi Đao Cầm Tay",
    "Snake Tooth": "Nanh Rắn",
    "Lightning Arm": "Cánh Tay Sét",
    "Sagittarius": "Cung Nhân Mã",
    "Dagger": "Dao Găm",
    "Celtic Dagger": "Dao Găm Celtic",
    "Sword Breaker": "Kiếm Phá Giáp",
    "Short Sword": "Kiếm Ngắn",
    "Long Sword": "Trường Kiếm",
    "Broad Sword": "Kiếm Bản Rộng",
    "Blade": "Đại Đao",
    "Templar Sword": "Kiếm Hiệp Sĩ Đền Thờ",
    "Shield Sword": "Kiếm Hộ Vệ",
    "Plated Sword": "Kiếm Bọc Thép",
    "Claymore": "Trọng Kiếm Claymore",
    "Slayer": "Kiếm Đồ Long",
    "Gigantic Sword": "Cự Kiếm Khổng Lồ",
    "HighLander": "Kiếm Cao Nguyên",
    "Bastard Sword": "Trường Kiếm Hai Tay",
    "Javelin": "Lao",
    "Throwing Trident": "Đinh Ba Ném",
    "Double CrossBow": "Nỏ Kép",
    "Hand Crossbow": "Nỏ Cầm Tay",
    "Metal Hand CrossBow": "Nỏ Tay Kim Loại",
    "CrossBow": "Nỏ Chiến",
    "Great CrossBow": "Đại Nỏ",
    "Ancient Crossbow": "Nỏ Cổ Đại",
    "Relic Crossbow": "Nỏ Thánh Tích",
    "Arcane Ring": "Nhẫn Pháp Thuật",
    "Focus Ring": "Nhẫn Tập Trung",
    "Synthetic Shield": "Khiên Tổng Hợp",
    "Guardian Saint": "Tinh Thể Thánh Hộ Mệnh",
    "Mercenary": "Tinh Thể Lính Đánh Thuê",
    "Ricarten Guard": "Tinh Thể Lính Gác Ricarten",
    "Imperial Guard": "Tinh Thể Vệ Binh Hoàng Gia",
    "Arch Orb": "Quả Cầu Đại Pháp Sư",
    "Lucifer Ring": "Nhẫn Lucifer",
    "Hyper Scythe": "Liềm Siêu Cấp",
    "Relic Sword": "Kiếm Thánh Tích",
    "Tirbing Sword": "Kiếm Ma Tirbing",
    "Double Javelin": "Lao Kép",
}


ITEM_HEADS: list[tuple[str, str]] = [
    ("Hairtint Potion", "Thuốc Nhuộm Tóc"),
    ("EXP +30% Potion", "Thuốc EXP +30%"),
    ("EXP +50% Potion", "Thuốc EXP +50%"),
    ("EXP +100% Potion", "Thuốc EXP +100%"),
    ("Bronze Package", "Gói Đồng"),
    ("Silver Package", "Gói Bạc"),
    ("Gold Package", "Gói Vàng"),
    ("Superior Package", "Gói Thượng Hạng"),
    ("Aging Master", "Bậc Thầy Cường Hóa"),
    ("Skill Master", "Bậc Thầy Kỹ Năng"),
    ("Christmas Costume", "Trang Phục Giáng Sinh"),
    ("Athlete Costume", "Trang Phục Thể Thao"),
    ("Wedding Costume", "Trang Phục Cưới"),
    ("Student Costume", "Đồng Phục Học Sinh"),
    ("Beach Costume", "Trang Phục Đi Biển"),
    ("Hopy Costume", "Trang Phục Hopy"),
    ("Kimono Costume", "Trang Phục Kimono"),
    ("Gothic Costume", "Trang Phục Gothic"),
    ("Vampire Costume", "Trang Phục Ma Cà Rồng"),
    ("Dracula Costume", "Trang Phục Dracula"),
    ("Military Costume", "Quân Phục"),
    ("Navy Costume", "Trang Phục Hải Quân"),
    ("Terry", "Tinh Linh Terry"),
    ("Nepsys", "Tinh Linh Nepsys"),
    ("Io", "Tinh Linh Io"),
    ("Mute", "Tinh Linh Mute"),
    ("Archer Puzzle", "Mảnh Ghép Cung Thủ"),
    ("King Hopy Puzzle", "Mảnh Ghép Vua Hopy"),
    ("Recipe of", "Công Thức"),
]


EQUIP_TYPES: list[tuple[str, str]] = [
    ("Armor", "Giáp"),
    ("Robe", "Áo Choàng"),
    ("Boots", "Giày"),
    ("Gauntlets", "Găng Tay"),
    ("Shield", "Khiên"),
    ("Armlets", "Vòng Tay"),
    ("Armlet", "Vòng Tay"),
    ("Bracelets", "Vòng Tay"),
    ("Orb", "Quả Cầu"),
    ("Amulet", "Dây Chuyền"),
    ("Ring", "Nhẫn"),
    ("Axe", "Rìu"),
    ("Claw", "Vuốt"),
    ("Talon", "Móng Vuốt"),
    ("Hammer", "Búa"),
    ("Mace", "Chùy"),
    ("Staff", "Trượng"),
    ("Wand", "Đũa Phép"),
    ("Scythe", "Liềm"),
    ("Spear", "Thương"),
    ("Bow", "Cung"),
    ("Sword", "Kiếm"),
    ("Javelin", "Lao"),
    ("Crystal", "Tinh Thể"),
    ("Ore", "Quặng"),
    ("Rune(A)", "Cổ Ngữ (A)"),
    ("Rune (A)", "Cổ Ngữ (A)"),
    ("Rune(B)", "Cổ Ngữ (B)"),
    ("Rune", "Cổ Ngữ"),
    ("Weapon", "Vũ Khí"),
]


MODIFIERS: dict[str, str] = {
    "Stone": "Đá",
    "Steel": "Thép",
    "Battle": "Chiến",
    "War": "Chiến Tranh",
    "Bat": "Dơi",
    "Mechanic": "Cơ Khí",
    "Great": "Đại",
    "Diamond": "Kim Cương",
    "Jagged": "Răng Cưa",
    "Chaos": "Hỗn Mang",
    "Ancient": "Cổ Đại",
    "Extreme": "Cực Hạn",
    "Fury": "Cuồng Nộ",
    "Wyvern": "Phi Long",
    "Inferno": "Địa Ngục",
    "Infernal": "Địa Ngục",
    "Zecram": "Zecram",
    "Blazing": "Rực Cháy",
    "Demolition": "Hủy Diệt",
    "Dragon": "Rồng",
    "Gladiator": "Đấu Sĩ",
    "Cronus": "Cronus",
    "Legend": "Huyền Thoại",
    "Mythology": "Thần Thoại",
    "Deadly": "Tử Thần",
    "Titan": "Titan",
    "Eagle": "Đại Bàng",
    "Tiger": "Mãnh Hổ",
    "Griffin": "Bằng Mã Griffin",
    "Brutal": "Tàn Bạo",
    "Hydra": "Thủy Quái Hydra",
    "Wing": "Đôi Cánh",
    "Doom": "Diệt Vong",
    "Salamander": "Kỳ Lân Lửa",
    "Phoenix": "Phượng Hoàng",
    "Chimera": "Quái Thú Chimera",
    "Viper": "Lục Xà",
    "Justice": "Công Lý",
    "Imperial": "Hoàng Gia",
    "Furious": "Cuồng Nộ",
    "Heretic": "Dị Giáo",
    "Avenger": "Báo Thù",
    "Diabolic": "Ác Quỷ",
    "Metal": "Kim Loại",
    "Cross": "Thập Tự",
    "Holy": "Thánh",
    "Ghost": "Bóng Ma",
    "Archon": "Chấp Chính",
    "Guardian": "Hộ Vệ",
    "Bane": "Tai Ương",
    "Destructive": "Hủy Diệt",
    "Molten": "Nóng Chảy",
    "Ruby": "Hồng Ngọc",
    "Faith": "Đức Tin",
    "Apostle": "Tông Đồ",
    "Oracle": "Tiên Tri",
    "Blessed": "Phù Hộ",
    "Celestial": "Thiên Giới",
    "Mystic": "Huyền Bí",
    "Astral": "Tinh Tú",
    "Crystal": "Pha Lê",
    "Freyja": "Freyja",
    "Immortal": "Bất Tử",
    "Dreadnaught": "Thiết Giáp",
    "Death": "Tử Thần",
    "Corvus": "Quạ Đen",
    "Twin": "Song Sinh",
    "Double-Edged": "Hai Lưỡi",
    "Short": "Ngắn",
    "Horned": "Sừng",
    "Bone": "Xương",
    "Swift": "Thần Tốc",
    "Thunder": "Sấm Sét",
    "Wave": "Sóng Thần",
    "Grand": "Hùng Vĩ",
    "Mirage": "Ảo Ảnh",
    "Enigma": "Bí Ẩn",
    "Supreme": "Tối Cao",
    "Rogue": "Lãng Khách",
    "Fatal": "Chí Mạng",
    "Sinister": "Tà Ác",
    "Highlander": "Cao Nguyên",
    "Minotaur": "Ngưu Ma Vương",
    "Phantom": "Bóng Đêm",
    "Frenzy": "Cuồng Loạn",
    "Hades": "Diêm Vương",
    "Mythril": "Bạch Kim Mythril",
    "Stygian": "Minh Giới",
    "Royal": "Hoàng Gia",
    "Elven": "Tiên Tộc",
    "Chain": "Xích Sắt",
    "Plated": "Bọc Thép",
    "Brass": "Đồng Thau",
    "Spike": "Đinh Nhọn",
    "Spiked": "Gai Nhọn",
    "Saint": "Thánh Nhân",
    "Enchanted": "Phù Phép",
    "Draxos": "Draxos",
    "Golden": "Hoàng Kim",
    "Eragon": "Eragon",
    "Dryad": "Tinh Linh Rừng",
    "Eternal": "Vĩnh Cửu",
    "Hell": "Địa Ngục",
    "Gothic": "Gothic",
    "Giant": "Khổng Lồ",
    "Ivory": "Ngà Voi",
    "Blaze": "Rực Lửa",
    "Vampire": "Ma Cà Rồng",
    "Runic": "Cổ Ngữ",
    "Torment": "Thống Khổ",
    "Angel": "Thiên Sứ",
    "Greedy": "Tham Lam",
    "Winged": "Có Cánh",
    "Twisted": "Xoắn Ốc",
    "Link": "Liên Kết",
    "Flame": "Ngọn Lửa",
    "Chaotic": "Hỗn Loạn",
    "Edged": "Sắc Bén",
    "Cobra": "Hổ Mang",
    "Claw": "Móng Vuốt",
    "Mundane": "Trần Thế",
    "Cosmos": "Vũ Trụ",
    "Clairvoyant": "Thấu Thị",
    "Black": "Hắc Ám",
    "Kelvezu": "Kelvezu",
    "Arvenus": "Arvenus",
    "Dynasty": "Triều Đại",
    "Rosary": "Chuỗi Mân Côi",
    "Aeon": "Vĩnh Hằng",
    "Miranda": "Miranda",
    "Round": "Tròn",
    "Gem": "Ngọc",
    "Magic": "Ma Thuật",
    "Rune": "Cổ Ngữ",
    "Sealed": "Phong Ấn",
    "Valento": "Valento",
    "Tulla": "Tulla",
    "Throne": "Ngai Vàng",
    "Ravenous": "Tham Tàn",
    "Magical": "Ma Pháp",
    "Solid": "Kiên Cố",
    "Scale": "Vảy",
    "Violet": "Tím",
    "Silver": "Bạc",
    "Gold": "Vàng",
    "Light-Blue": "Xanh Lam Nhạt",
    "Deep-Blue": "Xanh Lam Đậm",
    "Orange": "Cam",
    "Red": "Đỏ",
    "Green": "Lục",
    "Hopy": "Hopy",
    "Hobgoblin": "Hobgoblin",
    "Decoy": "Hình Nhân",
    "Bargon": "Bargon",
    "Head Cutter": "Đồ Tể Chặt Đầu",
    "Figon": "Figon",
    "King Hopy": "Vua Hopy",
    "Hulk": "Người Khổng Lồ Hulk",
    "Web": "Nhện Tơ",
    "Dark": "Bóng Tối",
    "Iron": "Sắt",
    "Skeleton": "Bộ Xương",
    "Mercenary": "Lính Đánh Thuê",
    "Ricarten Guard": "Lính Gác Ricarten",
    "Imperial Guard": "Vệ Binh Hoàng Gia",
    "Emperor": "Hoàng Đế",
}


DURATION_MAP: dict[str, str] = {
    "3H": "3 giờ",
    "1H": "1 giờ",
    "1h": "1 giờ",
    "3h": "3 giờ",
    "1d": "1 ngày",
    "1Day": "1 ngày",
    "7Days": "7 ngày",
    "30Days": "30 ngày",
    "30d": "30 ngày",
    "30Day": "30 ngày",
    "1st": "Bậc 1",
    "2nd": "Bậc 2",
    "3rd": "Bậc 3",
    "Special": "Đặc Biệt",
    "M": "Nam",
    "F": "Nữ",
}


def translate_item_name(name: str) -> str:
    if name in EXACT_ITEMS:
        return EXACT_ITEMS[name]

    # Sheltoms & Force orbs: Lucidy, Magic Lucidy, Lucidy Force, Magic Fadeo FOrce
    m_sh = re.fullmatch(r"(Magic\s+)?(" + "|".join(SHELTOMS) + r")(?:\s+(F[Oo]rce))?", name)
    if m_sh:
        magic, shel, force = m_sh.groups()
        if force:
            return f"Lực {'Ma Thuật ' if magic else ''}{shel}"
        return f"Ngọc {'Ma Thuật ' if magic else ''}{shel}"

    # "Recipe of <Equip>"
    if name.startswith("Recipe of "):
        sub = name[len("Recipe of "):]
        return f"Công Thức {translate_item_name(sub)}"

    # Duration/variant suffix in parens e.g. Bronze Package(3H), Hairtint Potion (N), Archer Puzzle 1
    m_paren = re.match(r"^(.*?)\s*\(([^)]+)\)$", name)
    if m_paren:
        base, inner = m_paren.groups()
        for prefix, vi_pref in ITEM_HEADS:
            if base == prefix:
                vi_inner = DURATION_MAP.get(inner, inner)
                return f"{vi_pref} ({vi_inner})"

    m_num = re.match(r"^(Archer Puzzle|King Hopy Puzzle)\s+(\d+)$", name)
    if m_num:
        head, num = m_num.groups()
        vi_head = dict(ITEM_HEADS)[head]
        return f"{vi_head} {num}"

    # +1/+2/+3 jewelry suffix
    m_plus = re.match(r"^(.*?)(\s+\+\d+)$", name)
    if m_plus:
        base, plus = m_plus.groups()
        return f"{translate_item_name(base)}{plus}"

    # Generic Modifier + Equip Type composition (longest match first)
    for eq_en, eq_vi in EQUIP_TYPES:
        m_eq = re.match(rf"^(.*?)\s+{re.escape(eq_en)}$", name, re.I)
        if m_eq:
            mod = m_eq.group(1).strip()
            if mod in MODIFIERS:
                return f"{eq_vi} {MODIFIERS[mod]}"
            # Try title-cased modifier lookup
            mod_tc = " ".join(w[:1].upper() + w[1:] for w in mod.split())
            if mod_tc in MODIFIERS:
                return f"{eq_vi} {MODIFIERS[mod_tc]}"

    raise KeyError(f"Untranslated OpenItem name: {name!r}")


def translate_monster_name(name: str) -> str:
    if name in MONSTER_BASE:
        return MONSTER_BASE[name]
    if name.startswith("SOD_"):
        sub = name[4:]
        if sub in MONSTER_BASE:
            return f"SOD_{MONSTER_BASE[sub]}"
    raise KeyError(f"Untranslated Monster name: {name!r}")


def collect_zhoon_names(sub: str) -> set[str]:
    names: set[str] = set()
    for f in sorted((SERVER_ROOT / sub).glob("*.zhoon")):
        txt = f.read_bytes().decode("utf-8", errors="replace")
        for m in PAT_JNAME.finditer(txt):
            names.add(m.group(1).strip())
    return names


def main() -> int:
    normal_cps = load_font_codepoints(STAGE_VI / "game" / "Font" / "normal.fnt")
    bold_cps = load_font_codepoints(STAGE_VI / "game" / "Font" / "bold.fnt")
    common_cps = normal_cps & bold_cps

    def check_glyphs(label: str, text: str) -> None:
        text = unicodedata.normalize("NFC", text)
        for ch in text:
            if ch in ("\r", "\n", "\t"):
                continue
            if ord(ch) not in common_cps:
                raise ValueError(f"Missing Tahoma glyph U+{ord(ch):04X} ({ch!r}) in {label}: {text!r}")

    code5_to_hex, code5_to_client = parse_sin_codes()

    # 1. items.tsv
    open_dir = SERVER_ROOT / "OpenItem"
    z_dir = open_dir / "name"
    zhoon_en_to_code5s: dict[str, list[str]] = {}
    all_open_names: set[str] = set()
    hex_counts: dict[str, set[str]] = {}
    rows_temp: list[tuple[str, str, str]] = []

    for z in sorted(z_dir.glob("*.zhoon")):
        z_txt = z.read_bytes().decode("utf-8", errors="replace")
        m = PAT_JNAME.search(z_txt)
        if not m:
            continue
        en_name = m.group(1).strip()
        all_open_names.add(en_name)
        c5 = None
        txt_file = open_dir / (z.stem + ".txt")
        if txt_file.exists():
            mc = PAT_CODE_BYTES.search(txt_file.read_bytes())
            if mc:
                c5 = mc.group(1).decode("latin1").strip().upper()
        if not c5:
            m_ref = re.search(r"//([A-Z0-9_]+)\.txt", z_txt, re.I)
            c5 = m_ref.group(1).upper() if m_ref else z.stem.split("_")[-1].upper()

        vi_name = translate_item_name(en_name)
        check_glyphs(f"item:{z.name}", vi_name)

        hx = code5_to_hex.get(c5, 0)
        hx_str = f"0x{hx:08X}" if hx else "0x00000000"
        is_variant = z.stem.startswith(("2_", "_U"))
        if hx and not is_variant:
            hex_counts.setdefault(hx_str, set()).add(en_name)
        rows_temp.append((hx_str if (hx and not is_variant) else "0x00000000", en_name, vi_name))
        zhoon_en_to_code5s.setdefault(en_name, []).append(c5)

    # Also map any differing Shared/items.h client spellings to the same VI item name
    extra_client_rows: list[tuple[str, str, str]] = []
    seen_en = {en for _, en, _ in rows_temp}
    for c5, (hx_str, cname) in sorted(code5_to_client.items()):
        if not cname or cname in seen_en:
            continue
        # Only translate Shared/items.h fallback names that we know or match canonically
        vi_name = None
        if cname in EXACT_ITEMS:
            vi_name = EXACT_ITEMS[cname]
        else:
            try:
                vi_name = translate_item_name(cname)
            except KeyError:
                vi_name = None
        if vi_name:
            check_glyphs(f"client_item:{c5}", vi_name)
            extra_client_rows.append((hx_str if c5 not in ("OR112",) else "0x00000000", cname, vi_name))
            seen_en.add(cname)

    # Deduplicate rows cleanly (if multiple files map the same EN name & hex, keep one;
    # blank out hex if multiple distinct base items share the exact same hex code)
    dedup_items: dict[tuple[str, str], str] = {}
    for hx_str, en_name, vi_name in rows_temp + extra_client_rows:
        if hx_str != "0x00000000" and len(hex_counts.get(hx_str, set())) > 1:
            hx_str = "0x00000000"
        dedup_items[(hx_str, en_name)] = vi_name

    items_lines = ["# HEX_CODE\tEN_NAME\tVI_NAME"]
    for (hx_str, en_name), vi_name in sorted(dedup_items.items(), key=lambda kv: (kv[0][1].lower(), kv[0][0])):
        items_lines.append(f"{hx_str}\t{escape_tsv(en_name)}\t{escape_tsv(vi_name)}")
    (STAGE_VI / "items.tsv").write_bytes(("\r\n".join(items_lines) + "\r\n").encode("utf-8"))

    # 2. names.tsv (NPCs + Monsters)
    npc_names = collect_zhoon_names("NPC/name")
    monster_names = collect_zhoon_names("Monster/name")
    names_map: dict[str, str] = {}
    for n in sorted(npc_names):
        if n not in NPC_NAMES:
            raise KeyError(f"Untranslated NPC name: {n!r}")
        vi = NPC_NAMES[n]
        check_glyphs(f"npc:{n}", vi)
        names_map[n] = vi
    for mname in sorted(monster_names):
        vi = translate_monster_name(mname)
        check_glyphs(f"monster:{mname}", vi)
        names_map.setdefault(mname, vi)

    names_lines = ["# EN_NAME\tVI_NAME"]
    for en, vi in sorted(names_map.items(), key=lambda kv: kv[0].lower()):
        names_lines.append(f"{escape_tsv(en)}\t{escape_tsv(vi)}")
    (STAGE_VI / "names.tsv").write_bytes(("\r\n".join(names_lines) + "\r\n").encode("utf-8"))

    # 3. npc_chats.tsv
    chats: set[str] = set()
    for f in sorted((SERVER_ROOT / "NPC" / "name").glob("*.zhoon")):
        txt = f.read_bytes().decode("utf-8", errors="replace")
        for m in PAT_JCHAT.finditer(txt):
            chats.add(m.group(1).strip())

    chat_lines = ["# EN_CHAT\tVI_CHAT"]
    for c in sorted(chats):
        if c not in NPC_CHATS:
            raise KeyError(f"Untranslated NPC chat: {c!r}")
        vi = NPC_CHATS[c]
        check_glyphs("npc_chat", vi)
        chat_lines.append(f"{escape_tsv(c)}\t{escape_tsv(vi)}")
    (STAGE_VI / "npc_chats.tsv").write_bytes(("\r\n".join(chat_lines) + "\r\n").encode("utf-8"))

    print(
        f"Staged server display maps: items={len(items_lines)-1} "
        f"(openitem_zhoon={len(all_open_names)}/{len(all_open_names)}), "
        f"names={len(names_lines)-1} (npc={len(npc_names)}, monster={len(monster_names)}), "
        f"npc_chats={len(chat_lines)-1}/{len(chats)}, missing_glyphs=0"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
