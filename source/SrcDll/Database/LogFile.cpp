// LogFile.cpp - log writer class, 7 global log objects, and 14 xxxPrint / xxxPrintf functions.
// Group G0 infrastructure, 2026-12-10. Reconstructed from 0x10001D80-0x10002CD5, 0x10004A40, 0x10006900-0x10007D95.
// Original uses MFC70 CString; ATL CString (<atlstr.h>) is used here with identical behavior.
#include "LogFile.h"

// ---------------------------------------------------------------------------
// Global log objects (ctors/dtors run at DLL load/unload as in original).
// ---------------------------------------------------------------------------
CLogFile g_DefaultLog;               // 0x1006067C
CLogFile g_Log;                      // 0x100606A4
CLogFile g_LogError;                 // 0x100606CC
CLogFile g_BillingDBLog;             // 0x100606F4
CLogFile g_BillingDBErrorLog;        // 0x1006071C
CLogFile g_GameManagementLog;        // 0x10060744
CLogFile g_GameManagementErrorLog;   // 0x1006076C

// 0x10001D80, size 0x1E
// Original only sets handle; m_tOpenTime / m_tExpireTime uninitialized (zero-init as globals).
CLogFile::CLogFile()
{
    m_hFile = INVALID_HANDLE_VALUE;
    InitializeCriticalSection(&m_cs);
}

// 0x10002300, size 0x1A (thunk 0x10001596): sets vtable 0x1004F01C, Close() at 0x10002309,
// DeleteCriticalSection at 0x10002312. 0x10002490 (thunk 0x10001438, vtable slot 0) is
// the deleting wrapper (scalar deleting destructor) around this function.
CLogFile::~CLogFile()
{
    Close();
    DeleteCriticalSection(&m_cs);
}

// 0x10001DB0, size 0x33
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

// 0x10001E00, size 0x2A
// If file is open and expired (crossed into a new day), close it and return false.
bool CLogFile::IsOpen()
{
    if (m_hFile == INVALID_HANDLE_VALUE)
        return false;
    if (m_tExpireTime < time(NULL))
    {
        Close();
        return false;
    }
    return true;
}

// 0x10001E40, size 0x53
DWORD CLogFile::Write(LPCVOID buffer, DWORD size)
{
    EnterCriticalSection(&m_cs);
    DWORD dwWritten = 0;
    SetFilePointer(m_hFile, 0, NULL, FILE_END);
    WriteFile(m_hFile, buffer, size, &dwWritten, NULL);
    LeaveCriticalSection(&m_cs);
    return dwWritten;
}

// 0x10002A00, size 0x56
// Append '\\' to path if last non-space char is not already '\\'.
// Preserves original scan: strings of length <= 1 always append.
static void AddTrailingBackslash(CString &path)
{
    int i = path.GetLength() - 1;
    if (i <= 0)
    {
        path += "\\";
        return;
    }
    for (;;)
    {
        char ch = path.GetString()[i];
        if (ch == '\\')
            return;
        if ((ch == ' ' || ch == '\t' || ch == '\r' || ch == '\n' || ch == '\b' || ch == '\f') && --i > 0)
            continue;
        path += "\\";
        return;
    }
}

