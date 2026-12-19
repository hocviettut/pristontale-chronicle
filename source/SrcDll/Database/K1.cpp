// K1.cpp - K1 part of batch 2 (005-03): SetStartDayTime2, SiegeMoney, SiegeMoneyTax, GetUseID,
// GetUserUseTime, GetGameUserRNo, GetGameUserInfo, GetGamer, SearchChannelDetail,
// SetGamerActive, GetPCUseTime.
// Reconstructed from server/Database.dll (VC7) per re/dump/Database/funcs, 2026-12-11.
// Faithful reconstruction: preserves original behavior, including bugs. Fixes will be done in a later step.
//
// General conventions of this section (read from machine code):
// - Original pushes addresses of .data config variables (named like string literals by IDA): unsuffixed
//   is AccountDB (g_szAccount*), suffix _0 is ClanDB (g_szClanDB*), _1 is BillingDB (g_szBilling*).
//   Connection string: sprintf(sz, DbConnFmt(<IP>), <name>, <IP>) (D014, see DatabaseDll.h); original
//   uses a patched format string with only one %s, ignoring IP.
// - Open(..., -1) = adConnectUnspecified. Recordset Open(..., 3, 1, 1) = adOpenStatic, adLockReadOnly, adCmdText.
// - Only SiegeMoney and SiegeMoneyTax call CoInitialize / CoUninitialize (CoInitialize at 10008647,
//   10009C30). Other functions in this section do not.
#include "DatabaseDll.h"
#include "../../Shared/SqlSafe.h"

// Original checks "has value" with two comparisons: vt != VT_NULL then vt != VT_EMPTY.
#define VT_HAS_VALUE(v)		((v).vt != VT_NULL && (v).vt != VT_EMPTY)

// ===========================================================================
// 0x10007E00, size 0x44B
// Mark as playing: UPDATE GameUser set StartDay/EditDay = tStartTime, RNo, ServerName,
// inuse = '1', SNo = lpszGuid. Returns 0, or -1 on object creation / ADO error.
// Reads only first 5 args; lpszIP and lpszGPCode unused (SQLLogon call site pushes 7).
// ===========================================================================
DLLEXPORT int SetStartDayTime2(char *lpszUserID, time_t tStartTime, int nPCRNo,
							   char *lpszServerName, char *lpszGuid, char *lpszIP,
							   char *lpszGPCode)
{
	char szConnect[1024] = "";		// var_900
	char szQuery[1024] = "";		// var_500
	char szTable[50] = "";			// var_70
	_ConnectionPtr pConn = NULL;	// var_18
	int nRet = 0;					// var_1C

	// Read current time but unused.
	time_t tNow = 0;
	time(&tNow);

	struct tm *pTm = localtime(&tStartTime);
	char szTime[128] = "";			// var_100
	bool bSqlOk = true;				// 009 (D026): false when a SQL piece is rejected or does not fit
	if (!SqlFormat(szTime, sizeof(szTime), "%02d-%02d-%04d %02d:%02d:%02d", pTm->tm_mon + 1, pTm->tm_mday,
		pTm->tm_year + 1900, pTm->tm_hour, pTm->tm_min, pTm->tm_sec))
		bSqlOk = false;

	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	GetGameUserTable(lpszUserID, szTable);
	if (nPCRNo <= 0)
		bSqlOk = SqlFormat(szQuery, sizeof(szQuery),
			"update %s set StartDay = '%s', EditDay ='%s', RNo=NULL, ServerName ='%s', inuse='1', SNo='%s' where userid = '%s'",
			szTable, SqlLit(szTime), SqlLit(szTime), SqlLit(lpszServerName), SqlLit(lpszGuid), SqlLit(lpszUserID)) && bSqlOk;
	else
		bSqlOk = SqlFormat(szQuery, sizeof(szQuery),
			"update %s set StartDay = '%s', EditDay ='%s', RNo=%d, ServerName ='%s', inuse='1', SNo='%s' where userid = '%s'",
			szTable, SqlLit(szTime), SqlLit(szTime), nPCRNo, SqlLit(lpszServerName), SqlLit(lpszGuid), SqlLit(lpszUserID)) && bSqlOk;
	// Same as the ADO failure path below (pConn not created yet): log the (empty) query, return -1.
	if (!bSqlOk)
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
		return -1;
	}

	try
	{
		HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
		if (FAILED(hr))
		{
			BillingDBErrorPrintf("%s\r\n", szQuery);
			nRet = -1;
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szAccountID, g_szAccountDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				// Raw VARIANT (no unwind entry): VariantInit / VariantClear unchecked.
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
			}
		}
	}
	catch (_com_error e)	// funclet 0x10008148, does not read e
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
		nRet = -1;
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x10008175. Original calls virtual
	// slot 0 of e, discards result, no Delete(): omit that call.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
		nRet = -1;
	}

	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}
	return nRet;
}

// ===========================================================================
// Server names (Shift-JIS) used to select clan table in SiegeMoney / SiegeMoneyTax.
// Bytes taken from re/work/Database/Database.dll (0x1004FC44..0x1004FD60).
// ===========================================================================
#define K1_SJIS_LUCIDY	"\x83\x8B\x83\x56\x83\x66\x83\x42"				// ルシディ   0x1004FD60
#define K1_SJIS_SOPETIO	"\x83\x5C\x83\x79\x83\x65\x83\x42\x83\x49"		// ソペティオ 0x1004FD34
#define K1_SJIS_AWELL	"\x83\x41\x83\x45\x83\x46\x83\x8B"				// アウェル   0x1004FD0C
// "ルシディ4".."ルシディ8": 0x1004FCE4, 0x1004FCBC, 0x1004FC94, 0x1004FC6C, 0x1004FC44.
// Written K1_SJIS_LUCIDY "4" (split literal) so \x42 does not swallow the following digit.

