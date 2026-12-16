"""Fehmir · robô mensal de resultado/rendimento de FIIs via Dados Abertos da CVM.

Baixa os informes mensal (`inf_mensal_fii_AAAA.zip`) e trimestral (`inf_trimestral_fii_AAAA.zip`)
da CVM para os FIIs da carteira e do radar (`dados/tetos.js`), mesclando por `(ticker, mes)` em
`dados/fii_resultado.js` sem jamais sobrescrever registros com `conferido: true`.

Conforme pesquisa em `specs/011-robo-recorrente-fii/research.md`, os informes abertos da CVM
não separam o resultado recorrente gerencial nem a reserva acumulada por cota (`Rendimentos_Distribuir`
no ativo/passivo é o dividendo declarado a pagar do mês). Portanto, seguindo a Constituição IV,
o robô grava apenas o que a fonte fornece com segurança (`pago`, `resultadoTotal` trimestral/3
quando disponível e `reserva: null`), mantendo `recorrente: null` e
`motivo: "CVM não separa não recorrente — conferir relatório"`.

Uso:
  python tools/fii_resultado.py [--cache-dir <pasta>] [--saida <arquivo.js>]
"""
import argparse
import csv
import datetime
import io
import json
import pathlib
import re
import sys
import urllib.error
import urllib.request
import zipfile

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

RAIZ = pathlib.Path(__file__).resolve().parent.parent
SAIDA_PADRAO = RAIZ / "dados" / "fii_resultado.js"
TETOS_PATH = RAIZ / "dados" / "tetos.js"
PAINEL_PATH = RAIZ / "painel-barsi.html"
NOVIDADES_PATH = RAIZ / "tools" / "novidades.py"
HIST_PATH = RAIZ / "dados" / "historico.js"

BASE_CVM_MENSAL = "https://dados.cvm.gov.br/dados/FII/DOC/INF_MENSAL/DADOS/inf_mensal_fii_{ano}.zip"
BASE_CVM_TRIMESTRAL = "https://dados.cvm.gov.br/dados/FII/DOC/INF_TRIMESTRAL/DADOS/inf_trimestral_fii_{ano}.zip"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Fehmir/1.0"}

MOTIVO_CVM = "CVM não separa não recorrente — conferir relatório"

# Mapeamentos oficiais adicionais verificados em fonte primária quando o ISIN histórico difere do ticker atual
CNPJS_OFICIAIS_ALIASES = {
    # Patria Malls FII (antigo MALL11, ISIN BRMALLCTF007 em inf_mensal_fii_geral_2026.csv; Fundos.NET id 1390466)
    "PMLL11": "26.499.833/0001-32",
    # Mapeamentos CVM confirmados em inf_mensal_fii_geral (Rodada 47)
    "BPML11": "33.046.142/0001-49",
    "FATN11": "30.567.216/0001-02",
    "ITRI11": "52.270.671/0001-76",
    "MCRE11": "36.655.973/0001-06",
}


