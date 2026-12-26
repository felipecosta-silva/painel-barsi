// Rodada 56: payout realista longe do pago (B), teto de FII pelo recorrente conferido (C) e itens D1–D3
return (async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  for (let i = 0; i < 60 && typeof window.tetoOficial !== 'function'; i++) await sleep(500);
  const casos = [];
  const falhasLista = [];
  const check = (nome, ok, detalhe) => {
    casos.push({ nome, ok: !!ok, detalhe });
    if (!ok) falhasLista.push(`${nome}: ${detalhe}`);
  };
  const limpar = () => { if (typeof window.limparCacheTetoOficial === 'function') window.limparCacheTetoOficial(); };
  const origFii = JSON.parse(JSON.stringify(window.FEHMIR_FII_RESULTADO || {}));
  const origCvm = window.FEHMIR_FUND_CVM ? window.FEHMIR_FUND_CVM.TST56 : undefined;
  const origOd = window.FEHMIR_ALERTAS_REGRAS ? window.FEHMIR_ALERTAS_REGRAS.ordensDia : undefined;
  const ano = new Date().getFullYear();

  try {
    // ---------- B.3: fixture do payout de 12 meses ----------
    window.FEHMIR_FUND_CVM = window.FEHMIR_FUND_CVM || {};
    const lpaAnual = {}; lpaAnual[ano - 4] = 1.6; lpaAnual[ano - 3] = 1.6; lpaAnual[ano - 2] = 2.0;
    window.FEHMIR_FUND_CVM.TST56 = { lpa: 2.0, lpaAnual, acoes: 1e9 };
    const dpaAno = {}; dpaAno[ano - 3] = 1.6; dpaAno[ano - 2] = 1.6; dpaAno[ano - 1] = 0.8;   // 100%, 100%, 40% ⇒ realista 80%; ano fechado 40%
    const hyRet = { dpaAno, dpaAnoExtra: {}, extras: [], lacunas: [], dpa12: 0.8 };   // pago 12m 40% contra realista 80%
    const sNaoCic = { payout: 60, ciclico: false };
    const sCic = { payout: 50, ciclico: true, haircut: 0.75 };
    const proj = { aplicar12m: true };
    const pB1 = window.fehmirCalcularPayoutProprio('TST56', hyRet, sNaoCic, 60, 2.0, proj);
    check('B1. Não cíclica: realista 80%, pago 12m 40% e ano fechado 40% (40 p.p. abaixo) ⇒ usa 40%',
      pB1.payout_proprio === 80 && pB1.payout12m === 40 && pB1.payoutAnoFechado === 40 && pB1.payout12mAplicado === true && pB1.pay === 40 &&
      pB1.payLabel.includes('payout realista 80% → 40% (pago 12m; empresa reteve para investir)'),
      JSON.stringify(pB1));
    const pB2 = window.fehmirCalcularPayoutProprio('TST56', hyRet, sCic, 50, 2.0, proj);
    check('B2. Cíclica (armadilha 51) segue com o payout realista', pB2.pay === 80 && pB2.payout12mAplicado === false, JSON.stringify(pB2));
    const pB3 = window.fehmirCalcularPayoutProprio('TST56', Object.assign({}, hyRet, { dpa12: 1.1 }), sNaoCic, 60, 2.0, proj);
    check('B3. Pago 12m 55% (25 p.p. abaixo, não mais de 25) não muda o payout', pB3.pay === 80 && pB3.payout12m === 55 && !pB3.payout12mAplicado, JSON.stringify(pB3));
    const pB4 = window.fehmirCalcularPayoutProprio('TST56', Object.assign({}, hyRet, { lacunas: [ano] }), sNaoCic, 60, 2.0, proj);
    check('B4. Ano corrente com lacuna no robô: não aplica', pB4.pay === 80 && pB4.payout12m === null, JSON.stringify(pB4));

    const pB6 = window.fehmirCalcularPayoutProprio('TST56', hyRet, sNaoCic, 60, 2.0, { aplicar12m: false });
    check('B6. Método que não é Bazin projetivo (Gordon/DDM) mantém o payout realista', pB6.pay === 80 && pB6.payout12m === 40 && !pB6.payout12mAplicado, JSON.stringify(pB6));
    // B8: pago 12m baixo, mas o ano fechado não confirma (janela de dezembro) ⇒ não aplica
    const lpaB8 = {}; lpaB8[ano - 4] = 2.0; lpaB8[ano - 3] = 2.0; lpaB8[ano - 2] = 2.0;
    window.FEHMIR_FUND_CVM.TST56 = { lpa: 2.0, lpaAnual: lpaB8, acoes: 1e9 };
    const dpaB8 = {}; dpaB8[ano - 3] = 1.5; dpaB8[ano - 2] = 1.5; dpaB8[ano - 1] = 1.5;
    const pB8 = window.fehmirCalcularPayoutProprio('TST56', { dpaAno: dpaB8, dpaAnoExtra: {}, extras: [], lacunas: [], dpa12: 0.8 }, sNaoCic, 60, 2.0, proj);
    check('B8. Pago 12m 40% mas ano fechado 75% (realista 75%) ⇒ não aplica', pB8.pay === 75 && pB8.payout12m === 40 && pB8.payoutAnoFechado === 75 && !pB8.payout12mAplicado, JSON.stringify(pB8));
    limpar();
    const avIt = window.tetoOficial('ITSA4');
    check('B9. ITSA4 (pagamento de dez/25 fora da janela de 12m) não usa o payout de 12m', avIt && !avIt.payout12mAplicado && avIt.teto >= 13.5, `teto=${avIt && avIt.teto}`);
    const avCs = window.tetoOficial('CSMG3');
    check('B7. CSMG3 (Gordon) não usa o payout de 12 meses', avCs && !avCs.payout12mAplicado && !/pago 12m; empresa reteve/.test(avCs.src || ''), `teto=${avCs && avCs.teto}`);

    // EGIE3 real: teto entre R$ 13 e R$ 18, sem sinal de compra
    limpar();
    const avE = window.tetoOficial('EGIE3');
    const pE = window.fehmirPrecoAtivo('EGIE3');
    const verE = window.fehmirVeredito({ t: 'EGIE3', preco: pE && pE.preco });
    check('B5. EGIE3 teto R$ 13–18 pelo pago de 12 meses e sem "Aportar"',
      avE && avE.teto >= 13 && avE.teto <= 18 && avE.payout12mAplicado && /pago 12m; empresa reteve/.test(avE.src) && verE.label !== 'Aportar',
      `teto=${avE && avE.teto}, ver=${verE.label}, src=${avE && avE.src}`);

    // ---------- C.2: média dos últimos 3 meses conferidos ----------
    window.FEHMIR_FII_RESULTADO.TST56 = [
      { mes: '2026-07', pago: 0.84, recorrente: 0.90, naoRecorrente: 0, conferido: true },
      { mes: '2026-08', pago: 0.84, recorrente: 0.95, naoRecorrente: null, conferido: false },
      { mes: '2026-09', pago: 0.84, recorrente: 0.62, naoRecorrente: 0.37, conferido: true },
      { mes: '2026-10', pago: 0.84, recorrente: 0.84, naoRecorrente: 0.48, conferido: true },
      { mes: '2026-11', pago: 0.84, recorrente: 0.71, naoRecorrente: 0.14, conferido: true }
    ];
    const recC = window.fehmirRecorrenteFii('TST56', 10.08, 100, 8.91, '2026-12-25');
    const recEsp = (0.62 + 0.84 + 0.71) / 3;
    const tetoEsp = Math.min(10.08, recEsp * 12) / 0.0891;
    check('C2. Recorrente conferido: média set–nov (0,62; 0,84; 0,71) = 0,723 e teto ≈ R$ 97,4',
      recC && Math.abs(recC.recMes - recEsp) < 1e-9 && Math.abs(recC.teto - tetoEsp) < 1e-6 && recC.base3Conferidos === true &&
      recC.meses.join(',') === '2026-09,2026-10,2026-11',
      `recMes=${recC && recC.recMes}, teto=${recC && recC.teto} (esp ${tetoEsp.toFixed(2)}), meses=${recC && recC.meses}`);
    const stC = window.fehmirStatusRecorrenteFii('TST56', '2026-12-25');
    check('C3a. Não recorrente > 0 nos últimos 12 meses (tijolo) ⇒ aviso de venda de imóveis',
      stC && stC.vendeuImoveis12m && stC.avisoVenda === 'vendeu imóveis nos últimos 12 meses: recorrente pós-venda não comprovado' && !stC.recorrenteNaoConferido,
      JSON.stringify(stC));
    window.FEHMIR_FII_RESULTADO.TST56P = [{ mes: '2026-11', tipo: 'papel', pago: 0.1, recorrente: 0.09, naoRecorrente: 0.01, conferido: true }];
    const stP = window.fehmirStatusRecorrenteFii('TST56P', '2026-12-25');
    check('C3b. FII de papel com não recorrente não ganha aviso de venda de imóveis', stP && !stP.vendeuImoveis12m, JSON.stringify(stP));

    // VISC11 real (nov/26 conferido gravado nesta rodada)
    limpar();
    const avV = window.tetoOficial('VISC11');
    // Rodada 59: a regra da R56 é a média dos 3 últimos conferidos (set 0,62 · out 0,84 · nov 0,71 = 0,7233); o 0,765 antigo era só out–nov
    // e já falhava no HEAD e699c56 (teto 97,40 no tetos.js regerado com o código do HEAD).
    check('C3c. VISC11: base set–nov/26 conferidos (3 últimos), aviso de venda no src e sem selo',
      avV && avV.recorrente && Math.abs(avV.recorrente.recMes - (0.62 + 0.84 + 0.71) / 3) < 0.001 && avV.avisoVendaImoveis && !avV.seloRecorrente &&
      avV.src.startsWith('⚠️ vendeu imóveis nos últimos 12 meses'),
      `teto=${avV && avV.teto}, recMes=${avV && avV.recorrente && avV.recorrente.recMes}, src=${avV && avV.src.slice(0, 160)}`);

    // C.4: fixture — GARE11 com o último conferido em out/26 (nov sem conferência) ganha selo, teto pelo pago e sem compra.
    // (26/12: o RG de nov/26 foi conferido nos dados reais; o cenário da R56 passou a ser fixture.)
    const origFiiC4 = window.FEHMIR_FII_RESULTADO;
    const fixC4 = JSON.parse(JSON.stringify(origFiiC4));
    fixC4.GARE11 = fixC4.GARE11.map(m => m.mes === '2026-11' ? Object.assign({}, m, { recorrente: null, naoRecorrente: null, conferido: false }) : m);
    window.FEHMIR_FII_RESULTADO = fixC4; limpar();
    const avG = window.tetoOficial('GARE11');
    const verG = window.fehmirVeredito({ t: 'GARE11', preco: 8.00 });
    const hG = window.fehmirObterHist('GARE11');
    const tetoPagoG = hG.dpa12 / ((avG.req || avG.taxa) / 100);
    check('C4. Fixture GARE11 (nov sem conferência): selo "recorrente não conferido", teto pelo pago, veredito "Conferir teto" a R$ 8,00',
      avG.seloRecorrente === 'recorrente não conferido' && avG.semAlertaCompra === true && Math.abs(avG.teto - tetoPagoG) < 0.02 &&
      verG.label === 'Conferir teto' && avG.src.includes('vendeu imóveis'),
      `selo=${avG.seloRecorrente}, teto=${avG.teto} (pago ${tetoPagoG.toFixed(2)}), ver=${verG.label}`);
    window.FEHMIR_FII_RESULTADO = origFiiC4; limpar();
    // C4b: o tetos.js publicado leva o mesmo selo que o painel calcula com os dados reais (nov/26 conferido ⇒ sem selo)
    const avGr = window.tetoOficial('GARE11');
    const tjs = (window.FEHMIR_TETOS || {}).GARE11 || {};
    check('C4b. tetos.js e painel concordam no selo do GARE11 (dados reais)',
      (tjs.selo || null) === (avGr.seloRecorrente || null) && !!tjs.semAlertaCompra === !!avGr.semAlertaCompra,
      `tetos.js selo=${tjs.selo} sem=${tjs.semAlertaCompra} · painel selo=${avGr.seloRecorrente} sem=${avGr.semAlertaCompra}`);

    // ---------- D1: ordens do dia no cartão do aporte ----------
    window.FEHMIR_ALERTAS_REGRAS.ordensDia = [
      { ticker: 'ZZZZ3', quant: 2, limite: 10.50, ate: '2099-12-31' },
      { ticker: 'YYYY3', quant: 1, limite: 40.00, ate: '2000-01-01' }
    ];
    const rD1 = window.fehmirResumoAporteMes(undefined, new Date().toISOString().slice(0, 10));
    check('D1. Reservado em ordens soma a ordem do dia válida (2 × 10,50) e ignora a vencida',
      rD1.reservadoOrdensDia === 21 && Math.abs(rD1.reservadoOrdens - (rD1.reservadoPainel + 21)) < 0.005 &&
      rD1.ordensDia.length === 1 && rD1.ordensDia[0].t === 'ZZZZ3' && Math.abs(rD1.livre - (rD1.sobra - rD1.reservadoOrdens)) < 0.005,
      JSON.stringify({ r: rD1.reservadoOrdens, p: rD1.reservadoPainel, od: rD1.ordensDia }));
    window.FEHMIR_ALERTAS_REGRAS.ordensDia = origOd;
    if (typeof window.renderCardAporteMes === 'function') window.renderCardAporteMes();

    // ---------- D2: TRXF11 zerado não é "Compra Forte" ----------
    limpar();
    const uT = window.fehmirUniverso().TRXF11;
    const dT = detalharScoreAtivo(uT);
    check('D2. TRXF11 (silenciado e com selo) fica abaixo de 80 e com veredito de compra bloqueada',
      dT && dT.score < 80 && dT.govLimit === true && !/Compra Forte/.test(dT.veredito),
      `score=${dT && dT.score}, veredito=${dT && dT.veredito}, bloqueios=${dT && dT.bloqueiosGov}`);

    // ---------- D3: ALOS3 sem diário, mas com mensal ----------
    const svg = document.getElementById('m-cotacao-svg');
    let txtD3 = null;
    if (svg && typeof drawCotacaoChart === 'function') {
      const tkEl = document.getElementById('m-ticker');
      if (tkEl) tkEl.textContent = 'ALOS3';
      drawCotacaoChart(Object.assign({}, window.fehmirUniverso().ALOS3, { t: 'ALOS3' }), '1M');
      for (let i = 0; i < 40 && /consultando/.test(svg.textContent); i++) await sleep(250);   // mensal carrega sob demanda
      txtD3 = svg.textContent;
    }
    const nMes = (window.FEHMIR_HIST_MENSAL && window.FEHMIR_HIST_MENSAL.ALOS3) ? window.FEHMIR_HIST_MENSAL.ALOS3.c.filter(v => v != null).length : 0;
    check('D3. ALOS3: o gráfico diz "sem cotação diária" e cita o histórico mensal, não "sem histórico"',
      txtD3 != null && nMes > 0 && txtD3.includes('Sem cotação diária') && txtD3.includes(nMes + ' meses') && !txtD3.includes('Sem histórico de cotação'),
      `txt=${txtD3}, nMes=${nMes}`);
  } finally {
    window.FEHMIR_FII_RESULTADO = origFii;
    if (origCvm === undefined) { delete window.FEHMIR_FUND_CVM.TST56; } else { window.FEHMIR_FUND_CVM.TST56 = origCvm; }
    if (window.FEHMIR_ALERTAS_REGRAS) window.FEHMIR_ALERTAS_REGRAS.ordensDia = origOd;
    limpar();
  }
  return { falhas: falhasLista.length, falhasLista, casos };
})();
