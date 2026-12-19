// K5.cpp - K5 part (005-03): LogITEMRecord_old .. ServerDown
// Reconstructed from server/Database.dll (VC7) per re/dump/Database/funcs, 2026-12-11.
// Faithful reconstruction: preserves original behavior, including bugs. Fixes are left for a later step.
#define _WINSOCK_DEPRECATED_NO_WARNINGS		// inet_ntoa (original imported from WS2_32.dll)
#include "DatabaseDll.h"
#include <winsock2.h>
#include <memory>							// std::addressof: _com_ptr_t has its own operator&
#include "../../Shared/SqlSafe.h"


// Original checks "has value" with two comparisons: vt != VT_NULL then vt != VT_EMPTY.
#define VT_HAS_VALUE(v)		((v).vt != VT_NULL && (v).vt != VT_EMPTY)

// DB name, IP, account, password: .data config vars (Globals.cpp), read from push operands
// in each function's machine code. IP is the second sprintf arg, unused by format string.

// Japanese server names (Shift-JIS) for selecting log tables. Compiled with /utf-8 so written as \x.
#define SJIS_LUCIDY		"\x83\x8B\x83\x56\x83\x66\x83\x42"				// ルシディ
#define SJIS_SOPETIO	"\x83\x5C\x83\x79\x83\x65\x83\x42\x83\x49"		// ソペティオ
#define SJIS_AWEL		"\x83\x41\x83\x45\x83\x46\x83\x8B"				// アウェル
#define SJIS_LUCIDY4	SJIS_LUCIDY "4"									// ルシディ4
#define SJIS_LUCIDY5	SJIS_LUCIDY "5"
#define SJIS_LUCIDY6	SJIS_LUCIDY "6"
#define SJIS_LUCIDY7	SJIS_LUCIDY "7"
#define SJIS_LUCIDY8	SJIS_LUCIDY "8"

