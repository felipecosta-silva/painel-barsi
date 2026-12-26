// Spec 017: selo do vigia de deterioração (🟡/🔴) na Carteira e na Ficha, lido de dados/vigia.js (nada recalculado no painel)
return (async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  for (let i = 0; i < 60 && typeof window.fehmirAnalisar !== 'function'; i++) await sleep(500);
  const falhasLista = [], casos = [];
  const check = (nome, ok, detalhe) => { casos.push({ nome, ok: !!ok }); if (!ok) falhasLista.push(`${nome}: ${detalhe}`); };
  const orig = window.FEHMIR_VIGIA;
  // vigia.js antigo (antes do robô rodar com a spec 017) não tem o bloco: o selo só some, sem erro
  check('0. vigia.js carregado; sem bloco deterioracao o selo fica vazio', orig && Array.isArray(orig.itens) &&
    (orig.deterioracao ? typeof orig.deterioracao.ativos === 'object' : window.fehmirSeloDeterioracao('TIMS3') === ''), JSON.stringify(orig && Object.keys(orig)));
  window.FEHMIR_VIGIA = Object.assign({}, orig || { itens: [] }, {
    deterioracao: {
      ativos: {
        TIMS3: { cod: 'D2', nivel: 2, sinal: '🔴', selo: '−21% vs Ibovespa −1,6%', inicio: '2026-12-22', texto: '🔴 D2 TIMS3 −21% em 20 pregões · vender 3 de 7' },
        TAEE11: { cod: 'D1', nivel: 1, sinal: '🟡', selo: '−12% vs Ibovespa −1,0%', inicio: '2026-12-21', texto: '🟡 D1 TAEE11' }
      },
      tabela: []
    }
  });
  try {
    const s = window.fehmirSeloDeterioracao('TIMS3');
    check('A. selo vermelho com número e data de início', /🔴 D2 −21% vs Ibovespa −1,6% · desde 22\/12/.test(s) && /data-nivel="2"/.test(s), s);
    const a = window.fehmirSeloDeterioracao('TAEE11');
    check('B. selo amarelo', /🟡 D1 −12% vs Ibovespa −1,0% · desde 21\/12/.test(a), a);
    check('C. ativo sem alerta não ganha selo', window.fehmirSeloDeterioracao('BBSE3') === '', window.fehmirSeloDeterioracao('BBSE3'));
    // Ficha do ativo
    await window.fehmirAnalisar('TIMS3');
    await sleep(300);
    const out = document.getElementById('an-out');
    const tk = out && out.querySelector('.an-tk');
    check('D. Ficha (TIMS3) mostra o selo 🔴 ao lado do ticker', tk && tk.querySelector('.det-selo') && /−21% vs Ibovespa/.test(tk.textContent), tk ? tk.innerHTML.slice(0, 300) : 'sem .an-tk');
    // Carteira (Meus ativos): selo na linha do ativo quando ele está nas posições do Extrato
    if (typeof window.renderMeusAtivos === 'function') {
      try { window.renderMeusAtivos(); } catch (e) {}
      const body = document.getElementById('ma-body');
      const temTims = typeof calcularPosicoesExtrato === 'function' && (calcularPosicoesExtrato().TIMS3 || {}).quant > 0;
      if (body && temTims) {
        document.querySelectorAll('.ma-head').forEach(h => { if (!h.parentElement.classList.contains('open')) { try { h.click(); } catch (e) {} } });
        await sleep(200);
        const linha = [...document.querySelectorAll('#ma-body tr')].find(tr => /TIMS3/.test(tr.textContent));
        check('E. Carteira: linha da TIMS3 com o selo', linha && linha.querySelector('.det-selo'), linha ? linha.innerHTML.slice(0, 200) : 'sem linha TIMS3');
      } else {
        check('E. Carteira: selo cai na célula do ticker (TIMS3 fora das posições do perfil limpo)', /fehmirSeloDeterioracao\(x\.t\)/.test(String(window.renderMeusAtivos)), 'renderMeusAtivos sem selo');
      }
    }
    // Sem vigia.js: nada quebra
    window.FEHMIR_VIGIA = undefined;
    check('F. sem vigia.js o selo some sem erro', window.fehmirSeloDeterioracao('TIMS3') === '', 'erro');
  } finally {
    window.FEHMIR_VIGIA = orig;
  }
  return { falhas: falhasLista.length, falhasLista, casos: casos.length };
})();
