// CLI principal do robô Investidor10 (--login, --simular, --confirmar, --relatorio, --inspecionar).
const fs = require('fs');
const path = require('path');
const readline = require('readline');

const locais = require('./locais');
const pendentesMod = require('./pendentes');
const navegador = require('./navegador');
const site = require('./site');

const MODOS = new Set(['--login', '--simular', '--confirmar', '--relatorio', '--inspecionar', '--desbloquear']);

function parseArgs(argv) {
  const opts = {
    modo: null,
    origem: null,
    agendado: false,
    corte: null,
    max: null,
    conferirSite: false,
  };

  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (MODOS.has(a)) {
      if (opts.modo && opts.modo !== a) {
        throw new Error(`Mais de um modo informado (${opts.modo} e ${a}). Escolha apenas um.`);
      }
      opts.modo = a;
    } else if (a === '--agendado') {
      opts.agendado = true;
    } else if (a === '--conferir-site') {
      opts.conferirSite = true;
    } else if (a === '--origem') {
      const val = argv[++i];
      if (!val) throw new Error('Faltou o caminho após --origem');
      opts.origem = val;
    } else if (a === '--corte') {
      const val = argv[++i];
      if (!val || !/^\d{4}-\d{2}-\d{2}$/.test(val)) {
        throw new Error(`--corte inválido (${val || 'vazio'}). Use AAAA-MM-DD.`);
      }
      opts.corte = val;
    } else if (a === '--max') {
      const val = argv[++i];
      const n = Number(val);
      if (val === undefined || !Number.isInteger(n) || n < 0) {
        throw new Error(`--max inválido (${val || 'vazio'}). Use inteiro >= 0.`);
      }
      opts.max = n;
    } else {
      throw new Error(`Opção desconhecida: ${a}`);
    }
  }

  if (!opts.modo) opts.modo = '--simular';
  return opts;
}

function formatarTabela(titulo, colunas, linhas) {
  console.log(`\n=== ${titulo} (${linhas.length}) ===`);
  if (!linhas.length) {
    console.log('(nenhum)');
    return;
  }
  const larguras = colunas.map((c, idx) => Math.max(c.length, ...linhas.map(l => String(l[idx] ?? '').length)));
  const linhaStr = arr => arr.map((v, idx) => String(v ?? '').padEnd(larguras[idx])).join(' | ');
  console.log(linhaStr(colunas));
  console.log(larguras.map(w => '-'.repeat(w)).join('-+-'));
  for (const l of linhas) {
    console.log(linhaStr(l));
  }
}

function imprimirBlocoCorrigirAMao(corrigirAMao) {
  console.log(`\n=== Corrigir à mão no site (${corrigirAMao.length}) ===`);
  if (!corrigirAMao.length) {
    console.log('(nenhuma divergência)');
    return;
  }
  for (const d of corrigirAMao) {
    if (d.situacao === 'alterado') {
      const a = d.antes || {};
      const dep = d.depois || {};
      console.log(`- [ALTERADO] ${d.id}: antes ${a.data} ${a.tipo} ${a.ticker} x${a.quant} ${a.preco} -> depois ${dep.data} ${dep.tipo} ${dep.ticker} x${dep.quant} ${dep.preco}`);
    } else {
      const a = d.antes || {};
      console.log(`- [APAGADO] ${d.id}: apagar à mão no site (${a.data || ''} ${a.tipo || ''} ${a.ticker || ''} x${a.quant ?? ''} ${a.preco ?? ''})`);
    }
  }
}

function resolverOrigem(opts) {
  const padrao = path.join(locais.RAIZ, 'dados', 'lancamentos_assistente.js');
  const caminho = opts.origem ? path.resolve(opts.origem) : padrao;
  const label = opts.origem ? path.basename(caminho) : 'dados/lancamentos_assistente.js';
  return { caminho, label };
}