// ===========================================================================
// 0x100237F0, size 0xDD0
// Old version of LogITEMRecord. Differs from new: "lcdmonitor" -> S9, no Flag 17-19 branches.
// ===========================================================================
DLLEXPORT int LogITEMRecord_old(char *lpszPID, LOGITEM *lpLogItem)
{
	CoInitialize(NULL);
	if (g_pItemDBConn == NULL || g_pItemDBConn->State == adStateClosed)
		ConnectSQLDB_Item(g_nItemDBConnect, std::addressof(g_pItemDBConn));

	char szServerName[SERVER_NAME_LEN] = "";	// var_88 (original 50; phase 009 Step 3c: GetServerName contract)
	char szYY[10] = "";				// var_24 (1002395D): last two digits of year
	char szTable[50] = "";			// var_C0
	char szYear[10] = "";			// var_CC
	char szConnect[1024] = "";		// var_D80 (unused after sprintf)
	char szQuery[2048] = "";		// var_980

	time_t tNow = 0;
	time(&tNow);
	struct tm *ptm = localtime(&tNow);
	int nYear = ptm->tm_year + 1900;
	int nMonth = ptm->tm_mon + 1;
	int nDay = ptm->tm_mday;
	int nHour = ptm->tm_hour;
	int nMin = ptm->tm_min;
	int nSec = ptm->tm_sec;
	// Phase 009: the year, the date and the table name below end up in the SQL text.
	if (!SqlFormat(szYear, sizeof(szYear), "%04d", nYear))
	{
		CoUninitialize();
		return 0;
	}
	strncpy(szYY, szYear + 2, 2);
	char szDate[128] = "";			// var_180
	szYY[2] = 0;
	if (!SqlFormat(szDate, sizeof(szDate), "%02d-%02d-%04d %02d:%02d:%02d", nMonth, nDay, nYear, nHour, nMin, nSec))
	{
		CoUninitialize();
		return 0;
	}

	GetServerName(szServerName);
	char szIP[20] = "";				// var_54

	bool bTableOk = true;			// phase 009: result of the last szTable write (the one that stays)
	if (!strcmp(szServerName, SJIS_LUCIDY))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S1LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, SJIS_SOPETIO))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S2LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, SJIS_AWEL))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S3LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, SJIS_LUCIDY4))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S4LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, SJIS_LUCIDY5))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S5LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, SJIS_LUCIDY6))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S6LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, SJIS_LUCIDY7))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S7LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, SJIS_LUCIDY8))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S8LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "lcdmonitor"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S9LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "Server1"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S1LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "Server2"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S2LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "Server3"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S3LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "Server4"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S4LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "Server5"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S5LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "JAPAN_BETA"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S2LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "JpnServer3"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S3LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "JpnServer4"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S4LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "JpnServer5"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S5LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "JpnServer6"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S6LogITEM%s%02d", szYY, nMonth);
	// "??" / "????": Korean names lost when compiling original (literal 0x3F bytes in binary).
	if (!strcmp(szServerName, "??"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S9LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "Billing"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S9LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "??"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S1LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "??"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S2LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "????"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S3LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "????"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S4LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "Billing"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S9LogITEM%s%02d", szYY, nMonth);
	if (!bTableOk)
	{
		CoUninitialize();
		return 0;
	}


	// Original builds connection string but never uses it (shared connection g_pItemDBConn).
	sprintf(szConnect, DbConnFmt(g_szItemLogIP), g_szItemLogDBName, g_szItemLogIP);

	int nItemCount = lpLogItem->ItemCount;	// var_40
	if (nItemCount < 32)
	{
		try
		{
			if (g_nItemDBConnect >= 0 && g_pItemDBConn->State)
			{
				char szQuote[2] = "'";		// placed on param slot 2 (arg_6)
				char szCopy[32];			// String (var_EC)
				char szTemp[32];			// var_74 (reuses szServerName slot)
				char *pQuote;
				VARIANT vRecordsAffected;	// pvarg
				in_addr inIP;
				inIP.S_un.S_addr = lpLogItem->IP;
				// Phase 009: the SQL takes the caller's name escaped by SqlLit, copied here before the
				// original's in-place doubling of the first ' (kept below: the caller's buffer still
				// changes as before). A name with one ' after its first character gives the same SQL text.
				// Phase 009 Step 3c: CharName must end inside its 24-byte field (as in K4's LogITEMPostRecord);
				// a field without a NUL returns 0 here, before any SQL, CharName unchanged. Nothing below
				// reads the caller's field past this check (strstr runs on szCharNameSql).
				char szCharNameSql[32];
				if (memchr(lpLogItem->CharName, 0, sizeof(lpLogItem->CharName)) == NULL ||
					!SafeCopy(szCharNameSql, sizeof(szCharNameSql), lpLogItem->CharName))
				{
					CoUninitialize();
					return 0;
				}

				switch (lpLogItem->Flag)
				{
				case 3:
					if (!SqlFormat(szIP, sizeof(szIP), "%s", inet_ntoa(inIP)))
					{
						CoUninitialize();
						return 0;
					}
					// Phase 009 Step 3c: the copies come from szCharNameSql (the same name, at most 23
					// characters), so they always fit.
					if (!SafeCopy(szCopy, sizeof(szCopy), szCharNameSql) ||
						!SafeCopy(szTemp, sizeof(szTemp), szCharNameSql))
					{
						CoUninitialize();
						return 0;
					}
					// Double first ' of character name (skip if ' is at index 0).
					// UNCERTAIN: if no ', strstr returns NULL, negative pointer subtraction (same in original).
					pQuote = strstr(szCharNameSql, szQuote);	// phase 009 Step 3c: on the checked copy
					if (pQuote != NULL && pQuote > szCharNameSql)	// original: (pQuote - CharName) > 0, NULL skipped
					{
						// Phase 009 Step 3c: the doubled name (length + 1) is built in szDoubled and written
						// back only when it fits CharName[24] (then the last copy cannot fail). A 23-character name
						// overflowed CharName by one byte in the original; it is now left as received and the
						// inserts run as usual (they use szCharNameSql).
						char szDoubled[sizeof(lpLogItem->CharName)];
						bool bWritten = SafeCopy(szTemp, sizeof(szTemp), pQuote)
							&& SqlFormat(szDoubled, sizeof(szDoubled), "%s'%s", strtok(szCopy, "'"), szTemp)
							&& SafeCopy(lpLogItem->CharName, sizeof(lpLogItem->CharName), szDoubled);
						(void)bWritten;
					}
					{
						// Two rows: item 0 with Flag 9, item 1 with original Flag.
						int i = 0;
						if (!SqlFormat(szQuery, sizeof(szQuery),
							"INSERT INTO %s IL(UserId,CharName,IP, Flag, ItemCount, ItemCode, ItemINo, ItemINo_1, RegistDay)  VALUES ('%s', '%s', '%s', %d, %d, %d, %d, %d,'%s' )",
							szTable, SqlLit(lpLogItem->UserID), SqlLit(szCharNameSql), SqlLit(szIP), 9, lpLogItem->ItemCount,
							lpLogItem->Item[i].dwCode, lpLogItem->Item[i].dwINo[0], lpLogItem->Item[i].dwINo[1], SqlLit(szDate)))
						{
							CoUninitialize();
							return 0;
						}
						VariantInit(&vRecordsAffected);
						g_pItemDBConn->Execute(szQuery, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
						if (!SqlFormat(szQuery, sizeof(szQuery),
							"INSERT INTO %s IL(UserId,CharName,IP, Flag, ItemCount, ItemCode, ItemINo, ItemINo_1, RegistDay)  VALUES ('%s', '%s', '%s', %d, %d, %d, %d, %d,'%s' )",
							szTable, SqlLit(lpLogItem->UserID), SqlLit(szCharNameSql), SqlLit(szIP), lpLogItem->Flag, lpLogItem->ItemCount,
							lpLogItem->Item[i + 1].dwCode, lpLogItem->Item[i + 1].dwINo[0], lpLogItem->Item[i + 1].dwINo[1], SqlLit(szDate)))
						{
							CoUninitialize();
							return 0;
						}
						VariantInit(&vRecordsAffected);
						g_pItemDBConn->Execute(szQuery, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
					}
					break;

				case 4:
				case 12:
					// Two branches are identical in machine code.
					if (!SqlFormat(szIP, sizeof(szIP), "%s", inet_ntoa(inIP)))
					{
						CoUninitialize();
						return 0;
					}
					// Phase 009 Step 3c: copies from szCharNameSql (always fit); the doubled name is copied
					// back only when it fits CharName[24], else CharName stays as received (see case 3).
					if (!SafeCopy(szTemp, sizeof(szTemp), szCharNameSql) ||
						!SafeCopy(szCopy, sizeof(szCopy), szCharNameSql))
					{
						CoUninitialize();
						return 0;
					}
					pQuote = strstr(szCharNameSql, szQuote);	// phase 009 Step 3c: on the checked copy
					if (pQuote != NULL && pQuote > szCharNameSql)	// original: (pQuote - CharName) > 0, NULL skipped
					{
						char szDoubled[sizeof(lpLogItem->CharName)];
						bool bWritten = SafeCopy(szCopy, sizeof(szCopy), pQuote)
							&& SqlFormat(szDoubled, sizeof(szDoubled), "%s'%s", strtok(szTemp, "'"), szCopy)
							&& SafeCopy(lpLogItem->CharName, sizeof(lpLogItem->CharName), szDoubled);
						(void)bWritten;
					}
					{
						// Two rows: item 0 with Flag 10, item 1 with original Flag.
						int i = 0;
						if (!SqlFormat(szQuery, sizeof(szQuery),
							"INSERT INTO %s IL(UserId,CharName,IP, Flag, ItemCount, ItemCode, ItemINo, ItemINo_1, RegistDay)  VALUES ('%s', '%s', '%s', %d, %d, %d, %d, %d,'%s' )",
							szTable, SqlLit(lpLogItem->UserID), SqlLit(szCharNameSql), SqlLit(szIP), 10, lpLogItem->ItemCount,
							lpLogItem->Item[i].dwCode, lpLogItem->Item[i].dwINo[0], lpLogItem->Item[i].dwINo[1], SqlLit(szDate)))
						{
							CoUninitialize();
							return 0;
						}
						VariantInit(&vRecordsAffected);
						g_pItemDBConn->Execute(szQuery, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
						if (!SqlFormat(szQuery, sizeof(szQuery),
							"INSERT INTO %s IL(UserId,CharName,IP, Flag, ItemCount, ItemCode, ItemINo, ItemINo_1, RegistDay)  VALUES ('%s', '%s', '%s', %d, %d, %d, %d, %d,'%s' )",
							szTable, SqlLit(lpLogItem->UserID), SqlLit(szCharNameSql), SqlLit(szIP), lpLogItem->Flag, lpLogItem->ItemCount,
							lpLogItem->Item[i + 1].dwCode, lpLogItem->Item[i + 1].dwINo[0], lpLogItem->Item[i + 1].dwINo[1], SqlLit(szDate)))
						{
							CoUninitialize();
							return 0;
						}
						VariantInit(&vRecordsAffected);
						g_pItemDBConn->Execute(szQuery, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
					}
					break;

				default:
					// Phase 009 Step 3c: copies from szCharNameSql (always fit); the doubled name is copied
					// back only when it fits CharName[24], else CharName stays as received (see case 3).
					if (!SafeCopy(szTemp, sizeof(szTemp), szCharNameSql) ||
						!SafeCopy(szCopy, sizeof(szCopy), szCharNameSql))
					{
						CoUninitialize();
						return 0;
					}
					pQuote = strstr(szCharNameSql, szQuote);	// phase 009 Step 3c: on the checked copy
					if (pQuote != NULL && pQuote > szCharNameSql)	// original: (pQuote - CharName) > 0, NULL skipped
					{
						char szDoubled[sizeof(lpLogItem->CharName)];
						bool bWritten = SafeCopy(szCopy, sizeof(szCopy), pQuote)
							&& SqlFormat(szDoubled, sizeof(szDoubled), "%s'%s", strtok(szTemp, "'"), szCopy)
							&& SafeCopy(lpLogItem->CharName, sizeof(lpLogItem->CharName), szDoubled);
						(void)bWritten;
					}
					if (!SqlFormat(szIP, sizeof(szIP), "%s", inet_ntoa(inIP)))
					{
						CoUninitialize();
						return 0;
					}
					for (int i = 0; i < nItemCount; i++)
					{
						if (!SqlFormat(szQuery, sizeof(szQuery),
							"INSERT INTO %s IL(UserId,CharName,IP, Flag, ItemCount, ItemCode, ItemINo, ItemINo_1, RegistDay)  VALUES ('%s', '%s', '%s', %d, %d, %d, %d, %d,'%s' )",
							szTable, SqlLit(lpLogItem->UserID), SqlLit(szCharNameSql), SqlLit(szIP), lpLogItem->Flag, lpLogItem->ItemCount,
							lpLogItem->Item[i].dwCode, lpLogItem->Item[i].dwINo[0], lpLogItem->Item[i].dwINo[1], SqlLit(szDate)))
						{
							CoUninitialize();
							return 0;
						}
						VariantInit(&vRecordsAffected);
						g_pItemDBConn->Execute(szQuery, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
					}
					break;
				}
			}
		}
		catch (_com_error e)	// funclet 0x10024523
		{
			DefaultLogPrintf("DB Error %d %s %s\r\n", nItemCount, (const char *)e.Description(), szQuery);
			GameManagementErrorPrintf("%s\r\n", szQuery);
			ConnectSQLDB_Item(g_nItemDBConnect, std::addressof(g_pItemDBConn));	// reconnect, discard result
		}
		// D006: original catch (CException *e), funclet 0x1002459C. Calls virtual slot 0 of e (omitted).
		catch (std::bad_alloc &)
		{
			GameManagementErrorPrintf("%s\r\n", szQuery);
		}
	}

	CoUninitialize();
	return 0;		// original sets no return value
}

// ===========================================================================
// 0x10024940, size 0xECF
// Log item packet into ItemLogDB, table S<n>LogITEM<YY><MM> by server name.
// ItemCount >= 32: logs nothing. Flag 3: 2 rows (Flag 9 then original Flag); Flag 4, 12, 17-19:
// 2 rows (Flag 10 then original Flag); other Flags: one row per item.
// ADO error: logs then reconnects ItemLogDB.
// ===========================================================================
DLLEXPORT int LogITEMRecord(char *lpszPID, LOGITEM *lpLogItem)
{
	CoInitialize(NULL);
	if (g_pItemDBConn == NULL || g_pItemDBConn->State == adStateClosed)
		ConnectSQLDB_Item(g_nItemDBConnect, std::addressof(g_pItemDBConn));

	char szServerName[SERVER_NAME_LEN] = "";	// var_88 (original 50; phase 009 Step 3c: GetServerName contract)
	char szYY[10] = "";				// var_28: last two digits of year
	char szTable[50] = "";			// var_C0
	char szYear[10] = "";			// var_CC
	char szConnect[1024] = "";		// var_D80 (unused after sprintf)
	char szQuery[2048] = "";		// var_980

	time_t tNow = 0;
	time(&tNow);
	struct tm *ptm = localtime(&tNow);
	int nYear = ptm->tm_year + 1900;
	int nMonth = ptm->tm_mon + 1;
	int nDay = ptm->tm_mday;
	int nHour = ptm->tm_hour;
	int nMin = ptm->tm_min;
	int nSec = ptm->tm_sec;
	// Phase 009: the year, the date and the table name below end up in the SQL text.
	if (!SqlFormat(szYear, sizeof(szYear), "%04d", nYear))
	{
		CoUninitialize();
		return 0;
	}
	strncpy(szYY, szYear + 2, 2);
	char szDate[128] = "";			// var_180
	szYY[2] = 0;
	if (!SqlFormat(szDate, sizeof(szDate), "%02d-%02d-%04d %02d:%02d:%02d", nMonth, nDay, nYear, nHour, nMin, nSec))
	{
		CoUninitialize();
		return 0;
	}

	GetServerName(szServerName);
	char szIP[20] = "";				// var_54

	bool bTableOk = true;			// phase 009: result of the last szTable write (the one that stays)
	if (!strcmp(szServerName, SJIS_LUCIDY))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S1LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, SJIS_SOPETIO))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S2LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, SJIS_AWEL))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S3LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, SJIS_LUCIDY4))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S4LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, SJIS_LUCIDY5))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S5LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, SJIS_LUCIDY6))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S6LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, SJIS_LUCIDY7))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S7LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, SJIS_LUCIDY8))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S8LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "lcdmonitor"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S2LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "Server1"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S1LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "Server2"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S2LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "Server3"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S3LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "Server4"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S4LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "Server5"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S5LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "JAPAN_BETA"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S2LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "JpnServer3"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S3LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "JpnServer4"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S4LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "JpnServer5"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S5LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "JpnServer6"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S6LogITEM%s%02d", szYY, nMonth);
	// "??" / "????": Korean names lost when compiling original (literal 0x3F bytes in binary).
	if (!strcmp(szServerName, "??"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S9LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "Billing"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S9LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "??"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S1LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "??"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S2LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "????"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S3LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "????"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S4LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "Billing"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S9LogITEM%s%02d", szYY, nMonth);
	if (!bTableOk)
	{
		CoUninitialize();
		return 0;
	}


	// Original builds connection string but never uses it (shared connection g_pItemDBConn).
	sprintf(szConnect, DbConnFmt(g_szItemLogIP), g_szItemLogDBName, g_szItemLogIP);

	int nItemCount = lpLogItem->ItemCount;	// var_40
	if (nItemCount < 32)
	{
		try
		{
			if (g_nItemDBConnect >= 0 && g_pItemDBConn->State)
			{
				char szQuote[2] = "'";		// placed on param slot 2 (arg_6)
				char szCopy[32];			// String (var_EC)
				char szTemp[32];			// var_74 (reuses szServerName slot)
				char *pQuote;
				VARIANT vRecordsAffected;	// pvarg
				in_addr inIP;
				inIP.S_un.S_addr = lpLogItem->IP;
				// Phase 009: the SQL takes the caller's name escaped by SqlLit, copied here before the
				// original's in-place doubling of the first ' (kept below: the caller's buffer still
				// changes as before). A name with one ' after its first character gives the same SQL text.
				// Phase 009 Step 3c: CharName must end inside its 24-byte field (as in K4's LogITEMPostRecord);
				// a field without a NUL returns 0 here, before any SQL, CharName unchanged. Nothing below
				// reads the caller's field past this check (strstr runs on szCharNameSql).
				char szCharNameSql[32];
				if (memchr(lpLogItem->CharName, 0, sizeof(lpLogItem->CharName)) == NULL ||
					!SafeCopy(szCharNameSql, sizeof(szCharNameSql), lpLogItem->CharName))
				{
					CoUninitialize();
					return 0;
				}

				switch (lpLogItem->Flag)
				{
				case 3:
					if (!SqlFormat(szIP, sizeof(szIP), "%s", inet_ntoa(inIP)))
					{
						CoUninitialize();
						return 0;
					}
					// Phase 009 Step 3c: the copies come from szCharNameSql (the same name, at most 23
					// characters), so they always fit.
					if (!SafeCopy(szCopy, sizeof(szCopy), szCharNameSql) ||
						!SafeCopy(szTemp, sizeof(szTemp), szCharNameSql))
					{
						CoUninitialize();
						return 0;
					}
					// Double first ' of character name (skip if ' is at index 0).
					// UNCERTAIN: if no ', strstr returns NULL, negative pointer subtraction (same in original).
					pQuote = strstr(szCharNameSql, szQuote);	// phase 009 Step 3c: on the checked copy
					if (pQuote != NULL && pQuote > szCharNameSql)	// original: (pQuote - CharName) > 0, NULL skipped
					{
						// Phase 009 Step 3c: the doubled name (length + 1) is built in szDoubled and written
						// back only when it fits CharName[24] (then the last copy cannot fail). A 23-character name
						// overflowed CharName by one byte in the original; it is now left as received and the
						// inserts run as usual (they use szCharNameSql).
						char szDoubled[sizeof(lpLogItem->CharName)];
						bool bWritten = SafeCopy(szTemp, sizeof(szTemp), pQuote)
							&& SqlFormat(szDoubled, sizeof(szDoubled), "%s'%s", strtok(szCopy, "'"), szTemp)
							&& SafeCopy(lpLogItem->CharName, sizeof(lpLogItem->CharName), szDoubled);
						(void)bWritten;
					}
					{
						// Two rows: item 0 with Flag 9, item 1 with original Flag.
						int i = 0;
						if (!SqlFormat(szQuery, sizeof(szQuery),
							"INSERT INTO %s IL(UserId,CharName,IP, Flag, ItemCount, ItemCode, ItemINo, ItemINo_1, RegistDay)  VALUES ('%s', '%s', '%s', %d, %d, %d, %d, %d,'%s' )",
							szTable, SqlLit(lpLogItem->UserID), SqlLit(szCharNameSql), SqlLit(szIP), 9, lpLogItem->ItemCount,
							lpLogItem->Item[i].dwCode, lpLogItem->Item[i].dwINo[0], lpLogItem->Item[i].dwINo[1], SqlLit(szDate)))
						{
							CoUninitialize();
							return 0;
						}
						VariantInit(&vRecordsAffected);
						g_pItemDBConn->Execute(szQuery, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
						if (!SqlFormat(szQuery, sizeof(szQuery),
							"INSERT INTO %s IL(UserId,CharName,IP, Flag, ItemCount, ItemCode, ItemINo, ItemINo_1, RegistDay)  VALUES ('%s', '%s', '%s', %d, %d, %d, %d, %d,'%s' )",
							szTable, SqlLit(lpLogItem->UserID), SqlLit(szCharNameSql), SqlLit(szIP), lpLogItem->Flag, lpLogItem->ItemCount,
							lpLogItem->Item[i + 1].dwCode, lpLogItem->Item[i + 1].dwINo[0], lpLogItem->Item[i + 1].dwINo[1], SqlLit(szDate)))
						{
							CoUninitialize();
							return 0;
						}
						VariantInit(&vRecordsAffected);
						g_pItemDBConn->Execute(szQuery, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
					}
					break;

				case 4:
				case 12:
				case 17:
				case 18:
				case 19:
					// Branches are identical in machine code (4, 12 and 17-19 are separate but share the same body).
					if (!SqlFormat(szIP, sizeof(szIP), "%s", inet_ntoa(inIP)))
					{
						CoUninitialize();
						return 0;
					}
					// Phase 009 Step 3c: copies from szCharNameSql (always fit); the doubled name is copied
					// back only when it fits CharName[24], else CharName stays as received (see case 3).
					if (!SafeCopy(szTemp, sizeof(szTemp), szCharNameSql) ||
						!SafeCopy(szCopy, sizeof(szCopy), szCharNameSql))
					{
						CoUninitialize();
						return 0;
					}
					pQuote = strstr(szCharNameSql, szQuote);	// phase 009 Step 3c: on the checked copy
					if (pQuote != NULL && pQuote > szCharNameSql)	// original: (pQuote - CharName) > 0, NULL skipped
					{
						char szDoubled[sizeof(lpLogItem->CharName)];
						bool bWritten = SafeCopy(szCopy, sizeof(szCopy), pQuote)
							&& SqlFormat(szDoubled, sizeof(szDoubled), "%s'%s", strtok(szTemp, "'"), szCopy)
							&& SafeCopy(lpLogItem->CharName, sizeof(lpLogItem->CharName), szDoubled);
						(void)bWritten;
					}
					{
						// Two rows: item 0 with Flag 10, item 1 with original Flag.
						int i = 0;
						if (!SqlFormat(szQuery, sizeof(szQuery),
							"INSERT INTO %s IL(UserId,CharName,IP, Flag, ItemCount, ItemCode, ItemINo, ItemINo_1, RegistDay)  VALUES ('%s', '%s', '%s', %d, %d, %d, %d, %d,'%s' )",
							szTable, SqlLit(lpLogItem->UserID), SqlLit(szCharNameSql), SqlLit(szIP), 10, lpLogItem->ItemCount,
							lpLogItem->Item[i].dwCode, lpLogItem->Item[i].dwINo[0], lpLogItem->Item[i].dwINo[1], SqlLit(szDate)))
						{
							CoUninitialize();
							return 0;
						}
						VariantInit(&vRecordsAffected);
						g_pItemDBConn->Execute(szQuery, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
						if (!SqlFormat(szQuery, sizeof(szQuery),
							"INSERT INTO %s IL(UserId,CharName,IP, Flag, ItemCount, ItemCode, ItemINo, ItemINo_1, RegistDay)  VALUES ('%s', '%s', '%s', %d, %d, %d, %d, %d,'%s' )",
							szTable, SqlLit(lpLogItem->UserID), SqlLit(szCharNameSql), SqlLit(szIP), lpLogItem->Flag, lpLogItem->ItemCount,
							lpLogItem->Item[i + 1].dwCode, lpLogItem->Item[i + 1].dwINo[0], lpLogItem->Item[i + 1].dwINo[1], SqlLit(szDate)))
						{
							CoUninitialize();
							return 0;
						}
						VariantInit(&vRecordsAffected);
						g_pItemDBConn->Execute(szQuery, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
					}
					break;

				default:
					// Phase 009 Step 3c: copies from szCharNameSql (always fit); the doubled name is copied
					// back only when it fits CharName[24], else CharName stays as received (see case 3).
					if (!SafeCopy(szTemp, sizeof(szTemp), szCharNameSql) ||
						!SafeCopy(szCopy, sizeof(szCopy), szCharNameSql))
					{
						CoUninitialize();
						return 0;
					}
					pQuote = strstr(szCharNameSql, szQuote);	// phase 009 Step 3c: on the checked copy
					if (pQuote != NULL && pQuote > szCharNameSql)	// original: (pQuote - CharName) > 0, NULL skipped
					{
						char szDoubled[sizeof(lpLogItem->CharName)];
						bool bWritten = SafeCopy(szCopy, sizeof(szCopy), pQuote)
							&& SqlFormat(szDoubled, sizeof(szDoubled), "%s'%s", strtok(szTemp, "'"), szCopy)
							&& SafeCopy(lpLogItem->CharName, sizeof(lpLogItem->CharName), szDoubled);
						(void)bWritten;
					}
					if (!SqlFormat(szIP, sizeof(szIP), "%s", inet_ntoa(inIP)))
					{
						CoUninitialize();
						return 0;
					}
					for (int i = 0; i < nItemCount; i++)
					{
						if (!SqlFormat(szQuery, sizeof(szQuery),
							"INSERT INTO %s IL(UserId,CharName,IP, Flag, ItemCount, ItemCode, ItemINo, ItemINo_1, RegistDay)  VALUES ('%s', '%s', '%s', %d, %d, %d, %d, %d,'%s' )",
							szTable, SqlLit(lpLogItem->UserID), SqlLit(szCharNameSql), SqlLit(szIP), lpLogItem->Flag, lpLogItem->ItemCount,
							lpLogItem->Item[i].dwCode, lpLogItem->Item[i].dwINo[0], lpLogItem->Item[i].dwINo[1], SqlLit(szDate)))
						{
							CoUninitialize();
							return 0;
						}
						VariantInit(&vRecordsAffected);
						g_pItemDBConn->Execute(szQuery, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
					}
					break;
				}
			}
		}
		catch (_com_error e)	// funclet 0x10025772
		{
			DefaultLogPrintf("DB Error %d %s %s\r\n", nItemCount, (const char *)e.Description(), szQuery);
			GameManagementErrorPrintf("%s\r\n", szQuery);
			ConnectSQLDB_Item(g_nItemDBConnect, std::addressof(g_pItemDBConn));	// reconnect, discard result
		}
		// D006: original catch (CException *e), funclet 0x100257EB. Calls virtual slot 0 of e (omitted).
		catch (std::bad_alloc &)
		{
			GameManagementErrorPrintf("%s\r\n", szQuery);
		}
	}

	CoUninitialize();
	return 0;		// original sets no return value
}

// ===========================================================================
// 0x10025BD0, size 0xB96
// Old version of LogITEMTradeRecord. Two rows per item: giver (original Flag) and receiver
// (Flag 2, swaps giver / receiver). ItemCount = 0 with Money > 0: two rows for item 0.
// ===========================================================================
DLLEXPORT int LogITEMTradeRecord_old(char *lpszPID, LOGITEM_TRADE *lpLogItem)
{
	CoInitialize(NULL);
	if (g_pItemDBConn == NULL || g_pItemDBConn->State == adStateClosed)
		ConnectSQLDB_Item(g_nItemDBConnect, std::addressof(g_pItemDBConn));

	char szServerName[SERVER_NAME_LEN] = "";	// var_E8 (original 50; phase 009 Step 3c: GetServerName contract)
	char szYY[10] = "";				// var_24
	char szTable[40] = "";			// var_60
	char szYear[10] = "";			// var_80
	char szConnect[1024] = "";		// var_159C (unused after sprintf)
	char szQuery[4096] = "";		// var_119C: giver row
	char szQuery2[4096] = "";		// var_259C: receiver row

	time_t tNow = 0;
	time(&tNow);
	struct tm *ptm = localtime(&tNow);
	int nYear = ptm->tm_year + 1900;
	int nMonth = ptm->tm_mon + 1;
	int nDay = ptm->tm_mday;
	int nHour = ptm->tm_hour;
	int nMin = ptm->tm_min;
	int nSec = ptm->tm_sec;
	// Phase 009: the year, the date and the table name below end up in the SQL text.
	if (!SqlFormat(szYear, sizeof(szYear), "%04d", nYear))
	{
		CoUninitialize();
		return 0;
	}
	strncpy(szYY, szYear + 2, 2);
	char szDate[128] = "";			// var_19C
	szYY[2] = 0;
	if (!SqlFormat(szDate, sizeof(szDate), "%02d-%02d-%04d %02d:%02d:%02d", nMonth, nDay, nYear, nHour, nMin, nSec))
	{
		CoUninitialize();
		return 0;
	}

	GetServerName(szServerName);
	char szIP[20] = "";				// var_74
	char szTIP[20] = "";			// var_94

	bool bTableOk = true;			// phase 009: result of the last szTable write (the one that stays)
	if (!strcmp(szServerName, SJIS_LUCIDY))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S1LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, SJIS_SOPETIO))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S2LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, SJIS_AWEL))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S3LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, SJIS_LUCIDY4))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S4LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, SJIS_LUCIDY5))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S5LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, SJIS_LUCIDY6))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S6LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, SJIS_LUCIDY7))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S7LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, SJIS_LUCIDY8))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S8LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "lcdmonitor"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S9LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "Server1"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S1LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "Server2"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S2LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "Server3"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S3LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "Server4"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S4LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "Server5"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S5LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "JAPAN_BETA"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S2LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "JpnServer3"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S3LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "JpnServer4"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S4LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "JpnServer5"))
		bTableOk = SqlFormat(szTable, sizeof(szTable), "S5LogITEM%s%02d", szYY, nMonth);
	if (!bTableOk)
	{
		CoUninitialize();
		return 0;
	}


	// Original builds connection string but never uses it (shared connection g_pItemDBConn).
	sprintf(szConnect, DbConnFmt(g_szItemLogIP), g_szItemLogDBName, g_szItemLogIP);

	in_addr inIP;
	inIP.S_un.S_addr = lpLogItem->IP;
	if (!SqlFormat(szIP, sizeof(szIP), "%s", inet_ntoa(inIP)))
	{
		CoUninitialize();
		return 0;
	}
	inIP.S_un.S_addr = lpLogItem->TIP;
	if (!SqlFormat(szTIP, sizeof(szTIP), "%s", inet_ntoa(inIP)))
	{
		CoUninitialize();
		return 0;
	}

	int nItemCount = lpLogItem->ItemCount;	// var_28
	if (nItemCount < 32)
	{
		try
		{
			if (g_nItemDBConnect >= 0 && g_pItemDBConn->State)
			{
				char szQuote[2] = "'";		// placed on param slot 2 (arg_6)
				char szCopy[32];			// String (var_11C)
				char szTempA[32];			// var_D4 (reuses szServerName slot)
				// Original slot var_B4 is only 12 bytes (ebp-B4h, pvarg at ebp-A8h). Original bug, preserved (D005): strcpy
				// of TCharName (up to 24 bytes) overflows into pvarg; pvarg is re-VariantInit'd before use
				// so harmless. Reconstruction keeps a 32-byte array.
				char szTempB[32];			// var_B4
				char *pQuote;
				VARIANT vRecordsAffected;	// pvarg

				// Phase 009: the SQL takes the caller's names escaped by SqlLit, copied here before the
				// original's in-place doubling of the first ' (kept below: the caller's buffers still
				// change as before). A name with one ' after its first character gives the same SQL text.
				char szCharNameSql[32];
				char szTCharNameSql[32];
				// Phase 009 Step 3c: both names must end inside their 24-byte fields (as in K4); a field
				// without a NUL returns 0 here, before any SQL, both names unchanged. strstr below runs on
				// the copies only.
				if (memchr(lpLogItem->CharName, 0, sizeof(lpLogItem->CharName)) == NULL ||
					memchr(lpLogItem->TCharName, 0, sizeof(lpLogItem->TCharName)) == NULL ||
					!SafeCopy(szCharNameSql, sizeof(szCharNameSql), lpLogItem->CharName) ||
					!SafeCopy(szTCharNameSql, sizeof(szTCharNameSql), lpLogItem->TCharName))
				{
					CoUninitialize();
					return 0;
				}

				// Double first ' of CharName and TCharName (skip if ' is at index 0).
				// UNCERTAIN: if no ', strstr returns NULL, negative pointer subtraction (same in original).
				// Phase 009 Step 3c: the copies come from szCharNameSql / szTCharNameSql (the same names, at
				// most 23 characters), so they always fit. Both doubled names (length + 1) are built first in
				// szDoubled / szTDoubled and written back only when both fit their 24-byte fields (then the
				// copies back cannot fail). A 23-character name with a ' after its first character
				// overflowed in the original; now neither name is written back and the inserts run as usual
				// (they use szCharNameSql / szTCharNameSql).
				char szDoubled[sizeof(lpLogItem->CharName)];
				char szTDoubled[sizeof(lpLogItem->TCharName)];
				bool bDoubled = false;			// CharName has a ' after its first character
				bool bTDoubled = false;
				bool bFits = true;				// every doubled name fits its field
				if (!SafeCopy(szCopy, sizeof(szCopy), szCharNameSql) ||
					!SafeCopy(szTempA, sizeof(szTempA), szCharNameSql))
				{
					CoUninitialize();
					return 0;
				}
				pQuote = strstr(szCharNameSql, szQuote);	// phase 009 Step 3c: on the checked copy
				if (pQuote != NULL && pQuote > szCharNameSql)	// original: (pQuote - CharName) > 0, NULL skipped
				{
					bDoubled = true;
					bFits = SafeCopy(szTempB, sizeof(szTempB), pQuote)
						&& SqlFormat(szDoubled, sizeof(szDoubled), "%s'%s", strtok(szCopy, "'"), szTempB);
				}
				if (!SafeCopy(szTempA, sizeof(szTempA), szTCharNameSql) ||
					!SafeCopy(szTempB, sizeof(szTempB), szTCharNameSql))
				{
					CoUninitialize();
					return 0;
				}
				pQuote = strstr(szTCharNameSql, szQuote);	// phase 009 Step 3c: on the checked copy
				if (pQuote != NULL && pQuote > szTCharNameSql)	// original: (pQuote - TCharName) > 0, NULL skipped
				{
					bTDoubled = true;
					bFits = bFits && SafeCopy(szTempB, sizeof(szTempB), pQuote)
						&& SqlFormat(szTDoubled, sizeof(szTDoubled), "%s'%s", strtok(szTempA, "'"), szTempB);
				}
				if (bFits)
				{
					bool bWritten = (!bDoubled || SafeCopy(lpLogItem->CharName, sizeof(lpLogItem->CharName), szDoubled))
						&& (!bTDoubled || SafeCopy(lpLogItem->TCharName, sizeof(lpLogItem->TCharName), szTDoubled));
					(void)bWritten;
				}

				if (nItemCount)
				{
					for (int i = 0; i < nItemCount; i++)
					{
						if (!SqlFormat(szQuery, sizeof(szQuery),
							"insert into %s IL(UserID,CharName,IP, Flag, TUserID, TCharName, TMoney, TIP, ItemCount,  ItemCode, ItemINo, ItemINo_1,  RegistDay) values('%s', '%s', '%s', %d, '%s', '%s', %d, '%s', %d, %d, %d, %d, '%s'  ) ",
							szTable, SqlLit(lpLogItem->UserID), SqlLit(szCharNameSql), SqlLit(szIP), lpLogItem->Flag,
							SqlLit(lpLogItem->TUserID), SqlLit(szTCharNameSql), lpLogItem->Money, SqlLit(szTIP), lpLogItem->ItemCount,
							lpLogItem->Item[i].dwCode, lpLogItem->Item[i].dwINo[0], lpLogItem->Item[i].dwINo[1], SqlLit(szDate)) ||
							!SqlFormat(szQuery2, sizeof(szQuery2),
							"insert into %s IL(UserID,CharName,IP, Flag, TUserID, TCharName, TMoney, TIP, ItemCount,  ItemCode, ItemINo, ItemINo_1, RegistDay) values('%s', '%s', '%s', 2, '%s', '%s', %d, '%s', %d, %d, %d, %d, '%s'  ) ",
							szTable, SqlLit(lpLogItem->TUserID), SqlLit(szTCharNameSql), SqlLit(szTIP),
							SqlLit(lpLogItem->UserID), SqlLit(szCharNameSql), lpLogItem->Money, SqlLit(szIP), lpLogItem->ItemCount,
							lpLogItem->Item[i].dwCode, lpLogItem->Item[i].dwINo[0], lpLogItem->Item[i].dwINo[1], SqlLit(szDate)))
						{
							CoUninitialize();
							return 0;
						}
						VariantInit(&vRecordsAffected);
						g_pItemDBConn->Execute(szQuery, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
						VariantInit(&vRecordsAffected);
						g_pItemDBConn->Execute(szQuery2, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
					}
				}
				else if (lpLogItem->Money > 0)
				{
					// Gold-only trade: still prints item 0 (original).
					int i = 0;
					if (!SqlFormat(szQuery, sizeof(szQuery),
						"insert into %s IL(UserID,CharName,IP, Flag, TUserID, TCharName, TMoney, TIP, ItemCount,  ItemCode, ItemINo, ItemINo_1,  RegistDay) values('%s', '%s', '%s', %d, '%s', '%s', %d, '%s', %d, %d, %d, %d, '%s'  ) ",
						szTable, SqlLit(lpLogItem->UserID), SqlLit(szCharNameSql), SqlLit(szIP), lpLogItem->Flag,
						SqlLit(lpLogItem->TUserID), SqlLit(szTCharNameSql), lpLogItem->Money, SqlLit(szTIP), lpLogItem->ItemCount,
						lpLogItem->Item[i].dwCode, lpLogItem->Item[i].dwINo[0], lpLogItem->Item[i].dwINo[1], SqlLit(szDate)) ||
						!SqlFormat(szQuery2, sizeof(szQuery2),
						"insert into %s IL(UserID,CharName,IP, Flag, TUserID, TCharName, TMoney, TIP, ItemCount,  ItemCode, ItemINo, ItemINo_1, RegistDay) values('%s', '%s', '%s', 2, '%s', '%s', %d, '%s', %d, %d, %d, %d, '%s'  ) ",
						szTable, SqlLit(lpLogItem->TUserID), SqlLit(szTCharNameSql), SqlLit(szTIP),
						SqlLit(lpLogItem->UserID), SqlLit(szCharNameSql), lpLogItem->Money, SqlLit(szIP), lpLogItem->ItemCount,
						lpLogItem->Item[i].dwCode, lpLogItem->Item[i].dwINo[0], lpLogItem->Item[i].dwINo[1], SqlLit(szDate)))
					{
						CoUninitialize();
						return 0;
					}
					VariantInit(&vRecordsAffected);
					g_pItemDBConn->Execute(szQuery, &vRecordsAffected, adCmdText);
					VariantClear(&vRecordsAffected);
					VariantInit(&vRecordsAffected);
					g_pItemDBConn->Execute(szQuery2, &vRecordsAffected, adCmdText);
					VariantClear(&vRecordsAffected);
				}
			}
		}
		catch (_com_error e)	// funclet 0x100266C9
		{
			DefaultLogPrintf("DB Error %d %s %s\r\n", nItemCount, (const char *)e.Description(), szQuery);
			GameManagementErrorPrintf("%s\r\n", szQuery);
			ConnectSQLDB_Item(g_nItemDBConnect, std::addressof(g_pItemDBConn));	// reconnect, discard result
		}
		// D006: original catch (CException *e), funclet 0x10026742. Calls virtual slot 0 of e (omitted).
		catch (std::bad_alloc &)
		{
			GameManagementErrorPrintf("%s\r\n", szQuery);
		}
	}

	CoUninitialize();
	return 0;		// original sets no return value
}

// ===========================================================================
// 0x10026A60, size 0x5BA
// Write plan into GameUser row (AccountDB). Hourly plan (GPCode[6] == 'H'):
// UsePeriod = GPCode[7..9] * 3600, DisuseDay = NULL. Daily plan: DisuseDay = tEndDay.
// Returns 1 if Execute ran, 0 otherwise (including ADO error).
// ===========================================================================
DLLEXPORT int SetGameUserGPCode(char *lpszUserID, char *lpszChannel, int nBillingNum,
								char *lpszGPCode, time_t tStartDay, time_t tEndDay,
								int nLeftTime, int nFlag)
{
	_ConnectionPtr pConn = NULL;	// var_18
	char szConnect[1024] = "";		// var_10D8
	char szQuery[2096] = "";		// var_CD8
	char szTable[50] = "";			// var_A8
	int nRet = 0;					// var_24
	char szPG[2];					// var_1E: PG output from GetGPCode, unused

	GetGPCode(lpszGPCode, szPG);
	char szGPCode[18] = "";			// var_44
	char szHour[4] = "";			// String (var_1C)
	// Phase 009 Step 3c: a GPCode of 18+ characters overflowed szGPCode in the original; it now returns 0
	// before any connection or log line, as a rejected query does below.
	if (!SafeCopy(szGPCode, sizeof(szGPCode), lpszGPCode))
		return 0;
	int bHour;						// [ebp-20h]
	if (szGPCode[6] == 'D')
		bHour = 0;
	else if (szGPCode[6] == 'H')
		bHour = 1;
	else
		bHour = 0;
	memcpy(szHour, &szGPCode[7], 3);
	szHour[3] = 0;
	atoi(szHour);					// original calls twice, discards first result
	int nUsePeriod = atoi(szHour) * 3600;	// var_30 (seconds)

	struct tm *ptm = localtime(&tStartDay);
	int nStartYear = ptm->tm_year + 1900;
	int nStartMonth = ptm->tm_mon + 1;
	int nStartDay = ptm->tm_mday;
	int nStartHour = ptm->tm_hour;
	int nStartMin = ptm->tm_min;
	int nStartSec = ptm->tm_sec;
	mktime(ptm);					// discard result
	ptm = localtime(&tEndDay);
	int nEndYear = ptm->tm_year + 1900;
	int nEndMonth = ptm->tm_mon + 1;
	int nEndDay = ptm->tm_mday;
	int nEndHour = ptm->tm_hour;
	int nEndMin = ptm->tm_min;
	int nEndSec = ptm->tm_sec;
	mktime(ptm);					// discard result

	char szStartDay[512] = "";		// Buffer (var_2A8)
	char szEndDay[512] = "";		// var_4A8
	// Phase 009: a rejected SQL piece or query returns 0 (as for an ADO failure) before any connection.
	if (!SqlFormat(szStartDay, sizeof(szStartDay), "%02d-%02d-%04d %02d:%02d:%02d", nStartMonth, nStartDay, nStartYear,
		nStartHour, nStartMin, nStartSec))
		return 0;
	if (!SqlFormat(szEndDay, sizeof(szEndDay), "%02d-%02d-%04d %02d:%02d:%02d", nEndMonth, nEndDay, nEndYear,
		nEndHour, nEndMin, nEndSec))
		return 0;
	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	GetGameUserTable(lpszUserID, szTable);

	bool bQueryOk = false;
	if (bHour)
		bQueryOk = SqlFormat(szQuery, sizeof(szQuery),
			"update %s set GPCode = '%s', RegistDay = '%s', EditDay ='%s',  DisuseDay = NULL, UsePeriod = %d, Channel='%s', BNum=%d where userid = '%s'",
			szTable, SqlLit(lpszGPCode), SqlLit(szStartDay), SqlLit(szStartDay), nUsePeriod, SqlLit(lpszChannel), nBillingNum, SqlLit(lpszUserID));
	else
		bQueryOk = SqlFormat(szQuery, sizeof(szQuery),
			"update %s set GPCode = '%s', RegistDay = '%s',  DisuseDay = '%s', UsePeriod=NULL, Channel='%s', BNum=%d where userid = '%s'",
			szTable, SqlLit(lpszGPCode), SqlLit(szStartDay), SqlLit(szEndDay), SqlLit(lpszChannel), nBillingNum, SqlLit(lpszUserID));
	if (!bQueryOk)
		return 0;
	DefaultLogPrintf("SetGameUserGPCode %s \r\n", szQuery);

	try
	{
		HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
		if (FAILED(hr))
		{
			// "??": Korean text lost when compiling original (literal 0x3F bytes).
			DefaultLogPrintf("DB ?? ??E%s\r\n", lpszUserID);
		}
		else
		{
			pConn->CursorLocation = adUseServer;		// vtbl+116, value 2
			pConn->CommandTimeout = g_nCommandTimeout;	// vtbl+44
			pConn->Open(szConnect, g_szAccountID, g_szAccountDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				VARIANT vRecordsAffected;	// pvarg
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
				nRet = 1;
			}
		}
	}
	catch (_com_error e)	// funclet 0x10026F8B
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%d|%s\r\n", lpszUserID, nFlag, szQuery);
	}
	// D006: original catch (CException *e), funclet 0x10026FF1. Calls virtual slot 0 of e (omitted).
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%d|%s\r\n", lpszUserID, nFlag, szQuery);
	}

	if (pConn != NULL)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}
	return nRet;
}

