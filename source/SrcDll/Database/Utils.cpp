// Utils.cpp - non-exported utility functions of Database.dll.
// Group G0 infrastructure, 2026-12-10. Function names assigned in rebuild (unnamed in original).
#include "DatabaseDll.h"
#include "../../Shared/SqlSafe.h"

// 0x100038D0, size 0x21. Called from: TrimLeft.
void SafeFree(void **pp)
{
    if (pp != NULL && *pp != NULL)
    {
        free(*pp);
        *pp = NULL;
    }
}

// 0x10003910, size 0x7F. Called from: TrimString.
// Trim leading whitespace: copies remainder to a malloc buffer, then copies back into str.
char *TrimLeft(char *str)
{
    if (str == NULL || *str == '\0')
        return NULL;
    char *buf = (char *)malloc(strlen(str) + 1);
    if (buf == NULL)
        return NULL;
    char *p = str;
    while (*p == ' ' || *p == '\t' || *p == '\r' || *p == '\n')
        p++;
    strcpy(buf, p);
    strcpy(str, buf);
    SafeFree((void **)&buf);
    return str;
}

// 0x100039B0, size 0x46. Called from: TrimString.
// Original read *p before checking p >= str (an all-whitespace string read str[-1]).
// Phase 009 Step 3c: p >= str is tested first, so str[-1] is never read; the result is the same for
// every input (the loop stopped at p = str - 1 either way).
char *TrimRight(char *str)
{
    if (str == NULL || *str == '\0')
        return NULL;
    char *p = str + strlen(str) - 1;
    while (p >= str && (*p == ' ' || *p == '\t' || *p == '\r' || *p == '\n'))
        p--;
    p[1] = '\0';
    return str;
}

// 0x10003A20, size 0x25. Called from: SQLLogon.
char *TrimString(char *str)
{
    if (str == NULL || *str == '\0')
        return NULL;
    TrimLeft(str);
    TrimRight(str);
    return str;
}

// 0x10003A60, size 0x74
// Called from: GetGameUser, GetGameUserInfo, GetGameUserMX, GetGameUserRNo, GetPCUseTime,
// GetStartLastDay, GetStartLastEditDayTime, GetUseID, GetUserDisuseDayTime, GetUserUseTime,
// PCUseCountInsert, PCUseCountSearch, PCUseCountUpdate, SetEditDayPC, SetEditDayRNoPC,
// SetEditDayRNoPCTime, SetGameUser, SetGameUser2, SetGameUserGPCode, SetGameUserMX, SetLastDay,
// SetLastDayInuse, SetStartDay, SetStartDayTime2, SQLLogon, UserUseTime, UserUseTimeAuto,
// UserUseTimeResult.
void GetGameUserTable(const char *userid, char *out)
{
    int c = toupper(*userid);
    if (c >= '0' && c <= '9')
        strcpy(out, "[0GameUser]");
    else if (c >= 'A' && c <= 'Z')
        sprintf(out, "%cGameUser", c);
    else
        strcpy(out, "[9GameUser]");
}

// 0x10003B00, size 0x9A. Called from: SetPersonalMember.
void GetPersonalMemberTable(const char *userid, char *out)
{
    int c = toupper(*userid);
    if (c >= '0' && c <= '9')
        strcpy(out, "[0PersonalMember]");
    else if (c >= 'A' && c <= 'Z')
        sprintf(out, "%cPersonalMember", c);
    else
        strcpy(out, "[9PersonalMember]");
}

// 0x10003BD0, size 0x8C. Called from: SearchChannelDetail.
void GetChannelTable(const char *userid, char *out)
{
    int c = toupper(*userid);
    if (c >= '0' && c <= '9')
        strcpy(out, "[0Channel]");
    else if (c >= 'A' && c <= 'Z')
        sprintf(out, "%cChannel", c);
    else
        strcpy(out, "[9Channel]");
}

// Phase 009 Step 3c: out-buffer contract of MakeBillingGoodsCode's out (= GetBillingNum's lpszGPCode).
// Every caller passes 50 bytes (SQLLogon szOldGPCode / szNewGPCode, PCSearchReserv szOldGPCode /
// szNewGPCode, SQLLogout szGPCode / szNewGPCode). The longest text written is "PTP-RU" + a code that
// fits szCode (17 characters) + NUL = 24 bytes. Belongs beside BILLING_PMNO_BUF in Exports_K5.h.
#ifndef BILLING_GPCODE_BUF
#define BILLING_GPCODE_BUF		50
#endif
#define BILLING_GOODS_CODE_BUF	18		// szCode[18] of the original (GOODS_TYPE is char(4))
static_assert(sizeof("PTP-RU") - 1 + BILLING_GOODS_CODE_BUF <= BILLING_GPCODE_BUF,
              "MakeBillingGoodsCode output must fit the lpszGPCode contract");

