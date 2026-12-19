"""Compare the ZeroPT level EXP table with the BearPT one (read-only).

`source/Shared/LevelTable.h` lists cumulative EXP per level as hex literals; BearPT
`server-dotnet/level_table.txt` lists the values "before EXP_TABLE_DIVISOR" in decimal.
Prints the per-level ratio ZeroPT / BearPT at selected levels so monster EXP ratios
(`build/parity/021-022/monsters.tsv`) can be read against the level curve.

Usage:
    python -I tools/parity/021-022/compare-level-table.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def main() -> int:
    zero_text = (ROOT / "source" / "Shared" / "LevelTable.h").read_text("latin1")
    zero = [int(x, 16) for x in re.findall(r"0x[0-9A-Fa-f]+", zero_text)]
    bear = [int(x) for x in (ROOT / "refBinaries" / "BearPT" / "server-dotnet" / "level_table.txt").read_text("latin1").split()
            if x.isdigit()]
    print(f"zero levels={len(zero)} bear levels={len(bear)}")
    for lv in (2, 10, 30, 50, 70, 80, 90, 100, 105, 110, 115, 120, 125, 130):
        if lv < len(zero) and lv < len(bear) and bear[lv]:
            print(f"L{lv:3d} zero={zero[lv]:>16,} bear={bear[lv]:>16,} ratio={zero[lv] / bear[lv]:.3f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
