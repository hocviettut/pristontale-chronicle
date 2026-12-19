# English conversion survey

Run from the repository root on Windows with Python 3.10+ and the local client trees. All generated reports go under `build/phase012/`.

## Inventory

`python -I tools/english-survey/inventory.py` reads source and loose resources. It generates five CSVs.

| File | Interpretation |
|---|---|
| headers.csv | Literal counts and ordered printf conversion lists by header family. A dash means the header is missing. Equality of conversion lists alone cannot establish compatibility. |
| messages.csv | Approximate signatures for simple, single-line `srMsg_*` assignments. Check each use before editing. |
| candidates.csv | Portuguese keyword hits outside Language folders, with one row per literal or comment. Locations can repeat. Scan includes inactive branches, excludes selected libraries and cannot recognize every encoding or language. |
| guards.csv | Textual language macro occurrences in preprocessor conditions and definitions, including inactive code. |
| ui.csv | File inventory with potential reference paths and literal source locations. Blank locations may indicate paths built at runtime. |

The UI inventory covers all files under `game/GUI` and `game/Font`, plus BMP, TGA, PNG, JPG, DDS and FNT in `image`, `StartImage` and `cSelect`. It includes textures outside the UI. Each reference is compared independently. Exact relative paths are classified by byte equality. If the path is missing, the tool distinguishes a unique basename, multiple matches and no match within these roots. Different headers alone can change a hash.

Filter `survey_label` to `pt` for the manually reviewed paths in `portuguese-ui.txt`. The 012-02 snapshot had 148 paths. The 012-03 runtime check added the Settings background. Blank labels leave the language unspecified. Dimensions cover the custom GUI and reviewed paths, including legacy A8 BMP and G8 TGA headers. Check actual content, color, transparency, sprite regions and click targets separately.

## Quest and NPC preview

Run `python -I tools/english-survey/check-quests.py` with the ZeroPT client and server and the BearPT reference installed. The check pins the 98 raw filename slots from bbaee18, compares both builds' display tables and checks hunt names and counts against BearPT. It writes quest-keys.csv and quest-npc.csv under build/phase012. The number columns list digits only.

The same command writes quest-preview/client and quest-preview/server under that build directory. The two UTF-8 text lists pair a key and English display text with a vertical bar. Journal keys are relative to image/party/party_DATA. NPC keys are original file stems, including case and accents. Only the quoted *J_NAME value changes in the staged ZeroPT records. No reference records are installed. Review previews separately before any deployment.

## External quest dialogs

Run `python -I tools/english-survey/check-quest-dialogs.py` with both reference clients and the ZeroPT client installed. The English catalog in quest-dialogs-en.txt uses one `@@ filename.sin` header per dialog. Keep the original case, spaces and suffix. Body lines are displayed as written. Use ASCII, leave space for expanded monster names and preserve the illustration and reward rows.

The tool writes 175 CRLF files under `build/phase012/quest-preview/client/image/Sinimage/Quest`. It also writes quest-dialogs.csv with reference coverage, literal source mentions, choices and digit sequences, plus quest-dialog-gaps.csv for missing paths named in the two quest source files. Both inventories are static. The 2026 check looks for UTF-8 text with Vietnamese characters. The command never installs the preview.

## Build probe

Run `python -I tools/english-survey/check-tooltips.py` to compare skill names and descriptions by skill code, check the active 31-byte line breaks, compare item label arrays and validate the skill point and level formats. The display tables live in the active Brazil headers. Keep the lookup tables in fileread.cpp and the item catalog separate.

Run `python -I tools/english-survey/check-notifications.py` to check the paired notification tables. It compares identifiers, format arguments, selected call sites, chat triggers and sample outputs. Windows runs also compare synthetic examples with `wsprintfA`. These samples do not establish length bounds for arbitrary player input.

For a client-only translation batch run `python -I tools/english-survey/check-dialogs.py` to validate the active login, character selection and message box tables. Run `python -I tools/english-survey/build.py client` to rebuild only Game.exe with the current selector.

`python -I tools/english-survey/build.py` runs both variants. Pass `baseline` or `english` to run just one. Requires the same Visual Studio installation as `tools/build.sh`. Each variant gets a fresh copy of `source/`, separate output and intermediate directories and its own Game.log and Server.log. The English probe substitutes only the top-level Brazil selector in each language.h. The field-level switches stay unchanged. The legacy post-build shell is disabled.

