// Spec 019: cobertura e concentração de FII, sinal de realizar e troca de FII
const falhas = [];
const ok = (cond, msg) => { if (!cond) falhas.push(msg); };

const R19 = window.REGRAS_019;
ok(R19 && R19.coberturaMin === 0.95 && R19.folegoAmarelo === 6 && R19.folegoVermelho === 3, 'REGRAS_019 cobertura/folego ausente');
ok(R19 && R19.concentracaoMax === 7 && R19.realizarFator === 1.10 && R19.trocaGanhoMinPP === 1.5, 'REGRAS_019 limites ausentes');
ok(R19 && R19.isencaoMes === 20000 && R19.irFii === 0.20 && R19.nucleoRe instanceof RegExp, 'REGRAS_019 isencao/ir/nucleoRe ausentes');
ok(R19 && R19.nucleoRe.test('Bancos') && R19.nucleoRe.test('Seguradoras') && R19.nucleoRe.test('Elétricas') && R19.nucleoRe.test('Água & Saneamento') && R19.nucleoRe.test('Saneamento'), 'nucleoRe regex divergente');

// US5 (T027): TIMS3 com e sem fcl12m; ALOS3 estrutural provisorio
// 26/12/2026: a TIMS3 real virou estrutural (R$ 1,80 em dinheiro). A regra do guidance + pos_guidance (Rodada 59 B.5)
// continua testada com a entrada antiga como fixture, restaurada no fim.
const polTimReal = window.FEHMIR_POLITICA_DIV['TIMS3'];
window.FEHMIR_POLITICA_DIV['TIMS3'] = { tipo: 'politica', desde: '2026-02-25', documento: polTimReal.documento,
  guidance: { ano: 2026, valor_min: 5.3e9, valor_max: 5.5e9 },
  pos_guidance: { payout: 0.90, fonte: 'fixture (entrada antiga da TIMS3)' },
  rever_em: '2027-03-31', acoes_cadastro: polTimReal.acoes_cadastro, fcl12m: JSON.parse(JSON.stringify(polTimReal.fcl12m)) };
if (typeof window.limparCacheTetoOficial === 'function') window.limparCacheTetoOficial();
const tTim = typeof window.tetoOficial === 'function' ? window.tetoOficial('TIMS3') : null;
const reqTim = tTim && (tTim.req || tTim.taxa);
// Rodada 59 (B.5): o guidance de 2026 nao e perpetuo; depois dele vale o payout sustentavel (pos_guidance), entao o teto fica abaixo de 2,23 / taxa.
ok(tTim && tTim.provisorio === false && tTim.teto > 0 && tTim.teto < 0.9 * (2.23 / (reqTim / 100)) && /coberto por caixa livre/i.test(tTim.src || '') && /payout sustent/i.test(tTim.src || ''),
  'TIMS3 com fcl12m falhou: ' + JSON.stringify(tTim && { teto: tTim.teto, req: reqTim, prov: tTim.provisorio, src: tTim.src }));

const origPolTim = JSON.parse(JSON.stringify(window.FEHMIR_POLITICA_DIV['TIMS3']));
const origFundTim = (window.FEHMIR_FUND && window.FEHMIR_FUND['TIMS3']) ? JSON.parse(JSON.stringify(window.FEHMIR_FUND['TIMS3'])) : undefined;
try {
  delete window.FEHMIR_POLITICA_DIV['TIMS3'].fcl12m;
  if (window.FEHMIR_FUND && window.FEHMIR_FUND['TIMS3']) delete window.FEHMIR_FUND['TIMS3'].fcf;
  if (typeof window.limparCacheTetoOficial === 'function') window.limparCacheTetoOficial();
  const tTimSem = window.tetoOficial('TIMS3');
  ok(tTimSem && tTimSem.provisorio === true && /caixa livre/i.test(String(tTimSem.provisorioMotivo || '')),
    'TIMS3 sem fcl12m deveria voltar a provisorio=true: ' + JSON.stringify(tTimSem && { teto: tTimSem.teto, prov: tTimSem.provisorio, m: tTimSem.provisorioMotivo }));
} finally {
  window.FEHMIR_POLITICA_DIV['TIMS3'] = polTimReal; // volta a entrada real (estrutural), não a fixture
  if (window.FEHMIR_FUND) {
    if (origFundTim === undefined) delete window.FEHMIR_FUND['TIMS3'];
    else window.FEHMIR_FUND['TIMS3'] = origFundTim;
  }
  if (typeof window.limparCacheTetoOficial === 'function') window.limparCacheTetoOficial();
}
const tTimReal = window.tetoOficial('TIMS3');
ok(tTimReal && tTimReal.provisorio === false && /recompra de ações NÃO conta/.test(tTimReal.src || ''),
  'TIMS3 real (estrutural R$ 1,80) falhou: ' + JSON.stringify(tTimReal && { teto: tTimReal.teto, prov: tTimReal.provisorio, m: tTimReal.provisorioMotivo }));

