"""Spec 014 — teto do Léo: parte "dados" (dados/tetos_leo.js) e parte "propositor" (tools/transcricao/tetos_leo.py).

Uso: python tools/testes/tetos_leo_test.py
- dados: os 5 ativos conferidos (KLBN11, BBAS3, ITUB4, VALE3, PETR4) com valor e data; toda linha com teto > 0,
  metodo, data ISO e video; propostas sempre conferido:false.
- propositor: transcrição sintética (texto nosso, gerada em pasta temporária) ⇒ propostas; outro canal ⇒ 0;
  segunda execução ⇒ 0 novas; dados/tetos_leo.js inalterado; aprovar regrava só o bloco do ticker.
  Se as transcrições reais de 14/12 e 18/12 existirem (estudos/ é privado), confere KLBN11 teto 16,48 e
  BBAS3 compra 12,88 contra um arquivo no estado antigo.
"""
import hashlib
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools" / "transcricao"))
import tetos_leo as tl  # noqa: E402

DADOS = RAIZ / "dados" / "tetos_leo.js"
erros = []


def ok(cond, msg):
    print(("OK   " if cond else "FALHA ") + msg)
    if not cond:
        erros.append(msg)


def md5(p):
    return hashlib.md5(Path(p).read_bytes()).hexdigest()


# ---------------- dados ----------------
d = tl.carregar_js(DADOS)
tetos, meta, props = d["tetos"], d["meta"], d["propostas"]
ok(len(tetos) > 20, f"arquivo carrega ({len(tetos)} linhas)")
esperado = {"KLBN11": (16.48, "2026-12-14"), "BBAS3": (16.11, "2026-11-12"), "ITUB4": (44.85, "2026-12-10"),
            "VALE3": (60.0, "2026-10-30"), "PETR4": (42.02, "2026-11-11")}
for t, (v, dt_) in esperado.items():
    r = tetos.get(t, {})
    ok(abs(float(r.get("teto", 0)) - v) < 0.005 and r.get("data") == dt_ and r.get("conferido") is True,
       f"{t}: teto {r.get('teto')} em {r.get('data')} conferido={r.get('conferido')}")
ok(tetos["KLBN11"].get("compra") == 12.36 and tetos["KLBN11"].get("margem") == 25, "KLBN11 compra 12,36 (margem 25%)")
ok(any(a.get("teto") == 16.5 and a.get("data") == "2025-10-18" for a in tetos["KLBN11"].get("anteriores", [])),
   "KLBN11: 16,50 de 2025-10-18 guardado em anteriores")
ok(tetos["BBAS3"].get("compra") == 12.88 and tetos["BBAS3"].get("data_compra") == "2026-12-18", "BBAS3 compra 12,88 (18/12)")
ok(any(a.get("compra") == 13.69 for a in tetos["BBAS3"].get("anteriores", [])), "BBAS3: compra 13,69 em anteriores")
ok(tetos["ITUB4"].get("metodo") == "DCF (Ward)", "ITUB4 método \"DCF (Ward)\"")
ok(abs(tetos["KLBN4"]["teto"] - round(16.48 / 5, 2)) < 0.01 and tetos["KLBN4"].get("compra") == round(12.36 / 5, 2),
   "KLBN4 = KLBN11 ÷ 5 (3,30 / 2,47)")
ruins = [t for t, r in tetos.items() if not (float(r.get("teto") or 0) > 0 and r.get("metodo") and r.get("video")
                                              and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(r.get("data") or "")))]
ok(not ruins, f"toda linha com teto > 0, metodo, data ISO e video (ruins: {ruins})")
ok(re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(meta.get("gerado") or "")) is not None, f"META.gerado = {meta.get('gerado')}")
ok(isinstance(props, list) and all(p.get("conferido") is False for p in props), f"propostas sempre a conferir ({len(props)})")
ok(all("trecho" not in p and "_trecho" not in p for p in props), "propostas públicas sem trecho da fala")

# ---------------- propositor ----------------
ANTIGO = '''window.FEHMIR_TETOS_LEO_META = { gerado: "2026-11-25" };
window.FEHMIR_TETOS_LEO = {
  "KLBN11": {
    t: "KLBN11", classe: "acao",
    teto: 16.50,
    metodo: "FCD citado em dossiê",
    data: "2025-10-18",
    video: "Membros #6",
    timestamp: "[37:32]"
  },
  "BBAS3": {
    t: "BBAS3", classe: "acao",
    teto: 16.11,
    metodo: "DCF ex-tesouraria",
    data: "2026-11-12",
    video: "A real situação de BBAS3",
    timestamp: "[28:57–31:23]"
  },
  "ITUB4": {
    t: "ITUB4", classe: "acao",
    teto: 44.85,
    metodo: "DCF (Ward)",
    data: "2026-12-10",
    video: "Bradesco ou Itaú",
    timestamp: "[18:27–20:02]"
  }
};
'''
SINT_LEO = """# Klabin: teste sintético do propositor
- Canal: Geração Dividendos · publicado em 2026-12-20 · duração 10:00
- Link: https://exemplo.invalido/v

**[01:00]** Texto de teste. O preço teto projetivo da Klabin ficou em 17,20 neste exemplo.
**[02:00]** Com margem de segurança de 25% eu só compraria a R$ 12,90. O Banco do Brasil
**[02:40]** tem preço teto de 16,11 no exemplo. Itaú sobe 3,5% hoje.
"""
SINT_OUTRO = SINT_LEO.replace("Geração Dividendos", "Outro Canal Qualquer")

