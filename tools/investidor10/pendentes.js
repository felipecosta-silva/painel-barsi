// Lógica pura de seleção, impressão digital, divergências e comparação com o site (Spec 020).
// Sem dependências de rede, navegador ou caminhos locais.
const fs = require('fs');
const vm = require('vm');
const crypto = require('crypto');

function arred8(n) {
  const num = Number(n || 0);
  return Number.isFinite(num) ? Number(num.toFixed(8)) : 0;
}

function carregar(arquivo) {
  let texto;
  try {
    texto = fs.readFileSync(arquivo, 'utf8');
  } catch (ex) {
    throw new Error(`Não foi possível ler "${arquivo}": ${ex.message}`);
  }
  if (!texto || !texto.trim()) {
    throw new Error(`Arquivo de lançamentos vazio: "${arquivo}".`);
  }
  const contexto = { window: {} };
  try {
    vm.runInNewContext(texto, contexto, { filename: arquivo });
  } catch (ex) {
    throw new Error(`Erro ao interpretar "${arquivo}": ${ex.message}`);
  }
  const lista = contexto.window && contexto.window.FEHMIR_LANC_ASSIST;
  if (!Array.isArray(lista)) {
    throw new Error(`window.FEHMIR_LANC_ASSIST ausente ou não é uma lista em "${arquivo}".`);
  }
  return lista;
}

function normalizar(l) {
  return {
    ticker: String((l && l.ticker) || '').trim().toUpperCase(),
    tipo: String((l && l.tipo) || '').trim(),
    data: String((l && l.data) || '').trim(),
    quant: arred8(l && l.quant),
    preco: arred8(l && l.preco),
    taxa: arred8(l && l.taxa),
  };
}

function digital(l) {
  const n = normalizar(l);
  const vetor = [
    n.ticker,
    n.tipo,
    n.data,
    n.quant.toFixed(8),
    n.preco.toFixed(8),
    n.taxa.toFixed(8),
  ];
  return crypto.createHash('sha1').update(JSON.stringify(vetor)).digest('hex');
}

function siglaTipo(tipo) {
  const t = String(tipo || '').trim().toLowerCase();
  if (t === 'compra' || t === 'c') return 'C';
  if (t === 'venda' || t === 'v') return 'V';
  return String(tipo || '').trim().toUpperCase();
}

function chave(l) {
  const n = normalizar(l);
  return `${n.ticker}|${siglaTipo(n.tipo)}|${n.data}|${n.quant}|${n.preco.toFixed(2)}`;
}

function ehFracao(q) {
  const n = arred8(q);
  return Math.abs(n - Math.round(n)) > 1e-8;
}

function classificar(lancs, estado, cfg, mapa) {
  const corte = String((cfg && cfg.corte) || '');
  const suporta = (mapa && mapa.suporta) || {};
  const catsSuportadas = Array.isArray(suporta.categorias) ? suporta.categorias : ['AÇÕES', 'FIIS'];
  const moedasSuportadas = Array.isArray(suporta.moedas) ? suporta.moedas : ['BRL'];
  const aceitaFracao = Boolean(suporta.fracao);
  const sincMap = (estado && estado.sincronizados) || {};

  const idsPresentes = new Set();
  const itens = [];
  const pendentes = [];
  const sincronizados = [];
  const ignorados = [];
  const naoSuportados = [];
  const corrigirAMao = [];
  const sincronizaveisDepoisDoCorte = [];

  for (const raw of lancs || []) {
    if (!raw || typeof raw !== 'object') continue;
    const id = String(raw.id || '').trim();
    if (id) idsPresentes.add(id);

    const n = normalizar(raw);
    const cat = String(raw.cat || '').trim().toUpperCase();
    const moeda = String(raw.moeda || 'BRL').trim().toUpperCase();
    const dig = digital(raw);
    const ch = chave(raw);
    const base = {
      id,
      data: n.data,
      tipo: n.tipo,
      ticker: n.ticker,
      cat,
      quant: n.quant,
      preco: n.preco,
      taxa: n.taxa,
      moeda,
      cambio: raw.cambio ?? null,
      vencimento: raw.vencimento ?? null,
      taxaContratada: raw.taxaContratada ?? null,
      ajuste: Boolean(raw.ajuste),
      digital: dig,
      chave: ch,
    };

    const jaSinc = id && sincMap[id];
    if (jaSinc) {
      if (jaSinc.digital === dig) {
        const it = { ...base, situacao: 'sincronizado', motivo: jaSinc.resultado || 'lancado' };
        itens.push(it);
        sincronizados.push(it);
        if (n.data > corte) sincronizaveisDepoisDoCorte.push(it);
      } else {
        const it = { ...base, situacao: 'alterado', motivo: 'alterado_depois_de_sincronizado', antes: jaSinc.campos, depois: n };
        itens.push(it);
        corrigirAMao.push({ id, situacao: 'alterado', antes: jaSinc.campos, depois: n });
        if (n.data > corte) sincronizaveisDepoisDoCorte.push(it);
      }
      continue;
    }

    if (n.data <= corte) {
      const it = { ...base, situacao: 'ignorado', motivo: 'antes_do_corte' };
      itens.push(it);
      ignorados.push(it);
      continue;
    }

    const tipoLow = n.tipo.toLowerCase();
    if (tipoLow === 'provento') {
      const it = { ...base, situacao: 'ignorado', motivo: 'provento' };
      itens.push(it);
      ignorados.push(it);
      continue;
    }
    if (tipoLow === 'remessa') {
      const it = { ...base, situacao: 'ignorado', motivo: 'remessa' };
      itens.push(it);
      ignorados.push(it);
      continue;
    }
    if (raw.ajuste === true) {
      const it = { ...base, situacao: 'ignorado', motivo: 'ajuste' };
      itens.push(it);
      ignorados.push(it);
      continue;
    }
    if (cat === 'CAIXA') {
      const it = { ...base, situacao: 'ignorado', motivo: 'caixa' };
      itens.push(it);
      ignorados.push(it);
      continue;
    }
    if (tipoLow !== 'compra' && tipoLow !== 'venda') {
      const it = { ...base, situacao: 'ignorado', motivo: `tipo:${n.tipo}` };
      itens.push(it);
      ignorados.push(it);
      continue;
    }

    if (!catsSuportadas.includes(cat)) {
      const it = { ...base, situacao: 'nao_suportado', motivo: 'categoria' };
      itens.push(it);
      naoSuportados.push(it);
      continue;
    }
    if (!moedasSuportadas.includes(moeda)) {
      const it = { ...base, situacao: 'nao_suportado', motivo: 'moeda' };
      itens.push(it);
      naoSuportados.push(it);
      continue;
    }
    if (!aceitaFracao && ehFracao(n.quant)) {
      const it = { ...base, situacao: 'nao_suportado', motivo: 'fracao' };
      itens.push(it);
      naoSuportados.push(it);
      continue;
    }

    const it = { ...base, situacao: 'pendente' };
    itens.push(it);
    pendentes.push(it);
    sincronizaveisDepoisDoCorte.push(it);
  }

  for (const [idSync, dadosSync] of Object.entries(sincMap)) {
    if (!idsPresentes.has(idSync)) {
      corrigirAMao.push({
        id: idSync,
        situacao: 'apagado',
        antes: dadosSync.campos || null,
        depois: null,
      });
    }
  }

  const porDataId = (a, b) => a.data.localeCompare(b.data) || a.id.localeCompare(b.id);
  pendentes.sort(porDataId);
  sincronizaveisDepoisDoCorte.sort(porDataId);

  return {
    itens,
    pendentes,
    sincronizados,
    ignorados,
    naoSuportados,
    corrigirAMao,
    sincronizaveisDepoisDoCorte,
  };
}