def _js_obj_para_json(txt: str) -> str:
    """Converte literal de objeto/array JS (chaves sem aspas fora de strings) em JSON válido."""
    out = []
    i = 0
    n = len(txt)
    while i < n:
        ch = txt[i]
        if ch == '"':
            j = i + 1
            while j < n:
                if txt[j] == "\\" and j + 1 < n:
                    j += 2
                    continue
                if txt[j] == '"':
                    j += 1
                    break
                j += 1
            out.append(txt[i:j])
            i = j
        elif ch == "/" and i + 1 < n and txt[i + 1] == "*":
            fim = txt.find("*/", i + 2)
            i = (fim + 2) if fim != -1 else n
        elif ch == "/" and i + 1 < n and txt[i + 1] == "/":
            fim = txt.find("\n", i + 2)
            i = (fim + 1) if fim != -1 else n
        elif ch in "{," or ch.isspace():
            out.append(ch)
            i += 1
        elif ch.isalpha() or ch == "_":
            m = re.match(r"([A-Za-z_][A-Za-z0-9_]*)\s*:", txt[i:])
            if m and (not out or out[-1] in "{,\n " or out[-1].endswith(("{", ",", "\n", " "))):
                # Verifica se o último token não-espaço antes era '{' ou ','
                k = len(out) - 1
                prev = ""
                while k >= 0:
                    s = out[k].strip()
                    if s:
                        prev = s[-1]
                        break
                    k -= 1
                if prev in ("{", ","):
                    out.append(f'"{m.group(1)}":')
                    i += len(m.group(0))
                    continue
            out.append(ch)
            i += 1
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def extrair_bloco_js(texto: str, var_nome: str):
    """Extrai o objeto atribuído a `window.<var_nome> = {...};` de um arquivo dados/*.js."""
    m = re.search(rf"window\.{re.escape(var_nome)}\s*=\s*", texto)
    if not m:
        return None
    idx = m.end()
    while idx < len(texto) and texto[idx].isspace():
        idx += 1
    if idx >= len(texto) or texto[idx] != "{":
        return None
    depth = 0
    i = idx
    n = len(texto)
    while i < n:
        ch = texto[i]
        if ch == '"':
            i += 1
            while i < n:
                if texto[i] == "\\" and i + 1 < n:
                    i += 2
                    continue
                if texto[i] == '"':
                    i += 1
                    break
                i += 1
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                bloco = texto[idx : i + 1]
                try:
                    return json.loads(bloco)
                except json.JSONDecodeError:
                    return json.loads(_js_obj_para_json(bloco))
        i += 1
    return None


def ler_existente(caminho: pathlib.Path):
    """Lê `FEHMIR_FII_RESULTADO` e `FEHMIR_FII_CONCENTRACAO` de dados/fii_resultado.js existente."""
    if not caminho.exists():
        return {}, {}
    txt = caminho.read_text(encoding="utf-8", errors="replace")
    res = extrair_bloco_js(txt, "FEHMIR_FII_RESULTADO") or {}
    conc = extrair_bloco_js(txt, "FEHMIR_FII_CONCENTRACAO") or {}
    return res, conc


def carregar_fiis_alvo():
    """Retorna lista ordenada de tickers de FIIs da carteira/radar e seu tipo ('papel'|'tijolo'|None)."""
    sub_map = {}
    if PAINEL_PATH.exists():
        p_txt = PAINEL_PATH.read_text(encoding="utf-8", errors="replace")
        m_sub = re.search(r"const FII_SUB_TICKER\s*=\s*\{(.*?)\};", p_txt, re.S)
        if m_sub:
            sub_map = dict(re.findall(r"([A-Z0-9]+)\s*:\s*\"([^\"]+)\"", m_sub.group(1)))

    tetos = {}
    carteira = {}
    if TETOS_PATH.exists():
        t_txt = TETOS_PATH.read_text(encoding="utf-8", errors="replace")
        tetos = extrair_bloco_js(t_txt, "FEHMIR_TETOS") or {}
        carteira = extrair_bloco_js(t_txt, "FEHMIR_CARTEIRA") or {}

    fiis = {}
    candidatos = sorted(set(tetos.keys()) | set(sub_map.keys()) | {k for k in carteira.keys() if re.fullmatch(r"[A-Z]{4}11", k)})
    for tk in candidatos:
        info = tetos.get(tk) or {}
        setor = str(info.get("setor") or "")
        sub_id = sub_map.get(tk)
        eh_fii = (
            bool(sub_id)
            or ("fii" in setor.lower())
            or ("fiagro" in setor.lower())
            or ("recebíveis" in setor.lower())
            or ("recebiveis" in setor.lower())
        )
        if not eh_fii:
            continue
        if sub_id in ("papel", "fiagro", "fof") or re.search(r"papel|receb[ií]veis|cri|fiagro|fof|infra", setor, re.I):
            tipo = "papel"
        elif sub_id in ("logistica", "shopping", "lajes", "hibrido", "terras", "dev") or re.search(
            r"tijolo|log[ií]st|shopping|laje|h[ií]brid|renda urbana|terras|desenvolv", setor, re.I
        ):
            tipo = "tijolo"
        else:
            tipo = None
        fiis[tk] = tipo
    return fiis


