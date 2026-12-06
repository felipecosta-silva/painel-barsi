// Rodada 44: Premissa de DPA (UNIP6, JHSF3, AXIA3) e regra geral "DPA histórico acima do lucro atual"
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
  const macroAt = window.loadMacro();
  const ntnbAt = Number(macroAt.ntnb || 7.22);

  // 1. UNIP6: setor Commodities/cíclica (margem 20%), usa LPA de meio de ciclo (mediana 5A ≈ 7,05) => teto ≈ 28,9 ± 1, provisório
  const avUnip = u.UNIP6 ? window.fehmirAvaliar(u.UNIP6) : null;
  const unipFix = Object.assign({}, u.UNIP6 || {}, { t: 'UNIP6', setor: 'Industrial', preco: 50.44, dpa5a: 10.0, payout: 50, lpa: 1.20 });
  const avUnipFix = window.fehmirAvaliar(unipFix);
  check(
    '1. UNIP6 reclassificada em Commodities (margem 20%) + LPA meio de ciclo (teto ≈ 28,9 ± 1) e provisória',
    avUnip && avUnip.margemMin === 20 && avUnip.provisorio === true &&
    Math.abs(avUnip.teto - 28.9) <= 1.0 &&
    String(avUnip.provisorioMotivo || '').includes('DPA histórico acima do lucro atual') &&
    String(avUnip.src || '').includes('LPA de meio de ciclo (mediana 5A)') &&
    avUnip.teto < (u.UNIP6.preco || 50.44) &&
    avUnipFix && avUnipFix.provisorio === true && avUnipFix.teto < 50.44,
    `real teto=${avUnip && avUnip.teto}, mMin=${avUnip && avUnip.margemMin}, prov=${avUnip && avUnip.provisorioMotivo}; fix teto=${avUnipFix && avUnipFix.teto}`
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
    '3. AXIA3 sem política fica provisória (21,11); com política cadastrada sai do min histórico (> 40)',
    avAxiaSem && Math.abs(avAxiaSem.teto - 21.11) <= 0.15 && avAxiaSem.provisorio === true &&
    String(avAxiaSem.provisorioMotivo || '').includes('DPA 5A pré-privatização; aguardando política oficial') &&
    avAxiaCom && avAxiaCom.teto > 40 && avAxiaCom.provisorio === false,
    `sem=(teto=${avAxiaSem && avAxiaSem.teto}, prov=${avAxiaSem && avAxiaSem.provisorioMotivo}); com=(teto=${avAxiaCom && avAxiaCom.teto}, prov=${avAxiaCom && avAxiaCom.provisorio})`
  );

  // 4. Controle: TAEE11, BBSE3 (45,72) e ITSA4 ficam iguais
  const avTaee = u.TAEE11 ? window.fehmirAvaliar(u.TAEE11) : null;
  const avBbse = u.BBSE3 ? window.fehmirAvaliar(u.BBSE3) : null;
  const avItsa = u.ITSA4 ? window.fehmirAvaliar(u.ITSA4) : null;
  check(
    '4. Controle TAEE11 (29,25 no HEAD), BBSE3 (45,72) e ITSA4 (15,44) permanecem iguais e sem falso provisório',
    avTaee && Math.abs(avTaee.teto - 29.25) <= 0.15 && !avTaee.provisorio &&
    avBbse && Math.abs(avBbse.teto - 45.72) <= 0.10 && !avBbse.provisorio &&
    avItsa && Math.abs(avItsa.teto - 15.44) <= 0.15 && !avItsa.provisorio,
    `TAEE11=${avTaee && avTaee.teto}, BBSE3=${avBbse && avBbse.teto}, ITSA4=${avItsa && avItsa.teto}`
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
    '6. Cíclicas no fundo do ciclo (KLBN4, GGBR4, RANI3 e fixture FXCIC3) usam mediana 5A e NÃO disparam regra 1',
    avCic && !avCic.provisorio && String(avCic.src || '').includes('LPA de meio de ciclo (mediana 5A)') &&
    avKlbn && Math.abs(avKlbn.teto - 1.61) <= 0.02 && !avKlbn.provisorio &&
    avGgbr && Math.abs(avGgbr.teto - 8.19) <= 0.02 && !avGgbr.provisorio &&
    avRani && Math.abs(avRani.teto - 3.92) <= 0.02 && !avRani.provisorio,
    `FXCIC3 prov=${avCic && avCic.provisorio}, KLBN4=${avKlbn && avKlbn.teto}, GGBR4=${avGgbr && avGgbr.teto}, RANI3=${avRani && avRani.teto}`
  );

  return { falhas: falhasLista.length, falhasLista, casos };
})();