// ===========================================================================
// 0x10008370, size 0x1314
// Clan siege money (ClanDB, table S<n>ClanMain by server name).
// Step 1: read IDX, SiegeMoney by UserID (lpszPID) and ClanZang (GameLogonID).
// Step 2: Gubun 1 = withdraw lpszSiegeMoney (only if current balance > 0), 2 = deposit
//         (also only runs UPDATE if current balance > 0, as original); write SiegeMoneyLog;
//         re-read SiegeMoney and return it.
// Returns: -1 on object creation / open connection / step 1 ADO error; 0 if negative amount;
//          current balance if lpszSiegeMoney = 0 or Gubun = 0; else updated balance (0 if unreadable).
// Early -1 return paths and step 1 catch block do not call CoUninitialize (as original).
// ===========================================================================
DLLEXPORT __int64 SiegeMoney(char *lpszPID, char *GameLogonID, __int64 lpszSiegeMoney, int Gubun)
{
	char szServerName[SERVER_NAME_LEN] = "";		// var_D8 (original 50; Phase 009 Step 3c: GetServerName contract)
	char szClanMain[50] = "";		// var_A4
	char szClanSub[50] = "";		// var_10C, assigned but unused
	bool bSqlOk = true;				// 009 (D026): false when a SQL piece is rejected or does not fit
	GetServerName(szServerName);

	if (!strcmp(szServerName, K1_SJIS_LUCIDY))
	{
		if (!SqlFormat(szClanMain, sizeof(szClanMain), "S1ClanMain"))
			bSqlOk = false;
		sprintf(szClanSub, "S1ClanSub");
	}
	if (!strcmp(szServerName, K1_SJIS_SOPETIO))
	{
		if (!SqlFormat(szClanMain, sizeof(szClanMain), "S2ClanMain"))
			bSqlOk = false;
		sprintf(szClanSub, "S2ClanSub");
	}
	if (!strcmp(szServerName, K1_SJIS_AWELL))
	{
		if (!SqlFormat(szClanMain, sizeof(szClanMain), "S3ClanMain"))
			bSqlOk = false;
		sprintf(szClanSub, "S3ClanSub");
	}
	if (!strcmp(szServerName, K1_SJIS_LUCIDY "4"))
	{
		if (!SqlFormat(szClanMain, sizeof(szClanMain), "S4ClanMain"))
			bSqlOk = false;
		sprintf(szClanSub, "S4ClanSub");
	}
	if (!strcmp(szServerName, K1_SJIS_LUCIDY "5"))
	{
		if (!SqlFormat(szClanMain, sizeof(szClanMain), "S5ClanMain"))
			bSqlOk = false;
		sprintf(szClanSub, "S5ClanSub");
	}
	if (!strcmp(szServerName, K1_SJIS_LUCIDY "6"))
	{
		if (!SqlFormat(szClanMain, sizeof(szClanMain), "S6ClanMain"))
			bSqlOk = false;
		sprintf(szClanSub, "S6ClanSub");
	}
	if (!strcmp(szServerName, K1_SJIS_LUCIDY "7"))
	{
		if (!SqlFormat(szClanMain, sizeof(szClanMain), "S7ClanMain"))
			bSqlOk = false;
		sprintf(szClanSub, "S7ClanSub");
	}
	// Original: "ルシディ8" also selects S7 (not S8). Preserved.
	if (!strcmp(szServerName, K1_SJIS_LUCIDY "8"))
	{
		if (!SqlFormat(szClanMain, sizeof(szClanMain), "S7ClanMain"))
			bSqlOk = false;
		sprintf(szClanSub, "S7ClanSub");
	}
	if (!strcmp(szServerName, "lcdmonitor"))
	{
		if (!SqlFormat(szClanMain, sizeof(szClanMain), "S8ClanMain"))
			bSqlOk = false;
		sprintf(szClanSub, "S8ClanSub");
	}
	// 0x1004FC14: literally two '?' bytes (0x3F 0x3F), likely original name lost on codepage conversion.
	if (!strcmp(szServerName, "\?\?"))
	{
		if (!SqlFormat(szClanMain, sizeof(szClanMain), "S9ClanMain"))
			bSqlOk = false;
		sprintf(szClanSub, "S9ClanSub");
	}
	if (!strcmp(szServerName, "Billing"))
	{
		if (!SqlFormat(szClanMain, sizeof(szClanMain), "S9ClanMain"))
			bSqlOk = false;
		sprintf(szClanSub, "S9ClanSub");
	}

	CoInitialize(NULL);

	char szConnect[1024] = "";		// var_DE8
	char szQuery[1024] = "";		// var_5E8  step 1 SELECT, then UPDATE
	char szSelect[1024] = "";		// var_9E8  step 2 SELECT
	char szLog[1024] = "";			// var_11E8 INSERT SiegeMoneyLog
	_variant_t vIDX;				// pvarg
	_variant_t vSiegeMoney;			// pvargDest
	vIDX.vt = VT_EMPTY;				// original reassigns (redundant)
	vSiegeMoney.vt = VT_EMPTY;

	// Double the first single quote in clan name ("ab'cd" -> "ab''cd").
	// Result szChName is unused (SQL below still interpolates original GameLogonID).
	// Phase 009 Step 3c: GameLogonID (a character name; World.exe cuts it at 31 bytes) is copied whole
	// into szTemp1[50] or the call fails through the step 1 query check below (bSqlOk = false: the entry
	// log line, then "SiegeMoney [%s] %I64d", -1). szChName / szTemp2 hold one more byte for the doubled
	// quote. The original overflowed szTemp1 / szTemp2[32] from 32 bytes and szChName[50] from 50.
	char szChName[51] = "";			// var_160 (original 50)
	char szTemp1[50];				// var_1E8, uninitialized (original 32)
	char szTemp2[51];				// var_12C, uninitialized (original 32)
	if (!SafeCopy(szTemp1, sizeof(szTemp1), GameLogonID))
		bSqlOk = false;
	else
	{
		strcpy(szChName, szTemp1);
		strcpy(szTemp2, szChName);
		char szQuote[2] = "'";			// var_58 (original: single 0x0027 word write)
		char *pQuote = strstr(szChName, szQuote);
		if (pQuote - szChName > 0)
		{
			strcpy(szTemp2, pQuote);
			// Phase 009 Step 3c: one bounded format instead of strcpy + two strcat (same text; it
			// always fits szChName[51]; it fails only on a 0x01 byte, which fails the step 1 query too).
			if (!SqlFormat(szChName, sizeof(szChName), "%s'%s", strtok(szTemp1, "'"), szTemp2))
				bSqlOk = false;
		}
	}

	DefaultLogPrintf("lpszPID [%s] lpszSiegeMoney [%I64d] Gubun %d \r\n", lpszPID, lpszSiegeMoney, Gubun);
	sprintf(szConnect, DbConnFmt(g_szClanDBIP), g_szClanDBName, g_szClanDBIP);
	_ConnectionPtr pConn = NULL;	// var_18
	_RecordsetPtr pRs = NULL;		// var_1C
	char szMoney1[50] = "";			// var_194
	char szMoney2[50] = "";			// var_1C8
	bSqlOk = SqlFormat(szQuery, sizeof(szQuery), "SELECT IDX, SiegeMoney FROM%s CL WHERE UserID='%s' AND ClanZang='%s'               ",
		szClanMain, SqlLit(lpszPID), SqlLit(GameLogonID)) && bSqlOk;
	// Same as the step 1 failure paths below: log, return -1 without CoUninitialize.
	if (!bSqlOk)
	{
		DefaultLogPrintf("SiegeMoney [%s] %I64d\r\n", lpszPID, lpszSiegeMoney);
		return -1;
	}

	int nFound;						// esi, then [ebp+ppv] slot; reused in step 2
	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (FAILED(hrConn) || FAILED(hrRs))
		{
			DefaultLogPrintf("SiegeMoney [%s] %I64d\r\n", lpszPID, lpszSiegeMoney);
			return -1;
		}
		pConn->CursorLocation = adUseServer;	// original pushes 2
		pConn->CommandTimeout = 4;				// original pushes 4 (does not use g_nCommandTimeout)
		pConn->Open(szConnect, g_szClanDBID, g_szClanDBPWD, adConnectUnspecified);
		if (!pConn->State)
			return -1;							// no log
		pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
		if (pRs->RecordCount == 1)
		{
			vIDX = pRs->Fields->GetItem("IDX")->Value;
			vSiegeMoney = pRs->Fields->GetItem("SiegeMoney")->Value;
			nFound = 1;
		}
		else
		{
			nFound = 0;
		}
	}
	catch (_com_error e)	// funclet 0x10009599
	{
		DefaultLogPrintf("%s's DB Error %s %s\r\n", lpszPID, (const char *)e.Description(), szQuery);
		return -1;
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x1000965E. Omit virtual call on slot 0 of e.
	catch (std::bad_alloc &)
	{
		DefaultLogPrintf("lpszSiegeMoney [%s] -1111 %I64d\r\n", lpszPID, lpszSiegeMoney);
		return -1;
	}

	if (pRs)
	{
		if (pRs->State == adStateOpen)
			pRs->Close();
		pRs.Release();
	}
	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}

	__int64 nCurMoney;				// var_34+8 (reused temp VARIANT slot)
	int nIDX;						// esi
	if (nFound)
	{
		if (VT_HAS_VALUE(vSiegeMoney))
		{
			{
				_bstr_t bstrMoney = vSiegeMoney;
				// Phase 009 Step 3c: SiegeMoney is bigint (at most 20 characters), so it always fits
				// szMoney1[50]; a value that did not would end like the step 1 failures (log, -1).
				if (!SafeCopy(szMoney1, sizeof(szMoney1), (const char *)bstrMoney))
				{
					DefaultLogPrintf("SiegeMoney [%s] %I64d\r\n", lpszPID, lpszSiegeMoney);
					return -1;
				}
				nCurMoney = _atoi64(szMoney1);
				_atoi64(szMoney1);		// called again, result discarded (as original)
				// Does not check if vIDX has value: NULL throws _com_error outside try (as original).
				nIDX = (long)vIDX;
			}
			if (nCurMoney < 0)
			{
				DefaultLogPrintf("Siegemoney - SiegeMoney [%s] %I64d\r\n", lpszPID, nCurMoney);
				CoUninitialize();
				nCurMoney = 0;
				DefaultLogPrintf("Siegemoney2- SiegeMoney [%s] %I64d\r\n", lpszPID, nCurMoney);
				return nCurMoney;
			}
		}
		else
		{
			nCurMoney = 0;
			nIDX = 0;
		}
	}
	else
	{
		nIDX = 0;
		nCurMoney = 0;
	}

	if (lpszSiegeMoney == 0)
	{
		DefaultLogPrintf("RET SiegeMoney [%s] %I64d\r\n", lpszPID, nCurMoney);
		CoUninitialize();
		return nCurMoney;
	}
	if (Gubun == 0)
	{
		CoUninitialize();
		return nCurMoney;
	}

	if (Gubun == 1)
	{
		if (nCurMoney > 0)
		{
			if (!SqlFormat(szQuery, sizeof(szQuery), "UPDATE%s CL SET SiegeMoney=SiegeMoney-%I64d WHERE Userid='%s' AND DelActive=0  ",
				szClanMain, lpszSiegeMoney, SqlLit(lpszPID)))
				bSqlOk = false;
			if (!SqlFormat(szSelect, sizeof(szSelect), "SELECT SiegeMoney FROM%s CL WHERE Userid='%s'               ", szClanMain, SqlLit(lpszPID)))
				bSqlOk = false;
			if (!SqlFormat(szLog, sizeof(szLog),
				"insert into SiegeMoneyLog (CIDX, UserID, ChName,ServerName, Operator, OperCode, SiegeMoney) values(%d, '%s', '%s', '%s', 'GS', '01' , -%I64d )",
				nIDX, SqlLit(lpszPID), SqlLit(GameLogonID), SqlLit(szServerName), lpszSiegeMoney))
				bSqlOk = false;
		}
		else
		{
			if (!SqlFormat(szSelect, sizeof(szSelect), "SELECT SiegeMoney FROM%s CL WHERE Userid='%s'               ", szClanMain, SqlLit(lpszPID)))
				bSqlOk = false;
		}
	}
	else if (Gubun == 2)
	{
		if (!SqlFormat(szQuery, sizeof(szQuery), "UPDATE%s CL Set SiegeMoney=SiegeMoney+%I64d WHERE UserID='%s' AND DelActive=0 ",
			szClanMain, lpszSiegeMoney, SqlLit(lpszPID)))
			bSqlOk = false;
		if (!SqlFormat(szSelect, sizeof(szSelect), "SELECT SiegeMoney FROM%s CL WHERE Userid='%s'               ", szClanMain, SqlLit(lpszPID)))
			bSqlOk = false;
		if (!SqlFormat(szLog, sizeof(szLog),
			"insert into SiegeMoneyLog (CIDX, UserID, ChName,ServerName, Operator, OperCode, SiegeMoney) values(%d, '%s', '%s', '%s', 'GS', '02' , %I64d )",
			nIDX, SqlLit(lpszPID), SqlLit(GameLogonID), SqlLit(szServerName), lpszSiegeMoney))
			bSqlOk = false;
	}
	// Gubun other than 1, 2: szSelect / szLog empty, still runs through (as original).
	// A rejected step 2 query: run none of them. Same result as the step 2 ADO failure path
	// (nothing changed, the step 1 balance is returned).
	if (!bSqlOk)
	{
		DefaultLogPrintf("RET2 SiegeMoney [%s] %I64d\r\n", lpszPID, nCurMoney);
		DefaultLogPrintf("Return SiegeMoney [%s] %I64d\r\n", lpszPID, nCurMoney);
		CoUninitialize();
		return nCurMoney;
	}

	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		pRs.CreateInstance(__uuidof(Recordset));		// discard result (as original)
		if (SUCCEEDED(hrConn))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = 4;
			pConn->Open(szConnect, g_szClanDBID, g_szClanDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				// Original: condition is current balance > 0, applied to Gubun 2 as well (preserved).
				if (nCurMoney > 0)
				{
					// Raw VARIANT (no unwind entry): VariantInit / VariantClear unchecked.
					VARIANT vRecordsAffected;
					VariantInit(&vRecordsAffected);
					pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
					VariantClear(&vRecordsAffected);
					VariantInit(&vRecordsAffected);
					pConn->Execute(szLog, &vRecordsAffected, adCmdText);
					VariantClear(&vRecordsAffected);
				}
				pRs->Open(szSelect, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
				{
					vSiegeMoney = pRs->Fields->GetItem("SiegeMoney")->Value;
					nFound = 1;
				}
				else
				{
					nFound = 0;
				}
			}
		}
	}
	catch (_com_error e)	// funclet 0x100093D1
	{
		DefaultLogPrintf("%s's DB Error %s %s\r\n", lpszPID, (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s \r\n", szQuery);
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x10009439. Omit virtual call on slot 0 of e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
	}

	if (pRs)
	{
		if (pRs->State == adStateOpen)
			pRs->Close();
		pRs.Release();
	}
	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}

	// nFound / vSiegeMoney retain step 1 values if step 2 fails to open connection (as original).
	__int64 nRet;
	if (nFound && VT_HAS_VALUE(vSiegeMoney))
	{
		_bstr_t bstrMoney = vSiegeMoney;
		// Phase 009 Step 3c: bigint always fits szMoney2[50]; a value that did not would give 0, as
		// when no row is read.
		if (SafeCopy(szMoney2, sizeof(szMoney2), (const char *)bstrMoney))
			nRet = _atoi64(szMoney2);
		else
			nRet = 0;
	}
	else
	{
		nRet = 0;
	}
	DefaultLogPrintf("RET2 SiegeMoney [%s] %I64d\r\n", lpszPID, nRet);
	DefaultLogPrintf("Return SiegeMoney [%s] %I64d\r\n", lpszPID, nRet);
	CoUninitialize();
	return nRet;
}