def carregar_cnpjs_projeto():
    """Lê o mapa oficial Ticker -> CNPJ existente em tools/novidades.py + aliases verificados."""
    mapa = dict(CNPJS_OFICIAIS_ALIASES)
    if NOVIDADES_PATH.exists():
        txt = NOVIDADES_PATH.read_text(encoding="utf-8", errors="replace")
        for tk, cnpj in re.findall(r'"([A-Z]{4}\d{2})":\s*"(\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2})"', txt):
            mapa.setdefault(tk, cnpj)
    return mapa


def carregar_proventos_historico(hist_path: pathlib.Path = HIST_PATH) -> dict:
    """Agrega os eventos `ev` de `dados/historico.js` por `(ticker, AAAA-MM)`."""
    if not hist_path.exists():
        return {}
    txt = hist_path.read_text(encoding="utf-8", errors="replace")
    hist = extrair_bloco_js(txt, "FEHMIR_HIST") or {}
    por_ticker = {}
    for tk, info in hist.items():
        if not isinstance(info, dict):
            continue
        evs = info.get("ev") or []
        por_mes = {}
        for item in evs:
            if not isinstance(item, (list, tuple)) or len(item) < 2:
                continue
            dt = str(item[0] or "").strip()
            if len(dt) < 7 or dt[4] != "-":
                continue
            try:
                val = float(item[1])
            except (TypeError, ValueError):
                continue
            mes = dt[:7]
            por_mes[mes] = round(por_mes.get(mes, 0.0) + val, 4)
        if por_mes:
            por_ticker[str(tk).upper()] = por_mes
    return por_ticker


def _mes_anterior(mes_aaaa_mm: str) -> str:
    ano, m = int(mes_aaaa_mm[:4]), int(mes_aaaa_mm[5:7])
    return f"{ano - 1}-12" if m == 1 else f"{ano}-{m - 1:02d}"


def _mes_seguinte(mes_aaaa_mm: str) -> str:
    ano, m = int(mes_aaaa_mm[:4]), int(mes_aaaa_mm[5:7])
    return f"{ano + 1}-01" if m == 12 else f"{ano}-{m + 1:02d}"


def _baixar_zip(url: str, cache_dir: pathlib.Path | None, nome: str) -> bytes | None:
    if cache_dir is not None:
        cache_dir.mkdir(parents=True, exist_ok=True)
        arq = cache_dir / nome
        if arq.exists() and arq.stat().st_size > 0:
            return arq.read_bytes()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
            dados = r.read()
        if cache_dir is not None and dados:
            (cache_dir / nome).write_bytes(dados)
        return dados
    except urllib.error.HTTPError as ex:
        if ex.code == 404:
            return None
        raise


def _ler_csv_zip(zip_bytes: bytes, prefixo_csv: str):
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        alvo = next((n for n in z.namelist() if n.startswith(prefixo_csv) and n.endswith(".csv")), None)
        if not alvo:
            return []
        with z.open(alvo) as f:
            txt = io.TextIOWrapper(f, encoding="latin-1", errors="replace")
            return list(csv.DictReader(txt, delimiter=";"))


def _num(val) -> float | None:
    if val is None:
        return None
    s = str(val).strip()
    if not s:
        return None
    try:
        v = float(s)
        return v if v == v else None
    except ValueError:
        return None


def _maior_versao(linhas):
    """Retorna {(cnpj, data_ref): row} escolhendo a maior Versao."""
    melhores = {}
    for r in linhas:
        cnpj = (r.get("CNPJ_Fundo_Classe") or "").strip()
        dt = (r.get("Data_Referencia") or "").strip()
        if not cnpj or not dt:
            continue
        ver = int(_num(r.get("Versao")) or 1)
        chave = (cnpj, dt)
        ant = melhores.get(chave)
        if ant is None or ver >= int(_num(ant.get("Versao")) or 1):
            melhores[chave] = r
    return melhores


def _trimestre_de_mes(mes_aaaa_mm: str) -> str:
    ano, m = mes_aaaa_mm.split("-")
    mi = int(m)
    if mi <= 3:
        return f"{ano}-03-31"
    if mi <= 6:
        return f"{ano}-06-30"
    if mi <= 9:
        return f"{ano}-09-30"
    return f"{ano}-12-31"