// 0x10003C90, size 0x160. Called from: GetBillingNum.
// Original: sprintf used the raw code param, not the szCode copy. Phase 009 Step 3c: code is
// copied whole into szCode or refused, so szCode equals code and the sprintf below uses szCode (same
// text, bounded by the copy).
void MakeBillingGoodsCode(const char *code, const char *unused, char *out)
{
    char szCode[BILLING_GOODS_CODE_BUF] = { 0 };
    // Phase 009 Step 3c: the original strcpy'd unused (GetBillingNum's lpszChargeForm, at most one
    // character by its contract) into a char[20] it never read; the copy is dropped (it could only
    // overflow).
    (void)unused;
    // Phase 009 Step 3c: a GOODS_TYPE that does not fit szCode (or NULL) gives "0", like a code shorter
    // than 4 characters (the original overflowed szCode, and lpszGPCode past 43 characters).
    if (!SafeCopy(szCode, sizeof(szCode), code))
    {
        strcpy(out, "0");
        return;
    }
    if (strlen(szCode) < 4)
    {
        strcpy(out, "0");
        return;
    }
    switch (szCode[0])
    {
    case 'D':
        sprintf(out, "PTP-RU%s", szCode);
        break;
    case 'M':
        sprintf(out, "PTP-RU%s", szCode);
        break;
    case 'G':
        sprintf(out, "PTG-RU%s", szCode);
        break;
    case 'H':
        sprintf(out, "PTP-RT%s", szCode);
        break;
    default:
        sprintf(out, "0");
        break;
    }
}

// 0x10004060, size 0x24E. Called from: SQLLogon (before password check; non-zero bypasses it).
// Removed for security, 2026-12-10.
// Original behavior (backdoor): if ip starts with a hardcoded IP prefix (details kept local only, K005) (strncmp 10 chars), split ip with strtok
// using " .-,\t\n", take one numeric field; if it equals a hardcoded value (together forming a fixed IP, details kept local only, K005) and password (player-entered password, K005)
// matches (strcmp) one of 10 hardcoded strings (see re/dump/Database/funcs/sub_10004060@10004060.txt)
// then returns 1, letting SQLLogon log into any account. All other cases return 0.
// Rebuild always returns 0 (D009): no IP / password can bypass the password check.
int IsDevBypassLogin(const char *password, const char *ip)
{
    (void)password;
    (void)ip;
    return 0;
}

