"""Testes do radar de documentos oficiais (spec 013). Fixtures gravadas de chamadas reais em 26/12/2026:
Fundos.NET (PMLL11 01–24/11/2026 e GARE11 01/10–26/12/2026), recorte do IPE 2026 e cabeçalhos ITR 2026 / DFP 2025 (TAEE11).

Uso: python tools/testes/documentos_test.py
"""
from __future__ import annotations

import datetime as dt
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import documentos as D  # noqa: E402

FIX = ROOT / "tools" / "testes" / "fixtures" / "documentos"
HOJE = dt.date(2026, 11, 24)  # terça-feira
falhas: list[str] = []


def check(nome: str, ok: bool, detalhe: str = "") -> None:
    print(("OK    " if ok else "FALHA ") + nome + ("" if ok else f" :: {detalhe}"))
    if not ok:
        falhas.append(nome)


def preparar(tmp: Path) -> tuple[Path, Path]:
    dados = tmp / "dados"
    dados.mkdir()
    (dados / "tetos.js").write_text('window.FEHMIR_CARTEIRA = {"TAEE11":4,"GARE11":51,"BTC":0.001,"TESOURO-IPCA-2032":0.09};\n', encoding="utf-8")
    (dados / "alertas_regras.js").write_text(
        'window.FEHMIR_ALERTAS_REGRAS = {\n  vigiar: ["PMLL11"],\n  ordensDia: [],\n  regras: [ { id: "x", ticker: "TESOURO-IPCA-2032", tipo: "compra" } ]\n};\n',
        encoding="utf-8")
    cons = tmp / "consenso"
    cons.mkdir()
    (cons / "CONSENSO_2026-11-20.md").write_text(
        "| Ativo | Quem |\n|---|---|\n| **BBDC4/3** | Beca |\n| IRIM11 / RBRY11 | TioFiis |\n", encoding="utf-8")
    return dados, cons


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="docs013-"))
    try:
        dados, cons = preparar(tmp)
        saida = tmp / "documentos.js"
        fila = tmp / "FILA.md"

        lista = D.ativos_varridos(dados, cons)
        check("Lista = carteira BR ∪ radar (vigiar + consenso com BBDC4/3 expandido); cripto e Tesouro fora",
              lista["carteira"] == ["GARE11", "TAEE11"] and {"PMLL11", "BBDC4", "BBDC3", "IRIM11", "RBRY11"} <= set(lista["radar"])
              and "BTC" not in lista["todos"], json.dumps(lista, ensure_ascii=False))

        # (a) data fixa 24/11/2026 ⇒ PMLL11 1390466 na fila
        r1 = D.coletar(HOJE, FIX, saida, dados, cons, telegram=False)
        docs = r1["docs"]
        pm = {x["id"]: x for x in docs.get("PMLL11", [])}
        check("SC-001 coletar: PMLL11 fnet_1390466 (Relatório Gerencial, 23/11/2026) em dados/documentos.js",
              "fnet_1390466" in pm and pm["fnet_1390466"]["data"] == "2026-11-23" and pm["fnet_1390466"]["tipo"] == "relatorio_gerencial"
              and pm["fnet_1390466"]["url"].endswith("exibirDocumento?id=1390466"), json.dumps(docs.get("PMLL11"), ensure_ascii=False))
        check("Fato relevante do PMLL11 (11/11) entra; informes mensal/trimestral não entram",
              "fnet_1377511" in pm and "fnet_1386273" not in pm and "fnet_1382895" not in pm, str(list(pm)))
        n1 = D.fila(HOJE, saida, fila)
        txt = fila.read_text(encoding="utf-8")
        linha_pm = next((l for l in txt.splitlines() if "id fnet_1390466" in l), "")
        check("SC-001 fila: linha '- [ ] 23/11/2026 · PMLL11 · Relatório Gerencial · … exibirDocumento?id=1390466 · Fundos.NET'",
              linha_pm.startswith("- [ ] 23/11/2026 · PMLL11 · Relatório Gerencial · ") and "exibirDocumento?id=1390466" in linha_pm
              and "## 24/11/2026" in txt, linha_pm or txt[:500])

        ga = {x["id"]: x for x in docs.get("GARE11", [])}
        check("GARE11 (carteira): aviso de rendimento de 30/10 entra; documentos depois de 24/11 ficam fora",
              "fnet_1365436" in ga and ga["fnet_1365436"]["tipo"] == "aviso_rendimento" and "fnet_1397401" not in ga and "fnet_1419034" not in ga,
              str(list(ga)))
        recs_gare = json.loads((FIX / "fnet_37295919000160.json").read_text(encoding="utf-8"))["data"]
        sem_rend = D.docs_fnet(["GARE11"], "x", recs_gare, HOJE - dt.timedelta(days=90), HOJE, aceita_rendimento=False)
        check("Aviso de rendimento fica fora para FII que não está na carteira",
              sem_rend and not any(d["tipo"] == "aviso_rendimento" for d in sem_rend), str([d["tipo"] for d in sem_rend]))

        ta = {x["id"]: x for x in docs.get("TAEE11", [])}
        tipos_ta = sorted({x["tipo"] for x in ta.values()})
        check("TAEE11: fato relevante, aviso aos acionistas, release (IPE) e ITR 3T26 (11/11) entram",
              tipos_ta == ["aviso_acionistas", "fato_relevante", "itr", "release"] and "cvm_itr_162336" in ta, str(tipos_ta) + str(list(ta)))
        check("US1-4: tipos fora da lista (assembleia, reunião, comunicado de ações, DFP fora da janela) não entram",
              len(ta) == 4, json.dumps(list(ta.values()), ensure_ascii=False)[:600])
        meta = r1["meta"]
        check("Meta: hoje_ref fixo, janela 90 na primeira carga, sem_cnpj com FII sem CNPJ conhecido, sem falhas",
              meta["hoje_ref"] == "2026-11-24" and meta["janela_dias"] == 90 and "IRIM11" in meta["sem_cnpj"] and meta["falhas"] == []
              and meta["novos"] == n1, json.dumps(meta, ensure_ascii=False))

        # (b) segunda execução = 0 linhas novas
        r2 = D.coletar(HOJE, FIX, saida, dados, cons, telegram=False)
        n2 = D.fila(HOJE, saida, fila)
        check("SC-002: segunda execução com a mesma data ⇒ 0 documentos novos e 0 linhas novas",
              r2["meta"]["novos"] == 0 and n2 == 0 and r2["meta"]["janela_dias"] == 10, f"novos={r2['meta']['novos']} linhas={n2}")

        # (c) [x] manual preservado + texto acrescentado à mão
        txt = fila.read_text(encoding="utf-8").replace("- [ ] 23/11/2026 · PMLL11", "- [x] 23/11/2026 · PMLL11")
        txt = txt.replace("id fnet_1390466", "id fnet_1390466 · lido: recorrente ok")
        fila.write_text(txt, encoding="utf-8")
        D.coletar(HOJE + dt.timedelta(days=1), FIX, saida, dados, cons, telegram=False)
        D.fila(HOJE + dt.timedelta(days=1), saida, fila)
        txt2 = fila.read_text(encoding="utf-8")
        check("FR-006: [x] e anotação manual preservados depois de nova coleta e nova fila",
              "- [x] 23/11/2026 · PMLL11" in txt2 and "lido: recorrente ok" in txt2 and txt2.count("id fnet_1390466") == 1, txt2[:800])

        # (d) marcar ⇒ analisado true; coletar de novo não desfaz
        D.marcar(fila, saida)
        dd, _ = D.ler_documentos(saida)
        an = next(x for x in dd["PMLL11"] if x["id"] == "fnet_1390466")["analisado"]
        D.coletar(HOJE, FIX, saida, dados, cons, telegram=False)
        dd2, _ = D.ler_documentos(saida)
        an2 = next(x for x in dd2["PMLL11"] if x["id"] == "fnet_1390466")["analisado"]
        outros = [x["analisado"] for x in dd2["PMLL11"] if x["id"] != "fnet_1390466"]
        check("FR-008: marcar grava analisado:true e a coleta seguinte preserva", an is True and an2 is True and outros and not any(outros),
              f"{an} {an2} {outros}")

        # (e) só campos públicos
        campos = set()
        for itens in dd2.values():
            for it in itens:
                campos |= set(it)
        txtjs = saida.read_text(encoding="utf-8")
        check("SC-003: dados/documentos.js só tem id, data, tipo, titulo, url, analisado",
              campos == set(D.CAMPOS_PUBLICOS) and "resumo" not in txtjs and all(len(it["titulo"]) <= 160 for v in dd2.values() for it in v),
              str(campos))

        # (f) fonte com erro simulado não apaga itens
        fix_erro = tmp / "fix_erro"
        shutil.copytree(FIX, fix_erro)
        (fix_erro / "fnet_26499833000132.json").write_text("ERRO", encoding="utf-8")
        (fix_erro / "ipe_2026.csv").write_text("ERRO", encoding="utf-8")
        antes = D.ler_documentos(saida)[0]
        r3 = D.coletar(HOJE, fix_erro, saida, dados, cons, telegram=False)
        depois = D.ler_documentos(saida)[0]
        check("FR-010: Fundos.NET e IPE com erro ⇒ itens anteriores intactos e falhas registradas na meta",
              {k: len(v) for k, v in antes.items()} == {k: len(v) for k, v in depois.items()}
              and any("Fundos.NET PMLL11" in f for f in r3["meta"]["falhas"]) and any("IPE" in f for f in r3["meta"]["falhas"]),
              json.dumps(r3["meta"]["falhas"], ensure_ascii=False))

        # Reapresentação: mesmo tipo + título + ticker com id novo
        base = {"PMLL11": [{"id": "fnet_1", "data": "2026-11-01", "tipo": "relatorio_gerencial", "titulo": "Relatório Gerencial (ref. 30/10/2026)", "url": "u", "analisado": True}]}
        novo = [{"id": "fnet_2", "tickers": ["PMLL11"], "data": "2026-11-05", "tipo": "relatorio_gerencial", "titulo": "Relatório Gerencial (ref. 30/10/2026)", "url": "u2", "fonte": "Fundos.NET"}]
        mesc, nv = D.mesclar(base, novo, HOJE)
        check("Edge: documento reapresentado entra como linha nova com '(reapresentação)'",
              len(mesc["PMLL11"]) == 2 and nv and nv[0]["titulo"].endswith("(reapresentação)"), json.dumps(mesc, ensure_ascii=False))

        # T015: fim de semana e feriado não rodam
        sab = D.coletar(dt.date(2026, 11, 28), FIX, tmp / "x.js", dados, cons, telegram=False)
        fer = D.coletar(dt.date(2026, 11, 20), FIX, tmp / "y.js", dados, cons, telegram=False)
        check("T015: sábado e feriado da B3 (20/11) ⇒ coleta pulada sem gravar",
              sab.get("pulado") and fer.get("pulado") and not (tmp / "x.js").exists() and not (tmp / "y.js").exists(), f"{sab} {fer}")

        # Nenhum ano fixo no robô
        src = (ROOT / "tools" / "documentos.py").read_text(encoding="utf-8")
        check("FR-004: robô sem ano fixo (20xx) no código", not re.search(r"\b20[2-3]\d\b", src), str(re.findall(r"\b20[2-3]\d\b", src)))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print(f"\n{len(falhas)} falha(s)." if falhas else "\nTodos os testes do radar de documentos passaram.")
    return 1 if falhas else 0


if __name__ == "__main__":
    raise SystemExit(main())
