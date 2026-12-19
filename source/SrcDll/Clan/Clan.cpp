// Clan.cpp - 11 exported functions of Clan.dll
// Each DB function opens its own ADO connection to ClanDB, runs one SQL statement, and closes it.
// Catch blocks seen only in machine code (FuncInfo): catch (_com_error) by value, then
// MFC catch (CException *). Rebuild does not use MFC: the second block is changed to
// catch (std::bad_alloc &), keeping the same body (D006, 005-02).
// In the original this block is not dead: temporary _bstr_t in try allocates via MFC70 (MFC70 #703
// in 0x100033C0), allocation errors go through MFC70 (0x10001CA0), so out-of-memory throws
// CException* and the function logs and returns -1. Rebuild: failing operator new (including new Data_t
// of _bstr_t, comutil.h) throws std::bad_alloc, caught by the D006 block.
// ATL errors (CString in log calls inside try) also throw std::bad_alloc via custom AtlThrow
// in ClanDll.h (D013), so the D006 block catches them as in the original.
#include "ClanDll.h"
#include "../../Shared/SqlSafe.h"

// ---------------------------------------------------------------------------
// 0x100022B0, size 0x1B
// Copy server name ([Common] ServerName from database.conf; original: registry) to caller's buffer. Returns void.
// ---------------------------------------------------------------------------
DLLEXPORT void GetServerName(char *szServerName)
{
    // Phase 009 Step 3c: g_szServerName is char[SERVER_NAME_LEN] and every caller (all in this DLL) now
    // passes char[SERVER_NAME_LEN] (they were [50]; a ServerName of 50..99 chars overflowed them).
    strcpy(szServerName, g_szServerName);
}

// ---------------------------------------------------------------------------
// 0x100022E0, size 0x2E
// Random ticket number 1..999 (calls rand twice; returns 1 if still 0).
// ---------------------------------------------------------------------------
DLLEXPORT int GetTicket()
{
    int nTicket = rand() % 1000;
    if (nTicket == 0)
    {
        nTicket = rand() % 1000;
        if (nTicket == 0)
            return 1;
    }
    return nTicket;
}

// ---------------------------------------------------------------------------
// 0x10004AA0, size 0x4E6
// gubun != 0: delete CT row for userid; gubun == 0: insert CT row.
// Returns 1 if SQL executed, 0 if connection is not open, -1 on error.
// ---------------------------------------------------------------------------
DLLEXPORT int ClanUserTicKet(char *lpszuserid, char *lpszChName, char *lpszIP, int TicketNum, int gubun)
{
    CoInitialize(NULL);
    _ConnectionPtr pConn = NULL;
    char szConn[1024] = { 0 };
    char szQuery[1024] = { 0 };
    char szServerName[SERVER_NAME_LEN] = { 0 };   // Phase 009 Step 3c: was [50]; GetServerName copies up to SERVER_NAME_LEN bytes
    int  nResult = 0;
    _variant_t vtTemp1;     // unused (present in original)
    _variant_t vtTemp2;     // unused (present in original)
    vtTemp1.vt = VT_EMPTY;
    vtTemp2.vt = VT_EMPTY;

    // Date/time: original computes it but ignores the result.
    time_t tNow;
    time(&tNow);
    struct tm *ptm = localtime(&tNow);
    int nYear = ptm->tm_year + 1900;
    int nMon  = ptm->tm_mon + 1;
    int nDay  = ptm->tm_mday;
    int nHour = ptm->tm_hour;
    int nMin  = ptm->tm_min;
    int nSec  = ptm->tm_sec;
    char szYear[12] = { 0 };    // Phase 009 Step 3c: was [10]; "%04d" of an int needs up to 12 bytes
    char szYY[10] = { 0 };
    sprintf(szYear, "%04d", nYear);
    strncpy(szYY, szYear + 2, 2);
    szYY[2] = 0;
    char szDate[72] = { 0 };    // Phase 009 Step 3c: was [64]; six ints in this format need up to 72 bytes
    sprintf(szDate, "%02d-%02d-%04d %02d:%02d:%02d", nMon, nDay, nYear, nHour, nMin, nSec);

    GetServerName(szServerName);
    sprintf(szConn, DbConnFmt(g_szClanDBIP), g_szClanDBName, g_szClanDBIP);   // IP is Data Source (D014, see ClanDll.h)
    bool bQueryOk;
    if (gubun)
        bQueryOk = SqlFormat(szQuery, sizeof(szQuery), "DELETE FROM CT WHERE userid='%s'         ", SqlLit(lpszuserid));
    else
        bQueryOk = SqlFormat(szQuery, sizeof(szQuery), "INSERT INTO CT (userid, ChName, IP, ServerName, SNo) values('%s','%s','%s','%s','%d')          ",
                SqlLit(lpszuserid), SqlLit(lpszChName), SqlLit(lpszIP), SqlLit(szServerName), TicketNum);
    if (!bQueryOk)
    {
        // Query text rejected (D026): same log, cleanup and return as a failed query; no SQL is sent.
        BillingDBErrorPrintf("%s\r\n", szQuery);
        CoUninitialize();
        return -1;
    }

    try
    {
        HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
        if (FAILED(hr))
        {
            BillingDBErrorPrintf("%s\r\n", szQuery);
            nResult = -1;
        }
        else
        {
            pConn->CursorLocation = adUseServer;
            pConn->CommandTimeout = g_nCommandTimeout;
            pConn->Open(szConn, g_szClanDBID, g_szClanDBPWD, adConnectUnspecified);
            if (pConn->State)
            {
                VARIANT vtRecords;
                VariantInit(&vtRecords);
                pConn->Execute(szQuery, &vtRecords, adCmdText);
                VariantClear(&vtRecords);
                nResult = 1;
            }
        }
    }
    catch (_com_error e)
    {
        BillingDBErrorPrintf("%s\r\n", szQuery);
        nResult = -1;
    }
    catch (std::bad_alloc &)    // D006: original catch (CException *e), called e->vtable[0] (dropped)
    {
        BillingDBErrorPrintf("%s\r\n", szQuery);
        nResult = -1;
    }

    if (pConn)
    {
        if (pConn->State)
            pConn->Close();
        pConn.Release();
    }
    CoUninitialize();
    return nResult;
}

