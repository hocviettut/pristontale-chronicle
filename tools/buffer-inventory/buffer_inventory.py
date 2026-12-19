#!/usr/bin/env python3
"""Bounded-buffer inventory for the rebuilt Database.dll / Clan.dll sources (phase 009, Step 3).

Lists every call that writes a char buffer in source/SrcDll/{Database,Clan,Shared}/*.cpp|h:
strcpy, strcat, sprintf, vsprintf, strncpy, strncat, memcpy, lstrcpy*, lstrcat*, wsprintf*,
_snprintf, *_s, and the bounded helpers SafeCopy / SqlFormat / SqlFormatV (source/Shared/SqlSafe.h).
For each call it records file:line, the enclosing function (export or helper), the destination
(kind and size), the source (kind and, when known, maximum length) and a status.

Statuses that clear a row (the only automatic ones):
  SAFE-CONST          a string literal (or a format without conversions) that fits, NUL included
  SAFE-SIZE           the source bound (sized array, computed format length, ...) fits, NUL included
  BOUNDED             SafeCopy / SqlFormat / *_s with cap == sizeof(dst) and the result used
  STRNCPY-TERMINATED  strncpy / memcpy whose count fits and whose result is NUL-terminated (a later
                      statement of the same block stores 0 at an index <= count, a zero-initialised
                      local not written before, or a source shorter than the count)
Every other row fails unless the ACCEPT list below names it with a reason:
  OUT-PARAM           destination is a pointer parameter (caller buffer): fails until
                      out_sizes.json gives the caller's minimum size, then the normal rules apply
  OVERFLOW            the bounds are known and the source does not fit
  UNBOUNDED-SOURCE    the source length is not bounded (export parameter, DB column, unknown, ...)
  UNKNOWN-FORMAT      a format the tool cannot bound (non-literal, %f, '*' width, too few args, va_list)
  APPEND-UNKNOWN      strcat onto a buffer whose current length is not bounded
  UNKNOWN-DEST        destination size not resolved
  HEAP-DEST           destination is heap memory / CString / std::string
  MISSING-TERMINATOR  strncpy / memcpy without a proven terminator
  UNKNOWN-COUNT       strncpy / memcpy / strncat count is not a constant
  TRUNCATING          strncat / lstrcpyn bounded by the space left: memory-safe, but silently truncates
  BAD-BOUND          bounded helper whose cap is not sizeof(dst) (or dst is not an array)
  UNCHECKED-RESULT    bounded helper whose boolean result is dropped

Analysis model (heuristic C parser, not a compiler): sizes come from declarations (constant
expressions, #define, sizeof, struct members from the headers). The current length of a buffer at a
call is the largest of (last unconditional write, or any write in a branch after it) plus every append
in between; an append inside a loop, or an unmodelled write (unknown callee, element store, offset
write), makes it unknown. A sized array used as a source is bounded by min(that length, size - 1).
Helper (non-export) parameters are resolved through their in-tree callers.

Exit: 0 no failing row; 1 a failing row; 2 parse error, bad accept-list entry or bad out_sizes.json.
Stdlib only. Run with: python -I tools/buffer-inventory/buffer_inventory.py [--json] [--file K3.cpp]
"""
import argparse
import json
import os
import re
import sys
from collections import Counter, OrderedDict, defaultdict

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Writer calls. kind: copy (dst, src), cat (dst, src), fmt (dst, fmt, ...), vfmt (dst, fmt, va_list),
# ncopy (strncpy: dst, src, n), mem (memcpy: dst, src, n), ncat (strncat: dst, src, n),
# ncopy-trunc (lstrcpyn: always terminates), nfmt (_snprintf: dst, cap, fmt, ...), nvfmt,
# bcopy / bcat / bfmt / bvfmt: bounded writers with the capacity at index "cap" and a result
# that must be used.
WRITERS = {
    "strcpy": {"kind": "copy", "src": 1}, "lstrcpy": {"kind": "copy", "src": 1},
    "lstrcpyA": {"kind": "copy", "src": 1},
    "strcat": {"kind": "cat", "src": 1}, "lstrcat": {"kind": "cat", "src": 1},
    "lstrcatA": {"kind": "cat", "src": 1},
    "sprintf": {"kind": "fmt", "fmt": 1}, "wsprintf": {"kind": "fmt", "fmt": 1},
    "wsprintfA": {"kind": "fmt", "fmt": 1},
    "vsprintf": {"kind": "vfmt", "fmt": 1}, "wvsprintf": {"kind": "vfmt", "fmt": 1},
    "wvsprintfA": {"kind": "vfmt", "fmt": 1},
    "strncpy": {"kind": "ncopy", "src": 1, "n": 2},
    "lstrcpyn": {"kind": "ncopy-trunc", "src": 1, "n": 2}, "lstrcpynA": {"kind": "ncopy-trunc", "src": 1, "n": 2},
    "memcpy": {"kind": "mem", "src": 1, "n": 2}, "memmove": {"kind": "mem", "src": 1, "n": 2},
    "CopyMemory": {"kind": "mem", "src": 1, "n": 2}, "RtlCopyMemory": {"kind": "mem", "src": 1, "n": 2},
    "strncat": {"kind": "ncat", "src": 1, "n": 2},
    "_snprintf": {"kind": "nfmt", "cap": 1, "fmt": 2}, "snprintf": {"kind": "nfmt", "cap": 1, "fmt": 2},
    "_vsnprintf": {"kind": "nvfmt", "cap": 1, "fmt": 2}, "vsnprintf": {"kind": "nvfmt", "cap": 1, "fmt": 2},
    "SafeCopy": {"kind": "bcopy", "cap": 1, "src": 2},
    "strcpy_s": {"kind": "bcopy", "cap": 1, "src": 2},
    "strncpy_s": {"kind": "bcopy", "cap": 1, "src": 2},
    "strcat_s": {"kind": "bcat", "cap": 1, "src": 2},
    "SqlFormat": {"kind": "bfmt", "cap": 1, "fmt": 2},
    "sprintf_s": {"kind": "bfmt", "cap": 1, "fmt": 2},
    "_snprintf_s": {"kind": "bfmt", "cap": 1, "fmt": 3},
    "SqlFormatV": {"kind": "bvfmt", "cap": 1, "fmt": 2},
    "vsprintf_s": {"kind": "bvfmt", "cap": 1, "fmt": 2},
    "_vsnprintf_s": {"kind": "bvfmt", "cap": 1, "fmt": 3},
}
BOUNDED_KINDS = ("bcopy", "bcat", "bfmt", "bvfmt")

# Accept list: failing rows the maintainer has decided to keep. Keyed by file, function, writer,
# destination and source expression as printed (whitespace ignored), never by line. "reason" is
# mandatory. An entry that matches no failing row is an error (exit 2).
ACCEPT = [
    # Phase 009 Step 3c (maintainer, rows read and checked).
    {"file": "LogFile.cpp", "function": "FormatAlloc", "writer": "vsprintf", "dest": "pszBuf", "src": "fmt (1 arg)",
     "reason": "Clan: heap buffer is new char[_vscprintf(fmt, args) + 1]; vsprintf result above that length "
               "is refused (va_list is a by-value char* on MSVC x86, so reuse is safe)"},
    {"file": "LogFile.cpp", "function": "FormatStringAlloc", "writer": "vsprintf", "dest": "buf", "src": "fmt (1 arg)",
     "reason": "Database: heap buffer sized by _vscprintf + 1, as in Clan FormatAlloc"},
    {"file": "Utils.cpp", "function": "TrimLeft", "writer": "strcpy", "dest": "buf", "src": "p",
     "reason": "buf is malloc(strlen(str) + 1) and p is a suffix of str"},
    {"file": "Utils.cpp", "function": "TrimLeft", "writer": "strcpy", "dest": "str", "src": "buf",
     "reason": "buf holds a suffix of str, so it is no longer than str"},
    {"file": "DbConfig.cpp", "function": "DbConfReadDbs", "writer": "strcpy", "dest": "e->database",
     "src": "database",
     "reason": "source char[DBCONF_VAL_LEN] filled by ReadValue (refuses, never cuts, longer values); dest "
               "points at g_sz*[DB_STR_LEN]; both Config.cpp static_assert DB_STR_LEN == DBCONF_VAL_LEN"},
    {"file": "DbConfig.cpp", "function": "DbConfReadDbs", "writer": "strcpy", "dest": "e->server", "src": "server",
     "reason": "as e->database"},
    {"file": "DbConfig.cpp", "function": "DbConfReadDbs", "writer": "strcpy", "dest": "e->user", "src": "user",
     "reason": "as e->database"},
    {"file": "DbConfig.cpp", "function": "DbConfReadDbs", "writer": "strcpy", "dest": "e->password", "src": "pass",
     "reason": "as e->database"},
]

# Calls returning a pointer to a string of bounded length (detail, max length).
SOURCE_FUNCS = {"inet_ntoa": 15}

# Calls returning a pointer into their first argument (bounded by it).
PASS_THROUGH = {"strtok", "strstr", "strchr", "strrchr", "_strupr", "_strlwr", "_strrev", "_strinc",
                "strpbrk", "_mbsinc"}

# Calls that never lengthen a buffer passed to them.
READONLY_CALLS = {"strcmp", "_stricmp", "stricmp", "strncmp", "_strnicmp", "strlen", "strstr", "strchr",
                  "strrchr", "strtok", "atoi", "atol", "_atoi64", "atof", "strtol", "strtoul", "lstrcmp",
                  "lstrcmpi", "lstrcmpA", "lstrcmpiA", "lstrlen", "lstrlenA", "memcmp", "toupper", "tolower",
                  "_strupr", "_strlwr", "_strrev", "isdigit", "isalpha", "isspace", "inet_addr", "printf",
                  "free", "_bstr_t", "_variant_t", "SqlLit", "SqlLitText", "SqlLitCp", "SqlIdent", "SqlInt",
                  "strspn", "strcspn", "strpbrk", "OutputDebugStringA", "OutputDebugString", "sizeof",
                  "_countof", "CreateDirectoryA", "GetFileAttributesA", "fopen", "fputs", "fprintf",
                  "_vscprintf", "_mbsinc", "CString", "IsDevBypassLogin", "va_start", "va_end"}
READONLY_PATTERN = re.compile(r"Print|^Log[A-Z_]|^Log$")  # logging helpers only read their arguments
ZERO_CALLS = {"memset", "ZeroMemory", "SecureZeroMemory", "RtlZeroMemory"}

DB_MARKERS = {"GetItem", "Fields", "bstrVal", "GetCollect", "Value"}
DB_TYPES = {"_bstr_t", "_variant_t", "VARIANT", "BSTR"}
HEAP_TYPES = {"CString", "CStringA", "string", "std::string"}
CHAR_TYPES = {"char", "CHAR", "TCHAR", "BYTE", "UCHAR"}
ELEM_SIZES = {"char": 1, "CHAR": 1, "TCHAR": 1, "BYTE": 1, "UCHAR": 1, "bool": 1, "short": 2, "WORD": 2,
              "int": 4, "long": 4, "DWORD": 4, "UINT": 4, "BOOL": 4, "float": 4, "ULONG": 4, "LONG": 4,
              "__int64": 8, "double": 8, "time_t": 8, "INT64": 8, "UINT64": 8, "LONGLONG": 8}
BUILTIN_MACROS = {"MAX_PATH": "260", "NULL": "0", "TRUE": "1", "FALSE": "0"}

STATEMENT_KEYWORDS = {"if", "else", "while", "for", "do", "switch", "case", "default", "return",
                      "break", "continue", "goto", "try", "catch", "throw", "delete", "new", "sizeof",
                      "__uuidof", "typedef", "using", "namespace", "operator", "__try", "__except",
                      "__finally", "__leave"}
QUALIFIERS = {"static", "const", "volatile", "register", "extern", "struct", "class", "union", "enum",
              "inline", "__inline", "__forceinline", "mutable", "__declspec", "dllexport", "DLLEXPORT"}

DEFAULT_DIRS = ["source/SrcDll/Database", "source/SrcDll/Clan", "source/SrcDll/Shared"]
TYPE_INFO_DIRS = ["source/Shared"]        # headers read for macros / structs only (not inventoried)
PASS_STATUSES = ("SAFE-CONST", "SAFE-SIZE", "BOUNDED", "STRNCPY-TERMINATED")
# Audit switch (--no-flow): bound every array used as a source by its size - 1 only, ignoring the
# tracked length. Rows that pass normally but fail with it depend on the flow model.
FLOW = {"on": True}
STATUS_ORDER = ["SAFE-CONST", "SAFE-SIZE", "BOUNDED", "STRNCPY-TERMINATED", "OUT-PARAM", "OVERFLOW",
                "UNBOUNDED-SOURCE", "UNKNOWN-FORMAT", "APPEND-UNKNOWN", "UNKNOWN-DEST", "HEAP-DEST",
                "MISSING-TERMINATOR", "UNKNOWN-COUNT", "TRUNCATING", "BAD-BOUND", "UNCHECKED-RESULT"]

# ---------------------------------------------------------------------------
# Lexer
# ---------------------------------------------------------------------------


class ParseError(Exception):
    pass


class Tok:
    __slots__ = ("kind", "text", "line", "value")

    def __init__(self, kind, text, line, value=None):
        self.kind, self.text, self.line, self.value = kind, text, line, value

    def __repr__(self):
        return "Tok(%s,%r,%d)" % (self.kind, self.text, self.line)


_TOKEN_RE = re.compile(r"""
    (?P<ws>[ \t\r\f\v]+)
  | (?P<nl>\n)
  | (?P<lc>//[^\n]*)
  | (?P<bc>/\*.*?\*/)
  | (?P<str>(?:L|u8|u|U)?"(?:\\.|[^"\\\n])*")
  | (?P<chr>L?'(?:\\.|[^'\\\n])+')
  | (?P<num>(?:0[xX][0-9a-fA-F]+|\d+\.?\d*(?:[eE][-+]?\d+)?)[uUlLfFi0-9]*)
  | (?P<id>[A-Za-z_]\w*)
  | (?P<op>->|\+\+|--|<<=|>>=|<=|>=|==|!=|&&|\|\||\+=|-=|\*=|/=|%=|&=|\|=|\^=|::|<<|>>|\.\.\.|[{}()\[\];,.<>+\-*/%&|^!~?:=#\\@$`])
""", re.X | re.S)