def resolver_cnpjs_cvm(fiis_alvo: dict, cnpjs_proj: dict, linhas_geral_por_ano: dict):
    """Resolve CNPJ oficial para cada FII via cadastro do projeto + ISIN CVM sem ambiguidade."""
    # Construir mapa ISIN prefixo (ex.: BRHGBSCTF000 -> HGBS) -> CNPJs por ano (priorizando ano mais recente)
    cnpjs_fii = {}
    sem_cnpj = []
    anos_desc = sorted(linhas_geral_por_ano.keys(), reverse=True)

    isin_por_ano = {}
    for ano in anos_desc:
        mapa_ano = {}
        for r in linhas_geral_por_ano[ano]:
            isin = (r.get("Codigo_ISIN") or "").strip().upper()
            cnpj = (r.get("CNPJ_Fundo_Classe") or "").strip()
            if len(isin) >= 6 and isin.startswith("BR") and cnpj:
                pref = isin[2:6]
                mapa_ano.setdefault(pref, set()).add(cnpj)
        isin_por_ano[ano] = mapa_ano

    for tk in sorted(fiis_alvo.keys()):
        if tk in cnpjs_proj:
            cnpjs_fii[tk] = cnpjs_proj[tk]
            continue
        pref = tk[:4]
        resolvido = None
        for ano in anos_desc:
            cands = isin_por_ano.get(ano, {}).get(pref, set())
            if len(cands) == 1:
                resolvido = next(iter(cands))
                break
            elif len(cands) > 1:
                # Ambiguidade no ano corrente: não chutar
                resolvido = None
                break
        if resolvido:
            cnpjs_fii[tk] = resolvido
        else:
            sem_cnpj.append(tk)
    return cnpjs_fii, sem_cnpj


def coletar_dados_cvm(anos: list[int], cache_dir: pathlib.Path | None = None):
    """Baixa os ZIPs mensais e trimestrais dos anos informados e retorna dicionários indexados."""
    geral_por_ano = {}
    mensal_geral = {}
    mensal_comp = {}
    mensal_ap = {}
    tri_res = {}

    for ano in anos:
        z_m = _baixar_zip(BASE_CVM_MENSAL.format(ano=ano), cache_dir, f"inf_mensal_fii_{ano}.zip")
        if z_m:
            g_rows = _ler_csv_zip(z_m, "inf_mensal_fii_geral_")
            geral_por_ano[ano] = g_rows
            mensal_geral.update(_maior_versao(g_rows))
            mensal_comp.update(_maior_versao(_ler_csv_zip(z_m, "inf_mensal_fii_complemento_")))
            mensal_ap.update(_maior_versao(_ler_csv_zip(z_m, "inf_mensal_fii_ativo_passivo_")))

        z_t = _baixar_zip(BASE_CVM_TRIMESTRAL.format(ano=ano), cache_dir, f"inf_trimestral_fii_{ano}.zip")
        if z_t:
            t_rows = _ler_csv_zip(z_t, "inf_trimestral_fii_resultado_contabil_financeiro_")
            tri_res.update(_maior_versao(t_rows))

    if not mensal_comp:
        raise RuntimeError("Nenhum dado mensal válido pôde ser baixado/lido da CVM.")

    return geral_por_ano, mensal_geral, mensal_comp, mensal_ap, tri_res


