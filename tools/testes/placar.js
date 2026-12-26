// Spec 015: Placar das decisões — fixture de 3 decisões (SC-001), arquivo real, arquivo ausente e filtro "erros"
return (async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  for (let i = 0; i < 60 && typeof window.fehmirPlacar !== 'function'; i++) await sleep(500);
  const casos = [];
  const check = (nome, ok, detalhe) => casos.push({ nome, ok: !!ok, detalhe: ok ? undefined : detalhe });
  await new Promise(res => { const s = document.createElement('script'); s.src = 'tools/testes/fixtures/placar/fixture.js'; s.onload = s.onerror = res; document.head.appendChild(s); });
  const F = window.__FIX_PLACAR;
  const orig = { dec: window.FEHMIR_DECISOES, bench: window.FEHMIR_BENCH, filtro: window.__placarFiltro };
  const quase = (a, b, tol = 0.0001) => a != null && Math.abs(a - b) <= tol;
  try {
    check('0. fixture carregada', F && F.decisoes && F.decisoes.length === 4, typeof F);
    // ---- SC-001: fixture ----
    const r = window.fehmirPlacar(F.decisoes, F.hist, F.bench, F.hoje, 6, null);
    const by = {}; r.itens.forEach(i => { by[i.id] = i; });
    ['A', 'B', 'C'].forEach(k => {
      const e = F.esperado[k], it = by[k];
      check(`1${k}. ${k}: retorno total ${(e.retorno * 100).toFixed(2)}% e ${e.resultado}`, it && quase(it.retornoTotal, e.retorno) && it.resultado === e.resultado,
        it && { rt: it.retornoTotal, res: it.resultado, cdi: it.retornoCdi });
    });
    check('1D. D (01/10) ainda sem 6 meses ⇒ em andamento, com parcial', by.D && by.D.resultado === 'em_andamento' && by.D.parcial != null, by.D);
    check('2. CDI do período 7,00% e Ibovespa 5,00% (informativo)', quase(by.A.retornoCdi, 0.07) && quase(by.A.retornoIndice, 0.05), { cdi: by.A.retornoCdi, ibov: by.A.retornoIndice });
    const p = r.placar;
    check('3. Placar: 3 avaliadas, 2 acertos (66,7%), 1 em andamento', p.avaliadas === 3 && p.acertos === 2 && quase(p.taxa, 2 / 3) && p.emAndamento === 1, p);
    check('4. Por tipo: comprar 1/1, não comprar 1/1, vender 0/1; por classe: ação 2/3',
      p.porTipo.comprar && p.porTipo.comprar.n === 1 && p.porTipo.comprar.acertos === 1 && p.porTipo.nao_comprar.n === 1 && p.porTipo.nao_comprar.acertos === 1
      && p.porTipo.vender.n === 1 && p.porTipo.vender.acertos === 0 && p.porClasse.acao.n === 3 && p.porClasse.acao.acertos === 2, p);
    const r12 = window.fehmirPlacar(F.decisoes, F.hist, F.bench, F.hoje, 12, null);
    check('5. Janela de 12 meses: tudo em andamento (fecha em 2027)', r12.placar.avaliadas === 0 && r12.placar.emAndamento === 4, r12.placar);
    // FII usa IFIX (nunca Ibovespa)
    const histF = Object.assign({}, F.hist, { FIXF11: { d: ['2026-01-05', '2026-07-03'], c: [100, 103], ev: [] } });
    const aF = window.fehmirPlacarAvaliar({ id: 'F', data: '2026-01-05', ticker: 'FIXF11', classe: 'fii', decisao: 'comprar', preco: 100 }, 6, histF, F.bench, F.hoje, null);
    check('6. FII compara com IFIX (+2%), não com Ibovespa (+5%); 3% < CDI 7% ⇒ erro', aF.indice === 'ifix' && quase(aF.retornoIndice, 0.02) && aF.resultado === 'erro', aF);
    // Vender com destino do dinheiro: compara com a alternativa
    const aV = window.fehmirPlacarAvaliar(Object.assign({}, F.decisoes[2], { alternativa: 'FIXA3' }), 6, F.hist, F.bench, F.hoje, null);
    check('7. Venda com destino FIXA3 (+15%): ativo vendido rendeu 23,33% ⇒ erro contra o destino', aV.alternativa === 'FIXA3' && quase(aV.retornoAlternativa, 0.15) && aV.resultado === 'erro', aV);
    // Grupo conta uma vez
    const g = F.decisoes.slice(0, 3).concat([Object.assign({}, F.decisoes[0], { id: 'A2', grupo: 'gA' }), Object.assign({}, F.decisoes[0], { id: 'A1', grupo: 'gA' })]);
    const rg = window.fehmirPlacar(g, F.hist, F.bench, F.hoje, 6, null);
    check('8. Duas execuções do mesmo grupo contam uma vez (4 avaliadas, não 5)', rg.placar.avaliadas === 4, rg.placar);
    // Sem dado: ticker sem histórico, CDI ausente
    const aS = window.fehmirPlacarAvaliar({ id: 'S', data: '2026-01-05', ticker: 'ZZZZ3', classe: 'acao', decisao: 'comprar', preco: 10 }, 6, F.hist, F.bench, F.hoje, null);
    const aS2 = window.fehmirPlacarAvaliar(F.decisoes[0], 6, F.hist, null, F.hoje, null);
    check('9. Sem histórico ou sem benchmark ⇒ "sem_dado" (nada inventado)', aS.resultado === 'sem_dado' && aS.retornoTotal == null && aS2.resultado === 'sem_dado' && aS2.retornoCdi == null, { aS, aS2 });
    // JCP líquido quando marcado
    const histJ = { FIXJ3: { d: ['2026-01-05', '2026-07-03'], c: [10, 10], ev: [['2026-02-01', 1.0, 'jcp']] } };
    const rj = window.fehmirPlacarRetornoTotal('FIXJ3', '2026-01-05', 10, '2026-07-05', histJ, null);
    check('10. JCP marcado entra líquido (1,00 × 0,85 ⇒ +8,5%)', rj && quase(rj.retorno, 0.085), rj);

    // ---- Tela com o arquivo real ----
    window.renderPlacar('todas');
    const body = document.getElementById('placar-body');
    const nReal = (window.FEHMIR_DECISOES || []).length;
    const linhasReal = body ? body.querySelectorAll('table.placar-tabela tbody tr[data-id]').length : -1;
    check('11. Arquivo real: tabela com uma linha por decisão e resumo 6m/12m', nReal > 0 && linhasReal === nReal && body.querySelectorAll('.placar-resumo').length === 2, { nReal, linhasReal });
    check('12. Arquivo real: decisões de out–dez/26 ainda "parcial" (em andamento), sem taxa', !body.querySelector('.placar-acerto, .placar-erro') && body.querySelectorAll('.placar-parcial').length > 0,
      body && body.textContent.slice(0, 300));

    // ---- Filtro "erros" com a fixture ----
    window.FEHMIR_HIST = Object.assign(window.FEHMIR_HIST || {}, F.hist);
    window.FEHMIR_BENCH = F.bench;
    window.FEHMIR_DECISOES = F.decisoes;
    window.renderPlacar('erros');
    const idsErro = [...body.querySelectorAll('table.placar-tabela tbody tr[data-id]')].map(tr => tr.dataset.id);
    const linhaC = body.querySelector('tr[data-id="C"]');
    check('13. Filtro "erros" mostra só C, com motivo e link do dossiê', idsErro.length === 1 && idsErro[0] === 'C' && linhaC.textContent.includes('fixture C: venda') && linhaC.querySelector('a[href="estudos/dossies/FIXC3.md"]'), idsErro);
    window.renderPlacar('todas');
    const res6 = body.querySelector('.placar-resumo[data-janela="6"]');
    check('14. Resumo da tela com a fixture: 2/3 (66,7%), por classe Ações 2/3', res6 && /2\/3 \(66,7%\)/.test(res6.textContent) && /Ações 2\/3/.test(res6.textContent), res6 && res6.textContent);
    ['FIXA3', 'FIXB3', 'FIXC3'].forEach(t => { delete window.FEHMIR_HIST[t]; });

    // ---- Arquivo ausente ----
    delete window.FEHMIR_DECISOES;
    window.renderPlacar('todas');
    check('15. Sem dados/decisoes.js ⇒ "Sem decisões registradas" e nada quebra', /Sem decisões registradas/.test(body.textContent), body.textContent.slice(0, 200));
  } catch (e) {
    check('exceção', false, String(e && e.stack || e));
  } finally {
    window.FEHMIR_DECISOES = orig.dec; window.FEHMIR_BENCH = orig.bench;
    try { window.renderPlacar(orig.filtro || 'todas'); } catch (e) {}
  }
  const falhas = casos.filter(c => !c.ok);
  return { falhas: falhas.length, casos: falhas.length ? casos : casos.length };
})();
