# IDAPython batch script for the Phase 016 static RE survey of the official 2026 client
# (re/work/ copies only, never the refBinaries original).
#
#   idat -A -S"pt2026_dump_strings.py <outdir> [mode] [arg]" <copy-of-game.exe>
#
# mode "dump" (default): strings.tsv (every string, encoding, referencing functions),
#   functions.tsv, and data_xrefs.tsv (code references into the skill parameter area).
# mode "decomp <listfile>": decompile every function address listed (hex, one per line)
#   in <listfile> into <outdir>/decomp/<addr>.c.
# Run it from PowerShell (Git Bash mangles the drive-letter arguments).
import os

import ida_auto
import ida_bytes
import ida_funcs
import ida_hexrays
import ida_nalt
import ida_pro
import idautils
import idc

ida_auto.auto_wait()

outdir = idc.ARGV[1] if len(idc.ARGV) > 1 else os.path.dirname(idc.get_input_file_path())
mode = idc.ARGV[2] if len(idc.ARGV) > 2 else "dump"
os.makedirs(outdir, exist_ok=True)


def dump():
    strings = idautils.Strings()
    strings.setup(strtypes=[ida_nalt.STRTYPE_C, ida_nalt.STRTYPE_C_16], minlen=4)
    with open(os.path.join(outdir, "strings.tsv"), "w", encoding="utf-8") as f:
        f.write("addr\ttype\tlen\tfuncs\tdata_refs\ttext\n")
        for s in strings:
            raw = ida_bytes.get_bytes(s.ea, s.length) or b""
            if s.strtype == ida_nalt.STRTYPE_C_16:
                text = raw.decode("utf-16-le", "replace")
                enc = "u16"
            else:
                try:
                    text = raw.decode("utf-8")
                    enc = "utf8" if any(b > 0x7F for b in raw) else "ascii"
                except UnicodeDecodeError:
                    text = raw.decode("cp949", "replace")
                    enc = "cp949"
            text = text.rstrip("\x00").replace("\t", "\\t").replace("\r", "\\r").replace("\n", "\\n")
            funcs, drefs = set(), set()
            for x in idautils.XrefsTo(s.ea):
                fn = ida_funcs.get_func(x.frm)
                if fn:
                    funcs.add(fn.start_ea)
                else:
                    drefs.add(x.frm)
            f.write("%08X\t%s\t%d\t%s\t%s\t%s\n" % (
                s.ea, enc, s.length,
                ",".join("%X" % a for a in sorted(funcs)[:12]),
                ",".join("%X" % a for a in sorted(drefs)[:6]),
                text))

    with open(os.path.join(outdir, "functions.tsv"), "w", encoding="utf-8") as f:
        f.write("start\tend\tsize\tname\tcallers\n")
        for ea in idautils.Functions():
            fn = ida_funcs.get_func(ea)
            callers = len(list(idautils.CodeRefsTo(ea, 0)))
            f.write("%08X\t%08X\t%d\t%s\t%d\n" % (ea, fn.end_ea, fn.end_ea - ea, idc.get_func_name(ea), callers))

    # Code references into the .data area that holds the per-level skill arrays.
    lo = int(os.environ.get("PT_XREF_LO", "B41000"), 16)
    hi = int(os.environ.get("PT_XREF_HI", "B4B000"), 16)
    with open(os.path.join(outdir, "data_xrefs.tsv"), "w", encoding="utf-8") as f:
        f.write("data\tfrom\tfunc\n")
        ea = lo
        while ea < hi:
            for x in idautils.XrefsTo(ea):
                fn = ida_funcs.get_func(x.frm)
                f.write("%08X\t%08X\t%s\n" % (ea, x.frm, "%08X" % fn.start_ea if fn else "-"))
            ea += 4


def decomp(listfile):
    ddir = os.path.join(outdir, "decomp")
    os.makedirs(ddir, exist_ok=True)
    ida_hexrays.init_hexrays_plugin()
    with open(listfile, encoding="utf-8") as fl:
        addrs = [int(l.split()[0], 16) for l in fl if l.strip() and not l.startswith("#")]
    for a in addrs:
        try:
            cf = ida_hexrays.decompile(a)
            text = str(cf) if cf else "// decompile failed"
        except Exception as e:  # noqa: BLE001
            text = "// decompile error: %s" % e
        with open(os.path.join(ddir, "%08X.c" % a), "w", encoding="utf-8") as f:
            f.write(text)


if mode == "decomp":
    decomp(idc.ARGV[3])
else:
    dump()

ida_pro.qexit(0)