_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "0": "\0", "\\": "\\", "'": "'", '"': '"', "a": "\a",
            "b": "\b", "f": "\f", "v": "\v", "?": "?"}


def decode_c_string(lit):
    """Bytes of one C string literal token (source decoded as latin-1, so one char = one byte)."""
    body = lit[lit.index('"') + 1:-1] if '"' in lit else lit[lit.index("'") + 1:-1]
    out, i = [], 0
    while i < len(body):
        c = body[i]
        if c == "\\" and i + 1 < len(body):
            n = body[i + 1]
            if n == "x":
                m = re.match(r"[0-9a-fA-F]+", body[i + 2:])
                if m:
                    out.append(chr(int(m.group(0), 16) & 0xFF))
                    i += 2 + len(m.group(0))
                    continue
            if n in "01234567":
                m = re.match(r"[0-7]{1,3}", body[i + 1:])
                out.append(chr(int(m.group(0), 8) & 0xFF))
                i += 1 + len(m.group(0))
                continue
            out.append(_ESCAPES.get(n, n))
            i += 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


class Lexed:
    def __init__(self, toks, directives):
        self.toks, self.directives = toks, directives


def lex(text, path="<text>"):
    toks, directives = [], []
    pos, line, n = 0, 1, len(text)
    at_line_start = True
    while pos < n:
        if at_line_start:
            m = re.match(r"[ \t]*#", text[pos:pos + 200])
            if m:
                end = pos
                while True:
                    nl = text.find("\n", end)
                    if nl == -1:
                        nl = n
                    if nl > 0 and text[nl - 1] == "\\" and nl < n:
                        end = nl + 1
                        continue
                    break
                directive = text[pos:nl]
                directives.append((line, directive))
                line += directive.count("\n")
                pos = nl
                at_line_start = False
                continue
        m = _TOKEN_RE.match(text, pos)
        if not m:
            ch = text[pos]
            if ch in "\"'":
                raise ParseError("%s:%d: unterminated literal" % (path, line))
            if ord(ch) > 127:      # stray non-ASCII byte outside literals / comments
                pos += 1
                continue
            raise ParseError("%s:%d: cannot tokenize %r" % (path, line, ch))
        kind = m.lastgroup
        s = m.group(0)
        if kind == "nl":
            line += 1
            at_line_start = True
        elif kind == "ws":
            pass
        elif kind in ("lc", "bc"):
            line += s.count("\n")
        else:
            at_line_start = False
            if kind == "str":
                toks.append(Tok("str", s, line, decode_c_string(s)))
            elif kind == "chr":
                v = decode_c_string(s)
                toks.append(Tok("chr", s, line, ord(v[0]) if len(v) == 1 else None))
            else:
                toks.append(Tok(kind, s, line))
        pos = m.end()
    return Lexed(toks, directives)


def strip_comments(s):
    return re.sub(r"//[^\n]*|/\*.*?\*/", " ", s, flags=re.S)


# ---------------------------------------------------------------------------
# Token helpers
# ---------------------------------------------------------------------------

def match_paren(toks, i, open_="(", close=")"):
    depth = 0
    for j in range(i, len(toks)):
        t = toks[j].text
        if t == open_:
            depth += 1
        elif t == close:
            depth -= 1
            if depth == 0:
                return j
    return -1


def split_args(toks):
    args, cur, depth = [], [], 0
    for t in toks:
        if t.text in ("(", "[", "{"):
            depth += 1
        elif t.text in (")", "]", "}"):
            depth -= 1
        if t.text == "," and depth == 0:
            args.append(cur)
            cur = []
        else:
            cur.append(t)
    if cur or args:
        args.append(cur)
    return args


def expr_text(toks):
    out, prev = "", None
    for t in toks:
        s = t.text
        if prev is not None:
            if (prev.kind in ("id", "num", "str", "chr") and t.kind in ("id", "num", "str", "chr")) or \
               prev.text == "," or (s in ("=", "+", "-", "*", "/", "<", ">", "==", "!=", "&&", "||", "?", ":")
                                    and prev.text not in ("(", "->", ".", "&")) or \
               (prev.text in ("=", "+", "==", "!=", "&&", "||", "<", ">", "?", ":") and s not in (")",)):
                out += " "
        out += s
        prev = t
    return ascii_text(out)


def ascii_text(s):
    return s.encode("latin-1", "replace").decode("ascii", "backslashreplace")


def norm(s):
    return re.sub(r"\s+", "", s or "")


def strip_casts(toks):
    """Remove leading C casts '(T *)' and redundant outer parentheses."""
    t = list(toks)
    while len(t) >= 3 and t[0].text == "(":
        j = match_paren(t, 0)
        if j < 0:
            break
        inner = t[1:j]
        if j == len(t) - 1:
            t = t[1:-1]
            continue
        if inner and all(x.kind == "id" or x.text in ("*", "&", "::") for x in inner) and \
                inner[0].text not in STATEMENT_KEYWORDS:
            t = t[j + 1:]
            continue
        break
    return t


def top_level_split(toks, op):
    """Index of the first top-level operator token 'op', or -1."""
    d = 0
    for i, t in enumerate(toks):
        if t.text in ("(", "[", "{"):
            d += 1
        elif t.text in (")", "]", "}"):
            d -= 1
        elif t.text == op and d == 0:
            return i
    return -1


def parse_num(text):
    s = re.sub(r"[uUlL]+$", "", text)
    s = re.sub(r"i(8|16|32|64)$", "", s)
    try:
        if s.lower().startswith("0x"):
            return int(s, 16)
        if re.fullmatch(r"0[0-7]+", s):
            return int(s, 8)
        if re.fullmatch(r"\d+", s):
            return int(s)
    except ValueError:
        return None
    return None


def is_zero_value(toks):
    t = strip_casts(toks)
    if len(t) != 1:
        return False
    x = t[0]
    if x.kind == "num":
        return parse_num(x.text) == 0
    if x.kind == "chr":
        return x.value == 0
    return x.text == "NULL"


# ---------------------------------------------------------------------------
# Declarations
# ---------------------------------------------------------------------------

class Var:
    def __init__(self, name, type_words, ptr, dims, init, where, pos, line, static=False, extern=False):
        self.name, self.type_words, self.ptr, self.dims = name, type_words, ptr, dims
        self.init, self.where, self.pos, self.line = init, where, pos, line
        self.static, self.extern = static, extern

    @property
    def is_array(self):
        return bool(self.dims)


def parse_decl(toks, where, base_pos=0):
    """Declarators of one declaration statement (tokens without the final ';'). [] if not a declaration."""
    n = len(toks)
    i = 0
    static = extern = False
    words = []
    while i < n and (toks[i].kind == "id" or toks[i].text == "::"):
        x = toks[i].text
        if x in STATEMENT_KEYWORDS:
            return []
        if x == "static":
            static = True
        elif x == "extern":
            extern = True
        if x == "__declspec" and i + 1 < n and toks[i + 1].text == "(":
            i = match_paren(toks, i + 1) + 1
            continue
        words.append(toks[i])
        i += 1
        if i < n and toks[i].text == "<":           # template arguments
            d = 0
            while i < n:
                if toks[i].text == "<":
                    d += 1
                elif toks[i].text == ">":
                    d -= 1
                    if d == 0:
                        i += 1
                        break
                i += 1
    if i < n and toks[i].kind == "str" and words and words[-1].text == "extern":
        return []                                    # extern "C" ...
    plain = [w for w in words if w.text not in QUALIFIERS and w.text != "::"]
    if not plain:
        return []
    out = []
    first = True
    rest_start = i
    if i < n and toks[i].text in ("*", "&"):
        type_words = [w.text for w in plain]
    else:
        if len(plain) < 2:
            return []
        type_words = [w.text for w in plain[:-1]]
        rest_start = i - 1                           # the name is the last word
        while rest_start >= 0 and toks[rest_start] is not plain[-1]:
            rest_start -= 1
    for part in split_args(toks[rest_start:]):
        k = 0
        ptr = 0
        while k < len(part) and part[k].text in ("*", "&", "const"):
            if part[k].text == "*":
                ptr += 1
            k += 1
        if k >= len(part) or part[k].kind != "id":
            return out if not first else []
        name_tok = part[k]
        k += 1
        dims = []
        while k < len(part) and part[k].text == "[":
            j = match_paren(part, k, "[", "]")
            if j < 0:
                return []
            dims.append(part[k + 1:j])
            k = j + 1
        init = None
        if k < len(part):
            if part[k].text == "=":
                init = part[k + 1:]
            elif part[k].text == "(":
                if where == "global":
                    return out if not first else []     # function prototype
                j = match_paren(part, k)
                init = part[k + 1:j] if j > 0 else None
            else:
                return out if not first else []
        first = False
        out.append(Var(name_tok.text, type_words, ptr, dims, init, where, base_pos, name_tok.line, static, extern))
    return out


# ---------------------------------------------------------------------------
# Scopes (one per DLL directory) and files
# ---------------------------------------------------------------------------

class Scope:
    def __init__(self, name):
        self.name = name
        self.macros = dict(BUILTIN_MACROS)   # object-like: name -> body text
        self.globals = {}                    # name -> Var
        self.structs = {}                    # name -> OrderedDict(member -> Var)
        self.typedefs = {}                   # alias -> (name, ptr)
        self.exports = set()
        self.conflicts = []                  # same name defined twice with different sizes / bodies
        self._lexed_macros = {}

    def merge(self, other):
        for k, v in other.macros.items():
            if k in self.macros and norm(self.macros[k]) != norm(v) and k not in BUILTIN_MACROS:
                self.conflicts.append("#define %s: '%s' (%s) vs '%s' (%s)" % (
                    k, ascii_text(self.macros[k]), self.name, ascii_text(v), other.name))
            self.macros.setdefault(k, v)
        for k, v in other.globals.items():
            self.globals.setdefault(k, v)
        for k, v in other.structs.items():
            self.structs.setdefault(k, v)
        for k, v in other.typedefs.items():
            self.typedefs.setdefault(k, v)

    def macro_toks(self, name):
        if name not in self._lexed_macros:
            try:
                self._lexed_macros[name] = lex(self.macros[name]).toks
            except ParseError:
                self._lexed_macros[name] = None
        return self._lexed_macros[name]


def record_define(directive, scope):
    m = re.match(r"\s*#\s*define\s+([A-Za-z_]\w*)(\(?)(.*)$", directive.replace("\\\n", " "), re.S)
    if not m or m.group(2) == "(":
        return
    body = strip_comments(m.group(3)).strip()
    if body:
        old = scope.macros.get(m.group(1))
        if old is not None and norm(old) != norm(body) and m.group(1) not in BUILTIN_MACROS:
            scope.conflicts.append("#define %s: '%s' vs '%s'" % (m.group(1), ascii_text(old), ascii_text(body)))
        scope.macros[m.group(1)] = body


class Func:
    def __init__(self, path, unit, name, head, params, body, start_line, end_line):
        self.path, self.unit, self.name = path, unit, name
        self.file = os.path.basename(path)
        self.head = head
        self.params = params
        self.param_by_name = {p.name: (i, p) for i, p in enumerate(params)}
        self.body = body
        self.start_line, self.end_line = start_line, end_line
        self.export = False


def parse_params(toks):
    params = []
    for ptoks in split_args(toks):
        if not ptoks or (len(ptoks) == 1 and ptoks[0].text in ("void", "...")):
            continue
        if any(x.text == "=" for x in ptoks):
            ptoks = ptoks[:[x.text for x in ptoks].index("=")]
        vs = parse_decl(ptoks, "param")
        if vs:
            v = vs[0]
            if v.dims:                                 # char x[10] as a parameter is a pointer
                v.ptr += 1
                v.dims = []
            params.append(v)
        else:
            params.append(Var("?%d" % len(params), [], 0, [], None, "param", -1, ptoks[0].line if ptoks else 0))
    return params


def parse_file(lx, path, unit, scope, funcs, unparsed_ranges):
    """File scope: functions, globals, structs, typedefs, export names."""
    toks = lx.toks
    n = len(toks)
    i = 0
    stmt_start = 0
    pending_struct = None
    anon = [0]
    while i < n:
        t = toks[i]
        if t.text == "{":
            prev = toks[i - 1] if i > 0 else None
            if prev is not None and prev.kind == "str" and i >= 2 and toks[i - 2].text == "extern":
                i += 1
                stmt_start = i
                continue
            if (i >= 2 and toks[i - 2].text == "namespace") or (prev is not None and prev.text == "namespace"):
                i += 1
                stmt_start = i
                continue
            j = match_paren(toks, i, "{", "}")
            if j < 0:
                raise ParseError("%s:%d: unbalanced braces" % (path, t.line))
            k = i - 1
            while k >= 0 and toks[k].kind == "id" and toks[k].text in ("const", "override", "noexcept"):
                k -= 1
            if k >= 0 and toks[k].text == ")":
                m = match_paren_back(toks, k)
                if m <= 0 or toks[m - 1].kind != "id" or toks[m - 1].text in STATEMENT_KEYWORDS:
                    unparsed_ranges.append((toks[i].line, toks[j].line, "block at file scope"))
                    i = j + 1
                    stmt_start = i
                    continue
                name = toks[m - 1].text
                head = toks[stmt_start:m - 1]
                f = Func(path, unit, name, head, parse_params(toks[m + 1:k]), toks[i + 1:j],
                         toks[m - 1].line, toks[j].line)
                if any(x.text in ("DLLEXPORT", "dllexport") for x in head):
                    scope.exports.add(name)
                funcs.append(f)
                i = j + 1
                stmt_start = i
                continue
            if prev is not None and prev.text in ("=", ",", "{"):
                i = j + 1                              # initializer list
                continue
            head = [x.text for x in toks[stmt_start:i]]
            if any(x in ("struct", "class", "union") for x in head):
                kw = max(idx for idx, x in enumerate(head) if x in ("struct", "class", "union"))
                sname = head[kw + 1] if kw + 1 < len(head) else None
                if not sname or not re.match(r"[A-Za-z_]\w*$", sname):
                    anon[0] += 1
                    sname = "__anon_%s_%d" % (os.path.basename(path), anon[0])
                members = parse_members(toks[i + 1:j])
                old = scope.structs.get(sname)
                if old is not None and [(k, [norm(expr_text(d)) for d in v.dims]) for k, v in old.items()] != \
                        [(k, [norm(expr_text(d)) for d in v.dims]) for k, v in members.items()]:
                    scope.conflicts.append("struct %s defined twice with different members" % sname)
                scope.structs[sname] = members
                pending_struct = sname
            i = j + 1
            continue
        if t.text == "}":
            stmt_start = i + 1
            i += 1
            continue
        if t.text == ";":
            stmt = toks[stmt_start:i]
            file_statement(stmt, scope, pending_struct)
            pending_struct = None
            stmt_start = i + 1
        i += 1


