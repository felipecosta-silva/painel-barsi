// Spec 007 US2 e US5: camada única de posições e hora de cada preço (com a Brapi simulada; nenhum token real)
const falhas = [];
const ok = (cond, msg) => { if (!cond) falhas.push(msg); };
await new Promise(r => setTimeout(r, 1500));
// US2: a fachada devolve as mesmas posições do extrato
const pos = FEHMIR.posicoes(), ext = carregarExtrato();
ok(Object.keys(pos).length > 0, 'FEHMIR.posicoes() vazio');
const somaManual = {};
ext.slice().sort((a, b) => a.data.localeCompare(b.data)).forEach(t => {
  if (t.tipo === 'Compra' || t.tipo === 'Reinvestimento') somaManual[t.ticker] = (somaManual[t.ticker] || 0) + (+t.quant || 0);
  else if (t.tipo === 'Venda') somaManual[t.ticker] = Math.max(0, (somaManual[t.ticker] || 0) - (+t.quant || 0));
});
Object.keys(somaManual).forEach(t => ok(Math.abs((pos[t] ? pos[t].quant : 0) - somaManual[t]) < 1e-6, `quantidade de ${t}: camada ${pos[t] && pos[t].quant} ≠ extrato ${somaManual[t]}`));
const ev = fehmirEvolucaoMensal(null, window.FEHMIR_HIST, 'inicio').slice(-1)[0];
ok(ev && ev.aplicado > 0, 'evolução sem aplicado');
// Rodada 51: fonte única de preço (data mais recente entre mercado.js e historico.js; empate -> mercado; Brapi > ambos)
const sleepMs = ms => new Promise(r => setTimeout(r, ms));
const tkFix = Object.keys(pos).find(t => pos[t].quant > 0 && Array.isArray(window.FEHMIR_MERCADO) && window.FEHMIR_MERCADO.some(m => m && m.t === t) && window.FEHMIR_HIST && window.FEHMIR_HIST[t] && BASE_STOCKS.some(s => s && s.t === t));
ok(!!tkFix, 'nenhum ativo elegível para fixture da fonte única de preço');
if (tkFix) {
  const fmtBRL = v => 'R$ ' + Number(v).toFixed(2).replace('.', ',');
  const normTxt = s => String(s || '').replace(/\u00a0/g, ' ').trim();
  const lerTelas = async (tk) => {
    switchMainTab('ativos'); setCarteiraView('acoes'); renderBaseTable(6); await sleepMs(100);
    const trTab = [...document.querySelectorAll('#tbody-base tr')].find(tr => tr.querySelector('.ticker b')?.textContent.trim() === tk);
    const tdTab = trTab && trTab.querySelector('td[data-label="Preço"]');
    setCarteiraView('geral');
    try { localStorage.setItem('barsi-ma-abertos', JSON.stringify({ 'AÇÕES': true, 'FIIS': true })); } catch (e) {}
    renderMeusAtivos(); await sleepMs(100);
    const trMa = [...document.querySelectorAll('#ma-body .ma-table tbody tr')].find(tr => tr.children[0]?.textContent.trim().split(/\s/)[0] === tk);
    const tdMa = trMa && trMa.children[3];
    openModal(tk); await sleepMs(150);
    const mPrecoTxt = normTxt(document.getElementById('m-preco')?.textContent);
    document.querySelectorAll('.modal-overlay.active').forEach(m => m.classList.remove('active'));
    return {
      tab: normTxt(tdTab?.textContent),
      ma: normTxt(tdMa?.textContent),
      modal: mPrecoTxt
    };
  };
  const mItem = window.FEHMIR_MERCADO.find(m => m && m.t === tkFix);
  const hItem = window.FEHMIR_HIST[tkFix];
  const mOrig = { p: mItem.p, d: mItem.d, hasD: Object.prototype.hasOwnProperty.call(mItem, 'd') };
  const hOrig = { cLast: hItem.c[hItem.c.length - 1], d1: hItem.d1, dLast: hItem.d && hItem.d.length ? hItem.d[hItem.d.length - 1] : undefined };
  const pMercIn = 10.00, pHistIn = 9.00;
  try {
    // Caso 1: mercado 16/12 = 10,00 vs histórico 15/12 = 9,00 => ganha mercado
    mItem.p = pMercIn; mItem.d = '2026-12-16';
    hItem.c[hItem.c.length - 1] = pHistIn; hItem.d1 = '2026-12-15';
    if (Array.isArray(hItem.d) && hItem.d.length) hItem.d[hItem.d.length - 1] = '2026-12-15';
    aplicarPrecosDoRobo();
    const t1 = await lerTelas(tkFix);
    ok(FEHMIR.preco(tkFix).preco === pMercIn, `caso 1 FEHMIR.preco=${FEHMIR.preco(tkFix).preco} ≠ entrada ${pMercIn}`);
    ok(t1.tab.includes(fmtBRL(pMercIn)), `caso 1 tabela="${t1.tab}" sem ${fmtBRL(pMercIn)}`);
    ok(t1.ma.includes(fmtBRL(pMercIn)), `caso 1 Meus Ativos="${t1.ma}" sem ${fmtBRL(pMercIn)}`);
    ok(t1.modal.includes(fmtBRL(pMercIn)), `caso 1 modal="${t1.modal}" sem ${fmtBRL(pMercIn)}`);

    // Caso 2: inverte as datas (mercado 15/12 = 10,00 vs histórico 16/12 = 9,00) => ganha histórico
    mItem.d = '2026-12-15';
    hItem.d1 = '2026-12-16';
    if (Array.isArray(hItem.d) && hItem.d.length) hItem.d[hItem.d.length - 1] = '2026-12-16';
    aplicarPrecosDoRobo();
    const t2 = await lerTelas(tkFix);
    ok(FEHMIR.preco(tkFix).preco === pHistIn, `caso 2 FEHMIR.preco=${FEHMIR.preco(tkFix).preco} ≠ entrada ${pHistIn}`);
    ok(t2.tab.includes(fmtBRL(pHistIn)), `caso 2 tabela="${t2.tab}" sem ${fmtBRL(pHistIn)}`);
    ok(t2.ma.includes(fmtBRL(pHistIn)), `caso 2 Meus Ativos="${t2.ma}" sem ${fmtBRL(pHistIn)}`);
    ok(t2.modal.includes(fmtBRL(pHistIn)), `caso 2 modal="${t2.modal}" sem ${fmtBRL(pHistIn)}`);
  } finally {
    mItem.p = mOrig.p;
    if (mOrig.hasD) mItem.d = mOrig.d; else delete mItem.d;
    hItem.c[hItem.c.length - 1] = hOrig.cLast;
    hItem.d1 = hOrig.d1;
    if (Array.isArray(hItem.d) && hItem.d.length && hOrig.dLast !== undefined) hItem.d[hItem.d.length - 1] = hOrig.dLast;
    document.querySelectorAll('.modal-overlay.active').forEach(m => m.classList.remove('active'));
    aplicarPrecosDoRobo();
    fehmirRedesenharPrecos();
  }
}

