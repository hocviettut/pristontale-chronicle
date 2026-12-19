-- ServerDB reconstructed from SQL queries in source/SrcServer/src/Server/OnSever.cpp
-- (no original backup exists). Column names match source; column types and lengths are inferred.
-- Leading ID IDENTITY column: "INSERT INTO X VALUES (...)" without an explicit column list
-- skips IDENTITY automatically, while "SELECT *" indexes columns 3, 4 as expected by code.

IF DB_ID('ServerDB') IS NOT NULL
BEGIN
    RAISERROR('ServerDB already exists; skipping creation.', 16, 1);
    RETURN;
END
GO
CREATE DATABASE ServerDB;
GO
USE ServerDB;
GO

-- OnSever.cpp:20417  INSERT INTO Security ([AccountId],[IP],[Date],[Protocol])
CREATE TABLE Security (
    ID        INT IDENTITY(1,1) PRIMARY KEY,
    AccountId VARCHAR(64),
    IP        VARCHAR(32),
    [Date]    DATETIME,
    Protocol  VARCHAR(256)
);

-- OnSever.cpp:20664  INSERT INTO CheatLog VALUES (IP, Account, ActionType, CheatID, Log, DateTime)
CREATE TABLE CheatLog (
    ID          INT IDENTITY(1,1) PRIMARY KEY,
    IP          VARCHAR(32),
    AccountName VARCHAR(64),
    ActionType  INT,
    CheatID     INT,
    CheatLog    VARCHAR(1024),
    [Date]      VARCHAR(64)
);

-- OnSever.cpp:20736 INSERT (CharacterName,TimeLeft,ItemType); 22520 SELECT * reads col 3 = TimeLeft, 4 = ItemType
CREATE TABLE PremiumData (
    ID            INT IDENTITY(1,1) PRIMARY KEY,
    CharacterName VARCHAR(32),
    TimeLeft      INT,
    ItemType      INT
);

-- OnSever.cpp:22550 INSERT INTO PVP VALUES (accountId, name, Level, 0, 0, JOB_CODE, 0)
-- Other queries reference Name, Lvl, Kills, Deads, Class, Points.
CREATE TABLE PVP (
    ID          INT IDENTITY(1,1) PRIMARY KEY,
    AccountName VARCHAR(32),
    Name        VARCHAR(32),
    Lvl         INT,
    Kills       INT,
    Deads       INT,
    Class       INT,
    Points      INT
);

-- OnSever.cpp:22447 SELECT * reads col 2 = Size, 3 = Address (string), 4 = CheckSum
CREATE TABLE FunctionChecksumList (
    ID       INT IDENTITY(1,1) PRIMARY KEY,
    Size     INT,
    Address  VARCHAR(32),
    CheckSum INT
);

-- OnSever.cpp:22473 SELECT TOP 50 * ... ORDER BY ID; reads col 2 = window title (50 chars)
CREATE TABLE WindowCheatList (
    ID         INT IDENTITY(1,1) PRIMARY KEY,
    WindowName VARCHAR(50)
);
GO