// ===========================================================================
// 0x10009B60, size 0x83F
// Record siege tax: INSERT SiegeMoneyTax, add money to clan (S<n>ClanMain by server name),
// INSERT SiegeMoneyLog. Clan IDX extracted from lpszClanMarkNum (9 chars: skip first 3; longer: skip first 4;
// take next 6 chars). Added money = Tt - Tt / (Tax * 0.01 + 1).
// Returns 1 if all three queries ran, else 0. Three early 0 return paths: Tt = 0 (10009C1A) is before
// CoInitialize; two paths after CoInitialize (10009C91, 10009DA0) do not call CoUninitialize (as original).
// ===========================================================================
DLLEXPORT int SiegeMoneyTax(char *lpszClanMarkNum, __int64 lpszMx, __int64 lpszAg, __int64 lpszSh,
							__int64 lpszPo1, __int64 lpszPo2, __int64 lpszPo3, __int64 lpszFo,
							__int64 lpszWp, __int64 lpszSk, __int64 lpszTt, __int64 lpszTax)
{
	char szServerName[SERVER_NAME_LEN] = "";		// var_B0 (original 50; Phase 009 Step 3c: GetServerName contract)
	char szTable[50] = "";			// var_E8
	char szClanMark[50] = "";		// var_7C
	char szIDX[7] = "";				// var_34
	char szBuf1[3] = "";			// var_20
	char szBuf2[3] = "";			// var_1C
	bool bSqlOk = true;				// 009 (D026): false when a SQL piece is rejected or does not fit
	GetServerName(szServerName);
	DefaultLogPrintf("SiegeMoneyTax lpszClanMarkNum [%s] lpszTt [%I64d] lpszTax [%I64d]\r\n",
		lpszClanMarkNum, lpszTt, lpszTax);

	if (lpszTt == 0)
	{
		DefaultLogPrint("SiegeMoneyTax lpszTt=0\r\n");
		return 0;
	}

	CoInitialize(NULL);

	__int64 nMoney;					// var_2C
	if (lpszTax == 0)
		nMoney = 0;
	else
		// Original: x87, float constants 0.01f (0x10050014) and 1.0f (0x10050010), divide then __ftol2.
		// Written using double to approximate x87 precision (new build uses SSE2).
		// UNCERTAIN: result may be off by 1 at boundary values due to precision differences.
		nMoney = lpszTt - (__int64)((double)lpszTt / ((double)lpszTax * 0.01f + 1.0f));

	// Phase 009 Step 3c: lpszClanMarkNum (World.exe passes a "%d" clan number) is copied whole or the
	// call ends like the length check below: "lpszClanMarkNum Len Error", return 0 (K025: a refusal
	// must be 0), no CoUninitialize. The original overflowed szClanMark[50] from 50 characters.
	if (!SafeCopy(szClanMark, sizeof(szClanMark), lpszClanMarkNum))
	{
		DefaultLogPrint("lpszClanMarkNum Len Error\r\n");
		return 0;
	}
	if (strlen(lpszClanMarkNum) < 9)
	{
		DefaultLogPrint("lpszClanMarkNum Len Error\r\n");
		return 0;
	}

	// First two atol calls discard their results (as original).
	if (strlen(lpszClanMarkNum) > 9)
	{
		sprintf(szBuf1, "%c%c", szClanMark[0], szClanMark[1]);
		atol(szBuf1);
		sprintf(szBuf2, "%c%c", szClanMark[2], szClanMark[3]);
		atol(szBuf2);
		sprintf(szIDX, "%c%c%c%c%c%c", szClanMark[4], szClanMark[5], szClanMark[6], szClanMark[7],
			szClanMark[8], szClanMark[9]);
	}
	else
	{
		sprintf(szBuf1, "%c", szClanMark[0]);
		atol(szBuf1);
		sprintf(szBuf2, "%c%c", szClanMark[1], szClanMark[2]);
		atol(szBuf2);
		sprintf(szIDX, "%c%c%c%c%c%c", szClanMark[3], szClanMark[4], szClanMark[5], szClanMark[6],
			szClanMark[7], szClanMark[8]);
	}
	int nIDX = atol(szIDX);			// var_24
	if (!nIDX)
	{
		DefaultLogPrint("SiegeMoneyTax ClanIDXNum=0\r\n");
		return 0;
	}

	if (!strcmp(szServerName, K1_SJIS_LUCIDY))
		if (!SqlFormat(szTable, sizeof(szTable), "S1ClanMain"))
			bSqlOk = false;
	if (!strcmp(szServerName, K1_SJIS_SOPETIO))
		if (!SqlFormat(szTable, sizeof(szTable), "S2ClanMain"))
			bSqlOk = false;
	if (!strcmp(szServerName, K1_SJIS_AWELL))
		if (!SqlFormat(szTable, sizeof(szTable), "S3ClanMain"))
			bSqlOk = false;
	if (!strcmp(szServerName, K1_SJIS_LUCIDY "4"))
		if (!SqlFormat(szTable, sizeof(szTable), "S4ClanMain"))
			bSqlOk = false;
	if (!strcmp(szServerName, K1_SJIS_LUCIDY "5"))
		if (!SqlFormat(szTable, sizeof(szTable), "S5ClanMain"))
			bSqlOk = false;
	if (!strcmp(szServerName, K1_SJIS_LUCIDY "6"))
		if (!SqlFormat(szTable, sizeof(szTable), "S6ClanMain"))
			bSqlOk = false;
	if (!strcmp(szServerName, K1_SJIS_LUCIDY "7"))
		if (!SqlFormat(szTable, sizeof(szTable), "S7ClanMain"))
			bSqlOk = false;
	if (!strcmp(szServerName, K1_SJIS_LUCIDY "8"))
		if (!SqlFormat(szTable, sizeof(szTable), "S8ClanMain"))
			bSqlOk = false;
	if (!strcmp(szServerName, "lcdmonitor"))
		if (!SqlFormat(szTable, sizeof(szTable), "S9ClanMain"))
			bSqlOk = false;

	char szConnect[512] = "";		// var_718
	char szInsertTax[512] = "";		// var_318
	char szUpdate[512] = "";		// var_518
	char szInsertLog[512] = "";		// var_918
	_variant_t vUnused1;			// pvarg, unused
	_variant_t vUnused2;			// var_118, unused
	vUnused1.vt = VT_EMPTY;			// original reassigns (redundant)
	vUnused2.vt = VT_EMPTY;
	int nRet = 0;					// var_38

	sprintf(szConnect, DbConnFmt(g_szClanDBIP), g_szClanDBName, g_szClanDBIP);
	_ConnectionPtr pConn = NULL;	// ppv
	if (!SqlFormat(szInsertTax, sizeof(szInsertTax),
		"insert into SiegeMoneyTax (IDX, Mixing, Aging, Shop, Poison1,Poison2,Poison3, Force, Warpgate, Skill, Total, Tax, ServerName) values(%d, %I64d, %I64d, %I64d, %I64d, %I64d, %I64d, %I64d, %I64d, %I64d, %I64d, %I64d, '%s') ",
		nIDX, lpszMx, lpszAg, lpszSh, lpszPo1, lpszPo2, lpszPo3, lpszFo, lpszWp, lpszSk, lpszTt, lpszTax,
		SqlLit(szServerName)))
		bSqlOk = false;
	if (!SqlFormat(szUpdate, sizeof(szUpdate), "UPDATE%s CL SET SiegeMoney=SiegeMoney + %I64d WHERE IDX =%d ", szTable, nMoney, nIDX))
		bSqlOk = false;
	if (!SqlFormat(szInsertLog, sizeof(szInsertLog),
		"insert into SiegeMoneyLog (CIDX, UserID, ChName,ServerName, Operator, OperCode, SiegeMoney) values(%d, 'Server', 'Server', '%s', 'GS', '02' , %I64d )",
		nIDX, SqlLit(szServerName), nMoney))
		bSqlOk = false;
	// Same end as the ADO failure path below (pConn not created yet): run none of the three, return 0.
	if (!bSqlOk)
	{
		DefaultLogPrintf("SiegeMoneyTax sRet[%d]\r\n", nRet);
		CoUninitialize();
		return nRet;
	}

	try
	{
		if (SUCCEEDED(pConn.CreateInstance(__uuidof(Connection))))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = 4;				// original pushes 4 (does not use g_nCommandTimeout)
			pConn->Open(szConnect, g_szClanDBID, g_szClanDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				// Raw VARIANT (no unwind entry): VariantInit / VariantClear unchecked.
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szInsertTax, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
				VariantInit(&vRecordsAffected);
				pConn->Execute(szUpdate, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
				VariantInit(&vRecordsAffected);
				pConn->Execute(szInsertLog, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
				nRet = 1;
			}
		}
	}
	catch (_com_error e)	// funclet 0x1000A224
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szInsertTax);
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szUpdate);
		BillingDBErrorPrintf("%s \r\n", szInsertTax);
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x1000A2C2. Omit virtual call on slot 0 of e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s\r\n", szInsertTax);
		BillingDBErrorPrintf("%s\r\n", szUpdate);
	}

	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}
	DefaultLogPrintf("SiegeMoneyTax sRet[%d]\r\n", nRet);
	CoUninitialize();
	return nRet;
}

