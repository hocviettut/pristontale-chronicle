// Exports_K2.h - export prototypes for part K2, wave 2 (005-03).
// Implementations: K2.cpp. Arity and types derived from disassembly (arg_N, usage),
// cross-checked with intra-DLL call sites and LPFN_* typedefs in DllServer.cpp.
#pragma once

// 0x1000F2C0. Reads UsePeriod from <c>GameUser by userid/ServerName/GPCode (AccountDB).
// Returns UsePeriod, or 0 if no row / NULL / error. lpszCID unused; lpszFlag used only in error log.
// Callers: UserUseTime, UserUseTimeAuto (push 5 args).
DLLEXPORT int UserUseTimeResult(char *lpszPID, char *lpszCID, char *lpszServerName,
								char *lpszGPCode, char *lpszFlag);

// 0x1000FB20. Inserts one row into GameLogDB..UserUseTimeLog<YY><MM>. Returns 1 if Execute ran.
// No intra-DLL callers. lpszFlag used only in error log.
DLLEXPORT int UserUseTimeLog(char *lpszUserID, char *lpszGameLogonID, char *lpszIP,
							 char *lpszServerName, char *lpszGPCode, int nUsePeriod,
							 char *lpszFlag);

// 0x100100B0. Logs only, returns 0. Matches LPFN_PCRNoReservProduct (long return type).
DLLEXPORT int PCRNoReservProduct(int lpszRNo, char *lpszGPCode);

// 0x100100E0. Returns 1 (copied BusinessName, BAddress1), 0 (no row), or -1 (error).
// Phase 009 Step 3c: out-buffer contract. No caller anywhere (World.exe or this DLL, K025), so the
// contract is the column width + 1: PCBangMember.BusinessName varchar(100). BAddress1 is not a column of
// PCBangMember in the comparison schema (the query fails there); 101 follows BusinessName and the
// SoD2DB BAddress1 varchar(100) column the value was meant for. Values that do not fit: neither buffer
// is written, -1.
#define GETPCBANGINFO2_NAME_OUT		101
#define GETPCBANGINFO2_ADDR_OUT		101
DLLEXPORT int GetPCBangInfo2(int nPMNo, char *lpszBusinessName, char *lpszBAddress1);

// 0x10010A90, 0x10011240. Returns PMNo / RNo for IP (0 if none), or -1 on error.
DLLEXPORT int CurrentIPSearchPMNo(char *lpszIP);
DLLEXPORT int CurrentIPSearchRNo(char *lpszIP);

// 0x100119F0, 0x100139B0. Parameters match LPFN_WithSODRecordRanks (13 params; DllServer resolves
// "WithSOD2RecordRanks"). Always returns 0. lpszIP unused.
DLLEXPORT int WithSODRecordRanks(char *lpszUserID, char *lpszCharName, int CharType, int point,
								 int KillCount, int GLevel, int TotalPoint, int TotalUser,
								 int SuccessUser, int PCRNo, char *lpszGPCode, char *lpszIP,
								 long servertime);
DLLEXPORT int WithSOD2RecordRanks(char *lpszUserID, char *lpszCharName, int CharType, int point,
								  int KillCount, int GLevel, int TotalPoint, int TotalUser,
								  int SuccessUser, int PCRNo, char *lpszGPCode, char *lpszIP,
								  long servertime);

// 0x100124D0. Matches LPFN_ClanMoney. Returns ClanMoney (after add/subtract), or -1 if initial read fails.
DLLEXPORT int ClanMoney(char *lpszPID, char *GameLogonID, int lpszClanMoney, int Gubun);

// 0x10014450. Inserts one row into PCRoomLog..PCUseTimeLog<YY><MM>. Returns 1 if Execute ran.
// Callers: PCUse, SQLLogout (push 7 args).
DLLEXPORT int PCUseTimeLog(int nRNo, char *lpszUserID, char *lpszIP, char *lpszServerName,
						   char *lpszGPCode, int nUsePeriod, char *lpszSNo);

// 0x10014980. Returns RNo if PCHelp row exists (RNo = nRNo, PCode = 0), else 0.
DLLEXPORT int PCHelpSearch(int nRNo);