// US5: selo sem token e dica de fonte nas células de preço
const selo0 = document.getElementById('brapi-status').textContent;
ok(/^Preços: robô de \d\d\/\d\d · ativar ao vivo$/.test(selo0), 'selo sem token: ' + selo0);
ok(!!document.querySelector('td[data-label="Preço"][title^="Preço: "]'), 'célula de preço sem dica de fonte');
// US5: Brapi simulada → preço ao vivo vale no Meus Ativos, no patrimônio e na fachada
localStorage.setItem('barsi-brapi-token', 'teste-simulado');
localStorage.removeItem('barsi-quote-cache-v1');
const fetchOrig = window.fetch, agora = new Date().toISOString();
window.fetch = async () => ({ ok: true, json: async () => ({ results: [{ regularMarketPrice: 12.34, regularMarketTime: agora }] }) });
const alvo = Object.keys(pos).find(t => pos[t].quant > 0 && /11$/.test(t)) || 'MXRF11';
await fetchBrapiQuotes({ tickers: [alvo] });
window.fetch = fetchOrig;
localStorage.removeItem('barsi-brapi-token');
ok(FEHMIR.preco(alvo).preco === 12.34, `preço ao vivo não chegou ao obterPrecoAtivo (${alvo})`);
ok(FEHMIR.fontePreco(alvo).fonte === 'Brapi', 'fonte do preço não é Brapi');
ok(/Brapi|Ao vivo/.test(document.getElementById('brapi-status').textContent), 'selo não mudou para a Brapi');
ok(FEHMIR.indicadores(alvo) && FEHMIR.indicadores(alvo).preco === 12.34, 'indicadores sem o preço novo');
ok(fehmirEmPregao(new Date('2026-11-03T15:00:00Z')) === true && fehmirEmPregao(new Date('2026-11-01T15:00:00Z')) === false, 'horário de pregão');
return { falhas: falhas.length, detalhes: falhas.slice(0, 15), alvo, selo0 };
