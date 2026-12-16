"""Fehmir · varredura do MERCADO INTEIRO (radar de verdade), grátis e sem chave.

1. Lista pública da Brapi (/api/quote/list, sem token): todas as ações e fundos da B3 com preço, volume e setor.
2. Filtra os líquidos (ações > R$ 2 mi/dia; FIIs/Fiagros/FI-Infra > R$ 1 mi/dia).
3. Para cada um, Yahoo Finance (via tools/atualizar_historico.py): 1 ano de preços + 10 anos de proventos.
4. Calcula métricas e grava dados/mercado.js com `window.FEHMIR_MERCADO`.

O painel aplica a régua setorial (§21) sobre isso: teto histórico = DPA médio 5A ÷ DY exigido do setor.
É uma PRÉ-TRIAGEM só por dividendos: quem passar precisa da ficha completa (LPA, payout, dívida) antes de comprar.
Uso: python tools/varrer_mercado.py   (≈ 6-10 min). Também roda no GitHub Actions.
"""
import datetime, json, math, pathlib, sys, time, urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from alertas import _dias_uteis_entre  # reaproveita calendário B3 e feriados
from atualizar_historico import ALIASES_YAHOO, UA, baixar, baixar_diario, processar  # reaproveita o mesmo coletor

RAIZ = pathlib.Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "dados" / "mercado.js"
LIQ_ACAO, LIQ_FUNDO = 2e6, 1e6
BRT = datetime.timezone(datetime.timedelta(hours=-3))
MAX_ATRASO_UTEIS = 1

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

# Subsetor/setor da Brapi → rótulo em português que a régua do painel (SETORES, §21) reconhece
MAPA_SUB = [
    ("bancos", "Bancos"), ("segurad", "Seguradora"), ("previd", "Seguradora"),
    ("energia el", "Elétrica"), ("gua e saneamento", "Água/Saneamento"), ("saneamento", "Água/Saneamento"),
    ("telecomunica", "Telecom"),
    ("petr", "Petróleo/Gás"), ("refino", "Petróleo/Gás"), ("gás", "Petróleo/Gás"),
    ("minera", "Mineração"), ("minerais met", "Mineração"), ("siderurg", "Siderurgia"),
    ("papel e celulose", "Papel/Celulose"), ("agricultura", "Agro"), ("açúcar", "Agro"), ("carnes", "Agro"),
    ("incorpora", "Construção/Incorporação"), ("construção", "Construção/Incorporação"),
    ("varejo", "Varejo/Consumo"), ("calçado", "Varejo/Consumo"), ("vestu", "Varejo/Consumo"), ("eletrodom", "Varejo/Consumo"),
    ("aliment", "Varejo/Consumo"), ("educa", "Varejo/Consumo"), ("medicament", "Varejo/Consumo"), ("méd", "Varejo/Consumo"),
    ("cerveja", "Varejo/Consumo"), ("automóve", "Varejo/Consumo"), ("produtos diversos", "Varejo/Consumo"),
    ("máq", "Industrial"), ("material rodovi", "Industrial"), ("transporte", "Industrial/Logística"),
    ("rodovias", "Industrial/Logística"), ("aluguel de carros", "Industrial/Locação"), ("ferrovi", "Industrial/Logística"),
]
MAPA_SETOR_EN = {
    "Finance": "Financeiro", "Utilities": "Elétrica", "Energy Minerals": "Petróleo/Gás", "Non-Energy Minerals": "Mineração",
    "Process Industries": "Industrial", "Producer Manufacturing": "Industrial", "Retail Trade": "Varejo/Consumo",
    "Consumer Non-Durables": "Varejo/Consumo", "Consumer Durables": "Varejo/Consumo", "Consumer Services": "Varejo/Consumo",
    "Health Services": "Varejo/Consumo", "Health Technology": "Varejo/Consumo", "Transportation": "Industrial/Logística",
    "Communications": "Telecom", "Industrial Services": "Industrial", "Commercial Services": "Outros",
}


def setor_pt(x):
    sub = (x.get("subsector") or "").lower()
    for chave, rot in MAPA_SUB:
        if chave in sub:
            return rot
    return MAPA_SETOR_EN.get(x.get("sector") or "", "Outros")