def construir_registros_ticker(
    cnpj: str,
    tipo_fii: str | None,
    datas_por_cnpj: dict,
    mensal_geral: dict,
    mensal_comp: dict,
    mensal_ap: dict,
    tri_res: dict,
    meses_janela: int = 12,
    ev_por_mes_tk: dict | None = None,
):
    """Monta até `meses_janela` registros mensais mais recentes da CVM + proventos reais (`historico.js`)."""
    datas = sorted(datas_por_cnpj.get(cnpj, []))[-meses_janela:]
    ev_meses = ev_por_mes_tk or {}
    registros = []
    for dt in datas:
        mes = dt[:7]
        c_row = mensal_comp.get((cnpj, dt), {})
        a_row = mensal_ap.get((cnpj, dt), {})
        g_row = mensal_geral.get((cnpj, dt), {})

        cotas = _num(c_row.get("Cotas_Emitidas")) or _num(g_row.get("Quantidade_Cotas_Emitidas"))
        if not cotas or cotas <= 0:
            continue

        rend_dist = _num(a_row.get("Rendimentos_Distribuir"))
        vpa = _num(c_row.get("Valor_Patrimonial_Cotas"))
        dy = _num(c_row.get("Percentual_Dividend_Yield_Mes"))

        rend_dist_cvm = None
        if rend_dist is not None and rend_dist > 0:
            rend_dist_cvm = round(rend_dist / cotas, 4)
        elif vpa is not None and vpa > 0 and dy is not None and dy >= 0:
            rend_dist_cvm = round(vpa * dy, 4)
        elif rend_dist == 0.0 and dy == 0.0:
            rend_dist_cvm = 0.0

        if mes in ev_meses:
            pago = ev_meses[mes]
            motivo = MOTIVO_CVM
            fonte = "proventos (historico.js)"
        elif ev_meses and _mes_anterior(mes) in ev_meses and _mes_seguinte(mes) in ev_meses:
            pago = 0.0
            motivo = "sem provento no mês"
            fonte = "proventos (historico.js)"
        else:
            pago = None
            motivo = MOTIVO_CVM
            fonte = f"CVM informe mensal {mes}"

        tri_dt = _trimestre_de_mes(mes)
        t_row = tri_res.get((cnpj, tri_dt))
        res_total = None
        if t_row:
            res_fin = _num(t_row.get("Resultado_Trimestral_Liquido_Financeiro"))
            if res_fin is not None:
                res_total = round(res_fin / 3.0 / cotas, 4)

        reg = {
            "mes": mes,
            "tipo": tipo_fii,
            "reserva": None,
            "pago": pago,
            "recorrente": None,
            "naoRecorrente": None,
            "resultadoTotal": res_total,
            "rendDistribuirCvm": rend_dist_cvm,
            "motivo": motivo,
            "fonte": fonte,
            "conferido": False,
        }
        registros.append(reg)
    return registros


def mesclar_resultados(existente: dict, novos_por_ticker: dict):
    """Mescla por `(ticker, mes)` preservando integralmente todos os registros `conferido: true`."""
    combinado = {}
    conferidos_preservados = 0
    novos_inseridos = 0

    todos_tickers = list(existente.keys()) + [tk for tk in novos_por_ticker.keys() if tk not in existente]
    for tk in todos_tickers:
        antigos = existente.get(tk) or []
        novos = novos_por_ticker.get(tk) or []
        por_mes = {}

        # Primeiro carrega os novos da CVM
        for reg in novos:
            por_mes[reg["mes"]] = reg

        # Depois aplica os existentes:
        # - conferido: true NUNCA é sobrescrito
        # - conferido: false com recorrente numérico (ex.: vídeo anterior) é mantido se CVM não separa
        for reg in antigos:
            mes = reg.get("mes")
            if not mes:
                continue
            if reg.get("conferido") is True:
                por_mes[mes] = reg
                conferidos_preservados += 1
            elif reg.get("recorrente") is not None and not str(reg.get("fonte") or "").startswith(("CVM", "proventos (historico.js)")):
                por_mes[mes] = reg

        for mes, reg in por_mes.items():
            if str(reg.get("fonte") or "").startswith(("CVM", "proventos (historico.js)")):
                novos_inseridos += 1

        if por_mes:
            combinado[tk] = [por_mes[m] for m in sorted(por_mes.keys())]

    return combinado, conferidos_preservados, novos_inseridos


