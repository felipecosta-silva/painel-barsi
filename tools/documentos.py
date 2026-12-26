"""Fehmir · Radar diário de documentos oficiais (spec 013).

Três comandos:
  coletar  Consulta o Fundos.NET (FIIs/Fiagros) e a CVM (IPE, ITR, DFP) para a carteira + radar prioritário,
           filtra os tipos aprovados e grava dados/documentos.js (só id, data, tipo, título curto, link e
           `analisado`). Roda no GitHub (workflow do histórico), todo dia útil.
  fila     Lê dados/documentos.js e acrescenta as linhas novas em estudos/documentos/FILA.md (privado).
           Roda no PC (tools/transcricao/rodar_radar.cmd).
  marcar   Lê os [x] da fila e grava `analisado` em dados/documentos.js (a fila manda).

Regras: nenhum conteúdo de terceiros vai para dados/ (só metadados e link); falha de uma fonte não apaga nada;
data de referência injetável (--hoje); sem chave no código (Telegram só por variável de ambiente).
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "tools"))

from alertas import FERIADOS_B3, FERIADOS_FIXOS_B3, enviar_telegram, ler_js_json  # noqa: E402

DADOS = RAIZ / "dados"
SAIDA = DADOS / "documentos.js"
FILA = RAIZ / "estudos" / "documentos" / "FILA.md"
CONSENSO_DIR = RAIZ / "estudos" / "carteiras_youtubers"
MAPA_CNPJ_JSON = RAIZ / "tools" / "mapa_cnpj.json"

JANELA_DIAS = 10          # janela normal (dias corridos a partir de --hoje)
JANELA_PRIMEIRA = 90      # primeira carga (sem dados/documentos.js)
GUARDAR_DIAS = 365        # itens mais velhos que isso saem de dados/documentos.js
TITULO_MAX = 160
TICKER_RE = re.compile(r"^[A-Z]{4}\d{1,2}$")

TIPOS = {
    "relatorio_gerencial": "Relatório Gerencial",
    "fato_relevante": "Fato Relevante",
    "comunicado": "Comunicado",
    "aviso_rendimento": "Aviso de rendimento",
    "itr": "ITR",
    "dfp": "DFP",
    "release": "Release",
    "aviso_acionistas": "Aviso aos acionistas",
}
CAMPOS_PUBLICOS = ("id", "data", "tipo", "titulo", "url", "analisado")

UA_FNET = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json, text/javascript, */*; q=0.01",
    "Referer": "https://fnet.bmfbovespa.com.br/fnet/publico/abrirGerenciadorDocumentosCVM",
}
UA_CVM = {"User-Agent": "Fehmir/1.0"}
URL_FNET = "https://fnet.bmfbovespa.com.br/fnet/publico/pesquisarGerenciadorDocumentosDados"
URL_FNET_DOC = "https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id={id}"
URL_IPE = "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_{ano}.zip"
URL_ITR = "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/ITR/DADOS/itr_cia_aberta_{ano}.zip"
URL_DFP = "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/dfp_cia_aberta_{ano}.zip"
URL_FII_MENSAL = "https://dados.cvm.gov.br/dados/FII/DOC/INF_MENSAL/DADOS/inf_mensal_fii_{ano}.zip"


class FonteFalhou(Exception):
    pass


# ----------------------------------------------------------------------------- datas

def hoje_brt() -> dt.date:
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).date()


def eh_dia_util(d: dt.date) -> bool:
    return d.weekday() < 5 and d.isoformat() not in FERIADOS_B3 and d.strftime("%m-%d") not in FERIADOS_FIXOS_B3


def _data_br_para_iso(txt: str) -> str | None:
    m = re.search(r"(\d{2})/(\d{2})/(\d{4})", txt or "")
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else None


def _iso_para_br(iso: str) -> str:
    try:
        a, m, d = iso[:10].split("-")
        return f"{d}/{m}/{a}"
    except Exception:
        return iso or ""


def _titulo_curto(txt: str) -> str:
    t = re.sub(r"\s+", " ", str(txt or "")).strip().replace("||", "; ").replace(" · ", " - ")
    return t if len(t) <= TITULO_MAX else t[: TITULO_MAX - 1].rstrip() + "…"


# ----------------------------------------------------------------------------- lista de ativos

def _tickers_br(itens) -> list[str]:
    return sorted({str(t).upper().strip() for t in itens if TICKER_RE.match(str(t).upper().strip())})


def carteira_br(dados_dir: Path = DADOS) -> list[str]:
    cart = ler_js_json(dados_dir / "tetos.js", "FEHMIR_CARTEIRA", {}) or {}
    return _tickers_br(k for k, v in cart.items() if isinstance(v, (int, float)) and v > 0)


def _tickers_consenso(consenso_dir: Path = CONSENSO_DIR) -> tuple[list[str], str | None]:
    """Tickers da primeira coluna da tabela do CONSENSO_*.md mais recente (privado; só existe no PC)."""
    arqs = sorted(consenso_dir.glob("CONSENSO_*.md")) if consenso_dir.exists() else []
    if not arqs:
        return [], None
    achados = set()
    for linha in arqs[-1].read_text(encoding="utf-8", errors="ignore").splitlines():
        if not linha.startswith("|") or linha.startswith("|---") or "Ativo" in linha.split("|")[1]:
            continue
        cel = linha.split("|")[1]
        for raiz, num, extras in re.findall(r"([A-Z]{4})(\d{1,2})((?:/\d{1,2})*)", cel):
            achados.add(raiz + num)
            for e in [x for x in extras.split("/") if x]:
                achados.add(raiz + e)
    return _tickers_br(achados), arqs[-1].name


def ativos_varridos(dados_dir: Path = DADOS, consenso_dir: Path = CONSENSO_DIR) -> dict:
    """Carteira (posições abertas) ∪ radar prioritário (regras/ordensDia/vigiar + consenso das carteiras de referência)."""
    cart = carteira_br(dados_dir)
    regras = ler_js_json(dados_dir / "alertas_regras.js", "FEHMIR_ALERTAS_REGRAS", {}) or {}
    radar = set(regras.get("vigiar") or [])
    radar |= {r.get("ticker") for r in (regras.get("regras") or []) if isinstance(r, dict)}
    radar |= {o.get("ticker") for o in (regras.get("ordensDia") or []) if isinstance(o, dict)}
    cons, arq_cons = _tickers_consenso(consenso_dir)
    radar |= set(cons)
    radar_br = [t for t in _tickers_br(x for x in radar if x) if t not in cart]
    fontes = ["carteira (dados/tetos.js)", "alertas_regras.js (regras, ordensDia, vigiar)"]
    fontes.append(f"consenso ({arq_cons})" if arq_cons else "consenso: arquivo privado ausente nesta máquina")
    return {"carteira": cart, "radar": radar_br, "todos": sorted(set(cart) | set(radar_br)), "fontes": fontes}


# ----------------------------------------------------------------------------- mapa ticker → CNPJ

def _mapa_novidades() -> dict:
    p = RAIZ / "tools" / "novidades.py"
    if not p.exists():
        return {}
    txt = p.read_text(encoding="utf-8", errors="ignore")
    ini = txt.find("MAPA_CNPJ = {")
    fim = txt.find("}", ini)
    return dict(re.findall(r'"([A-Z]{4}\d{1,2})":\s*"(\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2})"', txt[ini:fim]))


def _aliases_fii() -> dict:
    try:
        import fii_resultado  # noqa: WPS433
        return dict(getattr(fii_resultado, "CNPJS_OFICIAIS_ALIASES", {}) or {})
    except Exception:
        return {}


def classificar(tickers: list[str], cnpjs_cache: dict | None = None) -> tuple[dict, dict, list[str]]:
    """Devolve ({ticker: cnpj} de companhias, {ticker: cnpj} de FIIs/Fiagros, [tickers de FII sem CNPJ]).

    Companhia: está em tools/mapa_cnpj.json (CVM) ou compartilha a raiz com um ticker dele (KLBN11 ↔ KLBN4)
    ou está no MAPA_CNPJ de novidades.py sem final 11. FII: final 11 fora disso; CNPJ do alias verificado de
    fii_resultado.py, do MAPA_CNPJ de novidades.py ou do cache resolvido na CVM (ISIN). Nada é inventado.
    """
    try:
        mapa_cia = {k: v["cnpj"] for k, v in json.loads(MAPA_CNPJ_JSON.read_text(encoding="utf-8")).items() if v.get("cnpj")}
    except Exception:
        mapa_cia = {}
    nov = _mapa_novidades()
    raiz_cia = {}
    for tk, cnpj in mapa_cia.items():
        raiz_cia.setdefault(tk[:4], cnpj)
    fii_conhecidos = dict(nov)
    fii_conhecidos.update(_aliases_fii())
    fii_conhecidos.update(cnpjs_cache or {})
    cias, fiis, sem = {}, {}, []
    for tk in tickers:
        if tk in mapa_cia:
            cias[tk] = mapa_cia[tk]
        elif tk[:4] in raiz_cia:
            cias[tk] = raiz_cia[tk[:4]]
        elif tk in nov and not tk.endswith("11"):
            cias[tk] = nov[tk]
        elif tk.endswith("11") or tk.endswith("12") or tk.endswith("13"):
            if tk in fii_conhecidos:
                fiis[tk] = fii_conhecidos[tk]
            else:
                sem.append(tk)
        else:
            sem.append(tk)
    return cias, fiis, sem


def resolver_fiis_cvm(tickers: list[str], hoje: dt.date) -> dict:
    """CNPJ de FII pelo prefixo do ISIN no informe mensal da CVM (mesma regra de fii_resultado.py: só sem ambiguidade)."""
    if not tickers:
        return {}
    import fii_resultado  # noqa: WPS433
    geral = {}
    for ano in (hoje.year, hoje.year - 1):
        z = fii_resultado._baixar_zip(URL_FII_MENSAL.format(ano=ano), None, f"inf_mensal_fii_{ano}.zip")
        if z:
            geral[ano] = fii_resultado._ler_csv_zip(z, "inf_mensal_fii_geral_")
    achados, _ = fii_resultado.resolver_cnpjs_cvm({t: {} for t in tickers}, {}, geral)
    return achados


# ----------------------------------------------------------------------------- fontes

def _abrir(url: str, headers: dict, timeout: int) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=timeout) as r:
        return r.read()


def buscar_fnet(cnpj: str, inicio: dt.date, hoje: dt.date, fixture: Path | None = None) -> list[dict]:
    """Registros brutos do Fundos.NET para o CNPJ na janela (3 tentativas de 25 s). Levanta FonteFalhou."""
    if fixture is not None:
        arq = fixture / f"fnet_{re.sub(r'[^0-9]', '', cnpj)}.json"
        if not arq.exists():
            return []
        txt = arq.read_text(encoding="utf-8")
        if txt.strip() == "ERRO":
            raise FonteFalhou("erro simulado (fixture)")
        return json.loads(txt).get("data", [])
    params = {
        "d": "1", "s": "0", "l": "100", "cnpjFundo": cnpj, "idCategoriaDocumento": "0", "idTipoDocumento": "0",
        "situacao": "A", "dataInicial": inicio.strftime("%d/%m/%Y"), "dataFinal": hoje.strftime("%d/%m/%Y"),
        "_": str(int(time.time() * 1000)),
    }
    url = f"{URL_FNET}?{urllib.parse.urlencode(params)}"
    ult = None
    for tentativa in range(3):
        try:
            return json.loads(_abrir(url, UA_FNET, 25).decode("utf-8", errors="replace")).get("data", [])
        except Exception as ex:  # noqa: BLE001
            ult = ex
            if tentativa < 2:
                time.sleep(2)
    raise FonteFalhou(str(ult))


def classificar_fnet(rec: dict, aceita_rendimento: bool) -> str | None:
    cat = (rec.get("categoriaDocumento") or "").strip().lower()
    tipo = (rec.get("tipoDocumento") or "").strip().lower()
    if "relat" in cat and "gerencial" in tipo:
        return "relatorio_gerencial"
    if cat.startswith("fato relevante"):
        return "fato_relevante"
    if "comunicado ao mercado" in cat or "comunicado ao mercado" in tipo:
        return "comunicado"
    if "aviso aos cotistas" in cat and "rendimento" in tipo:
        return "aviso_rendimento" if aceita_rendimento else None
    return None


def docs_fnet(tickers: list[str], cnpj: str, recs: list[dict], inicio: dt.date, hoje: dt.date, aceita_rendimento: bool) -> list[dict]:
    out = []
    for rec in recs:
        tipo = classificar_fnet(rec, aceita_rendimento)
        if not tipo:
            continue
        data = _data_br_para_iso(rec.get("dataEntrega") or "")
        if not data or not (inicio.isoformat() <= data <= hoje.isoformat()):
            continue
        base = (rec.get("tipoDocumento") or "").strip() or (rec.get("categoriaDocumento") or "").strip()
        ref = (rec.get("dataReferencia") or "").strip()
        titulo = f"{base} (ref. {ref})" if ref else base
        out.append({
            "id": f"fnet_{rec.get('id')}", "tickers": list(tickers), "data": data, "tipo": tipo,
            "titulo": _titulo_curto(titulo), "url": URL_FNET_DOC.format(id=rec.get("id")), "fonte": "Fundos.NET",
        })
    return out


def _linhas_csv_cvm(url: str, prefixo: str, fixture: Path | None, nome_fixture: str) -> list[dict]:
    if fixture is not None:
        arq = fixture / nome_fixture
        if not arq.exists():
            return []
        txt = arq.read_text(encoding="utf-8")
        if txt.strip() == "ERRO":
            raise FonteFalhou("erro simulado (fixture)")
        return list(csv.DictReader(io.StringIO(txt), delimiter=";"))
    ult = None
    for tentativa in range(3):
        try:
            conteudo = _abrir(url, UA_CVM, 120)
            break
        except urllib.error.HTTPError as ex:
            if ex.code == 404:
                return []
            ult = ex
        except Exception as ex:  # noqa: BLE001
            ult = ex
        if tentativa < 2:
            time.sleep(3)
    else:
        raise FonteFalhou(str(ult))
    with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
        alvo = next((n for n in z.namelist() if n == f"{prefixo}.csv"), None) or \
            next((n for n in z.namelist() if n.startswith(prefixo) and n.endswith(".csv")), None)
        if not alvo:
            return []
        with z.open(alvo) as f:
            return list(csv.DictReader(io.TextIOWrapper(f, encoding="latin-1", errors="replace"), delimiter=";"))


def classificar_ipe(row: dict) -> str | None:
    cat = (row.get("Categoria") or "").strip().lower()
    tipo = (row.get("Tipo") or "").strip().lower()
    if cat == "fato relevante":
        return "fato_relevante"
    if cat == "aviso aos acionistas":
        return "aviso_acionistas"
    if cat.startswith("dados econ") and "press" in tipo:
        return "release"
    return None


def docs_ipe(rows: list[dict], cnpj_tickers: dict, inicio: dt.date, hoje: dt.date) -> list[dict]:
    out = []
    for row in rows:
        tks = cnpj_tickers.get((row.get("CNPJ_Companhia") or "").strip())
        if not tks:
            continue
        tipo = classificar_ipe(row)
        if not tipo:
            continue
        data = (row.get("Data_Entrega") or "")[:10]
        if not (inicio.isoformat() <= data <= hoje.isoformat()):
            continue
        link = (row.get("Link_Download") or "").strip()
        proto = (row.get("Protocolo_Entrega") or "").strip()
        if not proto:
            m = re.search(r"numProtocolo=(\d+)", link)
            proto = m.group(1) if m else ""
        if not proto:
            continue
        titulo = (row.get("Assunto") or "").strip() or (row.get("Tipo") or "").strip() or (row.get("Categoria") or "").strip()
        reap = (row.get("Tipo_Apresentacao") or "").upper().startswith("RE") or (row.get("Versao") or "1").strip() not in ("", "1")
        if reap:
            titulo += " (reapresentação)"
        out.append({"id": f"cvm_{proto}", "tickers": sorted(tks), "data": data, "tipo": tipo,
                    "titulo": _titulo_curto(titulo), "url": link, "fonte": "CVM"})
    return out


def docs_itr_dfp(rows: list[dict], cnpj_tickers: dict, inicio: dt.date, hoje: dt.date) -> list[dict]:
    out = []
    for row in rows:
        tks = cnpj_tickers.get((row.get("CNPJ_CIA") or "").strip())
        if not tks:
            continue
        categ = (row.get("CATEG_DOC") or "").strip().upper()
        if categ not in ("ITR", "DFP"):
            continue
        data = (row.get("DT_RECEB") or "")[:10]
        if not (inicio.isoformat() <= data <= hoje.isoformat()):
            continue
        id_doc = (row.get("ID_DOC") or "").strip()
        if not id_doc:
            continue
        titulo = f"{categ} (ref. {_iso_para_br(row.get('DT_REFER') or '')})"
        if (row.get("VERSAO") or "1").strip() not in ("", "1"):
            titulo += " (reapresentação)"
        out.append({"id": f"cvm_{categ.lower()}_{id_doc}", "tickers": sorted(tks), "data": data, "tipo": categ.lower(),
                    "titulo": _titulo_curto(titulo), "url": (row.get("LINK_DOC") or "").strip(), "fonte": "CVM"})
    return out


# ----------------------------------------------------------------------------- dados/documentos.js

def ler_documentos(caminho: Path = SAIDA) -> tuple[dict, dict]:
    docs = ler_js_json(caminho, "FEHMIR_DOCUMENTOS", None)
    meta = ler_js_json(caminho, "FEHMIR_DOCUMENTOS_META", None)
    return (docs if isinstance(docs, dict) else {}), (meta if isinstance(meta, dict) else {})


def _indice(docs_por_ticker: dict) -> dict:
    """{id: {campos públicos..., tickers: set}} a partir de {TICKER: [itens]}."""
    idx = {}
    for tk, itens in docs_por_ticker.items():
        for it in itens or []:
            if not isinstance(it, dict) or not it.get("id"):
                continue
            cur = idx.setdefault(it["id"], {k: it.get(k) for k in CAMPOS_PUBLICOS})
            cur.setdefault("tickers", set()).add(tk)
            if it.get("analisado"):
                cur["analisado"] = True
    return idx


def _por_ticker(idx: dict) -> dict:
    out = {}
    for it in idx.values():
        pub = {k: it.get(k) for k in CAMPOS_PUBLICOS}
        pub["analisado"] = bool(pub.get("analisado"))
        for tk in sorted(it.get("tickers") or []):
            out.setdefault(tk, []).append(dict(pub))
    for tk in out:
        out[tk].sort(key=lambda x: (x.get("data") or "", x.get("id") or ""), reverse=True)
    return dict(sorted(out.items()))


def mesclar(existente: dict, novos: list[dict], hoje: dt.date) -> tuple[dict, list[dict]]:
    """Merge por id (fonte+id), preservando `analisado: true`; devolve (docs_por_ticker, itens realmente novos)."""
    idx = _indice(existente)
    realmente_novos = []
    for d in novos:
        cur = idx.get(d["id"])
        if cur:
            cur["tickers"] |= set(d["tickers"])
            continue
        titulo = d["titulo"]
        if "(reapresentação)" not in titulo:
            for outro in idx.values():
                if outro.get("tipo") == d["tipo"] and outro.get("titulo") == titulo and (outro.get("tickers") or set()) & set(d["tickers"]):
                    titulo = _titulo_curto(titulo + " (reapresentação)")
                    break
        item = {"id": d["id"], "data": d["data"], "tipo": d["tipo"], "titulo": titulo, "url": d["url"],
                "analisado": False, "tickers": set(d["tickers"])}
        idx[d["id"]] = item
        realmente_novos.append(dict(item, tickers=sorted(item["tickers"]), fonte=d.get("fonte")))
    corte = (hoje - dt.timedelta(days=GUARDAR_DIAS)).isoformat()
    idx = {k: v for k, v in idx.items() if (v.get("data") or "") >= corte}
    return _por_ticker(idx), realmente_novos


def gravar_documentos(docs: dict, meta: dict, caminho: Path = SAIDA) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    txt = (
        "// Gerado por tools/documentos.py (spec 013). Só metadados públicos: id, data de entrega, tipo, título curto,\n"
        "// link da fonte oficial (Fundos.NET/CVM) e `analisado` (espelho da fila privada). Nada de conteúdo de terceiros.\n"
        f"window.FEHMIR_DOCUMENTOS = {json.dumps(docs, ensure_ascii=False, indent=1)};\n"
        f"window.FEHMIR_DOCUMENTOS_META = {json.dumps(meta, ensure_ascii=False, indent=1)};\n"
    )
    caminho.write_text(txt, encoding="utf-8")


# ----------------------------------------------------------------------------- coletar

def coletar(hoje: dt.date, fixture: Path | None = None, saida: Path = SAIDA, dados_dir: Path = DADOS,
            consenso_dir: Path = CONSENSO_DIR, forcar: bool = False, telegram: bool = True) -> dict:
    if not forcar and not eh_dia_util(hoje):
        print(f"{hoje.isoformat()} não é dia útil na B3 (fim de semana ou feriado): nada a fazer.")
        return {"pulado": True}
    existia = saida.exists()
    existente, meta_ant = ler_documentos(saida)
    janela = JANELA_DIAS if existia else JANELA_PRIMEIRA
    inicio = hoje - dt.timedelta(days=janela)
    lista = ativos_varridos(dados_dir, consenso_dir)
    cache_cnpj = dict((meta_ant.get("cnpjs_cvm") or {}))
    cias, fiis, sem = classificar(lista["todos"], cache_cnpj)
    falhas = []
    if sem and fixture is None:
        try:
            achados = resolver_fiis_cvm(sem, hoje)
        except Exception as ex:  # noqa: BLE001
            achados = {}
            falhas.append(f"CVM informe mensal FII (CNPJ por ISIN): {ex}")
        for tk, cnpj in achados.items():
            fiis[tk] = cnpj
            cache_cnpj[tk] = cnpj
        sem = [t for t in sem if t not in achados]
    carteira = set(lista["carteira"])

    novos_brutos = []
    # FIIs / Fiagros: um pedido por CNPJ (vários tickers do mesmo fundo viram uma linha só)
    por_cnpj_fii = {}
    for tk, cnpj in fiis.items():
        por_cnpj_fii.setdefault(cnpj, []).append(tk)
    for cnpj, tks in sorted(por_cnpj_fii.items()):
        try:
            recs = buscar_fnet(cnpj, inicio, hoje, fixture)
        except FonteFalhou as ex:
            falhas.append(f"Fundos.NET {'/'.join(sorted(tks))}: {ex}")
            continue
        novos_brutos += docs_fnet(sorted(tks), cnpj, recs, inicio, hoje, aceita_rendimento=bool(set(tks) & carteira))

    # Ações: IPE (fato relevante, aviso aos acionistas, release) + ITR/DFP
    cnpj_tickers = {}
    for tk, cnpj in cias.items():
        cnpj_tickers.setdefault(cnpj, set()).add(tk)
    if cnpj_tickers:
        for ano in sorted({inicio.year, hoje.year}):
            try:
                rows = _linhas_csv_cvm(URL_IPE.format(ano=ano), f"ipe_cia_aberta_{ano}", fixture, f"ipe_{ano}.csv")
                novos_brutos += docs_ipe(rows, cnpj_tickers, inicio, hoje)
            except FonteFalhou as ex:
                falhas.append(f"CVM IPE {ano}: {ex}")
        for rotulo, url, anos in (
            ("ITR", URL_ITR, sorted({inicio.year, hoje.year})),
            ("DFP", URL_DFP, sorted({inicio.year - 1, hoje.year - 1})),
        ):
            for ano in anos:
                pref = f"{rotulo.lower()}_cia_aberta_{ano}"
                try:
                    rows = _linhas_csv_cvm(url.format(ano=ano), pref, fixture, f"{rotulo.lower()}_{ano}.csv")
                    novos_brutos += docs_itr_dfp(rows, cnpj_tickers, inicio, hoje)
                except FonteFalhou as ex:
                    falhas.append(f"CVM {rotulo} {ano}: {ex}")

    docs, novos = mesclar(existente, novos_brutos, hoje)
    por_tipo = {}
    for n in novos:
        por_tipo[n["tipo"]] = por_tipo.get(n["tipo"], 0) + 1
    meta = {
        "gerado": dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).strftime("%Y-%m-%d %H:%M"),
        "hoje_ref": hoje.isoformat(),
        "janela_dias": janela,
        "ativos_varridos": len(cias) + len(fiis),
        "novos": len(novos),
        "novos_por_tipo": por_tipo,
        "sem_cnpj": sorted(sem),
        "falhas": falhas,
        "radar_fontes": lista["fontes"],
        "cnpjs_cvm": dict(sorted(cache_cnpj.items())),
    }
    gravar_documentos(docs, meta, saida)

    print(f"Radar de documentos · referência {_iso_para_br(hoje.isoformat())} · janela {janela} dias")
    print(f"Ativos varridos: {meta['ativos_varridos']} ({len(fiis)} FIIs/Fiagros, {len(cias)} ações) · fontes do radar: {'; '.join(lista['fontes'])}")
    print(f"{len(novos)} documentos novos" + (": " + ", ".join(f"{TIPOS.get(k, k)} {v}" for k, v in sorted(por_tipo.items())) if por_tipo else ""))
    for n in novos:
        print(f"  + {_iso_para_br(n['data'])} · {', '.join(n['tickers'])} · {TIPOS.get(n['tipo'], n['tipo'])} · {n['titulo']} · {n['id']}")
    print(f"Sem CNPJ: {', '.join(sem) if sem else 'nenhum'}")
    print(f"Falhas: {'; '.join(falhas) if falhas else 'nenhuma'}")

    # Telegram: só fato relevante novo de ativo da carteira, e nunca na primeira carga nem com fixture
    fr = [n for n in novos if n["tipo"] == "fato_relevante" and set(n["tickers"]) & carteira]
    if telegram and fr and existia and fixture is None:
        token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
        chat = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
        if token and chat:
            linhas = ["📄 Fato relevante novo (carteira)"]
            for n in fr:
                linhas.append(f"• {', '.join(n['tickers'])} · {_iso_para_br(n['data'])} · {n['titulo']}\n{n['url']}")
            try:
                enviar_telegram(token, chat, "\n".join(linhas))
                print(f"Telegram: {len(fr)} fato(s) relevante(s) enviado(s).")
            except Exception as ex:  # noqa: BLE001
                print(f"[aviso] Telegram falhou: {ex}")
        else:
            print("[aviso] TELEGRAM_BOT_TOKEN/TELEGRAM_CHAT_ID ausentes: fato relevante não enviado.")
    return {"docs": docs, "meta": meta, "novos": novos}


# ----------------------------------------------------------------------------- fila e marcar

CABECALHO_FILA = (
    "# Fila de documentos oficiais para analisar\n\n"
    "Marque [x] depois de analisar (o Claude lê o documento e atualiza o dossiê). "
    "Depois rode `python tools/documentos.py marcar`.\n"
)
ID_FILA_RE = re.compile(r"\bid ((?:fnet|cvm)_[A-Za-z0-9_\-]+)")
LINHA_FILA_RE = re.compile(r"^\s*- \[( |x|X)\] ")


def ler_fila(caminho: Path = FILA) -> dict:
    """{id: True/False (marcado [x])} das linhas da fila."""
    out = {}
    if not caminho.exists():
        return out
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        m = LINHA_FILA_RE.match(linha)
        mi = ID_FILA_RE.search(linha)
        if m and mi:
            out[mi.group(1)] = m.group(1).lower() == "x"
    return out


def _linha_fila(it: dict) -> str:
    fonte = "Fundos.NET" if it["id"].startswith("fnet_") else "CVM"
    marca = "x" if it.get("analisado") else " "
    return (f"- [{marca}] {_iso_para_br(it['data'])} · {', '.join(sorted(it['tickers']))} · {TIPOS.get(it['tipo'], it['tipo'])} · "
            f"{it['titulo']} · {it['url']} · {fonte} · id {it['id']}")


def fila(hoje: dt.date, origem: Path = SAIDA, caminho: Path = FILA) -> int:
    docs, _ = ler_documentos(origem)
    idx = _indice(docs)
    ja = ler_fila(caminho)
    novos = sorted((v for k, v in idx.items() if k not in ja), key=lambda x: (x.get("data") or "", x["id"]), reverse=True)
    if not novos:
        print("Fila de documentos: 0 linhas novas.")
        return 0
    texto = caminho.read_text(encoding="utf-8") if caminho.exists() else CABECALHO_FILA
    linhas = texto.splitlines()
    bloco = f"## {_iso_para_br(hoje.isoformat())}"
    novas = [_linha_fila(it) for it in novos]
    if bloco in linhas:
        pos = linhas.index(bloco) + 1
        linhas[pos:pos] = novas
    else:
        pos = next((i for i, l in enumerate(linhas) if l.startswith("## ")), len(linhas))
        ins = [bloco] + novas + [""]
        if pos == len(linhas) and linhas and linhas[-1].strip():
            ins = [""] + ins
        linhas[pos:pos] = ins
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text("\n".join(linhas).rstrip("\n") + "\n", encoding="utf-8")
    print(f"Fila de documentos: {len(novas)} linhas novas em {caminho}.")
    return len(novas)


def marcar(caminho: Path = FILA, destino: Path = SAIDA) -> int:
    marcas = ler_fila(caminho)
    docs, meta = ler_documentos(destino)
    mudou = 0
    for itens in docs.values():
        for it in itens:
            if it.get("id") in marcas and bool(it.get("analisado")) != marcas[it["id"]]:
                it["analisado"] = marcas[it["id"]]
                mudou += 1
    if mudou:
        gravar_documentos(docs, meta, destino)
    print(f"Marcar: {mudou} item(ns) de dados/documentos.js atualizados pela fila ({sum(marcas.values())} marcados [x]).")
    return mudou


# ----------------------------------------------------------------------------- CLI

def _data_arg(txt: str | None) -> dt.date:
    return dt.date.fromisoformat(txt) if txt else hoje_brt()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Radar diário de documentos oficiais (spec 013)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("coletar")
    c.add_argument("--hoje")
    c.add_argument("--fixture", help="pasta com respostas gravadas (testes)")
    c.add_argument("--saida", default=str(SAIDA))
    c.add_argument("--forcar", action="store_true", help="roda mesmo fora de dia útil")
    f = sub.add_parser("fila")
    f.add_argument("--hoje")
    f.add_argument("--origem", default=str(SAIDA))
    f.add_argument("--fila", default=str(FILA))
    m = sub.add_parser("marcar")
    m.add_argument("--fila", default=str(FILA))
    m.add_argument("--destino", default=str(SAIDA))
    a = ap.parse_args(argv)
    if a.cmd == "coletar":
        coletar(_data_arg(a.hoje), Path(a.fixture) if a.fixture else None, Path(a.saida), forcar=a.forcar)
    elif a.cmd == "fila":
        fila(_data_arg(a.hoje), Path(a.origem), Path(a.fila))
    else:
        marcar(Path(a.fila), Path(a.destino))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
