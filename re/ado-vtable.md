## _Connection (base Connection15)

| offset | method |
|---|---|
| 0 (0x0) | QueryInterface |
| 4 (0x4) | AddRef |
| 8 (0x8) | Release |
| 12 (0xc) | GetTypeInfoCount |
| 16 (0x10) | GetTypeInfo |
| 20 (0x14) | GetIDsOfNames |
| 24 (0x18) | Invoke |
| 28 (0x1c) | get_Properties |
| 32 (0x20) | get_ConnectionString |
| 36 (0x24) | put_ConnectionString |
| 40 (0x28) | get_CommandTimeout |
| 44 (0x2c) | put_CommandTimeout |
| 48 (0x30) | get_ConnectionTimeout |
| 52 (0x34) | put_ConnectionTimeout |
| 56 (0x38) | get_Version |
| 60 (0x3c) | raw_Close |
| 64 (0x40) | raw_Execute |
| 68 (0x44) | raw_BeginTrans |
| 72 (0x48) | raw_CommitTrans |
| 76 (0x4c) | raw_RollbackTrans |
| 80 (0x50) | raw_Open |
| 84 (0x54) | get_Errors |
| 88 (0x58) | get_DefaultDatabase |
| 92 (0x5c) | put_DefaultDatabase |
| 96 (0x60) | get_IsolationLevel |
| 100 (0x64) | put_IsolationLevel |
| 104 (0x68) | get_Attributes |
| 108 (0x6c) | put_Attributes |
| 112 (0x70) | get_CursorLocation |
| 116 (0x74) | put_CursorLocation |
| 120 (0x78) | get_Mode |
| 124 (0x7c) | put_Mode |
| 128 (0x80) | get_Provider |
| 132 (0x84) | put_Provider |
| 136 (0x88) | get_State |
| 140 (0x8c) | raw_OpenSchema |
| 144 (0x90) | raw_Cancel |

## _Recordset (base Recordset21)

| offset | method |
|---|---|
| 0 (0x0) | QueryInterface |
| 4 (0x4) | AddRef |
| 8 (0x8) | Release |
| 12 (0xc) | GetTypeInfoCount |
| 16 (0x10) | GetTypeInfo |
| 20 (0x14) | GetIDsOfNames |
| 24 (0x18) | Invoke |
| 28 (0x1c) | get_Properties |
| 32 (0x20) | get_AbsolutePosition |
| 36 (0x24) | put_AbsolutePosition |
| 40 (0x28) | putref_ActiveConnection |
| 44 (0x2c) | put_ActiveConnection |
| 48 (0x30) | get_ActiveConnection |
| 52 (0x34) | get_BOF |
| 56 (0x38) | get_Bookmark |
| 60 (0x3c) | put_Bookmark |
| 64 (0x40) | get_CacheSize |
| 68 (0x44) | put_CacheSize |
| 72 (0x48) | get_CursorType |
| 76 (0x4c) | put_CursorType |
| 80 (0x50) | get_EndOfFile |
| 84 (0x54) | get_Fields |
| 88 (0x58) | get_LockType |
| 92 (0x5c) | put_LockType |
| 96 (0x60) | get_MaxRecords |
| 100 (0x64) | put_MaxRecords |
| 104 (0x68) | get_RecordCount |
| 108 (0x6c) | putref_Source |
| 112 (0x70) | put_Source |
| 116 (0x74) | get_Source |
| 120 (0x78) | raw_AddNew |
| 124 (0x7c) | raw_CancelUpdate |
| 128 (0x80) | raw_Close |
| 132 (0x84) | raw_Delete |
| 136 (0x88) | raw_GetRows |
| 140 (0x8c) | raw_Move |
| 144 (0x90) | raw_MoveNext |
| 148 (0x94) | raw_MovePrevious |
| 152 (0x98) | raw_MoveFirst |
| 156 (0x9c) | raw_MoveLast |
| 160 (0xa0) | raw_Open |
| 164 (0xa4) | raw_Requery |
| 168 (0xa8) | raw__xResync |
| 172 (0xac) | raw_Update |
| 176 (0xb0) | get_AbsolutePage |
| 180 (0xb4) | put_AbsolutePage |
| 184 (0xb8) | get_EditMode |
| 188 (0xbc) | get_Filter |
| 192 (0xc0) | put_Filter |
| 196 (0xc4) | get_PageCount |
| 200 (0xc8) | get_PageSize |
| 204 (0xcc) | put_PageSize |
| 208 (0xd0) | get_Sort |
| 212 (0xd4) | put_Sort |
| 216 (0xd8) | get_Status |
| 220 (0xdc) | get_State |
| 224 (0xe0) | raw__xClone |
| 228 (0xe4) | raw_UpdateBatch |
| 232 (0xe8) | raw_CancelBatch |
| 236 (0xec) | get_CursorLocation |
| 240 (0xf0) | put_CursorLocation |
| 244 (0xf4) | raw_NextRecordset |
| 248 (0xf8) | raw_Supports |
| 252 (0xfc) | get_Collect |
| 256 (0x100) | put_Collect |
| 260 (0x104) | get_MarshalOptions |
| 264 (0x108) | put_MarshalOptions |
| 268 (0x10c) | raw_Find |
| 272 (0x110) | raw_Cancel |
| 276 (0x114) | get_DataSource |
| 280 (0x118) | putref_DataSource |
| 284 (0x11c) | raw__xSave |
| 288 (0x120) | get_ActiveCommand |
| 292 (0x124) | put_StayInSync |
| 296 (0x128) | get_StayInSync |
| 300 (0x12c) | raw_GetString |
| 304 (0x130) | get_DataMember |
| 308 (0x134) | put_DataMember |
| 312 (0x138) | raw_CompareBookmarks |
| 316 (0x13c) | raw_Clone |
| 320 (0x140) | raw_Resync |
| 324 (0x144) | raw_Seek |
| 328 (0x148) | put_Index |
| 332 (0x14c) | get_Index |
| 336 (0x150) | raw_Save |

