// Spec 014 (US2): bloco "🦁 Léo" da Ficha (m-leo-row) no texto aprovado — título, selo desatualizado,
// aviso de divergência > 20% só no teto, linha de compra Léo × nossa compra, propostas "a conferir", dcf_leo escondido.
return (async () => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  for (let i = 0; i < 60 && typeof window.openModal !== 'function'; i++) await sleep(500);
  const casos = [];
  const check = (nome, ok, detalhe) => casos.push({ nome, ok: !!ok, detalhe: ok ? undefined : detalhe });
  const L = window.FEHMIR_TETOS_LEO;
  const origL = JSON.parse(JSON.stringify(L || {}));
  const origP = window.FEHMIR_TETOS_LEO_PROPOSTAS;
  const iso = dias => { const d = new Date(Date.now() - dias * 86400000); return d.toISOString().slice(0, 10); };
  const br = s => s.split('-').reverse().join('/');
  const fechar = () => document.querySelectorAll('.modal-overlay.active').forEach(m => m.classList.remove('active'));
  const bloco = async tk => {
    openModal(tk); await sleep(250);
    const el = document.getElementById('m-leo-row');
    const vis = !!(el && el.style.display !== 'none' && el.innerHTML.trim());
    const out = { vis, txt: el ? el.textContent.replace(/\s+/g, ' ').trim() : '', html: el ? el.innerHTML : '' };
    fechar();
    return out;
  };
  const linha = (tk) => {
    const u = typeof window.fehmirUniverso === 'function' ? window.fehmirUniverso() : [];
    return (Array.isArray(u) ? u : Object.values(u || {})).find(x => x && x.t === tk);
  };
  const tetoDe = tk => { const r = linha(tk); const av = r && window.tetoOficial ? window.tetoOficial(r) : null; return av; };
  try {
    // 0. arquivo real
    const k = await bloco('KLBN11');
    check('0. KLBN11 real: "🦁 Léo: R$ 16,48 (Projetivo (FCD), 14/12/2026)" e compra Léo ≤ R$ 12,36',
      k.vis && k.txt.includes('Léo: R$ 16,48 (Projetivo (FCD), 14/12/2026)') && /compra Léo ≤ R\$ 12,36/.test(k.txt), k.txt);
    const b = await bloco('BBAS3');
    const avB = tetoDe('BBAS3');
    const nossaB = avB && avB.compra > 0 ? avB.compra : null;
    check('1. BBAS3 real: "compra Léo ≤ R$ 12,88" e "nossa compra R$ Z"',
      b.vis && /compra Léo ≤ R\$ 12,88/.test(b.txt) && /nossa compra R\$ \d/.test(b.txt), { txt: b.txt, nossaB });

    // 2. linha antiga (> 12 meses) ⇒ selo desatualizado; nova ⇒ sem selo
    L.KLBN11 = Object.assign({}, origL.KLBN11, { data: iso(434) });
    const kOld = await bloco('KLBN11');
    check('2. KLBN11 com estudo de 434 dias ⇒ selo "desatualizado"', kOld.vis && kOld.txt.includes('desatualizado') && kOld.html.includes('m-leo-desatualizado'), kOld.txt);
    L.KLBN11 = Object.assign({}, origL.KLBN11, { data: iso(12) });
    const kNew = await bloco('KLBN11');
    check('3. KLBN11 com estudo de 12 dias ⇒ sem selo e título com a data', kNew.vis && !kNew.txt.includes('desatualizado') && kNew.txt.includes(br(iso(12))), kNew.txt);

    // 4–6. divergência: +25% ⇒ aviso; +15% ⇒ sem aviso; +25% desatualizado ⇒ percentual em cinza, sem ⚠️
    const avK = tetoDe('KLBN11');
    const tR = avK && avK.teto > 0 ? avK.teto : null;
    check('4a. régua do painel tem teto para KLBN11', tR > 0, avK);
    if (tR > 0) {
      L.KLBN11 = Object.assign({}, origL.KLBN11, { teto: +(tR * 1.25).toFixed(2), data: iso(12), compra: undefined });
      const d25 = await bloco('KLBN11');
      check('4. teto Léo +25% ⇒ "⚠️ nossa régua diverge do professor: conferir premissa (+25%)"',
        d25.txt.includes('⚠️ nossa régua diverge do professor: conferir premissa (+25%)'), d25.txt);
      L.KLBN11 = Object.assign({}, origL.KLBN11, { teto: +(tR * 1.15).toFixed(2), data: iso(12), compra: undefined });
      const d15 = await bloco('KLBN11');
      check('5. teto Léo +15% ⇒ sem aviso', d15.vis && !d15.txt.includes('diverge'), d15.txt);
      L.KLBN11 = Object.assign({}, origL.KLBN11, { teto: +(tR * 1.25).toFixed(2), data: iso(434), compra: undefined });
      const dOld = await bloco('KLBN11');
      check('6. +25% com estudo desatualizado ⇒ percentual em cinza (±25%), sem ⚠️',
        dOld.html.includes('m-leo-diverge-cinza') && dOld.txt.includes('±25%') && !dOld.txt.includes('⚠️'), dOld.txt);
      // 7. compra do Léo nunca gera aviso de 20% (só o teto)
      L.KLBN11 = Object.assign({}, origL.KLBN11, { teto: +(tR * 1.05).toFixed(2), compra: +(tR * 0.3).toFixed(2), data: iso(12) });
      const dC = await bloco('KLBN11');
      check('7. compra Léo muito abaixo da nossa ⇒ sem aviso de divergência (aviso é só do teto)', dC.vis && !dC.txt.includes('diverge') && dC.txt.includes('compra Léo ≤'), dC.txt);
    }

    // 8. proposta a conferir: aparece como "a conferir" e não entra na comparação
    L.KLBN11 = JSON.parse(JSON.stringify(origL.KLBN11));
    window.FEHMIR_TETOS_LEO_PROPOSTAS = [{ id: 'x.md#01:00#teto#99.00', t: 'KLBN11', campo: 'teto', valor: 99, data: iso(1), video: 'Vídeo <i>x</i>', timestamp: '[01:00]', estado: 'a conferir', conferido: false }];
    const p = await bloco('KLBN11');
    check('8. proposta conferido:false ⇒ linha "a conferir: teto R$ 99,00", título segue 16,48 e sem aviso pela proposta',
      p.txt.includes('a conferir: teto R$ 99,00') && p.txt.includes('Léo: R$ 16,48') && !p.txt.includes('diverge') && !p.html.includes('<i>x</i>'), p.txt);
    // 9. linha inteira a conferir (conferido:false) ⇒ fora da comparação
    L.KLBN11 = Object.assign({}, origL.KLBN11, { teto: +(((tR || 16) * 2)).toFixed(2), conferido: false });
    window.FEHMIR_TETOS_LEO_PROPOSTAS = [];
    const nc = await bloco('KLBN11');
    check('9. registro conferido:false ⇒ "a conferir (fora da comparação)", sem aviso', nc.txt.includes('a conferir') && !nc.txt.includes('diverge') && !nc.txt.includes('compra Léo'), nc.txt);

    // 10. ativo com política dcf_leo ⇒ bloco escondido
    const u = typeof window.fehmirUniverso === 'function' ? window.fehmirUniverso() : [];
    const lista = Array.isArray(u) ? u : Object.values(u || {});
    const rDcf = lista.find(x => { try { const av = window.tetoOficial(x); return av && av.base_dpa === 'dcf_leo'; } catch (e) { return false; } });
    check('10a. existe ativo com teto oficial dcf_leo no universo', !!rDcf, lista.length);
    if (rDcf) {
      L[rDcf.t] = { t: rDcf.t, classe: 'acao', teto: 50, metodo: 'teste', data: iso(5), video: 'v', timestamp: '[00:01]', conferido: true };
      const dl = await bloco(rDcf.t);
      check(`10. ${rDcf.t} (dcf_leo) ⇒ bloco do Léo escondido`, !dl.vis, dl.txt);
    }
  } catch (e) {
    check('exceção', false, String(e && e.stack || e));
  } finally {
    Object.keys(L).forEach(k => delete L[k]);
    Object.assign(L, origL);
    window.FEHMIR_TETOS_LEO_PROPOSTAS = origP;
  }
  const falhas = casos.filter(c => !c.ok);
  return { falhas: falhas.length, casos: falhas.length ? casos : casos.length };
})();
