"""Deploy rebuilt Database.dll / Clan.dll / World.exe into server/ for local testing (007-02, D014).

Usage: python -I -X utf8 tools/deploy-local-test.py <project_root> <command> [--rotate]
Commands (initial setup order: password, sql, conf, test-account, install):
  password [--rotate]  generate zeropt_game SQL login password into build/secrets/sql-game.txt
                       (keeps existing; --rotate regenerates; afterward immediately run `sql` and
                       `conf` so World.exe does not lock the login via CHECK_POLICY)
  sql                  run tools/sql/create-game-login.sql (sqlcmd, Windows auth)
  conf                 write server/database.conf from source/SrcDll/database.conf.example with locked ACL
  test-account         create test player kiemthu01 (password in build/secrets/test-account.txt)
  install              back up originals server/{Database.dll,Clan.dll,World.exe} as *.goc (if absent)
                       and copy rebuilt binaries into server/
  rollback             restore *.goc back into server/. Note: World.exe.goc is pre-008 (K009) and
                       original DLLs have the backdoor (K005): keep port 12874 firewalled after rollback.
  status               show MD5 digests for server/, built binaries, and *.goc backups
Secrets: build/secrets/ and server/database.conf are locked to current user, Administrators, SYSTEM
and excluded from git. Passwords are never printed and are passed to sqlcmd via env vars only.
"""
import hashlib
import os
import re
import secrets
import shutil
import string
import subprocess
import sys

ROOT = os.path.normpath(sys.argv[1])
CMD = sys.argv[2] if len(sys.argv) > 2 else ''
ROTATE = '--rotate' in sys.argv
SQLCMD = r'C:\Program Files\Microsoft SQL Server\Client SDK\ODBC\170\Tools\Binn\SQLCMD.EXE'
SERVER_SQL = '.'
LOGIN = 'zeropt_game'
TEST_UID = 'kiemthu01'

SECRETS = os.path.join(ROOT, 'build', 'secrets')
F_SQLPW = os.path.join(SECRETS, 'sql-game.txt')
F_TESTPW = os.path.join(SECRETS, 'test-account.txt')
SRV = os.path.join(ROOT, 'server')
CONF = os.path.join(SRV, 'database.conf')
FILES = {   # server/ filename -> built binary path
    'Database.dll': os.path.join(ROOT, 'build', 'dll', 'Database', 'Database.dll'),
    'Clan.dll': os.path.join(ROOT, 'build', 'dll', 'Clan', 'Clan.dll'),
    'World.exe': os.path.join(ROOT, 'build', 'server', 'World.exe'),
}
# Original DLLs (analysis copies, byte-identical to archive originals).
ORIG_REF = {
    'Database.dll': os.path.join(ROOT, 're', 'work', 'Database', 'Database.dll'),
    'Clan.dll': os.path.join(ROOT, 're', 'work', 'Clan', 'Clan.dll'),
}
RX_SQLPW = re.compile(r'^[A-Za-z0-9._!@#-]{12,64}$')
RX_UID = re.compile(r'^[A-Za-z][A-Za-z0-9]{0,19}$')
RX_PW = re.compile(r'^[A-Za-z0-9]{1,11}$')
USER = os.environ['USERDOMAIN'] + '\\' + os.environ['USERNAME']


def md5(p):
    if not os.path.exists(p):
        return None
    return hashlib.md5(open(p, 'rb').read()).hexdigest()


def md5n(p):
    h = md5(p)
    return h[:12] if h else '(missing)'


def new_password(n, extra_chars):
    """Random string with upper, lower, and digit (CHECK_POLICY). Excludes ; ' \" $ whitespace."""
    alphabet = string.ascii_letters + string.digits + extra_chars
    while True:
        pw = ''.join(secrets.choice(alphabet) for _ in range(n))
        if any(c.islower() for c in pw) and any(c.isupper() for c in pw) and any(c.isdigit() for c in pw):
            return pw


