// Rodadas 44, 45 e 46: Premissa de DPA (UNIP6, JHSF3, AXIA3, BRBI11, RZTR11, VALE3) e regras de lucro atual / DPA 12m sem LPA / estresse commodity
return (async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const casos = [];
  const falhasLista = [];
  const check = (nome, ok, detalhe) => {
    casos.push({ nome, ok: !!ok, detalhe });
    if (!ok) falhasLista.push(`${nome}: ${detalhe}`);
  };

  await sleep(250);
  const u = typeof window.fehmirUniverso === 'function' ? window.fehmirUniverso() : {};
  const tetosRef = window.FEHMIR_TETOS || {};
  const bateComRef = (t, av, tolPct = 0.01) => {
    const ref = tetosRef[t] && tetosRef[t].teto;
    return !!(av && ref > 0 && Math.abs(av.teto - ref) / ref <= tolPct);
  };
  const macroAt = window.loadMacro();
  const ntnbAt = Number(macroAt.ntnb || 7.22);

  // 1. UNIP6: setor Commodities/cíclica (margem 20%), usa LPA de meio de ciclo => bate com FEHMIR_TETOS ±1%, provisório
  const avUnip = u.UNIP6 ? window.fehmirAvaliar(u.UNIP6) : null;
  const unipFix = Object.assign({}, u.UNIP6 || {}, { t: 'UNIP6', setor: 'Industrial', preco: 50.44, dpa5a: 10.0, payout: 50, lpa: 1.20 });
  const avUnipFix = window.fehmirAvaliar(unipFix);
  check(
    '1. UNIP6 reclassificada em Commodities (margem 20%) + LPA meio de ciclo (bate FEHMIR_TETOS ±1%) e provisória',
    avUnip && avUnip.margemMin === 20 && avUnip.provisorio === true &&
    bateComRef('UNIP6', avUnip) &&
    String(avUnip.provisorioMotivo || '').includes('DPA histórico acima do lucro atual') &&
    String(avUnip.src || '').includes('LPA de meio de ciclo (mediana 5A)') &&
    avUnip.teto < (u.UNIP6.preco || 50.44) &&
    avUnipFix && avUnipFix.provisorio === true && avUnipFix.teto < 50.44,
    `real teto=${avUnip && avUnip.teto}, ref=${tetosRef.UNIP6 && tetosRef.UNIP6.teto}, mMin=${avUnip && avUnip.margemMin}, prov=${avUnip && avUnip.provisorioMotivo}; fix teto=${avUnipFix && avUnipFix.teto}`
  );

  // 2. JHSF3: imobiliária de renda com política 0,83 => taxa ntnb+4%, teto = 0,83/taxa (e 6,97 ± 0,3 a ntnb=7,9%), provisória (2026 encerrado) + VPA CVM
  const avJhsf = u.JHSF3 ? window.fehmirAvaliar(u.JHSF3) : null;
  const taxaJhsfEsp = ntnbAt + 4.0;
  const tetoJhsfEsp = 0.83 / (taxaJhsfEsp / 100);
  const avJhsf79 = window.fehmirTetoAcao(u.JHSF3, Object.assign({}, macroAt, { ntnb: 7.9 }));
  const semPolJhsf = Object.assign({}, window.FEHMIR_POLITICA_DIV || {});
  const origJhsfPol = semPolJhsf.JHSF3;
  delete window.FEHMIR_POLITICA_DIV.JHSF3;
  if (typeof window.limparCacheTetoOficial === 'function') window.limparCacheTetoOficial();
  const avJhsfSemPol = window.fehmirAvaliar(u.JHSF3);
  if (origJhsfPol) window.FEHMIR_POLITICA_DIV.JHSF3 = origJhsfPol;
  if (typeof window.limparCacheTetoOficial === 'function') window.limparCacheTetoOficial();

  check(
    '2. JHSF3 usa política 0,83 (6,97 ± 0,3 a 7,9%), provisória (2026 encerrado) e tem VPA da CVM sem política',
    avJhsf && Math.abs(avJhsf.teto - tetoJhsfEsp) <= 0.05 &&
    avJhsf.provisorio === true &&
    String(avJhsf.provisorioMotivo || '').includes('programa de dividendos 2026 encerrado; aguardando aviso de 2027') &&
    avJhsf79 && Math.abs(avJhsf79.teto - 6.97) <= 0.3 &&
    avJhsfSemPol && !String(avJhsfSemPol.src || '').includes('sem VPA'),
    `atual teto=${avJhsf && avJhsf.teto} (esp=${tetoJhsfEsp.toFixed(2)}), prov=${avJhsf && avJhsf.provisorioMotivo}, a_7.9%=${avJhsf79 && avJhsf79.teto}`
  );

  // 3. AXIA3: sem política => ~21,11 e provisório com motivo; com política cadastrada => sem min histórico
  const avAxiaSem = u.AXIA3 ? window.fehmirAvaliar(u.AXIA3) : null;
  const origAxiaPol = (window.FEHMIR_POLITICA_DIV || {}).AXIA3;
  let avAxiaCom = null;
  try {
    window.FEHMIR_POLITICA_DIV.AXIA3 = {
      tipo: 'estrutural',
      subtipo: 'permanente',
      permitir_acima_hist: true,
      desde: '2026-01-01',
      dpa_projetado: 3.80,
      documento: 'https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&numProtocolo=0&descTipo=IPE&CodigoInstituicao=1',
      data_cadastro: '2026-12-03',
      rever_em: '2027-03-31',
      aprovado_por: 'Fixture'
    };
    if (typeof window.limparCacheTetoOficial === 'function') window.limparCacheTetoOficial();
    avAxiaCom = u.AXIA3 ? window.fehmirAvaliar(u.AXIA3) : null;
  } finally {
    if (origAxiaPol === undefined) delete window.FEHMIR_POLITICA_DIV.AXIA3;
    else window.FEHMIR_POLITICA_DIV.AXIA3 = origAxiaPol;
    if (typeof window.limparCacheTetoOficial === 'function') window.limparCacheTetoOficial();
  }
  check(
    '3. AXIA3 sem política fica provisória e bate FEHMIR_TETOS ±1%; com política cadastrada sai do min histórico (> 40)',
    bateComRef('AXIA3', avAxiaSem) && avAxiaSem.provisorio === true &&
    String(avAxiaSem.provisorioMotivo || '').includes('DPA 5A pré-privatização; aguardando política oficial') &&
    avAxiaCom && avAxiaCom.teto > 40 && avAxiaCom.provisorio === false,
    `sem=(teto=${avAxiaSem && avAxiaSem.teto}, ref=${tetosRef.AXIA3 && tetosRef.AXIA3.teto}, prov=${avAxiaSem && avAxiaSem.provisorioMotivo}); com=(teto=${avAxiaCom && avAxiaCom.teto}, prov=${avAxiaCom && avAxiaCom.provisorio})`
  );

  // 4. Controle: TAEE11, BBSE3 e ITSA4 batem com FEHMIR_TETOS ±1% e sem falso provisório
  const avTaee = u.TAEE11 ? window.fehmirAvaliar(u.TAEE11) : null;
  const avBbse = u.BBSE3 ? window.fehmirAvaliar(u.BBSE3) : null;
  const avItsa = u.ITSA4 ? window.fehmirAvaliar(u.ITSA4) : null;
  check(
    '4. Controle TAEE11, BBSE3 e ITSA4 batem FEHMIR_TETOS ±1% e sem falso provisório',
    bateComRef('TAEE11', avTaee) && !avTaee.provisorio &&
    bateComRef('BBSE3', avBbse) && !avBbse.provisorio &&
    bateComRef('ITSA4', avItsa) && !avItsa.provisorio,
    `TAEE11=${avTaee && avTaee.teto}/${tetosRef.TAEE11 && tetosRef.TAEE11.teto}, BBSE3=${avBbse && avBbse.teto}/${tetosRef.BBSE3 && tetosRef.BBSE3.teto}, ITSA4=${avItsa && avItsa.teto}/${tetosRef.ITSA4 && tetosRef.ITSA4.teto}`
  );

  // 5. Fixture que a regra do item 1 NÃO deve pegar: DPA = 1,2 × (LPA × payout)
  const fixNeg = { t: 'FXNEG3', setor: 'Petróleo', preco: 20.0, lpa: 2.0, vpa: 15.0, roe: 15.0, payout: 50, dpa5a: 1.20 };
  const avNeg = window.fehmirAvaliar(fixNeg);
  const dpaEspNeg = 1.20 * 0.75; // meio de ciclo com haircut 0.75 => 0.90 <= 1.5 * 1.00
  const fixNeg2 = { t: 'FXNEG4', setor: 'Industrial', preco: 20.0, lpa: 2.0, roe: 15.0, payout: 50, dpa5a: 1.20 };
  const avNeg2 = window.fehmirAvaliar(fixNeg2); // Graham sem VPA cai em hist = 1.20 / req (exatamente 1.2x de lpa*pay=1.00)
  check(
    '5. Fixture com DPA = 1,2 × (LPA × payout) NÃO dispara regra do DPA insustentável',
    avNeg && !avNeg.provisorio && avNeg2 && !avNeg2.provisorio &&
    !String(avNeg2.src || '').includes('DPA histórico acima'),
    `FXNEG3 prov=${avNeg && avNeg.provisorio} teto=${avNeg && avNeg.teto}; FXNEG4 prov=${avNeg2 && avNeg2.provisorio} teto=${avNeg2 && avNeg2.teto}`
  );

  // 6. Cíclicas (KLBN4, GGBR4, RANI3 e fixture cíclica): LPA 12m baixo no fundo do ciclo, mas mediana 5A sustenta => regra NÃO pega
  const origCvmCic = window.FEHMIR_FUND_CVM.FXCIC3;
  let avCic = null;
  try {
    window.FEHMIR_FUND_CVM.FXCIC3 = {
      lpa: 0.10, vpa: 10.0, acoes: 1000000,
      lucroAnual: { '2021': 5000000, '2022': 4000000, '2023': 3000000, '2024': 2000000, '2025': 1000000 }
    };
    avCic = window.fehmirAvaliar({ t: 'FXCIC3', setor: 'Siderurgia', preco: 12.0, lpa: 0.10, vpa: 10.0, payout: 50, dpa5a: 1.80 });
  } finally {
    if (origCvmCic === undefined) delete window.FEHMIR_FUND_CVM.FXCIC3;
    else window.FEHMIR_FUND_CVM.FXCIC3 = origCvmCic;
  }
  const avKlbn = u.KLBN4 ? window.fehmirAvaliar(u.KLBN4) : null;
  const avGgbr = u.GGBR4 ? window.fehmirAvaliar(u.GGBR4) : null;
  const avRani = u.RANI3 ? window.fehmirAvaliar(u.RANI3) : null;
  check(
    '6. Cíclicas no fundo do ciclo (KLBN4, GGBR4, RANI3 e fixture FXCIC3) usam mediana 5A, batem FEHMIR_TETOS ±1% e NÃO disparam regra 1',
    avCic && !avCic.provisorio && String(avCic.src || '').includes('LPA de meio de ciclo (mediana 5A)') &&
    bateComRef('KLBN4', avKlbn) && !avKlbn.provisorio &&
    bateComRef('GGBR4', avGgbr) && !avGgbr.provisorio &&
    bateComRef('RANI3', avRani) && !avRani.provisorio,
    `FXCIC3 prov=${avCic && avCic.provisorio}, KLBN4=${avKlbn && avKlbn.teto}/${tetosRef.KLBN4 && tetosRef.KLBN4.teto}, GGBR4=${avGgbr && avGgbr.teto}/${tetosRef.GGBR4 && tetosRef.GGBR4.teto}, RANI3=${avRani && avRani.teto}/${tetosRef.RANI3 && tetosRef.RANI3.teto}`
  );

  // 7. Rodada 45: Ação sem LPA e dpa12 = 0,4 * média => reduz teto para dpa12/taxa e marca provisório
  const fixSemLpaQueda = { t: 'FXSEMLPA1', setor: 'Bancos', preco: 20.0, dpa5a: 2.0, dpa12: 0.8 };
  const avSemLpaQueda = window.fehmirAvaliar(fixSemLpaQueda);
  const espSemLpaQueda = avSemLpaQueda && avSemLpaQueda.req > 0 ? 0.8 / (avSemLpaQueda.req / 100) : null;
  check(
    '7. Rodada 45: Sem LPA e dpa12 = 0,4 × média dispara provisório (60% abaixo) e reduz teto para dpa12/taxa',
    avSemLpaQueda && avSemLpaQueda.provisorio === true &&
    String(avSemLpaQueda.provisorioMotivo || '').includes('dividendo de 12 meses 60% abaixo da média; sem lucro para conferir') &&
    espSemLpaQueda > 0 && Math.abs(avSemLpaQueda.teto - espSemLpaQueda) <= 0.02,
    `teto=${avSemLpaQueda && avSemLpaQueda.teto} esp=${espSemLpaQueda} prov=${avSemLpaQueda && avSemLpaQueda.provisorio} motivo=${avSemLpaQueda && avSemLpaQueda.provisorioMotivo}`
  );

  // 8. Rodada 45: Ação sem LPA e dpa12 = 0,8 * média => não dispara regra
  const fixSemLpaOk = { t: 'FXSEMLPA2', setor: 'Bancos', preco: 20.0, dpa5a: 2.0, dpa12: 1.6 };
  const avSemLpaOk = window.fehmirAvaliar(fixSemLpaOk);
  const espSemLpaOk = avSemLpaOk && avSemLpaOk.req > 0 ? 2.0 / (avSemLpaOk.req / 100) : null;
  check(
    '8. Rodada 45: Sem LPA e dpa12 = 0,8 × média NÃO dispara regra nem reduz teto',
    avSemLpaOk && !avSemLpaOk.provisorio &&
    !String(avSemLpaOk.provisorioMotivo || '').includes('sem lucro para conferir') &&
    espSemLpaOk > 0 && Math.abs(avSemLpaOk.teto - espSemLpaOk) <= 0.02,
    `teto=${avSemLpaOk && avSemLpaOk.teto} esp=${espSemLpaOk} prov=${avSemLpaOk && avSemLpaOk.provisorio}`
  );

  // 9. Rodada 45: BRBI11 sem lucro da CVM => provisorio: true e teto <= preco.
  // Rodada 59 (A.1): a BRBI11 entrou no robo da CVM. A regra da R45 continua testada com a CVM retirada (fixture);
  // o caso real passa a ter LPA/VPA da CVM, sai do provisorio "sem lucro" e bate o FEHMIR_TETOS.
  const cvmBrbiOrig = window.FEHMIR_FUND_CVM && window.FEHMIR_FUND_CVM.BRBI11;
  let avBrbi = null;
  if (u.BRBI11) {
    if (cvmBrbiOrig) delete window.FEHMIR_FUND_CVM.BRBI11;
    try {
      const fixBrbi = Object.assign({}, u.BRBI11, { lpa: null, vpa: null, pl: null, pvp: null, roe: null });
      avBrbi = window.fehmirAvaliar(fixBrbi);
    } finally {
      if (cvmBrbiOrig) window.FEHMIR_FUND_CVM.BRBI11 = cvmBrbiOrig;
    }
  }
  check(
    '9. Rodada 45: BRBI11 sem lucro da CVM (fixture) marca provisório e reduz teto abaixo do preço',
    avBrbi && avBrbi.provisorio === true &&
    String(avBrbi.provisorioMotivo || '').includes('abaixo da média; sem lucro para conferir') &&
    avBrbi.teto > 0 && avBrbi.teto <= (u.BRBI11.preco || 0),
    `BRBI11 teto=${avBrbi && avBrbi.teto}, preco=${u.BRBI11 && u.BRBI11.preco}, prov=${avBrbi && avBrbi.provisorio}, motivo=${avBrbi && avBrbi.provisorioMotivo}`
  );
  const avBrbiReal = u.BRBI11 ? window.fehmirAvaliar(u.BRBI11) : null;
  check(
    '9b. Rodada 59: BRBI11 real usa o lucro da CVM (sem o provisório "sem lucro") e bate FEHMIR_TETOS ±1%',
    avBrbiReal && cvmBrbiOrig && Number(cvmBrbiOrig.lpa) > 0 &&
    !String(avBrbiReal.provisorioMotivo || '').includes('sem lucro para conferir') && bateComRef('BRBI11', avBrbiReal),
    `teto=${avBrbiReal && avBrbiReal.teto}, metodo=${avBrbiReal && avBrbiReal.metodo}, prov=${avBrbiReal && avBrbiReal.provisorio}`
  );

  // 10. Rodada 45 (revisão): Cíclicas ficam fora da regra sem LPA + sem_dividendo_12m em FEHMIR_TETOS_META
  const semCiclicasR45 = ['CMIN3', 'CBAV3', 'SMTO3', 'USIM5'].every(tk => {
    const avC = u[tk] ? window.fehmirAvaliar(u[tk]) : null;
    return avC && avC.S && avC.S.ciclico === true && !String(avC.provisorioMotivo || '').includes('sem lucro para conferir');
  });
  const metaTetos = window.FEHMIR_TETOS_META || {};
  const listaSemDiv = Array.isArray(metaTetos.sem_dividendo_12m) ? metaTetos.sem_dividendo_12m : null;
  check(
    '10. Rodada 45 (revisão): Cíclicas fora da regra sem LPA e FEHMIR_TETOS_META.sem_dividendo_12m presente',
    semCiclicasR45 && Array.isArray(listaSemDiv) && listaSemDiv.length > 0 &&
    ['DXCO3', 'LIGT3', 'PRNR3', 'RAPT4'].some(tk => listaSemDiv.includes(tk)),
    `semCiclicasR45=${semCiclicasR45}, sem_dividendo_12m=${JSON.stringify(listaSemDiv)}`
  );

  // 11. Rodada 46: RZTR11 FII com política estrutural permanente em FEHMIR_POLITICA_DIV e sem alerta de compra
  const avRztr = u.RZTR11 ? window.fehmirAvaliar(u.RZTR11) : null;
  const polRztr = (window.FEHMIR_POLITICA_DIV || {}).RZTR11;
  const espRztr = (avRztr && avRztr.req > 0 && polRztr && polRztr.dpa_projetado > 0)
    ? polRztr.dpa_projetado / (avRztr.req / 100)
    : null;
  const alRegras = window.FEHMIR_ALERTAS_REGRAS || {};
  const rztrSemAlerta = !((alRegras.vigiar || {})['RZTR11']) && !((alRegras.regras || {})['RZTR11']);
  check(
    '11. Rodada 46: RZTR11 lê política estrutural em FII, bate com FEHMIR_TETOS ±1% e segue sem alerta de compra',
    avRztr && espRztr > 0 && avRztr.base_dpa === 'estrutural_permanente' &&
    avRztr.polVigente === true &&
    Math.abs(avRztr.teto - espRztr) <= 0.02 &&
    bateComRef('RZTR11', avRztr) && rztrSemAlerta,
    `RZTR11 teto=${avRztr && avRztr.teto} esp=${espRztr && espRztr.toFixed(2)} ref=${tetosRef.RZTR11 && tetosRef.RZTR11.teto} base=${avRztr && avRztr.base_dpa} semAlerta=${rztrSemAlerta}`
  );

  // 12. Rodada 46: VALE3 aplica estresse do minério a US$ 85/t sobre DCF do Léo (>10% queda => menor + provisório)
  const avVale = u.VALE3 ? window.fehmirAvaliar(u.VALE3) : null;
  const polVale = (window.FEHMIR_POLITICA_DIV || {}).VALE3;
  const ecVale = polVale && polVale.estresse_commodity;
  const cvmVale = (window.FEHMIR_FUND_CVM || {}).VALE3 || {};
  const acVale = cvmVale.acoes || (u.VALE3 && u.VALE3.acoes) || (polVale && polVale.acoes_cadastro) || 0;
  let valeBaseEsp = null;
  let valeEstEsp = null;
  if (polVale && ecVale && acVale > 0) {
    const kV = Number(polVale.k) / 100;
    const gV = Number(polVale.g) / 100;
    valeBaseEsp = (Number(polVale.lucro_projetado) * (1 + gV) / (kV - gV)) / acVale;
    const quedaV = Math.max(0, Number(ecVale.preco_base_usd) - Number(ecVale.preco_estresse_usd));
    const impV = quedaV * Number(ecVale.sensibilidade_ebitda_usd) * (1 - Number(ecVale.ir)) * Number(ecVale.cambio);
    valeEstEsp = ((Number(polVale.lucro_projetado) - impV) * (1 + gV) / (kV - gV)) / acVale;
  }
  check(
    '12. Rodada 46: VALE3 aplica estresse de minério a US$ 85/t, marca provisório e bate FEHMIR_TETOS ±1%',
    avVale && valeEstEsp > 0 && avVale.provisorio === true &&
    String(avVale.provisorioMotivo || '').includes('lucro do DCF supõe minério de US$') &&
    String(avVale.provisorioMotivo || '').includes('a US$ 85 o teto é') &&
    avVale.teto < valeBaseEsp && Math.abs(avVale.teto - valeEstEsp) <= 0.02 &&
    bateComRef('VALE3', avVale),
    `VALE3 teto=${avVale && avVale.teto} base=${valeBaseEsp && valeBaseEsp.toFixed(2)} est=${valeEstEsp && valeEstEsp.toFixed(2)} ref=${tetosRef.VALE3 && tetosRef.VALE3.teto} prov=${avVale && avVale.provisorio} motivo=${avVale && avVale.provisorioMotivo}`
  );

  // 13. Rodada 46: Fixture de FII genérico com política estrutural lê dpa_projetado e preserva histórico p/ conferência
  let avFiiFix = null;
  try {
    window.FEHMIR_POLITICA_DIV._FII_EST_TEST = {
      tipo: 'estrutural',
      subtipo: 'permanente',
      dpa_projetado: 9.0,
      documento: 'https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id=0',
      rever_em: '2099-12-31'
    };
    window.FEHMIR_HIST._FII_EST_TEST = { dpa12: 12.0, c: [90] };
    avFiiFix = window.fehmirAvaliar({ t: '_FII_EST_TEST', macro: 'fiis', tipo: 'tijolo', setor: 'FII Tijolo', preco: 90, rend: 1.0 });
  } finally {
    delete window.FEHMIR_POLITICA_DIV._FII_EST_TEST;
    delete window.FEHMIR_HIST._FII_EST_TEST;
  }
  const espFiiFix = avFiiFix && avFiiFix.req > 0 ? 9.0 / (avFiiFix.req / 100) : null;
  const espFiiHist = avFiiFix && avFiiFix.req > 0 ? 12.0 / (avFiiFix.req / 100) : null;
  check(
    '13. Rodada 46: Fixture de FII estrutural calcula teto por dpa_projetado e mantém histórico para conferência',
    avFiiFix && espFiiFix > 0 && avFiiFix.base_dpa === 'estrutural_permanente' &&
    avFiiFix.polVigente === true && !avFiiFix.provisorio &&
    Math.abs(avFiiFix.teto - espFiiFix) <= 0.02 &&
    Math.abs(avFiiFix.hist - espFiiHist) <= 0.02 &&
    String(avFiiFix.src || '').includes('só conferência'),
    `fixture teto=${avFiiFix && avFiiFix.teto} esp=${espFiiFix && espFiiFix.toFixed(2)} hist=${avFiiFix && avFiiFix.hist} base=${avFiiFix && avFiiFix.base_dpa}`
  );

  return { falhas: falhasLista.length, falhasLista, casos };
})();