def match_paren_back(toks, k):
    d, m = 0, k
    while m >= 0:
        if toks[m].text == ")":
            d += 1
        elif toks[m].text == "(":
            d -= 1
            if d == 0:
                return m
        m -= 1
    return -1


def parse_members(toks):
    members = OrderedDict()
    cur, d = [], 0
    for t in toks:
        if t.text in ("(", "{", "["):
            d += 1
        elif t.text in (")", "}", "]"):
            d -= 1
        if t.text == ";" and d == 0:
            if cur and not any(x.text == "(" for x in cur):
                for v in parse_decl(cur, "member"):
                    members[v.name] = v
            cur = []
        else:
            cur.append(t)
    return members


def file_statement(stmt, scope, pending_struct):
    if not stmt:
        return
    texts = [x.text for x in stmt]
    if "DLLEXPORT" in texts or "dllexport" in texts:
        # prototype: name before the first top-level '('
        for k, x in enumerate(stmt):
            if x.text == "(" and k > 0 and stmt[k - 1].kind == "id":
                scope.exports.add(stmt[k - 1].text)
                break
        return
    if pending_struct is not None:
        # struct X {...} [aliases / variables];  -- the body was consumed: rebuild "struct NAME rest"
        try:
            kw = max(k for k, x in enumerate(texts) if x in ("struct", "class", "union"))
        except ValueError:
            kw = None
        rest = stmt[kw + 1:] if kw is not None else []
        if rest and rest[0].kind == "id" and rest[0].text == pending_struct:
            rest = rest[1:]
        if texts and texts[0] == "typedef":
            for part in split_args(rest):
                ptr = sum(1 for x in part if x.text == "*")
                ids = [x for x in part if x.kind == "id"]
                if ids:
                    scope.typedefs[ids[-1].text] = (pending_struct, ptr)
        else:
            fake = [Tok("id", pending_struct, stmt[0].line)] + list(rest)
            for v in parse_decl(fake, "global"):
                add_global(scope, v)
        return
    if texts[0] == "typedef":
        body = [x for x in stmt[1:] if x.text not in ("struct", "class", "union", "const")]
        if "(" in texts:
            return
        parts = split_args(body)
        if not parts or not parts[0]:
            return
        base = parts[0][0].text
        for pi, part in enumerate(parts):
            ids = [x for x in part if x.kind == "id"]
            if not ids:
                continue
            ptr = sum(1 for x in part if x.text == "*")
            alias = ids[-1].text
            if alias != base:
                scope.typedefs[alias] = (base, ptr)
        return
    for v in parse_decl(stmt, "global"):
        add_global(scope, v)


def add_global(scope, v):
    """A definition (initializer or non-extern) wins over an extern declaration."""
    old = scope.globals.get(v.name)
    if old is not None:
        d0 = [norm(expr_text(d)) for d in old.dims]
        d1 = [norm(expr_text(d)) for d in v.dims]
        if d0 and d1 and d0 != d1:
            scope.conflicts.append("global %s: [%s] vs [%s]" % (v.name, "][".join(d0), "][".join(d1)))
            if (old.init is not None or not old.extern) and v.extern:
                return
    if old is not None and (old.init is not None or not old.extern) and v.extern and v.init is None:
        return
    scope.globals[v.name] = v


# ---------------------------------------------------------------------------
# Function bodies: statement structure, declarations, calls, assignments
# ---------------------------------------------------------------------------

class Entry:
    __slots__ = ("start", "end", "kind", "block", "head_end", "word")

    def __init__(self, start, end, kind, block, head_end=None, word=None):
        self.start, self.end, self.kind, self.block = start, end, kind, block
        self.head_end, self.word = head_end, word


class Call:
    __slots__ = ("name", "args", "i0", "i1", "line", "method")

    def __init__(self, name, args, i0, i1, line, method):
        self.name, self.args, self.i0, self.i1, self.line, self.method = name, args, i0, i1, line, method


def walk_body(f):
    body = f.body
    n = len(body)
    cond = [0] * n
    loop = [0] * n
    owner = [None] * n
    blocks = defaultdict(list)
    for_inits = []
    loop_ranges = []
    counter = [0]

    def new_block():
        counter[0] += 1
        return counter[0]

    def flag(a, b, c, l, e):
        for k in range(a, min(b, n - 1) + 1):
            cond[k], loop[k], owner[k] = c, l, e

    def stmt(i, end, c, l, blk):
        t = body[i].text
        if t == "{":
            j = match_paren(body, i, "{", "}")
            if j < 0 or j >= end:
                raise ParseError("%s:%d: unbalanced braces" % (f.path, body[i].line))
            e = Entry(i, j, "control", blk, i, "{")
            blocks[blk].append(e)
            seq(i + 1, j, c, l, new_block())
            return j
        if t in ("if", "switch", "while", "for") and i + 1 < end and body[i + 1].text == "(":
            p = match_paren(body, i + 1)
            if p < 0 or p >= end:
                raise ParseError("%s:%d: unbalanced parentheses" % (f.path, body[i].line))
            loopy = t in ("while", "for")
            e = Entry(i, p, "control", blk, p, t)
            flag(i, p, c + (1 if loopy else 0), l + (1 if loopy else 0), e)
            if t == "for":
                semi = i + 2
                while semi < p and body[semi].text != ";":
                    semi += 1
                for_inits.append((i + 2, semi))
            if p + 1 >= end:
                raise ParseError("%s:%d: statement without body" % (f.path, body[i].line))
            j = stmt(p + 1, end, c + 1, l + (1 if loopy else 0), new_block())
            if t == "if" and j + 1 < end and body[j + 1].text == "else":
                flag(j + 1, j + 1, c, l, e)
                j = stmt(j + 2, end, c + 1, l, new_block())
            e.end = j
            if loopy:
                loop_ranges.append((i, j))
            blocks[blk].append(e)
            return j
        if t == "do":
            e = Entry(i, i, "control", blk, i, "do")
            j = stmt(i + 1, end, c + 1, l + 1, new_block())
            if j + 2 < end and body[j + 1].text == "while" and body[j + 2].text == "(":
                p = match_paren(body, j + 2)
                flag(j + 1, p + 1, c + 1, l + 1, e)
                j = p + 1
            e.end = j
            loop_ranges.append((i, j))
            blocks[blk].append(e)
            return j
        if t in ("try", "__try"):
            e = Entry(i, i, "control", blk, i, "try")
            flag(i, i, c, l, e)
            j = stmt(i + 1, end, c, l, new_block())
            while j + 1 < end and body[j + 1].text in ("catch", "__except", "__finally"):
                k = j + 2
                if k < end and body[k].text == "(":
                    k = match_paren(body, k) + 1
                j = stmt(k, end, c + 1, l, new_block())
            e.end = j
            blocks[blk].append(e)
            return j
        if t in ("case", "default"):
            k = i
            while k < end and body[k].text != ":":
                k += 1
            e = Entry(i, k, "label", blk)
            flag(i, k, c, l, e)
            blocks[blk].append(e)
            return k
        if body[i].kind == "id" and i + 1 < end and body[i + 1].text == ":" and t not in ("public", "private"):
            e = Entry(i, i + 1, "label", blk)
            flag(i, i + 1, c, l, e)
            blocks[blk].append(e)
            return i + 1
        j, d = i, 0
        while j < end:
            x = body[j].text
            if x in ("(", "[", "{"):
                d += 1
            elif x in (")", "]", "}"):
                d -= 1
                if d < 0:
                    raise ParseError("%s:%d: unbalanced statement" % (f.path, body[j].line))
            elif x == ";" and d == 0:
                break
            j += 1
        j = min(j, end - 1)
        e = Entry(i, j, "simple", blk)
        flag(i, j, c, l, e)
        blocks[blk].append(e)
        return j

    def seq(i, end, c, l, blk):
        while i < end:
            i = stmt(i, end, c, l, blk) + 1

    seq(0, n, 0, 0, new_block())
    f.cond, f.loop, f.owner, f.blocks, f.for_inits = cond, loop, owner, blocks, for_inits
    f.loop_ranges = loop_ranges


def analyse_body(f):
    walk_body(f)
    body = f.body
    n = len(body)
    f.locals = defaultdict(list)
    for blk in f.blocks.values():
        for e in blk:
            if e.kind == "simple":
                for v in parse_decl(body[e.start:e.end], "local", e.start):
                    f.locals[v.name].append(v)
    for a, b in f.for_inits:
        for v in parse_decl(body[a:b], "local", a):
            f.locals[v.name].append(v)
    f.calls = []
    for i, t in enumerate(body):
        if t.kind == "id" and i + 1 < n and body[i + 1].text == "(" and t.text not in STATEMENT_KEYWORDS:
            j = match_paren(body, i + 1)
            if j < 0:
                raise ParseError("%s:%d: unbalanced parentheses" % (f.path, t.line))
            method = i > 0 and body[i - 1].text in ("->", ".", "::")
            args = split_args(body[i + 2:j])
            if len(args) == 1 and not args[0]:
                args = []
            f.calls.append(Call(t.text, args, i, j, t.line, method))
    # assignments: plain "x = rhs" (pointer aliases) and element stores "x[k] = v" / "*p = v"
    f.assigns = defaultdict(list)
    f.elem_stores = []
    for i, t in enumerate(body):
        if t.text != "=" or i == 0:
            continue
        k = i - 1
        elem = False
        if body[k].text == "]":
            d = 0
            while k >= 0:
                if body[k].text == "]":
                    d += 1
                elif body[k].text == "[":
                    d -= 1
                    if d == 0:
                        break
                k -= 1
            k -= 1
            elem = True
        if k < 0 or body[k].kind != "id":
            continue
        end_chain = k
        while k - 2 >= 0 and body[k - 1].text in ("->", ".") and body[k - 2].kind == "id":
            k -= 2
        chain = "".join(x.text for x in body[k:end_chain + 1])
        d, e = 0, i + 1
        while e < n:
            x = body[e].text
            if x in ("(", "[", "{"):
                d += 1
            elif x in (")", "]", "}"):
                if d == 0:
                    break
                d -= 1
            elif x in (";", ",") and d == 0:
                break
            e += 1
        rhs = body[i + 1:e]
        is_decl = k > 0 and (body[k - 1].kind == "id" and body[k - 1].text not in STATEMENT_KEYWORDS
                             or body[k - 1].text == "*" and k > 1 and body[k - 2].kind == "id"
                             and body[k - 2].text not in STATEMENT_KEYWORDS)
        deref = k > 0 and body[k - 1].text == "*" and not is_decl
        if elem and not is_decl:
            f.elem_stores.append((k, chain, rhs))
        elif deref:
            f.elem_stores.append((k, chain, rhs))
        elif not elem:
            f.assigns[chain].append((i, rhs))


# ---------------------------------------------------------------------------
# Analysis context
# ---------------------------------------------------------------------------

class Ctx:
    def __init__(self, funcs, scopes, files):
        self.funcs = funcs
        self.scopes = scopes
        self.files = files
        self.by_name = defaultdict(list)
        for f in funcs:
            self.by_name[f.name].append(f)
        self.memo = {}
        self.busy = set()
        self.str_consts = {}
        for sc in scopes.values():
            for name, v in sc.globals.items():
                if v.init and v.dims is not None and is_char_var(v) and len(v.init) >= 1 and \
                        all(x.kind == "str" for x in v.init):
                    self.str_consts.setdefault(name, "".join(x.value for x in v.init))
        self.derived_formats = {}

    def scope(self, f):
        return self.scopes[f.unit]

    def callers(self, f):
        out = []
        for g in self.funcs:
            if f.unit != "Shared" and g.unit != f.unit and g.unit != "Shared":
                continue
            for c in g.calls:
                if c.name == f.name and not c.method:
                    out.append((g, c))
        return out

    def callee(self, f, name):
        cs = self.by_name.get(name)
        if not cs:
            return None
        for g in cs:
            if g.unit == f.unit:
                return g
        for g in cs:
            if g.unit == "Shared":
                return g
        return None


def is_char_var(v):
    return any(w in CHAR_TYPES for w in v.type_words)


def resolve_type(scope, words, ptr):
    """Struct name and extra pointer level for a type word list."""
    for w in reversed(words):
        seen = 0
        name = w
        extra = 0
        while name in scope.typedefs and seen < 8:
            name, p = scope.typedefs[name]
            extra += p
            seen += 1
        if name in scope.structs:
            return name, ptr + extra
    return None, ptr


def eval_int(ctx, scope, toks, f=None, depth=0):
    if depth > 10 or not toks:
        return None
    parts = []
    i = 0
    n = len(toks)
    while i < n:
        t = toks[i]
        if t.kind == "num":
            v = parse_num(t.text)
            if v is None:
                return None
            parts.append(str(v))
        elif t.kind == "chr":
            if t.value is None:
                return None
            parts.append(str(t.value))
        elif t.text == "sizeof":
            if i + 1 < n and toks[i + 1].text == "(":
                j = match_paren(toks, i + 1)
                inner = toks[i + 2:j]
            else:
                j = i + 1
                inner = toks[i + 1:i + 2]
            v = sizeof_expr(ctx, scope, inner, f)
            if v is None:
                return None
            parts.append(str(v))
            i = j + 1
            continue
        elif t.text == "(" and i + 2 < n:
            j = match_paren(toks, i)
            inner = toks[i + 1:j]
            if j > 0 and inner and all(x.kind == "id" or x.text == "*" for x in inner) and \
                    any(x.text in ELEM_SIZES or x.text in ("size_t", "unsigned", "signed") for x in inner):
                i = j + 1                     # cast
                continue
            parts.append("(")
        elif t.text in ("+", "-", "*", "%", ")"):
            parts.append(t.text)
        elif t.text == "/":
            parts.append("//")
        elif t.kind == "id" and t.text in scope.macros:
            sub = scope.macro_toks(t.text)
            v = eval_int(ctx, scope, sub, f, depth + 1) if sub else None
            if v is None:
                return None
            parts.append("(%d)" % v)
        else:
            return None
        i += 1
    s = " ".join(parts)
    if not re.fullmatch(r"[\d\s+\-*/%()]+", s):
        return None
    try:
        v = eval(s, {"__builtins__": {}}, {})      # digits and arithmetic operators only
    except Exception:
        return None
    return v if isinstance(v, int) else None


