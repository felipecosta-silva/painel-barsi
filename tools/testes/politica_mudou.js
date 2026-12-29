// Testes da Spec 012 (Política de dividendos mudou, estrutural, saneamento FR-A1..FR-A4, realismo 60m FR-012)
await new Promise(r => setTimeout(r, 400));
if (typeof window.fehmirCarregarMensal === 'function') {
  await new Promise(r => window.fehmirCarregarMensal(r));
}

const u = typeof window.fehmirUniverso === 'function' ? window.fehmirUniverso() : {};
const radar = typeof RADAR_DATA !== 'undefined' ? RADAR_DATA : [];
const getAtivo = tk => u[tk] || radar.find(x => x.t === tk);

const falhas = [];
const assert = (cond, msg) => { if (!cond) falhas.push(msg); };
const ntnbAt = (typeof loadMacro === 'function' && loadMacro().ntnb != null) ? Number(loadMacro().ntnb) : 7.4;

// 1. TAEE11 (estrutural permanente + FR-A1 ntnb+1,6% + FR-A2)
const taee = getAtivo('TAEE11');
const avTaee = taee ? window.fehmirAvaliar(taee) : null;
const txTrans = ntnbAt + 1.6;
assert(avTaee && avTaee.polVigente, 'TAEE11 polVigente devia ser true');
assert(avTaee && Math.abs(avTaee.taxa - txTrans) < 0.05, `TAEE11 taxa esperada ${txTrans.toFixed(2)}, veio ${avTaee && avTaee.taxa}`);
const tetoTaeeEsp = 2.58 / (txTrans / 100);
assert(avTaee && Math.abs(avTaee.teto - tetoTaeeEsp) <= 0.35, `TAEE11 teto esperado ~${tetoTaeeEsp.toFixed(2)}, veio ${avTaee && avTaee.teto}`);
const compraTaee = avTaee && avTaee.teto * (1 - avTaee.S.margemMin / 100);
const compraTaeeEsp = tetoTaeeEsp * (1 - (avTaee ? avTaee.S.margemMin : 5) / 100);
assert(compraTaee && Math.abs(compraTaee - compraTaeeEsp) <= 0.35, `TAEE11 compra esperada ~${compraTaeeEsp.toFixed(2)}, veio ${compraTaee}`);

// 2. ISAE4 (estrutural em 3 fases + FR-A1 ntnb+1,6% + FR-A2)
const isae = getAtivo('ISAE4');
const avIsae = isae ? window.fehmirAvaliar(isae) : null;
assert(avIsae && avIsae.polVigente, 'ISAE4 polVigente devia ser true');
assert(avIsae && Math.abs(avIsae.taxa - txTrans) < 0.05, `ISAE4 taxa esperada ${txTrans.toFixed(2)}, veio ${avIsae && avIsae.taxa}`);
const tetoIsaeEsp = 1.7174 / (txTrans / 100);
assert(avIsae && Math.abs(avIsae.teto - tetoIsaeEsp) <= 0.35, `ISAE4 teto esperado ~${tetoIsaeEsp.toFixed(2)}, veio ${avIsae && avIsae.teto}`);
const compraIsae = avIsae && avIsae.teto * (1 - avIsae.S.margemMin / 100);
const compraIsaeEsp = tetoIsaeEsp * (1 - (avIsae ? avIsae.S.margemMin : 5) / 100);
assert(compraIsae && Math.abs(compraIsae - compraIsaeEsp) <= 0.35, `ISAE4 compra esperada ~${compraIsaeEsp.toFixed(2)}, veio ${compraIsae}`);
const semVoltaIsaeEsp = 2.08 / (txTrans / 100);
assert(avIsae && Math.abs(avIsae.tetoSemVolta - semVoltaIsaeEsp) <= 0.35, `ISAE4 tetoSemVolta esperado ~${semVoltaIsaeEsp.toFixed(2)}, veio ${avIsae && avIsae.tetoSemVolta}`);

