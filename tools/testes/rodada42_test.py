"""Testes unitários da Rodada 42 + ajustes da revisão em .bridge/review.md."""
from __future__ import annotations

import datetime as dt
import re
import sys
import tempfile
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(RAIZ / "tools"))
sys.path.insert(0, str(RAIZ / "tools" / "transcricao"))

import carteiras_publicas as cp  # noqa: E402
import fichas  # noqa: E402


def testar_regex_declaracoes() -> None:
    conhecidos = {"BBAS3", "ITUB4", "ITSA4", "PETR4", "BBSE3", "PSSA3", "TIMS3"}
    # 4 frases negativas obrigatórias do .bridge/review.md
    negativas = [
        "você vai saber se eu comprei Porto ou Itaú nos próximos vídeos",
        "comprando as ações da Itaúsa, você está levando para casa Itaú com 25%",
        "você que já está com pressa e comprando Petrobras mal, cuidado",
        "BB Seguridade na casa de 38 37, bom preço",
    ]
    for frase in negativas:
        decls = cp.extrair_declaracoes_frase(frase, conhecidos, titulo="Resumo da semana", ts="10:00", nome_arquivo="teste.md")
        assert len(decls) == 0, f"Falso positivo em '{frase}': {decls}"

    # Positivas obrigatórias
    pos_compra = cp.extrair_declaracoes_frase(
        "Ah, comprei Banco do Brasil, pô", conhecidos, titulo="Minha carteira", ts="27:34", nome_arquivo="teste.md"
    )
    assert any(d["ticker"] == "BBAS3" and d["acao"] == "compra" for d in pos_compra), pos_compra

    pos_venda = cp.extrair_declaracoes_frase(
        "encerramos a posição de TIM com lucro", conhecidos, titulo="Minha carteira", ts="14:32", nome_arquivo="teste.md"
    )
    assert any(d["ticker"] == "TIMS3" and d["acao"] == "venda" for d in pos_venda), pos_venda

    # Ajustes 2ª volta: apelidos Whisper (Itaúza, Áxia, Marco Polo, LaVi, BR Partner, Vulcabraz) + "fiz uma venda"
    extra_con = conhecidos | {"AXIA3", "POMO4", "LAVV3", "BRBI11", "VULC3", "BBDC4"}
    decls_it = cp.extrair_declaracoes_frase(
        "Al a eh compramos bastante Itaúza, Bradesco, Áxia, consecutivamente", extra_con, titulo="Aportes", ts="08:52", nome_arquivo="adan.md"
    )
    tks_it = {d["ticker"] for d in decls_it}
    assert {"ITSA4", "BBDC4", "AXIA3"}.issubset(tks_it), tks_it

    for frase_w, tk_esp in (
        ("a gente fez compra de Marco Polo", "POMO4"),
        ("fiz aporte em LaVi recentemente", "LAVV3"),
        ("comprei BR Partner aqui na casa de 10 e pouco", "BRBI11"),
        ("comprei Berry Partners hoje", "BRBI11"),
        ("aumentei Vulcabraz e Vucabras na carteira", "VULC3"),
        ("compramos Axinergia e Ax Energia", "AXIA3"),
    ):
        dw = cp.extrair_declaracoes_frase(frase_w, extra_con, titulo="Carteira", ts="18:34", nome_arquivo="adan.md")
        assert any(d["ticker"] == tk_esp and d["acao"] == "compra" for d in dw), f"Falhou '{frase_w}': {dw}"

    dv_petr = cp.extrair_declaracoes_frase(
        "Gostaria de ter a carteira 10% em Petrobras, mas como eu fiz uma venda recente, tenho cerca de 4%",
        extra_con, titulo="Carteira", ts="06:26", nome_arquivo="adan.md"
    )
    assert any(d["ticker"] == "PETR4" and d["acao"] == "venda" for d in dv_petr), dv_petr


