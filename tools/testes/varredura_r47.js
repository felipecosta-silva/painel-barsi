// Rodada 47 (A–H + Decisão 08/12) e Rodada 50 (BBAS3, WEGE3, ITUB4 Léo)
return (async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const casos = [];
  const falhasLista = [];
  const check = (nome, ok, detalhe) => {
    casos.push({ nome, ok: !!ok, detalhe });
    if (!ok) falhasLista.push(`${nome}: ${detalhe}`);
  };

  await sleep(250);
  if (typeof window.fehmirCarregarMensal === 'function') {
    await new Promise(r => window.fehmirCarregarMensal(r));
  }
  const u = typeof window.fehmirUniverso === 'function' ? window.fehmirUniverso() : {};
  const tetosRef = window.FEHMIR_TETOS || {};
  const bateRef = (tk, av, tol = 0.02) => {
    const ref = tetosRef[tk] && tetosRef[tk].teto;
    return !!(av && ref > 0 && av.teto > 0 && Math.abs(av.teto - ref) / ref <= tol);
  };

  // --- Regra A + Decisão 08/12: Ordinário = dpaAno - dpaAnoExtra; outlier sem dpaAnoExtra > 2,5x; a5 < 3 só Bazin hist ---
  const resOrd = window.fehmirDpaHistoricoLimpo('FXR47A1', {
    dpaAno: { '2021': 1.0, '2022': 1.0, '2023': 1.0, '2024': 1.0, '2025': 5.0 },
    dpaAnoExtra: { '2025': 4.0 }
  });
  const resOut = window.fehmirDpaHistoricoLimpo('FXR47A2', {
    dpaAno: { '2021': 1.0, '2022': 1.0, '2023': 1.0, '2024': 1.0, '2025': 3.5 },
    dpaAnoExtra: {}
  });
  const resNegA = window.fehmirDpaHistoricoLimpo('FXR47A3', {
    dpaAno: { '2021': 1.0, '2022': 1.0, '2023': 1.0, '2024': 1.0, '2025': 2.0 },
    dpaAnoExtra: {}
  });
  const avEmbj = u.EMBJ3 ? window.fehmirAvaliar(u.EMBJ3) : null;
  const avLogg = u.LOGG3 ? window.fehmirAvaliar(u.LOGG3) : null;
  const avDesk = u.DESK3 ? window.fehmirAvaliar(u.DESK3) : null;
  const avCurtoPos = window.fehmirAvaliar({ t: 'FXR47CURTO', setor: 'Bancos', preco: 20.0, a5: 2, dpa5a: 1.0, payout: 50 });
  const avGrahamCurtoNeg = window.fehmirAvaliar({ t: 'FXR47GRAH', setor: 'Industrial', preco: 20.0, a5: 2, lpa: 2.0, vpa: 15.0, roe: 15, payout: 50, dpa5a: 1.0 });
  check(
    'A. Regra A + Decisão 08/12: dpaAno-dpaAnoExtra, outlier >2,5x, EMBJ3>0, DESK3 provisório (a5<3 Bazin hist) e não Graham',
    resOrd && Math.abs(resOrd.dpa - 1.0) < 0.01 && resOrd.anosValidos === 5 &&
    resOut && resOut.excluidos.length === 1 && resOut.anosValidos === 4 &&
    resNegA && resNegA.excluidos.length === 0 && Math.abs(resNegA.dpa - 1.2) < 0.01 &&
    avEmbj && avEmbj.teto > 0 && bateRef('EMBJ3', avEmbj) &&
    avLogg && bateRef('LOGG3', avLogg) &&
    avDesk && avDesk.provisorio === true && String(avDesk.provisorioMotivo || '').includes('histórico de dividendos curto') &&
    avCurtoPos && avCurtoPos.provisorio === true &&
    avGrahamCurtoNeg && !avGrahamCurtoNeg.provisorio,
    `ord=${resOrd && resOrd.dpa}, out=${resOut && resOut.excluidos && resOut.excluidos.length}, negA=${resNegA && resNegA.excluidos && resNegA.excluidos.length}, EMBJ3=${avEmbj && avEmbj.teto}, LOGG3=${avLogg && avLogg.teto}, DESK3_prov=${avDesk && avDesk.provisorio}, curto_prov=${avCurtoPos && avCurtoPos.provisorio}, grah_prov=${avGrahamCurtoNeg && avGrahamCurtoNeg.provisorio}`
  );

  // --- Regra B: Setores corrigidos por override (positivo e negativo) ---
  const esperadosB = [
    ['VBBR3', 'commod'],
    ['SAPR4', 'saneam'],
    ['SAPR11', 'saneam'],
    ['TAEE4', 'transmiss'],
    ['TAEE11', 'transmiss'],
    ['BRAP4', 'holding'],
    ['HBRE3', 'constru'],
    ['RIAA3', 'consumo'],
  ];
  const falhasB = esperadosB.filter(([tk, pat]) => {
    const sb = window.setorDe(u[tk] || { t: tk });
    return !String((sb && sb.nome) || sb || '').toLowerCase().includes(pat);
  });
  const setSemOver = window.setorDe({ t: 'FXR47SEM', setor: 'Bancos' });
  check(
    'B. Setor por override (VBBR3, SAPR, TAEE, BRAP4, HBRE3, RIAA3) e fallback normal fora de override',
    falhasB.length === 0 && String((setSemOver && setSemOver.nome) || '').includes('Bancos'),
    `falhas=${JSON.stringify(falhasB)}, FXR47SEM=${setSemOver && setSemOver.nome}`
  );

  // --- Regra C: P/L normalizado corta LPA 12m > 1,5 × mediana 5A ---
  const avVbbr = u.VBBR3 ? window.fehmirAvaliar(u.VBBR3) : null;
  const origCvmC = window.FEHMIR_FUND_CVM.FXR47C1;
  const origCvmC2 = window.FEHMIR_FUND_CVM.FXR47C2;
  let avCpos = null, avCneg = null;
  try {
    window.FEHMIR_FUND_CVM.FXR47C1 = {
      lpa: 3.0, vpa: 10.0, acoes: 1000, dlEbitda: 1.0,
      lpaAnual: { '2021': 1.0, '2022': 1.0, '2023': 1.0, '2024': 1.0, '2025': 1.0 }
    };
    window.FEHMIR_FUND_CVM.FXR47C2 = {
      lpa: 1.4, vpa: 10.0, acoes: 1000, dlEbitda: 1.0,
      lpaAnual: { '2021': 1.0, '2022': 1.0, '2023': 1.0, '2024': 1.0, '2025': 1.0 }
    };
    avCpos = window.fehmirAvaliar({ t: 'FXR47C1', setor: 'Varejo & Consumo', preco: 12.0, lpa: 3.0, dpa5a: 0.5, a5: 5 });
    avCneg = window.fehmirAvaliar({ t: 'FXR47C2', setor: 'Varejo & Consumo', preco: 12.0, lpa: 1.4, dpa5a: 0.5, a5: 5 });
  } finally {
    if (origCvmC === undefined) delete window.FEHMIR_FUND_CVM.FXR47C1; else window.FEHMIR_FUND_CVM.FXR47C1 = origCvmC;
    if (origCvmC2 === undefined) delete window.FEHMIR_FUND_CVM.FXR47C2; else window.FEHMIR_FUND_CVM.FXR47C2 = origCvmC2;
  }
  check(
    'C. P/L normalizado: VBBR3 bate FEHMIR_TETOS (±2%), fixture LPA12m>1,5×med5A trava em mediana e <=1,5× não trava',
    avVbbr && bateRef('VBBR3', avVbbr) && avVbbr.teto <= 25 &&
    String(avVbbr.setorNome || '').toLowerCase().includes('commod') &&
    avCpos && avCneg && avCpos.teto < avCneg.teto &&
    String(avCpos.src || '').includes('1,5× mediana 5A') &&
    !String(avCneg.src || '').includes('1,5× mediana 5A'),
    `VBBR3=${avVbbr && avVbbr.teto}/${tetosRef.VBBR3 && tetosRef.VBBR3.teto}, pos=${avCpos && avCpos.teto}, neg=${avCneg && avCneg.teto}`
  );

  // --- Regra D: Holding BRAP4 / BRAP3 pelo NAV de VALE3 − 30% + herança de provisório ---
  const avBrap4 = u.BRAP4 ? window.fehmirAvaliar(u.BRAP4) : null;
  const avBrap3 = u.BRAP3 ? window.fehmirAvaliar(u.BRAP3) : null;
  const avVale = u.VALE3 ? window.fehmirAvaliar(u.VALE3) : null;
  check(
    'D. BRAP4 e BRAP3 usam NAV VALE3 - 30%, batem FEHMIR_TETOS (±2%) e herdam provisório da VALE3',
    avBrap4 && bateRef('BRAP4', avBrap4) && String(avBrap4.metodo || '').includes('Holding') &&
    avBrap3 && bateRef('BRAP3', avBrap3) && Math.abs(avBrap4.teto - avBrap3.teto) <= 0.05 &&
    avVale && avBrap4.provisorio === avVale.provisorio &&
    (!avVale.provisorio || String(avBrap4.provisorioMotivo || '').includes('VALE3')),
    `BRAP4=${avBrap4 && avBrap4.teto}(prov=${avBrap4 && avBrap4.provisorio}), BRAP3=${avBrap3 && avBrap3.teto}, VALE3_prov=${avVale && avVale.provisorio}`
  );

  // --- Regra E: Classes/units herdam política (TAEE4 ≈ TAEE11/3) e CVM deduplicada com ações multiplicadas ---
  const avTaee11 = u.TAEE11 ? window.fehmirAvaliar(u.TAEE11) : null;
  const avTaee4 = u.TAEE4 ? window.fehmirAvaliar(u.TAEE4) : null;
  const avAlup3 = u.ALUP3 ? window.fehmirAvaliar(u.ALUP3) : null;
  const avAlup4 = u.ALUP4 ? window.fehmirAvaliar(u.ALUP4) : null;
  const classesEsperadas = ['EVEN3', 'RIAA3', 'HBRE3', 'POMO3', 'BRAP4', 'BRAP3', 'TAEE4', 'TAEE3', 'SAPR3'];
  const faltamCvm = classesEsperadas.filter(tk => !(window.FEHMIR_FUND_CVM && window.FEHMIR_FUND_CVM[tk]));
  check(
    'E. Classes herdam política (TAEE4 ≈ TAEE11/3), CVM expandida em todas as 9 classes e ALUP3/4 sem falso alerta de ações',
    avTaee11 && avTaee4 && bateRef('TAEE4', avTaee4) && Math.abs(avTaee4.teto - avTaee11.teto / 3) <= 0.15 &&
    faltamCvm.length === 0 &&
    avAlup3 && !avAlup3.polAcoesMudou && avAlup4 && !avAlup4.polAcoesMudou,
    `TAEE11/3=${avTaee11 && (avTaee11.teto / 3).toFixed(2)}, TAEE4=${avTaee4 && avTaee4.teto}, faltamCvm=${JSON.stringify(faltamCvm)}`
  );

  // --- Regra F: Graham (queda triYoY > 30% ou dlEbitda > 2,5) e trava de dívida AURE3 sem quebrar TAEE11 ---
  const avPomo4 = u.POMO4 ? window.fehmirAvaliar(u.POMO4) : null;
  const avVamo3 = u.VAMO3 ? window.fehmirAvaliar(u.VAMO3) : null;
  const avAure3 = u.AURE3 ? window.fehmirAvaliar(u.AURE3) : null;
  const origF1 = window.FEHMIR_FUND_CVM.FXR47F1;
  const origF2 = window.FEHMIR_FUND_CVM.FXR47F2;
  let avFpos = null, avFneg = null;
  try {
    window.FEHMIR_FUND_CVM.FXR47F1 = { lpa: 2.0, vpa: 15.0, triYoY: -35, dlEbitda: 1.5, dpaAno: { '2021': 0.4, '2022': 0.4, '2023': 0.4, '2024': 0.4, '2025': 0.4 } };
    window.FEHMIR_FUND_CVM.FXR47F2 = { lpa: 2.0, vpa: 15.0, triYoY: -15, dlEbitda: 1.5, dpaAno: { '2021': 0.4, '2022': 0.4, '2023': 0.4, '2024': 0.4, '2025': 0.4 } };
    avFpos = window.fehmirAvaliar({ t: 'FXR47F1', setor: 'Industrial', preco: 12.0, lpa: 2.0, vpa: 15.0, roe: 15, dpa5a: 0.4, a5: 5 });
    avFneg = window.fehmirAvaliar({ t: 'FXR47F2', setor: 'Industrial', preco: 12.0, lpa: 2.0, vpa: 15.0, roe: 15, dpa5a: 0.4, a5: 5 });
  } finally {
    if (origF1 === undefined) delete window.FEHMIR_FUND_CVM.FXR47F1; else window.FEHMIR_FUND_CVM.FXR47F1 = origF1;
    if (origF2 === undefined) delete window.FEHMIR_FUND_CVM.FXR47F2; else window.FEHMIR_FUND_CVM.FXR47F2 = origF2;
  }
  check(
    'F. POMO4, VAMO3 e AURE3 (dívida > 3,5×) marcados provisório com motivo; TAEE11 ilesa; fixture triYoY -35% trava e -15% não',
    avPomo4 && avPomo4.provisorio === true && bateRef('POMO4', avPomo4) &&
    avVamo3 && avVamo3.provisorio === true && bateRef('VAMO3', avVamo3) &&
    avAure3 && avAure3.provisorio === true && bateRef('AURE3', avAure3) && String(avAure3.provisorioMotivo || '').includes('Dív.Líq/EBITDA') &&
    avTaee11 && !avTaee11.provisorio &&
    avFpos && avFpos.provisorio === true && avFneg && !avFneg.provisorio && avFpos.teto < avFneg.teto,
    `POMO4=${avPomo4 && avPomo4.teto}, VAMO3=${avVamo3 && avVamo3.teto}, AURE3=${avAure3 && avAure3.teto}(${avAure3 && avAure3.provisorioMotivo}), Fpos=${avFpos && avFpos.teto}, Fneg=${avFneg && avFneg.teto}`
  );

  // --- Regra G: FIIs conferidos, sub-setor e recorrência em papel/FOF ---
  const fiisG = ['HSML11', 'BPML11', 'XPLG11', 'FATN11', 'ITRI11', 'MCRE11'];
  const avFiisG = Object.fromEntries(fiisG.map(tk => [tk, u[tk] ? window.fehmirAvaliar(u[tk]) : null]));
  const fiiRes = window.FEHMIR_FII_RESULTADO || {};
  const xplgOut = (Array.isArray(fiiRes.XPLG11) ? fiiRes.XPLG11 : []).find(m => m && m.mes === '2026-10');
  check(
    'G. 6 FIIs conferidos batem FEHMIR_TETOS (±2%), sub-setores FATN11/ITRI11/MCRE11, XPLG11 naoRecorrente=0,09 e papel usa recorrente',
    fiisG.every(tk => bateRef(tk, avFiisG[tk])) &&
    String(avFiisG.FATN11.setorNome || '').includes('Lajes') &&
    String(avFiisG.ITRI11.setorNome || '').includes('Fundo de fundos') &&
    String(avFiisG.MCRE11.setorNome || '').includes('Papel') &&
    fiisG.every(tk => avFiisG[tk].recorrente != null) &&
    !!xplgOut && Math.abs(Number(xplgOut.naoRecorrente) - 0.09) < 0.001 &&
    avFiisG.MCRE11.teto < avFiisG.MCRE11.recorrente.tetoPago,
    `FATN=${avFiisG.FATN11 && avFiisG.FATN11.setorNome}/${avFiisG.FATN11 && avFiisG.FATN11.teto}, ITRI=${avFiisG.ITRI11 && avFiisG.ITRI11.setorNome}/${avFiisG.ITRI11 && avFiisG.ITRI11.teto}, MCRE=${avFiisG.MCRE11 && avFiisG.MCRE11.setorNome}/${avFiisG.MCRE11 && avFiisG.MCRE11.teto}`
  );

  // --- Rodada 50: BBAS3 estrutural, WEGE3 Compounder com benchmarks, ITUB4 Léo 44,85 ---
  const avBbas = u.BBAS3 ? window.fehmirAvaliar(u.BBAS3) : null;
  const avWege = u.WEGE3 ? window.fehmirAvaliar(u.WEGE3) : null;
  const itubLeo = window.FEHMIR_TETOS_LEO && window.FEHMIR_TETOS_LEO.ITUB4;
  check(
    'R50. BBAS3 estrutural provisório, WEGE3 Compounder (IPCA preenchido) e ITUB4 Léo = 44,85',
    avBbas && bateRef('BBAS3', avBbas) && avBbas.provisorio === true &&
    String(avBbas.metodo || '').includes('estrutural') && avBbas.teto < (u.BBAS3.preco || 999) &&
    window.FEHMIR_BENCH && Array.isArray(window.FEHMIR_BENCH.ipca) && window.FEHMIR_BENCH.ipca.length > 0 &&
    avWege && bateRef('WEGE3', avWege) && String(avWege.metodo || '').includes('Compounder') &&
    itubLeo && Math.abs(Number(itubLeo.teto) - 44.85) < 0.01,
    `BBAS3=${avBbas && avBbas.teto}(${avBbas && avBbas.metodo}), WEGE3=${avWege && avWege.teto}(${avWege && avWege.metodo}), ITUB4_LEO=${itubLeo && itubLeo.teto}`
  );

  return { falhas: falhasLista.length, falhasLista, casos };
})();