// 0x10002A80, size 0x255
// Open (or create) <g_LogPath>\<name><YYYYMMDD>.log for append with read sharing.
BOOL CLogFile::Open(const char *name)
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
        time_t t;
        time(&t);
        struct tm *ptm = localtime(&t);
        strDate.Format("%04d%02d%02d", ptm->tm_year + 1900, ptm->tm_mon + 1, ptm->tm_mday);
        t += 86400;   // tomorrow
        // strTime is formatted but unused (as in original).
        strTime.Format("%02d-%02d-%02d %02d:%02d:%02d", ptm->tm_year + 1900, ptm->tm_mon + 1,
                       ptm->tm_mday, ptm->tm_hour, ptm->tm_min, ptm->tm_sec);

        // Original bug: both mktime calls receive the ADDRESS of pointer variable ptm (lea [esp+..]),
        // not ptm. mktime (msvcr70) reads tm_year at the stack slot holding &m_cs (very large
        // > 139) and immediately returns -1 without writing. Thus m_tOpenTime = m_tExpireTime = -1 always,
        // IsOpen() always treats the file as expired: each log line opens, writes, and closes the file.
        // Rebuild assigns -1 directly instead of calling mktime on garbage (stack-layout dependent).
        // UNCERTAIN: based on VC7 CRT mktime code (checks tm_year first).
        m_tOpenTime = (time_t)-1;               // original: mktime((struct tm *)&ptm)
        ptm = localtime(&t);
        ptm->tm_hour = 0;
        ptm->tm_min  = 0;
        ptm->tm_sec  = 0;
        m_tExpireTime = (time_t)-1;             // original: mktime((struct tm *)&ptm), intended to be 00:00 tomorrow

        strPath = g_LogPath;
        AddTrailingBackslash(strPath);
        strPath += name;                        // if name == NULL, appends nothing (original: length 0)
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
// 0x10004A40, size 0x37F - format into an allocated buffer.
// Original: estimates max length like MFC CString::FormatV (walks via _mbsinc, supports
// c C s S d i o u x X p n, prefixes h l F L N I64), then operator new(len+1) and vsprintf;
// if vsprintf exceeds the estimate, deletes and returns NULL. Original returns NULL on:
//   - types e, f, g (floats: absent from jump table, hit default branch);
//   - any conversion specifier other than c C s S d i o u x X p n;
//   - negative width or precision passed via '*'.
// INTENTIONAL DEVIATION: rebuild uses _vscprintf instead of counting, so the cases above
// still format instead of returning NULL. Callers in the DLL do not use those specifiers.
// ---------------------------------------------------------------------------
char *FormatStringAlloc(const char *fmt, va_list args)
{
    if (fmt == NULL || *fmt == '\0')
        return NULL;
    int nLen = _vscprintf(fmt, args);
    if (nLen < 0)
        return NULL;
    char *buf = (char *)operator new(nLen + 1);
    if (vsprintf(buf, fmt, args) > nLen)
    {
        operator delete(buf);
        return NULL;
    }
    return buf;
}

// ---------------------------------------------------------------------------
// Shared body of 7 xxxPrint functions (each original ~0xFF bytes, identical code).
// openLog: object on which Open() is called; normally log itself. See BillingDBErrorPrint.
// ---------------------------------------------------------------------------
static void LogPrintTo(CLogFile &log, CLogFile &openLog, const char *name, const char *str)
{
    time_t t;
    time(&t);
    struct tm *ptm = localtime(&t);
    CString strLine;
    strLine.Format("%02d%02d%02d|%s\r\n", ptm->tm_hour, ptm->tm_min, ptm->tm_sec, str);

    for (int i = 0; i < 5; i++)
    {
        if (log.IsOpen() || openLog.Open(name) == TRUE)
        {
            log.Write(strLine.GetString(), strLine.GetLength());
            break;
        }
        Sleep(100);
    }
    log.Close();
}

// Shared body of 7 xxxPrintf functions (each original ~0x155 bytes).
// Invalid or empty format result: writes nothing, not even the timestamp prefix.
static void LogPrintfTo(CLogFile &log, const char *name, const char *fmt, va_list args)
{
    char *msg = FormatStringAlloc(fmt, args);
    if (msg == NULL)
        return;

    time_t t;
    time(&t);
    struct tm *ptm = localtime(&t);
    CString strTime;
    strTime.Format("%02d%02d%02d|", ptm->tm_hour, ptm->tm_min, ptm->tm_sec);

    for (int i = 0; i < 5; i++)
    {
        if (log.IsOpen() || log.Open(name) == TRUE)
        {
            log.Write(strTime.GetString(), strTime.GetLength());
            log.Write(msg, (DWORD)strlen(msg));
            break;
        }
        Sleep(100);
    }
    operator delete(msg);
    log.Close();
}

// 0x10006900, size 0xFF. Empty filename prefix: <LogPath>\<YYYYMMDD>.log
void DefaultLogPrint(const char *str)
{
    LogPrintTo(g_DefaultLog, g_DefaultLog, "", str);
}