def lista_b3(tipo):
    url = "https://brapi.dev/api/quote/list?type=" + tipo + "&limit=3000"
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.loads(r.read().decode("utf-8")).get("stocks", [])


def rsi(c, n=14):
    if len(c) <= n:
        return 50.0
    g = l = 0.0
    for i in range(1, n + 1):
        d = c[i] - c[i - 1]
        g += max(d, 0); l += max(-d, 0)
    g /= n; l /= n
    for i in range(n + 1, len(c)):
        d = c[i] - c[i - 1]
        g = (g * (n - 1) + max(d, 0)) / n; l = (l * (n - 1) + max(-d, 0)) / n
    return 100.0 if l == 0 else 100 - 100 / (1 + g / l)


def medo_ganancia(c, v):
    """Mesma fórmula do painel: momentum 25, volume 20, calma 20, RSI 20, posição 52s 15."""
    cl = lambda a, lo, hi: max(lo, min(hi, a))
    p = c[-1]; mmN = min(200, len(c)); mm = sum(c[-mmN:]) / mmN; dist = (p / mm - 1) * 100
    v30 = sum(v[-30:]) / max(1, len(v[-30:])); vall = sum(v) / max(1, len(v))
    ret = [math.log(c[i] / c[i - 1]) for i in range(1, len(c)) if c[i - 1] > 0]
    def sd(a):
        if len(a) < 2: return 0.0
        m = sum(a) / len(a); return math.sqrt(sum((x - m) ** 2 for x in a) / len(a))
    vol30, volano = sd(ret[-30:]) * math.sqrt(252), sd(ret) * math.sqrt(252)
    r = rsi(c); mx, mn = max(c), min(c)
    f = {"mom": cl(50 + dist * 2.5, 0, 100), "vol": cl(50 + (v30 / vall - 1) * 100, 0, 100) if vall else 50,
         "volat": cl(50 + (1 - vol30 / volano) * 100, 0, 100) if volano else 50, "rsi": cl(r, 0, 100),
         "pos": (p - mn) / (mx - mn) * 100 if mx > mn else 50}
    score = (f["mom"] * 25 + f["vol"] * 20 + f["volat"] * 20 + f["rsi"] * 20 + f["pos"] * 15) / 100
    return round(score, 1), round(dist, 1), round(r, 1), round(f["pos"], 1), mmN


def extrair_yahoo_recente(js_chart: dict | None) -> tuple[float, datetime.date] | None:
    """Extrai (preço, data_BRT) mais recente de uma resposta chart do Yahoo, comparando barra diária e meta."""
    try:
        res = js_chart["chart"]["result"][0]
    except (KeyError, IndexError, TypeError):
        return None

    cand_barra = None
    ts = res.get("timestamp") or []
    closes = ((res.get("indicators") or {}).get("quote") or [{}])[0].get("close") or []
    for t_raw, c_raw in zip(ts, closes):
        if isinstance(c_raw, (int, float)) and c_raw > 0 and isinstance(t_raw, (int, float)):
            d_bar = datetime.datetime.fromtimestamp(t_raw, BRT).date()
            cand_barra = (float(c_raw), d_bar)

    cand_meta = None
    meta = res.get("meta") or {}
    rmp = meta.get("regularMarketPrice")
    rmt = meta.get("regularMarketTime")
    if isinstance(rmp, (int, float)) and rmp > 0 and isinstance(rmt, (int, float)) and rmt > 0:
        d_meta = datetime.datetime.fromtimestamp(rmt, BRT).date()
        cand_meta = (float(rmp), d_meta)

    if cand_meta and cand_barra:
        return cand_meta if cand_meta[1] >= cand_barra[1] else cand_barra
    return cand_meta or cand_barra


def buscar_yahoo_recente(simbolo: str) -> tuple[float, datetime.date] | None:
    """Fallback no query2 do Yahoo (5 dias diários + regularMarketTime) quando o 1y vier atrasado."""
    url = f"https://query2.finance.yahoo.com/v8/finance/chart/{urllib.request.quote(simbolo)}?range=5d&interval=1d"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
            js = json.loads(r.read().decode("utf-8"))
        return extrair_yahoo_recente(js)
    except Exception:
        return None


