// Rodadas 52 (CSLL dos bancos a 25% a partir de 2027) e 53 (P/L normalizado no fundo do ciclo + Klabin Papel & Embalagens)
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
  const fatorEsperado = window.FATOR_CSLL_BANCOS || Number(((1 - 0.50) / (1 - 0.45)).toFixed(4));

  // --- R52.1: Fixture banco (LPA 10) cai pelo fator vs seguradora (LPA 10) não muda ---
  const origCvmB = window.FEHMIR_FUND_CVM.FXR52B;
  const origCvmS = window.FEHMIR_FUND_CVM.FXR52S;
  let avBanco = null, avSeg = null;
  try {
    window.FEHMIR_FUND_CVM.FXR52B = {
      lpa: 10.0, vpa: 60.0, roe: 16.0, acoes: 1000,
      roeAnual: { '2021': 16, '2022': 16, '2023': 16, '2024': 16, '2025': 16 },
      lpaAnual: { '2021': 10, '2022': 10, '2023': 10, '2024': 10, '2025': 10 }
    };
    window.FEHMIR_FUND_CVM.FXR52S = {
      lpa: 10.0, vpa: 50.0, roe: 16.0, acoes: 1000,
      roeAnual: { '2021': 16, '2022': 16, '2023': 16, '2024': 16, '2025': 16 },
      lpaAnual: { '2021': 10, '2022': 10, '2023': 10, '2024': 10, '2025': 10 }
    };
    avBanco = window.fehmirAvaliar({ t: 'FXR52B', setor: 'Bancos', preco: 50.0, lpa: 10.0, roe: 16.0, payout: 50, a5: 5 });
    avSeg = window.fehmirAvaliar({ t: 'FXR52S', setor: 'Seguradoras', preco: 50.0, lpa: 10.0, roe: 16.0, payout: 50, a5: 5 });
  } finally {
    if (origCvmB === undefined) delete window.FEHMIR_FUND_CVM.FXR52B; else window.FEHMIR_FUND_CVM.FXR52B = origCvmB;
    if (origCvmS === undefined) delete window.FEHMIR_FUND_CVM.FXR52S; else window.FEHMIR_FUND_CVM.FXR52S = origCvmS;
  }
  const tetoSemCsllBanco = avBanco ? (10.0 * (avBanco.pay / 100) * (1 + avBanco.g / 100) / ((avBanco.req - avBanco.g) / 100)) : null;
  const tetoEspBanco = tetoSemCsllBanco != null ? tetoSemCsllBanco * fatorEsperado : null;
  const tetoEspSeg = avSeg ? (10.0 * (avSeg.pay / 100) * (1 + avSeg.g / 100) / ((avSeg.req - avSeg.g) / 100)) : null;
  check(
    'R52.1 Banco com LPA 10 cai pelo fator CSLL; Seguradora com LPA 10 nao muda',
    avBanco && tetoEspBanco > 0 && Math.abs(avBanco.teto - tetoEspBanco) <= 0.02 &&
    String(avBanco.src || '').includes('lucro × 0,909 pela CSLL 25% (aprovada 11/12/26)') &&
    avSeg && tetoEspSeg > 0 && Math.abs(avSeg.teto - tetoEspSeg) <= 0.02 &&
    !String(avSeg.src || '').includes('CSLL 25%'),
    `banco=${avBanco && avBanco.teto?.toFixed(2)} (esp=${tetoEspBanco?.toFixed(2)} semCsll=${tetoSemCsllBanco?.toFixed(2)}) | seg=${avSeg && avSeg.teto?.toFixed(2)} (esp=${tetoEspSeg?.toFixed(2)})`
  );

  // --- R52.2: Bancos reais (ITSA4, BBAS3, ITUB4) e seguradora controle (BBSE3) ---
  const avItsa = u.ITSA4 ? window.fehmirAvaliar(u.ITSA4) : null;
  const avBbas = u.BBAS3 ? window.fehmirAvaliar(u.BBAS3) : null;
  const avItub = u.ITUB4 ? window.fehmirAvaliar(u.ITUB4) : null;
  const avBbse = u.BBSE3 ? window.fehmirAvaliar(u.BBSE3) : null;
  const bateRef = (tk, av, tol = 0.02) => {
    const ref = tetosRef[tk] && tetosRef[tk].teto;
    return !!(av && ref > 0 && av.teto > 0 && Math.abs(av.teto - ref) / ref <= tol);
  };
  check(
    'R52.2 ITSA4 (13,5-15), BBAS3 e ITUB4 trazem CSLL no src e batem FEHMIR_TETOS; BBSE3 inalterada',
    avItsa && avItsa.teto >= 13.5 && avItsa.teto <= 15.0 && bateRef('ITSA4', avItsa) && String(avItsa.src || '').includes('CSLL 25%') &&
    avBbas && bateRef('BBAS3', avBbas) && String(avBbas.src || '').includes('CSLL 25%') &&
    avItub && bateRef('ITUB4', avItub) && String(avItub.src || '').includes('CSLL 25%') &&
    avBbse && bateRef('BBSE3', avBbse) && !String(avBbse.src || '').includes('CSLL 25%'),
    `ITSA4=${avItsa && avItsa.teto}, BBAS3=${avBbas && avBbas.teto}, ITUB4=${avItub && avItub.teto}, BBSE3=${avBbse && avBbse.teto}`
  );

  // --- R53.1: Cíclica no fundo do ciclo com LPA 12m = 0,1 x mediana 5A usa a mediana ---
  const origCvmCic = window.FEHMIR_FUND_CVM.FXR53C;
  let avCicFundo = null;
  try {
    window.FEHMIR_FUND_CVM.FXR53C = {
      lpa: 0.20, vpa: 10.0, acoes: 1000, dlEbitda: 1.0,
      lpaAnual: { '2021': 2.0, '2022': 2.0, '2023': 2.0, '2024': 2.0, '2025': 2.0 }
    };
    avCicFundo = window.fehmirAvaliar({ t: 'FXR53C', setor: 'Varejo & Consumo', preco: 10.0, lpa: 0.20, dpa5a: 0.5, a5: 5 });
  } finally {
    if (origCvmCic === undefined) delete window.FEHMIR_FUND_CVM.FXR53C; else window.FEHMIR_FUND_CVM.FXR53C = origCvmCic;
  }
  const tetoEspCic = avCicFundo ? (0.67 * 2.0 * 0.85 / (avCicFundo.req / 100)) : null; // piso 0,67x mediana x corte do setor (consumo 15%)
  check(
    'R53.1 Cíclica com LPA 12m = 0,1x mediana 5A em P/L normalizado usa a mediana 5A',
    avCicFundo && avCicFundo.metodo === 'P/L normalizado' && tetoEspCic > 0 &&
    Math.abs(avCicFundo.teto - tetoEspCic) <= 0.02 && String(avCicFundo.src || '').includes('0,67× mediana 5A'),
    `teto=${avCicFundo && avCicFundo.teto} (esp=${tetoEspCic?.toFixed(2)}) src=${avCicFundo && avCicFundo.src}`
  );

  // --- R53.2: Klabin em Papel & Embalagens (9%, mediana sem corte, KLBN4 = KLBN3 = KLBN11 / 5) ---
  const avK11 = u.KLBN11 ? window.fehmirAvaliar(u.KLBN11) : null;
  const avK3 = u.KLBN3 ? window.fehmirAvaliar(u.KLBN3) : null;
  const avK4 = u.KLBN4 ? window.fehmirAvaliar(u.KLBN4) : null;
  const mkK11 = Array.isArray(window.FEHMIR_MERCADO) ? window.FEHMIR_MERCADO.find(x => x && x.t === 'KLBN11') : null;
  // Rodada 59 (B.1): meio de ciclo pela MEDIANA dos 5 anos fechados (dpaAno), não pela média dpa5 do mercado.js
  const medK11 = (() => { const da = mkK11 && mkK11.dpaAno; if (!da) return null; const ano = new Date().getFullYear(); const v = [1,2,3,4,5].map(i => Number(da[String(ano - i)]) || 0).sort((x, y) => x - y); return v[2] > 0 ? v[2] : null; })();
  const espK11 = medK11 ? (medK11 / 0.09) : ((mkK11 && mkK11.dpa5 > 0) ? (mkK11.dpa5 / 0.09) : null);
  check(
    'R53.2 Klabin: setor Papel & Embalagens, 9% sem corte, KLBN11 +-2% e KLBN4 = KLBN3 = KLBN11 / 5',
    avK11 && avK3 && avK4 &&
    avK11.setorNome === 'Papel & Embalagens' && avK4.setorNome === 'Papel & Embalagens' &&
    avK11.metodo === 'Bazin de meio de ciclo (mediana 5A, sem corte)' &&
    avK4.metodo === 'Bazin de meio de ciclo (mediana 5A, sem corte)' &&
    espK11 > 0 && Math.abs(avK11.teto - espK11) / espK11 <= 0.02 &&
    Math.abs(avK4.teto - avK3.teto) <= 0.02 &&
    Math.abs(avK4.teto - avK11.teto / 5) <= 0.02 &&
    bateRef('KLBN11', avK11) && bateRef('KLBN3', avK3) && bateRef('KLBN4', avK4),
    `KLBN11=${avK11 && avK11.teto?.toFixed(2)} (esp=${espK11?.toFixed(2)}), KLBN3=${avK3 && avK3.teto?.toFixed(2)}, KLBN4=${avK4 && avK4.teto?.toFixed(2)}`
  );

  return { falhas: falhasLista.length, falhasLista, casos };
})();
