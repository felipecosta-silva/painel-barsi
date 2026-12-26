// Spec 020 (revisão 26/12): trava anti-duplicação do robô Investidor10, com site e navegador falsos.
// Cenários: lançamento não confirmado bloqueia; bloqueio recusa o próximo --confirmar; --desbloquear libera;
// lista do site vazia não lança nada; processo que cai no meio deixa bloqueado; caminho feliz lança e limpa.
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawnSync } = require('child_process');

const DIR = path.join(__dirname, '..', 'investidor10');
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'i10trava-'));
const base = path.join(tmp, 'painel-investidor10');
fs.mkdirSync(base, { recursive: true });
const cfg = JSON.parse(fs.readFileSync(path.join(DIR, 'config.modelo.json'), 'utf8'));
cfg.liberado = true; cfg.maxItens = 2; cfg.pausaAcaoMs = [0, 0]; cfg.pausaItemMs = [0, 0];
fs.writeFileSync(path.join(base, 'config.json'), JSON.stringify(cfg));

const stub = path.join(tmp, 'stub.js');
fs.writeFileSync(stub, `
const path = require('path'); const D = ${JSON.stringify(DIR)}; const cen = process.env.CENARIO;
const lista = [{ ticker: 'ITSA4', tipo: 'Compra', data: '2026-11-24', quant: 5, preco: 12.9 }];
const nav = { captura: async () => null, pausa: async () => {}, fechar: async () => {} };
require.cache[require.resolve(path.join(D, 'navegador.js'))] = { exports: { abrir: async () => nav } };
require.cache[require.resolve(path.join(D, 'site.js'))] = { exports: {
  mapaLeituraFaltantes: () => [], mapaCompleto: () => [], verificarSessao: async () => true,
  lerLancamentos: async (n, m, c, o) => cen === 'vazia' ? [] : lista.filter(x => !o.ticker || x.ticker === o.ticker),
  lancar: async (n, m, c, it) => {
    if (cen === 'crash') throw new Error('caiu no meio');
    if (cen === 'ok') lista.push({ ticker: it.ticker, tipo: it.tipo, data: it.data, quant: it.quant, preco: it.preco });
    return { ok: true };
  } } };
`);

function rodar(cenario, modo) {
  const r = spawnSync(process.execPath, ['-r', stub, path.join(DIR, 'sincronizar.js'), modo,
    '--origem', path.join(__dirname, '..', '..', 'dados', 'lancamentos_assistente.js')], {
    encoding: 'utf8', env: { ...process.env, LOCALAPPDATA: tmp, CENARIO: cenario }, timeout: 60000,
  });
  return { code: r.status, out: (r.stdout || '') + (r.stderr || '') };
}
const estado = () => JSON.parse(fs.readFileSync(path.join(base, 'estado.json'), 'utf8'));
let falhas = 0;
const ok = (cond, msg) => { if (!cond) { falhas++; console.log('FALHA: ' + msg); } };

rodar('x', '--simular');
let r = rodar('naoconf', '--confirmar');
ok(r.code === 5 && estado().bloqueio && /nao_confirmado/.test(estado().bloqueio.motivo), 'não confirmado deve bloquear (exit 5)');
ok(Object.keys(estado().sincronizados).length === 0, 'não confirmado não pode marcar lançado');
r = rodar('ok', '--confirmar');
ok(r.code === 5 && /bloqueado desde/.test(r.out), 'bloqueado deve recusar o próximo --confirmar');
r = rodar('x', '--desbloquear');
ok(r.code === 0 && estado().bloqueio === null, '--desbloquear deve limpar');
r = rodar('vazia', '--confirmar');
ok(r.code === 5 && /veio vazia/.test(r.out) && Object.keys(estado().sincronizados).length === 0, 'lista vazia não lança nada');
r = rodar('crash', '--confirmar');
ok(r.code !== 0 && estado().bloqueio && estado().bloqueio.motivo === 'em_andamento', 'queda no meio deve deixar bloqueado');
rodar('x', '--desbloquear');
r = rodar('ok', '--confirmar');
ok(r.code === 0 && Object.keys(estado().sincronizados).length === 2 && estado().bloqueio === null, 'caminho feliz lança 2 (maxItens) e limpa a trava');

fs.rmSync(tmp, { recursive: true, force: true });
if (falhas) { console.log(`investidor10_trava_test: ${falhas} falha(s)`); process.exit(1); }
console.log('OK: investidor10_trava_test passou (não confirmado, bloqueio, desbloquear, lista vazia, queda no meio, caminho feliz).');
