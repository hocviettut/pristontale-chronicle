"""Small PE32 / PE32+ reader: import, delay-import and export tables, section map, raw reads.
Phase 006-02 (WinInet check, config defaults, coverage.py). Read only: files are opened "rb".

Run: python -I -X utf8 tools/compare-dll/pe_tables.py <command> <file> [...]
  imports  <file> [--dll NAME]   normal and delay-load imports (dll!name or dll!#ordinal)
  exports  <file>                export names with ordinal and RVA (forwarders shown)
  sections <file>                section table
  read     <file> <va> <n>       n bytes at virtual address va (hex, 0x...), as hex and dwords;
                                 bytes past a section's raw data (.bss) read as 0 and are marked
  strings  <file> <needle>...    case-insensitive ASCII / UTF-16LE search, prints the section and
                                 VA of each hit (no text around it)
Library: PE(path).imports(), .delay_imports(), .exports(), .read_va(va, n), .section_of(va).
"""
import os
import struct
import sys

sys.dont_write_bytecode = True


class PEError(ValueError):
    pass


class PE:
    def __init__(self, path):
        self.path = path
        with open(path, 'rb') as f:
            self.data = f.read()
        d = self.data
        if d[:2] != b'MZ':
            raise PEError('%s: no MZ header' % path)
        self.nt = struct.unpack_from('<I', d, 0x3C)[0]
        if d[self.nt:self.nt + 4] != b'PE\0\0':
            raise PEError('%s: no PE signature' % path)
        fh = self.nt + 4
        self.machine, self.nsec, _, _, _, self.opt_size, self.chars = struct.unpack_from('<HHIIIHH', d, fh)
        oh = fh + 20
        self.magic = struct.unpack_from('<H', d, oh)[0]
        if self.magic == 0x10B:
            self.is64 = False
            self.image_base = struct.unpack_from('<I', d, oh + 28)[0]
            self.size_of_image = struct.unpack_from('<I', d, oh + 56)[0]
            nrva_off, dd_off = oh + 92, oh + 96
        elif self.magic == 0x20B:
            self.is64 = True
            self.image_base = struct.unpack_from('<Q', d, oh + 24)[0]
            self.size_of_image = struct.unpack_from('<I', d, oh + 56)[0]
            nrva_off, dd_off = oh + 108, oh + 112
        else:
            raise PEError('%s: unknown optional header magic %#x' % (path, self.magic))
        n = struct.unpack_from('<I', d, nrva_off)[0]
        self.dirs = [struct.unpack_from('<II', d, dd_off + 8 * i) for i in range(min(n, 16))]
        so = oh + self.opt_size
        self.sections = []
        for i in range(self.nsec):
            name, vsize, va, rsize, rptr = struct.unpack_from('<8sIIII', d, so + 40 * i)
            ch = struct.unpack_from('<I', d, so + 40 * i + 36)[0]
            self.sections.append({'name': name.rstrip(b'\0').decode('latin-1'), 'va': va, 'vsize': vsize,
                                  'rsize': rsize, 'rptr': rptr, 'chars': ch})

    # -- addressing ---------------------------------------------------------
    def section_of_rva(self, rva):
        for s in self.sections:
            if s['va'] <= rva < s['va'] + max(s['vsize'], s['rsize']):
                return s
        return None

    def section_of(self, va):
        return self.section_of_rva(va - self.image_base)

    def rva_to_off(self, rva):
        s = self.section_of_rva(rva)
        if s is None:
            if rva < self.sections[0]['va'] if self.sections else True:
                return rva   # headers
            raise PEError('RVA %#x outside every section' % rva)
        delta = rva - s['va']
        if delta >= s['rsize']:
            return None   # uninitialised tail (.bss): reads as zero
        return s['rptr'] + delta

    def read_rva(self, rva, n):
        out, zero = bytearray(), []
        for i in range(n):
            off = self.rva_to_off(rva + i)
            if off is None or off >= len(self.data):
                out.append(0)
                zero.append(i)
            else:
                out.append(self.data[off])
        return bytes(out), zero

    def read_va(self, va, n):
        return self.read_rva(va - self.image_base, n)

    def cstr(self, rva, limit=512):
        off = self.rva_to_off(rva)
        if off is None:
            return ''
        end = self.data.find(b'\0', off, off + limit)
        return self.data[off:end if end >= 0 else off + limit].decode('latin-1')

    def u32(self, rva):
        b, _ = self.read_rva(rva, 4)
        return struct.unpack('<I', b)[0]

    def thunk(self, rva):
        if self.is64:
            b, _ = self.read_rva(rva, 8)
            v = struct.unpack('<Q', b)[0]
            return v, bool(v >> 63), v & 0xFFFF, v & 0x7FFFFFFF
        v = self.u32(rva)
        return v, bool(v >> 31), v & 0xFFFF, v & 0x7FFFFFFF

    def _thunks(self, lookup_rva, iat_rva):
        step = 8 if self.is64 else 4
        out, i = [], 0
        while True:
            v, by_ord, ordinal, name_rva = self.thunk(lookup_rva + i * step)
            if v == 0:
                break
            name = ('#%d' % ordinal) if by_ord else self.cstr(name_rva + 2)
            out.append({'name': name, 'iat_rva': iat_rva + i * step})
            i += 1
            if i > 100000:
                raise PEError('runaway import thunk list')
        return out

    # -- tables -------------------------------------------------------------
    def imports(self):
        """[{'dll', 'functions': [{'name', 'iat_rva'}]}] from the normal import directory."""
        rva, size = self.dirs[1] if len(self.dirs) > 1 else (0, 0)
        res = []
        if not rva:
            return res
        k = 0
        while True:
            olt, _, _, name_rva, iat = struct.unpack('<IIIII', self.read_rva(rva + 20 * k, 20)[0])
            if not (olt or name_rva or iat):
                break
            res.append({'dll': self.cstr(name_rva), 'functions': self._thunks(olt or iat, iat)})
            k += 1
        return res

    def delay_imports(self):
        """Same shape, from the delay-load import directory (attributes bit 0: RVAs, else VAs)."""
        rva, size = self.dirs[13] if len(self.dirs) > 13 else (0, 0)
        res = []
        if not rva:
            return res
        k = 0
        while True:
            attrs, name, hmod, iat, int_, bound, unload, stamp = struct.unpack(
                '<8I', self.read_rva(rva + 32 * k, 32)[0])
            if not (name or iat or int_):
                break
            fix = (lambda x: x) if attrs & 1 else (lambda x: x - self.image_base if x else 0)
            res.append({'dll': self.cstr(fix(name)), 'functions': self._thunks(fix(int_), fix(iat))})
            k += 1
        return res

    def exports(self):
        """{'dll_name', 'entries': [{'name' or None, 'ordinal', 'rva', 'forward'}]}"""
        rva, size = self.dirs[0] if self.dirs else (0, 0)
        if not rva:
            return {'dll_name': None, 'entries': []}
        (_, _, _, _, name_rva, base, nfunc, nnames, funcs, names, ords) = struct.unpack(
            '<IIHHIIIIIII', self.read_rva(rva, 40)[0])
        by_index = {}
        for i in range(nnames):
            nrva = self.u32(names + 4 * i)
            idx = struct.unpack('<H', self.read_rva(ords + 2 * i, 2)[0])[0]
            by_index.setdefault(idx, []).append(self.cstr(nrva))
        entries = []
        for idx in range(nfunc):
            frva = self.u32(funcs + 4 * idx)
            if not frva:
                continue
            fwd = self.cstr(frva) if rva <= frva < rva + size else None
            for nm in by_index.get(idx, [None]):
                entries.append({'name': nm, 'ordinal': base + idx, 'rva': frva, 'forward': fwd})
        return {'dll_name': self.cstr(name_rva), 'entries': entries}

    def export_names(self):
        return [e['name'] for e in self.exports()['entries'] if e['name']]