function mesmaOperacaoSite(a, b, toleranciaPreco = 0.01) {
  const tickerA = String((a && a.ticker) || '').trim().toUpperCase();
  const tickerB = String((b && b.ticker) || '').trim().toUpperCase();
  if (!tickerA || tickerA !== tickerB) return false;
  if (siglaTipo(a && a.tipo) !== siglaTipo(b && b.tipo)) return false;
  if (String((a && a.data) || '').trim() !== String((b && b.data) || '').trim()) return false;
  const qA = arred8(a && a.quant);
  const qB = arred8(b && b.quant);
  if (Math.abs(qA - qB) > 1e-8) return false;
  const pA = Number((a && a.preco) || 0);
  const pB = Number((b && b.preco) || 0);
  return Math.abs(pA - pB) <= toleranciaPreco + 1e-9;
}

function faltamNoSite(pendentes, todosSincronizaveisDepoisDoCorte, listaSite) {
  const painel = Array.isArray(todosSincronizaveisDepoisDoCorte) ? todosSincronizaveisDepoisDoCorte : [];
  const site = Array.isArray(listaSite) ? listaSite : [];
  const pendentesLista = Array.isArray(pendentes) ? pendentes : [];

  // Conta quantos itens de mesma chave existem no painel vs no site, considerando tolerância de R$ 0,01.
  const usadosComoJaExistia = new Set();
  const resultado = [];

  // Agrupa índices dos pendentes por assinatura base (sem preço exato para tolerar 0,01 caso preços batam no limite)
  for (let i = 0; i < pendentesLista.length; i++) {
    const p = pendentesLista[i];
    const qtdPainel = painel.filter(x => mesmaOperacaoSite(x, p, 0.01)).length;
    const qtdSite = site.filter(x => mesmaOperacaoSite(x, p, 0.01)).length;
    const faltam = Math.max(0, qtdPainel - qtdSite);

    // Pendentes equivalentes na mesma ordem de entrada
    const grupoPendentes = pendentesLista.filter(x => mesmaOperacaoSite(x, p, 0.01));
    const cobertosTotal = Math.max(0, grupoPendentes.length - faltam);
    const jaMarcadosAntes = grupoPendentes.filter(x => usadosComoJaExistia.has(x.id)).length;

    if (jaMarcadosAntes < cobertosTotal) {
      usadosComoJaExistia.add(p.id);
      resultado.push({ ...p, situacaoSite: 'ja_existia', faltamNoGrupo: faltam });
    } else {
      // Mesmo ativo, tipo, data e quantidade no site, mas com outro preço: nunca lançar (seria duplicado).
      // Vai para conferência humana: um dos dois lados tem o preço errado.
      const parecidosSite = site.filter(x => mesmaOperacaoSite(x, p, Infinity)).length;
      const parecidosPainel = painel.filter(x => mesmaOperacaoSite(x, p, Infinity)).length;
      if (faltam > 0 && parecidosSite >= parecidosPainel) {
        const doSite = site.find(x => mesmaOperacaoSite(x, p, Infinity) && !mesmaOperacaoSite(x, p, 0.01));
        resultado.push({ ...p, situacaoSite: 'preco_diferente', faltamNoGrupo: faltam, precoSite: doSite ? doSite.preco : null });
      } else {
        resultado.push({ ...p, situacaoSite: 'pendente', faltamNoGrupo: faltam });
      }
    }
  }
  return resultado;
}

module.exports = {
  arred8,
  carregar,
  normalizar,
  digital,
  siglaTipo,
  chave,
  ehFracao,
  classificar,
  mesmaOperacaoSite,
  faltamNoSite,
};