function aplicarOverrides(cfg, opts) {
  return {
    ...cfg,
    corte: opts.corte !== null ? opts.corte : cfg.corte,
    maxItens: opts.max !== null ? opts.max : cfg.maxItens,
  };
}

function gravarSaidasResumo(cfg, resultado) {
  locais.gravarResumo(resultado);
  if (cfg.resumoClaude !== false) {
    locais.gravarResumoClaude(resultado);
  }
}

async function executarSimular(opts, cfg, mapa, estado) {
  const origem = resolverOrigem(opts);
  const lancs = pendentesMod.carregar(origem.caminho);
  const classif = pendentesMod.classificar(lancs, estado, cfg, mapa);

  let itensPendentes = classif.pendentes.map(p => ({ ...p, situacaoSite: null }));

  if (opts.conferirSite) {
    const faltantes = site.mapaLeituraFaltantes(mapa, cfg);
    if (faltantes.length) {
      throw Object.assign(
        new Error(`Mapa incompleto para --conferir-site: ${faltantes.join(', ')}. Rode --inspecionar com o usuário antes.`),
        { codigo: 5 }
      );
    }
    const nav = await navegador.abrir({
      chrome: cfg.chrome,
      headless: cfg.headless,
      visivel: false,
      minimizado: !cfg.headless,
      esperaPaginaMs: mapa.tempos?.esperaPaginaMs,
      esperaSeletorMs: mapa.tempos?.esperaSeletorMs,
    });
    try {
      await site.verificarSessao(nav, mapa, cfg);
      const tickersUnicos = [...new Set(itensPendentes.map(i => i.ticker))];
      const siteTodos = [];
      for (const tk of tickersUnicos) {
        const listaTk = await site.lerLancamentos(nav, mapa, cfg, { ticker: tk });
        siteTodos.push(...listaTk);
      }
      itensPendentes = pendentesMod.faltamNoSite(
        itensPendentes,
        classif.sincronizaveisDepoisDoCorte,
        siteTodos
      );
    } finally {
      await nav.fechar();
    }
  }

  formatarTabela(
    'Pendentes para lançar no Investidor10',
    opts.conferirSite ? ['ID', 'Data', 'Tipo', 'Ticker', 'Qtd', 'Preço', 'Taxa', 'Site'] : ['ID', 'Data', 'Tipo', 'Ticker', 'Qtd', 'Preço', 'Taxa'],
    itensPendentes.map(i => opts.conferirSite
      ? [i.id, i.data, i.tipo, i.ticker, i.quant, i.preco, i.taxa, i.situacaoSite || 'pendente']
      : [i.id, i.data, i.tipo, i.ticker, i.quant, i.preco, i.taxa])
  );
  formatarTabela(
    'Não suportados (fora da automação)',
    ['ID', 'Data', 'Cat', 'Ticker', 'Moeda', 'Qtd', 'Motivo'],
    classif.naoSuportados.map(i => [i.id, i.data, i.cat, i.ticker, i.moeda, i.quant, i.motivo])
  );
  formatarTabela(
    'Ignorados',
    ['ID', 'Data', 'Tipo', 'Ticker', 'Motivo'],
    classif.ignorados.map(i => [i.id, i.data, i.tipo, i.ticker, i.motivo])
  );
  imprimirBlocoCorrigirAMao(classif.corrigirAMao);

  const agora = locais.dataHoraLocal();
  const qtdFaltantes = opts.conferirSite
    ? itensPendentes.filter(i => i.situacaoSite === 'pendente').length
    : itensPendentes.length;
  const qtdJaExistiam = opts.conferirSite
    ? itensPendentes.filter(i => i.situacaoSite === 'ja_existia').length
    : 0;

  estado.ultimaSimulacao = {
    quando: agora,
    corte: cfg.corte,
    pendentes: qtdFaltantes,
  };
  locais.gravarEstado(estado);

  const itensResumo = [
    ...itensPendentes.map(i => ({ ...i, situacaoFinal: i.situacaoSite || 'pendente' })),
    ...classif.naoSuportados,
    ...classif.ignorados,
  ];
  const resultado = {
    modo: opts.conferirSite ? '--simular --conferir-site' : '--simular',
    quando: agora,
    corte: cfg.corte,
    origem: origem.label,
    contagem: {
      lancado: 0,
      ja_existia: qtdJaExistiam,
      pendente_restante: qtdFaltantes,
      falhou: 0,
      nao_suportado: classif.naoSuportados.length,
      ignorado: classif.ignorados.length,
    },
    itens: itensResumo,
    corrigirAMao: classif.corrigirAMao,
  };
  gravarSaidasResumo(cfg, resultado);
  locais.log(`SIMULAR corte=${cfg.corte} pendentes=${qtdFaltantes} ja_existia=${qtdJaExistiam} nao_suportado=${classif.naoSuportados.length} ignorado=${classif.ignorados.length}`);
  console.log(`\nSimulação concluída (corte ${cfg.corte}): ${qtdFaltantes} pendente(s), ${classif.naoSuportados.length} não suportado(s), ${classif.ignorados.length} ignorado(s).`);
  return 0;
}