// ===========================================================================
// 0x10027190, size 0x410
// Write Channel, BNum (and EXTERNAL_ID = lpszPMNo if nFlag != 0) into PersonalMember row.
// Returns 1 if Execute ran, 0 otherwise (including ADO error).
// ===========================================================================
DLLEXPORT int SetPersonalMember(char *lpszUserID, char *lpszChannel, int nBillingNum,
								char *lpszPMNo, int nFlag)
{
	_ConnectionPtr pConn = NULL;	// var_18
	char szConnect[1024] = "";		// Buffer (var_CB0)
	char szQuery[2096] = "";		// String (var_8B0)
	char szTable[50] = "";			// var_80
	int nRet = 0;					// var_20

	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	GetPersonalMemberTable(lpszUserID, szTable);
	bool bQueryOk = false;
	if (nFlag)
		bQueryOk = SqlFormat(szQuery, sizeof(szQuery), "update %s set EXTERNAL_ID = '%s', Channel='%s', BNum=%d where userid = '%s'",
			szTable, SqlLit(lpszPMNo), SqlLit(lpszChannel), nBillingNum, SqlLit(lpszUserID));
	else
		bQueryOk = SqlFormat(szQuery, sizeof(szQuery), "update %s set Channel='%s', BNum=%d where userid = '%s'",
			szTable, SqlLit(lpszChannel), nBillingNum, SqlLit(lpszUserID));
	// Phase 009: a rejected query returns 0 (as for an ADO failure) before any connection.
	if (!bQueryOk)
		return 0;
	DefaultLogPrintf("SetPersonalMember %s\r\n", szQuery);

	try
	{
		HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
		if (FAILED(hr))
		{
			// "??": Korean text lost when compiling original (literal 0x3F bytes).
			DefaultLogPrintf("DB ?? ??E%s\r\n", lpszUserID);
		}
		else
		{
			pConn->CursorLocation = adUseServer;		// vtbl+116, value 2
			pConn->CommandTimeout = g_nCommandTimeout;	// vtbl+44
			pConn->Open(szConnect, g_szAccountID, g_szAccountDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				VARIANT vRecordsAffected;	// pvarg
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
				nRet = 1;
			}
		}
	}
	catch (_com_error e)	// funclet 0x10027463
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%d|%s\r\n", lpszUserID, nFlag, szQuery);
	}
	// D006: original catch (CException *e), funclet 0x100274C9. Calls virtual slot 0 of e (omitted).
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%d|%s\r\n", lpszUserID, nFlag, szQuery);
	}

	if (pConn != NULL)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}
	return nRet;
}

