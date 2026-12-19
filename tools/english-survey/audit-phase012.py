"""Repeatable 5-layer English conversion audit gate for Phase 012."""
import csv
import hashlib
from pathlib import Path
import re
import sys

from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCE_TREES = ("source/SrcGame/src", "source/SrcServer/src", "source/Shared")
CLIENT = ROOT / "client"
SERVER = ROOT / "server"
GS = SERVER / "GameServer"
PHASE = ROOT / "build/phase012"

ALLOWED_SOURCE_TOKENS = {"Vigor Ball", "*WING CRISTAL*", "ARMA"}
PT_SOURCE_RE = re.compile(
    r"\b("
    r"voce|você|nao|não|ola|olá|bem-vindo|obrigado|parabens|parabéns|"
    r"guerreiro|guerreiros|personagem|inventario|inventário|iventario|"
    r"habilidade|habilidades|armazem|armazén|armazém|missoes|missões|missao|missão|"
    r"monstro|monstros|dinheiro|experiencia|experiência|nivel|nível|"
    r"forca|força|agilidade|talento|vitalidade|inteligencia|inteligência|"
    r"absorcao|absorção|velocidade|critico|crítico|bloqueio|esquiva|"
    r"troca|loja|vender|comprar|fechar|cancelar|confirmar|aceitar|recusar|"
    r"opcoes|opções|configuracoes|configurações|conexao|conexão|"
    r"conectando|desconectado|usuario|usuário|senha|entrar|criar|deletar|"
    r"apagar|excluir|falha|aviso|atencao|atenção|sucesso|aguarde|carregando|"
    r"chefe|chefes|castelo|batalha|guerra|vitoria|vitória|derrota|"
    r"premio|prêmio|recompensa|pocao|poção|pedra|cristal|runa|receita|"
    r"ferreiro|alquimista|comerciante|guarda|horario|horário|"
    r"insuficiente|necessario|necessário|disponivel|disponível|"
    r"indisponivel|indisponível|encontrado|invalido|inválido|incorreto|"
    r"selecionar|selecione|clique|pressione|digite|escreva|"
    r"inicializando|encerrando|sistema|"
    r"sagrado|eterno|academia|alvo|sua|"
    r"lutador|mecanico|mecânico|arqueira|arqueiro|cavaleiro|mago|"
    r"sacerdotisa|sacerdotiza|assassino|assassina|cleriga|clériga|xama|xamã"
    r")\b",
    re.I,
)
PT_TEXT_RE = re.compile(
    r"\b("
    r"você|voce|não|nao|olá|bem-vindo|obrigado|parabéns|parabens|"
    r"guerreiro|guerreiros|personagem|inventário|habilidades|armazém|"
    r"missão|missões|cidade|castelo|clicar|clique|trocar|fechar|"
    r"cancelar|entrar|baixo|meio|cima|pequeno|médio|vermelho"
    r")\b",
    re.I,
)
STR_LITERAL_RE = re.compile(r'"([^"\\\r\n]*(?:\\.[^"\\\r\n]*)*)"')
PT_CATALOG_NAME_RE = re.compile(
    r"\b(de|do|da|dos|das|pequeno|medio|médio|vermelho|espada|avassaladora|colossu|fogo|runa|cleriga|clériga|alvo|academia)\b",
    re.I,
)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def audit_source() -> list[str]:
    failures = []
    for tree in SOURCE_TREES:
        for path in sorted((ROOT / tree).rglob("*")):
            if path.suffix.lower() not in (".cpp", ".h"):
                continue
            rel = path.relative_to(ROOT).as_posix()
            if "/Language/" in rel and "/Language/Brazil/" not in rel and not rel.endswith("/Language/language.h"):
                continue
            lines = path.read_bytes().decode("latin1").splitlines()
            for idx, line in enumerate(lines, 1):
                code = line.split("//", 1)[0]
                for m in STR_LITERAL_RE.finditer(code):
                    val = m.group(1)
                    if not val or val in ALLOWED_SOURCE_TOKENS:
                        continue
                    low = val.lower()
                    if any(x in low for x in (".bmp", ".tga", ".wav", ".ini", ".sin", ".msg", ".txt", ".dll", ".exe", ".ase", ".smd", ".inx", "\\", "select ", "insert ", "update ", "delete ")):
                        continue
                    # Ignore Portuguese lookup key inside b_QuestMsg.h malformed filename slot.
                    if "QuestEntrega de docesg" in val:
                        continue
                    pt_hits = PT_SOURCE_RE.findall(val)
                    if pt_hits:
                        failures.append(f"source literal {rel}:{idx} {pt_hits}: {val!r}")

    for tree in ("SrcGame", "SrcServer"):
        qm = (ROOT / f"source/{tree}/src/Language/Brazil/b_QuestMsg.h").read_text(encoding="ascii")
        rows = re.findall(r'\{\s*"([^"]+)"\s*,\s*"([^"]+)"', qm)
        if len(rows) != 49:
            failures.append(f"b_QuestMsg.h ({tree}) expected 49 rows, got {len(rows)}")
        for a, b in rows:
            if len(a) > 16 or len(b) > 16:
                failures.append(f"b_QuestMsg.h ({tree}) title >16 chars: {a!r} / {b!r}")
    return failures


