"""Stage all loose English client text files into build/phase012/client-text-en/."""
import csv
import hashlib
from pathlib import Path
import re
import shutil
import textwrap

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CLIENT = ROOT / "client"
BACKUP_CLIENT = ROOT / "build/phase012/backup/client"
BEAR = ROOT / "refBinaries/BearPT"
QUEST_PREVIEW = ROOT / "build/phase012/quest-preview/client"
OUT = ROOT / "build/phase012/client-text-en"

BATTLE_POINTS_EXP_EN = """Hello Warrior, I am a Battle Points collector!

     I am a battle enthusiast, so I collect BPs.
Shall we make a deal? You bring me Battle Points and
I will give you an EXP percentage, seems like a fair
trade, right? ^.^'

                        BP Conversion

                         120 - 130 = 2%


          Do you want to exchange 50 Battle Points for 2%?

       [ -- Click here to exchange BP for EXP -- ]
"""

LAB_TELEPORT_EN = """I am the Guardian of the Secret Laboratory.

Midranda's slaves have invaded the Laboratory.
This Secret Laboratory is a very important place
where the secrets of ancient weapons are hidden.
I will allow you to enter the Laboratory
during the event period. Help us, brave warrior!

However, you will have a hard time
fighting the strongest and most feared monsters.

I wish you good luck and be careful!

------------------ Teleport -------------------

- Enter the Secret Laboratory.
"""


def build_case_map(root):
    mapping = {}
    for p in root.rglob("*"):
        if p.is_file():
            rel = p.relative_to(root).as_posix()
            mapping[rel.lower()] = rel
    return mapping


def normalize_cp949_symbols(raw: bytes) -> str:
    # Replace known CP949 punctuation/arrows/emoticons used in BearPT English text files.
    replacements = [
        (b"\xa1\xaf", b"'"),
        (b"\xa1\xae", b"'"),
        (b"\xa1\xa6", b"..."),
        (b"\xa4\xd0_\xa4\xd0", b"T_T"),
        (b"\xa4\xcc.\xa4\xcc", b"T.T"),
        (b"\xa1\xb0", b'"'),
        (b"\xa1\xb1", b'"'),
        (b"\xa2\xc2", b"-"),
        (b"\xa1\xe6", b"Right"),
        (b"\xa1\xe7", b"Left"),
        (b"\xa1\xe8", b"Up"),
        (b"\xa1\xe9", b"Down"),
        (b"\xa1\xd8", b"*"),
    ]
    for src, dst in replacements:
        raw = raw.replace(src, dst)
    text = raw.decode("cp1252")
    return text


def wrap_journal_lines(text: str, width: int = 29) -> str:
    lines = []
    for raw_line in text.splitlines():
        s = raw_line.strip()
        if not s:
            lines.append("")
            continue
        if len(s) <= width:
            lines.append(s)
        else:
            wrapped = textwrap.wrap(s, width=width, break_long_words=False, break_on_hyphens=False)
            assert all(len(w) <= width for w in wrapped), wrapped
            lines.extend(wrapped)
    return "\r\n".join(lines) + "\r\n"


def to_crlf_ascii(text: str) -> bytes:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    out = "\r\n".join(lines)
    if text.endswith("\n") and not out.endswith("\r\n"):
        out += "\r\n"
    data = out.encode("ascii")
    return data


def clean_clantext(raw: bytes) -> str:
    # Preserve structure and keys while cleaning CP949 comments and BearPT typos.
    out_lines = []
    for line_bytes in raw.splitlines():
        stripped = line_bytes.strip()
        if stripped.startswith(b"//") or stripped.startswith(b"(") or stripped.startswith(b"*===="):
            # Replace Korean comments with pure ASCII comment markers.
            ascii_only = "".join(chr(b) if 32 <= b < 127 else "" for b in line_bytes).strip()
            if stripped.startswith(b"//"):
                out_lines.append("// clan message")
            elif stripped.startswith(b"*===="):
                out_lines.append("*=======================================================")
            elif any(b >= 128 for b in line_bytes):
                out_lines.append("// note")
            else:
                out_lines.append(ascii_only)
            continue
        if b"*szInsertClanWonError1" in line_bytes:
            out_lines.append("*szInsertClanWonError1")
            continue
        line = normalize_cp949_symbols(line_bytes)
        line = line.replace("500,000won", "500,000 gold")
        line = line.replace("500,000 won", "500,000 gold")
        line = line.replace(r"edit the \m", r"edit the \n")
        line = line.replace("Up to 40", "Up to 18")
        line = line.replace("15 persons.", "18 players.")
        out_lines.append(line)
    return "\r\n".join(out_lines) + "\r\n"