def lock_acl(path, is_dir=False):
    """Restrict ACL to current user, Administrators, SYSTEM. Exits on failure."""
    # Directory: (OI)(CI) lets new files inherit; avoid /T which strips inherited rights on files.
    k = ':(OI)(CI)F' if is_dir else ':F'
    r = subprocess.run(['icacls', path, '/inheritance:r', '/grant:r', USER + k, '*S-1-5-32-544' + k,
                        '*S-1-5-18' + k], capture_output=True, text=True, errors='replace')
    if r.returncode:
        raise SystemExit('icacls %s failed rc=%d: %s' % (path, r.returncode, r.stdout + r.stderr))
    if is_dir:
        for name in os.listdir(path):
            p = os.path.join(path, name)
            if os.path.isfile(p):
                lock_acl(p)


def ensure_secrets_dir():
    os.makedirs(SECRETS, exist_ok=True)
    lock_acl(SECRETS, is_dir=True)


def read_secret(p):
    if not os.path.exists(p):
        raise SystemExit('Missing %s: run `password` / `test-account` first' % p)
    return open(p, encoding='ascii').read().strip()


def read_sqlpw():
    pw = read_secret(F_SQLPW)
    if not RX_SQLPW.match(pw):
        raise SystemExit('%s: password has characters outside [A-Za-z0-9._!@#-] or invalid length' % F_SQLPW)
    return pw


def write_secret(p, s):
    ensure_secrets_dir()
    open(p, 'w', encoding='ascii').write(s + '\n')
    lock_acl(p)


def sqlcmd(args, vars_dict):
    """vars_dict: {name: value} passed via env (sqlcmd expands $(name)), never CLI args."""
    env = dict(os.environ, **vars_dict)
    r = subprocess.run([SQLCMD, '-S', SERVER_SQL, '-b', '-f', '65001'] + args,
                       capture_output=True, text=True, encoding='utf-8', errors='replace', env=env)
    out = (r.stdout + r.stderr).strip()
    for v in vars_dict.values():
        out = out.replace(v, '***')
    return r.returncode, out


def cmd_password():
    if os.path.exists(F_SQLPW) and not ROTATE:
        ensure_secrets_dir()
        print('SQL login password already exists: kept (%s). Pass --rotate to regenerate' % F_SQLPW)
        return
    write_secret(F_SQLPW, new_password(24, '-_.!@#'))
    print('Generated SQL login password in %s (not printed). Run `sql` and `conf` immediately' % F_SQLPW)


def cmd_sql():
    pw = read_sqlpw()
    rc, out = sqlcmd(['-E', '-i', os.path.join(ROOT, 'tools', 'sql', 'create-game-login.sql')],
                     {'DbPassword': pw})
    print(out)
    print('sqlcmd rc=%d' % rc)
    if rc:
        raise SystemExit(1)


def cmd_conf():
    pw = read_sqlpw()
    r = subprocess.run(['git', '-C', ROOT, 'check-ignore', '-q', 'server/database.conf'])
    if r.returncode:
        raise SystemExit('git does NOT ignore server/database.conf: check .gitignore first, nothing written')
    src = open(os.path.join(ROOT, 'source', 'SrcDll', 'database.conf.example'), 'rb').read()
    repls = [(b'\nServer=\n', b'\nServer=(local)\n'), (b'\nPassword=\n', ('\nPassword=%s\n' % pw).encode()),
             (b'\nUser=zeropt_game\n', ('\nUser=%s\n' % LOGIN).encode()), (b'\nAuth=sql\n', b'\nAuth=sql\n')]
    for old, new in repls:
        if src.count(old) != 1:
            raise SystemExit('database.conf.example: expected exactly 1 match for %r' % old)
        src = src.replace(old, new)
    src = src.replace(b'; database.conf.example - ', b'; database.conf (tools/deploy-local-test.py) - ', 1)
    # Lock ACL while file is still empty before writing password bytes.
    if os.path.exists(CONF):
        subprocess.run(['icacls', CONF, '/grant', USER + ':F'], capture_output=True)
    open(CONF, 'wb').close()
    try:
        lock_acl(CONF)
    except SystemExit:
        os.remove(CONF)
        raise
    open(CONF, 'wb').write(src)
    print('Wrote %s (ACL: current user, Administrators, SYSTEM)' % CONF)


