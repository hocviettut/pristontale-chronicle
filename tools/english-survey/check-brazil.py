"""Verify English display slots against ZeroPT consumers and paired tables."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
GAME = ROOT / "source/SrcGame/src"
SERVER = ROOT / "source/SrcServer/src"


def table(source, name):
    match = re.search(r"\b" + name + r"\s*\[[^]]*\]\s*=\s*\{(.*?)\};", source, re.S)
    assert match, name
    return re.findall(r'"([^"]*)"', match[1])


def read(root, name):
    return (root / "Language/Brazil" / name).read_bytes().decode("latin1")


def main():
    client, world = (read(root, "b_sinMsg.h") for root in (GAME, SERVER))
    for name in ("TownName", "WingItemName", "WarpGateName", "Quest3ItemName",
                 "SodMessage_Etc", "SiegeMessage_Taxrates", "CastlItemInfo",
                 "ha100LVQuestItemName", "BoosterItemInfo", "BoosterItemInfo2"):
        assert table(client, name) == table(world, name), name
    for root, text in ((GAME, client), (SERVER, world)):
        assert all(x.isascii() for x in re.findall(r'"([^"\n]*)"', text))
        warp = (root / "sinbaram/sinWarpGate.cpp").read_bytes()
        limit = max(map(int, re.findall(rb"sSinWarpGate\.GateUseIndex\s*=\s*(\d+)", warp)))
        gates = table(text, "WarpGateName")
        wings = table(text, "WingItemName")
        assert len(gates) == limit + 1 and gates[9] == "Lost Island"
        assert len(wings) == 6 and wings[5] == "Extreme Wing"
        assert all(len(x) < 32 for x in gates + wings + table(text, "ha100LVQuestItemName"))
        jobs = re.findall(r'\{\s*"([^"]+)"\s*,\s*"([^"]+)"', read(root, "b_JobCode.h"))
        assert len(jobs) == 32
        assert all(key == label.replace(" ", "") or key == label for key, label in jobs)
        assert all(len(label) < 32 for _, label in jobs)
        assert text.count("%s bought %d x %s for %d gold.") == 2
    names = table(client, "UpKeepItemName")
    docs = table(client, "UpKeepItemDoc")
    assert names[11:14] == ["Vampiric Cuspid EX", "Stamina Reduction Potion", "Big Head Potion"]
    premium = (GAME / "sinbaram/HaPremiumItem.cpp").read_bytes()
    for match in re.finditer(rb"wsprintf\(strBuff,\s*UpKeepItemDoc\[(\d+)\]([^;]+);", premium):
        index = int(match[1])
        assert re.findall(r"%[ds]", docs[index]) == ["%d", "%s"][:match[2].count(b",")], index
    assert docs[6] == "Carrying capacity +%d"
    assert "UpKeepItemDoc[6], UpKeepItem[i].Per" in premium.decode("latin1")
    for name in ("b_JobCode.h", "b_clanText.h", "b_VolText.h", "b_TalkText.h"):
        assert read(GAME, name) == read(SERVER, name), name
    print("Checked 9 destinations, 6 wings, 32 job labels, paired text and premium formats.")


if __name__ == "__main__":
    main()
