"""Compare the 012-09 source edits with their parent, preserving legacy bytes."""
from pathlib import Path
import re
import subprocess

BASE = "3066856190c4080c46daaf2410b56113925563c3"
ROOT = Path(__file__).resolve().parents[2]
LITERAL = re.compile(rb'"((?:\\.|[^"\\])*)"')
TOKEN = re.compile(rb'%[-+0-9.]*[disufxX]|\\.|[-+]?\d+(?:\.\d+)?|[%+]')
COMMON = ("character.cpp", "Server/Svr_Damge.cpp", "sinbaram/sinInvenTory.cpp",
          "sinbaram/sinQuest.cpp", "sinbaram/sinSkill.cpp")
GAME = ("netplay.cpp", "playmain.cpp", "PvP/Score.cpp", "sinbaram/HaPremiumItem.cpp",
        "sinbaram/sinHelp.cpp", "sinbaram/sinInvenTory.h")


def compare(path):
    original = subprocess.check_output(["git", "show", f"{BASE}:{path}"], cwd=ROOT)
    current = (ROOT / path).read_bytes()
    count = 0
    for i, (a, b) in enumerate(zip(original.splitlines(), current.splitlines(), strict=True), 1):
        if a == b:
            continue
        where = f"{path} line {i}"
        assert LITERAL.sub(b'""', a) == LITERAL.sub(b'""', b), where
        for old, new in zip(LITERAL.findall(a), LITERAL.findall(b), strict=True):
            if old == new:
                continue
            assert new and new.isascii() and TOKEN.findall(old) == TOKEN.findall(new), where
            if b"ShowMessage" in b:
                assert len(new) < 64, where
            if b"sprintf_s(Classe," in b:
                assert len(new) < 32, where
            count += 1
    return count


if __name__ == "__main__":
    paths = ["source/Shared/b_sinCraftItem.h"]
    for target, extra in [("Game", GAME), ("Server", ("Server/OnSever.cpp",))]:
        paths.extend(f"source/Src{target}/src/{name}" for name in COMMON + extra)
    counts = [compare(path) for path in paths]
    assert all(counts) and counts[0] == 36 and sum(counts) == 200, counts
    print(f"Verified {sum(counts)} literal changes across {len(paths)} files.")
