# Priston Tale Chronicle (PTC)

Priston Tale Chronicle (PTC) is a community project that restores and extends the 2018 **ZeroPT** release of the Priston Tale MMORPG client (`Game.exe`) and server (`World.exe`). It is meant for private, local and LAN play and for people who want to study or improve the game's code together.

Goals:

- Buildable client and server sources on a modern MSVC toolset.
- Server DLLs (`Database.dll`, `Clan.dll`) rebuilt from source, with the backdoors and SQL injection paths of the originals removed.
- Complete English and Vietnamese support.
- The newer classes (Assassin, Shaman, Martial Artist), plus parity work for NPCs, monsters, items and events.
- Wider engine limits, for example 64-bit EXP and gold.
- Later: a local server manager with bot players and a launcher. The game binaries stay usable on their own without these tools.

## What this repository contains, and what it never distributes

| Published here | Never distributed here |
|---|---|
| Client and server C++ sources (`source/`), including the rebuilt DLL sources (`source/SrcDll/`) | Binaries of any kind: `.exe`, `.dll`, `.lib`, `.pdb`, installers |
| Build, test, audit, localization and deployment tools (`tools/`) | Game assets and data: client and server data files, databases, models, textures, sounds |
| Project documentation (`docs/`) | Output of binary analysis: decompiled or disassembled code, IDA databases and exports |
| English and Vietnamese translation work produced by this project | Credentials, configuration with passwords, personal data |

To run the game you need your own copy of the original ZeroPT release archives (client, server and database). The tools in this repository build the binaries from source and patch only local configuration. They keep backups of every original file they touch.

## Getting started (Windows)

1. **Toolchain:** Visual Studio with the MSVC v142 (14.29) toolset and a Windows 10/11 SDK, Git for Windows (Git Bash), Python 3.11 or later, 7-Zip, and SQL Server (Express is enough) for the server databases.
2. **Clone** with line-ending conversion off: `git clone -c core.autocrlf=false <repository URL>`. Upstream files use mixed encodings (CP949, CP1252, UTF-8) and line endings that must be preserved byte for byte.
3. **Game data:** extract your ZeroPT archives into `client/`, `server/` and `database/`. These folders are git-ignored. Details: [docs/project-layout.md](docs/project-layout.md).
4. **Build** from Git Bash:
   - `bash tools/build.sh` builds the client and server;
   - `bash tools/build-dll.sh` builds `Database.dll` and `Clan.dll`;
   - `bash tools/test-conf/run.sh` checks the DLL configuration.
5. **Local configuration:** `python -I tools/patch-local-config.py` patches local test settings. It is byte-preserving and keeps `*.goc` backups. The server reads its database settings from `server/database.conf`, which is never committed.
6. **Run:** start `server/World.exe`, then `client/Game.exe`. Set `[Game] Language=en` or `vi` in `client/Settings.ini` to choose the language.

Some build inputs are still being replaced so that a fresh clone builds without binary files: the Lua libraries are rebuilt from `source/SrcGame/src/Library/LuaSrc`, and the DLL export tables move to plain interface definitions. Until then, a fresh clone may need those inputs from a local setup.

## Repository layout

| Path | Contents |
|---|---|
| `source/SrcGame/` | Client (`Game.exe`) |
| `source/SrcServer/` | Server (`World.exe`) |
| `source/SrcDll/` | Rebuilt `Database.dll` and `Clan.dll` |
| `source/Shared/`, `source/framework/` | Code shared by client and server |
| `tools/` | Build scripts, verification, localization pipeline, parity surveys, deployment helpers |
| `docs/` | Detailed layout and baseline notes |

## Contributing

- Everything written into the repository is in English: code, comments, file names, tools, documents and commit messages. Vietnamese appears only in player-facing localization data. Some older documents are still being converted.
- Keep original encodings and line endings, and edit upstream data files byte-for-byte.
- For larger changes, open an issue first to agree on the scope and on how the change will be verified (build, scripted checks, in-game test in English and Vietnamese).
- Never commit binaries, game assets, decompiled code or credentials (see the table above).

## Credits and acknowledgements

PTC builds on the work of others:

- **Priston Tale**, originally developed by Triglow Pictures. All game names, content and trademarks belong to their respective owners.
- **ZeroPT** (2018 release): the client and server source code this repository starts from.
- **Priston Ex Machina** (`igorsegallafa/priston-ex-machina`): another version based on the same upstream codebase, consulted as a reference.
- **Fortress**: a Priston Tale hook-framework source, consulted as a reference for the newer classes and UI.
- **BearPT**: a custom local-play build, studied for gameplay ideas, its local server manager and bot design.
- **The official 2026 client**: used only as a reference for the parity and localization work.
- **PristonTale-Rosetta-Stone** (`sungam3d/PristonTale-Rosetta-Stone`, MIT): a reference for the game's asset formats.
- Third-party code inside `source/` is listed with its notices in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). It includes Lua 5.0.2 (Tecgraf, PUC-Rio) and `vtablehook.h` (MIT, Thordin).

No code, assets or data from the reference versions are redistributed here.

## License and redistribution

- **Project-authored work** (code, tools and documents written for PTC) is released under the **Apache License 2.0** ([LICENSE](LICENSE)), with a [NOTICE](NOTICE) file. Anyone may use, modify and redistribute it. Every redistribution or derivative must keep the `NOTICE`: it credits **Priston Tale Chronicle (PTC)** and links to this repository.
- **Upstream ZeroPT code and third-party components** keep their original owners' rights and terms; PTC does not relicense them.
- This project is not affiliated with or endorsed by the owners of Priston Tale. It does not run or advertise public servers.
