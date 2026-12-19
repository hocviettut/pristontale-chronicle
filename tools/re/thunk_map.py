"""Build incremental-link thunk table (contiguous E9 rel32 jumps at start of .text) -> target + name.

Usage: python -I tools/re/thunk_map.py <target.dll> <index.json> <names.json|-> <out.md>
names.json: {"0x10006a40": "LogPrintf", ...} assigned names for target functions (or '-' to omit).
"""
import json
import struct
import sys

dll, index_path, names_path, out = sys.argv[1:5]
data = open(dll, 'rb').read()
pe = struct.unpack_from('<I', data, 0x3C)[0]
nsec = struct.unpack_from('<H', data, pe + 6)[0]
optsz = struct.unpack_from('<H', data, pe + 20)[0]
base = struct.unpack_from('<I', data, pe + 24 + 28)[0]
sec = pe + 24 + optsz
text = None
for i in range(nsec):
    s = sec + i * 40
    name = data[s:s + 8].rstrip(b'\0')
    vsize, va, rsize, raw = struct.unpack_from('<IIII', data, s + 8)
    if name == b'.text':
        text = (va, raw, rsize)
va, raw, rsize = text
index = {int(f['addr'], 16): f['name'] for f in json.load(open(index_path, encoding='utf-8'))}
names = json.load(open(names_path, encoding='utf-8')) if names_path != '-' else {}
names = {int(k, 16): v for k, v in names.items()}

rows = []
off = raw
# Thunk table: contiguous E9 instructions (optionally padded with CC) at the start of .text
while off < raw + rsize:
    b = data[off]
    if b == 0xCC:
        off += 1
        continue
    if b != 0xE9:
        break
    rel = struct.unpack_from('<i', data, off + 1)[0]
    src = base + va + (off - raw)
    dst = src + 5 + rel
    rows.append((src, dst))
    off += 5

with open(out, 'w', encoding='utf-8') as fh:
    fh.write('| thunk | target | IDA name | assigned name |\n|---|---|---|---|\n')
    for src, dst in rows:
        fh.write('| sub_%08X | %08X | %s | %s |\n' % (src, dst, index.get(dst, ''), names.get(dst, '')))
print(len(rows), 'thunks ->', out)