// 3. CMIG4 (estrutural 2 fases + ntnb+2,5%)
const cmig = getAtivo('CMIG4');
const avCmig = cmig ? window.fehmirAvaliar(cmig) : null;
const txCmig = ntnbAt + 2.5;
assert(avCmig && avCmig.polVigente, 'CMIG4 polVigente devia ser true');
assert(avCmig && Math.abs(avCmig.taxa - txCmig) < 0.05, `CMIG4 taxa esperada ${txCmig.toFixed(2)}, veio ${avCmig && avCmig.taxa}`);
const tetoCmigEsp = 0.9358 / (txCmig / 100);
assert(avCmig && Math.abs(avCmig.teto - tetoCmigEsp) <= 0.25, `CMIG4 teto esperado ~${tetoCmigEsp.toFixed(2)}, veio ${avCmig && avCmig.teto}`);
const compraCmig = avCmig && avCmig.teto * (1 - avCmig.S.margemMin / 100);
const compraCmigEsp = tetoCmigEsp * (1 - (avCmig ? avCmig.S.margemMin : 10) / 100);
assert(compraCmig && Math.abs(compraCmig - compraCmigEsp) <= 0.25, `CMIG4 compra esperada ~${compraCmigEsp.toFixed(2)}, veio ${compraCmig}`);
assert(avCmig && avCmig.tetoSemVolta >= 7.0 && avCmig.tetoSemVolta <= 8.2, `CMIG4 tetoSemVolta esperado ~7.26-7.70, veio ${avCmig && avCmig.tetoSemVolta}`);

// 4. PETR4 (Rodada 33: estrutural DPA 3,81 + taxa própria 10,0% => 38,10 / 30,48)
const petr = getAtivo('PETR4');
const avPetr = petr ? window.fehmirAvaliar(petr) : null;
assert(avPetr && avPetr.polVigente, 'PETR4 polVigente devia ser true');
assert(avPetr && avPetr.S && avPetr.S.margemMin === 20, `PETR4 margemMin esperada 20, veio ${avPetr && avPetr.S && avPetr.S.margemMin}`);
assert(avPetr && Math.abs(avPetr.taxa - 10.0) < 0.05, `PETR4 taxa própria esperada 10.0, veio ${avPetr && avPetr.taxa}`);
assert(avPetr && avPetr.teto >= 37.5 && avPetr.teto <= 39.0, `PETR4 teto esperado ~38.10, veio ${avPetr && avPetr.teto}`);
const compraPetr = avPetr && avPetr.teto * (1 - avPetr.S.margemMin / 100);
assert(compraPetr && compraPetr >= 29.8 && compraPetr <= 31.5, `PETR4 compra esperada ~30.48, veio ${compraPetr}`);

// 5. ALUP4 em Transmissão (FR-A1 + Rodada 33 estrutural em fases)
const alup = getAtivo('ALUP4');
const avAlup = alup ? window.fehmirAvaliar(alup) : null;
assert(avAlup && avAlup.S && avAlup.S.id === 'transmissao', `ALUP4 devia ser transmissao, veio ${avAlup && avAlup.S && avAlup.S.id}`);
assert(avAlup && Math.abs(avAlup.taxa - (ntnbAt + 1.6)) < 0.05, `ALUP4 taxa esperada ${(ntnbAt + 1.6).toFixed(2)}, veio ${avAlup && avAlup.taxa}`);

// 6. Saneamento FR-A4 (SBSP3, CSMG3, SAPR11, SAPR4 dentro de -50%..+50% da cotação)
for (const tk of ['SBSP3', 'CSMG3', 'SAPR11', 'SAPR4']) {
  const at = getAtivo(tk);
  const av = at ? window.fehmirAvaliar(at) : null;
  const dist = (av && av.teto > 0 && at.preco > 0) ? (av.teto / at.preco - 1) : null;
  assert(dist != null && dist >= -0.50 && dist <= 0.50, `${tk} teto (${av && av.teto}) fora de -50%..+50% da cotação (${at && at.preco})`);
}
const avCsmg = window.fehmirAvaliar(getAtivo('CSMG3'));
assert(avCsmg && avCsmg.premioEmpresa === 0, `CSMG3 ainda com premioEmpresa ${avCsmg && avCsmg.premioEmpresa}`);
const avSbsp = window.fehmirAvaliar(getAtivo('SBSP3'));
// 29/12: com o histórico novo a SBSP3 ganhou payout próprio (44,3%); a régua do setor continua 50%.
assert(avSbsp && avSbsp.pay >= 35 && avSbsp.pay <= 60, `SBSP3 payout fora de 35–60%, veio ${avSbsp && avSbsp.pay}`);

