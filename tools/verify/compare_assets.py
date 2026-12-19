"""Compare file path literals in source code against actual files in client/ and server/.

Usage: python -I tools/verify/compare_assets.py <project_root> <out_json>
"""
import json
import os
import re
import sys
from collections import defaultdict

ROOT = sys.argv[1]
OUT = sys.argv[2]

DATA_EXT = {
    'ase', 'smd', 'smb', 'inx', 'ini', 'bmp', 'tga', 'jpg', 'png', 'dds', 'wav', 'ogg', 'mp3',
    'txt', 'dat', 'spr', 'zhoon', 'rml', 'rcss', 'ttf', 'lua', 'xml', 'csv', 'eff', 'pat', 'mat',
    'bin', 'wtf', 'fx', 'sha', 'ani', 'sav', 'cfg', 'mus', 'mid', 'avi', 'ico', 'bat', 'exe', 'dll',
}
# Runtime-generated files (logs, character data, etc.) do not need to exist upfront.
RUNTIME_EXT = {'log', 'xog', 'rep', 'itm', 'war', 'bur', 'fev', 'chr', 'bak', 'tmp'}
RUNTIME_DIRS = ('dataserver', 'logfile', 'logitemdata', 'logadmin', 'capture', 'savedata',
                'postbox', 'pk_log', 'blackuser', 'logs', 'screenshot')

LIT = re.compile(r'"((?:[^"\\\n]|\\.)*)"')
# Runtime load fallbacks: PT loads .smd/.smb for .ase, .inx for .ini, etc.
ALT_EXT = {
    'ase': ['smd', 'smb'], 'smd': ['ase'], 'ini': ['inx'], 'inx': ['ini'],
    'bmp': ['tga', 'dds', 'png', 'jpg'], 'tga': ['bmp', 'dds', 'png'], 'jpg': ['bmp', 'png'],
    'wav': ['ogg', 'mp3'],
}


def list_files(base):
    files, dirs = set(), set()
    for dp, dn, fn in os.walk(base):
        rel = os.path.relpath(dp, base).replace('\\', '/').lower()
        rel = '' if rel == '.' else rel
        if rel:
            dirs.add(rel)
        for f in fn:
            files.add((rel + '/' + f.lower()) if rel else f.lower())
    return files, dirs


def literals(src_dir):
    """Return {literal: [locations]} for path-like string literals in .cpp/.h files."""
    found = defaultdict(list)
    for dp, dn, fn in os.walk(src_dir):
        dn[:] = [d for d in dn if d.lower() not in ('.vs', 'debug', 'release', 'library')]
        # Only active language folder (language.h: _LANGUAGE_BRAZIL)
        if os.path.basename(dp).lower() == 'language':
            dn[:] = [d for d in dn if d.lower() == 'brazil']
        for f in fn:
            if not f.lower().endswith(('.cpp', '.h', '.c', '.hpp')):
                continue
            p = os.path.join(dp, f)
            with open(p, 'r', encoding='latin-1') as fh:
                for i, line in enumerate(fh, 1):
                    s = line.lstrip()
                    if s.startswith('//'):
                        continue
                    for m in LIT.finditer(line):
                        raw = m.group(1)
                        # Unescape C backslashes and skip prose containing \r \n \t \"
                        if re.search(r'(?<!\\)\\[rnt"\']', raw.replace('\\\\', '')):
                            continue
                        val = raw.replace('\\\\', '\\')
                        if not re.fullmatch(r'[\w\-. \\/%()@*#&+\[\]~]+', val, re.ASCII):
                            continue
                        if re.search(r'%\d*d:|: ', val):
                            continue
                        last = re.split(r'[\\/]', val)[-1]
                        ext = last.rsplit('.', 1)[1].lower() if '.' in last else ''
                        if ext and ext not in DATA_EXT and ext not in RUNTIME_EXT and ext != '*':
                            continue
                        if not ext and not re.search(r'[\\/]', val):
                            continue
                        if not ext and '/' in val and '\\' not in val:
                            continue  # e.g. "%d/%d": not a path
                        if '\\' not in val and '/' not in val:
                            # Bare filename with known data extension
                            if not re.fullmatch(r'[\w\- ().%]+\.(\w{2,5})', val):
                                continue
                            if val.rsplit('.', 1)[1].lower() not in DATA_EXT:
                                continue
                        if val.startswith(('http', '\\\\', '//')) or '://' in val:
                            continue
                        if re.search(r'[A-Za-z]:\\', val):
                            continue
                        if len(val) > 160 or '\n' in val or ' %' in val[:3]:
                            continue
                        rel = os.path.relpath(p, ROOT).replace('\\', '/')
                        found[val].append(f'{rel}:{i}')
    return found


