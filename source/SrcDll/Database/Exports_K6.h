// Exports_K6.h - export prototypes for part K6, wave 2 (005-03).
// Implementations: K6.cpp. Signatures derived from each function's disassembly ([ebp+arg_N]).
// time_t: 4 bytes (_USE_32BIT_TIME_T), passed by value.
#pragma once

// 0x10029B90. BillingDB: nFlag 1 -> UPDATE_CHECK 'N' to 'U', 2 -> 'U' to 'Y'.
// lpszChannel is the table name. Returns 1 if Execute ran, else 0.
// Param types match Exports_G6a_extern.h (verified against disassembly).
DLLEXPORT int SetBilling(char *lpszUserID, char *lpszChannel, int nBillingNum,
						 char *lpszGPCode, int nFlag);

// 0x1002A150. BillingLogDB, inserts ChannelLog. Returns 1 if Execute ran, else 0.
DLLEXPORT int SetBillingLog(int nBillingNum, char *lpszChannel, char *lpszUserID,
							const char *lpszServer, const char *lpszCode,
							const char *lpszMemo);

// 0x1002A600. BillingLogDB, inserts GameUserLog. Same body as SetBillingLog.
DLLEXPORT int SetGameUserGPCodeLog(int nBillingNum, char *lpszChannel, char *lpszUserID,
								   const char *lpszServer, const char *lpszCode,
								   const char *lpszMemo);

// 0x1002AAB0. AccountDB, StartDay = current time. Returns 1 if Execute ran, else 0.
DLLEXPORT int SetStartDay(char *lpszUserID);

// 0x1002B030. AccountDB, LastDay = tLastDay, inuse = '0', RNo / SNo = NULL
// (filtered by ServerName). Returns 1 if Execute ran, -1 on error, 0 if closed.
DLLEXPORT int SetLastDayInuse(char *lpszUserID, time_t tLastDay, char *lpszServerName);

// 0x1002B550. AccountDB, EditDay = tEditDay. Returns 1 if Execute ran, else 0.
DLLEXPORT int SetEditDayPC(char *lpszUserID, time_t tEditDay);

// 0x1002BAD0. AccountDB, EditDay = current time, RNo = nRNo.
DLLEXPORT int SetEditDayRNoPC(char *lpszUserID, int nRNo);

// 0x1002C060. AccountDB, EditDay = tEditDay, RNo = nRNo.
DLLEXPORT int SetEditDayRNoPCTime(char *lpszUserID, int nRNo, time_t tEditDay);

// 0x1002C5D0. nType 0 -> StartDay, 1 -> LastDay; copies date string to lpszOut.
// Returns 0, or -1 (lpszOut = "-1") if absent.
// Note: original called Open on an uncreated _RecordsetPtr so it always jumped to catch (_com_error).
// Phase 009: out-buffer contract. No caller anywhere (World.exe does not call it, K025; nothing in this
// DLL does). StartDay / LastDay are datetime, so the text is the locale's date + time format, not a
// column width: callers pass at least GETSTARTLASTDAY_OUT bytes (the 006 cases pass 64). A value that
// does not fit gives "-1" / -1, as a missing value does.
#define GETSTARTLASTDAY_OUT		64
DLLEXPORT int GetStartLastDay(char *lpszUserID, char *lpszOut, int nType);

// 0x1002CF80. Returns DisuseDay (32-bit time_t in int), -1 if absent.
DLLEXPORT int GetUserDisuseDayTime(char *lpszUserID);

// 0x1002D8E0. Returns time_t in int, -1 if absent. lpszUserID used only in error log.
DLLEXPORT int GetPCDisuseDayTime(char *lpszUserID);

// 0x1002E230. nType 0 -> StartDay, 1 -> LastDay, 2 -> EditDay. Returns time_t in int,
// -1 if absent, 0 for other nType; catch (_com_error) returns 0, D006 catch returns 1.
DLLEXPORT int GetStartLastEditDayTime(char *lpszUserID, int nType);

// 0x1002F060. AccountDB, LastDay = current time, RNo = NULL.
DLLEXPORT int SetLastDay(char *lpszUserID);

// 0x1002F5E0. AccountDB, updates inuse and ServerName. Param 2 unused.
DLLEXPORT int GetGameUser(char *lpszUserID, int nUnused, char *lpszServerName, char *lpszInuse);

// 0x1002FB00. GameLogDB, inserts into HackLog<YY><MM>.
DLLEXPORT int Hacklog(char *lpszUserID, int nCharType, char *lpszGameLogonID, char *lpszGPCode,
					  int nHCode, char *lpszServerName, char *lpszIP);

// 0x10030120. GameLogDB, nType 1 -> latest LogonTime (LogonLog<YY><MM>),
// 2 -> LogoutTime (LogoutLog<YY><MM>). Writes to *lpSystemTime. Returns 0, -1 if absent.
DLLEXPORT int GetGameLogStartEndTime(char *lpszUserID, SYSTEMTIME *lpSystemTime, int nType);
