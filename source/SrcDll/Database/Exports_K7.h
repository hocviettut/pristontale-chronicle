// Exports_K7.h - export prototypes for part K7, wave 2 (005-03).
// Implementations: K7.cpp. Signatures derived from disassembly (arity and [ebp+arg_N] usage).
#pragma once

// Item log packets: LOGITEM, LOGGIFTITEM, LOGITEM_TRADE in LogItem.h (merged 005-03).

// 0x10030CB0. Inserts row into GameLogDB..GameOnRecord (nFlag 1) / GameOutRecord (nFlag > 1).
DLLEXPORT int GameOnOut(char *lpszUserID, char *lpszGPCode, char *lpszIP, char *lpszGuid,
						time_t tTime, int nFlag, int nPCRNo);
// 0x10031310. Returns TCode (0 if absent). lpszServerName unused.
DLLEXPORT int GetTCode(char *lpszCharName, char *lpszTCharName, char *lpszServerName, time_t tTime);
// 0x10031C10. Inserts TCode row then returns GetTCode(...).
DLLEXPORT int SetTCode(char *lpszCharName, char *lpszTCharName, char *lpszServerName, time_t tTime);
// 0x100321A0. lpszPID unused.
DLLEXPORT int LogITEMRecord2(char *lpszPID, LOGITEM *lpLogItem);
// 0x10032CD0. lpszPID unused.
DLLEXPORT int LogITEMTradeRecord2(char *lpszPID, LOGITEM_TRADE *lpLogItem);
// 0x10033770. 0: DB MXLevel > nMXLevel; 1: nMXExp > MXExp; -1 error; otherwise 0.
DLLEXPORT int GetGameUserMX(char *lpszUserID, int nMXLevel, __int64 nMXExp);
// 0x10034170. Returns 1 if UPDATE ran, 0 on error.
DLLEXPORT int SetGameUserMX(char *lpszUserID, char *lpszMXServer, char *lpszMXChar,
							int nMXLevel, int nMXType, __int64 nMXExp);
// 0x10034600. lpszServerName unused (uses GetServerName). Always returns 0.
DLLEXPORT int CharRecordLog(char *lpszPID, int nCharType, char *lpszLID, char *lpszGPCode,
							char *lpszIP, char *lpszServerName, int nGameLevel, __int64 nExp,
							int nGameMoney, int nFlag);
// 0x10034E20. 1 if Country_KR has exactly one matching row (RecordCount == 1), else 0 (including ADO errors).
// CException (D006) catch also returns 1 (1003546D).
DLLEXPORT int GetCountryIP(char *lpszIP, char *lpszCode);
// 0x1003C5D0. 1 success, -2 error. lpszIP unused.
DLLEXPORT int UserUseTime(char *lpszPID, char *lpszCID, char *lpszIP, char *lpszServerName,
						  char *lpszGPCode, int nUseTime, char *pFlag);
// 0x1003CB10. Like UserUseTime, differs only in log string.
DLLEXPORT int UserUseTimeAuto(char *lpszPID, char *lpszCID, char *lpszIP, char *lpszServerName,
							  char *lpszGPCode, int nUseTime, char *pFlag);
// 0x1003D050. Calls SearchChannelDetail up to 3 times, returns last result.
DLLEXPORT int SearchChannel(char *lpszUserID);
// 0x1003D0F0. Copies g_szServerName to lpszServerName if empty.
DLLEXPORT int PCUse(char *lpszPID, char *lpszGPCode, char *lpszServerName, char *lpszIP,
					int nRNo, char *s_guid);
// 0x1003D2A0. Param order verified against disassembly in 005-04: 7 params; arg_C is minutes (%d),
// arg_10 is IP, arg_18 read only by catch funclet (printed as %d); arg_8 and arg_14 unread; arg_4 only
// copied to local buffer. LPFN_PCUseTime typedef in DllServer.cpp (GPCode, UseTime, IP) mismatched:
// fixed server-side in phase 008 (D015). World.exe never calls it (GetProcAddress only).
DLLEXPORT int PCUseTime(char *lpszPID, char *lpszCID, char *lpszServerName, int nUseTime,
						char *lpszIP, char *lpszUnused, char *pFlag);
// 0x1003D730. Reads first RegIPAddress Active='3' row for userid, copies GPCode / Pid,
// adds IPAddress1..3 to IP list. Returns RNo; 0 no row; -1 ADO error.
// Phase 009: out-buffer contract. World.exe does not call it (K025); the only caller is PCCheck
// (K8.cpp), whose buffers are declared with these sizes. GPCode is RegIPAddress.GPCode char(10) (10
// characters with its padding); Pid is not in the comparison schema (the 006 fixtures add it as varchar(20)); its size is the caller's 26.
// A value that does not fit returns -1.
#define PCSEARCHRESERVE_GPCODE_OUT	12
#define PCSEARCHRESERVE_PID_OUT		26
DLLEXPORT int PCSearchReserve(char *lpszUserID, char *lpszGPCode, char *lpszPid);
