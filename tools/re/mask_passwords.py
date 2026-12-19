"""Mask default passwords from original Database.dll / Clan.dll in IDA dumps (re/dump) before committing.

Usage:
    python -I -X utf8 tools/re/mask_passwords.py <dump_dir> [...]

- Secret values are read from original DLL copies in re/work/ (scan_passwords.load_secrets),
  kept in memory only, never printed.
- Replaces raw strings with MAT-KHAU-MAC-DINH and IDA labels ('a' + alphanumeric, case-insensitive)
  with aMATKHAU. Keep these two sentinel strings unchanged so regenerated dumps stay bit-identical
  to the cleaned git history (2026-12-11).
- ida_dump.py calls mask() automatically after dumping. Run manually if dumped another way.
- Prints: number of files modified and replacements applied. Exits 0.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

MASK_RAW = b'MAT-KHAU-MAC-DINH'
MASK_LABEL = b'aMATKHAU'


def mask(directory, secrets=None):
    if secrets is None:
        from scan_passwords import load_secrets
        secrets = load_secrets()
    label_re = [re.compile(b'(?i)a' + re.escape(re.sub(rb'[^0-9a-z]', b'', s.lower()))) for s in secrets]
    n_files = n_hits = 0
    for root, dirs, files in os.walk(directory):
        for name in files:
            p = os.path.join(root, name)
            data = open(p, 'rb').read()
            updated = data
            k = 0
            for s in secrets:
                k += updated.count(s)
                updated = updated.replace(s, MASK_RAW)
            for rx in label_re:
                updated, c = rx.subn(MASK_LABEL, updated)
                k += c
            if k:
                open(p, 'wb').write(updated)
                n_files += 1
                n_hits += k
    return n_files, n_hits


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    for d in argv:
        n_files, n_hits = mask(d)
        print('%s: masked %d occurrence(s) in %d file(s)' % (d, n_hits, n_files))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
