"""Vigia de sanidade diario do Painel Barsi (Rodada 54).

Compara o dados/tetos.js novo com o anterior (git show HEAD:dados/tetos.js por padrao)
e confere coerencia numerica entre classes, saltos, margens altas, sumicos, datas
dos precos e atraso dos robos. Desde a spec 017 tambem roda o vigia de deterioracao
(tools/deterioracao.py: queda relativa ao indice + governanca, itens D1/D2/D3 da carteira). Gera dados/vigia.js, dados/vigia_estado.json e envia
alerta no Telegram apenas quando surge algum item novo (sem bloquear a publicacao).

Uso:
  python tools/vigia.py
  python tools/vigia.py --simular
  python tools/vigia.py --antes antes.js --depois depois.js
  python tools/vigia.py --notificar-falha-testes testes_saida.txt
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
try:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
    TZ_BRT: dt.tzinfo = ZoneInfo("America/Sao_Paulo")
except (ImportError, ZoneInfoNotFoundError):
    TZ_BRT = dt.timezone(dt.timedelta(hours=-3))

sys.path.insert(0, str(Path(__file__).resolve().parent))
import alertas
import deterioracao

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

# Mapa fixo de equivalencia entre Unit e acao subjacente na B3 (V3, tolerancia 10%).
# Sempre que ambos os tetos existem no tetos.js, Unit deve ficar perto de mult x acao.
PROPORCOES_UNITS: dict[tuple[str, str], int] = {
    ("KLBN11", "KLBN4"): 5,
    ("TAEE11", "TAEE4"): 3,
    ("ALUP11", "ALUP4"): 3,
    ("SAPR11", "SAPR4"): 5,
    ("SANB11", "SANB4"): 2,
    ("ENGI11", "ENGI4"): 5,
    ("BPAC11", "BPAC5"): 3,
}

# Limites das checagens automaticas (V1..V6)
LIMITE_SALTO_TETO = 0.25          # V1: variacao > +-25% no teto entre ontem e hoje
LIMITE_MARGEM_BOM_DEMAIS = 0.40   # V2: margem (teto - preco) / teto > 40%
TOLERANCIA_CLASSES = 0.10         # V3: desvio > 10% frente a proporcao esperada da Unit
LIMITE_QUEDA_TOTAL_TETOS = 0.05   # V4: queda > 5% na quantidade total de ativos com teto
LIMITE_PRECO_VELHO_UTEIS = 3      # V5: ativo da carteira com data > 3 dias uteis atras
LIMITE_ALTA_VIROU_COMPRA = 0.20   # V7 (Rodada 56 A.3): teto subiu >= 20% e o preco ficou <= compra
CABECALHO_VIGIA = "Conferência do robô — não é ordem de compra/venda."  # Rodada 56 A.2
CABECALHO_DETERIORACAO = "📉 Queda relativa ao índice (lição TRXF11): 🟡 investigar em 2 pregões · 🔴 vender a quantidade indicada no próximo pregão, salvo documento oficial que desminta."
COD_SISTEMA = ("V6",)             # robos parados: nao sao ativo, sempre vao ao Telegram

ROBOS_ESPERADOS: list[tuple[str, str, str, int]] = [
    ("mercado.js", "FEHMIR_MERCADO_META", "diario", 2),
    ("historico.js", "FEHMIR_HIST_META", "diario", 2),
    ("fundamentos_cvm.js", "FEHMIR_FUND_CVM_META", "semanal", 9),
    ("fii_resultado.js", "FEHMIR_FII_RESULTADO_META", "semanal", 9),
]


def _agora_brt() -> dt.datetime:
    return dt.datetime.now(TZ_BRT)


def _num(val, *, positive: bool = False) -> float | None:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        return None
    f = float(val)
    if positive and f <= 0:
        return None
    return f


def _margem_teto(entry: dict | None) -> float | None:
    if not isinstance(entry, dict):
        return None
    teto = _num(entry.get("teto"), positive=True)
    preco = _num(entry.get("preco"), positive=True)
    if teto is None or preco is None:
        return None
    return (teto - preco) / teto


def _ler_tetos_arquivo(path: Path) -> tuple[dict, dict, dict]:
    meta = alertas.ler_js_json(path, "FEHMIR_TETOS_META", {}) or {}
    carteira = alertas.ler_js_json(path, "FEHMIR_CARTEIRA", {}) or {}
    tetos = alertas.ler_js_json(path, "FEHMIR_TETOS", {}) or {}
    return meta, carteira, tetos


def _ler_tetos_git_head() -> tuple[dict, dict, dict]:
    try:
        proc = subprocess.run(
            ["git", "show", "HEAD:dados/tetos.js"],
            cwd=str(alertas.ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
    except (subprocess.SubprocessError, OSError):
        return {}, {}, {}
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "tetos_head.js"
        tmp.write_text(proc.stdout, encoding="utf-8")
        return _ler_tetos_arquivo(tmp)


def _ler_foto_estado(estado_path: Path) -> tuple[dict, dict, dict] | None:
    """Foto dos tetos gravada na ultima execucao do vigia (None se nao houver)."""
    try:
        est = json.loads(Path(estado_path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    foto = est.get("foto") if isinstance(est, dict) else None
    if not isinstance(foto, dict) or not isinstance(foto.get("tetos"), dict) or not foto["tetos"]:
        return None
    return foto.get("meta") or {}, foto.get("carteira") or {}, foto["tetos"]


def avaliar_vigia(
    *,
    tetos_antes_tup: tuple[dict, dict, dict],
    tetos_depois_tup: tuple[dict, dict, dict],
    dados_dir: Path = alertas.DADOS,
    estado_path: Path | None = None,
    dt_hoje: dt.date | None = None,
    v6_ref_por_tetos: bool = False,
) -> dict:
    _, carteira_antes, tetos_antes = tetos_antes_tup
    meta_depois, carteira_depois, tetos_depois = tetos_depois_tup

    hoje = dt_hoje or _agora_brt().date()
    dt_tetos = alertas._parse_data_iso(meta_depois.get("gerado")) or hoje
    dt_ref_v6 = dt_tetos if v6_ref_por_tetos else hoje

    itens: list[dict[str, str]] = []

    # Rodada 56 A.1/A.3: ativo cujo teto subiu >= 20% e ficou com preco <= compra ("virou compra")
    virou_compra: dict[str, float] = {}
    for tk in sorted(set(tetos_antes) & set(tetos_depois)):
        ent_dep = tetos_depois.get(tk) or {}
        t_ant = _num((tetos_antes.get(tk) or {}).get("teto"), positive=True)
        t_dep = _num(ent_dep.get("teto"), positive=True)
        preco = _num(ent_dep.get("preco"), positive=True)
        compra = _num(ent_dep.get("compra"), positive=True)
        if t_ant is None or t_dep is None or preco is None or compra is None:
            continue
        var = (t_dep - t_ant) / t_ant
        if var >= LIMITE_ALTA_VIROU_COMPRA and preco <= compra:
            virou_compra[tk] = var

    # V1: salto > +-25% no teto entre ontem e hoje
    for tk in sorted(set(tetos_antes) & set(tetos_depois)):
        ent_ant = tetos_antes.get(tk) or {}
        ent_dep = tetos_depois.get(tk) or {}
        t_ant = _num(ent_ant.get("teto"), positive=True)
        t_dep = _num(ent_dep.get("teto"), positive=True)
        if t_ant is None or t_dep is None:
            continue
        var = (t_dep - t_ant) / t_ant
        if abs(var) > LIMITE_SALTO_TETO:
            pct = round(var * 100)
            sinal = "+" if pct >= 0 else ""
            met_ant = str(ent_ant.get("metodo") or "—").strip()
            met_dep = str(ent_dep.get("metodo") or "—").strip()
            src_120 = str(ent_dep.get("src") or "").replace("\u00a0", " ").strip()[:120]
            texto = f"V1 {tk} teto {alertas.br(t_ant)} → {alertas.br(t_dep)} ({sinal}{pct}%) · {met_ant} → {met_dep}"
            if src_120:
                texto += f" · {src_120}"
            itens.append({"cod": "V1", "ticker": tk, "texto": texto})

    # V2: margem (teto - preco) / teto > 40% (somente quando entra na lista)
    for tk in sorted(tetos_depois):
        ent_dep = tetos_depois.get(tk) or {}
        margem_dep = _margem_teto(ent_dep)
        if margem_dep is None or margem_dep <= LIMITE_MARGEM_BOM_DEMAIS:
            continue
        margem_ant = _margem_teto(tetos_antes.get(tk))
        if margem_ant is not None and margem_ant > LIMITE_MARGEM_BOM_DEMAIS:
            continue
        t_dep = _num(ent_dep.get("teto"), positive=True)
        p_dep = _num(ent_dep.get("preco"), positive=True)
        pct_m = round(margem_dep * 100)
        itens.append({
            "cod": "V2",
            "ticker": tk,
            "texto": f"V2 {tk} margem {pct_m}% (preço {alertas.br(p_dep)} vs teto {alertas.br(t_dep)})",
        })

    # V3: incoerencia entre Unit e subjacente (tolerancia 10%, quando ambos existem)
    for (unit, sub), mult in PROPORCOES_UNITS.items():
        t_unit = _num((tetos_depois.get(unit) or {}).get("teto"), positive=True)
        t_sub = _num((tetos_depois.get(sub) or {}).get("teto"), positive=True)
        if t_unit is None or t_sub is None:
            continue
        esperado = mult * t_sub
        desvio = abs(t_unit - esperado) / esperado
        if desvio > TOLERANCIA_CLASSES:
            pct_desv = round(desvio * 100)
            itens.append({
                "cod": "V3",
                "ticker": unit,
                "texto": f"V3 {unit} {alertas.br(t_unit)} vs {sub} {alertas.br(t_sub)} (esperado {mult}x = {alertas.br(esperado)}, desvio {pct_desv}%)",
            })

    # V3 (Rodada 59 B.6): classes da mesma empresa (ON x PN, final 3/4/5/6) com o mesmo dividendo
    # (dividendo 5A, ou 12m, dentro de 10%) e tetos que diferem mais de 10%.
    merc_lista = alertas.ler_js_json(Path(dados_dir) / "mercado.js", "FEHMIR_MERCADO", []) or []
    dpa_merc = {}
    for m in merc_lista if isinstance(merc_lista, list) else []:
        if isinstance(m, dict) and m.get("t"):
            dpa_merc[str(m["t"])] = (_num(m.get("dpa5"), positive=True), _num(m.get("dpa12"), positive=True))
    por_raiz: dict[str, list[str]] = {}
    for tk in tetos_depois:
        mt = re.match(r"^([A-Z]{4})([3456])$", str(tk))
        if mt:
            por_raiz.setdefault(mt.group(1), []).append(str(tk))
    for raiz, tks in sorted(por_raiz.items()):
        tks = sorted(tks)
        for i in range(len(tks)):
            for j in range(i + 1, len(tks)):
                a_tk, b_tk = tks[i], tks[j]
                ta = _num((tetos_depois.get(a_tk) or {}).get("teto"), positive=True)
                tb = _num((tetos_depois.get(b_tk) or {}).get("teto"), positive=True)
                da5, da12 = dpa_merc.get(a_tk, (None, None))
                db5, db12 = dpa_merc.get(b_tk, (None, None))
                if da5 and db5:
                    da, db, base = da5, db5, "5A"
                elif da12 and db12:
                    da, db, base = da12, db12, "12m"
                else:
                    continue
                if ta is None or tb is None or abs(da / db - 1) > TOLERANCIA_CLASSES:
                    continue
                # holding pelo NAV (BRAP3/BRAP4): teto igual nas duas classes, nao depende do dividendo
                ma = str((tetos_depois.get(a_tk) or {}).get("metodo") or "")
                mb = str((tetos_depois.get(b_tk) or {}).get("metodo") or "")
                if "holding" in ma.lower() and "holding" in mb.lower():
                    continue
                # desvio dos tetos alem do que a diferenca de dividendo explica (BBDC3 = BBDC4 x 0,91 nao e incoerente)
                desvio = abs((ta / tb) / (da / db) - 1)
                if desvio > TOLERANCIA_CLASSES:
                    itens.append({
                        "cod": "V3",
                        "ticker": a_tk,
                        "par": b_tk,
                        "texto": f"V3 {a_tk} {alertas.br(ta)} vs {b_tk} {alertas.br(tb)} (mesmo dividendo {base}: {alertas.br(da)} x {alertas.br(db)}; tetos diferem {round(desvio * 100)}% além da diferença de dividendo)",
                    })

    # V4: ativo da carteira perdeu teto ou total de tetos caiu > 5%
    carteira_base = carteira_depois or carteira_antes
    for tk in sorted(carteira_base):
        t_ant = _num((tetos_antes.get(tk) or {}).get("teto"), positive=True)
        t_dep = _num((tetos_depois.get(tk) or {}).get("teto"), positive=True)
        if t_ant is not None and t_dep is None:
            itens.append({
                "cod": "V4",
                "ticker": tk,
                "texto": f"V4 {tk} tinha teto {alertas.br(t_ant)} ontem e sumiu hoje",
            })

    n_ant = sum(1 for d in tetos_antes.values() if _num((d or {}).get("teto"), positive=True) is not None)
    n_dep = sum(1 for d in tetos_depois.values() if _num((d or {}).get("teto"), positive=True) is not None)
    if n_ant > 0 and (n_ant - n_dep) / n_ant > LIMITE_QUEDA_TOTAL_TETOS:
        pct_q = round((n_ant - n_dep) / n_ant * 100)
        itens.append({
            "cod": "V4",
            "ticker": "TOTAL",
            "texto": f"V4 total de tetos caiu {pct_q}% ({n_ant} → {n_dep})",
        })

    # V5: ativo da carteira com preco > 3 dias uteis atras da data do tetos.js
    for tk in sorted(carteira_base):
        ent = tetos_depois.get(tk) or {}
        dt_p = alertas._parse_data_iso(ent.get("data"))
        if dt_p is None:
            continue
        uteis = alertas._dias_uteis_entre(dt_p, dt_tetos)
        if uteis > LIMITE_PRECO_VELHO_UTEIS:
            itens.append({
                "cod": "V5",
                "ticker": tk,
                "texto": f"V5 {tk} preço de {dt_p.strftime('%d/%m')} ({uteis} dias úteis atrás)",
            })

    # V7 (Rodada 56 A.3): alta de teto >= 20% que deixou o preco <= compra (inclusive abaixo do limiar do V1)
    for tk, var in sorted(virou_compra.items()):
        ent_dep = tetos_depois.get(tk) or {}
        texto = (f"V7 {tk} teto subiu {round(var * 100)}% e virou compra — conferir premissa"
                 f" (teto {alertas.br(_num((tetos_antes.get(tk) or {}).get('teto')))} → {alertas.br(_num(ent_dep.get('teto')))},"
                 f" preço {alertas.br(_num(ent_dep.get('preco')))} ≤ compra {alertas.br(_num(ent_dep.get('compra')))})")
        itens.append({"cod": "V7", "ticker": tk, "texto": texto})

    # V6: robos de mercado, historico, CVM e FII mais velhos que o esperado
    for arq, var, tipo, limite in ROBOS_ESPERADOS:
        meta = alertas.ler_js_json(dados_dir / arq, var, {}) or {}
        dt_r = alertas._parse_data_iso(meta.get("gerado"))
        if dt_r is None:
            itens.append({"cod": "V6", "ticker": arq, "texto": f"V6 {arq} sem data de geração"})
            continue
        if tipo == "diario":
            idade = alertas._dias_uteis_entre(dt_r, dt_ref_v6)
            if idade > limite:
                itens.append({
                    "cod": "V6",
                    "ticker": arq,
                    "texto": f"V6 {arq} parado desde {dt_r.strftime('%d/%m')} ({idade} dias úteis)",
                })
        else:
            idade = (dt_ref_v6 - dt_r).days
            if idade > limite:
                itens.append({
                    "cod": "V6",
                    "ticker": arq,
                    "texto": f"V6 {arq} parado desde {dt_r.strftime('%d/%m')} ({idade} dias)",
                })

    # Estado anti-repeticao no Telegram
    est_path = estado_path or (dados_dir / "vigia_estado.json")
    estado_ant: dict = {"atualizado": None, "avisados": {}}
    if est_path.exists():
        try:
            estado_ant = json.loads(est_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            estado_ant = {"atualizado": None, "avisados": {}}

    # Rodada 56 A.1: Telegram so recebe ativo da carteira ou ativo cujo salto de teto o deixou com preco <= compra.
    # Robos parados (V6) e a queda do total de tetos (V4 TOTAL) nao sao ativo: continuam indo.
    cart_set = {str(t).upper() for t in (carteira_depois or {})}

    def _vai_ao_telegram(x: dict) -> bool:
        if x["cod"] in COD_SISTEMA or x["ticker"] == "TOTAL":
            return True
        tks = {x["ticker"]}
        if x["cod"] == "V3":
            tks |= {sub for (unit, sub) in PROPORCOES_UNITS if unit == x["ticker"]}
            if x.get("par"):
                tks.add(x["par"])
        return any(t in cart_set or t in virou_compra for t in tks)

    for x in itens:
        x["telegram"] = _vai_ao_telegram(x)

    avisados_ant = estado_ant.get("avisados") if isinstance(estado_ant.get("avisados"), dict) else {}
    chaves_atuais = {f"{x['cod']}|{x['ticker']}|{x['texto']}": x for x in itens}
    novos = [x for ch, x in chaves_atuais.items() if ch not in avisados_ant and x["telegram"]]

    # Spec 017: queda relativa ao indice + governanca (D1/D2/D3), so ativos BR da carteira.
    # Anti-spam proprio (estado["deterioracao"]): os itens D ficam no vigia.js todo dia enquanto ativos,
    # mas so vao ao Telegram quando sobem de nivel ou apos 10 pregoes ainda ativos.
    det = avaliar_deterioracao(
        carteira=carteira_depois or carteira_antes,
        tetos=tetos_depois,
        dados_dir=Path(dados_dir),
        estado=estado_ant.get("deterioracao") if isinstance(estado_ant.get("deterioracao"), dict) else {},
        hoje=hoje,
    )
    itens = det["itens"] + itens
    novos = det["enviar"] + novos

    agora_str = dt_hoje.strftime("%Y-%m-%d 00:00") if dt_hoje else _agora_brt().strftime("%Y-%m-%d %H:%M")
    # So guarda como avisado o que foi (ou iria) ao Telegram: se o ativo entrar na carteira depois, o aviso sai.
    avisados_novo = {ch: avisados_ant.get(ch, hoje.isoformat()) for ch, x in chaves_atuais.items() if x["telegram"]}
    # Revisao 21/12: guarda a foto do que o vigia viu, para comparar amanha com ela (e nao com o HEAD,
    # que ja inclui os tetos novos quando uma rodada e publicada a mao).
    foto = {
        "meta": meta_depois,
        "carteira": carteira_depois,
        "tetos": {
            tk: {k: (v or {}).get(k) for k in ("teto", "compra", "preco", "data", "metodo", "margemMin")}
            for tk, v in (tetos_depois or {}).items()
        },
    }
    estado_novo = {"atualizado": agora_str, "avisados": avisados_novo, "foto": foto, "deterioracao": det["estado"]}

    mensagem = ""
    if novos:
        dd_mm = hoje.strftime("%d/%m")
        qtd = len(novos)
        cab = f"🔎 Vigia {dd_mm}: {'1 ponto' if qtd == 1 else f'{qtd} pontos'} para conferir"
        # revisao 26/12: o cabecalho "nao e ordem" vale para V1-V7; os itens D (spec 017) vem num bloco proprio
        det_txt = [x["texto"] for x in novos if str(x.get("cod", "")).startswith("D")]
        conf_txt = [x["texto"] for x in novos if not str(x.get("cod", "")).startswith("D")]
        partes = []
        if det_txt:
            partes.append(CABECALHO_DETERIORACAO + "\n" + "\n".join(det_txt))
        if conf_txt:
            partes.append(CABECALHO_VIGIA + "\n" + "\n".join(conf_txt))
        if det_txt:
            mensagem = cab + "\n" + "\n\n".join(partes)
        else:
            mensagem = CABECALHO_VIGIA + "\n" + cab + "\n" + "\n".join(conf_txt)

    return {
        "gerado": agora_str,
        "itens": itens,
        "novos": novos,
        "mensagem": mensagem,
        "estado_novo": estado_novo,
        "deterioracao": {
            "ativos": {x["ticker"]: {k: x.get(k) for k in ("cod", "nivel", "sinal", "selo", "inicio", "ret", "retIndice", "rel", "indice", "texto")}
                       for x in det["itens"]},
            "tabela": det["tabela"],
        },
    }


def avaliar_deterioracao(*, carteira: dict, tetos: dict, dados_dir: Path, estado: dict, hoje: dt.date) -> dict:
    """Spec 017: le historico.js, novidades.js e alertas_regras.js (teseConfirmada) e roda deterioracao.py."""
    hist = alertas.ler_js_json(dados_dir / "historico.js", "FEHMIR_HIST", {}) or {}
    novidades = alertas.ler_js_json(dados_dir / "novidades.js", "FEHMIR_NOVIDADES", {}) or {}
    regras = alertas.ler_js_json(dados_dir / "alertas_regras.js", "FEHMIR_ALERTAS_REGRAS", {}) or {}
    tese = regras.get("teseConfirmada") if isinstance(regras, dict) else None
    return deterioracao.avaliar_carteira(
        carteira=carteira or {}, hist=hist, tetos=tetos or {}, novidades=novidades, estado=estado,
        hoje=hoje, eh_fii_teto=alertas._eh_fii_teto, tese_confirmada=tese if isinstance(tese, dict) else None,
    )


def _gravar_saidas(dados_js: Path, estado_path: Path, res: dict) -> None:
    payload_js = {"gerado": res["gerado"], "itens": res["itens"], "deterioracao": res.get("deterioracao") or {"ativos": {}, "tabela": []}}
    dados_js.write_text(
        "// Gerado por tools/vigia.py — não editar à mão\n"
        f"window.FEHMIR_VIGIA = {json.dumps(payload_js, ensure_ascii=False, indent=2)};\n",
        encoding="utf-8",
    )
    estado_path.write_text(
        json.dumps(res["estado_novo"], ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _notificar_falha_testes(caminho_log: Path) -> int:
    texto_log = caminho_log.read_text(encoding="utf-8", errors="ignore") if caminho_log.exists() else ""
    falhos: list[str] = []
    for linha in texto_log.splitlines():
        m = re.match(r"^FALHA\s+(.+?)\s+\(", linha.strip())
        if m:
            falhos.append(m.group(1).strip())
    sha = (os.environ.get("COMMIT_CURTO") or os.environ.get("GITHUB_SHA") or "local").strip()[:7] or "local"
    lista = ", ".join(falhos) if falhos else "ver log do GitHub Actions"
    msg = f"❌ Testes do painel falharam (commit {sha}): {lista}"

    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print(f"[aviso] TELEGRAM_BOT_TOKEN/TELEGRAM_CHAT_ID ausentes. Mensagem seria:\n{msg}")
        return 0
    alertas._enviar_com_tratamento(token, chat_id, msg, "OK: falha nos testes notificada no Telegram.")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Vigia de sanidade diario dos tetos e robos.")
    ap.add_argument("--simular", action="store_true", help="Imprime a mensagem sem enviar Telegram nem gravar arquivos.")
    ap.add_argument("--antes", type=Path, help="Arquivo tetos.js de ontem (padrao: foto do vigia_estado.json; sem foto, git show HEAD:dados/tetos.js).")
    ap.add_argument("--depois", type=Path, help="Arquivo tetos.js novo (padrao: dados/tetos.js).")
    ap.add_argument("--dados-dir", type=Path, default=alertas.DADOS, help="Diretorio com mercado.js, historico.js, etc.")
    ap.add_argument("--saida-js", type=Path, help="Caminho de saida do vigia.js.")
    ap.add_argument("--estado", type=Path, help="Caminho de saida do vigia_estado.json.")
    ap.add_argument("--hoje", type=str, help="Data de referencia YYYY-MM-DD (para testes).")
    ap.add_argument("--notificar-falha-testes", type=Path, metavar="LOG", help="Envia falha de testes do run_all.js ao Telegram.")
    args = ap.parse_args(argv)

    if args.notificar_falha_testes is not None:
        return _notificar_falha_testes(args.notificar_falha_testes)

    saida_js = args.saida_js or (args.dados_dir / "vigia.js")
    estado_path = args.estado or (args.dados_dir / "vigia_estado.json")
    antes_tup = _ler_tetos_arquivo(args.antes) if args.antes else (_ler_foto_estado(estado_path) or _ler_tetos_git_head())
    depois_path = args.depois or (args.dados_dir / "tetos.js")
    depois_tup = _ler_tetos_arquivo(depois_path)

    dt_hoje = dt.date.fromisoformat(args.hoje) if args.hoje else None

    res = avaliar_vigia(
        tetos_antes_tup=antes_tup,
        tetos_depois_tup=depois_tup,
        dados_dir=args.dados_dir,
        estado_path=estado_path,
        dt_hoje=dt_hoje,
        v6_ref_por_tetos=(args.depois is not None and args.hoje is None),
    )

    if args.simular:
        if res["mensagem"]:
            print(res["mensagem"])
        elif res["itens"]:
            fora = sum(1 for x in res["itens"] if not x.get("telegram"))
            print(f"Vigia: {len(res['itens'])} item(ns) no vigia.js ({fora} fora do Telegram por não serem da carteira nem virarem compra); nada novo para o Telegram hoje.")
        else:
            print("🔎 Vigia: tudo coerente (0 pontos para conferir).")
        return 0

    _gravar_saidas(saida_js, estado_path, res)

    if not res["mensagem"]:
        print(f"OK: vigia concluido sem novos pontos ({len(res['itens'])} no total).")
        return 0

    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        print("[aviso] TELEGRAM_BOT_TOKEN ou TELEGRAM_CHAT_ID ausentes; vigia.js gravado sem enviar Telegram.")
        return 0

    alertas._enviar_com_tratamento(token, chat_id, res["mensagem"], f"OK: vigia enviou {len(res['novos'])} ponto(s) no Telegram.")
    # O vigia nunca bloqueia a publicacao do analista.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
