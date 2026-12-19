// Globals.cpp - global variables of Clan.dll. Addresses refer to original binary.
// D014 (007-01), INTENTIONALLY DIFFERS FROM ORIGINAL: DB config globals have no built-in defaults;
// LoadDbConfig (Config.cpp) fills them from database.conf.
#include "ClanDll.h"

int  g_nCommandTimeout = 2;                          // 0x1001665C
char g_szClanDBIP[DB_STR_LEN];                       // 0x10016660
char g_szClanDBID[DB_STR_LEN];                       // 0x100166E0
char g_szClanDBPWD[DB_STR_LEN];                      // 0x10016760
// UNCERTAIN: ClanDBName size (following variable in .data unknown), using 128 like the three above.
char g_szClanDBName[DB_STR_LEN];                     // 0x100167E0

// UNCERTAIN: size 100 inferred from 0x10016A98..0x10016AFC span (first log object).
char    g_szServerName[SERVER_NAME_LEN];             // 0x10016A98
CString g_LogPath;                                   // 0x10016C90 (init at 0x1000FE80; set by LoadDbConfig, D014)

// ---------------------------------------------------------------------------
// 0x10002950, size 0x7E
// Encode first 2 bytes of src into 3 printable chars (+33 each), dst[3] = 0.
// Returns dst (mov eax, esi at 0x100029A8); returns NULL if dst/src NULL or src empty
// (xor eax, eax at 0x100029BF). Unreferenced by any export.
// ---------------------------------------------------------------------------
char *EncodeShort(char *dst, const char *src)
{
    if (dst == NULL || src == NULL)
        return NULL;
    unsigned char b0 = (unsigned char)src[0];
    if (b0 == 0)
        return NULL;
    unsigned char b1 = (unsigned char)src[1];
    dst[0] = (char)((b0 >> 2) + 33);
    dst[2] = (char)((b1 & 0x1F) + 33);
    dst[1] = (char)((((b0 & 3) << 3) | (b1 >> 5)) + 33);
    dst[3] = 0;
    return dst;
}

// ---------------------------------------------------------------------------
// 0x10002AD0, size 0x86
// Decode 3 chars from EncodeShort back to 2 bytes, dst[2] = 0.
// Returns dst (mov eax, esi at 0x10002B2F); returns NULL if dst/src NULL or src empty
// (xor eax, eax at 0x10002B47). Unreferenced by any export.
// ---------------------------------------------------------------------------
char *DecodeShort(char *dst, const char *src)
{
    if (dst == NULL || src == NULL || src[0] == 0)
        return NULL;
    unsigned char c1 = (unsigned char)src[1];
    unsigned char c0 = (unsigned char)(4 * ((src[0] + 31) & 0x3F));
    unsigned char c2 = (unsigned char)src[2];
    dst[2] = 0;
    dst[1] = (char)((32 * ((c1 - 1) & 7)) | ((c2 - 1) & 0x1F));
    dst[0] = (char)(c0 | (((c1 - 1) >> 3) & 3));
    return dst;
}
