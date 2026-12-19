// K6.cpp - part K6 (005-03): SetBilling .. GetGameLogStartEndTime (0x10029B90 - 0x10030A5F)
// Reconstructed from server/Database.dll (VC7) per re/dump/Database/funcs, 2026-12-11.
// Faithful reconstruction: preserves original behavior, including bugs. Fixes will follow in a later step.
// This part does not call exports from other parts (Exports_K6_extern.h not needed).
#include "DatabaseDll.h"
#include "../../Shared/SqlSafe.h"

// Phase 009 (D026): a query that cannot be built safely (SqlFormat / SafeCopy false) fails the call
// through the function's existing ADO error path: _com_issue_error(E_INVALIDARG) is thrown inside the
// try, so the same catch, cleanup and return run as when Execute / Open throws. The query is not sent.

// Original checks "has value" with two comparisons: vt != VT_NULL then vt != VT_EMPTY.
#ifndef VT_HAS_VALUE
#define VT_HAS_VALUE(v)		((v).vt != VT_NULL && (v).vt != VT_EMPTY)
#endif

// Shared date-time format string (original: single constant "%02d-%02d-%04d %02d:%02d:%02d").
#define K6_TIME_FORMAT		"%02d-%02d-%04d %02d:%02d:%02d"

// ===========================================================================
// 0x10029B90, size 0x48A
// BillingDB: updates UPDATE_CHECK flag of billing plan NUM = nBillingNum.
//   nFlag 1: 'N' -> 'U'      nFlag 2: 'U' -> 'Y'      other: empty SQL query
// lpszChannel is the table name. Returns 1 if Execute ran, 0 otherwise.
// ===========================================================================
DLLEXPORT int SetBilling(char *lpszUserID, char *lpszChannel, int nBillingNum,
						 char *lpszGPCode, int nFlag)
{
	_ConnectionPtr pConn = NULL;		// var_18
	char szConnect[1024] = "";			// var_C7C
	char szQuery[2096] = "";			// var_87C
	int nRet = 0;						// var_1C

	// Original pushed extra g_szBillingIP though format string has only one %s; now Data Source (D014, see DatabaseDll.h).
	sprintf(szConnect, DbConnFmt(g_szBillingIP), g_szBillingDBName, g_szBillingIP);

	char szGPCode[18] = "";				// var_30 (18 bytes)
	// Phase 009 Step 3c: the original strcpy overflowed szGPCode on a GPCode longer than 17. A GPCode
	// that does not fit (or NULL) builds no query and fails through the D026 ADO error path (returns 0).
	bool bGPCodeOk = SafeCopy(szGPCode, sizeof(szGPCode), lpszGPCode);

	// Plan type by first char: 'D' -> 0, 'H' -> 1, other -> 0. Both branches build the same SQL query.
	int nGoodsType = 0;
	if (szGPCode[0] == 'D')
		nGoodsType = 0;
	else if (szGPCode[0] == 'H')
		nGoodsType = 1;

	// lpszChannel is a table name: allow-listed by SqlIdent.
	bool bSqlOk = true;
	if (!bGPCodeOk)
		bSqlOk = false;					// Phase 009 Step 3c: GPCode did not fit (see above)
	else if (nFlag == 1)
	{
		if (nGoodsType == 0)
			bSqlOk = SqlFormat(szQuery, sizeof(szQuery), "update %s set UPDATE_CHECK = 'U'  where PRISTONTALE_ID = '%s' and  NUM = %d and UPDATE_CHECK='N' ",
				SqlIdent(lpszChannel), SqlLit(lpszUserID), nBillingNum);
		else if (nGoodsType == 1)
			bSqlOk = SqlFormat(szQuery, sizeof(szQuery), "update %s set UPDATE_CHECK = 'U'  where PRISTONTALE_ID = '%s' and  NUM = %d and UPDATE_CHECK='N' ",
				SqlIdent(lpszChannel), SqlLit(lpszUserID), nBillingNum);
	}
	else if (nFlag == 2)
	{
		if (nGoodsType == 0)
			bSqlOk = SqlFormat(szQuery, sizeof(szQuery), "update %s set UPDATE_CHECK = 'Y'  where PRISTONTALE_ID = '%s' and NUM = %d and UPDATE_CHECK='U' ",
				SqlIdent(lpszChannel), SqlLit(lpszUserID), nBillingNum);
		else if (nGoodsType == 1)
			bSqlOk = SqlFormat(szQuery, sizeof(szQuery), "update %s set UPDATE_CHECK = 'Y'  where PRISTONTALE_ID = '%s' and NUM = %d and UPDATE_CHECK='U' ",
				SqlIdent(lpszChannel), SqlLit(lpszUserID), nBillingNum);
		else if (nGoodsType == 2)	// never true (original has this branch)
			bSqlOk = SqlFormat(szQuery, sizeof(szQuery), "update %s set UPDATE_CHECK = 'Y'  where PRISTONTALE_ID = '%s' and NUM = %d and UPDATE_CHECK='U' ",
				SqlIdent(lpszChannel), SqlLit(lpszUserID), nBillingNum);
	}

	DefaultLogPrintf("SetBilling DB %s\r\n", szQuery);

	try
	{
		if (!bSqlOk)
			_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
		HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
		if (FAILED(hr))
		{
			DefaultLogPrintf("DB ?? ??E%s\r\n", lpszUserID);
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szBillingID, g_szBillingPWD, adConnectUnspecified);
			if (pConn->State)
			{
				VARIANT vRecordsAffected;		// raw VARIANT: VariantInit / VariantClear, no destructor
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
				nRet = 1;
			}
		}
	}
	catch (_com_error e)	// funclet 0x10029EDD
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%d|%s\r\n", lpszUserID, nFlag, szQuery);
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x10029F43. Original calls virtual method
	// slot 0 on e, discards result, does not Delete(): omit that call.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%d|%s\r\n", lpszUserID, nFlag, szQuery);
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
// 0x1002A150, size 0x3B3
// BillingLogDB: inserts one ChannelLog row. Returns 1 if Execute ran, 0 otherwise.
// ===========================================================================
DLLEXPORT int SetBillingLog(int nBillingNum, char *lpszChannel, char *lpszUserID,
							const char *lpszServer, const char *lpszCode,
							const char *lpszMemo)
{
	_ConnectionPtr pConn = NULL;		// var_18
	char szConnect[1024] = "";			// var_44C
	char szQuery[2096] = "";			// var_C7C
	int nRet = 0;						// var_20

	sprintf(szConnect, DbConnFmt(g_szBillingLogIP), g_szBillingLogDBName, g_szBillingLogIP);
	// "Operater" (typo) preserved as in original.
	bool bSqlOk = SqlFormat(szQuery, sizeof(szQuery), "insert into ChannelLog (BNum, ChannelName, UserID, Operater, OperCode, Note )  values(%d, '%s','%s','%s','%s','%s')",
		nBillingNum, SqlLit(lpszChannel), SqlLit(lpszUserID), SqlLit(lpszServer), SqlLit(lpszCode), SqlLit(lpszMemo));

	try
	{
		if (!bSqlOk)
			_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
		HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
		if (FAILED(hr))
		{
			DefaultLogPrintf("DB ?? ??E%s \r\n", szQuery);
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szBillingLogID, g_szBillingLogPWD, adConnectUnspecified);
			if (pConn->State)
			{
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
				nRet = 1;
			}
		}
	}
	catch (_com_error e)	// funclet 0x1002A3D6
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s \r\n", szQuery);
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x1002A434. Omit virtual slot 0 call on e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s \r\n", szQuery);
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
// 0x1002A600, size 0x3B3
// BillingLogDB: inserts one GameUserLog row. Machine code is identical to SetBillingLog, only the SQL differs.
// ===========================================================================
DLLEXPORT int SetGameUserGPCodeLog(int nBillingNum, char *lpszChannel, char *lpszUserID,
								   const char *lpszServer, const char *lpszCode,
								   const char *lpszMemo)
{
	_ConnectionPtr pConn = NULL;		// var_18
	char szConnect[1024] = "";			// var_44C
	char szQuery[2096] = "";			// var_C7C
	int nRet = 0;						// var_20

	sprintf(szConnect, DbConnFmt(g_szBillingLogIP), g_szBillingLogDBName, g_szBillingLogIP);
	bool bSqlOk = SqlFormat(szQuery, sizeof(szQuery), "insert into GameUserLog (BNum, ChannelName, UserID, Operator, OperCode, Note )  values(%d, '%s','%s','%s','%s','%s')",
		nBillingNum, SqlLit(lpszChannel), SqlLit(lpszUserID), SqlLit(lpszServer), SqlLit(lpszCode), SqlLit(lpszMemo));

	try
	{
		if (!bSqlOk)
			_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
		HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
		if (FAILED(hr))
		{
			DefaultLogPrintf("DB ?? ??E%s \r\n", szQuery);
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szBillingLogID, g_szBillingLogPWD, adConnectUnspecified);
			if (pConn->State)
			{
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
				nRet = 1;
			}
		}
	}
	catch (_com_error e)	// funclet 0x1002A886
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s \r\n", szQuery);
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x1002A8E4. Omit virtual slot 0 call on e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s \r\n", szQuery);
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
// 0x1002AAB0, size 0x45E
// AccountDB: StartDay = current time. Returns 1 if Execute ran, 0 otherwise.
// ===========================================================================
DLLEXPORT int SetStartDay(char *lpszUserID)
{
	_ConnectionPtr pConn = NULL;		// var_18
	int nRet = 0;						// var_24
	char szConnect[1024] = "";			// var_684
	char szQuery[2096] = "";			// var_EB4
	char szTable[50] = "";				// var_84

	time_t tNow;
	time(&tNow);
	struct tm *ptm = localtime(&tNow);
	char szTime[512] = "";				// var_284
	sprintf(szTime, K6_TIME_FORMAT, ptm->tm_mon + 1, ptm->tm_mday, ptm->tm_year + 1900,
		ptm->tm_hour, ptm->tm_min, ptm->tm_sec);

	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	GetGameUserTable(lpszUserID, szTable);

	try
	{
		HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
		if (FAILED(hr))
		{
			DefaultLogPrintf("DB ?? ??EStartDay) %s\r\n", lpszUserID);
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szAccountID, g_szAccountDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				if (!SqlFormat(szQuery, sizeof(szQuery), "update %s set StartDay = '%s' where userid = '%s'",
					szTable, SqlLit(szTime), SqlLit(lpszUserID)))
					_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
				nRet = 1;
			}
		}
	}
	catch (_com_error e)	// funclet 0x1002AE7D
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszUserID, "1", szQuery);
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x1002AEE4. Omit virtual slot 0 call on e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszUserID, "1", szQuery);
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
// 0x1002B030, size 0x403
// AccountDB: LastDay = tLastDay, inuse = '0', RNo = SNo = NULL for userid on server
// lpszServerName. Returns 1 if Execute ran, -1 on connection creation / ADO error, 0 if connection closed.
// ===========================================================================
DLLEXPORT int SetLastDayInuse(char *lpszUserID, time_t tLastDay, char *lpszServerName)
{
	_ConnectionPtr pConn = NULL;		// var_18
	int nRet = 0;						// var_20
	char szConnect[1024] = "";			// var_900
	char szQuery[1024] = "";			// var_500 (1024 bytes)
	char szTable[50] = "";				// var_70

	struct tm *ptm = localtime(&tLastDay);
	char szTime[128] = "";				// var_100 (128 bytes)
	sprintf(szTime, K6_TIME_FORMAT, ptm->tm_mon + 1, ptm->tm_mday, ptm->tm_year + 1900,
		ptm->tm_hour, ptm->tm_min, ptm->tm_sec);

	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	GetGameUserTable(lpszUserID, szTable);
	bool bSqlOk = SqlFormat(szQuery, sizeof(szQuery), "UPDATE %s SET LastDay = '%s', inuse='0', RNo=NULL, SNo=NULL  WHERE userid = '%s' and ServerName='%s' ",
		szTable, SqlLit(szTime), SqlLit(lpszUserID), SqlLit(lpszServerName));

	try
	{
		if (!bSqlOk)
			_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path (-1), nothing sent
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
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
				nRet = 1;
			}
		}
	}
	catch (_com_error e)	// funclet 0x1002B330; original does not call e.Description()
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
		nRet = -1;
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x1002B35D. Omit virtual slot 0 call on e.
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
// 0x1002B550, size 0x45E
// AccountDB: EditDay = tEditDay. Returns 1 if Execute ran, 0 otherwise.
// Original calls time() into a local variable and discards it; the date written is tEditDay.
// ===========================================================================
DLLEXPORT int SetEditDayPC(char *lpszUserID, time_t tEditDay)
{
	_ConnectionPtr pConn = NULL;		// var_18
	int nRet = 0;						// var_24
	char szConnect[1024] = "";			// var_684
	char szQuery[2096] = "";			// var_EB4
	char szTable[50] = "";				// var_84

	time_t tNow;						// var_30, unused
	time(&tNow);
	struct tm *ptm = localtime(&tEditDay);
	char szTime[512] = "";				// var_284
	sprintf(szTime, K6_TIME_FORMAT, ptm->tm_mon + 1, ptm->tm_mday, ptm->tm_year + 1900,
		ptm->tm_hour, ptm->tm_min, ptm->tm_sec);

	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	GetGameUserTable(lpszUserID, szTable);

	try
	{
		HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
		if (FAILED(hr))
		{
			DefaultLogPrintf("DB ?? ??EStartDay) %s\r\n", lpszUserID);
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szAccountID, g_szAccountDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				if (!SqlFormat(szQuery, sizeof(szQuery), "update %s set EditDay = '%s' where userid = '%s'",
					szTable, SqlLit(szTime), SqlLit(lpszUserID)))
					_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
				nRet = 1;
			}
		}
	}
	catch (_com_error e)	// funclet 0x1002B91D
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszUserID, "1", szQuery);
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x1002B984. Omit virtual slot 0 call on e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszUserID, "1", szQuery);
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
// 0x1002BAD0, size 0x462
// AccountDB: EditDay = current time, RNo = nRNo. Returns 1 if Execute ran, 0 otherwise.
// ===========================================================================
DLLEXPORT int SetEditDayRNoPC(char *lpszUserID, int nRNo)
{
	_ConnectionPtr pConn = NULL;		// var_18
	int nRet = 0;						// var_24
	char szConnect[1024] = "";			// var_684
	char szQuery[2096] = "";			// var_EB4
	char szTable[50] = "";				// var_84

	time_t tNow;
	time(&tNow);
	struct tm *ptm = localtime(&tNow);
	char szTime[512] = "";				// var_284
	sprintf(szTime, K6_TIME_FORMAT, ptm->tm_mon + 1, ptm->tm_mday, ptm->tm_year + 1900,
		ptm->tm_hour, ptm->tm_min, ptm->tm_sec);

	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	GetGameUserTable(lpszUserID, szTable);

	try
	{
		HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
		if (FAILED(hr))
		{
			DefaultLogPrintf("DB ?? ??EStartDay) %s\r\n", lpszUserID);
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szAccountID, g_szAccountDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				if (!SqlFormat(szQuery, sizeof(szQuery), "update %s set EditDay = '%s', RNo=%d where userid = '%s'",
					szTable, SqlLit(szTime), nRNo, SqlLit(lpszUserID)))
					_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
				nRet = 1;
			}
		}
	}
	catch (_com_error e)	// funclet 0x1002BEA1
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszUserID, "1", szQuery);
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x1002BF08. Omit virtual slot 0 call on e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszUserID, "1", szQuery);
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
// 0x1002C060, size 0x44C
// AccountDB: EditDay = tEditDay, RNo = nRNo. Returns 1 if Execute ran, 0 otherwise.
// ===========================================================================
DLLEXPORT int SetEditDayRNoPCTime(char *lpszUserID, int nRNo, time_t tEditDay)
{
	_ConnectionPtr pConn = NULL;		// var_18
	int nRet = 0;						// var_24
	char szConnect[1024] = "";			// var_680
	char szQuery[2096] = "";			// var_EB0
	char szTable[50] = "";				// var_80

	struct tm *ptm = localtime(&tEditDay);
	char szTime[512] = "";				// var_280
	sprintf(szTime, K6_TIME_FORMAT, ptm->tm_mon + 1, ptm->tm_mday, ptm->tm_year + 1900,
		ptm->tm_hour, ptm->tm_min, ptm->tm_sec);

	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	GetGameUserTable(lpszUserID, szTable);

	try
	{
		HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
		if (FAILED(hr))
		{
			DefaultLogPrintf("DB ?? ??ESetEditDayRNoPCTime) %s\r\n", lpszUserID);
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szAccountID, g_szAccountDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				if (!SqlFormat(szQuery, sizeof(szQuery), "update %s set EditDay = '%s', RNo=%d where userid = '%s'",
					szTable, SqlLit(szTime), nRNo, SqlLit(lpszUserID)))
					_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
				nRet = 1;
			}
		}
	}
	catch (_com_error e)	// funclet 0x1002C41B
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszUserID, "1", szQuery);
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x1002C482. Omit virtual slot 0 call on e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszUserID, "1", szQuery);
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
// 0x1002C5D0, size 0x7B4
// AccountDB: reads StartDay (nType 0) or LastDay (nType 1), copies as string to lpszOut.
// Returns 0; or -1 and lpszOut = "-1" if no value. Other nType: writes nothing, returns 0.
// ORIGINAL BUG: pRs was never CreateInstance'd. pRs->Open threw
// _com_error(E_POINTER) (machine code calls _com_issue_error(0x80004003) then Open with this = 0),
// so the function always logged "DB Error" and returned -1 for nType 0 / 1.
// Phase 009 Step 4 (009-S4-6): fixed, pRs is created; the query runs and the out text is the date.
// ===========================================================================
DLLEXPORT int GetStartLastDay(char *lpszUserID, char *lpszOut, int nType)
{
	_ConnectionPtr pConn = NULL;		// var_18
	_RecordsetPtr pRs = NULL;			// var_78 (the original never created it; see above, 009-S4-6)
	char szConnect[1024] = "";			// var_6BC
	char szQuery[2096] = "";			// var_EEC
	char szTable[50] = "";				// var_BC

	_variant_t vStartDay;				// pvarg
	_variant_t vLastDay;				// pvargDest
	int bFound = 0;						// var_28
	int nRet = 0;						// var_2C
	vStartDay.vt = VT_EMPTY;
	vLastDay.vt = VT_EMPTY;

	time_t tNow;
	time(&tNow);
	struct tm *ptm = localtime(&tNow);
	char szTime[512] = "";				// var_2BC, unused
	sprintf(szTime, K6_TIME_FORMAT, ptm->tm_mon + 1, ptm->tm_mday, ptm->tm_year + 1900,
		ptm->tm_hour, ptm->tm_min, ptm->tm_sec);

	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	GetGameUserTable(lpszUserID, szTable);
	bool bSqlOk = SqlFormat(szQuery, sizeof(szQuery), " SELECT StartDay, LastDay  FROM %s  WHERE userid = '%s'  ", szTable, SqlLit(lpszUserID));

	try
	{
		if (!bSqlOk)
			_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path (lpszOut "-1"), nothing sent
		HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
		// Phase 009 Step 4 (009-S4-6): the original never created pRs, so pRs->Open threw E_POINTER before
		// any SQL. Created here, as GetUserDisuseDayTime does; a failure takes the existing log line.
		if (SUCCEEDED(hr))
			hr = pRs.CreateInstance(__uuidof(Recordset));
		if (FAILED(hr))
		{
			DefaultLogPrintf("DB ?? ??EStartDay) %s\r\n", lpszUserID);
		}
		else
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
					vLastDay = pRs->Fields->GetItem("LastDay")->Value;
					bFound = 1;
				}
				else
				{
					bFound = 0;
				}
			}
			else
			{
				DefaultLogPrint("DB Close Error\r\n");
			}
		}
	}
	catch (_com_error e)	// funclet 0x1002CC60
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszUserID, "1", szQuery);
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x1002CCCD. Omit virtual slot 0 call on e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszUserID, "1", szQuery);
	}

	// Phase 009 Step 4 (009-S4-6): pRs now exists; closed and released as in GetUserDisuseDayTime.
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

	// Phase 009 Step 3c: the date text is bounded by GETSTARTLASTDAY_OUT (Exports_K6.h); a value that does
	// not fit takes the "-1" / -1 branch of a missing value. The text is the VARIANT date as _bstr_t
	// converts it (user locale of the process), e.g. "01/03/2025 9:30:00 AM" on the comparison host.
	if (nType == 0)
	{
		if (VT_HAS_VALUE(vStartDay) && bFound
			&& SafeCopy(lpszOut, GETSTARTLASTDAY_OUT, (const char *)_bstr_t(vStartDay)))
		{
			// copied
		}
		else
		{
			strcpy(lpszOut, "-1");
			nRet = -1;
		}
	}
	else if (nType == 1)
	{
		if (VT_HAS_VALUE(vLastDay) && bFound
			&& SafeCopy(lpszOut, GETSTARTLASTDAY_OUT, (const char *)_bstr_t(vLastDay)))
		{
			// copied
		}
		else
		{
			strcpy(lpszOut, "-1");
			nRet = -1;
		}
	}
	return nRet;
}

