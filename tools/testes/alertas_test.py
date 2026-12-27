"""Testes unitários com fixture dos alertas Telegram + histerese anti-spam + trava de preço velho."""
from __future__ import annotations

import copy
import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from alertas import REGRAS_019 as ALERTAS_REGRAS_019, avaliar_alertas  # noqa: E402
from analista import REGRAS_019 as ANALISTA_REGRAS_019  # noqa: E402
from checar_segredos import PADROES  # noqa: E402
from novidades import ALERTA_FII_IR_TEXTO, detecta_tributacao_fii  # noqa: E402


def _fixture_base() -> dict:
    return {
        "meta_mercado": {"gerado": "2026-11-25 18:00"},
        "precos": {
            "ITSA4": 12.90,   # <= 13.00 -> DISPARA compra manual
            "VISC11": 95.00,  # > 91.65 -> NÃO dispara
            "TAEE11": 35.00,  # <= 36.00 (automática) -> DISPARA
            "PETR4": 48.50,   # >= 38.00 * 1.2 = 45.60 em cíclica na carteira -> DISPARA venda
        },
        "tetos": {
            "ITSA4": {"teto": 15.00, "compra": 13.50, "setor": "Bancos", "metodo": "Bazin"},
            "VISC11": {"teto": 96.47, "compra": 91.65, "setor": "Shopping", "metodo": "FII"},
            "TAEE11": {"teto": 37.90, "compra": 36.00, "setor": "Elétricas · Transmissão", "metodo": "Bazin"},
            "PETR4": {"teto": 38.00, "compra": 30.40, "setor": "Commodities", "metodo": "Bazin"},
        },
        "carteira": {
            "PETR4": 7,
            "TAEE11": 4,  # automática vale só para carteira + "vigiar" (revisão 32-B)
        },
        "vigiar": set(),
        "silenciar": {},
        "tesouro": {
            "atualizado": "2026-11-25",
            "titulos": [
                {"nome": "Tesouro IPCA+", "ticker": "TESOURO-IPCA-2032", "vencimento": "2032-08-15", "taxaCompra": 7.75}
            ],
        },
        "regras_manuais": [
            {"id": "manual:ITSA4:compra", "ticker": "ITSA4", "tipo": "compra", "condicao": "<=", "valor": 13.00, "texto": "compra 2-3"},
            {"id": "manual:VISC11:compra", "ticker": "VISC11", "tipo": "compra", "condicao": "<=", "valor": 91.65, "texto": "até 2 cotas"},
            {"id": "manual:TESOURO-IPCA-2032:taxa", "ticker": "TESOURO-IPCA-2032", "tipo": "taxa", "condicao": ">=", "valor": 7.50, "texto": "aporte R$ 40-50"},
        ],
        "alertas_analista": [],
        "estado": {"atualizado": None, "regras": {}},
    }


