"""Verify permissions of SQL login zeropt_game (007-02). Never prints passwords. Exits 1 on any failure.

Usage: python -I -X utf8 tools/check-sql-login.py <project_root>
- Via Windows auth: login exists, holds no server roles, and has a user in exactly the 9 game DBs.
- Via the login itself (password passed via SQLCMDPASSWORD env var): can read AccountDB, not
  sysadmin, and CANNOT access the unrelated `account` DB on the instance (K001).
- Test player account is not stuck with inuse=1 (counts only, prints no row details).
"""
import os
import subprocess
import sys

ROOT = os.path.normpath(sys.argv[1])
SQLCMD = r'C:\Program Files\Microsoft SQL Server\Client SDK\ODBC\170\Tools\Binn\SQLCMD.EXE'
LOGIN = 'zeropt_game'
DBS = {'AccountDB', 'BillingDB', 'BillingLogDB', 'ClanDB', 'GameLogDB', 'ItemLogDB', 'PCRoom', 'PCRoomLog', 'SoD2DB'}
pw = open(os.path.join(ROOT, 'build', 'secrets', 'sql-game.txt'), encoding='ascii').read().strip()
failures = 0


def run(args, env=None):
    r = subprocess.run([SQLCMD, '-S', '.', '-b', '-h', '-1', '-W'] + args, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', env=env)
    return r.returncode, (r.stdout + r.stderr).replace(pw, '***').strip()


def check(cond, msg):
    global failures
    print('  [%s] %s' % ('PASS' if cond else 'FAIL', msg))
    if not cond:
        failures += 1


rc, out = run(['-E', '-Q', "SET NOCOUNT ON; SELECT COUNT(*) FROM sys.server_role_members m JOIN sys.server_principals p "
               "ON p.principal_id=m.member_principal_id WHERE p.name='%s'" % LOGIN])
check(rc == 0 and out.strip() == '0', 'login belongs to no server roles (%s)' % out.strip())
q = ("SET NOCOUNT ON; DECLARE @s nvarchar(max)=N''; SELECT @s=@s+N'IF EXISTS (SELECT 1 FROM '+QUOTENAME(name)+"
     "N'.sys.database_principals WHERE name=''%s'') PRINT '''+name+N''';' FROM sys.databases WHERE state=0; EXEC(@s)" % LOGIN)
rc, out = run(['-E', '-Q', q])
present = set(out.split())
check(rc == 0 and present == DBS, 'user present in exact 9 game DBs (%d DBs; extra: %s; missing: %s)'
      % (len(present), sorted(present - DBS), sorted(DBS - present)))

env = dict(os.environ, SQLCMDPASSWORD=pw)
rc, out = run(['-U', LOGIN, '-d', 'AccountDB', '-Q', 'SET NOCOUNT ON; SELECT COUNT(*) FROM sys.tables'], env)
check(rc == 0, '%s can read AccountDB (rc=%d)' % (LOGIN, rc))
rc, out = run(['-U', LOGIN, '-Q', "SET NOCOUNT ON; SELECT IS_SRVROLEMEMBER('sysadmin')"], env)
check(rc == 0 and out.strip() == '0', '%s is not sysadmin (%s)' % (LOGIN, out.strip()))
rc, out = run(['-U', LOGIN, '-Q', 'SET NOCOUNT ON; SELECT COUNT(*) FROM account.sys.tables'], env)
check(rc != 0 and '916' in out, '%s CANNOT access unrelated account DB (rc=%d, %s)'
      % (LOGIN, rc, 'error 916' if '916' in out else out[:120]))

f = os.path.join(ROOT, 'build', 'secrets', 'test-account.txt')
if os.path.exists(f):
    uid = open(f, encoding='ascii').read().split()[0]
    rc, out = run(['-E', '-d', 'AccountDB', '-Q', "SET NOCOUNT ON; SELECT COUNT(*) FROM %sGameUser WHERE userid='%s' "
                   "AND inuse='0'" % (uid[0].upper(), uid)])
    check(rc == 0 and out.strip() == '1', 'test account %s exists with inuse=0 (%s)' % (uid, out.strip()))

print('Result: %s' % ('PASS' if failures == 0 else '%d FAIL' % failures))
sys.exit(1 if failures else 0)