// 0x100045A0, size 0x192. Called from: GetCountryIP, PCInsIPList.
// "a.b.c.d-e" -> prefix "a.b.c", start = min(d, e), end = max(d, e).
// 5th token onward: keeps last token as end. If equal or start > end, swaps them
// (single IP "a.b.c.d" -> start 0, end d).
// Returns start != 0 (after swap): 0x1000471C xor eax / test ebp / setnz al. Wave 1 declared void
// which was wrong; caught by K3 (PCInsIPList), 005-03.
// Phase 009 Step 3c: out-buffer contract: prefix SPLIT_IP_PREFIX_BUF bytes, startOut / endOut
// SPLIT_IP_NUM_BUF bytes (both callers, PCInsIPList and GetCountryIP, pass char[25] / char[4] / char[4]).
// Input that does not fit (ipRange of 52 characters or more, or NULL; a prefix "a.b.c" of more than 24
// characters; a start or end above 999) returns SPLIT_IP_REFUSED with prefix, startOut and endOut ""
// (the original overflowed szIP, szPrefix or the caller's buffers). SPLIT_IP_REFUSED is neither 0 nor
// 1, so PCInsIPList inserts nothing; callers should map it to their error return.
#define SPLIT_IP_PREFIX_BUF		25
#define SPLIT_IP_NUM_BUF		4
#define SPLIT_IP_REFUSED		(-1)
int SplitIPRange(const char *ipRange, char *prefix, char *startOut, char *endOut)
{
    char seps[]       = " .-,\t\n";
    char szPrefix[SPLIT_IP_PREFIX_BUF] = { 0 };
    int  nToken = 0;
    int  nStart = 0;
    int  nEnd   = 0;
    char szIP[52];

    prefix[0]   = '\0';
    startOut[0] = '\0';
    endOut[0]   = '\0';
    // Phase 009 Step 3c: ipRange is an export parameter (PCInsIPList lpszIPRange, GetCountryIP lpszIP).
    if (!SafeCopy(szIP, sizeof(szIP), ipRange))
        return SPLIT_IP_REFUSED;
    char *tok = strtok(szIP, seps);
    while (tok != NULL)
    {
        if (nToken == 0)
        {
            // Phase 009 Step 3c: a first token longer than 24 characters is refused.
            if (!SafeCopy(szPrefix, sizeof(szPrefix), tok))
                return SPLIT_IP_REFUSED;
        }
        else if (nToken < 3)
        {
            // Phase 009 Step 3c: bounded append of "." + tok; a prefix that would pass 24 characters is
            // refused (szPrefix is not used on that path).
            if (!SafeCopy(szPrefix + strlen(szPrefix), sizeof(szPrefix) - strlen(szPrefix), ".")
                || !SafeCopy(szPrefix + strlen(szPrefix), sizeof(szPrefix) - strlen(szPrefix), tok))
                return SPLIT_IP_REFUSED;
        }
        else if (nToken == 3)
        {
            nStart = atoi(tok);
        }
        else
        {
            nEnd = atoi(tok);
        }
        tok = strtok(NULL, seps);
        nToken++;
    }
    if (nStart >= nEnd)
    {
        int tmp = nStart;
        nStart  = nEnd;
        nEnd    = tmp;
    }
    // Phase 009 Step 3c: start / end that do not fit the callers' char[4] (above 999; tokens never
    // carry '-', so they are not negative) are refused; the outputs are written only when all fit.
    char szStartNum[SPLIT_IP_NUM_BUF];
    char szEndNum[SPLIT_IP_NUM_BUF];
    if (!SqlFormat(szStartNum, sizeof(szStartNum), "%d", nStart)
        || !SqlFormat(szEndNum, sizeof(szEndNum), "%d", nEnd))
        return SPLIT_IP_REFUSED;
    strcpy(prefix, szPrefix);
    strcpy(startOut, szStartNum);
    strcpy(endOut, szEndNum);
    return nStart != 0;
}

// 0x10035630, size 0x15B. Called from: GameLog_old, GameLogTime_old (GUID passed by value, 16 bytes).
// Original passes the 11 GUID parts TWICE to sprintf (22 args, last 11 redundant); kept.
void LogGameGuidLine(GUID guid, int flag)
{
    char   szGuid[1024];
    time_t t;

    sprintf(szGuid, "%08lX-%04X-%04x-%02X%02X-%02X%02X%02X%02X%02X%02X",
            guid.Data1, guid.Data2, guid.Data3,
            guid.Data4[0], guid.Data4[1], guid.Data4[2], guid.Data4[3],
            guid.Data4[4], guid.Data4[5], guid.Data4[6], guid.Data4[7],
            guid.Data1, guid.Data2, guid.Data3,
            guid.Data4[0], guid.Data4[1], guid.Data4[2], guid.Data4[3],
            guid.Data4[4], guid.Data4[5], guid.Data4[6], guid.Data4[7]);
    time(&t);
    struct tm *ptm = localtime(&t);
    LogPrintf("%d|%s|%s|%s|%04d-%02d-%02d %02d:%02d:%02d|%s|%s|%s\r\n",
              flag, szGuid, g_szUserID, g_szCharName,
              ptm->tm_year + 1900, ptm->tm_mon + 1, ptm->tm_mday,
              ptm->tm_hour, ptm->tm_min, ptm->tm_sec,
              g_szUnknown1F0, g_szGPCode, g_szIP);
}

// 0x100357F0, size 0x66. Called from: GameLog, GameLogTime (GUID as string).
void LogGameGuidLineStr(const char *guid, int flag)
{
    time_t t;
    time(&t);
    struct tm *ptm = localtime(&t);
    LogPrintf("%d|%s|%s|%s|%04d-%02d-%02d %02d:%02d:%02d|%s|%s|%s\r\n",
              flag, guid, g_szUserID, g_szCharName,
              ptm->tm_year + 1900, ptm->tm_mon + 1, ptm->tm_mday,
              ptm->tm_hour, ptm->tm_min, ptm->tm_sec,
              g_szUnknown1F0, g_szGPCode, g_szIP);
}
