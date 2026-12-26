"""Testes unitarios do vigia de sanidade (tools/vigia.py - Rodada 54).

Uso:
  python tools/testes/vigia_test.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import alertas  # noqa: E402
import vigia    # noqa: E402


def _gravar_tetos(
    path: Path,
    *,
    gerado: str,
    carteira: dict,
    tetos: dict,
) -> None:
    conteudo = (
        f"window.FEHMIR_TETOS_META = {json.dumps({'gerado': gerado}, ensure_ascii=False)};\n"
        f"window.FEHMIR_CARTEIRA = {json.dumps(carteira, ensure_ascii=False)};\n"
        f"window.FEHMIR_TETOS = {json.dumps(tetos, ensure_ascii=False)};\n"
    )
    path.write_text(conteudo, encoding="utf-8")


def _gravar_metas_robos(
    dados_dir: Path,
    *,
    mercado: str = "2026-12-18 22:45",
    historico: str = "2026-12-19 01:35",
    cvm: str = "2026-12-19 16:05",
    fii: str = "2026-12-20 15:30",
) -> None:
    metas = [
        ("mercado.js", "FEHMIR_MERCADO_META", mercado),
        ("historico.js", "FEHMIR_HIST_META", historico),
        ("fundamentos_cvm.js", "FEHMIR_FUND_CVM_META", cvm),
        ("fii_resultado.js", "FEHMIR_FII_RESULTADO_META", fii),
    ]
    for arq, var, gerado in metas:
        (dados_dir / arq).write_text(
            f"window.{var} = {json.dumps({'gerado': gerado}, ensure_ascii=False)};\n",
            encoding="utf-8",
        )


def test_caso_limpo_nao_dispara() -> None:
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        _gravar_metas_robos(d)
        antes = d / "antes.js"
        depois = d / "depois.js"

        carteira = {"ITSA4": 100, "KLBN4": 200}
        tetos_ant = {
            "ITSA4": {"teto": 15.55, "preco": 12.68, "data": "2026-12-18", "metodo": "Bazin", "src": "div 5A"},
            "KLBN11": {"teto": 13.12, "preco": 18.00, "data": "2026-12-18", "metodo": "Bazin", "src": "unit"},
            "KLBN4": {"teto": 2.62, "preco": 3.60, "data": "2026-12-18", "metodo": "Bazin", "src": "pn"},
            "VELHO_OK": {"teto": 20.00, "preco": 10.00, "data": "2026-12-18", "metodo": "Bazin", "src": "ja >40% ontem"},
        }
        tetos_dep = {
            "ITSA4": {"teto": 14.46, "preco": 12.68, "data": "2026-12-18", "metodo": "Bazin", "src": "div 5A atualizado"},
            "KLBN11": {"teto": 13.12, "preco": 18.00, "data": "2026-12-18", "metodo": "Bazin", "src": "unit"},
            "KLBN4": {"teto": 2.62, "preco": 3.60, "data": "2026-12-18", "metodo": "Bazin", "src": "pn"},
            # Segue >40% hoje, mas ja estava >40% ontem -> nao entrou hoje
            "VELHO_OK": {"teto": 20.00, "preco": 10.00, "data": "2026-12-18", "metodo": "Bazin", "src": "ja >40% ontem"},
        }
        _gravar_tetos(antes, gerado="2026-12-19 20:30", carteira=carteira, tetos=tetos_ant)
        _gravar_tetos(depois, gerado="2026-12-21 19:52", carteira=carteira, tetos=tetos_dep)

        enviadas: list[str] = []
        with mock.patch.object(alertas, "enviar_telegram", side_effect=lambda _t, _c, msg: enviadas.append(msg)):
            with mock.patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "fake", "TELEGRAM_CHAT_ID": "123"}):
                rc = vigia.main([
                    "--antes", str(antes),
                    "--depois", str(depois),
                    "--dados-dir", str(d),
                    "--saida-js", str(d / "vigia.js"),
                    "--estado", str(d / "vigia_estado.json"),
                    "--hoje", "2026-12-21",
                ])

        assert rc == 0
        assert enviadas == [], f"Caso limpo nao deveria enviar mensagem: {enviadas}"
        dados_vigia = alertas.ler_js_json(d / "vigia.js", "FEHMIR_VIGIA")
        assert dados_vigia["itens"] == [], f"Caso limpo esperava 0 itens: {dados_vigia}"


def test_todas_checagens_v1_a_v6_e_estado() -> None:
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        # V6: mercado.js (> 2 dias uteis) e fundamentos_cvm.js (> 9 dias) parados
        _gravar_metas_robos(
            d,
            mercado="2026-12-15 22:45",
            historico="2026-12-19 01:35",
            cvm="2026-12-01 16:05",
            fii="2026-12-20 15:30",
        )
        antes = d / "antes.js"
        depois = d / "depois.js"

        src_longo = "P/L normalizado lucro 5A ajustado por eventos nao recorrentes e margem historica da companhia de papel e celulose com observacao longa"
        carteira = {"CMIG4": 500, "BBSE3": 100, "ITSA4": 100}

        # 20 ativos antes (para testar queda > 5% em V4: 20 -> 18)
        tetos_ant = {
            "SUZB3": {"teto": 41.60, "preco": 47.92, "data": "2026-12-18", "metodo": "Bazin", "src": "base antiga"},
            "ITSA4": {"teto": 15.55, "preco": 12.68, "data": "2026-12-18", "metodo": "Bazin", "src": "itsa"},
            "KLBN11": {"teto": 7.33, "preco": 18.00, "data": "2026-12-18", "metodo": "Bazin", "src": "unit"},
            "KLBN4": {"teto": 0.43, "preco": 3.60, "data": "2026-12-18", "metodo": "P/L", "src": "pn"},
            "CMIG4": {"teto": 9.76, "preco": 11.22, "data": "2026-12-18", "metodo": "Bazin", "src": "cmig"},
            "BBSE3": {"teto": 45.72, "preco": 35.85, "data": "2026-12-11", "metodo": "Bazin", "src": "bbse"},
        }
        for i in range(14):
            tetos_ant[f"EXTRA{i}3"] = {"teto": 10.0, "preco": 10.0, "data": "2026-12-18", "metodo": "Bazin", "src": "x"}

        tetos_dep = {
            # V1 (+115%) + V2 (margem 46%)
            "SUZB3": {"teto": 89.46, "preco": 47.92, "data": "2026-12-18", "metodo": "P/L normalizado", "src": src_longo},
            # Negativo V1 (-7%) e negativo V2 (12%)
            "ITSA4": {"teto": 14.46, "preco": 12.68, "data": "2026-12-18", "metodo": "Bazin", "src": "itsa"},
            # V3 incoerente: KLBN11 7,33 vs KLBN4 0,43 (esperado 5x = 2,15)
            "KLBN11": {"teto": 7.33, "preco": 18.00, "data": "2026-12-18", "metodo": "Bazin", "src": "unit"},
            "KLBN4": {"teto": 0.43, "preco": 3.60, "data": "2026-12-18", "metodo": "P/L", "src": "pn"},
            # V4 ativo da carteira sumiu (teto None)
            "CMIG4": {"teto": None, "preco": 11.22, "data": "2026-12-18", "metodo": "Bazin", "src": "cmig"},
            # V5 ativo da carteira com preco de 11/12 (6 dias uteis atras de 21/12)
            "BBSE3": {"teto": 45.72, "preco": 35.85, "data": "2026-12-11", "metodo": "Bazin", "src": "bbse"},
        }
        # Mantem apenas 13 extras (total tetos validos: 20 antes -> 18 depois, queda 10% > 5%)
        for i in range(13):
            tetos_dep[f"EXTRA{i}3"] = {"teto": 10.0, "preco": 10.0, "data": "2026-12-18", "metodo": "Bazin", "src": "x"}

        _gravar_tetos(antes, gerado="2026-12-19 20:30", carteira=carteira, tetos=tetos_ant)
        _gravar_tetos(depois, gerado="2026-12-21 19:52", carteira=carteira, tetos=tetos_dep)

        enviadas: list[str] = []
        args_cli = [
            "--antes", str(antes),
            "--depois", str(depois),
            "--dados-dir", str(d),
            "--saida-js", str(d / "vigia.js"),
            "--estado", str(d / "vigia_estado.json"),
            "--hoje", "2026-12-21",
        ]

        # 1a execucao: deve disparar V1..V6 e enviar 1 mensagem no Telegram
        with mock.patch.object(alertas, "enviar_telegram", side_effect=lambda _t, _c, msg: enviadas.append(msg)):
            with mock.patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "fake", "TELEGRAM_CHAT_ID": "123"}):
                rc1 = vigia.main(args_cli)
                # 2a execucao imediata com os mesmos dados: estado impede reenvio no Telegram
                rc2 = vigia.main(args_cli)

        assert rc1 == 0 and rc2 == 0
        assert len(enviadas) == 1, f"Esperava exatamente 1 envio (nao repetir na 2a rodada), obteve {len(enviadas)}"

        msg = enviadas[0]
        linhas_msg = msg.split("\n")
        assert linhas_msg[0] == vigia.CABECALHO_VIGIA, f"1a linha inesperada: {msg}"
        assert linhas_msg[1].startswith("🔎 Vigia 21/12:"), f"Cabecalho inesperado: {msg}"
        # Rodada 56 A.1: SUZB3 (fora da carteira, sem compra) e KLBN11/KLBN4 (fora da carteira) ficam fora do Telegram
        assert "SUZB3" not in msg and "KLBN11" not in msg, f"Ativo fora da carteira foi ao Telegram: {msg}"
        assert "CMIG4" in msg and "BBSE3" in msg and "mercado.js" in msg, f"Faltou item da carteira/robo: {msg}"

        dados_vigia = alertas.ler_js_json(d / "vigia.js", "FEHMIR_VIGIA")
        itens = dados_vigia["itens"]
        cods = {x["cod"] for x in itens}
        assert {"V1", "V2", "V3", "V4", "V5", "V6"}.issubset(cods), f"Faltou algum codigo V1..V6: {cods}"

        # Checagens especificas dos criterios de aceite
        v1_itens = [x for x in itens if x["cod"] == "V1"]
        assert [x["ticker"] for x in v1_itens] == ["SUZB3"], f"V1 deveria conter apenas SUZB3: {v1_itens}"
        assert "41,60 → 89,46" in v1_itens[0]["texto"]
        assert "Bazin → P/L normalizado" in v1_itens[0]["texto"]
        assert src_longo[:120] in v1_itens[0]["texto"]
        assert len(src_longo) > 120 and src_longo not in v1_itens[0]["texto"]

        v2_itens = [x for x in itens if x["cod"] == "V2"]
        assert any(x["ticker"] == "SUZB3" for x in v2_itens), f"V2 deveria pegar SUZB3: {v2_itens}"

        v3_itens = [x for x in itens if x["cod"] == "V3"]
        assert any(x["ticker"] == "KLBN11" for x in v3_itens), f"V3 deveria pegar KLBN11: {v3_itens}"

        v4_tickers = {x["ticker"] for x in itens if x["cod"] == "V4"}
        assert {"CMIG4", "TOTAL"}.issubset(v4_tickers), f"V4 deveria pegar CMIG4 e TOTAL: {v4_tickers}"

        v5_itens = [x for x in itens if x["cod"] == "V5"]
        assert [x["ticker"] for x in v5_itens] == ["BBSE3"], f"V5 deveria pegar BBSE3: {v5_itens}"

        v6_tickers = {x["ticker"] for x in itens if x["cod"] == "V6"}
        assert {"mercado.js", "fundamentos_cvm.js"} == v6_tickers, f"V6 inesperado: {v6_tickers}"


def test_notificacao_falha_testes() -> None:
    with tempfile.TemporaryDirectory() as td:
        log = Path(td) / "testes_saida.txt"
        log.write_text(
            "OK    Camada de dados (camada_e_precos.js, 4 s)\n"
            "FALHA Teto igual em todas as telas (tetos_telas.js, 3 s)\n"
            "FALHA Varredura de abas (varredura_abas.js, 5 s)\n",
            encoding="utf-8",
        )
        enviadas: list[str] = []
        with mock.patch.object(alertas, "enviar_telegram", side_effect=lambda _t, _c, msg: enviadas.append(msg)):
            with mock.patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "fake", "TELEGRAM_CHAT_ID": "123", "COMMIT_CURTO": "abc123456789"}):
                rc = vigia.main(["--notificar-falha-testes", str(log)])
        assert rc == 0 and len(enviadas) == 1
        assert enviadas[0] == "❌ Testes do painel falharam (commit abc1234): Teto igual em todas as telas, Varredura de abas", enviadas[0]


def test_foto_do_estado_pega_rodada_publicada() -> None:
    """Revisao 21/12: rodada publicada a mao ja entra no HEAD; o vigia compara com a foto do estado."""
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        _gravar_metas_robos(d)
        tetos = d / "tetos.js"
        _gravar_tetos(tetos, gerado="2026-12-21 20:30", carteira={"SUZB3": 1},
                      tetos={"SUZB3": {"teto": 89.46, "compra": 71.57, "preco": 47.92, "data": "2026-12-21", "metodo": "P/L normalizado"}})
        est = d / "vigia_estado.json"
        est.write_text(json.dumps({"atualizado": None, "avisados": {}, "foto": {
            "meta": {"gerado": "2026-12-19 20:30"}, "carteira": {"SUZB3": 1},
            "tetos": {"SUZB3": {"teto": 41.60, "compra": 33.28, "preco": 47.92, "data": "2026-12-19", "metodo": "P/L normalizado"}}}}),
            encoding="utf-8")
        enviadas: list[str] = []
        with mock.patch.object(alertas, "enviar_telegram", side_effect=lambda _t, _c, msg: enviadas.append(msg)):
            with mock.patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "fake", "TELEGRAM_CHAT_ID": "123"}):
                vigia.main(["--dados-dir", str(d), "--depois", str(tetos), "--hoje", "2026-12-21"])
        assert len(enviadas) == 1 and "V1 SUZB3 teto 41,60 → 89,46" in enviadas[0], enviadas
        foto = json.loads(est.read_text(encoding="utf-8")).get("foto") or {}
        assert foto.get("tetos", {}).get("SUZB3", {}).get("teto") == 89.46, "foto nao foi atualizada"


def _rodar(d: Path, antes: Path, depois: Path, hoje: str) -> list[str]:
    enviadas: list[str] = []
    with mock.patch.object(alertas, "enviar_telegram", side_effect=lambda _t, _c, msg: enviadas.append(msg)):
        with mock.patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "fake", "TELEGRAM_CHAT_ID": "123"}):
            rc = vigia.main([
                "--antes", str(antes), "--depois", str(depois), "--dados-dir", str(d),
                "--saida-js", str(d / "vigia.js"), "--estado", str(d / "vigia_estado.json"), "--hoje", hoje,
            ])
    assert rc == 0
    return enviadas


def test_r56_foto_23_24_dez_sem_jall3_pine4() -> None:
    """Rodada 56 A.4: valores reais de JALL3/PINE4 nos tetos.js de 23/12 (acade6d) e 24/12 (de60b0e)."""
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        _gravar_metas_robos(d, mercado="2026-12-23 22:45", historico="2026-12-24 01:35", cvm="2026-12-19 16:05", fii="2026-12-20 15:30")
        antes, depois = d / "antes.js", d / "depois.js"
        carteira = {"ITSA4": 11, "TAEE11": 4}
        comum = {
            "ITSA4": {"teto": 14.46, "compra": 13.01, "preco": 12.70, "data": "2026-12-22", "metodo": "Bazin"},
            "TAEE11": {"teto": 33.10, "compra": 31.45, "preco": 34.00, "data": "2026-12-22", "metodo": "Bazin projetivo"},
        }
        tetos_ant = dict(comum, **{
            "JALL3": {"teto": 0.07, "compra": 0.06, "preco": 2.01, "data": "2026-12-22", "metodo": "Graham"},
            "PINE4": {"teto": 2.80, "compra": 2.24, "preco": 11.17, "data": "2026-12-22", "metodo": "Bazin projetivo"},
        })
        tetos_dep = dict(comum, **{
            "JALL3": {"teto": 1.41, "compra": 1.13, "preco": 2.13, "data": "2026-12-23", "metodo": "Bazin de meio de ciclo (mediana 5A × 0,75)"},
            "PINE4": {"teto": 4.39, "compra": 3.95, "preco": 11.50, "data": "2026-12-23", "metodo": "Bazin projetivo"},
        })
        _gravar_tetos(antes, gerado="2026-12-23 03:28", carteira=carteira, tetos=tetos_ant)
        _gravar_tetos(depois, gerado="2026-12-24 03:33", carteira=carteira, tetos=tetos_dep)
        enviadas = _rodar(d, antes, depois, "2026-12-24")
        assert enviadas == [], f"JALL3/PINE4 nao podem ir ao Telegram: {enviadas}"
        itens = alertas.ler_js_json(d / "vigia.js", "FEHMIR_VIGIA")["itens"]
        v1 = sorted(x["ticker"] for x in itens if x["cod"] == "V1")
        assert v1 == ["JALL3", "PINE4"], f"V1 continua no vigia.js: {itens}"
        assert all(x["telegram"] is False for x in itens if x["ticker"] in ("JALL3", "PINE4")), itens


def test_r56_egie3_virou_compra_gera_v7() -> None:
    """Rodada 56 A.3/A.4: EGIE3 20,13 -> 29,00 com o preco <= compra gera V7 e vai ao Telegram (fora da carteira)."""
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        _gravar_metas_robos(d, mercado="2026-12-23 22:45", historico="2026-12-24 01:35", cvm="2026-12-19 16:05", fii="2026-12-20 15:30")
        antes, depois = d / "antes.js", d / "depois.js"
        carteira = {"ITSA4": 11}
        base = {"ITSA4": {"teto": 14.46, "compra": 13.01, "preco": 12.70, "data": "2026-12-23", "metodo": "Bazin"}}
        # Preco 25,99 (o de 22/12): abaixo da compra 26,10
        _gravar_tetos(antes, gerado="2026-12-23 03:28", carteira=carteira, tetos=dict(base, EGIE3={
            "teto": 20.13, "compra": 18.12, "preco": 25.99, "data": "2026-12-22", "metodo": "Bazin projetivo"}))
        _gravar_tetos(depois, gerado="2026-12-24 03:33", carteira=carteira, tetos=dict(base, EGIE3={
            "teto": 29.00, "compra": 26.10, "preco": 25.99, "data": "2026-12-23", "metodo": "Bazin projetivo"}))
        enviadas = _rodar(d, antes, depois, "2026-12-24")
        assert len(enviadas) == 1, enviadas
        assert enviadas[0].split("\n")[0] == vigia.CABECALHO_VIGIA, enviadas[0]
        assert "V7 EGIE3 teto subiu 44% e virou compra — conferir premissa" in enviadas[0], enviadas[0]
        assert "V1 EGIE3" in enviadas[0], "o V1 do mesmo ativo vai junto (ativo virou compra)"

        # Mesmo salto com o preco de 23/12 (26,19 > compra 26,10): nao virou compra, nada vai ao Telegram
        d2 = d / "b"; d2.mkdir()
        _gravar_metas_robos(d2, mercado="2026-12-23 22:45", historico="2026-12-24 01:35", cvm="2026-12-19 16:05", fii="2026-12-20 15:30")
        _gravar_tetos(depois, gerado="2026-12-24 03:33", carteira=carteira, tetos=dict(base, EGIE3={
            "teto": 29.00, "compra": 26.10, "preco": 26.19, "data": "2026-12-23", "metodo": "Bazin projetivo"}))
        enviadas2 = _rodar(d2, antes, depois, "2026-12-24")
        assert enviadas2 == [], enviadas2
        itens2 = alertas.ler_js_json(d2 / "vigia.js", "FEHMIR_VIGIA")["itens"]
        assert not any(x["cod"] == "V7" for x in itens2) and any(x["cod"] == "V1" for x in itens2), itens2

        # Alta de 22% (abaixo do limiar do V1) que vira compra: so o V7
        d3 = d / "c"; d3.mkdir()
        _gravar_metas_robos(d3, mercado="2026-12-23 22:45", historico="2026-12-24 01:35", cvm="2026-12-19 16:05", fii="2026-12-20 15:30")
        _gravar_tetos(antes, gerado="2026-12-23 03:28", carteira=carteira, tetos=dict(base, XPTO3={
            "teto": 10.00, "compra": 9.00, "preco": 9.50, "data": "2026-12-22", "metodo": "Bazin"}))
        _gravar_tetos(depois, gerado="2026-12-24 03:33", carteira=carteira, tetos=dict(base, XPTO3={
            "teto": 12.20, "compra": 10.98, "preco": 9.50, "data": "2026-12-23", "metodo": "Bazin"}))
        enviadas3 = _rodar(d3, antes, depois, "2026-12-24")
        assert len(enviadas3) == 1 and "V7 XPTO3 teto subiu 22%" in enviadas3[0] and "V1 XPTO3" not in enviadas3[0], enviadas3


def test_r59_v3_classes_mesmo_dividendo() -> None:
    """Rodada 59 B.6: ON x PN com o mesmo dividendo (5A dentro de 10%) e tetos > 10% diferentes geram V3."""
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        _gravar_metas_robos(d, mercado="2026-12-23 22:45", historico="2026-12-24 01:35", cvm="2026-12-19 16:05", fii="2026-12-20 15:30")
        merc = [
            {"t": "ITUB3", "dpa5": 1.8775, "dpa12": 0.93}, {"t": "ITUB4", "dpa5": 1.8775, "dpa12": 0.93},
            {"t": "SAPR3", "dpa5": 0.28, "dpa12": 0.10}, {"t": "SAPR4", "dpa5": 0.3081, "dpa12": 0.11},
            {"t": "CMIG3", "dpa5": 1.80, "dpa12": 1.3}, {"t": "CMIG4", "dpa5": 1.2578, "dpa12": 1.1},
        ]
        (d / "mercado.js").write_text(
            "window.FEHMIR_MERCADO_META = " + json.dumps({"gerado": "2026-12-23 22:45"}) + ";\n"
            "window.FEHMIR_MERCADO = " + json.dumps(merc) + ";\n", encoding="utf-8")
        antes, depois = d / "antes.js", d / "depois.js"
        carteira = {"ITUB4": 1}
        tetos = {
            "ITUB3": {"teto": 10.69, "compra": 9.62, "preco": 44.19, "data": "2026-12-23", "metodo": "Bazin"},
            "ITUB4": {"teto": 34.32, "compra": 30.88, "preco": 39.23, "data": "2026-12-23", "metodo": "P/VP"},
            "SAPR3": {"teto": 5.40, "compra": 4.86, "preco": 6.0, "data": "2026-12-23", "metodo": "Gordon"},
            "SAPR4": {"teto": 5.92, "compra": 5.33, "preco": 6.56, "data": "2026-12-23", "metodo": "Gordon"},
            "CMIG3": {"teto": 15.53, "compra": 13.98, "preco": 17.08, "data": "2026-12-23", "metodo": "Bazin"},
            "CMIG4": {"teto": 9.64, "compra": 8.68, "preco": 10.87, "data": "2026-12-23", "metodo": "fases"},
        }
        _gravar_tetos(antes, gerado="2026-12-23 03:28", carteira=carteira, tetos=tetos)
        _gravar_tetos(depois, gerado="2026-12-24 03:33", carteira=carteira, tetos=tetos)
        enviadas = _rodar(d, antes, depois, "2026-12-24")
        itens = alertas.ler_js_json(d / "vigia.js", "FEHMIR_VIGIA")["itens"]
        v3 = [x for x in itens if x["cod"] == "V3"]
        # ITUB3 x ITUB4: mesmo dividendo, tetos 221% diferentes -> V3, e vai ao Telegram (ITUB4 na carteira)
        assert any(x["ticker"] == "ITUB3" and x.get("par") == "ITUB4" and "mesmo dividendo 5A" in x["texto"] for x in v3), v3
        assert any("V3 ITUB3" in m for m in enviadas), enviadas
        # SAPR3 x SAPR4: dividendo 9% diferente, tetos 9,6% diferentes -> sem V3 (abaixo de 10%)
        assert not any(x["ticker"] == "SAPR3" for x in v3), v3
        # CMIG3 x CMIG4: dividendo 43% diferente -> nao e "mesmo dividendo", sem V3
        assert not any(x["ticker"] == "CMIG3" for x in v3), v3


if __name__ == "__main__":
    test_caso_limpo_nao_dispara()
    test_todas_checagens_v1_a_v6_e_estado()
    test_notificacao_falha_testes()
    test_foto_do_estado_pega_rodada_publicada()
    test_r56_foto_23_24_dez_sem_jall3_pine4()
    test_r56_egie3_virou_compra_gera_v7()
    test_r59_v3_classes_mesmo_dividendo()
    print("[OK] vigia_test.py: todos os testes (limpo, V1-V6, estado 2x, foto do estado e falha de testes) passaram.")