async function executarRelatorio(opts, cfg, mapa, estado) {
  const origem = resolverOrigem(opts);
  let classif = { pendentes: [], naoSuportados: [], ignorados: [], corrigirAMao: [] };
  if (fs.existsSync(origem.caminho)) {
    const lancs = pendentesMod.carregar(origem.caminho);
    classif = pendentesMod.classificar(lancs, estado, cfg, mapa);
  }

  console.log('=== Relatório do Robô Investidor10 ===');
  console.log(`- Corte ativo: ${cfg.corte} (liberado: ${cfg.liberado === true ? 'sim' : 'não'})`);
  console.log(`- Mapa conferido em: ${mapa.conferidoEm || 'não conferido ainda'}`);
  console.log(`- Última simulação: ${estado.ultimaSimulacao ? `${estado.ultimaSimulacao.quando} (corte ${estado.ultimaSimulacao.corte}, ${estado.ultimaSimulacao.pendentes} pendente(s))` : 'nunca'}`);
  console.log(`- Última execução agendada: ${estado.ultimaAgendada || 'nunca'}`);
  console.log(`- Bloqueio: ${estado.bloqueio ? `${estado.bloqueio.quando} ${estado.bloqueio.id} (${estado.bloqueio.motivo}) — confira no site e rode --desbloquear` : 'nenhum'}`);

  const entriesSinc = Object.entries(estado.sincronizados || {});
  const ultimos10 = entriesSinc.slice(-10);
  formatarTabela(
    `Sincronizados (total ${entriesSinc.length}; últimos ${ultimos10.length})`,
    ['ID', 'Quando', 'Resultado', 'Ticker', 'Data', 'Qtd', 'Preço'],
    ultimos10.map(([id, d]) => [id, d.quando, d.resultado, d.campos?.ticker, d.campos?.data, d.campos?.quant, d.campos?.preco])
  );

  formatarTabela(
    'Pendentes atuais',
    ['ID', 'Data', 'Tipo', 'Ticker', 'Qtd', 'Preço'],
    classif.pendentes.map(i => [i.id, i.data, i.tipo, i.ticker, i.quant, i.preco])
  );

  const falhasRecentes = (estado.falhas || []).slice(-10);
  formatarTabela(
    `Falhas recentes (últimas ${falhasRecentes.length})`,
    ['Quando', 'ID', 'Motivo', 'Captura'],
    falhasRecentes.map(f => [f.quando, f.id, f.motivo, f.captura || '—'])
  );

  imprimirBlocoCorrigirAMao(classif.corrigirAMao);
  return 0;
}

