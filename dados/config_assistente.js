/* Gerado pelo Assistente — dados de configuração que o Felipe contou no chat.
   Cada item é aplicado UMA vez no formulário macro (localStorage "barsi-macro-v1");
   depois disso o que o Felipe editar no painel prevalece. */
window.FEHMIR_CONFIG_ASSIST = [
  {
    id: "2026-10-22-caixa-1",
    data: "2026-10-22",
    macro: { caixa: 909.06, gastoMensal: 500, pctCDI: 115 },
    nota: "Uma caixinha a 115% do CDI: R$ 500,00 de reserva de tranquilidade (1 mês de gasto pessoal) + R$ 409,06 de reserva de oportunidade"
  },
  {
    id: "2026-10-29-ntnb-1",
    data: "2026-10-29",
    macro: { ntnb: 7.4 },
    nota: "Tesouro IPCA+ longo em 29/10/2026: 2045 IPCA + 7,35–7,45%, Juros Semestrais 2045 IPCA + 7,40–7,55%, 2060 IPCA + 7,40–7,45% (pós-crise da reeleição). Antes: 6,5%"
  },
  {
    id: "2026-10-30-prov-antes-1",
    data: "2026-10-30",
    macro: { provAntesPainel: 575.50 },
    nota: "Proventos recebidos antes da carga do painel (30/09/2026): R$ 575,50 de dividendos acumulados, segundo o Investidor10 (sincronização de 06/10/2026). Os de depois de 30/09 o painel calcula pelo robô (data ex × cotas) ou pelos lançamentos."
  },
  {
    id: "2026-10-31-caixa-1",
    data: "2026-10-31",
    macro: { caixa: 749.89 },
    caixaCfg: { reserva: 500 },
    nota: "Nubank em 31/10/2026: R$ 4.759,79 investidos (ações e FIIs; a única corretora fora é a Nomad) e R$ 749,89 na caixinha = R$ 500,00 de reserva de tranquilidade + R$ 249,89 de oportunidade. As vendas de outubro foram reinvestidas em compras; a sobra é do aporte normal e passa para 11/2026 como oportunidade"
  },
  {
    id: "2026-10-31-alertas-1",
    data: "2026-10-31",
    alertas: [
      { t: "ITSA4", cond: "abaixo", preco: 12.00, nota: "Itaúsa a R$ 12: teto sem crescimento (~R$ 11,83) e ~17% abaixo do teto da régua (R$ 14,44)" },
      { t: "LAVV3", cond: "abaixo", preco: 5.40, nota: "1ª parcela (lote de 5) só depois do release do 3T26: conferir lucro, dívida líquida, VSO e distratos" },
      { t: "LAVV3", cond: "abaixo", preco: 4.50, nota: "2ª parcela (~0,6× o patrimônio), mesmas condições" }
    ],
    nota: "Alertas pedidos no chat de 31/10/2026 (ITSA4 perto de R$ 12; LAVV3 pela análise completa)"
  },
  {
    id: "2026-10-31-alertas-2",
    data: "2026-10-31",
    alertas: [
      { t: "LAVV3", cond: "abaixo", preco: 6.84, nota: "Preço de compra da régua (teto R$ 9,12 pelo P/VP justo, margem 25%). Lote de 5 só depois do release do 3T26; R$ 5,40 e R$ 4,50 viram 2ª e 3ª parcelas" }
    ],
    nota: "Régua das incorporadoras revista em 31/10/2026: Graham limitado pelo P/VP justo pela rentabilidade"
  },
  {
    id: "2026-11-03-caixa-1",
    data: "2026-11-03",
    macro: { caixa: 800.00 },
    caixaCfg: { reserva: 500 },
    nota: "Caixinha em 03/11/2026: R$ 800,00 = R$ 500,00 de reserva de emergência + R$ 300,00 de oportunidade (a oportunidade tinha praticamente zerado e o Felipe repôs R$ 300,00)"
  },
  {
    id: "2026-11-05-caixa-1",
    data: "2026-11-05",
    macro: { caixa: 700.00 },
    caixaCfg: { reserva: 500 },
    nota: "Caixinha em 05/11/2026 (contado no chat): R$ 700,00 = R$ 500,00 de reserva de emergência + R$ 200,00 de oportunidade"
  },
  {
    id: "2026-11-08-aporte-1",
    data: "2026-11-08",
    caixaCfg: { aportes: [ { desde: "2026-10", valor: 300 }, { desde: "2026-11", valor: 400 } ] },
    nota: "Aporte mensal sobe para R$ 400,00 a partir de novembro/2026 (contado no chat de 08/11/2026); outubro continua R$ 300,00. Lido pelo cartão 'Aporte do mês' (spec 009, US4); enquanto ele não existir, o painel segue usando aporteMensal"
  },
  {
    id: "2026-12-08-caixa-1",
    data: "2026-12-08",
    macro: { caixa: 814.14, pctCDI: 115 },
    caixaCfg: { reserva: 508.84 },
    nota: "Realocação de 08/12/2026 (print do Investidor10): CDB Nubank 'Mente tranquila' 115% CDI R$ 508,84 = reserva de emergência; CDB Nubank 'Oportunidade' 115% CDI R$ 305,30 = reserva de oportunidade. Fora do caixa do painel até o Felipe dizer o destino: RDB Nubank 'Seguro PJ' 100% CDI R$ 864,96 e Tesouro Selic 2031 0,04 (R$ 813,88). Sem aporte novo no dia além do Tesouro IPCA+ 2032 (R$ 31,58)"
  },
  {
    id: "2026-12-28-caixa-1",
    data: "2026-12-28",
    macro: { caixa: 1032.44, pctCDI: 115 },
    caixaCfg: { reserva: 508.84 },
    nota: "Extrato de custódia Nubank 28/12/2026 16h17: os 2 CDBs de 08/12 não aparecem mais; caixinha 'Turbo' (RDB, resgate imediato) R$ 1.032,44 = R$ 508,84 de reserva de emergência + R$ 523,60 de oportunidade. Fora do caixa do painel: caixinha 'Tranquilidade PJ' R$ 11,07 (dinheiro da empresa) e Tesouro Selic 2031 0,04 (R$ 820,20) até o Felipe dizer o destino. % do CDI da Turbo a confirmar. Os R$ 920 das vendas de 23/12 caem em 29/12 e vão para a caixinha como reserva de oportunidade"
  },
  {
    id: "2026-12-29-caixa-1",
    data: "2026-12-29",
    macro: { caixa: 1953.10, pctCDI: 115 },
    caixaCfg: { reserva: 508.84 },
    nota: "29/12 (contado no chat): entraram R$ 920,46 das vendas de 23/12 (painel tinha 920,42) + R$ 0,20 de provento da MELK3 ⇒ vão para a caixinha como reserva de oportunidade (Felipe 28/12). Caixa = Turbo R$ 1.032,44 + R$ 920,66 = R$ 1.953,10 (reserva de emergência 508,84; oportunidade 1.444,26). Fora daqui até confirmar: R$ 126,78 de 'sobras de provisão de compras' (mesmo valor das ITSA4 de 28/12, que liquidam em 30/12) e os R$ 290,05 da venda do GGRC11 (liquida em 30/12)"
  }
];