tmp = Path(tempfile.mkdtemp(prefix="tetosleo_"))
try:
    js = tmp / "tetos_leo.js"
    js.write_text(ANTIGO, encoding="utf-8")
    priv = tmp / "PROPOSTAS.md"
    a_leo, a_outro = tmp / "2026-12-20-geracao-dividendos-teste.md", tmp / "2026-12-20-outro-teste.md"
    a_leo.write_text(SINT_LEO, encoding="utf-8")
    a_outro.write_text(SINT_OUTRO, encoding="utf-8")
    h_real = md5(DADOS)
    antes = tl.carregar_js(js)["tetos"]

    n_outro = tl.propor([a_outro], js, priv)
    ok(len(n_outro) == 0, "transcrição de outro canal ⇒ 0 propostas")
    novas = tl.propor([a_leo], js, priv)
    chaves = {(p["t"], p["campo"], p["valor"]) for p in novas}
    ok(("KLBN11", "teto", 17.2) in chaves, "sintética: KLBN11 teto 17,20 proposto")
    ok(("KLBN11", "compra", 12.9) in chaves, "sintética: KLBN11 compra 12,90 proposta")
    ok(not any(p["t"] == "BBAS3" and p["campo"] == "teto" for p in novas), "teto igual ao já conferido (BBAS3 16,11) não vira proposta")
    ok(not any(p["valor"] == 3.5 for p in novas), "percentual (3,5%) não vira valor")
    depois = tl.carregar_js(js)
    ok(depois["tetos"] == antes, "propor não mexe nos tetos (só nas propostas)")
    ok(len(depois["propostas"]) == len(novas) and all(p["conferido"] is False and p["estado"] == "a conferir" for p in depois["propostas"]),
       "propostas gravadas com conferido:false")
    ok("trecho" not in js.read_text(encoding="utf-8") and "_trecho" not in js.read_text(encoding="utf-8"), "arquivo público sem trecho")
    ok(priv.exists() and "\"" in priv.read_text(encoding="utf-8") and "- [ ] " in priv.read_text(encoding="utf-8"), "trecho só no arquivo privado")
    ok(len(tl.propor([a_leo], js, priv)) == 0, "segunda execução ⇒ 0 novas (id não duplica)")
    ok(md5(DADOS) == h_real, "dados/tetos_leo.js inalterado após propor")

    # aprovar
    pid = next(p["id"] for p in depois["propostas"] if p["t"] == "KLBN11" and p["campo"] == "teto")
    tl.aprovar(pid, js, priv, hoje="2026-12-21")
    ap = tl.carregar_js(js)
    k = ap["tetos"]["KLBN11"]
    ok(k["teto"] == 17.2 and k["conferido"] is True and k["data"] == "2026-12-20", "aprovar: KLBN11 teto 17,20 conferido")
    ok(any(a.get("teto") == 16.5 and a.get("data") == "2025-10-18" for a in k.get("anteriores", [])), "aprovar: 16,50 foi para anteriores")
    ok(ap["meta"].get("gerado") == "2026-12-21", "aprovar: META.gerado atualizado")
    ok(ap["tetos"]["BBAS3"] == antes["BBAS3"] and ap["tetos"]["ITUB4"] == antes["ITUB4"], "aprovar: outros blocos intactos")
    ok(all(p["id"] != pid for p in ap["propostas"]), "aprovar: proposta saiu da lista pública")
    ok(f"- [x] {pid} · " in priv.read_text(encoding="utf-8"), "aprovar: proposta marcada [x] no privado")
    pidc = next(p["id"] for p in ap["propostas"] if p["campo"] == "compra")
    tl.aprovar(pidc, js, priv, hoje="2026-12-21")
    k2 = tl.carregar_js(js)["tetos"]["KLBN11"]
    ok(k2.get("compra") == 12.9 and k2.get("data_compra") == "2026-12-20" and k2["teto"] == 17.2, "aprovar compra: 12,90 sem mexer no teto")

    # transcrições reais (privadas) contra o estado antigo
    T = RAIZ / "estudos" / "transcricoes"
    reais = [T / "2026-12-14-geracao-dividendos-klabin-abaixo-de-r-3-e-momento-de-investir.md",
             T / "2026-12-18-geracao-dividendos-louise-barsi-mudou-de-ideia-sobre-banco-do-brasil-react.md"]
    if not all(p.exists() for p in reais):
        alt = RAIZ.parents[2] / "estudos" / "transcricoes"  # worktree em .claude/worktrees/<nome>
        reais = [alt / p.name for p in reais]
    if all(p.exists() for p in reais):
        js2, priv2 = tmp / "antigo2.js", tmp / "priv2.md"
        js2.write_text(ANTIGO, encoding="utf-8")
        nr = tl.propor(reais, js2, priv2, seco=True)
        cr = {(p["t"], p["campo"], p["valor"]) for p in nr}
        ok(("KLBN11", "teto", 16.48) in cr, "real 14/12: proposta KLBN11 teto 16,48")
        ok(("KLBN11", "compra", 12.36) in cr, "real 14/12: proposta KLBN11 compra 12,36")
        ok(("BBAS3", "compra", 12.88) in cr, "real 18/12: proposta BBAS3 compra 12,88")
        nr_atual = tl.propor(reais, DADOS, tmp / "priv3.md", seco=True)
        ok(len(nr_atual) == 0, "real × arquivo atual: tudo já conferido ⇒ 0 propostas")
        ok(md5(DADOS) == h_real, "dados/tetos_leo.js inalterado")
    else:
        print("PULADO transcrições reais (estudos/ privado ausente nesta máquina)")
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("\nRESULTADO:", "OK" if not erros else f"{len(erros)} FALHA(S)")
sys.exit(1 if erros else 0)
