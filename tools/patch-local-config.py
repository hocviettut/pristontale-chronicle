"""Patch client/server config files for local testing while preserving exact bytes and CRLF endings.

Usage: python -I tools/patch-local-config.py <project_root>
- client/Settings.ini: IP=158.69.16.48 -> IP=127.0.0.1
- server/Server/Config.ini: *BACKUP_FOLDER_NAME / *BACKUP_PATH "C:\\Servidor\\Logs" -> "Backup"
  (original lines preserved commented out with //)
Originals are kept as <file>.goc (created if absent); patches are always generated from .goc.
"""
import os
import shutil
import sys

ROOT = sys.argv[1]


def patch(rel, repl):
    p = os.path.join(ROOT, rel)
    goc = p + '.goc'
    if not os.path.exists(goc):
        shutil.copy2(p, goc)
    data = open(goc, 'rb').read()
    for old, new in repl:
        if data.count(old) != 1:
            raise SystemExit(f'{rel}: found {data.count(old)} matches for {old!r}, aborting')
        data = data.replace(old, new)
    open(p, 'wb').write(data)
    print('patched', rel)


patch('client/Settings.ini', [(b'IP=158.69.16.48\r\n', b'IP=127.0.0.1\r\n')])
patch('server/Server/Config.ini', [
    (b'*BACKUP_FOLDER_NAME "C:\\Servidor\\Logs"\r\n',
     b'//*BACKUP_FOLDER_NAME "C:\\Servidor\\Logs"\r\n*BACKUP_FOLDER_NAME "Backup"\r\n'),
    (b'*BACKUP_PATH "C:\\Servidor\\Logs"',
     b'//*BACKUP_PATH "C:\\Servidor\\Logs"\r\n*BACKUP_PATH "Backup"'),
])
