"""Static loader-compatibility checks for model and texture assets (no game executable is run).

Mirrors the ZeroPT client loaders in source/SrcGame/src:
  * .inx  -> smModelDecode (fileread.cpp:1004): file size must equal sizeof(smMODELINFO) = 95268
             (smType.h:511, MOTION_TOOL_MAX 104), then ModelKeyWordDecode / MotionKeyWordDecode must
             accept GetSpeedSum(<path as the game passes it>) (character.cpp:368, fileread.cpp:5595).
             A 67084-byte .inx is the legacy MOTION_TOOL_MAX 52 layout and is rejected (falls back to .ini).
             smFindFile (smRead3d.cpp:1824) also rejects an .inx that is OLDER than its .inf/.ini sibling,
             so deploys must preserve modification times (shutil.copy2).
  * .smd/.smb -> smPAT3D::LoadFile header "SMD Model data Ver 0.62" (smObj3d.cpp:2703),
             stages "SMD Stage data Ver 0.72" (smStage3d.cpp:2194).
  * .bmp  -> LoadDib accepts "BM", "A8" (header-scrambled) or "C8" (smTexture.cpp:1798).
  * .tga  -> plain or "G8" header-scrambled (smTexture.cpp:1902, K031).
  * .wav  -> CreateBufferFromWaveFile reads fixed header offsets (Sound/Dxwav.cpp:315); "JODO" and
             "RIFF" both ship in the working ZeroPT client; streamed BGM goes through mmioOpen
             (Sound/Wave.cpp:31) and needs "RIFF".

CLI:
    python -I tools/asset-survey/check_models.py <project_root> <tree> <path-regex> [--deps]
      tree: pt2026 | bearpt | client
      path-regex: regex on the lowercase relative path, e.g. '^char/tmabcd/(e|f|me)\\d{3}\\.inx$'
      --deps: also resolve the .smd/.smb/.inx files each .inx references and the textures each .smd names
Writes build/survey/assets/models-<tree>-<sha1(regex)[:8]>.tsv and prints a summary.
"""
import hashlib
import os
import re
import struct
import sys

TREE_ROOTS = {'pt2026': 'refBinaries/Priston_Tale', 'bearpt': 'refBinaries/BearPT', 'client': 'client'}

SIZEOF_MOTIONINFO = 172
MOTION_INFO_MAX = 512
SIZEOF_MODELINFO = 95268
OFF_MOTIONINFO = 64 * 3 + 68 * 3                       # 396
OFF_MOTIONCOUNT = OFF_MOTIONINFO + SIZEOF_MOTIONINFO * MOTION_INFO_MAX   # 88460
OFF_FILETYPEKW = OFF_MOTIONCOUNT + 4
OFF_LINKKW = OFF_FILETYPEKW + 4
OFF_LINKFILE = OFF_LINKKW + 4                          # 88472
OFF_TALKLINK = OFF_LINKFILE + 64
OFF_TALKMOTION = OFF_TALKLINK + 64
CHRMOTION_EXT = 10
TEX_RE = re.compile(rb'[A-Za-z0-9_\\/ .\-()]{3,64}\.(?:bmp|tga|BMP|TGA|Bmp|Tga)')


def speed_sum(name):
    """GetSpeedSum (character.cpp:368): letters folded to upper case."""
    sum2 = 0
    dsum = 0
    cnt = 0
    for ch in name.encode('latin-1'):
        if 0x61 <= ch <= 0x7a:
            ch -= 0x20
        sum2 = (sum2 + ch * (cnt + 1)) & 0xFFFFFFFF
        dsum = (dsum + ch * (cnt * cnt)) & 0xFFFFFFFF
        cnt += 1
    return ((dsum << 24) | (cnt << 16) | sum2) & 0xFFFFFFFF


def cstr(buf, off, n=64):
    return buf[off:off + n].split(b'\0', 1)[0].decode('latin-1')


def change_ext(path, ext):
    return path.rsplit('.', 1)[0] + '.' + ext if '.' in path.rsplit('\\', 1)[-1] else path + '.' + ext


def model_keyword_ok(buf, file_code):
    ftk, lfk = struct.unpack_from('<II', buf, OFF_FILETYPEKW)
    link = cstr(buf, OFF_LINKFILE)
    if link:
        link_code = speed_sum(change_ext(link, 'inx'))
        c = (lfk & 0xff000000) | ((ftk & 0xff000000) >> 8) | (lfk & 0x0000ff00) | ((ftk & 0x0000ff00) >> 8)
        if c != file_code:
            return False
        c = ((ftk & 0xff) << 24) | ((lfk & 0xff) << 16) | ((lfk & 0x00ff0000) >> 8) | ((ftk & 0x00ff0000) >> 16)
        return c == link_code
    c = ((ftk & 0xff000000) >> 16) | ((ftk & 0x00ff0000) << 8) | ((ftk & 0x0000ff00) >> 8) | ((ftk & 0xff) << 16)
    return c == file_code


def motion_keyword_ok(buf, code):
    count = struct.unpack_from('<I', buf, OFF_MOTIONCOUNT)[0]
    if count <= CHRMOTION_EXT:
        return True
    for i in range(CHRMOTION_EXT, min(count, MOTION_INFO_MAX)):
        o = OFF_MOTIONINFO + i * SIZEOF_MOTIONINFO
        _state, kw1, st, kw2, en = struct.unpack_from('<IIIII', buf, o)
        if kw1 or st:
            k = (kw1 & 0xff000000) | ((kw1 & 0x0000ff00) << 8) | (st & 0x0000ff00) | ((st & 0xff000000) >> 24)
            if k != code:
                return False
        if kw2 or en:
            k = ((en & 0x0000ff00) << 16) | ((en & 0xff000000) >> 8) | (kw2 & 0x0000ff00) | ((kw2 & 0xff000000) >> 24)
            if k != code:
                return False
    return True


