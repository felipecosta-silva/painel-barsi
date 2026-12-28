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
    "TIMS3:venda": "proteção manual:TIMS3:protecao vale (26/12). Teto 19,60 (aprovado 26/12) = DPA em dinheiro R$ 1,80 (dividendos + JCP; recompra NÃO conta) ÷ 9,2%. Manter as 7 até a data-com do complemento de 2026; vender as 7 se a remuneração em caixa de 2027 vier < R$ 1,80/ação. Rever com o plano 2027 da TIM (fev/27; remuneração até abr/27)",
    "TRXF11:compra": "acima de 5% da carteira e recorrente R$ 0,63 contra R$ 0,93 pago; esperar o relatório de nov/26",
    "RZAG11:compra": "sem folga; esperar o relatório de out/26 (Uniggel em RJ)"
  },
  // Ordens para remontar todo dia no Nubank (ordem limitada vale só até o fechamento). Rodada 48 lê este bloco.
  ordensDia: [
    { ticker: "ITSA4", quant: 5, limite: 12.70, desde: "2027-01-04", ate: "2027-01-29", texto: "aporte de janeiro (aprovado 26/12): restam 5 de 15 (10 compradas em 28/12 a 12,67–12,70); consenso máximo dos canais; teto 14,46" },
    { ticker: "BBSE3", quant: 1, limite: 35.00, desde: "2027-01-04", ate: "2027-01-29", texto: "aporte de janeiro (aprovado 26/12): completa a 5ª ação; sem tolerância (risco de renovação com o BB)" },
    { ticker: "PSSA3", quant: 1, limite: 40.50, limiteRegra: 43.17, desde: "2027-01-04", ate: "2027-01-29", texto: "aporte de janeiro (aprovado 26/12): régua de compounder R59, entrada 43,17" },
    { ticker: "GGRC11", tipo: "venda", quant: 35, limite: 8.20, desde: "2026-12-29", ate: "2027-01-08", texto: "VENDA TOTAL antecipada (aprovada 28/12; ordem de 28/12 a 8,28 aguardando execução — se não executar, repor no dia seguinte, mínimo 8,20): recorrente out 0,0835 / nov 0,0739 < 0,09 (gatilho cumprido), Renault −14,5% em 2027 e 36% do patrimônio já em cotas de outros FIIs (cotas cruzadas com fundos ligados à gestora)" }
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
    },
    // --- COMPRAR SE CHEGAR (triagem 26/12/2026, aprovada pelo Felipe em 26/12) ---
    { id: "manual:CPFE3:compra2", ticker: "CPFE3", tipo: "compra", condicao: "<=", valor: 38.00,
      texto: "2º degrau (1 ação). Data-com só em abr/27: comprar antes. Invalida: payout < 60% ou capex acima do plano",
      fonte: "triagem de entrada 26/12/2026 · dossiê CPFE3" },
    { id: "manual:ABCB4:compra", ticker: "ABCB4", tipo: "compra", condicao: "<=", valor: 21.00,
      texto: "lote inicial de 5 (banco de atacado, inadimplência 0,6%, ROE 15%). Conferir o ROE do 4T26 (fev/27) ≥ 14% e o CET1 ≥ 10,5%. Pesa nas financeiras (BBSE3/PSSA3/BBDC4/ITSA4)",
      fonte: "triagem de entrada 26/12/2026 · dossiê ABCB4" },
    { id: "manual:KORE11:compra", ticker: "KORE11", tipo: "compra", condicao: "<=", valor: 61.75,
      texto: "1 cota (lajes Kinea, P/VP 0,61). Só se o resultado do mês ≥ R$ 0,58 e a AGE de 12/01/27 aprovar a recompra. Régua de lajes 9,91% e margem 15%",
      fonte: "triagem de entrada 26/12/2026 · RG KORE11 nov/26" },
    { id: "manual:PMLL11:compra", ticker: "PMLL11", tipo: "compra", condicao: "<=", valor: 92.00,
      texto: "1 cota (shopping, slot vazio). Só com o recorrente de nov–dez ≥ R$ 0,77 e guidance de 2027 ≥ 0,85. Esperar o anúncio do corte de jan/27",
      fonte: "triagem de entrada 26/12/2026 · dossiê PMLL11" },
    { id: "manual:KNSC11:compra", ticker: "KNSC11", tipo: "compra", condicao: "<=", valor: 7.50,
      texto: "papel CDI high grade (margem 5%) pelo resultado atual ~0,087/mês. Papel já é ~41% dos FIIs: no máximo 10 cotas",
      fonte: "triagem de entrada 26/12/2026 · Kinea out/nov 2026" },
    { id: "manual:SAPR11:compra", ticker: "SAPR11", tipo: "compra", condicao: "<=", valor: 26.66,
      texto: "segmento novo (saneamento). Preço de compra da régua (teto 29,62). Lote inicial pequeno; conferir dossiê antes",
      fonte: "aprovado 28/12/2026 · plano dos R$ 920" },
    { id: "manual:KLBN11:compra", ticker: "KLBN11", tipo: "compra", condicao: "<=", valor: 11.69,
      texto: "segmento novo (papel & embalagens, régua 9%). Preço de compra da régua (teto 14,62). Lote inicial pequeno; conferir dossiê antes",
      fonte: "aprovado 28/12/2026 · plano dos R$ 920" },
    // --- SÓ OBSERVAR (chega com 👁, não é ordem de compra) ---
    { id: "manual:HGRU11:observar", ticker: "HGRU11", tipo: "observar", condicao: "<=", valor: 105.00,
      texto: "renda urbana âncora, mas paga 0,95 com recorrente de 0,80 (out/26). Comprar só se 2 relatórios mostrarem recorrente ≥ pago (efeito Atacadão)",
      fonte: "triagem de entrada 26/12/2026 · RG HGRU11 out/26" },
    { id: "manual:RBVA11:observar", ticker: "RBVA11", tipo: "observar", condicao: "<=", valor: 7.00,
      texto: "pago 0,09 contra recorrente 0,075 e vacância de 6,5% → 9,7%. Só reavaliar se a vacância parar de subir por 2 relatórios",
      fonte: "triagem de entrada 26/12/2026 · dossiê RBVA11" },
    { id: "manual:BRCO11:troca", ticker: "BRCO11", tipo: "observar", condicao: "<=", valor: 105.00,
      texto: "TROCA, não entrada nova: possível destino do dinheiro do GGRC11 dentro do galpão (sem aumentar o peso de galpão). Galpão AAA, vacância 1,6%, lucro acumulado de R$ 36 mi",
      fonte: "triagem de entrada 26/12/2026 · dossiê BRCO11" }
  ]
};
