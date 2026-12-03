"""Fichas curtas, índice, destaques (IMPORTANTES.md) e arquivo compactado (.zip) das transcrições.

Rodada 42 · Parte B + Parte D:
- Ficha curta por vídeo em estudos/transcricoes/fichas/AAAA-MM-DD-<slug>.md (<= 40 linhas e <= 2 KB).
- Índice em estudos/transcricoes/INDICE.md (1 linha por vídeo, do mais novo para o mais antigo).
- Destaques em estudos/transcricoes/IMPORTANTES.md (prioridade: carteira > radar <= compra > resto; cripto marcado).
- Arquivo compactado mensal em estudos/transcricoes/arquivo/AAAA-MM.zip (> 60 dias e [x] no FILA.md),
  com conferência byte a byte antes de remover o .md solto.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
import zipfile
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parents[2]
if str(RAIZ / "tools") not in sys.path:
    sys.path.insert(0, str(RAIZ / "tools"))

import carteiras_publicas as cp  # noqa: E402
SAIDA = RAIZ / "estudos" / "transcricoes"
PASTA_FICHAS = SAIDA / "fichas"
PASTA_ARQUIVO = SAIDA / "arquivo"
INDICE = SAIDA / "INDICE.md"
IMPORTANTES = SAIDA / "IMPORTANTES.md"
FILA = SAIDA / "FILA.md"

MAX_LINHAS_FICHA = 40
MAX_BYTES_FICHA = 1980

APELIDOS = {
    "CEMIG": "CMIG4", "TAESA": "TAEE11", "BB SEGURIDADE": "BBSE3", "PETROBRAS": "PETR4",
    "LOG CP": "LOGG3", "TIM": "TIMS3", "ISA ENERGIA": "ISAE4", "ISA CTEEP": "ISAE4",
    "BRADESCO": "BBDC4", "ITAUSA": "ITSA4", "ITAÚSA": "ITSA4", "ITAUZA": "ITSA4", "ITAÚZA": "ITSA4",
    "BANCO DO BRASIL": "BBAS3", "SANEPAR": "SAPR11", "COPASA": "CSMG3", "KLABIN": "KLBN11",
    "MINERADORA VALE": "VALE3", "AÇÕES DA VALE": "VALE3", "WEG": "WEGE3",
    "PORTO SEGURO": "PSSA3", "CAIXA SEGURIDADE": "CXSE3", "CPFL": "CPFE3", "ALUPAR": "ALUP11",
    "COPEL": "CPLE3", "ITAU": "ITUB4", "ITAÚ": "ITUB4", "SANTANDER": "SANB11", "BTG": "BPAC11",
    "MARCOPOLO": "POMO4", "MARCO POLO": "POMO4", "ALLOS": "ALOS3", "RENNER": "LREN3",
    "ASSAI": "ASAI3", "AÇAÍ": "ASAI3", "VIBRA": "VBBR3",
    "LAVVI": "LAVV3", "LAVI": "LAVV3",
    "BR PARTNERS": "BRBI11", "BR PARTNER": "BRBI11", "BERRY PARTNERS": "BRBI11",
    "VULCABRAS": "VULC3", "VULCABRAZ": "VULC3", "VUCABRAS": "VULC3",
    "AXIA": "AXIA3", "ÁXIA": "AXIA3", "AXIA ENERGIA": "AXIA3", "AX ENERGIA": "AXIA3", "AXINERGIA": "AXIA3",
    "KEPLER": "KEPL3",
    "BITCOIN": "BTC", "ETHEREUM": "ETH", "SOLANA": "SOL",
}
CANAIS_CRIPTO = ("investidor 4.20", "investidor moderno", "milionários com cripto", "investcrypto", "defiverso")

_RX_TICKER = re.compile(r"\b([A-Z]{4}\d{1,2})\b")
_RX_CRIPTO = re.compile(r"\b(BTC|ETH|SOL|BITCOIN|ETHEREUM|SOLANA|CRIPTOMOEDAS?|CRIPTO)\b", re.I)
# Exige número + unidade monetária/financeira (%, p.p., R$, bi, mi, mil, x/×, reais/centavos, pontos, X por ação/cota); anos/meses/cotas soltos NÃO contam
_RX_NUMEROS = re.compile(
    r"(?:R\$\s*\d[\d.,]*|\b\d+(?:[.,]\d+)?\s*(?:%|p\.p\.|bi\b|bilh[õo]es|mi\b|milh[õo]es|mil\b|[x×](?=\s|$|[.,;])|pontos?\b)|"
    r"\b\d+(?:[.,]\d+)?\s*(?:reais|centavos)\b|\b\d+(?:[.,]\d+)?\s+por\s+(?:a[çc][ãa]o|cota)\b)",
    re.I,
)
_RX_NUM_PRIO = re.compile(r"\b(?:teto|pre[çc]o|dy|yield|dividend|lucro|guidance|payout|p/vp|reserva|recorrente|ebitda)\b", re.I)
_RX_WHISPER_LIXO_NUM = re.compile(r"\bR,\d+\b")


def _load_js_var(path: Path, var_name: str) -> Any:
    if not path.exists():
        return {}
    txt = path.read_text(encoding="utf-8-sig", errors="replace")
    m = re.search(rf"window\.{re.escape(var_name)}\s*=\s*", txt)
    if not m:
        return {}
    return json.JSONDecoder().raw_decode(txt, m.end())[0]


def _equilibrar_markdown(txt: str) -> str:
    """Remove ** desemparelhado e fecha/descarta parêntese aberto em corte de linha."""
    s = txt.strip()
    if s.count("**") % 2 == 1:
        sem_cauda = re.sub(r"\s*\*\*[^*]*$", "", s).rstrip(" .,;:-—")
        if sem_cauda.count("**") % 2 == 0 and len(sem_cauda) >= 20:
            s = sem_cauda
        else:
            s = s.replace("**", "")
    if s.count("(") > s.count(")"):
        sem_par = re.sub(r"\s*\([^)]*$", "", s).rstrip(" .,;:-—")
        if sem_par.count("(") <= sem_par.count(")") and len(sem_par) >= 35:
            s = sem_par
        else:
            s = s + (")" * (s.count("(") - s.count(")")))
    return s


def _limpar_trecho_tese(txt: str, limite: int = 115) -> str:
    """Limpa marcador de lista preservando **negrito** e corta sem deixar frase ou markdown quebrado."""
    s = re.sub(r"^\s*(?:[-•]+|\*(?!\*))\s*", "", txt or "").strip()
    if len(s) <= limite:
        return _equilibrar_markdown(s)
    pontos = [m.start() for m in re.finditer(r"(?<!\d)\.(?=\s|$)", s[:limite]) if m.start() >= 55]
    if pontos:
        return _equilibrar_markdown(s[: pontos[-1] + 1])
    corte = s[:limite].rsplit(" ", 1)[0].rstrip(".,;:-— ")
    corte = _equilibrar_markdown(corte).rstrip(".,;:-— ")
    return corte + "…"


def _recortar_em_torno_numero(sc: str, max_len: int = 112) -> str | None:
    """Recorta a frase centrando no trecho que casa com _RX_NUMEROS para preservar número+unidade."""
    if _RX_WHISPER_LIXO_NUM.search(sc):
        return None
    m = _RX_NUMEROS.search(sc)
    if not m:
        return None
    if len(sc) <= max_len:
        return sc
    cand = sc[:max_len].rsplit(" ", 1)[0].rstrip(".,;:") + "…"
    if _RX_NUMEROS.search(cand):
        return cand
    larg = max_len - 4
    centro = (m.start() + m.end()) // 2
    ini = max(0, centro - larg // 2)
    fim = min(len(sc), ini + larg)
    if fim - ini < larg:
        ini = max(0, fim - larg)
    if ini > 0:
        sp = sc.find(" ", ini)
        if 0 < sp <= m.start():
            ini = sp + 1
    if fim < len(sc):
        sp = sc.rfind(" ", m.end(), fim)
        if sp > m.end():
            fim = sp
    trecho = ("…" if ini > 0 else "") + sc[ini:fim].strip(" .,;:") + ("…" if fim < len(sc) else "")
    return trecho if _RX_NUMEROS.search(trecho) else None


def _carregar_analises_existentes() -> dict[str, dict[str, Any]]:
    """Indexa análises já feitas em estudos/dossies/, estudos/transcricoes/analises/ e estudos/cripto/resumos/."""
    por_ref: dict[str, dict[str, Any]] = {}
    pastas = [SAIDA / "analises", RAIZ / "estudos" / "dossies", RAIZ / "estudos" / "cripto" / "resumos"]
    for pasta in pastas:
        if not pasta.exists():
            continue
        for p in sorted(pasta.glob("*.md")):
            if p.name.upper() == "README.MD":
                continue
            txt = p.read_text(encoding="utf-8", errors="replace")
            secoes = re.split(r"(?=^#{2,3}\s+)", txt, flags=re.M)
            for sec in secoes:
                mds = re.findall(r"([0-9]{4}-[0-9]{2}-[0-9]{2}-[^\s)`\"']+\.md)", sec)
                yt_ids = re.findall(r"(?:watch\?v=|youtu\.be/|\b)([A-Za-z0-9_-]{11})(?:\b|`)", sec)
                if not mds and not yt_ids:
                    continue
                linhas_uteis = [
                    ln.strip() for ln in sec.splitlines()[1:]
                    if ln.strip() and not ln.strip().startswith(("- **Fonte", "**Fonte", "|---", "| "))
                ]
                decisao = next((ln for ln in linhas_uteis if re.search(r"veredito|decis[aã]o|leitura da casa", ln, re.I)), None)
                bullets = [
                    ("- " + _limpar_trecho_tese(ln, limite=115))
                    for ln in linhas_uteis
                    if ln != decisao and len(ln.strip()) > 20
                ][:3]
                if not bullets and not decisao:
                    continue
                info_an = {
                    "tese": bullets or ["- Ver seção analisada em `" + _rel_path(p) + "`."],
                    "muda": _limpar_trecho_tese(decisao, limite=140) if decisao else f"Analisado em `{_rel_path(p)}`.",
                }
                for key in [*mds, *yt_ids]:
                    por_ref.setdefault(key, info_an)
    return por_ref


def carregar_contexto() -> dict[str, Any]:
    """Lê carteira, radar/tetos, análises existentes e universo de tickers conhecidos do painel."""
    tetos_p = RAIZ / "dados" / "tetos.js"
    mercado_p = RAIZ / "dados" / "mercado.js"
    carteira_raw = _load_js_var(tetos_p, "FEHMIR_CARTEIRA") or {}
    tetos_raw = _load_js_var(tetos_p, "FEHMIR_TETOS") or {}
    mercado_raw = _load_js_var(mercado_p, "FEHMIR_MERCADO") or []

    carteira = {k.upper(): float(v) for k, v in carteira_raw.items() if float(v or 0) > 0}
    tetos = {k.upper(): v for k, v in tetos_raw.items() if isinstance(v, dict)}
    conhecidos = set(carteira) | set(tetos)
    if isinstance(mercado_raw, list):
        for x in mercado_raw:
            if isinstance(x, dict) and x.get("t"):
                conhecidos.add(str(x["t"]).upper())
    conhecidos.update({"BTC", "ETH", "SOL", "VTI", "SCHD", "ITUB4", "ITUB3", "PETR3", "BBDC3", "KLBN11", "SNEL11", "HGCR11", "MCCI11", "PCIP11", "RBRY11", "IRIM11", "LREN3", "ASAI3", "POMO4", "LAVV3", "AXIA3", "BRBI11", "LVBI11", "HSLG11", "PORD11", "CPTS11", "IVVB11", "WRLD11", "SPXB11"})
    return {
        "carteira": carteira,
        "tetos": tetos,
        "conhecidos": conhecidos,
        "analises": _carregar_analises_existentes(),
    }


def _parse_cabecalho(texto: str, nome_arq: str) -> dict[str, str]:
    linhas = texto.splitlines()
    titulo = linhas[0].lstrip("# ").strip() if linhas else nome_arq
    canal, data_pub, duracao, link = "?", nome_arq[:10], "?", ""
    for ln in linhas[1:10]:
        mc = re.match(r"^- Canal:\s*(.+?)\s*·\s*publicado em\s*(\d{4}-\d{2}-\d{2})\s*·\s*dura[çc][aã]o\s*(.+)$", ln)
        if mc:
            canal, data_pub, duracao = mc.group(1).strip(), mc.group(2).strip(), mc.group(3).strip()
        ml = re.match(r"^- Link:\s*(\S+)", ln)
        if ml:
            link = ml.group(1).strip()
    return {"titulo": titulo, "canal": canal, "data": data_pub, "duracao": duracao, "link": link}


def _extrair_blocos(texto: str) -> list[tuple[str, str]]:
    out = []
    for bloco in re.split(r"(?=\*\*\[\d{1,2}:\d{2}(?::\d{2})?\]\*\*)", texto):
        m = re.match(r"\*\*\[(\d{1,2}:\d{2}(?::\d{2})?)\]\*\*\s*(.*)", bloco, re.S)
        if m:
            corpo = re.sub(r"\s+", " ", m.group(2)).strip()
            if corpo:
                out.append((m.group(1), corpo))
    return out


def _detectar_tickers_contagem(texto: str, titulo: str, conhecidos: set[str]) -> tuple[dict[str, int], set[str], bool]:
    """Conta ocorrências de cada ticker no corpo e identifica presença explícita no título."""
    up_texto = texto.upper()
    up_titulo = (titulo or "").upper()
    contagem: dict[str, int] = {}
    no_titulo: set[str] = set()

    for m in _RX_TICKER.finditer(up_texto):
        tk = m.group(1)
        if tk in conhecidos:
            contagem[tk] = contagem.get(tk, 0) + 1
    for m in _RX_TICKER.finditer(up_titulo):
        tk = m.group(1)
        if tk in conhecidos:
            no_titulo.add(tk)

    for nome, tk in APELIDOS.items():
        if tk in ("BTC", "ETH", "SOL") or tk in conhecidos:
            n_hits = len(re.findall(rf"\b{re.escape(nome)}\b", up_texto))
            if n_hits:
                contagem[tk] = contagem.get(tk, 0) + n_hits
            if re.search(rf"\b{re.escape(nome)}\b", up_titulo):
                no_titulo.add(tk)

    n_vale = len(re.findall(r"\bVale\b(?!\s+(?:a\s+pena|muito|cada|o\s+risco|investir|comprar|lembrar|destacar|ressaltar))", texto))
    if n_vale:
        contagem["VALE3"] = contagem.get("VALE3", 0) + n_vale
    if re.search(r"\bVale\b(?!\s+a\s+pena)|\bVALE3\b", titulo or "", re.I):
        no_titulo.add("VALE3")

    eh_cripto = any(k in texto[:300].lower() for k in CANAIS_CRIPTO) or (
        bool(_RX_CRIPTO.search(titulo or texto[:400])) and not any(t not in ("BTC", "ETH", "SOL") for t in contagem)
    )
    if eh_cripto:
        for cr, sym in (("BITCOIN", "BTC"), ("ETHEREUM", "ETH"), ("SOLANA", "SOL")):
            hits_c = len(re.findall(rf"\b{cr}\b", up_texto))
            if hits_c:
                contagem[sym] = max(contagem.get(sym, 0), hits_c)
            if cr in up_titulo:
                no_titulo.add(sym)

    return contagem, no_titulo, eh_cripto


def _ajustar_orcamento(linhas: list[str], max_linhas: int = MAX_LINHAS_FICHA, max_bytes: int = MAX_BYTES_FICHA) -> str:
    """Garante limite estrito de <= 40 linhas e <= 2048 bytes UTF-8."""
    cur = list(linhas[:max_linhas])
    txt = "\n".join(cur).rstrip() + "\n"
    while len(txt.encode("utf-8")) > max_bytes:
        idx_longa = max(range(len(cur)), key=lambda i: len(cur[i]) if cur[i].startswith("- ") else 0)
        if len(cur[idx_longa]) > 95 and cur[idx_longa].startswith("- "):
            cur[idx_longa] = "- " + _limpar_trecho_tese(cur[idx_longa][2:], limite=90)
        elif len(cur) > 12:
            idx_rem = next((i for i in range(len(cur) - 3, 4, -1) if cur[i].startswith("- ")), len(cur) - 1)
            cur.pop(idx_rem)
        else:
            break
        txt = "\n".join(cur[:max_linhas]).rstrip() + "\n"
    if len(txt.encode("utf-8")) > max_bytes:
        raw = txt.encode("utf-8")[: max_bytes - 4].decode("utf-8", errors="ignore").rstrip()
        txt = raw + "…\n"
    return txt


def analisar_transcricao(texto: str, rel_ref: str, ctx: dict[str, Any], sem_analise: bool = False) -> dict[str, Any]:
    """Extrai metadados, ficha estruturada (<=40 linhas / <=2KB) e classificação para IMPORTANTES.md."""
    nome_arq = Path(rel_ref.split("#", 1)[-1]).name
    meta = _parse_cabecalho(texto, nome_arq)
    blocos = _extrair_blocos(texto)
    contagem, no_titulo, eh_cripto = _detectar_tickers_contagem(texto, meta["titulo"], ctx["conhecidos"])
    tickers = sorted(contagem, key=lambda t: (-int(t in no_titulo), -contagem[t], t))

    carteira = ctx["carteira"]
    tetos = ctx["tetos"]
    tks_cart = [t for t in tickers if t in carteira]
    tks_radar = [t for t in tickers if t in tetos and t not in carteira]
    tks_outros = [t for t in tickers if t not in carteira and t not in tetos]

    # Números ditos com timestamp: exige número + unidade no próprio trecho recortado
    cands_num: list[tuple[int, int, str, str]] = []
    for idx, (ts, corpo) in enumerate(blocos):
        for s in re.split(r"(?<=[.!?])\s+", corpo):
            sc = s.strip()
            if len(sc) < 12 or not _RX_NUMEROS.search(sc) or _RX_WHISPER_LIXO_NUM.search(sc):
                continue
            prio_s = (3 if any(t in sc.upper() for t in tickers) else 0) + len(_RX_NUM_PRIO.findall(sc)) + len(_RX_NUMEROS.findall(sc))
            cands_num.append((-prio_s, idx, ts, sc))
    cands_num.sort()
    numeros: list[str] = []
    vistos_ts_num: set[str] = set()
    for _, _, ts, sc in cands_num:
        if ts in vistos_ts_num:
            continue
        trecho = _recortar_em_torno_numero(sc, max_len=112)
        if not trecho:
            continue
        numeros.append(f"- `[{ts}]` {trecho}")
        vistos_ts_num.add(ts)
        if len(numeros) >= 6:
            break

    # Compras e vendas declaradas: usa o mesmo detector de carteiras_publicas.py (fonte única)
    ops: list[str] = []
    _, _, decls = cp.extrair_declaracoes_transcricao(texto, nome_arq, ctx["conhecidos"], somente_rastreados=False)
    agrupadas: dict[tuple[str, str, str], list[str]] = {}
    for ev in decls:
        frase_raw = ev.get("frase") or ev.get("trecho", "")
        chave = (ev["ts"], ev["acao"], frase_raw)
        lst = agrupadas.setdefault(chave, [])
        if ev["ticker"] not in lst:
            lst.append(ev["ticker"])
    for (ts, acao, frase_raw), tks_ev in agrupadas.items():
        lbl_acao = "COMPRA" if acao == "compra" else "VENDA"
        frase_curta = _limpar_trecho_tese(frase_raw, limite=95)
        ops.append(f"- `[{ts}]` **{lbl_acao} `{', '.join(tks_ev)}`** — {frase_curta}")
        if len(ops) >= 4:
            break

    # Juízo ("Pontos da tese" e "O que muda para o Felipe"): só se já houver análise registrada; senão ⏳
    analise_previa = None
    if not sem_analise:
        an_map = ctx.get("analises") or {}
        vid_m = re.search(r"v=([A-Za-z0-9_-]{11})", meta.get("link") or "")
        analise_previa = an_map.get(nome_arq) or (an_map.get(vid_m.group(1)) if vid_m else None)

    if analise_previa:
        pontos_tese = analise_previa["tese"]
        muda = analise_previa["muda"]
    else:
        pontos_tese = ["- ⏳ a preencher na análise"]
        muda = "⏳ a preencher na análise"

    # Classificação de prioridade no IMPORTANTES.md (Ajuste 3):
    # [CARTEIRA] ou [RADAR] exige ticker/empresa no título OU >= 3 menções; passagem vai para [MENÇÃO]
    def _eh_relevante(t: str) -> bool:
        return (t in no_titulo) or (contagem.get(t, 0) >= 3)

    tks_cart_b3_rel = [t for t in tks_cart if t not in ("BTC", "ETH", "SOL") and _eh_relevante(t)]
    tks_radar_rel = [t for t in tks_radar if _eh_relevante(t)]
    radar_barato_rel = [
        t for t in tks_radar_rel
        if tetos[t].get("preco") and tetos[t].get("compra") and float(tetos[t]["preco"]) <= float(tetos[t]["compra"])
    ]

    if eh_cripto and not tks_cart_b3_rel and not tks_radar_rel and _eh_relevante(next((t for t in ("BTC", "ETH", "SOL") if t in contagem), "")):
        prio, prio_lbl = 3, "CRIPTO"
    elif tks_cart_b3_rel:
        prio, prio_lbl = 1, "CARTEIRA"
    elif radar_barato_rel:
        prio, prio_lbl = 2, "RADAR<=COMPRA"
    elif tks_radar_rel:
        prio, prio_lbl = 3, "RADAR"
    elif eh_cripto:
        prio, prio_lbl = 3, "CRIPTO"
    elif tks_cart or tks_radar:
        prio, prio_lbl = 4, "MENÇÃO"
    else:
        prio, prio_lbl = 5, "GERAL"

    # Trecho mais relevante para IMPORTANTES.md (evita [00:00] introdutório)
    tks_principais = tks_cart_b3_rel or tks_radar_rel or tickers[:3]
    melhor_trecho = None
    melhor_score = -1
    for idx, (ts, corpo) in enumerate(blocos):
        for s in re.split(r"(?<=[.!?])\s+", corpo):
            sc = s.strip()
            if len(sc) < 20:
                continue
            sc_up = sc.upper()
            hits_t = sum(sc_up.count(t) for t in tks_principais) + sum(1 for n, t in APELIDOS.items() if t in tks_principais and n in sc_up)
            sc_num = len(_RX_NUMEROS.findall(sc))
            score = hits_t * 4 + sc_num * 2 + (0 if idx == 0 else 1)
            if hits_t > 0 and score > melhor_score:
                melhor_score = score
                txt_tr = sc[:115].rsplit(" ", 1)[0] + "…" if len(sc) > 115 else sc
                melhor_trecho = f"`[{ts}]` {txt_tr}"
    if not melhor_trecho:
        melhor_trecho = (numeros[0].lstrip("- ").strip() if numeros else (f"`[{blocos[1][0]}]` {blocos[1][1][:110]}…" if len(blocos) > 1 else "—"))

    tk_linha = (
        f"carteira: {', '.join(tks_cart) or '—'} | "
        f"radar: {', '.join(tks_radar[:6]) or '—'} | "
        f"outros: {', '.join(tks_outros[:6]) or '—'}"
    )
    linhas_ficha = [
        f"# {meta['titulo'][:85]}",
        f"- Canal: {meta['canal']} · Data: {meta['data']} · Duração: {meta['duracao']}",
        f"- Link: {meta['link'] or '—'}",
        f"- Transcrição: `{rel_ref}`",
        f"- Tickers: {tk_linha}",
        "",
        "## Números ditos",
        *(numeros or ["- Nenhum número com unidade extraído."]),
        "",
        "## Compras e vendas declaradas",
        *(ops or ["- Nenhuma operação declarada explicitamente."]),
        "",
        "## Pontos da tese",
        *pontos_tese,
        "",
        "## O que muda para o Felipe",
        f"- {muda}",
    ]
    ficha_md = _ajustar_orcamento(linhas_ficha)

    return {
        "meta": meta,
        "tickers": tickers,
        "tks_cart": tks_cart,
        "tks_radar": tks_radar,
        "radar_barato": radar_barato_rel,
        "eh_cripto": eh_cripto,
        "prio": prio,
        "prio_lbl": prio_lbl,
        "trecho_imp": melhor_trecho,
        "ficha_md": ficha_md,
        "rel_ref": rel_ref,
    }


def _rel_path(p: Path) -> str:
    for base in (RAIZ, SAIDA):
        try:
            return p.relative_to(base).as_posix()
        except ValueError:
            pass
    return p.as_posix()


def gerar_ficha_para_arquivo(arq_md: Path, ctx: dict[str, Any] | None = None) -> tuple[Path, dict[str, Any]]:
    ctx = ctx or carregar_contexto()
    PASTA_FICHAS.mkdir(parents=True, exist_ok=True)
    texto = arq_md.read_text(encoding="utf-8", errors="replace")
    rel_ref = _rel_path(arq_md)
    info = analisar_transcricao(texto, rel_ref, ctx)
    ficha_path = PASTA_FICHAS / arq_md.name
    ficha_path.write_text(info["ficha_md"], encoding="utf-8", newline="\n")
    return ficha_path, info


def _ler_transcricao_qualquer(nome_arq: str) -> tuple[str, str] | None:
    p_solto = SAIDA / nome_arq
    if p_solto.exists():
        return p_solto.read_text(encoding="utf-8", errors="replace"), _rel_path(p_solto)
    if len(nome_arq) >= 7 and PASTA_ARQUIVO.exists():
        zpath = PASTA_ARQUIVO / f"{nome_arq[:7]}.zip"
        if zpath.exists():
            with zipfile.ZipFile(zpath, "r") as zf:
                if nome_arq in zf.namelist():
                    txt = zf.read(nome_arq).decode("utf-8", errors="replace")
                    return txt, f"{_rel_path(zpath)}#{nome_arq}"
    return None


def reconstruir_indice_e_importantes(gerar_fichas_faltantes: bool = True, regenerar_todas_fichas: bool = False) -> dict[str, int]:
    """Varre todas as transcrições (soltas e em archive/*.zip), gera fichas, INDICE.md e IMPORTANTES.md."""
    ctx = carregar_contexto()
    PASTA_FICHAS.mkdir(parents=True, exist_ok=True)

    # Coleta nomes únicos de vídeos (soltos + arquivados em .zip)
    fontes: dict[str, tuple[str, str]] = {}
    for p in sorted(SAIDA.glob("*.md")):
        if p.name[:4].isdigit():
            fontes[p.name] = (p.read_text(encoding="utf-8", errors="replace"), _rel_path(p))
    if PASTA_ARQUIVO.exists():
        for zp in sorted(PASTA_ARQUIVO.glob("*.zip")):
            with zipfile.ZipFile(zp, "r") as zf:
                for nm in zf.namelist():
                    if nm.endswith(".md") and nm[:4].isdigit() and nm not in fontes:
                        fontes[nm] = (zf.read(nm).decode("utf-8", errors="replace"), f"{_rel_path(zp)}#{nm}")

    itens_indice: list[tuple[str, str, str]] = []
    itens_importantes: list[tuple[int, str, str]] = []
    fichas_criadas = 0

    for nm, (texto, rel_ref) in fontes.items():
        info = analisar_transcricao(texto, rel_ref, ctx)
        ficha_path = PASTA_FICHAS / nm
        if regenerar_todas_fichas or (gerar_fichas_faltantes and not ficha_path.exists()):
            ficha_path.write_text(info["ficha_md"], encoding="utf-8", newline="\n")
            fichas_criadas += 1
        m = info["meta"]
        tks_txt = ", ".join(info["tickers"][:6]) or "—"
        ficha_rel = _rel_path(ficha_path)
        linha_idx = f"- {m['data']} · {m['canal']} · {m['titulo']} · Tickers: {tks_txt} · `{ficha_rel}`"
        itens_indice.append((m["data"], nm, linha_idx))

        if info["tks_cart"] or info["tks_radar"] or info["eh_cripto"]:
            sufixo_cripto = " · **→ sessão de cripto**" if (info["eh_cripto"] and not info["tks_cart"] and not info["tks_radar"]) else ""
            link_str = m["link"] or rel_ref
            linha_imp = (
                f"- **[{info['prio_lbl']}]** {m['data']} · {m['canal']} · {m['titulo']} · "
                f"{link_str} · Tickers: {', '.join(info['tickers'][:6])} · {info['trecho_imp']}{sufixo_cripto}"
            )
            itens_importantes.append((info["prio"], m["data"], linha_imp))

    # Do mais novo para o mais antigo
    itens_indice.sort(key=lambda x: (x[0], x[1]), reverse=True)
    linhas_idx = [
        "# Índice de transcrições (mais novo → mais antigo)",
        "",
        f"- Total indexado: `{len(itens_indice)}` vídeos · Fichas em `estudos/transcricoes/fichas/`.",
        "- Fluxo recomendado: ler índice → abrir ficha curta → só abrir transcrição inteira por timestamp quando necessário.",
        "",
        *[x[2] for x in itens_indice],
        "",
    ]
    INDICE.write_text("\n".join(linhas_idx), encoding="utf-8")

    # IMPORTANTES: prioridade (1 carteira < 2 radar barato < 3 radar/cripto < 4 menção de passagem), depois data mais nova
    itens_importantes.sort(key=lambda x: (x[0], -int(x[1].replace("-", "") or "0")))
    linhas_imp = [
        "# Vídeos importantes para a carteira e radar",
        "",
        "Prioridade: **CARTEIRA** > **RADAR<=COMPRA** > **RADAR / CRIPTO** > **MENÇÃO** (passagem). Atualizado pelo radar diário (`tools/transcricao/videos.py`).",
        "",
        *[x[2] for x in itens_importantes],
        "",
    ]
    IMPORTANTES.write_text("\n".join(linhas_imp), encoding="utf-8")
    return {"total_videos": len(fontes), "fichas_gravadas": fichas_criadas, "importantes": len(itens_importantes)}


def _marcados_lidos_fila() -> set[str]:
    """Lê estudos/transcricoes/FILA.md e retorna nomes de arquivo já marcados com [x]."""
    if not FILA.exists():
        return set()
    lidos: set[str] = set()
    for ln in FILA.read_text(encoding="utf-8", errors="replace").splitlines():
        if not ln.lstrip().startswith("- [x]"):
            continue
        m = re.search(r"`([^`]+\.md)`", ln)
        if m:
            lidos.add(Path(m.group(1)).name)
    return lidos


def compactar_antigas(dias: int = 60, hoje: dt.date | None = None, dry_run: bool = False) -> dict[str, Any]:
    """Compacta transcrições > dias e marcadas [x] no FILA.md em arquivo/AAAA-MM.zip após conferência byte a byte."""
    ref = hoje or dt.date.today()
    lidos = _marcados_lidos_fila()
    elegiveis: list[tuple[str, Path]] = []
    ignorados_nao_lidos = 0

    for p in sorted(SAIDA.glob("*.md")):
        if not re.match(r"^\d{4}-\d{2}-\d{2}-", p.name):
            continue
        try:
            dt_pub = dt.date.fromisoformat(p.name[:10])
        except ValueError:
            continue
        if (ref - dt_pub).days <= dias:
            continue
        if p.name not in lidos:
            ignorados_nao_lidos += 1
            continue
        elegiveis.append((p.name[:7], p))

    if dry_run:
        return {"elegiveis": len(elegiveis), "ignorados_nao_lidos": ignorados_nao_lidos, "arquivados": 0, "zips": []}

    PASTA_ARQUIVO.mkdir(parents=True, exist_ok=True)
    ctx = carregar_contexto()
    por_mes: dict[str, list[Path]] = {}
    for mes, p in elegiveis:
        por_mes.setdefault(mes, []).append(p)

    arquivados = 0
    zips_tocados: list[str] = []
    erros: list[str] = []

    for mes, arquivos in sorted(por_mes.items()):
        zpath = PASTA_ARQUIVO / f"{mes}.zip"
        orig_bytes: dict[str, bytes] = {}
        # Preserva conteúdo já existente no zip do mês + adiciona novos sem duplicar
        existentes: dict[str, bytes] = {}
        if zpath.exists():
            with zipfile.ZipFile(zpath, "r") as zf_old:
                for nm in zf_old.namelist():
                    existentes[nm] = zf_old.read(nm)

        tmp_zip = zpath.with_suffix(".zip.tmp")
        with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf_new:
            for nm, data in existentes.items():
                if nm not in {p.name for p in arquivos}:
                    zf_new.writestr(nm, data)
            for p in arquivos:
                raw = p.read_bytes()
                orig_bytes[p.name] = raw
                zf_new.writestr(p.name, raw)

        # Conferência obrigatória: reabre o zip, verifica integridade e compara byte a byte
        conferido_ok = True
        with zipfile.ZipFile(tmp_zip, "r") as zf_chk:
            if zf_chk.testzip() is not None:
                conferido_ok = False
            else:
                for nm, raw_orig in orig_bytes.items():
                    if nm not in zf_chk.namelist() or zf_chk.read(nm) != raw_orig:
                        conferido_ok = False
                        break

        if not conferido_ok:
            tmp_zip.unlink(missing_ok=True)
            erros.append(f"Falha na conferência byte a byte de {zpath.name} — nenhum .md removido.")
            continue

        tmp_zip.replace(zpath)
        zips_tocados.append(_rel_path(zpath))
        for p in arquivos:
            # Remove apenas após troca atômica e verificação byte a byte
            p.unlink()
            arquivados += 1
            # Atualiza ficha com o caminho dentro do zip
            texto = orig_bytes[p.name].decode("utf-8", errors="replace")
            info = analisar_transcricao(texto, f"{_rel_path(zpath)}#{p.name}", ctx)
            PASTA_FICHAS.mkdir(parents=True, exist_ok=True)
            (PASTA_FICHAS / p.name).write_text(info["ficha_md"], encoding="utf-8", newline="\n")

    reconstruir_indice_e_importantes(gerar_fichas_faltantes=True, regenerar_todas_fichas=False)
    return {
        "elegiveis": len(elegiveis),
        "ignorados_nao_lidos": ignorados_nao_lidos,
        "arquivados": arquivados,
        "zips": zips_tocados,
        "erros": erros,
    }
