"""IDAPython: export Hex-Rays pseudocode + disassembly + referenced strings per function.

Run headless:
  idat.exe -A -L<log> -S"tools/re/ida_dump.py <out_dir>" <target.dll>
Outputs:
  <out_dir>/index.json                  function list, sizes, exports, strings, callees
  <out_dir>/exports.json                exports: name, ordinal, addr
  <out_dir>/funcs/<name>@<addr>.txt     Hex-Rays pseudocode followed by full disassembly (including
                                        catch blocks omitted by Hex-Rays) with string annotations
Extra sections (005-02) appended to each function file:
  // ===== CATCH =====            from FuncInfo: try blocks, catch types (RTTI or '...'), funclets
  // ===== STRINGS cp932 =====    strings with bytes > 0x7F decoded as Shift-JIS
  // ===== DATA =====             referenced .data variables, first 16 bytes
  index.json adds 'catch', 'strings_cp932', 'data_refs'. 'strings' stays latin-1 (1 byte/char)
  because check_strings.py relies on that encoding.
Skips library functions (FUNC_LIB), thunks, and imports.
"""
import json
import os

import ida_auto
import ida_bytes
import ida_funcs
import ida_hexrays
import ida_lines
import ida_nalt
import ida_name
import ida_pro
import idautils
import idc

ida_auto.auto_wait()
out = idc.ARGV[1] if len(idc.ARGV) > 1 else 'dump'
os.makedirs(os.path.join(out, 'funcs'), exist_ok=True)
hexrays = ida_hexrays.init_hexrays_plugin()

exports = []
export_addrs = {}
for idx, ordinal, ea, name in idautils.Entries():
    if name and ordinal != ea:
        exports.append({'name': name, 'ordinal': ordinal, 'addr': hex(ea)})
        export_addrs[ea] = name
json.dump(exports, open(os.path.join(out, 'exports.json'), 'w'), indent=1)


def str_at(ea):
    t = idc.get_str_type(ea)
    if t is None or t < 0:
        return None
    s = idc.get_strlit_contents(ea, -1, t)
    if s is None:
        return None
    try:
        return s.decode('latin-1')
    except Exception:
        return None


EH_MAGIC = (0x19930520, 0x19930521, 0x19930522)


def is_funcinfo(ea):
    return ea not in (None, idc.BADADDR) and ida_bytes.get_dword(ea) in EH_MAGIC


def funcinfo_from_stub(ea, limit=0x40):
    """Stub __ehhandler$...: mov eax, offset FuncInfo; jmp __CxxFrameHandler*."""
    end = ea + limit
    while ea < end:
        if idc.print_insn_mnem(ea) == 'mov' and idc.print_operand(ea, 0) == 'eax' \
                and idc.get_operand_type(ea, 1) in (idc.o_imm, idc.o_mem):
            v = idc.get_operand_value(ea, 1)
            if is_funcinfo(v):
                return v
        if idc.print_insn_mnem(ea) in ('jmp', 'retn'):
            break
        n = idc.next_head(ea, end)
        if n == idc.BADADDR or n <= ea:
            break
        ea = n
    return None


def find_funcinfos(fea):
    """Collect every FuncInfo referenced via mov eax or pushed stub within function."""
    found = []
    for ea in idautils.FuncItems(fea):
        mn = idc.print_insn_mnem(ea)
        if mn == 'mov' and idc.print_operand(ea, 0) == 'eax' and is_funcinfo(idc.get_operand_value(ea, 1)):
            v = idc.get_operand_value(ea, 1)
        elif mn == 'push' and idc.get_operand_type(ea, 0) == idc.o_imm:
            tgt = idc.get_operand_value(ea, 0)
            v = funcinfo_from_stub(tgt) if idc.get_segm_name(tgt) == '.text' else None
        else:
            continue
        if v and v not in found:
            found.append(v)
    return found


