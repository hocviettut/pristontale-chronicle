"""Loopback HTTP stub for the network exports of phase 006-02 (SODRecord_Web, SetCIInfo,
WithSODRecordRanks). dll-runner's InternetConnectA hook sends a case's request here instead of
the original host.

Run (run.sh does this for a cases file with "http" cases):
  python -I -X utf8 tools/compare-dll/http_stub.py --ports-file <out.json> --log <requests.jsonl>
                                                   [--parent-pid <windows pid>]

- Binds three sockets on 127.0.0.1 only (ephemeral ports):
    "200"      answers every request with a fixed 200 and a short body
    "500"      answers every request with a fixed 500 and a short body
    "refused"  bound but never listening: a connection is refused (RST)
  and writes {"200": p, "500": p, "refused": p, "log": path} to --ports-file (atomically).
- Logs each request, BEFORE answering, as one JSON line: the port kind, the request line and
  the headers in order (the Host header's port replaced by <stub-KIND>), and the body length.
  The runner reads the lines appended during a case into that case's "http" "wire" list.
- Never redirects, never connects anywhere. Exits when --parent-pid is gone, or on Ctrl-C.
"""
import json
import os
import selectors
import socket
import sys
import time

BODY = {'200': b'cmpdll-stub-ok\r\n', '500': b'cmpdll-stub-error\r\n'}
STATUS = {'200': b'200 OK', '500': b'500 Internal Server Error'}
MAX_HEAD = 65536


def pid_alive(pid):
    import ctypes
    k32 = ctypes.windll.kernel32
    h = k32.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return k32.GetLastError() != 87        # ERROR_INVALID_PARAMETER: no such process
    code = ctypes.c_ulong()
    ok = k32.GetExitCodeProcess(h, ctypes.byref(code))
    k32.CloseHandle(h)
    return not ok or code.value == 259         # STILL_ACTIVE


def read_request(conn):
    conn.settimeout(10)
    data = b''
    while b'\r\n\r\n' not in data and len(data) < MAX_HEAD:
        chunk = conn.recv(4096)
        if not chunk:
            break
        data += chunk
    head, _, rest = data.partition(b'\r\n\r\n')
    lines = head.decode('latin-1').split('\r\n')
    headers = []
    for l in lines[1:]:
        k, _, v = l.partition(':')
        headers.append([k, v.strip()])
    length = 0
    for k, v in headers:
        if k.lower() == 'content-length' and v.isdigit():
            length = int(v)
    body = rest
    while len(body) < length:
        chunk = conn.recv(4096)
        if not chunk:
            break
        body += chunk
    return lines[0] if lines else '', headers, len(body)


def main(argv):
    def opt(name):
        return argv[argv.index(name) + 1] if name in argv else None
    ports_file, log_path, parent = opt('--ports-file'), opt('--log'), opt('--parent-pid')
    if not ports_file or not log_path:
        print(__doc__)
        return 2
    parent = int(parent) if parent else None
    sel = selectors.DefaultSelector()
    socks, ports = {}, {}
    for kind in ('200', '500', 'refused'):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        s.bind(('127.0.0.1', 0))
        ports[kind] = s.getsockname()[1]
        if kind != 'refused':
            s.listen(8)
            s.setblocking(False)
            sel.register(s, selectors.EVENT_READ, kind)
        socks[kind] = s
    open(log_path, 'ab').close()
    tmp = ports_file + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(dict(ports, log=os.path.abspath(log_path)), f)
    os.replace(tmp, ports_file)
    print('http_stub: 127.0.0.1 ports 200=%d 500=%d refused=%d, log %s' % (ports['200'], ports['500'], ports['refused'],
                                                                        log_path), flush=True)
    last_check = time.time()
    while True:
        for key, _ in sel.select(timeout=1.0):
            kind = key.data
            try:
                conn, peer = key.fileobj.accept()
            except OSError:
                continue
            try:
                if peer[0] != '127.0.0.1':
                    continue
                line, headers, blen = read_request(conn)
                for h in headers:
                    if h[0].lower() == 'host':
                        h[1] = h[1].replace(':%d' % ports[kind], ':<stub-%s>' % kind)
                rec = {'kind': kind, 'request_line': line, 'headers': headers, 'body_len': blen}
                with open(log_path, 'a', encoding='ascii') as f:   # logged before the answer
                    f.write(json.dumps(rec, ensure_ascii=True) + '\n')
                    f.flush()
                    os.fsync(f.fileno())
                body = BODY[kind]
                conn.sendall(b'HTTP/1.0 ' + STATUS[kind] + b'\r\nContent-Type: text/plain\r\nContent-Length: '
                             + str(len(body)).encode() + b'\r\nConnection: close\r\n\r\n' + body)
            except OSError as e:
                print('http_stub: %s' % e, flush=True)
            finally:
                conn.close()
        if parent and time.time() - last_check > 1:
            last_check = time.time()
            if not pid_alive(parent):
                print('http_stub: parent %d gone, exiting' % parent, flush=True)
                return 0


if __name__ == '__main__':
    sys.dont_write_bytecode = True
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        sys.exit(0)
