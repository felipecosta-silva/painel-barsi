"""Vigia semanal das carteiras públicas (Investidor10 + declarações em transcrições).

Rodada 42 · Parte A:
- Coleta posições do Investidor10 (Diego Bechara peso 3 + 40 carteiras de elite agregadas)
  e atualiza "carteiras declaradas" dos YouTubers de peso 3 e 2 a partir de estudos/transcricoes/.
- Salva snapshot em scratch/carteiras/AAAA-MM-DD.json (nunca sobrescreve com snapshot vazio).
- Compara com o snapshot anterior (ou scratch/carteiras_referencia.json na 1ª rodada) e grava
  estudos/carteiras/AAAA-MM-DD-mudancas.md com destaques e cruzamento contra carteira/radar do Felipe.

Privacidade: identidades/IDs das 40 carteiras comuns ficam apenas em scratch/ e nunca vão para estudos/.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import json
import re
import statistics
import sys
import time
import unicodedata
import urllib.request
from collections import defaultdict
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parent.parent
SCRATCH = RAIZ / "scratch"
PASTA_SNAPSHOTS = SCRATCH / "carteiras"
PASTA_ESTUDOS_CART = RAIZ / "estudos" / "carteiras"
PASTA_TRANSCRICOES = RAIZ / "estudos" / "transcricoes"
REF_PADRAO = SCRATCH / "carteiras_referencia.json"
ELITE_FONTES = SCRATCH / "investidor10_final_analysis.json"

HEADERS_I10 = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://investidor10.com.br/wallet/",
}
SKIP_TYPES_I10 = {"Treasure", "FixedIncome", "FixedIncomeInternational", "Pension"}
DEFAULT_TYPES_I10 = ["Ticker", "Fii", "Etf", "EtfInternational", "Stock", "Reit", "Crypto", "Bdr"]

CRIADORES_META = {
    "diego_bechara": {"nome": "Diego Bechara (A Cara da Riqueza)", "peso": 3},
    "leo_geracao_dividendos": {"nome": "Léo (Geração Dividendos)", "peso": 3},
    "mateus_tiofiis": {"nome": "Mateus Lima (TioFiis)", "peso": 3},
    "beca_alcantara": {"nome": "Beca Alcântara", "peso": 2},
    "adan_paulo": {"nome": "Adan Paulo (Adapta Partners)", "peso": 2},
    "nicolas_agnezi": {"nome": "Nícolas Agnezi", "peso": 2},
}

CANAIS_TRANSCRICAO = {
    "leo_geracao_dividendos": ("geracao dividendos", "geração dividendos"),
    "mateus_tiofiis": ("tiofiis", "mateus lima"),
    "beca_alcantara": ("beca alcantara", "beca alcântara"),
    "adan_paulo": ("adan paulo", "adapta partners"),
    "nicolas_agnezi": ("nicolas agnezi", "nícolas agnezi"),
}

APELIDOS_TICKER = {
    "CEMIG": "CMIG4", "TAESA": "TAEE11", "BB SEGURIDADE": "BBSE3", "PETROBRAS": "PETR4",
    "LOG CP": "LOGG3", "TIM": "TIMS3", "ISA ENERGIA": "ISAE4", "BRADESCO": "BBDC4",
    "ITAUSA": "ITSA4", "ITAUZA": "ITSA4", "BANCO DO BRASIL": "BBAS3", "SANEPAR": "SAPR11", "COPASA": "CSMG3",
    "KLABIN": "KLBN11", "MINERADORA VALE": "VALE3", "ACOES DA VALE": "VALE3", "PORTO SEGURO": "PSSA3", "CAIXA SEGURIDADE": "CXSE3",
    "CPFL": "CPFE3", "ALUPAR": "ALUP11", "COPEL": "CPLE3", "ITAU": "ITUB4",
    "BTG": "BPAC11", "BR PARTNERS": "BRBI11", "BR PARTNER": "BRBI11", "BERRY PARTNERS": "BRBI11",
    "MARCOPOLO": "POMO4", "MARCO POLO": "POMO4",
    "VULCABRAS": "VULC3", "VULCABRAZ": "VULC3", "VUCABRAS": "VULC3",
    "LAVVI": "LAVV3", "LAVI": "LAVV3",
    "AXIA": "AXIA3", "AXIA ENERGIA": "AXIA3", "AX ENERGIA": "AXIA3", "AXINERGIA": "AXIA3",
    "KEPLER": "KEPL3", "BITCOIN": "BTC",
}


def _norm(txt: str) -> str:
    return unicodedata.normalize("NFKD", txt or "").encode("ascii", "ignore").decode().casefold().strip()


def _load_js_var(path: Path, var_name: str) -> Any:
    if not path.exists():
        return {}
    txt = path.read_text(encoding="utf-8-sig", errors="replace")
    m = re.search(rf"window\.{re.escape(var_name)}\s*=\s*", txt)
    if not m:
        return {}
    return json.JSONDecoder().raw_decode(txt, m.end())[0]


def carregar_contexto_painel() -> dict[str, Any]:
    """Lê carteira do Felipe, tetos do radar e preços atuais do painel."""
    tetos_path = RAIZ / "dados" / "tetos.js"
    mercado_path = RAIZ / "dados" / "mercado.js"
    hist_path = RAIZ / "dados" / "historico.js"

    carteira = _load_js_var(tetos_path, "FEHMIR_CARTEIRA") or {}
    tetos = _load_js_var(tetos_path, "FEHMIR_TETOS") or {}
    mercado = _load_js_var(mercado_path, "FEHMIR_MERCADO") or []
    hist_txt = hist_path.read_text(encoding="utf-8", errors="replace") if hist_path.exists() else ""

    precos: dict[str, float] = {}
    universo_tickers: set[str] = set()
    for tk, v in carteira.items():
        if float(v or 0) > 0:
            universo_tickers.add(tk.upper())
    for tk, info in tetos.items():
        universo_tickers.add(tk.upper())
        if isinstance(info, dict) and info.get("preco") is not None:
            precos[tk.upper()] = float(info["preco"])
    if isinstance(mercado, list):
        for item in mercado:
            if not isinstance(item, dict):
                continue
            tk = str(item.get("t") or "").upper().strip()
            if tk:
                universo_tickers.add(tk)
                if item.get("p") is not None and tk not in precos:
                    precos[tk] = float(item["p"])
    for tk in list(universo_tickers):
        if tk not in precos and hist_txt:
            m = re.search(r'"' + re.escape(tk) + r'":\{[^}]*"c":\[([^\]]+)\]', hist_txt)
            if m:
                vals = [x for x in m.group(1).split(",") if x]
                if vals:
                    try:
                        precos[tk] = float(vals[-1])
                    except ValueError:
                        pass

    return {
        "carteira": {k.upper(): float(v) for k, v in carteira.items() if float(v or 0) > 0},
        "tetos": {k.upper(): v for k, v in tetos.items() if isinstance(v, dict)},
        "precos": precos,
        "tickers_conhecidos": universo_tickers,
    }


def _fetch_json(url: str, retries: int = 3, timeout: int = 20) -> Any:
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS_I10)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8", errors="replace"))
        except Exception:
            if i == retries - 1:
                return None
            time.sleep(0.5 * (i + 1))
    return None


_RX_ID_CARTEIRA = re.compile(r"\bcarteira\s+\d{4,}\b", re.I)
_CLASSES_RF_ALIASES = {"TREASURE", "FIXEDINCOME", "FIXEDINCOMEINTERNATIONAL", "PENSION", "RENDA FIXA", "RENDA_FIXA", "RF"}


def _sanitizar_fonte(txt: str | None, nome_autor: str) -> str:
    """Remove qualquer ID numérico de carteira herdado do baseline antes de ir para estudos/."""
    s = (txt or "").strip()
    if not s or _RX_ID_CARTEIRA.search(s):
        return f"{nome_autor} · Investidor10"
    return s


def _extrair_carteira_i10(wid: str, puladas_out: set[str] | None = None) -> tuple[bool, dict[str, dict[str, Any]]]:
    """Busca posições abertas de uma carteira pública do Investidor10 via API proxy."""
    info = _fetch_json(f"https://investidor10.com.br/wallet/api/proxy/wallet-app/summary/info/{wid}")
    metrics = _fetch_json(
        f"https://investidor10.com.br/wallet/api/proxy/wallet-app/summary/metrics/{wid}?type=with-earnings&raw=1"
    )
    if info is None and metrics is None:
        return False, {}

    wallet_eq = float((metrics or {}).get("equity") or 0) or 0.0
    ct = (info or {}).get("current_types") or DEFAULT_TYPES_I10
    ctypes = list(ct.values()) if isinstance(ct, dict) else (list(ct) if isinstance(ct, list) else DEFAULT_TYPES_I10)

    posicoes: dict[str, dict[str, Any]] = {}
    alguem_ok = False
    for ctype in ctypes:
        if ctype in SKIP_TYPES_I10:
            if puladas_out is not None:
                puladas_out.add(ctype)
            continue
        start = 0
        while True:
            url = (
                f"https://investidor10.com.br/wallet/api/proxy/wallet-app/summary/actives/"
                f"{wid}/{ctype}?raw=1&selected_wallet_currency=BRL&api_version=v2&start={start}&length=100"
            )
            data = _fetch_json(url)
            if data is None:
                break
            alguem_ok = True
            rows = data.get("data")
            if not isinstance(rows, list) or not rows:
                break
            for row in rows:
                tk = str(row.get("ticker") or row.get("ticker_name") or "").upper().strip()
                if not tk:
                    continue
                qty = float(row.get("quantity") or 0)
                if qty <= 0:
                    continue
                eq_val = row.get("equity_brl") or row.get("equity_total") or row.get("equity") or row.get("total") or 0
                eq_f = float(eq_val or 0)
                pct_raw = row.get("percent_wallet")
                if isinstance(pct_raw, str):
                    pct_raw = pct_raw.replace("%", "").replace(",", ".").strip()
                if pct_raw not in (None, ""):
                    peso = float(pct_raw)
                elif wallet_eq > 0 and eq_f > 0:
                    peso = (eq_f / wallet_eq) * 100.0
                else:
                    peso = 0.0
                avg_p = row.get("avg_price")
                cur_p = row.get("current_price")
                posicoes[tk] = {
                    "ticker": tk,
                    "classe": ctype,
                    "wallet_id": wid,
                    "peso_pct": round(peso, 2),
                    "pm": round(float(avg_p), 2) if avg_p not in (None, "") else None,
                    "preco_i10": round(float(cur_p), 2) if cur_p not in (None, "") else None,
                    "equity_brl": round(eq_f, 2),
                    "status": "detem_i10",
                    "confianca": "confirmada",
                    "fonte": "Diego Bechara · Investidor10",
                }
            if len(rows) < 100:
                break
            start += 100

    return alguem_ok, posicoes


def coletar_diego_bechara(sem_resposta: list[str]) -> dict[str, Any]:
    """Une as carteiras públicas 102165 e 379819 do Diego Bechara (peso 3 contado 1x/ativo)."""
    unificado: dict[str, dict[str, Any]] = {}
    puladas: set[str] = set()
    carteiras_falhas: list[str] = []
    carteiras_ok: list[str] = []
    for wid in ("102165", "379819"):
        ok, pos = _extrair_carteira_i10(wid, puladas_out=puladas)
        if not ok:
            carteiras_falhas.append(wid)
            continue
        carteiras_ok.append(wid)
        for tk, item in pos.items():
            if tk not in unificado or wid == "102165":
                unificado[tk] = item
    if carteiras_falhas:
        sem_resposta.append(f"Investidor10 Diego Bechara: {len(carteiras_falhas)} carteira(s) sem resposta (não coletado)")
    return {
        "id": "diego_bechara",
        "nome": CRIADORES_META["diego_bechara"]["nome"],
        "peso": 3,
        "fonte_tipo": "Investidor10 público",
        "classes_nao_coletadas": sorted(puladas | (SKIP_TYPES_I10 & {"Treasure", "FixedIncome"})),
        "carteiras_ok": carteiras_ok,
        "carteiras_falhas": carteiras_falhas,
        "posicoes": sorted(unificado.values(), key=lambda x: -(x.get("peso_pct") or 0)),
    }


def coletar_elite_i10(sem_resposta: list[str]) -> dict[str, Any]:
    """Coleta e agrega as 40 carteiras de elite do Investidor10 sem vazar IDs em estudos/."""
    if not ELITE_FONTES.exists():
        sem_resposta.append("Investidor10 elite sem resposta (lista base ausente em scratch/)")
        return {"total_carteiras": 0, "carteiras_ok": 0, "ranking_agregado": []}

    raw = json.loads(ELITE_FONTES.read_text(encoding="utf-8"))
    wallets = [str(w["wallet_id"]) for w in raw.get("elite", []) if w.get("wallet_id")]
    if not wallets:
        sem_resposta.append("Investidor10 elite sem resposta (nenhum wallet_id)")
        return {"total_carteiras": 0, "carteiras_ok": 0, "ranking_agregado": []}

    resultados: dict[str, dict[str, dict[str, Any]]] = {}
    falhas = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        futs = {pool.submit(_extrair_carteira_i10, wid): wid for wid in wallets}
        for fut in concurrent.futures.as_completed(futs):
            wid = futs[fut]
            try:
                ok, pos = fut.result()
                if ok and pos:
                    resultados[wid] = pos
                else:
                    falhas += 1
            except Exception:
                falhas += 1

    if falhas:
        sem_resposta.append(f"Investidor10 elite: {falhas}/{len(wallets)} carteira(s) sem resposta")
    if not resultados:
        return {"total_carteiras": len(wallets), "carteiras_ok": 0, "ranking_agregado": []}

    por_tk: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for pos in resultados.values():
        for tk, item in pos.items():
            por_tk[tk].append(item)

    n_ok = len(resultados)
    ranking = []
    for tk, itens in por_tk.items():
        pesos = [float(x["peso_pct"]) for x in itens if x.get("peso_pct") is not None]
        pms = [float(x["pm"]) for x in itens if x.get("pm") and float(x["pm"]) > 0]
        ranking.append({
            "ticker": tk,
            "tipos": sorted({str(x.get("classe") or "Ticker") for x in itens}),
            "n_carteiras": len(itens),
            "pct_carteiras": round(100.0 * len(itens) / n_ok, 1),
            "peso_medio_detentores_pct": round(sum(pesos) / len(pesos), 2) if pesos else 0.0,
            "peso_medio_geral_pct": round(sum(pesos) / n_ok, 2) if pesos else 0.0,
            "pm_mediano": round(statistics.median(pms), 2) if pms else None,
        })
    ranking.sort(key=lambda x: (-x["n_carteiras"], -x["peso_medio_detentores_pct"], x["ticker"]))
    return {
        "total_carteiras": len(wallets),
        "carteiras_ok": n_ok,
        "peso_por_carteira": round(1.0 / n_ok, 4),
        "ranking_agregado": ranking,
    }


_RX_VERBO_COMPRA = re.compile(
    r"\b(?:comprei|compramos|aportei|aportamos|aumentei|aumentamos|reforcei|refor[çc]amos|"
    r"adicionei|adicionamos|coloquei na carteira|entrei em|continuo comprando|venho comprando|"
    r"(?:a\s+gente\s+fez|fiz(?:emos)?)\s+(?:uma\s+|algumas?\s+)?(?:compras?|aportes?)|"
    r"(?:eu|n[oó]s)\s+(?:estou|estamos)\s+comprando)\b",
    re.I,
)
_RX_VERBO_VENDA = re.compile(
    r"\b(?:vendi\s+parte|vendi|vendemos|zerei|zeramos|encerrei|encerramos|reduzi(?:mos)?|sa[íi] de|sa[íi]mos de|"
    r"fiz(?:emos)?\s+(?:uma\s+)?venda|realizei|realizamos|posic[õo]es?\s+(?:finalizada|encerrada)s?|"
    r"deixam o (?:nosso )?portf[oó]lio|tirei da carteira)\b",
    re.I,
)
_RX_DESCARTAR = re.compile(
    r"\b(?:voc[êe]s?|se eu|se voc[êe]|vou|vamos ver|nos pr[óo]ximos|cuidado|quem|deveria|poderia|"
    r"valeria|comprando as a[çc][õo]es da|se cair|se bater|se chegar|imagina|exemplo|digamos|"
    r"compraria|venderia|irei|farei|teria|faria|seria|n[ãa]o vou|n[ãa]o pretendo|n[ãa]o vendi|"
    r"jamais vender|nunca vender|por que vender)\b",
    re.I,
)
_RX_PRECO = re.compile(
    r"(?:R\$\s*|pre[çc]o\s+de\s+|cotad[ao]\s+a\s+|casa\s+(?:de|dos?)\s+|compr(?:ei|amos)\s+a\s+)(\d{1,4}(?:\.\d{3})*(?:,\d{1,2}|\.\d{1,2})?)"
    r"|\b(\d{1,4}(?:,\d{1,2})?)\s*reais\b",
    re.I,
)
_RX_RECENTE = re.compile(r"\b(?:recente(?:mente)?|agora|este\s+m[êe]s|neste\s+m[êe]s|novembro|dezembro|hoje)\b", re.I)
_RX_TICKER = re.compile(r"\b([A-Z]{4}\d{1,2})\b")
_RX_TITULO_CARTEIRA = re.compile(r"\b(?:carteira|aportes|rumo aos 100k|adeus inss)\b", re.I)


def _identificar_criador_transcricao(canal_txt: str) -> str | None:
    """Identifica o ID do criador rastreado a partir do campo Canal da transcrição."""
    cn = _norm(canal_txt)
    for cid, chaves in CANAIS_TRANSCRICAO.items():
        if any(_norm(ch) in cn for ch in chaves):
            return cid
    return None


def _parse_preco_br(txt: str) -> float | None:
    s = re.sub(r"[^\d.,]", "", txt or "").strip(".,")
    if not s:
        return None
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        v = float(s)
        return v if v > 0 else None
    except ValueError:
        return None


def _distancia_palavras(s: str, span_v: tuple[int, int], span_t: tuple[int, int]) -> int:
    """Conta quantas palavras separam o verbo da menção ao ativo na mesma frase."""
    ini = min(span_v[1], span_t[1])
    fim = max(span_v[0], span_t[0])
    if fim <= ini:
        return 0
    return len(re.findall(r"\S+", s[ini:fim]))


def extrair_declaracoes_frase(
    s_clean: str,
    tickers_conhecidos: set[str],
    titulo: str = "",
    data_pub: str = "",
    ts: str = "00:00",
    nome_arquivo: str = "",
) -> list[dict[str, Any]]:
    """Extrai compras/vendas declaradas em 1ª pessoa numa única frase, exigindo <= 12 palavras do ativo."""
    if len(s_clean) < 10 or _RX_DESCARTAR.search(s_clean):
        return []

    m_comp = _RX_VERBO_COMPRA.search(s_clean)
    m_vend = _RX_VERBO_VENDA.search(s_clean)
    if not (m_comp or m_vend):
        return []

    # Encontra ocorrências de tickers e apelidos com sua posição exata na frase
    achados: list[tuple[str, tuple[int, int]]] = []
    for m in _RX_TICKER.finditer(s_clean.upper()):
        tk = m.group(1)
        if tk in tickers_conhecidos:
            achados.append((tk, m.span()))
    sn = _norm(s_clean).upper()
    for nome_emp, tk_alias in APELIDOS_TICKER.items():
        for m in re.finditer(rf"\b{re.escape(nome_emp)}\b", sn):
            achados.append((tk_alias, m.span()))

    precos: list[float] = []
    for g1, g2 in _RX_PRECO.findall(s_clean):
        p = _parse_preco_br(g1 or g2)
        if p is not None:
            precos.append(p)

    out: list[dict[str, Any]] = []
    for acao, verbo_match in (("compra", m_comp), ("venda", m_vend)):
        if not verbo_match:
            continue
        vistos: set[str] = set()
        for tk, span_t in achados:
            if tk in vistos:
                continue
            if _distancia_palavras(s_clean, verbo_match.span(), span_t) > 12:
                continue
            vistos.add(tk)
            indicio_titulo = bool(titulo and (tk in titulo.upper() or _RX_TITULO_CARTEIRA.search(titulo)))
            out.append({
                "ticker": tk,
                "acao": acao,
                "data": data_pub,
                "ts": ts,
                "arquivo": nome_arquivo,
                "frase": s_clean,
                "preco_ref": precos[0] if precos else None,
                "fonte": f"{nome_arquivo} [{ts}]",
                "trecho": f"[{ts}] \"{s_clean[:140]}\"",
                "indicio_titulo": indicio_titulo,
                "conflito_video": False,
            })
    return out


def extrair_declaracoes_transcricao(
    texto: str, nome_arquivo: str, tickers_conhecidos: set[str], somente_rastreados: bool = True
) -> tuple[str | None, str | None, list[dict[str, Any]]]:
    """Extrai declarações objetivas de compra/venda em transcrições do YouTube (fonte única para carteiras e fichas)."""
    linhas = texto.splitlines()
    titulo = linhas[0].lstrip("# ").strip() if linhas else nome_arquivo
    m_canal = re.search(r"^- Canal:\s*(.+?)\s*·\s*publicado em\s*(\d{4}-\d{2}-\d{2})", texto, re.M)
    if not m_canal:
        if somente_rastreados:
            return None, None, []
        cid, data_pub = None, ""
    else:
        cid = _identificar_criador_transcricao(m_canal.group(1))
        data_pub = m_canal.group(2)
        if not cid and somente_rastreados:
            return None, data_pub, []

    declaracoes: list[dict[str, Any]] = []
    blocos = re.split(r"(?=\*\*\[\d{1,2}:\d{2}(?::\d{2})?\]\*\*)", texto)
    for bloco in blocos:
        m_ts = re.match(r"\*\*\[(\d{1,2}:\d{2}(?::\d{2})?)\]\*\*", bloco)
        if not m_ts:
            continue
        ts = m_ts.group(1)
        for sent in re.split(r"[.!?;\n]+", bloco[m_ts.end():]):
            declaracoes.extend(
                extrair_declaracoes_frase(
                    sent.strip(), tickers_conhecidos, titulo=titulo, data_pub=data_pub, ts=ts, nome_arquivo=nome_arquivo
                )
            )

    # Regra 2a: se no mesmo vídeo há menção de compra e venda do mesmo ticker, marca conflito -> a_conferir
    acoes_por_tk: dict[str, set[str]] = defaultdict(set)
    for ev in declaracoes:
        acoes_por_tk[ev["ticker"]].add(ev["acao"])
    for ev in declaracoes:
        if len(acoes_por_tk[ev["ticker"]]) > 1:
            ev["conflito_video"] = True
    return cid, data_pub, declaracoes


def _eh_compra_antiga_desconto(ev: dict[str, Any], preco_atual: float | None) -> bool:
    """Regra 2c: compra no passado com preço >25% abaixo do atual e sem marca temporal recente vai para a_conferir."""
    if ev.get("acao") != "compra" or not preco_atual or preco_atual <= 0:
        return False
    p_ref = ev.get("preco_ref")
    if p_ref is None or float(p_ref) <= 0:
        return False
    if (float(preco_atual) - float(p_ref)) / float(preco_atual) <= 0.25:
        return False
    return not _RX_RECENTE.search(str(ev.get("frase") or ev.get("trecho") or ""))


def atualizar_criadores_declarados(
    base_anterior: dict[str, Any] | None,
    tickers_conhecidos: set[str],
    data_corte: str,
    precos_atuais: dict[str, float] | None = None,
    pasta_transcricoes: Path | None = None,
) -> list[dict[str, Any]]:
    """Mantém carteiras declaradas dos criadores sem carteira pública a partir das transcrições."""
    mapa_ant: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    if base_anterior:
        for c in base_anterior.get("criadores", []):
            cid = c.get("id")
            if cid and cid != "diego_bechara":
                for p in c.get("posicoes", []):
                    tk = str(p.get("ticker") or "").upper().strip()
                    if tk and p.get("status") != "vendeu":
                        mapa_ant[cid][tk] = dict(p)

    pasta = pasta_transcricoes or PASTA_TRANSCRICOES
    arquivos = sorted(p for p in pasta.glob("*.md") if p.name[:4].isdigit())
    novos_eventos: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for arq in arquivos:
        if arq.name[:10] <= data_corte:
            continue
        txt = arq.read_text(encoding="utf-8", errors="replace")
        cid, _, decls = extrair_declaracoes_transcricao(txt, arq.name, tickers_conhecidos)
        if cid and decls:
            novos_eventos[cid].extend(decls)

    criadores_out = []
    for cid in ("leo_geracao_dividendos", "mateus_tiofiis", "beca_alcantara", "adan_paulo", "nicolas_agnezi"):
        pos_map = dict(mapa_ant.get(cid, {}))
        por_tk: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for ev in novos_eventos.get(cid, []):
            por_tk[ev["ticker"]].append(ev)

        vendidos_rodada: list[dict[str, Any]] = []
        for tk, todos_evs in sorted(por_tk.items()):
            acoes_tk = {x["acao"] for x in todos_evs}
            conflito_tk = len(acoes_tk) > 1 or any(x.get("conflito_video") for x in todos_evs)
            evs_compra = [x for x in todos_evs if x["acao"] == "compra"]
            evs_venda = [x for x in todos_evs if x["acao"] == "venda"]

            if conflito_tk:
                ev_ref = todos_evs[-1]
                prev = pos_map.get(tk) or {
                    "ticker": tk,
                    "classe": "Fii" if tk.endswith("11") and not tk.endswith("B11") else "Acao",
                }
                prev["status"] = "detem_ou_comprou"
                prev["confianca"] = "a_conferir"
                prev["conflito"] = True
                prev["indicios"] = len(todos_evs)
                prev["fonte"] = ev_ref["fonte"]
                prev["trecho"] = ev_ref["trecho"]
                pos_map[tk] = prev
                continue

            if evs_venda and not evs_compra:
                ev_ref = evs_venda[-1]
                indicios = len(evs_venda) + (1 if any(x.get("indicio_titulo") for x in evs_venda) else 0)
                confianca = "confirmada" if indicios >= 2 else "a_conferir"
                pos_map.pop(tk, None)
                vendidos_rodada.append({
                    "ticker": tk,
                    "classe": "Fii" if tk.endswith("11") and not tk.endswith("B11") else "Acao",
                    "status": "vendeu",
                    "confianca": confianca,
                    "indicios": indicios,
                    "preco_ref": ev_ref.get("preco_ref"),
                    "pm": ev_ref.get("preco_ref"),
                    "fonte": ev_ref["fonte"],
                    "trecho": ev_ref["trecho"],
                })
            elif evs_compra:
                preco_at = (precos_atuais or {}).get(tk)
                so_antigas = all(_eh_compra_antiga_desconto(x, preco_at) for x in evs_compra)
                indicios = len(evs_compra) + (1 if any(x.get("indicio_titulo") for x in evs_compra) else 0)
                confianca = "a_conferir" if so_antigas else ("confirmada" if (indicios >= 2 or tk in mapa_ant.get(cid, {})) else "a_conferir")
                ev_ref = evs_compra[-1]
                prev = pos_map.get(tk) or {
                    "ticker": tk,
                    "classe": "Fii" if tk.endswith("11") and not tk.endswith("B11") else "Acao",
                }
                prev["status"] = "detem_ou_comprou"
                prev["confianca"] = confianca
                prev["indicios"] = indicios
                if ev_ref.get("preco_ref") is not None:
                    prev["preco_ref"] = ev_ref["preco_ref"]
                    if not prev.get("pm"):
                        prev["pm"] = ev_ref["preco_ref"]
                prev["fonte"] = ev_ref["fonte"]
                prev["trecho"] = ev_ref["trecho"]
                pos_map[tk] = prev

        meta = CRIADORES_META[cid]
        posicoes_lista = sorted(pos_map.values(), key=lambda x: x.get("ticker", "")) + sorted(
            vendidos_rodada, key=lambda x: x.get("ticker", "")
        )
        criadores_out.append({
            "id": cid,
            "nome": meta["nome"],
            "peso": meta["peso"],
            "fonte_tipo": "YouTube transcrições locais (carteira declarada)",
            "posicoes": posicoes_lista,
        })
    return criadores_out


def carregar_snapshot_anterior(alvo_data: str, contra: Path | None = None) -> tuple[str | None, dict[str, Any] | None]:
    if contra is not None:
        if contra.exists():
            return contra.name, json.loads(contra.read_text(encoding="utf-8"))
        return None, None

    if PASTA_SNAPSHOTS.exists():
        cands = sorted(p for p in PASTA_SNAPSHOTS.glob("*.json") if p.stem < alvo_data)
        if cands:
            escolhido = cands[-1]
            return escolhido.name, json.loads(escolhido.read_text(encoding="utf-8"))

    if REF_PADRAO.exists():
        return REF_PADRAO.name, json.loads(REF_PADRAO.read_text(encoding="utf-8"))
    return None, None


def _ctx_ativo(tk: str, pm_deles: float | None, ctx: dict[str, Any]) -> dict[str, Any]:
    t = tk.upper()
    na_carteira = t in ctx.get("carteira", {})
    teto_obj = ctx.get("tetos", {}).get(t)
    no_radar = teto_obj is not None
    preco = (teto_obj or {}).get("preco") or ctx.get("precos", {}).get(t)
    compra = (teto_obj or {}).get("compra")
    teto = (teto_obj or {}).get("teto")
    return {
        "na_carteira": na_carteira,
        "no_radar": no_radar,
        "preco": round(float(preco), 2) if preco is not None else None,
        "compra": round(float(compra), 2) if compra is not None else None,
        "teto": round(float(teto), 2) if teto is not None else None,
        "pm_deles": round(float(pm_deles), 2) if pm_deles is not None else None,
    }


def comparar_snapshots(
    anterior: dict[str, Any] | None, atual: dict[str, Any], ctx: dict[str, Any]
) -> dict[str, Any]:
    """Compara dois snapshots e devolve mudanças por criador, elite e destaques."""
    mudancas_criadores: list[dict[str, Any]] = []
    entradas_por_ticker: dict[str, list[dict[str, Any]]] = defaultdict(list)
    destaques_carteira: list[str] = []
    destaques_vendas_p3: list[str] = []

    ant_map = {c["id"]: c for c in (anterior or {}).get("criadores", []) if c.get("id")}
    for c_atu in atual.get("criadores", []):
        cid = c_atu["id"]
        nome = c_atu.get("nome") or CRIADORES_META.get(cid, {}).get("nome", cid)
        peso_c = int(c_atu.get("peso") or CRIADORES_META.get(cid, {}).get("peso", 1))
        c_ant = ant_map.get(cid, {"posicoes": []})

        pos_ant = {
            str(p["ticker"]).upper(): p
            for p in c_ant.get("posicoes", [])
            if p.get("ticker") and p.get("status") != "vendeu"
        }
        pos_atu_todas = {str(p["ticker"]).upper(): p for p in c_atu.get("posicoes", []) if p.get("ticker")}
        pos_atu = {tk: p for tk, p in pos_atu_todas.items() if p.get("status") != "vendeu"}
        vendidos_expl = {tk: p for tk, p in pos_atu_todas.items() if p.get("status") == "vendeu"}

        entradas, saidas, pesos_alt, a_conferir, nao_coletados = [], [], [], [], []
        nao_col_classes = {str(c).strip().upper() for c in (c_atu.get("classes_nao_coletadas") or []) if c}
        falhas_wid = {str(w).strip() for w in (c_atu.get("carteiras_falhas") or []) if w}
        classes_ant_rf = {
            str(p.get("classe") or "").strip().upper()
            for p in pos_ant.values()
            if str(p.get("classe") or "").strip().upper() in _CLASSES_RF_ALIASES
        }
        classes_atu_rf = {
            str(p.get("classe") or "").strip().upper()
            for p in pos_atu.values()
            if str(p.get("classe") or "").strip().upper() in _CLASSES_RF_ALIASES
        }
        classes_coletadas_exp = {str(c).strip().upper() for c in (c_atu.get("classes_coletadas") or []) if c}
        # Se o baseline tem Renda Fixa/Tesouro e o snapshot atual não trouxe nenhuma posição dessa classe (sem coleta explícita), não comparar
        if not classes_coletadas_exp.intersection(_CLASSES_RF_ALIASES):
            nao_col_classes |= (classes_ant_rf - classes_atu_rf)

        for tk in sorted(set(pos_atu) - set(pos_ant)):
            p = pos_atu[tk]
            pm_d = p.get("pm") or p.get("preco_ref")
            info = _ctx_ativo(tk, pm_d, ctx)
            trecho_or_fonte = _sanitizar_fonte(p.get("trecho") or p.get("fonte"), nome)
            conf = p.get("confianca", "confirmada")
            info.update({
                "ticker": tk,
                "peso_pct": p.get("peso_pct"),
                "fonte": trecho_or_fonte,
                "confianca": conf,
            })
            if conf == "a_conferir":
                a_conferir.append(info)
                continue
            entradas.append(info)
            if peso_c >= 2:
                entradas_por_ticker[tk].append({"criador": nome, "peso": peso_c, **info})
            if info["na_carteira"]:
                destaques_carteira.append(f"**{tk}** (na sua carteira) — **ENTRADA** de **{nome}** (peso {peso_c})")

        for tk in sorted((set(pos_ant) - set(pos_atu)) | set(vendidos_expl)):
            p = vendidos_expl.get(tk) or pos_ant[tk]
            if tk not in vendidos_expl:
                cls_p = str(p.get("classe") or "").strip().upper()
                wid_p = str(p.get("wallet_id") or "").strip()
                if cls_p in nao_col_classes or (wid_p and wid_p in falhas_wid):
                    nao_coletados.append(tk)
                    continue
            pm_d = p.get("pm") or p.get("preco_ref")
            info = _ctx_ativo(tk, pm_d, ctx)
            trecho_or_fonte = _sanitizar_fonte(p.get("trecho") or p.get("fonte"), nome)
            conf = p.get("confianca", "confirmada")
            info.update({"ticker": tk, "peso_pct": p.get("peso_pct"), "fonte": trecho_or_fonte, "confianca": conf})
            saidas.append(info)
            if conf != "a_conferir" and info["na_carteira"]:
                msg_c = f"**{tk}** (na sua carteira) — **SAÍDA** em **{nome}** (peso {peso_c})"
                destaques_carteira.append(msg_c)
                if peso_c >= 3:
                    destaques_vendas_p3.append(f"**{tk}** vendido por **{nome}** (peso 3) enquanto está na carteira do Felipe")

        for tk in sorted(set(pos_atu) & set(pos_ant)):
            if pos_atu[tk].get("conflito"):
                pm_d = pos_atu[tk].get("pm") or pos_atu[tk].get("preco_ref")
                info = _ctx_ativo(tk, pm_d, ctx)
                info.update({
                    "ticker": tk,
                    "peso_pct": pos_atu[tk].get("peso_pct"),
                    "fonte": _sanitizar_fonte(pos_atu[tk].get("trecho") or pos_atu[tk].get("fonte"), nome),
                    "confianca": "a_conferir",
                })
                a_conferir.append(info)
                continue
            w_ant = pos_ant[tk].get("peso_pct")
            w_atu = pos_atu[tk].get("peso_pct")
            if w_ant is not None and w_atu is not None:
                diff = round(float(w_atu) - float(w_ant), 2)
                if abs(diff) > 0.5:
                    pm_d = pos_atu[tk].get("pm") or pos_atu[tk].get("preco_ref")
                    info = _ctx_ativo(tk, pm_d, ctx)
                    info.update({
                        "ticker": tk, "peso_ant": w_ant, "peso_atu": w_atu, "diff": diff,
                        "fonte": _sanitizar_fonte(pos_atu[tk].get("trecho") or pos_atu[tk].get("fonte"), nome),
                    })
                    pesos_alt.append(info)
                    if info["na_carteira"]:
                        destaques_carteira.append(
                            f"**{tk}** (na sua carteira) — peso em **{nome}** mudou `{w_ant:.2f}% → {w_atu:.2f}%` ({diff:+.2f} p.p.)"
                        )

        mudancas_criadores.append({
            "id": cid, "nome": nome, "peso": peso_c,
            "entradas": entradas, "saidas": saidas, "pesos_alt": pesos_alt,
            "a_conferir": a_conferir, "nao_coletados": nao_coletados,
        })

    # Elite agregada
    ant_el = {str(x["ticker"]).upper(): x for x in ((anterior or {}).get("elite_investidor10") or {}).get("ranking_agregado", []) if x.get("ticker")}
    atu_el = {str(x["ticker"]).upper(): x for x in (atual.get("elite_investidor10") or {}).get("ranking_agregado", []) if x.get("ticker")}
    elite_diffs = []
    for tk in sorted(set(ant_el) | set(atu_el)):
        n_ant = int(ant_el.get(tk, {}).get("n_carteiras", 0))
        n_atu = int(atu_el.get(tk, {}).get("n_carteiras", 0))
        w_ant = float(ant_el.get(tk, {}).get("peso_medio_detentores_pct") or 0)
        w_atu = float(atu_el.get(tk, {}).get("peso_medio_detentores_pct") or 0)
        dn = n_atu - n_ant
        dw = round(w_atu - w_ant, 2)
        if dn != 0 or abs(dw) > 0.5:
            pm_d = (atu_el.get(tk) or ant_el.get(tk) or {}).get("pm_mediano")
            info = _ctx_ativo(tk, pm_d, ctx)
            info.update({"ticker": tk, "n_ant": n_ant, "n_atu": n_atu, "dn": dn, "w_ant": w_ant, "w_atu": w_atu, "dw": dw})
            elite_diffs.append(info)
            if info["na_carteira"] and dn != 0:
                sinal = f"+{dn}" if dn > 0 else str(dn)
                acao = "compraram" if dn > 0 else "venderam"
                destaques_carteira.append(f"**{tk}** (na sua carteira) — `{sinal}` carteiras de elite {acao} (`{n_ant} → {n_atu}`)")

    elite_diffs.sort(key=lambda x: (-abs(x["dn"]), -abs(x["dw"]), x["ticker"]))

    novos_2mais = []
    for tk, lst in sorted(entradas_por_ticker.items()):
        if len(lst) >= 2:
            nomes = ", ".join(f"{x['criador']} (p{x['peso']})" for x in lst)
            novos_2mais.append(f"**{tk}** — entrada simultânea em {len(lst)} YouTubers: {nomes}")

    return {
        "criadores": mudancas_criadores,
        "elite": elite_diffs,
        "destaques": {
            "carteira": destaques_carteira,
            "novos_2mais": novos_2mais,
            "vendas_p3": destaques_vendas_p3,
        },
    }


def _fmt_num(v: float | None, prefixo: str = "R$ ") -> str:
    if v is None:
        return "n/d"
    return f"{prefixo}{v:.2f}".replace(".", ",")


def _linha_ctx(item: dict[str, Any]) -> str:
    cart = "CARTEIRA" if item["na_carteira"] else ("Radar" if item["no_radar"] else "fora")
    comp = f"{_fmt_num(item['preco'])} vs compra {_fmt_num(item['compra'])}" if item["compra"] is not None else _fmt_num(item["preco"])
    if item["pm_deles"] is not None and item["compra"] is not None:
        dif_pm = ((item["pm_deles"] / item["compra"]) - 1) * 100
        pm_txt = f"PM deles {_fmt_num(item['pm_deles'])} ({dif_pm:+.1f}% vs compra)"
    elif item["pm_deles"] is not None:
        pm_txt = f"PM deles {_fmt_num(item['pm_deles'])}"
    else:
        pm_txt = "PM n/d"
    return f"[{cart}] · {comp} · {pm_txt}"


def formatar_relatorio_mudancas(
    data_str: str,
    anterior_nome: str | None,
    atual: dict[str, Any],
    diff: dict[str, Any],
) -> str:
    """Gera o Markdown estudos/carteiras/AAAA-MM-DD-mudancas.md."""
    linhas = [
        f"# Mudanças nas carteiras públicas ({data_str})",
        "",
        f"- Gerado em: `{atual.get('gerado_em', data_str)}`",
        f"- Comparado contra: `{anterior_nome or 'nenhum snapshot anterior (1ª coleta)'}`",
        "",
    ]

    sem_resp = atual.get("fontes_sem_resposta") or []
    if sem_resp:
        linhas.append("> ⚠️ **Fontes sem resposta nesta coleta:**")
        for s in sem_resp:
            linhas.append(f"> - {s}")
        linhas.append("")

    dest = diff["destaques"]
    linhas.append("## Destaques")
    linhas.append("### 1. Mudanças em ativos da carteira do Felipe")
    linhas.extend([f"- {x}" for x in dest["carteira"]] or ["- Nenhuma mudança detectada em ativos da carteira nesta coleta."])
    linhas.append("")
    linhas.append("### 2. Ativo novo com 2+ YouTubers (peso ≥ 2)")
    linhas.extend([f"- {x}" for x in dest["novos_2mais"]] or ["- Nenhum ativo novo entrou simultaneamente em 2+ YouTubers nesta rodada."])
    linhas.append("")
    linhas.append("### 3. Venda de YouTuber peso 3 de ativo que o Felipe tem")
    linhas.extend([f"- {x}" for x in dest["vendas_p3"]] or ["- Nenhuma venda de YouTuber peso 3 em ativo da carteira."])
    linhas.append("")

    linhas.append("## Por YouTuber (pesos 3 e 2)")
    for c in diff["criadores"]:
        nao_col = c.get("nao_coletados") or []
        total_c = len(c["entradas"]) + len(c["saidas"]) + len(c["pesos_alt"]) + len(c.get("a_conferir") or []) + len(nao_col)
        linhas.append(f"### {c['nome']} (peso {c['peso']})")
        if total_c == 0:
            linhas.append("- Sem entradas, saídas ou variação de peso > 0,5 p.p. em relação ao snapshot anterior.")
            linhas.append("")
            continue
        for x in c["entradas"]:
            linhas.append(f"- **ENTRADA `{x['ticker']}`** ({_linha_ctx(x)}) — {_sanitizar_fonte(x.get('fonte'), c['nome'])}")
        for x in c["saidas"]:
            linhas.append(f"- **SAÍDA `{x['ticker']}`** ({_linha_ctx(x)}) — {_sanitizar_fonte(x.get('fonte'), c['nome'])}")
        for x in c["pesos_alt"]:
            linhas.append(f"- **PESO `{x['ticker']}`**: {x['peso_ant']:.2f}% → {x['peso_atu']:.2f}% ({x['diff']:+.2f} p.p.) · {_linha_ctx(x)} — {_sanitizar_fonte(x.get('fonte'), c['nome'])}")
        for x in c.get("a_conferir") or []:
            linhas.append(f"- *[a conferir]* `{x['ticker']}` ({_linha_ctx(x)}) — {_sanitizar_fonte(x.get('fonte'), c['nome'])}")
        if nao_col:
            linhas.append(f"- *(não coletado nesta rodada — classe/carteira não comparada para saída: {', '.join(nao_col)})*")
        linhas.append("")

    linhas.append("## Carteiras de elite Investidor10 (agregado)")
    el_meta = atual.get("elite_investidor10") or {}
    linhas.append(f"- Carteiras válidas nesta coleta: `{el_meta.get('carteiras_ok', 0)}/{el_meta.get('total_carteiras', 0)}`")
    if not diff["elite"]:
        linhas.append("- Sem alteração de contagem ou peso médio > 0,5 p.p.")
    else:
        for x in diff["elite"][:40]:
            partes = []
            if x["dn"] > 0:
                partes.append(f"+{x['dn']} carteiras de elite compraram {x['ticker']} ({x['n_ant']} → {x['n_atu']})")
            elif x["dn"] < 0:
                partes.append(f"{x['dn']} carteiras de elite venderam {x['ticker']} ({x['n_ant']} → {x['n_atu']})")
            if abs(x["dw"]) > 0.5:
                partes.append(f"peso médio {x['w_ant']:.2f}% → {x['w_atu']:.2f}% ({x['dw']:+.2f} p.p.)")
            linhas.append(f"- **`{x['ticker']}`**: {'; '.join(partes)} · {_linha_ctx(x)}")
    linhas.append("")
    return "\n".join(linhas)


def snapshot_valido(snap: dict[str, Any] | None) -> bool:
    if not isinstance(snap, dict):
        return False
    criadores = snap.get("criadores") or []
    total_pos = sum(len(c.get("posicoes") or []) for c in criadores if isinstance(c, dict))
    n_el = len(((snap.get("elite_investidor10") or {}).get("ranking_agregado") or []))
    return total_pos > 0 and (len(criadores) > 0 or n_el > 0)


def salvar_snapshot_seguro(destino: Path, snap: dict[str, Any]) -> bool:
    """Nunca grava snapshot vazio por cima de dados existentes."""
    if not snapshot_valido(snap):
        return False
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(snap, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(destino)
    return True


def executar_coleta(data_str: str | None = None, contra: Path | None = None) -> tuple[Path | None, Path | None]:
    hoje_str = data_str or dt.date.today().strftime("%Y-%m-%d")
    ctx = carregar_contexto_painel()
    ant_nome, ant_snap = carregar_snapshot_anterior(hoje_str, contra=contra)

    sem_resposta: list[str] = []
    diego = coletar_diego_bechara(sem_resposta)
    elite = coletar_elite_i10(sem_resposta)

    # Se Diego ou elite vierem 100% vazios por falha total de rede, reaproveita do snapshot anterior sem derrubar o resto
    if not diego["posicoes"] and ant_snap:
        ant_diego = next((c for c in ant_snap.get("criadores", []) if c.get("id") == "diego_bechara"), None)
        if ant_diego and ant_diego.get("posicoes"):
            diego = dict(ant_diego)
            sem_resposta.append("Investidor10 Diego Bechara: mantido snapshot anterior por falha total")
    if not elite.get("ranking_agregado") and ant_snap:
        ant_el = ant_snap.get("elite_investidor10") or {}
        if ant_el.get("ranking_agregado"):
            elite = dict(ant_el)
            sem_resposta.append("Investidor10 elite: mantido snapshot anterior por falha total")

    data_corte = "2026-11-24"
    if ant_snap and ant_snap.get("gerado_em"):
        data_corte = str(ant_snap["gerado_em"])[:10]

    precos_atuais = dict(ctx.get("precos", {}))
    for tk, t_obj in (ctx.get("tetos") or {}).items():
        if isinstance(t_obj, dict) and t_obj.get("preco"):
            precos_atuais[tk] = float(t_obj["preco"])
    outros = atualizar_criadores_declarados(
        ant_snap, ctx["tickers_conhecidos"], data_corte, precos_atuais=precos_atuais
    )
    atual = {
        "gerado_em": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "fontes_sem_resposta": sem_resposta,
        "criadores": [diego, *outros],
        "elite_investidor10": elite,
    }

    arq_snap = PASTA_SNAPSHOTS / f"{hoje_str}.json"
    if not salvar_snapshot_seguro(arq_snap, atual):
        print("ERRO: snapshot coletado vazio — arquivo existente preservado.", file=sys.stderr)
        return None, None

    diff = comparar_snapshots(ant_snap, atual, ctx)
    rel = formatar_relatorio_mudancas(hoje_str, ant_nome, atual, diff)
    PASTA_ESTUDOS_CART.mkdir(parents=True, exist_ok=True)
    arq_rel = PASTA_ESTUDOS_CART / f"{hoje_str}-mudancas.md"
    arq_rel.write_text(rel, encoding="utf-8")
    print(f"OK snapshot gravado em {arq_snap.relative_to(RAIZ)}")
    print(f"OK relatório gravado em {arq_rel.relative_to(RAIZ)}")
    if sem_resposta:
        print("AVISO fontes sem resposta:", "; ".join(sem_resposta))
    return arq_snap, arq_rel


def garantir_cmd_crlf() -> Path:
    """Garante tools/transcricao/rodar_carteiras.cmd com quebras CRLF (padrão Windows .cmd)."""
    cmd_path = RAIZ / "tools" / "transcricao" / "rodar_carteiras.cmd"
    linhas = [
        "@echo off",
        'rem Vigia semanal das carteiras publicas (agendada no Windows: "Painel - carteiras publicas"). Log em %LOCALAPPDATA%\\painel-transcricao\\carteiras.log',
        "chcp 65001 >nul",
        'cd /d "%~dp0..\\.."',
        'echo ==== %date% %time% >> "%LOCALAPPDATA%\\painel-transcricao\\carteiras.log"',
        '"%LOCALAPPDATA%\\painel-transcricao\\venv\\Scripts\\python.exe" -X utf8 tools\\carteiras_publicas.py >> "%LOCALAPPDATA%\\painel-transcricao\\carteiras.log" 2>&1',
    ]
    cmd_path.write_text("\n".join(linhas) + "\n", encoding="utf-8", newline="\r\n")
    return cmd_path


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    p = argparse.ArgumentParser(description="Vigia semanal de carteiras públicas (Rodada 42).")
    p.add_argument("--data", help="Data alvo AAAA-MM-DD (padrão: hoje)")
    p.add_argument("--contra", help="Caminho de snapshot anterior específico para comparação")
    p.add_argument("--garantir-cmd", action="store_true", help="Gera/normaliza rodar_carteiras.cmd em CRLF")
    ns = p.parse_args()
    if ns.garantir_cmd:
        cp_cmd = garantir_cmd_crlf()
        print(f"OK cmd CRLF: {cp_cmd.relative_to(RAIZ)}")
    contra = Path(ns.contra) if ns.contra else None
    arq_snap, _ = executar_coleta(data_str=ns.data, contra=contra)
    return 0 if arq_snap is not None else 1


if __name__ == "__main__":
    raise SystemExit(main())