def audit_client_text() -> list[str]:
    failures = []
    for path in sorted(CLIENT.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in (".sin", ".msg", ".txt"):
            continue
        rel = path.relative_to(CLIENT).as_posix()
        low = rel.lower()
        # Skip legacy unused Korean/engine coordinate files out of English text scope.
        if (
            low.startswith("image/sinimage/help/research")
            or low.startswith("effect/sky")
            or low.startswith("field/castle/")
            or low == "image/clanimage/help/levelup_content.ini"
        ):
            continue
        raw = path.read_bytes()
        # Only audit deployed/scoped client text directories strictly.
        if not (
            low.startswith("image/party/party_data/")
            or low.startswith("image/sinimage/quest/")
            or low.startswith("image/clanimage/help/")
            or low.startswith("image/sinimage/help/")
            or low.startswith("image/sinimage/warpgatedoc/")
            or low.startswith("image/sinimage/event/")
            or low == "image/sinimage/shopall/battlepointsexp.sin"
            or low == "image/sinimage/petdata/petmessage.txt"
        ):
            continue
        try:
            text = raw.decode("ascii")
        except UnicodeDecodeError:
            failures.append(f"Non-ASCII client text: {rel}")
            continue
        pt = PT_TEXT_RE.findall(text)
        if pt:
            failures.append(f"Portuguese words in {rel}: {pt[:5]}")
        if re.search(r"(%d|\d+)\s+won\b", text, re.I):
            failures.append(f"Currency 'won' in {rel}")
    settings_ini = CLIENT / "Settings.ini"
    if settings_ini.is_file():
        st_txt = settings_ini.read_bytes().decode("latin1")
        if re.search(r"(?im)^Macro\d+=SUA ID\b", st_txt):
            failures.append("Portuguese default macro 'SUA ID' in client/Settings.ini")
    return failures


def audit_server_catalogs() -> list[str]:
    failures = []
    # Check all OpenItem/name, Monster/name, NPC/name *.zhoon files on disk.
    for sub in ("OpenItem", "Monster", "NPC"):
        for path in sorted((GS / sub / "name").glob("*.zhoon")):
            rel = path.relative_to(GS).as_posix()
            raw = path.read_bytes()
            if raw.startswith(b"\xef\xbb\xbf"):
                failures.append(f"UTF-8 BOM in {rel}")
            text = raw.decode("latin1")
            jname_found = False
            for idx, line in enumerate(text.splitlines(), 1):
                s = line.strip()
                if not s or s.startswith("//"):
                    continue
                if "no chat found" in s.lower():
                    failures.append(f"Unquoted 'No chat found' in {rel}:{idx}")
                elif s.lower().startswith("*j_chat"):
                    m = re.match(r'^\*J_Chat\s+"([^"]*)"$', s, re.I)
                    if not m or not m.group(1).isascii():
                        failures.append(f"Malformed/non-ASCII *J_Chat in {rel}:{idx}: {s!r}")
                    elif PT_TEXT_RE.search(m.group(1)) or re.search(r"\b(academia de|alvo)\b", m.group(1), re.I):
                        failures.append(f"Portuguese *J_Chat in {rel}:{idx}: {m.group(1)!r}")
                elif s.lower().startswith("*j_name"):
                    m = re.match(r'^\*J_Name\s+"([^"]*)"$', s, re.I)
                    if not m or not m.group(1).isascii() or not (1 <= len(m.group(1)) <= 31):
                        failures.append(f"Malformed *J_Name in {rel}:{idx}: {s!r}")
                    elif PT_CATALOG_NAME_RE.search(m.group(1)):
                        failures.append(f"Portuguese *J_Name in {rel}:{idx}: {m.group(1)!r}")
                    jname_found = True
                elif not s.isascii():
                    failures.append(f"Non-ASCII directive in {rel}:{idx}")
            if not jname_found:
                failures.append(f"Missing *J_Name in {rel}")

    # Check all OpenItem/*.txt, Monster/*.inf, NPC/*.npc have valid .zhoon links or pure-ASCII names.
    for sub, ext in (("OpenItem", ".txt"), ("Monster", ".inf"), ("NPC", ".npc")):
        for path in sorted((GS / sub).glob(f"*{ext}")):
            rel = path.relative_to(GS).as_posix()
            txt = path.read_bytes().decode("latin1")
            z_refs = re.findall(r'name\\([^\s"]+\.zhoon)', txt, re.I)
            if z_refs:
                existing = {p.name.lower() for p in (GS / sub / "name").glob("*.zhoon")}
                for z in z_refs:
                    if z.lower() not in existing:
                        failures.append(f"Broken .zhoon link in {rel}: name\\{z}")
            else:
                jm = re.search(r'(?im)^\s*\*J_NAME\s+"([^"]*)"', txt)
                nm = re.search(r'(?im)^\s*\*Name\s+"([^"]*)"', txt)
                km = re.search(r'(?m)^\s*\*\xc0\xcc\xb8\xa7\s+"([^"]*)"', txt)
                ok = (jm and jm.group(1).isascii()) or (km and km.group(1).isascii()) or (nm and nm.group(1).isascii() and sub == "OpenItem" and jm)
                if not ok:
                    failures.append(f"Unlinked file without ASCII *J_NAME/*이름 in {rel}")

    # Check Welcome.ini has no Portuguese header comment.
    welcome = SERVER / "Server/Welcome.ini"
    if welcome.is_file() and b"de Mensagens" in welcome.read_bytes():
        failures.append("Portuguese comment remained in server/Server/Welcome.ini")

    # Check milter.npc has no active raw Korean chat lines.
    milter = GS / "NPC/milter.npc"
    for idx, line in enumerate(milter.read_bytes().splitlines(), 1):
        if line.lstrip().startswith(b"*\xb4\xeb\xc8\xad"):
            failures.append(f"Active raw Korean chat in NPC/milter.npc:{idx}")

    # Check staged catalog manifest files on disk in server/GameServer/.
    cat_manifest = PHASE / "catalog-en/manifest.tsv"
    if not cat_manifest.is_file():
        failures.append(f"Missing {cat_manifest}")
        return failures
    with cat_manifest.open(encoding="utf-8") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            rel = row["path"]
            if rel in ("NPC/milter.npc", "NPC/Cl\xe9riga.NPC"):
                continue
            p = GS / rel
            if not p.is_file():
                failures.append(f"Missing deployed catalog file: {rel}")
                continue
            raw = p.read_bytes()
            if raw.startswith(b"\xef\xbb\xbf"):
                failures.append(f"BOM in deployed catalog {rel}")
            m = re.search(r'(?im)^\s*\*J_NAME\s+"([^"]*)"', raw.decode("latin1"))
            if not m or not m.group(1).isascii() or not (1 <= len(m.group(1)) <= 31):
                failures.append(f"Bad deployed *J_NAME in {rel}")
            elif PT_CATALOG_NAME_RE.search(m.group(1)):
                failures.append(f"Portuguese catalog name in {rel}: {m.group(1)!r}")
    return failures


def audit_ui_coverage() -> list[str]:
    failures = []
    manifest_path = PHASE / "ui-en/manifest.tsv"
    if not manifest_path.is_file():
        return [f"Missing {manifest_path}"]
    with manifest_path.open(encoding="utf-8") as stream:
        paths = {r["path"].lower() for r in csv.DictReader(stream, delimiter="\t")}
    if len(paths) < 407:
        failures.append(f"Expected >= 407 UI entries, found {len(paths)}")
    sl = [p for p in paths if p.startswith("startimage/login/") and not p.startswith("startimage/login/loading/")]
    if len(sl) < 42:
        failures.append(f"Expected >= 42 StartImage/login UI entries, found {len(sl)}")
    for req in (
        "image/sinimage/indishop/indishop_title.bmp",
        "image/sinimage/skill/magician/3.bmp",
        "image/sinimage/skill/mecha/4.bmp",
    ):
        if req not in paths:
            failures.append(f"Missing staged UI entry: {req}")
    job_titles = [p for p in paths if p.startswith("image/sinimage/skill/") and "/jobtitle/" in p]
    if len(job_titles) != 40:
        failures.append(f"Expected 40 JobTitle UI entries, found {len(job_titles)}")
    gm = [p for p in paths if p.startswith("image/guidemap/") and p.endswith(".bmp")]
    if len(gm) < 63:
        failures.append(f"Expected >= 63 GuideMap UI entries, found {len(gm)}")
    ft = [p for p in paths if p.startswith("field/title/") and p.endswith(".tga")]
    if len(ft) < 53:
        failures.append(f"Expected >= 53 Field/title UI entries, found {len(ft)}")
    exitmenu = CLIENT / "game/GUI/Interface/ExitMenu.tga"
    if not exitmenu.is_file():
        failures.append("Missing deployed ExitMenu.tga")
    else:
        with Image.open(exitmenu) as im:
            if im.size != (128, 64):
                failures.append(f"ExitMenu.tga expected 128x64, got {im.size}")
    return failures


def audit_deploy_integrity() -> list[str]:
    failures = []
    dep = PHASE / "deploy-manifest.tsv"
    if not dep.is_file():
        return [f"Missing {dep}"]
    with dep.open(encoding="utf-8") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            base = CLIENT if row["side"] == "client" else SERVER
            dest = base / row["rel"]
            if not dest.is_file():
                failures.append(f"Missing deployed file: {dest}")
            elif sha256_file(dest) != row["sha256"]:
                failures.append(f"SHA-256 mismatch: {dest}")
    return failures


def main() -> int:
    checks = [
        ("1. Source literals & quests", audit_source),
        ("2. Client text files", audit_client_text),
        ("3. Server NPCs & catalogs", audit_server_catalogs),
        ("4. UI coverage & dimensions", audit_ui_coverage),
        ("5. Deployed SHA-256 integrity", audit_deploy_integrity),
    ]
    total_failures = 0
    for label, fn in checks:
        errs = fn()
        status = "PASS" if not errs else f"FAIL ({len(errs)})"
        print(f"[{status}] {label}")
        for e in errs[:20]:
            print(f"  - {e}")
        if len(errs) > 20:
            print(f"  - ... and {len(errs) - 20} more")
        total_failures += len(errs)
    return 0 if total_failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