async function executarLogin(cfg, mapa) {
  const urlEntrada = mapa.urls && mapa.urls.entrada;
  const urlCarteira = cfg.carteiraUrl || (mapa.urls && mapa.urls.carteira) || urlEntrada;
  if (!urlEntrada) {
    throw Object.assign(new Error('mapa_tela.json sem urls.entrada'), { codigo: 1 });
  }

  const navVisivel = await navegador.abrir({
    chrome: cfg.chrome,
    headless: false,
    visivel: true,
    minimizado: false,
    esperaPaginaMs: mapa.tempos?.esperaPaginaMs,
    esperaSeletorMs: mapa.tempos?.esperaSeletorMs,
  });
  try {
    await navVisivel.ir(urlEntrada);
    console.log('Entre no Investidor10 com a sua conta e feche a janela do Chrome.');
    await navVisivel.esperarFechar();
  } finally {
    await navVisivel.fechar();
  }

  if (!mapa.sessao?.seletorLogado) {
    console.log('Perfil salvo. (sessao.seletorLogado ainda está null — preencha com --inspecionar para conferência automática).');
    locais.log('LOGIN janela fechada; seletorLogado ainda não mapeado.');
    return 0;
  }

  const navCheck = await navegador.abrir({
    chrome: cfg.chrome,
    headless: cfg.headless,
    visivel: false,
    minimizado: !cfg.headless,
    esperaPaginaMs: mapa.tempos?.esperaPaginaMs,
    esperaSeletorMs: mapa.tempos?.esperaSeletorMs,
  });
  try {
    await navCheck.ir(urlCarteira);
    const ok = await navCheck.esperar(mapa.sessao.seletorLogado, mapa.tempos?.esperaSeletorMs || 12000);
    if (ok) {
      console.log('sessão salva');
      locais.log('LOGIN sessão salva confirmada.');
      return 0;
    }
    console.log('não logado');
    locais.log('LOGIN não logado após fechar janela.');
    return 3;
  } finally {
    await navCheck.fechar();
  }
}

async function executarInspecionar(cfg, mapa) {
  const url = cfg.carteiraUrl || mapa.urls?.carteira || mapa.urls?.entrada || 'about:blank';
  const pastas = locais.garantirPastas();
  const nav = await navegador.abrir({
    chrome: cfg.chrome,
    headless: false,
    visivel: true,
    minimizado: false,
    esperaPaginaMs: mapa.tempos?.esperaPaginaMs,
    esperaSeletorMs: mapa.tempos?.esperaSeletorMs,
  });

  const rl = readline.createInterface({ input: process.stdin, output: process.stdout });
  let cont = 0;

  try {
    if (url !== 'about:blank') await nav.ir(url);
    console.log('Navegador aberto. Navegue até a tela desejada e aperte Enter no terminal para capturar os elementos (digite "sair" para encerrar).');

    for await (const linha of rl) {
      if (linha.trim().toLowerCase() === 'sair') break;
      cont++;
      const dt = new Date();
      const pad = n => String(n).padStart(2, '0');
      const carimbo = `${dt.getFullYear()}-${pad(dt.getMonth() + 1)}-${pad(dt.getDate())}_${pad(dt.getHours())}${pad(dt.getMinutes())}`;
      const snapshot = await nav.avaliar(`(() => {
        const visivel = el => {
          const st = window.getComputedStyle(el);
          if (st && (st.display === 'none' || st.visibility === 'hidden')) return false;
          return !!(el.offsetParent !== null || el.getClientRects().length > 0);
        };
        const sugerir = el => {
          if (el.id) return '#' + el.id;
          const nm = el.getAttribute('name');
          if (nm) return el.tagName.toLowerCase() + '[name="' + nm + '"]';
          const ph = el.getAttribute('placeholder');
          if (ph) return el.tagName.toLowerCase() + '[placeholder="' + ph + '"]';
          const txt = String(el.innerText || el.textContent || '').replace(/\\s+/g, ' ').trim();
          if (txt && txt.length <= 40) return 'texto:' + txt;
          const cls = String(el.className || '').trim().split(/\\s+/).filter(Boolean).slice(0, 2);
          return cls.length ? el.tagName.toLowerCase() + '.' + cls.join('.') : el.tagName.toLowerCase();
        };
        const els = Array.from(document.querySelectorAll('input,select,textarea,button,a,[role="button"],[role="tab"]')).filter(visivel);
        return {
          titulo: document.title,
          urlSemQuery: location.origin + location.pathname,
          elementos: els.map(el => ({
            tag: el.tagName.toLowerCase(),
            id: el.id || null,
            name: el.getAttribute('name') || null,
            type: el.getAttribute('type') || null,
            placeholder: el.getAttribute('placeholder') || null,
            texto: String(el.innerText || el.textContent || '').replace(/\\s+/g, ' ').trim().slice(0, 60),
            seletorSugerido: sugerir(el),
          }))
        };
      })()`);

      const arqJson = path.join(pastas.inspecao, `${carimbo}_${cont}.json`);
      fs.writeFileSync(arqJson, JSON.stringify(snapshot, null, 2) + '\n', 'utf8');
      const arqPng = await nav.captura(`inspecao_${cont}`);
      console.log(`Capturado #${cont}: ${snapshot.elementos.length} elementos -> ${arqJson}`);
      console.log(`Imagem: ${arqPng}`);
      console.log('Aperte Enter para outra tela ou digite "sair".');
    }
    return 0;
  } finally {
    rl.close();
    await nav.fechar();
  }
}