const tAlos = typeof window.tetoOficial === 'function' ? window.tetoOficial('ALOS3') : null;
const reqAlos = tAlos && (tAlos.req || tAlos.taxa);
ok(tAlos && tAlos.provisorio === true && Math.abs(tAlos.teto - (2.18 / (reqAlos / 100))) <= 0.05 && /FFO/i.test(String(tAlos.provisorioMotivo || '')),
  'ALOS3 estrutural provisorio falhou: ' + JSON.stringify(tAlos && { teto: tAlos.teto, req: reqAlos, prov: tAlos.provisorio, m: tAlos.provisorioMotivo }));
const sAlosReal = window.fehmirSinalRealizar('ALOS3', 35.0, tAlos, tAlos && tAlos.setorNome, '2026-12-01');
ok(!sAlosReal || !sAlosReal.mostrar, 'ALOS3 nao deve gerar sinal de realizar');

// US3 (T019): Sinal de realizar parte
const tvPetr = window.tetoOficial('PETR4');
const sPetr = window.fehmirSinalRealizar('PETR4', tvPetr.teto * 1.115, tvPetr, tvPetr.setorNome, '2026-12-01');
ok(sPetr && sPetr.mostrar === true && sPetr.acimaPctFmt === '11,5%' && /11,5%/.test(sPetr.texto), 'PETR4 1,115x falhou: ' + JSON.stringify(sPetr));

for (const tkNuc of ['BBSE3', 'ITSA4', 'EGIE3', 'TAEE11', 'SBSP3', 'TRXF11']) {
  const tvN = window.tetoOficial(tkNuc);
  const sN = window.fehmirSinalRealizar(tkNuc, tvN.teto * 1.5, tvN, tvN.setorNome, '2026-12-01');
  ok(!sN || !sN.mostrar, `${tkNuc} a 1,5x nao deveria gerar sinal de realizar: ` + JSON.stringify(sN));
}

const tvTimProv = Object.assign({}, tTim, { provisorio: true, provisorioMotivo: 'caixa livre não conferido' });
const sTimProv = window.fehmirSinalRealizar('TIMS3', tvTimProv.teto * 1.5, tvTimProv, tvTimProv.setorNome, '2026-12-01');
ok(sTimProv && !sTimProv.mostrar && sTimProv.suprimido === true && /caixa livre não conferido/.test(sTimProv.texto),
  'TIMS3 provisorio deveria suprimir com motivo: ' + JSON.stringify(sTimProv));

const origExt = window.carregarExtrato;
try {
  window.carregarExtrato = () => [{ data: '2026-12-01', tipo: 'Venda', ticker: 'VALE3', cat: 'AÇÕES', quant: 100, preco: 180, total: 18000 }];
  const sIsencao = window.fehmirSinalRealizar('PETR4', tvPetr.teto * 1.15, tvPetr, tvPetr.setorNome, '2026-12-01');
  ok(sIsencao && sIsencao.isencaoRestante === 2000 && sIsencao.isencaoTexto === 'R$ 2.000' && /R\$ 2\.000/.test(sIsencao.texto),
    'Isencao com 18k vendidos falhou: ' + JSON.stringify(sIsencao));
} finally {
  window.carregarExtrato = origExt;
}

