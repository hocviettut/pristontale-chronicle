// LogItem.h - item log packet structs passed by the game server into Database.dll LogITEM* exports.
// Merged from K4, K5, K7 (005-03): three agents independently derived identical layouts from disassembly.
//
// 008-01 (D015): structs moved to source/Shared/DllAbi.h, shared with World.exe (DllServer.h).
// Layout unchanged: UserID +04 (32 bytes), CharName +24 (24 bytes), IP +3C, Flag +40;
// static_assert offsetof / sizeof checks live in DllAbi.h.
// LOGITEM* typedefs remain so K4, K5, K7 stay untouched and std::is_same in AbiCheck.cpp holds.
#pragma once

#include "../../Shared/DllAbi.h"

typedef _LogITEM      LOGITEM_ENTRY;   // ItemCode, ItemINo, ItemINo_1
typedef LogITEM       LOGITEM;         // LogITEMRecord, LogITEMRecord_old, LogITEMRecord2
typedef LogGiftITEM   LOGGIFTITEM;     // LogITEMPostRecord
typedef LogITEM_TRADE LOGITEM_TRADE;   // LogITEMTradeRecord, LogITEMTradeRecord_old, LogITEMTradeRecord2