def type_name(ptype):
    """RTTI name in TypeDescriptor (pVFTable, spare, name[])."""
    if ptype == 0:
        return '...'
    s = idc.get_strlit_contents(ptype + 8, -1, idc.STRTYPE_C)
    return s.decode('latin-1') if s else 'TypeDescriptor@%08X' % ptype


def parse_funcinfo(fi):
    """x86 FuncInfo -> try-block table. See ehdata.h (TryBlockMapEntry 20B, HandlerType 16B)."""
    d = ida_bytes.get_dword
    magic, max_state, n_try, p_try = d(fi), d(fi + 4), d(fi + 12), d(fi + 16)
    tries = []
    for i in range(n_try):
        t = p_try + 20 * i
        low, high, catch_high, n_catch, p_hand = d(t), d(t + 4), d(t + 8), d(t + 12), d(t + 16)
        handlers = []
        for j in range(n_catch):
            h = p_hand + 16 * j
            adj, ptype, disp, addr = d(h), d(h + 4), d(h + 8), d(h + 12)
            disp = disp - (1 << 32) if disp & 0x80000000 else disp  # signed offset from ebp
            handlers.append({'adjectives': adj, 'type': type_name(ptype), 'disp_catch_obj': disp,
                             'handler': '%08X' % addr})
        tries.append({'try_low': low, 'try_high': high, 'catch_high': catch_high, 'handlers': handlers})
    return {'funcinfo': '%08X' % fi, 'magic': '%08X' % magic, 'max_state': max_state, 'tries': tries}


def adj_text(adj):
    """HandlerType.adjectives: 1 const, 2 volatile, 4 unaligned, 8 reference."""
    parts = [n for b, n in ((1, 'const'), (2, 'volatile'), (4, 'unaligned'), (8, 'ref')) if adj & b]
    return '+'.join(parts) if parts else 'value'


def cp932_at(ea, limit=1024):
    """NUL-terminated string at ea with bytes > 0x7F decoding cleanly as cp932, else None."""
    raw = ida_bytes.get_bytes(ea, limit) or b''
    raw = raw.split(b'\0', 1)[0]
    if not raw or max(raw) < 0x80:
        return None
    try:
        s = raw.decode('cp932')
    except UnicodeDecodeError:
        return None
    # Accept full-width Japanese text (kana, CJK, fullwidth symbols) + printable ASCII only;
    # reject halfwidth kana, private-use ranges (0xF0..0xF9), and stray bytes (often misread numbers).
    for c in s:
        o = ord(c)
        if o < 0x80:
            if o < 0x20 and c not in '\r\n\t':
                return None
        elif not (0x3000 <= o <= 0x30FF or 0x4E00 <= o <= 0x9FFF or 0xFF01 <= o <= 0xFF5E):
            return None
    return s


def thunk_target(ea):
    """Incremental-link jump thunk (jmp X): return X."""
    if idc.print_insn_mnem(ea) == 'jmp':
        return idc.get_operand_value(ea, 0)
    return None