def sizeof_expr(ctx, scope, toks, f):
    toks = strip_casts(toks) if toks and toks[0].text == "(" and len(toks) > 1 else toks
    if len(toks) == 1 and toks[0].kind == "str":
        return len(toks[0].value) + 1
    if toks and all(x.kind == "id" for x in toks) and toks[-1].text in ELEM_SIZES and \
            (f is None or toks[-1].text not in f.locals):
        return ELEM_SIZES[toks[-1].text]
    if toks and toks[0].kind == "id" and toks[0].text in ("struct",) and len(toks) == 2:
        return None
    if f is not None:
        ref = resolve_ref(ctx, f, toks, role="dest", for_sizeof=True)
        if ref.kind in ARRAY_KINDS and ref.size is not None and ref.offset is None:
            return ref.size
    return None


def dims_size(ctx, scope, dims, init, f=None):
    total = 1
    for k, d in enumerate(dims):
        if not d:
            if k == 0 and init:
                vals = [x for x in init if x.kind == "str"]
                if vals and all(x.kind == "str" for x in init):
                    v = len("".join(x.value for x in vals)) + 1
                elif init and init[0].text == "{":
                    v = len(split_args(init[1:-1]))
                else:
                    return None
            else:
                return None
        else:
            v = eval_int(ctx, scope, d, f)
        if v is None:
            return None
        total *= v
    return total


def elem_size(words):
    for w in words:
        if w in ELEM_SIZES:
            return ELEM_SIZES[w]
    return None


# ---------------------------------------------------------------------------
# Buffer references (destinations, and sources that are buffers)
# ---------------------------------------------------------------------------

ARRAY_KINDS = ("local-array", "static-array", "global-array", "member-array", "param-member-array")


class Ref:
    def __init__(self, kind, size=None, key=None, offset=None, detail="", var=None, param=None, base=None):
        self.kind, self.size, self.key, self.offset = kind, size, key, offset
        self.detail, self.var, self.param, self.base = detail, var, param, base


def pick_local(f, name, role):
    vs = f.locals.get(name)
    if not vs:
        return None
    return vs


def resolve_ref(ctx, f, toks, role="dest", depth=0, for_sizeof=False):
    """Resolve a buffer expression. offset: None, int k, 'strlen' (append) or 'unknown'."""
    scope = ctx.scope(f)
    t = strip_casts(toks)
    if not t:
        return Ref("unknown", detail="empty")
    if depth > 6:
        return Ref("unknown", detail="alias depth")
    # A + B
    pi = top_level_split(t, "+")
    if pi > 0:
        base = resolve_ref(ctx, f, t[:pi], role, depth + 1)
        rhs = t[pi + 1:]
        if len(rhs) >= 3 and rhs[0].text in ("strlen", "lstrlen", "lstrlenA") and rhs[1].text == "(" and \
                match_paren(rhs, 1) == len(rhs) - 1 and norm(expr_text(rhs[2:-1])) == norm(expr_text(t[:pi])):
            base.offset = "strlen"
            return base
        k = eval_int(ctx, scope, rhs, f)
        base.offset = k if k is not None else "unknown"
        return base
    # &X[k]
    if t[0].text == "&":
        inner = t[1:]
        if inner and inner[-1].text == "]":
            lb = len(inner) - 1
            d = 0
            while lb >= 0:
                if inner[lb].text == "]":
                    d += 1
                elif inner[lb].text == "[":
                    d -= 1
                    if d == 0:
                        break
                lb -= 1
            base = resolve_ref(ctx, f, inner[:lb], role, depth + 1)
            k = eval_int(ctx, scope, inner[lb + 1:-1], f)
            base.offset = k if k is not None else "unknown"
            return base
        return Ref("unknown", detail="address-of")
    if t[0].kind != "id":
        return Ref("unknown", detail="expression")
    if len(t) > 1 and t[1].text == "(":
        name = t[0].text
        if name in PASS_THROUGH and match_paren(t, 1) == len(t) - 1:
            args = split_args(t[2:-1])
            base = resolve_ref(ctx, f, args[0], role, depth + 1) if args and args[0] else Ref("unknown")
            if base.offset is None:
                base.offset = "unknown" if role == "dest" else None
            return base
        return Ref("unknown", detail="call %s()" % name)
    # chain: id ( -> id | . id | [ expr ] )*
    name = t[0].text
    var = None
    base_kind = None
    lv = pick_local(f, name, role)
    if lv:
        sizes = [(v, dims_size(ctx, scope, v.dims, v.init, f)) for v in lv]
        if role == "dest":
            var = min(sizes, key=lambda x: (x[1] is None, x[1] or 0))[0]
        else:
            var = max(sizes, key=lambda x: (x[1] is not None, x[1] or 0))[0]
        base_kind = "static" if var.static else "local"
    elif name in f.param_by_name:
        var = f.param_by_name[name][1]
        base_kind = "param"
    elif name in scope.globals:
        var = scope.globals[name]
        base_kind = "global"
    else:
        return Ref("unknown", detail="unresolved name %s" % name)
    words, ptr, dims = var.type_words, var.ptr, list(var.dims)
    init = var.init
    chain = [name]
    i = 1
    member_path = False
    indexed_ptr = False
    while i < len(t):
        x = t[i].text
        if x == "[":
            j = match_paren(t, i, "[", "]")
            if j < 0:
                return Ref("unknown", detail="bad index")
            if dims:
                dims = dims[1:]
                init = None
            elif ptr > 0:
                ptr -= 1
                indexed_ptr = True
            else:
                return Ref("unknown", detail="index of non-array")
            chain.append(expr_text(t[i:j + 1]))
            i = j + 1
            continue
        if x in ("->", ".") and i + 1 < len(t) and t[i + 1].kind == "id":
            if x == "->":
                if dims:
                    dims = dims[1:]
                elif ptr > 0:
                    ptr -= 1
                else:
                    return Ref("unknown", detail="-> on non-pointer")
            sname, p2 = resolve_type(scope, words, ptr)
            if sname is None:
                return Ref("unknown", detail="member of unknown type %s" % " ".join(words))
            mem = scope.structs[sname].get(t[i + 1].text)
            if mem is None:
                return Ref("unknown", detail="unknown member %s.%s" % (sname, t[i + 1].text))
            words, ptr, dims, init = mem.type_words, mem.ptr, list(mem.dims), None
            ptr += (p2 - ptr) if False else 0
            chain.append(x + t[i + 1].text)
            member_path = True
            i += 2
            continue
        return Ref("unknown", detail="unparsed expression")
    key = "".join(chain)
    if dims and ptr == 0:
        if not (set(words) & CHAR_TYPES) and role != "mem":
            es = elem_size(words)
            size = dims_size(ctx, scope, dims, init, f)
            if es is None or size is None:
                return Ref("unknown", detail="non-char array %s" % key)
            return Ref("global-array" if base_kind == "global" else "local-array", size * es, key, None,
                       "non-char array", var)
        size = dims_size(ctx, scope, dims, init, f)
        es = elem_size(words) or 1
        if size is not None:
            size *= es
        if member_path:
            kind = "param-member-array" if base_kind == "param" else "member-array"
        elif base_kind == "global":
            kind = "global-array"
        elif base_kind == "static":
            kind = "static-array"
        else:
            kind = "local-array"
        if size is None:
            return Ref("unknown", None, key, None, "array size not resolved: %s" % key, var)
        return Ref(kind, size, key, None, "", var, param=name if base_kind == "param" else None)
    if set(words) & HEAP_TYPES and ptr == 0:
        return Ref("heap", None, key, None, "CString / string", var)
    if ptr >= 1 and not member_path and not indexed_ptr:
        if base_kind == "param":
            return Ref("export-param" if f.export else "helper-param", None, key, None, "", var, param=name)
        if base_kind in ("local", "static"):
            if for_sizeof:
                return Ref("unknown", None, key, None, "sizeof of a pointer %s" % key, var)
            return resolve_alias(ctx, f, name, role, depth)
        return Ref("unknown", None, key, None, "global pointer %s" % key, var)
    if ptr >= 1 and member_path:
        return Ref("unknown", None, key, None, "pointer member %s" % key, var)
    return Ref("unknown", None, key, None, "not a char buffer: %s" % key, var)


def resolve_alias(ctx, f, name, role, depth):
    """A local pointer: the buffers it is assigned from (declaration init and assignments)."""
    rhss = []
    for v in f.locals.get(name, []):
        if v.init:
            rhss.append(v.init)
    for _, rhs in f.assigns.get(name, []):
        rhss.append(rhs)
    if not rhss:
        return Ref("unknown", detail="pointer %s never assigned" % name)
    refs = []
    for rhs in rhss:
        r = strip_casts(rhs)
        if r and r[0].text in ("malloc", "calloc", "new", "realloc", "_strdup", "strdup", "HeapAlloc",
                               "LocalAlloc", "GlobalAlloc", "operator"):
            refs.append(Ref("heap", detail="heap memory (%s)" % r[0].text))
            continue
        refs.append(resolve_ref(ctx, f, rhs, role, depth + 1))
    if any(r.kind == "heap" for r in refs):
        return Ref("heap", detail="pointer %s to heap memory" % name)
    if all(r.kind in ARRAY_KINDS and r.size is not None for r in refs):
        best = min(refs, key=lambda r: r.size - (r.offset if isinstance(r.offset, int) else 0)) \
            if role == "dest" else max(refs, key=lambda r: r.size)
        out = Ref(best.kind, best.size, best.key, best.offset, "alias %s -> %s" % (name, best.key), best.var)
        if any(r.offset not in (None, 0) for r in refs):
            out.offset = "unknown" if role == "dest" else None
        return out
    bad = next(r for r in refs if not (r.kind in ARRAY_KINDS and r.size is not None))
    return Ref(bad.kind if bad.kind != "unknown" else "unknown", None, None, None,
               "pointer %s from %s" % (name, bad.detail or bad.kind), param=bad.param)


# ---------------------------------------------------------------------------
# Events (writes to a buffer inside a function) and buffer length bounds
# ---------------------------------------------------------------------------

class Event:
    __slots__ = ("pos", "kind", "call", "spec", "dom", "loop", "ref", "bound_fn", "_bound")

    def __init__(self, pos, kind, dom, loop, call=None, spec=None, ref=None, bound_fn=None):
        self.pos, self.kind, self.dom, self.loop = pos, kind, dom, loop
        self.call, self.spec, self.ref, self.bound_fn, self._bound = call, spec, ref, bound_fn, "unset"


def head_ok(f, i0):
    """The call at i0 runs whenever its statement runs: statement is the call, an assignment of it,
    or the condition 'if ([!] call ...'."""
    e = f.owner[i0]
    if e is None:
        return False
    head = [x.text for x in f.body[e.start:i0]]
    if e.kind == "simple":
        if not head or head == ["return"]:
            return True
        if head[-1] == "=" and all(re.match(r"[A-Za-z_]\w*$", x) or x in ("->", ".", "*") for x in head[:-1]):
            return True
        return False
    if e.kind == "control" and e.word == "if":
        return head in (["if", "("], ["if", "(", "!"], ["if", "(", "!", "("])
    return False


def dominating(f, i0):
    return f.cond[i0] == 0 and f.loop[i0] == 0 and head_ok(f, i0)


def build_events(ctx, f):
    f.events = defaultdict(list)
    f.writer_calls = []
    for c in f.calls:
        if c.method:
            continue
        spec = WRITERS.get(c.name)
        if spec is not None:
            f.writer_calls.append(c)
            if not c.args:
                continue
            ref = resolve_ref(ctx, f, c.args[0], "dest")
            if ref.key is None:
                continue
            kind = spec["kind"]
            if ref.offset == "strlen" or kind in ("cat", "ncat", "bcat"):
                ek = "cat"
            elif ref.offset not in (None, 0):
                ek = "unknown"
            else:
                ek = "reset"
            f.events[ref.key].append(Event(c.i0, ek, dominating(f, c.i0), f.loop[c.i0], c, spec, ref))
            continue
        if c.name in ZERO_CALLS and c.args:
            ref = resolve_ref(ctx, f, c.args[0], "dest")
            if ref.key and ref.offset in (None, 0) and (c.name != "memset" or
                                                       (len(c.args) > 1 and is_zero_value(c.args[1]))):
                f.events[ref.key].append(Event(c.i0, "zero", dominating(f, c.i0), f.loop[c.i0], c))
            continue
        if c.name in READONLY_CALLS or READONLY_PATTERN.search(c.name) or c.name in PASS_THROUGH:
            continue
        callee = ctx.callee(f, c.name)
        for ai, a in enumerate(c.args):
            ref = resolve_ref(ctx, f, a, "dest")
            if ref.key is None or ref.kind not in ARRAY_KINDS + ("export-param", "helper-param"):
                continue
            if callee is not None and not param_written(ctx, callee, ai):
                continue
            f.events[ref.key].append(Event(c.i0, "unknown", False, f.loop[c.i0], c))
    for pos, chain, rhs in f.elem_stores:
        if is_zero_value(rhs):
            continue                     # storing NUL never lengthens a string
        ref = resolve_ref(ctx, f, f.body[pos:pos + 1], "dest")
        key = ref.key or chain
        f.events[key].append(Event(pos, "unknown", False, f.loop[pos]))
    for evs in f.events.values():
        evs.sort(key=lambda e: e.pos)


def param_written(ctx, g, idx, seen=None):
    """Does in-tree function g write (or pass on for writing) its parameter idx?"""
    if idx >= len(g.params):
        return True                       # varargs: be conservative
    key = ("pw", g.path, g.name, idx)
    if key in ctx.memo:
        return ctx.memo[key]
    seen = seen or set()
    if key in seen:
        return False
    seen.add(key)
    pname = g.params[idx].name
    res = False
    for c in g.calls:
        if c.method:
            continue
        if c.name in WRITERS:
            if c.args and strip_casts(c.args[0]) and strip_casts(c.args[0])[0].text == pname:
                res = True
                break
            continue
        if c.name in READONLY_CALLS or READONLY_PATTERN.search(c.name) or c.name in PASS_THROUGH:
            continue
        for ai, a in enumerate(c.args):
            st = strip_casts(a)
            if st and st[0].text == pname:
                cal = ctx.callee(g, c.name)
                if cal is None or param_written(ctx, cal, ai, seen):
                    res = True
                    break
        if res:
            break
    if not res:
        for pos, chain, rhs in g.elem_stores:
            if chain.split("->")[0].split(".")[0] == pname and not is_zero_value(rhs):
                res = True
                break
    ctx.memo[key] = res
    return res