// ===========================================================================
// 0x1000A5B0, size 0x6FE
// Read GameUser.inuse column. Exactly one row: inuse > 0 returns 1; inuse NULL / EMPTY also returns 1
// (1000A9EB sets 1, 1000AB30-1000AB3D skips atoi). Otherwise 0.
// ADO error: log then return 0 immediately (does not close connection before releasing).
// ===========================================================================
DLLEXPORT int GetUseID(char *lpszUserID)
{
	_ConnectionPtr pConn = NULL;	// var_1C
	_RecordsetPtr pRs = NULL;		// var_20
	char szConnect[1024] = "";		// var_4A4
	char szTable[50] = "";			// var_A4
	int nRet = 0;					// var_24
	_variant_t vInuse;				// pvarg
	vInuse.vt = VT_EMPTY;			// original reassigns (redundant)

	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	char szQuery[2048] = "";		// var_CA4
	GetGameUserTable(lpszUserID, szTable);
	// Same as the ADO failure path below: return 0.
	if (!SqlFormat(szQuery, sizeof(szQuery), "select inuse from %s where userid='%s' ", szTable, SqlLit(lpszUserID)))
		return 0;

	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (SUCCEEDED(hrConn) && SUCCEEDED(hrRs))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szAccountID, g_szAccountDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
				{
					vInuse = pRs->Fields->GetItem("inuse")->Value;
					nRet = 1;
				}
				else
				{
					nRet = 0;
				}
			}
			else
			{
				DefaultLogPrint("DB Close Error\r\n");
			}
		}
		else
		{
			DefaultLogPrint("DB open Error \r\n");
			// Original logs two lines when HRESULT SUCCEEDS (inverted condition, preserved).
			if (SUCCEEDED(hrConn))
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (SUCCEEDED(hrRs))
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
	}
	catch (_com_error e)	// funclet 0x1000ABE6
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		return 0;
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x1000AC32. Omit virtual call on slot 0 of e.
	catch (std::bad_alloc &)
	{
		DefaultLogPrintf("DB Error CException %s\r\n", szQuery);
		return 0;
	}

	if (pRs)
	{
		if (pRs->State == adStateOpen)
			pRs->Close();
		pRs.Release();
	}
	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}

	if (VT_HAS_VALUE(vInuse) && nRet)
	{
		_bstr_t bstrInuse = vInuse;
		// UNCERTAIN: buffer size. Original copies into stack slot shared with an uninitialized
		// temp VARIANT (var_40, 12 bytes before next VARIANT).
		char szInuse[12];
		// Phase 009 Step 3c: inuse is char(1), so it always fits; a value that did not would give 0,
		// as when no row is read.
		if (SafeCopy(szInuse, sizeof(szInuse), (const char *)bstrInuse))
			nRet = atoi(szInuse) > 0;
		else
			nRet = 0;
	}
	return nRet;
}