// ===========================================================================
// 0x1002CF80, size 0x77B
// AccountDB: reads DisuseDay for userid, returns time_t (32-bit, as int).
// Returns -1 if no row / NULL value / error.
// ===========================================================================
DLLEXPORT int GetUserDisuseDayTime(char *lpszUserID)
{
	_ConnectionPtr pConn = NULL;		// var_1C
	_RecordsetPtr pRs = NULL;			// var_20
	char szConnect[1024] = "";			// var_6CC
	char szQuery[2096] = "";			// var_EFC
	char szTable[50] = "";				// var_CC

	_variant_t vDisuseDay;				// pvarg
	int bFound = 0;						// var_2C
	vDisuseDay.vt = VT_EMPTY;

	time_t tNow;
	time(&tNow);
	struct tm *ptm = localtime(&tNow);
	char szTime[512] = "";				// var_2CC, unused
	sprintf(szTime, K6_TIME_FORMAT, ptm->tm_mon + 1, ptm->tm_mday, ptm->tm_year + 1900,
		ptm->tm_hour, ptm->tm_min, ptm->tm_sec);

	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	GetGameUserTable(lpszUserID, szTable);
	bool bSqlOk = SqlFormat(szQuery, sizeof(szQuery), " SELECT DisuseDay FROM %s  WHERE userid = '%s' ", szTable, SqlLit(lpszUserID));

	try
	{
		if (!bSqlOk)
			_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path (-1), nothing sent
		HRESULT hrCon = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (FAILED(hrCon) || FAILED(hrRs))
		{
			DefaultLogPrint("DB open Error \r\n");
			// Original prints the two lines below when HRESULT SUCCEEDS (inverted sense), preserved.
			if (SUCCEEDED(hrCon))
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (SUCCEEDED(hrRs))
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szAccountID, g_szAccountDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
				{
					vDisuseDay = pRs->Fields->GetItem("DisuseDay")->Value;
					bFound = 1;
				}
				else
				{
					bFound = 0;
				}
			}
			else
			{
				DefaultLogPrint("DB Close Error\r\n");
			}
		}
	}
	catch (_com_error e)	// funclet 0x1002D606
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszUserID, "1", szQuery);
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x1002D673. Omit virtual slot 0 call on e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszUserID, "1", szQuery);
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

	time_t tRet;
	if (VT_HAS_VALUE(vDisuseDay) && bFound)
	{
		// UNCERTAIN: original only assigns 6 tm fields; tm_isdst / tm_wday / tm_yday uninitialized.
		SYSTEMTIME stTime;
		struct tm tmTime;
		VariantTimeToSystemTime(vDisuseDay.date, &stTime);
		tmTime.tm_year = stTime.wYear - 1900;
		tmTime.tm_mon = stTime.wMonth - 1;
		tmTime.tm_mday = stTime.wDay;
		tmTime.tm_hour = stTime.wHour;
		tmTime.tm_min = stTime.wMinute;
		tmTime.tm_sec = stTime.wSecond;
		tRet = mktime(&tmTime);
	}
	else
	{
		tRet = -1;
	}
	return (int)tRet;
}

