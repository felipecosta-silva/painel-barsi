"""Testes unitarios de tools/bot_resumo.py (Rodada 55).

Uso:
  python tools/testes/bot_resumo_test.py
"""
from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import alertas     # noqa: E402
import bot_resumo  # noqa: E402


def test_real_bot_json_bate_com_fontes() -> None:
    hoje_ref = dt.date(2026, 12, 21)  # segunda-feira util
    res = bot_resumo.gerar_bot_resumo(dados_dir=ROOT / "dados", hoje=hoje_ref)

    # 1. textoOrdens identico ao saida de alertas.py --ordens-do-dia --simular no mesmo dia
    # (se rodar num dia de semana igual ou comparando com montar_ordens_dia no mesmo dia)
    esp_ordens = alertas.montar_ordens_dia(alertas.carregar_dados(ROOT / "dados"), hoje=hoje_ref)
    assert res["textoOrdens"] == esp_ordens, f"textoOrdens divergiu:\n{res['textoOrdens']}\n!=\n{esp_ordens}"

    # Se hoje no calendario do sistema for 2026-12-21, valida tambem via subprocess
    if dt.date.today() == hoje_ref:
        cli_out = subprocess.check_output(
            [sys.executable, str(ROOT / "tools" / "alertas.py"), "--ordens-do-dia", "--simular"],
            cwd=str(ROOT),
            text=True,
            encoding="utf-8",
        ).strip()
        assert res["textoOrdens"].strip() == cli_out, f"CLI divergiu:\n{cli_out}"

    # 2. teto e compra de 3 ativos batem com dados/tetos.js
    tetos_real = alertas.ler_js_json(ROOT / "dados" / "tetos.js", "FEHMIR_TETOS", {})
    for tk in ("ITSA4", "BBSE3", "CMIG4"):
        assert res["tetos"][tk]["teto"] == round(float(tetos_real[tk]["teto"]), 2), tk
        assert res["tetos"][tk]["compra"] == round(float(tetos_real[tk]["compra"]), 2), tk

    # 3. total da carteira = soma exata de quant x preco; renda fixa nao entra
    ativos = res["carteira"]["ativos"]
    assert all(not k.startswith("TESOURO") for k in ativos), f"Renda fixa entrou na carteira: {list(ativos)}"
    soma_manual = 0.0
    for tk, info in ativos.items():
        if info["preco"] is not None:
            esperado_val = round(info["quant"] * info["preco"], 2)
            assert info["valor"] == esperado_val, f"{tk}: {info['valor']} != {esperado_val}"
            soma_manual += info["valor"]
    assert res["carteira"]["total"] == round(soma_manual, 2), f"{res['carteira']['total']} != {round(soma_manual, 2)}"

    # Conferencia direta de 3 ativos da carteira
    for tk in ("ITSA4", "CMIG4", "BBSE3"):
        a = ativos[tk]
        assert a["valor"] == round(a["quant"] * a["preco"], 2)
        assert a["varDiaPct"] is not None


def test_cripto_sem_robo_e_sem_vigia() -> None:
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        (d / "mercado.js").write_text(
            'window.FEHMIR_MERCADO_META = {"gerado": "2026-12-18 22:00"};\n'
            'window.FEHMIR_MERCADO = [{"t": "ITSA4", "p": 12.68, "d": "2026-12-18"}];\n',
            encoding="utf-8",
        )
        (d / "historico.js").write_text(
            'window.FEHMIR_HIST_META = {"gerado": "2026-12-18 23:00"};\n'
            'window.FEHMIR_HIST = {"ITSA4": {"c": [12.50, 12.68], "d": ["2026-12-17", "2026-12-18"], "d1": "2026-12-18"}};\n',
            encoding="utf-8",
        )
        (d / "tetos.js").write_text(
            'window.FEHMIR_CARTEIRA = {"ITSA4": 10, "BTC": 0.001, "TESOURO-IPCA-2032": 1};\n'
            'window.FEHMIR_TETOS = {"ITSA4": {"teto": 14.46, "compra": 13.01, "preco": 12.68, "data": "2026-12-18", "metodo": "Bazin", "setor": "Holdings"}};\n',
            encoding="utf-8",
        )
        (d / "alertas_regras.js").write_text('window.FEHMIR_ALERTAS_REGRAS = {"regras": [], "ordensDia": []};\n', encoding="utf-8")
        (d / "tesouro.js").write_text('window.FEHMIR_TESOURO = {"atualizado": "2026-12-18", "titulos": []};\n', encoding="utf-8")

        res = bot_resumo.gerar_bot_resumo(dados_dir=d, hoje=dt.date(2026, 12, 21))
        assert res["vigia"] is None, f"Esperava vigia null sem dados/vigia.js: {res['vigia']}"
        assert "TESOURO-IPCA-2032" not in res["carteira"]["ativos"]
        assert res["carteira"]["ativos"]["BTC"]["preco"] is None
        assert res["carteira"]["ativos"]["BTC"]["valor"] is None
        assert res["carteira"]["ativos"]["ITSA4"]["varDiaPct"] == 1.4
        assert res["carteira"]["total"] == 126.80


if __name__ == "__main__":
    test_real_bot_json_bate_com_fontes()
    test_cripto_sem_robo_e_sem_vigia()
    print("[OK] bot_resumo_test.py: todos os testes passaram.")
