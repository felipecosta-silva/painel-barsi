// Caminhos locais, configuração, estado atômico, log e resumos do robô Investidor10 (Spec 020).
// Tudo sensível ou local fica em %LOCALAPPDATA%\painel-investidor10\, fora do OneDrive e do Git.
const fs = require('fs');
const path = require('path');

const RAIZ = path.resolve(__dirname, '..', '..');
const MODELO_CONFIG = path.join(__dirname, 'config.modelo.json');
const MAPA_PADRAO = path.join(__dirname, 'mapa_tela.json');
const RESUMO_CLAUDE_PADRAO = path.join(RAIZ, 'estudos', 'investidor10', 'RESUMO.md');

const BASE = path.join(process.env.LOCALAPPDATA || path.join(RAIZ, '.localdata'), 'painel-investidor10');

function pastas(baseDir = BASE) {
  return {
    base: baseDir,
    log: path.join(baseDir, 'log'),
    capturas: path.join(baseDir, 'capturas'),
    inspecao: path.join(baseDir, 'inspecao'),
    chromePerfil: path.join(baseDir, 'chrome-perfil'),
    config: path.join(baseDir, 'config.json'),
    estado: path.join(baseDir, 'estado.json'),
    resumo: path.join(baseDir, 'resumo.md'),
  };
}

function garantirPastas(baseDir = BASE) {
  const p = pastas(baseDir);
  for (const dir of [p.base, p.log, p.capturas, p.inspecao, p.chromePerfil]) {
    fs.mkdirSync(dir, { recursive: true });
  }
  return p;
}

function pad2(n) {
  return String(n).padStart(2, '0');
}

function dataHojeLocal(d = new Date()) {
  return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
}

function dataHoraLocal(d = new Date()) {
  return `${dataHojeLocal(d)} ${pad2(d.getHours())}:${pad2(d.getMinutes())}:${pad2(d.getSeconds())}`;
}

function validarConfig(cfg) {
  if (!cfg || typeof cfg !== 'object') throw new Error('Configuração inválida: objeto JSON esperado.');
  if (typeof cfg.corte !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(cfg.corte)) {
    throw new Error(`Configuração inválida: corte "${cfg.corte}" deve seguir AAAA-MM-DD.`);
  }
  if (typeof cfg.liberado !== 'boolean') {
    throw new Error('Configuração inválida: liberado deve ser booleano (true/false).');
  }
  if (!Number.isInteger(cfg.maxItens) || cfg.maxItens < 0) {
    throw new Error('Configuração inválida: maxItens deve ser inteiro >= 0.');
  }
  for (const k of ['pausaAcaoMs', 'pausaItemMs']) {
    const arr = cfg[k];
    if (!Array.isArray(arr) || arr.length !== 2 || typeof arr[0] !== 'number' || typeof arr[1] !== 'number' || arr[0] < 0 || arr[1] < arr[0]) {
      throw new Error(`Configuração inválida: ${k} deve ser [minMs, maxMs] válido.`);
    }
  }
  if (typeof cfg.headless !== 'boolean') {
    throw new Error('Configuração inválida: headless deve ser booleano.');
  }
  if (typeof cfg.chrome !== 'string' || !cfg.chrome.trim()) {
    throw new Error('Configuração inválida: chrome deve ser o caminho do executável.');
  }
  if (typeof cfg.carteira !== 'string' || !cfg.carteira.trim()) {
    throw new Error('Configuração inválida: carteira deve ser texto não vazio.');
  }
  if (cfg.carteiraUrl !== undefined && cfg.carteiraUrl !== null && typeof cfg.carteiraUrl !== 'string') {
    throw new Error('Configuração inválida: carteiraUrl deve ser string ou null.');
  }
  if (typeof cfg.resumoClaude !== 'boolean') {
    throw new Error('Configuração inválida: resumoClaude deve ser booleano.');
  }
  return cfg;
}

function lerConfig(baseDir = BASE) {
  const p = garantirPastas(baseDir);
  if (!fs.existsSync(p.config)) {
    fs.copyFileSync(MODELO_CONFIG, p.config);
  }
  const raw = fs.readFileSync(p.config, 'utf8');
  return validarConfig(JSON.parse(raw));
}

function lerMapa(caminho = MAPA_PADRAO) {
  return JSON.parse(fs.readFileSync(caminho, 'utf8'));
}

function estadoPadrao() {
  return {
    versao: 1,
    ultimaSimulacao: null,
    ultimaAgendada: null,
    sincronizados: {},
    falhas: [],
    bloqueio: null,
  };
}

function lerEstado(baseDir = BASE) {
  const p = garantirPastas(baseDir);
  if (!fs.existsSync(p.estado)) return estadoPadrao();
  const est = JSON.parse(fs.readFileSync(p.estado, 'utf8'));
  if (!est || typeof est !== 'object') return estadoPadrao();
  return {
    versao: est.versao || 1,
    ultimaSimulacao: est.ultimaSimulacao || null,
    ultimaAgendada: est.ultimaAgendada || null,
    sincronizados: est.sincronizados && typeof est.sincronizados === 'object' ? est.sincronizados : {},
    falhas: Array.isArray(est.falhas) ? est.falhas.slice(-50) : [],
    bloqueio: est.bloqueio || null,
  };
}