// ===========================================================================
// 0x1002D8E0, size 0x761
// AccountDB: intended to read PC bang UsePeriod by IP. Returns time_t (as int), -1 if missing.
// ORIGINAL BUGS (preserved):
//   - IP in the SQL query comes from an uninitialized 256-byte local array never written to (var_798).
//     Phase 009 Step 4 (009-S4-4): now zero-initialised (IP '').
//   - SQL selects UsePeriod but reads field "DisuseDay" (GetItem will throw _com_error).
//   - The sole parameter is only used in error logs.
// UNCERTAIN: parameter name. Original prints it in the userid position of the error log; may be IP.
// ===========================================================================
DLLEXPORT int GetPCDisuseDayTime(char *lpszUserID)
{
	_ConnectionPtr pConn = NULL;		// var_1C
	_RecordsetPtr pRs = NULL;			// var_20
	char szConnect[1024] = "";			// var_698
	char szQuery[2096] = "";			// var_FC8

	_variant_t vDisuseDay;				// pvarg
	int bFound = 0;						// var_2C
	vDisuseDay.vt = VT_EMPTY;

	time_t tNow;
	time(&tNow);
	struct tm *ptm = localtime(&tNow);
	char szTime[512] = "";				// var_298, unused
	sprintf(szTime, K6_TIME_FORMAT, ptm->tm_mon + 1, ptm->tm_mday, ptm->tm_year + 1900,
		ptm->tm_hour, ptm->tm_min, ptm->tm_sec);

	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	// var_798: UNCERTAIN, original neither initializes nor writes it.
	// Phase 009 Step 4 (009-S4-4): zero-initialised (D024): the WHERE clause and the catch log lines read
	// IP '' instead of stack garbage. Nothing fills it (the original never did; which value was meant is
	// not known), so the query finds no row and the function returns -1.
	char szIP[256] = "";
	bool bSqlOk = SqlFormat(szQuery, sizeof(szQuery), " SELECT UsePeriod FROM RegIPAddress  WHERE (RNo IN  (SELECT   RNo  FROM  IPList  WHERE IP = '%s' )) AND Active ='1' ",
		SqlLit(szIP));
	DefaultLogPrint("GetPCDisuseDayTime \r\n");

	try
	{
		if (!bSqlOk)
			_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path (-1), nothing sent
		HRESULT hrCon = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (FAILED(hrCon) || FAILED(hrRs))
		{
			DefaultLogPrint("DB open Error \r\n");
			// Original prints the two lines below when HRESULT SUCCEEDS (inverted sense), preserved.
			if (SUCCEEDED(hrCon))
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (SUCCEEDED(hrRs))
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szAccountID, g_szAccountDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
				{
					vDisuseDay = pRs->Fields->GetItem("DisuseDay")->Value;
					bFound = 1;
				}
				else
				{
					bFound = 0;
				}
			}
			else
			{
				DefaultLogPrint("DB Close Error\r\n");
			}
		}
	}
	catch (_com_error e)	// funclet 0x1002DF4C
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszUserID, "1", szQuery);
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x1002DFB9. Omit virtual slot 0 call on e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszUserID, "1", szQuery);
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

	time_t tRet;
	if (VT_HAS_VALUE(vDisuseDay) && bFound)
	{
		// UNCERTAIN: original only assigns 6 tm fields.
		SYSTEMTIME stTime;
		struct tm tmTime;
		VariantTimeToSystemTime(vDisuseDay.date, &stTime);
		tmTime.tm_year = stTime.wYear - 1900;
		tmTime.tm_mon = stTime.wMonth - 1;
		tmTime.tm_mday = stTime.wDay;
		tmTime.tm_hour = stTime.wHour;
		tmTime.tm_min = stTime.wMinute;
		tmTime.tm_sec = stTime.wSecond;
		tRet = mktime(&tmTime);
	}
	else
	{
		tRet = -1;
	}
	return (int)tRet;
}

