const assert = require('assert');
const fs = require('fs');
const os = require('os');
const path = require('path');

const pendentesMod = require('../investidor10/pendentes');
const locais = require('../investidor10/locais');

const RAIZ = path.resolve(__dirname, '..', '..');
const FIX_DIR = path.join(__dirname, 'fixtures', 'investidor10');

function testarFixture() {
  const lancs = pendentesMod.carregar(path.join(FIX_DIR, 'lancamentos.js'));
  const estado = JSON.parse(fs.readFileSync(path.join(FIX_DIR, 'estado.json'), 'utf8'));
  const siteLista = JSON.parse(fs.readFileSync(path.join(FIX_DIR, 'site_lista.json'), 'utf8'));
  const mapa = locais.lerMapa();
  const cfg = { corte: '2026-12-08', liberar: false };

  const res = pendentesMod.classificar(lancs, estado, cfg, mapa);

  // (a) Corte: item anterior (07/12) e exatamente do dia (08/12) ficam fora de pendentes
  const porIdIgn = new Map(res.ignorados.map(i => [i.id, i]));
  assert.strictEqual(porIdIgn.get('2026-12-07-ITSA4-C-1')?.motivo, 'antes_do_corte');
  assert.strictEqual(porIdIgn.get('2026-12-08-TAEE11-C-1')?.motivo, 'antes_do_corte');

  // (b) Provento, Remessa e ajuste ignorados com motivo
  assert.strictEqual(porIdIgn.get('2026-12-11-MXRF11-P-1')?.motivo, 'provento');
  assert.strictEqual(porIdIgn.get('2026-12-11-REMESSA-1')?.motivo, 'remessa');
  assert.strictEqual(porIdIgn.get('2026-12-12-LOGG3-V-1')?.motivo, 'ajuste');

  // (c) USD, fração e RENDA FIXA viram nao_suportado
  const idsNaoSup = new Set(res.naoSuportados.map(i => i.id));
  assert.ok(idsNaoSup.has('2026-12-18-TESOURO-IPCA-2032-C-1'), 'Renda Fixa deve ser nao_suportado');
  assert.ok(idsNaoSup.has('2026-12-16-SCHD-C-1'), 'ETF USD fracionado deve ser nao_suportado');
  assert.ok(idsNaoSup.has('2026-12-17-BTC-C-1'), 'Cripto deve ser nao_suportado');

  // (d) Sincronizado não volta; alterado e apagado aparecem com antes/depois
  const idsPend = res.pendentes.map(i => i.id);
  assert.ok(!idsPend.includes('2026-12-09-PSSA3-C-1'), 'PSSA3 sincronizado não deve voltar a pendentes');
  assert.strictEqual(res.sincronizados.length, 1);
  assert.strictEqual(res.sincronizados[0].id, '2026-12-09-PSSA3-C-1');

  const porIdCorr = new Map(res.corrigirAMao.map(i => [i.id, i]));
  const alt = porIdCorr.get('2026-12-10-TRXF11-V-1');
  assert.strictEqual(alt?.situacao, 'alterado');
  assert.strictEqual(alt.antes.preco, 51.1);
  assert.strictEqual(alt.depois.preco, 45);
  const apag = porIdCorr.get('2026-12-09-APAGADO-C-1');
  assert.strictEqual(apag?.situacao, 'apagado');
  assert.strictEqual(apag.antes.ticker, 'WEGE3');
  assert.strictEqual(apag.depois, null);

  // (f) Ordem por data (e id quando empate)
  assert.deepStrictEqual(idsPend, [
    '2026-12-14-GGRC11-V-1',
    '2026-12-15-BBSE3-C-1',
    '2026-12-15-BBSE3-C-2',
  ]);

  // (e) Iguais -1/-2 com o site tendo 1 -> 1 ja_existia + 1 faltante
  const comSite = pendentesMod.faltamNoSite(res.pendentes, res.sincronizaveisDepoisDoCorte, siteLista);
  const sitPorId = new Map(comSite.map(i => [i.id, i.situacaoSite]));
  assert.strictEqual(sitPorId.get('2026-12-14-GGRC11-V-1'), 'pendente');
  assert.strictEqual(sitPorId.get('2026-12-15-BBSE3-C-1'), 'ja_existia');
  assert.strictEqual(sitPorId.get('2026-12-15-BBSE3-C-2'), 'pendente');
}

