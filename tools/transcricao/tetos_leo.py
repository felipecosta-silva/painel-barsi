"""Propositor de tetos do Léo (Geração Dividendos) — spec 014.

Uso:
  python tools/transcricao/tetos_leo.py propor [--arquivos A.md B.md ...] [--dias 30] [--destino dados/tetos_leo.js]
                                              [--privado estudos/transcricoes/TETOS_LEO_PROPOSTAS.md] [--seco]
  python tools/transcricao/tetos_leo.py aprovar <id> [--destino ...] [--privado ...] [--hoje AAAA-MM-DD]

propor  — lê transcrições do canal Geração Dividendos, acha frases com teto/preço justo/compra e um valor em reais e
          grava PROPOSTAS (conferido:false) em window.FEHMIR_TETOS_LEO_PROPOSTAS (dados/tetos_leo.js). Nunca mexe nos
          tetos conferidos. O trecho da fala (≤ 200 caracteres, conteúdo de terceiros) fica só no arquivo privado
          estudos/transcricoes/TETOS_LEO_PROPOSTAS.md; no arquivo público vão só ticker, campo, valor, data, título
          do vídeo e timestamp. Nunca duplica o mesmo id. Proposta igual ao valor já conferido não é gravada.
aprovar — leva uma proposta para o registro do ticker: valor anterior vai para `anteriores`, `conferido: true`,
          META.gerado = hoje; regrava só o bloco do ticker e valida o arquivo carregando-o com Node.

Heurística (plan.md da spec 014): só canal Geração Dividendos; frase com teto|preço justo|valor justo|preço-teto|
só compraria|compraria abaixo|margem de segurança|margem e um valor (R$ opcional, decimal com vírgula) na mesma frase
ou na seguinte; ticker citado na janela, senão o do título; sem ticker ⇒ só log.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
TRANSCRICOES = RAIZ / "estudos" / "transcricoes"
DESTINO = RAIZ / "dados" / "tetos_leo.js"
PRIVADO = TRANSCRICOES / "TETOS_LEO_PROPOSTAS.md"

try:  # mesmos apelidos e leitura de cabeçalho/blocos das fichas (sem dependência de rede)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import fichas as _fichas  # noqa: E402
    APELIDOS = dict(_fichas.APELIDOS)
except Exception:  # noqa: BLE001 — o propositor não pode quebrar o radar
    _fichas = None
    APELIDOS = {"KLABIN": "KLBN11", "BANCO DO BRASIL": "BBAS3", "ITAÚ": "ITUB4", "ITAU": "ITUB4",
                "PETROBRAS": "PETR4", "BRADESCO": "BBDC4", "TAESA": "TAEE11", "CEMIG": "CMIG4"}
APELIDOS.update({"CLABIN": "KLBN11", "CLABINHA": "KLBN11", "CABINHA": "KLBN11"})  # erros comuns da legenda
for _k in ("BITCOIN", "ETHEREUM", "SOLANA"):
    APELIDOS.pop(_k, None)

RX_GATILHO = re.compile(r"(pre[çc]o[\s-]*teto|pre[çc]os?\s*tetos?|teto|pre[çc]o\s+justo|valor\s+justo|s[óo]\s+compraria|"
                        r"compraria\s+abaixo|compraria|teria\s+que\s+comprar|s[óo]\s+compro|margem\s+de\s+seguran[çc]a|margem)", re.I)
RX_COMPRA = re.compile(r"(compraria|comprar|compro|margem)", re.I)
RX_VALOR = re.compile(r"(?:R\$\s?)?(?<![\d.,])(\d{1,4}),(\d{2})(?![\d%])(?!\s*(?:%|por\s*cento|bi\b|bilh|mi\b|milh))", re.I)
RX_CLASSE = re.compile(r"^(?:\s*,?\s*(?:R\$\s?)?\d{1,4},\d{2})*\s*(?:na|da|para a)?\s*(?:preferencial|ordin[áa]ria|PN|ON|unit)\b", re.I)
RX_TICKER = re.compile(r"\b([A-Z]{4}\d{1,2})\b")
RX_TS = re.compile(r"\*\*\[(\d{1,2}:\d{2}(?::\d{2})?)\]\*\*\s*")
RX_BLOCO_JS = r'^  "{t}": \{{\n.*?^  \}}(,?)[ \t]*$'


def _norm(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s or "") if unicodedata.category(c) != "Mn").lower()


# ---------------- leitura do arquivo público ----------------

def carregar_js(destino: Path) -> dict:
    """Carrega dados/tetos_leo.js com Node (o arquivo é JS escrito à mão) e devolve META, TETOS e PROPOSTAS."""
    cod = ("global.window={};require(process.argv[1]);process.stdout.write(JSON.stringify({meta:window.FEHMIR_TETOS_LEO_META||{},"
           "tetos:window.FEHMIR_TETOS_LEO||{},propostas:window.FEHMIR_TETOS_LEO_PROPOSTAS||[]}))")
    out = subprocess.run(["node", "-e", cod, str(Path(destino).resolve())], capture_output=True, text=True,
                         encoding="utf-8", timeout=60, stdin=subprocess.DEVNULL)
    if out.returncode != 0:
        raise RuntimeError(f"tetos_leo.js não carrega no Node: {out.stderr.strip()[:300]}")
    return json.loads(out.stdout)


def _js_str(v) -> str:
    return json.dumps(v, ensure_ascii=False)


def _js_val(k, v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)) and k in ("teto", "compra"):
        return f"{float(v):.2f}"
    if isinstance(v, (int, float)):
        return str(int(v)) if float(v).is_integer() else str(v)
    if isinstance(v, dict):
        return "{ " + ", ".join(f"{kk}: {_js_val(kk, vv)}" for kk, vv in v.items()) + " }"
    if isinstance(v, list):
        if not v:
            return "[]"
        return "[\n" + ",\n".join("      " + _js_val(k, x) for x in v) + "\n    ]"
    if v is None:
        return "null"
    return _js_str(v)


def bloco_js(reg: dict) -> str:
    """Serializa um registro no mesmo estilo do arquivo escrito à mão."""
    linhas = [f'  {_js_str(reg["t"])}: {{', f'    t: {_js_str(reg["t"])}, classe: {_js_str(reg.get("classe", "acao"))},']
    corpo = [f"    {k}: {_js_val(k, v)}" for k, v in reg.items() if k not in ("t", "classe")]
    return "\n".join(linhas + [",\n".join(corpo), "  }"]) if corpo else "\n".join(linhas + ["  }"])


def regravar_propostas(texto: str, propostas: list[dict]) -> str:
    novo = "window.FEHMIR_TETOS_LEO_PROPOSTAS = [\n" + ",\n".join("  " + json.dumps(p, ensure_ascii=False) for p in propostas)
    novo += ("\n" if propostas else "") + "];"
    rx = re.compile(r"window\.FEHMIR_TETOS_LEO_PROPOSTAS\s*=\s*\[.*?\];", re.S)
    if rx.search(texto):
        return rx.sub(lambda _m: novo, texto, count=1)
    return texto.rstrip("\n") + "\n\n" + novo + "\n"


def gravar_validando(destino: Path, texto: str) -> None:
    antigo = destino.read_text(encoding="utf-8") if destino.exists() else None
    destino.write_text(texto, encoding="utf-8", newline="")
    try:
        carregar_js(destino)
    except Exception:
        if antigo is not None:
            destino.write_text(antigo, encoding="utf-8", newline="")
        raise


# ---------------- privado (trecho) ----------------

def ids_privados(privado: Path) -> set[str]:
    if not privado.exists():
        return set()
    out = set()
    for ln in privado.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^- \[[ xX]\] (\S+) · ", ln)
        if m:
            out.add(m.group(1))
    return out


def anexar_privado(privado: Path, props: list[dict]) -> None:
    privado.parent.mkdir(parents=True, exist_ok=True)
    novo = not privado.exists()
    with privado.open("a", encoding="utf-8", newline="\n") as f:
        if novo:
            f.write("# Propostas de teto/compra do Léo (privado: contém trecho da fala)\n\n"
                    "Aprovar: `python tools/transcricao/tetos_leo.py aprovar <id>` (marca [x] aqui e grava em dados/tetos_leo.js).\n\n")
        for p in props:
            valor = f"{p['valor']:.2f}".replace(".", ",")
            f.write(f"- [ ] {p['id']} · {p['t']} · {p['campo']} · R$ {valor} · {p['data']} · {p['video']} · {p['timestamp']} · \"{p.get('_trecho', '')}\"\n")


def marcar_privado(privado: Path, pid: str) -> None:
    if not privado.exists():
        return
    linhas = privado.read_text(encoding="utf-8").splitlines(keepends=True)
    for i, ln in enumerate(linhas):
        if ln.startswith(f"- [ ] {pid} · "):
            linhas[i] = "- [x] " + ln[6:]
    privado.write_text("".join(linhas), encoding="utf-8", newline="")


# ---------------- extração ----------------

def cabecalho(texto: str, nome: str) -> dict:
    if _fichas is not None:
        return _fichas._parse_cabecalho(texto, nome)
    linhas = texto.splitlines()
    titulo = linhas[0].lstrip("# ").strip() if linhas else nome
    canal, data = "?", nome[:10]
    for ln in linhas[1:10]:
        mc = re.match(r"^- Canal:\s*(.+?)\s*·\s*publicado em\s*(\d{4}-\d{2}-\d{2})", ln)
        if mc:
            canal, data = mc.group(1).strip(), mc.group(2)
    return {"titulo": titulo, "canal": canal, "data": data}


def eh_leo(cab: dict) -> bool:
    return "geracao dividendos" in _norm(cab.get("canal", ""))


def _frases(texto: str) -> list[tuple[str, str, str]]:
    """[(ts_inicio, ts_fim, frase)]: frases do corpo; a frase que atravessa dois blocos leva o intervalo dos dois."""
    partes = RX_TS.split(texto)
    blocos = [(partes[i], re.sub(r"\s+", " ", partes[i + 1]).strip()) for i in range(1, len(partes) - 1, 2)]
    out: list[tuple[str, str, str]] = []
    pend = None  # frase sem ponto final que continua no bloco seguinte
    for ts, corpo in blocos:
        pedacos = [p.strip() for p in re.split(r"(?<=[.!?])\s+", corpo) if p.strip()]
        for j, fr in enumerate(pedacos):
            if pend is not None and j == 0:
                fr = pend[1] + " " + fr
                ini = pend[0]
                pend = None
            else:
                ini = ts
            if j == len(pedacos) - 1 and not re.search(r"[.!?]$", fr):
                pend = (ini, fr)
                continue
            out.append((ini, ts, fr))
    if pend is not None:
        out.append((pend[0], pend[0], pend[1]))
    return out


def _ticker_em(texto: str, conhecidos: set[str]) -> str | None:
    up = (texto or "").upper()
    for m in RX_TICKER.finditer(up):
        if m.group(1) in conhecidos or not conhecidos:
            return m.group(1)
    melhor = None
    for nome, tk in APELIDOS.items():
        m = re.search(rf"\b{re.escape(nome)}\b", up)
        if m and (melhor is None or m.start() < melhor[0]):
            melhor = (m.start(), tk)
    return melhor[1] if melhor else None


def extrair(arq: Path, conhecidos: set[str] | None = None) -> tuple[dict, list[dict]]:
    texto = arq.read_text(encoding="utf-8")
    cab = cabecalho(texto, arq.name)
    if not eh_leo(cab):
        return cab, []
    conhecidos = conhecidos or set()
    tk_titulo = _ticker_em(cab["titulo"], conhecidos)
    frases = _frases(texto)
    props, vistos = [], set()
    for i, (ini, fim, fr) in enumerate(frases):
        gats = list(RX_GATILHO.finditer(fr))
        if not gats:
            continue
        janela, mv, ts_fim = fr, RX_VALOR.search(fr), fim
        if mv:  # gatilho mais próximo antes do valor; sem nenhum antes, o primeiro depois
            antes = [x for x in gats if x.start() < mv.start()]
            g = antes[-1] if antes else gats[0]
        else:
            g = gats[-1]
            if i + 1 < len(frases) and not RX_GATILHO.search(frases[i + 1][2]):
                janela = fr + " " + frases[i + 1][2]
                mv = RX_VALOR.search(frases[i + 1][2])
                ts_fim = frases[i + 1][1]
        if not mv:
            continue
        if RX_CLASSE.match(janela[mv.end():mv.end() + 40]):
            continue  # valor de outra classe da ação (PN/ON/unit): ambíguo, fica para leitura humana
        valor = float(f"{mv.group(1)},{mv.group(2)}".replace(",", "."))
        if valor <= 0:
            continue
        tk = _ticker_em(janela, conhecidos) or tk_titulo
        if not tk:
            print(f"  · sem ticker: {arq.name} [{ini}] valor {valor:.2f}")
            continue
        campo = "compra" if RX_COMPRA.search(g.group(0)) else "teto"
        chave = (tk, campo, round(valor, 2))
        if chave in vistos:
            continue
        vistos.add(chave)
        ts = f"[{ini}]" if ini == ts_fim else f"[{ini}–{ts_fim}]"
        props.append({"id": f"{arq.name}#{ini}#{campo}#{valor:.2f}", "t": tk, "campo": campo, "valor": round(valor, 2),
                      "data": cab["data"], "video": cab["titulo"][:160], "timestamp": ts,
                      "estado": "a conferir", "conferido": False, "_trecho": janela[:200]})
    return cab, props


def _arquivos_padrao(dias: int, hoje: dt.date) -> list[Path]:
    if not TRANSCRICOES.exists():
        return []
    lim = (hoje - dt.timedelta(days=dias)).isoformat()
    return sorted(p for p in TRANSCRICOES.glob("20??-??-??-*.md") if p.name[:10] >= lim)


def propor(arquivos: list[Path], destino: Path = DESTINO, privado: Path = PRIVADO, seco: bool = False) -> list[dict]:
    dados = carregar_js(destino)
    tetos, existentes = dados["tetos"], dados["propostas"]
    conhecidos = set(tetos) | set(APELIDOS.values())
    ja = {p.get("id") for p in existentes} | ids_privados(privado)
    novas = []
    for arq in arquivos:
        try:
            _cab, props = extrair(Path(arq), conhecidos)
        except Exception as ex:  # noqa: BLE001
            print(f"  ! {Path(arq).name}: {ex}")
            continue
        for p in props:
            if p["id"] in ja:
                continue
            atual = tetos.get(p["t"]) or {}
            if atual.get("conferido") is not False and atual.get(p["campo"]) and abs(float(atual[p["campo"]]) - p["valor"]) < 0.005:
                print(f"  = {p['t']} {p['campo']} {p['valor']:.2f} já conferido no arquivo ({p['id']})")
                continue
            ja.add(p["id"])
            novas.append(p)
    for p in novas:
        print(f"  + proposta {p['id']} · {p['t']} · {p['campo']} R$ {p['valor']:.2f} · {p['timestamp']}")
    if novas and not seco:
        publicas = existentes + [{k: v for k, v in p.items() if not k.startswith("_")} for p in novas]
        gravar_validando(destino, regravar_propostas(destino.read_text(encoding="utf-8"), publicas))
        anexar_privado(privado, novas)
    print(f"OK propor: {len(novas)} nova(s){' (seco: nada gravado)' if seco else ''}")
    return novas


def aprovar(pid: str, destino: Path = DESTINO, privado: Path = PRIVADO, hoje: str | None = None) -> dict:
    hoje = hoje or dt.date.today().isoformat()
    dados = carregar_js(destino)
    prop = next((p for p in dados["propostas"] if p.get("id") == pid), None)
    if not prop:
        raise SystemExit(f"proposta não encontrada: {pid}")
    t, campo, valor = prop["t"], prop["campo"], float(prop["valor"])
    reg = dict(dados["tetos"].get(t) or {})
    texto = destino.read_text(encoding="utf-8")
    if not reg:
        if campo != "teto":
            raise SystemExit(f"{t} não tem registro: aprove primeiro um teto (compra sozinha não forma linha válida)")
        reg = {"t": t, "classe": "fii" if re.search(r"1[123]$", t) else "acao", "teto": valor, "metodo": "a preencher",
               "data": prop["data"], "video": prop["video"], "timestamp": prop["timestamp"]}
    else:
        ant = list(reg.get("anteriores") or [])
        if campo == "teto":
            ant.append({k: v for k, v in (("teto", reg.get("teto")), ("data", reg.get("data")), ("video", reg.get("video")),
                                          ("timestamp", reg.get("timestamp")), ("metodo", reg.get("metodo"))) if v is not None})
            reg.update({"teto": valor, "data": prop["data"], "video": prop["video"], "timestamp": prop["timestamp"]})
        else:
            if reg.get("compra"):
                ant.append({k: v for k, v in (("compra", reg.get("compra")), ("data", reg.get("data_compra") or reg.get("data")),
                                              ("video", reg.get("video_compra") or reg.get("video")),
                                              ("timestamp", reg.get("timestamp_compra") or reg.get("timestamp"))) if v is not None})
            reg.update({"compra": valor, "data_compra": prop["data"], "video_compra": prop["video"],
                        "timestamp_compra": prop["timestamp"]})
        reg.pop("anteriores", None)
        reg["conferido"] = True
        if ant:
            reg["anteriores"] = ant
    reg["conferido"] = True
    novo_bloco = bloco_js(reg)
    rx = re.compile(RX_BLOCO_JS.format(t=re.escape(t)), re.S | re.M)
    m = rx.search(texto)
    if m:
        texto = texto[:m.start()] + novo_bloco + m.group(1) + texto[m.end():]
    else:  # ticker novo: entra antes do fechamento do objeto principal
        mf = re.search(r"\n\};\s*\n\s*window\.FEHMIR_TETOS_LEO_PROPOSTAS", texto) or re.search(r"\n\};", texto)
        texto = texto[:mf.start()] + ",\n" + novo_bloco + texto[mf.start():]
    texto = re.sub(r'(window\.FEHMIR_TETOS_LEO_META\s*=\s*\{.*?gerado:\s*)"[^"]*"', lambda mm: mm.group(1) + f'"{hoje}"', texto, count=1, flags=re.S)
    restantes = [p for p in dados["propostas"] if p.get("id") != pid]
    texto = regravar_propostas(texto, restantes)
    gravar_validando(destino, texto)
    marcar_privado(privado, pid)
    print(f"OK aprovar: {t} {campo} = {valor:.2f} (conferido:true; gerado {hoje})")
    return reg


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("propor")
    p1.add_argument("--arquivos", nargs="*")
    p1.add_argument("--dias", type=int, default=30)
    p1.add_argument("--hoje")
    p1.add_argument("--destino", default=str(DESTINO))
    p1.add_argument("--privado", default=str(PRIVADO))
    p1.add_argument("--seco", action="store_true")
    p2 = sub.add_parser("aprovar")
    p2.add_argument("id")
    p2.add_argument("--hoje")
    p2.add_argument("--destino", default=str(DESTINO))
    p2.add_argument("--privado", default=str(PRIVADO))
    a = ap.parse_args(argv)
    if a.cmd == "propor":
        hoje = dt.date.fromisoformat(a.hoje) if a.hoje else dt.date.today()
        arqs = [Path(x) for x in a.arquivos] if a.arquivos else _arquivos_padrao(a.dias, hoje)
        propor(arqs, Path(a.destino), Path(a.privado), seco=a.seco)
    else:
        aprovar(a.id, Path(a.destino), Path(a.privado), a.hoje)


if __name__ == "__main__":
    main()