def cmd_test_account():
    is_new = not os.path.exists(F_TESTPW)
    if is_new:
        write_secret(F_TESTPW, '%s %s' % (TEST_UID, new_password(10, '')))
    uid, pw = read_secret(F_TESTPW).split()
    if not RX_UID.match(uid) or not RX_PW.match(pw):
        raise SystemExit('%s: invalid userid / password characters or length' % F_TESTPW)
    rc, out = sqlcmd(['-E', '-d', 'AccountDB', '-i', os.path.join(ROOT, 'tools', 'sql', 'create-test-account.sql')],
                     {'UserId': uid, 'DbPassword': pw})
    print(out)
    print('sqlcmd rc=%d; test account: %s, password in %s' % (rc, uid, F_TESTPW))
    if rc:
        raise SystemExit(1)
    if is_new and 'ACCOUNT-EXISTS' in out:
        raise SystemExit('Password file was newly generated but account already exists in DB: mismatch. '
                         'Delete the DB account or restore the previous secret file.')


def check_writable(p):
    """Probe write access without altering bytes: stop cleanly if locked by a running process."""
    try:
        with open(p, 'r+b'):
            pass
    except OSError as e:
        raise SystemExit('Cannot write %s (%s): stop World.exe / locking process and retry' % (p, e))


def cmd_install():
    for name, built in FILES.items():
        if not os.path.exists(built):
            raise SystemExit('Missing built binary %s: run tools/build-dll.sh / tools/build.sh' % built)
    # Validate everything before touching server/.
    for name, built in FILES.items():
        dest = os.path.join(SRV, name)
        goc = dest + '.goc'
        h, hb, hg = md5(dest), md5(built), md5(goc)
        if hg is None:
            if h is None or h == hb:
                raise SystemExit('%s: missing .goc backup and server/ already has built binary (or missing): '
                                 'restore original from archives RAR (D011).' % name)
            ref = ORIG_REF.get(name)
            if ref and md5(ref) and h != md5(ref):
                raise SystemExit('%s: server/ does not match reference original in %s: aborting' % (name, ref))
        elif h not in (hg, hb):
            raise SystemExit('%s: server/ (%s) matches neither .goc nor built binary: aborting' % (name, md5n(dest)))
        if h is not None:
            check_writable(dest)
    for name, built in FILES.items():
        dest = os.path.join(SRV, name)
        goc = dest + '.goc'
        if not os.path.exists(goc):
            tmp = goc + '.tmp'
            shutil.copy2(dest, tmp)
            if md5(tmp) != md5(dest):
                os.remove(tmp)
                raise SystemExit('%s: .goc copy MD5 mismatch, aborting' % name)
            os.replace(tmp, goc)
            print('Backed up original: %s.goc (%s)' % (name, md5n(goc)))
        print('Copy %s: %s -> %s' % (name, md5n(dest), md5n(built)))
        shutil.copy2(built, dest)


def cmd_rollback():
    missing = [name for name in FILES if not os.path.exists(os.path.join(SRV, name) + '.goc')]
    if missing:
        raise SystemExit('Missing .goc backup(s) for %s: aborting without changes' % ', '.join(missing))
    for name in FILES:
        check_writable(os.path.join(SRV, name))
    for name in FILES:
        dest = os.path.join(SRV, name)
        print('Restore %s: %s -> %s' % (name, md5n(dest), md5n(dest + '.goc')))
        shutil.copy2(dest + '.goc', dest)
    print('Note: original DLLs retain the backdoor (K005); do not expose port 12874 to untrusted networks.')


def cmd_status():
    print('%-14s %-14s %-14s %-14s' % ('file', 'server/', 'built', '.goc'))
    for name, built in FILES.items():
        dest = os.path.join(SRV, name)
        print('%-14s %-14s %-14s %-14s' % (name, md5n(dest), md5n(built), md5n(dest + '.goc')))
    print('database.conf:', 'present' if os.path.exists(CONF) else 'missing')


COMMANDS = {'password': cmd_password, 'sql': cmd_sql, 'conf': cmd_conf, 'test-account': cmd_test_account,
            'install': cmd_install, 'rollback': cmd_rollback, 'status': cmd_status}
if CMD not in COMMANDS:
    print(__doc__)
    sys.exit(2)
COMMANDS[CMD]()