def build_pet_message(zero_path: Path, bear_path: Path) -> str:
    def parse_sections(path: Path):
        sections = {}
        order = []
        cur = None
        for line in path.read_bytes().splitlines():
            line = normalize_cp949_symbols(line)
            s = line.strip()
            if s.startswith("*"):
                cur = s
                order.append(cur)
                sections[cur] = []
            elif cur is not None:
                if s == "end":
                    cur = None
                elif s:
                    sections[cur].append(line.strip())
        return order, sections

    z_order, z_sec = parse_sections(zero_path)
    _, b_sec = parse_sections(bear_path)
    out = []
    for key in z_order:
        assert key in b_sec, f"Missing PetMessage key in BearPT: {key}"
        z_fmt = re.findall(r"%[sd]", "\n".join(z_sec[key]))
        b_fmt = re.findall(r"%[sd]", "\n".join(b_sec[key]))
        assert z_fmt == b_fmt, (key, z_fmt, b_fmt)
        out.append(key)
        for line in b_sec[key]:
            # Ensure pure ASCII.
            clean = line.encode("ascii").decode("ascii")
            out.append(clean)
        out.append("end")
        out.append("")
    return "\r\n".join(out)


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True, exist_ok=True)

    client_map = build_case_map(CLIENT)
    manifest = []

    def write_staged(rel_lower: str, data: bytes, source_desc: str):
        actual_rel = client_map[rel_lower]
        dest = OUT / actual_rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        # Validate ASCII and CRLF (allowing pure ASCII with CRLF).
        decoded = data.decode("ascii")
        assert "\n" not in decoded.replace("\r\n", ""), f"Bare LF in {actual_rel}"
        dest.write_bytes(data)
        digest = hashlib.sha256(data).hexdigest()
        manifest.append([actual_rel, str(len(data)), source_desc, digest])

    # 1. Copy 74 party_DATA + 175 Quest .sin from quest-preview.
    preview_count = 0
    for p in sorted(QUEST_PREVIEW.rglob("*")):
        if p.is_file():
            rel_lower = p.relative_to(QUEST_PREVIEW).as_posix().lower()
            write_staged(rel_lower, p.read_bytes(), "quest-preview")
            preview_count += 1

    # 2. Remaining 18 party_DATA .msg + 4 ChangeJob*.msg from BearPT.
    extra_quest_count = 0
    for sub in ("image/party/party_DATA", "image/Sinimage/Quest"):
        for p in sorted((CLIENT / sub).rglob("*")):
            if not p.is_file() or p.suffix.lower() != ".msg":
                continue
            rel_lower = p.relative_to(CLIENT).as_posix().lower()
            if (OUT / client_map[rel_lower]).exists():
                continue
            raw = (BEAR / rel_lower).read_bytes()
            text = normalize_cp949_symbols(raw)
            text = text.replace("Rallway of Chaos", "Railway of Chaos")
            text = text.replace("Bouns stat points", "Bonus stat points")
            if sub == "image/party/party_DATA":
                text = wrap_journal_lines(text, 29)
            write_staged(rel_lower, to_crlf_ascii(text), f"bearpt:{rel_lower}")
            extra_quest_count += 1

    # 3. clanImage/Help (34 AutoHelp/*.msg + LevelSubj.ini + ClanText.msg + clanuser_help.msg + Help.msg).
    help_count = 0
    for p in sorted((CLIENT / "image/clanImage/Help").rglob("*")):
        if not p.is_file() or p.name.lower() == "levelup_content.ini":
            continue
        rel_lower = p.relative_to(CLIENT).as_posix().lower()
        raw = (BEAR / rel_lower).read_bytes()
        if p.name.lower() == "clantext.msg":
            text = clean_clantext(raw)
        else:
            text = normalize_cp949_symbols(raw)
        write_staged(rel_lower, to_crlf_ascii(text), f"bearpt:{rel_lower}")
        help_count += 1

    # 4. Non-Quest .sin files (skipping legacy Korean Research*.sin).
    sin_count = 0
    for sub in ("image/Sinimage/help", "image/Sinimage/WarpGateDoc", "image/Sinimage/Event", "image/Sinimage/shopall"):
        for p in sorted((CLIENT / sub).rglob("*.sin")):
            rel_lower = p.relative_to(CLIENT).as_posix().lower()
            if p.name.lower().startswith("research"):
                continue
            if p.name.lower() == "battlepointsexp.sin":
                write_staged(rel_lower, to_crlf_ascii(BATTLE_POINTS_EXP_EN), "local-en")
            elif p.name.lower() == "labteleport.sin":
                write_staged(rel_lower, to_crlf_ascii(LAB_TELEPORT_EN), "local-en")
            else:
                text = normalize_cp949_symbols((BEAR / rel_lower).read_bytes())
                if p.name.lower() == "chaoticpost.sin":
                    text = text.replace("Land of Chaos", "Lost Island")
                elif p.name.lower() == "castleteleport.sin":
                    text = text.replace(
                        "to help warriors who wished to move to the Bless Castle\r\nto get there",
                        "to help warriors who wish to travel to Bless Castle\r\nget there",
                    )
                    text = text.replace(
                        "Battle Field: In front of Bless castle station  %d won",
                        "Battle Field: Bless Castle Entrance  %d gold",
                    )
                    text = text.replace("%d won", "%d gold")
                write_staged(rel_lower, to_crlf_ascii(text), f"bearpt:{rel_lower}")
            sin_count += 1

    # 5. PetMessage.txt (59 ZeroPT tokens preserved).
    pet_rel_lower = "image/sinimage/petdata/petmessage.txt"
    pet_actual = client_map[pet_rel_lower]
    pet_zero = BACKUP_CLIENT / pet_actual if (BACKUP_CLIENT / pet_actual).is_file() else CLIENT / pet_actual
    pet_text = build_pet_message(pet_zero, BEAR / pet_rel_lower)
    write_staged(pet_rel_lower, to_crlf_ascii(pet_text), "bearpt+zeropt-tokens")

    # 6. Settings.ini (clear Portuguese Macro1..10=SUA ID defaults while keeping user settings).
    settings_actual = client_map["settings.ini"]
    settings_src = BACKUP_CLIENT / settings_actual if (BACKUP_CLIENT / settings_actual).is_file() else CLIENT / settings_actual
    settings_text = settings_src.read_bytes().decode("latin1")
    settings_text = re.sub(r"(?im)^(Macro\d+)=SUA ID\s*$", r"\1=", settings_text)
    write_staged("settings.ini", to_crlf_ascii(settings_text), "local-en-settings")

    # Portuguese residual scan across all staged files.
    pt_re = re.compile(
        r"\b(voce|você|nao|não|para|seu|sua|guerreiro|guerreiros|cidade|castelo|trocar|clique|entrar|obrigado|parabens|parabéns|nivel|nível)\b",
        re.I,
    )
    pt_hits = []
    for row in manifest:
        txt = (OUT / row[0]).read_text(encoding="ascii")
        m = pt_re.findall(txt)
        if m:
            pt_hits.append((row[0], m))
    assert not pt_hits, f"Portuguese residual found: {pt_hits}"

    with (OUT / "manifest.tsv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(["path", "bytes", "source", "sha256"])
        writer.writerows(sorted(manifest))

    print(
        f"Staged {len(manifest)} client text files into {OUT} "
        f"(quest-preview={preview_count}, extra-quest={extra_quest_count}, "
        f"clan-help={help_count}, non-quest-sin={sin_count}, pet=1, settings=1)"
    )


if __name__ == "__main__":
    main()