// ===========================================================================
// 0x1002E230, size 0xB4E
// AccountDB: reads StartDay, LastDay, EditDay for userid; returns time_t (as int) of field
// selected by nType: 0 StartDay, 1 LastDay, 2 EditDay. -1 if no value.
// Other nType: returns 0. ADO error: returns 0 immediately in catch; D006 catch: returns 1 (as in original).
// ===========================================================================
DLLEXPORT int GetStartLastEditDayTime(char *lpszUserID, int nType)
{
	_ConnectionPtr pConn = NULL;		// var_1C
	_RecordsetPtr pRs = NULL;			// var_18
	char szConnect[1024] = "";			// var_6F0
	char szQuery[2096] = "";			// var_F20
	char szTable[50] = "";				// var_F0

	int bFound = 0;						// var_2C
	int nRet = 0;						// var_40, returned when nType is not 0/1/2
	_variant_t vStartDay;				// pvarg
	_variant_t vLastDay;				// pvargDest
	_variant_t vEditDay;				// var_84
	vStartDay.vt = VT_EMPTY;
	vLastDay.vt = VT_EMPTY;
	vEditDay.vt = VT_EMPTY;

	time_t tNow;
	time(&tNow);
	struct tm *ptm = localtime(&tNow);
	char szTime[512] = "";				// var_2F0, unused
	sprintf(szTime, K6_TIME_FORMAT, ptm->tm_mon + 1, ptm->tm_mday, ptm->tm_year + 1900,
		ptm->tm_hour, ptm->tm_min, ptm->tm_sec);

	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	GetGameUserTable(lpszUserID, szTable);
	bool bSqlOk = SqlFormat(szQuery, sizeof(szQuery), " SELECT StartDay, LastDay, EditDay  FROM %s  WHERE userid = '%s'  ", szTable, SqlLit(lpszUserID));

	try
	{
		if (!bSqlOk)
			_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path (returns 0), nothing sent
		HRESULT hrCon = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (FAILED(hrCon) || FAILED(hrRs))
		{
			DefaultLogPrint("DB open Error \r\n");
			// Original prints the two lines below when HRESULT SUCCEEDS (inverted sense), preserved.
			if (SUCCEEDED(hrCon))
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (SUCCEEDED(hrRs))
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
		else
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
					vLastDay = pRs->Fields->GetItem("LastDay")->Value;
					vEditDay = pRs->Fields->GetItem("EditDay")->Value;
					bFound = 1;
				}
				else
				{
					bFound = 0;
				}
			}
			else
			{
				DefaultLogPrint("DB Close Error\r\n");
			}
		}
	}
	catch (_com_error e)	// funclet 0x1002EC06
	{
		// Original returns immediately without Close (destructor only calls Release).
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		return 0;
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x1002ECC9. Original logs then calls
	// virtual slot 0 on e (omitted), returns 1 immediately.
	catch (std::bad_alloc &)
	{
		DefaultLogPrintf("DB Error CException %s\r\n", szQuery);
		return 1;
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

	// UNCERTAIN: original only assigns 6 tm fields (one shared tm, one shared SYSTEMTIME).
	SYSTEMTIME stTime;
	struct tm tmTime;
	time_t tRet;
	if (nType == 0)
	{
		if (VT_HAS_VALUE(vStartDay) && bFound)
		{
			VariantTimeToSystemTime(vStartDay.date, &stTime);
			tmTime.tm_year = stTime.wYear - 1900;
			tmTime.tm_mon = stTime.wMonth - 1;
			tmTime.tm_mday = stTime.wDay;
			tmTime.tm_hour = stTime.wHour;
			tmTime.tm_min = stTime.wMinute;
			tmTime.tm_sec = stTime.wSecond;
			tRet = mktime(&tmTime);
		}
		else
		{
			tRet = -1;
		}
	}
	else if (nType == 1)
	{
		if (VT_HAS_VALUE(vLastDay) && bFound)
		{
			VariantTimeToSystemTime(vLastDay.date, &stTime);
			tmTime.tm_year = stTime.wYear - 1900;
			tmTime.tm_mon = stTime.wMonth - 1;
			tmTime.tm_mday = stTime.wDay;
			tmTime.tm_hour = stTime.wHour;
			tmTime.tm_min = stTime.wMinute;
			tmTime.tm_sec = stTime.wSecond;
			tRet = mktime(&tmTime);
		}
		else
		{
			tRet = -1;
		}
	}
	else if (nType == 2)
	{
		if (VT_HAS_VALUE(vEditDay) && bFound)
		{
			VariantTimeToSystemTime(vEditDay.date, &stTime);
			tmTime.tm_year = stTime.wYear - 1900;
			tmTime.tm_mon = stTime.wMonth - 1;
			tmTime.tm_mday = stTime.wDay;
			tmTime.tm_hour = stTime.wHour;
			tmTime.tm_min = stTime.wMinute;
			tmTime.tm_sec = stTime.wSecond;
			tRet = mktime(&tmTime);
		}
		else
		{
			tRet = -1;
		}
	}
	else
	{
		tRet = nRet;
	}
	return (int)tRet;
}

// ===========================================================================
// 0x1002F060, size 0x45E
// AccountDB: LastDay = current time, RNo = NULL. Returns 1 if Execute ran, 0 otherwise.
// ===========================================================================
DLLEXPORT int SetLastDay(char *lpszUserID)
{
	_ConnectionPtr pConn = NULL;		// var_18
	int nRet = 0;						// var_24
	char szConnect[1024] = "";			// var_A84
	char szQuery[1024] = "";			// var_684 (1024 bytes)
	char szTable[50] = "";				// var_84

	time_t tNow;
	time(&tNow);
	struct tm *ptm = localtime(&tNow);
	char szTime[512] = "";				// var_284
	sprintf(szTime, K6_TIME_FORMAT, ptm->tm_mon + 1, ptm->tm_mday, ptm->tm_year + 1900,
		ptm->tm_hour, ptm->tm_min, ptm->tm_sec);

	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	GetGameUserTable(lpszUserID, szTable);

	try
	{
		HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
		if (FAILED(hr))
		{
			DefaultLogPrintf("DB ?? ??EStartDay) %s\r\n", lpszUserID);
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szAccountID, g_szAccountDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				if (!SqlFormat(szQuery, sizeof(szQuery), "update %s set LastDay = '%s', RNo=NULL where userid = '%s'",
					szTable, SqlLit(szTime), SqlLit(lpszUserID)))
					_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
				nRet = 1;
			}
		}
	}
	catch (_com_error e)	// funclet 0x1002F42D
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszUserID, "1", szQuery);
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x1002F494. Omit virtual slot 0 call on e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszUserID, "1", szQuery);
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
// 0x1002F5E0, size 0x40B
// AccountDB: updates inuse = lpszInuse, ServerName = lpszServerName (named "Get" but performs UPDATE).
// Second parameter unused. Returns 1 if Execute ran, 0 otherwise.
// ===========================================================================
DLLEXPORT int GetGameUser(char *lpszUserID, int nUnused, char *lpszServerName, char *lpszInuse)
{
	(void)nUnused;	// UNCERTAIN: machine code does not read [ebp+arg_4]; type and meaning unknown

	_ConnectionPtr pConn = NULL;		// var_18
	char szConnect[1024] = "";			// var_67C
	char szQuery[2096] = "";			// var_EAC
	char szServerName[512] = "";		// var_27C
	char szTable[50] = "";				// var_7C
	int nRet = 0;						// var_1C

	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	bool bSqlOk = SafeCopy(szServerName, sizeof(szServerName), lpszServerName);
	GetGameUserTable(lpszUserID, szTable);

	try
	{
		if (!bSqlOk)
			_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
		HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
		if (FAILED(hr))
		{
			DefaultLogPrintf("DB ?? ??E%s\r\n", lpszUserID);
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szAccountID, g_szAccountDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				if (!SqlFormat(szQuery, sizeof(szQuery), "update %s set inuse = '%s', ServerName = '%s' where userid = '%s'",
					szTable, SqlLit(lpszInuse), SqlLit(szServerName), SqlLit(lpszUserID)))
					_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
				nRet = 1;
			}
		}
	}
	catch (_com_error e)	// funclet 0x1002F8AE
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszUserID, lpszInuse, szQuery);
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x1002F914. Omit virtual slot 0 call on e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszUserID, lpszInuse, szQuery);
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
// 0x1002FB00, size 0x4DD
// GameLogDB: inserts one row into HackLog<YY><MM> (2-digit year, current month).
// Returns 1 if Execute ran, 0 otherwise.
// ===========================================================================
DLLEXPORT int Hacklog(char *lpszUserID, int nCharType, char *lpszGameLogonID, char *lpszGPCode,
					  int nHCode, char *lpszServerName, char *lpszIP)
{
	_ConnectionPtr pConn = NULL;		// var_18
	int nRet = 0;						// var_1C
	char szConnect[1024] = "";			// var_890
	char szQuery[512] = "";				// var_290 (only 512 bytes, INSERT query may overflow)

	time_t tNow;
	time(&tNow);
	struct tm *ptm = localtime(&tNow);
	char szYear[12] = "";				// var_40 (original 10; phase 009 Step 3c: room for any int as %04d)
	char szYY[10] = "";					// var_34
	char szTable[40] = "";				// var_90
	sprintf(szYear, "%04d", ptm->tm_year + 1900);
	strncpy(szYY, &szYear[2], 2);		// last 2 digits of year
	szYY[2] = 0;
	char szTime[512] = "";				// var_490
	sprintf(szTime, K6_TIME_FORMAT, ptm->tm_mon + 1, ptm->tm_mday, ptm->tm_year + 1900,
		ptm->tm_hour, ptm->tm_min, ptm->tm_sec);

	sprintf(szConnect, DbConnFmt(g_szLogIP), g_szLogDBName, g_szLogIP);
	char szServerName[512];				// var_A90: unused copy (SQL query uses lpszServerName)
	// Phase 009 Step 3c: the original strcpy overflowed szServerName on a name of 512 or more. Such a
	// name (or NULL) fails the INSERT below through the D026 ADO error path (returns 0, nothing sent).
	bool bServerNameOk = SafeCopy(szServerName, sizeof(szServerName), lpszServerName);
	sprintf(szTable, "HackLog%s%02d", szYY, ptm->tm_mon + 1);

	try
	{
		HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
		if (FAILED(hr))
		{
			DefaultLogPrintf("DB ?? ??E%s\r\n", lpszUserID);
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szLogID, g_szLogPWD, adConnectUnspecified);
			if (pConn->State)
			{
				// szTable is built only from integer conversions and constants (HackLog<YY><MM>).
				if (!bServerNameOk	// Phase 009 Step 3c: server name did not fit szServerName (see above)
					|| !SqlFormat(szQuery, sizeof(szQuery), "insert into %s(UserID, CharType, GameLogonId,GPCode, HCode, ServerName, IP, RegistDay ) values('%s',%d, '%s', '%s',%d,'%s','%s','%s')",
					szTable, SqlLit(lpszUserID), nCharType, SqlLit(lpszGameLogonID), SqlLit(lpszGPCode), nHCode,
					SqlLit(lpszServerName), SqlLit(lpszIP), SqlLit(szTime)))
					_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
				nRet = 1;
			}
		}
	}
	catch (_com_error e)	// funclet 0x1002FF56
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		GameManagementErrorPrintf("%s|%s\r\n", lpszUserID, szQuery);
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x1002FFB8. Omit virtual slot 0 call on e.
	catch (std::bad_alloc &)
	{
		GameManagementErrorPrintf("%s|%s\r\n", lpszUserID, szQuery);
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
// 0x10030120, size 0x93F
// GameLogDB: gets latest logon time (nType 1, table LogonLog<YY><MM>) or logout time
// (nType 2, table LogoutLog<YY><MM>) for userid, writes to *lpSystemTime.
// Returns 0; -1 if no value. nType other than 1 / 2: returns 0, writes nothing.
// Original note: nType <= 0 gives empty SQL query; nType >= 3 builds SQL like nType 2
// (reads LogoutTime) but does not write the result.
// ===========================================================================
DLLEXPORT int GetGameLogStartEndTime(char *lpszUserID, SYSTEMTIME *lpSystemTime, int nType)
{
	bool bFound = false;				// var_1D (1 byte)
	int nRet = 0;						// var_2C

	time_t tNow;
	time(&tNow);
	struct tm *ptm = localtime(&tNow);
	int nYear = ptm->tm_year + 1900;
	int nMonth = ptm->tm_mon + 1;

	char szTable[40] = "";				// var_C8
	char szYear[12] = "";				// var_44 (original 10; phase 009 Step 3c: room for any int as %04d)
	char szYY[10] = "";					// var_38
	char szConnect[1024] = "";			// var_528
	char szQuery[2096] = "";			// var_D58

	// Declaration order matches VariantInit order in original (= destructor order). Last 6 vars unused.
	_variant_t vLogonTime;				// pvarg
	_variant_t vLogoutTime;				// pvargDest
	_variant_t vUnused1;				// var_E8
	_variant_t vUnused2;				// var_118
	_variant_t vUnused3;				// var_128
	_variant_t vUnused4;				// var_F8
	_variant_t vUnused5;				// var_108
	_variant_t vUnused6;				// var_D8
	vLogonTime.vt = VT_EMPTY;
	vLogoutTime.vt = VT_EMPTY;

	sprintf(szYear, "%04d", nYear);
	strncpy(szYY, &szYear[2], 2);		// last 2 digits of year
	szYY[2] = 0;
	sprintf(szConnect, DbConnFmt(g_szLogIP), g_szLogDBName, g_szLogIP);

	_ConnectionPtr pConn = NULL;		// var_1C
	_RecordsetPtr pRs = NULL;			// var_24

	// szTable is built only from integer conversions and constants (LogonLog / LogoutLog<YY><MM>).
	bool bSqlOk = true;
	if (nType == 1)
	{
		sprintf(szTable, "LogonLog%s%02d", szYY, nMonth);
		bSqlOk = SqlFormat(szQuery, sizeof(szQuery), "SELECT TOP 1 LogonTime FROM  %s  WHERE UserID='%s' ORDER BY LogonTime DESC", szTable, SqlLit(lpszUserID));
	}
	else if (nType > 1)
	{
		sprintf(szTable, "LogoutLog%s%02d", szYY, nMonth);
		bSqlOk = SqlFormat(szQuery, sizeof(szQuery), "SELECT TOP 1 LogoutTime FROM  %s  where UserID='%s'  ORDER BY LogonTime DESC", szTable, SqlLit(lpszUserID));
	}

	try
	{
		if (!bSqlOk)
			_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
		HRESULT hrCon = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (FAILED(hrCon) || FAILED(hrRs))
		{
			DefaultLogPrint("DB open Error \r\n");
			// Original prints the two lines below when HRESULT SUCCEEDS (inverted sense), preserved.
			if (SUCCEEDED(hrCon))
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (SUCCEEDED(hrRs))
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szLogID, g_szLogPWD, adConnectUnspecified);
			if (pConn->State)
			{
				pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
				{
					if (nType == 1)
						vLogonTime = pRs->Fields->GetItem("LogonTime")->Value;
					else
						vLogoutTime = pRs->Fields->GetItem("LogoutTime")->Value;
					bFound = true;
				}
				else
				{
					bFound = false;
				}
			}
			else
			{
				DefaultLogPrint("DB Close Error\r\n");
			}
		}
	}
	catch (_com_error e)	// funclet 0x10030979
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%d|%s\r\n", lpszUserID, nType, szQuery);
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x100309E5. Omit virtual slot 0 call on e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%d|%s\r\n", lpszUserID, nType, szQuery);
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

	// Original converts twice: into a local SYSTEMTIME (discarded), then into *lpSystemTime.
	SYSTEMTIME stTime;					// var_9C
	if (nType == 1)
	{
		if (VT_HAS_VALUE(vLogonTime) && bFound)
		{
			VariantTimeToSystemTime(vLogonTime.date, &stTime);
			VariantTimeToSystemTime(vLogonTime.date, lpSystemTime);
		}
		else
		{
			nRet = -1;
		}
	}
	else if (nType == 2)
	{
		if (VT_HAS_VALUE(vLogoutTime) && bFound)
		{
			VariantTimeToSystemTime(vLogoutTime.date, &stTime);
			VariantTimeToSystemTime(vLogoutTime.date, lpSystemTime);
		}
		else
		{
			nRet = -1;
		}
	}
	return nRet;
}