def resolver_cotacao(
    simbolo: str,
    diario: dict | None,
    reg: dict,
    hoje_brt: datetime.date,
    buscador_yahoo=None,
) -> dict:
    """Determina preço, data da cotação e se está velho (> 1 dia útil), com fallback no Yahoo."""
    preco = round(float(reg["c"][-1]), 2)
    d_cot = datetime.date.fromisoformat(reg["d1"])
    velho_antes = _dias_uteis_entre(d_cot, hoje_brt) > MAX_ATRASO_UTEIS

    # Se meta.regularMarketTime do próprio diario já trouxe data mais nova, atualiza
    res_lst = ((diario or {}).get("chart") or {}).get("result") or []
    meta_obj = (res_lst[0].get("meta") if res_lst and isinstance(res_lst[0], dict) else None) or {}
    meta_diario = extrair_yahoo_recente({"chart": {"result": [{"meta": meta_obj}]}})
    if meta_diario and meta_diario[1] > d_cot and meta_diario[0] > 0:
        preco = round(meta_diario[0], 2)
        d_cot = meta_diario[1]

    if _dias_uteis_entre(d_cot, hoje_brt) > MAX_ATRASO_UTEIS:
        fb = (buscador_yahoo or buscar_yahoo_recente)(simbolo)
        if fb and fb[0] > 0 and fb[1] > d_cot:
            preco = round(fb[0], 2)
            d_cot = fb[1]

    p_velho = _dias_uteis_entre(d_cot, hoje_brt) > MAX_ATRASO_UTEIS
    return {
        "preco": preco,
        "data": d_cot.isoformat(),
        "p_velho": p_velho,
        "velho_antes": velho_antes,
    }


def _carregar_rastreados_existentes():
    """Preserva ativos já monitorados (mercado.js, mapa_cnpj.json, FII_SUB_TICKER, politica_dividendos.js)
    para evitar sumiço por variação diária/intraday de liquidez."""
    import re
    tickers = set()
    existentes = {}
    if SAIDA.exists():
        try:
            txt = SAIDA.read_text(encoding="utf-8")
            arr = json.loads(txt.split("window.FEHMIR_MERCADO = ")[1].rstrip(";\n "))
            for x in arr:
                if x and x.get("t"):
                    tickers.add(x["t"])
                    existentes[x["t"]] = x
        except Exception:
            pass
    for rel in ("tools/mapa_cnpj.json",):
        p = RAIZ / rel
        if p.exists():
            try:
                tickers.update(json.loads(p.read_text(encoding="utf-8")).keys())
            except Exception:
                pass
    painel_p = RAIZ / "painel-barsi.html"
    if painel_p.exists():
        try:
            pt = painel_p.read_text(encoding="utf-8", errors="ignore")
            m_sub = re.search(r"const FII_SUB_TICKER\s*=\s*\{(.*?)\};", pt, re.S)
            if m_sub:
                tickers.update(re.findall(r"([A-Z]{4}11)\s*:", m_sub.group(1)))
        except Exception:
            pass
    return tickers, existentes


