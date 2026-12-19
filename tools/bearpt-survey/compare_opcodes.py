"""Compare ZeroPT opcode values with BearPT's classic packet codes (Phase 029 survey).

Usage: python -I compare_opcodes.py <smPacket.h> <PacketCodes.cs>
  smPacket.h      ZeroPT source/Shared/smPacket.h (enum OpCode, implicit sequential values)
  PacketCodes.cs  decompiled BearPT Pt.Protocol PacketCodes (build/ only; never committed)
Read-only. Prints counts and a few examples; names are matched after stripping the
OPCODE_ / smTRANSCODE_ prefixes.
"""
import re
import sys


def zeropt_enum(path: str) -> dict:
    text = open(path, encoding="latin-1").read()
    m = re.search(r"enum\s+OpCode\s*\{(.*?)\};", text, re.S)
    body = re.sub(r"//[^\n]*", "", m.group(1))
    values, nxt = {}, 0
    for item in body.split(","):
        item = item.strip()
        if not item:
            continue
        if "=" in item:
            name, val = (s.strip() for s in item.split("=", 1))
            nxt = int(val, 0)
        else:
            name = item
        values[name] = nxt
        nxt += 1
    return values


def bearpt_codes(path: str) -> dict:
    text = open(path, encoding="utf-8").read()
    return {n: int(v) for n, v in re.findall(r"const uint (\w+) = (\d+)u;", text)}


def key(name: str) -> str:
    return re.sub(r"^(OPCODE_|smTRANSCODE_)", "", name).upper()


def main() -> int:
    z = zeropt_enum(sys.argv[1])
    b = bearpt_codes(sys.argv[2])
    zk = {key(n): v for n, v in z.items()}
    bk = {key(n): v for n, v in b.items()}
    common = sorted(set(zk) & set(bk))
    equal = [n for n in common if zk[n] == bk[n]]
    print(f"ZeroPT enum OpCode entries: {len(z)} (min {min(z.values())}, max {max(z.values())})")
    print(f"BearPT PacketCodes entries: {len(b)} (min {min(b.values()):#x}, max {max(b.values()):#x})")
    print(f"names in both: {len(common)}; same value: {len(equal)}")
    print(f"ZeroPT-only names: {len(set(zk) - set(bk))}; BearPT-only names: {len(set(bk) - set(zk))}")
    for n in common[:5]:
        print(f"  {n}: ZeroPT {zk[n]}  BearPT {bk[n]:#x}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
