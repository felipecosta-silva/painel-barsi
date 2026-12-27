// Rodada 20 Parte E + Parte F: Resultado recorrente de FIIs e veredito do Onde Aportar Hoje
return (async () => {
  const orig = JSON.parse(JSON.stringify(window.FEHMIR_FII_RESULTADO || {}));
  const casos = [];
  const falhasLista = [];

  function check(nome, ok, detalhe) {
    casos.push({ nome, ok: !!ok, detalhe });
    if (!ok) falhasLista.push(`${nome}: ${detalhe}`);
  }

  try {
    if (typeof window.limparCacheTetoOficial === 'function') window.limparCacheTetoOficial();

    // Caso 1: TRXF11, BTLG11 e VISC11 com o arquivo real (conferido: true)
    const avTrxf = window.tetoOficial('TRXF11');
    const reqTrxf = avTrxf.req || avTrxf.taxa;
    const tetoEspTrxf = 7.56 / (reqTrxf / 100); // out/26 (id 1371440 pág. 13): R$ 0,63/cota × 12
    const recTrxf = avTrxf.recorrente;
    const avBtlg = window.tetoOficial('BTLG11');
    const avVisc = window.tetoOficial('VISC11');
    check(
      '1. TRXF11, BTLG11 e VISC11 usam resultado recorrente conferido (inflado TRXF11=0,30; VISC11 out–nov/26)',
      avTrxf && Math.abs(avTrxf.teto - tetoEspTrxf) <= 0.02 && recTrxf && Math.abs(recTrxf.inflado - 0.30) <= 0.006 &&
      avBtlg && avBtlg.recorrente && Math.abs(avBtlg.recorrente.recMes - 0.78) <= 0.001 &&
      // Rodada 56 C.2: VISC11 usa a média dos 3 últimos conferidos (set 0,62, out 0,84 e nov 0,71 = 0,7233; dados corrigidos pelo Claude em 25/12)
      avVisc && avVisc.recorrente && Math.abs(avVisc.recorrente.recMes - 0.7233) <= 0.001,
      `TRXF teto=${avTrxf?.teto?.toFixed(2)} (esp=${tetoEspTrxf.toFixed(2)}), inflado=${recTrxf?.inflado?.toFixed(2)}, BTLG=${avBtlg?.recorrente?.recMes}, VISC=${avVisc?.recorrente?.recMes}`
    );

    // Caso 2: GARE11 sem dado continua pelo pago
    const avGare = window.tetoOficial('GARE11');
    const hGare = typeof fehmirObterHist === 'function' ? fehmirObterHist('GARE11') : (window.FEHMIR_HIST && window.FEHMIR_HIST['GARE11']);
    const fiiGare = (typeof FIIS !== 'undefined' ? FIIS.find(f => f.t === 'GARE11') : null) || {};
    const rendaGare = (hGare && hGare.dpa12 > 0) ? hGare.dpa12 : (fiiGare.rend ? fiiGare.rend * 12 : fiiGare.dpa);
    const tetoPagoGare = rendaGare / ((avGare.req || avGare.taxa) / 100);
    check(
      '2. GARE11 sem dado mantém teto pelo pago',
      avGare && !avGare.recorrente && Math.abs(avGare.teto - tetoPagoGare) <= 0.02,
      `teto=${avGare?.teto?.toFixed(2)} (esp=${tetoPagoGare.toFixed(2)}), recorrente=${avGare?.recorrente}`
    );

    // Caso 3: mês fora da janela (hoje = 2027-05-01; o último mês medido é 2026-10) -> null
    const recForaJanela = window.fehmirRecorrenteFii('TRXF11', 10.87, 67.38, 12.2, '2027-05-01');
    check(
      '3. Mês fora da janela de 6 meses retorna null',
      recForaJanela === null,
      `retorno=${JSON.stringify(recForaJanela)}`
    );

    // Caso 4: Fixture com recorrente >= pago -> null (teto não sobe)
    window.FEHMIR_FII_RESULTADO['TEST11'] = [
      { mes: '2026-08', pago: 0.80, recorrente: 0.85, naoRecorrente: 0, origem: 'aluguéis', conferido: true }
    ];
    const recMaior = window.fehmirRecorrenteFii('TEST11', 9.60, 100, 10, '2026-11-03');
    check(
      '4. Recorrente >= pago retorna null',
      recMaior === null,
      `retorno=${JSON.stringify(recMaior)}`
    );

    // Caso 5: Fixture com 2 meses (0,70 e 0,74 gerados, 0,93 pagos) -> recMes 0,72
    window.FEHMIR_FII_RESULTADO['TEST2M11'] = [
      { mes: '2026-07', pago: 0.93, recorrente: 0.70, naoRecorrente: 0.23, origem: 'venda de imóveis', conferido: false },
      { mes: '2026-08', pago: 0.93, recorrente: 0.74, naoRecorrente: 0.19, origem: 'venda de imóveis', conferido: false }
    ];
    const rec2m = window.fehmirRecorrenteFii('TEST2M11', 10.87, 67.38, 12.2, '2026-11-03');
    check(
      '5. Fixture com 2 meses (0,70 e 0,74) -> recMes = 0,72',
      rec2m !== null && Math.abs(rec2m.recMes - 0.72) <= 0.001,
      `recMes=${rec2m?.recMes}`
    );

    // Caso 6: texto da fonte do TRXF11 com R$ 0,30, out/26 e os dois DY calculados pelo preço do dia
    const srcTxt = avTrxf?.src || '';
    const mDy = srcTxt.match(/DY no preço de hoje: ([\d,]+)% pelo recorrente, ([\d,]+)% pelo pago/);
    const paTrxf = typeof window.fehmirPrecoAtivo === 'function' ? window.fehmirPrecoAtivo('TRXF11') : null;
    const pHoje = (paTrxf && paTrxf.preco > 0) ? paTrxf.preco : null;
    const br = x => (x * 100).toFixed(1).replace('.', ',') + '%';
    const mPago = srcTxt.match(/pelo pago seria R\$ ([\d.,]+)\)/), mTaxa = srcTxt.match(/÷ ([\d,]+)% = R\$/);
    const taxaExata = avTrxf && (avTrxf.req || avTrxf.taxa) ? Number(avTrxf.req || avTrxf.taxa) : (mTaxa ? parseFloat(mTaxa[1].replace(',', '.')) : null);
    const pagoAno = (mPago && taxaExata) ? parseFloat(mPago[1].replace('.', '').replace(',', '.')) * taxaExata / 100 : null;
    const dyRecEsp = pHoje ? br(0.63 * 12 / pHoje) : null, dyPagoEsp = (pHoje && pagoAno) ? br(pagoAno / pHoje) : null;
    const temTokens = ['R$ 0,30', 'out/26'].every(tok => srcTxt.includes(tok)) && mDy && (mDy[1] + '%') === dyRecEsp && (mDy[2] + '%') === dyPagoEsp;
    check(
      `6. Texto da fonte do TRXF11 contém R$ 0,30, out/26 e os DY do preço de hoje (${dyRecEsp} e ${dyPagoEsp} a R$ ${pHoje})`,
      temTokens,
      `src="${srcTxt}"`
    );

    // Caso 7 (Parte F): calcularAporteInteligente com R$ 211 só inclui ativos com veredito "Aportar"
    // Fixture: força o preço de TAEE11 para 26,00 (abaixo de compra R$ 27,23 pós-Spec 012) e status 'good' para entrar na cesta
    const taeeItem = (typeof BASE_STOCKS !== 'undefined') ? BASE_STOCKS.find(s => s && s.t === 'TAEE11') : null;
    const pAntTaee = taeeItem ? taeeItem.preco : null;
    const stAntTaee = taeeItem ? taeeItem.status : null;
    if (taeeItem) {
      taeeItem.preco = 26.00;
      taeeItem.status = 'good';
    }
    if (typeof window.limparCacheTetoOficial === 'function') window.limparCacheTetoOficial();

    const inpAp = document.getElementById('smart-aporte-val') || document.getElementById('smart-aporte-input');
    const valAnt = inpAp ? inpAp.value : '300';
    if (inpAp) inpAp.value = '211';
    const resAp = window.calcularAporteInteligente ? window.calcularAporteInteligente() : null;
    const cesta = (resAp && Array.isArray(resAp.cesta)) ? resAp.cesta : [];
    const naoAportar = cesta.filter(item => {
      const v = window.fehmirVeredito({ t: item.t, preco: item.preco });
      return !v || v.label !== 'Aportar';
    });
    const foraTxt = document.getElementById('smart-aporte-fora-cesta')?.textContent || '';
    const pBbse = window.fehmirPrecoAtivo ? window.fehmirPrecoAtivo('BBSE3') : null;
    const verBbse = pBbse && pBbse.preco ? window.fehmirVeredito({ t: 'BBSE3', preco: pBbse.preco }) : null;
    if (inpAp) { inpAp.value = valAnt; window.calcularAporteInteligente(); }
    if (taeeItem) {
      if (pAntTaee != null) taeeItem.preco = pAntTaee;
      if (stAntTaee != null) taeeItem.status = stAntTaee;
    }
    if (typeof window.limparCacheTetoOficial === 'function') window.limparCacheTetoOficial();

    check(
      '7. Parte F: com R$ 211 e TAEE11 a 26,00, ela entra na cesta, nenhum ativo da cesta tem veredito != Aportar e BBSE3 aparece fora da cesta',
      // Rodada 59 (B.7): a BBSE3 ficava fora só porque o aviso de divergência comparava com o DPA de 5A velho (2,67 contra o
      // pago 4,26–4,59 de 2025–26). Agora a regra testada é a geral: quem não tem veredito "Aportar" fica fora da cesta e aparece no texto.
      cesta.length > 0 && cesta.some(x => x.t === 'TAEE11') && naoAportar.length === 0 &&
        // 26/12/2026: com o teto novo a BBSE3 pode ficar "Manter"; o texto "Fora da cesta" só lista quem está em "Conferir teto"
        (verBbse && verBbse.label === 'Aportar' ? true
          : (!cesta.some(x => x.t === 'BBSE3') && (!verBbse || verBbse.label !== 'Conferir teto' || foraTxt.includes('BBSE3')))),
      `cesta=${cesta.map(x => x.t).join(',')}, naoAportar=${naoAportar.map(x => x.t).join(',')}, BBSE3=${verBbse && verBbse.label}, foraTxt="${foraTxt}"`
    );
  } finally {
    window.FEHMIR_FII_RESULTADO = orig;
    if (typeof window.limparCacheTetoOficial === 'function') window.limparCacheTetoOficial();
  }

  return { falhas: falhasLista.length, falhasLista, casos };
})();