def main():
    t0 = time.time()
    hoje_brt = datetime.datetime.now(BRT).date()
    completar = "--completar" in sys.argv
    rastreados, existentes = _carregar_rastreados_existentes()
    # Em modo normal, também garante que tickers do último mercado.js com alguma liquidez (>50k) ou de mapa_cnpj/FII_SUB não sumam no intraday
    raw_acoes = lista_b3("stock")
    raw_fundos = [x for x in lista_b3("fund") if x.get("subType") in ("fii", "fi-agro", "fi-infra")]
    acoes = [x for x in raw_acoes if ((x.get("volume") or 0) * (x.get("close") or 0) > LIQ_ACAO) or (x.get("stock") in rastreados)]
    fundos = [x for x in raw_fundos if ((x.get("volume") or 0) * (x.get("close") or 0) > LIQ_FUNDO) or (x.get("stock") in rastreados)]
    universo = [(x, "acao") for x in acoes] + [(x, "fii") for x in fundos]

    itens, falhas = [], []
    velhos_antes, velhos_depois = 0, 0
    a_baixar = universo
    if completar and existentes:
        fresh_map = {}
        for x, _ in universo:
            tk_e = x["stock"]
            ex = existentes.get(tk_e)
            if not ex or not ex.get("d"):
                continue
            try:
                atraso_e = _dias_uteis_entre(datetime.date.fromisoformat(ex["d"][:10]), hoje_brt)
            except Exception:
                atraso_e = MAX_ATRASO_UTEIS + 1
            if atraso_e <= MAX_ATRASO_UTEIS:
                fresh_map[tk_e] = ex
        itens = list(fresh_map.values())
        a_baixar = [(x, tp) for x, tp in universo if x["stock"] not in fresh_map]
        print(f"Universo líquido/rastreado: {len(acoes)} ações + {len(fundos)} fundos = {len(universo)} ({len(itens)} aproveitados, {len(a_baixar)} faltantes/velhos). Baixando (Yahoo)…", flush=True)
    else:
        print(f"Universo líquido/rastreado: {len(acoes)} ações + {len(fundos)} fundos = {len(universo)}. Baixando (Yahoo)…", flush=True)

    for i, (x, tp) in enumerate(a_baixar, 1):
        t = x["stock"]
        simbolo = ALIASES_YAHOO.get(t, t + ".SA")
        js = baixar(simbolo)
        diario = baixar_diario(simbolo) if js else None
        reg = processar(js, diario, t) if (js and diario) else None
        time.sleep(0.3)
        if not reg:
            falhas.append(t); continue
        cot = resolver_cotacao(simbolo, diario, reg, hoje_brt)
        if cot["velho_antes"]:
            velhos_antes += 1
        if cot["p_velho"]:
            velhos_depois += 1
        c, v = list(reg["c"]), reg["v"]
        if cot["data"] > reg["d1"] and cot["preco"] > 0:
            c[-1] = cot["preco"]
        fg, dist, r, pos, mmN = medo_ganancia(c, v)
        sub = x.get("subType")
        st = setor_pt(x) if tp == "acao" else ("Fiagro" if sub == "fi-agro" else "FI-Infra (papel)" if sub == "fi-infra" else "FII")
        it = {
            "t": t, "n": (x.get("name") or t)[:40], "tp": tp, "st": st, "sub": (x.get("subsector") or "")[:40],
            "p": cot["preco"], "d": cot["data"],
            "liq": round((x.get("volume") or 0) * (x.get("close") or 0) / 1e6, 1),
            "mc": round((x.get("market_cap") or 0) / 1e9, 2),
            "dpa12": reg["dpa12"], "dpa5": reg["dpa5"], "a5": reg.get("anos5"),
            "dpaAno": reg.get("dpaAno") or {},
            "dpaAnoExtra": {k: v for k, v in (reg.get("dpaAnoExtra") or {}).items() if v > 0},
            "min": min(c), "max": max(c), "fg": fg, "dist": dist, "rsi": r, "pos": pos, "mmN": mmN,
        }
        if reg.get("lacunas"):
            it["lacunas"] = reg["lacunas"]
        if reg.get("extras"):
            it["extras"] = reg["extras"]
        if cot["p_velho"]:
            it["pVelho"] = True
        itens.append(it)
        if i % 50 == 0:
            print(f"  {i}/{len(universo)}…", flush=True)
    meta = {
        "gerado": datetime.datetime.now(BRT).strftime("%Y-%m-%d %H:%M"),
        "ativos": len(itens), "falhas": len(falhas),
        "velhosAntesFallback": velhos_antes, "velhos": velhos_depois,
        "fonte": "Brapi /quote/list (pública) + Yahoo Finance",
        "minutos": round((time.time() - t0) / 60, 1),
    }
    SAIDA.parent.mkdir(exist_ok=True)
    SAIDA.write_text("/* Gerado por tools/varrer_mercado.py — não editar à mão. */\n"
                     "window.FEHMIR_MERCADO_META = " + json.dumps(meta, ensure_ascii=False) + ";\n"
                     "window.FEHMIR_MERCADO = " + json.dumps(itens, ensure_ascii=False, separators=(",", ":")) + ";\n",
                     encoding="utf-8")
    print(f"OK: {len(itens)} ativos em dados/mercado.js ({SAIDA.stat().st_size/1024:.0f} KB), {meta['minutos']} min. Falhas: {len(falhas)} · Velhos (>1d útil): {velhos_antes}→{velhos_depois}")
    return 0 if itens else 1


if __name__ == "__main__":
    sys.exit(main())
