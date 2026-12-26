"""
tools/fundamentos_cvm.py

Baixa demonstrações contábeis oficiais abertas da CVM (ITR e DFP),
processa balanços consolidados e DRE de forma dinâmica para apurar:
- Patrimônio Líquido atribuído aos controladores (BPP)
- Lucro Líquido 12M (DFP ano anterior + ITR YTD atual − ITR YTD ano anterior)
- Ações em circulação (Composição de Capital) com suporte estrito a UNITS
- VPA, LPA e ROE oficiais atualizados
- Checagem de sanidade obrigatória contra valor de mercado de referência

Saída: dados/fundamentos_cvm.js
"""

import csv
import datetime
import json
import os
from pathlib import Path
import sys
import unicodedata
import urllib.request
import zipfile

BASE_DIR = Path(__file__).resolve().parent.parent
MAPA_PATH = BASE_DIR / "tools" / "mapa_cnpj.json"
CACHE_DIR = BASE_DIR / "scratch" / "cvm_cache"
SAIDA = BASE_DIR / "dados" / "fundamentos_cvm.js"
MERCADO_PATH = BASE_DIR / "dados" / "mercado.js"
HISTORICO_PATH = BASE_DIR / "dados" / "historico.js"

UNITS = {
    "TAEE11": {"fator": 3, "ref_ticker": "TAEE4"},
    "SANB11": {"fator": 2, "ref_ticker": "SANB4"},
    "ENGI11": {"fator": 5, "ref_ticker": "ENGI4"},
    "SAPR11": {"fator": 5, "ref_ticker": "SAPR4"},
    "ALUP11": {"fator": 3, "ref_ticker": "ALUP4"},
    "KLBN11": {"fator": 5, "ref_ticker": "KLBN4"},
    "BPAC11": {"fator": 3, "ref_ticker": "BPAC3"},
    # BRBI11 = 1 ON + 2 PN (Anúncio de Início da oferta, 26/01/2022, e fato relevante à CVM).
    # Conferido no ITR 3T26: 200.546.184 ON + 114.440.928 PN = 314.987.112 ações ÷ 3 = 105,0 mi de units.
    "BRBI11": {"fator": 3, "ref_ticker": "BRBI4"},
    # IGTI11 = 1 ON + 2 PN (manual de procedimentos operacionais da B3 para as units da Iguatemi; RI ri.iguatemi.com.br).
    "IGTI11": {"fator": 3, "ref_ticker": "IGTI3"}
}


def norm(texto):
    if not texto:
        return ""
    return (
        unicodedata.normalize("NFKD", texto)
        .encode("ASCII", "ignore")
        .decode("ASCII")
        .upper()
        .strip()
    )


def baixar_zip_se_necessario(url, nome_arquivo):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    destino = CACHE_DIR / nome_arquivo
    if destino.exists() and destino.stat().st_size > 100_000:
        # O arquivo do ano corrente muda a cada trimestre: cache local vale no máximo 7 dias
        ano_corrente = str(datetime.datetime.now().year)
        idade_dias = (datetime.datetime.now().timestamp() - destino.stat().st_mtime) / 86400
        if not (ano_corrente in nome_arquivo and idade_dias > 7):
            return destino

    print(f"Baixando {url} -> {destino.name}...")
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp, open(destino, "wb") as f:
            f.write(resp.read())
        print(f"Download concluído: {destino.name} ({destino.stat().st_size / 1024 / 1024:.1f} MB)")
        return destino
    except Exception as e:
        print(f"Erro ao baixar {url}: {e}")
        return None


def ler_csv_zip(zip_obj, prefixo):
    for n in zip_obj.namelist():
        if prefixo in n:
            raw = zip_obj.read(n).decode("latin1")
            return list(csv.DictReader(raw.splitlines(), delimiter=";"))
    return []


def indexar_por_cnpj(linhas):
    idx = {}
    for r in linhas:
        cnpj = r.get("CNPJ_CIA")
        if not cnpj:
            continue
        if cnpj not in idx:
            idx[cnpj] = []
        idx[cnpj].append(r)
    return idx


def buscar_conta_periodo(tabela_rows, dt_ref, dti, dtf, codigo, contem):
    """Valor de uma conta de DRE/DVA no período [dti, dtf] (ITR/DFP), conferindo a descrição."""
    for r in tabela_rows:
        if r.get("DT_REFER") == dt_ref and r.get("ORDEM_EXERC") in ["ÚLTIMO", "ULTIMO"]                 and r.get("DT_INI_EXERC") == dti and r.get("DT_FIM_EXERC") == dtf                 and r.get("CD_CONTA") == codigo and contem in norm(r.get("DS_CONTA", "")):
            esc = 1000.0 if r.get("ESCALA_MOEDA") == "MIL" else 1.0
            return float(r.get("VL_CONTA") or 0) * esc
    return None


def conta_bp(linhas_dt, codigo, contem):
    """Valor de uma conta de balanço (BPA/BPP) já filtrada na data, conferindo a descrição."""
    for r in linhas_dt:
        if r.get("CD_CONTA") == codigo and contem in norm(r.get("DS_CONTA", "")):
            esc = 1000.0 if r.get("ESCALA_MOEDA") == "MIL" else 1.0
            return float(r.get("VL_CONTA") or 0) * esc
    return None


