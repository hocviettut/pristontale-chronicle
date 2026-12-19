// LogFile.cpp - CLogFile class, logging functions, and FormatAlloc of Clan.dll
#include "LogFile.h"

// ---------------------------------------------------------------------------
// Seven global log objects. Dump has six constructors 0x1000FD60..0x1000FE50 (constructing
// 0x10016B24..0x10016BEC, registered with atexit to destroy). UNCERTAIN: constructor of 0x10016AFC
// is missing from the dump; assumed to construct the same type.
// ---------------------------------------------------------------------------
CLogFile g_DefaultLog;              // 0x10016AFC
CLogFile g_Log;                     // 0x10016B24
CLogFile g_LogError;                // 0x10016B4C
CLogFile g_BillingDBLog;            // 0x10016B74
CLogFile g_BillingDBErrorLog;       // 0x10016B9C
CLogFile g_GameManagementLog;       // 0x10016BC4
CLogFile g_GameManagementErrorLog;  // 0x10016BEC

// 0x1000A910, size 0x1E
CLogFile::CLogFile()
{
    m_hFile = INVALID_HANDLE_VALUE;
    InitializeCriticalSection(&m_cs);
}

// 0x1000AB10, size 0x1A
CLogFile::~CLogFile()
{
    Close();
    DeleteCriticalSection(&m_cs);
}

// 0x1000A940, size 0x33
BOOL CLogFile::Close()
{
    EnterCriticalSection(&m_cs);
    if (m_hFile != INVALID_HANDLE_VALUE)
    {
        CloseHandle(m_hFile);
        m_hFile = INVALID_HANDLE_VALUE;
    }
    LeaveCriticalSection(&m_cs);
    return TRUE;
}

// 0x1000A990, size 0x2A
// If open and expired (crossed into a new day), close and report not open.
bool CLogFile::IsOpen()
{
    if (m_hFile == INVALID_HANDLE_VALUE)
        return false;
    if (m_tExpire < time(NULL))
    {
        Close();
        return false;
    }
    return true;
}

// 0x1000A9D0, size 0x53
DWORD CLogFile::Write(LPCVOID lpBuffer, DWORD nNumberOfBytesToWrite)
{
    EnterCriticalSection(&m_cs);
    DWORD dwWritten = 0;
    SetFilePointer(m_hFile, 0, NULL, FILE_END);
    WriteFile(m_hFile, lpBuffer, nNumberOfBytesToWrite, &dwWritten, NULL);
    LeaveCriticalSection(&m_cs);
    return dwWritten;
}

// 0x1000AE50, size 0x56
// Scan from end: stop on '\\'; skip trailing spaces; otherwise append "\\".
// Trailing spaces are not trimmed.
void AddBackslash(CString *pstrPath)
{
    int i = pstrPath->GetLength() - 1;
    if (i > 0)
    {
        for (;;)
        {
            char c = pstrPath->GetString()[i];
            if (c == '\\')
                return;
            if (c != ' ' && c != '\t' && c != '\r' && c != '\n' && c != '\b' && c != '\f')
                break;
            if (--i <= 0)
                break;
        }
    }
    *pstrPath += "\\";
}

