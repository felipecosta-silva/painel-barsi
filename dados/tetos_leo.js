/* Tetos e faixas de entrada do Léo (Geração Dividendos) extraídos de transcrições, notas A–T e dossiês.
   Uso exclusivamente comparativo para ações fora de Commodities e FIIs (Rodada 33, Parte A2).
   Campos opcionais (spec 014):
     compra       preço máximo de compra dito pelo Léo (R$)
     margem       margem de segurança que ele usou para chegar à compra (%)
     data_compra  data (AAAA-MM-DD) em que ele falou a compra, quando diferente de `data`
     conferido    true = valor conferido contra transcrição/dossiê; false = proposta automática "a conferir"
                  (nunca entra em alerta; o painel só mostra na Ficha)
     anteriores   histórico [{teto|compra, data, video, timestamp}] dos valores substituídos
   window.FEHMIR_TETOS_LEO_PROPOSTAS: propostas do robô (tools/transcricao/tetos_leo.py propor), todas
   conferido:false até `tetos_leo.py aprovar <id>`. Só título do vídeo, data e timestamp (sem trecho). */
window.FEHMIR_TETOS_LEO_META = {
  gerado: "2026-12-26",
  fonte: "Transcrições Geração Dividendos (66 arquivos), notas A–T, MANUAL-ANALISE.md e dossiês",
  regra: "Fora de Commodities, valores exibidos apenas como referência/comparação na Ficha; divergência > 20% gera aviso."
};
window.FEHMIR_TETOS_LEO = {
  // === AÇÕES ===
  "VALE3": {
    t: "VALE3", classe: "acao",
    teto: 60.00,
    metodo: "DCF (LL ≈ FCL)",
    taxa_ou_k: "k=18%",
    dpa_ou_lucro: "LL 2026 R$ 31,1 bi (9M US$ 4,629 bi + 4T US$ 1,3 bi × R$ 5,25)",
    g: "5% a.a.",
    faixa_entrada: "Compra óbvia R$ 50–55 (margem 20% = R$ 48,00; em 23/11 citou R$ 57 interessante)",
    data: "2026-10-30",
    video: "Vale voltou a ficar barata? Vale a pena comprar agora?",
    timestamp: "[27:52–32:37]",
    conferido: true
  },
  "PETR4": {
    t: "PETR4", classe: "acao",
    teto: 42.02,
    metodo: "Bazin projetivo sobre FCL (DCF clássico R$ 52,80–55,07)",
    taxa_ou_k: "DY 10% (DCF k=20%)",
    dpa_ou_lucro: "FCL 2026 R$ 120,35 bi × 45% = DPA R$ 4,20 (PN 2027–31 ajusta p/ R$ 3,81)",
    g: "0% (2027), 5% (2028+)",
    faixa_entrada: "Não aporta a R$ 43,50 exigindo 10% DY",
    data: "2026-11-11",
    video: "Por que a Petrobras de hoje paga muito menos dividendos que antes?",
    timestamp: "[35:12–44:00]",
    conferido: true
  },
  "ITSA4": {
    t: "ITSA4", classe: "acao",
    teto: 15.57,
    metodo: "DCF Buffett 3a (Bazin projetivo 7% R$ 13,84 / 6% R$ 16,15)",
    taxa_ou_k: "k=15% (Bazin DY 7%)",
    dpa_ou_lucro: "LL R$ 18,1 bi, payout 60% (DPA ~R$ 0,97)",
    g: "6% a.a.",
    faixa_entrada: "Aportou a R$ 12,94 (out/26); prefere sobre ITUB se desconto s/ NAV > 20–22%",
    data: "2026-11-10",
    video: "ITSA4 voltou a ficar barata? Vale a pena comprar agora?",
    timestamp: "[22:24–27:58]"
  },
  "ITUB4": {
    t: "ITUB4", classe: "acao",
    teto: 44.85,
    metodo: "DCF (Ward)",
    taxa_ou_k: "Prêmio 2% sobre cupom (g=6% 4a, perp. 3%)",
    dpa_ou_lucro: "LL R$ 49,0 bi; ~16% margem de segurança a R$ 38,45",
    g: "6% a.a. (4 anos) + 3% perp.",
    faixa_entrada: "Margem de segurança ~16% a R$ 38,45 (teto R$ 44,85 em 10/12)",
    data: "2026-12-10",
    video: "BRADESCO OU ITAÚ: QUAL A MELHOR OPORTUNIDADE PARA INVESTIR HOJE?",
    timestamp: "[18:27–20:02]",
    conferido: true
  },
  "BBSE3": {
    t: "BBSE3", classe: "acao",
    teto: 41.00,
    metodo: "DCF / Bazin projetivo (em 04/11: Bazin R$ 42,33 a 9% / DCF R$ 44,04)",
    taxa_ou_k: "DY 9% (CAPM k=14,75–15%)",
    dpa_ou_lucro: "LL pess. R$ 8,0 bi (ref. R$ 8,7 bi), payout 85%",
    g: "0% (proj.)",
    faixa_entrada: "Bom preço R$ 36,00 (compra forte ≤ R$ 32–33)",
    data: "2026-11-19",
    video: "Top 3 ações em oportunidade para investir hoje! (e BBSE3 3T26 04/11)",
    timestamp: "[17:33–21:33]"
  },
  "PSSA3": {
    t: "PSSA3", classe: "acao",
    teto: 44.00,
    metodo: "DCF clássico (DCF Buffett R$ 52,00; Bazin 6% R$ 42,00)",
    taxa_ou_k: "k=16% (Bazin DY 6%)",
    dpa_ou_lucro: "LL 2026 R$ 3,241 bi, payout 50%",
    g: "—",
    faixa_entrada: "R$ 44 \"baita preço\"; comprou a R$ 46 e vendeu puts a R$ 46 / R$ 41",
    data: "2026-11-05",
    video: "PSSA3 despencando: hora de comprar?",
    timestamp: "[40:47–44:44]"
  },
  "BBDC3": {
    t: "BBDC3", classe: "acao",
    teto: 15.80,
    metodo: "Bazin projetivo (DCF clássico R$ 14,62–15,00 / Buffett R$ 17,36)",
    taxa_ou_k: "DY 8% (DCF k=18%)",
    dpa_ou_lucro: "LL 2026 R$ 25,6 bi (+4% 2027), payout 60%, DPA R$ 1,38",
    g: "4,8% (inflação)",
    faixa_entrada: "~30% de margem na faixa R$ 12,75–12,90",
    data: "2026-11-06",
    video: "Bradesco surpreendeu no resultado: hora de comprar? (e Top 3 19/11)",
    timestamp: "[30:13–36:38]"
  },
  "BBDC4": {
    t: "BBDC4", classe: "acao",
    teto: 17.00,
    metodo: "DCF Ward (perp. 3%; ref. atual alinhada a BBDC3 ~R$ 15,80)",
    taxa_ou_k: "k=20% (nov/26 k=18%)",
    dpa_ou_lucro: "LL R$ 24,6 bi (nov/26 R$ 25,6 bi), payout 60–65%",
    g: "3–4,8%",
    faixa_entrada: "Margem ~30% abaixo de R$ 13,00 (ref. Top 3 19/11)",
    data: "2026-03-30",
    video: "Nunca mais compre um banco caro (e Top 3 19/11 [03:09–05:33])",
    timestamp: "[29:25–33:27]"
  },
  "BBAS3": {
    t: "BBAS3", classe: "acao",
    teto: 16.11,
    metodo: "DCF ex-tesouraria (R$ 17,75 menos pessimista)",
    taxa_ou_k: "k=20%",
    dpa_ou_lucro: "LL 2026 R$ 10 bi (+5% 2027 → R$ 14 bi em 2030)",
    g: "gradual até 2030",
    faixa_entrada: "Compra ≤ R$ 12,88 (margem 20% sobre o teto de R$ 16,11)",
    data: "2026-11-12",
    video: "A real situação de BBAS3: o pior ainda está por vir",
    timestamp: "[28:57–31:23]",
    compra: 12.88,
    margem: 20,
    data_compra: "2026-12-18",
    video_compra: "Louise Barsi mudou de ideia sobre Banco do Brasil? | REACT",
    timestamp_compra: "[37:35–39:12]",
    conferido: true,
    anteriores: [
      { compra: 13.69, data: "2026-11-12", video: "A real situação de BBAS3: o pior ainda está por vir", timestamp: "[28:57–31:23]", nota: "Compra ≤ R$ 13,69 (\"não compro acima de R$ 14\")" }
    ]
  },
  "ABCB4": {
    t: "ABCB4", classe: "acao",
    teto: 28.00,
    metodo: "DCF 5 anos (−20% risco estatal)",
    taxa_ou_k: "k=20%",
    dpa_ou_lucro: "LL ~R$ 1,014 bi (+4% 2027), payout 60–70%",
    g: "—",
    faixa_entrada: "Boa para concentrar dividendos (~20% margem abaixo de R$ 28)",
    data: "2026-11-19",
    video: "Top 3 ações em oportunidade para investir hoje!",
    timestamp: "[23:09–25:33]"
  },
  "SANB11": {
    t: "SANB11", classe: "acao",
    teto: 16.25,
    metodo: "DCF Ward (Bazin 3A R$ 15,00 / Proj. R$ 14,00)",
    taxa_ou_k: "k=20% (DY 6–8%)",
    dpa_ou_lucro: "LL 2025 R$ 15,6 bi, payout 60%, DPA R$ 0,89",
    g: "6,53% (3% perp.)",
    faixa_entrada: "Margem curta a R$ 15 (upside ~8%)",
    data: "2026-03-30",
    video: "Nunca mais compre um banco caro",
    timestamp: "[10:21–28:38]"
  },
  "TAEE11": {
    t: "TAEE11", classe: "acao",
    teto: 37.00,
    metodo: "DCF misto conservador (regulatório puro ~R$ 27; limite prático R$ 32–33)",
    taxa_ou_k: "Baixo risco ajustado",
    dpa_ou_lucro: "LL reg. R$ 800 mi / IFRS R$ 1,8 bi / misto R$ 1,1–1,3 bi",
    g: "conservador",
    faixa_entrada: "Trava de compra máxima ≤ R$ 32–33 (PM R$ 33); mantém sem vender",
    data: "2026-09-02",
    video: "Precisamos falar de TAESA: poucos entenderam o que está acontecendo",
    timestamp: "[22:23–25:33]"
  },
  "CMIG4": {
    t: "CMIG4", classe: "acao",
    teto: 10.81,
    metodo: "DCF 5 anos (Bazin projetivo 8% ~R$ 11,90)",
    taxa_ou_k: "k=16% (Bazin DY 8%)",
    dpa_ou_lucro: "LL R$ 3,8 bi (equiv. ON/PN), payout 60%",
    g: "4,5%",
    faixa_entrada: "Sem aporte a R$ 10–11 (prefere CPFE3 com maior margem)",
    data: "2026-08-25",
    video: "CMIG4 vs CPFE3: qual é a melhor elétrica?",
    timestamp: "[33:35–39:58]"
  },
  "CPFE3": {
    t: "CPFE3", classe: "acao",
    teto: 48.00,
    metodo: "DCF (revisado p/ ~48 em 17/11; Bazin 8% R$ 50,00)",
    taxa_ou_k: "k=16% (Bazin DY 8%)",
    dpa_ou_lucro: "LL R$ 6,0 bi, payout 70%",
    g: "4,74%",
    faixa_entrada: "Comprou a R$ 42–43,11 e vendeu puts a R$ 40,48 / R$ 42",
    data: "2026-08-25",
    video: "CMIG4 vs CPFE3 (e Estratégia em queda 17/11 [08:52–12:09])",
    timestamp: "[27:15–33:35]"
  },
  "TIMS3": {
    t: "TIMS3", classe: "acao",
    teto: 22.42,
    metodo: "Bazin projetivo FCL (DCF base R$ 19,37 / guidance R$ 23,87)",
    taxa_ou_k: "DY 10% FCL (DCF k=14%)",
    dpa_ou_lucro: "FCL guidance R$ 5,3 bi (100% payout) / LL base R$ 4,3 bi",
    g: "4,5–5%",
    faixa_entrada: "Compra ≤ R$ 19,00 (PM R$ 18,69); teto setorial telecom ≤ 5%",
    data: "2026-09-30",
    video: "Por que TIM e Vivo estão caindo tanto? Fim das telefônicas?",
    timestamp: "[05:37–07:13, 18:21–23:10]"
  },
  "SAPR4": {
    t: "SAPR4", classe: "acao",
    teto: 8.44,
    metodo: "DCF (k=15% dá R$ 8,29–8,44; k=13,75% dá R$ 9,26)",
    taxa_ou_k: "k=15%",
    dpa_ou_lucro: "LL projetado R$ 1,5 bi",
    g: "4,5–6%",
    faixa_entrada: "Manter sem vender acima de R$ 8,65",
    data: "2026-10-12",
    video: "Quando vender uma ação? O erro que muitos investidores cometem",
    timestamp: "[00:00–08:01]"
  },
  "SAPR11": {
    t: "SAPR11", classe: "acao",
    teto: 44.00,
    metodo: "DCF (faixa R$ 43–45)",
    taxa_ou_k: "k=15%",
    dpa_ou_lucro: "LL projetado R$ 1,5 bi",
    g: "4,5–6%",
    faixa_entrada: "Manter sem vender próximo ao teto",
    data: "2026-10-12",
    video: "Quando vender uma ação? O erro que muitos investidores cometem",
    timestamp: "[00:00–08:01]"
  },
  "WIZC3": {
    t: "WIZC3", classe: "acao",
    teto: 6.53,
    metodo: "DCF 3 anos sem run-off e sem Inter (~R$ 8,34 se distribuir R$ 1,81/ação)",
    taxa_ou_k: "DCF 3a",
    dpa_ou_lucro: "LL R$ 110 mi (ex-Inter e ex-run-off)",
    g: "—",
    faixa_entrada: "Mantém sem aportar (comprou a R$ 5,70)",
    data: "2026-11-23",
    video: "ADEUS INSS #35: Chegamos em R$ 10.864,72 investidos!",
    timestamp: "[39:10–41:33]"
  },
  "BRBI11": {
    t: "BRBI11", classe: "acao",
    teto: 21.50,
    metodo: "DCF Ward (faixa R$ 21–22)",
    taxa_ou_k: "k≈15%",
    dpa_ou_lucro: "—",
    g: "—",
    faixa_entrada: "Só vende se bater R$ 30; momento A citado em R$ 11–12",
    data: "2026-07-26",
    video: "Mentoria Quando vender + Membros #6",
    timestamp: "[39:08]"
  },
  "FIQE3": {
    t: "FIQE3", classe: "acao",
    teto: 8.00,
    metodo: "DCF / avaliação própria",
    taxa_ou_k: "—",
    dpa_ou_lucro: "—",
    g: "—",
    faixa_entrada: "Entrou a R$ 3,30–3,60 (PM 3,45); a R$ 4,37 sem margem",
    data: "2026-07-26",
    video: "Mentoria Quando vender + Membros #6",
    timestamp: "[38:21–39:08]"
  },
  "KLBN11": {
    t: "KLBN11", classe: "acao",
    teto: 16.48,
    metodo: "Projetivo (FCD)",
    taxa_ou_k: "—",
    dpa_ou_lucro: "EBITDA ajustado / alavancagem Puma II",
    g: "—",
    faixa_entrada: "Só aumenta com margem de 25% (≈ R$ 12,36; KLBN4 ≈ R$ 2,10–2,20)",
    data: "2026-12-14",
    video: "Klabin abaixo de R$ 3! É momento de investir?",
    timestamp: "[31:54–32:43]",
    compra: 12.36,
    margem: 25,
    conferido: true,
    anteriores: [
      { teto: 16.50, data: "2025-10-18", video: "Dossiê KLBN4.md (Membros #6 18/10/25)", timestamp: "[37:32]", metodo: "FCD citado em dossiê (faixa R$ 16–17)" }
    ]
  },
  "KLBN4": {
    t: "KLBN4", classe: "acao",
    teto: 3.30,
    metodo: "Projetivo (FCD) da KLBN11 ÷ 5 (16,48 ÷ 5)",
    taxa_ou_k: "—",
    dpa_ou_lucro: "—",
    g: "—",
    faixa_entrada: "Compra ≈ R$ 2,47 (12,36 ÷ 5); no vídeo: \"R$ 2,10, R$ 2,20 na preferencial\"",
    data: "2026-12-14",
    video: "Klabin abaixo de R$ 3! É momento de investir?",
    timestamp: "[31:54–32:43]",
    compra: 2.47,
    margem: 25,
    anteriores: [
      { teto: 3.30, data: "2025-10-18", video: "Membros #6: Na minha opinião essa carteira tem muitos ativos", timestamp: "[37:32]", metodo: "Referência de faixa unitária Léo (1/5 da KLBN11 R$ 16,50)" }
    ]
  },
  "CXSE3": {
    t: "CXSE3", classe: "acao",
    teto: 12.16,
    metodo: "Bazin projetivo (2023; citação 2025: < R$ 14 barganha)",
    taxa_ou_k: "DY 6% (exige 7,5%)",
    dpa_ou_lucro: "LL R$ 3,368 bi, payout 65% (2023)",
    g: "—",
    faixa_entrada: "Abaixo de R$ 14,00–14,50 considerado barganha (out/25)",
    data: "2023-09-21",
    video: "Como calcular preço-teto projetivo (e Membros #6 18/10/25 [36:45])",
    timestamp: "[12:50–13:40]"
  },
  "AURE3": {
    t: "AURE3", classe: "acao",
    teto: 13.76,
    metodo: "Bazin projetivo (payout 48%; R$ 8,60 a 30%)",
    taxa_ou_k: "DY 6%",
    dpa_ou_lucro: "LL R$ 1,742 bi (anualiz. 1S23)",
    g: "—",
    faixa_entrada: "No limite a R$ 13,84 (2023)",
    data: "2023-09-21",
    video: "Como calcular preço-teto projetivo na prática",
    timestamp: "[10:23–12:01]"
  },
  "CSMG3": {
    t: "CSMG3", classe: "acao",
    teto: 45.00,
    metodo: "Avaliação própria (citado em exemplo de take profit a R$ 60)",
    taxa_ou_k: "—",
    dpa_ou_lucro: "—",
    g: "—",
    faixa_entrada: "Exemplo de realização quando cotada a R$ 60",
    data: "2026-07-26",
    video: "Mentoria: Quando vender uma ação?",
    timestamp: "[25:18, 49:38]"
  },

  // === FIIs ===
  "TRXF11": {
    t: "TRXF11", classe: "fii",
    teto: 62.60,
    metodo: "Gordon FII Ward (pess. R$ 56–61; otim. R$ 71–83)",
    taxa_ou_k: "Pré curto líq. 12,63% + 3% = 15,63%",
    dpa_ou_lucro: "Recorrente R$ 0,75/mês (pess. R$ 0,63/mês)",
    g: "1% a 2%",
    faixa_entrada: "Não compra a R$ 54,40 (alerta governança e reserva zerada)",
    data: "2026-11-13",
    video: "A verdade por trás da queda do TRXF11",
    timestamp: "[19:16–33:45]"
  },
  "GARE11": {
    t: "GARE11", classe: "fii",
    teto: 8.84,
    metodo: "Gordon ajustado FII (dossiê anterior jun/26 R$ 12,35)",
    taxa_ou_k: "IPCA + prêmio",
    dpa_ou_lucro: "Conservador R$ 0,90/ano (R$ 0,075/mês)",
    g: "~2%",
    faixa_entrada: "Comprou a R$ 8,13–8,14 (~10% margem em ~R$ 8,00)",
    data: "2026-08-18",
    video: "ADEUS INSS #31 e #32",
    timestamp: "[18:11–18:59]"
  },
  "GGRC11": {
    t: "GGRC11", classe: "fii",
    teto: 10.69,
    metodo: "Gordon ajustado FII (R$ 11,88 se considerar R$ 1,20/ano)",
    taxa_ou_k: "NTN-B 2050 + 2%",
    dpa_ou_lucro: "Conservador R$ 1,08–1,10/ano (pago R$ 1,20)",
    g: "2%",
    faixa_entrada: "Comprou a R$ 9,80 (jul/ago/26)",
    data: "2026-08-18",
    video: "ADEUS INSS #32: Aproveitando a queda dos FIIs",
    timestamp: "[16:37–18:11]"
  },
  "PORD11": {
    t: "PORD11", classe: "fii",
    teto: 9.33,
    metodo: "Fluxo descontado FII",
    taxa_ou_k: "IPCA curto + 4%",
    dpa_ou_lucro: "R$ 1,20/ano (R$ 0,10/mês)",
    g: "—",
    faixa_entrada: "Abaixo de R$ 8,30 barato; comprou a R$ 7,90–8,01",
    data: "2026-08-18",
    video: "ADEUS INSS #32 (e #35 23/11 [44:45])",
    timestamp: "[13:27, 19:48–20:38]"
  },
  "XPLG11": {
    t: "XPLG11", classe: "fii",
    teto: 96.00,
    metodo: "Fluxo descontado FII",
    taxa_ou_k: "IPCA LP + 2%",
    dpa_ou_lucro: "R$ 9,80/ano (12m)",
    g: "—",
    faixa_entrada: "Comprou 1 cota a R$ 91,62 (jul/26)",
    data: "2026-07-20",
    video: "ADEUS INSS #31: Tirei MXRF11 da carteira",
    timestamp: "[12:48–14:26]"
  },
  "LVBI11": {
    t: "LVBI11", classe: "fii",
    teto: 107.10,
    metodo: "Arbitragem de incorporação HGLG11 (VP/VP = 0,7283)",
    taxa_ou_k: "8–10% real (ancoragem)",
    dpa_ou_lucro: "R$ 0,80/LVBI → R$ 0,84 equiv. HGLG",
    g: "—",
    faixa_entrada: "Compra < R$ 100 (R$ 99,35 = HGLG11 a R$ 136,40)",
    data: "2026-11-09",
    video: "16% ao ano com HGLG11: estratégia de arbitragem",
    timestamp: "[09:40–22:34]"
  },
  "BTLG11": {
    t: "BTLG11", classe: "fii",
    teto: 97.60,
    metodo: "Ancoragem IPCA + 8–9% (DY ~9,71% a R$ 97,60)",
    taxa_ou_k: "8–10% isento",
    dpa_ou_lucro: "R$ 0,79/mês (~9,71% a.a.)",
    g: "—",
    faixa_entrada: "Raro < R$ 94; comprou a R$ 93,52 em 23/11",
    data: "2026-10-28",
    video: "Top 3 FIIs em oportunidade (e #35 23/11 [43:09])",
    timestamp: "[41:30–43:06]"
  }
};

window.FEHMIR_TETOS_LEO_PROPOSTAS = [
];
