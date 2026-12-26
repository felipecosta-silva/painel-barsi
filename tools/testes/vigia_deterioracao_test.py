"""Testes do vigia de deterioracao (spec 017 — licao TRXF11).

Criterios de aceite:
  1. Backtest TRXF11 com a serie real (diaria de dados/historico.js; mensal de historico_mensal.js como
     conferencia e como fallback quando a diaria nao alcancar ago/26).
  2. Fixtures D1 / nada / D2 / D2 por documento de governanca.
  3. D3 (segunda metade) e anti-spam.
  4. Carteira real de hoje (tabela impressa).
  5. Calibracao de alarme falso: 1 ano diario da carteira + 20 do radar (so reporta, nao muda limiar).
  6. Unit/classe e ticker sem serie nao quebram ("sem série").

Uso: python tools/testes/vigia_deterioracao_test.py   (sem rede)
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import alertas        # noqa: E402
import deterioracao as D  # noqa: E402
import vigia          # noqa: E402

DADOS = ROOT / "dados"
FALHAS: list[str] = []


def check(nome: str, cond: bool, det: str = "") -> None:
    print(("OK    " if cond else "FALHA ") + nome + (f" — {det}" if det and not cond else ""))
    if not cond:
        FALHAS.append(nome)


# ---------------------------------------------------------------- fixtures
def _datas(n: int, ini: dt.date = dt.date(2026, 6, 1)) -> list[str]:
    out, d = [], ini
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d += dt.timedelta(days=1)
    return out


def _caminho(n: int, pontos: list[tuple[int, float]]) -> list[float]:
    """Serie de n fechamentos interpolando (indice, preco) — antes do 1o ponto fica no 1o preco."""
    out = []
    for i in range(n):
        if i <= pontos[0][0]:
            out.append(pontos[0][1])
            continue
        for (a, pa), (b, pb) in zip(pontos, pontos[1:]):
            if a <= i <= b:
                out.append(round(pa + (pb - pa) * (i - a) / (b - a), 4))
                break
        else:
            out.append(pontos[-1][1])
    return out


def _hist_queda(ret_ativo: float, ret_indice: float, n: int = 30, indice: str = "^BVSP", tk: str = "AAAA3") -> dict:
    datas = _datas(n)
    ini = n - 1 - D.JANELA
    return {
        tk: {"d": datas, "c": _caminho(n, [(ini, 100.0), (n - 1, 100 * (1 + ret_ativo))])},
        indice: {"d": datas, "c": _caminho(n, [(ini, 1000.0), (n - 1, 1000 * (1 + ret_indice))])},
    }


def _ultimo_dia(h: dict, tk: str = "AAAA3") -> dt.date:
    return dt.date.fromisoformat(h[tk]["d"][-1])


# ---------------------------------------------------------------- criterio 2
def test_fixtures_d1_d2() -> None:
    casos = [
        ("ativo −12%, índice −1% ⇒ D1", -0.12, -0.01, None, 1),
        ("ativo −12%, índice −8% ⇒ nada (queda do mercado)", -0.12, -0.08, None, 0),
        ("FII −16%, índice −2% ⇒ D2 (preço sozinho vende FII)", -0.16, -0.02, None, 2),
        ("AÇÃO −16%, índice −2% ⇒ só D1 (26/12: preço sozinho não vende ação)", -0.16, -0.02, None, 1),
        ("AÇÃO −16%, índice −2% + 'troca do CEO por conflito de interesse' ⇒ D2", -0.16, -0.02, "Fato Relevante: conflito de interesse na diretoria", 2),
        ("ativo −11%, índice −1% + 'substituição do gestor' ⇒ D2", -0.11, -0.01, "Fato Relevante: substituição do gestor do fundo", 2),
    ]
    for nome, ra, ri, doc, esperado in casos:
        h = _hist_queda(ra, ri)
        hoje = _ultimo_dia(h)
        nov = {"AAAA3": [{"data": (hoje - dt.timedelta(days=5)).isoformat(), "titulo": doc, "gravidade": "atencao", "resumo": []}]} if doc else {}
        r = D.avaliar_ticker("AAAA3", hist=h, qtd=11, indice="^BVSP", novidades=nov, hoje=hoje, fii=nome.startswith("FII"))
        check(nome, r["linha"]["nivel"] == esperado, json.dumps(r["linha"], ensure_ascii=False))
        if esperado == 2:
            check(f"  {nome}: vende metade (5 de 11) e manda ao Telegram",
                  "vender 5 de 11" in r["item"]["texto"] and r["enviar"] and r["item"]["telegram"], r["item"]["texto"])
            print("        " + r["item"]["texto"])
    # documento velho (> 30 dias) nao conta
    h = _hist_queda(-0.11, -0.01)
    hoje = _ultimo_dia(h)
    nov = {"AAAA3": [{"data": (hoje - dt.timedelta(days=45)).isoformat(), "titulo": "Renúncia do administrador", "resumo": []}]}
    r = D.avaliar_ticker("AAAA3", hist=h, qtd=11, indice="^BVSP", novidades=nov, hoje=hoje)
    check("documento de governança com mais de 30 dias não promove a D2", r["linha"]["nivel"] == 1)
    # documento de rotina (gravidade info) com palavra-chave nao conta (BBSE3 03/11/2026)
    nov = {"AAAA3": [{"data": hoje.isoformat(), "titulo": "Chamamento para indicação de candidatos ao Conselho", "gravidade": "info", "resumo": ["política de transações com partes relacionadas"]}]}
    r = D.avaliar_ticker("AAAA3", hist=h, qtd=11, indice="^BVSP", novidades=nov, hoje=hoje)
    check("documento de rotina (info) com 'partes relacionadas' não promove a D2", r["linha"]["nivel"] == 1)
    # gravidade critica sem palavra conta
    nov = {"AAAA3": [{"data": hoje.isoformat(), "titulo": "Comunicado", "gravidade": "critico", "resumo": []}]}
    r = D.avaliar_ticker("AAAA3", hist=h, qtd=1, indice="^BVSP", novidades=nov, hoje=hoje)
    check("gravidade 'critico' conta como governança; qtd 1 ⇒ vende 1 (mínimo 1)", r["linha"]["nivel"] == 2 and "vender 1 de 1" in r["item"]["texto"])


def test_palavras_governanca() -> None:
    positivos = ["Conflito de interesses na aquisição", "operação com partes relacionadas", "Troca de gestor aprovada",
                 "Substituição do administrador fiduciário", "Renúncia do diretor", "corte de rendimento",
                 "Corte nos dividendos", "emissão de cotas abaixo do valor patrimonial", "Pedido de recuperação judicial",
                 "Inadimplência do locatário", "renegociação de contrato com a Ambev"]
    negativos = ["Rendimento mensal de dezembro", "Relatório gerencial de novembro", "Aquisição de imóvel logístico"]
    check("PALAVRAS_GOVERNANCA casa as 11 expressões da spec", all(D.palavra_governanca(t) for t in positivos),
          str([t for t in positivos if not D.palavra_governanca(t)]))
    check("PALAVRAS_GOVERNANCA não casa texto neutro", not any(D.palavra_governanca(t) for t in negativos),
          str([t for t in negativos if D.palavra_governanca(t)]))
    hoje = dt.date(2026, 12, 20)
    ev = [["2026-08-01", 1.0], ["2026-09-01", 1.0], ["2026-10-01", 1.0], ["2026-12-01", 0.80]]
    check("FII: último rendimento < 85% da média dos 3 anteriores conta como governança", D.corte_rendimento(ev, hoje) is not None)
    ev2 = [["2026-08-01", 1.0], ["2026-09-01", 1.0], ["2026-10-01", 1.0], ["2026-12-01", 0.90]]
    check("FII: corte de 10% não conta", D.corte_rendimento(ev2, hoje) is None)


# ---------------------------------------------------------------- criterio 3
def _rodar_dias(h: dict, tk: str, qtd: float, indice: str = "^BVSP", novidades=None, tese=None, desde: int = D.JANELA, fii: bool = True):
    est, saidas = None, []
    for d in h[tk]["d"][desde:]:
        r = D.avaliar_ticker(tk, hist=h, qtd=qtd, indice=indice, novidades=novidades, estado=est,
                             hoje=dt.date.fromisoformat(d), tese_confirmada=tese, fii=fii)
        est = r["estado"]
        saidas.append((d, r))
    return saidas


def test_d3_e_antispam() -> None:
    n = 80
    datas = _datas(n)
    # D1 no dia 21 (−12%), piora para D2 (−16%) no dia 23, estabiliza; depois cai mais 12% do dia 40 ao 45.
    ativo = _caminho(n, [(0, 100.0), (20, 100.0), (21, 88.0), (23, 84.0), (40, 84.0), (45, 73.0), (79, 73.0)])
    h = {"AAAA3": {"d": datas, "c": ativo}, "^BVSP": {"d": datas, "c": [1000.0] * n}}
    saidas = _rodar_dias(h, "AAAA3", 10)
    env = [(d, r["item"]["cod"]) for d, r in saidas if r["enviar"]]
    print("        envios:", env)
    cods = [c for _, c in env]
    check("anti-spam: D1 enviado uma vez e não reenviado no dia seguinte",
          cods[:1] == ["D1"] and not saidas[[d for d, _ in saidas].index(env[0][0]) + 1][1]["enviar"])
    check("anti-spam: reenvia ao subir de nível (D1 → D2)", "D2" in cods and cods.index("D2") == 1)
    check("D3: mais −10 p.p. relativo desde o D2 ⇒ vender o restante",
          "D3" in cods and "vender o restante (10)" in [r for d, r in saidas if r["enviar"] and r["item"]["cod"] == "D3"][0]["item"]["texto"])
    reenv = [d for d, r in saidas if r["enviar"] and "ainda ativo" in r["item"]["texto"]]
    check("anti-spam: reenvia após 10 pregões ainda ativo", len(reenv) >= 1, str(env))
    # nenhum envio duplicado em pregões consecutivos
    idx = [[d for d, _ in saidas].index(d) for d, _ in env]
    check("anti-spam: no mesmo nível, nunca dois envios em pregões seguidos",
          all(b - a > 1 for (a, ca), (b, cb) in zip(zip(idx, cods), list(zip(idx, cods))[1:]) if ca == cb), str(list(zip(idx, cods))))

    # D3 por tempo: 40 pregões sem tese confirmada; com tese confirmada nao dispara
    ativo2 = _caminho(n, [(0, 100.0), (20, 100.0), (21, 84.0), (40, 79.0), (79, 79.0)])  # segue ~6 p.p. pior desde o D2
    h2 = {"AAAA3": {"d": datas, "c": ativo2}, "^BVSP": {"d": datas, "c": [1000.0] * n}}
    s2 = _rodar_dias(h2, "AAAA3", 10)
    d2_dia = next(d for d, r in s2 if r["enviar"] and r["item"]["cod"] == "D2")
    d3 = [(d, r["item"]["texto"]) for d, r in s2 if r["enviar"] and r["item"]["cod"] == "D3"]
    n_ate = datas.index(d3[0][0]) - datas.index(d2_dia) if d3 else None
    check("D3 por tempo: 40 pregões depois do D2 sem tese confirmada", n_ate == 40, f"{d2_dia} → {d3[:1]}")
    s3 = _rodar_dias(h2, "AAAA3", 10, tese=datas[30] + " · RI confirmou o guidance")
    check("D3 por tempo não dispara com tese confirmada depois do D2",
          not any(r["item"] and r["item"]["cod"] == "D3" for _, r in s3))

    # 26/12: D3 por tempo só se ainda >= 5 p.p. pior que o índice desde o D2 (ativo se recuperando não vende)
    ativo5 = _caminho(n, [(0, 100.0), (20, 100.0), (21, 84.0), (30, 84.0), (40, 92.0), (79, 92.0)])
    h5 = {"AAAA3": {"d": datas, "c": ativo5}, "^BVSP": {"d": datas, "c": [1000.0] * n}}
    s5 = _rodar_dias(h5, "AAAA3", 10)
    check("D3 por tempo NÃO dispara com o ativo +9,5% desde o D2 (recuperando)",
          any(r["item"] and r["item"]["cod"] == "D2" for _, r in s5) and not any(r["item"] and r["item"]["cod"] == "D3" for _, r in s5))
    # ação: queda de preço sem documento nunca passa de D1 ao longo dos dias
    s6 = _rodar_dias(h2, "AAAA3", 10, fii=False)
    check("AÇÃO −16% por 60 pregões sem documento: só D1, nunca D2/D3",
          all((r["item"] is None) or r["item"]["cod"] == "D1" for _, r in s6) and any(r["item"] for _, r in s6))

    # some quando rel volta acima de −3 p.p. (amarelo)
    ativo3 = _caminho(n, [(0, 100.0), (20, 100.0), (21, 88.0), (30, 99.0), (79, 99.0)])
    h3 = {"AAAA3": {"d": datas, "c": ativo3}, "^BVSP": {"d": datas, "c": [1000.0] * n}}
    s4 = _rodar_dias(h3, "AAAA3", 10)
    check("amarelo some quando rel volta acima de −3 p.p.", s4[-1][1]["estado"] is None and s4[-1][1]["item"] is None)


def test_integracao_vigia() -> None:
    """Item D entra no vigia.js e no Telegram (filtro com item que deve entrar), sem reenviar no dia seguinte."""
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        h = _hist_queda(-0.21, -0.016, tk="TRXF11", indice="XFIX11")
        h["^BVSP"] = h["XFIX11"]
        (d / "historico.js").write_text("window.FEHMIR_HIST_META = {\"gerado\": \"2026-12-23 20:00\"};\nwindow.FEHMIR_HIST = "
                                        + json.dumps(h) + ";\n", encoding="utf-8")
        hoje = _ultimo_dia(h, "TRXF11")
        for arq, var in [("mercado.js", "FEHMIR_MERCADO_META"), ("fundamentos_cvm.js", "FEHMIR_FUND_CVM_META"),
                         ("fii_resultado.js", "FEHMIR_FII_RESULTADO_META")]:
            (d / arq).write_text(f"window.{var} = {{\"gerado\": \"{hoje.isoformat()} 10:00\"}};\n", encoding="utf-8")
        tetos = {"TRXF11": {"teto": 90, "preco": 80, "data": hoje.isoformat(), "setor": "FII Tijolo · Renda urbana", "metodo": "Bazin por rendimento"}}
        tup = ({"gerado": hoje.isoformat()}, {"TRXF11": 11, "ZZZZ3": 3}, tetos)
        est = d / "vigia_estado.json"
        r1 = vigia.avaliar_vigia(tetos_antes_tup=tup, tetos_depois_tup=tup, dados_dir=d, estado_path=est, dt_hoje=hoje)
        print("        " + r1["mensagem"].replace("\n", "\n        "))
        check("integração: D2 do TRXF11 vai ao Telegram no bloco da queda relativa (sem o \"não é ordem\")",
              "🔴 D2 TRXF11 −21% em 20 pregões (IFIX −1,6%; 19 p.p. pior) · vender 5 de 11" in r1["mensagem"]
              and vigia.CABECALHO_DETERIORACAO in r1["mensagem"] and vigia.CABECALHO_VIGIA not in r1["mensagem"])
        check("integração: vigia.js leva o selo para o painel",
              r1["deterioracao"]["ativos"].get("TRXF11", {}).get("selo") == "−21% vs IFIX −1,6%")
        check("integração: ticker sem série (ZZZZ3) registrado como 'sem série'",
              any(x["ticker"] == "ZZZZ3" and x["status"] == "sem série" for x in r1["deterioracao"]["tabela"]))
        vigia._gravar_saidas(d / "vigia.js", est, r1)
        r2 = vigia.avaliar_vigia(tetos_antes_tup=tup, tetos_depois_tup=tup, dados_dir=d, estado_path=est, dt_hoje=hoje)
        check("integração: não reenvia no dia seguinte (mesmo nível)", "D2" not in r2["mensagem"]
              and any(x["cod"] == "D2" for x in r2["itens"]))
        js = (d / "vigia.js").read_text(encoding="utf-8")
        check("integração: vigia.js tem o bloco deterioracao", '"deterioracao"' in js and "TRXF11" in js)


# ---------------------------------------------------------------- criterio 6
def test_sem_serie_e_unit() -> None:
    h = _hist_queda(-0.12, -0.01, tk="TAEE11")
    r = D.avaliar_carteira(carteira={"TAEE11": 4, "XXXX3": 2, "BTC": 0.1, "TESOURO-IPCA-2032": 0.09},
                           hist=h, tetos={"TAEE11": {"setor": "Elétricas · Transmissão", "metodo": "Bazin projetivo"}},
                           hoje=_ultimo_dia(h, "TAEE11"), eh_fii_teto=alertas._eh_fii_teto)
    tab = {x["ticker"]: x for x in r["tabela"]}
    check("unit TAEE11 é ação: comparada ao Ibovespa", tab.get("TAEE11", {}).get("indice") == "Ibovespa" and tab["TAEE11"]["nivel"] == 1)
    check("ticker sem série não quebra e registra 'sem série'", tab.get("XXXX3", {}).get("status") == "sem série")
    check("cripto e Tesouro ficam fora do universo", "BTC" not in tab and "TESOURO-IPCA-2032" not in tab)
    h2 = {"KNCA11": h["TAEE11"]}
    r2 = D.avaliar_carteira(carteira={"KNCA11": 2}, hist=h2, hoje=_ultimo_dia(h, "TAEE11"))
    check("índice ausente ⇒ 'sem série do índice (IFIX)'", r2["tabela"][0]["status"] == "sem série do índice (IFIX)")


# ---------------------------------------------------------------- criterio 1
def _mes_ret(m: dict, tk: str, ym: str) -> float | None:
    reg = m.get(tk) or {}
    i0, c = reg.get("i"), reg.get("c") or []
    if not i0:
        return None
    y0, m0 = map(int, i0.split("-"))
    y, mm = map(int, ym.split("-"))
    k = (y - y0) * 12 + (mm - m0)
    if k < 1 or k >= len(c):
        return None
    return c[k] / c[k - 1] - 1


def test_backtest_trxf11() -> None:
    hist = alertas.ler_js_json(DADOS / "historico.js", "FEHMIR_HIST", {}) or {}
    mensal = alertas.ler_js_json(DADOS / "historico_mensal.js", "FEHMIR_HIST_MENSAL", {}) or {}
    nov = alertas.ler_js_json(DADOS / "novidades.js", "FEHMIR_NOVIDADES", {}) or {}
    print("\n  Backtest TRXF11 — série mensal (historico_mensal.js, fechamento do mês contra o mês anterior):")
    meses_ok = {}
    for ym in ("2026-08", "2026-11"):
        ra, ri = _mes_ret(mensal, "TRXF11", ym), _mes_ret(mensal, "XFIX11", ym)
        if ra is None or ri is None:
            print(f"    {ym}: sem série mensal")
            continue
        meses_ok[ym] = ra <= D.D2_RET and ra - ri <= D.D2_REL
        print(f"    {ym}: TRXF11 {ra*100:+.1f}% · IFIX (XFIX11) {ri*100:+.1f}% · rel {(ra-ri)*100:+.1f} p.p. ⇒ {'D2' if meses_ok[ym] else 'não'}")
    d2 = D.condicao_d2_dias("TRXF11", hist=hist, indice=D.INDICE_FII)
    serie = (hist.get("TRXF11") or {}).get("d") or []
    alcanca = bool(serie) and serie[0] <= "2026-08-01"
    print(f"  Série diária TRXF11: {serie[0] if serie else '—'} a {serie[-1] if serie else '—'} ({len(serie)} pregões)")
    if alcanca:
        for ym in ("2026-08", "2026-11"):
            dias = [x for x in d2 if x["data"].startswith(ym)]
            pior = min(dias, key=lambda x: x["rel"]) if dias else None
            print(f"    D2 (condição de preço, janela de 20 pregões) em {ym}: {len(dias)} pregões"
                  + (f"; 1º {dias[0]['data']} (TRXF11 {dias[0]['ret']*100:+.1f}%, IFIX {dias[0]['retIndice']*100:+.1f}%, rel {dias[0]['rel']*100:+.1f} p.p.);"
                     f" pior {pior['data']} (rel {pior['rel']*100:+.1f} p.p.)" if dias else ""))
            check(f"backtest diário: D2 acende em {ym}", bool(dias))
        envios = D.simular_serie("TRXF11", hist=hist, qtd=11, indice=D.INDICE_FII, novidades=nov, fii=True)
        print("  Simulação com estado (o que o robô teria mandado, 11 cotas, novidades.js atual):")
        for e in envios:
            print(f"    {e['data']}  {e['texto']}")
        check("backtest diário: o robô teria mandado 🔴 em ago/26", any(e["data"].startswith("2026-08") and e["cod"] in ("D2", "D3") for e in envios))
    else:
        print("  (série diária não alcança ago/26: vale a série mensal como fallback)")
        for ym in ("2026-08", "2026-11"):
            check(f"backtest mensal (fallback): D2 acende em {ym}", meses_ok.get(ym) is True)


# ---------------------------------------------------------------- criterios 4 e 5
def test_carteira_real_e_calibracao() -> None:
    carteira = alertas.ler_js_json(DADOS / "tetos.js", "FEHMIR_CARTEIRA", {}) or {}
    tetos = alertas.ler_js_json(DADOS / "tetos.js", "FEHMIR_TETOS", {}) or {}
    hist = alertas.ler_js_json(DADOS / "historico.js", "FEHMIR_HIST", {}) or {}
    nov = alertas.ler_js_json(DADOS / "novidades.js", "FEHMIR_NOVIDADES", {}) or {}
    hoje = dt.date.today()
    r = vigia.avaliar_deterioracao(carteira=carteira, tetos=tetos, dados_dir=DADOS, estado={}, hoje=hoje)
    print(f"\n  Carteira real (historico.js de {((hist.get('^BVSP') or {}).get('d1')) or '—'}):")
    print("    ativo    índice     ret 20p   índice 20p   rel (p.p.)   nível")
    for x in r["tabela"]:
        if "ret" in x:
            print(f"    {x['ticker']:<8} {x['indice']:<9} {x['ret']*100:>+7.1f}%  {x['retIndice']*100:>+8.1f}%   {x['rel']*100:>+8.1f}     {x.get('cod') or '—'}")
        else:
            print(f"    {x['ticker']:<8} {x.get('indice', ''):<9} {x['status']}")
    br = [str(t).upper() for t in carteira if D.RE_TICKER_BR.match(str(t).upper()) and carteira[t] > 0]
    check("carteira real: todo ativo BR da carteira tem linha (ret ou 'sem série')", sorted(br) == sorted(x["ticker"] for x in r["tabela"]))
    verm = [x["ticker"] for x in r["tabela"] if x.get("nivel", 0) >= 2]
    print(f"    vermelhos hoje: {verm or 'nenhum'}")

    # Calibracao: carteira + 20 do radar, 1 ano diario, sem mudar limiar
    radar = ["XPLG11", "VILG11", "HGLG11", "VISC11", "XPML11", "KNIP11", "RZTR11", "RECR11", "ALZR11", "KNCR11",
             "ITUB4", "BBAS3", "EGIE3", "CPFE3", "VIVT3", "SBSP3", "WEGE3", "VALE3", "PRIO3", "SUZB3"]
    universo = sorted(set(br)) + radar
    print("\n  Calibração (1 ano diário, simulação com estado; envios D1/D2/D3):")
    tot = {"D1": 0, "D2": 0, "D3": 0}
    com_alarme = 0
    for tk in universo:
        fii = D.eh_fii(tk, tetos.get(tk), alertas._eh_fii_teto)
        idx = D.INDICE_FII if fii else D.INDICE_ACAO
        q = carteira.get(tk) or 10
        env = D.simular_serie(tk, hist=hist, qtd=q, indice=idx, novidades=nov, fii=fii)
        if not (hist.get(tk) or {}).get("d"):
            print(f"    {tk:<8} sem série")
            continue
        primeiros = [e for e in env if "ainda ativo" not in e["texto"]]
        for e in primeiros:
            tot[e["cod"]] += 1
        if primeiros:
            com_alarme += 1
        desc = "; ".join(f"{e['cod']} {e['data'][8:10]}/{e['data'][5:7]}/{e['data'][2:4]} ({e['ret']*100:+.0f}% vs {e['retIndice']*100:+.1f}%)" for e in primeiros)
        print(f"    {tk:<8} {'(carteira)' if tk in br else '(radar)   '} {len(primeiros)} alarme(s){': ' + desc if desc else ''}")
    print(f"    TOTAL {len(universo)} ativos · {com_alarme} com alarme · D1 {tot['D1']} · D2 {tot['D2']} · D3 {tot['D3']} (sem contar reenvios de 10 pregões)")
    check("calibração rodou sobre carteira + 20 do radar", len(universo) >= len(br) + 20)


def main() -> int:
    for fn in (test_palavras_governanca, test_fixtures_d1_d2, test_d3_e_antispam, test_integracao_vigia,
               test_sem_serie_e_unit, test_backtest_trxf11, test_carteira_real_e_calibracao):
        print(f"\n== {fn.__name__}")
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            FALHAS.append(f"{fn.__name__}: {type(e).__name__}: {e}")
    print()
    if FALHAS:
        print(f"[FALHA] vigia_deterioracao_test.py: {len(FALHAS)} falha(s): " + " | ".join(FALHAS))
        return 1
    print("[OK] vigia_deterioracao_test.py: todos os critérios passaram.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
