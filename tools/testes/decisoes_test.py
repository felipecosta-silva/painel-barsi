"""Testes do diário de decisões (spec 015): carga dos lançamentos, validação e arquivo real.

Uso: python tools/testes/decisoes_test.py
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import decisoes as D  # noqa: E402
from alertas import ler_js_json  # noqa: E402

falhas: list[str] = []


def check(nome, ok, detalhe=""):
    print(("OK    " if ok else "FALHA ") + nome + ("" if ok else f" :: {detalhe}"))
    if not ok:
        falhas.append(nome)


def main() -> int:
    real, meta = D.ler(D.SAIDA)
    lanc = ler_js_json(D.LANC, "FEHMIR_LANC_ASSIST", []) or []
    por_id = {d["id"]: d for d in real}

    t = por_id.get("dec-2026-12-23-TRXF11-V-1")
    check("(a) TRXF11 vender em 2026-12-23 a R$ 47,45, com motivo e dossiê", t and t["decisao"] == "vender" and t["preco"] == 47.45 and t["motivo"]
          and t["dossie"] == "estudos/dossies/TRXF11.md", t)

    cv = [l for l in lanc if l.get("tipo") in ("Compra", "Venda") and str(l.get("cat")).upper() in ("AÇÕES", "FIIS")]
    faltam = [l["id"] for l in cv if f"lancamento:{l['id']}" not in {d["fonte"] for d in real}]
    check(f"(b) SC-002: as {len(cv)} Compras/Vendas de ações e FIIs dos lançamentos têm decisão", cv and not faltam, faltam)
    fora = [d["id"] for d in real if d["ticker"] in {l["ticker"] for l in lanc if str(l.get("cat")).upper() in ("CRIPTO", "ETFS", "CAIXA", "RENDA FIXA")}]
    check("Cripto, exterior, caixa e renda fixa ficam fora", not fora, fora)

    check("(c) SC-003: 0 preços ausentes ou ≤ 0 e toda fonte aponta lançamento, dossiê com data ou chat",
          all(isinstance(d["preco"], (int, float)) and d["preco"] > 0 for d in real) and not D.validar_lista(real), D.validar_lista(real)[:5])
    check("(d) SC-005: nenhum motivo com mais de 160 caracteres", all(len(d["motivo"]) <= 160 for d in real), [d["id"] for d in real if len(d["motivo"]) > 160])
    check("Meta com gerado, total e sem_preco", meta.get("total") == len(real) and "sem_preco" in meta and meta.get("gerado"), meta)
    dos = [d for d in real if d["fonte"].startswith("dossie:")]
    check("Decisões de dossiê (manter/suspender) com data e preço da fonte indicada", dos and all("#" in d["fonte"] for d in dos)
          and {d["decisao"] for d in dos} <= {"manter", "nao_comprar", "suspender_ordem"}, [d["id"] for d in dos])

    tmp = Path(tempfile.mkdtemp(prefix="dec015-"))
    try:
        saida = tmp / "decisoes.js"
        n1 = D.carregar_lancamentos(saida, D.LANC, tmp)
        n2 = D.carregar_lancamentos(saida, D.LANC, tmp)
        d2, _ = D.ler(saida)
        check("(e) carga duas vezes não duplica (2ª = 0 novas)", n1 == len(cv) and n2 == 0 and len(d2) == len(cv), f"{n1} {n2} {len(d2)}")
        ruim = tmp / "ruim.json"
        ruim.write_text(json.dumps([{"id": "x", "data": "2026-11-01", "ticker": "TAEE11", "classe": "acao", "decisao": "manter", "preco": 0,
                                     "motivo": "x", "dossie": "", "fonte": "chat"}]), encoding="utf-8")
        r = D.adicionar(ruim, saida)
        check("validar recusa preço 0 e não grava nada", r == -1 and len(D.ler(saida)[0]) == len(cv), r)
        bom = tmp / "bom.json"
        reg = {"id": "chat-1", "data": "2026-12-20", "ticker": "TAEE11", "classe": "acao", "decisao": "nao_comprar", "preco": 40.0, "motivo": "y" * 300,
               "dossie": "estudos/dossies/TAEE11.md", "fonte": "chat", "alternativa": "CDI"}
        bom.write_text(json.dumps({"decisoes": [reg], "sem_preco": ["PMLL11 2026-11-30 (sem preço)"]}), encoding="utf-8")
        D.adicionar(bom, saida)
        D.adicionar(bom, saida)
        d3, m3 = D.ler(saida)
        c = [d for d in d3 if d["id"] == "chat-1"]
        check("US1-4: decisão do chat entra uma vez, motivo cortado em 160, sem_preco na meta", len(c) == 1 and len(c[0]["motivo"]) <= 160
              and m3.get("sem_preco") == ["PMLL11 2026-11-30 (sem preço)"], c)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{len(falhas)} falha(s)." if falhas else "\nTodos os testes do diário de decisões passaram.")
    return 1 if falhas else 0


if __name__ == "__main__":
    raise SystemExit(main())
