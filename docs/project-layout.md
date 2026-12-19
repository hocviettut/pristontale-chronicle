# Project layout and baseline notes (moved from the root README)

Extracted on 2026-12-10 from the 4 `ZeroPT-*.rar` archives (originals kept in `archives/`).
Test-built both client and server (see "Build"), loaded databases, and verified local startup (see "Local Run").

## Directories

| Directory | Source | Contents |
|---|---|---|
| `source/` | `ZeroPT-Source.rar` (`Source ZeroPT/`) | Client and server C++ source. 1,077 files. |
| `server/` | `ZeroPT-Server.rar` (`Servidor/`) | Server data and tools. 8,073 files. **Missing main server executable** (`World.exe`), must be built from `source/SrcServer`. |
| `client/` | `ZeroPT-Client.rar` (`Jogo Completo/`) | Game assets (maps, models, effects, UI). 26,922 files. **Missing `Game.exe`**, must be built from `source/SrcGame`. |
| `database/zip/` | `ZeroPT-DataBase.rar` | 14 original `.zip` archives. |
| `database/bak/` | extracted from `database/zip/` | 14 SQL Server backup files (`.bak`), captured 2018-03-25. |
| `archives/` | | Original archives (moved by the user 2026-12-11): 4 `ZeroPT-*.rar`, the reference RARs `BearPT*.rar` and `PT-Files-ExMachina.rar`, `PT-Source-ex-machina.zip` (not extracted, not surveyed), `Fortress/` (4 RARs, K014, not extracted), and private local files (never published). |
| `build/` | generated on build | `game/Game.exe`, `server/World.exe`, intermediates `obj/`, logs `logs/`, shims `shim/`, asset reports `asset-check/`. Safe to delete and rebuild with `tools/build.sh`. |
| `tools/` | | `build.sh` (client/server build), `build-dll.sh` (DLL rebuild), `verify/` (asset verification tools), `deploy-local-test.py`, `db/`, `re/`. |
| `refBinaries/` | | Reference sets from other servers, not part of ZeroPT. Read-only (D023); each RAR extracted into its own folder alongside original RARs. See below. |

### `refBinaries/`

- `BearPT/`: complete set (client + server in one directory) with `game.exe`, `server-dotnet/` (.NET server), `HOW TO PLAY.txt`. Since 2026-12-19 the content sits directly under `refBinaries/BearPT/` (formerly `refBinaries/BearPT/BearPT/`) with both patch sets (`2026-11-18`, then `2026-12-06`) already overlaid (K035); the separate `BearPT_Patch_*` folders no longer exist.
- `Priston_Tale/`: official Korean client 2026, loose files only, no archive copy (K016). Primary asset source (D020).
- `PT-Files-ExMachina/client/`, `PT-Files-ExMachina/server/`: ExMachina set (2022) with `game.exe`. 47,633 files.

The upstream `About.txt` (a ZeroPT feature list, not an installation guide) was removed on purpose by the maintainer (`D067`).
Its closing line ("Feel free now to complite your own server/game.exe") aligns with the missing executables.

Subfolder names are preserved as shipped. Client and server read `Field/`, `char/`, etc. via relative paths.
Inside `source/`, `framework/`, `Shared/`, `SrcGame/`, and `SrcServer/` must remain siblings.

## Source Code (`source/`)

- `SrcGame/Game.sln` -> client, project `SrcGame/src/priston.vcxproj`.
- `SrcServer/Server.sln` -> server, project `SrcServer/src/priston.vcxproj`, outputs `World`.
- `Shared/`, `framework/`: shared code.
- Visual Studio toolset: `v142` (VS 2019) for client and server; Lua library in `SrcGame/src/Library/LuaSrc` uses `v140` (VS 2015). Client has Win32 (32-bit) only; server has Win32 and x64.
- Legacy build artifacts (`Debug/`, `Release/`, `.vs/`, `*.ipch`) remain from upstream, unremoved.

### Hardcoded Values (Initial 2026-12-10 Snapshot)

- `SrcServer/src/Database/Database.cpp:109-113`: **modified 2026-12-10.** Originally connected to `(local)\SQLEXPRESS` using `sa` and a hardcoded password. Updated to connect to default `(local)` using Windows Authentication (`Trusted_Connection=yes`).
- `SrcServer/src/priston.vcxproj`: output directory `C:\Servidor`.
- `SrcGame/src/priston.vcxproj`: output directories `D:\Jogo Completo` (Debug) and `D:\Arquivos\Priston Tale\Recuperação Source\Jogo Completo` (Release).

