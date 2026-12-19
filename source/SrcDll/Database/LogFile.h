// LogFile.h - log writer class for Database.dll (unnamed in original; named CLogFile).
// Group G0 infrastructure, 2026-12-10. Clan.dll has an identical class (0x1000A910...).
// 40-byte (0x28) layout matching original: vtable, 2 time_t, HANDLE, CRITICAL_SECTION.
#pragma once
#include "DatabaseDll.h"

class CLogFile
{
public:
    CLogFile();                                   // 0x10001D80
    virtual ~CLogFile();                          // 0x10002300; 0x10002490 = deleting dtor (vtable 0x1004F01C)

    BOOL  Open(const char *name);                 // 0x10002A80
    BOOL  Close();                                // 0x10001DB0, always returns 1
    bool  IsOpen();                               // 0x10001E00 (closes file if expired)
    DWORD Write(LPCVOID buffer, DWORD size);      // 0x10001E40

protected:
    time_t           m_tOpenTime;                 // +4  (original: always -1, see Open)
    time_t           m_tExpireTime;               // +8  (original: always -1, see Open)
    HANDLE           m_hFile;                     // +0C
    CRITICAL_SECTION m_cs;                        // +10
};

// Global log objects (each writes <LogPath>\<name><YYYYMMDD>.log).
extern CLogFile g_DefaultLog;                // 0x1006067C  prefix ""
extern CLogFile g_Log;                       // 0x100606A4  "Log"
extern CLogFile g_LogError;                  // 0x100606CC  "LogError"
extern CLogFile g_BillingDBLog;              // 0x100606F4  "BillingDB"
extern CLogFile g_BillingDBErrorLog;         // 0x1006071C  "BillingDBError"
extern CLogFile g_GameManagementLog;         // 0x10060744  "GameManagement"
extern CLogFile g_GameManagementErrorLog;    // 0x1006076C  "GameManagementError"
