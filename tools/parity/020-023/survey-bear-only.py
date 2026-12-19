"""List BearPT-only NPC files with what a chat-only import (020 N10-B, 023 V9-C) needs.

Read-only: reads server/GameServer, refBinaries/BearPT/GameServer, client/; writes
build/parity/020-023/020-bear-only.tsv. Run: python -I -X utf8 tools/parity/020-023/survey-bear-only.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import npcsurvey as S  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")


def main():
    zero = S.load_npcs(S.ZERO)
    bear = S.load_npcs(S.BEAR)
    bear_spc = S.load_spc(S.BEAR)
    zero_maps = {p.name.lower() for p in (S.ZERO / "Field").iterdir()} if (S.ZERO / "Field").is_dir() else set()
    rows = []
    for key in sorted(set(bear) - set(zero)):
        r = bear[key]
        model = r.get("model", "")
        in_client = bool(model) and S.find_model(S.CLIENT, model) is not None
        places = [f"{m}#{s}" for (m, s, k, *_rest) in bear_spc if k == key]
        maps_ok = all(p.split("#")[0].lower() in zero_maps for p in places) if places else False
        strip = [t for t in r["tags"] if t in S.SERVICE_TAGS or t in ("*계급", "*이벤트코드", "*퀘스트코드")]
        rows.append([key, r.get("label_name", ""), r.get("rank", ""), model, "yes" if in_client else "NO",
                     ";".join(places) or "-", "yes" if maps_ok else "NO",
                     ";".join(sorted(set(strip))) or "-", str(len(r["label_chats"]) or len(r["chats"])),
                     ";".join(r["issues"]) or "-"])
    S.write_tsv(S.OUT / "020-bear-only.tsv",
                ["npc_key", "label", "rank", "model", "model_in_client", "bear_placements",
                 "maps_in_zero", "tags_to_strip", "chats", "issues"], rows)
    for row in rows:
        print("\t".join(row))
    print(f"bear-only NPC files: {len(rows)}")


if __name__ == "__main__":
    main()