def event_bound(ctx, f, ev):
    if ev._bound != "unset":
        return ev._bound
    ev._bound = None
    b = None
    if ev.kind == "zero":
        b = 0
    elif ev.kind == "decl":
        b = ev.bound_fn()
    elif ev.kind in ("reset", "cat"):
        b = write_content_bound(ctx, f, ev)
    ev._bound = b
    return b


def write_content_bound(ctx, f, ev):
    """Length the write leaves (reset) or adds (cat), or None."""
    spec, c, ref = ev.spec, ev.call, ev.ref
    kind = spec["kind"]
    size = ref.size if ref is not None else None
    if kind in ("copy", "cat"):
        return source_info(ctx, f, c.args[spec["src"]], c.i0).bound if len(c.args) > spec["src"] else None
    if kind in ("fmt",):
        fb = format_info(ctx, f, c, spec)
        return fb["bound"]
    if kind in ("bcopy", "bcat", "bfmt", "bvfmt"):
        b = None
        if kind in ("bcopy", "bcat") and len(c.args) > spec["src"]:
            b = source_info(ctx, f, c.args[spec["src"]], c.i0).bound
        elif kind == "bfmt":
            b = format_info(ctx, f, c, spec)["bound"]
        if cap_ok(ctx, f, c, spec, ref)[0] and size is not None:
            return min(b, size - 1) if b is not None else (size - 1 if kind != "bcat" else None)
        return b
    if kind in ("ncopy", "mem", "ncopy-trunc", "ncat"):
        n = eval_int(ctx, ctx.scope(f), c.args[2], f) if len(c.args) > 2 else None
        sb = source_info(ctx, f, c.args[1], c.i0).bound if len(c.args) > 1 else None
        if n is None:
            return None
        if kind == "ncopy-trunc":
            return min(n - 1, sb) if sb is not None else n - 1
        if kind == "ncat":
            return min(n, sb) if sb is not None else n
        if terminated(ctx, f, c, n, ref, sb)[0]:
            return min(n, sb) if sb is not None else n
        return None
    return None


def decl_event(ctx, f, key, before):
    """The declaration of a local array as the initial state (or None for non-locals)."""
    name = key
    vs = f.locals.get(name)
    if not vs:
        return None
    cands = [v for v in vs if v.pos <= before]
    if not cands:
        return None
    v = max(cands, key=lambda v: v.pos)
    if v.static or v.ptr:
        return None
    ev = Event(v.pos, "decl", True, 0)
    ev.bound_fn = lambda v=v: init_length(v)
    ev._bound = "unset"
    return ev


def init_length(v):
    """Length of the string a local array holds after its initializer, or None (uninitialised)."""
    if v.init is None:
        return None
    if all(x.kind == "str" for x in v.init) and v.init:
        s = "".join(x.value for x in v.init)
        return len(s.split("\0")[0])
    if v.init and v.init[0].text == "{":
        inner = v.init[1:-1]
        if not inner or all(is_zero_value(a) for a in split_args(inner)):
            return 0
        return None
    return None


def content_bound(ctx, f, key, pos, loop_here=False):
    """Upper bound of strlen(buffer key) just before token pos in f, or None."""
    mk = ("cb", f.path, f.name, key, pos)
    if mk in ctx.memo:
        return ctx.memo[mk]
    if mk in ctx.busy:
        return None
    ctx.busy.add(mk)
    try:
        res = _content_bound(ctx, f, key, pos, loop_here)
    finally:
        ctx.busy.discard(mk)
    ctx.memo[mk] = res
    return res


def _content_bound(ctx, f, key, pos, loop_here):
    if len(f.locals.get(key, [])) > 1:
        return None                       # shadowed / redeclared name: which buffer is meant is unclear
    evs = [e for e in f.events.get(key, []) if e.pos < pos]
    # inside a loop, a write later in the loop body runs before the next iteration's read
    for a, b in f.loop_ranges:
        if a <= pos <= b:
            evs += [e for e in f.events.get(key, []) if pos <= e.pos <= b and e not in evs]
    d0 = decl_event(ctx, f, key, pos)
    seq = ([d0] if d0 else []) + evs
    seq.sort(key=lambda e: e.pos)
    dom_idx = None
    for k in range(len(seq) - 1, -1, -1):
        if seq[k].kind in ("reset", "zero", "decl") and seq[k].dom:
            dom_idx = k
            break
    if dom_idx is None:
        starts = [None] + [k for k, e in enumerate(seq) if e.kind in ("reset", "zero", "unknown", "decl")]
    else:
        starts = [dom_idx] + [k for k in range(dom_idx + 1, len(seq)) if seq[k].kind in ("reset", "zero", "unknown")]
    best = 0
    for s in starts:
        if s is None:
            return None                   # value on entry to the function is unknown
        b = event_bound(ctx, f, seq[s]) if seq[s].kind != "unknown" else None
        if b is None:
            return None
        for e in seq[s + 1:]:
            if e.kind != "cat":
                continue
            if e.loop:
                return None
            cb = event_bound(ctx, f, e)
            if cb is None:
                return None
            b += cb
        best = max(best, b)
    return best


def writes_before(f, key, pos):
    return [e for e in f.events.get(key, []) if e.pos < pos]


# ---------------------------------------------------------------------------
# Sources
# ---------------------------------------------------------------------------

class Src:
    def __init__(self, kind, bound, detail=""):
        self.kind, self.bound, self.detail = kind, bound, detail


UNBOUNDED_ORDER = ["export-param", "export-member", "db-column", "helper-param", "unknown", "format"]


def literal_value(ctx, f, toks):
    if not toks:
        return None
    t = toks
    if len(t) >= 3 and t[0].text in ("_T", "TEXT") and t[1].text == "(" and t[-1].text == ")":
        t = t[2:-1]
    scope = ctx.scope(f)
    parts = []
    for x in t:
        if x.kind == "str":
            parts.append(x.value)
        elif x.kind == "id" and x.text in scope.macros:
            sub = scope.macro_toks(x.text)
            v = literal_value(ctx, f, sub) if sub and all(y.kind in ("str", "id") for y in sub) else None
            if v is None:
                return None
            parts.append(v)
        elif x.kind == "id" and len(t) == 1 and x.text in ctx.str_consts and x.text not in f.locals \
                and x.text not in f.param_by_name:
            parts.append(ctx.str_consts[x.text])
        else:
            return None
    return "".join(parts)


def worst(srcs):
    if any(s.bound is None for s in srcs):
        bad = [s for s in srcs if s.bound is None]
        bad.sort(key=lambda s: UNBOUNDED_ORDER.index(s.kind) if s.kind in UNBOUNDED_ORDER else 99)
        return Src(bad[0].kind, None, bad[0].detail)
    best = max(srcs, key=lambda s: s.bound)
    return Src(best.kind, best.bound, best.detail)


def source_info(ctx, f, toks, pos, depth=0):
    mk = ("src", f.path, f.name, expr_text(toks), pos)
    if mk in ctx.memo:
        return ctx.memo[mk]
    if mk in ctx.busy or depth > 10:
        return Src("unknown", None, "recursive")
    ctx.busy.add(mk)
    try:
        res = _source_info(ctx, f, toks, pos, depth)
    finally:
        ctx.busy.discard(mk)
    ctx.memo[mk] = res
    return res


def _source_info(ctx, f, toks, pos, depth):
    if not toks:
        return Src("unknown", None, "empty")
    lit = literal_value(ctx, f, toks)
    if lit is not None:
        return Src("literal", len(lit.split("\0")[0]), "literal")
    qi = top_level_split(toks, "?")
    if qi > 0:
        rest = toks[qi + 1:]
        ci = top_level_split(rest, ":")
        if ci > 0:
            return worst([source_info(ctx, f, rest[:ci], pos, depth + 1),
                          source_info(ctx, f, rest[ci + 1:], pos, depth + 1)])
    t = strip_casts(toks)
    if not t:
        return Src("unknown", None, "empty")
    lit = literal_value(ctx, f, t)
    if lit is not None:
        return Src("literal", len(lit.split("\0")[0]), "literal")
    # database values
    for i, x in enumerate(t):
        if x.kind == "id" and (x.text in DB_MARKERS or (x.text.startswith("vt") and i > 0 and t[i - 1].text in (".", "->"))):
            return Src("db-column", None, "recordset value")
        if x.kind == "id" and (i == 0 or t[i - 1].text not in (".", "->")):
            for v in f.locals.get(x.text, []):
                if set(v.type_words) & DB_TYPES:
                    return Src("db-column", None, "%s (%s)" % (x.text, " ".join(v.type_words)))
    if t[0].kind == "id" and len(t) > 1 and t[1].text == "(" and match_paren(t, 1) == len(t) - 1:
        name = t[0].text
        args = split_args(t[2:-1])
        if name == "strtok" and args and is_zero_value(args[0]):
            prev = [c for c in f.calls if c.name == "strtok" and not c.method and c.args and
                    not is_zero_value(c.args[0]) and c.i0 < pos]
            if not prev:
                return Src("unknown", None, "strtok(NULL) without a previous strtok(buffer)")
            s = source_info(ctx, f, prev[-1].args[0], pos, depth + 1)
            return Src(s.kind, s.bound, "%s via strtok(NULL) continuing line %d" % (s.detail, prev[-1].line))
        if name in PASS_THROUGH and args and args[0]:
            s = source_info(ctx, f, args[0], pos, depth + 1)
            return Src(s.kind, s.bound, "%s via %s()" % (s.detail, name))
        if name in SOURCE_FUNCS:
            return Src("call", SOURCE_FUNCS[name], "%s()" % name)
        if name in DB_TYPES:
            return Src("db-column", None, "%s(...)" % name)
        return Src("unknown", None, "call %s()" % name)
    pi = top_level_split(t, "+")
    if pi > 0:
        return source_info(ctx, f, t[:pi], pos, depth + 1)
    ref = resolve_ref(ctx, f, t, "src")
    if ref.kind in ARRAY_KINDS and ref.size is not None:
        cap = ref.size - 1
        if ref.kind == "param-member-array":
            if f.export:
                return Src("export-member", None, "%s (char[%d], caller memory, NUL not guaranteed)" % (ref.key, ref.size))
            return helper_member_source(ctx, f, ref.param, ref.key, ref.size, depth)
        kind = {"local-array": "array", "static-array": "array", "global-array": "global",
                "member-array": "member"}[ref.kind]
        if kind == "global" and ref.key.startswith("g_"):
            kind = "config"
        b = None
        base = ref.key
        if ref.kind in ("local-array", "static-array", "global-array", "member-array") and FLOW["on"]:
            b = content_bound(ctx, f, base, pos)
            if b is None and ref.kind == "local-array" and not writes_before(f, base, pos):
                v = ref.var
                if v is not None and v.init is None and v.pos <= pos:
                    return Src("unknown", None, "%s read before any write" % base)
        bound = cap if b is None else min(b, cap)
        return Src(kind, bound, "%s char[%d]" % (ref.key, ref.size))
    if ref.kind == "export-param":
        return Src("export-param", None, ref.key or expr_text(t))
    if ref.kind == "helper-param":
        return helper_param_source(ctx, f, ref.param, depth)
    if ref.kind == "heap":
        return Src("unknown", None, "heap: %s" % ref.detail)
    # pointer aliases: trace assignments
    if t[0].kind == "id" and len(t) == 1 and t[0].text in f.locals:
        rhss = [v.init for v in f.locals[t[0].text] if v.init] + [r for _, r in f.assigns.get(t[0].text, [])]
        if rhss:
            return worst([source_info(ctx, f, r, pos, depth + 1) for r in rhss])
    if ref.kind == "unknown" and ref.param:
        return helper_param_source(ctx, f, ref.param, depth) if not f.export else \
            Src("export-param", None, ref.param)
    return Src("unknown", None, ref.detail or expr_text(t))


def helper_param_source(ctx, f, pname, depth):
    idx = f.param_by_name[pname][0]
    callers = ctx.callers(f)
    if not callers:
        return Src("helper-param", None, "%s of %s (no in-tree callers)" % (pname, f.name))
    srcs = []
    for g, c in callers:
        if idx >= len(c.args):
            srcs.append(Src("unknown", None, "missing argument"))
            continue
        # evaluated just after the call: a buffer the callee fills (in/out) counts as written
        s = source_info(ctx, g, c.args[idx], c.i1 + 1, depth + 1)
        srcs.append(Src(s.kind, s.bound, "%s via %s:%d" % (s.detail, g.file, c.line)))
    return worst(srcs)


def helper_member_source(ctx, f, pname, key, size, depth, seen=None):
    """A char[size] member of a struct reached through helper parameter pname: unbounded when some
    caller chain passes an export parameter (caller memory), else bounded by size - 1."""
    seen = seen or set()
    sk = (f.path, f.name, pname)
    if sk in seen or depth > 8:
        return Src("member", size - 1, "%s char[%d]" % (key, size))
    seen = seen | {sk}
    idx = f.param_by_name[pname][0]
    callers = ctx.callers(f)
    if not callers:
        return Src("helper-param", None, "%s (char[%d]) of %s: no in-tree callers" % (key, size, f.name))
    for g, c in callers:
        if idx >= len(c.args):
            return Src("unknown", None, "missing argument")
        a = strip_casts(c.args[idx])
        if a and a[0].text == "&":
            a = a[1:]
        if not a or a[0].kind != "id":
            return Src("unknown", None, "%s: caller %s:%d passes %s" % (key, g.file, c.line, expr_text(c.args[idx])))
        base = a[0].text
        if base in g.param_by_name:
            if g.export:
                return Src("export-member", None, "%s (char[%d]) from export parameter %s at %s:%d" % (
                    key, size, base, g.file, c.line))
            s = helper_member_source(ctx, g, base, key, size, depth + 1, seen)
            if s.bound is None:
                return s
    return Src("member", size - 1, "%s char[%d] (struct owned by the DLL)" % (key, size))