function bloquear(estado, item, motivo, captura) {
  // Depois de clicar em salvar sem confirmação, o lançamento pode ter entrado no site.
  // O robô não tenta de novo sozinho (evita duplicar todo dia): só depois de alguém conferir e rodar --desbloquear.
  estado.bloqueio = { quando: locais.dataHoraLocal(), id: item.id, motivo, captura: captura || null };
  locais.gravarEstado(estado);
  locais.log(`BLOQUEADO ${item.id} motivo=${motivo}: confira no site e rode --desbloquear`);
}

async function executarDesbloquear(estado) {
  if (!estado.bloqueio) { console.log('Não havia bloqueio.'); return 0; }
  console.log(`Removendo bloqueio de ${estado.bloqueio.quando} (${estado.bloqueio.id}, ${estado.bloqueio.motivo}).`);
  locais.log(`DESBLOQUEADO ${estado.bloqueio.id}`);
  estado.bloqueio = null;
  locais.gravarEstado(estado);
  return 0;
}

async function executarConfirmar(opts, cfg, mapa, estado) {
  if (estado.bloqueio) {
    const b = estado.bloqueio;
    console.log(`Recusado --confirmar: bloqueado desde ${b.quando} (${b.id}, ${b.motivo}). Confira no site se o lançamento entrou (apague o duplicado, se houver) e rode --desbloquear.`);
    locais.log(`CONFIRMAR recusado: bloqueio ${b.id} ${b.motivo}`);
    return 5;
  }
  // FR-010: recusa se não houver ultimaSimulacao com o corte atual ou se liberado !== true (e roda --simular).
  const faltaSim = !estado.ultimaSimulacao || estado.ultimaSimulacao.corte !== cfg.corte;
  if (cfg.liberado !== true || faltaSim) {
    const motivos = [];
    if (cfg.liberado !== true) motivos.push('config.liberado !== true');
    if (!estado.ultimaSimulacao) motivos.push('ultimaSimulacao ausente');
    else if (estado.ultimaSimulacao.corte !== cfg.corte) motivos.push(`corte da última simulação (${estado.ultimaSimulacao.corte}) !== corte atual (${cfg.corte})`);
    console.log(`Recusado --confirmar (${motivos.join('; ')}). Executando --simular:`);
    locais.log(`CONFIRMAR recusado (${motivos.join('; ')}), executou --simular.`);
    return executarSimular(opts, cfg, mapa, estado);
  }

  const faltLeitura = site.mapaLeituraFaltantes(mapa, cfg);
  if (faltLeitura.length) {
    console.log(`Mapa incompleto (${faltLeitura.join(', ')}). Preencha mapa_tela.json com --inspecionar antes de confirmar.`);
    locais.log(`CONFIRMAR bloqueado: mapa_incompleto:${faltLeitura.join(',')}`);
    return 5;
  }

  const origem = resolverOrigem(opts);
  const lancs = pendentesMod.carregar(origem.caminho);
  const classif = pendentesMod.classificar(lancs, estado, cfg, mapa);
  const alvo = classif.pendentes.slice(0, cfg.maxItens);

  if (!alvo.length) {
    console.log('nada a fazer');
    imprimirBlocoCorrigirAMao(classif.corrigirAMao);
    locais.log('CONFIRMAR nada a fazer.');
    gravarSaidasResumo(cfg, {
      modo: '--confirmar',
      quando: locais.dataHoraLocal(),
      corte: cfg.corte,
      origem: origem.label,
      contagem: {
        lancado: 0,
        ja_existia: 0,
        pendente_restante: 0,
        falhou: 0,
        nao_suportado: classif.naoSuportados.length,
        ignorado: classif.ignorados.length,
      },
      itens: [...classif.naoSuportados, ...classif.ignorados],
      corrigirAMao: classif.corrigirAMao,
    });
    return 0;
  }

  const nav = await navegador.abrir({
    chrome: cfg.chrome,
    headless: cfg.headless,
    visivel: false,
    minimizado: !cfg.headless,
    esperaPaginaMs: mapa.tempos?.esperaPaginaMs,
    esperaSeletorMs: mapa.tempos?.esperaSeletorMs,
  });

  let exitCode = 0;
  const itensResumo = [];
  let qtdLancado = 0;
  let qtdJaExistia = 0;
  let qtdFalhou = 0;
  let qtdNaoSuportado = classif.naoSuportados.length;

  try {
    await site.verificarSessao(nav, mapa, cfg);

    const listaGeral = await site.lerLancamentos(nav, mapa, cfg, {});
    if (!listaGeral.length) {
      const cap = await nav.captura('lista_vazia').catch(() => null);
      locais.log(`ABORTADO lista_vazia_suspeita captura=${cap || '-'}`);
      console.log('A lista de lançamentos do site veio vazia: leitura quebrada (mapa desatualizado?). Nada foi lançado.');
      exitCode = 5;
      alvo.length = 0;
    }

    for (let idx = 0; idx < alvo.length; idx++) {
      const item = alvo[idx];
      const faltItem = site.mapaCompleto(mapa, item.cat, cfg);
      if (faltItem.length) {
        const mot = `mapa_incompleto:${faltItem.join(',')}`;
        qtdNaoSuportado++;
        itensResumo.push({ ...item, situacaoFinal: 'nao_suportado', motivoFinal: mot });
        locais.log(`NAO_SUPORTADO ${item.id} (${mot})`);
        continue;
      }

      const listaAntes = await site.lerLancamentos(nav, mapa, cfg, { ticker: item.ticker });
      const [statusSite] = pendentesMod.faltamNoSite([item], classif.sincronizaveisDepoisDoCorte, listaAntes);
      if (statusSite && statusSite.situacaoSite === 'ja_existia') {
        estado.sincronizados[item.id] = {
          quando: locais.dataHoraLocal(),
          resultado: 'ja_existia',
          digital: item.digital,
          campos: { ticker: item.ticker, tipo: item.tipo, data: item.data, quant: item.quant, preco: item.preco, taxa: item.taxa },
        };
        locais.gravarEstado(estado);
        qtdJaExistia++;
        itensResumo.push({ ...item, situacaoFinal: 'ja_existia', motivoFinal: 'conferido_no_site' });
        locais.log(`JA_EXISTIA ${item.id}`);
        continue;
      }

      if (statusSite && statusSite.situacaoSite === 'preco_diferente') {
        itensResumo.push({ ...item, situacaoFinal: 'preco_diferente', motivoFinal: `site tem R$ ${statusSite.precoSite} — conferir na nota` });
        locais.log(`PRECO_DIFERENTE ${item.id} painel=${item.preco} site=${statusSite.precoSite} (não lançado)`);
        console.log(`⚠️  ${item.id}: o site já tem esta operação com preço R$ ${statusSite.precoSite} (painel R$ ${item.preco}). Não lancei; confira na nota e corrija um dos lados.`);
        continue;
      }

      const qtdAntes = listaAntes.filter(s => pendentesMod.mesmaOperacaoSite(s, item, 0.01)).length;
      bloquear(estado, item, 'em_andamento'); // se o processo cair no meio, fica bloqueado até alguém conferir
      const resLancar = await site.lancar(nav, mapa, cfg, item);
      if (!resLancar.depoisDeSalvar && !resLancar.ok) { estado.bloqueio = null; locais.gravarEstado(estado); }

      if (resLancar.erroSessao) {
        exitCode = 3;
        locais.log(`SESSAO_EXPIRADA em ${item.id}`);
        break;
      }

      if (resLancar.abortar) {
        qtdFalhou++;
        estado.falhas.push({ quando: locais.dataHoraLocal(), id: item.id, motivo: resLancar.motivo, captura: resLancar.captura || null });
        locais.gravarEstado(estado);
        itensResumo.push({ ...item, situacaoFinal: 'falhou', motivoFinal: resLancar.motivo, captura: resLancar.captura });
        locais.log(`ABORTADO ${item.id} motivo=${resLancar.motivo} captura=${resLancar.captura || '-'}`);
        exitCode = 5;
        break;
      }

      if (!resLancar.ok) {
        if (resLancar.depoisDeSalvar) {
          bloquear(estado, item, resLancar.motivo, resLancar.captura);
          exitCode = 5;
        }
        qtdFalhou++;
        estado.falhas.push({ quando: locais.dataHoraLocal(), id: item.id, motivo: resLancar.motivo, captura: resLancar.captura || null });
        locais.gravarEstado(estado);
        itensResumo.push({ ...item, situacaoFinal: 'falhou', motivoFinal: resLancar.motivo, captura: resLancar.captura });
        locais.log(`FALHOU ${item.id} motivo=${resLancar.motivo} captura=${resLancar.captura || '-'}`);
        if (exitCode === 0) exitCode = 4;
        if (estado.bloqueio) break;
      } else {
        // FR-007: relê a lista e só grava 'lancado' se a contagem subiu exatamente 1.
        await nav.pausa(cfg.pausaAcaoMs);
        const listaDepois = await site.lerLancamentos(nav, mapa, cfg, { ticker: item.ticker });
        const qtdDepois = listaDepois.filter(s => pendentesMod.mesmaOperacaoSite(s, item, 0.01)).length;
        if (qtdDepois !== qtdAntes + 1) {
          const cap = await nav.captura(`${item.ticker}_nao_confirmado`).catch(() => null);
          bloquear(estado, item, `nao_confirmado(antes=${qtdAntes},depois=${qtdDepois})`, cap);
          qtdFalhou++;
          estado.falhas.push({ quando: locais.dataHoraLocal(), id: item.id, motivo: 'nao_confirmado', captura: cap });
          locais.gravarEstado(estado);
          itensResumo.push({ ...item, situacaoFinal: 'falhou', motivoFinal: 'nao_confirmado', captura: cap });
          locais.log(`ABORTADO_NAO_CONFIRMADO ${item.id} antes=${qtdAntes} depois=${qtdDepois} captura=${cap || '-'}`);
          exitCode = 5;
          break;
        }
        estado.bloqueio = null;
        estado.sincronizados[item.id] = {
          quando: locais.dataHoraLocal(),
          resultado: 'lancado',
          digital: item.digital,
          campos: { ticker: item.ticker, tipo: item.tipo, data: item.data, quant: item.quant, preco: item.preco, taxa: item.taxa },
        };
        locais.gravarEstado(estado);
        qtdLancado++;
        itensResumo.push({ ...item, situacaoFinal: 'lancado' });
        locais.log(`LANCADO ${item.id}`);
      }

      if (idx < alvo.length - 1) {
        await nav.pausa(cfg.pausaItemMs);
      }
    }
  } finally {
    await nav.fechar();
  }

  const pendentesRestantes = Math.max(0, classif.pendentes.length - qtdLancado - qtdJaExistia);
  gravarSaidasResumo(cfg, {
    modo: '--confirmar',
    quando: locais.dataHoraLocal(),
    corte: cfg.corte,
    origem: origem.label,
    contagem: {
      lancado: qtdLancado,
      ja_existia: qtdJaExistia,
      pendente_restante: pendentesRestantes,
      falhou: qtdFalhou,
      nao_suportado: qtdNaoSuportado,
      ignorado: classif.ignorados.length,
    },
    itens: [...itensResumo, ...classif.naoSuportados, ...classif.ignorados],
    corrigirAMao: classif.corrigirAMao,
  });

  imprimirBlocoCorrigirAMao(classif.corrigirAMao);
  console.log(`\nConfirmar finalizado: lançados=${qtdLancado}, já_existia=${qtdJaExistia}, falhou=${qtdFalhou}, pendentes_restantes=${pendentesRestantes}.`);
  return exitCode;
}

