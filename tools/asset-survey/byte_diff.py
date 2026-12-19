"""Count differing bytes between two files and show the first differing ranges (read-only helper).

Usage: python -I tools/asset-survey/byte_diff.py <file_a> <file_b> [max_ranges]
"""
import sys

a = open(sys.argv[1], 'rb').read()
b = open(sys.argv[2], 'rb').read()
limit = int(sys.argv[3]) if len(sys.argv) > 3 else 10
n = min(len(a), len(b))
ranges = []
i = 0
total = 0
while i < n:
    if a[i] != b[i]:
        j = i
        while j < n and a[j] != b[j]:
            j += 1
        ranges.append((i, j))
        total += j - i
        i = j
    else:
        i += 1
print(f'sizes {len(a)} {len(b)}; differing bytes {total}; ranges {len(ranges)}')
for s, e in ranges[:limit]:
    print(f'  0x{s:08x}-0x{e:08x} ({e - s} bytes) a={a[s:min(e, s + 16)].hex()} b={b[s:min(e, s + 16)].hex()}')