def ebitda_periodo(dre_rows, dva_rows, dt_ref, dti, dtf):
    """EBIT (DRE 3.05) + depreciação/amortização (DVA 7.04.01) no período; None se faltar conta."""
    ebit = buscar_conta_periodo(dre_rows, dt_ref, dti, dtf, "3.05", "ANTES DO RESULTADO FINANCEIRO")
    da = buscar_conta_periodo(dva_rows, dt_ref, dti, dtf, "7.04.01", "DEPRECIA")
    if ebit is None or da is None:
        return None
    return ebit + abs(da)  # a DVA traz a depreciação com sinal negativo (retenção)


def buscar_lucro(tabela_rows, dt_ref, dti, dtf):
    cand_ctrl = None
    cand_cons = None
    for r in tabela_rows:
        if r.get("DT_REFER") == dt_ref and r.get("ORDEM_EXERC") in ["ÚLTIMO", "ULTIMO"]:
            if r.get("DT_INI_EXERC") == dti and r.get("DT_FIM_EXERC") == dtf:
                esc = 1000.0 if r.get("ESCALA_MOEDA") == "MIL" else 1.0
                ds = norm(r.get("DS_CONTA", ""))
                cd = r.get("CD_CONTA", "")
                vl = float(r.get("VL_CONTA") or 0) * esc
                if "ANTES" in ds or "TRIBUTOS SOBRE" in ds:
                    continue
                if cd in ["3.11", "3.09", "3.13"] and ("LUCRO" in ds or "PREJUIZO" in ds or "CONSOLIDADO" in ds or "RESULTADO LIQUIDO" in ds):
                    cand_cons = vl
                elif ("ATRIBUIDO A SOCIOS DA EMPRESA CONTROLADORA" in ds or "CONTROLADOR" in ds or cd in ["3.11.01", "3.09.01", "3.13.01"]) and ("NAO CONTROLADOR" not in ds):
                    if vl != 0:
                        cand_ctrl = vl
                    elif cand_ctrl is None:
                        cand_ctrl = vl
    if cand_ctrl is not None and cand_ctrl != 0:
        return cand_ctrl
    if cand_cons is not None and cand_cons != 0:
        return cand_cons
    if cand_ctrl is not None:
        return cand_ctrl
    return cand_cons


def buscar_lair_e_ir(tabela_rows, dt_ref, dti, dtf):
    """Retorna (LAIR, IR/CSLL) da DRE oficial da CVM (padrão 3.07/3.08 ou seguradoras SUSEP 3.09/3.10)."""
    for cd_lair, cd_ir in (("3.07", "3.08"), ("3.09", "3.10")):
        lair = buscar_conta_periodo(tabela_rows, dt_ref, dti, dtf, cd_lair, "ANTES DOS TRIBUTOS")
        ir = buscar_conta_periodo(tabela_rows, dt_ref, dti, dtf, cd_ir, "IMPOSTO DE RENDA")
        if lair is not None:
            return lair, ir
    return None, None


def buscar_lucro_consolidado(tabela_rows, dt_ref, dti, dtf):
    """Retorna o lucro líquido consolidado (3.11 ou 3.13), antes da exclusão de não controladores."""
    for cd in ("3.11", "3.13"):
        val = buscar_conta_periodo(tabela_rows, dt_ref, dti, dtf, cd, "CONSOLIDADO")
        if val is not None:
            return val
    return buscar_lucro(tabela_rows, dt_ref, dti, dtf)