## Databases (`database/bak/`)

The server opens connections to 13 databases (names from `sDatabaseData` in `source/SrcServer/src/Database/Database.cpp`, lines 34-49):
AccountDB, BillingDB, BillingLogDB, ClanDB, GameLogDB, ItemLogDB, LogDB, PCRoom, PCRoomLog, rPTDB, SoD2DB, SodDB, ServerDB.

- Matching `.bak` backups exist for the first 12 (case differences: `BillingDb`, `SodDb`).
- **No backup exists for `ServerDB`.** Recreated locally from schema inferred from SQL queries (`tools/db/ServerDB.sql`, D002).
- `ArvenusPT` and `Launcher` do not appear in `sDatabaseData`. `ArvenusPT` is absent from `source/`; `Launcher` appears only as client `Launcher.exe`.

## Test Build (2026-12-10)

Command: `bash tools/build.sh` (Git Bash). Produces `build/game/Game.exe`, `build/server/World.exe`, and logs in `build/logs/`.

- Both build cleanly with 0 errors.
- Two CLI overrides are applied via `tools/build.sh`:
  - `tools/shim/typeinfo.h` replaces legacy `<typeinfo.h>` included by `HoBaram/HoNewParticle.h`.
  - `WINVER=0x0601`: 5 files set `_WIN32_WINNT 0x0403`, hiding `GetThreadLocale` under newer Windows SDKs.
- `Server.sln` names its platform configuration `Release|x86` (not `Win32`).
- Toolchain: MSVC v142 (14.29) installed alongside VS 2026, Windows SDK 10.0.26100.
- Client build overwrites `source/SrcGame/src/Release/game.pdb`; `tools/build.sh` moves the new output to `build/game/` and restores the original PDB from the RAR.

## Asset & Path Verification (2026-12-10 Baseline)

Tools: `tools/verify/compare_assets.py` (path literals in source) and `tools/verify/compare_data.py` (cross-references between data files).
Full output: `build/asset-check/*.json`. Static scan prior to live runs.

Matching rules:
- Matches trailing path segments because runtime code often prepends base directories. "Present" counts are optimistic; live runs can expose further missing files.
- Accepts `.ase -> .smd/.smb` (487 compiled maps) and `.ini -> .inx` (475 compiled models).
- `.bmp -> .tga` is NOT accepted: `smLib3d/smTexture.cpp` checks exact extensions; 6 assets fell into this category as missing.

### Client

Maps, monsters, NPCs:
- Maps: 411/423 scene paths in `field.cpp` exist in `client/Field`. 12 missing:
  - 5 `ricarten/world_ani0*.ASE` guarded by disabled `#ifdef WORLDCUP_FIELD` (no impact).
  - 7 live scene props: `lost/ani_shop01-04`, `forever-fall/1ani-27`, `forever-fall/piani-41`, `cave/Dcave_ani14`.
- Monsters and NPCs: 394/397 models referenced by `server/GameServer/Monster/*.inf` and `NPC/*.npc` exist on both client and server.
  - Missing 3 event NPCs (`J_Kadomatsu`, `J_Zinjya`, `Xmasguy`) referencing nonexistent `char/npcXms/`; no spawn file currently places them.
  - `NPC/adventure-equip2.NPC`, `NPC/phillay-equip1.npc` missed one closing quote on model lines (`MN-003`, `MN-004` models exist).

String literals in client source (initial baseline: 267 missing plus 6 `.bmp` with `.tga` substitutes):
- **Missing high-tier armor models**: 33 entries in `szArmorNumFile` (`playmodel.h:2159`), e.g. `A032.ini`, `A033.ini`, `A122.ini`, `Ca301.ini`, `Cb302.ini`, `mA032.ini`; `client/char/tmABCD` stops at `a031` / `Ca040`.
- 32 cloud textures `clo00-31.bmp` (`smTexture.cpp`): `LoadAnimBG` is unreferenced (no impact).
- Legacy opening/login assets (`game/GUI/Opening/Login/UI/S_login.tga`, `GameLogo*.tga`, `Select/UI/TfE*.tga`, etc.).
- Clan buttons/icons (`image/clanImage/chipbutton/*`), blood sprites (`image/blood/*`), several monster/voice sounds (`game/Audio/...`), skill `.ASE` bare filenames.
- Remainder are runtime logs, temp files, system DLLs, or registry keys.