// 7. TIMS3 retrocompatibilidade
// 26/12/2026: TIMS3 passou a estrutural (R$ 1,80 em dinheiro, recompra não conta). A regra do guidance continua
// testada com a entrada antiga (tipo "politica") como fixture.
const avTim = window.fehmirAvaliar(getAtivo('TIMS3'));
assert(avTim && avTim.polVigente && avTim.base_dpa === 'estrutural_permanente' && avTim.taxa > 0 && Math.abs(avTim.teto - 1.80 / (avTim.taxa / 100)) < 0.05 && /recompra de ações NÃO conta/.test(avTim.src || ''),
  `TIMS3 estrutural quebrou: ${JSON.stringify({ base: avTim && avTim.base_dpa, teto: avTim && avTim.teto, taxa: avTim && avTim.taxa })}`);
const origPolTimG = window.FEHMIR_POLITICA_DIV.TIMS3;
try {
  window.FEHMIR_POLITICA_DIV.TIMS3 = { tipo: 'politica', desde: '2026-02-25', documento: origPolTimG.documento,
    guidance: { ano: 2026, valor_min: 5.3e9, valor_max: 5.5e9 }, acoes_cadastro: origPolTimG.acoes_cadastro, fcl12m: origPolTimG.fcl12m, rever_em: '2027-03-31' };
  const avTimG = window.fehmirAvaliar(getAtivo('TIMS3'));
  assert(avTimG && avTimG.polVigente && avTimG.base_dpa === 'guidance_piso' && avTimG.teto > 0, `TIMS3 (fixture guidance) quebrou: ${JSON.stringify({ base: avTimG && avTimG.base_dpa, teto: avTimG && avTimG.teto })}`);
} finally {
  window.FEHMIR_POLITICA_DIV.TIMS3 = origPolTimG;
}

// 8. Edge cases com restauração garantida
const origTaee = JSON.parse(JSON.stringify(window.FEHMIR_POLITICA_DIV.TAEE11));
try {
  // (a) cap pelo histórico quando estrutural > hist
  window.FEHMIR_POLITICA_DIV.TAEE11.dpa_projetado = 9.0;
  const avCap = window.fehmirAvaliar(taee);
  assert(avCap.teto <= avCap.hist + 0.01, `Teto estrutural superou histórico: ${avCap.teto} > ${avCap.hist}`);

  // (b) dpa_projetado <= 0 -> sem perspectiva
  window.FEHMIR_POLITICA_DIV.TAEE11.dpa_projetado = 0;
  const avZero = window.fehmirAvaliar(taee);
  assert(avZero.teto === null && avZero.base_dpa === 'sem_dividendo_projetado', `DPA 0 devia dar teto null e sem_dividendo_projetado, veio ${avZero.teto} / ${avZero.base_dpa}`);

  // (c) revisão vencida & variação > 5% ações
  window.FEHMIR_POLITICA_DIV.TAEE11 = JSON.parse(JSON.stringify(origTaee));
  window.FEHMIR_POLITICA_DIV.TAEE11.rever_em = '2020-01-01';
  window.FEHMIR_POLITICA_DIV.TAEE11.acoes_cadastro = Math.round(origTaee.acoes_cadastro * 0.8);
  const avExp = window.fehmirAvaliar(taee);
  assert(avExp.polExpirada === true, 'polExpirada devia ser true');
  assert(avExp.polAcoesMudou === true, 'polAcoesMudou devia ser true');

  // (d) entrada sem URL primária é ignorada
  // (26/12/2026: BBSE3 tem premissa estrutural real; o teste compara sem ela e restaura no fim)
  const bbse = getAtivo('BBSE3');
  const origPolBbse = window.FEHMIR_POLITICA_DIV.BBSE3;
  try {
    delete window.FEHMIR_POLITICA_DIV.BBSE3;
    const avBbseAntes = window.fehmirAvaliar(bbse);
    window.FEHMIR_POLITICA_DIV.BBSE3 = { tipo: 'estrutural', dpa_projetado: 1.0, documento: 'sem-url' };
    const avBbseDepois = window.fehmirAvaliar(bbse);
    assert(!avBbseDepois.polVigente && Math.abs(avBbseDepois.teto - avBbseAntes.teto) < 0.01, 'Entrada sem URL primária não foi ignorada');
  } finally {
    if (origPolBbse === undefined) delete window.FEHMIR_POLITICA_DIV.BBSE3;
    else window.FEHMIR_POLITICA_DIV.BBSE3 = origPolBbse;
  }

  // (e) FII lê FEHMIR_POLITICA_DIV apenas para premissa estrutural com URL primária (Rodada 46); demais tipos seguem ignorados
  const hglg = getAtivo('HGLG11');
  if (hglg) {
    window.FEHMIR_POLITICA_DIV.HGLG11 = { tipo: 'payout', payout_novo: 90, documento: 'https://fnet.bmfbovespa.com.br/' };
    const avFiiIgn = window.fehmirAvaliar(hglg);
    assert(!avFiiIgn.polVigente, 'FII devia ignorar tipo não estrutural em FEHMIR_POLITICA_DIV');
    window.FEHMIR_POLITICA_DIV.HGLG11 = { tipo: 'estrutural', dpa_projetado: 2.0, documento: 'https://fnet.bmfbovespa.com.br/' };
    const avFiiEst = window.fehmirAvaliar(hglg);
    assert(avFiiEst.polVigente && avFiiEst.base_dpa === 'estrutural_permanente', 'FII devia aplicar estrutural de FEHMIR_POLITICA_DIV');
    delete window.FEHMIR_POLITICA_DIV.HGLG11;
  }
} finally {
  window.FEHMIR_POLITICA_DIV.TAEE11 = origTaee;
}

