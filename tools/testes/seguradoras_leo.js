// Rodada 43: Tetos de seguradoras pela régua do Léo (taxa 9% + LPA normalizado na PSSA3)
return (async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const casos = [];
  const falhasLista = [];
  const check = (nome, ok, detalhe) => {
    casos.push({ nome, ok: !!ok, detalhe });
    if (!ok) falhasLista.push(`${nome}: ${detalhe}`);
  };

  await sleep(300);
  const u = typeof window.fehmirUniverso === 'function' ? window.fehmirUniverso() : {};
  const cvmOrigPssa = (window.FEHMIR_FUND_CVM && window.FEHMIR_FUND_CVM.PSSA3)
    ? JSON.parse(JSON.stringify(window.FEHMIR_FUND_CVM.PSSA3))
    : null;
  const ntnbAt = (typeof loadMacro === 'function' && loadMacro().ntnb != null) ? Number(loadMacro().ntnb) : 6.5;

  let compOrig = null;
  let fichaPssaTxt = '';
  let fichaBbseTxt = '';
  try {
    // 1. BBSE3 com LPA 4,73 e payout 87% => taxa 9% e teto 45,7 ± 0,3
    // 26/12/2026: a BBSE3 real tem premissa estrutural (DPA 2027 R$ 3,78) e +1 p.p. de risco do contrato com o BB.
    // Este caso testa só a régua do setor: tira as duas coisas durante a conta e devolve em seguida.
    const bbseFix = Object.assign({}, u.BBSE3 || {}, { t: 'BBSE3', setor: 'Seguradoras', lpa: 4.73, payout: 87, preco: 38.16 });
    const polBbseReal = (window.FEHMIR_POLITICA_DIV || {}).BBSE3;
    const premBbseReal = (window.PREMIO_EMPRESA || {}).BBSE3;
    let avBbse = null;
    try {
      if (window.FEHMIR_POLITICA_DIV) delete window.FEHMIR_POLITICA_DIV.BBSE3;
      if (window.PREMIO_EMPRESA) delete window.PREMIO_EMPRESA.BBSE3;
      avBbse = window.fehmirAvaliar(bbseFix);
    } finally {
      if (polBbseReal !== undefined) window.FEHMIR_POLITICA_DIV.BBSE3 = polBbseReal;
      if (premBbseReal !== undefined) window.PREMIO_EMPRESA.BBSE3 = premBbseReal;
    }
    check(
      '1. BBSE3 (LPA 4,73, payout 87%) => taxa 9%, teto 45,7 ± 0,3 e src com "9% (régua do Léo)"',
      avBbse && avBbse.taxa === 9 && Math.abs(avBbse.teto - 45.7) <= 0.3 && String(avBbse.src || '').includes('9% (régua do Léo)'),
      `teto=${avBbse && avBbse.teto}, taxa=${avBbse && avBbse.taxa}, src=${avBbse && avBbse.src}`
    );

    // Rodada 59 (E): a PSSA3 entrou na lista de compounders (TIR 10A). Os casos 2 e 3 testam a régua do setor,
    // que continua por baixo (é o que vale se ela for reprovada na qualidade): tiro a PSSA3 da lista só aqui.
    compOrig = window.FEHMIR_COMPOUNDERS && Array.isArray(window.FEHMIR_COMPOUNDERS.ativos) ? window.FEHMIR_COMPOUNDERS.ativos : null;
    const comCompounder = compOrig ? window.fehmirAvaliar(Object.assign({}, u.PSSA3 || {}, { t: 'PSSA3' })) : null;
    check(
      '2a. Rodada 59: PSSA3 aprovada usa a TIR 10A e o src mostra a régua do setor por baixo',
      !compOrig || (comCompounder && /Compounder/.test(String(comCompounder.src || '')) && /régua do setor seria/.test(String(comCompounder.src || ''))),
      `src=${comCompounder && comCompounder.src}`
    );
    if (compOrig) window.FEHMIR_COMPOUNDERS.ativos = compOrig.filter(x => x && x.t !== 'PSSA3');
    // 2. PSSA3 com LPA inflado => normalizado e teto < 46
    const pssaInfl = Object.assign({}, u.PSSA3 || {}, { t: 'PSSA3', setor: 'Seguradoras', lpa: 7.50, payout: 57, preco: 45.50 });
    const avPssa = window.fehmirAvaliar(pssaInfl);
    check(
      '2. PSSA3 com LPA inflado (7,50) => usa LPA normalizado, taxa 9% e teto < 46',
      avPssa && avPssa.taxa === 9 && avPssa.teto > 0 && avPssa.teto < 46 &&
      String(avPssa.src || '').includes('9% (régua do Léo)') && String(avPssa.src || '').includes('LPA normalizado'),
      `teto=${avPssa && avPssa.teto}, lpa=${avPssa && avPssa.lpa}, src=${avPssa && avPssa.src}`
    );

    // 3. Fallback da PSSA3 quando LAIR/alíquota 3A indisponíveis => média LPA 3A × (1 + IPCA) e teto < 46
    if (window.FEHMIR_FUND_CVM && window.FEHMIR_FUND_CVM.PSSA3) {
      delete window.FEHMIR_FUND_CVM.PSSA3.lair12m;
      delete window.FEHMIR_FUND_CVM.PSSA3.aliquotaMedia3a;
      delete window.FEHMIR_FUND_CVM.PSSA3.lucro12mNorm;
      delete window.FEHMIR_FUND_CVM.PSSA3.lpaNorm;
      const avPssaFb = window.fehmirAvaliar(pssaInfl);
      check(
        '3. PSSA3 fallback sem LAIR => média LPA 3A × (1 + IPCA) e teto < 46',
        avPssaFb && avPssaFb.teto > 0 && avPssaFb.teto < 46 && String(avPssaFb.src || '').includes('média LPA'),
        `teto=${avPssaFb && avPssaFb.teto}, src=${avPssaFb && avPssaFb.src}`
      );
      window.FEHMIR_FUND_CVM.PSSA3 = JSON.parse(JSON.stringify(cvmOrigPssa));
    }

    if (compOrig) window.FEHMIR_COMPOUNDERS.ativos = compOrig;

    // 4. CXSE3 também com taxa 9% (régua do Léo)
    const avCxse = u.CXSE3 ? window.fehmirAvaliar(u.CXSE3) : null;
    check(
      '4. CXSE3 usa taxa 9% (régua do Léo)',
      avCxse && avCxse.taxa === 9 && String(avCxse.src || '').includes('9% (régua do Léo)'),
      `teto=${avCxse && avCxse.teto}, taxa=${avCxse && avCxse.taxa}, src=${avCxse && avCxse.src}`
    );

    // 5. Transmissora (TAEE11) continua igual (taxa dinâmica ntnb + 1,6% e teto ~ 2,58 / taxa)
    const avTaee = u.TAEE11 ? window.fehmirAvaliar(u.TAEE11) : null;
    const txTaeeEsp = ntnbAt + 1.6;
    const tetoTaeeEsp = 2.58 / (txTaeeEsp / 100);
    check(
      '5. Transmissora TAEE11 inalterada (ntnb + 1,6% e teto 2,58 ÷ taxa)',
      avTaee && Math.abs(avTaee.taxa - txTaeeEsp) < 0.05 && Math.abs(avTaee.teto - tetoTaeeEsp) <= 0.35,
      `teto=${avTaee && avTaee.teto} (esp=${tetoTaeeEsp.toFixed(2)}), taxa=${avTaee && avTaee.taxa}`
    );

    // 6. Captura das Fichas da PSSA3 e BBSE3 na aba Análise mostrando "9% (régua do Léo)"
    if (typeof switchMainTab === 'function' && typeof fehmirAnalisar === 'function') {
      switchMainTab('analise');
      await sleep(150);
      fehmirAnalisar('PSSA3');
      await sleep(300);
      fichaPssaTxt = (document.getElementById('an-out') || document.body).innerText || '';
      fehmirAnalisar('BBSE3');
      await sleep(300);
      fichaBbseTxt = (document.getElementById('an-out') || document.body).innerText || '';
      check(
        '6. Ficha de PSSA3 e BBSE3 mostram "9% (régua do Léo)" no texto do método e DY exigido',
        fichaPssaTxt.includes('taxa 9% (régua do Léo)') && fichaBbseTxt.includes('taxa 9% (régua do Léo)') &&
        fichaPssaTxt.includes('DY exigido: 9% (régua do Léo)') && fichaBbseTxt.includes('DY exigido: 9% (régua do Léo)'),
        `PSSA3_metodo=${fichaPssaTxt.includes('taxa 9% (régua do Léo)')}, PSSA3_dy=${fichaPssaTxt.includes('DY exigido: 9% (régua do Léo)')}, BBSE3_metodo=${fichaBbseTxt.includes('taxa 9% (régua do Léo)')}, BBSE3_dy=${fichaBbseTxt.includes('DY exigido: 9% (régua do Léo)')}`
      );
    }
  } finally {
    if (compOrig) window.FEHMIR_COMPOUNDERS.ativos = compOrig;
    if (window.FEHMIR_FUND_CVM && cvmOrigPssa) {
      window.FEHMIR_FUND_CVM.PSSA3 = cvmOrigPssa;
    }
  }

  return {
    falhas: falhasLista.length,
    falhasLista,
    casos,
    fichaPssaMetodo: fichaPssaTxt.split('\n').filter(l => /Método|DY exigido|Projetivo|LPA normalizado|9%/.test(l)).slice(0, 6),
    fichaBbseMetodo: fichaBbseTxt.split('\n').filter(l => /Método|DY exigido|Projetivo|9%/.test(l)).slice(0, 6),
  };
})();