if (typeof openModal === 'function') {
  openModal('PETR4');
  const txtPetrM = document.getElementById('m-realizar-row')?.innerText || '';
  if (tvPetr && tvPetr.teto && (window.FEHMIR && window.FEHMIR.preco && window.FEHMIR.preco('PETR4')?.preco >= tvPetr.teto * 1.10)) {
    ok(/Realizar parte:/i.test(txtPetrM), 'Modal PETR4 deveria mostrar selo Realizar parte');
  }
  if (typeof closeTicketModal === 'function') closeTicketModal();
}

// US4 (T022): Comparar troca de FII (3 fixtures + guarda de rebalanceamento + sem recorrente)
// Fixture 1 (lucro): atual 10 cotas, PM 80, preco 100 (V=1000, L=200, IR=40, Liq=960), rec 0.60/mes (DY 7.2%); cand preco 100, rec 1.00/mes (DY 12.0%)
// ganhoPP = (960*0.12 - 1000*0.072)/1000 * 100 = (115.2 - 72)/1000 * 100 = +4.32 p.p. >= 1.5 -> vale
const fx1 = window.fehmirTrocaFii(
  { t: 'FX_A11', qtd: 10, pm: 80, preco: 100, recorrente: 0.60, pago: 0.90, vacancia: 2.0, alavancagem: 10.0 },
  { t: 'FX_C11', preco: 100, recorrente: 1.00, pago: 1.00, vacancia: 0.5, alavancagem: 5.0 },
  { classeAcimaMeta: true, motivo: 'qualidade' }
);
ok(fx1 && fx1.vale === true && fx1.ir === 40 && fx1.liquido === 960 && Math.abs(fx1.ganhoPP - 4.32) < 1e-6 && fx1.veredito === 'troca vale (decisão sua)',
  'Fixture 1 troca com lucro falhou: ' + JSON.stringify(fx1));

// Fixture 2 (prejuizo): atual 10 cotas, PM 120, preco 100 (V=1000, Prej=200, IR=0, Liq=1000), DY atual 9.6% -> cand DY 12.0%, ganhoPP = +2.40 p.p.
const fx2 = window.fehmirTrocaFii(
  { t: 'FX_A11', qtd: 10, pm: 120, preco: 100, recorrente: 0.80, pago: 0.80, vacancia: 1.0, alavancagem: 10.0 },
  { t: 'FX_C11', preco: 100, recorrente: 1.00, pago: 1.00, vacancia: 1.0, alavancagem: 8.0 },
  {}
);
ok(fx2 && fx2.vale === true && fx2.ir === 0 && fx2.temPrejuizo === true && fx2.prejuizoACompensar === 200 && Math.abs(fx2.ganhoPP - 2.40) < 1e-6,
  'Fixture 2 troca com prejuizo falhou: ' + JSON.stringify(fx2));

// Fixture 3 (qualidade inferior): ganho em DY (+4.8 p.p.), mas candidato paga mais do que gera e tem vacancia pior
const fx3 = window.fehmirTrocaFii(
  { t: 'FX_A11', qtd: 10, pm: 100, preco: 100, recorrente: 0.60, pago: 0.60, vacancia: 0.5, alavancagem: 5.0 },
  { t: 'FX_C11', preco: 100, recorrente: 1.00, pago: 1.20, vacancia: 4.0, alavancagem: 5.0 },
  {}
);
ok(fx3 && fx3.vale === false && fx3.status === 'nao_vale' && /não vale:/.test(fx3.veredito) && /recorrente < pago|vacância pior/.test(fx3.veredito),
  'Fixture 3 qualidade inferior falhou: ' + JSON.stringify(fx3));

