// Regras manuais de alerta do Painel Barsi (Rodada 32-B)
// CMIG4, VALE3 e PMLL11 foram omitidos conforme revisão 32: o robô cobre automaticamente via preço <= compra do dados/tetos.js.
window.FEHMIR_ALERTAS_REGRAS = {
  atualizado: "2026-11-29",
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
    "TRXF11:compra": "acima de 5% da carteira e recorrente R$ 0,63 contra R$ 0,93 pago; esperar o relatório de nov/26",
    "RZAG11:compra": "sem folga; esperar o relatório de out/26 (Uniggel em RJ)"
  },
  // Ordens para remontar todo dia no Nubank (ordem limitada vale só até o fechamento). Rodada 48 lê este bloco.
  ordensDia: [
    { ticker: "PSSA3", quant: 1, limite: 42.00, limiteRegra: 42.99, ate: "2026-12-31", texto: "aporte de dezembro" },
    { ticker: "BBSE3", quant: 2, limite: 35.00, limiteRegra: 35.50, ate: "2026-12-31", texto: "aporte de dezembro (ordem a 35,00 desde 08/12)" }
  ],
  regras: [
    {
      id: "manual:VISC11:compra",
      ticker: "VISC11",
      tipo: "compra",
      condicao: "<=",
      valor: 91.65,
      texto: "até 2 cotas (reposição de shopping)",
      fonte: "dossiê VISC11 / Rodada 31"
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
      valor: 35.50,
      texto: "ordem oportunística",
      fonte: "dossiê BBSE3 / Rodada 31"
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
      id: "manual:PSSA3:compra",
      ticker: "PSSA3",
      tipo: "compra",
      condicao: "<=",
      valor: 42.99,
      texto: "1 ação: limite da régua R$ 42,99; ordem montada na corretora a R$ 42,00 em 07/12 (se passar de 42 e ficar ≤ 42,99, pode subir a ordem)",
      fonte: "decisão Felipe 02/12/2026, confirmada 03/12 (segue o Léo mesmo com o painel em 32,91; era 36,08)"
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