// ---------------------------------------------------------------------------
// 0x100050D0, size 0xB61
// Character's clan mark ID: SELECT IDX,MIconCnt then format
// "<server no><2-digit MIconCnt><6-digit IDX>" and atoi. If not found (RecordCount != 1),
// returns 0; connection error or ADO exception returns -1.
// ---------------------------------------------------------------------------
DLLEXPORT int ClanUserMarkNum(char *lpszuserid, char *lpszChName)
{
    DefaultLogPrintf("ClanUserMarkNum %s [%s] \r\n", lpszuserid, lpszChName);
    CoInitialize(NULL);
    _ConnectionPtr pConn = NULL;
    _RecordsetPtr  pRs = NULL;
    char szConn[1024] = { 0 };
    char szQuery[1024] = { 0 };
    char szServerName[SERVER_NAME_LEN] = { 0 };   // Phase 009 Step 3c: was [50]; GetServerName copies up to SERVER_NAME_LEN bytes
    char szMainTable[50] = { 0 };
    char szSubTable[50] = { 0 };
    int  nFound = 0;
    int  nResult = 0;
    _variant_t vtIDX;
    _variant_t vtMIconCnt;
    vtIDX.vt = VT_EMPTY;
    vtMIconCnt.vt = VT_EMPTY;

    // Date/time: original computes it but ignores the result.
    time_t tNow;
    time(&tNow);
    struct tm *ptm = localtime(&tNow);
    int nYear = ptm->tm_year + 1900;
    int nMon  = ptm->tm_mon + 1;
    int nDay  = ptm->tm_mday;
    int nHour = ptm->tm_hour;
    int nMin  = ptm->tm_min;
    int nSec  = ptm->tm_sec;
    char szYear[12] = { 0 };    // Phase 009 Step 3c: was [10]; "%04d" of an int needs up to 12 bytes
    char szYY[10] = { 0 };
    sprintf(szYear, "%04d", nYear);
    strncpy(szYY, szYear + 2, 2);
    szYY[2] = 0;
    char szDate[72] = { 0 };    // Phase 009 Step 3c: was [64]; six ints in this format need up to 72 bytes
    sprintf(szDate, "%02d-%02d-%04d %02d:%02d:%02d", nMon, nDay, nYear, nHour, nMin, nSec);

    GetServerName(szServerName);
    char szMarkNum[34] = { 0 }; // Phase 009 Step 3c: was [15]; "%02d%02d%06d" of three ints needs up to 34 bytes (atoi reads the whole text)
    int  nServerNo = 0;
    if (!strcmp(szServerName, SJIS_LUCIDY))
    {
        sprintf(szMainTable, "S1ClanMain");
        sprintf(szSubTable, "S1ClanSub");
        nServerNo = 1;
    }
    if (!strcmp(szServerName, SJIS_SOPETIO))
    {
        sprintf(szMainTable, "S2ClanMain");
        sprintf(szSubTable, "S2ClanSub");
        nServerNo = 2;
    }
    if (!strcmp(szServerName, SJIS_AWELL))
    {
        sprintf(szMainTable, "S3ClanMain");
        sprintf(szSubTable, "S3ClanSub");
        nServerNo = 3;
    }
    if (!strcmp(szServerName, SJIS_LUCIDY4))
    {
        sprintf(szMainTable, "S4ClanMain");
        sprintf(szSubTable, "S4ClanSub");
        nServerNo = 4;
    }
    if (!strcmp(szServerName, SJIS_LUCIDY5))
    {
        sprintf(szMainTable, "S5ClanMain");
        sprintf(szSubTable, "S5ClanSub");
        nServerNo = 5;
    }
    if (!strcmp(szServerName, SJIS_LUCIDY6))
    {
        sprintf(szMainTable, "S6ClanMain");
        sprintf(szSubTable, "S6ClanSub");
        nServerNo = 6;
    }
    if (!strcmp(szServerName, SJIS_LUCIDY7))
    {
        sprintf(szMainTable, "S7ClanMain");
        sprintf(szSubTable, "S7ClanSub");
        nServerNo = 7;
    }
    if (!strcmp(szServerName, SJIS_LUCIDY8))
    {
        sprintf(szMainTable, "S8ClanMain");
        sprintf(szSubTable, "S8ClanSub");
        nServerNo = 8;
    }
    if (!strcmp(szServerName, "lcdmonitor"))
    {
        sprintf(szMainTable, "S9ClanMain");
        sprintf(szSubTable, "S9ClanSub");
        nServerNo = 9;
    }
    if (!strcmp(szServerName, "Billing"))
    {
        sprintf(szMainTable, "S9ClanMain");
        sprintf(szSubTable, "S9ClanSub");
        nServerNo = 9;
    }
    // "???2": original string lost (literal '?' in file). Table S7 with server number 6 (kept as original).
    if (!strcmp(szServerName, "???2"))
    {
        sprintf(szMainTable, "S7ClanMain");
        sprintf(szSubTable, "S7ClanSub");
        nServerNo = 6;
    }

    sprintf(szConn, DbConnFmt(g_szClanDBIP), g_szClanDBName, g_szClanDBIP);   // IP is Data Source (D014, see ClanDll.h)
    // Note: "FROM%s%s" concatenates the two table names; when ServerName matches, SQL becomes
    // "FROMS1ClanMainS1ClanSub UL" (kept as original).
    if (!SqlFormat(szQuery, sizeof(szQuery), "SELECT IDX,MIconCnt FROM%s%s UL WHERE userid='%s' AND ChName='%s'                                                ",
            szMainTable, szSubTable, SqlLit(lpszuserid), SqlLit(lpszChName)))
    {
        // Query text rejected (D026): same log, cleanup and return as a failed query; no SQL is sent.
        BillingDBErrorPrintf("%s\r\n", szQuery);
        DefaultLogPrintf("ClanUserMarkNum [%d] \r\n", -1);
        CoUninitialize();
        return -1;
    }

    try
    {
        HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
        pRs.CreateInstance(__uuidof(Recordset));
        if (FAILED(hr))
        {
            BillingDBErrorPrintf("%s\r\n", szQuery);
            nResult = -1;
        }
        else
        {
            pConn->CursorLocation = adUseServer;
            pConn->CommandTimeout = g_nCommandTimeout;
            pConn->Open(szConn, g_szClanDBID, g_szClanDBPWD, adConnectUnspecified);
            if (!pConn->State)
            {
                BillingDBErrorPrintf("%s\r\n", szQuery);
                nResult = -1;
            }
            else
            {
                pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
                if (pRs->RecordCount == 1)
                {
                    vtIDX = pRs->Fields->GetItem("IDX")->Value;
                    vtMIconCnt = pRs->Fields->GetItem("MIconCnt")->Value;
                    nFound = 1;
                }
            }
        }
    }
    catch (_com_error e)
    {
        BillingDBErrorPrintf("%s\r\n", szQuery);
        nResult = -1;
    }
    catch (std::bad_alloc &)    // D006: original catch (CException *e), called e->vtable[0] (dropped)
    {
        BillingDBErrorPrintf("%s\r\n", szQuery);
        nResult = -1;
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

    int nMarkNum;
    if (nFound)
    {
        // Cast outside try as in original: NULL value makes _variant_t throw _com_error out.
        if (nServerNo > 9)
            sprintf(szMarkNum, "%02d%02d%06d", nServerNo, (long)vtMIconCnt, (long)vtIDX);
        else
            sprintf(szMarkNum, "%d%02d%06d", nServerNo, (long)vtMIconCnt, (long)vtIDX);
        nMarkNum = atoi(szMarkNum);
    }
    else
    {
        nMarkNum = nResult;
    }
    DefaultLogPrintf("ClanUserMarkNum [%d] \r\n", nMarkNum);
    CoUninitialize();
    return nMarkNum;
}

// ---------------------------------------------------------------------------
// 0x10005F20, size 0x8F7
// Character's MIDX (clan ID) in table UL (sub-table). Does not call CoInitialize.
// Returns MIDX if exactly one row, otherwise 0 (even on error: this function never returns -1).
// ---------------------------------------------------------------------------
DLLEXPORT int GetClanIDX(char *lpszuserid, char *lpszChName)
{
    _ConnectionPtr pConn = NULL;
    _RecordsetPtr  pRs = NULL;
    char szConn[1024] = { 0 };
    char szQuery[512] = { 0 };
    char szServerName[SERVER_NAME_LEN] = { 0 };   // Phase 009 Step 3c: was [50]; GetServerName copies up to SERVER_NAME_LEN bytes
    char szTable[50] = { 0 };
    int  nFound = 0;
    _variant_t vtMIDX;
    vtMIDX.vt = VT_EMPTY;

    GetServerName(szServerName);
    if (!strcmp(szServerName, SJIS_LUCIDY))  sprintf(szTable, "S1ClanSub");
    if (!strcmp(szServerName, SJIS_SOPETIO)) sprintf(szTable, "S2ClanSub");
    if (!strcmp(szServerName, SJIS_AWELL))   sprintf(szTable, "S3ClanSub");
    if (!strcmp(szServerName, SJIS_LUCIDY4)) sprintf(szTable, "S4ClanSub");
    if (!strcmp(szServerName, SJIS_LUCIDY5)) sprintf(szTable, "S5ClanSub");
    if (!strcmp(szServerName, SJIS_LUCIDY6)) sprintf(szTable, "S6ClanSub");
    if (!strcmp(szServerName, SJIS_LUCIDY7)) sprintf(szTable, "S7ClanSub");
    if (!strcmp(szServerName, SJIS_LUCIDY8)) sprintf(szTable, "S8ClanSub");
    if (!strcmp(szServerName, "lcdmonitor")) sprintf(szTable, "S9ClanSub");
    if (!strcmp(szServerName, "Server1"))    sprintf(szTable, "S1ClanSub");
    if (!strcmp(szServerName, "Server2"))    sprintf(szTable, "S2ClanSub");
    if (!strcmp(szServerName, "Server3"))    sprintf(szTable, "S3ClanSub");
    if (!strcmp(szServerName, "Server4"))    sprintf(szTable, "S4ClanSub");
    if (!strcmp(szServerName, "Server5"))    sprintf(szTable, "S5ClanSub");
    if (!strcmp(szServerName, "Server6"))    sprintf(szTable, "S6ClanSub");
    if (!strcmp(szServerName, "Server7"))    sprintf(szTable, "S7ClanSub");
    if (!strcmp(szServerName, "Server8"))    sprintf(szTable, "S8ClanSub");
    if (!strcmp(szServerName, "Server9"))    sprintf(szTable, "S9ClanSub");

    sprintf(szConn, DbConnFmt(g_szClanDBIP), g_szClanDBName, g_szClanDBIP);   // IP is Data Source (D014, see ClanDll.h)
    if (!SqlFormat(szQuery, sizeof(szQuery), "SELECT MIDX FROM%s UL WHERE userid='%s' AND ChName='%s' AND DelActive=0 ",
            szTable, SqlLit(lpszuserid), SqlLit(lpszChName)))
    {
        // Query text rejected (D026): same log and return as a failed query (this export never returns -1).
        BillingDBErrorPrintf("%s\r\n", szQuery);
        return 0;
    }

    try
    {
        HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
        pRs.CreateInstance(__uuidof(Recordset));
        if (FAILED(hr))
        {
            BillingDBErrorPrintf("%s\r\n", szQuery);
        }
        else
        {
            pConn->CursorLocation = adUseServer;
            pConn->CommandTimeout = g_nCommandTimeout;
            pConn->Open(szConn, g_szClanDBID, g_szClanDBPWD, adConnectUnspecified);
            if (!pConn->State)
            {
                BillingDBErrorPrintf("%s\r\n", szQuery);
            }
            else
            {
                pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
                if (pRs->RecordCount == 1)
                {
                    vtMIDX = pRs->Fields->GetItem("MIDX")->Value;
                    nFound = 1;
                }
            }
        }
    }
    catch (_com_error e)
    {
        BillingDBErrorPrintf("%s %s\r\n", szQuery, (LPCSTR)e.Description());
    }
    catch (std::bad_alloc &)    // D006: original catch (CException *e), called e->vtable[0] (dropped)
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

    int nIDX;
    if (nFound)
        nIDX = (long)vtMIDX;
    else
        nIDX = 0;
    return nIDX;
}

// ---------------------------------------------------------------------------
// 0x10006A60, size 0x913
// Character's IDX in table UL. Does not call CoInitialize.
// Returns IDX if exactly one row; 0 if not found; -1 on error.
// ---------------------------------------------------------------------------
DLLEXPORT int GetClanSubIDX(char *lpszuserid, char *lpszChName)
{
    _ConnectionPtr pConn = NULL;
    _RecordsetPtr  pRs = NULL;
    char szConn[1024] = { 0 };
    char szQuery[512] = { 0 };
    char szServerName[SERVER_NAME_LEN] = { 0 };   // Phase 009 Step 3c: was [50]; GetServerName copies up to SERVER_NAME_LEN bytes
    char szTable[50] = { 0 };
    int  nFound = 0;
    int  nResult = 0;
    _variant_t vtIDX;
    vtIDX.vt = VT_EMPTY;

    GetServerName(szServerName);
    if (!strcmp(szServerName, SJIS_LUCIDY))  sprintf(szTable, "S1ClanSub");
    if (!strcmp(szServerName, SJIS_SOPETIO)) sprintf(szTable, "S2ClanSub");
    if (!strcmp(szServerName, SJIS_AWELL))   sprintf(szTable, "S3ClanSub");
    if (!strcmp(szServerName, SJIS_LUCIDY4)) sprintf(szTable, "S4ClanSub");
    if (!strcmp(szServerName, SJIS_LUCIDY5)) sprintf(szTable, "S5ClanSub");
    if (!strcmp(szServerName, SJIS_LUCIDY6)) sprintf(szTable, "S6ClanSub");
    if (!strcmp(szServerName, SJIS_LUCIDY7)) sprintf(szTable, "S7ClanSub");
    if (!strcmp(szServerName, SJIS_LUCIDY8)) sprintf(szTable, "S8ClanSub");
    if (!strcmp(szServerName, "lcdmonitor")) sprintf(szTable, "S9ClanSub");
    if (!strcmp(szServerName, "Server1"))    sprintf(szTable, "S1ClanSub");
    if (!strcmp(szServerName, "Server2"))    sprintf(szTable, "S2ClanSub");
    if (!strcmp(szServerName, "Server3"))    sprintf(szTable, "S3ClanSub");
    if (!strcmp(szServerName, "Server4"))    sprintf(szTable, "S4ClanSub");
    if (!strcmp(szServerName, "Server5"))    sprintf(szTable, "S5ClanSub");
    if (!strcmp(szServerName, "Server6"))    sprintf(szTable, "S6ClanSub");
    if (!strcmp(szServerName, "Server7"))    sprintf(szTable, "S7ClanSub");
    if (!strcmp(szServerName, "Server8"))    sprintf(szTable, "S8ClanSub");
    if (!strcmp(szServerName, "Server9"))    sprintf(szTable, "S9ClanSub");

    sprintf(szConn, DbConnFmt(g_szClanDBIP), g_szClanDBName, g_szClanDBIP);   // IP is Data Source (D014, see ClanDll.h)
    if (!SqlFormat(szQuery, sizeof(szQuery), "SELECT  IDX FROM%s UL WHERE userid='%s' AND ChName='%s'                ",
            szTable, SqlLit(lpszuserid), SqlLit(lpszChName)))
    {
        // Query text rejected (D026): same log and return as a failed query; no SQL is sent.
        BillingDBErrorPrintf("%s\r\n", szQuery);
        return -1;
    }

    try
    {
        HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
        pRs.CreateInstance(__uuidof(Recordset));
        if (FAILED(hr))
        {
            BillingDBErrorPrintf("%s\r\n", szQuery);
            nResult = -1;
        }
        else
        {
            pConn->CursorLocation = adUseServer;
            pConn->CommandTimeout = g_nCommandTimeout;
            pConn->Open(szConn, g_szClanDBID, g_szClanDBPWD, adConnectUnspecified);
            if (!pConn->State)
            {
                BillingDBErrorPrintf("%s\r\n", szQuery);
                nResult = -1;
            }
            else
            {
                pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
                if (pRs->RecordCount == 1)
                {
                    vtIDX = pRs->Fields->GetItem("IDX")->Value;
                    nFound = 1;
                }
            }
        }
    }
    catch (_com_error e)
    {
        BillingDBErrorPrintf("%s %s\r\n", szQuery, (LPCSTR)e.Description());
        nResult = -1;
    }
    catch (std::bad_alloc &)    // D006: original catch (CException *e), called e->vtable[0] (dropped)
    {
        BillingDBErrorPrintf("%s\r\n", szQuery);
        nResult = -1;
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

    int nIDX;
    if (nFound)
        nIDX = (long)vtIDX;
    else
        nIDX = nResult;
    return nIDX;
}

// ---------------------------------------------------------------------------
// 0x100075D0, size 0x913
// IDX of clan where player is leader (ClanZang) in table CL. Does not call CoInitialize.
// Returns IDX if exactly one row; 0 if not found; -1 on error.
// ---------------------------------------------------------------------------
DLLEXPORT int GetClanMainIDX(char *lpszuserid, char *lpszClanZang)
{
    _ConnectionPtr pConn = NULL;
    _RecordsetPtr  pRs = NULL;
    char szConn[1024] = { 0 };
    char szQuery[512] = { 0 };
    char szServerName[SERVER_NAME_LEN] = { 0 };   // Phase 009 Step 3c: was [50]; GetServerName copies up to SERVER_NAME_LEN bytes
    char szTable[50] = { 0 };
    int  nFound = 0;
    int  nResult = 0;
    _variant_t vtIDX;
    vtIDX.vt = VT_EMPTY;

    GetServerName(szServerName);
    if (!strcmp(szServerName, SJIS_LUCIDY))  sprintf(szTable, "S1ClanMain");
    if (!strcmp(szServerName, SJIS_SOPETIO)) sprintf(szTable, "S2ClanMain");
    if (!strcmp(szServerName, SJIS_AWELL))   sprintf(szTable, "S3ClanMain");
    if (!strcmp(szServerName, SJIS_LUCIDY4)) sprintf(szTable, "S4ClanMain");
    if (!strcmp(szServerName, SJIS_LUCIDY5)) sprintf(szTable, "S5ClanMain");
    if (!strcmp(szServerName, SJIS_LUCIDY6)) sprintf(szTable, "S6ClanMain");
    if (!strcmp(szServerName, SJIS_LUCIDY7)) sprintf(szTable, "S7ClanMain");
    if (!strcmp(szServerName, SJIS_LUCIDY8)) sprintf(szTable, "S8ClanMain");
    if (!strcmp(szServerName, "lcdmonitor")) sprintf(szTable, "S9ClanMain");
    if (!strcmp(szServerName, "Server1"))    sprintf(szTable, "S1ClanMain");
    if (!strcmp(szServerName, "Server2"))    sprintf(szTable, "S2ClanMain");
    if (!strcmp(szServerName, "Server3"))    sprintf(szTable, "S3ClanMain");
    if (!strcmp(szServerName, "Server4"))    sprintf(szTable, "S4ClanMain");
    if (!strcmp(szServerName, "Server5"))    sprintf(szTable, "S5ClanMain");
    if (!strcmp(szServerName, "Server6"))    sprintf(szTable, "S6ClanMain");
    if (!strcmp(szServerName, "Server7"))    sprintf(szTable, "S7ClanMain");
    if (!strcmp(szServerName, "Server8"))    sprintf(szTable, "S8ClanMain");
    if (!strcmp(szServerName, "Server9"))    sprintf(szTable, "S9ClanMain");

    sprintf(szConn, DbConnFmt(g_szClanDBIP), g_szClanDBName, g_szClanDBIP);   // IP is Data Source (D014, see ClanDll.h)
    if (!SqlFormat(szQuery, sizeof(szQuery), "SELECT IDX FROM%s CL WHERE userid='%s' AND ClanZang='%s' AND DelActive=0 ",
            szTable, SqlLit(lpszuserid), SqlLit(lpszClanZang)))
    {
        // Query text rejected (D026): same log and return as a failed query; no SQL is sent.
        BillingDBErrorPrintf("%s\r\n", szQuery);
        return -1;
    }

    try
    {
        HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
        pRs.CreateInstance(__uuidof(Recordset));
        if (FAILED(hr))
        {
            BillingDBErrorPrintf("%s\r\n", szQuery);
            nResult = -1;
        }
        else
        {
            pConn->CursorLocation = adUseServer;
            pConn->CommandTimeout = g_nCommandTimeout;
            pConn->Open(szConn, g_szClanDBID, g_szClanDBPWD, adConnectUnspecified);
            if (!pConn->State)
            {
                BillingDBErrorPrintf("%s\r\n", szQuery);
                nResult = -1;
            }
            else
            {
                pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
                if (pRs->RecordCount == 1)
                {
                    vtIDX = pRs->Fields->GetItem("IDX")->Value;
                    nFound = 1;
                }
            }
        }
    }
    catch (_com_error e)
    {
        BillingDBErrorPrintf("%s %s\r\n", szQuery, (LPCSTR)e.Description());
        nResult = -1;
    }
    catch (std::bad_alloc &)    // D006: original catch (CException *e), called e->vtable[0] (dropped)
    {
        BillingDBErrorPrintf("%s\r\n", szQuery);
        nResult = -1;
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

    int nIDX;
    if (nFound)
        nIDX = (long)vtIDX;
    else
        nIDX = nResult;
    return nIDX;
}

// ---------------------------------------------------------------------------
// 0x10008140, size 0x77B
// Add Cpoint to character's clan (IDX from GetClanIDX). lpszIP, TicketNum unused.
// Returns 1 if SQL executed, 0 if connection is not open, -1 on error.
// ---------------------------------------------------------------------------
DLLEXPORT int ClanPointInsert(char *lpszuserid, char *lpszChName, char *lpszIP, int TicketNum, int Cpoint)
{
    (void)lpszIP;
    (void)TicketNum;

    CoInitialize(NULL);
    _ConnectionPtr pConn = NULL;
    char szConn[1024] = { 0 };
    char szQuery[1024] = { 0 };
    char szServerName[SERVER_NAME_LEN] = { 0 };   // Phase 009 Step 3c: was [50]; GetServerName copies up to SERVER_NAME_LEN bytes
    char szTable[50] = { 0 };
    int  nResult = 0;
    _variant_t vtTemp1;     // unused (present in original)
    _variant_t vtTemp2;     // unused (present in original)
    vtTemp1.vt = VT_EMPTY;
    vtTemp2.vt = VT_EMPTY;

    // Date/time: original computes it but ignores the result.
    time_t tNow;
    time(&tNow);
    struct tm *ptm = localtime(&tNow);
    int nYear = ptm->tm_year + 1900;
    int nMon  = ptm->tm_mon + 1;
    int nDay  = ptm->tm_mday;
    int nHour = ptm->tm_hour;
    int nMin  = ptm->tm_min;
    int nSec  = ptm->tm_sec;
    char szYear[12] = { 0 };    // Phase 009 Step 3c: was [10]; "%04d" of an int needs up to 12 bytes
    char szYY[10] = { 0 };
    sprintf(szYear, "%04d", nYear);
    strncpy(szYY, szYear + 2, 2);
    szYY[2] = 0;
    char szDate[72] = { 0 };    // Phase 009 Step 3c: was [64]; six ints in this format need up to 72 bytes
    sprintf(szDate, "%02d-%02d-%04d %02d:%02d:%02d", nMon, nDay, nYear, nHour, nMin, nSec);

    GetServerName(szServerName);
    if (!strcmp(szServerName, SJIS_LUCIDY))  sprintf(szTable, "S1ClanMain");
    if (!strcmp(szServerName, SJIS_SOPETIO)) sprintf(szTable, "S2ClanMain");
    if (!strcmp(szServerName, SJIS_AWELL))   sprintf(szTable, "S3ClanMain");
    if (!strcmp(szServerName, SJIS_LUCIDY4)) sprintf(szTable, "S4ClanMain");
    if (!strcmp(szServerName, SJIS_LUCIDY5)) sprintf(szTable, "S5ClanMain");
    if (!strcmp(szServerName, SJIS_LUCIDY6)) sprintf(szTable, "S6ClanMain");
    if (!strcmp(szServerName, SJIS_LUCIDY7)) sprintf(szTable, "S7ClanMain");
    if (!strcmp(szServerName, SJIS_LUCIDY8)) sprintf(szTable, "S8ClanMain");
    if (!strcmp(szServerName, "lcdmonitor")) sprintf(szTable, "S9ClanMain");
    if (!strcmp(szServerName, "Server1"))    sprintf(szTable, "S1ClanMain");
    if (!strcmp(szServerName, "Server2"))    sprintf(szTable, "S2ClanMain");
    if (!strcmp(szServerName, "Server3"))    sprintf(szTable, "S3ClanMain");
    if (!strcmp(szServerName, "Server4"))    sprintf(szTable, "S4ClanMain");
    if (!strcmp(szServerName, "Server5"))    sprintf(szTable, "S5ClanMain");
    if (!strcmp(szServerName, "Server6"))    sprintf(szTable, "S6ClanMain");
    if (!strcmp(szServerName, "Server7"))    sprintf(szTable, "S7ClanMain");
    if (!strcmp(szServerName, "Server8"))    sprintf(szTable, "S8ClanMain");
    if (!strcmp(szServerName, "Server9"))    sprintf(szTable, "S9ClanMain");

    int nClanIDX = GetClanIDX(lpszuserid, lpszChName);
    sprintf(szConn, DbConnFmt(g_szClanDBIP), g_szClanDBName, g_szClanDBIP);   // IP is Data Source (D014, see ClanDll.h)
    if (!SqlFormat(szQuery, sizeof(szQuery), "UPDATE%s CL SET Cpoint=Cpoint+%d WHERE IDX=%d", szTable, Cpoint, nClanIDX))
    {
        // Query text rejected (D026): same log, cleanup and return as a failed query; no SQL is sent.
        BillingDBErrorPrintf("%s\r\n", szQuery);
        CoUninitialize();
        return -1;
    }

    try
    {
        HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
        if (FAILED(hr))
        {
            BillingDBErrorPrintf("%s\r\n", szQuery);
            nResult = -1;
        }
        else
        {
            pConn->CursorLocation = adUseServer;
            pConn->CommandTimeout = g_nCommandTimeout;
            pConn->Open(szConn, g_szClanDBID, g_szClanDBPWD, adConnectUnspecified);
            if (pConn->State)
            {
                VARIANT vtRecords;
                VariantInit(&vtRecords);
                pConn->Execute(szQuery, &vtRecords, adCmdText);
                VariantClear(&vtRecords);
                nResult = 1;
            }
        }
    }
    catch (_com_error e)
    {
        BillingDBErrorPrintf("%s\r\n", szQuery);
        nResult = -1;
    }
    catch (std::bad_alloc &)    // D006: original catch (CException *e), called e->vtable[0] (dropped)
    {
        BillingDBErrorPrintf("%s\r\n", szQuery);
        nResult = -1;
    }

    if (pConn)
    {
        if (pConn->State)
            pConn->Close();
        pConn.Release();
    }
    CoUninitialize();
    return nResult;
}

// ---------------------------------------------------------------------------
// 0x10008AA0, size 0x77B
// Set ChLv. Signature matches ClanPointInsert (5 params; lpszIP, TicketNum unused).
// Kept as original: table name is SxClanMain (without " CL") but IDX comes from GetClanSubIDX.
// Returns 1 if SQL executed, 0 if connection is not open, -1 on error.
// ---------------------------------------------------------------------------
DLLEXPORT int ClanUserLevel(char *lpszuserid, char *lpszChName, char *lpszIP, int TicketNum, int ChLv)
{
    (void)lpszIP;
    (void)TicketNum;

    CoInitialize(NULL);
    _ConnectionPtr pConn = NULL;
    char szConn[1024] = { 0 };
    char szQuery[1024] = { 0 };
    char szServerName[SERVER_NAME_LEN] = { 0 };   // Phase 009 Step 3c: was [50]; GetServerName copies up to SERVER_NAME_LEN bytes
    char szTable[50] = { 0 };
    int  nResult = 0;
    _variant_t vtTemp1;     // unused (present in original)
    _variant_t vtTemp2;     // unused (present in original)
    vtTemp1.vt = VT_EMPTY;
    vtTemp2.vt = VT_EMPTY;

    // Date/time: original computes it but ignores the result.
    time_t tNow;
    time(&tNow);
    struct tm *ptm = localtime(&tNow);
    int nYear = ptm->tm_year + 1900;
    int nMon  = ptm->tm_mon + 1;
    int nDay  = ptm->tm_mday;
    int nHour = ptm->tm_hour;
    int nMin  = ptm->tm_min;
    int nSec  = ptm->tm_sec;
    char szYear[12] = { 0 };    // Phase 009 Step 3c: was [10]; "%04d" of an int needs up to 12 bytes
    char szYY[10] = { 0 };
    sprintf(szYear, "%04d", nYear);
    strncpy(szYY, szYear + 2, 2);
    szYY[2] = 0;
    char szDate[72] = { 0 };    // Phase 009 Step 3c: was [64]; six ints in this format need up to 72 bytes
    sprintf(szDate, "%02d-%02d-%04d %02d:%02d:%02d", nMon, nDay, nYear, nHour, nMin, nSec);

    GetServerName(szServerName);
    if (!strcmp(szServerName, SJIS_LUCIDY))  sprintf(szTable, "S1ClanMain");
    if (!strcmp(szServerName, SJIS_SOPETIO)) sprintf(szTable, "S2ClanMain");
    if (!strcmp(szServerName, SJIS_AWELL))   sprintf(szTable, "S3ClanMain");
    if (!strcmp(szServerName, SJIS_LUCIDY4)) sprintf(szTable, "S4ClanMain");
    if (!strcmp(szServerName, SJIS_LUCIDY5)) sprintf(szTable, "S5ClanMain");
    if (!strcmp(szServerName, SJIS_LUCIDY6)) sprintf(szTable, "S6ClanMain");
    if (!strcmp(szServerName, SJIS_LUCIDY7)) sprintf(szTable, "S7ClanMain");
    if (!strcmp(szServerName, SJIS_LUCIDY8)) sprintf(szTable, "S8ClanMain");
    if (!strcmp(szServerName, "lcdmonitor")) sprintf(szTable, "S9ClanMain");
    if (!strcmp(szServerName, "Server1"))    sprintf(szTable, "S1ClanMain");
    if (!strcmp(szServerName, "Server2"))    sprintf(szTable, "S2ClanMain");
    if (!strcmp(szServerName, "Server3"))    sprintf(szTable, "S3ClanMain");
    if (!strcmp(szServerName, "Server4"))    sprintf(szTable, "S4ClanMain");
    if (!strcmp(szServerName, "Server5"))    sprintf(szTable, "S5ClanMain");
    if (!strcmp(szServerName, "Server6"))    sprintf(szTable, "S6ClanMain");
    if (!strcmp(szServerName, "Server7"))    sprintf(szTable, "S7ClanMain");
    if (!strcmp(szServerName, "Server8"))    sprintf(szTable, "S8ClanMain");
    if (!strcmp(szServerName, "Server9"))    sprintf(szTable, "S9ClanMain");

    int nSubIDX = GetClanSubIDX(lpszuserid, lpszChName);
    sprintf(szConn, DbConnFmt(g_szClanDBIP), g_szClanDBName, g_szClanDBIP);   // IP is Data Source (D014, see ClanDll.h)
    if (!SqlFormat(szQuery, sizeof(szQuery), "UPDATE %s SET ChLv=%d WHERE IDX=%d", szTable, ChLv, nSubIDX))
    {
        // Query text rejected (D026): same log, cleanup and return as a failed query; no SQL is sent.
        BillingDBErrorPrintf("%s\r\n", szQuery);
        CoUninitialize();
        return -1;
    }

    try
    {
        HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
        if (FAILED(hr))
        {
            BillingDBErrorPrintf("%s\r\n", szQuery);
            nResult = -1;
        }
        else
        {
            pConn->CursorLocation = adUseServer;
            pConn->CommandTimeout = g_nCommandTimeout;
            pConn->Open(szConn, g_szClanDBID, g_szClanDBPWD, adConnectUnspecified);
            if (pConn->State)
            {
                VARIANT vtRecords;
                VariantInit(&vtRecords);
                pConn->Execute(szQuery, &vtRecords, adCmdText);
                VariantClear(&vtRecords);
                nResult = 1;
            }
        }
    }
    catch (_com_error e)
    {
        BillingDBErrorPrintf("%s\r\n", szQuery);
        nResult = -1;
    }
    catch (std::bad_alloc &)    // D006: original catch (CException *e), called e->vtable[0] (dropped)
    {
        BillingDBErrorPrintf("%s\r\n", szQuery);
        nResult = -1;
    }

    if (pConn)
    {
        if (pConn->State)
            pConn->Close();
        pConn.Release();
    }
    CoUninitialize();
    return nResult;
}

// ---------------------------------------------------------------------------
// 0x10009400, size 0x493
// Delete CT row for (userid, ChName).
// Returns 1 if SQL executed, 0 if connection is not open, -1 on error.
// ---------------------------------------------------------------------------
DLLEXPORT int ClanPointDelete(char *lpszuserid, char *lpszChName)
{
    CoInitialize(NULL);
    _ConnectionPtr pConn = NULL;
    char szConn[1024] = { 0 };
    char szQuery[1024] = { 0 };
    int  nResult = 0;
    _variant_t vtTemp1;     // unused (present in original)
    _variant_t vtTemp2;     // unused (present in original)
    vtTemp1.vt = VT_EMPTY;
    vtTemp2.vt = VT_EMPTY;

    // Date/time: original computes it but ignores the result.
    time_t tNow;
    time(&tNow);
    struct tm *ptm = localtime(&tNow);
    int nYear = ptm->tm_year + 1900;
    int nMon  = ptm->tm_mon + 1;
    int nDay  = ptm->tm_mday;
    int nHour = ptm->tm_hour;
    int nMin  = ptm->tm_min;
    int nSec  = ptm->tm_sec;
    char szYY[10] = { 0 };
    char szYear[12] = { 0 };    // Phase 009 Step 3c: was [10]; "%04d" of an int needs up to 12 bytes
    sprintf(szYear, "%04d", nYear);
    strncpy(szYY, szYear + 2, 2);
    szYY[2] = 0;
    char szDate[72] = { 0 };    // Phase 009 Step 3c: was [64]; six ints in this format need up to 72 bytes
    sprintf(szDate, "%02d-%02d-%04d %02d:%02d:%02d", nMon, nDay, nYear, nHour, nMin, nSec);

    sprintf(szConn, DbConnFmt(g_szClanDBIP), g_szClanDBName, g_szClanDBIP);   // IP is Data Source (D014, see ClanDll.h)
    if (!SqlFormat(szQuery, sizeof(szQuery), "DELETE FROM CT WHERE userid='%s' AND ChName = '%s'       ", SqlLit(lpszuserid), SqlLit(lpszChName)))
    {
        // Query text rejected (D026): same log, cleanup and return as a failed query; no SQL is sent.
        BillingDBErrorPrintf("%s\r\n", szQuery);
        CoUninitialize();
        return -1;
    }

    try
    {
        HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
        if (FAILED(hr))
        {
            BillingDBErrorPrintf("%s\r\n", szQuery);
            nResult = -1;
        }
        else
        {
            pConn->CursorLocation = adUseServer;
            pConn->CommandTimeout = g_nCommandTimeout;
            pConn->Open(szConn, g_szClanDBID, g_szClanDBPWD, adConnectUnspecified);
            if (pConn->State)
            {
                VARIANT vtRecords;
                VariantInit(&vtRecords);
                pConn->Execute(szQuery, &vtRecords, adCmdText);
                VariantClear(&vtRecords);
                nResult = 1;
            }
        }
    }
    catch (_com_error e)
    {
        BillingDBErrorPrintf("%s\r\n", szQuery);
        nResult = -1;
    }
    catch (std::bad_alloc &)    // D006: original catch (CException *e), called e->vtable[0] (dropped)
    {
        BillingDBErrorPrintf("%s\r\n", szQuery);
        nResult = -1;
    }

    if (pConn)
    {
        if (pConn->State)
            pConn->Close();
        pConn.Release();
    }
    CoUninitialize();
    return nResult;
}

// ---------------------------------------------------------------------------
// 0x10009DD0, size 0x8FD
// Like ClanUserTicKet, plus: double the first ' in ChName (overwrites caller's buffer
// directly), and if GetClanSubIDX > 0, update ChType, ChLv in table UL.
// Returns 1 if SQL executed, 0 if connection is not open, -1 on error.
// ---------------------------------------------------------------------------
DLLEXPORT int ClanUserTicKets(char *lpszuserid, char *lpszChName, char *lpszIP,
                              int TicketNum, int gubun, int CharType, int CharLevel)
{
    CoInitialize(NULL);
    _ConnectionPtr pConn = NULL;
    char szConn[1024] = { 0 };
    char szQuery[1024] = { 0 };
    char szUpdate[1024] = { 0 };
    char szServerName[SERVER_NAME_LEN] = { 0 };   // Phase 009 Step 3c: was [50]; GetServerName copies up to SERVER_NAME_LEN bytes
    char szTable[50] = { 0 };
    int  nResult = 0;
    _variant_t vtTemp1;     // unused (present in original)
    _variant_t vtTemp2;     // unused (present in original)
    vtTemp1.vt = VT_EMPTY;
    vtTemp2.vt = VT_EMPTY;

    // Date/time: original computes it but ignores the result.
    time_t tNow;
    time(&tNow);
    struct tm *ptm = localtime(&tNow);
    int nYear = ptm->tm_year + 1900;
    int nMon  = ptm->tm_mon + 1;
    int nDay  = ptm->tm_mday;
    int nHour = ptm->tm_hour;
    int nMin  = ptm->tm_min;
    int nSec  = ptm->tm_sec;
    char szYY[10] = { 0 };
    char szYear[12] = { 0 };    // Phase 009 Step 3c: was [10]; "%04d" of an int needs up to 12 bytes
    sprintf(szYear, "%04d", nYear);
    strncpy(szYY, szYear + 2, 2);
    szYY[2] = 0;
    char szDate[72] = { 0 };    // Phase 009 Step 3c: was [64]; six ints in this format need up to 72 bytes
    sprintf(szDate, "%02d-%02d-%04d %02d:%02d:%02d", nMon, nDay, nYear, nHour, nMin, nSec);

    GetServerName(szServerName);
    if (!strcmp(szServerName, SJIS_LUCIDY))  sprintf(szTable, "S1ClanSub");
    if (!strcmp(szServerName, SJIS_SOPETIO)) sprintf(szTable, "S2ClanSub");
    if (!strcmp(szServerName, SJIS_AWELL))   sprintf(szTable, "S3ClanSub");
    if (!strcmp(szServerName, SJIS_LUCIDY4)) sprintf(szTable, "S4ClanSub");
    if (!strcmp(szServerName, SJIS_LUCIDY5)) sprintf(szTable, "S5ClanSub");
    if (!strcmp(szServerName, SJIS_LUCIDY6)) sprintf(szTable, "S6ClanSub");
    if (!strcmp(szServerName, SJIS_LUCIDY7)) sprintf(szTable, "S7ClanSub");
    if (!strcmp(szServerName, SJIS_LUCIDY8)) sprintf(szTable, "S8ClanSub");
    if (!strcmp(szServerName, "lcdmonitor")) sprintf(szTable, "S9ClanSub");
    if (!strcmp(szServerName, "Server1"))    sprintf(szTable, "S1ClanSub");
    if (!strcmp(szServerName, "Server2"))    sprintf(szTable, "S2ClanSub");
    if (!strcmp(szServerName, "Server3"))    sprintf(szTable, "S3ClanSub");
    if (!strcmp(szServerName, "Server4"))    sprintf(szTable, "S4ClanSub");
    if (!strcmp(szServerName, "Server5"))    sprintf(szTable, "S5ClanSub");
    if (!strcmp(szServerName, "Server6"))    sprintf(szTable, "S6ClanSub");
    if (!strcmp(szServerName, "Server7"))    sprintf(szTable, "S7ClanSub");
    if (!strcmp(szServerName, "Server8"))    sprintf(szTable, "S8ClanSub");
    if (!strcmp(szServerName, "Server9"))    sprintf(szTable, "S9ClanSub");

    // D026: the SQL below takes the name as received, escaped with SqlLit (every ' doubled), not the
    // rewritten buffer: for one ' past position 0 the SQL text is the same as the original's.
    // A fixed stack copy, not std::string: no allocation that could throw before the try (D006).
    // 32 bytes like the caller's name buffer and szChName below; a longer name is refused.
    char szChNameIn[32];
    if (!SafeCopy(szChNameIn, sizeof(szChNameIn), lpszChName))
    {
        BillingDBErrorPrintf("%s\r\n", "ClanUserTicKets: name rejected (too long or NULL)");
        CoUninitialize();
        return -1;
    }

    // Double the first ': "ab'cd" -> "ab''cd". Only when ' is not at index 0.
    // Writes directly into lpszChName (World.exe's 32-byte buffer); original did not check overflow.
    // Phase 009 Step 3c: the copies come from szChNameIn (at most 31 chars, same text as lpszChName), not
    // from the caller's buffer. The rewrite is one byte longer than the name: it is built in szNewName and
    // written back only when it fits the caller's CLAN_CHNAME_LEN (32) bytes (World.exe
    // sCLAN_EVENT.szName). For a 31-char name with a ' past position 0 (the original wrote 33 bytes, one
    // past the buffer) the in-place rewrite is skipped: one log line, caller's buffer unchanged, and the
    // export goes on as for any other name (the SQL uses szChNameIn escaped with SqlLit, not the rewrite).
    char szChName[32];
    char szRest[32];
    char szQuote[2] = "'";
    char *pQuote = strstr(szChNameIn, szQuote);
    // Original checked (pQuote - pszChName) > 0; when strstr returned NULL the difference was negative and skipped.
    // Phase 009 Step 3c: the NULL case is tested explicitly instead of relying on a negative difference.
    if (pQuote != NULL && pQuote > szChNameIn)
    {
        char szNewName[CLAN_CHNAME_LEN];
        bool bRewritten = SafeCopy(szChName, sizeof(szChName), szChNameIn)
                       && SafeCopy(szRest, sizeof(szRest), pQuote)
                       && SafeCopy(szNewName, sizeof(szNewName), strtok(szChName, "'"))
                       && SafeCopy(szNewName + strlen(szNewName), sizeof(szNewName) - strlen(szNewName), "'")
                       && SafeCopy(szNewName + strlen(szNewName), sizeof(szNewName) - strlen(szNewName), szRest)
                       && SafeCopy(lpszChName, CLAN_CHNAME_LEN, szNewName);
        if (!bRewritten)
            BillingDBErrorPrintf("%s\r\n", "ClanUserTicKets: name too long to rewrite in place, buffer left unchanged");
    }

    sprintf(szConn, DbConnFmt(g_szClanDBIP), g_szClanDBName, g_szClanDBIP);   // IP is Data Source (D014, see ClanDll.h)
    bool bQueryOk;
    if (gubun)
        bQueryOk = SqlFormat(szQuery, sizeof(szQuery), "DELETE FROM CT WHERE userid='%s'         ", SqlLit(lpszuserid));
    else
        bQueryOk = SqlFormat(szQuery, sizeof(szQuery), "INSERT INTO CT (userid, ChName, IP, ServerName, SNo) values('%s','%s','%s','%s','%d')          ",
                SqlLit(lpszuserid), SqlLit(szChNameIn), SqlLit(lpszIP), SqlLit(szServerName), TicketNum);
    if (!bQueryOk)
    {
        // Query text rejected (D026): same log, cleanup and return as a failed query; no SQL is sent.
        BillingDBErrorPrintf("%s\r\n", szQuery);
        CoUninitialize();
        return -1;
    }

    // GetClanSubIDX (0x1000A32E, result at 0x1000A333) returns the UL row IDX (member
    // ID), but the UPDATE (sprintf 0x1000A35A) compares it against MIDX (clan ID): likely
    // an original bug, kept (D005).
    // D026: GetClanSubIDX escapes the name itself, so it gets the name as received (see szChNameIn).
    int nSubIDX = GetClanSubIDX(lpszuserid, szChNameIn);
    if (nSubIDX > 0)
    {
        if (!SqlFormat(szUpdate, sizeof(szUpdate), "UPDATE%s UL SET ChType=%d,ChLv=%d WHERE MIDX=%d", szTable, CharType, CharLevel, nSubIDX))
        {
            // Query text rejected (D026): same log, cleanup and return as a failed query; no SQL is sent.
            BillingDBErrorPrintf("%s\r\n", szUpdate);
            CoUninitialize();
            return -1;
        }
    }

    try
    {
        HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
        if (FAILED(hr))
        {
            BillingDBErrorPrintf("%s\r\n", szQuery);
            nResult = -1;
        }
        else
        {
            pConn->CursorLocation = adUseServer;
            pConn->CommandTimeout = g_nCommandTimeout;
            pConn->Open(szConn, g_szClanDBID, g_szClanDBPWD, adConnectUnspecified);
            if (pConn->State)
            {
                VARIANT vtRecords;
                VariantInit(&vtRecords);
                pConn->Execute(szQuery, &vtRecords, adCmdText);
                if (nSubIDX > 0)
                    pConn->Execute(szUpdate, &vtRecords, adCmdText);
                VariantClear(&vtRecords);
                nResult = 1;
            }
        }
    }
    catch (_com_error e)
    {
        BillingDBErrorPrintf("%s\r\n", szQuery);
        nResult = -1;
    }
    catch (std::bad_alloc &)    // D006: original catch (CException *e), called e->vtable[0] (dropped)
    {
        BillingDBErrorPrintf("%s\r\n", szQuery);
        nResult = -1;
    }

    if (pConn)
    {
        if (pConn->State)
            pConn->Close();
        pConn.Release();
    }
    CoUninitialize();
    return nResult;
}