// 9. FR-012 Realismo 60 meses
const rmTaee = window.fehmirRealismoPreco('TAEE11', compraTaee, avTaee.teto);
assert(rmTaee && rmTaee.total === 60 && typeof rmTaee.mesesCompra === 'number' && typeof rmTaee.mesesTeto === 'number', 'fehmirRealismoPreco TAEE11 inválido');
const rmZero = window.fehmirRealismoPreco('TAEE11', 1.0, 2.0);
assert(rmZero && rmZero.zerado === true && rmZero.mesesCompra === 0, 'fehmirRealismoPreco zerado falhou');

// 10. UI Modal (TAEE11 e CMIG4)
if (typeof openModal === 'function') {
  openModal('TAEE11');
  await new Promise(r => setTimeout(r, 150));
  const polHtml = document.getElementById('m-politica-nova-row')?.innerHTML || '';
  const realHtml = document.getElementById('m-realismo-row')?.innerHTML || '';
  assert(polHtml.includes('href="https://'), 'Modal TAEE11 sem link primário clicável');
  assert(polHtml.includes('só conferência'), 'Modal TAEE11 sem histórico só conferência');
  assert(!polHtml.includes('§'), 'Modal TAEE11 não pode citar § na UI');
  assert(realHtml.includes('60 meses'), `Modal TAEE11 sem realismo 60m (${realHtml})`);
  if (typeof closeTicketModal === 'function') closeTicketModal();
}

const n2 = v => (v != null && isFinite(v)) ? +Number(v).toFixed(2) : null;
return {
  falhas: falhas.length,
  mensagens: falhas,
  amostra: {
    TAEE11: avTaee && { teto: n2(avTaee.teto), taxa: avTaee.taxa, compra: n2(compraTaee) },
    ISAE4: avIsae && { teto: n2(avIsae.teto), taxa: avIsae.taxa, compra: n2(compraIsae), semVolta: n2(avIsae.tetoSemVolta) },
    CMIG4: avCmig && { teto: n2(avCmig.teto), taxa: avCmig.taxa, compra: n2(compraCmig), semVolta: n2(avCmig.tetoSemVolta) },
    PETR4: avPetr && { teto: n2(avPetr.teto), taxa: avPetr.taxa, compra: n2(compraPetr) }
  }
};