## Fields (base Fields20)

| offset | method |
|---|---|
| 0 (0x0) | QueryInterface |
| 4 (0x4) | AddRef |
| 8 (0x8) | Release |
| 12 (0xc) | GetTypeInfoCount |
| 16 (0x10) | GetTypeInfo |
| 20 (0x14) | GetIDsOfNames |
| 24 (0x18) | Invoke |
| 28 (0x1c) | get_Count |
| 32 (0x20) | raw__NewEnum |
| 36 (0x24) | raw_Refresh |
| 40 (0x28) | get_Item |
| 44 (0x2c) | raw__Append |
| 48 (0x30) | raw_Delete |
| 52 (0x34) | raw_Append |
| 56 (0x38) | raw_Update |
| 60 (0x3c) | raw_Resync |
| 64 (0x40) | raw_CancelUpdate |

## Field (base Field20)

| offset | method |
|---|---|
| 0 (0x0) | QueryInterface |
| 4 (0x4) | AddRef |
| 8 (0x8) | Release |
| 12 (0xc) | GetTypeInfoCount |
| 16 (0x10) | GetTypeInfo |
| 20 (0x14) | GetIDsOfNames |
| 24 (0x18) | Invoke |
| 28 (0x1c) | get_Properties |
| 32 (0x20) | get_ActualSize |
| 36 (0x24) | get_Attributes |
| 40 (0x28) | get_DefinedSize |
| 44 (0x2c) | get_Name |
| 48 (0x30) | get_Type |
| 52 (0x34) | get_Value |
| 56 (0x38) | put_Value |
| 60 (0x3c) | get_Precision |
| 64 (0x40) | get_NumericScale |
| 68 (0x44) | raw_AppendChunk |
| 72 (0x48) | raw_GetChunk |
| 76 (0x4c) | get_OriginalValue |
| 80 (0x50) | get_UnderlyingValue |
| 84 (0x54) | get_DataFormat |
| 88 (0x58) | putref_DataFormat |
| 92 (0x5c) | put_Precision |
| 96 (0x60) | put_NumericScale |
| 100 (0x64) | put_Type |
| 104 (0x68) | put_DefinedSize |
| 108 (0x6c) | put_Attributes |
| 112 (0x70) | get_Status |

## _Command (base Command25)