// ===========================================================================
// 0x1000AE70, size 0x83B
// Seconds from StartDay until now, filtered by userid + ServerName + GPCode.
// Returns -1 if StartDay has no value, 0 if StartDay is in the future.
// nUnused (arg_4) is not read. UsePeriod is read but unused.
// ===========================================================================
DLLEXPORT int GetUserUseTime(char *lpszUserID, int nUnused, char *lpszServerName, char *lpszGPCode)
{
	_ConnectionPtr pConn = NULL;	// var_18
	_RecordsetPtr pRs = NULL;		// var_1C
	int nUseTime = 0;				// var_44
	_variant_t vStartDay;			// pvarg
	_variant_t vUsePeriod;			// pvargDest
	vStartDay.vt = VT_EMPTY;		// original reassigns (redundant)
	vUsePeriod.vt = VT_EMPTY;
	char szConnect[1024] = "";		// var_D04
	char szQuery[2096] = "";		// var_904
	char szTable[50] = "";			// var_D4

	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	char szServerName[512];			// var_F04, copied but unused (SQL query uses lpszServerName)
	// Phase 009 Step 3c: copied whole or the call returns -1 like a rejected query below (no log).
	// The original overflowed szServerName[512] from 512 characters.
	if (!SafeCopy(szServerName, sizeof(szServerName), lpszServerName))
		return -1;
	GetGameUserTable(lpszUserID, szTable);
	// Same result as the ADO failure path below (StartDay never read): return -1.
	if (!SqlFormat(szQuery, sizeof(szQuery),
		" SELECT UsePeriod, StartDay FROM %s  WHERE userid = '%s' AND ServerName = '%s' AND GPCode = '%s'  ",
		szTable, SqlLit(lpszUserID), SqlLit(lpszServerName), SqlLit(lpszGPCode)))
		return -1;

	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (SUCCEEDED(hrConn) && SUCCEEDED(hrRs))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szAccountID, g_szAccountDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
				{
					vStartDay = pRs->Fields->GetItem("StartDay")->Value;
					vUsePeriod = pRs->Fields->GetItem("UsePeriod")->Value;
				}
			}
			else
			{
				DefaultLogPrint("DB Close Error\r\n");
			}
		}
		else
		{
			DefaultLogPrint("DB open Error \r\n");
			// Original logs two lines when HRESULT SUCCEEDS (inverted condition, preserved).
			if (SUCCEEDED(hrConn))
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (SUCCEEDED(hrRs))
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
	}
	catch (_com_error e)	// funclet 0x1000B5A5
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s\r\n", lpszUserID, szQuery);
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x1000B60D. Omit virtual call on slot 0 of e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%s\r\n", lpszUserID, szQuery);
	}

	if (pRs)
	{
		if (pRs->State == adStateOpen)
			pRs->Close();
		pRs.Release();
	}
	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}

	// Read but unused (compiler keeps operator long call).
	long nUsePeriod = 0;
	if (VT_HAS_VALUE(vUsePeriod))
		nUsePeriod = (long)vUsePeriod;

	if (VT_HAS_VALUE(vStartDay))
	{
		// UNCERTAIN: original only assigns 6 fields of tm.
		struct tm tmTime;
		SYSTEMTIME stTime;
		VariantTimeToSystemTime(vStartDay.date, &stTime);
		tmTime.tm_year = stTime.wYear - 1900;
		tmTime.tm_mon = stTime.wMonth - 1;
		tmTime.tm_mday = stTime.wDay;
		tmTime.tm_hour = stTime.wHour;
		tmTime.tm_min = stTime.wMinute;
		tmTime.tm_sec = stTime.wSecond;
		time_t tStartDay = mktime(&tmTime);
		time_t tNow = 0;
		time(&tNow);
		if (tNow > tStartDay)
			nUseTime = tNow - tStartDay;
	}
	else
	{
		nUseTime = -1;
	}
	return nUseTime;
}