function testarArquivoReal() {
  const realArq = path.join(RAIZ, 'dados', 'lancamentos_assistente.js');
  const lancs = pendentesMod.carregar(realArq);
  const mapa = locais.lerMapa();
  const res = pendentesMod.classificar(lancs, { sincronizados: {} }, { corte: '2026-12-08' }, mapa);

  const idsEsperados = [
    '2026-12-09-BBSE3-C-1',
    '2026-12-09-PSSA3-C-1',
    '2026-12-09-TRXF11-V-1',
    '2026-12-14-ITSA4-C-1',
    '2026-12-23-RECR11-V-1',
    '2026-12-23-RZAG11-V-1',
    '2026-12-23-TRXF11-V-1',
  ];
  const idsObtidos = res.pendentes.map(i => i.id);
  for (const esp of idsEsperados) {
    assert.ok(idsObtidos.includes(esp), `Esperado em pendentes do arquivo real: ${esp}`);
  }
  // Se não entraram novos lançamentos desde a criação da spec, os 7 coincidem exatamente
  if (lancs.filter(x => x.data > '2026-12-08' && ['AÇÕES', 'FIIS'].includes(String(x.cat || '').toUpperCase())).length === 7) {
    assert.deepStrictEqual([...idsObtidos].sort(), [...idsEsperados].sort());
  }
  assert.ok(res.pendentes.every(i => i.data > '2026-12-08'), 'Nada <= 2026-12-08 pode ficar pendente');
  const tesouro = res.ignorados.find(i => i.id === '2026-12-08-TESOURO-IPCA-2032-C-1');
  assert.strictEqual(tesouro?.motivo, 'antes_do_corte');
}

function testarArquivoInvalido() {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'inv10-test-'));
  const arqRuim = path.join(tmpDir, 'sem_var.js');
  try {
    fs.writeFileSync(arqRuim, 'window.OUTRA_VAR = [1, 2, 3];\n', 'utf8');
    assert.throws(() => pendentesMod.carregar(arqRuim), /FEHMIR_LANC_ASSIST/);
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

function testarResumoClaude() {
  const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'inv10-resumo-'));
  const dest = path.join(tmpDir, 'RESUMO.md');
  try {
    const resultadoSintetico = {
      modo: '--simular',
      quando: '2026-12-26T14:00:00',
      corte: '2026-12-08',
      origem: 'C:\\Users\\pessoa\\AppData\\Local\\painel-investidor10\\dados.js',
      carteira: 'Conta principal user' + String.fromCharCode(64) + 'exemplo.com https://investidor10.com.br/carteiras/12345',
      contagem: { lancado: 0, ja_existia: 0, pendente_restante: 1, falhou: 0, nao_suportado: 0, ignorado: 1 },
      itens: [
        { id: '2026-12-09-BBSE3-C-1', data: '2026-12-09', tipo: 'Compra', ticker: 'BBSE3', quant: 1, preco: 35.15, situacao: 'pendente' },
      ],
      corrigirAMao: [
        {
          id: '2026-12-10-TRXF11-V-1',
          situacao: 'alterado',
          antes: { data: '2026-12-10', tipo: 'Venda', ticker: 'TRXF11', quant: 5, preco: 51.1, taxa: 0.09 },
          depois: { data: '2026-12-10', tipo: 'Venda', ticker: 'TRXF11', quant: 5, preco: 45, taxa: 0.09 },
        },
      ],
    };
    locais.gravarResumoClaude(resultadoSintetico, dest);
    const txt = fs.readFileSync(dest, 'utf8');
    assert.ok(txt.includes('BBSE3'), 'Resumo deve incluir ticker pendente');
    assert.ok(txt.includes('Corrigir à mão'), 'Resumo deve incluir bloco corrigir à mão');
    assert.ok(!/LOCALAPPDATA/i.test(txt), 'Resumo não pode mencionar LOCALAPPDATA');
    assert.ok(!txt.includes(String.fromCharCode(64)), 'Resumo não pode conter arroba');
    assert.ok(!/https?:\/\//i.test(txt), 'Resumo não pode conter URL');
    if (process.env.LOCALAPPDATA) {
      assert.ok(!txt.includes(process.env.LOCALAPPDATA), 'Resumo não pode conter caminho LOCALAPPDATA');
    }
  } finally {
    fs.rmSync(tmpDir, { recursive: true, force: true });
  }
}

testarFixture();
testarArquivoReal();
testarArquivoInvalido();
testarResumoClaude();
console.log('OK: investidor10_pendentes_test passou (fixture a-f, real g, erro h, resumo Claude T023).');
