// Único módulo que conhece a estrutura da página (exclusivamente via mapa_tela.json).
const pendentes = require('./pendentes');

function pegarCaminho(obj, dotted) {
  let cur = obj;
  for (const parte of dotted.split('.')) {
    if (cur == null || typeof cur !== 'object') return undefined;
    cur = cur[parte];
  }
  return cur;
}

// Campos marcados explicitamente como `false` significam "não aplicável nesta tela"; `null` ou `undefined` = não mapeado.
function mapaLeituraFaltantes(mapa) {
  const obrigatorios = [
    'urls.carteira',
    'sessao.seletorLogado',
    'lista.linha',
    'lista.colunas.ativo',
    'lista.colunas.tipo',
    'lista.colunas.data',
    'lista.colunas.quant',
    'lista.colunas.preco',
  ];
  return obrigatorios.filter(k => {
    const v = pegarCaminho(mapa, k);
    return v === null || v === undefined || v === '';
  });
}

function mapaCompleto(mapa, cat) {
  const catUpper = String(cat || '').trim().toUpperCase();
  const base = [
    ...mapaLeituraFaltantes(mapa),
    'novoLancamento.abrir',
    'novoLancamento.buscaAtivo',
    'novoLancamento.sugestaoAtivo',
    'novoLancamento.tipoCompra',
    'novoLancamento.tipoVenda',
    'novoLancamento.data',
    'novoLancamento.quant',
    'novoLancamento.preco',
    'novoLancamento.salvar',
  ];
  if (catUpper) {
    base.push(`novoLancamento.abaPorCategoria.${catUpper}`);
  }
  return base.filter(k => {
    const v = pegarCaminho(mapa, k);
    return v === null || v === undefined || v === '';
  });
}

function parseDataSite(txt, formato = 'dd/mm/yyyy') {
  const limpo = String(txt || '').trim();
  if (/^\d{4}-\d{2}-\d{2}$/.test(limpo)) return limpo;
  if (formato === 'dd/mm/yyyy') {
    const m = limpo.match(/^(\d{2})\/(\d{2})\/(\d{4})$/);
    if (m) return `${m[3]}-${m[2]}-${m[1]}`;
  }
  const mBr = limpo.match(/(\d{2})\/(\d{2})\/(\d{4})/);
  if (mBr) return `${mBr[3]}-${mBr[2]}-${mBr[1]}`;
  return limpo;
}

function formatarDataParaSite(iso, formato = 'dd/mm/yyyy') {
  const m = String(iso || '').match(/^(\d{4})-(\d{2})-(\d{2})$/);
  if (!m) return String(iso || '');
  if (formato === 'dd/mm/yyyy') return `${m[3]}/${m[2]}/${m[1]}`;
  return iso;
}

function parseNumeroSite(txt, virgulaDecimal = true) {
  const raw = String(txt || '').replace(/[^\d.,-]/g, '').trim();
  if (!raw) return 0;
  if (virgulaDecimal) {
    if (raw.includes(',') && raw.includes('.')) {
      return Number(raw.replace(/\./g, '').replace(',', '.')) || 0;
    }
    if (raw.includes(',')) {
      return Number(raw.replace(',', '.')) || 0;
    }
    return Number(raw) || 0;
  }
  return Number(raw.replace(/,/g, '')) || 0;
}

function formatarNumeroParaSite(num, virgulaDecimal = true) {
  const n = Number(num);
  if (!Number.isFinite(n)) return '0';
  const s = String(n);
  return virgulaDecimal ? s.replace('.', ',') : s;
}

function parseTipoSite(txt, formatos = {}) {
  const limpo = String(txt || '').trim().toLowerCase();
  const cTxt = String(formatos.compraTexto || 'Compra').trim().toLowerCase();
  const vTxt = String(formatos.vendaTexto || 'Venda').trim().toLowerCase();
  if (limpo === cTxt || limpo.includes(cTxt) || limpo === 'c') return 'Compra';
  if (limpo === vTxt || limpo.includes(vTxt) || limpo === 'v') return 'Venda';
  return String(txt || '').trim();
}