// ===========================================================================
// 0x1000B8C0, size 0x67C
// Read GameUser.RNo (PC bang number). Returns RNo, or 0 if missing / NULL / error.
// Machine code identical to GetGameUserInfo (0x1000C0E0), only addresses differ.
// ===========================================================================
DLLEXPORT int GetGameUserRNo(char *lpszUserID)
{
	_ConnectionPtr pConn = NULL;	// var_1C
	_RecordsetPtr pRs = NULL;		// var_20
	_variant_t vRNo;				// pvarg
	char szConnect[1024] = "";		// var_4A0
	char szQuery[2096] = "";		// var_CD0
	char szTable[50] = "";			// var_A0
	vRNo.vt = VT_EMPTY;				// original reassigns (redundant)

	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	GetGameUserTable(lpszUserID, szTable);
	// Same result as the ADO failure path below (RNo never read): return 0.
	if (!SqlFormat(szQuery, sizeof(szQuery), " SELECT RNo FROM %s  WHERE userid = '%s' ", szTable, SqlLit(lpszUserID)))
		return 0;

	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (SUCCEEDED(hrConn) && SUCCEEDED(hrRs))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szAccountID, g_szAccountDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
					vRNo = pRs->Fields->GetItem("RNo")->Value;
			}
			else
			{
				DefaultLogPrint("DB Close Error\r\n");
			}
		}
		else
		{
			DefaultLogPrint("DB open Error \r\n");
			// Original logs two lines when HRESULT SUCCEEDS (inverted condition, preserved).
			if (SUCCEEDED(hrConn))
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (SUCCEEDED(hrRs))
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
	}
	catch (_com_error e)	// funclet 0x1000BE58
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s\r\n", lpszUserID, szQuery);
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x1000BEBA. Omit virtual call on slot 0 of e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%s\r\n", lpszUserID, szQuery);
	}

	if (pRs)
	{
		if (pRs->State == adStateOpen)
			pRs->Close();
		pRs.Release();
	}
	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}

	if (VT_HAS_VALUE(vRNo))
		return (long)vRNo;
	return 0;
}

// ===========================================================================
// 0x1000C0E0, size 0x67C
// Machine code identical to GetGameUserRNo (0x1000B8C0): also only reads and returns RNo.
// Name suggests "user info" but function body is identical (preserved as original).
// ===========================================================================
DLLEXPORT int GetGameUserInfo(char *lpszUserID)
{
	_ConnectionPtr pConn = NULL;	// var_1C
	_RecordsetPtr pRs = NULL;		// var_20
	_variant_t vRNo;				// pvarg
	char szConnect[1024] = "";		// var_4A0
	char szQuery[2096] = "";		// var_CD0
	char szTable[50] = "";			// var_A0
	vRNo.vt = VT_EMPTY;				// original reassigns (redundant)

	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	GetGameUserTable(lpszUserID, szTable);
	// Same result as the ADO failure path below (RNo never read): return 0.
	if (!SqlFormat(szQuery, sizeof(szQuery), " SELECT RNo FROM %s  WHERE userid = '%s' ", szTable, SqlLit(lpszUserID)))
		return 0;

	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (SUCCEEDED(hrConn) && SUCCEEDED(hrRs))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szAccountID, g_szAccountDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
					vRNo = pRs->Fields->GetItem("RNo")->Value;
			}
			else
			{
				DefaultLogPrint("DB Close Error\r\n");
			}
		}
		else
		{
			DefaultLogPrint("DB open Error \r\n");
			// Original logs two lines when HRESULT SUCCEEDS (inverted condition, preserved).
			if (SUCCEEDED(hrConn))
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (SUCCEEDED(hrRs))
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
	}
	catch (_com_error e)	// funclet 0x1000C678
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s\r\n", lpszUserID, szQuery);
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x1000C6DA. Omit virtual call on slot 0 of e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%s\r\n", lpszUserID, szQuery);
	}

	if (pRs)
	{
		if (pRs->State == adStateOpen)
			pRs->Close();
		pRs.Release();
	}
	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}

	if (VT_HAS_VALUE(vRNo))
		return (long)vRNo;
	return 0;
}

// ===========================================================================
// 0x1000C900, size 0xABC
// Query "Gamer<yy><mm>" (current month) in BillingDB by GameID and Active, only when
// lpszPortal is "Excite", "Excite1", or "Excite2" (otherwise: return -1, no query).
// lpszStartDay / lpszEndDay receive "%d" (time_t) if column has value.
// Returns 1 if PortalID has value, else 0.
// ===========================================================================
DLLEXPORT int GetGamer(char *lpszGameID, int nActive, char *lpszPortal, char *lpszStartDay, char *lpszEndDay)
{
	_ConnectionPtr pConn = NULL;	// var_20
	_RecordsetPtr pRs = NULL;		// var_1C
	int nFound = 0;					// var_38
	_variant_t vPortalID;			// pvarg
	_variant_t vStartDay;			// pvargDest
	_variant_t vEndDay;				// var_84
	char szConnect[1024] = "";		// var_504
	char szQuery[2096] = "";		// var_D34
	char szYear2[10] = "";			// var_58
	char szYear[10] = "";			// var_64
	char szTable[50] = "";			// var_104
	vPortalID.vt = VT_EMPTY;		// original reassigns (redundant)
	vStartDay.vt = VT_EMPTY;
	vEndDay.vt = VT_EMPTY;

	time_t tNow = 0;
	time(&tNow);
	struct tm *pTm = localtime(&tNow);
	int nMonth = pTm->tm_mon + 1;
	bool bSqlOk = true;				// 009 (D026): false when a SQL piece is rejected or does not fit
	if (!SqlFormat(szYear, sizeof(szYear), "%04d", pTm->tm_year + 1900))
		bSqlOk = false;
	strncpy(szYear2, &szYear[2], 2);
	szYear2[2] = 0;
	if (!SqlFormat(szTable, sizeof(szTable), "Gamer%s%02d", szYear2, nMonth))
		bSqlOk = false;

	if (strcmp(lpszPortal, "Excite") && strcmp(lpszPortal, "Excite1") && strcmp(lpszPortal, "Excite2"))
		return -1;

	sprintf(szConnect, DbConnFmt(g_szBillingIP), g_szBillingDBName, g_szBillingIP);
	bSqlOk = SqlFormat(szQuery, sizeof(szQuery), " SELECT PortalID,StartDay, EndDay  FROM %s  WHERE GameID = '%s' AND Active=%d ",
		szTable, SqlLit(lpszGameID), nActive) && bSqlOk;
	// Same result as the ADO failure path below (no column read, out buffers untouched): return 0.
	if (!bSqlOk)
		return 0;

	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (SUCCEEDED(hrConn) && SUCCEEDED(hrRs))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szBillingID, g_szBillingPWD, adConnectUnspecified);
			if (pConn->State)
			{
				pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
				{
					vPortalID = pRs->Fields->GetItem("PortalID")->Value;
					vStartDay = pRs->Fields->GetItem("StartDay")->Value;
					vEndDay = pRs->Fields->GetItem("EndDay")->Value;
					nFound = 1;
				}
				else
				{
					nFound = 0;
				}
			}
			else
			{
				DefaultLogPrint("DB Close Error\r\n");
			}
		}
		else
		{
			DefaultLogPrint("DB open Error \r\n");
			// Original logs two lines when HRESULT SUCCEEDS (inverted condition, preserved).
			if (SUCCEEDED(hrConn))
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (SUCCEEDED(hrRs))
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
	}
	catch (_com_error e)	// funclet 0x1000D118
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s\r\n", lpszGameID, szQuery);
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x1000D180. Omit virtual call on slot 0 of e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%s\r\n", lpszGameID, szQuery);
	}

	if (pRs)
	{
		if (pRs->State == adStateOpen)
			pRs->Close();
		pRs.Release();
	}
	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}

	int nRet;
	if (VT_HAS_VALUE(vPortalID))
		nRet = 1;
	else
		nRet = 0;

	// UNCERTAIN: original only assigns 6 fields of tm (single tm variable shared for two columns).
	struct tm tmTime;
	SYSTEMTIME stTime;
	if (VT_HAS_VALUE(vStartDay) && nFound)
	{
		VariantTimeToSystemTime(vStartDay.date, &stTime);
		tmTime.tm_year = stTime.wYear - 1900;
		tmTime.tm_mon = stTime.wMonth - 1;
		tmTime.tm_mday = stTime.wDay;
		tmTime.tm_hour = stTime.wHour;
		tmTime.tm_min = stTime.wMinute;
		tmTime.tm_sec = stTime.wSecond;
		// Phase 009 Step 3c: bounded by the out-buffer contract GETGAMER_DAY_OUT (Exports_K1.h); "%d" of
		// a 32-bit time_t is at most 11 characters, so this cannot fail (if it did: return 0).
		if (!SqlFormat(lpszStartDay, GETGAMER_DAY_OUT, "%d", mktime(&tmTime)))
			return 0;
	}
	if (VT_HAS_VALUE(vEndDay) && nFound)
	{
		VariantTimeToSystemTime(vEndDay.date, &stTime);
		tmTime.tm_year = stTime.wYear - 1900;
		tmTime.tm_mon = stTime.wMonth - 1;
		tmTime.tm_mday = stTime.wDay;
		tmTime.tm_hour = stTime.wHour;
		tmTime.tm_min = stTime.wMinute;
		tmTime.tm_sec = stTime.wSecond;
		// Phase 009 Step 3c: as lpszStartDay above.
		if (!SqlFormat(lpszEndDay, GETGAMER_DAY_OUT, "%d", mktime(&tmTime)))
			return 0;
	}
	return nRet;
}

