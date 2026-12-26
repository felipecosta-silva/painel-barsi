"""Vigia de deterioracao (spec 017 — licao TRXF11): queda relativa ao indice + governanca.

Queda relativa forte inverte o onus da prova: a tese precisa se provar com documento em poucos
pregoes; senao sai metade. PM (preco medio) NUNCA e lido aqui.

Regras aprovadas pelo Felipe em 26/12/2026 (nao alterar os numeros sem nova aprovacao):
  ret_ativo  = fechamento hoje / fechamento de 20 pregoes atras - 1 (idem ret_indice)
  rel        = ret_ativo - ret_indice
  D1 (amarelo)  ret_ativo <= -10% e rel <= -7 p.p.            -> investigar em ate 2 pregoes
  D2 (vermelho) (ret_ativo <= -15% e rel <= -10 p.p.)
                ou (amarelo e documento de governanca em 30 dias) -> vender METADE (floor(qtd/2), min 1)
  ACOES (aprovado 26/12, depois da calibracao: 9 "vender metade" falsos em 1 ano so na carteira):
                a queda de preco sozinha fica em D1; D2 de acao exige amarelo + documento de governanca.
  D3 (2a metade) depois do D2: mais -10 p.p. relativo ao indice desde o D2,
                ou 40 pregoes sem tese confirmada E ainda <= -5 p.p. vs indice desde o D2 -> vender o restante
  Anti-spam: cada nivel envia uma vez; reenvia se subir de nivel ou a cada 10 pregoes ainda ativo.
  Some quando rel volta acima de -3 p.p. (amarelo: rel de 20 pregoes; vermelho: rel acumulado
  desde a base do D2, para a janela movel nao apagar o D2 antes dos 40 pregoes do D3).

Indice: FII -> XFIX11 (IFIX); acao/unit -> ^BVSP (Ibovespa). Ambos ja sao baixados todo dia por
tools/atualizar_historico.py (INDICES) em dados/historico.js (campos d = datas, c = fechamentos).

Tese confirmada (cancela o D3 por tempo): campo opcional em dados/alertas_regras.js
  teseConfirmada: { "TICKER": "AAAA-MM-DD · motivo" }
"""
from __future__ import annotations

import bisect
import datetime as dt
import re
import unicodedata

JANELA = 20                     # pregoes
D1_RET, D1_REL = -0.10, -0.07
D2_RET, D2_REL = -0.15, -0.10
D3_REL_EXTRA = -0.10            # queda relativa adicional desde o D2
D3_PREGOES_SEM_TESE = 40
D3_TEMPO_REL_MIN = -0.05        # D3 por tempo so se ainda >= 5 p.p. pior que o indice desde o D2 (26/12)
LIMPA_REL = -0.03               # some quando rel volta acima de -3 p.p.
REENVIO_PREGOES = 10
GOV_DIAS = 30                   # documento de governanca nos ultimos 30 dias
CORTE_RENDIMENTO = 0.85         # FII: ultimo rendimento < 85% da media dos 3 anteriores
CORTE_RENDIMENTO_DIAS = 40      # o rendimento cortado precisa ser o do ultimo ciclo mensal

INDICE_FII = "XFIX11"
INDICE_ACAO = "^BVSP"
NOME_INDICE = {INDICE_FII: "IFIX", INDICE_ACAO: "Ibovespa"}
UNITS_ACOES = {"TAEE11", "ALUP11", "KLBN11", "SANB11", "BPAC11", "SAPR11", "ENGI11", "SULA11", "BRBI11"}
RE_TICKER_BR = re.compile(r"^[A-Z]{4}\d{1,2}$")

# Palavras de governanca (titulo/resumo do documento, sem acento e minusculas). Constante unica e testavel.
PALAVRAS_GOVERNANCA: tuple[str, ...] = (
    r"conflitos? de interesses?",
    r"partes? relacionadas?",
    r"(troca|substitui\w*|mudanca)\s+(d[oa]s?\s+|de\s+)?(gestor\w*|administrador\w*)",
    r"renuncia",
    r"corte\s+(d[oe]s?\s+|n[oa]s?\s+)?(rendimentos?|dividendos?|proventos?)",
    r"emiss\w*.{0,60}abaixo\s+do\s+(valor\s+patrimonial|vp\b)",
    r"recuperacao\s+judicial",
    r"inadimplencia",
    r"renegocia\w*\s+(d[eoa]s?\s+)?contratos?",
)
_RE_GOV = [re.compile(p) for p in PALAVRAS_GOVERNANCA]