def index_tree(base):
    files = {}
    for dp, _dn, fn in os.walk(base):
        rel_dir = os.path.relpath(dp, base).replace('\\', '/')
        rel_dir = '' if rel_dir == '.' else rel_dir
        for f in fn:
            rel = f'{rel_dir}/{f}' if rel_dir else f
            files[rel.lower()] = rel
    return files


def smd_textures(path):
    with open(path, 'rb') as fh:
        data = fh.read()
    return sorted({m.group(0).decode('latin-1').strip() for m in TEX_RE.finditer(data)})


def resolve(files, ref_dir, name):
    """Resolve a referenced name as the loaders do: relative to the client root, else beside the
    referencing file. .ase names load as .smd (model) or .smb (motion) (fileread.cpp:941)."""
    cand = name.replace('\\', '/').lower().lstrip('./')
    cands = [cand[:-4] + '.smd', cand[:-4] + '.smb'] if cand.endswith('.ase') else [cand]
    for c in cands:
        if c in files:
            return files[c]
        base = c.rsplit('/', 1)[-1]
        alt = (ref_dir.lower() + '/' + base) if ref_dir else base
        if alt in files:
            return files[alt]
    return ''


def check_inx(base, files, rel, want_deps=True):
    """Return dict(status, model, motion, link, motion_count, found[], missing[])."""
    with open(os.path.join(base, rel), 'rb') as fh:
        buf = fh.read()
    res = {'rel': rel, 'status': '', 'model': '', 'motion': '', 'link': '', 'motion_count': 0,
           'found': [], 'missing': []}
    if len(buf) != SIZEOF_MODELINFO:
        res['status'] = f'BAD-SIZE {len(buf)}'
        return res
    code = speed_sum(rel.replace('/', '\\'))
    ok_model = model_keyword_ok(buf, code)
    ok_motion = motion_keyword_ok(buf, code) if ok_model else False
    # Talk/facial .inx files load through szTalkLinkFile (i == 2) where MotionKeyWordDecode is not run,
    # so a motion-key mismatch is only a warning.
    res['status'] = 'OK' if (ok_model and ok_motion) else ('BAD-MODEL-KEY' if not ok_model else 'WARN-MOTION-KEY')
    res['model'] = cstr(buf, 0)
    res['motion'] = cstr(buf, 64)
    res['link'] = cstr(buf, OFF_LINKFILE)
    res['motion_count'] = struct.unpack_from('<I', buf, OFF_MOTIONCOUNT)[0]
    if want_deps:
        ref_dir = rel.rsplit('/', 1)[0] if '/' in rel else ''
        found, missing = [], []
        for d in (res['model'], res['motion'], change_ext(res['link'], 'inx') if res['link'] else ''):
            if not d:
                continue
            r = resolve(files, ref_dir, d)
            (found if r else missing).append(r or d)
            if r and r.lower().endswith('.smd'):
                for t in smd_textures(os.path.join(base, r)):
                    tr = resolve(files, r.rsplit('/', 1)[0], t)
                    (found if tr else missing).append(tr or t)
        res['found'] = sorted(set(found))
        res['missing'] = sorted(set(missing))
    return res


def smd_header_ok(path):
    with open(path, 'rb') as fh:
        head = fh.read(24)
    return head.startswith(b'SMD Model data Ver 0.62') or head.startswith(b'SMD Stage data Ver 0.72'), head


def main(argv):
    root = os.path.abspath(argv[1])
    tree = argv[2]
    pattern = re.compile(argv[3])
    want_deps = '--deps' in argv
    base = os.path.join(root, TREE_ROOTS[tree])
    out_dir = os.path.join(root, 'build', 'survey', 'assets')
    files = index_tree(base)
    rows = []
    stats = {}
    deps_missing = set()
    for key, rel in sorted(files.items()):
        if not pattern.search(key):
            continue
        ext = key.rsplit('.', 1)[-1]
        if ext == 'inx':
            r = check_inx(base, files, rel, want_deps)
            bucket = 'inx_' + r['status'].split(' ')[0].lower()
            stats[bucket] = stats.get(bucket, 0) + 1
            deps_missing.update(r['missing'])
            rows.append([rel, 'inx', r['status'], r['model'], r['motion'], r['link'], str(r['motion_count']),
                         ';'.join(r['found']), ';'.join(r['missing'])])
        elif ext in ('smd', 'smb'):
            ok, head = smd_header_ok(os.path.join(base, rel))
            bucket = 'smd_ok' if ok else 'smd_bad'
            stats[bucket] = stats.get(bucket, 0) + 1
            rows.append([rel, ext, 'OK' if ok else 'BAD-HEADER ' + head[:8].hex(), '', '', '', '', '', ''])
    tag = hashlib.sha1(argv[3].encode()).hexdigest()[:8]
    out = os.path.join(out_dir, f'models-{tree}-{tag}.tsv')
    with open(out, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(f'# pattern: {argv[3]}\n')
        fh.write('relpath\ttype\tstatus\tmodel_file\tmotion_file\tlink_file\tmotion_count\tdeps_found\tdeps_missing\n')
        for r in rows:
            fh.write('\t'.join(r) + '\n')
    print(f'{tree} {argv[3]}: ' + ', '.join(f'{k}={v}' for k, v in sorted(stats.items())) + f' -> {out}')
    if want_deps:
        print(f'unresolved dependency names: {len(deps_missing)}')
        for d in sorted(deps_missing)[:40]:
            print('  ', d)


if __name__ == '__main__':
    main(sys.argv)
