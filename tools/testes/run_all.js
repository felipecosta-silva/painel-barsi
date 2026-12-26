// Bateria de regressão do painel (spec 007 US7). Roda cada teste num Chrome novo, em sequência, e falha se algum critério não bater.
// Uso: node tools/testes/run_all.js [filtro]      (no GitHub Actions: .github/workflows/testes.yml)
const fs = require('fs');
const path = require('path');
const { avaliar } = require('./cdp');

const TESTES = [
  { arq: 'camada_e_precos.js', nome: 'Camada de dados e hora dos preços', ok: v => v && v.falhas === 0 },
  { arq: 'comparador.js', nome: 'Comparador de retorno total', ok: v => v && v.falhas === 0 && Math.abs(v.desvioCdi) <= 1 },
  { arq: 'coerencia_telas.js', nome: 'Mesmo número em todas as telas', ok: v => v && v.divergencias === 0 },
  { arq: 'coerencia_modal.js', nome: 'Mesmo número dentro da ficha do ativo', ok: v => v && typeof v === 'object' && Object.keys(v).length === 0 },
  { arq: 'tetos_telas.js', nome: 'Teto igual em todas as telas', ok: v => v && v.divergenciasCount === 0 },
  { arq: 'fii_recorrente.js', nome: 'Resultado recorrente dos FIIs e veredito do aporte', ok: v => v && v.falhas === 0 },
  { arq: 'fii_ajuste_ir.js', nome: 'FII de tijolo comparado com Tesouro líquido de IR (Rodada 33-B)', ok: v => v && v.falhas === 0 },
  { arq: 'meta_renda.js', nome: 'Meta de renda ajustável e calculadora projetiva', ok: v => v && v.falhas === 0 },
  { arq: 'varredura_abas.js', nome: 'Todas as abas sem erro de JavaScript', ok: v => v && v.errsTotal === 0 },
  { arq: 'ordens_e_precos.js', nome: 'Ordens abertas, preço velho e conferência', ok: v => v && v.falhas === 0 },
  { arq: 'compounder_giro.js', nome: 'Compounder, balde de giro, patrimônio e MELK3', ok: v => v && v.falhas === 0 },
  { arq: 'politica_mudou.js', nome: 'Política mudou, estrutural, saneamento e realismo 60m', ok: v => v && v.falhas === 0 },
  { arq: 'renda_fixa.js', nome: 'Renda fixa longo prazo (Tesouro IPCA+) e robô da taxa', ok: v => v && v.falhas === 0 },
  { arq: 'renda_fixa_oportunidades.js', nome: 'Renda fixa no Radar de Oportunidades (Rodada 41)', ok: v => v && v.falhas === 0 },
  { arq: 'cobertura_realizar_troca.js', nome: 'Cobertura de FII, sinal de realizar e troca de FII (Spec 019)', ok: v => v && v.falhas === 0 },
  { arq: 'seguradoras_leo.js', nome: 'Tetos de seguradoras pela régua do Léo (Rodada 43)', ok: v => v && v.falhas === 0 },
  { arq: 'robo_recorrente_fii.js', nome: 'Robô CVM de FIIs e fallback recorrente null (Rodada 34)', ok: v => v && v.falhas === 0 },
  { arq: 'premissa_dpa.js', nome: 'Premissas de DPA e regra de lucro atual (Rodada 44)', ok: v => v && v.falhas === 0 },
  { arq: 'varredura_r47.js', nome: 'Varredura Rodada 47 e Rodada 50 (A–H, BBAS3, WEGE3, ITUB4)', ok: v => v && v.falhas === 0 },
  { arq: 'csll_e_ciclicas_r52_r53.js', nome: 'CSLL de bancos (R52) e cíclicas / Papel & Embalagens Klabin (R53)', ok: v => v && v.falhas === 0 },
  { arq: 'rodada56.js', nome: 'Rodada 56: payout pago 12m, FII pelo recorrente conferido, selo e itens D1–D3', ok: v => v && v.falhas === 0 },
  { arq: 'rodada59.js', nome: 'Rodada 59: mediana, classes ON × PN, FII sem base, LOGG3 vendida e PSSA3 compounder', ok: v => v && v.falhas === 0 }
];

(async () => {
  const filtro = process.argv[2];
  let falhou = 0;
  for (const t of TESTES.filter(x => !filtro || x.arq.includes(filtro))) {
    const ini = Date.now();
    const r = await avaliar(fs.readFileSync(path.join(__dirname, t.arq), 'utf8'));
    const passou = !r.excecao && t.ok(r.valor) && r.erros.length === 0;
    if (!passou) falhou++;
    console.log(`${passou ? 'OK   ' : 'FALHA'} ${t.nome} (${t.arq}, ${Math.round((Date.now() - ini) / 1000)} s)`);
    if (!passou) console.log('      ' + (r.excecao || JSON.stringify(r.valor)).slice(0, 1500) + (r.erros.length ? '\n      erros JS: ' + r.erros.slice(0, 5).join(' | ') : ''));
  }
  console.log(falhou ? `\n${falhou} teste(s) falharam.` : '\nTodos os testes passaram.');
  setTimeout(() => process.exit(falhou ? 1 : 0), 800);
})();
