-- create-test-account.sql - test player account for login verification (007-02). Local test machine only.
--
-- Invoked by tools/deploy-local-test.py test-account (UserId, DbPassword passed via sqlcmd env vars).
-- - Table name comes from userid's leading letter (matching Database.dll GetGameUserTable): X -> XGameUser.
--   Script accepts only letter-prefixed userids.
-- - Fields match existing backup accounts: GPCode PTP-RUD001, DisuseDay 2030-01-01
--   (DLLs use 32-bit time_t: dates past 2038 overflow/expire), all flags 0.
-- - Password max 11 chars (SQLLogon copies into szPasswd[12]).
-- - Never overwrites an existing account and never reads/prints other account rows.

SET NOCOUNT ON;
SET XACT_ABORT ON;

IF N'$(DbPassword)' = N'$' + N'(DbPassword)' OR N'$(UserId)' = N'$' + N'(UserId)'
BEGIN
    RAISERROR(N'Run via sqlcmd -v UserId=... DbPassword=...', 16, 1);
    RETURN;
END;

DECLARE @uid varchar(32) = '$(UserId)', @pw varchar(32) = '$(DbPassword)';
IF LEN(@pw) > 11 OR LEN(@pw) = 0
BEGIN
    RAISERROR(N'Password must be 1..11 characters.', 16, 1);
    RETURN;
END;
IF UPPER(LEFT(@uid, 1)) NOT BETWEEN 'A' AND 'Z'
BEGIN
    RAISERROR(N'userid must start with an ASCII letter.', 16, 1);
    RETURN;
END;

DECLARE @tbl sysname = UPPER(LEFT(@uid, 1)) + N'GameUser';
IF OBJECT_ID(N'AccountDB.dbo.' + QUOTENAME(@tbl)) IS NULL
BEGIN
    RAISERROR(N'Table %s not found in AccountDB.', 16, 1, @tbl);
    RETURN;
END;

DECLARE @sql nvarchar(max) = N'
IF EXISTS (SELECT 1 FROM AccountDB.dbo.' + QUOTENAME(@tbl) + N' WHERE userid = @uid)
    PRINT ''ACCOUNT-EXISTS: kept unchanged'';
ELSE
BEGIN
    INSERT INTO AccountDB.dbo.' + QUOTENAME(@tbl) + N'
        (userid, Passwd, GPCode, RegistDay, DisuseDay, inuse, Grade, EventChk, SelectChk, BlockChk,
         SpecialChk, Credit, DelChk)
    VALUES (@uid, @pw, ''PTP-RUD001'', GETDATE(), ''2030-01-01'', ''0'', ''0'', ''0'', ''0'', ''0'',
            ''0'', ''0'', ''0'');
    PRINT ''ACCOUNT-CREATED: added'';
END;';
EXEC sys.sp_executesql @sql, N'@uid varchar(32), @pw varchar(32)', @uid = @uid, @pw = @pw;