def _sem_acento(txt: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(txt)) if unicodedata.category(c) != "Mn").lower()


def palavra_governanca(texto: str) -> str | None:
    """Devolve o trecho que casou com PALAVRAS_GOVERNANCA (ou None)."""
    t = _sem_acento(texto)
    for rx in _RE_GOV:
        m = rx.search(t)
        if m:
            return m.group(0)
    return None


def _data(v) -> dt.date | None:
    m = re.search(r"(\d{4}-\d{2}-\d{2})", str(v or ""))
    return dt.date.fromisoformat(m.group(1)) if m else None


def eh_fii(ticker: str, teto: dict | None, eh_fii_teto=None) -> bool:
    tk = str(ticker).upper()
    if tk in UNITS_ACOES:
        return False
    if teto and eh_fii_teto is not None and (teto.get("setor") or teto.get("metodo")):
        return bool(eh_fii_teto(tk, teto))
    return tk.endswith("11")


def indice_do(ticker: str, teto: dict | None, eh_fii_teto=None) -> str:
    return INDICE_FII if eh_fii(ticker, teto, eh_fii_teto) else INDICE_ACAO


def _serie(hist: dict, ticker: str, ate: dt.date | None = None) -> tuple[list[str], list[float]] | None:
    reg = (hist or {}).get(ticker)
    if not isinstance(reg, dict):
        return None
    d, c = reg.get("d"), reg.get("c")
    if not isinstance(d, list) or not isinstance(c, list) or len(d) != len(c):
        return None
    pares = [(str(x), float(y)) for x, y in zip(d, c) if isinstance(y, (int, float)) and not isinstance(y, bool) and y > 0]
    if ate is not None:
        lim = ate.isoformat()
        pares = [p for p in pares if p[0] <= lim]
    if not pares:
        return None
    return [p[0] for p in pares], [p[1] for p in pares]


def _fech_em(datas: list[str], closes: list[float], data: str) -> float | None:
    """Fechamento na data (ou no ultimo pregao <= data)."""
    i = bisect.bisect_right(datas, data) - 1
    return closes[i] if i >= 0 else None


def docs_governanca(ticker: str, novidades: dict, hoje: dt.date, hist: dict | None = None,
                    fii: bool = False) -> list[dict]:
    """Documentos de governanca do ticker nos ultimos GOV_DIAS dias (inclui corte de rendimento de FII)."""
    achados: list[dict] = []
    ini = hoje - dt.timedelta(days=GOV_DIAS)
    for doc in (novidades or {}).get(ticker) or []:
        if not isinstance(doc, dict):
            continue
        d = _data(doc.get("data"))
        if d is None or d > hoje or d < ini:
            continue
        resumo = doc.get("resumo")
        resumo_txt = " ".join(resumo) if isinstance(resumo, list) else str(resumo or "")
        titulo = str(doc.get("titulo") or "")
        grav = str(doc.get("gravidade") or "").lower()
        motivo = "gravidade crítica" if grav == "critico" else None
        # revisao 26/12: palavra-chave so conta em documento que o robo de novidades nao marcou como rotina
        # (BBSE3 03/11 "chamamento de candidatos ao conselho", gravidade info, citava "partes relacionadas")
        if motivo is None and grav != "info":
            pal = palavra_governanca(titulo + " " + resumo_txt)
            if pal:
                motivo = f"“{pal}”"
        if motivo:
            achados.append({"data": d.isoformat(), "titulo": titulo[:90], "motivo": motivo})
    if fii and hist:
        corte = corte_rendimento(((hist.get(ticker) or {}).get("ev")) or [], hoje)
        if corte:
            achados.append(corte)
    return achados