def helper_dest_size(ctx, f, pname, seen=None):
    """Smallest buffer the in-tree callers pass for helper parameter pname, or None."""
    seen = seen or set()
    key = (f.path, f.name, pname)
    if key in seen:
        return None, "recursive"
    seen = seen | {key}
    idx = f.param_by_name[pname][0]
    callers = ctx.callers(f)
    if not callers:
        return None, "no in-tree callers"
    sizes = []
    for g, c in callers:
        if idx >= len(c.args):
            return None, "missing argument at %s:%d" % (g.file, c.line)
        r = resolve_ref(ctx, g, c.args[idx], "dest")
        if r.kind in ARRAY_KINDS and r.size is not None:
            off = r.offset if isinstance(r.offset, int) else (0 if r.offset is None else None)
            if off is None:
                return None, "offset buffer at %s:%d" % (g.file, c.line)
            sizes.append((r.size - off, "%s:%d" % (g.file, c.line)))
        elif r.kind == "helper-param" and not g.export:
            s, why = helper_dest_size(ctx, g, r.param, seen)
            if s is None:
                return None, why
            sizes.append((s, "%s:%d" % (g.file, c.line)))
        else:
            return None, "caller %s:%d passes %s" % (g.file, c.line, r.kind)
    m = min(sizes)
    return m[0], "min over %d in-tree caller(s)" % len(sizes)


def helper_size_pair(ctx, f, dname, sname, seen=None):
    """True when every in-tree caller passes (X, sizeof(X)) for (dname, sname)."""
    seen = seen or set()
    key = (f.path, f.name, dname, sname)
    if key in seen or f.export:
        return False
    seen.add(key)
    if dname not in f.param_by_name or sname not in f.param_by_name:
        return False
    di, si = f.param_by_name[dname][0], f.param_by_name[sname][0]
    callers = ctx.callers(f)
    if not callers:
        return False
    for g, c in callers:
        if max(di, si) >= len(c.args):
            return False
        d, s = c.args[di], c.args[si]
        r = resolve_ref(ctx, g, d, "dest")
        if r.kind in ARRAY_KINDS and r.offset is None and is_sizeof_of(s, d):
            continue
        st = strip_casts(s)
        if r.kind == "helper-param" and len(st) == 1 and st[0].text in g.param_by_name and \
                helper_size_pair(ctx, g, r.param, st[0].text, seen):
            continue
        return False
    return True


def is_sizeof_of(cap, dst):
    c = strip_casts(cap)
    txt = norm(expr_text(c))
    d = norm(expr_text(strip_casts(dst)))
    return txt in ("sizeof(%s)" % d, "sizeof%s" % d, "_countof(%s)" % d, "ARRAYSIZE(%s)" % d)


# ---------------------------------------------------------------------------
# Formats
# ---------------------------------------------------------------------------

_CONV_RE = re.compile(r"%(?P<flags>[-+ #0]*)(?P<width>\*|\d+)?(?:\.(?P<prec>\*|\d*))?"
                      r"(?P<len>I64|I32|hh|h|ll|l|L|z|j|t|w)?(?P<conv>[diouxXeEfgGaAcCsSpnZ%])")

INT_BASE = {"d": 11, "i": 11, "u": 10, "x": 8, "X": 8, "o": 11, "c": 1, "C": 1, "p": 16}
INT64_BASE = {"d": 20, "i": 20, "u": 20, "x": 16, "X": 16, "o": 22}
SHORT_BASE = {"d": 6, "i": 6, "u": 5, "x": 4, "X": 4, "o": 6}


def format_bound(ctx, f, fmt, args, pos):
    """Max output length of a literal format with its arguments: {'bound', 'unknown', 'args'}."""
    out = {"bound": None, "unknown": [], "args": []}
    total = 0
    last = 0
    slot = 0
    for m in _CONV_RE.finditer(fmt):
        total += len(fmt[last:m.start()])
        last = m.end()
        conv = m.group("conv")
        if conv == "%":
            total += 1
            continue
        width = m.group("width")
        prec = m.group("prec")
        w = 0
        if width == "*":
            if slot >= len(args):
                out["unknown"].append("too few arguments")
                return out
            w = eval_int(ctx, ctx.scope(f), args[slot], f)
            slot += 1
            if w is None:
                out["unknown"].append("'*' width from %s" % expr_text(args[slot - 1]))
                w = 0
                total = None if total is None else total
                out["bound_unknown"] = True
        elif width:
            w = int(width)
        p = None
        if prec == "*":
            if slot >= len(args):
                out["unknown"].append("too few arguments")
                return out
            p = eval_int(ctx, ctx.scope(f), args[slot], f)
            slot += 1
            if p is None:
                out["unknown"].append("'*' precision")
                out["bound_unknown"] = True
        elif prec is not None:
            p = int(prec) if prec else 0
        if slot >= len(args):
            out["unknown"].append("too few arguments for %s" % m.group(0))
            return out
        a = args[slot]
        slot += 1
        ln = m.group("len") or ""
        if conv == "n":
            out["unknown"].append("%n")
            out["bound_unknown"] = True
            continue
        if conv in INT_BASE:
            base = INT_BASE[conv]
            if ln in ("I64", "ll") and conv in INT64_BASE:
                base = INT64_BASE[conv]
            elif ln in ("h", "hh") and conv in SHORT_BASE:
                base = SHORT_BASE[conv]
            if p is not None and conv not in "cCp":
                base = max(base, p + 1)
            if "#" in (m.group("flags") or "") and conv in "xXo":
                base += 2
            total += max(w, base)
            out["args"].append(("%s" % m.group(0), expr_text(a), "int", base))
            continue
        if conv == "s":
            s = source_info(ctx, f, a, pos)
            b = s.bound
            if p is not None:
                b = p if b is None else min(b, p)
            out["args"].append((m.group(0), expr_text(a), s.kind, b))
            if b is None:
                out["unknown"].append("%s of %s (%s)" % (m.group(0), expr_text(a), s.kind))
                out["bound_unknown"] = True
                continue
            total += max(w, b)
            continue
        out["unknown"].append("conversion %s" % m.group(0))
        out["bound_unknown"] = True
    total += len(fmt[last:])
    if not out.get("bound_unknown"):
        out["bound"] = total
    if slot < len(args):
        out["extra_args"] = len(args) - slot
    return out


def format_info(ctx, f, c, spec):
    """Bound of a writer call's formatted output. Keys: bound, unknown, fmt_text, kinds, fmts."""
    mk = ("fmt", f.path, f.name, c.i0)
    if mk in ctx.memo:
        return ctx.memo[mk]
    fi = spec["fmt"]
    res = {"bound": None, "unknown": [], "fmt_text": "?", "kinds": [], "fmts": None}
    ctx.memo[mk] = res
    if fi >= len(c.args):
        res["unknown"].append("missing format")
        return res
    if spec["kind"] in ("vfmt", "nvfmt", "bvfmt"):
        res["unknown"].append("va_list arguments")
        res["fmt_text"] = expr_text(c.args[fi])
        return res
    args = c.args[fi + 1:]
    fmt = literal_value(ctx, f, c.args[fi])
    fmts = None
    if fmt is not None:
        fmts = [fmt]
        res["fmt_text"] = '"%s"' % ascii_text(fmt).replace("\n", "\\n").replace("\r", "\\r")
    else:
        res["fmt_text"] = expr_text(c.args[fi])
        fmts = returned_strings(ctx, f, c.args[fi])
        if fmts is not None:
            res["derived"] = True
    if fmts is None:
        res["unknown"].append("non-literal format %s" % expr_text(c.args[fi]))
        return res
    res["fmts"] = fmts
    bounds = []
    for fm in fmts:
        fb = format_bound(ctx, f, fm, args, c.i0)
        res["unknown"] += [u for u in fb["unknown"] if u not in res["unknown"]]
        res["kinds"] += [a[2] for a in fb["args"] if a[2] not in res["kinds"]]
        if fb.get("extra_args"):
            res.setdefault("notes", []).append("%d extra argument(s)" % fb["extra_args"])
        bounds.append(fb["bound"])
    res["bound"] = None if any(b is None for b in bounds) else max(bounds)
    return res


def returned_strings(ctx, f, toks, depth=0):
    """A non-literal format that is a call to an in-tree function returning only string constants."""
    t = strip_casts(toks)
    if depth > 6 or not t or t[0].kind != "id" or len(t) < 3 or t[1].text != "(" or match_paren(t, 1) != len(t) - 1:
        return None
    g = ctx.callee(f, t[0].text)
    if g is None:
        return None
    key = ("ret", g.path, g.name)
    if key in ctx.memo:
        return ctx.memo[key]
    ctx.memo[key] = None
    vals = []
    body = g.body
    for i, x in enumerate(body):
        if x.text != "return":
            continue
        e = i + 1
        while e < len(body) and body[e].text != ";":
            e += 1
        expr = body[i + 1:e]
        lit = literal_value(ctx, g, expr)
        if lit is None:
            sub = returned_strings(ctx, g, expr, depth + 1)
            if sub is None:
                return None
            vals += sub
        else:
            vals.append(lit)
    if not vals:
        return None
    out = sorted(set(vals))
    ctx.memo[key] = out
    ctx.derived_formats[g.name] = out
    ctx.derived_formats[t[0].text] = out
    return out


# ---------------------------------------------------------------------------
# strncpy / memcpy termination, bounded caps, result use
# ---------------------------------------------------------------------------

def terminated(ctx, f, c, n, ref, src_bound):
    """(True/False, how) for strncpy/memcpy(dst, src, n)."""
    if src_bound is not None and src_bound < n:
        return True, "source shorter than count (NUL copied)"
    e = f.owner[c.i0]
    off = ref.offset if isinstance(ref.offset, int) else 0
    if ref.key is None:
        return False, "destination not resolved"
    size = ref.size
    # a later statement of the same block stores 0 into dst[k], k <= n
    if e is not None and e.kind == "simple" and not f.body[e.start:c.i0]:
        sibs = f.blocks[e.block]
        idx = sibs.index(e)
        base = ref.key
        for s in sibs[idx + 1:]:
            toks = f.body[s.start:s.end + 1]
            if not mentions(toks, base):
                continue
            k = terminator_index(ctx, f, toks, base)
            if s.kind == "simple" and k is not None and k <= n + off and (size is None or k < size):
                return True, "next statement stores NUL at [%d]" % k
            break
    # zero-initialised local, never written before, count below size
    if ref.kind == "local-array" and size is not None and n + off < size:
        v = ref.var
        if v is not None and v.init is not None and not v.static and init_length(v) is not None:
            prior = writes_before(f, ref.key, c.i0)
            others = [x for x in f.events.get(ref.key, []) if x.pos != c.i0]
            if not prior and (not f.loop[c.i0] or not others):
                return True, "zero-initialised and not written before"
    return False, "no terminator found"


def mentions(toks, key):
    """The statement names the base variable of key (any use counts: conservative)."""
    base = re.split(r"->|\.|\[", key)[0]
    for i, x in enumerate(toks):
        if x.kind == "id" and x.text == base and (i == 0 or toks[i - 1].text not in ("->", ".")):
            return True
    return False


def terminator_index(ctx, f, toks, key):
    """k when toks is 'key[k] = 0;' with constant k."""
    if toks and toks[-1].text == ";":
        toks = toks[:-1]
    eq = top_level_split(toks, "=")
    if eq < 0 or not is_zero_value(toks[eq + 1:]):
        return None
    lhs = toks[:eq]
    if not lhs or lhs[-1].text != "]":
        return None
    lb = len(lhs) - 1
    d = 0
    while lb >= 0:
        if lhs[lb].text == "]":
            d += 1
        elif lhs[lb].text == "[":
            d -= 1
            if d == 0:
                break
        lb -= 1
    if norm("".join(x.text for x in lhs[:lb])) != norm(key):
        return None
    return eval_int(ctx, ctx.scope(f), lhs[lb + 1:-1], f)


def eval_count(ctx, f, toks, ref, size):
    """A count / capacity as a constant. A helper parameter S paired with the destination (every
    in-tree caller passes (X, sizeof(X))) is replaced by the destination size."""
    v = eval_int(ctx, ctx.scope(f), toks, f)
    if v is not None or ref.kind != "helper-param" or size is None:
        return v
    sub, changed = [], False
    for x in toks:
        if x.kind == "id" and x.text in f.param_by_name and x.text != ref.param and \
                helper_size_pair(ctx, f, ref.param, x.text):
            sub.append(Tok("num", str(size), x.line))
            changed = True
        else:
            sub.append(x)
    return eval_int(ctx, ctx.scope(f), sub, f) if changed else None


def remaining_space_count(ctx, f, count, dst, ref):
    """count is 'sizeof(D) - strlen(D) - 1' (or 'S - strlen(D) - 1' with S paired with D)."""
    d = norm(expr_text(strip_casts(dst)))
    c = norm(expr_text(strip_casts(count)))
    if c == "sizeof(%s)-strlen(%s)-1" % (d, d) and ref.kind in ARRAY_KINDS and ref.offset is None:
        return True
    m = re.fullmatch(r"(\w+)-strlen\(%s\)-1" % re.escape(d), c)
    if m and ref.kind == "helper-param" and helper_size_pair(ctx, f, ref.param, m.group(1)):
        return True
    return False


