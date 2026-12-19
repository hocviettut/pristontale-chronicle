"""Usage: python -I -X utf8 tools/re/compare_typedefs.py <repo_root>. (008, D015)
Compare LPFN_* typedefs in World.exe (source/Shared/DllAbi.h and source/SrcServer/src/Server/DllServer.cpp)
against DLLEXPORT prototypes in rebuilt Database.dll / Clan.dll headers.
Prints function name, parameter counts, differing normalized types per slot, and whether World.exe calls it.
DLL builds with _USE_32BIT_TIME_T so time_t maps to __time32_t; LOGITEM* aliases LogITEM* (LogItem.h).
Strict signature parity (long/int, calling convention) is enforced at compile time via AbiCheck.cpp."""
import glob
import re
import sys

root = sys.argv[1]
srv = open(root + '/source/SrcServer/src/Server/DllServer.cpp', encoding='latin-1').read()
abi = open(root + '/source/Shared/DllAbi.h', encoding='ascii').read()
srv_all = ''
for p in glob.glob(root + '/source/SrcServer/src/**/*.cpp', recursive=True):
    srv_all += open(p, encoding='latin-1').read()


def split_params(s, dll=False):
    s = s.strip()
    if s in ('', 'void'):
        return []
    out, depth, cur = [], 0, ''
    for ch in s:
        if ch == ',' and depth == 0:
            out.append(cur)
            cur = ''
            continue
        depth += ch in '(<'
        depth -= ch in ')>'
        cur += ch
    out.append(cur)
    return [norm(x, dll) for x in out]


def norm(p, dll=False):
    p = re.sub(r'/\*.*?\*/', '', p)
    p = p.replace('const ', '').replace('struct ', '').strip()
    p = re.sub(r'\s+', ' ', p)
    # Strip parameter name: keep type before trailing identifier, arrays -> pointers
    m = re.match(r'^(.*?)([A-Za-z_]\w*)\s*(\[[^\]]*\])?$', p)
    if m and m.group(1).strip():
        t = m.group(1).strip() + ('*' if m.group(3) else '')
    else:
        t = p
    t = t.replace(' *', '*').replace('* ', '*')
    t = {'long': 'int', 'DWORD': 'unsigned', 'unsigned long': 'unsigned', 'LONG': 'int', 'BOOL': 'int',
         'INT': 'int', 'LPSTR': 'char*', 'LPCSTR': 'char*'}.get(t, t)
    if dll:
        t = {'time_t': '__time32_t', 'LOGITEM*': 'LogITEM*', 'LOGITEM_TRADE*': 'LogITEM_TRADE*',
             'LOGGIFTITEM*': 'LogGiftITEM*'}.get(t, t)
    return t


TD = r'typedef\s+([\w\s\*]+?)\s*\(\s*(?:__cdecl\s*)?\*\s*LPFN_(\w+)\s*\)\s*\(([^;]*)\)\s*;'
ty = {}
for src_name, text in (('DllAbi.h', abi), ('DllServer.cpp', srv)):
    for m in re.finditer(TD, text):
        assert m.group(2) not in ty, 'duplicate typedef: ' + m.group(2)
        ty[m.group(2)] = (norm(m.group(1) + ' x'), split_params(m.group(3)), src_name)

# BILL_SQL struct members "LPFN_<X> <member>;": member name may differ from export name
# (e.g. WithSODRecordRanks loads "WithSOD2RecordRanks", ClanUserTicket loads "ClanUserTicKet").
member = {m.group(1): m.group(2) for m in re.finditer(r'^\s*LPFN_(\w+)\s+(\w+)\s*;', srv, re.M)}

dll = {}
for p in glob.glob(root + '/source/SrcDll/Database/Exports*.h') + glob.glob(root + '/source/SrcDll/Clan/*.h'):
    s = open(p, encoding='utf-8').read()
    for m in re.finditer(r'DLLEXPORT\s+([\w\s\*]+?)\s+(\w+)\s*\(([^;{]*)\)\s*;', s):
        dll[m.group(2)] = (norm(m.group(1) + ' x', True), split_params(m.group(3), True),
                           p.split('/')[-1].split('\\')[-1])

for name in sorted(ty):
    r_ret, r_par, src_name = ty[name]
    called = bool(re.search(r'\.\s*' + member.get(name, name) + r'\s*\(', srv_all))
    if name not in dll:
        print('%-26s server %d params; NOT in rebuilt DLL [%s]%s' % (
            name, len(r_par), src_name, '' if called else ' (unused)'))
        continue
    d_ret, d_par, f = dll[name]
    diffs = []
    if r_ret != d_ret:
        diffs.append('ret %s/%s' % (r_ret, d_ret))
    if len(r_par) != len(d_par):
        diffs.append('argc %d/%d' % (len(r_par), len(d_par)))
    for i, (a, b) in enumerate(zip(r_par, d_par)):
        if a != b:
            diffs.append('#%d %s/%s' % (i + 1, a, b))
    if diffs:
        print('%-26s %s [%s / %s]%s' % (name, '; '.join(diffs), src_name, f, '' if called else ' (server unused)'))
print('typedefs: %d (DllAbi.h %d, DllServer.cpp %d), DLL exports: %d' % (
    len(ty), sum(v[2] == 'DllAbi.h' for v in ty.values()), sum(v[2] == 'DllServer.cpp' for v in ty.values()),
    len(dll)))
print('exports without typedef:', ', '.join(sorted(set(dll) - set(ty))))
