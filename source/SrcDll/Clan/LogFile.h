// LogFile.h - log file writer class (original 0x1000A910..0x1000AED0)
// Layout 0x28 bytes: vtable, +4 open time, +8 expire time, +0x0C handle, +0x10 CRITICAL_SECTION.
#pragma once
#include "ClanDll.h"

class CLogFile
{
public:
    CLogFile();                                        // 0x1000A910
    virtual ~CLogFile();                               // 0x1000AB10
    BOOL  Open(const char *pszName);                   // 0x1000AED0
    BOOL  Close();                                     // 0x1000A940
    bool  IsOpen();                                    // 0x1000A990 (closes file if expired)
    DWORD Write(LPCVOID lpBuffer, DWORD nNumberOfBytesToWrite); // 0x1000A9D0

private:
    time_t           m_tOpen;    // +0x04
    time_t           m_tExpire;  // +0x08
    HANDLE           m_hFile;    // +0x0C
    CRITICAL_SECTION m_cs;       // +0x10
};

// Append '\\' to path if missing (ignoring trailing whitespace). 0x1000AE50
void AddBackslash(CString *pstrPath);

// Seven global log objects, spaced 0x28 apart. Named in the same order as Database.dll;
// Clan.dll uses only g_DefaultLog, g_LogError, g_BillingDBErrorLog, and g_GameManagementErrorLog.
extern CLogFile g_DefaultLog;              // 0x10016AFC
extern CLogFile g_Log;                     // 0x10016B24 (UNCERTAIN: name, unused)
extern CLogFile g_LogError;                // 0x10016B4C (UNCERTAIN: name; xxxPrint opens this by mistake)
extern CLogFile g_BillingDBLog;            // 0x10016B74 (UNCERTAIN: name, unused)
extern CLogFile g_BillingDBErrorLog;       // 0x10016B9C
extern CLogFile g_GameManagementLog;       // 0x10016BC4 (UNCERTAIN: name, unused)
extern CLogFile g_GameManagementErrorLog;  // 0x10016BEC