def cap_ok(ctx, f, c, spec, ref, size=None):
    """(ok, why) for a bounded writer's capacity argument."""
    ci = spec["cap"]
    if ci >= len(c.args):
        return False, "missing capacity"
    cap, dst = c.args[ci], c.args[0]
    if is_sizeof_of(cap, dst) and sizeof_expr(ctx, ctx.scope(f), strip_casts(dst), f) is None:
        return False, "sizeof(%s) is not the size of an array (pointer or alias)" % expr_text(dst)
    k = eval_int(ctx, ctx.scope(f), cap, f)
    if k is not None and ref.offset is None and not is_sizeof_of(cap, dst):
        if size is not None and ref.kind not in ARRAY_KINDS:
            return (k <= size), ("cap %d <= caller buffer %d" % (k, size) if k <= size else
                                 "cap %d exceeds caller buffer %d" % (k, size))
        if ref.kind in ARRAY_KINDS and ref.size is not None:
            return (k <= ref.size), ("cap %d <= size %d" % (k, ref.size) if k <= ref.size else
                                     "cap %d exceeds size %d" % (k, ref.size))
        return False, "cap %s = %d; destination size unknown" % (expr_text(cap), k)
    if ref.kind in ARRAY_KINDS and ref.size is not None:
        if ref.offset is None and is_sizeof_of(cap, dst):
            return True, "cap = sizeof(dst)"
        if ref.offset == "strlen":
            d = strip_casts(dst)
            pi = top_level_split(d, "+")
            base = norm(expr_text(d[:pi]))
            if norm(expr_text(strip_casts(cap))) in ("sizeof(%s)-strlen(%s)" % (base, base),):
                return True, "append: cap = sizeof(X) - strlen(X)"
        return False, "cap %s is not sizeof(%s)" % (expr_text(cap), expr_text(dst))
    if ref.kind == "helper-param":
        st = strip_casts(cap)
        if len(st) == 1 and st[0].text in f.param_by_name and helper_size_pair(ctx, f, ref.param, st[0].text):
            return True, "cap is parameter %s; every in-tree caller passes (X, sizeof(X))" % st[0].text
    if norm(expr_text(strip_casts(cap))).startswith("sizeof"):
        return False, "sizeof of a pointer / non-array destination"
    return False, "cap %s is not sizeof(dst)" % expr_text(cap)


def result_used(f, c):
    body = f.body
    prev = body[c.i0 - 1].text if c.i0 > 0 else "{"
    nxt = body[c.i1 + 1].text if c.i1 + 1 < len(body) else ";"
    if nxt == ";" and prev in (";", "{", "}", ")", "else", ":", "do"):
        return False
    return True


# ---------------------------------------------------------------------------
# Rows
# ---------------------------------------------------------------------------

class Row:
    def __init__(self, **kw):
        self.__dict__.update(kw)

    def as_dict(self):
        return dict(self.__dict__)


def dest_text(ref):
    if ref.kind in ARRAY_KINDS:
        s = "%s[%s]" % (ref.kind, ref.size if ref.size is not None else "?")
    else:
        s = ref.kind
    if ref.offset == "strlen":
        s += " +strlen"
    elif ref.offset not in (None, 0):
        s += " +%s" % ref.offset
    return s


def classify(ctx, f, c, out_sizes, used_keys):
    spec = WRITERS[c.name]
    kind = spec["kind"]
    notes = []
    if not c.args:
        return None
    dst = c.args[0]
    ref = resolve_ref(ctx, f, dst, "dest")
    row = Row(file=f.file, path=f.path, unit=f.unit, line=c.line, function=f.name,
              role="export" if f.export else "helper", writer=c.name, dest=expr_text(dst),
              dest_kind=ref.kind, dest_size=ref.size, dest_desc=dest_text(ref), src="", src_kind="",
              src_max=None, status=None, notes=notes, fail=False, accepted=False, accept_reason=None,
              out_key=None)
    if ref.detail:
        notes.append(ref.detail)
    size = ref.size
    # ---- source
    src = None
    fmt = None
    if kind in ("fmt", "vfmt", "nfmt", "nvfmt", "bfmt", "bvfmt"):
        fmt = format_info(ctx, f, c, spec)
        row.src = fmt["fmt_text"] if len(fmt["fmt_text"]) <= 90 else fmt["fmt_text"][:87] + "..."
        nargs = max(0, len(c.args) - spec["fmt"] - 1)
        if nargs:
            row.src += " (%d arg%s)" % (nargs, "s" if nargs > 1 else "")
        unb = [k for k in fmt["kinds"] if k in UNBOUNDED_ORDER] if fmt["bound"] is None else []
        row.src_kind = "format" + ("[%s]" % ",".join(sorted(set(unb))) if unb else "")
        row.src_max = fmt["bound"]
        if fmt.get("derived"):
            notes.append("format set derived from return statements: %d string(s)" % len(fmt["fmts"]))
        notes += fmt["unknown"]
        notes += fmt.get("notes", [])
    else:
        si = spec["src"]
        if si < len(c.args):
            src = source_info(ctx, f, c.args[si], c.i0)
            row.src = expr_text(c.args[si])
            row.src_kind = src.kind
            row.src_max = src.bound
            if src.detail and src.detail not in (row.src, "literal"):
                notes.append("source: %s" % src.detail)
        else:
            row.src = "?"
            row.src_kind = "unknown"
    # ---- destination
    out_param = ref.kind in ("export-param", "helper-param") or (ref.kind == "unknown" and bool(ref.param))
    if out_param:
        pname = ref.param
        key = "%s:%s" % (f.name, pname)
        qkey = "%s/%s" % (f.unit, key)
        row.out_key = key
        given = out_sizes.get(qkey, out_sizes.get(key)) if out_sizes else None
        size = None
        if given is not None:
            used_keys.add(qkey if qkey in out_sizes else key)
            size = given
            notes.append("caller buffer size %d from out_sizes.json" % given)
            row.dest_kind = ref.kind + "(sized)"
            row.dest_size = size
        elif ref.kind == "helper-param":
            s, why = helper_dest_size(ctx, f, pname)
            if s is not None:
                size = s
                notes.append("caller buffer size %d: %s" % (s, why))
                row.dest_size = size
            else:
                notes.append("helper parameter: %s" % why)
    # ---- bounded writers
    if kind in BOUNDED_KINDS:
        ok, why = cap_ok(ctx, f, c, spec, ref, size)
        notes.append(why)
        if not ok and out_param and size is None:
            row.status = "OUT-PARAM"
        elif not ok:
            row.status = "BAD-BOUND"
        elif not result_used(f, c):
            row.status = "UNCHECKED-RESULT"
        else:
            row.status = "BOUNDED"
        return row
    if out_param:
        if size is None:
            row.status = "OUT-PARAM"
            return row
        if ref.offset not in (None, 0, "strlen"):
            row.status = "UNKNOWN-DEST"
            return row
    elif ref.kind == "heap":
        row.status = "HEAP-DEST"
        return row
    elif ref.kind not in ARRAY_KINDS or size is None:
        row.status = "UNKNOWN-DEST"
        return row
    row.dest_desc = dest_text(ref) if size == ref.size else "%s[%d]" % (row.dest_kind, size)
    off = 0
    append = ref.offset == "strlen" or kind in ("cat", "ncat")
    if isinstance(ref.offset, int):
        off = ref.offset
        size = size - off
    elif ref.offset == "unknown":
        row.status = "UNKNOWN-DEST"
        notes.append("non-constant offset")
        return row
    if append and kind in ("cat", "ncat") and ref.offset == "strlen":
        notes.append("strcat onto dst + strlen(dst)")
    # ---- strncat bounded by the space left: memory-safe, but truncates silently
    if kind == "ncat" and len(c.args) > 2 and remaining_space_count(ctx, f, c.args[2], dst, ref):
        notes.append("count is the space left in the destination")
        row.status = "TRUNCATING"
        if src is not None and src.bound is not None:
            notes.append("source max %d" % src.bound)
        return row
    # ---- current length for appends
    cur = 0
    if append:
        if f.loop[c.i0]:
            cur = None
            notes.append("append inside a loop")
        elif ref.kind in ARRAY_KINDS and ref.key:
            cur = content_bound(ctx, f, ref.key, c.i0)
        else:
            cur = content_bound(ctx, f, ref.key, c.i0) if ref.key else None
        if cur is None:
            row.status = "APPEND-UNKNOWN"
            notes.append("current length of %s not bounded" % (ref.key or row.dest))
            return row
        notes.append("current length <= %d" % cur)
    # ---- by kind
    if kind in ("ncopy", "mem", "ncat", "ncopy-trunc"):
        n = eval_count(ctx, f, c.args[2], ref, size + off) if len(c.args) > 2 else None
        if n is None:
            row.status = "UNKNOWN-COUNT"
            notes.append("count %s" % (expr_text(c.args[2]) if len(c.args) > 2 else "missing"))
            return row
        notes.append("count %d" % n)
        if kind == "ncat":
            add = min(n, src.bound) if src.bound is not None else n
            row.status = "SAFE-SIZE" if cur + add + 1 <= size else "OVERFLOW"
            return row
        if kind == "ncopy-trunc":
            if n > size:
                row.status = "OVERFLOW"
            elif src.bound is not None and src.bound + 1 <= n:
                row.status = "SAFE-SIZE"
            else:
                row.status = "TRUNCATING"
            return row
        if n > size:
            row.status = "OVERFLOW"
            return row
        if kind == "mem" and ref.kind in ARRAY_KINDS and ref.var is not None and not is_char_var(ref.var) and \
                ref.offset is None:
            row.status = "SAFE-SIZE"
            notes.append("non-char destination: byte count fits")
            return row
        ok, how = terminated(ctx, f, c, n, ref, src.bound if src else None)
        notes.append(how)
        row.status = "STRNCPY-TERMINATED" if ok else "MISSING-TERMINATOR"
        return row
    if kind in ("vfmt", "nvfmt"):
        row.status = "UNKNOWN-FORMAT"
        return row
    if kind == "nfmt":
        cap = eval_int(ctx, ctx.scope(f), c.args[1], f)
        if cap is None and is_sizeof_of(c.args[1], dst):
            cap = size
        if cap is None or cap > size:
            row.status = "OVERFLOW" if cap is not None else "UNKNOWN-COUNT"
            return row
        if fmt["bound"] is None:
            row.status = "UNKNOWN-FORMAT" if not any(k in UNBOUNDED_ORDER for k in fmt["kinds"]) else "UNBOUNDED-SOURCE"
            return row
        row.status = "SAFE-SIZE" if fmt["bound"] + 1 <= cap else "MISSING-TERMINATOR"
        return row
    if kind == "fmt":
        if fmt["bound"] is None:
            unb = [k for k in fmt["kinds"] if k in UNBOUNDED_ORDER and k not in ("unknown", "format")]
            structural = [u for u in fmt["unknown"] if not u.startswith("%")]
            row.status = "UNBOUNDED-SOURCE" if unb and not structural else "UNKNOWN-FORMAT"
            if not unb and not structural and any(k == "unknown" for k in fmt["kinds"]):
                row.status = "UNBOUNDED-SOURCE"
            return row
        need = cur + fmt["bound"] + 1
        no_conv = fmt["fmts"] and all(not [m for m in _CONV_RE.finditer(x) if m.group("conv") != "%"]
                                      for x in fmt["fmts"])
        notes.append("needs %d of %d" % (need, size))
        if need <= size:
            row.status = "SAFE-CONST" if no_conv else "SAFE-SIZE"
        else:
            row.status = "OVERFLOW"
            if fmt["kinds"] and all(k == "int" for k in fmt["kinds"]):
                notes.append("integer conversions only: overflows only for values wider than the buffer allows")
        return row
    # copy / cat
    if src.bound is None:
        row.status = "UNBOUNDED-SOURCE"
        return row
    need = cur + src.bound + 1
    notes.append("needs %d of %d" % (need, size))
    if need <= size:
        row.status = "SAFE-CONST" if src.kind == "literal" else "SAFE-SIZE"
    else:
        row.status = "OVERFLOW"
    return row


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

def unit_of(path):
    return os.path.basename(os.path.dirname(os.path.abspath(path))) or "unit"


def find_files(root):
    files = []
    for d in DEFAULT_DIRS:
        p = os.path.join(root, d)
        if not os.path.isdir(p):
            continue
        for name in sorted(os.listdir(p)):
            if name.lower().endswith((".cpp", ".h")):
                files.append(os.path.join(p, name))
    return files


def type_info_files(root):
    out = []
    for d in TYPE_INFO_DIRS:
        p = os.path.join(root, d)
        if os.path.isdir(p):
            out += [os.path.join(p, x) for x in sorted(os.listdir(p)) if x.lower().endswith(".h")]
    return out


def read_text(p, texts):
    if texts is not None and p in texts:
        text = texts[p]
        if isinstance(text, bytes):
            text = text.decode("latin-1")
    else:
        with open(p, "rb") as fh:
            raw = fh.read()
        if raw.startswith(b"\xef\xbb\xbf"):
            raw = raw[3:]
        text = raw.decode("latin-1")
    return text.replace("\r\n", "\n")


def analyse(paths, texts=None, extra_paths=()):
    """Lex, parse and classify. texts: optional {path: text} for tests. extra_paths: type-info headers."""
    scopes = OrderedDict()
    common = Scope("common")
    for p in extra_paths:
        try:
            lx = lex(read_text(p, texts), p)
        except (ParseError, OSError):
            continue
        for _, d in lx.directives:
            record_define(d, common)
        try:
            parse_file(lx, p, "common", common, [], [])
        except ParseError:
            pass
    funcs, files, unparsed = [], OrderedDict(), []
    shared_dir = None
    for p in paths:
        u = unit_of(p)
        if u not in scopes:
            scopes[u] = Scope(u)
        if u == "Shared":
            shared_dir = u
    lexed = OrderedDict()
    for p in paths:
        u = unit_of(p)
        lx = lex(read_text(p, texts), p)
        lexed[p] = lx
        for _, d in lx.directives:
            record_define(d, scopes[u])
    for p, lx in lexed.items():
        u = unit_of(p)
        ranges = []
        fs = []
        parse_file(lx, p, u, scopes[u], fs, ranges)
        funcs += fs
        files[p] = {"funcs": fs, "lexed": lx, "unit": u, "ranges": ranges}
    for u, sc in scopes.items():
        if shared_dir and u != shared_dir:
            sc.merge(scopes[shared_dir])
        sc.merge(common)
    for f in funcs:
        f.export = f.name in scopes[f.unit].exports
        analyse_body(f)
    ctx = Ctx(funcs, scopes, files)
    ctx.conflicts = []
    for sc in [common] + list(scopes.values()):
        for c in sc.conflicts:
            item = "%s: %s" % (sc.name, c)
            if item not in ctx.conflicts:
                ctx.conflicts.append(item)
    for f in funcs:
        build_events(ctx, f)
    return ctx


def collect_rows(ctx, out_sizes):
    rows, used = [], set()
    for f in ctx.funcs:
        for c in f.writer_calls:
            r = classify(ctx, f, c, out_sizes, used)
            if r is None:
                continue
            r.fail = r.status not in PASS_STATUSES
            rows.append(r)
    rows.sort(key=lambda r: (r.path, r.line))
    return rows, used


