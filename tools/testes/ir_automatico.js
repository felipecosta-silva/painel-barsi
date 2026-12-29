// Spec 016: Controle automático de IR — Extrato de teste (carga inicial + lançamentos do assistente num perfil limpo),
// casos sintéticos, cartão "IR do mês", aviso de DARF, fase 2 e Extrato intocado.
return (async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  for (let i = 0; i < 60 && typeof window.fehmirApurarIR !== 'function'; i++) await sleep(500);
  const casos = [];
  const check = (nome, ok, detalhe) => casos.push({ nome, ok: !!ok, detalhe: ok ? undefined : detalhe });
  const quase = (a, b, tol = 0.01) => a != null && Math.abs(a - b) <= tol;
  await new Promise(res => { const s = document.createElement('script'); s.src = 'tools/testes/fixtures/ir/extrato_sintetico.js'; s.onload = s.onerror = res; document.head.appendChild(s); });
  const S = window.__FIX_IR;
  const LS = 'barsi-transacoes-v2';
  const lsOrig = localStorage.getItem(LS);
  const kPago = window.REGRAS_IR && window.REGRAS_IR.chaveDarfPago;
  try {
    check('0. REGRAS_IR único com 15% / R$ 20 mil / 20% / DARF 6015 mínimo R$ 10', window.REGRAS_IR && window.REGRAS_IR.acoes.aliquota === 0.15 && window.REGRAS_IR.acoes.isencaoVendasMes === 20000
      && window.REGRAS_IR.fii.aliquota === 0.20 && window.REGRAS_IR.darf.codigo === '6015' && window.REGRAS_IR.darf.minimo === 10, window.REGRAS_IR);
    // ---- Extrato de teste: perfil limpo ⇒ carregarExtrato() = DEFAULT_TRANSACOES + dados/lancamentos_assistente.js ----
    const extrato = carregarExtrato();
    const antes = JSON.stringify(extrato);
    const ap = window.fehmirApurarIR(extrato, { prejuizoInicial: { acoes: 0, fii: 0 } });
    const depois = JSON.stringify(extrato);
    check('1. Apuração não altera o Extrato (JSON antes = depois)', antes === depois, 'mudou');
    const by = {}; ap.meses.forEach(m => { by[m.mes] = m; });
    const tr = ap.vendas.find(v => v.ticker === 'TRXF11' && v.data === '2026-12-23');
    check('2. TRXF11 23/12/2026: 6 × 47,45 − 0,09 − 6 × 87,58 = −240,87', tr && quase(tr.resultado, -240.87) && quase(tr.pm, 87.58), tr);
    check('3. FII out/26 −38,36; nov/26 −59,21; dez/26 −719,48 (com GGRC11 de 28/12: −37,70)', by['2026-10'] && quase(by['2026-10'].porCategoria.fii.lucro, -38.36) && quase(by['2026-11'].porCategoria.fii.lucro, -59.21)
      && quase(by['2026-12'].porCategoria.fii.lucro, -719.48), ['2026-10', '2026-11', '2026-12'].map(k => by[k] && by[k].porCategoria.fii.lucro));
    check('4. Saldo de prejuízo de FII em dez/26 = 817,05 e DARF R$ 0 em out, nov e dez', quase(by['2026-12'].prejuizoFinal.fii, 817.05)
      && ['2026-10', '2026-11', '2026-12'].every(k => by[k].darf === 0), by['2026-12'].prejuizoFinal);
    const xp = ap.vendas.find(v => v.ticker === 'XPML11');
    check('5. XPML11 16/11 com −59,21 no saldo de FIIs', xp && quase(xp.resultado, -59.21) && quase(by['2026-11'].prejuizoFinal.fii, 97.57), xp);
    const lg = ap.vendas.find(v => v.ticker === 'LOGG3');
    check('6. LOGG3 23/11 pelo PM 19,51: 1 × (19,67 − 19,51) − 0,01 = +0,15; nov isento', lg && quase(lg.resultado, 0.15) && by['2026-11'].porCategoria.acoes.isento, lg);
    const cp = ap.vendas.find(v => v.ticker === 'CPLE3');
    check('7. CPLE3 apurada na data real (data_ir 12/11/2025), Extrato com a data do lançamento', cp && cp.data === '2025-11-12' && cp.dataLanc === '2026-10-01', cp);
    check('8. Vencimento do DARF de dez/2026 = 29/01/2027 (último dia útil do mês seguinte)', window.fehmirVencimentoDarf('2026-12') === '2027-01-29', window.fehmirVencimentoDarf('2026-12'));
    check('9. Aviso "PM sem taxa de compra" na carga inicial e "conferir no extrato" para RECR11/RZAG11 (sem inventar valor)',
      ap.posicoes.TAEE11 && ap.posicoes.TAEE11.avisos.includes('PM sem taxa de compra') && ap.posicoes.RECR11.avisos.some(a => /conferir no extrato/.test(a)), ap.posicoes.TAEE11 && ap.posicoes.TAEE11.avisos);

    // ---- Casos sintéticos (mesmos números da conferência Python) ----
    const mapa = { ir: m => m.ir, darf: m => m.darf, acum: m => m.acumulaProximo, isento: m => m.porCategoria.acoes.isento, prej_fii: m => m.prejuizoFinal.fii, prej_acoes: m => m.prejuizoFinal.acoes };
    S.casos.forEach(c => {
      const pi = c.prejuizoInicial || [0, 0];
      const r = window.fehmirApurarIR(c.extrato, { prejuizoInicial: { acoes: pi[0], fii: pi[1] } });
      const m = r.meses.find(x => x.mes === c.mes);
      const ok = m && Object.keys(c.esperado).every(k => typeof c.esperado[k] === 'boolean' ? mapa[k](m) === c.esperado[k] : quase(mapa[k](m), c.esperado[k]));
      check('S. ' + c.nome, ok, m && Object.fromEntries(Object.keys(c.esperado).map(k => [k, mapa[k](m)])));
    });

    // ---- US3: BTC só na lista fase 2 ----
    const ext2 = extrato.concat(S.fase2);
    const ap2 = window.fehmirApurarIR(ext2, { prejuizoInicial: { acoes: 0, fii: 0 } });
    check('10. Venda de BTC entra só na lista "fase 2" e não muda nenhum número da B3', ap2.fase2.some(v => v.ticker === 'BTC') && !ap2.vendas.some(v => v.ticker === 'BTC')
      && JSON.stringify(ap2.meses.map(m => [m.mes, m.ir, m.darf, m.prejuizoFinal])) === JSON.stringify(ap.meses.map(m => [m.mes, m.ir, m.darf, m.prejuizoFinal])), ap2.fase2);

    // ---- Cartão "IR do mês" com o Extrato de teste em dez/26 ----
    localStorage.removeItem(kPago);
    window.renderIrMes({ extrato, mes: '2026-12', hoje: '2026-12-26', prejuizoInicial: { acoes: 0, fii: 0 } });
    const body = document.getElementById('ir-mes-body');
    const txt = body.textContent.replace(/\s+/g, ' ');
    check('11. Cartão dez/26: "Mês atual", FIIs R$ 1.465,88 líquido, DARF previsto R$ 0,00 (vence 29/01/2027)',
      /Mês atual \(12\/2026\)/.test(txt) && /FIIs R\$\s?1\.465,88 líquido/.test(txt) && /DARF previsto R\$\s?0,00 \(vence 29\/01\/2027\)/.test(txt), txt.slice(0, 400));
    check('12. Cartão: prejuízo a compensar FII R$ 817,05 e as 5 vendas de dez (GGRC11 em 28/12) com resultado', /FII R\$\s?817,05/.test(txt) && body.querySelectorAll('table.ir-vendas tbody tr').length === 5 && /−?-?R\$\s?240,87|R\$\s?-240,87/.test(txt),
      txt.slice(0, 600));
    check('13. Sem DARF ⇒ sem aviso', !body.querySelector('.ir-aviso-darf') && document.getElementById('ir-darf-aviso').style.display === 'none', 'havia aviso');
    // Mês sintético tributável (mar/26) ⇒ aviso em abr/26 com valor, código e vencimento calculado
    const cA = S.casos[0];
    window.renderIrMes({ extrato: cA.extrato, mes: '2026-04', hoje: '2026-04-10', prejuizoInicial: { acoes: 0, fii: 0 } });
    const av = body.querySelector('.ir-aviso-darf');
    const avTopo = document.querySelector('#ir-darf-aviso .ir-aviso-darf');
    check('14. Mês tributável ⇒ aviso "DARF de R$ 148,75, código 6015, vence 30/04/2026" no cartão e no topo de Meus Ativos',
      av && /DARF de R\$\s?148,75, código 6015, vence 30\/04\/2026/.test(av.textContent) && avTopo, av && av.textContent);
    window.renderIrMes({ extrato: cA.extrato, mes: '2026-05', hoje: '2026-05-02', prejuizoInicial: { acoes: 0, fii: 0 } });
    check('15. Depois do vencimento sem marcar pago ⇒ "DARF vencido"', /DARF vencido/.test(body.textContent), body.textContent.slice(0, 200));
    window.fehmirIrMarcarPago('2026-03', true);
    window.renderIrMes({ extrato: cA.extrato, mes: '2026-05', hoje: '2026-05-02', prejuizoInicial: { acoes: 0, fii: 0 } });
    check('16. Botão "paguei" (chave própria, não o Extrato) some com o aviso', !body.querySelector('.ir-aviso-darf') && JSON.parse(localStorage.getItem(kPago) || '{}')['2026-03'],
      localStorage.getItem(kPago));
    localStorage.removeItem(kPago);
    // DARF abaixo do mínimo
    const cD = S.casos[3];
    window.renderIrMes({ extrato: cD.extrato, mes: '2026-06', hoje: '2026-06-20', prejuizoInicial: { acoes: 0, fii: 0 } });
    check('17. DARF abaixo de R$ 10 ⇒ "abaixo de R$ 10: acumula para o próximo DARF"', /abaixo de R\$ 10: acumula para o próximo DARF/.test(body.textContent), body.textContent.slice(0, 300));
    // Fase 2 no cartão
    window.renderIrMes({ extrato: ext2, mes: '2026-08', hoje: '2026-08-20', prejuizoInicial: { acoes: 0, fii: 0 } });
    check('18. Lista "fase 2" no cartão com o aviso "regra diferente, entra na fase 2"', body.querySelector('.ir-fase2') && /regra diferente, entra na fase 2/.test(body.textContent) && /BTC/.test(body.querySelector('.ir-fase2').textContent),
      body.querySelector('.ir-fase2') && body.querySelector('.ir-fase2').textContent);
    // Extrato vazio
    window.renderIrMes({ extrato: [] });
    check('19. Extrato vazio ⇒ "Sem dados para apurar"', /Sem dados para apurar/.test(body.textContent), body.textContent);
    // FR-011: isenção do sinal de realizar usa o valor bruto pela mesma função
    const isen = window.fehmirVendasIsencaoMes(extrato, '2026-10');
    check('20. Isenção soma valor bruto de ações de out/26 (R$ 701,50), mesma função da apuração', quase(isen, 701.50) && quase(by['2026-10'].porCategoria.acoes.vendasIsencao, 701.50), isen);
    check('21. REGRAS_019 lê a isenção e a alíquota de FII de REGRAS_IR', window.REGRAS_019.isencaoMes === window.REGRAS_IR.acoes.isencaoVendasMes && window.REGRAS_019.irFii === window.REGRAS_IR.fii.aliquota, window.REGRAS_019);
    check('22. Extrato no localStorage intacto depois de tudo', localStorage.getItem(LS) === lsOrig || JSON.stringify(carregarExtrato()) === antes, 'mudou');
  } catch (e) {
    check('exceção', false, String(e && e.stack || e));
  } finally {
    try { window.renderIrMes(); } catch (e) {}
  }
  const falhas = casos.filter(c => !c.ok);
  return { falhas: falhas.length, casos: falhas.length ? casos : casos.length };
})();
