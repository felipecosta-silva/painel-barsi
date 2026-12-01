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
    // 1. Fonte única de regras carregada (lida dinamicamente de FEHMIR_ALERTAS_REGRAS.rendaFixa)
    const rfCfg = window.FEHMIR_ALERTAS_REGRAS && window.FEHMIR_ALERTAS_REGRAS.rendaFixa;
    check(
      '1. FEHMIR_ALERTAS_REGRAS.rendaFixa presente com régua única válida',
      rfCfg && rfCfg.ipcaMinOportunidade === 7.0 && rfCfg.ipcaMinRara === 7.5 &&
      typeof rfCfg.ipcaEsperado === 'number' && rfCfg.ipcaEsperado > 0 && rfCfg.folgaEmpatePre === 1.5,
      JSON.stringify(rfCfg)
    );

    // 2. Com o dados/tesouro.js atual e rfCfg.ipcaEsperado dinâmico, calcula entrada esperada do IPCA+ e Prefixado
    if (typeof switchMainTab === 'function') switchMainTab('conselheiro');
    if (typeof renderConselheiro === 'function') renderConselheiro();
    await sleep(150);

    const rfBox = document.getElementById('cb-opp-renda-fixa');
    const rfTxt = rfBox ? rfBox.innerText : '';
    const aoVivo = typeof window.fehmirOportunidadesRendaFixa === 'function' ? window.fehmirOportunidadesRendaFixa() : null;
    const limiteEmpate = (rfCfg?.ipcaEsperado || 0) + (rfCfg?.folgaEmpatePre || 0);
    const liveTitulos = (window.FEHMIR_TESOURO && window.FEHMIR_TESOURO.titulos) || [];
    const liveIpca32 = liveTitulos.find(t => t.ticker === 'TESOURO-IPCA-2032');
    const livePre32 = liveTitulos.find(t => t.ticker === 'TESOURO-PRE-2032');
    const esperaIpcaLive = !!(liveIpca32 && Number(liveIpca32.taxaCompra) >= (rfCfg?.ipcaMinOportunidade || 7.0));
    const empatePreLive = (livePre32 && liveIpca32)
      ? (((1 + Number(livePre32.taxaCompra) / 100) / (1 + Number(liveIpca32.taxaCompra) / 100)) - 1) * 100
      : 0;
    const esperaPreLive = !!(livePre32 && liveIpca32 && empatePreLive >= limiteEmpate);
    check(
      '2. Com dados/tesouro.js atual e ipcaEsperado dinâmico, #cb-opp-renda-fixa exibe exatamente os elegíveis + meta 5% + frase fixa',
      !!rfBox && rfTxt.includes('Renda fixa') &&
      (rfTxt.includes('Tesouro IPCA+ 2032') === esperaIpcaLive) &&
      (rfTxt.includes('Tesouro Prefixado 2032') === esperaPreLive) &&
      rfTxt.includes('meta 5%') && rfTxt.includes('Prefixado é aposta (Léo: até ~1/4 da renda fixa); IPCA+ é o escudo. Levar até o vencimento.') &&
      !rfTxt.includes('Educa+') && !rfTxt.includes('Juros Semestrais'),
      `ipcaEsp=${rfCfg?.ipcaEsperado}, limiteEmp=${limiteEmpate.toFixed(2)}, empLive=${empatePreLive.toFixed(2)}, preEsp=${esperaPreLive}, itens=${aoVivo?.itens?.map(i => i.titulo + '=' + i.taxa).join(', ')}`
    );

    // 3. Fixture controlada usando rfCfg.ipcaEsperado dinâmico: testa empate abaixo/acima de (ipcaEsperado + folgaEmpatePre)
    const preTaxaBate = Number((((1 + 7.72 / 100) * (1 + (limiteEmpate + 0.35) / 100) - 1) * 100).toFixed(2));
    window.FEHMIR_TESOURO = {
      atualizado: new Date().toISOString().slice(0, 10),
      ntnbMediana: 7.50,
      titulos: [
        { nome: 'Tesouro IPCA+', ticker: 'TESOURO-IPCA-2032', vencimento: '2032-08-15', taxaCompra: 7.72, puVenda: 3500, puCompra: 3510 },
        { nome: 'Tesouro Prefixado', ticker: 'TESOURO-PRE-2032', vencimento: '2032-01-01', taxaCompra: 14.92, puVenda: 450, puCompra: 452 },
        { nome: 'Tesouro Prefixado', ticker: 'TESOURO-PRE-2033', vencimento: '2033-01-01', taxaCompra: preTaxaBate, puVenda: 420, puCompra: 422 },
        { nome: 'Tesouro IPCA+', ticker: 'TESOURO-IPCA-2045', vencimento: '2045-05-15', taxaCompra: 7.90, puVenda: 1200, puCompra: 1205 },
        { nome: 'Tesouro IPCA+ com Juros Semestrais', ticker: 'TESOURO-IPCA-JS-2035', vencimento: '2035-05-15', taxaCompra: 7.85, puVenda: 4100, puCompra: 4110 },
      ]
    };
    renderConselheiro();
    await sleep(120);
    const resFix = window.fehmirOportunidadesRendaFixa();
    const boxFix = document.getElementById('cb-opp-renda-fixa')?.innerText || '';
    const ipcaObj = resFix.itens.find(x => x.ticker === 'TESOURO-IPCA-2032');
    const pre32Obj = resFix.itens.find(x => x.ticker === 'TESOURO-PRE-2032');
    const pre33Obj = resFix.itens.find(x => x.ticker === 'TESOURO-PRE-2033');
    const emp32 = (((1 + 14.92 / 100) / (1 + 7.72 / 100)) - 1) * 100;
    const pre32Esperado = emp32 >= limiteEmpate;
    check(
      '3. Fixture IPCA+ 7,72% (Rara) e Prefixado dinâmico vs limiteEmpate ignora 2045 e Juros Semestrais',
      ipcaObj?.rara === true &&
      (!!pre32Obj === pre32Esperado) &&
      !!pre33Obj && pre33Obj.empate >= limiteEmpate &&
      !resFix.itens.some(x => x.ticker === 'TESOURO-IPCA-2045' || x.ticker === 'TESOURO-IPCA-JS-2035') &&
      boxFix.includes('Rara') && boxFix.includes('Oportunidade (aposta em inflação)'),
      `limiteEmp=${limiteEmpate.toFixed(2)}, emp32=${emp32.toFixed(3)}, preTaxaBate=${preTaxaBate}, itens=${JSON.stringify(resFix.itens)}`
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