def corte_rendimento(ev: list, hoje: dt.date) -> dict | None:
    """FII: ultimo rendimento < 85% da media dos 3 anteriores (pago ha <= CORTE_RENDIMENTO_DIAS)."""
    pares = []
    for x in ev or []:
        if isinstance(x, (list, tuple)) and len(x) >= 2 and isinstance(x[1], (int, float)) and x[1] > 0:
            d = _data(x[0])
            if d and d <= hoje:
                pares.append((d, float(x[1])))
    pares.sort()
    if len(pares) < 4:
        return None
    d_ult, ult = pares[-1]
    if (hoje - d_ult).days > CORTE_RENDIMENTO_DIAS:
        return None
    # mediana dos 3 anteriores (revisao 26/12): um extraordinario (TRXF11 jul/26 R$ 1,50) nao pode fabricar "corte"
    media = sorted(v for _, v in pares[-4:-1])[1]
    if media > 0 and ult < CORTE_RENDIMENTO * media:
        queda = round((1 - ult / media) * 100)
        return {"data": d_ult.isoformat(), "titulo": f"rendimento {ult:.2f} contra mediana {media:.2f} dos 3 anteriores".replace(".", ","),
                "motivo": f"corte de rendimento de {queda}%"}
    return None


def _pct(x: float, casas: int = 0) -> str:
    v = round(x * 100, casas)
    if v == 0:
        v = 0.0 if casas else 0
    s = f"{abs(v):.{casas}f}".replace(".", ",")
    return ("−" if v < 0 else "+" if v > 0 else "") + s + "%"


def _ddmm(iso: str | None) -> str:
    d = _data(iso)
    return d.strftime("%d/%m") if d else "—"


def _pregoes_desde(datas: list[str], data_iso: str | None) -> int:
    if not data_iso:
        return 0
    return len(datas) - bisect.bisect_right(datas, data_iso)


def _qtd_txt(q: float) -> str:
    return str(int(q)) if float(q).is_integer() else f"{q:g}".replace(".", ",")