def testar_carteiras_fixture() -> None:
    ctx = {
        "carteira": {"BBSE3": 3, "CMIG4": 10},
        "tetos": {
            "BBSE3": {"preco": 38.00, "compra": 46.40, "teto": 51.55},
            "EGIE3": {"preco": 27.00, "compra": 26.90, "teto": 29.90},
            "TAEE11": {"preco": 41.50, "compra": 28.50, "teto": 30.00},
        },
        "precos": {"BBSE3": 38.00, "EGIE3": 27.00, "TAEE11": 41.50},
    }
    snap_ant = {
        "gerado_em": "2026-11-24 20:00",
        "criadores": [
            {
                "id": "leo_geracao_dividendos",
                "nome": "Léo (Geração Dividendos)",
                "peso": 3,
                "posicoes": [
                    {"ticker": "BBSE3", "peso_pct": 10.0, "pm": 33.0},
                    {"ticker": "TAEE11", "peso_pct": 4.0, "pm": 35.0},
                ],
            },
            {
                "id": "adan_paulo",
                "nome": "Adan Paulo (Adapta Partners)",
                "peso": 2,
                "posicoes": [],
            },
        ],
        "elite_investidor10": {
            "total_carteiras": 40,
            "carteiras_ok": 40,
            "ranking_agregado": [
                {"ticker": "BBSE3", "n_carteiras": 20, "peso_medio_detentores_pct": 5.0, "pm_mediano": 35.0},
            ],
        },
    }
    snap_atu = {
        "gerado_em": "2026-12-01 20:00",
        "fontes_sem_resposta": ["Fonte teste X sem resposta"],
        "criadores": [
            {
                "id": "leo_geracao_dividendos",
                "nome": "Léo (Geração Dividendos)",
                "peso": 3,
                "posicoes": [
                    {"ticker": "BBSE3", "peso_pct": 11.2, "pm": 33.5},
                    {"ticker": "EGIE3", "peso_pct": 3.0, "pm": 26.5, "confianca": "confirmada", "trecho": '[12:00] "comprei EGIE3"'},
                ],
            },
            {
                "id": "adan_paulo",
                "nome": "Adan Paulo (Adapta Partners)",
                "peso": 2,
                "posicoes": [
                    {"ticker": "EGIE3", "peso_pct": 2.5, "pm": 27.0, "confianca": "confirmada", "trecho": '[08:15] "aportei em EGIE3"'},
                    {"ticker": "CMIG4", "confianca": "a_conferir", "trecho": '[02:00] "aumentei CMIG4"'},
                ],
            },
        ],
        "elite_investidor10": {
            "total_carteiras": 40,
            "carteiras_ok": 40,
            "ranking_agregado": [
                {"ticker": "BBSE3", "n_carteiras": 23, "peso_medio_detentores_pct": 5.2, "pm_mediano": 35.0},
            ],
        },
    }
    diff = cp.comparar_snapshots(snap_ant, snap_atu, ctx)
    rel = cp.formatar_relatorio_mudancas("2026-12-01", "2026-11-24.json", snap_atu, diff)
    assert "ENTRADA `EGIE3`" in rel, rel
    assert "SAÍDA `TAEE11`" in rel, rel
    assert "10.00% → 11.20%" in rel, rel
    assert "+3 carteiras de elite compraram BBSE3" in rel, rel
    assert "entrada simultânea em 2 YouTubers" in rel, rel
    assert "Fonte teste X sem resposta" in rel, rel
    assert "[a conferir]" in rel and "CMIG4** (na sua carteira)" not in rel, "a_conferir não pode entrar nos Destaques"
    assert "Investidor10 carteira " not in rel, "Privacidade: ID não pode ir ao relatório"

    # Guarda: snapshot vazio não sobrescreve
    with tempfile.TemporaryDirectory() as td:
        dest = Path(td) / "snap.json"
        dest.write_text('{"preservado": true}', encoding="utf-8")
        vazio = {"gerado_em": "2026-12-01", "criadores": [{"id": "a", "posicoes": []}], "elite_investidor10": {"ranking_agregado": []}}
        assert cp.salvar_snapshot_seguro(dest, vazio) is False
        assert dest.read_text(encoding="utf-8") == '{"preservado": true}'

    # Fixture PETR4 2ª volta: frases exatas [06:22] e [06:26] no mesmo vídeo (e/ou desconto > 25%) excluem PETR4 dos Destaques
    with tempfile.TemporaryDirectory() as td:
        pasta_tr = Path(td)
        md_petr = pasta_tr / "2026-11-30-adan-paulo-teste-petr4.md"
        md_petr.write_text(
            "# PETROBRAS E CARTEIRA DO CANAL\n\n"
            "- Canal: Adan Paulo - Adapta Partners · publicado em 2026-11-30 · duração 10:00\n\n"
            "**[06:22]** Pô, preço de 28 esse preço aqui, ó, 28, 29, 30 foi com petróleo a 58 dólares nas mínimas, o que é um ótimo preço, tanto é que eu comprei muito Petrobras naquele período, mas não é não pode ser o preço alvo, entende?\n\n"
            "**[06:26]** Gostaria de ter a carteira 10% em Petrobras, mas como eu fiz uma venda recente, é uma empresa que tenho aqui atualmente cerca de 4%.\n",
            encoding="utf-8",
        )
        ctx_p = {
            "carteira": {"PETR4": 10},
            "tetos": {"PETR4": {"preco": 41.83, "compra": 30.48, "teto": 33.87}},
            "precos": {"PETR4": 41.83},
        }
        outros = cp.atualizar_criadores_declarados(
            {"criadores": []}, {"PETR4"}, "2026-11-24", precos_atuais={"PETR4": 41.83}, pasta_transcricoes=pasta_tr
        )
        adan_out = next(c for c in outros if c["id"] == "adan_paulo")
        petr_pos = next((p for p in adan_out["posicoes"] if p["ticker"] == "PETR4"), None)
        assert petr_pos and petr_pos["confianca"] == "a_conferir", petr_pos
        diff_p = cp.comparar_snapshots({"criadores": []}, {"criadores": outros, "elite_investidor10": {}}, ctx_p)
        rel_p = cp.formatar_relatorio_mudancas("2026-12-01", "ref.json", {"criadores": outros}, diff_p)
        assert not any("PETR4" in d for d in diff_p["destaques"]["carteira"]), diff_p["destaques"]
        assert "ENTRADA `PETR4`" not in rel_p and "[a conferir]" in rel_p, rel_p

        # Regra 2c isolada: compra antiga com >25% de desconto sem marca "recente" vai para a_conferir
        md_petr.write_text(
            "# PETROBRAS A R$40\n\n"
            "- Canal: Adan Paulo - Adapta Partners · publicado em 2026-11-26 · duração 10:00\n\n"
            "**[04:45]** Quando a Petrobras foi cotada a 28 reais, eu comprei bastante.\n",
            encoding="utf-8",
        )
        outros_2c = cp.atualizar_criadores_declarados(
            {"criadores": []}, {"PETR4"}, "2026-11-24", precos_atuais={"PETR4": 41.83}, pasta_transcricoes=pasta_tr
        )
        petr_2c = next(c for c in outros_2c if c["id"] == "adan_paulo")["posicoes"][0]
        assert petr_2c["confianca"] == "a_conferir", petr_2c

    # 3ª volta (item 2): baseline com classe Renda Fixa / Tesouro / 2ª carteira ausente + fonte com ID herdado ⇒ 0 SAÍDAS e sem ID
    snap_rf_ant = {
        "criadores": [{
            "id": "diego_bechara",
            "nome": "Diego Bechara (A Cara da Riqueza)",
            "peso": 3,
            "posicoes": [
                {"ticker": "GRND3", "classe": "Ticker", "wallet_id": "102165", "fonte": "Investidor10 carteira 102165"},
                {"ticker": "TD IPCA+ 2035", "classe": "Treasure", "wallet_id": "102165", "fonte": "Investidor10 carteira 102165"},
                {"ticker": "CDB INTER 100% CDI", "classe": "FixedIncome", "wallet_id": "379819", "fonte": "Investidor10 carteira 379819"},
                {"ticker": "RENDA FIXA GEN", "classe": "Renda Fixa", "wallet_id": "379819", "fonte": "Investidor10 carteira 379819"},
                {"ticker": "PETR4", "classe": "Ticker", "wallet_id": "379819", "fonte": "Investidor10 carteira 379819"},
            ],
        }],
        "elite_investidor10": {},
    }
    snap_rf_atu = {
        "criadores": [{
            "id": "diego_bechara",
            "nome": "Diego Bechara (A Cara da Riqueza)",
            "peso": 3,
            "carteiras_falhas": ["379819"],
            "posicoes": [
                {"ticker": "GRND3", "classe": "Ticker", "wallet_id": "102165", "fonte": "Investidor10 carteira 102165"},
                {"ticker": "IVV", "classe": "EtfInternational", "wallet_id": "102165", "fonte": "Investidor10 carteira 102165"},
            ],
        }],
        "elite_investidor10": {},
    }
    diff_rf = cp.comparar_snapshots(snap_rf_ant, snap_rf_atu, ctx)
    rel_rf = cp.formatar_relatorio_mudancas("2026-12-01", "ref.json", snap_rf_atu, diff_rf)
    diego_diff = diff_rf["criadores"][0]
    assert len(diego_diff["saidas"]) == 0, f"Classe RF/carteira falha gerou SAÍDA falsa: {diego_diff['saidas']}"
    assert "não coletado" in rel_rf.lower(), rel_rf
    assert not re.search(r"carteira\s+\d{4,}", rel_rf, re.I), f"Privacidade falhou na fixture: {rel_rf}"