function gravarEstado(estado, baseDir = BASE) {
  const p = garantirPastas(baseDir);
  const normalizado = {
    versao: 1,
    ultimaSimulacao: estado.ultimaSimulacao || null,
    ultimaAgendada: estado.ultimaAgendada || null,
    sincronizados: estado.sincronizados || {},
    falhas: Array.isArray(estado.falhas) ? estado.falhas.slice(-50) : [],
    bloqueio: estado.bloqueio || null,
  };
  const tmp = `${p.estado}.tmp`;
  fs.writeFileSync(tmp, JSON.stringify(normalizado, null, 2) + '\n', 'utf8');
  fs.renameSync(tmp, p.estado);
}

function log(linha, baseDir = BASE) {
  const p = garantirPastas(baseDir);
  const agora = new Date();
  const mes = `${agora.getFullYear()}-${pad2(agora.getMonth() + 1)}`;
  const arqLog = path.join(p.log, `${mes}.log`);
  fs.appendFileSync(arqLog, `${dataHoraLocal(agora)} ${linha}\n`, 'utf8');
}

function formatarCampo(c) {
  if (!c) return '—';
  return `${c.data || ''} ${c.tipo || ''} ${c.ticker || ''} ×${c.quant ?? ''} a ${c.preco ?? ''} (taxa ${c.taxa ?? 0})`.trim();
}

function montarTextoResumo(resultado, incluirCaminhosLocais = true) {
  const c = resultado.contagem || {};
  const linhas = [
    `# Resumo Investidor10 (${resultado.modo || '--simular'})`,
    '',
    `- Data/hora: ${resultado.quando || dataHoraLocal()}`,
    `- Corte aplicado: ${resultado.corte || '—'} (data > corte)`,
    `- Origem dos lançamentos: ${resultado.origem || 'local'}`,
    '',
    '## Contagens',
    '',
    `- Lançados: ${c.lancado || 0}`,
    `- Já existiam no site: ${c.ja_existia || 0}`,
    `- Pendentes restantes: ${c.pendente_restante || 0}`,
    `- Falhas: ${c.falhou || 0}`,
    `- Não suportados: ${c.nao_suportado || 0}`,
    `- Ignorados: ${c.ignorado || 0}`,
    '',
  ];

  const itens = Array.isArray(resultado.itens) ? resultado.itens : [];
  if (itens.length) {
    linhas.push('## Itens', '', '| Data | Ticker | Tipo | Quant | Preço | Situação / Motivo |', '|---|---|---|---:|---:|---|');
    for (const it of itens) {
      const sit = it.situacaoFinal || it.situacao || '—';
      const mot = it.motivoFinal || it.motivo || '';
      const extraCap = incluirCaminhosLocais && it.captura ? ` (${it.captura})` : '';
      const obs = mot ? `${sit}: ${mot}${extraCap}` : `${sit}${extraCap}`;
      linhas.push(`| ${it.data} | ${it.ticker} | ${it.tipo} | ${it.quant} | ${it.preco} | ${obs} |`);
    }
    linhas.push('');
  }

  const div = Array.isArray(resultado.corrigirAMao) ? resultado.corrigirAMao : [];
  linhas.push('## Corrigir à mão no site', '');
  if (!div.length) {
    linhas.push('- Nenhuma divergência encontrada.', '');
  } else {
    for (const d of div) {
      if (d.situacao === 'alterado') {
        linhas.push(`- **${d.id} (alterado depois de sincronizado):** antes: ${formatarCampo(d.antes)} → depois: ${formatarCampo(d.depois)}`);
      } else {
        linhas.push(`- **${d.id} (apagado no painel):** apagar à mão no site (${formatarCampo(d.antes)})`);
      }
    }
    linhas.push('');
  }
  return linhas.join('\n');
}

function gravarResumo(resultado, baseDir = BASE) {
  const p = garantirPastas(baseDir);
  const txt = montarTextoResumo(resultado, true);
  fs.writeFileSync(p.resumo, txt, 'utf8');
  return p.resumo;
}

function higienizarParaClaude(txt) {
  // Garante ausência de %LOCALAPPDATA%, caminhos locais do usuário, arrobas e URLs/IDs (FR-022).
  let limpo = String(txt || '');
  if (process.env.LOCALAPPDATA) {
    limpo = limpo.split(process.env.LOCALAPPDATA).join('[local]');
  }
  limpo = limpo.replace(/LOCALAPPDATA/gi, '[local]');
  limpo = limpo.replace(/https?:\/\/\S+/gi, '[link]');
  limpo = limpo.replace(new RegExp('\\x40', 'g'), '');
  return limpo;
}

function gravarResumoClaude(resultado, destino = RESUMO_CLAUDE_PADRAO) {
  fs.mkdirSync(path.dirname(destino), { recursive: true });
  const bruto = montarTextoResumo(resultado, false);
  const seguro = higienizarParaClaude(bruto);
  fs.writeFileSync(destino, seguro, 'utf8');
  return destino;
}

module.exports = {
  RAIZ,
  BASE,
  MODELO_CONFIG,
  MAPA_PADRAO,
  RESUMO_CLAUDE_PADRAO,
  pastas,
  garantirPastas,
  dataHojeLocal,
  dataHoraLocal,
  validarConfig,
  lerConfig,
  lerMapa,
  estadoPadrao,
  lerEstado,
  gravarEstado,
  log,
  montarTextoResumo,
  gravarResumo,
  gravarResumoClaude,
};
