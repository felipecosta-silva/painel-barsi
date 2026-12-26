// Rodada 59: mediana de verdade (B.1), classes ON × PN (B.6), FII sem base conferida (C), LOGG3 vendida (D) e PSSA3 compounder (E)
return (async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  for (let i = 0; i < 60 && typeof window.tetoOficial !== 'function'; i++) await sleep(500);
  const casos = [];
  const falhasLista = [];
  const check = (nome, ok, detalhe) => {
    casos.push({ nome, ok: !!ok, detalhe });
    if (!ok) falhasLista.push(`${nome}: ${detalhe}`);
  };
  const limpar = () => { if (typeof window.limparCacheTetoOficial === 'function') window.limparCacheTetoOficial(); };
  const MK = window.FEHMIR_MERCADO;
  const mk = t => MK.find(x => x && x.t === t);
  const origKlbn = JSON.parse(JSON.stringify(mk('KLBN11')));
  const origItub3 = JSON.parse(JSON.stringify(mk('ITUB3')));
  const origFii = JSON.parse(JSON.stringify(window.FEHMIR_FII_RESULTADO || {}));
  const origPvp = JSON.parse(JSON.stringify(window.FEHMIR_FII_PVP || {}));
  const origAssist = (window.FEHMIR_LANC_ASSIST || []).slice();
  const origCvmSeg = window.FEHMIR_FUND_CVM.TSTS3;
  const origComp = JSON.parse(JSON.stringify(window.FEHMIR_COMPOUNDERS));
  const lsKey = 'barsi-transacoes-v2';
  const lsOrig = localStorage.getItem(lsKey);
  const lsIgnOrig = localStorage.getItem('barsi-lanc-assist-ignorados');
  const anoF = new Date().getFullYear() - 1;

  try {
    // ---------- B.1: mediana de verdade (fixture com média ≠ mediana) ----------
    const dpaFix = {}; [0.1, 1.0, 1.0, 1.0, 5.0].forEach((v, i) => { dpaFix[String(anoF - 4 + i)] = v; });
    mk('KLBN11').dpaAno = Object.assign({}, mk('KLBN11').dpaAno, dpaFix);
    mk('KLBN11').dpa5 = 1.62;   // média dos 5 = 1,62; mediana = 1,00
    limpar();
    const k11 = window.tetoOficial('KLBN11'), k4 = window.tetoOficial('KLBN4');
    check('B1a. Fixture: KLBN11 usa a mediana (1,00) e não a média (1,62): teto 1,00 ÷ 9% = 11,11',
      k11 && Math.abs(k11.teto - 1.0 / 0.09) < 0.02 && /mediana 5A R\$\s?1,00/.test(k11.src), `teto=${k11 && k11.teto}, src=${k11 && k11.src}`);
    check('B1b. Fixture: KLBN4 = KLBN11 ÷ 5 (2,22)', k4 && Math.abs(k4.teto - 1.0 / 0.09 / 5) < 0.02, `teto=${k4 && k4.teto}`);
    Object.assign(mk('KLBN11'), origKlbn);
    limpar();
    const k11r = window.tetoOficial('KLBN11');
    check('B1c. KLBN11 real: mediana 5A 1,32 ⇒ teto ~14,62', k11r && Math.abs(k11r.teto - 14.62) < 0.05, `teto=${k11r && k11r.teto}`);

    // ---------- B.6: classes ON × PN ----------
    limpar();
    const i4 = window.tetoOficial('ITUB4'), i3 = window.tetoOficial('ITUB3');
    check('B6a. ITUB3 com o mesmo dividendo da ITUB4 usa o método dela (mesmo teto)',
      i3 && i4 && Math.abs(i3.teto - i4.teto) < 0.01 && /Mesmo método da classe ITUB4/.test(i3.src), `ITUB3=${i3 && i3.teto}, ITUB4=${i4 && i4.teto}`);
    mk('ITUB3').dpa5 = origItub3.dpa5 * 1.3;   // fixture: dividendo 30% maior ⇒ não é "mesmo dividendo"
    limpar();
    const i3b = window.tetoOficial('ITUB3');
    check('B6b. Fixture: dividendo 30% diferente ⇒ não herda o teto da ITUB4',
      i3b && !/Mesmo método da classe/.test(i3b.src || '') && Math.abs(i3b.teto - i4.teto) > 0.5, `ITUB3=${i3b && i3b.teto}`);
    Object.assign(mk('ITUB3'), origItub3);
    mk('ITUB3').dpa5 = origItub3.dpa5 * 1.05;   // fixture: 5% maior ⇒ herda e escala pela razão
    limpar();
    const i3c = window.tetoOficial('ITUB3');
    check('B6c. Fixture: dividendo 5% maior ⇒ teto da ITUB4 × 1,05',
      i3c && Math.abs(i3c.teto - i4.teto * 1.05) < 0.02, `ITUB3=${i3c && i3c.teto}, esperado=${(i4.teto * 1.05).toFixed(2)}`);
    Object.assign(mk('ITUB3'), origItub3);
    limpar();
    const pares = [['ITSA3', 'ITSA4'], ['PETR3', 'PETR4'], ['CMIG3', 'CMIG4']].map(([a, b]) => {
      const ta = window.tetoOficial(a), tb = window.tetoOficial(b);
      return { a, b, ta: ta && ta.teto, tb: tb && tb.teto, razao: ta && tb ? ta.teto / tb.teto : null };
    });
    check('B6d. ITSA3, PETR3 e CMIG3 ficam a ±10% da classe com dado (eram 4,04 / 50,42 / 15,53)',
      pares.every(p => p.razao != null && Math.abs(p.razao - 1) <= 0.10 + 1e-9), JSON.stringify(pares));

    // ---------- C: FII sem base conferida ----------
    const mesH = (() => { const d = new Date(); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0'); })();
    const mesAnt = (() => { const d = new Date(); d.setMonth(d.getMonth() - 1); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0'); })();
    const mesVelho = (() => { const d = new Date(); d.setMonth(d.getMonth() - 5); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0'); })();
    window.FEHMIR_FII_RESULTADO.TSTA11 = [{ mes: mesVelho, resultadoTotal: 1.0, conferido: false }];
    window.FEHMIR_FII_RESULTADO.TSTB11 = [{ mes: mesAnt, resultadoTotal: 1.0, conferido: false }];
    window.FEHMIR_FII_RESULTADO.TSTC11 = [{ mes: mesAnt, recorrente: 0.9, conferido: true }];
    window.FEHMIR_FII_PVP.TSTD11 = { pvp: 0.6 };
    window.FEHMIR_FII_RESULTADO.TSTD11 = [{ mes: mesH, resultadoTotal: 1.0, conferido: false }];
    window.FEHMIR_FII_PVP.TSTE11 = { pvp: 0.95 };
    window.FEHMIR_FII_RESULTADO.TSTE11 = [{ mes: mesH, resultadoTotal: 1.0, conferido: false }];
    const sa = window.fehmirFiiSemBase('TSTA11', 12, 100), sb = window.fehmirFiiSemBase('TSTB11', 12, 100);
    const sc = window.fehmirFiiSemBase('TSTC11', 12, 100), sn = window.fehmirFiiSemBase('TSTN11', 12, 100);
    const sd = window.fehmirFiiSemBase('TSTD11', 20, 100), se = window.fehmirFiiSemBase('TSTE11', 20, 100);
    check('C1. Fixture: resultado da CVM só de 5 meses atrás ⇒ selo "sem recorrente"', sa && /sem recorrente — não é sinal de compra/.test(sa.selo), JSON.stringify(sa));
    check('C2. Fixture: resultado da CVM do mês passado ⇒ sem selo', sb === null, JSON.stringify(sb));
    check('C3. Fixture: recorrente conferido do mês passado ⇒ sem selo', sc === null, JSON.stringify(sc));
    check('C4. Fixture: FII sem nenhum registro ⇒ selo', sn && sn.selo, JSON.stringify(sn));
    check('C5. Fixture: P/VP 0,60 e DY 20% ⇒ aviso de desconto grande', sd && /desconto grande: risco de crédito ou de gestão; ler RG antes/.test(sd.avisoDesconto), JSON.stringify(sd));
    check('C6. Fixture: P/VP 0,95 e DY 20% ⇒ sem aviso', se === null, JSON.stringify(se));
    window.FEHMIR_FII_RESULTADO = origFii; window.FEHMIR_FII_PVP = origPvp;
    limpar();
    const U = window.fehmirUniverso();
    const reais = ['OUJP11', 'TRBL11', 'VCRA11', 'EGAF11', 'SMRE11'].map(t => {
      const av = window.tetoOficial(t);
      const p = window.fehmirPrecoAtivo(t, { item: U[t] });
      const ver = av && p && p.preco ? window.fehmirVeredito({ t, preco: p.preco }) : null;
      return { t, teto: av && av.teto, sem: !!(av && av.semAlertaCompra), selo: av && av.seloRecorrente, ver: ver && ver.label };
    });
    check('C7. OUJP11, TRBL11, VCRA11, EGAF11 e SMRE11 saem da lista de compra (sem alerta e sem "Aportar")',
      reais.every(r => (r.sem || !(r.teto > 0)) && r.ver !== 'Aportar'), JSON.stringify(reais)); // sem teto (ex.: OUJP11 sem cotação em 26/12) também fica fora da compra
    // armadilha 46: a lista de compra não pode ficar vazia (há FII com base conferida e preço ≤ compra?)
    const fiisCompra = Object.keys(U).filter(t => U[t] && U[t].macro === 'fiis').map(t => {
      const av = window.tetoOficial(t); const p = window.fehmirPrecoAtivo(t, { item: U[t] });
      return av && av.teto > 0 && p && p.preco > 0 && p.preco <= av.teto * (1 - (av.margemMin || 10) / 100) ? { t, sem: !!av.semAlertaCompra } : null;
    }).filter(Boolean);
    const ficam = fiisCompra.filter(x => !x.sem).map(x => x.t);
    const saem = fiisCompra.filter(x => x.sem).map(x => x.t);
    check('C8. Algum FII com base conferida continua na lista (filtro não esvazia tudo)', ficam.length > 0 && saem.length > 0, `ficam=${ficam.join(',')} · saem=${saem.length}`);

    // ---------- D: LOGG3 vendida em 23/11 ----------
    const semLogg = origAssist.filter(x => x.id !== '2026-11-23-LOGG3-V-1');
    const vendaManual = { data: '2026-11-23', tipo: 'Venda', ticker: 'LOGG3', cat: 'AÇÕES', quant: 1, preco: 19.67, taxa: 0.01, total: 19.66, nota: 'lançado à mão no painel' };
    localStorage.removeItem(lsKey); localStorage.removeItem('barsi-lanc-assist-ignorados');
    window.FEHMIR_LANC_ASSIST = semLogg;
    const extA = carregarExtrato();                       // perfil limpo sem a linha nova
    extA.unshift(vendaManual);                            // o Felipe lança a venda à mão (como no navegador dele)
    localStorage.setItem(lsKey, JSON.stringify(extA));
    const patA = window.fehmirPatrimonioAtual();
    window.FEHMIR_LANC_ASSIST = origAssist;               // agora o assistente também tem a venda
    const extB = carregarExtrato();
    const vendasB = extB.filter(x => x.ticker === 'LOGG3' && x.tipo === 'Venda').length;
    const patB = window.fehmirPatrimonioAtual();
    localStorage.removeItem(lsKey); localStorage.removeItem('barsi-lanc-assist-ignorados');
    const extC = carregarExtrato();                       // perfil limpo (robôs): só a linha do assistente
    const posC = calcularPosicoesExtrato(extC);
    const patC = window.fehmirPatrimonioAtual();
    check('D1. Lançamento manual igual não duplica (1 venda de LOGG3 no Extrato)', vendasB === 1, `vendas=${vendasB}`);
    check('D2. Perfil limpo (robôs): carteira sem LOGG3', !(posC.LOGG3 && posC.LOGG3.quant > 1e-9), JSON.stringify(posC.LOGG3 || null));
    check('D3. Patrimônio igual ao de antes (venda manual) ± R$ 0,01, com e sem a linha do assistente',
      Math.abs(patA - patB) <= 0.01 && Math.abs(patA - patC) <= 0.01, `A=${patA} B=${patB} C=${patC}`);

    // ---------- E: PSSA3 na régua de compounder ----------
    limpar();
    const cP = window.fehmirCompounder('PSSA3');
    check('E1. PSSA3 passa na qualidade (ROE 5A ≥ 15%, sem prejuízo, caixa líquido) e o critério de dívida não se aplica',
      cP && cP.aprovado && !cP.selo && cP.roe5 >= 15 && /critério de dívida não se aplica a seguradora/.test(cP.criterioDivida || '') && cP.precoEntrada > 0,
      JSON.stringify({ ap: cP && cP.aprovado, roe5: cP && cP.roe5, crit: cP && cP.criterioDivida, entrada: cP && cP.precoEntrada, motivo: cP && cP.motivo }));
    const avP = window.tetoOficial('PSSA3');
    check('E2. Teto oficial da PSSA3 = entrada da TIR 10A (43,17 na conferência independente)',
      avP && avP.metodo === 'Compounder (TIR 10A)' && Math.abs(avP.teto - cP.precoEntrada) < 0.01 && /critério de dívida não se aplica a seguradora/.test(avP.src),
      `teto=${avP && avP.teto}, metodo=${avP && avP.metodo}`);
    // seguradora com ROE 10% é reprovada (fixture)
    const base = window.FEHMIR_FUND_CVM.PSSA3;
    const roe10 = {}; Object.keys(base.roeAnual).forEach(y => { roe10[y] = 10; });
    window.FEHMIR_FUND_CVM.TSTS3 = Object.assign({}, base, { roeAnual: roe10 });
    window.FEHMIR_COMPOUNDERS.ativos.push({ t: 'TSTS3' });
    const uP = Object.assign({}, window.fehmirUniverso().PSSA3, { t: 'TSTS3' });
    const cS = window.fehmirCompounder('TSTS3', uP);
    check('E3. Fixture: seguradora com ROE de 10% é reprovada', cS && cS.aprovado === false && /ROE médio de 5 anos 10,0% < 15%/.test(cS.motivo), JSON.stringify(cS));
    const cW = window.fehmirCompounder('WEGE3');
    check('E4. WEGE3 continua aprovada pela dívida/EBITDA (régua não muda para não seguradora)', cW && cW.aprovado && !cW.criterioDivida, JSON.stringify({ ap: cW && cW.aprovado, m: cW && cW.motivo }));
  } finally {
    Object.assign(mk('KLBN11'), origKlbn);
    Object.assign(mk('ITUB3'), origItub3);
    window.FEHMIR_FII_RESULTADO = origFii; window.FEHMIR_FII_PVP = origPvp;
    window.FEHMIR_LANC_ASSIST = origAssist;
    if (origCvmSeg === undefined) delete window.FEHMIR_FUND_CVM.TSTS3; else window.FEHMIR_FUND_CVM.TSTS3 = origCvmSeg;
    window.FEHMIR_COMPOUNDERS = origComp;
    if (lsOrig == null) localStorage.removeItem(lsKey); else localStorage.setItem(lsKey, lsOrig);
    if (lsIgnOrig == null) localStorage.removeItem('barsi-lanc-assist-ignorados'); else localStorage.setItem('barsi-lanc-assist-ignorados', lsIgnOrig);
    limpar();
  }
  return { falhas: falhasLista.length, falhasLista, casos };
})();