// ===========================================================================
// 0x100276B0, size 0x8F8
// One UserDetail row (Active = nActive) for userid in BillingDB: Active 1, 2 takes largest UNo
// (ORDER BY UNo DESC); Active 3 takes smallest UNo, i.e. oldest row (ORDER BY UNo ASC, 10027799).
// Returns UNo; -1 if nActive not in 1-3, no row / NULL column, or ADO error.
// lpszGPCode receives GPCode, or "-1" if none (ADO error: not written).
// ===========================================================================
DLLEXPORT int GetUserDetail(char *lpszUserID, char *lpszGPCode, int nActive)
{
	_ConnectionPtr pConn = NULL;	// var_18
	_RecordsetPtr pRs = NULL;		// var_1C
	char szConnect[1024] = "";		// Buffer (var_488)
	_variant_t vUNo;				// pvarg
	_variant_t vUnused;				// var_70, unused
	_variant_t vGPCode;				// pvargDest
	vUNo.vt = VT_EMPTY;
	vGPCode.vt = VT_EMPTY;

	sprintf(szConnect, DbConnFmt(g_szBillingIP), g_szBillingDBName, g_szBillingIP);
	char szQuery[2048] = "";		// String (var_C88)
	bool bQueryOk = false;
	if (nActive == 1)
		bQueryOk = SqlFormat(szQuery, sizeof(szQuery), " SELECT TOP 1 UNo, GPCode FROM  UserDetail  WHERE userid = '%s' AND Active='1'  ORDER BY UNo DESC", SqlLit(lpszUserID));
	else if (nActive == 2)
		bQueryOk = SqlFormat(szQuery, sizeof(szQuery), " SELECT TOP 1 UNo, GPCode FROM  UserDetail  WHERE userid = '%s' AND Active='2'  ORDER BY UNo DESC", SqlLit(lpszUserID));
	else if (nActive == 3)
		bQueryOk = SqlFormat(szQuery, sizeof(szQuery), " SELECT TOP 1 UNo, GPCode FROM  UserDetail  WHERE userid = '%s' AND Active='3'  ORDER BY UNo ASC", SqlLit(lpszUserID));
	else
		return -1;
	// Phase 009: a rejected query returns -1 without writing lpszGPCode, as the ADO error path does.
	if (!bQueryOk)
		return -1;

	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (FAILED(hrConn) || FAILED(hrRs))
		{
			DefaultLogPrint("DB open Error \r\n");
			// Original prints two lines after corresponding step SUCCEEDS (inverted condition, preserved).
			if (SUCCEEDED(hrConn))
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (SUCCEEDED(hrRs))
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
		else
		{
			pConn->CursorLocation = adUseServer;		// vtbl+116, value 2
			pConn->CommandTimeout = g_nCommandTimeout;	// vtbl+44
			pConn->Open(szConnect, g_szBillingID, g_szBillingPWD, adConnectUnspecified);
			if (pConn->State)
			{
				pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
				{
					vUNo = pRs->Fields->GetItem("UNo")->Value;
					vGPCode = pRs->Fields->GetItem("GPCode")->Value;
				}
			}
			else
			{
				DefaultLogPrint("DB Close Error\r\n");
			}
		}
	}
	catch (_com_error e)	// funclet 0x10027DEB: returns -1, does not close connection
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		return -1;
	}
	// D006: original catch (CException *e), funclet 0x10027EA7: logs, calls virtual slot 0 of e (omitted), returns -1.
	catch (std::bad_alloc &)
	{
		DefaultLogPrintf("DB Error CException %s\r\n", szQuery);
		return -1;
	}

	if (pRs != NULL)
	{
		if (pRs->State == adStateOpen)
			pRs->Close();
		pRs.Release();
	}
	if (pConn != NULL)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}

	int nUNo;
	if (VT_HAS_VALUE(vUNo))
		nUNo = (long)vUNo;
	else
		nUNo = -1;
	if (VT_HAS_VALUE(vGPCode))
	{
		// Phase 009 Step 3c: bounded by the out-buffer contract (Exports_K5.h). A GPCode that does not
		// fit takes the no-row result: lpszGPCode "-1", return -1 (the original overflowed the buffer).
		if (!SafeCopy(lpszGPCode, USERDETAIL_GPCODE_BUF, (const char *)(_bstr_t)vGPCode))
		{
			strcpy(lpszGPCode, "-1");
			return -1;
		}
	}
	else
		strcpy(lpszGPCode, "-1");
	return nUNo;
}