def avaliar_ticker(ticker: str, *, hist: dict, qtd: float, indice: str, novidades: dict | None = None,
                   estado: dict | None = None, hoje: dt.date | None = None, fii: bool = False,
                   tese_confirmada: str | None = None) -> dict:
    """Avalia um ativo num dia. Devolve {linha, estado, enviar, item}. Nunca levanta excecao por falta de dado."""
    tk = str(ticker).upper()
    nome_idx = NOME_INDICE.get(indice, indice)
    base = {"ticker": tk, "indice": nome_idx, "qtd": qtd}
    sa = _serie(hist, tk, hoje)
    si = _serie(hist, indice, hoje)
    if sa is None or len(sa[0]) <= JANELA:
        return {"linha": {**base, "nivel": 0, "status": "sem série"}, "estado": estado, "enviar": False, "item": None}
    if si is None:
        return {"linha": {**base, "nivel": 0, "status": f"sem série do índice ({nome_idx})"}, "estado": estado,
                "enviar": False, "item": None}
    datas, closes = sa
    d_hoje, d_base = datas[-1], datas[-1 - JANELA]
    c_hoje, c_base = closes[-1], closes[-1 - JANELA]
    i_hoje, i_base = _fech_em(*si, d_hoje), _fech_em(*si, d_base)
    if not i_hoje or not i_base:
        return {"linha": {**base, "nivel": 0, "status": f"sem série do índice ({nome_idx})"}, "estado": estado,
                "enviar": False, "item": None}
    ret = c_hoje / c_base - 1
    ret_i = i_hoje / i_base - 1
    rel = ret - ret_i
    dia = dt.date.fromisoformat(d_hoje)
    cond_d1 = ret <= D1_RET and rel <= D1_REL
    cond_d2 = ret <= D2_RET and rel <= D2_REL
    linha = {**base, "data": d_hoje, "ret": round(ret, 4), "retIndice": round(ret_i, 4), "rel": round(rel, 4),
             "nivel": 0, "status": "ok"}

    ep = dict(estado) if isinstance(estado, dict) and estado.get("nivel") else None

    # Limpeza do episodio anterior
    if ep:
        if ep["nivel"] >= 2:
            rel_ep = (c_hoje / ep["base_c"] - 1) - (i_hoje / ep["base_i"] - 1)
        else:
            rel_ep = rel
        if rel_ep > LIMPA_REL and not cond_d1:
            ep = None
            linha["status"] = "sumiu (rel voltou acima de −3 p.p.)"

    gov = docs_governanca(tk, novidades or {}, dia, hist, fii)
    amarelo = cond_d1 or bool(ep)
    nivel = 0
    # acao: preco sozinho nao vende (ciclo/juros/commodity); FII: preco sozinho vende (licao TRXF11)
    if (cond_d2 and fii) or (amarelo and gov):
        nivel = 2
    elif cond_d1 or cond_d2:
        nivel = 1
    motivo_d3 = None
    if ep and ep["nivel"] >= 2 and ep.get("d2_data"):
        rel_d2 = (c_hoje / ep["d2_c"] - 1) - (i_hoje / ep["d2_i"] - 1)
        n_d2 = _pregoes_desde(datas, ep["d2_data"])
        tese_dt = _data(tese_confirmada)
        tese_ok = tese_dt is not None and tese_dt.isoformat() >= ep["d2_data"]
        if rel_d2 <= D3_REL_EXTRA:
            motivo_d3 = f"{_pct(rel_d2).replace('%', ' p.p.')} vs {nome_idx} desde o D2 de {_ddmm(ep['d2_data'])}"
        elif n_d2 >= D3_PREGOES_SEM_TESE and not tese_ok and rel_d2 <= D3_TEMPO_REL_MIN:
            motivo_d3 = f"{n_d2} pregões desde o D2 de {_ddmm(ep['d2_data'])} sem tese confirmada"
        if motivo_d3:
            nivel = 3
    nivel_ep = max(nivel, ep["nivel"] if ep else 0)

    if nivel_ep == 0:
        linha["nivel"] = 0
        return {"linha": linha, "estado": None, "enviar": False, "item": None}

    novo = ep is None
    if novo:
        ep = {"nivel": 0, "inicio": d_hoje, "ultimo_envio": None}
    if nivel_ep >= 2 and not ep.get("d2_data"):
        ep.update({"d2_data": d_hoje, "d2_c": c_hoje, "d2_i": i_hoje, "base_data": d_base, "base_c": c_base, "base_i": i_base})
    subiu = nivel_ep > ep["nivel"]
    reenvio = (not subiu) and ep.get("ultimo_envio") and _pregoes_desde(datas, ep["ultimo_envio"]) >= REENVIO_PREGOES
    enviar = bool(subiu or reenvio)
    ep["nivel"] = nivel_ep
    if enviar:
        ep["ultimo_envio"] = d_hoje

    rel_pp = round(abs(rel) * 100)
    pior = f"{rel_pp} p.p. pior" if rel < 0 else f"{rel_pp} p.p. melhor"
    num = f"{_pct(ret)} em {JANELA} pregões ({nome_idx} {_pct(ret_i, 1)}; {pior})"
    selo = f"{_pct(ret)} vs {nome_idx} {_pct(ret_i, 1)}"
    if nivel_ep == 1:
        cod, sinal = "D1", "🟡"
        acao = "investigar em até 2 pregões (ler documentos/vídeos e atualizar o dossiê)"
    elif nivel_ep == 2:
        cod, sinal = "D2", "🔴"
        metade = max(1, int(qtd // 2))
        acao = f"vender {_qtd_txt(metade)} de {_qtd_txt(qtd)} no próximo pregão salvo documento que desminta"
    else:
        cod, sinal = "D3", "🔴"
        acao = f"segunda metade: vender o restante ({_qtd_txt(qtd)})"
        if motivo_d3:
            ep["d3_motivo"] = motivo_d3
        acao += f" · {ep.get('d3_motivo', '')}".rstrip(" ·")
    texto = f"{sinal} {cod} {tk} {num} · {acao}"
    if gov and nivel_ep >= 2:
        g = gov[0]
        texto += f" · documento {_ddmm(g['data'])}: {g['titulo']} ({g['motivo']})"
    if reenvio:
        texto += f" · ainda ativo desde {_ddmm(ep['inicio'])}"
    linha.update({"nivel": nivel_ep, "cod": cod, "status": cod})
    item = {"cod": cod, "ticker": tk, "texto": texto, "telegram": True, "nivel": nivel_ep, "sinal": sinal,
            "selo": selo, "inicio": ep["inicio"], "ret": linha["ret"], "retIndice": linha["retIndice"],
            "rel": linha["rel"], "indice": nome_idx, "governanca": gov[:3]}
    return {"linha": linha, "estado": ep, "enviar": enviar, "item": item}


def avaliar_carteira(*, carteira: dict, hist: dict, tetos: dict | None = None, novidades: dict | None = None,
                     estado: dict | None = None, hoje: dt.date | None = None, eh_fii_teto=None,
                     tese_confirmada: dict | None = None) -> dict:
    """Roda a regra para os ativos BR da carteira. Devolve {tabela, itens, enviar, estado}."""
    estado = estado if isinstance(estado, dict) else {}
    tese_confirmada = {str(k).upper(): v for k, v in (tese_confirmada or {}).items()}
    tabela, itens, enviar, est_novo = [], [], [], {}
    for tk_raw, qtd in sorted((carteira or {}).items()):
        tk = str(tk_raw).upper()
        if not RE_TICKER_BR.match(tk) or not isinstance(qtd, (int, float)) or qtd <= 0:
            continue
        teto = (tetos or {}).get(tk)
        fii = eh_fii(tk, teto, eh_fii_teto)
        try:
            r = avaliar_ticker(tk, hist=hist, qtd=qtd, indice=INDICE_FII if fii else INDICE_ACAO,
                               novidades=novidades, estado=estado.get(tk), hoje=hoje, fii=fii,
                               tese_confirmada=tese_confirmada.get(tk))
        except Exception as e:  # um ativo com dado estranho nunca derruba o vigia
            r = {"linha": {"ticker": tk, "nivel": 0, "status": f"erro: {type(e).__name__}"}, "estado": estado.get(tk),
                 "enviar": False, "item": None}
        tabela.append(r["linha"])
        if r["estado"]:
            est_novo[tk] = r["estado"]
        if r["item"]:
            itens.append(r["item"])
            if r["enviar"]:
                enviar.append(r["item"])
    return {"tabela": tabela, "itens": itens, "enviar": enviar, "estado": est_novo}


def simular_serie(ticker: str, *, hist: dict, qtd: float, indice: str, novidades: dict | None = None,
                  fii: bool = False, tese_confirmada: str | None = None) -> list[dict]:
    """Backtest: roda avaliar_ticker dia a dia sobre a serie inteira. Devolve os envios (data, cod, texto)."""
    sa = _serie(hist, ticker)
    if sa is None:
        return []
    envios, est = [], None
    for d in sa[0][JANELA:]:
        r = avaliar_ticker(ticker, hist=hist, qtd=qtd, indice=indice, novidades=novidades, estado=est,
                           hoje=dt.date.fromisoformat(d), fii=fii, tese_confirmada=tese_confirmada)
        est = r["estado"]
        if r["enviar"] and r["item"]:
            it = r["item"]
            envios.append({"data": d, "cod": it["cod"], "ret": it["ret"], "retIndice": it["retIndice"],
                           "rel": it["rel"], "texto": it["texto"]})
    return envios


def condicao_d2_dias(ticker: str, *, hist: dict, indice: str) -> list[dict]:
    """Dias em que a condicao de preco do D2 (sem estado) esteve verdadeira — base do backtest TRXF11."""
    sa, si = _serie(hist, ticker), _serie(hist, indice)
    if sa is None or si is None:
        return []
    datas, closes = sa
    out = []
    for i in range(JANELA, len(datas)):
        ib, ih = _fech_em(*si, datas[i - JANELA]), _fech_em(*si, datas[i])
        if not ib or not ih:
            continue
        ret = closes[i] / closes[i - JANELA] - 1
        ret_i = ih / ib - 1
        if ret <= D2_RET and ret - ret_i <= D2_REL:
            out.append({"data": datas[i], "ret": round(ret, 4), "retIndice": round(ret_i, 4), "rel": round(ret - ret_i, 4)})
    return out