// ===========================================================================
// 0x1000D670, size 0x873
// Find player's channel table in BillingDB: "<C>Channel" table by first char of userid,
// TOP 1 ... ORDER BY INSERT_DATE without DESC, so it gets the OLDEST row (string pushed at 1000D7A9).
// lpszChannel receives TABLE_NAME, or "0" if not found.
// Returns 1 if PRISTONTALE_ID column has value, else 0.
// ===========================================================================
DLLEXPORT int SearchChannelDetail(char *lpszUserID, char *lpszChannel)
{
	_ConnectionPtr pConn = NULL;	// var_1C
	_RecordsetPtr pRs = NULL;		// var_20
	int nFound = 0;					// var_28
	_variant_t vID;					// pvarg     PRISTONTALE_ID
	_variant_t vTable;				// pvargDest TABLE_NAME
	char szConnect[1024] = "";		// var_4D0
	char szQuery[2096] = "";		// var_D00
	// Phase 009 Step 3c: szYear holds "%04d" of an int, up to 11 characters (original 10 bytes).
	char szYear[12] = "";			// var_48 (original 10)
	char szYear2[10] = "";			// var_54
	vID.vt = VT_EMPTY;				// original reassigns (redundant)
	vTable.vt = VT_EMPTY;

	// Compute two-digit year but unused.
	time_t tNow = 0;
	time(&tNow);
	struct tm *pTm = localtime(&tNow);
	sprintf(szYear, "%04d", pTm->tm_year + 1900);
	strncpy(szYear2, &szYear[2], 2);

	char szTable[50] = "";			// var_D0
	szYear2[2] = 0;
	GetChannelTable(lpszUserID, szTable);
	sprintf(szConnect, DbConnFmt(g_szBillingIP), g_szBillingDBName, g_szBillingIP);
	// Same result as the ADO failure path below: lpszChannel gets "0", return 0.
	if (!SqlFormat(szQuery, sizeof(szQuery),
		" SELECT TOP 1 PRISTONTALE_ID, TABLE_NAME FROM %s  WHERE PRISTONTALE_ID = '%s'  ORDER BY INSERT_DATE ",
		szTable, SqlLit(lpszUserID)))
	{
		strcpy(lpszChannel, "0");
		return 0;
	}

	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (SUCCEEDED(hrConn) && SUCCEEDED(hrRs))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szBillingID, g_szBillingPWD, adConnectUnspecified);
			if (pConn->State)
			{
				pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
				{
					vID = pRs->Fields->GetItem("PRISTONTALE_ID")->Value;
					vTable = pRs->Fields->GetItem("TABLE_NAME")->Value;
					nFound = 1;
				}
				else
				{
					nFound = 0;
				}
			}
			else
			{
				DefaultLogPrint("DB Close Error\r\n");
			}
		}
		else
		{
			DefaultLogPrint("DB open Error \r\n");
			// Original logs two lines when HRESULT SUCCEEDS (inverted condition, preserved).
			if (SUCCEEDED(hrConn))
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (SUCCEEDED(hrRs))
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
	}
	catch (_com_error e)	// funclet 0x1000DD78
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s\r\n", lpszUserID, szQuery);
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x1000DDE0. Omit virtual call on slot 0 of e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%s\r\n", lpszUserID, szQuery);
	}

	if (pRs)
	{
		if (pRs->State == adStateOpen)
			pRs->Close();
		pRs.Release();
	}
	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}

	int nRet;
	if (VT_HAS_VALUE(vID))
		nRet = 1;
	else
		nRet = 0;

	if (VT_HAS_VALUE(vTable) && nFound)
	{
		_bstr_t bstrTable = vTable;
		// Phase 009 Step 3c: bounded by the out-buffer contract SEARCHCHANNEL_CHANNEL_OUT (Exports_K1.h,
		// the smallest caller buffer). TABLE_NAME is varchar(20), so it always fits; a value that did
		// not would end like no row: lpszChannel "0", return 0.
		if (!SafeCopy(lpszChannel, SEARCHCHANNEL_CHANNEL_OUT, (const char *)bstrTable))
		{
			strcpy(lpszChannel, "0");
			nRet = 0;
		}
	}
	else
	{
		strcpy(lpszChannel, "0");
	}
	return nRet;
}