index = []
for fea in idautils.Functions():
    f = ida_funcs.get_func(fea)
    if f is None or f.flags & (ida_funcs.FUNC_LIB | ida_funcs.FUNC_THUNK):
        continue
    seg = idc.get_segm_name(fea)
    if seg != '.text':
        continue
    size = f.size()
    if size < 0x10:
        continue
    name = ida_funcs.get_func_name(fea)
    strings, callees = [], set()
    sjis, data_refs = {}, {}
    lines = []
    for ea in idautils.FuncItems(fea):
        dis = idc.GetDisasm(ea)
        notes = []
        for dref in idautils.DataRefsFrom(ea):
            s = str_at(dref)
            dseg = idc.get_segm_name(dref)
            if s is not None:
                strings.append(s)
                notes.append('STR ' + json.dumps(s))
                if any(ord(c) > 0x7F for c in s):
                    j = cp932_at(dref)
                    if j is not None:
                        sjis[dref] = j
            else:
                n = ida_name.get_name(dref)
                if n:
                    notes.append('DATA ' + n)
                if dseg in ('.rdata', '.data'):
                    j = cp932_at(dref)
                    if j is not None:
                        sjis[dref] = j
                if dseg == '.data' and dref not in data_refs:
                    raw = ida_bytes.get_bytes(dref, 16) or b''
                    data_refs[dref] = {'addr': '%08X' % dref, 'name': n or '', 'bytes': raw.hex(' ')}
        for cref in idautils.CodeRefsFrom(ea, 0):
            cf = ida_funcs.get_func(cref)
            if cf and cf.start_ea != fea:
                tgt = thunk_target(cf.start_ea)
                tname = ida_funcs.get_func_name(cf.start_ea)
                if tgt:
                    tname += ' -> ' + (ida_name.get_name(tgt) or hex(tgt))
                callees.add(tname)
        lines.append('%08X  %s%s' % (ea, dis, ('    ; ' + ' | '.join(notes)) if notes else ''))
    pseudo = ''
    if hexrays:
        try:
            cf = ida_hexrays.decompile(fea)
            pseudo = '\n'.join(ida_lines.tag_remove(l.line) for l in cf.get_pseudocode())
        except Exception as e:
            pseudo = '// decompile failed: %s' % e
    fname = '%s@%08X.txt' % (name.replace('?', '_').replace('@', '_').replace('$', '_'), fea)
    with open(os.path.join(out, 'funcs', fname), 'w', encoding='utf-8') as fh:
        fh.write('// %s  addr=%08X size=0x%X export=%s\n' % (name, fea, size, export_addrs.get(fea, '')))
        fh.write('// ===== PSEUDOCODE (Hex-Rays; catch blocks may be missing) =====\n')
        fh.write(pseudo + '\n\n')
        fh.write('// ===== DISASSEMBLY (all items, includes catch funclets) =====\n')
        fh.write('\n'.join(lines) + '\n')
        catches = [parse_funcinfo(fi) for fi in find_funcinfos(fea)]
        if catches:
            fh.write('\n// ===== CATCH (FuncInfo; try_low..try_high = state) =====\n')
            for c in catches:
                fh.write('// FuncInfo %s magic=%s max_state=%d\n' % (c['funcinfo'], c['magic'], c['max_state']))
                for t in c['tries']:
                    fh.write('//   try %d..%d catch_high=%d\n' % (t['try_low'], t['try_high'], t['catch_high']))
                    for h in t['handlers']:
                        fh.write('//     catch %s (%s) obj=%d funclet=%s\n'
                                 % (h['type'], adj_text(h['adjectives']), h['disp_catch_obj'], h['handler']))
        if sjis:
            fh.write('\n// ===== STRINGS cp932 (Shift-JIS) =====\n')
            for a in sorted(sjis):
                fh.write('// %08X %s\n' % (a, json.dumps(sjis[a], ensure_ascii=False)))
        if data_refs:
            fh.write('\n// ===== DATA (.data, first 16 bytes) =====\n')
            for a in sorted(data_refs):
                r = data_refs[a]
                fh.write('// %s %-24s %s\n' % (r['addr'], r['name'], r['bytes']))
    entry = {'name': name, 'addr': hex(fea), 'size': size, 'file': fname,
             'strings': sorted(set(strings)), 'callees': sorted(callees)}
    if catches:
        entry['catch'] = catches
    if sjis:
        entry['strings_cp932'] = [{'addr': '%08X' % a, 'text': sjis[a]} for a in sorted(sjis)]
    if data_refs:
        entry['data_refs'] = [data_refs[a] for a in sorted(data_refs)]
    index.append(entry)

json.dump(index, open(os.path.join(out, 'index.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('DUMP OK', len(index), 'functions,', len(exports), 'exports')
# Mask default passwords (007-01): dump is committed to git with secrets stripped from history.
try:
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from mask_passwords import mask
    print('MASKED PASSWORDS: %d hit(s) in %d file(s)' % mask(out)[::-1])
except Exception as e:  # noqa: BLE001
    print('!!! PASSWORDS NOT MASKED (%s): run manually tools/re/mask_passwords.py %s before commit' % (e, out))
ida_pro.qexit(0)
