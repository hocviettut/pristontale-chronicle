"""Load the 12 ZeroPT database backups into the default SQL Server instance (localhost), then create ServerDB.

Usage: python -I tools/db/load-db.py <project_root> [--run]
Without --run, only prints the commands that would be executed.
Never overwrites: skips any database that already exists (does not use REPLACE).
Connects using Windows authentication (-E).
"""
import os
import subprocess
import sys

ROOT = os.path.normpath(sys.argv[1])
RUN = '--run' in sys.argv
SQLCMD = r'C:\Program Files\Microsoft SQL Server\Client SDK\ODBC\170\Tools\Binn\SQLCMD.EXE'
SERVER = '.'

# Database name per sDatabaseData table (source/SrcServer/src/Database/Database.cpp) -> .bak file
DBS = {
    'AccountDB': 'AccountDB201803250226.bak',
    'BillingDB': 'BillingDb201803250226.bak',
    'BillingLogDB': 'BillingLogDb201803250226.bak',
    'ClanDB': 'ClanDB201803250226.bak',
    'GameLogDB': 'GameLogDB201803250226.bak',
    'ItemLogDB': 'ItemLogDB201803250226.bak',
    'LogDB': 'LogDB201803250226.bak',
    'PCRoom': 'PCRoom201803250226.bak',
    'PCRoomLog': 'PCRoomLog201803250226.bak',
    'rPTDB': 'rPTDB201803250226.bak',
    'SoD2DB': 'SoD2DB201803250226.bak',
    'SodDB': 'SodDb201803250226.bak',
}


def sql(q, extra=()):
    r = subprocess.run([SQLCMD, '-S', SERVER, '-E', '-b', '-l', '10', '-h', '-1', '-W', '-s', '|',
                        *extra, '-Q', 'SET NOCOUNT ON; ' + q], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError((r.stdout + r.stderr).strip())
    return [l for l in r.stdout.splitlines() if l.strip()]


data_dir = sql("SELECT CAST(SERVERPROPERTY('InstanceDefaultDataPath') AS nvarchar(260))")[0].rstrip('\\')
log_dir = sql("SELECT CAST(SERVERPROPERTY('InstanceDefaultLogPath') AS nvarchar(260))")[0].rstrip('\\')
print('Data dir:', data_dir, '| Log dir:', log_dir)

ok = True
for db, bak in DBS.items():
    path = os.path.join(ROOT, 'database', 'bak', bak).replace('/', '\\')
    if sql(f"SELECT COUNT(*) FROM sys.databases WHERE name = N'{db}'")[0] != '0':
        print(f'SKIP {db}: already exists')
        continue
    rows = sql(f"RESTORE FILELISTONLY FROM DISK = N'{path}'")
    moves = []
    for row in rows:
        cols = row.split('|')
        logical, ftype = cols[0], cols[2]
        ext = '.ldf' if ftype == 'L' else ('.mdf' if not moves else '.ndf')
        dest = (log_dir if ftype == 'L' else data_dir) + '\\' + f'{db}_{logical}{ext}'
        moves.append(f"MOVE N'{logical}' TO N'{dest}'")
    q = f"RESTORE DATABASE [{db}] FROM DISK = N'{path}' WITH {', '.join(moves)}, RECOVERY"
    print(q)
    if RUN:
        try:
            sql(q)
            print(f'  -> restored {db}')
        except RuntimeError as e:
            ok = False
            print(f'  -> ERROR {db}: {e}')

sv = os.path.join(ROOT, 'tools', 'db', 'ServerDB.sql')
print('Create ServerDB from', sv)
if RUN:
    r = subprocess.run([SQLCMD, '-S', SERVER, '-E', '-b', '-i', sv], capture_output=True, text=True)
    print((r.stdout + r.stderr).strip() or '  -> done')
    ok = ok and r.returncode == 0
sys.exit(0 if ok else 1)
