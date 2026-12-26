// Regras manuais de alerta do Painel Barsi (Rodada 32-B)
// CMIG4, VALE3 e PMLL11 foram omitidos conforme revisão 32: o robô cobre automaticamente via preço <= compra do dados/tetos.js.
window.FEHMIR_ALERTAS_REGRAS = {
  atualizado: "2026-12-26",
  // Regra de oportunidade em Renda Fixa longo prazo (Rodada 41 — fonte única para painel e alertas.py).
  rendaFixa: {
    ipcaEsperado: 5.2,        // Focus/IPCA corrente; o Claude atualiza (30/11/26: Focus IPCA 2027 5,19%, 7ª alta; era 4,6)
    ipcaMinOportunidade: 7.0, // IPCA+ real >= 7,0% = oportunidade
    ipcaMinRara: 7.5,         // >= 7,5% = "rara"
    folgaEmpatePre: 1.5,      // prefixado só se a inflação de empate >= ipcaEsperado + 1,5 p.p.
    vencimentos: [2029, 2035] // faixa de vencimento analisada (sem juros semestrais)
  },
  // Regra automática (preço <= compra do tetos.js) vale só para a carteira + esta lista.
  vigiar: ["CMIG4", "VALE3", "PMLL11"],
  // Decisões que bloqueiam o alerta automático (revisar quando o motivo cair).
  silenciar: {
    "TIMS3:venda": "proteção manual:TIMS3:protecao vale (26/12). Teto 16,03 (R59) supõe payout de 90% do LPA depois de 2026, projeção de canal e não do RI; o dossiê (teto pelo piso do guidance ~R$ 23,7) manda manter as 7. Rever quando a TIM anunciar a remuneração de 2027 (até abr/27)",
    "TRXF11:compra": "acima de 5% da carteira e recorrente R$ 0,63 contra R$ 0,93 pago; esperar o relatório de nov/26",
    "RZAG11:compra": "sem folga; esperar o relatório de out/26 (Uniggel em RJ)"
  },
  // Ordens para remontar todo dia no Nubank (ordem limitada vale só até o fechamento). Rodada 48 lê este bloco.
  ordensDia: [
    { ticker: "ITSA4", quant: 15, limite: 12.70, desde: "2027-01-04", ate: "2027-01-29", texto: "aporte de janeiro (aprovado 26/12): consenso máximo dos canais; teto 14,46" },
    { ticker: "BBSE3", quant: 1, limite: 35.00, desde: "2027-01-04", ate: "2027-01-29", texto: "aporte de janeiro (aprovado 26/12): completa a 5ª ação; sem tolerância (risco de renovação com o BB)" },
    { ticker: "PSSA3", quant: 1, limite: 40.50, limiteRegra: 43.17, desde: "2027-01-04", ate: "2027-01-29", texto: "aporte de janeiro (aprovado 26/12): régua de compounder R59, entrada 43,17" },
    { ticker: "GGRC11", tipo: "venda", quant: 17, limite: 8.20, desde: "2027-01-04", ate: "2027-01-08", texto: "VENDA de metade (aprovada 26/12): recorrente out 0,0835 / nov 0,0739 < 0,09 (gatilho cumprido) e Renault −14,5% em 2027. As outras 18 só pelo RG de dez/26 (fim de jan): vender se recorrente < 0,09 ou sem guidance 2027" }
  ],
  regras: [
    {
      id: "manual:TIMS3:protecao",
      ticker: "TIMS3",
      tipo: "venda",
      condicao: "<=",
      valor: 19.60,
      texto: "PROTEÇÃO (aprovada 26/12): vender as 7 se cair a R$ 19,60 (−10% de 21,83) sem o Ibovespa cair junto. Vender também se a TIM anunciar remuneração de 2027 < R$ 1,80/ação. Quando a spec 017 entrar, a queda relativa ao índice substitui este preço fixo",
      fonte: "aprovado pelo Felipe 26/12/2026 · lição TRXF11"
    },
    {
      id: "manual:VISC11:compra",
      ticker: "VISC11",
      tipo: "compra",
      condicao: "<=",
      valor: 98.50,
      texto: "1–2 cotas (shopping; recorrente pós-venda R$ 0,73 ⇒ teto ~R$ 98,5). Se o RG de dez/26 mostrar recorrente ≥ R$ 0,80 sem ganho de venda, o gatilho sobe para R$ 103,50",
      fonte: "dossiê VISC11 25/12/2026 (RG nov/26)"
    },
    {
      id: "manual:VALE3:compra1",
      ticker: "VALE3",
      tipo: "compra",
      condicao: "<=",
      valor: 50.00,
      texto: "escada de giro, 1ª ação (aporte óbvio do Léo; ~15% de margem com minério ~US$ 90). Máx. 3% da carteira na VALE3",
      fonte: "aprovado pelo Felipe 25/12/2026 · dossiê VALE3"
    },
    {
      id: "manual:VALE3:compra2",
      ticker: "VALE3",
      tipo: "compra",
      condicao: "<=",
      valor: 46.80,
      texto: "escada de giro, 2ª ação (20% de margem com minério ~US$ 90)",
      fonte: "aprovado pelo Felipe 25/12/2026 · dossiê VALE3"
    },
    {
      id: "manual:VALE3:compra3",
      ticker: "VALE3",
      tipo: "compra",
      condicao: "<=",
      valor: 41.00,
      texto: "escada de giro, 3ª ação (minério em estresse)",
      fonte: "aprovado pelo Felipe 25/12/2026 · dossiê VALE3"
    },
    {
      id: "manual:TAEE11:compra",
      ticker: "TAEE11",
      tipo: "compra",
      condicao: "<=",
      valor: 31.00,
      texto: "gatilho com desconto após revisão da alavancagem",
      fonte: "dossiê TAEE11 / Rodada 31"
    },
    {
      id: "manual:BBSE3:compra",
      ticker: "BBSE3",
      tipo: "compra",
      condicao: "<=",
      valor: 35.00,
      texto: "ordem oportunística (limite 35,00 desde 17/12; após a 5ª ação, só depois do 4T26)",
      fonte: "dossiê BBSE3 / Rodada 31 / vídeos 17/12"
    },
    {
      id: "manual:ITSA4:compra",
      ticker: "ITSA4",
      tipo: "compra",
      condicao: "<=",
      valor: 12.70,
      texto: "CSLL de bancos 25% aprovada no Congresso (11/12): reforço só a ≤ 12,70",
      fonte: "dossiê ITSA4 / vídeos 17/12"
    },
    {
      id: "manual:ISAE4:compra",
      ticker: "ISAE4",
      tipo: "compra",
      condicao: "<=",
      valor: 18.15,
      texto: "ordem aberta",
      fonte: "dossiê ISAE4 / Rodada 31"
    },
    {
      id: "manual:SAPR4:compra",
      ticker: "SAPR4",
      tipo: "compra",
      condicao: "<=",
      valor: 3.40,
      texto: "saneamento (segmento que falta): teto conferido R$ 3,1–3,4 (lucro deprimido, dividendo baixo até ~2030); o 5,98 do painel é otimista",
      fonte: "decisão Felipe 07/12/2026 (análise de 07/12; era 5,38)"
    },
    {
      id: "manual:CPFE3:compra",
      ticker: "CPFE3",
      tipo: "compra",
      condicao: "<=",
      valor: 40.00,
      texto: "1 ação (geração/distribuição; lucro estável, ROE 25%, DY ~8,7%); teto conferido R$ 42–44,7",
      fonte: "decisão Felipe 07/12/2026 (análise de 07/12)"
    },
    {
      id: "manual:WEGE3:compra",
      ticker: "WEGE3",
      tipo: "compra",
      condicao: "<=",
      valor: 42.00,
      texto: "compounder com margem",
      fonte: "dossiê WEGE3 / Rodada 31"
    },
    {
      id: "manual:TESOURO-IPCA-2032:taxa",
      ticker: "TESOURO-IPCA-2032",
      tipo: "taxa",
      condicao: ">=",
      valor: 7.50,
      texto: "aporte R$ 40–50 até a meta de 5%",
      fonte: "Rodada 32 / Tesouro IPCA+"
    }
  ]
};