// ===========================================================================
// 0x1000E110, size 0x554
// UPDATE "Gamer<yy><mm>" (current month) in BillingDB: Active = nActive by GameID,
// only when lpszPortal is "Excite", "Excite1", or "Excite2" (otherwise: return -1).
// Returns 1 if UPDATE ran, 0 if connection failed to open or ADO error.
// ===========================================================================
DLLEXPORT int SetGamerActive(char *lpszGameID, int nActive, char *lpszPortal)
{
	_ConnectionPtr pConn = NULL;	// var_18
	_RecordsetPtr pRs = NULL;		// var_7C, unused
	int nRet = 0;					// var_24
	_variant_t vUnused1;			// pvarg, unused
	_variant_t vUnused2;			// var_50, unused
	_variant_t vUnused3;			// var_70, unused
	char szConnect[1024] = "";		// var_4D0
	char szQuery[2096] = "";		// var_D00
	char szYear2[10] = "";			// var_30
	char szYear[10] = "";			// var_3C
	char szTable[50] = "";			// var_D0
	vUnused1.vt = VT_EMPTY;			// original reassigns (redundant)
	vUnused2.vt = VT_EMPTY;
	vUnused3.vt = VT_EMPTY;

	time_t tNow = 0;
	time(&tNow);
	struct tm *pTm = localtime(&tNow);
	int nMonth = pTm->tm_mon + 1;
	bool bSqlOk = true;				// 009 (D026): false when a SQL piece is rejected or does not fit
	if (!SqlFormat(szYear, sizeof(szYear), "%04d", pTm->tm_year + 1900))
		bSqlOk = false;
	strncpy(szYear2, &szYear[2], 2);
	szYear2[2] = 0;
	if (!SqlFormat(szTable, sizeof(szTable), "Gamer%s%02d", szYear2, nMonth))
		bSqlOk = false;

	if (strcmp(lpszPortal, "Excite") && strcmp(lpszPortal, "Excite1") && strcmp(lpszPortal, "Excite2"))
		return -1;

	sprintf(szConnect, DbConnFmt(g_szBillingIP), g_szBillingDBName, g_szBillingIP);
	bSqlOk = SqlFormat(szQuery, sizeof(szQuery), " UPDATE %s SET Active=%d  WHERE GameID = '%s' ", szTable, nActive, SqlLit(lpszGameID)) && bSqlOk;
	// Same result as the ADO failure path below (no UPDATE run): return 0.
	if (!bSqlOk)
		return 0;

	try
	{
		HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
		if (FAILED(hr))
		{
			DefaultLogPrint("DB open Error \r\n");
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szBillingID, g_szBillingPWD, adConnectUnspecified);
			if (pConn->State)
			{
				// Raw VARIANT (no unwind entry): VariantInit / VariantClear unchecked.
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
				nRet = 1;
			}
		}
	}
	catch (_com_error e)	// funclet 0x1000E487
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s\r\n", lpszGameID, szQuery);
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x1000E4EF. Omit virtual call on slot 0 of e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%s\r\n", lpszGameID, szQuery);
	}

	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}
	return nRet;
}

// ===========================================================================
// 0x1000E7D0, size 0x8B1
// Seconds played: now - EditDay (if EditDay has value), otherwise now - StartDay.
// Returns 0 if that timestamp is in the future. Original bug: if no row, ADO error, or both EditDay and
// StartDay are NULL, it still passes StartDay .date to VariantTimeToSystemTime (1000EF87-1000EFEF).
// date 0 (1899) -> mktime returns -1 -> function returns now + 1; garbage date yields CRT-dependent result.
// Phase 009 Step 4 (009-S4-3): fixed, those cases return 0.
// ===========================================================================
DLLEXPORT int GetPCUseTime(char *lpszUserID, char *lpszServerName)
{
	_ConnectionPtr pConn = NULL;	// var_18
	_RecordsetPtr pRs = NULL;		// var_1C
	int nUseTime = 0;				// var_44
	_variant_t vStartDay;			// pvarg
	_variant_t vEditDay;			// pvargDest
	_variant_t vUnused;				// var_A0, unused
	vStartDay.vt = VT_EMPTY;		// original reassigns (redundant)
	vEditDay.vt = VT_EMPTY;
	vUnused.vt = VT_EMPTY;
	char szConnect[1024] = "";		// var_4E4
	char szQuery[2096] = "";		// var_D14
	char szTable[50] = "";			// var_E4

	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	char szServerName[512];			// var_F14, copied but unused (SQL query uses lpszServerName)
	// Phase 009 Step 3c: copied whole or the call returns 0 like a rejected query below (no log).
	// The original overflowed szServerName[512] from 512 characters.
	if (!SafeCopy(szServerName, sizeof(szServerName), lpszServerName))
		return 0;
	GetGameUserTable(lpszUserID, szTable);
	// A rejected query returns 0 ("not started yet"), as the ADO failure path below does since 009-S4-3.
	if (!SqlFormat(szQuery, sizeof(szQuery), " SELECT StartDay, EditDay FROM %s  WHERE userid = '%s' AND ServerName = '%s'  ",
		szTable, SqlLit(lpszUserID), SqlLit(lpszServerName)))
		return 0;

	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (SUCCEEDED(hrConn) && SUCCEEDED(hrRs))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szAccountID, g_szAccountDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
				{
					vStartDay = pRs->Fields->GetItem("StartDay")->Value;
					vEditDay = pRs->Fields->GetItem("EditDay")->Value;
				}
			}
			else
			{
				DefaultLogPrint("DB Close Error\r\n");
			}
		}
		else
		{
			DefaultLogPrint("DB open Error \r\n");
			// Original logs two lines when HRESULT SUCCEEDS (inverted condition, preserved).
			if (SUCCEEDED(hrConn))
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (SUCCEEDED(hrRs))
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
	}
	catch (_com_error e)	// funclet 0x1000EEF7
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s\r\n", lpszUserID, szQuery);
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x1000EF5F. Omit virtual call on slot 0 of e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%s\r\n", lpszUserID, szQuery);
	}

	if (pRs)
	{
		if (pRs->State == adStateOpen)
			pRs->Close();
		pRs.Release();
	}
	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}

	// UNCERTAIN: original only assigns 6 fields of tm (tm_isdst... uninitialized).
	struct tm tmTime;
	SYSTEMTIME stTime;
	if (VT_HAS_VALUE(vEditDay))
	{
		VariantTimeToSystemTime(vEditDay.date, &stTime);
		tmTime.tm_year = stTime.wYear - 1900;
		tmTime.tm_mon = stTime.wMonth - 1;
		tmTime.tm_mday = stTime.wDay;
		tmTime.tm_hour = stTime.wHour;
		tmTime.tm_min = stTime.wMinute;
		tmTime.tm_sec = stTime.wSecond;
		time_t tEditDay = mktime(&tmTime);
		time_t tNow = 0;
		time(&tNow);
		if (tNow > tEditDay)
			nUseTime = tNow - tEditDay;
	}
	else if (VT_HAS_VALUE(vStartDay))
	{
		// Phase 009 Step 4 (009-S4-3): the original converted StartDay without checking it has a value, so no
		// row, an ADO error or a NULL StartDay read the .date of an empty VARIANT (mktime -1, return now + 1).
		// Those cases now return 0 (nUseTime unchanged), as GetUserDisuseDayTime checks its date first.
		VariantTimeToSystemTime(vStartDay.date, &stTime);
		tmTime.tm_year = stTime.wYear - 1900;
		tmTime.tm_mon = stTime.wMonth - 1;
		tmTime.tm_mday = stTime.wDay;
		tmTime.tm_hour = stTime.wHour;
		tmTime.tm_min = stTime.wMinute;
		tmTime.tm_sec = stTime.wSecond;
		time_t tStartDay = mktime(&tmTime);
		time_t tNow = 0;
		time(&tNow);
		if (tNow > tStartDay)
			nUseTime = tNow - tStartDay;
	}
	return nUseTime;
}
