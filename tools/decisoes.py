"""Fehmir · Diário de decisões (spec 015).

Comandos:
  carregar-lancamentos  Uma decisão `comprar`/`vender` por Compra/Venda de AÇÕES/FIIS em dados/lancamentos_assistente.js
                        (preço do lançamento; cripto, exterior, caixa e renda fixa ficam fora).
  adicionar <json>      Acrescenta decisões vindas do Claude (dossiês ou chat), validadas; entra uma vez por `id`.
  validar               Confere dados/decisoes.js (campos, preço > 0, motivo ≤ 160, fonte, id único).

dados/decisoes.js é público: leva só o motivo curto (reescrito) e o caminho do dossiê, nunca texto do dossiê.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "tools"))
from alertas import ler_js_json  # noqa: E402

DADOS = RAIZ / "dados"
SAIDA = DADOS / "decisoes.js"
LANC = DADOS / "lancamentos_assistente.js"
DOSSIES = RAIZ / "estudos" / "dossies"

DECISOES = ("comprar", "vender", "manter", "nao_comprar", "suspender_ordem")
CLASSES = ("acao", "fii")
CAT_CLASSE = {"AÇÕES": "acao", "ACOES": "acao", "FIIS": "fii"}
MOTIVO_MAX = 160
OBRIGATORIOS = ("id", "data", "ticker", "classe", "decisao", "preco", "teto", "compra", "motivo", "dossie", "fonte")
OPCIONAIS = ("alternativa", "grupo")
FONTE_RE = re.compile(r"^(lancamento:\S+|dossie:\S+#\d{4}-\d{2}-\d{2}(;.*)?|chat(:.*)?)$")


def _curto(txt: str) -> str:
    t = re.sub(r"\s+", " ", str(txt or "")).strip()
    return t if len(t) <= MOTIVO_MAX else t[: MOTIVO_MAX - 1].rstrip() + "…"


def ler(caminho: Path = SAIDA) -> tuple[list, dict]:
    d = ler_js_json(caminho, "FEHMIR_DECISOES", None)
    m = ler_js_json(caminho, "FEHMIR_DECISOES_META", None)
    return (d if isinstance(d, list) else []), (m if isinstance(m, dict) else {})


def gravar(decisoes: list, meta: dict, caminho: Path = SAIDA) -> None:
    decisoes = sorted(decisoes, key=lambda x: (x.get("data") or "", x.get("id") or ""))
    meta = dict(meta)
    meta["gerado"] = dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).strftime("%Y-%m-%d %H:%M")
    meta["total"] = len(decisoes)
    meta.setdefault("sem_preco", [])
    txt = (
        "/* Diário de decisões (spec 015) — gerado por tools/decisoes.py; não editar à mão.\n"
        "   Registro: { id, data (ISO), ticker, classe: acao|fii, decisao: comprar|vender|manter|nao_comprar|suspender_ordem,\n"
        "   preco (> 0, do dia), teto/compra do painel naquele dia (null se não registrados; nunca estimados), motivo (≤ 160),\n"
        "   dossie (caminho), fonte: lancamento:<id> | dossie:<arquivo>#<data> | chat, [alternativa: \"CDI\" | ticker], [grupo] }.\n"
        "   Só motivo curto e caminho do dossiê: nenhum texto de dossiê vai para cá. */\n"
        f"window.FEHMIR_DECISOES = {json.dumps(decisoes, ensure_ascii=False, indent=1)};\n"
        f"window.FEHMIR_DECISOES_META = {json.dumps(meta, ensure_ascii=False, indent=1)};\n"
    )
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(txt, encoding="utf-8")


def validar_lista(decisoes: list) -> list[str]:
    erros = []
    ids = set()
    for i, d in enumerate(decisoes):
        rot = f"#{i} {d.get('id')}"
        for c in OBRIGATORIOS:
            if c not in d:
                erros.append(f"{rot}: falta o campo {c}")
        extras = set(d) - set(OBRIGATORIOS) - set(OPCIONAIS)
        if extras:
            erros.append(f"{rot}: campos não previstos {sorted(extras)}")
        if d.get("id") in ids:
            erros.append(f"{rot}: id repetido")
        ids.add(d.get("id"))
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(d.get("data") or "")):
            erros.append(f"{rot}: data inválida")
        if not isinstance(d.get("preco"), (int, float)) or not d["preco"] > 0:
            erros.append(f"{rot}: preço ausente ou ≤ 0")
        for c in ("teto", "compra"):
            if d.get(c) is not None and not (isinstance(d[c], (int, float)) and d[c] > 0):
                erros.append(f"{rot}: {c} deve ser número > 0 ou null")
        if d.get("decisao") not in DECISOES:
            erros.append(f"{rot}: decisão inválida {d.get('decisao')}")
        if d.get("classe") not in CLASSES:
            erros.append(f"{rot}: classe inválida {d.get('classe')}")
        if not str(d.get("motivo") or "").strip() or len(str(d.get("motivo"))) > MOTIVO_MAX:
            erros.append(f"{rot}: motivo vazio ou com mais de {MOTIVO_MAX} caracteres")
        if not FONTE_RE.match(str(d.get("fonte") or "")):
            erros.append(f"{rot}: fonte inválida {d.get('fonte')}")
        if not re.fullmatch(r"[A-Z]{4}\d{1,2}", str(d.get("ticker") or "")):
            erros.append(f"{rot}: ticker inválido")
    return erros


def mesclar(existentes: list, novas: list) -> tuple[list, int]:
    """Entra uma vez por id (o registro existente prevalece)."""
    ids = {d.get("id") for d in existentes}
    out = list(existentes)
    n = 0
    for d in novas:
        if d.get("id") in ids:
            continue
        out.append(d)
        ids.add(d.get("id"))
        n += 1
    return out, n


def decisoes_dos_lancamentos(lanc: list, dossies: Path = DOSSIES, desde: str | None = None) -> list:
    out = []
    for l in lanc:
        if not isinstance(l, dict) or l.get("tipo") not in ("Compra", "Venda"):
            continue
        classe = CAT_CLASSE.get(str(l.get("cat") or "").upper())
        if not classe:
            continue
        if desde and str(l.get("data") or "") < desde:
            continue
        tk = str(l.get("ticker") or "").upper()
        preco = l.get("preco")
        if not (isinstance(preco, (int, float)) and preco > 0):
            continue
        decisao = "comprar" if l["tipo"] == "Compra" else "vender"
        dossie = f"estudos/dossies/{tk}.md" if (dossies / f"{tk}.md").exists() else ""
        out.append({
            "id": f"dec-{l['id']}",
            "data": l["data"],
            "ticker": tk,
            "classe": classe,
            "decisao": decisao,
            "preco": float(preco),
            "teto": None,
            "compra": None,
            "motivo": _curto(l.get("nota") or f"{l['tipo']} executada"),
            "dossie": dossie,
            "fonte": f"lancamento:{l['id']}",
            "grupo": f"{l['data']}-{tk}-{decisao}",
        })
    return out


def carregar_lancamentos(saida: Path = SAIDA, lanc_path: Path = LANC, dossies: Path = DOSSIES, desde: str | None = None) -> int:
    lanc = ler_js_json(lanc_path, "FEHMIR_LANC_ASSIST", []) or []
    existentes, meta = ler(saida)
    novas = decisoes_dos_lancamentos(lanc, dossies, desde)
    todas, n = mesclar(existentes, novas)
    erros = validar_lista(todas)
    if erros:
        print("Validação falhou; nada gravado:\n  " + "\n  ".join(erros))
        return -1
    gravar(todas, meta, saida)
    print(f"carregar-lancamentos: {n} decisões novas ({len(novas)} lidas dos lançamentos), total {len(todas)}.")
    return n


def adicionar(arquivo: Path, saida: Path = SAIDA) -> int:
    entrada = json.loads(arquivo.read_text(encoding="utf-8"))
    novas = entrada.get("decisoes", []) if isinstance(entrada, dict) else entrada
    sem_preco = entrada.get("sem_preco", []) if isinstance(entrada, dict) else []
    for d in novas:
        d["motivo"] = _curto(d.get("motivo"))
        d.setdefault("teto", None)
        d.setdefault("compra", None)
    existentes, meta = ler(saida)
    todas, n = mesclar(existentes, novas)
    erros = validar_lista(todas)
    if erros:
        print("Validação falhou; nada gravado:\n  " + "\n  ".join(erros))
        return -1
    if sem_preco:
        meta["sem_preco"] = sorted(set(meta.get("sem_preco") or []) | set(sem_preco))
    gravar(todas, meta, saida)
    print(f"adicionar: {n} decisões novas, total {len(todas)}; sem preço: {len(meta.get('sem_preco') or [])}.")
    return n


def validar(saida: Path = SAIDA) -> int:
    decs, meta = ler(saida)
    erros = validar_lista(decs)
    por = {}
    for d in decs:
        k = (d["data"][:7], d["decisao"])
        por[k] = por.get(k, 0) + 1
    print(f"validar: {len(decs)} decisões, {len(erros)} erro(s).")
    for (mes, dec), n in sorted(por.items()):
        print(f"  {mes} · {dec}: {n}")
    if meta.get("sem_preco"):
        print("  sem preço (fora do arquivo): " + "; ".join(meta["sem_preco"]))
    for e in erros:
        print("  ERRO " + e)
    return 1 if erros else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Diário de decisões (spec 015)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("carregar-lancamentos")
    c.add_argument("--desde", help="só lançamentos a partir desta data (AAAA-MM-DD)")
    c.add_argument("--dossies", default=str(DOSSIES))
    c.add_argument("--saida", default=str(SAIDA))
    a = sub.add_parser("adicionar")
    a.add_argument("json")
    a.add_argument("--saida", default=str(SAIDA))
    v = sub.add_parser("validar")
    v.add_argument("--saida", default=str(SAIDA))
    ns = ap.parse_args(argv)
    if ns.cmd == "carregar-lancamentos":
        return 0 if carregar_lancamentos(Path(ns.saida), LANC, Path(ns.dossies), ns.desde) >= 0 else 1
    if ns.cmd == "adicionar":
        return 0 if adicionar(Path(ns.json), Path(ns.saida)) >= 0 else 1
    return validar(Path(ns.saida))


if __name__ == "__main__":
    raise SystemExit(main())