// 0x10006A40, size 0x155
void DefaultLogPrintf(const char *fmt, ...)
{
    va_list args;
    va_start(args, fmt);
    LogPrintfTo(g_DefaultLog, "", fmt, args);
    va_end(args);
}

// 0x10006C00, size 0xFF
void LogPrint(const char *str)
{
    LogPrintTo(g_Log, g_Log, "Log", str);
}

// 0x10006D40, size 0x155
void LogPrintf(const char *fmt, ...)
{
    va_list args;
    va_start(args, fmt);
    LogPrintfTo(g_Log, "Log", fmt, args);
    va_end(args);
}

// 0x10006F00, size 0xFF
void LogErrorPrint(const char *str)
{
    LogPrintTo(g_LogError, g_LogError, "LogError", str);
}

// 0x10007040, size 0x155
void LogErrorPrintf(const char *fmt, ...)
{
    va_list args;
    va_start(args, fmt);
    LogPrintfTo(g_LogError, "LogError", fmt, args);
    va_end(args);
}

// 0x10007200, size 0xFF
void BillingDBPrint(const char *str)
{
    LogPrintTo(g_BillingDBLog, g_BillingDBLog, "BillingDB", str);
}

// 0x10007340, size 0x155
void BillingDBPrintf(const char *fmt, ...)
{
    va_list args;
    va_start(args, fmt);
    LogPrintfTo(g_BillingDBLog, "BillingDB", fmt, args);
    va_end(args);
}

// 0x10007500, size 0xFF
// Original bug (kept): Open() called on g_LogError (0x100606CC) with name "BillingDBError",
// while IsOpen/Write/Close run on g_BillingDBErrorLog. Result: g_BillingDBErrorLog never
// opens, WriteFile on INVALID_HANDLE_VALUE fails, log line is lost; g_LogError is left open on
// BillingDBError<date>.log. Subsequent BillingDBErrorPrint / GameManagementErrorPrint calls
// see Open return FALSE (already open) -> wait 5 x 100 ms, until the next LogErrorPrint /
// LogErrorPrintf: that calls IsOpen (0x10001E00) on g_LogError, where m_tExpireTime = -1
// is less than time() (signed jge at 0x10001E19), so it closes and reopens LogError<date>.log.
// LogError lines are not miswritten into BillingDBError / GameManagementError files.
// Phase 009 Step 4 (009-S4-8, D008): Open() now runs on g_BillingDBErrorLog itself, as in the other five
// xxxPrint functions and in BillingDBErrorPrintf; the line reaches BillingDBError<date>.log.
void BillingDBErrorPrint(const char *str)
{
    LogPrintTo(g_BillingDBErrorLog, g_BillingDBErrorLog, "BillingDBError", str);
}

// 0x10007640, size 0x155 (Printf version lacks the bug above)
void BillingDBErrorPrintf(const char *fmt, ...)
{
    va_list args;
    va_start(args, fmt);
    LogPrintfTo(g_BillingDBErrorLog, "BillingDBError", fmt, args);
    va_end(args);
}

// 0x10007800, size 0xFF
void GameManagementPrint(const char *str)
{
    LogPrintTo(g_GameManagementLog, g_GameManagementLog, "GameManagement", str);
}

// 0x10007940, size 0x155
void GameManagementPrintf(const char *fmt, ...)
{
    va_list args;
    va_start(args, fmt);
    LogPrintfTo(g_GameManagementLog, "GameManagement", fmt, args);
    va_end(args);
}

// 0x10007B00, size 0xFF
// Original bug, like BillingDBErrorPrint: Open() called on g_LogError.
// Phase 009 Step 4 (009-S4-8, D008): Open() now runs on g_GameManagementErrorLog itself.
void GameManagementErrorPrint(const char *str)
{
    LogPrintTo(g_GameManagementErrorLog, g_GameManagementErrorLog, "GameManagementError", str);
}

// 0x10007C40, size 0x155
void GameManagementErrorPrintf(const char *fmt, ...)
{
    va_list args;
    va_start(args, fmt);
    LogPrintfTo(g_GameManagementErrorLog, "GameManagementError", fmt, args);
    va_end(args);
}