def _hex(n):
    return int(n, 16) if n.lower().startswith('0x') else int(n, 16)


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd, path = argv[0], argv[1]
    pe = PE(path)
    if cmd == 'imports':
        only = None
        if '--dll' in argv:
            only = argv[argv.index('--dll') + 1].lower()
        for kind, tab in (('import', pe.imports()), ('delay-import', pe.delay_imports())):
            for imp in tab:
                if only and imp['dll'].lower() != only:
                    continue
                for f in imp['functions']:
                    print('%s %s!%s iat_rva=%#x' % (kind, imp['dll'], f['name'], f['iat_rva']))
        return 0
    if cmd == 'exports':
        ex = pe.exports()
        print('dll name: %s, %d entries' % (ex['dll_name'], len(ex['entries'])))
        for e in ex['entries']:
            print('%5d %-40s rva=%#x%s' % (e['ordinal'], e['name'] or '(by ordinal)', e['rva'],
                                           (' -> ' + e['forward']) if e['forward'] else ''))
        return 0
    if cmd == 'sections':
        print('image base %#x, size of image %#x, %s' % (pe.image_base, pe.size_of_image, 'PE32+' if pe.is64 else 'PE32'))
        for s in pe.sections:
            print('%-8s va=%#x vsize=%#x rptr=%#x rsize=%#x chars=%#x' % (s['name'], s['va'] + pe.image_base,
                                                                         s['vsize'], s['rptr'], s['rsize'], s['chars']))
        return 0
    if cmd == 'read':
        va, n = _hex(argv[2]), int(argv[3], 0)
        b, zero = pe.read_va(va, n)
        s = pe.section_of(va)
        print('%#x (%s): %s%s' % (va, s['name'] if s else '?', b.hex(),
                                  ' [bytes %s past raw data: zero-initialised]' % zero if zero else ''))
        for i in range(0, n - n % 4, 4):
            print('  %#x: dword %d (%#x)' % (va + i, struct.unpack_from('<i', b, i)[0], struct.unpack_from('<I', b, i)[0]))
        return 0
    if cmd == 'strings':
        for needle in argv[2:]:
            for enc in ('latin-1', 'utf-16-le'):
                pat = needle.encode(enc).lower()
                low = pe.data.lower()
                i = low.find(pat)
                while i >= 0:
                    sec = next((s for s in pe.sections if s['rptr'] <= i < s['rptr'] + s['rsize']), None)
                    va = (i - sec['rptr'] + sec['va'] + pe.image_base) if sec else None
                    print('%s (%s) at file offset %#x, section %s, va %s' % (
                        needle, 'ascii' if enc == 'latin-1' else 'utf-16le', i, sec['name'] if sec else '-',
                        '%#x' % va if va is not None else '-'))
                    i = low.find(pat, i + 1)
        return 0
    print(__doc__)
    return 2


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    try:
        sys.exit(main(sys.argv[1:]))
    except PEError as e:
        print('pe_tables: %s' % e)
        sys.exit(2)