// Rebalanceamento com classe acima da meta -> nao_oferecida
const fxReb = window.fehmirTrocaFii({ t: 'FX_A11', qtd: 10, pm: 80, preco: 100 }, { t: 'FX_C11', preco: 100 }, { classeAcimaMeta: true, motivo: 'rebalancear' });
ok(fxReb && fxReb.status === 'nao_oferecida' && fxReb.vale === false, 'Rebalanceamento falhou: ' + JSON.stringify(fxReb));

// Sem recorrente -> recorrente nao conferido, sem veredito vale
const fxSemRec = window.fehmirTrocaFii(
  { t: 'FX_A11', qtd: 10, pm: 80, preco: 100, recorrente: 0.60, pago: 0.60, vacancia: 1.0, alavancagem: 5.0 },
  { t: 'FX_SEM_REC11', preco: 100, dy12m: 0.14, vacancia: 0.0, alavancagem: 0.0 },
  {}
);
ok(fxSemRec && fxSemRec.vale === false && /recorrente não conferido/i.test(fxSemRec.veredito), 'Sem recorrente falhou: ' + JSON.stringify(fxSemRec));

// UI bloco "Comparar troca" no modal de FII da carteira
if (typeof openModal === 'function') {
  openModal('TRXF11');
  const txtTroca = document.getElementById('m-fii-troca-row')?.innerText || '';
  ok(/Comparar troca/i.test(txtTroca) && /Veredito:/i.test(txtTroca), 'Modal TRXF11 bloco Comparar troca ausente: ' + txtTroca);
  if (typeof closeTicketModal === 'function') closeTicketModal();
}

