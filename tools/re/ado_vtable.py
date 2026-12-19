"""Generate vtable offset table (x86, 4 bytes/pointer) for ADO interfaces from msado15.tlh.

Usage: python -I tools/re/ado_vtable.py <msado15.tlh> > re/ado-vtable.md
Used when reading IDA decompilations: (*(vtbl + 116))(conn, 2) -> _Connection::put_CursorLocation.
"""
import re
import sys

src = open(sys.argv[1], encoding='latin-1').read()

# struct __declspec(uuid("...")) Name : Base { ... };
STRUCT = re.compile(r'struct __declspec\(uuid\("[^"]+"\)\)\s*(\w+)\s*:\s*(\w+)\s*\{(.*?)\n\};', re.S)
RAW = re.compile(r'virtual HRESULT __stdcall (\w+)\s*\(')

ifaces = {}
for m in STRUCT.finditer(src):
    name, base, body = m.group(1), m.group(2), m.group(3)
    i = body.find('Raw methods provided by interface')
    methods = RAW.findall(body[i:]) if i >= 0 else []
    if name in ifaces and not methods:
        continue
    ifaces[name] = (base, methods)

BASE = {'IUnknown': ['QueryInterface', 'AddRef', 'Release'],
        'IDispatch': ['QueryInterface', 'AddRef', 'Release',
                      'GetTypeInfoCount', 'GetTypeInfo', 'GetIDsOfNames', 'Invoke']}


def chain(name):
    if name in BASE:
        return list(BASE[name])
    if name not in ifaces:
        return []
    base, methods = ifaces[name]
    return chain(base) + methods


for want in ('_Connection', '_Recordset', 'Fields', 'Field', '_Command', 'Errors', 'Error',
             'Parameters', '_Parameter', 'Properties'):
    if want not in ifaces:
        continue
    print(f'## {want} (base {ifaces[want][0]})\n')
    print('| offset | method |\n|---|---|')
    for idx, meth in enumerate(chain(want)):
        print(f'| {idx * 4} (0x{idx * 4:x}) | {meth} |')
    print()