// ===========================================================================
// 0x100281F0, size 0xF12
// Billing plan in lpszChannel table (BillingDB). nType 1: active plan (UPDATE_CHECK = 'U');
// nType 3: new plan valid within next 10 minutes (UPDATE_CHECK = 'N'); other: empty SQL.
// Returns NUM if exactly 1 row, 0 otherwise. Out params: see Exports_K5.h.
// ===========================================================================
DLLEXPORT int GetBillingNum(char *lpszUserID, char *lpszChannel, int nType, char *lpszGPCode,
							char *lpszStartDay, char *lpszEndDay, char *lpszLeftTime,
							char *lpszChargeForm, char *lpszPMNo)
{
	_ConnectionPtr pConn = NULL;	// var_20
	_RecordsetPtr pRs = NULL;		// var_18
	char szConnect[1024] = "";		// Buffer (var_900)
	int bOK = 0;					// var_44
	_variant_t vNum;				// pvarg
	_variant_t vExternalID;			// pvargDest
	_variant_t vUnused;				// var_F0, unused
	_variant_t vGoodsType;			// var_B8
	_variant_t vStartDay;			// var_84
	_variant_t vEndDay;				// var_74
	_variant_t vLeftTime;			// var_D8: read but not written to lpszLeftTime
	_variant_t vChargeForm;			// pvarSrc
	vNum.vt = VT_EMPTY;
	vExternalID = 0;				// VT_INT 0 (_variant_t::operator=(int))
	vGoodsType.vt = VT_EMPTY;
	vStartDay.vt = VT_EMPTY;
	vEndDay.vt = VT_EMPTY;
	vLeftTime.vt = VT_EMPTY;
	vChargeForm = 0;				// VT_INT 0

	sprintf(szConnect, DbConnFmt(g_szBillingIP), g_szBillingDBName, g_szBillingIP);
	char szQuery[1024] = "";		// String (var_500)
	// Phase 009: lpszChannel is a table name (TABLE_NAME read by SearchChannelDetail, or the GameUser
	// Channel column): allow-listed by SqlIdent. Other nType values keep the original empty query.
	bool bQueryOk = true;
	if (nType == 1)
		bQueryOk = SqlFormat(szQuery, sizeof(szQuery),
			"SELECT TOP 1 Num, EXTERNAL_ID, GOODS_TYPE, START_DAY, END_DAY, LEFT_TIME, CHARGE_FORM FROM  %s  WHERE (PRISTONTALE_ID = '%s') AND UPDATE_CHECK='U'  ORDER BY NUM DESC",
			SqlIdent(lpszChannel), SqlLit(lpszUserID));
	else if (nType == 3)
		bQueryOk = SqlFormat(szQuery, sizeof(szQuery),
			"SELECT TOP 1 Num, EXTERNAL_ID, GOODS_TYPE, START_DAY, END_DAY, LEFT_TIME, CHARGE_FORM FROM  %s  WHERE (PRISTONTALE_ID = '%s') AND ( DATEADD( mi , 10, getdate()) BETWEEN START_DAY AND END_DAY) AND UPDATE_CHECK='N'  ORDER BY NUM DESC",
			SqlIdent(lpszChannel), SqlLit(lpszUserID));
	// A rejected query takes the ADO failure path: no recordset, outputs "0", return 0.
	if (!bQueryOk)
		goto query_done;

	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (FAILED(hrConn) || FAILED(hrRs))
		{
			BillingDBErrorPrintf("%s\r\n", szQuery);
		}
		else
		{
			pConn->CursorLocation = adUseServer;		// vtbl+116, value 2
			pConn->CommandTimeout = g_nCommandTimeout;	// vtbl+44
			pConn->Open(szConnect, g_szBillingID, g_szBillingPWD, adConnectUnspecified);
			if (pConn->State)
			{
				pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
				{
					vNum        = pRs->Fields->GetItem("NUM")->Value;
					vExternalID = pRs->Fields->GetItem("EXTERNAL_ID")->Value;
					vGoodsType  = pRs->Fields->GetItem("GOODS_TYPE")->Value;
					vStartDay   = pRs->Fields->GetItem("START_DAY")->Value;
					vEndDay     = pRs->Fields->GetItem("END_DAY")->Value;
					vLeftTime   = pRs->Fields->GetItem("LEFT_TIME")->Value;
					vChargeForm = pRs->Fields->GetItem("CHARGE_FORM")->Value;
					bOK = 1;
				}
			}
			else
			{
				BillingDBErrorPrintf("%s\r\n", szQuery);
				bOK = 0;
			}
		}
	}
	catch (_com_error e)	// funclet 0x10028D5B
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
	}
	// D006: original catch (CException *e), funclet 0x10028D84: logs, calls virtual slot 0 of e (omitted).
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
	}

