"""Conferência independente do IR (spec 016, constituição VI): refaz a apuração em Python, sem o painel,
a partir de DEFAULT_TRANSACOES (lido do painel) + dados/lancamentos_assistente.js (mesma junção do carregarExtrato
num perfil limpo) e dos casos sintéticos de tools/testes/fixtures/ir/extrato_sintetico.js.

Uso: python tools/testes/ir_conferencia.py   (imprime a tabela mensal e os PMs usados)
"""
from __future__ import annotations

import calendar
import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from alertas import ler_js_json, ler_objeto_js_flex  # noqa: E402

SINT = ROOT / "tools" / "testes" / "fixtures" / "ir" / "extrato_sintetico.js"
falhas: list[str] = []
ISENCAO, AL_ACOES, AL_FII, MINIMO, IRRF, IRRF_DISP = 20000.0, 0.15, 0.20, 10.0, 0.00005, 1.0


def check(nome, ok, detalhe=""):
    print(("OK    " if ok else "FALHA ") + nome + ("" if ok else f" :: {detalhe}"))
    if not ok:
        falhas.append(nome)


def extrato_real() -> list:
    html = (ROOT / "painel-barsi.html").read_text(encoding="utf-8")
    i = html.index("const DEFAULT_TRANSACOES = ") + len("const DEFAULT_TRANSACOES = ")
    base = ler_objeto_js_flex(html[i:], [])
    lanc = ler_js_json(ROOT / "dados" / "lancamentos_assistente.js", "FEHMIR_LANC_ASSIST", []) or []
    out = list(base)

    def mesma(a, b):
        mp = not (a.get("preco", 0) > 0 and b.get("preco", 0) > 0) or abs(a["preco"] - b["preco"]) < 0.005
        return a.get("ticker") == b.get("ticker") and a.get("tipo") == b.get("tipo") and abs((a.get("quant") or 0) - (b.get("quant") or 0)) < 1e-8 and mp \
            and (a.get("data") == b.get("data") or len(str(b.get("quant")).split(".")[-1]) >= 6)
    for l in lanc:
        if not any((l.get("id") and t.get("id") == l["id"]) or mesma(t, l) for t in out):
            out.append(dict(l))
    return out


def categoria(l) -> str:
    cat = str(l.get("cat") or "").upper()
    tk = str(l.get("ticker") or "").upper()
    if cat in ("FIIS", "FII"):
        return "fii"
    if cat.startswith("A"):  # AÇÕES (inclui units)
        return "etf_bdr" if re.fullmatch(r"[A-Z]{4}3[2-5]", tk) else "acoes"
    if cat == "ETFS" and re.fullmatch(r"[A-Z]{4}11", tk):
        return "etf_bdr"
    if cat in ("CRIPTO", "ETFS", "EXTERIOR", "INTERNACIONAL"):
        return "fase2"
    return "ignorar"


def ultimo_dia_util_mes_seguinte(mes: str) -> str:
    a, m = map(int, mes.split("-"))
    a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    d = dt.date(a, m, calendar.monthrange(a, m)[1])
    feriados_fixos = {"01-01", "04-21", "05-01", "09-07", "10-12", "11-02", "11-15", "11-20", "12-24", "12-25", "12-31"}
    while d.weekday() >= 5 or d.strftime("%m-%d") in feriados_fixos:
        d -= dt.timedelta(days=1)
    return d.isoformat()


def apurar(extrato: list, prej_ini=(0.0, 0.0), assist_data_ir: dict | None = None):
    assist_data_ir = assist_data_ir or {}
    ops = [dict(l, _i=i) for i, l in enumerate(extrato) if l.get("tipo") in ("Compra", "Reinvestimento", "Venda")]
    ops.sort(key=lambda l: (l["data"], 0 if l["tipo"] != "Venda" else 1, l["_i"]))
    pos, vendas = {}, []
    for l in ops:
        c = categoria(l)
        if c == "ignorar":
            continue
        tk, q, p = l["ticker"], float(l["quant"]), float(l["preco"])
        st = pos.setdefault(tk, {"q": 0.0, "custo": 0.0})
        if l["tipo"] != "Venda":
            st["q"] += q
            st["custo"] += q * p + float(l.get("taxa") or 0)
            continue
        if c == "fase2":
            continue
        pm = st["custo"] / st["q"] if st["q"] > 0 else None
        bruto = q * p
        res = bruto - float(l.get("taxa") or 0) - q * pm if pm else None
        st["custo"] -= q * (pm or 0)
        st["q"] -= q
        if st["q"] <= 1e-9:
            st["q"], st["custo"] = 0.0, 0.0
        data = l.get("data_ir") or assist_data_ir.get(l.get("id")) or l["data"]
        vendas.append({"data": data, "ticker": tk, "cat": c, "bruto": bruto, "liquido": bruto - float(l.get("taxa") or 0), "pm": pm, "resultado": res})
    meses = {}
    for v in vendas:
        meses.setdefault(v["data"][:7], []).append(v)
    prej_a, prej_f = abs(prej_ini[0]), abs(prej_ini[1])
    acum, saida = 0.0, []
    for mes in sorted(meses):
        vs = meses[mes]
        vend_isen = sum(v["bruto"] for v in vs if v["cat"] == "acoes")
        l_acao = sum(v["resultado"] or 0 for v in vs if v["cat"] == "acoes")
        l_etf = sum(v["resultado"] or 0 for v in vs if v["cat"] == "etf_bdr")
        l_fii = sum(v["resultado"] or 0 for v in vs if v["cat"] == "fii")
        isento = vend_isen <= ISENCAO
        trib_a = l_etf + ((l_acao if l_acao < 0 else 0) if isento else l_acao)
        if trib_a < 0:
            prej_a += -trib_a
            base_a = 0.0
        else:
            uso = min(prej_a, trib_a)
            prej_a -= uso
            base_a = trib_a - uso
        if l_fii < 0:
            prej_f += -l_fii
            base_f = 0.0
        else:
            uso = min(prej_f, l_fii)
            prej_f -= uso
            base_f = l_fii - uso
        ir = base_a * AL_ACOES + base_f * AL_FII
        irrf = sum(v["bruto"] for v in vs) * IRRF
        irrf = 0.0 if irrf <= IRRF_DISP else irrf
        total = max(0.0, ir - irrf) + acum
        darf, acum = (0.0, total) if total < MINIMO else (total, 0.0)
        saida.append({"mes": mes, "vend_acoes": vend_isen, "isento": isento, "res_acoes": l_acao + l_etf, "res_fii": l_fii, "ir": ir, "darf": darf,
                      "acum": acum, "prej_acoes": prej_a, "prej_fii": prej_f, "venc": ultimo_dia_util_mes_seguinte(mes),
                      "vendas_fii_liq": sum(v["liquido"] for v in vs if v["cat"] == "fii")})
    return saida, vendas, pos