def _formatar_js(meta: dict, resultados: dict, concentracao: dict) -> str:
    linhas = [
        "/* Resultado recorrente e reserva dos FIIs — atualizado por tools/fii_resultado.py + conferências manuais.",
        "   Por mês e por cota: pago = rendimento distribuído/declarado; recorrente = receita recorrente líquida por cota (null quando CVM não separa);",
        "   naoRecorrente = não recorrente por cota; tipo = \"papel\" | \"tijolo\" | null; reserva = R$/cota acumulada (null = não informado);",
        "   Registros com conferido: true NUNCA são sobrescritos pelo robô da CVM. */",
        "window.FEHMIR_FII_RESULTADO_META = " + json.dumps(meta, ensure_ascii=False) + ";",
        "window.FEHMIR_FII_RESULTADO = {",
    ]
    tickers = list(resultados.keys())
    for idx_t, tk in enumerate(tickers):
        sep_t = "," if idx_t < len(tickers) - 1 else ""
        linhas.append(f'  "{tk}": [')
        itens = resultados[tk]
        for idx_m, item in enumerate(itens):
            sep_m = "," if idx_m < len(itens) - 1 else ""
            linhas.append("    " + json.dumps(item, ensure_ascii=False) + sep_m)
        linhas.append(f"  ]{sep_t}")
    linhas.append("};")
    linhas.append("")
    linhas.append("/* Spec 019 (US2, T012) — Concentração máxima por devedor/grupo em FIIs de papel (% do PL). */")
    linhas.append("window.FEHMIR_FII_CONCENTRACAO = " + json.dumps(concentracao, ensure_ascii=False, indent=2) + ";")
    return "\n".join(linhas) + "\n"


def executar(
    saida: pathlib.Path = SAIDA_PADRAO,
    cache_dir: pathlib.Path | None = None,
    anos: list[int] | None = None,
    hist_path: pathlib.Path = HIST_PATH,
):
    existente, concentracao = ler_existente(saida)
    fiis_alvo = carregar_fiis_alvo()
    cnpjs_proj = carregar_cnpjs_projeto()
    ev_por_ticker = carregar_proventos_historico(hist_path)

    if anos is None:
        ano_ref = datetime.date.today().year
        anos = [ano_ref - 1, ano_ref]

    geral_por_ano, mensal_geral, mensal_comp, mensal_ap, tri_res = coletar_dados_cvm(anos, cache_dir=cache_dir)
    cnpjs_fii, sem_cnpj = resolver_cnpjs_cvm(fiis_alvo, cnpjs_proj, geral_por_ano)

    datas_por_cnpj = {}
    for cnpj, dt in mensal_comp.keys():
        datas_por_cnpj.setdefault(cnpj, []).append(dt)

    novos_por_ticker = {}
    for tk, cnpj in sorted(cnpjs_fii.items()):
        regs = construir_registros_ticker(
            cnpj,
            fiis_alvo.get(tk),
            datas_por_cnpj,
            mensal_geral,
            mensal_comp,
            mensal_ap,
            tri_res,
            meses_janela=12,
            ev_por_mes_tk=ev_por_ticker.get(tk),
        )
        if regs:
            novos_por_ticker[tk] = regs

    if not novos_por_ticker:
        raise RuntimeError("Coleta CVM não produziu registros para nenhum FII mapeado; arquivo mantido.")

    combinado, conf_preservados, novos_cvm = mesclar_resultados(existente, novos_por_ticker)
    meta = {
        "gerado": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "fonte": "CVM dados abertos (inf_mensal_fii + inf_trimestral_fii)",
        "total_fiis": len(combinado),
        "com_cnpj": len(cnpjs_fii),
        "sem_cnpj": sorted(sem_cnpj),
        "conferidos_preservados": conf_preservados,
        "meses_cvm": novos_cvm,
    }
    conteudo = _formatar_js(meta, combinado, concentracao)
    saida.write_text(conteudo, encoding="utf-8")
    return meta


def main():
    p = argparse.ArgumentParser(description="Atualiza dados/fii_resultado.js a partir da CVM.")
    p.add_argument("--cache-dir", type=pathlib.Path, default=None, help="Pasta para cache local dos ZIPs da CVM")
    p.add_argument("--saida", type=pathlib.Path, default=SAIDA_PADRAO, help="Arquivo JS de saída")
    args = p.parse_args()
    try:
        meta = executar(saida=args.saida, cache_dir=args.cache_dir)
    except Exception as ex:
        print(f"ERRO ao atualizar fii_resultado.js (arquivo anterior mantido): {ex}", file=sys.stderr)
        return 1
    print(
        f"OK: {meta['total_fiis']} FIIs em {args.saida} | com_cnpj={meta['com_cnpj']} | "
        f"conferidos_preservados={meta['conferidos_preservados']} | meses_cvm={meta['meses_cvm']}"
    )
    print(f"sem CNPJ ({len(meta['sem_cnpj'])}): {', '.join(meta['sem_cnpj']) or 'nenhum'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
