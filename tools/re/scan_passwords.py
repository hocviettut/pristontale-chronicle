"""Scan source files or binaries for legacy default passwords from Database.dll / Clan.dll (007-01, D014).

Usage:
    python -I -X utf8 tools/re/scan_passwords.py <file_or_dir> [...]

- Reads original .data password defaults from re/work/ DLLs (VAs per DatabaseDll.h / ClanDll.h),
  keeping them in memory only.
- Searches raw bytes and UTF-16LE encodings in all specified files/directories.
- NEVER prints secret values, lengths, or hashes. Prints count loaded and match locations only.
- Also flags standalone "sa" values (\\0sa\\0 in binaries, "sa" in source) and legacy registry keys.
  Exits 1 if anything matches.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, HERE)
from check_strings import pe_cstr_reader  # noqa: E402

# Original password variable VAs (DatabaseDll.h / ClanDll.h).
PWD_VA = {
    'Database': [0x1005E760, 0x1005E8E0, 0x1005EA60, 0x1005EBE0, 0x1005ED60, 0x1005EEE0,
                 0x1005F060, 0x1005F5E8, 0x1005F7E8, 0x1005F9E8],
    'Clan': [0x10016760],
}
REG_KEY = b'PristonTale\\GameServer'
TEXT_EXT = ('.c', '.cpp', '.h', '.hpp', '.py', '.sh', '.md', '.txt', '.sql', '.example', '.conf',
            '.vcxproj', '.json', '.bat', '.ps1', '.ini')


def load_secrets():
    vals = []
    for name, vas in PWD_VA.items():
        read = pe_cstr_reader(os.path.join(ROOT, 're', 'work', name, name + '.dll'))
        for va in vas:
            b = read(va)
            if not b:
                raise SystemExit('Failed to read variable at %08X in %s.dll' % (va, name))
            if b not in vals:
                vals.append(b)
    return vals


def iter_files(paths):
    for p in paths:
        if os.path.isdir(p):
            for root, dirs, files in os.walk(p):
                dirs[:] = [d for d in dirs if d not in ('.git', '.vs')]
                for name in files:
                    yield os.path.join(root, name)
        elif os.path.isfile(p):
            yield p


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    secrets = load_secrets()
    needles = []
    for k, s in enumerate(secrets, 1):
        needles.append(('#%d' % k, s))
        needles.append(('#%d (UTF-16)' % k, s.decode('latin-1').encode('utf-16-le')))
    print('Loaded %d distinct default password value(s) (hidden).' % len(secrets))
    n_hit = n_files = 0
    for path in iter_files(argv):
        n_files += 1
        data = open(path, 'rb').read()
        is_text = path.lower().endswith(TEXT_EXT)
        hits = []
        for tag, nd in needles:
            pos = data.find(nd)
            while pos >= 0:
                where = ('line %d' % (data.count(b'\n', 0, pos) + 1)) if is_text else ('byte 0x%X' % pos)
                hits.append('password %s at %s' % (tag, where))
                pos = data.find(nd, pos + 1)
        if is_text:
            for m in re.finditer(rb'"sa"', data):
                hits.append('"sa" at line %d' % (data.count(b'\n', 0, m.start()) + 1))
        else:
            for m in re.finditer(rb'\x00sa\x00', data):
                hits.append('\\0sa\\0 at byte 0x%X' % m.start())
        for key in (REG_KEY, REG_KEY.replace(b'\\', b'\\\\')):   # raw and C-escaped forms
            pos = data.find(key)
            while pos >= 0:
                hits.append('legacy registry key at %s' % (('line %d' % (data.count(b'\n', 0, pos) + 1)) if is_text else 'byte 0x%X' % pos))
                pos = data.find(key, pos + 1)
        for h in hits:
            print('FOUND  %s: %s' % (os.path.relpath(path, ROOT), h))
        n_hit += len(hits)
    print('Scanned %d file(s). Match(es): %d.' % (n_files, n_hit))
    return 1 if n_hit else 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main(sys.argv[1:]))