query_done:
	if (pRs != NULL)
	{
		if (pRs->State == adStateOpen)
			pRs->Close();
		pRs.Release();
	}
	if (pConn != NULL)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}

	int nNum;
	if (VT_HAS_VALUE(vNum))
		nNum = (long)vNum;
	else
		nNum = 0;

	// Phase 009 Step 3: bounded by the callers' buffer contract (Exports_K5.h); a value that does not fit
	// gives "0" like a missing one.
	if (!(VT_HAS_VALUE(vExternalID) && bOK
		&& SafeCopy(lpszPMNo, BILLING_PMNO_BUF, (const char *)(_bstr_t)vExternalID)))
		strcpy(lpszPMNo, "0");

	if (!(VT_HAS_VALUE(vChargeForm) && bOK
		&& SafeCopy(lpszChargeForm, BILLING_CHARGEFORM_BUF, (const char *)(_bstr_t)vChargeForm)))
		strcpy(lpszChargeForm, "0");

	// Phase 009 Step 3c: GOODS_TYPE (char(4)) is copied into a local sized from the column first, so
	// MakeBillingGoodsCode writes at most "PTx-Rx" + 4 characters (11 bytes) into lpszGPCode (callers pass
	// 50). A value of 5+ characters (impossible with the column: char(4) in all 13 BillingDB channel
	// tables) gives "0", as a missing one does; the original wrote "PTx-Rx" + the value for 5-17 characters
	// and overflowed the helper's szCode[18] at 18+. The helper copies its second argument and never uses it:
	// it gets a local copy of lpszChargeForm (at most 1 character after the write above), so that copy
	// is bounded too.
	char szGoodsType[5];			// GOODS_TYPE char(4) + 1
	char szChargeFormArg[BILLING_CHARGEFORM_BUF];
	if (VT_HAS_VALUE(vGoodsType) && bOK
		&& SafeCopy(szGoodsType, sizeof(szGoodsType), (const char *)(_bstr_t)vGoodsType)
		&& SafeCopy(szChargeFormArg, sizeof(szChargeFormArg), lpszChargeForm))
		MakeBillingGoodsCode(szGoodsType, szChargeFormArg, lpszGPCode);
	else
		strcpy(lpszGPCode, "0");

	struct tm tmTime;				// Tm: assigns 6 fields only (tm_isdst... left untouched, as in original)
	SYSTEMTIME stTime;				// reuses var_40 slot
	if (VT_HAS_VALUE(vStartDay) && bOK)
	{
		VariantTimeToSystemTime(vStartDay.date, &stTime);
		tmTime.tm_year = stTime.wYear - 1900;
		tmTime.tm_mon = stTime.wMonth - 1;
		tmTime.tm_mday = stTime.wDay;
		tmTime.tm_hour = stTime.wHour;
		tmTime.tm_min = stTime.wMinute;
		tmTime.tm_sec = stTime.wSecond;
		sprintf(lpszStartDay, "%d", mktime(&tmTime));
	}
	if (VT_HAS_VALUE(vEndDay) && bOK)
	{
		VariantTimeToSystemTime(vEndDay.date, &stTime);
		tmTime.tm_year = stTime.wYear - 1900;
		tmTime.tm_mon = stTime.wMonth - 1;
		tmTime.tm_mday = stTime.wDay;
		tmTime.tm_hour = stTime.wHour;
		tmTime.tm_min = stTime.wMinute;
		tmTime.tm_sec = stTime.wSecond;
		sprintf(lpszEndDay, "%d", mktime(&tmTime));
	}
	return nNum;
}