async function verificarSessao(nav, mapa, cfg) {
  const faltantes = mapaLeituraFaltantes(mapa);
  if (faltantes.length) {
    const err = new Error(`Mapa incompleto para verificar sessão: ${faltantes.join(', ')}`);
    err.codigo = 5;
    err.motivo = `mapa_incompleto:${faltantes.join(',')}`;
    throw err;
  }
  const url = (cfg && cfg.carteiraUrl) || mapa.urls.carteira;
  await nav.ir(url);
  const tempo = (mapa.tempos && mapa.tempos.esperaSeletorMs) || 12000;
  const logado = await nav.esperar(mapa.sessao.seletorLogado, tempo);
  if (!logado) {
    const err = new Error('Sessão expirada ou não logada — rode --login');
    err.codigo = 3;
    err.motivo = 'sessao_expirada';
    throw err;
  }
  const selCarteira = mapa.sessao.seletorNomeCarteira;
  if (selCarteira && selCarteira !== false && cfg && cfg.carteira) {
    const nomeVisivel = await nav.valorDe(selCarteira);
    if (!nomeVisivel || !nomeVisivel.toLowerCase().includes(String(cfg.carteira).trim().toLowerCase())) {
      const err = new Error(`Carteira esperada "${cfg.carteira}" não visível na tela (encontrado: "${nomeVisivel || ''}")`);
      err.codigo = 3;
      err.motivo = 'carteira_errada';
      throw err;
    }
  }
  return true;
}

async function lerLancamentos(nav, mapa, cfg, opts = {}) {
  const faltantes = mapaLeituraFaltantes(mapa);
  if (faltantes.length) {
    const err = new Error(`Mapa incompleto para leitura da lista: ${faltantes.join(', ')}`);
    err.codigo = 5;
    err.motivo = `mapa_incompleto:${faltantes.join(',')}`;
    throw err;
  }

  const pausaAcao = (cfg && cfg.pausaAcaoMs) || [1000, 3000];
  const tempo = (mapa.tempos && mapa.tempos.esperaSeletorMs) || 12000;
  const tickerFiltro = opts.ticker ? String(opts.ticker).trim().toUpperCase() : null;

  if (mapa.lista.abrir && mapa.lista.abrir !== false) {
    await nav.clicar(mapa.lista.abrir, tempo);
    await nav.pausa(pausaAcao);
  }

  if (tickerFiltro && mapa.lista.filtroAtivo && mapa.lista.filtroAtivo !== false) {
    await nav.digitar(mapa.lista.filtroAtivo, tickerFiltro, tempo);
    await nav.pausa(pausaAcao);
  }

  const col = mapa.lista.colunas || {};
  const formatos = mapa.lista.formatos || {};
  const todos = [];

  for (let pag = 0; pag < 50; pag++) {
    await nav.esperar(mapa.lista.linha, Math.min(tempo, 5000));
    const brutos = await nav.avaliar(`(() => {
      const linhas = Array.from(document.querySelectorAll(${JSON.stringify(mapa.lista.linha)}));
      const pegar = (tr, sel) => {
        if (!sel) return '';
        const el = tr.querySelector(sel);
        return el ? String(el.innerText || el.textContent || '').replace(/\\s+/g, ' ').trim() : '';
      };
      return linhas.map(tr => ({
        ativo: pegar(tr, ${JSON.stringify(col.ativo)}),
        tipo: pegar(tr, ${JSON.stringify(col.tipo)}),
        data: pegar(tr, ${JSON.stringify(col.data)}),
        quant: pegar(tr, ${JSON.stringify(col.quant)}),
        preco: pegar(tr, ${JSON.stringify(col.preco)}),
      }));
    })()`);

    for (const r of brutos || []) {
      const ticker = String(r.ativo || '').trim().toUpperCase().split(/\s+/)[0];
      if (!ticker) continue;
      const itemNorm = {
        ticker,
        tipo: parseTipoSite(r.tipo, formatos),
        data: parseDataSite(r.data, formatos.data || 'dd/mm/yyyy'),
        quant: pendentes.arred8(parseNumeroSite(r.quant, formatos.virgulaDecimal !== false)),
        preco: pendentes.arred8(parseNumeroSite(r.preco, formatos.virgulaDecimal !== false)),
      };
      if (!tickerFiltro || itemNorm.ticker === tickerFiltro) {
        todos.push(itemNorm);
      }
    }

    const prox = mapa.lista.proximaPagina;
    if (!prox || prox === false) break;
    const temProx = await nav.avaliar(`(() => {
      const resolver = ${nav.fnResolverElemento}();
      const el = resolver(${JSON.stringify(prox)});
      if (!el) return false;
      if (el.disabled || el.getAttribute('aria-disabled') === 'true' || el.classList.contains('disabled')) return false;
      return true;
    })()`);
    if (!temProx) break;
    await nav.clicar(prox, tempo);
    await nav.pausa(pausaAcao);
  }

  return todos;
}