def roe_anual(cnpjs, ano_atual, saida_aliquota=None):
    """ROE anual (lucro do ano ÷ PL médio dos controladores no ano) e Lucro Líquido anual (controladores) dos 5 anos fechados, pelas DFPs da CVM.
    Devolve ({cnpj: {"2021": 23.4, ...}}, {cnpj: {"2020": 3601000000.0, ...}}).
    Quando saida_aliquota é passado, preenche também {cnpj: {"2023": 34.66, ...}} via LAIR/IR da DRE.
    O lucro vem de 6 DFPs (o payout próprio pareia o lucro de Y com o DPA pago em Y+1, ambos fechados);
    o ROE fica nos 5 anos de sempre (régua dos bancos)."""
    saida_roe = {c: {} for c in cnpjs}
    saida_lucro = {c: {} for c in cnpjs}
    for ano in range(ano_atual - 6, ano_atual):
        caminho = baixar_zip_se_necessario(
            f"https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/dfp_cia_aberta_{ano}.zip", f"dfp_{ano}.zip")
        if not caminho:
            continue
        z = zipfile.ZipFile(caminho)
        for demo in ("con", "ind"):
            dre = indexar_por_cnpj([r for r in ler_csv_zip(z, f"DRE_{demo}_{ano}") if r.get("CNPJ_CIA") in cnpjs])
            bpp = indexar_por_cnpj([r for r in ler_csv_zip(z, f"BPP_{demo}_{ano}") if r.get("CNPJ_CIA") in cnpjs])
            for cnpj in cnpjs:
                dt = f"{ano}-12-31"
                if str(ano) not in saida_lucro[cnpj] and cnpj in dre:
                    lucro = buscar_lucro(dre.get(cnpj, []), dt, f"{ano}-01-01", dt)
                    if lucro is not None:
                        saida_lucro[cnpj][str(ano)] = lucro
                if saida_aliquota is not None and str(ano) not in saida_aliquota.get(cnpj, {}) and cnpj in dre:
                    lair_a, ir_a = buscar_lair_e_ir(dre.get(cnpj, []), dt, f"{ano}-01-01", dt)
                    if lair_a is not None and lair_a > 0 and ir_a is not None:
                        aliq = max(0.0, min(60.0, (-ir_a / lair_a) * 100.0))
                        saida_aliquota.setdefault(cnpj, {})[str(ano)] = round(aliq, 2)

                if ano < ano_atual - 5 or str(ano) in saida_roe[cnpj] or cnpj not in bpp or cnpj not in dre:
                    continue
                # PL dos controladores no fim do ano (ÚLTIMO) e no fim do ano anterior (PENÚLTIMO): ROE sobre o PL médio
                pls = {}
                for r in bpp[cnpj]:
                    ordem = norm(r.get("ORDEM_EXERC", ""))
                    if r.get("DT_REFER") != dt or ordem not in ("ULTIMO", "PENULTIMO"):
                        continue
                    cd, ds = r.get("CD_CONTA", ""), norm(r.get("DS_CONTA", ""))
                    vl = float(r.get("VL_CONTA") or 0) * (1000.0 if r.get("ESCALA_MOEDA") == "MIL" else 1.0)
                    reg = pls.setdefault(ordem, {"pl": None, "nc": 0.0})
                    if cd in ("2.03", "2.07", "2.08", "2.09") and "PATRIMONIO LIQUIDO" in ds:
                        reg["pl"] = vl
                    elif cd.startswith(("2.03", "2.07", "2.08", "2.09")) and ("NAO CONTROLADOR" in ds or "NAO-CONTROLADOR" in ds):
                        reg["nc"] = vl
                def ctrl(reg):
                    if not reg or reg["pl"] is None:
                        return None
                    v = reg["pl"] - reg["nc"]
                    return v if v > 0 else reg["pl"]
                pl_fim, pl_ini = ctrl(pls.get("ULTIMO")), ctrl(pls.get("PENULTIMO"))
                if pl_fim is None:
                    continue
                pl_medio = (pl_fim + pl_ini) / 2 if pl_ini and pl_ini > 0 else pl_fim
                lucro = saida_lucro[cnpj].get(str(ano))
                if not lucro or pl_medio <= 0:
                    continue
                saida_roe[cnpj][str(ano)] = round(lucro / pl_medio * 100, 2)
    return saida_roe, saida_lucro


def _tickers_parciais(argv):
    """--tickers A,B: modo parcial (Rodada 59). Calcula só essas empresas e funde no arquivo atual,
    sem reescrever o meta inteiro (armadilha 42)."""
    for i, a in enumerate(argv):
        if a == "--tickers" and i + 1 < len(argv):
            return [t.strip().upper() for t in argv[i + 1].split(",") if t.strip()]
        if a.startswith("--tickers="):
            return [t.strip().upper() for t in a.split("=", 1)[1].split(",") if t.strip()]
    return None


def _ler_saida_atual():
    """Lê META, CLASSES e dados do fundamentos_cvm.js atual (para o modo parcial)."""
    if not SAIDA.exists():
        return None
    texto = SAIDA.read_text(encoding="utf-8")
    partes = {}
    for nome in ("FEHMIR_FUND_CVM_META", "FEHMIR_FUND_CVM_CLASSES", "FEHMIR_FUND_CVM"):
        marca = f"window.{nome} = "
        ini = texto.find(marca)
        if ini == -1:
            return None
        ini += len(marca)
        fim = texto.find(";\n", ini)
        if fim == -1:
            fim = texto.rfind(";")
        partes[nome] = json.loads(texto[ini:fim])
    return partes


