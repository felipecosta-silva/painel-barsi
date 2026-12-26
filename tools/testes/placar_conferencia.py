"""Conferência independente do Placar (spec 015, constituição VI): refaz em Python, sem usar o painel,
(1) a fixture de 3 decisões e (2) o placar do arquivo real (dados/decisoes.js + historico.js + benchmarks.js).

Uso: python tools/testes/placar_conferencia.py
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
from alertas import ler_js_json  # noqa: E402

FIX = ROOT / "tools" / "testes" / "fixtures" / "placar" / "fixture.js"
falhas: list[str] = []


def check(nome, ok, detalhe=""):
    print(("OK    " if ok else "FALHA ") + nome + ("" if ok else f" :: {detalhe}"))
    if not ok:
        falhas.append(nome)


def somar_meses(iso: str, m: int) -> str:
    a, mm, d = map(int, iso.split("-"))
    tot = a * 12 + (mm - 1) + m
    a2, m2 = divmod(tot, 12)
    m2 += 1
    return f"{a2:04d}-{m2:02d}-{min(d, calendar.monthrange(a2, m2)[1]):02d}"


def preco(hist: dict, t: str, data: str):
    h = hist.get(t)
    if not h or not h.get("d") or h["d"][0] > data:
        return None
    ult = None
    for d, c in zip(h["d"], h["c"]):
        if d <= data:
            ult = c
    return ult if ult and ult > 0 else None


def retorno(hist, t, d0, p0, d1):
    pf = preco(hist, t, d1)
    if pf is None:
        return None
    prov = sum(v * (0.85 if len(e) > 2 and e[2] == "jcp" else 1) for e in (hist.get(t, {}).get("ev") or []) for v in [e[1]] if d0 < e[0] <= d1)
    return (pf + prov) / p0 - 1


def dias(a, b):
    return (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days


def cdi(serie, d0, d1):
    if not serie or (serie[0][0] > d0 and dias(d0, serie[0][0]) > 7) or dias(serie[-1][0], d1) > 7:
        return None
    f = 1.0
    for d, tx in serie:
        if d0 < d <= d1:
            f *= 1 + tx / 100
    return f - 1


def placar(decs, hist, bench, hoje, janela):
    out, agg = {}, {"avaliadas": 0, "acertos": 0, "em_andamento": 0, "sem_dado": 0, "porTipo": {}, "porClasse": {}}
    vistos = set()
    for d in sorted(decs, key=lambda x: x["id"]):
        d1 = somar_meses(d["data"], janela)
        completa = d1 <= hoje
        dav = d1 if completa else hoje
        rt = retorno(hist, d["ticker"], d["data"], d["preco"], dav)
        rc = cdi(bench.get("cdi"), d["data"], dav) if bench else None
        alt = (d.get("alternativa") or "CDI").upper()
        ralt = rc
        if alt != "CDI":
            pa = preco(hist, alt, d["data"])
            ralt = retorno(hist, alt, d["data"], pa, dav) if pa else None
        ok = None
        if rt is not None:
            if d["decisao"] in ("comprar", "manter") and rc is not None:
                ok = rt > rc
            elif d["decisao"] in ("nao_comprar", "vender", "suspender_ordem") and ralt is not None:
                ok = rt < ralt
        res = ("acerto" if ok else "erro") if ok is not None else "sem_dado"
        res = res if completa else "em_andamento"
        out[d["id"]] = {"retorno": rt, "cdi": rc, "resultado": res}
        g = d.get("grupo") or d["id"]
        if g in vistos:
            continue
        vistos.add(g)
        if res in ("em_andamento", "sem_dado"):
            agg[res] += 1
            continue
        agg["avaliadas"] += 1
        agg["acertos"] += res == "acerto"
        for k, v in (("porTipo", d["decisao"]), ("porClasse", d["classe"])):
            agg[k].setdefault(v, [0, 0])
            agg[k][v][0] += 1
            agg[k][v][1] += res == "acerto"
    return out, agg


def main() -> int:
    txt = FIX.read_text(encoding="utf-8")
    F = json.loads(txt[txt.index("{"): txt.rindex("}") + 1])
    itens, agg = placar(F["decisoes"], F["hist"], F["bench"], F["hoje"], 6)
    print("Fixture (6 meses):")
    for k in "ABCD":
        it = itens[k]
        print(f"  {k}: retorno {('%.2f%%' % (it['retorno'] * 100)) if it['retorno'] is not None else '—'} · CDI {('%.2f%%' % (it['cdi'] * 100)) if it['cdi'] is not None else '—'} · {it['resultado']}")
    print(f"  avaliadas {agg['avaliadas']}, acertos {agg['acertos']}, taxa {agg['acertos'] / agg['avaliadas'] * 100:.1f}%, em andamento {agg['em_andamento']}, por tipo {agg['porTipo']}, por classe {agg['porClasse']}")
    E = F["esperado"]
    for k in "ABC":
        check(f"Fixture {k}: {E[k]['retorno'] * 100:.2f}% {E[k]['resultado']}", abs(itens[k]["retorno"] - E[k]["retorno"]) < 1e-4 and itens[k]["resultado"] == E[k]["resultado"], itens[k])
    check("Fixture: 3 avaliadas, 2 acertos, taxa 66,7%, 1 em andamento",
          agg["avaliadas"] == E["avaliadas"] and agg["acertos"] == E["acertos"] and agg["em_andamento"] == E["emAndamento"], agg)
    check("Fixture: por tipo e por classe batem com a tabela da spec", agg["porTipo"] == E["porTipo"] and agg["porClasse"] == E["porClasse"], agg)

    decs = ler_js_json(ROOT / "dados" / "decisoes.js", "FEHMIR_DECISOES", []) or []
    hist = ler_js_json(ROOT / "dados" / "historico.js", "FEHMIR_HIST", {}) or {}
    bench = ler_js_json(ROOT / "dados" / "benchmarks.js", "FEHMIR_BENCH", {}) or {}
    hoje = dt.date.today().isoformat()
    for j in (6, 12):
        it, ag = placar(decs, hist, bench, hoje, j)
        print(f"Arquivo real ({j} meses, hoje {hoje}): {len(decs)} decisões · avaliadas {ag['avaliadas']} · acertos {ag['acertos']} · em andamento {ag['em_andamento']} · sem dado {ag['sem_dado']}")
    check("Arquivo real: decisões presentes e todas com preço > 0", decs and all(isinstance(d.get("preco"), (int, float)) and d["preco"] > 0 for d in decs), len(decs))
    print(f"\n{len(falhas)} falha(s)." if falhas else "\nConferência do Placar OK.")
    return 1 if falhas else 0


if __name__ == "__main__":
    raise SystemExit(main())