async function cancelarOuRecarregar(nav, mapa, cfg) {
  const nl = mapa.novoLancamento || {};
  try {
    if (nl.cancelar && nl.cancelar !== false) {
      const clicou = await nav.clicar(nl.cancelar, 2500);
      if (clicou) return;
    }
  } catch {}
  try {
    const url = (cfg && cfg.carteiraUrl) || (mapa.urls && mapa.urls.carteira);
    if (url) await nav.ir(url);
  } catch {}
}

async function aindaLogado(nav, mapa) {
  try {
    return await nav.esperar(mapa.sessao.seletorLogado, 2000);
  } catch {
    return false;
  }
}

async function lancar(nav, mapa, cfg, item) {
  const faltantes = mapaCompleto(mapa, item.cat);
  if (faltantes.length) {
    return {
      ok: false,
      situacao: 'nao_suportado',
      motivo: `mapa_incompleto:${faltantes.join(',')}`,
      abortar: false,
    };
  }

  if (!(await aindaLogado(nav, mapa))) {
    return { ok: false, erroSessao: true, codigo: 3, motivo: 'sessao_expirada' };
  }

  const nl = mapa.novoLancamento;
  const pausaAcao = (cfg && cfg.pausaAcaoMs) || [1000, 3000];
  const tempo = (mapa.tempos && mapa.tempos.esperaSeletorMs) || 12000;

  async function falharSeletor(campo) {
    await cancelarOuRecarregar(nav, mapa, cfg);
    const captura = await nav.captura(`${item.ticker}_seletor_ausente_${campo}`).catch(() => null);
    return {
      ok: false,
      situacao: 'falhou',
      motivo: `seletor_ausente:${campo}`,
      abortar: true,
      codigo: 5,
      captura,
    };
  }

  // 1. Abrir formulário e aba da categoria
  if (!(await nav.clicar(nl.abrir, tempo))) return falharSeletor('abrir');
  await nav.pausa(pausaAcao);

  const catUpper = String(item.cat || '').trim().toUpperCase();
  const selAba = nl.abaPorCategoria && nl.abaPorCategoria[catUpper];
  if (selAba && selAba !== false) {
    if (!(await nav.clicar(selAba, tempo))) return falharSeletor(`aba_${catUpper}`);
    await nav.pausa(pausaAcao);
  }

  // 2. Buscar ativo e escolher sugestão exata do ticker
  if (!(await nav.digitar(nl.buscaAtivo, item.ticker, tempo))) return falharSeletor('buscaAtivo');
  await nav.pausa(pausaAcao);

  const achouListaSugestao = await nav.esperar(nl.sugestaoAtivo, Math.min(tempo, 6000));
  let escolheuSugestao = false;
  if (achouListaSugestao) {
    escolheuSugestao = await nav.avaliar(`(() => {
      const alvo = ${JSON.stringify(item.ticker.toUpperCase())};
      const itens = Array.from(document.querySelectorAll(${JSON.stringify(nl.sugestaoAtivo)}));
      const re = new RegExp('(^|[^A-Z0-9])' + alvo.replace(/[.*+?^$()|[\\]\\\\{}]/g, '\\\\$&') + '([^A-Z0-9]|$)');
      const hit = itens.find(el => re.test(String(el.innerText || el.textContent || '').toUpperCase()));
      if (!hit) return false;
      hit.click();
      return true;
    })()`);
  }
  if (!escolheuSugestao) {
    const captura = await nav.captura(`${item.ticker}_ticker_nao_encontrado`).catch(() => null);
    await cancelarOuRecarregar(nav, mapa, cfg);
    return {
      ok: false,
      situacao: 'falhou',
      motivo: 'ticker_nao_encontrado',
      abortar: false,
      codigo: 4,
      captura,
    };
  }
  await nav.pausa(pausaAcao);

  // 3. Escolher compra ou venda
  const isVenda = String(item.tipo || '').trim().toLowerCase() === 'venda';
  const selTipo = isVenda ? nl.tipoVenda : nl.tipoCompra;
  if (!(await nav.clicar(selTipo, tempo))) return falharSeletor(isVenda ? 'tipoVenda' : 'tipoCompra');
  await nav.pausa(pausaAcao);

  // 4. Preencher data, quant, preco e taxa (opcional/false se não existir)
  const fmtData = nl.formatoData || 'dd/mm/yyyy';
  const virgulaDec = nl.decimalTaxa !== false;
  const dataTxt = formatarDataParaSite(item.data, fmtData);
  const quantTxt = formatarNumeroParaSite(item.quant, virgulaDec);
  const precoTxt = formatarNumeroParaSite(item.preco, virgulaDec);
  const taxaTxt = formatarNumeroParaSite(item.taxa || 0, virgulaDec);

  if (!(await nav.digitar(nl.data, dataTxt, tempo))) return falharSeletor('data');
  if (!(await nav.digitar(nl.quant, quantTxt, tempo))) return falharSeletor('quant');
  if (!(await nav.digitar(nl.preco, precoTxt, tempo))) return falharSeletor('preco');
  if (nl.taxa && nl.taxa !== false) {
    if (!(await nav.digitar(nl.taxa, taxaTxt, tempo))) return falharSeletor('taxa');
  }
  await nav.pausa([300, 700]);

  // 5. Ler de volta cada campo (FR-018)
  const lidoData = parseDataSite(await nav.valorDe(nl.data), fmtData);
  if (lidoData !== item.data) {
    const captura = await nav.captura(`${item.ticker}_divergente_data`).catch(() => null);
    await cancelarOuRecarregar(nav, mapa, cfg);
    return { ok: false, situacao: 'falhou', motivo: 'campo_divergente:data', abortar: false, codigo: 4, captura };
  }
  const lidoQuant = pendentes.arred8(parseNumeroSite(await nav.valorDe(nl.quant), virgulaDec));
  if (Math.abs(lidoQuant - item.quant) > 1e-4) {
    const captura = await nav.captura(`${item.ticker}_divergente_quant`).catch(() => null);
    await cancelarOuRecarregar(nav, mapa, cfg);
    const motivo = pendentes.ehFracao(item.quant) ? 'fracao_nao_aceita' : 'campo_divergente:quant';
    return { ok: false, situacao: 'falhou', motivo, abortar: false, codigo: 4, captura };
  }
  const lidoPreco = pendentes.arred8(parseNumeroSite(await nav.valorDe(nl.preco), virgulaDec));
  if (Math.abs(lidoPreco - item.preco) > 0.01) {
    const captura = await nav.captura(`${item.ticker}_divergente_preco`).catch(() => null);
    await cancelarOuRecarregar(nav, mapa, cfg);
    return { ok: false, situacao: 'falhou', motivo: 'campo_divergente:preco', abortar: false, codigo: 4, captura };
  }
  if (nl.taxa && nl.taxa !== false) {
    const lidoTaxa = pendentes.arred8(parseNumeroSite(await nav.valorDe(nl.taxa), virgulaDec));
    if (Math.abs(lidoTaxa - (item.taxa || 0)) > 0.01) {
      const captura = await nav.captura(`${item.ticker}_divergente_taxa`).catch(() => null);
      await cancelarOuRecarregar(nav, mapa, cfg);
      return { ok: false, situacao: 'falhou', motivo: 'campo_divergente:taxa', abortar: false, codigo: 4, captura };
    }
  }

  // 6. Clicar em salvar e aguardar sucesso ou erro
  if (!(await nav.clicar(nl.salvar, tempo))) return falharSeletor('salvar');

  const tempoEspera = Math.min(tempo, 10000);
  const passo = 250;
  for (let ms = 0; ms <= tempoEspera; ms += passo) {
    if (nl.erro && nl.erro !== false && (await nav.esperar(nl.erro, 100))) {
      const txtErro = await nav.valorDe(nl.erro).catch(() => '');
      const captura = await nav.captura(`${item.ticker}_erro_salvar`).catch(() => null);
      await cancelarOuRecarregar(nav, mapa, cfg);
      return { ok: false, situacao: 'falhou', motivo: `erro_formulario:${txtErro || 'desconhecido'}`, abortar: false, codigo: 4, captura, depoisDeSalvar: true };
    }
    if (nl.sucesso && nl.sucesso !== false && (await nav.esperar(nl.sucesso, 100))) {
      return { ok: true, situacao: 'lancado' };
    }
    await new Promise(r => setTimeout(r, passo));
  }

  // Se mapa não definiu seletor de sucesso, segue para a conferência na lista em sincronizar.js
  if (!nl.sucesso || nl.sucesso === false) {
    return { ok: true, situacao: 'lancado' };
  }

  const captura = await nav.captura(`${item.ticker}_sem_confirmacao_modal`).catch(() => null);
  await cancelarOuRecarregar(nav, mapa, cfg);
  return { ok: false, situacao: 'falhou', motivo: 'sem_confirmacao_modal', abortar: false, codigo: 4, captura, depoisDeSalvar: true };
}

module.exports = {
  mapaLeituraFaltantes,
  mapaCompleto,
  verificarSessao,
  lerLancamentos,
  lancar,
  parseDataSite,
  parseNumeroSite,
};