def main():
    parciais = _tickers_parciais(sys.argv[1:])
    if not MAPA_PATH.exists():
        print(f"Erro: {MAPA_PATH} não encontrado.")
        return 1

    with open(MAPA_PATH, "r", encoding="utf-8") as f:
        mapa = json.load(f)

    # Carregar mercado.js para checagem de sanidade
    merc_dict = {}
    if MERCADO_PATH.exists():
        text_m = MERCADO_PATH.read_text(encoding="utf-8")
        idx_start = text_m.find("window.FEHMIR_MERCADO = ")
        if idx_start != -1:
            json_m = text_m[idx_start + len("window.FEHMIR_MERCADO = "):].strip()
            if json_m.endswith(";"):
                json_m = json_m[:-1].strip()
            try:
                merc_list = json.loads(json_m)
                merc_dict = {item["t"]: item for item in merc_list}
            except Exception:
                pass

    # Carregar historico.js para precos
    hist_dict = {}
    if HISTORICO_PATH.exists():
        text_h = HISTORICO_PATH.read_text(encoding="utf-8")
        idx_h = text_h.find("window.FEHMIR_HIST = ")
        if idx_h != -1:
            try:
                hist_dict = json.loads(text_h[idx_h + len("window.FEHMIR_HIST = "):text_h.rfind(";")].strip())
            except Exception:
                pass

    ano_atual = datetime.datetime.now().year  # 2026
    ano_ant = ano_atual - 1                   # 2025
    ano_ret = ano_atual - 2                   # 2024

    p_itr_atual = baixar_zip_se_necessario(f"https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/ITR/DADOS/itr_cia_aberta_{ano_atual}.zip", f"itr_{ano_atual}.zip")
    p_dfp_ant = baixar_zip_se_necessario(f"https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/dfp_cia_aberta_{ano_ant}.zip", f"dfp_{ano_ant}.zip")
    p_itr_ant = baixar_zip_se_necessario(f"https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/ITR/DADOS/itr_cia_aberta_{ano_ant}.zip", f"itr_{ano_ant}.zip")
    p_dfp_ret = baixar_zip_se_necessario(f"https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/dfp_cia_aberta_{ano_ret}.zip", f"dfp_{ano_ret}.zip")

    if not p_itr_atual or not p_dfp_ant or not p_itr_ant:
        print("Erro: não foi possível obter os arquivos ZIP da CVM.")
        return 1

    print("Carregando e indexando arquivos da CVM...")
    z_itr_atual = zipfile.ZipFile(p_itr_atual)
    z_dfp_ant = zipfile.ZipFile(p_dfp_ant)
    z_itr_ant = zipfile.ZipFile(p_itr_ant)
    z_dfp_ret = zipfile.ZipFile(p_dfp_ret) if p_dfp_ret else None

    # Composicao de Capital
    cap_linhas = ler_csv_zip(z_itr_atual, f"composicao_capital_{ano_atual}") + ler_csv_zip(z_itr_ant, f"composicao_capital_{ano_ant}")
    cap_idx = indexar_por_cnpj(cap_linhas)

    # BPP (Balanço Patrimonial Passivo)
    bpp_con_atual_idx = indexar_por_cnpj(ler_csv_zip(z_itr_atual, f"BPP_con_{ano_atual}"))
    bpp_ind_atual_idx = indexar_por_cnpj(ler_csv_zip(z_itr_atual, f"BPP_ind_{ano_atual}"))
    bpp_con_ant_idx = indexar_por_cnpj(ler_csv_zip(z_itr_ant, f"BPP_con_{ano_ant}"))
    bpp_ind_ant_idx = indexar_por_cnpj(ler_csv_zip(z_itr_ant, f"BPP_ind_{ano_ant}"))

    # DRE (Demonstração do Resultado do Exercício)
    dre_con_atual_idx = indexar_por_cnpj(ler_csv_zip(z_itr_atual, f"DRE_con_{ano_atual}"))
    dre_ind_atual_idx = indexar_por_cnpj(ler_csv_zip(z_itr_atual, f"DRE_ind_{ano_atual}"))
    dre_con_dfp_ant_idx = indexar_por_cnpj(ler_csv_zip(z_dfp_ant, f"DRE_con_{ano_ant}"))
    dre_ind_dfp_ant_idx = indexar_por_cnpj(ler_csv_zip(z_dfp_ant, f"DRE_ind_{ano_ant}"))
    dre_con_itr_ant_idx = indexar_por_cnpj(ler_csv_zip(z_itr_ant, f"DRE_con_{ano_ant}"))
    dre_ind_itr_ant_idx = indexar_por_cnpj(ler_csv_zip(z_itr_ant, f"DRE_ind_{ano_ant}"))
    dre_con_dfp_ret_idx = indexar_por_cnpj(ler_csv_zip(z_dfp_ret, f"DRE_con_{ano_ret}")) if z_dfp_ret else {}

    # Dívida líquida e EBITDA de 12 meses (spec 010, research R3): BPA, DVA
    bpa_con_atual_idx = indexar_por_cnpj(ler_csv_zip(z_itr_atual, f"BPA_con_{ano_atual}"))
    bpa_ind_atual_idx = indexar_por_cnpj(ler_csv_zip(z_itr_atual, f"BPA_ind_{ano_atual}"))
    dva_con_atual_idx = indexar_por_cnpj(ler_csv_zip(z_itr_atual, f"DVA_con_{ano_atual}"))
    dva_ind_atual_idx = indexar_por_cnpj(ler_csv_zip(z_itr_atual, f"DVA_ind_{ano_atual}"))
    dva_con_itr_ant_idx = indexar_por_cnpj(ler_csv_zip(z_itr_ant, f"DVA_con_{ano_ant}"))
    dva_ind_itr_ant_idx = indexar_por_cnpj(ler_csv_zip(z_itr_ant, f"DVA_ind_{ano_ant}"))
    dva_con_dfp_ant_idx = indexar_por_cnpj(ler_csv_zip(z_dfp_ant, f"DVA_con_{ano_ant}"))
    dva_ind_dfp_ant_idx = indexar_por_cnpj(ler_csv_zip(z_dfp_ant, f"DVA_ind_{ano_ant}"))

    dados = {}
    classes_map = {}
    falhas = []
    auditoria_sanidade = []
    sem_referencia = []
    ajustes_escala = []

    # Agrupar por CNPJ para evitar duplicação (Regra E): calcula 1 ticker canônico e mapeia classes em FEHMIR_FUND_CVM_CLASSES
    def _prioridade_ticker(tk):
        is_unit = 0 if tk in UNITS else 1
        tem_mc = 0 if (merc_dict.get(tk, {}).get("mc") or 0) > 0 else 1
        legado = 1 if tk == "TRPL4" else 0
        pref = 0 if tk.endswith("4") else (1 if tk.endswith("3") else 2)
        return (is_unit, tem_mc, legado, pref, tk)

    por_cnpj = {}
    for ticker, info in mapa.items():
        por_cnpj.setdefault(info["cnpj"], []).append((ticker, info))

    mapa_primario = {}
    for cnpj_k, pares in por_cnpj.items():
        pares_ord = sorted(pares, key=lambda kv: _prioridade_ticker(kv[0]))
        prim_t, prim_info = pares_ord[0]
        mapa_primario[prim_t] = prim_info
        div_unit = UNITS[prim_t]["fator"] if prim_t in UNITS else 1
        for sec_t, _ in pares_ord[1:]:
            classes_map[sec_t] = {"ref": prim_t, "div": div_unit}

    if parciais:
        cnpjs_parciais = {mapa[t]["cnpj"] for t in parciais if t in mapa}
        faltam = [t for t in parciais if t not in mapa]
        if faltam:
            print(f"Erro: {faltam} fora do mapa_cnpj.json.")
            return 1
        mapa_primario = {t: i for t, i in mapa_primario.items() if i["cnpj"] in cnpjs_parciais}
        classes_map = {t: c for t, c in classes_map.items() if c["ref"] in mapa_primario}
        print(f"Modo parcial: {sorted(mapa_primario)}")

    print(f"Processando {len(mapa_primario)} empresas únicas por CNPJ ({len(classes_map)} classes compartilhadas)...")

    for ticker, info in sorted(mapa_primario.items()):
        cnpj = info["cnpj"]
        rows_cap = cap_idx.get(cnpj, [])
        if not rows_cap:
            falhas.append({"t": ticker, "motivo": f"Sem ações em composicao_capital (CNPJ {cnpj})"})
            continue

        rows_cap_ordenadas = sorted(rows_cap, key=lambda r: r.get("DT_REFER", ""), reverse=True)
        r_cap_recente = rows_cap_ordenadas[0]

        h = hist_dict.get(ticker)
        if h and h.get("c"):
            ultimos_c = h["c"][-5:]
            preco_robo = sorted(ultimos_c)[len(ultimos_c) // 2]
        else:
            preco_robo = None

        mc_ref = merc_dict.get(ticker, {}).get("mc")
        if (not mc_ref or mc_ref == 0) and ticker in UNITS:
            ref_t = UNITS[ticker]["ref_ticker"]
            mc_ref = merc_dict.get(ref_t, {}).get("mc")
        if (not mc_ref or mc_ref == 0) and ticker == "TRPL4":
            mc_ref = merc_dict.get("ISAE4", {}).get("mc")

        tot = float(r_cap_recente.get("QT_ACAO_TOTAL_CAP_INTEGR") or 0)
        tes = float(r_cap_recente.get("QT_ACAO_TOTAL_TESOURO") or 0)

        # Regra genérica de escala contra o trimestre anterior:
        # Se as ações do trimestre mais recente forem ~10x ou ~1000x as do anterior (ou o inverso), usar o anterior
        if len(rows_cap_ordenadas) > 1:
            r_ant = rows_cap_ordenadas[1]
            tot_ant = float(r_ant.get("QT_ACAO_TOTAL_CAP_INTEGR") or 0)
            tes_ant = float(r_ant.get("QT_ACAO_TOTAL_TESOURO") or 0)
            # Desempate pelo antepenúltimo trimestre: se o recente concorda com ele, o errado é o anterior (LAVV3 2T26)
            recente_confirmado = False
            if len(rows_cap_ordenadas) > 2 and tot > 0:
                tot_ant2 = float(rows_cap_ordenadas[2].get("QT_ACAO_TOTAL_CAP_INTEGR") or 0)
                if tot_ant2 > 0 and 0.95 <= tot / tot_ant2 <= 1.05:
                    recente_confirmado = True
            if tot_ant > 0 and tot > 0 and not recente_confirmado:
                razao_tri = tot / tot_ant
                if 8.0 <= razao_tri <= 12.0:
                    ajustes_escala.append({"t": ticker, "motivo": f"Ações no tri recente ({tot:,.0f}) ~10x do anterior ({tot_ant:,.0f}); adotado trimestre anterior"})
                    tot, tes = tot_ant, tes_ant
                elif 0.08 <= razao_tri <= 0.12:
                    ajustes_escala.append({"t": ticker, "motivo": f"Ações no tri recente ({tot:,.0f}) ~0.1x do anterior ({tot_ant:,.0f}); adotado trimestre anterior"})
                    tot, tes = tot_ant, tes_ant
                elif 0.0008 <= razao_tri <= 0.0012:
                    ajustes_escala.append({"t": ticker, "motivo": f"Ações no tri recente ({tot:,.0f}) ~0.001x do anterior ({tot_ant:,.0f}); adotado trimestre anterior"})
                    tot, tes = tot_ant, tes_ant
                elif 800.0 <= razao_tri <= 1200.0:
                    ajustes_escala.append({"t": ticker, "motivo": f"Ações no tri recente ({tot:,.0f}) ~1000x do anterior ({tot_ant:,.0f}); adotado trimestre anterior"})
                    tot, tes = tot_ant, tes_ant

        # Regra genérica de capital reportado em milhares (empresas listadas com tot < 1.000.000 de ações no ITR)
        if tot < 1_000_000:
            tot *= 1000.0
            ajustes_escala.append({"t": ticker, "motivo": f"Capital social reportado em milhares ({tot/1000:,.0f} mil ações); normalizado para unidades"})

        circ = tot - tes

        # Ajuste de escala para milhares (ex: TAEE11 onde tot=1033497 e SANB11 onde tot=7498531)
        fator_unit = UNITS[ticker]["fator"] if ticker in UNITS else 1
        teste_impl = (preco_robo * (circ / fator_unit)) / 1e9 if preco_robo else None

        if mc_ref and mc_ref > 0 and teste_impl and teste_impl < mc_ref * 0.05:
            circ *= 1000.0
        elif circ < 50_000_000 and ticker in ["TAEE11", "SANB11", "ENGI11", "SAPR11", "ALUP11"]:
            circ *= 1000.0

        is_unit = ticker in UNITS
        if is_unit:
            acoes_para_calculo = circ / fator_unit
        else:
            acoes_para_calculo = circ

        # 1. BPP
        linhas_bpp = [r for r in bpp_con_atual_idx.get(cnpj, []) if r.get("ORDEM_EXERC") in ["ÚLTIMO", "ULTIMO"]]
        tipo_demo = "con"
        if not linhas_bpp:
            linhas_bpp = [r for r in bpp_ind_atual_idx.get(cnpj, []) if r.get("ORDEM_EXERC") in ["ÚLTIMO", "ULTIMO"]]
            tipo_demo = "ind"
        if not linhas_bpp:
            falhas.append({"t": ticker, "motivo": f"Sem registros BPP na CVM"})
            continue

        dts_bpp = sorted(list(set(r["DT_REFER"] for r in linhas_bpp)))
        dt_refer = dts_bpp[-1]
        linhas_bpp_dt = [r for r in linhas_bpp if r["DT_REFER"] == dt_refer]

        pl_consolidado = None
        pl_nao_ctrl = 0.0
        for r in linhas_bpp_dt:
            esc = 1000.0 if r.get("ESCALA_MOEDA") == "MIL" else 1.0
            cd = r.get("CD_CONTA", "")
            ds = norm(r.get("DS_CONTA", ""))
            vl = float(r.get("VL_CONTA") or 0) * esc
            if cd in ["2.03", "2.07", "2.08", "2.09"] and "PATRIMONIO LIQUIDO" in ds:
                pl_consolidado = vl
            elif cd.startswith(("2.03", "2.07", "2.08", "2.09")) and ("NAO CONTROLADOR" in ds or "NAO-CONTROLADOR" in ds):
                pl_nao_ctrl = vl

        pl_controladores = (pl_consolidado - pl_nao_ctrl) if pl_consolidado is not None else None
        if pl_controladores is None or pl_controladores <= 0:
            pl_controladores = pl_consolidado

        if pl_controladores is None or pl_controladores <= 0:
            falhas.append({"t": ticker, "motivo": f"PL inválido ({pl_controladores})"})
            continue

        # 2. DRE
        tab_dre_atual = dre_con_atual_idx.get(cnpj, []) if tipo_demo == "con" else dre_ind_atual_idx.get(cnpj, [])
        tab_dfp_ant = dre_con_dfp_ant_idx.get(cnpj, []) if tipo_demo == "con" else dre_ind_dfp_ant_idx.get(cnpj, [])
        tab_dre_ant = dre_con_itr_ant_idx.get(cnpj, []) if tipo_demo == "con" else dre_ind_itr_ant_idx.get(cnpj, [])

        dti_ytd = f"{ano_atual}-01-01"
        dtf_ytd = dt_refer
        dt_ant_ytd = f"{ano_ant}-{dt_refer[5:]}"
        dti_ant_ytd = f"{ano_ant}-01-01"
        dt_dfp_ant = f"{ano_ant}-12-31"

        l_ytd = buscar_lucro(tab_dre_atual, dt_refer, dti_ytd, dtf_ytd)
        l_dfp = buscar_lucro(tab_dfp_ant, dt_dfp_ant, dti_ant_ytd, dt_dfp_ant)
        l_ytd_ant = buscar_lucro(tab_dre_ant, dt_ant_ytd, dti_ant_ytd, dt_ant_ytd)

        if l_dfp is not None and l_ytd is not None and l_ytd_ant is not None:
            lucro12m = l_dfp + l_ytd - l_ytd_ant
        elif l_ytd is not None:
            mes_ref = int(dt_refer[5:7])
            lucro12m = (l_ytd / mes_ref) * 12
        else:
            lucro12m = None

        mes_ref = int(dt_refer[5:7])
        mes_ini_tri = mes_ref - 2
        tri_yoy = None
        if mes_ini_tri >= 1:
            dti_tri = f"{ano_atual}-{mes_ini_tri:02d}-01"
            dti_ant_tri = f"{ano_ant}-{mes_ini_tri:02d}-01"
            l_tri = buscar_lucro(tab_dre_atual, dt_refer, dti_tri, dt_refer)
            l_tri_ant = buscar_lucro(tab_dre_ant, dt_ant_ytd, dti_ant_tri, dt_ant_ytd)
            if l_tri is not None and l_tri_ant is not None and l_tri_ant > 0:
                tri_yoy = round(((l_tri - l_tri_ant) / l_tri_ant) * 100.0, 2)

        if lucro12m is None:
            falhas.append({"t": ticker, "motivo": f"Sem lucro na DRE para {dt_refer}"})
            continue

        # LAIR e IR/CSLL de 12 meses (para normalização de alíquota efetiva em seguradoras/empresas com diferido atípico)
        lair_ytd, ir_ytd = buscar_lair_e_ir(tab_dre_atual, dt_refer, dti_ytd, dtf_ytd)
        lair_dfp, ir_dfp = buscar_lair_e_ir(tab_dfp_ant, dt_dfp_ant, dti_ant_ytd, dt_dfp_ant)
        lair_ytd_ant, ir_ytd_ant = buscar_lair_e_ir(tab_dre_ant, dt_ant_ytd, dti_ant_ytd, dt_ant_ytd)
        lair12m = ir12m = aliquota12m = None
        if lair_dfp is not None and lair_ytd is not None and lair_ytd_ant is not None:
            lair12m = lair_dfp + lair_ytd - lair_ytd_ant
            if ir_dfp is not None and ir_ytd is not None and ir_ytd_ant is not None:
                ir12m = ir_dfp + ir_ytd - ir_ytd_ant
        elif lair_ytd is not None:
            mes_ref = int(dt_refer[5:7])
            lair12m = (lair_ytd / mes_ref) * 12
            if ir_ytd is not None:
                ir12m = (ir_ytd / mes_ref) * 12
        if lair12m is not None and lair12m > 0 and ir12m is not None:
            aliquota12m = round(max(0.0, min(60.0, (-ir12m / lair12m) * 100.0)), 2)

        lc_ytd = buscar_lucro_consolidado(tab_dre_atual, dt_refer, dti_ytd, dtf_ytd)
        lc_dfp = buscar_lucro_consolidado(tab_dfp_ant, dt_dfp_ant, dti_ant_ytd, dt_dfp_ant)
        lc_ytd_ant = buscar_lucro_consolidado(tab_dre_ant, dt_ant_ytd, dti_ant_ytd, dt_ant_ytd)
        lucro12m_cons = None
        if lc_dfp is not None and lc_ytd is not None and lc_ytd_ant is not None:
            lucro12m_cons = lc_dfp + lc_ytd - lc_ytd_ant
        elif lc_ytd is not None:
            mes_ref = int(dt_refer[5:7])
            lucro12m_cons = (lc_ytd / mes_ref) * 12

        # Dívida líquida (último balanço) e EBITDA de 12 meses
        divida_liquida = ebitda12m = dl_ebitda = None
        bpa_idx = bpa_con_atual_idx if tipo_demo == "con" else bpa_ind_atual_idx
        linhas_bpa_dt = [r for r in bpa_idx.get(cnpj, []) if r.get("ORDEM_EXERC") in ["ÚLTIMO", "ULTIMO"] and r.get("DT_REFER") == dt_refer]
        emp_cp = conta_bp(linhas_bpp_dt, "2.01.04", "EMPRESTIMOS")
        emp_lp = conta_bp(linhas_bpp_dt, "2.02.01", "EMPRESTIMOS")
        caixa = conta_bp(linhas_bpa_dt, "1.01.01", "CAIXA")
        aplic = conta_bp(linhas_bpa_dt, "1.01.02", "APLICAC")
        if emp_cp is not None and emp_lp is not None and caixa is not None:
            divida_liquida = emp_cp + emp_lp - caixa - (aplic or 0.0)
        if tipo_demo == "con":
            dva_at, dva_itr_ant, dva_dfp = dva_con_atual_idx, dva_con_itr_ant_idx, dva_con_dfp_ant_idx
        else:
            dva_at, dva_itr_ant, dva_dfp = dva_ind_atual_idx, dva_ind_itr_ant_idx, dva_ind_dfp_ant_idx
        e_ytd = ebitda_periodo(tab_dre_atual, dva_at.get(cnpj, []), dt_refer, dti_ytd, dtf_ytd)
        e_dfp = ebitda_periodo(tab_dfp_ant, dva_dfp.get(cnpj, []), dt_dfp_ant, dti_ant_ytd, dt_dfp_ant)
        e_ytd_ant = ebitda_periodo(tab_dre_ant, dva_itr_ant.get(cnpj, []), dt_ant_ytd, dti_ant_ytd, dt_ant_ytd)
        if e_ytd is not None and e_dfp is not None and e_ytd_ant is not None:
            ebitda12m = e_dfp + e_ytd - e_ytd_ant
        if divida_liquida is not None and ebitda12m is not None and ebitda12m > 0:
            dl_ebitda = divida_liquida / ebitda12m

        vpa = pl_controladores / acoes_para_calculo
        lpa = lucro12m / acoes_para_calculo
        roe = (lucro12m / pl_controladores * 100) if pl_controladores > 0 else None

        # CHECAGEM DE SANIDADE OBRIGATORIA
        mkt_cap_impl = (preco_robo * acoes_para_calculo) / 1e9 if preco_robo else None
        diff_sanidade = None
        if mkt_cap_impl and mc_ref and mc_ref > 0:
            razao = mkt_cap_impl / mc_ref
            diff_sanidade = (razao - 1.0) * 100
            if abs(diff_sanidade) > 20.0:
                falhas.append({
                    "t": ticker,
                    "motivo": f"Valor de mercado implícito R$ {mkt_cap_impl:.2f} bi diverge {diff_sanidade:+.1f}% do mercado de referência R$ {mc_ref:.2f} bi (razão {razao:.2f}x)"
                })
                continue
            auditoria_sanidade.append({
                "t": ticker,
                "impl": round(mkt_cap_impl, 2),
                "ref": round(mc_ref, 2),
                "diff_pct": round(diff_sanidade, 1),
                "unit": is_unit
            })
        else:
            sem_referencia.append(ticker)

        tri_num = int(dt_refer[5:7]) // 3
        ref_label = f"{tri_num}T{dt_refer[2:4]}"

        dados[ticker] = {
            "lpa": round(lpa, 2),
            "vpa": round(vpa, 2),
            "roe": round(roe, 2),
            "pl_liquido": round(pl_controladores, 0),
            "lucro12m": round(lucro12m, 0),
            "lucro12mCons": round(lucro12m_cons, 0) if lucro12m_cons is not None else None,
            "lair12m": round(lair12m, 0) if lair12m is not None else None,
            "aliquota12m": aliquota12m,
            "acoes": int(acoes_para_calculo),
            "ref": ref_label,
            "demo": tipo_demo,
            "fonte": f"ITR/DFP CVM ({ref_label})",
            "dividaLiquida": round(divida_liquida, 0) if divida_liquida is not None else None,
            "ebitda12m": round(ebitda12m, 0) if ebitda12m is not None else None,
            "dlEbitda": round(dl_ebitda, 2) if dl_ebitda is not None else None
        }
        if tri_yoy is not None:
            dados[ticker]["triYoY"] = tri_yoy

    # ROE anual, Lucro anual e alíquota efetiva anual dos exercícios fechados
    hist_aliq = {info["cnpj"]: {} for info in mapa_primario.values()}
    hist_roe, hist_lucro = roe_anual({info["cnpj"] for info in mapa_primario.values()}, ano_atual, saida_aliquota=hist_aliq)
    for ticker, info in mapa_primario.items():
        if ticker in dados:
            cnpj = info["cnpj"]
            if hist_roe.get(cnpj):
                dados[ticker]["roeAnual"] = hist_roe[cnpj]
            if hist_lucro.get(cnpj):
                dados[ticker]["lucroAnual"] = hist_lucro[cnpj]
                acoes = dados[ticker].get("acoes")
                if acoes and acoes > 0:
                    dados[ticker]["lpaAnual"] = {
                        ano: round(lucro / acoes, 4)
                        for ano, lucro in hist_lucro[cnpj].items()
                    }
            aliqs_cnpj = hist_aliq.get(cnpj) or {}
            anos3 = [str(y) for y in range(ano_atual - 3, ano_atual) if str(y) in aliqs_cnpj]
            if anos3:
                dados[ticker]["aliquotaAnual"] = {y: aliqs_cnpj[y] for y in anos3}
            if len(anos3) >= 2:
                al_med3 = round(sum(aliqs_cnpj[y] for y in anos3) / len(anos3), 2)
                dados[ticker]["aliquotaMedia3a"] = al_med3
                lair12 = dados[ticker].get("lair12m")
                acoes = dados[ticker].get("acoes")
                ll12 = dados[ticker].get("lucro12m") or 0
                ll12_c = dados[ticker].get("lucro12mCons") or 0
                if lair12 and lair12 > 0 and acoes and acoes > 0:
                    ratio_ctrl = (ll12 / ll12_c) if (ll12_c > 0 and ll12 > 0 and ll12_c >= ll12) else 1.0
                    ll_norm = lair12 * (1.0 - al_med3 / 100.0) * ratio_ctrl
                    dados[ticker]["lucro12mNorm"] = round(ll_norm, 0)
                    dados[ticker]["lpaNorm"] = round(ll_norm / acoes, 2)

    meta = {
        "gerado": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "fonte": f"CVM Dados Abertos (ITR/DFP consolidado/individual {ano_atual}/{ano_ant})",
        "total_ativos": len(dados),
        "classes_compartilhadas": len(classes_map),
        "ok": len(dados),
        "falhas": falhas,
        "sanidade_auditada": len(auditoria_sanidade),
        "sem_referencia": sorted(list(set(sem_referencia))),
        "ajustes_escala": ajustes_escala
    }

    if parciais:
        atual = _ler_saida_atual()
        if atual is None:
            print("Erro: modo parcial precisa do dados/fundamentos_cvm.js atual.")
            return 1
        meta_atual = atual["FEHMIR_FUND_CVM_META"]
        dados_full = atual["FEHMIR_FUND_CVM"]
        classes_full = atual["FEHMIR_FUND_CVM_CLASSES"]
        for t in mapa_primario:
            dados_full.pop(t, None)
        dados_full.update(dados)
        classes_full.update(classes_map)
        # O meta do arquivo continua o da última execução completa; o parcial fica registrado à parte.
        meta_atual["total_ativos"] = len(dados_full)
        meta_atual["ok"] = len(dados_full)
        meta_atual["classes_compartilhadas"] = len(classes_full)
        meta_atual.setdefault("parcial", []).append({
            "tickers": sorted(mapa_primario),
            "em": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "ok": sorted(dados),
            "falhas": falhas,
            "sem_referencia": sorted(set(sem_referencia)),
            "ajustes_escala": ajustes_escala,
        })
        meta, dados, classes_map = meta_atual, dict(sorted(dados_full.items())), classes_full

    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    conteudo = (
        "/* Gerado por tools/fundamentos_cvm.py — não editar à mão. */\n"
        "window.FEHMIR_FUND_CVM_META = " + json.dumps(meta, indent=2, ensure_ascii=False) + ";\n"
        "window.FEHMIR_FUND_CVM_CLASSES = " + json.dumps(dict(sorted(classes_map.items())), indent=2, ensure_ascii=False) + ";\n"
        "window.FEHMIR_FUND_CVM = " + json.dumps(dados, indent=2, ensure_ascii=False) + ";\n"
    )
    SAIDA.write_text(conteudo, encoding="utf-8")
    print(f"\nOK: {len(dados)} ativos salvos (+{len(classes_map)} classes via CNPJ) em {SAIDA}. Falhas: {len(falhas)}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