The probe exits nonzero if any build fails. Read the first compiler errors and check for MSBuild infrastructure errors before comparing counts. Warnings include command-line and linker diagnostics. Failed compiles omit later link warnings. No executable is launched or deployed.

## Catalog and event review

Run `python -I tools/english-survey/check-catalogs.py` from the repository root on Windows. It reads both GameServer data trees, the three client trees, the ZeroPT sources and numeric event directives in server/Server/Config.ini. No network, login or game process is needed.

The reports under build/phase012/catalogs include the following.

- english.csv maps each local definition to a proposed ASCII display name. catalog-names.txt applies to plain item files only. Variant files are matched separately. NPC labels use the linked name record, with explicit fallback names for missing links.
- label-preview.csv identifies generated .zhoon samples under label-preview. Only the quoted *J_NAME value is replaced. A leading BOM on the tag, a missing link or conflicting proposals for one link require review. These files are isolated samples. Installing them could change name-based lookups.
- NPC.csv, Monster.csv and OpenItem.csv list matches and changed field names. The companion -links.csv files list owners, unresolved references, placeholders and encoding flags. roles.csv and dispatch.csv cover rank, quest and event routing.
- fields.csv compares spawn tables. spawns.csv joins quoted actor references to local definition keys by raw bytes. item-table.csv distinguishes Shared/items.h from the legacy client copy. timers.csv reports initial assignments and update caps. flags.csv reports numeric event settings. A blank means no matching active directive was found in the inspected file.
- hand-ins.csv records five exchange checks. dialogs.csv and three-way.csv inventory .sin paths. models.csv checks exact paths and .inx companions. graphics.csv compares same-code inventory bitmap bytes after the first 14 bytes of BM or A8 files. Neither asset presence nor a matching payload establishes gameplay equivalence.

The [phase inventories](phase-inventories) retain the 012-08 baseline. Compare regenerated TSVs with these before updating the baseline. A row marked unpaired is a review candidate. Different paths or ambiguous variants can represent the same content. Different fields can include explicit defaults or formatting. Same-fields excludes names and dialogue. The event inventory includes the 2026-only paths and event codes even when there is no ZeroPT handler.

## Hardcoded messages

At the 012-09 snapshot, run `python -I tools/english-survey/check-hardcoded.py` with Python 3.10 or newer and local Git history. It compares 18 working files with 3066856, checks the surrounding code and format tokens, and checks message and title lengths. This historical comparison expects the exact scope of 012-09. Later edits to those files require checking out that snapshot separately.

## Brazil tables and UI review

Run these from the repository root on Windows with Pillow available.

    python -I tools/english-survey/check-brazil.py
    python -I tools/english-survey/inventory.py
    python -I tools/english-survey/review-ui.py

The header check covers paired display tables, gate and wing slots, job names and Premium formats. The UI review reads the inventory and decodes legacy graphics in memory. It writes ui-review.csv and numbered ui-review PNG sheets under build/phase012. Each row shows ZeroPT, BearPT and Priston_Tale 2026 from left to right. A blank column indicates a missing candidate or decode error. The CSV distinguishes both. The alpha category only separates opaque, empty and other images. Check exact masks and color keys independently.

[012-11 decisions](ui-012-11.tsv) track the 188 visually reviewed paths at this snapshot. Join by path when the inventory changes. Sheet numbers follow sorted inventory order. No report authorizes copying assets.

## Opening previews and the Vietnamese port

After the UI survey run `python -I tools/english-survey/preview-opening.py` on Windows with Pillow, Tahoma and Georgia. The renderer reads local ZeroPT art. It writes 33 English images under build/phase012/opening-en and nine corrections under build/phase012/vi-corrections. Each folder includes a contact.png for review.

For phase 014, join vi-corrections/port-plan.tsv by the lower-case ZeroPT path. Use the generated preview for render rows in place of the 2026 candidate. Other actions leave the preview empty. Relabel means the two reference images share English artwork. Redraw means a reference is missing. Trace means the action or active path needs confirmation. Review is an unapproved candidate. Reference paths provide evidence only. The plan does not install files.

[Override rules](ui-vi-overrides.tsv) pair local paths with reference paths, the proposed wording and reason. The renderer checks the ID and both paths against the snapshot. The review stops if a newly identical pair or missing Vietnamese reference has no rule. Keep the plan and contact sheets outside any game package.
