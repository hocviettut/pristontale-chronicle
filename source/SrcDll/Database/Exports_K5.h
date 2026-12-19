// Exports_K5.h - export prototypes for part K5, wave 2 (005-03).
// Implementations: K5.cpp. Arity and types derived from disassembly (cdecl, [ebp+arg_N]).
#pragma once

// Item log packets: LOGITEM, LOGGIFTITEM, LOGITEM_TRADE in LogItem.h (merged 005-03).

// 0x100237F0. Legacy LogITEMRecord (omits Flag 17-19 branches). lpszPID unused.
// Returns 0 (original leaves return value unset).
DLLEXPORT int LogITEMRecord_old(char *lpszPID, LOGITEM *lpLogItem);
// 0x10024940. Inserts each item in packet into S?LogITEM<YY><MM> in ItemLogDB.
// lpszPID unused. Returns 0 (original leaves return value unset).
DLLEXPORT int LogITEMRecord(char *lpszPID, LOGITEM *lpLogItem);
// 0x10025BD0. Legacy LogITEMTradeRecord: writes two rows per item (sender and receiver).
// lpszPID unused. Returns 0 (original leaves return value unset).
DLLEXPORT int LogITEMTradeRecord_old(char *lpszPID, LOGITEM_TRADE *lpLogItem);

// 0x10026A60. Updates plan on GameUser row (AccountDB). Returns 1 if Execute ran, else 0.
// tStartDay / tEndDay: 32-bit time_t. nLeftTime: unread. nFlag: printed only in error log.
DLLEXPORT int SetGameUserGPCode(char *lpszUserID, char *lpszChannel, int nBillingNum,
								char *lpszGPCode, time_t tStartDay, time_t tEndDay,
								int nLeftTime, int nFlag);

// 0x10027190. Updates Channel / BNum (and EXTERNAL_ID if nFlag != 0) on PersonalMember row.
// Returns 1 if Execute ran, else 0.
DLLEXPORT int SetPersonalMember(char *lpszUserID, char *lpszChannel, int nBillingNum,
								char *lpszPMNo, int nFlag);

// 0x100276B0. UNo and GPCode of userid in BillingDB.UserDetail by Active: Active 1, 2 picks max
// UNo (newest); Active 3 picks min UNo (oldest, ORDER BY UNo ASC).
// Returns UNo; -1 if no row, nActive outside 1-3, or ADO error. lpszGPCode receives GPCode or "-1";
// untouched when nActive invalid or ADO error.
// Phase 009: out-buffer contract for lpszGPCode. No caller anywhere (World.exe or this DLL). The
// BillingDB.UserDetail table is not in the comparison schema, so the width is by analogy with GPCode
// varchar(10) in every other table: callers pass at least USERDETAIL_GPCODE_BUF bytes. A longer GPCode
// gives "-1" and returns -1, as a missing row does.
#define USERDETAIL_GPCODE_BUF	11
DLLEXPORT int GetUserDetail(char *lpszUserID, char *lpszGPCode, int nActive);

// 0x100281F0. Plan lookup in table lpszChannel (BillingDB). nType: 1 = active (UPDATE_CHECK='U'),
// 3 = new unexpired plan (UPDATE_CHECK='N'); otherwise empty SQL.
// Returns (long)NUM (unchecked > 0), or 0 if NUM is NULL / unreadable. ADO exception after reading
// NUM still returns NUM, while out params get "0" / remain untouched (bOK = 0, 10028DBA).
// Out: lpszGPCode (MakeBillingGoodsCode from GOODS_TYPE, or "0"), lpszStartDay / lpszEndDay
// ("%d" time_t; untouched if absent), lpszChargeForm (CHARGE_FORM or "0"), lpszPMNo (EXTERNAL_ID or "0").
// lpszLeftTime: untouched.
// Phase 009 Step 3: out-buffer contract (all callers are inside this DLL; World.exe does not call it,
// K025). lpszPMNo takes EXTERNAL_ID varchar(128): callers pass BILLING_PMNO_BUF bytes (the original's
// callers passed 50 and overflowed on a long EXTERNAL_ID). lpszChargeForm takes CHARGE_FORM char(1):
// callers pass at least BILLING_CHARGEFORM_BUF bytes (SQLLogon's are 2). Values that do not fit give
// "0", as a missing value does.
// Phase 009 Step 3c: lpszGPCode, lpszStartDay and lpszEndDay: every caller passes 50 bytes (SQLLogon,
// SQLLogout, PCSearchReserv). GPCode is at most 10 characters (GOODS_TYPE char(4) bounded before
// MakeBillingGoodsCode; a longer GOODS_TYPE gives "0"); the days are one "%d" (at most 11).
#define BILLING_PMNO_BUF		129
#define BILLING_CHARGEFORM_BUF	2
DLLEXPORT int GetBillingNum(char *lpszUserID, char *lpszChannel, int nType, char *lpszGPCode,
							char *lpszStartDay, char *lpszEndDay, char *lpszLeftTime,
							char *lpszChargeForm, char *lpszPMNo);

// 0x100294E0. Closes and releases shared ItemLogDB connection. Returns 0 (original leaves unset).
DLLEXPORT int ServerExit();
// 0x100295C0. Inserts server name into ServerDown table (PCRoom). Returns 0 (original leaves unset).
DLLEXPORT int ServerDown();