async function main() {
  let opts;
  try {
    opts = parseArgs(process.argv.slice(2));
  } catch (err) {
    console.error(`Erro de entrada: ${err.message}`);
    process.exit(1);
  }

  let cfg;
  let mapa;
  let estado;
  try {
    locais.garantirPastas();
    cfg = aplicarOverrides(locais.lerConfig(), opts);
    mapa = locais.lerMapa();
    estado = locais.lerEstado();
  } catch (err) {
    console.error(`Erro de configuração/leitura: ${err.message}`);
    process.exit(1);
  }

  if (opts.agendado) {
    const hoje = locais.dataHojeLocal();
    if (estado.ultimaAgendada === hoje) {
      console.log('já rodou hoje');
      locais.log(`AGENDADO pulado (${opts.modo}): já rodou hoje (${hoje}).`);
      process.exit(0);
    }
    // T026: grava ultimaAgendada no início para não insistir várias vezes no mesmo dia em caso de erro.
    estado.ultimaAgendada = hoje;
    locais.gravarEstado(estado);
  }

  try {
    let codigo = 0;
    if (opts.modo === '--simular') {
      codigo = await executarSimular(opts, cfg, mapa, estado);
    } else if (opts.modo === '--relatorio') {
      codigo = await executarRelatorio(opts, cfg, mapa, estado);
    } else if (opts.modo === '--login') {
      codigo = await executarLogin(cfg, mapa);
    } else if (opts.modo === '--inspecionar') {
      codigo = await executarInspecionar(cfg, mapa);
    } else if (opts.modo === '--desbloquear') {
      codigo = await executarDesbloquear(estado);
    } else if (opts.modo === '--confirmar') {
      codigo = await executarConfirmar(opts, cfg, mapa, estado);
    }
    process.exit(codigo);
  } catch (err) {
    const codigo = err && Number.isInteger(err.codigo) ? err.codigo : 1;
    console.error(`Erro (${opts.modo}): ${err.message}`);
    locais.log(`ERRO ${opts.modo} codigo=${codigo} msg=${err.message}`);
    process.exit(codigo);
  }
}

main();