// US1 (T011): Cobertura e fôlego de FII
const origRes = JSON.parse(JSON.stringify(window.FEHMIR_FII_RESULTADO || {}));
const origConc = JSON.parse(JSON.stringify(window.FEHMIR_FII_CONCENTRACAO || {}));
try {
  const trxf = window.fehmirCoberturaFii('TRXF11', '2026-12-01');
  ok(trxf && trxf.coberturaPct === 68 && trxf.cor === 'vermelho' && trxf.folegoMeses < 1, 'TRXF11 deveria dar 68% vermelho <1 mes: ' + JSON.stringify(trxf));
  const gare = window.fehmirCoberturaFii('GARE11', '2026-12-01');
  // 26/12: GARE11 nov/26 conferido (recorrente 0,088 × pago 0,083 = 106%); verde sem alerta com cobertura >= 100%
  ok(gare && gare.cor === 'verde' && gare.aviso === null && gare.coberturaPct >= 100, 'GARE11 sem alerta: ' + JSON.stringify(gare));
  delete window.FEHMIR_FII_RESULTADO['HGRE11'];
  const hgre = window.fehmirCoberturaFii('HGRE11', '2026-12-01');
  ok(hgre && hgre.status === 'sem_dado' && /sem dado de resultado/i.test(hgre.aviso), 'Sem dado falhou: ' + JSON.stringify(hgre));

  window.FEHMIR_FII_RESULTADO['FXP111'] = [{ mes: '2026-10', tipo: 'papel', reserva: 0.12, pago: 1.00, recorrente: 0.80, conferido: true }];
  const p1 = window.fehmirCoberturaFii('FXP111', '2026-12-01');
  ok(p1 && p1.mesesConsiderados === 1 && p1.coberturaPct === 80 && Math.abs(p1.folegoMeses - 0.6) < 0.01 && p1.cor === 'vermelho', 'Papel 1m falhou: ' + JSON.stringify(p1));

  window.FEHMIR_FII_RESULTADO['FXP311'] = [
    { mes: '2026-08', tipo: 'papel', reserva: 0.50, pago: 1.00, recorrente: 0.70, conferido: true },
    { mes: '2026-09', tipo: 'papel', reserva: 0.50, pago: 1.00, recorrente: 0.90, conferido: true },
    { mes: '2026-10', tipo: 'papel', reserva: 0.50, pago: 1.00, recorrente: 1.10, conferido: true }
  ];
  const p3 = window.fehmirCoberturaFii('FXP311', '2026-12-01');
  ok(p3 && p3.mesesConsiderados === 3 && Math.abs(p3.recorrente - 0.90) < 1e-6 && p3.coberturaPct === 90 && Math.abs(p3.folegoMeses - 5.0) < 0.01 && p3.cor === 'amarelo', 'Papel 3m falhou: ' + JSON.stringify(p3));

  window.FEHMIR_FII_RESULTADO['FXZ11'] = [{ mes: '2026-10', tipo: 'tijolo', reserva: 0.10, pago: 0, recorrente: 0.50, conferido: true }];
  const p0 = window.fehmirCoberturaFii('FXZ11', '2026-12-01');
  ok(p0 && p0.status === 'sem_pagamento' && p0.aviso === 'n/d', 'Pago 0 deveria dar n/d: ' + JSON.stringify(p0));

  window.FEHMIR_FII_RESULTADO['FXN11'] = [{ mes: '2026-10', tipo: 'tijolo', reserva: -0.05, pago: 1.00, recorrente: 0.70, conferido: true }];
  const pn = window.fehmirCoberturaFii('FXN11', '2026-12-01');
  ok(pn && pn.folegoMeses === 0 && pn.cor === 'vermelho', 'Reserva negativa falhou: ' + JSON.stringify(pn));

  window.FEHMIR_FII_RESULTADO['FXA11'] = [{ mes: '2026-06', tipo: 'tijolo', reserva: 0.50, pago: 1.00, recorrente: 0.80, conferido: true }];
  const pa = window.fehmirCoberturaFii('FXA11', '2026-12-01');
  ok(pa && pa.status === 'antigo' && /dado antigo/i.test(pa.aviso), 'Dado >4m falhou: ' + JSON.stringify(pa));

  // US2 (T014): Concentração FII papel
  const cRecr = window.fehmirConcentracaoFii('RECR11');
  ok(cRecr && cRecr.alerta === true && cRecr.cor === 'amarelo' && cRecr.pct > 7 && /Matarazzo/i.test(cRecr.aviso), 'RECR11 conc falhou: ' + JSON.stringify(cRecr));
  window.FEHMIR_FII_CONCENTRACAO['MXRF11_FIX'] = { devedor: 'Pulverizado', pct: 4.0, data: '2026-10', fonte: 'fixture' };
  window.FEHMIR_FII_RESULTADO['MXRF11_FIX'] = [{ mes: '2026-10', tipo: 'papel', reserva: 0.1, pago: 0.1, recorrente: 0.1 }];
  const cOk = window.fehmirConcentracaoFii('MXRF11_FIX');
  ok(cOk && cOk.alerta === false && cOk.aviso === null, 'Conc 4% nao deve alertar: ' + JSON.stringify(cOk));
  const cSem = window.fehmirConcentracaoFii('MXRF11');
  ok(cSem && cSem.papel === true && !cSem.temDado && cSem.aviso === 'maior devedor não informado', 'Papel sem dado conc falhou: ' + JSON.stringify(cSem));

  // UI modal FII (TRXF11 e RECR11) e icone na lista
  if (typeof renderFiis === 'function') renderFiis();
  ok(document.querySelector('#tbody-fiis .fii-saude-ic') !== null, 'Lista de FIIs deveria mostrar icone de saude');
  if (typeof openModal === 'function') {
    openModal('TRXF11');
    const txtTrxf = document.getElementById('m-fii-saude-row')?.innerText || '';
    ok(/Cobertura 68%.*fôlego < 1 mês/i.test(txtTrxf), 'Modal TRXF11 cobertura ausente: ' + txtTrxf);
    openModal('RECR11');
    const txtRecr = document.getElementById('m-fii-saude-row')?.innerText || '';
    ok(/Concentração:.*12,7% do PL/i.test(txtRecr), 'Modal RECR11 concentracao ausente: ' + txtRecr);
    if (typeof closeTicketModal === 'function') closeTicketModal();
  }
} finally {
  window.FEHMIR_FII_RESULTADO = origRes;
  window.FEHMIR_FII_CONCENTRACAO = origConc;
}

return { falhas: falhas.length, detalhes: falhas };