// ===========================================================================
// 0x100294E0, size 0xA7
// Close and release shared ItemLogDB connection (g_pItemDBConn). No try block.
// ===========================================================================
DLLEXPORT int ServerExit()
{
	DefaultLogPrint("ServerExit \r\n");
	if (g_pItemDBConn != NULL)
	{
		if (g_pItemDBConn->State)
			g_pItemDBConn->Close();
		g_pItemDBConn.Release();
	}
	return 0;		// original sets no return value
}

// ===========================================================================
// 0x100295C0, size 0x49E
// Write server name into ServerDown table (PCRoom). Date/time computed then unused.
// ===========================================================================
DLLEXPORT int ServerDown()
{
	CoInitialize(NULL);
	DefaultLogPrint("ServerDown \r\n");

	_ConnectionPtr pConn = NULL;	// var_18
	char szConnect[1024] = "";		// String (var_8FC)
	char szQuery[1024] = "";		// var_4FC
	char szServerName[SERVER_NAME_LEN] = "";	// var_AC (original 51-byte init; phase 009 Step 3c: 52, GetServerName contract)
	_variant_t vUnused1;			// pvarg, unused
	_variant_t vUnused2;			// var_68, unused
	vUnused1.vt = VT_EMPTY;
	vUnused2.vt = VT_EMPTY;

	time_t tNow;
	time(&tNow);
	GetServerName(szServerName);
	struct tm *ptm = localtime(&tNow);
	int nYear = ptm->tm_year + 1900;
	int nMonth = ptm->tm_mon + 1;
	int nDay = ptm->tm_mday;
	int nHour = ptm->tm_hour;
	int nMin = ptm->tm_min;
	int nSec = ptm->tm_sec;
	char szYear[12] = "";			// Buffer (var_40) (original 10; phase 009 Step 3c: "%04d" of an int is up to 11)
	char szYY[10] = "";				// Destination (var_34)
	sprintf(szYear, "%04d", nYear);
	strncpy(szYY, szYear + 2, 2);
	char szDate[72] = "";			// var_FC (original 64; phase 009 Step 3c: the format of six ints is up to 71)
	szYY[2] = 0;
	sprintf(szDate, "%02d-%02d-%04d %02d:%02d:%02d", nMonth, nDay, nYear, nHour, nMin, nSec);
	sprintf(szConnect, DbConnFmt(g_szPCDBIP), g_szPCDBName, g_szPCDBIP);
	// Phase 009: a rejected query skips the insert, as an ADO failure does.
	if (!SqlFormat(szQuery, sizeof(szQuery), "INSERT INTO ServerDown (ServerName) values('%s') ", SqlLit(szServerName)))
	{
		CoUninitialize();
		return 0;
	}

	try
	{
		HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
		if (FAILED(hr))
		{
			BillingDBErrorPrintf("%s\r\n", szQuery);
		}
		else
		{
			pConn->CursorLocation = adUseServer;		// vtbl+116, value 2
			pConn->CommandTimeout = g_nCommandTimeout;	// vtbl+44
			pConn->Open(szConnect, g_szPCDBID, g_szPCDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				VARIANT vRecordsAffected;	// var_78
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
			}
		}
	}
	catch (_com_error e)	// funclet 0x10029930
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
	}
	// D006: original catch (CException *e), funclet 0x10029959. Calls virtual slot 0 of e (omitted).
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
	}

	if (pConn != NULL)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}
	CoUninitialize();
	return 0;		// original sets no return value
}
