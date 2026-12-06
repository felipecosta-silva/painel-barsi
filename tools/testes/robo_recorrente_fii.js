// Rodada 34 / Spec 011: Robô de resultado recorrente de FIIs (CVM) + fallback recorrente: null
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
  const meta = window.FEHMIR_FII_RESULTADO_META || null;
  const resMap = window.FEHMIR_FII_RESULTADO || {};

  // 1. Cobertura ampliada e sem_cnpj explícito
  check(
    '1. FEHMIR_FII_RESULTADO_META presente com cobertura >= 50 FIIs e sem_cnpj listado',
    meta && meta.total_fiis >= 50 && Array.isArray(meta.sem_cnpj) && Object.keys(resMap).length >= 50,
    `total_fiis=${meta && meta.total_fiis}, sem_cnpj=${meta && meta.sem_cnpj && meta.sem_cnpj.length}`
  );

  // 2. MXRF11: reserva 0.0212 apenas em 2026-09 (meses anteriores null)
  const mxrf = (resMap.MXRF11 || []).filter(m => m.conferido === true);
  const mx09 = mxrf.find(m => m.mes === '2026-09');
  const mxAnt = mxrf.filter(m => m.mes < '2026-09');
  check(
    '2. MXRF11 preserva 12 meses conferido=true com reserva apenas em 2026-09',
    mxrf.length === 12 && mx09 && mx09.reserva === 0.0212 && mxAnt.every(m => m.reserva === null),
    `mxrf_len=${mxrf.length}, 09_res=${mx09 && mx09.reserva}, ant_non_null=${mxAnt.filter(m => m.reserva !== null).length}`
  );

  // 3. TRXF11 e HGBS11 preservam recorrente conferido: true mesmo com histórico CVM ao lado
  const avTrxf = u.TRXF11 ? window.fehmirAvaliar(u.TRXF11) : null;
  const cobTrxf = window.fehmirCoberturaFii('TRXF11', '2026-12');
  const avHgbs = u.HGBS11 ? window.fehmirAvaliar(u.HGBS11) : null;
  check(
    '3. TRXF11 e HGBS11 continuam usando recorrente conferido: true no teto e na cobertura',
    avTrxf && avTrxf.recorrente && Math.abs(avTrxf.recorrente.recMes - 0.63) < 0.01 &&
    cobTrxf && cobTrxf.status === 'critico' && cobTrxf.coberturaPct === 68 &&
    avHgbs && avHgbs.recorrente && Math.abs(avHgbs.recorrente.recMes - 0.123) < 0.01,
    `TRXF11 rec=${avTrxf && avTrxf.recorrente && avTrxf.recorrente.recMes} cob=${cobTrxf && cobTrxf.status}/${cobTrxf && cobTrxf.coberturaPct}%; HGBS11 rec=${avHgbs && avHgbs.recorrente && avHgbs.recorrente.recMes}`
  );

  // 4. FII só com CVM (recorrente: null) ex. HGLG11: não vira 0 e mostra aviso honesto
  const avHglg = u.HGLG11 ? window.fehmirAvaliar(u.HGLG11) : null;
  const recNullCheck = window.fehmirRecorrenteFii('HGLG11', 13.2, 160, 8.8, '2026-12');
  const cobHglg = window.fehmirCoberturaFii('HGLG11', '2026-12');
  check(
    '4. FII da CVM (HGLG11, recorrente=null) mantém teto pelo pago e avisa sem cobertura 0%',
    recNullCheck === null && avHglg && avHglg.teto > 0 && String(avHglg.src || '').includes('recorrente não separado pela CVM') &&
    cobHglg && cobHglg.status === 'sem_recorrente' && cobHglg.cobertura === null && cobHglg.recorrente === null && cobHglg.pago > 0 && cobHglg.cor === 'neutro',
    `recCheck=${recNullCheck}, teto=${avHglg && avHglg.teto}, cob=${cobHglg && cobHglg.status}/${cobHglg && cobHglg.cobertura}, pago=${cobHglg && cobHglg.pago}`
  );

  // 5. Fixture com pago + reserva e recorrente: null expõe reserva sem inventar cobertura
  const origTest = resMap.__FIXFII34__;
  try {
    resMap.__FIXFII34__ = [{ mes: '2026-10', tipo: 'tijolo', pago: 1.00, reserva: 0.45, recorrente: null, motivo: 'CVM não separa não recorrente — conferir relatório', fonte: 'fixture', conferido: false }];
    const cobFix = window.fehmirCoberturaFii('__FIXFII34__', '2026-12');
    check(
      '5. Fixture com pago e reserva (recorrente=null) mostra reserva no folegoTexto sem cobertura falsa',
      cobFix && cobFix.status === 'sem_recorrente' && cobFix.pago === 1.0 && cobFix.reserva === 0.45 && String(cobFix.folegoTexto || '').includes('0,45') && cobFix.cobertura === null,
      JSON.stringify(cobFix)
    );
  } finally {
    if (origTest === undefined) delete resMap.__FIXFII34__;
    else resMap.__FIXFII34__ = origTest;
  }

  // 6. UI (Ficha de análise da HGLG11) mostra aviso honesto e não exibe Cobertura 0%
  if (typeof switchMainTab === 'function' && typeof fehmirAnalisar === 'function') {
    switchMainTab('analise');
    await sleep(120);
    fehmirAnalisar('HGLG11');
    await sleep(250);
    const txt = (document.getElementById('an-out') || document.body).innerText || '';
    check(
      '6. Ficha de HGLG11 mostra "recorrente não separado pela CVM" sem "Cobertura 0%"',
      txt.includes('recorrente não separado pela CVM') && !txt.includes('Cobertura 0%'),
      `temAviso=${txt.includes('recorrente não separado pela CVM')}, temZero=${txt.includes('Cobertura 0%')}`
    );
  }

  return { falhas: falhasLista.length, falhasLista, casos };
})();
