// Spec 013 (US2): selo "📄 documento novo" na Ficha a partir de window.FEHMIR_DOCUMENTOS (dados/documentos.js)
return (async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  for (let i = 0; i < 60 && typeof window.openModal !== 'function'; i++) await sleep(500);
  const casos = [];
  const check = (nome, ok, detalhe) => casos.push({ nome, ok: !!ok, detalhe: ok ? undefined : detalhe });
  const orig = window.FEHMIR_DOCUMENTOS;
  const iso = dias => { const d = new Date(Date.now() - dias * 86400000); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'); };
  const fechar = () => document.querySelectorAll('.modal-overlay.active').forEach(m => m.classList.remove('active'));
  const selo = async tk => {
    openModal(tk); await sleep(200);
    const el = document.getElementById('m-doc-row');
    const vis = !!(el && el.style.display !== 'none' && el.innerHTML.trim());
    const out = { vis, txt: el ? el.textContent.replace(/\s+/g, ' ').trim() : null, href: el && el.querySelector('a') ? el.querySelector('a').getAttribute('href') : null };
    fechar();
    return out;
  };
  try {
    check('0. dados/documentos.js real carregado (FEHMIR_DOCUMENTOS e META)', window.FEHMIR_DOCUMENTOS && window.FEHMIR_DOCUMENTOS_META && Object.keys(window.FEHMIR_DOCUMENTOS).length > 0,
      typeof window.FEHMIR_DOCUMENTOS);
    const d2 = iso(2);
    const item = { id: 'fnet_1390466', data: d2, tipo: 'relatorio_gerencial', titulo: 'Relatório Gerencial (ref. 30/10/2026)', url: 'https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?id=1390466', analisado: false };
    window.FEHMIR_DOCUMENTOS = { PMLL11: [item] };
    const s1 = await selo('PMLL11');
    const dBr = d2.split('-').reverse().join('/');
    check('1. analisado:false há 2 dias ⇒ selo com tipo, data e link do id 1390466',
      s1.vis && /documento novo/.test(s1.txt) && s1.txt.includes('Relatório Gerencial') && s1.txt.includes(dBr) && /exibirDocumento\?id=1390466$/.test(s1.href || ''), s1);
    window.FEHMIR_DOCUMENTOS = { PMLL11: [Object.assign({}, item, { analisado: true })] };
    const s2 = await selo('PMLL11');
    check('2. só analisado:true ⇒ sem selo', !s2.vis, s2);
    window.FEHMIR_DOCUMENTOS = { PMLL11: [Object.assign({}, item, { data: iso(10) })] };
    const s3 = await selo('PMLL11');
    check('3. não analisado mas entregue há 10 dias (> 7) ⇒ sem selo', !s3.vis, s3);
    window.FEHMIR_DOCUMENTOS = { PMLL11: [item], TAEE11: [Object.assign({}, item, { id: 'cvm_x', tipo: 'fato_relevante', titulo: '<b>x</b>', url: 'https://www.rad.cvm.gov.br/x' })] };
    const s4 = await selo('TAEE11');
    const elT = document.getElementById('m-doc-row');
    check('4. outro ativo (TAEE11, ação) com fato relevante ⇒ selo próprio, título escapado',
      s4.vis && s4.txt.includes('Fato Relevante') && s4.txt.includes('<b>x</b>') && !(elT && elT.querySelector('b b')), s4);
    const s5 = await selo('PMLL11');
    check('5. trocar de ativo não mistura selos (PMLL11 mostra só o dele)', s5.vis && !s5.txt.includes('Fato Relevante'), s5);
    delete window.FEHMIR_DOCUMENTOS;
    const s6 = await selo('PMLL11');
    check('6. sem dados/documentos.js (variável ausente) ⇒ Ficha abre sem selo e sem erro', !s6.vis && typeof window.fehmirDocumentosNovos('PMLL11').length === 'number', s6);
  } catch (e) {
    check('exceção', false, String(e && e.stack || e));
  } finally {
    window.FEHMIR_DOCUMENTOS = orig;
  }
  const falhas = casos.filter(c => !c.ok);
  return { falhas: falhas.length, casos: falhas.length ? casos : casos.length };
})();