def to_regex(val):
    v = val.replace('/', '\\').strip('\\').lower()
    out = []
    i = 0
    while i < len(v):
        c = v[i]
        if c == '%':
            m = re.match(r'%[-+ 0#]*\d*(?:\.\d+)?(l|h|ll)?([sdicuxX%])', v[i:])
            if m:
                t = m.group(2)
                out.append({'s': r'[^\\]*', 'd': r'\d+', 'i': r'\d+', 'u': r'\d+', 'c': r'.',
                            'x': r'[0-9a-f]+', 'X': r'[0-9a-f]+', '%': '%'}[t])
                i += len(m.group(0))
                continue
        if c == '*':
            out.append(r'[^\\]*')
        elif c == '\\':
            out.append(r'/')
        else:
            out.append(re.escape(c))
        i += 1
    return ''.join(out)


def check(val, files, dirs):
    v = val.replace('/', '\\')
    is_dir = v.endswith('\\') or not re.search(r'\.[\w*%]{1,5}$', v)
    leading_var = v.startswith('%s')
    rx_body = to_regex(v)
    if leading_var:
        rx_body = rx_body.split('/', 1)[1] if '/' in rx_body else rx_body
    # Many paths are prefixed with a base directory at runtime (e.g. "field\\" + name), so match suffix.
    prefix = r'(?:.*/)?'
    pool = dirs if is_dir else files
    rx = re.compile(prefix + rx_body + r'$')
    if any(rx.match(x) for x in pool):
        return 'present', None
    if not is_dir:
        m = re.search(r'\.(\w+)$', v)
        if m and m.group(1).lower() in ALT_EXT:
            base = rx_body[: -len(re.escape(m.group(1).lower()))]
            for alt in ALT_EXT[m.group(1).lower()]:
                rx2 = re.compile(prefix + base + re.escape(alt) + r'$')
                hit = next((x for x in pool if rx2.match(x)), None)
                if hit:
                    return 'present-alt-ext', hit
    return 'missing', None


def category(val):
    v = val.lower().replace('/', '\\')
    ext = v.rsplit('.', 1)[-1] if '.' in v.rsplit('\\', 1)[-1] else ''
    if ext in RUNTIME_EXT:
        return 'runtime-output'
    parts = [p for p in v.split('\\') if p and '%' not in p]
    if parts and parts[0] in RUNTIME_DIRS:
        return 'runtime-output'
    if not parts:
        return 'ambiguous'
    return 'asset'


def run(src_rel, data_rel, other_rel):
    files, dirs = list_files(os.path.join(ROOT, data_rel))
    ofiles, odirs = list_files(os.path.join(ROOT, other_rel))
    lits = literals(os.path.join(ROOT, src_rel))
    res = []
    for val, locs in sorted(lits.items()):
        st, hit = check(val, files, dirs)
        item = {'literal': val, 'status': st, 'category': category(val), 'locations': locs[:3],
                'count': len(locs)}
        if hit:
            item['found'] = hit
        if st == 'missing':
            st2, _ = check(val, ofiles, odirs)
            item['present_on_other_side'] = st2 != 'missing'
        res.append(item)
    return {'data_file_count': len(files), 'results': res}


report = {
    'client': run('source/SrcGame', 'client', 'server'),
    'server': run('source/SrcServer', 'server', 'client'),
}
with open(OUT, 'w', encoding='utf-8') as fh:
    json.dump(report, fh, ensure_ascii=False, indent=1)

for side, r in report.items():
    cnt = defaultdict(int)
    for it in r['results']:
        cnt[(it['category'], it['status'])] += 1
    print(side, r['data_file_count'], 'data files;', dict(sorted(cnt.items())))