### Server

Server startup directories: `GameServer/Monster` (276 monster definitions), `NPC` (123), `Field` (133 `.spm/.spc/.spp` spawn files), `OpenItem` (967 items).

Maps: 411/423, identical 12 missing paths as client.

Server files opened optionally (inspected in `Server/OnSever.cpp`):
- `Bellatra\bellatra.ini` (line 4373): falls back to compiled-in Bellatra defaults when absent.
- `FindGoodSoft.ini` (line 18311): falls back to compiled-in anti-cheat list.
- `cpItem.dat` (line 30560): duplicate-item list; skipped when absent.
- `char\tmABCD` (line 1593): only checked when `Config.ini` enables `*CHECK_MODELFILE` (off).

Static scan flags ~2,400 other server paths because `World.exe` shares graphics/sound sources with the client without loading them at runtime.

Server and client codebases come from slightly different upstream snapshots (e.g. server references `Assets\Audio\...` vs client `game\Audio\...`).

### Missing Assets Search in `refBinaries/` (2026-12-10)

Tool: `tools/verify/find_in_ref.py`, output: `build/asset-check/found-in-ref.json`. Reference sets stay read-only (`D003`, `D023`).

- Exact path matches: 42/264 items; filename fallback finds additional candidates.
- Notable matches: armors `A/B/C/D032`, `033` + `m*` variants in ExMachina; `Bellatra/bellatra.ini` and `BlessCastle.dat` in BearPT/ExMachina; World Cup props in ExMachina; classic opening UI & audio in BearPT.
- Absent everywhere: `*122`, `*301`, `*302` armors, 7 scene props, 3 `npcXms` NPCs, `image/blood/*`, `bgm0.wav`/`622s.wav`, `FindGoodSoft.ini`.

## Local Run (Initial 2026-12-10 Setup -> Rebuilt DLLs)

### Databases

- Loaded into default SQL Server 2019 instance (`(local)`, service `MSSQLSERVER`); local `SQLEXPRESS` is SQL 2005 and stopped.
- Tool: `python -I tools/db/load-db.py <project_root> --run` (skips existing databases).
- 12 databases restored from `.bak`: AccountDB, BillingDB, BillingLogDB, ClanDB, GameLogDB, ItemLogDB, LogDB, PCRoom, PCRoomLog, rPTDB, SoD2DB, SodDB.
- `ServerDB` created from `tools/db/ServerDB.sql`.
- Neither `ArvenusPT` nor `Launcher` is loaded.
- Teardown: `DROP DATABASE AccountDB, BillingDB, BillingLogDB, ClanDB, GameLogDB, ItemLogDB, LogDB, PCRoom, PCRoomLog, rPTDB, SoD2DB, SodDB, ServerDB;` (never touch pre-existing `account` database belonging to another app).

### Patched Local Configuration (`*.goc` originals preserved)

- `client/Settings.ini`: `IP=127.0.0.1` (original `158.69.16.48`).
- `server/Server/Config.ini`: `*BACKUP_FOLDER_NAME`, `*BACKUP_PATH` = `"Backup"` (original `C:\Servidor\Logs`, commented as `//`).
- Tool: `tools/patch-local-config.py` (always patches from `.goc` backups).
- Rebuilt binaries: `build/server/World.exe` -> `server/World.exe`, `build/game/Game.exe` -> `client/Game.exe`, `build/dll/{Database,Clan}/*.dll` -> `server/*.dll` (configured via `server/database.conf`, see Phases 005/007/008/009).

### Current Runtime Status

- **Server & Login**: `World.exe` opens all 13 SQL connections, listens on TCP 12874, and runs rebuilt `Database.dll` (101/101 exports) + `Clan.dll` (11/11 exports) using `server/database.conf` (`[Common]` / `[Default]`). Original backdoor DLLs (K005, D009) are kept offline as `server/*.dll.goc` backups only.
- **Client Graphics & Localization**: Phase 015 added D3D11 + SDL2/OpenGL renderers for local and RDP play; Phase 012 converted client UI/strings/catalogs to English; Phase 024 aligned UI/hitboxes and restored classic Login (`64x32` horizontal buttons) & 7 PT2026 `800x600` Loading screens.
- Firewall: 2 `"ZeroPT"` inbound rules for `server/World.exe` (D016: never start `World.exe` after `--rollback` onto original backdoor DLLs while firewall rules remain active).