def writer_tokens(ctx):
    """Every writer-name token followed by '(' (comments and strings excluded), and writer names in
    #define bodies. Returns (counts per file, unparsed entries)."""
    counts, unparsed = Counter(), []
    names = set(WRITERS)
    for p, info in ctx.files.items():
        toks = info["lexed"].toks
        inside = set()
        for f in info["funcs"]:
            for c in f.writer_calls:
                inside.add((c.line, c.name))
        seen_in = Counter((c.line, c.name) for f in info["funcs"] for c in f.writer_calls if c.args)
        for i, t in enumerate(toks):
            if t.kind == "id" and t.text in names and i + 1 < len(toks) and toks[i + 1].text == "(":
                if i > 0 and toks[i - 1].text in ("->", ".", "::"):
                    unparsed.append({"at": "%s:%d" % (os.path.basename(p), t.line), "why": "method call %s" % t.text})
                    counts[p] += 1
                    continue
                counts[p] += 1
                key = (t.line, t.name if False else t.text)
                if seen_in.get(key, 0) > 0:
                    seen_in[key] -= 1
                else:
                    unparsed.append({"at": "%s:%d" % (os.path.basename(p), t.line),
                                     "why": "%s outside a parsed function body or without arguments" % t.text})
        for line, d in info["lexed"].directives:
            body = strip_comments(d)
            for m in re.finditer(r"\b([A-Za-z_]\w*)\s*\(", body):
                if m.group(1) in names:
                    counts[p] += 1
                    unparsed.append({"at": "%s:%d" % (os.path.basename(p), line),
                                     "why": "%s inside a preprocessor directive (not inventoried)" % m.group(1)})
    return counts, unparsed


def load_out_sizes(path, ctx, strict):
    """{key: size}, errors. Keys 'Func:param' or 'Unit/Func:param' (Unit = Database, Clan, Shared)."""
    if not path or not os.path.exists(path):
        return {}, []
    errors = []
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError) as e:
        return {}, ["out_sizes.json unreadable: %s" % e]
    if not isinstance(data, dict):
        return {}, ["out_sizes.json must be an object {\"Export:param\": size}"]
    out = {}
    for k, v in data.items():
        if k.startswith("_"):
            continue                                       # comments
        if not isinstance(v, int) or isinstance(v, bool) or v <= 0:
            errors.append("out_sizes.json %s: size must be a positive integer" % k)
            continue
        m = re.fullmatch(r"(?:(\w+)/)?(\w+):(\w+)", k)
        if not m:
            errors.append("out_sizes.json %s: key must be Func:param or Unit/Func:param" % k)
            continue
        unit, fn, pn = m.groups()
        cands = [f for f in ctx.by_name.get(fn, []) if unit is None or f.unit == unit]
        if unit is None and len(set(f.unit for f in cands)) > 1:
            errors.append("out_sizes.json %s: %s is defined in %s; qualify it as Unit/%s" % (
                k, fn, ", ".join(sorted(set(f.unit for f in cands))), k))
            continue
        if not cands:
            if strict:
                errors.append("out_sizes.json %s: no such function in the analysed sources" % k)
            continue
        if not any(pn in f.param_by_name and f.param_by_name[pn][1].ptr >= 1 for f in cands):
            errors.append("out_sizes.json %s: %s has no pointer parameter %s" % (k, fn, pn))
            continue
        out[k] = v
    return out, errors


def apply_accept_list(rows, accept, analysed_files):
    errors = []
    for i, e in enumerate(accept):
        missing = [k for k in ("file", "function", "writer", "dest", "src", "reason") if not str(e.get(k, "")).strip()]
        if missing:
            errors.append("accept-list entry %d lacks %s" % (i, ", ".join(missing)))
            continue
        if e["file"].lower() not in analysed_files:
            continue
        hits = 0
        for r in rows:
            if not r.fail or r.file.lower() != e["file"].lower() or r.function != e["function"] or \
                    r.writer != e["writer"] or norm(r.dest) != norm(e["dest"]) or norm(r.src) != norm(e["src"]):
                continue
            hits += 1
            r.accepted, r.accept_reason, r.fail = True, e["reason"], False
        if hits == 0:
            errors.append("accept-list entry %d (%s %s %s %s <- %s) matches no failing row: remove it" % (
                i, e["file"], e["function"], e["writer"], e["dest"], e["src"]))
    return errors


def pattern_of(r):
    return "%s | %s | %s <- %s" % (r.status, r.writer, r.dest_kind, r.src_kind)


def build_report(ctx, rows, out_sizes, used_keys, out_errors, only=None, strict=False):
    analysed = set(os.path.basename(p).lower() for p in ctx.files)
    accept_errors = apply_accept_list(rows, ACCEPT, analysed)
    if strict:
        for k in out_sizes:
            if k not in used_keys:
                out_errors.append("out_sizes.json %s matches no OUT-PARAM row: remove it" % k)
    counts, unparsed = writer_tokens(ctx)
    sel = [r for r in rows if only is None or r.file.lower() == only.lower()]
    per_file = OrderedDict()
    for r in sel:
        d = per_file.setdefault(r.file if r.unit != "Shared" else "Shared/" + r.file, Counter())
        d["rows"] += 1
        d[r.status] += 1
        if r.fail:
            d["failing"] += 1
    patterns = defaultdict(list)
    for r in sel:
        if r.fail:
            patterns[pattern_of(r)].append(r)
    top = sorted(patterns.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    by_writer = Counter(r.writer for r in sel)
    token_total = sum(counts.values()) if only is None else \
        sum(v for p, v in counts.items() if os.path.basename(p).lower() == only.lower())
    unparsed_sel = [u for u in unparsed if only is None or u["at"].split(":")[0].lower() == only.lower()]
    summary = {
        "rows": len(sel),
        "writer_tokens": token_total,
        "unparsed": len(unparsed_sel),
        "by_status": {s: sum(1 for r in sel if r.status == s) for s in STATUS_ORDER if any(r.status == s for r in sel)},
        "by_writer": dict(sorted(by_writer.items())),
        "failing_rows": sum(1 for r in sel if r.fail),
        "accepted_rows": sum(1 for r in sel if r.accepted),
        "accept_list_errors": accept_errors,
        "out_sizes_errors": out_errors,
        "out_sizes_entries": len(out_sizes),
        "name_conflicts": list(getattr(ctx, "conflicts", [])),
        "flow_model": FLOW["on"],
    }
    out_params = OrderedDict()
    for r in sel:
        if r.status == "OUT-PARAM" and r.out_key:
            out_params.setdefault("%s/%s" % (r.unit, r.out_key), []).append("%s:%d" % (r.file, r.line))
    return {
        "summary": summary,
        "per_file": {k: dict(v) for k, v in per_file.items()},
        "rows": [dict({k: v for k, v in r.as_dict().items() if k != "path"}) for r in sel],
        "patterns": [{"pattern": k, "count": len(v), "examples": ["%s:%d" % (x.file, x.line) for x in v[:3]]}
                     for k, v in top],
        "unparsed": unparsed_sel,
        "out_params": out_params,
        "derived_formats": {k: [ascii_text(x) for x in v] for k, v in ctx.derived_formats.items()},
        "accepted": [{"at": "%s:%d" % (r.file, r.line), "function": r.function, "writer": r.writer,
                      "dest": r.dest, "src": r.src, "reason": r.accept_reason} for r in sel if r.accepted],
    }


def render_text(rep):
    out = []
    s = rep["summary"]
    out.append("Bounded-buffer inventory (phase 009, Step 3). Generated by tools/buffer-inventory/buffer_inventory.py")
    out.append("")
    out.append("Columns: file:line | function [export|helper] | writer | dest (kind[size]) | source (kind, max length)")
    out.append("         | status | notes")
    out.append("Pass: SAFE-CONST, SAFE-SIZE, BOUNDED, STRNCPY-TERMINATED. Everything else fails ('!') unless the")
    out.append("ACCEPT list in the script names it ('A'). OUT-PARAM rows fail until out_sizes.json gives the")
    out.append("caller's buffer size (key Func:param, or Unit/Func:param when the name exists in two DLLs).")
    out.append("Max lengths exclude the NUL; 'needs N of M' includes it.")
    out.append("")
    cur = None
    for r in rep["rows"]:
        label = r["file"] if r["unit"] != "Shared" else "Shared/" + r["file"]
        if label != cur:
            cur = label
            out.append("== %s" % cur)
        notes = "; ".join(ascii_text(n) for n in r["notes"])
        out.append("%s %s:%d | %s [%s] | %s | %s %s | %s (%s, %s) | %s%s" % (
            "!" if r["fail"] else ("A" if r["accepted"] else " "), r["file"], r["line"], r["function"], r["role"],
            r["writer"], r["dest"], r["dest_desc"], r["src"], r["src_kind"],
            "max %d" % r["src_max"] if r["src_max"] is not None else "unbounded",
            r["status"], (" | " + notes) if notes else ""))
    out.append("")
    out.append("Per file:")
    for f, d in rep["per_file"].items():
        rest = ", ".join("%s %d" % (k, d[k]) for k in STATUS_ORDER if d.get(k))
        out.append("  %-20s rows %4d  failing %4d  (%s)" % (f, d.get("rows", 0), d.get("failing", 0), rest))
    out.append("")
    out.append("Totals:")
    for k in ("rows", "writer_tokens", "unparsed", "by_status", "by_writer", "failing_rows", "accepted_rows",
              "out_sizes_entries"):
        out.append("  %s: %s" % (k, s[k]))
    out.append("  accept_list_errors (%d): %s" % (len(s["accept_list_errors"]), "; ".join(s["accept_list_errors"])))
    out.append("  out_sizes_errors (%d): %s" % (len(s["out_sizes_errors"]), "; ".join(s["out_sizes_errors"])))
    out.append("  name_conflicts (%d): %s" % (len(s["name_conflicts"]), "; ".join(s["name_conflicts"])))
    if not s["flow_model"]:
        out.append("  flow model OFF (--no-flow): array sources bounded by size - 1 only")
    out.append("")
    out.append("Failing patterns (status | writer | dest kind <- source kind), most frequent first:")
    for p in rep["patterns"]:
        out.append("  %4d  %s   e.g. %s" % (p["count"], p["pattern"], ", ".join(p["examples"])))
    out.append("")
    out.append("OUT-PARAM keys without a size (out_sizes.json): %d" % len(rep["out_params"]))
    for k, v in rep["out_params"].items():
        out.append("  %s: %s" % (k, ", ".join(v)))
    out.append("")
    out.append("Format sets derived from return statements (a non-literal format bounded by its longest member):")
    for k, v in rep["derived_formats"].items():
        out.append("  %s(): %s" % (k, " | ".join('"%s" (%d)' % (x, len(x)) for x in v)))
    out.append("")
    out.append("Unparsed writer tokens (not classified): %d" % len(rep["unparsed"]))
    for u in rep["unparsed"]:
        out.append("  %s %s" % (u["at"], u["why"]))
    out.append("")
    out.append("Accepted rows (ACCEPT list, not failing): %d" % len(rep["accepted"]))
    for a in rep["accepted"]:
        out.append("  %s %s %s(%s <- %s): %s" % (a["at"], a["function"], a["writer"], a["dest"], a["src"], a["reason"]))
    out.append("")
    out.append("Known limits: flow-insensitive inside branches (every append after the last unconditional write")
    out.append("is summed); writes through pointer aliases other than simple 'p = buf' are not tracked; an array")
    out.append("used as a source is assumed NUL-terminated within its size (its own writes are rows here);")
    out.append("struct members of export parameters are caller memory and count as unbounded sources.")
    return "\n".join(out) + "\n"


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    except Exception:
        pass
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=os.path.normpath(os.path.join(here, "..", "..")))
    ap.add_argument("--file", help="report only this file (all files are still parsed)")
    ap.add_argument("--json", action="store_true", help="print the JSON report to stdout")
    ap.add_argument("--out", help="output directory (default build/buffer-inventory under root)")
    ap.add_argument("--paths", nargs="*", help="analyse these files instead of the default tree")
    ap.add_argument("--out-sizes", help="caller buffer sizes JSON (default out_sizes.json next to the script)")
    ap.add_argument("--no-write", action="store_true", help="do not write report files")
    ap.add_argument("--no-flow", action="store_true",
                    help="audit: bound array sources by size - 1 only (no tracked lengths)")
    args = ap.parse_args(argv)
    FLOW["on"] = not args.no_flow
    paths = args.paths or find_files(args.root)
    if not paths:
        print("no source files found under %s" % args.root, file=sys.stderr)
        return 2
    try:
        ctx = analyse(paths, extra_paths=type_info_files(args.root))
    except ParseError as e:
        print("parse error: %s" % e, file=sys.stderr)
        return 2
    if args.file and not any(os.path.basename(p).lower() == args.file.lower() for p in paths):
        print("file %s not among the analysed sources" % args.file, file=sys.stderr)
        return 2
    strict = bool(args.out_sizes) or not args.paths
    out_sizes, out_errors = load_out_sizes(args.out_sizes or os.path.join(here, "out_sizes.json"), ctx, strict)
    rows, used = collect_rows(ctx, out_sizes)
    rep = build_report(ctx, rows, out_sizes, used, out_errors, args.file, strict and not args.file)
    text = render_text(rep)
    if not args.no_write:
        out = args.out or os.path.join(args.root, "build", "buffer-inventory")
        os.makedirs(out, exist_ok=True)
        suffix = "" if not args.file else "-" + os.path.splitext(args.file)[0]
        with open(os.path.join(out, "inventory%s.txt" % suffix), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        with open(os.path.join(out, "inventory%s.json" % suffix), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(rep, fh, indent=1, ensure_ascii=True)
    s = rep["summary"]
    if args.json:
        json.dump(rep, sys.stdout, indent=1, ensure_ascii=True)
        sys.stdout.write("\n")
    else:
        print("rows %d (writer tokens %d, unparsed %d), failing %d, accepted %d" % (
            s["rows"], s["writer_tokens"], s["unparsed"], s["failing_rows"], s["accepted_rows"]))
        print("by status: %s" % s["by_status"])
    errs = s["accept_list_errors"] + s["out_sizes_errors"]
    for e in errs:
        print("config error: %s" % e, file=sys.stderr)
    if errs:
        return 2
    return 1 if s["failing_rows"] else 0


if __name__ == "__main__":
    sys.exit(main())
