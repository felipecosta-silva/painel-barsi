"""Avalia regras manuais/automáticas e envia alertas consolidados no Telegram."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
DADOS = ROOT / "dados"
PAINEL_URL = "https://felipecosta-silva.github.io/painel-barsi/"
MAX_DIAS_PRECO = 3
MAX_DIAS_TESOURO = 3
RF_DEFAULTS = {
    "ipcaEsperado": 4.6,
    "ipcaMinOportunidade": 7.0,
    "ipcaMinRara": 7.5,
    "folgaEmpatePre": 1.5,
    "vencimentos": [2029, 2035],
}
RF_TEXTO_FIXO = "Prefixado é aposta (Léo: até ~1/4 da renda fixa); IPCA+ é o escudo. Levar até o vencimento."
FERIADOS_FIXOS_B3 = {"01-01", "04-21", "05-01", "09-07", "10-12", "11-02", "11-15", "11-20", "12-24", "12-25", "12-31"}
# Feriados oficiais e dias sem pregão na B3 (2026 e 2027), incluindo móveis (Carnaval, Paixão, Corpus Christi).
FERIADOS_B3 = {
    # 2026
    "2026-01-01", "2026-02-16", "2026-02-17", "2026-04-03", "2026-04-21",
    "2026-05-01", "2026-06-04", "2026-09-07", "2026-10-12", "2026-11-02",
    "2026-11-15", "2026-11-20", "2026-12-24", "2026-12-25", "2026-12-31",
    # 2027
    "2027-01-01", "2027-02-08", "2027-02-09", "2027-03-26", "2027-04-21",
    "2027-05-01", "2027-05-27", "2027-09-07", "2027-10-12", "2027-11-02",
    "2027-11-15", "2027-11-20", "2027-12-24", "2027-12-25", "2027-12-31",
}
CICLICO_RE = re.compile(r"commod|petr|miner|sider|papel|celul|constru|incorpor|varejo|consumo", re.IGNORECASE)
# espelho do painel — Spec 019
REGRAS_019 = {
    "coberturaMin": 0.95,
    "folegoAmarelo": 6,
    "folegoVermelho": 3,
    "concentracaoMax": 7,
    "realizarFator": 1.10,
    "trocaGanhoMinPP": 1.5,
    "isencaoMes": 20000,
    "irFii": 0.20,
    "nucleoRe": r"^(Bancos|Seguradora|El[ée]tric|Transmiss|[ÁA]gua\s*(?:&|\/|e)?\s*Saneamento|Saneamento)",
}


def br(num: float | int, casas: int = 2) -> str:
    txt = f"{float(num):,.{casas}f}"
    return txt.replace(",", "_").replace(".", ",").replace("_", ".")


def ler_js_json(caminho: Path, marcador: str, default=None):
    """Extrai objeto/array JSON atribuído a uma variável window.<marcador> = ...;"""
    if not caminho.exists():
        return default
    texto = caminho.read_text(encoding="utf-8")
    padrao = re.compile(rf"(?:window\.)?{re.escape(marcador)}\s*=\s*", re.MULTILINE)
    m = padrao.search(texto)
    if not m:
        return default
    sub = texto[m.end():].lstrip()
    try:
        dec = json.JSONDecoder()
        val, _ = dec.raw_decode(sub)
        return val
    except json.JSONDecodeError:
        return ler_objeto_js_flex(sub, default)


def ler_objeto_js_flex(trecho: str, default=None):
    """Fallback para arquivos JS com chaves sem aspas (ex.: dados/alertas_regras.js)."""
    # Isola até o ; de fechamento no nível raiz
    nivel = 0
    em_str = None
    esc = False
    fim = len(trecho)
    for idx, ch in enumerate(trecho):
        if esc:
            esc = False
            continue
        if ch == "\\" and em_str:
            esc = True
            continue
        if em_str:
            if ch == em_str:
                em_str = None
            continue
        if ch in ('"', "'"):
            em_str = ch
        elif ch in "{[":
            nivel += 1
        elif ch in "}]":
            nivel -= 1
            if nivel == 0:
                fim = idx + 1
                break
    bloco = trecho[:fim]
    # Remove comentários // fora de strings
    bloco = re.sub(r'(^|\s)//[^\n]*', '', bloco)
    # Adiciona aspas em chaves JS sem aspas fora de strings
    out = []
    i = 0
    n = len(bloco)
    em_str = None
    while i < n:
        ch = bloco[i]
        if em_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(bloco[i + 1])
                i += 2
                continue
            if ch == em_str:
                em_str = None
            i += 1
            continue
        if ch in ('"', "'"):
            em_str = ch
            out.append('"')
            i += 1
            continue
        if ch.isalpha() or ch == "_":
            j = i
            while j < n and (bloco[j].isalnum() or bloco[j] == "_"):
                j += 1
            ident = bloco[i:j]
            k = j
            while k < n and bloco[k] in " \t\r\n":
                k += 1
            if k < n and bloco[k] == ":":
                out.append(f'"{ident}"')
            else:
                out.append(ident)
            i = j
            continue
        out.append(ch)
        i += 1
    corrigido = re.sub(r",(\s*[}\]])", r"\1", "".join(out))
    return json.loads(corrigido)


def _vendas_acoes_mes(mes_iso: str, dados_dir: Path = DADOS) -> float:
    p = dados_dir / "lancamentos_assistente.js"
    if not p.exists():
        return 0.0
    txt = p.read_text(encoding="utf-8", errors="ignore")
    total = 0.0
    for blk in re.findall(r"\{[^{}]+\}", txt):
        if not re.search(rf'data\s*:\s*["\']{re.escape(mes_iso)}-', blk):
            continue
        if not re.search(r'tipo\s*:\s*["\']Venda["\']', blk, re.I):
            continue
        if not re.search(r'cat\s*:\s*["\']A', blk, re.I):
            continue
        mt = re.search(r'total\s*:\s*([0-9]+(?:\.[0-9]+)?)', blk)
        if mt:
            total += float(mt.group(1))
        else:
            mq = re.search(r'quant\s*:\s*([0-9]+(?:\.[0-9]+)?)', blk)
            mp = re.search(r'preco\s*:\s*([0-9]+(?:\.[0-9]+)?)', blk)
            if mq and mp:
                total += float(mq.group(1)) * float(mp.group(1))
    return total


def _eh_fii_teto(ticker: str, tt: dict) -> bool:
    s = str(tt.get("setor") or "")
    m = str(tt.get("metodo") or "")
    if re.search(r"\b(FII|Fiagro|FOF)\b|P/VP perto de 1|Bazin por rendimento", f"{m} {s}", re.I):
        return True
    if ticker.endswith("11") and re.search(r"Shopping|Laje|Log[íi]st|Papel|CRI|Receb|Terras|Desenvolv|Renda urbana", s, re.I):
        return True
    return False


def carregar_dados(dados_dir: Path = DADOS) -> dict:
    meta_merc = ler_js_json(dados_dir / "mercado.js", "FEHMIR_MERCADO_META", {}) or {}
    lista_merc = ler_js_json(dados_dir / "mercado.js", "FEHMIR_MERCADO", []) or []
    precos = {}
    precos_data = {}
    precos_velhos = set()
    for x in lista_merc:
        if not isinstance(x, dict) or not x.get("t"):
            continue
        tk_m = str(x["t"]).upper()
        p_val = x.get("p")
        if isinstance(p_val, (int, float)) and p_val > 0:
            precos[tk_m] = float(p_val)
        dt_cot = _parse_data_iso(x.get("d") or x.get("regularMarketTime"))
        if dt_cot is not None:
            precos_data[tk_m] = dt_cot.isoformat()
        if x.get("pVelho"):
            precos_velhos.add(tk_m)
    tetos = ler_js_json(dados_dir / "tetos.js", "FEHMIR_TETOS", {}) or {}
    carteira = ler_js_json(dados_dir / "tetos.js", "FEHMIR_CARTEIRA", {}) or {}
    tesouro = ler_js_json(dados_dir / "tesouro.js", "FEHMIR_TESOURO", {}) or {}
    regras_obj = ler_js_json(dados_dir / "alertas_regras.js", "FEHMIR_ALERTAS_REGRAS", {}) or {}
    alertas_analista = ler_js_json(dados_dir / "alertas.js", "FEHMIR_ALERTAS", {}) or {}
    estado_path = dados_dir / "alertas_estado.json"
    estado = {"atualizado": None, "regras": {}}
    if estado_path.exists():
        try:
            estado = json.loads(estado_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            estado = {"atualizado": None, "regras": {}}
    return {
        "meta_mercado": meta_merc,
        "precos": precos,
        "precos_data": precos_data,
        "precos_velhos": precos_velhos,
        "tetos": tetos,
        "carteira": carteira,
        "tesouro": tesouro,
        "renda_fixa_regra": regras_obj.get("rendaFixa") or {},
        "regras_manuais": regras_obj.get("regras") or [],
        "ordens_dia": regras_obj.get("ordensDia") or [],
        "vigiar": {str(t).upper() for t in (regras_obj.get("vigiar") or [])},
        "silenciar": {str(k).upper(): v for k, v in (regras_obj.get("silenciar") or {}).items()},
        "alertas_analista": alertas_analista.get("itens") or [],
        "vendas_mes_acoes": _vendas_acoes_mes(dt.date.today().strftime("%Y-%m"), dados_dir),
        "estado": estado,
    }


def _parse_data_iso(valor: str | None) -> dt.date | None:
    if not valor:
        return None
    m = re.search(r"(\d{4}-\d{2}-\d{2})", str(valor))
    if not m:
        return None
    return dt.date.fromisoformat(m.group(1))


def _taxa_tesouro(tesouro: dict, ticker: str) -> dict | None:
    t_up = ticker.upper()
    for tit in tesouro.get("titulos") or []:
        if str(tit.get("ticker", "")).upper() == t_up:
            return tit
    return None


def _dias_uteis_entre(dt_ini: dt.date, dt_fim: dt.date) -> int:
    if dt_fim <= dt_ini:
        return 0
    uteis = 0
    cur = dt_ini + dt.timedelta(days=1)
    while cur <= dt_fim:
        if cur.weekday() < 5 and cur.strftime("%m-%d") not in FERIADOS_FIXOS_B3:
            uteis += 1
        cur += dt.timedelta(days=1)
    return uteis


def _avaliar_renda_fixa(tesouro: dict, cfg_raw: dict | None) -> list[dict]:
    cfg = {**RF_DEFAULTS, **(cfg_raw or {})}
    vencs = cfg.get("vencimentos") or [2029, 2035]
    v_min, v_max = int(vencs[0]), int(vencs[1])
    ipca_esp = float(cfg["ipcaEsperado"])
    min_op = float(cfg["ipcaMinOportunidade"])
    min_rara = float(cfg["ipcaMinRara"])
    folga_pre = float(cfg["folgaEmpatePre"])

    titulos = tesouro.get("titulos") or []
    ipcas_todos = [
        t for t in titulos
        if isinstance(t, dict)
        and (t.get("nome") or "").strip() == "Tesouro IPCA+"
        and isinstance(t.get("taxaCompra"), (int, float))
        and t["taxaCompra"] > 0
        and _parse_data_iso(t.get("vencimento")) is not None
    ]

    out: list[dict] = []
    for t in titulos:
        if not isinstance(t, dict):
            continue
        nome = (t.get("nome") or "").strip()
        if nome not in ("Tesouro IPCA+", "Tesouro Prefixado"):
            continue
        taxa = t.get("taxaCompra")
        if not isinstance(taxa, (int, float)) or taxa <= 0:
            continue
        taxa = float(taxa)
        dt_venc = _parse_data_iso(t.get("vencimento"))
        if dt_venc is None or not (v_min <= dt_venc.year <= v_max):
            continue
        tk = str(t.get("ticker") or "").upper()
        if not tk:
            continue

        if nome == "Tesouro IPCA+":
            rara = taxa >= min_rara
            status = "Rara" if rara else ("Oportunidade" if taxa >= min_op else "")
            lim = min_rara if rara else min_op
            out.append({
                "id": f"rf:{tk}",
                "ticker": tk,
                "taxa": taxa,
                "satisfeita": taxa >= min_op,
                "dentro_hist": taxa >= (min_op - 0.05),
                "texto": f"🏦 {nome} {dt_venc.year} a IPCA + {br(taxa)}% ({status or 'abaixo'} · ≥ {br(lim, 1)}%)",
            })
        else:
            if not ipcas_todos:
                continue
            par = min(ipcas_todos, key=lambda c: abs((_parse_data_iso(c["vencimento"]) - dt_venc).days))
            taxa_par = float(par["taxaCompra"])
            ano_par = _parse_data_iso(par["vencimento"]).year
            empate = ((1.0 + taxa / 100.0) / (1.0 + taxa_par / 100.0) - 1.0) * 100.0
            lim_empate = ipca_esp + folga_pre
            real_impl = ((1.0 + taxa / 100.0) / (1.0 + ipca_esp / 100.0) - 1.0) * 100.0
            out.append({
                "id": f"rf:{tk}",
                "ticker": tk,
                "taxa": taxa,
                "satisfeita": empate >= lim_empate,
                "dentro_hist": empate >= (lim_empate - 0.05),
                "texto": (
                    f"🏦 {nome} {dt_venc.year} a {br(taxa)}% "
                    f"(Oportunidade · real impl. {br(real_impl, 1)}% · empate {br(empate)}% ≥ {br(lim_empate, 1)}% vs IPCA+ {ano_par})"
                ),
            })
    return out


def _condicao_regra(regra: dict, dados: dict) -> tuple[bool, float | None, bool]:
    """Retorna (satisfeita, valor_atual, ainda_dentro_histerese)."""
    tipo = regra.get("tipo")
    cond = regra.get("condicao")
    alvo = float(regra["valor"])
    ticker = str(regra["ticker"]).upper()

    if tipo == "taxa":
        tit = _taxa_tesouro(dados["tesouro"], ticker)
        atual = float(tit["taxaCompra"]) if tit and isinstance(tit.get("taxaCompra"), (int, float)) and tit["taxaCompra"] > 0 else None
        if atual is None:
            return False, None, False
        if cond == ">=":
            return atual >= alvo, atual, atual >= (alvo - 0.05)
        return atual <= alvo, atual, atual <= (alvo + 0.05)

    precos_velhos = {str(t).upper() for t in (dados.get("precos_velhos") or ())}
    if ticker in precos_velhos:
        return False, None, False

    atual = dados["precos"].get(ticker)
    if atual is None:
        return False, None, False
    if cond == "<=":
        return atual <= alvo, atual, atual <= alvo * 1.01
    if cond == ">=":
        return atual >= alvo, atual, atual >= alvo * 0.99
    return False, atual, False


def _formatar_linha(regra: dict, atual: float, dados: dict) -> str:
    tipo = regra.get("tipo")
    ticker = str(regra["ticker"]).upper()
    alvo = float(regra["valor"])
    nota = str(regra.get("texto") or "").strip()
    tt = dados["tetos"].get(ticker) or {}

    if tipo == "taxa":
        sufixo = f" · {nota}" if nota else ""
        return f"🏦 {ticker} a {br(atual)}% (≥ {br(alvo)}%){sufixo}"
    if tipo == "venda":
        teto = tt.get("teto")
        extra_teto = f" (teto R$ {br(teto)})" if teto else ""
        if teto and float(teto) > 0:
            acima = (atual / float(teto) - 1.0) * 100.0
            vendido = float(dados.get("vendas_mes_acoes") or 0.0)
            isencao = max(0.0, float(REGRAS_019["isencaoMes"]) - vendido)
            info_019 = f"realizar parte: preço {br(acima, 1)}% acima do teto · isenção restante no mês: R$ {br(isencao, 0)}"
            return f"🔴 {ticker} R$ {br(atual)} (≥ R$ {br(alvo)}){extra_teto} · {info_019}"
        return f"🔴 {ticker} R$ {br(atual)} (≥ R$ {br(alvo)}){extra_teto}" + (f" · {nota}" if nota else "")
    if tipo == "observar":
        # Radar "só observar" (26/12/2026): chegou no preço, mas não é ordem de compra.
        partes = [f"👁 {ticker} R$ {br(atual)} (observar ≤ {br(alvo)})"]
        if nota:
            partes.append(nota)
        return " · ".join(partes)

    teto = tt.get("teto")
    margem = ((1.0 - atual / float(teto)) * 100.0) if teto else None
    partes = [f"🟢 {ticker} R$ {br(atual)} (compra ≤ {br(alvo)})"]
    if margem is not None:
        partes.append(f"margem {br(margem, 1)}%")
    if nota:
        partes.append(nota)
    return " · ".join(partes)


def avaliar_alertas(dados: dict, hoje: dt.date | None = None) -> dict:
    hoje_d = hoje or dt.date.today()
    gerado_str = str((dados["meta_mercado"] or {}).get("gerado") or "")
    dt_merc = _parse_data_iso(gerado_str)
    idade_dias = (hoje_d - dt_merc).days if dt_merc else 999

    estado_ant = dados.get("estado") or {"atualizado": None, "regras": {}}
    regras_est = dict(estado_ant.get("regras") or {})

    if idade_dias > MAX_DIAS_PRECO:
        data_br = dt_merc.strftime("%d/%m/%Y") if dt_merc else "desconhecida"
        aviso_id = "sistema:precos_parados"
        novo_est = dict(regras_est)
        ja_avisou = bool((regras_est.get(aviso_id) or {}).get("ativo"))
        novo_est[aviso_id] = {
            "ativo": True,
            "valor": idade_dias,
            "desde": (regras_est.get(aviso_id) or {}).get("desde") or hoje_d.isoformat(),
            "ultimoEnvio": hoje_d.isoformat(),
        }
        msg_parado = (
            f"⚠️ Preços parados desde {data_br} ({idade_dias} dias sem atualizar): "
            "alertas de compra/venda suspensos até o robô voltar."
        )
        return {
            "bloqueado_preco_velho": True,
            "data_mercado": gerado_str or "sem data",
            "novos": [] if ja_avisou else [{"id": aviso_id, "texto": msg_parado}],
            "mensagem": None if ja_avisou else f"{msg_parado}\n\n🔗 {PAINEL_URL}",
            "aviso_preco_parado": msg_parado,
            "estado_novo": {"atualizado": hoje_d.isoformat(), "regras": novo_est},
        }

    # Preços atualizados -> limpa eventual estado de preços parados
    if "sistema:precos_parados" in regras_est:
        regras_est["sistema:precos_parados"] = {
            **regras_est["sistema:precos_parados"],
            "ativo": False,
        }

    candidatas: list[dict] = []
    manuais_compra: set[str] = set()
    vendas_emitidas: set[str] = set()
    novos: list[dict] = []
    novo_est = dict(regras_est)

    # Régua de Renda Fixa (Rodada 41 Parte D)
    tesouro = dados.get("tesouro") or {}
    dt_tes = _parse_data_iso(tesouro.get("atualizado"))
    idade_uteis_tes = _dias_uteis_entre(dt_tes, hoje_d) if dt_tes else 999
    tesouro_velho = idade_uteis_tes > MAX_DIAS_TESOURO
    rf_emitidos_hoje: set[str] = set()
    aviso_tes_id = "sistema:tesouro_parado"

    if tesouro_velho:
        dt_tes_ddmm = dt_tes.strftime("%d/%m") if dt_tes else "desconhecida"
        ja_av_tes = bool((regras_est.get(aviso_tes_id) or {}).get("ativo"))
        novo_est[aviso_tes_id] = {
            "ativo": True,
            "valor": idade_uteis_tes,
            "desde": (regras_est.get(aviso_tes_id) or {}).get("desde") or hoje_d.isoformat(),
            "ultimoEnvio": hoje_d.isoformat(),
        }
        if not ja_av_tes:
            novos.append({
                "id": aviso_tes_id,
                "ticker": "TESOURO",
                "tipo": "sistema",
                "texto": f"⚠️ dados do Tesouro parados desde {dt_tes_ddmm} ({idade_uteis_tes} dias úteis): alertas de renda fixa suspensos.",
            })
    else:
        if aviso_tes_id in novo_est:
            novo_est[aviso_tes_id] = {**novo_est[aviso_tes_id], "ativo": False}
        cfg_rf = dados.get("renda_fixa_regra")
        if isinstance(cfg_rf, dict) and cfg_rf:
            for rf_it in _avaliar_renda_fixa(tesouro, cfg_rf):
                rid = rf_it["id"]
                tk_rf = rf_it["ticker"]
                taxa = rf_it["taxa"]
                ant = regras_est.get(rid) or {}
                estava_ativo = bool(ant.get("ativo"))
                if estava_ativo:
                    if rf_it["dentro_hist"]:
                        ult_av = ant.get("ultimoAlertaValor")
                        ult_val = float(ult_av) if isinstance(ult_av, (int, float)) else float(ant.get("valor") or taxa)
                        if rf_it["satisfeita"] and (taxa - ult_val) >= 0.25 - 1e-9:
                            novos.append({"id": rid, "ticker": tk_rf, "tipo": "taxa", "texto": rf_it["texto"]})
                            rf_emitidos_hoje.add(tk_rf)
                            novo_est[rid] = {
                                **ant,
                                "ativo": True,
                                "valor": taxa,
                                "ultimoAlertaValor": taxa,
                                "ultimoEnvio": hoje_d.isoformat(),
                            }
                        else:
                            novo_est[rid] = {**ant, "ativo": True, "valor": taxa, "ultimoAlertaValor": ult_val}
                    else:
                        novo_est[rid] = {**ant, "ativo": False, "valor": taxa, "saiu": hoje_d.isoformat()}
                else:
                    if rf_it["satisfeita"]:
                        novos.append({"id": rid, "ticker": tk_rf, "tipo": "taxa", "texto": rf_it["texto"]})
                        rf_emitidos_hoje.add(tk_rf)
                        novo_est[rid] = {
                            "ativo": True,
                            "valor": taxa,
                            "ultimoAlertaValor": taxa,
                            "desde": hoje_d.isoformat(),
                            "ultimoEnvio": hoje_d.isoformat(),
                        }
                    elif rid in novo_est:
                        novo_est[rid] = {**ant, "ativo": False, "valor": taxa}

    for r in dados["regras_manuais"]:
        tk = str(r.get("ticker", "")).upper()
        if r.get("tipo") == "compra":
            manuais_compra.add(tk)
        if r.get("tipo") == "taxa" and (tesouro_velho or tk in rf_emitidos_hoje):
            continue
        candidatas.append(r)

    # Regra automática de compra: só carteira + lista "vigiar" (revisão 32-B: o radar inteiro dava 52 alertas),
    # menos a lista "silenciar" (decisão registrada no dossiê), sem duplicar regra manual.
    silenciar = dados.get("silenciar") or {}
    vigiar = dados.get("vigiar") or set()
    for tk, tt in sorted(dados["tetos"].items()):
        t_up = tk.upper()
        compra = tt.get("compra")
        if t_up in manuais_compra or not isinstance(compra, (int, float)) or compra <= 0:
            continue
        em_cart = (dados["carteira"].get(t_up) or 0) > 0
        if not (em_cart or t_up in vigiar):
            continue
        if t_up in silenciar or f"{t_up}:COMPRA" in silenciar:
            continue
        # Rodada 56 C.4: FII com recorrente nao conferido ha 2 meses ou mais nao gera alerta de compra
        if tt.get("semAlertaCompra"):
            continue
        eh_fii =str(tt.get("setor") or "").upper().startswith("FII")
        candidatas.append({
            "id": f"auto:{t_up}:compra",
            "ticker": t_up,
            "tipo": "compra",
            "condicao": "<=",
            "valor": float(compra),
            "texto": ("em carteira" if em_cart else "vigiado") + " · abaixo da compra"
                     + (" · FII sem prioridade (classe acima da meta)" if eh_fii else ""),
            "fonte": "automática (tetos.js)",
        })

    # Regra automática de venda (Spec 019): ação em carteira, fora do núcleo B.A.S.E., teto definitivo, p >= teto * 1,10
    for tk, qtd in sorted(dados["carteira"].items()):
        t_up = tk.upper()
        if not isinstance(qtd, (int, float)) or qtd <= 0:
            continue
        tt = dados["tetos"].get(t_up)
        if not tt or not isinstance(tt.get("teto"), (int, float)) or tt["teto"] <= 0:
            continue
        if _eh_fii_teto(t_up, tt) or tt.get("provisorio"):
            continue
        setor = str(tt.get("setor") or "").strip()
        if not setor or setor.lower() == "outros":
            continue
        if re.search(REGRAS_019["nucleoRe"], setor, re.IGNORECASE):
            continue
        if t_up in silenciar or f"{t_up}:VENDA" in silenciar:
            continue
        gatilho = round(float(tt["teto"]) * float(REGRAS_019["realizarFator"]), 2)
        vendas_emitidas.add(t_up)
        candidatas.append({
            "id": f"auto:{t_up}:venda",
            "ticker": t_up,
            "tipo": "venda",
            "condicao": ">=",
            "valor": gatilho,
            "texto": "fora do núcleo ≥ teto × 1,10 (realizar parte)",
            "fonte": "automática (tetos.js)",
        })

    for r in candidatas:
        rid = str(r["id"])
        ant = regras_est.get(rid) or {}
        estava_ativo = bool(ant.get("ativo"))
        satisfeita, atual, dentro_hist = _condicao_regra(r, dados)

        if atual is None:
            continue

        if estava_ativo:
            if dentro_hist:
                novo_est[rid] = {**ant, "ativo": True, "valor": atual}
            else:
                novo_est[rid] = {**ant, "ativo": False, "valor": atual, "saiu": hoje_d.isoformat()}
        else:
            if satisfeita:
                linha = _formatar_linha(r, atual, dados)
                novos.append({"id": rid, "ticker": r["ticker"], "tipo": r["tipo"], "texto": linha})
                novo_est[rid] = {
                    "ativo": True,
                    "valor": atual,
                    "desde": hoje_d.isoformat(),
                    "ultimoEnvio": hoje_d.isoformat(),
                }
            elif rid in novo_est:
                novo_est[rid] = {**ant, "ativo": False, "valor": atual}

    # Bônus da revisão 32: alertas ativos novos do analista (realização, provento/lucro fora da faixa)
    ativos_analista_ids = set()
    for it in dados["alertas_analista"]:
        if not isinstance(it, dict) or it.get("estado") != "ativo":
            continue
        tipo_it = it.get("tipo")
        # Revisão 32-B: "zona de realização" do analista fica só no painel (B.A.S.E. não se vende por preço;
        # cíclica já tem a regra própria acima). Provento/fundamento só de ativo em carteira ou vigiado;
        # fii_imposto (Rodada 33-B) também encaminha em alta prioridade.
        if tipo_it not in ("provento", "fundamento", "fii_imposto"):
            continue
        tk = str(it.get("ticker", "")).upper()
        if tipo_it != "fii_imposto" and not ((dados["carteira"].get(tk) or 0) > 0 or tk in (dados.get("vigiar") or set())):
            continue
        if tipo_it == "zona_realizacao" and tk in vendas_emitidas:
            continue
        if tipo_it == "fii_imposto":
            doc_id = str((it.get("numeros") or {}).get("doc_id") or it.get("id") or f"{tk}:{tipo_it}")
            rid = f"analista:{tk}:fii_imposto:{doc_id}"
        else:
            rid = f"analista:{it.get('id') or (tk + ':' + str(tipo_it))}"
        ativos_analista_ids.add(rid)
        ant = regras_est.get(rid) or {}
        if not ant.get("ativo"):
            icone = "🔔" if tipo_it != "zona_realizacao" else "🟠"
            novos.append({"id": rid, "ticker": tk, "tipo": tipo_it, "texto": f"{icone} {it.get('texto')}"})
            novo_est[rid] = {"ativo": True, "desde": hoje_d.isoformat(), "ultimoEnvio": hoje_d.isoformat()}

    for rid, val in list(novo_est.items()):
        if rid.startswith("analista:") and ":fii_imposto:" not in rid and val.get("ativo") and rid not in ativos_analista_ids:
            novo_est[rid] = {**val, "ativo": False, "saiu": hoje_d.isoformat()}

    mensagem = None
    if novos:
        data_ref = dt_merc.strftime("%d/%m/%Y") if dt_merc else gerado_str
        cabecalho = f"📊 Painel Barsi · Alertas ({len(novos)}) · preços de {data_ref}"
        rodape = f"🔗 {PAINEL_URL}"
        linhas_corpo = []
        usado = len(cabecalho) + len(rodape) + 6
        ocultos = 0
        linhas_emitir = [x["texto"] for x in novos]
        if any(str(x.get("id", "")).startswith("rf:") for x in novos):
            linhas_emitir.append(f"ℹ️ {RF_TEXTO_FIXO}")
        for ln in linhas_emitir:
            if usado + len(ln) + 1 <= 3850:
                linhas_corpo.append(ln)
                usado += len(ln) + 1
            else:
                ocultos += 1
        if ocultos:
            linhas_corpo.append(f"… e +{ocultos} alerta(s) no painel.")
        corpo = "\n".join(linhas_corpo)
        mensagem = f"{cabecalho}\n\n{corpo}\n\n{rodape}"

    return {
        "bloqueado_preco_velho": False,
        "data_mercado": gerado_str,
        "novos": novos,
        "mensagem": mensagem,
        "estado_novo": {"atualizado": hoje_d.isoformat(), "regras": novo_est},
    }


def _eh_feriado_b3(data: dt.date) -> bool:
    return data.isoformat() in FERIADOS_B3 or data.strftime("%m-%d") in FERIADOS_FIXOS_B3


def _formatar_qtd(quant: float) -> str:
    if float(quant).is_integer():
        return str(int(quant))
    return br(quant, 4).rstrip("0").rstrip(",")


def listar_ordens_dia(dados: dict, hoje: dt.date | None = None) -> list[dict]:
    """Devolve a lista estruturada de ordens abertas validas para hoje (ou [] em fim de semana/feriado B3)."""
    hoje_d = hoje or dt.date.today()
    if hoje_d.weekday() >= 5 or _eh_feriado_b3(hoje_d):
        return []

    ordens_raw = dados.get("ordens_dia") or []
    gerado_str = str((dados.get("meta_mercado") or {}).get("gerado") or "")
    dt_merc = _parse_data_iso(gerado_str)
    precos = dados.get("precos") or {}
    precos_data = {str(k).upper(): v for k, v in (dados.get("precos_data") or {}).items()}
    precos_velhos = {str(t).upper() for t in (dados.get("precos_velhos") or ())}

    out: list[dict] = []
    for item in ordens_raw:
        if not isinstance(item, dict):
            continue
        ticker = str(item.get("ticker") or "").strip().upper()
        quant = item.get("quant")
        limite = item.get("limite")
        if not ticker or not isinstance(quant, (int, float)) or not isinstance(limite, (int, float)):
            continue
        q = float(quant)
        lim = float(limite)
        if q <= 0 or lim <= 0:
            continue
        ate_raw = item.get("ate")
        ate_dt = _parse_data_iso(ate_raw)
        if ate_dt is not None and ate_dt < hoje_d:
            continue
        desde_dt = _parse_data_iso(item.get("desde"))
        if desde_dt is not None and desde_dt > hoje_d:
            continue

        lim_regra = item.get("limiteRegra")
        lim_regra_val = round(float(lim_regra), 4) if isinstance(lim_regra, (int, float)) and float(lim_regra) > 0 else None

        dt_cot = _parse_data_iso(precos_data.get(ticker)) or dt_merc
        ultimo_raw = precos.get(ticker)
        ultimo_val = float(ultimo_raw) if isinstance(ultimo_raw, (int, float)) and float(ultimo_raw) > 0 else None
        venda = str(item.get("tipo") or "compra").strip().lower() == "venda"
        if venda:
            no_preco = bool(ultimo_val is not None and ultimo_val >= lim)
        else:
            no_preco = bool(ultimo_val is not None and ultimo_val <= lim)

        out.append({
            "ticker": ticker,
            "tipo": "venda" if venda else "compra",
            "quant": int(q) if q.is_integer() else q,
            "limite": lim,
            "limiteRegra": lim_regra_val,
            "ate": str(ate_raw) if ate_raw else None,
            "ultimo": ultimo_val,
            "dataUltimo": dt_cot.isoformat() if dt_cot is not None else None,
            "noPreco": no_preco,
            "precoVelho": ticker in precos_velhos,
        })
    return out


def formatar_ordens_dia(ordens: list[dict], hoje: dt.date | None = None) -> str | None:
    """Formata a lista de listar_ordens_dia na mensagem matinal do Telegram (ou None se vazia)."""
    if not ordens:
        return None
    hoje_d = hoje or dt.date.today()
    ontem_d = hoje_d - dt.timedelta(days=1)

    linhas = [f"📋 Ordens do dia {hoje_d.strftime('%d/%m')} (Nubank: valem só hoje)"]
    total = 0.0
    total_venda = 0.0
    for o in ordens:
        tk = o["ticker"]
        q = float(o["quant"])
        lim = float(o["limite"])
        venda = o.get("tipo") == "venda"
        if venda:
            total_venda += q * lim
        else:
            total += q * lim
        lim_regra = o.get("limiteRegra")
        subir = (
            f" (pode subir até R$ {br(float(lim_regra))})"
            if isinstance(lim_regra, (int, float)) and float(lim_regra) > 0
            else ""
        )
        dt_cot = _parse_data_iso(o.get("dataUltimo"))
        if dt_cot is None:
            data_suf = " (sem data)"
        elif dt_cot < ontem_d or dt_cot > hoje_d:
            data_suf = f" ({dt_cot.strftime('%d/%m')})"
        else:
            data_suf = ""
        velho_suf = " ⚠️ preço velho" if o.get("precoVelho") else ""
        ultimo = o.get("ultimo")
        if isinstance(ultimo, (int, float)) and float(ultimo) > 0:
            u = float(ultimo)
            ja_no_preco = " · ✅ já no preço" if o.get("noPreco") else ""
            ult_txt = f"último R$ {br(u)}{data_suf}{velho_suf}{ja_no_preco}"
        else:
            ult_txt = "último indisponível"
        if venda:
            linhas.append(f"• VENDER {tk} · {_formatar_qtd(q)} × R$ {br(lim)} (preço mínimo) · {ult_txt}")
        else:
            linhas.append(f"• {tk} · {_formatar_qtd(q)} × R$ {br(lim)}{subir} · {ult_txt}")

    if total > 0:
        linhas.append(f"Total se todas executarem: R$ {br(total)}")
    if total_venda > 0:
        linhas.append(f"Vendas: entram ~R$ {br(total_venda)} (liquida em D+2)")
    return "\n".join(linhas)


def montar_ordens_dia(dados: dict, hoje: dt.date | None = None) -> str | None:
    """Monta a mensagem matinal de ordens abertas (ordensDia) ou retorna None se vazia/feriado/fim de semana."""
    return formatar_ordens_dia(listar_ordens_dia(dados, hoje=hoje), hoje=hoje)


def enviar_telegram(token: str, chat_id: str, texto: str) -> None:
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = json.dumps({
        "chat_id": chat_id,
        "text": texto,
        "disable_web_page_preview": True,
    }).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        res = json.loads(resp.read().decode("utf-8"))
    if not res.get("ok"):
        raise RuntimeError(f"Falha ao enviar Telegram: {res}")


def _enviar_com_tratamento(token: str, chat_id: str, texto: str, ok_msg: str) -> int:
    try:
        enviar_telegram(token, chat_id, texto)
        print(ok_msg)
        return 0
    except urllib.error.HTTPError as exc:
        corpo = exc.read().decode("utf-8", "replace")[:300]
        dica = {401: "TELEGRAM_BOT_TOKEN inválido (chave errada ou de outro bot)",
                400: "TELEGRAM_CHAT_ID errado ou você ainda não mandou 'oi' a este bot",
                403: "o bot foi bloqueado no Telegram"}.get(exc.code, "")
        print(f"[erro] Telegram HTTP {exc.code}: {corpo} {('→ ' + dica) if dica else ''}", file=sys.stderr)
        return 1
    except (urllib.error.URLError, RuntimeError) as exc:
        print(f"[erro] Envio ao Telegram falhou: {exc}", file=sys.stderr)
        return 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Verifica alertas do Painel Barsi e envia no Telegram.")
    ap.add_argument("--simular", action="store_true", help="Imprime a mensagem na tela sem enviar nem salvar estado.")
    ap.add_argument("--ordens-do-dia", action="store_true", help="Monta e envia apenas as ordens abertas do bloco ordensDia.")
    args = ap.parse_args(argv)

    dados = carregar_dados(DADOS)

    if args.ordens_do_dia:
        msg_ordens = montar_ordens_dia(dados)
        if args.simular:
            print(msg_ordens or "Nenhuma ordem do dia para enviar hoje (lista vazia, fim de semana ou feriado B3).")
            return 0
        token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
        chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
        if not token or not chat_id:
            print("[aviso] TELEGRAM_BOT_TOKEN ou TELEGRAM_CHAT_ID ausentes no ambiente; passo encerrado sem falhar.")
            return 0
        if not msg_ordens:
            print("OK: nenhuma ordem do dia para enviar hoje.")
            return 0
        return _enviar_com_tratamento(token, chat_id, msg_ordens, "OK: ordens do dia enviadas ao Telegram.")

    res = avaliar_alertas(dados)

    if args.simular:
        if res["mensagem"]:
            print(res["mensagem"])
        else:
            print(f"Nenhum alerta novo hoje (base de preços: {res['data_mercado']}).")
        return 0

    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("[aviso] TELEGRAM_BOT_TOKEN ou TELEGRAM_CHAT_ID ausentes no ambiente; passo encerrado sem falhar.")
        return 0

    if res["mensagem"]:
        rc = _enviar_com_tratamento(token, chat_id, res["mensagem"], f"OK: {len(res['novos'])} alerta(s) enviado(s) ao Telegram.")
        if rc != 0:
            return rc
    else:
        print(f"OK: nenhum alerta novo para enviar (base {res['data_mercado']}).")

    (DADOS / "alertas_estado.json").write_text(
        json.dumps(res["estado_novo"], ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
