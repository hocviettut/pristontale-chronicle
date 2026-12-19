// Exports_K3.h - export prototypes for part K3, wave 2 (005-03).
// Implementations: K3.cpp. Signatures derived from disassembly ([ebp+arg_N], including catch funclets)
// and callers (PCCheck, PCIPChangeLog, PCSearchReserve, PCUseTime).
// All 11 functions query PCRoom DB (g_szPCDB*).
#pragma once

// 0x100151A0. RNo of IP with expiring plan: DATEDIFF(day, now, DisuseDay) = nDay or UsePeriod < nUsePeriod.
// Returns RNo (exactly 1 row) or 0.
DLLEXPORT int PCDisSearch(int nDay, int nUsePeriod, char *lpszIP);

// 0x100159C0. Inserts PCHelp (RNo, getdate()). Returns 1 if Execute ran, else 0.
DLLEXPORT int PCHelp(int nRNo);

// 0x10015E60. Active plan for RNo in RegIPAddress (Active='1').
// lpszGPCode receives GPCode; lpszDisuseDay receives DisuseDay text (_bstr_t of DATE) or "-1";
// lpszUsePeriod receives UsePeriod or "-1". Returns 1 if found, -5 expired, 0 missing/error.
// Phase 009: out-buffer contract (no caller in World.exe or this DLL): RegIPAddress.GPCode char(10) + 1;
// DisuseDay is a datetime turned into text by _bstr_t (locale date + time, no column width; 32 leaves
// room for every common format); UsePeriod int as text (11) + 1.
#define PCSEARCHGPCODE_GPCODE_OUT		11
#define PCSEARCHGPCODE_DISUSEDAY_OUT	32
#define PCSEARCHGPCODE_USEPERIOD_OUT	12
DLLEXPORT int PCSearchGPCode(int nRNo, char *lpszGPCode, char *lpszDisuseDay, char *lpszUsePeriod);

// 0x10016FD0. Looks up PC bang by IP (RegIPAddress with RNo in IPList for IP, Active='1').
// Returns 1 valid, -5 expired (DisuseDay < now), -6 UsePeriod <= 0, 0 not found, -1 ADO error.
// lpszPCRNo / lpszUserID / lpszGPCode / lpszUsePeriod receive strings; lpszDisuseDay receives "%d" (time_t) or "0".
// Phase 009: out-buffer contract = the smallest buffer of its two callers, SQLLogon (Logon.cpp: szPCRNo[12],
// szPCInfo[25], szPCGPCode[20], szPCDisuseDay[20], szPCUsePeriod[24]) and PCCheck (K8.cpp: szPCRNo[12],
// szPCUserID[26], szPCGPCode[12], szDisuseDay[20], szUsePeriod[12]); PCCheck's szPCRNo is now 12 (was 10), so
// PCRNo 12 holds any int as text.
#define PCSEARCHIP_PCRNO_OUT		12
#define PCSEARCHIP_USERID_OUT		25
#define PCSEARCHIP_GPCODE_OUT		12
#define PCSEARCHIP_DISUSEDAY_OUT	20
#define PCSEARCHIP_USEPERIOD_OUT	12
DLLEXPORT int PCSearchIP(char *lpszIP, char *lpszPCRNo, char *lpszUserID, char *lpszGPCode,
						 char *lpszDisuseDay, char *lpszUsePeriod);

// 0x10018580. RNo for IP in IPList (0 unless exactly 1 matching row).
DLLEXPORT int PCSearchIPRNo(char *lpszIP);

// 0x10018ED0. Inserts IPChangeLog. Empty strings / 0 integers become SQL NULL.
// nFlag (param 19) is used only in error log. Returns 1 if Execute ran, else 0.
DLLEXPORT int PCInsIPChangeLog(char *lpszUserID, char *lpszMinNum, char *lpszGPCode,
							   char *lpszIPAddress1, char *lpszIPAddress2, char *lpszIPAddress3,
							   char *lpszBonusIP, int nIPCount, int nAddIPCount,
							   char *lpszRegistDay, char *lpszDisuseDay, int nUsePeriod,
							   int nIdx, int nRNo, char *lpszPMNo, char *lpszPPMNo,
							   char *lpszPid, char *lpszFlag, int nFlag);

// 0x10019BD0. Adds IP or range "a.b.c.d-e" into IPList (PMNo, RNo, IP). nFlag used only in error log.
// Returns 1 if connection opened, else 0.
DLLEXPORT int PCInsIPList(char *lpszPMNo, int nRNo, char *lpszIPRange, int nFlag);

// 0x1001A250. DELETE IPList by RNo. nFlag used only in error log.
DLLEXPORT int PCDelIPList(int nRNo, int nFlag);

// 0x1001A7A0. DELETE RegIPAddress by userid, RNo. nFlag used only in error log.
DLLEXPORT int PCDelRegIP(char *lpszUserID, int nRNo, int nFlag);

// 0x1001ACF0. UPDATE RegIPAddress SET Active='1' by userid, RNo. nFlag used only in error log.
DLLEXPORT int PCUPDateRegIP(char *lpszUserID, int nRNo, int nFlag);

// 0x1001B240. Active Event row for IP (Active='1'). Returns ENo (exactly 1 row) or 0.
DLLEXPORT int SearchEvent(char *lpszIP);
