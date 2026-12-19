# Third-party notices

This file lists the third-party code found in the repository and the notices it carries. It is not legal advice. The Apache License 2.0 in `LICENSE` covers only the work written for Priston Tale Chronicle (PTC). The components below keep their own owners' rights and terms.

| Component | Location | Notice found in the files | Notes |
|---|---|---|---|
| Priston Tale / ZeroPT client and server code (2018 release) | `source/SrcGame/`, `source/SrcServer/`, `source/Shared/`, `source/framework/` | Registry path `SOFTWARE\Triglow Pictures\PristonTale`; `Script1.rc` `Copyright (C) 2018`; no license file | Upstream code, not relicensed by PTC; PTC changes are marked in git history |
| `STRCLASS` string class | `source/*/src/STRCLASS.CPP` | `Copyright (C) 1997 Hicom Corporation.Ltd. All Rights Reserved.` | Part of the upstream code |
| DirectSound shell sample header | `source/*/src/Sound/SHELL.H` | `Copyright (C) 1995-1996 Microsoft Corporation` | DirectX SDK sample; may be replaced by a project-written helper |
| 3D math classes | `source/*/src/HoBaram/NewEffect/math/` | `copyright (c) 2001 by Peter A Walsh and Adrian Perez` | Book sample code; its license text is not in the tree |
| Lua 5.0.2 | `source/SrcGame/src/Library/LuaSrc/`, `source/*/src/HoBaram/NewEffect/Script/lua/` | `Copyright (C) 1994-2004 Tecgraf, PUC-Rio` | MIT-style Lua license |
| `vtablehook.h` | `source/SrcGame/src/Hook/vtablehook.h` | `The MIT License (MIT) Copyright (c) 2013 Thordin` | MIT, license text inline |
| MD5 implementation | `source/framework/MD5/` | No header; follows the RFC 1321 reference code | Origin unknown |
| Rebuilt server DLLs | `source/SrcDll/` | Written by PTC as a reimplementation of the original ZeroPT `Database.dll` / `Clan.dll` interfaces | PTC work |
| SDL2 (optional, not in git) | loaded at run time from the game folder | zlib license | Mention it when distributing `SDL2.dll` |

Not included in this repository, and never redistributed: prebuilt libraries and other binaries, game assets and data, decompiled or disassembled output of proprietary binaries, and the reference versions credited in `README.md`.
