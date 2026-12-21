// Rodada 33-B: FII de tijolo comparado com o Tesouro IPCA+ líquido de IR (15% só sobre o juro real)
return (async () => {
  const casos = [];
  const falhasLista = [];
  const check = (nome, ok, detalhe) => {
    casos.push({ nome, ok: !!ok, detalhe });
    if (!ok) falhasLista.push(`${nome}: ${detalhe}`);
  };

  const origAtivo = window.FII_AJUSTE_IR ? window.FII_AJUSTE_IR.ativo : true;
  try {
    if (!window.FII_AJUSTE_IR) throw new Error('window.FII_AJUSTE_IR ausente');
    window.FII_AJUSTE_IR.ativo = true;
    if (typeof window.limparCacheTetoOficial === 'function') window.limparCacheTetoOficial();

    const ntnb = (window.FEHMIR_TESOURO && window.FEHMIR_TESOURO.ntnbMediana) || 7.55;
    const reqComIrEsp = ntnb * (1 - window.FII_AJUSTE_IR.aliquota) + 2.8;
    const reqSemIrEsp = ntnb + 2.8;

    const hBtlg = window.FEHMIR_HIST && window.FEHMIR_HIST.BTLG11;
    const dpaBtlg = hBtlg && hBtlg.dpa12 > 0 ? hBtlg.dpa12 : 9.6507;
    const recArrBtlg = window.FEHMIR_FII_RESULTADO && window.FEHMIR_FII_RESULTADO.BTLG11;
    const recListBtlg = Array.isArray(recArrBtlg) ? recArrBtlg : (recArrBtlg ? [recArrBtlg] : []);
    const recBtlg = recListBtlg.filter(x => x && x.conferido && x.recorrente > 0).slice(-1)[0];
    const rendaBtlg = (recBtlg && recBtlg.recorrente > 0) ? Math.min(dpaBtlg, recBtlg.recorrente * 12) : dpaBtlg;
    const tetoComIrEsp = rendaBtlg / (reqComIrEsp / 100);
    const tetoSemIrEsp = rendaBtlg / (reqSemIrEsp / 100);

    // 1. BTLG11 com ativo: true bate o esperado (±0,05)
    const avBtlgOn = window.tetoOficial('BTLG11');
    const avPmllOn = window.tetoOficial('PMLL11');
    const tetoPmllEsp = (0.77 * 12) / (reqComIrEsp / 100);
    const avKncrOn = window.tetoOficial('KNCR11');
    const avMxrfOn = window.tetoOficial('MXRF11');
    const avKncaOn = window.tetoOficial('KNCA11');

    check(
      '1. BTLG11 com FII_AJUSTE_IR.ativo=true bate esperado (±0,05) e PMLL11 mantém recorrente',
      avBtlgOn && Math.abs(avBtlgOn.teto - tetoComIrEsp) <= 0.05 &&
      avPmllOn && avPmllOn.recorrente && Math.abs(avPmllOn.teto - tetoPmllEsp) <= 0.05,
      `BTLG11 teto=${avBtlgOn?.teto?.toFixed(2)} (esp=${tetoComIrEsp.toFixed(2)}, compra=${avBtlgOn?.compra?.toFixed(2)}), PMLL11=${avPmllOn?.teto?.toFixed(2)} (esp=${tetoPmllEsp.toFixed(2)})`
    );

    // 2 e 3. Com ativo: false, BTLG11 volta exatamente ao de antes; FIIs de papel/fiagro não mudam
    window.FII_AJUSTE_IR.ativo = false;
    if (typeof window.limparCacheTetoOficial === 'function') window.limparCacheTetoOficial();

    const avBtlgOff = window.tetoOficial('BTLG11');
    const avKncrOff = window.tetoOficial('KNCR11');
    const avMxrfOff = window.tetoOficial('MXRF11');
    const avKncaOff = window.tetoOficial('KNCA11');

    check(
      '2. Com ativo=false, BTLG11 volta exatamente ao teto sem desconto de IR',
      avBtlgOff && Math.abs(avBtlgOff.teto - tetoSemIrEsp) <= 0.01 && Math.abs(avBtlgOff.taxa - reqSemIrEsp) < 1e-6,
      `BTLG11 off=${avBtlgOff?.teto?.toFixed(2)} (esp=${tetoSemIrEsp.toFixed(2)}), taxa=${avBtlgOff?.taxa?.toFixed(4)}`
    );

    const papelIgual = (a, b) => a && b && Math.abs(a.teto - b.teto) < 1e-6 && Math.abs(a.taxa - b.taxa) < 1e-6;
    check(
      '3. FIIs de papel/fiagro (KNCR11, MXRF11, KNCA11) idênticos nos dois casos',
      papelIgual(avKncrOn, avKncrOff) && papelIgual(avMxrfOn, avMxrfOff) && papelIgual(avKncaOn, avKncaOff),
      `KNCR11=${avKncrOn?.teto?.toFixed(2)}/${avKncrOff?.teto?.toFixed(2)}, MXRF11=${avMxrfOn?.teto?.toFixed(2)}/${avMxrfOff?.teto?.toFixed(2)}, KNCA11=${avKncaOn?.teto?.toFixed(2)}/${avKncaOff?.teto?.toFixed(2)}`
    );

    // Restaurar ativo: true e conferir textos no src, taxaExplicada, modal e matriz (mz-req)
    window.FII_AJUSTE_IR.ativo = true;
    if (typeof window.limparCacheTetoOficial === 'function') window.limparCacheTetoOficial();

    if (typeof window.renderConselheiro === 'function') window.renderConselheiro();
    const mzTxt = document.getElementById('cb-matriz')?.innerText || '';
    if (typeof openModal === 'function') openModal('BTLG11');
    await new Promise(r => setTimeout(r, 150));
    const modalPolTxt = document.getElementById('m-politica-nova-row')?.innerText || '';
    if (typeof closeTicketModal === 'function') closeTicketModal();

    const temIrTexto = (s) => typeof s === 'string' && s.includes('IR 15%');
    check(
      '4. Texto do método contém "IR 15%" (src, taxaExplicada, modal e mz-req)',
      temIrTexto(avBtlgOn.src) && temIrTexto(avBtlgOn.taxaExplicada) &&
      (avBtlgOn.motivo || '').includes('versão conservadora') &&
      temIrTexto(modalPolTxt) && mzTxt.includes('IR 15%'),
      `src="${avBtlgOn.src}" | modal="${modalPolTxt}"`
    );
  } finally {
    if (window.FII_AJUSTE_IR) window.FII_AJUSTE_IR.ativo = origAtivo;
    if (typeof window.limparCacheTetoOficial === 'function') window.limparCacheTetoOficial();
  }

  return { falhas: falhasLista.length, falhasLista, casos };
})();