def main() -> int:
    hoje = dt.date(2026, 11, 25)
    d1 = _fixture_base()

    # 1 e 2. Regras que devem disparar vs não disparar (sem lista vazia e sem duplicar ITSA4)
    r1 = avaliar_alertas(d1, hoje=hoje)
    ids1 = {x["id"] for x in r1["novos"]}
    assert "manual:ITSA4:compra" in ids1, f"ITSA4 deveria disparar: {ids1}"
    assert "auto:ITSA4:compra" not in ids1, f"ITSA4 não deve duplicar com automática: {ids1}"
    assert "manual:VISC11:compra" not in ids1, f"VISC11 não deveria disparar a 95,00: {ids1}"
    assert "auto:TAEE11:compra" in ids1, f"TAEE11 automática deveria disparar: {ids1}"
    assert "auto:PETR4:venda" in ids1, f"PETR4 cíclica >= teto*1,2 deveria disparar venda: {ids1}"
    assert "manual:TESOURO-IPCA-2032:taxa" in ids1, f"TESOURO-IPCA-2032 taxa deveria disparar: {ids1}"
    assert r1["mensagem"] and "felipecosta-silva.github.io/painel-barsi/" in r1["mensagem"], r1["mensagem"]

    # 3. Repetição com mesmos valores deve ser suprimida pelo anti-spam
    d2 = copy.deepcopy(d1)
    d2["estado"] = r1["estado_novo"]
    r2 = avaliar_alertas(d2, hoje=hoje)
    assert len(r2["novos"]) == 0 and r2["mensagem"] is None, f"Esperava supressão, veio {r2['novos']}"

    # 4a. Dentro da histerese (+0,5% no preço, -0,03 p.p. na taxa) ainda NÃO reseta nem dispara
    d3 = copy.deepcopy(d1)
    d3["estado"] = r2["estado_novo"]
    d3["precos"]["ITSA4"] = 13.06  # <= 13.00 * 1.01 (13.13) -> ainda preso na histerese
    d3["tesouro"]["titulos"][0]["taxaCompra"] = 7.47  # >= 7.50 - 0.05 (7.45) -> ainda preso
    r3 = avaliar_alertas(d3, hoje=hoje)
    assert r3["estado_novo"]["regras"]["manual:ITSA4:compra"]["ativo"] is True
    assert r3["estado_novo"]["regras"]["manual:TESOURO-IPCA-2032:taxa"]["ativo"] is True

    # 4b. Sai da faixa além da histerese (> +1% no preço e < -0,05 p.p. na taxa) -> reseta
    d4 = copy.deepcopy(d1)
    d4["estado"] = r3["estado_novo"]
    d4["precos"]["ITSA4"] = 13.20  # > 13.13 -> sai
    d4["tesouro"]["titulos"][0]["taxaCompra"] = 7.40  # < 7.45 -> sai
    r4 = avaliar_alertas(d4, hoje=hoje)
    assert r4["estado_novo"]["regras"]["manual:ITSA4:compra"]["ativo"] is False
    assert r4["estado_novo"]["regras"]["manual:TESOURO-IPCA-2032:taxa"]["ativo"] is False

    # 4c. Volta para dentro da faixa -> dispara novamente!
    d5 = copy.deepcopy(d1)
    d5["estado"] = r4["estado_novo"]
    r5 = avaliar_alertas(d5, hoje=hoje)
    ids5 = {x["id"] for x in r5["novos"]}
    assert "manual:ITSA4:compra" in ids5 and "manual:TESOURO-IPCA-2032:taxa" in ids5, f"Deveria voltar a disparar: {ids5}"

    # 5. Preço velho (> 3 dias) bloqueia oportunidades e avisa "preços parados"
    d6 = copy.deepcopy(d1)
    d6["meta_mercado"]["gerado"] = "2026-11-20 18:00"  # 5 dias antes de 2026-11-25
    r6 = avaliar_alertas(d6, hoje=hoje)
    assert r6["bloqueado_preco_velho"] is True
    assert "preços parados" in (r6["mensagem"] or "").lower(), r6["mensagem"]
    assert not any(x["id"].startswith(("manual:", "auto:")) for x in r6["novos"])

    # 6. Padrão de token do Telegram no checar_segredos.py
    tok_fake = "123456789:AA" + ("B" * 33)
    assert any(p.search(tok_fake) for p in PADROES), "checar_segredos.py não detectou padrão Telegram"

    # 7. Vigilância de tributação de dividendos de FII (Rodada 33-B + ressalva Rodada 41)
    for frase in (
        "Projeto propõe tributação de dividendos de FII",
        "Debate sobre o fim da isenção de FII em 2027",
        "Nota sobre IR sobre rendimentos de FII",
        "Projeto prevê o fim da isenção dos FIIs",
        "Nova regra para tributação dos FIIs na comissão",
    ):
        assert detecta_tributacao_fii({"titulo": frase}), f"Não detectou: {frase}"
    assert not detecta_tributacao_fii({"titulo": "Relatório gerencial mensal sem alteração fiscal"})
    d7 = copy.deepcopy(d1)
    d7["alertas_analista"] = [{
        "id": "XPML11:fii_imposto",
        "ticker": "XPML11",
        "tipo": "fii_imposto",
        "prioridade": "alta",
        "estado": "ativo",
        "numeros": {"doc_id": "998877"},
        "texto": f"XPML11: {ALERTA_FII_IR_TEXTO} — Fim da isenção dos FIIs",
    }]
    r7 = avaliar_alertas(d7, hoje=hoje)
    assert any(x["tipo"] == "fii_imposto" and ALERTA_FII_IR_TEXTO in x["texto"] for x in r7["novos"]), r7["novos"]
    # 7b. Mesmo doc_id que some do snapshot e volta dias depois NÃO re-dispara (chave permanente)
    d7_sumiu = copy.deepcopy(d1)
    d7_sumiu["estado"] = r7["estado_novo"]
    r7_sumiu = avaliar_alertas(d7_sumiu, hoje=hoje + dt.timedelta(days=1))
    assert r7_sumiu["estado_novo"]["regras"].get("analista:XPML11:fii_imposto:998877", {}).get("ativo") is True
    d7_voltou = copy.deepcopy(d7)
    d7_voltou["estado"] = r7_sumiu["estado_novo"]
    r7_voltou = avaliar_alertas(d7_voltou, hoje=hoje + dt.timedelta(days=2))
    assert not any(x["tipo"] == "fii_imposto" for x in r7_voltou["novos"]), f"Re-disparou mesmo doc_id: {r7_voltou['novos']}"
    # Novo doc_id dispara normalmente
    d7_novo = copy.deepcopy(d7)
    d7_novo["alertas_analista"][0]["numeros"] = {"doc_id": "998878"}
    d7_novo["estado"] = r7_voltou["estado_novo"]
    r7_novo = avaliar_alertas(d7_novo, hoje=hoje + dt.timedelta(days=2))
    assert any(x["tipo"] == "fii_imposto" for x in r7_novo["novos"]), "Novo doc_id deveria disparar"

    # 8. Renda fixa no Telegram + histerese + degrau +0,25 p.p. + dedupe manual + Tesouro >3 dias úteis (Rodada 41)
    regra_rf = {
        "ipcaEsperado": 4.6,
        "ipcaMinOportunidade": 7.0,
        "ipcaMinRara": 7.5,
        "folgaEmpatePre": 1.5,
        "vencimentos": [2029, 2035],
    }

    def _fx_rf(taxa_ipca: float, taxa_pre: float, atualiz: str = "2026-11-27", com_manual: bool = False) -> dict:
        d = {
            "meta_mercado": {"gerado": "2026-11-27 18:00"},
            "precos": {},
            "tetos": {},
            "carteira": {},
            "vigiar": set(),
            "silenciar": {},
            "tesouro": {
                "atualizado": atualiz,
                "titulos": [
                    {"nome": "Tesouro IPCA+", "ticker": "TESOURO-IPCA-2032", "vencimento": "2032-08-15", "taxaCompra": taxa_ipca},
                    {"nome": "Tesouro Prefixado", "ticker": "TESOURO-PRE-2032", "vencimento": "2032-01-01", "taxaCompra": taxa_pre},
                    {"nome": "Tesouro Educa+", "ticker": "TESOURO-EDUCA-2032", "vencimento": "2032-12-15", "taxaCompra": 9.00},
                ],
            },
            "regras_manuais": (
                [{"id": "manual:TESOURO-IPCA-2032:taxa", "ticker": "TESOURO-IPCA-2032", "tipo": "taxa", "condicao": ">=", "valor": 7.0, "texto": "regra manual"}]
                if com_manual else []
            ),
            "renda_fixa_regra": regra_rf,
            "alertas_analista": [],
            "estado": {"atualizado": None, "regras": {}},
        }
        return d

    hoje_rf = dt.date(2026, 11, 27)
    # 8a. IPCA+ 2032 = 7,22% (e PRE < empate) dispara 1 vez; NÃO re-dispara a 7,25%; + dedupe manual
    da = _fx_rf(7.22, 13.50, com_manual=True)
    ra1 = avaliar_alertas(da, hoje=hoje_rf)
    ids_ra1 = {x["id"] for x in ra1["novos"]}
    assert "rf:TESOURO-IPCA-2032" in ids_ra1, ids_ra1
    assert "rf:TESOURO-EDUCA-2032" not in ids_ra1, "Educa+ não pode disparar"
    assert "manual:TESOURO-IPCA-2032:taxa" not in ids_ra1, f"Manual deveria ser dedupada por rf:*: {ids_ra1}"
    assert "Prefixado é aposta (Léo: até ~1/4 da renda fixa); IPCA+ é o escudo. Levar até o vencimento." in (ra1["mensagem"] or ""), ra1["mensagem"]

    da2 = _fx_rf(7.25, 13.50)
    da2["estado"] = ra1["estado_novo"]
    ra2 = avaliar_alertas(da2, hoje=hoje_rf + dt.timedelta(days=1))
    assert not any(x["id"].startswith("rf:") for x in ra2["novos"]), f"Não deveria re-disparar a 7,25%: {ra2['novos']}"

    # 8b. Subiu +0,28 p.p. para 7,50% (Rara) -> dispara novamente
    db = _fx_rf(7.50, 13.50)
    db["estado"] = ra2["estado_novo"]
    rb = avaliar_alertas(db, hoje=hoje_rf + dt.timedelta(days=1))
    assert any(x["id"] == "rf:TESOURO-IPCA-2032" and "Rara" in x["texto"] for x in rb["novos"]), rb["novos"]

    # 8c. Cai para 6,96% (dentro da histerese >= 6,95) fica ativo; cai para 6,92% (< 6,95) sai
    dc_in = _fx_rf(6.96, 13.50)
    dc_in["estado"] = rb["estado_novo"]
    rc_in = avaliar_alertas(dc_in, hoje=hoje_rf + dt.timedelta(days=1))
    assert rc_in["estado_novo"]["regras"]["rf:TESOURO-IPCA-2032"]["ativo"] is True

    dc_out = _fx_rf(6.92, 13.50)
    dc_out["estado"] = rc_in["estado_novo"]
    rc_out = avaliar_alertas(dc_out, hoje=hoje_rf + dt.timedelta(days=1))
    assert rc_out["estado_novo"]["regras"]["rf:TESOURO-IPCA-2032"]["ativo"] is False

    # 8d. Prefixado 2032 = 13,96% vs IPCA+ 2032 = 7,22% -> empate 6,29% >= 6,10% entra; a 13,70% -> empate 6,04% < 6,05% sai
    dd1 = _fx_rf(7.22, 13.96)
    rd1 = avaliar_alertas(dd1, hoje=hoje_rf)
    assert any(x["id"] == "rf:TESOURO-PRE-2032" and "empate" in x["texto"] for x in rd1["novos"]), rd1["novos"]
    dd2 = _fx_rf(7.22, 13.70)
    dd2["estado"] = rd1["estado_novo"]
    rd2 = avaliar_alertas(dd2, hoje=hoje_rf + dt.timedelta(days=1))
    assert rd2["estado_novo"]["regras"]["rf:TESOURO-PRE-2032"]["ativo"] is False

    # 8e. Tesouro com > 3 dias úteis sem atualizar não dispara rf:* e avisa "dados do Tesouro parados desde" 1 vez
    de = _fx_rf(7.80, 14.50, atualiz="2026-11-20")  # 20 -> 27/11 = 5 dias úteis > 3
    re1 = avaliar_alertas(de, hoje=hoje_rf)
    assert not any(x["id"].startswith("rf:") for x in re1["novos"]), re1["novos"]
    assert "dados do tesouro parados desde 20/11" in (re1["mensagem"] or "").lower(), re1["mensagem"]
    de2 = _fx_rf(7.80, 14.50, atualiz="2026-11-20")
    de2["estado"] = re1["estado_novo"]
    re2 = avaliar_alertas(de2, hoje=hoje_rf)
    assert re2["mensagem"] is None, f"Aviso Tesouro parado não deveria repetir: {re2['mensagem']}"

    # 9. Spec 019 (T006): REGRAS_019 idêntico entre painel-barsi.html, tools/analista.py e tools/alertas.py
    assert ANALISTA_REGRAS_019 == ALERTAS_REGRAS_019, f"Divergência analista vs alertas: {ANALISTA_REGRAS_019} vs {ALERTAS_REGRAS_019}"
    painel_txt = (ROOT / "painel-barsi.html").read_text(encoding="utf-8")
    import re as _re
    m_r19 = _re.search(r"const REGRAS_019\s*=\s*\{(.*?)\};", painel_txt, _re.S)
    assert m_r19, "const REGRAS_019 não encontrada em painel-barsi.html"
    bloco = m_r19.group(1)
    for k, v in ANALISTA_REGRAS_019.items():
        if isinstance(v, str):
            assert f"/{v}/i" in bloco, f"nucleoRe divergente no painel: esperado /{v}/i"
        else:
            mk = _re.search(rf"\b{k}\s*:[^,\n]*?([0-9][0-9.]*)\s*[,}}\n]", bloco)
            assert mk and abs(float(mk.group(1)) - float(v)) < 1e-9, f"Chave {k}={v} divergente em painel-barsi.html"

    # 10. Spec 019 (T019): Regra de realizar (fora do núcleo >= 1,10x, não provisório, sem FII, isenção)
    d_r = _fixture_base()
    d_r["carteira"] = {"PETR4": 7, "BBSE3": 3, "ITSA4": 10, "EGIE3": 5, "TAEE11": 4, "SBSP3": 2, "VISC11": 5, "TIMS3": 7}
    d_r["tetos"].update({
        "BBSE3": {"teto": 50.0, "compra": 45.0, "setor": "Seguradoras", "metodo": "Bazin", "provisorio": False},
        "ITSA4": {"teto": 15.0, "compra": 13.5, "setor": "Bancos", "metodo": "Bazin", "provisorio": False},
        "EGIE3": {"teto": 30.0, "compra": 27.0, "setor": "Elétricas · Geração/Distribuição", "metodo": "Bazin", "provisorio": False},
        "TAEE11": {"teto": 30.0, "compra": 28.5, "setor": "Elétricas · Transmissão", "metodo": "Bazin", "provisorio": False},
        "SBSP3": {"teto": 20.0, "compra": 18.0, "setor": "Água & Saneamento", "metodo": "Gordon", "provisorio": False},
        "VISC11": {"teto": 100.0, "compra": 95.0, "setor": "FII Tijolo · Shoppings", "metodo": "Bazin por rendimento", "provisorio": False},
        "TIMS3": {"teto": 16.4, "compra": 13.94, "setor": "Telecom", "metodo": "Bazin", "provisorio": True},
    })
    d_r["precos"] = {
        "PETR4": 38.0 * 1.115,  # 11,5% acima -> DISPARA com isenção restante R$ 2.000
        "BBSE3": 75.0, "ITSA4": 22.5, "EGIE3": 45.0, "TAEE11": 45.0, "SBSP3": 30.0, "VISC11": 150.0, "TIMS3": 25.0,
    }
    d_r["regras_manuais"] = []
    d_r["vendas_mes_acoes"] = 18000.0
    rr = avaliar_alertas(d_r, hoje=hoje)
    v_ids = {x["id"]: x["texto"] for x in rr["novos"] if x["id"].endswith(":venda")}
    assert "auto:PETR4:venda" in v_ids, f"PETR4 1,115x deveria disparar: {rr['novos']}"
    assert "11,5%" in v_ids["auto:PETR4:venda"] and "R$ 2.000" in v_ids["auto:PETR4:venda"], v_ids["auto:PETR4:venda"]
    for blq in ("BBSE3", "ITSA4", "EGIE3", "TAEE11", "SBSP3", "VISC11", "TIMS3"):
        assert f"auto:{blq}:venda" not in v_ids, f"{blq} não deveria disparar venda: {v_ids}"

    # 11. Rodada 49: ativo com pVelho=True (em precos_velhos) NÃO dispara alerta de preço (manual/auto compra ou venda),
    # enquanto ativos frescos e regras de taxa continuam normalmente
    d_pv = _fixture_base()
    d_pv["precos_velhos"] = {"ITSA4", "TAEE11", "PETR4"}
    r_pv = avaliar_alertas(d_pv, hoje=hoje)
    ids_pv = {x["id"] for x in r_pv["novos"]}
    assert "manual:ITSA4:compra" not in ids_pv, f"ITSA4 com pVelho não deveria disparar: {ids_pv}"
    assert "auto:TAEE11:compra" not in ids_pv, f"TAEE11 com pVelho não deveria disparar: {ids_pv}"
    assert "auto:PETR4:venda" not in ids_pv, f"PETR4 com pVelho não deveria disparar: {ids_pv}"
    assert "manual:TESOURO-IPCA-2032:taxa" in ids_pv, f"Taxa de Tesouro deveria continuar disparando: {ids_pv}"

    print("OK alertas_test: 8/8 cenários + Spec 019 (paridade + realizar) + pVelho (R49) passaram.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