def main() -> int:
    ext = extrato_real()
    lanc = ler_js_json(ROOT / "dados" / "lancamentos_assistente.js", "FEHMIR_LANC_ASSIST", []) or []
    dir_ = {l["id"]: l["data_ir"] for l in lanc if l.get("data_ir")}
    meses, vendas, pos = apurar(ext, assist_data_ir=dir_)
    print("Mês     | vendas ações (bruto) | isento | resultado ações | resultado FII | IR    | DARF  | prejuízo ações | prejuízo FII | vence")
    for m in meses:
        print(f"{m['mes']} | {m['vend_acoes']:20.2f} | {'sim' if m['isento'] else 'não':6} | {m['res_acoes']:15.2f} | {m['res_fii']:13.2f} | {m['ir']:5.2f} | {m['darf']:5.2f} | {m['prej_acoes']:14.2f} | {m['prej_fii']:12.2f} | {m['venc']}")
    print("Vendas apuradas:")
    for v in vendas:
        print(f"  {v['data']} {v['ticker']:7} {v['cat']:7} bruto {v['bruto']:8.2f} PM {v['pm'] if v['pm'] is None else round(v['pm'], 4)} resultado {v['resultado'] if v['resultado'] is None else round(v['resultado'], 2)}")
    by = {m["mes"]: m for m in meses}
    tr = [v for v in vendas if v["ticker"] == "TRXF11" and v["data"] == "2026-12-23"]
    check("TRXF11 23/12/2026 = −240,87", tr and abs(tr[0]["resultado"] + 240.87) < 0.01, tr)
    check("FII out/26 = −38,36 (RZTR11 −31,49 + VILG11 −6,87)", abs(by["2026-10"]["res_fii"] + 38.36) < 0.01, by["2026-10"]["res_fii"])
    check("FII nov/26 = −59,21 (XPML11)", abs(by["2026-11"]["res_fii"] + 59.21) < 0.01, by["2026-11"]["res_fii"])
    check("FII dez/26 = −719,48 (com GGRC11 de 28/12)", abs(by["2026-12"]["res_fii"] + 719.48) < 0.01, by["2026-12"]["res_fii"])
    check("Saldo de prejuízo de FII em 31/12/2026 = −817,05", abs(by["2026-12"]["prej_fii"] - 817.05) < 0.01, by["2026-12"]["prej_fii"])
    check("DARF R$ 0 em out, nov e dez/26", all(by[k]["darf"] == 0 for k in ("2026-10", "2026-11", "2026-12")), [by[k]["darf"] for k in ("2026-10", "2026-11", "2026-12")])
    lg = [v for v in vendas if v["ticker"] == "LOGG3"]
    check("LOGG3 23/11 pelo PM 19,51: 19,67 − 0,01 − 19,51 = +0,15, nov isento", lg and abs(lg[0]["resultado"] - 0.15) < 0.01 and by["2026-11"]["isento"], lg)
    cp = [v for v in vendas if v["ticker"] == "CPLE3"]
    check("CPLE3 apurada na data real (data_ir 12/11/2025)", cp and cp[0]["data"] == "2025-11-12", cp)
    check("Vendas de FII de dez/26 (líquido) = R$ 1.465,88 (com GGRC11 de 28/12)", abs(by["2026-12"]["vendas_fii_liq"] - 1465.88) < 0.01, by["2026-12"]["vendas_fii_liq"])
    check("Vencimento do DARF de dez/2026 = 29/01/2027", by["2026-12"]["venc"] == "2027-01-29", by["2026-12"]["venc"])
    print("PMs usados (conferir com o extrato da corretora): " + ", ".join(f"{v['ticker']} {v['pm']:.2f}" for v in vendas if v["ticker"] in ("RECR11", "RZAG11", "TRXF11")))

    _t = SINT.read_text(encoding="utf-8")
    S = json.loads(_t[_t.index("{"): _t.rindex("}") + 1])
    for caso in S["casos"]:
        ms, vs, _ = apurar(caso["extrato"], tuple(caso.get("prejuizoInicial", [0, 0])))
        ult = {m["mes"]: m for m in ms}[caso["mes"]]
        e = caso["esperado"]
        ok = all(abs(ult[k] - v) < 0.01 if isinstance(v, (int, float)) and not isinstance(v, bool) else ult[k] == v for k, v in e.items())
        check(f"Sintético {caso['nome']}", ok, {k: ult[k] for k in e})
    print(f"\n{len(falhas)} falha(s)." if falhas else "\nConferência do IR OK.")
    return 1 if falhas else 0


if __name__ == "__main__":
    raise SystemExit(main())
