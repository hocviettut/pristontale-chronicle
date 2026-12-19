"""Check the active ZeroPT notification contracts without running World.exe."""

from pathlib import Path
import re
import sys

SOURCE = Path(__file__).resolve().parents[2] / "source"
FORMATS = {
    "s": """srMsg_002 srMsg_003 srMsg_004 srMsg_005 srMsg_007 srMsg_008 srMsg_009
            srMsg_0111 srMsg_017 srMsg_021 srMsg_023 srMsg_024 srMsg_026 srMsg_StartUser_PresentItem
            srPartyMsg1 srPartyMsg3 srPartyMsg5 mgRequestTrade mgRequestTrade2 mgContinueChat
            mgRecvItem mgItemTimeOut g_lpBellatraResult_Text1""",
    "ss": "srMsg_001 srMsg_010 srMsg_011 srMsg_0112 srMsg_018 srMsg_037 g_lpBellatraResult_Text2",
    "d": """srMsg_012 srMsg_013 srMsg_020 srMsg_103 srMsg_104 srMsg_105 srMsg_400 srMsg_401
            srMsg_Bl_01 srMsg_BI_04 mgSOD_Clear""",
    "dd": "srMsg_014 srMsg_032 srMsg_033 srMsg_110 szSeverDownCountMsg",
    "ddd": "srMsg_BI_03",
    "sssd": "srMsg_027 srMsg_029",
    "ssdd": "srMsg_031",
    "sd": "srMsg_038 srMsg_111",
    "sddddds": "srMsg_Bl_100 srMsg_Bl_1001",
    "sdds": "srMsg_Bl_101",
    "sds": "srMsg_Bl_102",
}
SIGNATURE = {key: sig for sig, fields in FORMATS.items() for key in fields.split()}
SERVER_ONLY = {"srMsg_0111", "srMsg_0112"}


def check(condition, detail):
    if not condition:
        raise SystemExit(detail)


def read(side):
    root = SOURCE / side / "src/Language/Brazil"
    messages = {}
    for family in ("ServerMsg", "PartyMsg", "TextMessage"):
        data = (root / f"b_{family}.h").read_bytes()
        for key, value in re.findall(rb'(?m)^char\s*\*\s*(\w+)\s*=\s*"([^"]*)"', data):
            key = key.decode("ascii")
            if not key.startswith(("srMsg_", "srPartyMsg", "srBlessCastle_", "mg",
                                   "szNotLinkCore", "g_lpBellatraResult_",
                                   "szMonsterFlagMsg", "szSeverDownCountMsg")):
                continue
            check(key not in messages, f"{side} duplicate {key}")
            messages[key] = value
        for key, count in (("g_lpBellatraTeamNameText", 6), ("szServerDownMsg", 5)):
            array = re.search(key.encode() + rb"\[[^]]*\]\s*=\s*\{([^}]*)\}", data)
            if array:
                items = re.findall(rb'"([^"]*)"', array[1])
                check(len(items) == count, f"{side} invalid {key} size")
                for index, value in enumerate(items):
                    messages[f"{key}[{index}]"] = value

    check(messages.pop("mgYahoo", None) == b"Sim!", f"{side} changed chat trigger")
    required = SIGNATURE.keys() - (SERVER_ONLY if side == "SrcGame" else set())
    check(required <= messages.keys(), f"{side} missing {required - messages.keys()}")
    for key, value in messages.items():
        check(value and value.isascii(), f"{side} invalid text in {key}")
        signature = "".join(re.findall(r"%([sd])", value.decode("ascii")))
        check(signature == SIGNATURE.get(key, "") and len(signature) == value.count(b"%"),
              f"{side} unexpected format for {key}")
    return messages


def sample_outputs(table):
    # Use the same synthetic arguments on every platform. On Windows also
    # exercise the narrow Win32 formatter used by both game projects.
    if sys.platform == "win32":
        import ctypes
        format_message = ctypes.cdll.user32.wsprintfA
        buffer = ctypes.create_string_buffer(1024)
    for key, value in table.items():
        args = tuple(f"Example{i}".encode() if kind == "s" else 17 * (i + 1)
                     for i, kind in enumerate(SIGNATURE.get(key, "")))
        expected = value % args
        check(len(expected) < 256, f"Long sample message for {key}")
        if sys.platform == "win32":
            size = format_message(buffer, value, *args)
            check(size == len(expected) and buffer.value == expected, f"Win32 output differs for {key}")


def main():
    game, server = read("SrcGame"), read("SrcServer")
    check(server.keys() - game.keys() == SERVER_ONLY and game.keys() <= server.keys(),
          "Client/server notification identifiers differ")
    check(len(game) == 114, "Review changes to the notification inventory")
    for key in game:
        # Chat delimiters and the shutdown announcement sequence vary by target.
        if key != "srMsg_011" and not key.startswith("szServerDownMsg["):
            check(game[key] == server[key], f"Client/server mismatch for {key}")

    calls = (SOURCE / "SrcServer/src/Server/OnSever.cpp").read_bytes()
    for key, args in {
        "srMsg_017": "lpPlayInfo2->smCharInfo.szName",
        "srMsg_111": "lpChar->smCharInfo.szName, Score",
        "srMsg_110": "rnk, money",
        "szSeverDownCountMsg": "Min, Sec",
    }.items():
        check(f", {key}, {args});".encode() in calls, f"Review argument order for {key}")

    for table in (game, server):
        sample_outputs(table)
        for key, args, expected in (
            ("srMsg_111", (b"Hopy", 123), b"You defeated Hopy and earned 123 points."),
            ("srMsg_017", (b"Player",), b"Kicked Player."),
            ("srMsg_Bl_1001", (b"", 8, 0, 12, 13, 2026, b""), b"Play until 8:00 GMT on 12/13/2026."),
            ("szSeverDownCountMsg", (3, 25), b"Server shutdown in 3 min 25 sec."),
        ):
            check(table[key] % args == expected, f"Unexpected output for {key}")
        check(len(table["srMsg_110"] % (4, 2147483647)) < 64, "Reward exceeds dialog capacity")
    print(f"Checked {len(game)} client and {len(server)} server entries.")


if __name__ == "__main__":
    main()
