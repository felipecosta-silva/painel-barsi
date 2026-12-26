"""Testes unitários de ordensDia e feriados B3 (Rodada 48)."""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from alertas import FERIADOS_B3, carregar_dados, listar_ordens_dia, montar_ordens_dia  # noqa: E402


def _fx(ordens: list[dict], precos: dict[str, float], gerado: str = "2026-12-08 07:54") -> dict:
    return {
        "meta_mercado": {"gerado": gerado},
        "precos": precos,
        "ordens_dia": ordens,
    }


def main() -> int:
    dia_util = dt.date(2026, 12, 8)  # terça-feira

    # 1. Ordem válida (com limiteRegra e preço acima do limite) + 2. Ordem vencida filtrada
    d1 = _fx(
        ordens=[
            {"ticker": "PSSA3", "quant": 1, "limite": 42.00, "limiteRegra": 42.99, "ate": "2026-12-31"},
            {"ticker": "BBAS3", "quant": 3, "limite": 15.00, "ate": "2026-12-07"},  # vencida antes de 08/12
        ],
        precos={"PSSA3": 42.36, "BBAS3": 14.50},
    )
    msg1 = montar_ordens_dia(d1, hoje=dia_util)
    assert msg1 is not None, "Esperava mensagem com 1 ordem válida"
    assert "📋 Ordens do dia 08/12 (Nubank: valem só hoje)" in msg1, msg1
    assert "• PSSA3 · 1 × R$ 42,00 (pode subir até R$ 42,99) · último R$ 42,36" in msg1, msg1
    assert "BBAS3" not in msg1, f"Ordem vencida não deveria aparecer: {msg1}"
    assert "Total se todas executarem: R$ 42,00" in msg1, msg1
    assert "✅ já no preço" not in msg1, msg1

    # 3. Ordem já no preço (ultimo <= limite) e data antiga no preço (> ontem)
    d2 = _fx(
        ordens=[
            {"ticker": "BBSE3", "quant": 2, "limite": 35.50, "ate": "2026-12-08"},  # vence hoje -> ainda vale
        ],
        precos={"BBSE3": 35.40},
        gerado="2026-12-04 18:00",
    )
    msg2 = montar_ordens_dia(d2, hoje=dia_util)
    assert msg2 is not None, "Ordem com ate == hoje ainda deve valer"
    assert "BBSE3 · 2 × R$ 35,50 · último R$ 35,40 (04/12) · ✅ já no preço" in msg2, msg2
    assert "Total se todas executarem: R$ 71,00" in msg2, msg2

    # 4. Lista vazia (ou só ordens vencidas) -> não envia (None)
    assert montar_ordens_dia(_fx([], {"PSSA3": 42.36}), hoje=dia_util) is None
    assert montar_ordens_dia(
        _fx([{"ticker": "PSSA3", "quant": 1, "limite": 42.00, "ate": "2026-12-01"}], {"PSSA3": 42.36}),
        hoje=dia_util,
    ) is None

    # 5. Feriado B3 (2026 e 2027) -> não envia (None)
    for feriado in (
        dt.date(2026, 2, 16),   # Carnaval 2026
        dt.date(2026, 4, 3),    # Paixão 2026
        dt.date(2026, 6, 4),    # Corpus Christi 2026
        dt.date(2026, 12, 25),  # Natal 2026
        dt.date(2027, 2, 8),    # Carnaval 2027
        dt.date(2027, 3, 26),   # Paixão 2027
        dt.date(2027, 5, 27),   # Corpus Christi 2027
    ):
        assert feriado.isoformat() in FERIADOS_B3, f"Feriado ausente em FERIADOS_B3: {feriado}"
        assert montar_ordens_dia(d1, hoje=feriado) is None, f"Não deveria enviar no feriado {feriado}"

    # 6. Sábado (e domingo) -> não envia (None)
    sabado = dt.date(2026, 12, 12)
    domingo = dt.date(2026, 12, 13)
    assert montar_ordens_dia(d1, hoje=sabado) is None, "Não deveria enviar no sábado"
    assert montar_ordens_dia(d1, hoje=domingo) is None, "Não deveria enviar no domingo"

    # 7. Data por ativo (precos_data) prevalece sobre meta_mercado.gerado + marcação pVelho (Rodada 49)
    d_por_ativo = {
        "meta_mercado": {"gerado": "2026-12-09 07:05"},
        "precos": {"ITSA4": 13.39, "BBSE3": 35.84},
        "precos_data": {"ITSA4": "2026-12-04", "BBSE3": "2026-12-08"},
        "precos_velhos": {"ITSA4"},
        "ordens_dia": [
            {"ticker": "ITSA4", "quant": 2, "limite": 12.95, "ate": "2026-12-31"},
            {"ticker": "BBSE3", "quant": 2, "limite": 35.00, "ate": "2026-12-31"},
        ],
    }
    msg_ativo = montar_ordens_dia(d_por_ativo, hoje=dt.date(2026, 12, 9))
    assert msg_ativo is not None
    assert "ITSA4 · 2 × R$ 12,95 · último R$ 13,39 (04/12) ⚠️ preço velho" in msg_ativo, msg_ativo
    assert "BBSE3 · 2 × R$ 35,00 · último R$ 35,84\n" in msg_ativo, msg_ativo

    # 8. Conferência dinâmica contra os dados reais de dados/alertas_regras.js
    real = carregar_dados(ROOT / "dados")
    assert len(real["ordens_dia"]) >= 1, f"ordensDia vazio: {real['ordens_dia']}"
    # data de conferência: o 1º dia útil dentro da janela (desde..ate) da 1ª ordem real
    o0 = real["ordens_dia"][0]
    dia = dt.date.fromisoformat(o0.get("desde") or "2026-12-09")
    while dia.weekday() >= 5:
        dia += dt.timedelta(days=1)
    msg_real = montar_ordens_dia(real, hoje=dia)
    assert msg_real is not None, "Esperava mensagem não vazia para ordensDia real"
    for o in real["ordens_dia"]:
        if (o.get("desde") or "") <= dia.isoformat() <= (o.get("ate") or "9999"):
            assert str(o["ticker"]).upper() in msg_real, f"Ticker real ausente: {o}"

    # 9. 'desde' no futuro: a ordem do mês seguinte não aparece antes da hora (26/12)
    d_desde = dict(d_por_ativo)
    d_desde["ordens_dia"] = [{"ticker": "ITSA4", "quant": 15, "limite": 12.70, "desde": "2027-01-04", "ate": "2027-01-29"}]
    assert montar_ordens_dia(d_desde, hoje=dt.date(2026, 12, 28)) is None
    assert "ITSA4" in (montar_ordens_dia(d_desde, hoje=dt.date(2027, 1, 4)) or "")

    # 10. ordem de venda (26/12, GGRC11): "VENDER", preço mínimo, "já no preço" quando último >= limite, fora do total de compras
    d_v = dict(d_por_ativo)
    d_v["ordens_dia"] = [
        {"ticker": "GGRC11", "tipo": "venda", "quant": 17, "limite": 8.20},
        {"ticker": "ITSA4", "quant": 15, "limite": 12.70},
    ]
    d_v["precos"] = {"GGRC11": 8.30, "ITSA4": 13.00}
    lv = listar_ordens_dia(d_v, hoje=dt.date(2027, 1, 4))
    gg = [o for o in lv if o["ticker"] == "GGRC11"][0]
    assert gg["tipo"] == "venda" and gg["noPreco"] is True, gg
    mv = montar_ordens_dia(d_v, hoje=dt.date(2027, 1, 4)) or ""
    assert "VENDER GGRC11" in mv and "preço mínimo" in mv, mv
    assert "Total se todas executarem: R$ 190,50" in mv, mv
    assert "Vendas: entram ~R$ 139,40" in mv, mv

    print("OK ordens_dia: 10/10 cenários passaram (válida, vencida, já no preço + data, vazia, feriados 2026/27, sábado, data por ativo + pVelho, real).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
