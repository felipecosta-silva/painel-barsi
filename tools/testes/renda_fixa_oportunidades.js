// Rodada 41: Bloco "Renda fixa" no Radar de Oportunidades (#cb-oportunidades)
return (async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const casos = [];
  const falhasLista = [];
  const check = (nome, ok, detalhe) => {
    casos.push({ nome, ok: !!ok, detalhe });
    if (!ok) falhasLista.push(`${nome}: ${detalhe}`);
  };

  const tesOrig = window.FEHMIR_TESOURO ? JSON.parse(JSON.stringify(window.FEHMIR_TESOURO)) : null;

  try {
    // 1. Fonte única de regras carregada
    const rfCfg = window.FEHMIR_ALERTAS_REGRAS && window.FEHMIR_ALERTAS_REGRAS.rendaFixa;
    check(
      '1. FEHMIR_ALERTAS_REGRAS.rendaFixa presente com régua única',
      rfCfg && rfCfg.ipcaMinOportunidade === 7.0 && rfCfg.ipcaMinRara === 7.5 && rfCfg.ipcaEsperado === 4.6 && rfCfg.folgaEmpatePre === 1.5,
      JSON.stringify(rfCfg)
    );

    // 2. Com o dados/tesouro.js atual (27/11/2026), bloco Renda fixa aparece no #cb-oportunidades com IPCA+ 2032 e PRE-2032
    if (typeof switchMainTab === 'function') switchMainTab('conselheiro');
    if (typeof renderConselheiro === 'function') renderConselheiro();
    await sleep(150);

    const rfBox = document.getElementById('cb-opp-renda-fixa');
    const rfTxt = rfBox ? rfBox.innerText : '';
    const rfHtml = rfBox ? rfBox.innerHTML : '';
    const aoVivo = typeof window.fehmirOportunidadesRendaFixa === 'function' ? window.fehmirOportunidadesRendaFixa() : null;
    check(
      '2. Com dados/tesouro.js atual, #cb-opp-renda-fixa exibe IPCA+ 2032 e Prefixado 2032 + meta 5% + frase fixa',
      !!rfBox && rfTxt.includes('Renda fixa') && rfTxt.includes('Tesouro IPCA+ 2032') && rfTxt.includes('Tesouro Prefixado 2032') &&
      rfTxt.includes('meta 5%') && rfTxt.includes('Prefixado é aposta (Léo: até ~1/4 da renda fixa); IPCA+ é o escudo. Levar até o vencimento.') &&
      !rfTxt.includes('Educa+') && !rfTxt.includes('Juros Semestrais'),
      `itens=${aoVivo?.itens?.map(i => i.titulo + '=' + i.taxa).join(', ')} | txt=${rfTxt.slice(0, 220)}`
    );

    // 3. Fixture controlada: IPCA+ 2032 = 7,72% (Rara) e Prefixado 2032 = 14,92% (empate 6,68% >= 6,1%)
    window.FEHMIR_TESOURO = {
      atualizado: new Date().toISOString().slice(0, 10),
      ntnbMediana: 7.50,
      titulos: [
        { nome: 'Tesouro IPCA+', ticker: 'TESOURO-IPCA-2032', vencimento: '2032-08-15', taxaCompra: 7.72, puVenda: 3500, puCompra: 3510 },
        { nome: 'Tesouro Prefixado', ticker: 'TESOURO-PRE-2032', vencimento: '2032-01-01', taxaCompra: 14.92, puVenda: 450, puCompra: 452 },
        { nome: 'Tesouro IPCA+', ticker: 'TESOURO-IPCA-2045', vencimento: '2045-05-15', taxaCompra: 7.90, puVenda: 1200, puCompra: 1205 },
        { nome: 'Tesouro IPCA+ com Juros Semestrais', ticker: 'TESOURO-IPCA-JS-2035', vencimento: '2035-05-15', taxaCompra: 7.85, puVenda: 4100, puCompra: 4110 },
      ]
    };
    renderConselheiro();
    await sleep(120);
    const resFix = window.fehmirOportunidadesRendaFixa();
    const boxFix = document.getElementById('cb-opp-renda-fixa')?.innerText || '';
    const preObj = resFix.itens.find(x => x.ticker === 'TESOURO-PRE-2032');
    const ipcaObj = resFix.itens.find(x => x.ticker === 'TESOURO-IPCA-2032');
    check(
      '3. Fixture IPCA+ 7,72% (Rara) e Prefixado 14,92% (empate 6,68%) ignora 2045 e Juros Semestrais',
      resFix.itens.length === 2 && ipcaObj?.rara === true && preObj && Math.abs(preObj.empate - 6.684) < 0.05 &&
      boxFix.includes('Rara') && boxFix.includes('Oportunidade (aposta em inflação)'),
      `itens=${JSON.stringify(resFix.itens)}`
    );

    // 4. Dados do Tesouro com > 3 dias úteis exibem aviso amarelo "dados do Tesouro de DD/MM" sem esconder
    window.FEHMIR_TESOURO = {
      atualizado: '2026-11-20',
      ntnbMediana: 7.50,
      titulos: [
        { nome: 'Tesouro IPCA+', ticker: 'TESOURO-IPCA-2032', vencimento: '2032-08-15', taxaCompra: 7.72, puVenda: 3500, puCompra: 3510 },
      ]
    };
    const resVelho = window.fehmirOportunidadesRendaFixa('2026-11-27T12:00:00Z');
    renderConselheiro();
    await sleep(120);
    const boxVelho = document.getElementById('cb-opp-renda-fixa')?.innerText || '';
    check(
      '4. Dados > 3 dias úteis exibem aviso amarelo "dados do Tesouro de 20/11" sem esconder a lista',
      resVelho.velho === true && boxVelho.includes('dados do Tesouro de 20/11') && boxVelho.includes('Tesouro IPCA+ 2032'),
      `velho=${resVelho.velho}, idade=${resVelho.idadeUteis}, txt=${boxVelho.slice(0, 220)}`
    );
  } finally {
    window.FEHMIR_TESOURO = tesOrig ? JSON.parse(JSON.stringify(tesOrig)) : undefined;
    if (typeof renderConselheiro === 'function') renderConselheiro();
  }

  return { falhas: falhasLista.length, falhasLista, casos };
})();