def testar_privacidade_estudos_real() -> None:
    # 3ª volta (item 1): relatório real gerado + todo estudos/ sem "carteira <5+ dígitos>" e sem SAÍDA falsa de RF do Diego
    for p_md in sorted((RAIZ / "estudos").rglob("*.md")):
        txt = p_md.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"carteira\s+\d{5,}", txt, re.I)
        assert m is None, f"Privacidade falhou em {p_md.relative_to(RAIZ)}: {m.group(0)}"

    rel_real = RAIZ / "estudos" / "carteiras" / "2026-12-01-mudancas.md"
    assert rel_real.exists(), f"Relatório real ausente: {rel_real}"
    txt_real = rel_real.read_text(encoding="utf-8")
    sec_diego = txt_real.split("### Diego Bechara", 1)[1].split("### Léo", 1)[0]
    for rf_t in ("CDB INTER", "TD IPCA+", "TD SELIC", "TD RENDA+"):
        assert f"SAÍDA `{rf_t}" not in sec_diego, f"SAÍDA falsa de RF em Diego: {sec_diego}"
    assert "não coletado" in sec_diego.lower(), sec_diego


def testar_fichas_importantes_e_zip() -> None:
    ctx = fichas.carregar_contexto()
    rx_num_ok = fichas._RX_NUMEROS
    exemplos = [
        RAIZ / "estudos" / "transcricoes" / "2026-11-04-geracao-dividendos-bbse3-despencando-ainda-vale-a-pena-comprar-depois-do-result.md",
        RAIZ / "estudos" / "transcricoes" / "2026-10-25-geracao-dividendos-por-que-vender-uma-acao-com-lucro-pode-ser-um-erro.md",
        RAIZ / "estudos" / "transcricoes" / "2026-11-30-investidor-moderno-bitcoin-59k-nao-consegue-subir-mercados-na-luta-short-brasil.md",
    ]
    for p in exemplos:
        assert p.exists(), f"Exemplo não encontrado: {p}"
        texto = p.read_text(encoding="utf-8", errors="replace")
        res = fichas.analisar_transcricao(texto, p.relative_to(RAIZ).as_posix(), ctx, sem_analise=True)
        ficha = res["ficha_md"]
        n_linhas = len(ficha.splitlines())
        n_bytes = len(ficha.encode("utf-8"))
        assert n_linhas <= 40, f"{p.name}: {n_linhas} linhas > 40"
        assert n_bytes <= 2048, f"{p.name}: {n_bytes} bytes > 2048"
        # Sem frase sem número+unidade em Números ditos
        sec_num = ficha.split("## Números ditos", 1)[1].split("## Compras", 1)[0]
        for ln in sec_num.strip().splitlines():
            if ln.startswith("- `["):
                assert rx_num_ok.search(ln), f"{p.name}: frase sem número+unidade em Números ditos: {ln}"
        # Juízo sem análise tem ⏳ e sem preço live no "O que muda"
        assert "⏳ a preencher na análise" in ficha, f"{p.name}: faltou ⏳ nos campos de juízo"
        ts_ficha = set(re.findall(r"`\[(\d{1,2}:\d{2}(?::\d{2})?)\]`", ficha))
        ts_orig = set(re.findall(r"\*\*\[(\d{1,2}:\d{2}(?::\d{2})?)\]\*\*", texto))
        assert ts_ficha and ts_ficha.issubset(ts_orig), f"{p.name}: timestamps divergentes {ts_ficha - ts_orig}"
        # Nenhum negrito desemparelhado (**) em Pontos da tese / Compras e vendas
        for ln in ficha.splitlines():
            assert ln.count("**") % 2 == 0, f"{p.name}: negrito quebrado na linha: {ln}"

    # Ajustes 2ª volta em fichas.py: anos/meses/cotas soltos e "R,55" não entram; recorte longo centra no número; ops usa fonte única
    assert not rx_num_ok.search("Você vai ter acesso a 3 anos da adapta valor, sem reajuste")
    assert not rx_num_ok.search("Comprei 10 cotas e esperei 2 meses")
    assert fichas._recortar_em_torno_numero("Uma queda de R$ 6 que o dólar chegou para atualmente R,55.") is None
    tr_longo = fichas._recortar_em_torno_numero(
        "Para a gente calcular o preço teto sem chutar premissa aqui no papel durante a nossa transmissão ao vivo agora mesmo, "
        "precisamos somar o que já aconteceu neste ano, de 6.8 bilhões de reais."
    )
    assert tr_longo and rx_num_ok.search(tr_longo), f"Recorte longo perdeu número: {tr_longo}"
    tese_limpa = fichas._limpar_trecho_tese(
        "- **Tetos dele:** projetivo **R$ 42,33** [35:50–36:40] (lucro 2026 de R$ 8,7 bi = R$ 6,8 bi 9M + R$ 1,9 bi 4T, payout restante)",
        115,
    )
    assert tese_limpa.startswith("**Tetos dele:**") and tese_limpa.count("**") % 2 == 0 and tese_limpa.count("(") == tese_limpa.count(")"), tese_limpa

    ficha_tim = fichas.analisar_transcricao(
        "# CARTEIRA\n\n- Canal: Adan Paulo · publicado em 2026-11-30 · duração 10:00\n\n"
        "**[08:52]** Compramos bastante Itaúza.\n\n"
        "**[10:29]** Mas a TIM, que eu tinha posição na carteira do canal, eu vendi.\n",
        "estudos/transcricoes/teste-tim.md",
        ctx,
        sem_analise=True,
    )["ficha_md"]
    assert "ITSA4" in ficha_tim and "TIMS3" in ficha_tim and "[10:29]" in ficha_tim, ficha_tim

    # Ajuste 3: qual-livro NÃO pode ser [CARTEIRA]; Adan BBSE3 e PSSA3 TEM que ser [CARTEIRA]
    p_livro = RAIZ / "estudos" / "transcricoes" / "2026-12-01-geracao-dividendos-qual-livro-vamos-ler-agora-e-promocao-da-ward.md"
    p_adan = RAIZ / "estudos" / "transcricoes" / "2026-11-29-adan-paulo-adapta-partners-chegou-a-hora-de-aportar-em-bbse3-e-pssa3.md"
    r_livro = fichas.analisar_transcricao(p_livro.read_text(encoding="utf-8"), p_livro.relative_to(RAIZ).as_posix(), ctx)
    r_adan = fichas.analisar_transcricao(p_adan.read_text(encoding="utf-8"), p_adan.relative_to(RAIZ).as_posix(), ctx)
    assert r_livro["prio_lbl"] != "CARTEIRA", f"qual-livro não pode ser CARTEIRA: {r_livro['prio_lbl']}"
    assert r_adan["prio_lbl"] == "CARTEIRA", f"Adan BBSE3/PSSA3 deveria ser CARTEIRA: {r_adan['prio_lbl']}"

    # Zip em temp dir byte a byte
    orig_saida, orig_fichas, orig_arq, orig_ind, orig_imp, orig_fila = (
        fichas.SAIDA, fichas.PASTA_FICHAS, fichas.PASTA_ARQUIVO, fichas.INDICE, fichas.IMPORTANTES, fichas.FILA
    )
    try:
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            fichas.SAIDA = base
            fichas.PASTA_FICHAS = base / "fichas"
            fichas.PASTA_ARQUIVO = base / "arquivo"
            fichas.INDICE = base / "INDICE.md"
            fichas.IMPORTANTES = base / "IMPORTANTES.md"
            fichas.FILA = base / "FILA.md"

            nm_ant = "2026-08-10-teste-video-antigo.md"
            nm_nao_lido = "2026-08-11-teste-nao-lido.md"
            conteudo = "# Teste\n\n- Canal: Teste · publicado em 2026-08-10 · duração 05:00\n- Link: https://youtu.be/x\n\n**[00:10]** BBSE3 pagou R$ 2,00 por ação.\n"
            (base / nm_ant).write_text(conteudo, encoding="utf-8", newline="\n")
            (base / nm_nao_lido).write_text(conteudo, encoding="utf-8", newline="\n")
            (base / "FILA.md").write_text(
                f"- [x] 20/11 · Teste · Antigo · `estudos/transcricoes/{nm_ant}`\n- [ ] 20/11 · Teste · Novo · `estudos/transcricoes/{nm_nao_lido}`\n",
                encoding="utf-8", newline="\n",
            )
            res_zip = fichas.compactar_antigas(dias=60, hoje=dt.date(2026, 12, 1))
            assert res_zip["arquivados"] == 1 and res_zip["ignorados_nao_lidos"] == 1, res_zip
            assert not (base / nm_ant).exists()
            assert (base / nm_nao_lido).exists()
            with zipfile.ZipFile(base / "arquivo" / "2026-08.zip", "r") as zf:
                assert zf.testzip() is None
                assert zf.read(nm_ant).decode("utf-8") == conteudo
            assert "arquivo/2026-08.zip#" in (base / "fichas" / nm_ant).read_text(encoding="utf-8")
    finally:
        fichas.SAIDA, fichas.PASTA_FICHAS, fichas.PASTA_ARQUIVO, fichas.INDICE, fichas.IMPORTANTES, fichas.FILA = (
            orig_saida, orig_fichas, orig_arq, orig_ind, orig_imp, orig_fila
        )


def main() -> int:
    testar_regex_declaracoes()
    testar_carteiras_fixture()
    testar_fichas_importantes_e_zip()
    testar_privacidade_estudos_real()
    print("OK rodada42_test: regex (4 negativas + 2 positivas), carteiras fixture + RF nao-coletado + privacidade real em estudos/, 3 fichas (numeros/⏳), IMPORTANTES e zip byte-a-byte passaram.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