// 0x1000AED0, size 0x255
// Open (or create) "<LogPath>\<pszName><YYYYMMDD>.log" for appending.
BOOL CLogFile::Open(const char *pszName)
{
    EnterCriticalSection(&m_cs);
    CString strPath;
    CString strDate;
    CString strTime;
    BOOL bRet;

    if (m_hFile != INVALID_HANDLE_VALUE)
    {
        bRet = FALSE;
    }
    else
    {
        time_t tNow;
        time(&tNow);
        struct tm *ptm = localtime(&tNow);
        strDate.Format("%04d%02d%02d", ptm->tm_year + 1900, ptm->tm_mon + 1, ptm->tm_mday);
        tNow += 86400;
        strTime.Format("%02d-%02d-%02d %02d:%02d:%02d", ptm->tm_year + 1900, ptm->tm_mon + 1,
                       ptm->tm_mday, ptm->tm_hour, ptm->tm_min, ptm->tm_sec);   // unused afterward

        // UNCERTAIN: original calls mktime((struct tm *)&ptm), passing the pointer variable's address
        // instead of the pointer (original bug, see lea at 0x1000AFCF and 0x1000AFF5). Field
        // tm_year reads m_cs address (~0x1001xxxx) so VC7 mktime always returns -1 and
        // writes nothing. Calling it identically on a v142 stack frame could overwrite 36 stack bytes,
        // so -1 is assigned directly. No observable behavior change: every log function calls Close()
        // after writing; IsOpen() always sees a closed handle. The maintainer decides whether to fix.
        m_tOpen = (time_t)-1;
        ptm = localtime(&tNow);
        ptm->tm_hour = 0;
        ptm->tm_min = 0;
        ptm->tm_sec = 0;
        m_tExpire = (time_t)-1;     // see UNCERTAIN above (original: mktime((struct tm *)&ptm))

        strPath = g_LogPath;
        AddBackslash(&strPath);
        strPath += pszName;         // if pszName is NULL, appends 0 characters
        strPath += strDate;
        strPath += ".log";
        m_hFile = CreateFileA(strPath, GENERIC_WRITE, FILE_SHARE_READ, NULL,
                              OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
        bRet = (m_hFile != INVALID_HANDLE_VALUE);
    }
    LeaveCriticalSection(&m_cs);
    return bRet;
}

// ---------------------------------------------------------------------------
// 0x10002460, size 0x37F
// Format into a newly allocated buffer (new[]); caller must delete[]. Original estimates
// length by scanning the format string like old MFC CString::FormatV then calls vsprintf,
// returning NULL if vsprintf exceeds the estimate. Original returns NULL on:
//   - types e, f, g (floats: absent from jump table, hit default branch);
//   - any conversion specifier other than c C s S d i o u x X p n (prefixes h l F L N I64 accepted);
//   - negative width or precision passed via '*'.
// INTENTIONAL DEVIATION: estimation is replaced with _vscprintf (exact length), so the
// cases above still format instead of returning NULL. Callers in Clan.dll do not use
// those specifiers.
// ---------------------------------------------------------------------------
char *FormatAlloc(const char *fmt, va_list args)
{
    if (fmt == NULL || *fmt == '\0')
        return NULL;

    int nLen = _vscprintf(fmt, args);
    if (nLen < 0)
        return NULL;

    char *pszBuf = new char[nLen + 1];
    if (vsprintf(pszBuf, fmt, args) > nLen)
    {
        delete[] pszBuf;
        return NULL;
    }
    return pszBuf;
}

// ---------------------------------------------------------------------------
// Printf-style log helper: writes "hhmmss|" then formatted string. Retries nMaxTry times,
// Sleep(100) on failure. DefaultLogPrintf, BillingDBErrorPrintf try 2 times (cmp esi, 2 at
// 0x1000434E, 0x1000464E); GameManagementErrorPrintf tries 5 times (cmp esi, 5 at 0x1000494E).
// ---------------------------------------------------------------------------
static void LogPrintfV(CLogFile &log, const char *pszName, int nMaxTry, const char *fmt, va_list args)
{
    char *pszMsg = FormatAlloc(fmt, args);
    if (pszMsg == NULL)
        return;

    time_t tNow;
    time(&tNow);
    struct tm *ptm = localtime(&tNow);
    CString strHead;
    strHead.Format("%02d%02d%02d|", ptm->tm_hour, ptm->tm_min, ptm->tm_sec);

    int nTry = 0;
    for (;;)
    {
        if (log.IsOpen() || log.Open(pszName) == TRUE)
        {
            log.Write((LPCSTR)strHead, strHead.GetLength());
            log.Write(pszMsg, (DWORD)strlen(pszMsg));
            break;
        }
        Sleep(100);
        if (++nTry >= nMaxTry)
            break;
    }
    delete[] pszMsg;
    log.Close();
}

// 0x10004290, size 0x155. Filename prefix is empty string (0x100132B3): "<LogPath>\YYYYMMDD.log".
void DefaultLogPrintf(const char *fmt, ...)
{
    va_list args;
    va_start(args, fmt);
    LogPrintfV(g_DefaultLog, "", 2, fmt, args);
    va_end(args);
}

// 0x10004590, size 0x155
void BillingDBErrorPrintf(const char *fmt, ...)
{
    va_list args;
    va_start(args, fmt);
    LogPrintfV(g_BillingDBErrorLog, "BillingDBError", 2, fmt, args);
    va_end(args);
}

// 0x10004890, size 0x155
void GameManagementErrorPrintf(const char *fmt, ...)
{
    va_list args;
    va_start(args, fmt);
    LogPrintfV(g_GameManagementErrorLog, "GameManagementError", 5, fmt, args);
    va_end(args);
}

// ---------------------------------------------------------------------------
// Single-string log helper: writes "hhmmss|<str>\r\n". Retries nMaxTry times, Sleep(100) on failure.
// BillingDBErrorPrint tries 2 times (cmp esi, 2 at 0x100044FB); GameManagementErrorPrint tries
// 5 times (cmp esi, 5 at 0x100047FB).
// ORIGINAL-BUG (fixed in 009-S4-8): IsOpen/Write/Close used the function's object, but Open was called
// on g_LogError (0x10016B4C). Result: the log line is not written (the right object's handle
// stays closed), the first call leaves g_LogError open forever (Clan.dll never calls IsOpen on
// g_LogError), and later Open calls return FALSE so the function waits nMaxTry x 100 ms. No export
// in Clan.dll calls these two functions.
// ---------------------------------------------------------------------------
static void LogPrintLine(CLogFile &log, const char *pszName, int nMaxTry, const char *str)
{
    time_t tNow;
    time(&tNow);
    struct tm *ptm = localtime(&tNow);
    CString strLine;
    strLine.Format("%02d%02d%02d|%s\r\n", ptm->tm_hour, ptm->tm_min, ptm->tm_sec, str);

    int nTry = 0;
    for (;;)
    {
        // Phase 009 Step 4 (009-S4-8, D008): the original opened g_LogError here (ORIGINAL-BUG above); now the
        // function's own log object, as Database.dll's fixed pair. No export of Clan.dll reaches this.
        if (log.IsOpen() || log.Open(pszName) == TRUE)
        {
            log.Write((LPCSTR)strLine, strLine.GetLength());
            break;
        }
        Sleep(100);
        if (++nTry >= nMaxTry)
            break;
    }
    log.Close();
}

// 0x10004450, size 0xFF
void BillingDBErrorPrint(const char *str)
{
    LogPrintLine(g_BillingDBErrorLog, "BillingDBError", 2, str);
}

// 0x10004750, size 0xFF
void GameManagementErrorPrint(const char *str)
{
    LogPrintLine(g_GameManagementErrorLog, "GameManagementError", 5, str);
}