| offset | method |
|---|---|
| 0 (0x0) | QueryInterface |
| 4 (0x4) | AddRef |
| 8 (0x8) | Release |
| 12 (0xc) | GetTypeInfoCount |
| 16 (0x10) | GetTypeInfo |
| 20 (0x14) | GetIDsOfNames |
| 24 (0x18) | Invoke |
| 28 (0x1c) | get_Properties |
| 32 (0x20) | get_ActiveConnection |
| 36 (0x24) | putref_ActiveConnection |
| 40 (0x28) | put_ActiveConnection |
| 44 (0x2c) | get_CommandText |
| 48 (0x30) | put_CommandText |
| 52 (0x34) | get_CommandTimeout |
| 56 (0x38) | put_CommandTimeout |
| 60 (0x3c) | get_Prepared |
| 64 (0x40) | put_Prepared |
| 68 (0x44) | raw_Execute |
| 72 (0x48) | raw_CreateParameter |
| 76 (0x4c) | get_Parameters |
| 80 (0x50) | put_CommandType |
| 84 (0x54) | get_CommandType |
| 88 (0x58) | get_Name |
| 92 (0x5c) | put_Name |
| 96 (0x60) | get_State |
| 100 (0x64) | raw_Cancel |
| 104 (0x68) | putref_CommandStream |
| 108 (0x6c) | get_CommandStream |
| 112 (0x70) | put_Dialect |
| 116 (0x74) | get_Dialect |
| 120 (0x78) | put_NamedParameters |
| 124 (0x7c) | get_NamedParameters |

## Errors (base _Collection)

| offset | method |
|---|---|
| 0 (0x0) | QueryInterface |
| 4 (0x4) | AddRef |
| 8 (0x8) | Release |
| 12 (0xc) | GetTypeInfoCount |
| 16 (0x10) | GetTypeInfo |
| 20 (0x14) | GetIDsOfNames |
| 24 (0x18) | Invoke |
| 28 (0x1c) | get_Count |
| 32 (0x20) | raw__NewEnum |
| 36 (0x24) | raw_Refresh |
| 40 (0x28) | get_Item |
| 44 (0x2c) | raw_Clear |

## Error (base IDispatch)

| offset | method |
|---|---|
| 0 (0x0) | QueryInterface |
| 4 (0x4) | AddRef |
| 8 (0x8) | Release |
| 12 (0xc) | GetTypeInfoCount |
| 16 (0x10) | GetTypeInfo |
| 20 (0x14) | GetIDsOfNames |
| 24 (0x18) | Invoke |
| 28 (0x1c) | get_Number |
| 32 (0x20) | get_Source |
| 36 (0x24) | get_Description |
| 40 (0x28) | get_HelpFile |
| 44 (0x2c) | get_HelpContext |
| 48 (0x30) | get_SQLState |
| 52 (0x34) | get_NativeError |

## Parameters (base _DynaCollection)

| offset | method |
|---|---|
| 0 (0x0) | QueryInterface |
| 4 (0x4) | AddRef |
| 8 (0x8) | Release |
| 12 (0xc) | GetTypeInfoCount |
| 16 (0x10) | GetTypeInfo |
| 20 (0x14) | GetIDsOfNames |
| 24 (0x18) | Invoke |
| 28 (0x1c) | get_Count |
| 32 (0x20) | raw__NewEnum |
| 36 (0x24) | raw_Refresh |
| 40 (0x28) | raw_Append |
| 44 (0x2c) | raw_Delete |
| 48 (0x30) | get_Item |

## _Parameter (base _ADO)

| offset | method |
|---|---|
| 0 (0x0) | QueryInterface |
| 4 (0x4) | AddRef |
| 8 (0x8) | Release |
| 12 (0xc) | GetTypeInfoCount |
| 16 (0x10) | GetTypeInfo |
| 20 (0x14) | GetIDsOfNames |
| 24 (0x18) | Invoke |
| 28 (0x1c) | get_Properties |
| 32 (0x20) | get_Name |
| 36 (0x24) | put_Name |
| 40 (0x28) | get_Value |
| 44 (0x2c) | put_Value |
| 48 (0x30) | get_Type |
| 52 (0x34) | put_Type |
| 56 (0x38) | put_Direction |
| 60 (0x3c) | get_Direction |
| 64 (0x40) | put_Precision |
| 68 (0x44) | get_Precision |
| 72 (0x48) | put_NumericScale |
| 76 (0x4c) | get_NumericScale |
| 80 (0x50) | put_Size |
| 84 (0x54) | get_Size |
| 88 (0x58) | raw_AppendChunk |
| 92 (0x5c) | get_Attributes |
| 96 (0x60) | put_Attributes |

## Properties (base _Collection)

| offset | method |
|---|---|
| 0 (0x0) | QueryInterface |
| 4 (0x4) | AddRef |
| 8 (0x8) | Release |
| 12 (0xc) | GetTypeInfoCount |
| 16 (0x10) | GetTypeInfo |
| 20 (0x14) | GetIDsOfNames |
| 24 (0x18) | Invoke |
| 28 (0x1c) | get_Count |
| 32 (0x20) | raw__NewEnum |
| 36 (0x24) | raw_Refresh |
| 40 (0x28) | get_Item |

