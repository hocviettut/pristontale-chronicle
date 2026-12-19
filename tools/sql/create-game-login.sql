-- create-game-login.sql - dedicated SQL login for Database.dll / Clan.dll instead of `sa` (D014, phase 007).
--
-- TEMPLATE ONLY. Run via SQL admin using an environment/sqlcmd variable for the password (never store here):
--   set DbPassword=<new password>   (env var avoids command-line leakage; or -v DbPassword=...)
--   sqlcmd -S <host\instance> -E -b -f 65001 -i tools\sql\create-game-login.sql
-- (-f 65001: file is UTF-8.) If DbPassword is not set, sqlcmd stops on undefined variable.
-- If run in SSMS without SQLCMD mode enabled, $(DbPassword) stays literal and the guard below aborts immediately.
-- Single batch (no GO), so RETURN aborts the whole script.
-- Afterward set the matching password in [Default] Password in database.conf (User=zeropt_game, Auth=sql).
--
-- To use Windows auth instead (Auth=windows in .conf): replace CREATE LOGIN with
-- CREATE LOGIN [HOST\service-account] FROM WINDOWS and update @login below.
--
-- Permission scope:
-- - Only the 9 game DBs opened by Database.dll / Clan.dll (@dbs list): db_datareader + db_datawriter.
--   No EXECUTE (DLLs call no stored procedures), no sysadmin, no db_owner, no DDL.
-- - NEVER touch the unrelated `account` database on the default instance (K001): omitted from @dbs
--   and explicitly blocked below.
-- - World.exe opens its own DBs (ServerDB...) separately outside this script's scope.

SET NOCOUNT ON;
SET XACT_ABORT ON;

-- Guard against SSMS without SQLCMD mode where $(DbPassword) would stay unexpanded as a literal password.
IF N'$(DbPassword)' = N'$' + N'(DbPassword)'
BEGIN
    RAISERROR(N'Run via sqlcmd -v DbPassword=... (see header). Aborted without changes.', 16, 1);
    RETURN;
END;

DECLARE @login sysname = N'zeropt_game';

-- Game DBs (backup archive names, tools/db/load-db.py) = Database= values in database.conf.
DECLARE @dbs TABLE (name sysname NOT NULL PRIMARY KEY);
INSERT INTO @dbs (name) VALUES
    (N'AccountDB'),     -- [AccountDB]
    (N'BillingDB'),     -- [BillingDB]
    (N'GameLogDB'),     -- [LogDB]
    (N'BillingLogDB'),  -- [BillingLogDB]
    (N'PCRoom'),        -- [PCDB]
    (N'PCRoomLog'),     -- [PCLogDB]
    (N'ItemLogDB'),     -- [ItemLogDB]
    (N'ClanDB'),        -- [ClanDB]
    (N'SoD2DB');        -- [SODDB]

IF EXISTS (SELECT 1 FROM @dbs WHERE LOWER(name) = N'account')
BEGIN
    RAISERROR(N'Unrelated `account` database found in list (K001): aborted.', 16, 1);
    RETURN;
END;

-- 1. Login (in master). Updates password if already present. Literal name must match @login.
-- Password must not contain single quotes (sqlcmd substitutes $(DbPassword) verbatim into literal).
IF SUSER_ID(N'zeropt_game') IS NULL
BEGIN
    CREATE LOGIN [zeropt_game] WITH PASSWORD = N'$(DbPassword)',
        DEFAULT_DATABASE = [AccountDB], CHECK_POLICY = ON, CHECK_EXPIRATION = OFF;
    PRINT N'Created login ' + @login;
END
ELSE
BEGIN
    ALTER LOGIN [zeropt_game] WITH PASSWORD = N'$(DbPassword)';
    PRINT N'Login ' + @login + N' already exists: password updated';
END;

-- 2. Database user + roles in each game DB.
DECLARE @db sysname, @proc nvarchar(300), @sql nvarchar(max);
DECLARE @qlogin nvarchar(300) = QUOTENAME(@login);   -- EXEC proc arg must be a variable, not an expression
DECLARE c CURSOR LOCAL FAST_FORWARD FOR SELECT name FROM @dbs ORDER BY name;
OPEN c;
FETCH NEXT FROM c INTO @db;
WHILE @@FETCH_STATUS = 0
BEGIN
    IF DB_ID(@db) IS NULL
        PRINT N'Skipped ' + @db + N': database not found';
    ELSE
    BEGIN
        -- <db>.sys.sp_executesql executes statements in that database's context.
        SET @proc = QUOTENAME(@db) + N'.sys.sp_executesql';
        SET @sql = N'
            IF USER_ID(@u) IS NULL
                EXEC (N''CREATE USER '' + @qu + N'' FOR LOGIN '' + @qu);
            EXEC (N''ALTER ROLE db_datareader ADD MEMBER '' + @qu);
            EXEC (N''ALTER ROLE db_datawriter ADD MEMBER '' + @qu);';
        EXEC @proc @sql, N'@u sysname, @qu nvarchar(300)', @u = @login, @qu = @qlogin;
        PRINT N'Granted permissions on ' + @db;
    END;
    FETCH NEXT FROM c INTO @db;
END;
CLOSE c;
DEALLOCATE c;

-- 3. Verify login holds no server-level roles (not sysadmin).
IF EXISTS (SELECT 1 FROM sys.server_role_members m
           JOIN sys.server_principals p ON p.principal_id = m.member_principal_id
           WHERE p.name = @login)
    RAISERROR(N'Login %s holds a server role: remove it (unneeded by DLLs).', 16, 1, @login);
