"""Gera dados/bot.json com o resumo consolidado para o bot do Telegram (Rodada 55).

Uso:
  python tools/bot_resumo.py
  python tools/bot_resumo.py --dados-dir dados --saida dados/bot.json
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

try:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
    TZ_BRT: dt.tzinfo = ZoneInfo("America/Sao_Paulo")
except (ImportError, ZoneInfoNotFoundError):
    TZ_BRT = dt.timezone(dt.timedelta(hours=-3))

sys.path.insert(0, str(Path(__file__).resolve().parent))
import alertas

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

TICKERS_INTL = {"VTI", "SCHD", "IVV", "TFLO"}
TICKERS_CRIPTO = {"BTC", "ETH", "SOL"}
RX_RENDA_FIXA = re.compile(r"^(?:TESOURO-|LCI-|LCA-|CDB-)", re.I)


def _num(val, *, positive: bool = False) -> float | None:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        return None
    f = float(val)
    if positive and f <= 0:
        return None
    return f


def _cotacao_usd_brl(hist: dict, data_iso: str | None) -> float | None:
    d_obj = hist.get("USDBRL") or {}
    c = d_obj.get("c") or []
    d = d_obj.get("d") or []
    if not c:
        return None
    if data_iso and d and len(d) == len(c):
        if data_iso in d:
            return _num(c[d.index(data_iso)], positive=True)
        for idx in range(len(d) - 1, -1, -1):
            if str(d[idx]) <= data_iso:
                return _num(c[idx], positive=True)
    return _num(c[-1], positive=True)


def _preco_fonte_unica(
    ticker: str,
    *,
    merc_map: dict[str, tuple[float, str | None]],
    hist: dict,
    meta_hist_gerado: str,
) -> tuple[float | None, str | None, float | None]:
    """Retorna (preco_brl, data_iso, var_dia_pct) pela regra unica (mercado vs fechamento)."""
    tk = ticker.upper()
    merc_cand = merc_map.get(tk)

    h = hist.get(tk) or {}
    c_list = h.get("c") or []
    d_list = h.get("d") or []
    hist_cand: tuple[float, str | None] | None = None
    if c_list:
        ult_c = _num(c_list[-1], positive=True)
        if ult_c is not None:
            d_raw = h.get("d1") or (d_list[-1] if d_list else None) or meta_hist_gerado
            dt_h = alertas._parse_data_iso(d_raw)
            hist_cand = (ult_c, dt_h.isoformat() if dt_h else None)

    escolhido: tuple[float, str | None] | None = None
    if merc_cand and hist_cand:
        escolhido = merc_cand if (merc_cand[1] or "") >= (hist_cand[1] or "") else hist_cand
    elif merc_cand:
        escolhido = merc_cand
    elif hist_cand:
        escolhido = hist_cand

    if escolhido is None:
        return None, None, None

    preco_raw, data_iso = escolhido
    eh_intl = (str(h.get("moeda") or "").upper() == "USD") or (tk in TICKERS_INTL)
    if eh_intl:
        # Painel (obterPrecoAtivo sem data) usa sempre o fechamento mais recente do USDBRL
        cambio = _cotacao_usd_brl(hist, None)
        if cambio is None:
            return None, data_iso, None
        preco_brl = round(preco_raw * cambio, 2)
    else:
        preco_brl = round(preco_raw, 2)

    # Variacao do dia a partir do fechamento anterior no historico.js
    var_pct: float | None = None
    if len(c_list) >= 2:
        dt_h_ult = hist_cand[1] if hist_cand else None
        ref_idx = -2 if (dt_h_ult and data_iso and data_iso <= dt_h_ult) else -1
        if abs(ref_idx) <= len(c_list):
            p_base = _num(c_list[ref_idx], positive=True)
            if p_base is not None:
                # Para ativos em USD, compara fechamentos na mesma moeda do historico (preco_raw vs p_base)
                var_pct = round((preco_raw - p_base) / p_base * 100.0, 1)

    return preco_brl, data_iso, var_pct


def gerar_bot_resumo(dados_dir: Path = alertas.DADOS, hoje: dt.date | None = None) -> dict:
    dados = alertas.carregar_dados(dados_dir)
    agora_brt = dt.datetime.now(TZ_BRT)
    hoje_d = hoje or agora_brt.date()

    # 1. Ordens do dia (exatamente as mesmas funcoes usadas no alertas.py)
    ordens_brutas = alertas.listar_ordens_dia(dados, hoje=hoje_d)
    texto_ordens = alertas.formatar_ordens_dia(ordens_brutas, hoje=hoje_d)
    ordens_out = [
        {
            "ticker": o["ticker"],
            "quant": o["quant"],
            "limite": o["limite"],
            "limiteRegra": o["limiteRegra"],
            "ate": o["ate"],
            "ultimo": o["ultimo"],
            "dataUltimo": o["dataUltimo"],
            "noPreco": o["noPreco"],
        }
        for o in ordens_brutas
    ]

    # 2. Tetos do tetos.js
    tetos_src = dados.get("tetos") or {}
    tetos_out: dict[str, dict] = {}
    for tk, d in sorted(tetos_src.items()):
        if not isinstance(d, dict):
            continue
        teto = _num(d.get("teto"), positive=True)
        compra = _num(d.get("compra"), positive=True)
        preco = _num(d.get("preco"), positive=True)
        margem = round((teto - preco) / teto * 100.0, 1) if (teto and preco) else None
        tetos_out[str(tk).upper()] = {
            "teto": round(teto, 2) if teto is not None else None,
            "compra": round(compra, 2) if compra is not None else None,
            "preco": round(preco, 2) if preco is not None else None,
            "data": d.get("data"),
            "margemPct": margem,
            "metodo": d.get("metodo"),
            "setor": d.get("setor"),
        }
        # Rodada 56 C.4: selo de FII sem recorrente conferido (sem alerta de compra)
        if d.get("semAlertaCompra"):
            tetos_out[str(tk).upper()]["selo"] = d.get("selo") or "recorrente não conferido"

    # 3. Carteira (somente renda variavel; BTC/ETH/SOL usam robo ou null)
    hist = alertas.ler_js_json(dados_dir / "historico.js", "FEHMIR_HIST", {}) or {}
    meta_hist = alertas.ler_js_json(dados_dir / "historico.js", "FEHMIR_HIST_META", {}) or {}
    meta_hist_gerado = str(meta_hist.get("gerado") or "")
    meta_merc_gerado = str((dados.get("meta_mercado") or {}).get("gerado") or "")
    dt_merc_meta = alertas._parse_data_iso(meta_merc_gerado)

    merc_map: dict[str, tuple[float, str | None]] = {}
    for tk, p in (dados.get("precos") or {}).items():
        tk_u = str(tk).upper()
        p_val = _num(p, positive=True)
        if p_val is not None:
            d_iso = (dados.get("precos_data") or {}).get(tk_u) or (dt_merc_meta.isoformat() if dt_merc_meta else None)
            merc_map[tk_u] = (p_val, d_iso)

    carteira_src = dados.get("carteira") or {}
    ativos_cart: dict[str, dict] = {}
    total_cart = 0.0
    datas_precos: list[str] = []

    for tk_raw, q_raw in carteira_src.items():
        tk = str(tk_raw).upper().strip()
        if RX_RENDA_FIXA.match(tk):
            continue
        quant = _num(q_raw, positive=True)
        if quant is None:
            continue

        preco_brl, data_iso, var_pct = _preco_fonte_unica(
            tk,
            merc_map=merc_map,
            hist=hist,
            meta_hist_gerado=meta_hist_gerado,
        )
        # Cripto entra com preco=null se o robo nao tiver cotacao
        if tk in TICKERS_CRIPTO and preco_brl is None:
            valor = None
        elif preco_brl is not None:
            valor = round(quant * preco_brl, 2)
            total_cart += valor
            if data_iso:
                datas_precos.append(data_iso)
        else:
            valor = None

        t_info = tetos_out.get(tk) or {}
        ativos_cart[tk] = {
            "quant": quant,
            "preco": preco_brl,
            "data": data_iso,
            "valor": valor,
            "varDiaPct": var_pct,
            "teto": t_info.get("teto"),
            "compra": t_info.get("compra"),
        }
        if t_info.get("selo"):
            ativos_cart[tk]["selo"] = t_info["selo"]

    carteira_out = {
        "total": round(total_cart, 2),
        "dataPrecos": max(datas_precos) if datas_precos else None,
        "notaRendaFixa": "(só renda variável)",
        "ativos": ativos_cart,
    }

    # 4. Regras de alertas (disparada calculada pela mesma _condicao_regra do alertas.py)
    alertas_out: list[dict] = []
    for r in dados.get("regras_manuais") or []:
        if not isinstance(r, dict) or not r.get("ticker"):
            continue
        satisfeita, atual, _ = alertas._condicao_regra(r, dados)
        tk = str(r["ticker"]).upper()
        ultimo = round(float(atual), 2) if atual is not None else _num((dados.get("precos") or {}).get(tk), positive=True)
        alertas_out.append({
            "ticker": tk,
            "tipo": r.get("tipo"),
            "condicao": r.get("condicao"),
            "valor": _num(r.get("valor")),
            "texto": r.get("texto"),
            "ultimo": ultimo,
            "disparada": bool(satisfeita),
        })

    # 5. Vigia (itens de dados/vigia.js, ou null se arquivo nao existir)
    vigia_path = dados_dir / "vigia.js"
    vigia_out = None
    if vigia_path.exists():
        vigia_obj = alertas.ler_js_json(vigia_path, "FEHMIR_VIGIA", None)
        if isinstance(vigia_obj, dict):
            vigia_out = vigia_obj.get("itens") if isinstance(vigia_obj.get("itens"), list) else []

    gerado_dt = dt.datetime.combine(hoje_d, agora_brt.timetz()) if hoje else agora_brt
    return {
        "gerado": gerado_dt.isoformat(timespec="seconds"),
        "ordens": ordens_out,
        "textoOrdens": texto_ordens,
        "tetos": tetos_out,
        "carteira": carteira_out,
        "alertas": alertas_out,
        "vigia": vigia_out,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Gera dados/bot.json para o bot do Telegram.")
    ap.add_argument("--dados-dir", type=Path, default=alertas.DADOS)
    ap.add_argument("--saida", type=Path)
    ap.add_argument("--hoje", type=str, help="Data YYYY-MM-DD (uso em testes).")
    args = ap.parse_args(argv)

    dt_hoje = dt.date.fromisoformat(args.hoje) if args.hoje else None
    saida = args.saida or (args.dados_dir / "bot.json")
    resumo = gerar_bot_resumo(dados_dir=args.dados_dir, hoje=dt_hoje)
    saida.write_text(json.dumps(resumo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"OK: {saida} gerado ({len(resumo['tetos'])} tetos, {len(resumo['carteira']['ativos'])} ativos em carteira, total R$ {alertas.br(resumo['carteira']['total'])}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
