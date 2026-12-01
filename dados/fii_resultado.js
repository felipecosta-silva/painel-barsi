/* Resultado recorrente e reserva dos FIIs — preenchido a partir de relatório gerencial no Fundos.NET ou fonte datada.
   Por mês e por cota: pago = rendimento distribuído; recorrente = receita recorrente líquida por cota;
   naoRecorrente = lucro de venda / reserva / não recorrente; tipo = "tijolo" | "papel"; reserva = R$/cota acumulada após o mês (null = não informado no RG).
   conferido: false = fonte secundária (vídeo), conferir no relatório no Fundos.NET. */
window.FEHMIR_FII_RESULTADO = {
  "GGRC11": [
    { mes: "2026-09", tipo: "tijolo", reserva: null, pago: 0.10, recorrente: 0.096, naoRecorrente: 0.004, origem: "reserva acumulada",
      fonte: "Vídeo Maicon Trindade (Investidor de Fábrica) de 16/11/2026 (03:38–03:50): gera R$ 0,096/cota e usa R$ 0,004 de reserva; vídeo Beca Alcântara de 16/11 usa dados de set/26 (PL ~R$ 4 bi)", conferido: false }
  ],
  "XPML11": [
    { mes: "2026-09", tipo: "tijolo", reserva: 0.95, pago: 0.92, recorrente: 0.50, naoRecorrente: 0.42, origem: "reserva acumulada",
      fonte: "Vídeos de 16/11/2026: André (Mestre da Riqueza, 06:28) — receita operacional líquida R$ 32,3 mi contra R$ 59,1 mi distribuídos em set/26 (~64,2 mi cotas ⇒ R$ 0,50/cota); Eric Leonardo (05:05) — R$ 0,50 de caixa; reserva caiu de R$ 4,12 (jan) para R$ 0,95/cota (set)", conferido: false }
  ],
  "BTLG11": [
    { mes: "2026-09", tipo: "tijolo", reserva: 0.00, pago: 0.81, recorrente: 0.78, naoRecorrente: 0.03, origem: "sem reserva acumulada (resultado acumulado R$ 0,00/cota; diferença sem lastro recorrente no mês)",
      fonte: "Relatório gerencial de set/26 (Fundos.NET id 1369174, publicado 04/11/2026, pág. 3): Resultado Fundo R$ 55,46 mi = R$ 0,78/cota (0,00 eventual) × Distribuição R$ 0,81/cota; Resultado acumulado R$ 268,95 mil = R$ 0,00/cota (reserva zerada); ainda não há relatório de out/26 publicado no Fundos.NET", conferido: true }
  ],
  "VISC11": [
    { mes: "2026-10", tipo: "tijolo", reserva: null, pago: 0.84, recorrente: 0.82, naoRecorrente: 0.02, origem: "não recorrente / reserva na média 2026 (média mensal recorrente 2026: R$ 0,90 − R$ 0,08 = R$ 0,82/cota; out/26 isolado 1,32 − 0,48 = 0,84; set/26 0,99 − 0,37 = 0,62; ago/26 0,76)",
      fonte: "Relatórios gerenciais ago–out/26 (Fundos.NET ids 1312320 pág. 6, 1342455 pág. 7, 1373305 pág. 11): média mensal recorrente 2026 de R$ 0,82/cota contra R$ 0,84 distribuído; reserva não informada no RG", conferido: true }
  ],
  "TRXF11": [
    { mes: "2026-10", tipo: "tijolo", reserva: 0.04, pago: 0.93, recorrente: 0.63, naoRecorrente: 0.30, origem: "consumo de reserva acumulada (caiu de R$ 0,51 para R$ 0,04/cota em out/26; média 3m recorrente R$ 0,62)",
      fonte: "Relatório gerencial de out/26 (Fundos.NET id 1371440, pág. 13): Resultado Operacional R$ 60,54 mi = R$ 0,63/cota (média 3m R$ 0,62) × Distribuição R$ 0,93/cota; Rendimento Acumulado caiu de R$ 31,70 mi (R$ 0,51) para R$ 3,51 mi (R$ 0,04/cota)", conferido: true }
  ],
  "HGBS11": [
    { mes: "2026-10", tipo: "tijolo", reserva: 0.071, pago: 0.17, recorrente: 0.123, naoRecorrente: 0.047, origem: "lucro de vendas acumulado (Jardim Sul 19%, I Fashion Outlet)",
      fonte: "Relatório gerencial de out/26 (Fundos.NET id 1388726): resultado operacional R$ 19,07 mi = R$ 0,123/cota (receita imobiliária 0,154 + outras 0,012 − despesas 0,042); resultado total 0,116; média 2026 do operacional R$ 0,143/cota; reserva R$ 0,071/cota após out; guidance de 0,17 só para 2026", conferido: true }
  ],
  "PMLL11": [
    { mes: "2026-10", tipo: "tijolo", reserva: 0.18, pago: 1.00, recorrente: 0.77, naoRecorrente: 0.02, origem: "extraordinárias VISC11 (R$ 0,04) + Park Sul (R$ 0,03) líquidas de descasamento temporário (−R$ 0,05) = +R$ 0,02; restante (+R$ 0,21) via consumo de reserva acumulada",
      fonte: "Relatório gerencial de out/26 (Fundos.NET id 1390466, 20.108.428 cotas): receita total R$ 0,91/cota − despesas R$ 0,12/cota = resultado distribuível R$ 0,79/cota (−R$ 0,07 extraordinárias VISC11 0,04 + Park Sul 0,03; +R$ 0,05 descasamento temporário de caixa de shopping) ⇒ recorrente R$ 0,77/cota; reserva caiu de R$ 0,56 para R$ 0,18/cota; guidance R$ 1,00 mantido só no 2S26", conferido: true }
  ],
  "GARE11": [
    { mes: "2026-08", tipo: "tijolo", reserva: null, pago: 0.083, recorrente: 0.085, naoRecorrente: 0.00, origem: "resultado operacional imobiliário + TVMs/caixa",
      fonte: "Relatório gerencial de out/26 (Fundos.NET id 1397612, publicado 30/11/2026, pág. 12 DRE): ago/26 resultado R$ 0,085/cota × distribuição R$ 0,083/cota; reserva acumulada por cota não informada no RG", conferido: true },
    { mes: "2026-09", tipo: "tijolo", reserva: null, pago: 0.083, recorrente: 0.086, naoRecorrente: 0.00, origem: "resultado operacional imobiliário + TVMs/caixa",
      fonte: "Relatório gerencial de out/26 (Fundos.NET id 1397612, publicado 30/11/2026, pág. 12 DRE): set/26 resultado R$ 0,086/cota × distribuição R$ 0,083/cota; reserva acumulada por cota não informada no RG", conferido: true },
    { mes: "2026-10", tipo: "tijolo", reserva: null, pago: 0.083, recorrente: 0.083, naoRecorrente: 0.00, origem: "cobertura integral pelo resultado operacional mensal",
      fonte: "Relatório gerencial de out/26 (Fundos.NET id 1397612, publicado 30/11/2026, pág. 12 DRE): out/26 resultado R$ 0,083/cota × distribuição R$ 0,083/cota (12M R$ 1,013 gerado × R$ 0,996 distribuído); reserva acumulada não informada no RG", conferido: true }
  ],
  "MXRF11": [
    { mes: "2025-10", tipo: "papel", reserva: 0.0212, pago: 0.100, recorrente: 0.100, naoRecorrente: 0.000, origem: "regime caixa (CRIs, permutas, FIIs)", fonte: "Relatório gerencial set/26 (Fundos.NET id 1367646, publicado 03/11/2026, págs. 4–5): gráfico mensal 12M", conferido: true },
    { mes: "2025-11", tipo: "papel", reserva: 0.0212, pago: 0.098, recorrente: 0.100, naoRecorrente: 0.000, origem: "regime caixa (CRIs, permutas, FIIs)", fonte: "Relatório gerencial set/26 (Fundos.NET id 1367646, págs. 4–5)", conferido: true },
    { mes: "2025-12", tipo: "papel", reserva: 0.0212, pago: 0.100, recorrente: 0.098, naoRecorrente: 0.002, origem: "regime caixa + reserva correção monetária", fonte: "Relatório gerencial set/26 (Fundos.NET id 1367646, págs. 4–5)", conferido: true },
    { mes: "2026-01", tipo: "papel", reserva: 0.0212, pago: 0.100, recorrente: 0.095, naoRecorrente: 0.005, origem: "regime caixa + reserva correção monetária", fonte: "Relatório gerencial set/26 (Fundos.NET id 1367646, págs. 4–5)", conferido: true },
    { mes: "2026-02", tipo: "papel", reserva: 0.0212, pago: 0.100, recorrente: 0.096, naoRecorrente: 0.004, origem: "regime caixa + reserva correção monetária", fonte: "Relatório gerencial set/26 (Fundos.NET id 1367646, págs. 4–5)", conferido: true },
    { mes: "2026-03", tipo: "papel", reserva: 0.0212, pago: 0.095, recorrente: 0.097, naoRecorrente: 0.000, origem: "regime caixa (CRIs, permutas, FIIs)", fonte: "Relatório gerencial set/26 (Fundos.NET id 1367646, págs. 4–5)", conferido: true },
    { mes: "2026-04", tipo: "papel", reserva: 0.0212, pago: 0.100, recorrente: 0.101, naoRecorrente: 0.000, origem: "regime caixa (CRIs, permutas, FIIs)", fonte: "Relatório gerencial set/26 (Fundos.NET id 1367646, págs. 4–5)", conferido: true },
    { mes: "2026-05", tipo: "papel", reserva: 0.0212, pago: 0.100, recorrente: 0.101, naoRecorrente: 0.000, origem: "regime caixa (CRIs, permutas, FIIs)", fonte: "Relatório gerencial set/26 (Fundos.NET id 1367646, págs. 4–5)", conferido: true },
    { mes: "2026-06", tipo: "papel", reserva: 0.0212, pago: 0.100, recorrente: 0.110, naoRecorrente: 0.000, origem: "regime caixa (CRIs, permutas, FIIs)", fonte: "Relatório gerencial set/26 (Fundos.NET id 1367646, págs. 4–5)", conferido: true },
    { mes: "2026-07", tipo: "papel", reserva: 0.0212, pago: 0.100, recorrente: 0.092, naoRecorrente: 0.008, origem: "regime caixa + reserva correção monetária", fonte: "Relatório gerencial set/26 (Fundos.NET id 1367646, págs. 4–5)", conferido: true },
    { mes: "2026-08", tipo: "papel", reserva: 0.0212, pago: 0.100, recorrente: 0.094, naoRecorrente: 0.006, origem: "regime caixa + reserva correção monetária", fonte: "Relatório gerencial set/26 (Fundos.NET id 1367646, págs. 4–5)", conferido: true },
    { mes: "2026-09", tipo: "papel", reserva: 0.0212, pago: 0.100, recorrente: 0.099, naoRecorrente: 0.001, origem: "regime caixa + consumo de reserva de correção monetária (R$ 12,00 mi = R$ 0,0212/cota)",
      fonte: "Relatório gerencial set/26 (Fundos.NET id 1367646, publicado 03/11/2026, págs. 2, 4–5): resultado caixa R$ 56,37 mi (R$ 0,099/cota) × R$ 56,72 mi distribuído (R$ 0,100/cota); 12M R$ 562,82 mi × R$ 568,71 mi; reserva R$ 12,00 mi (R$ 0,0212/cota)", conferido: true }
  ],
  "RECR11": [
    { mes: "2025-11", tipo: "papel", reserva: null, pago: 0.8194, recorrente: 0.8195, naoRecorrente: 0.00, origem: "regime caixa (CRIs/FIIs)", fonte: "Relatório gerencial out/26 (Fundos.NET id 1373276, pág. 12 DRE Gerencial): R$ 21,67 mi ÷ 26.441.650 cotas", conferido: true },
    { mes: "2025-12", tipo: "papel", reserva: null, pago: 0.8100, recorrente: 0.8548, naoRecorrente: 0.00, origem: "regime caixa (CRIs/FIIs)", fonte: "Relatório gerencial out/26 (Fundos.NET id 1373276, pág. 12 DRE Gerencial): R$ 22,60 mi ÷ 26.441.650 cotas", conferido: true },
    { mes: "2026-01", tipo: "papel", reserva: null, pago: 0.8276, recorrente: 0.7876, naoRecorrente: 0.04, origem: "regime caixa (descasamento mensal)", fonte: "Relatório gerencial out/26 (Fundos.NET id 1373276, pág. 12 DRE Gerencial): R$ 20,82 mi ÷ 26.441.650 cotas", conferido: true },
    { mes: "2026-02", tipo: "papel", reserva: null, pago: 0.7253, recorrente: 0.7254, naoRecorrente: 0.00, origem: "regime caixa (CRIs/FIIs)", fonte: "Relatório gerencial out/26 (Fundos.NET id 1373276, pág. 12 DRE Gerencial): R$ 19,18 mi ÷ 26.441.650 cotas", conferido: true },
    { mes: "2026-03", tipo: "papel", reserva: null, pago: 1.0335, recorrente: 1.0336, naoRecorrente: 0.00, origem: "regime caixa (CRIs/FIIs)", fonte: "Relatório gerencial out/26 (Fundos.NET id 1373276, pág. 12 DRE Gerencial): R$ 27,33 mi ÷ 26.441.650 cotas", conferido: true },
    { mes: "2026-04", tipo: "papel", reserva: null, pago: 1.0525, recorrente: 1.0525, naoRecorrente: 0.00, origem: "regime caixa (CRIs/FIIs)", fonte: "Relatório gerencial out/26 (Fundos.NET id 1373276, pág. 12 DRE Gerencial): R$ 27,83 mi ÷ 26.441.650 cotas", conferido: true },
    { mes: "2026-05", tipo: "papel", reserva: null, pago: 1.1180, recorrente: 1.1180, naoRecorrente: 0.00, origem: "regime caixa (CRIs/FIIs)", fonte: "Relatório gerencial out/26 (Fundos.NET id 1373276, pág. 12 DRE Gerencial): R$ 29,56 mi ÷ 26.441.650 cotas", conferido: true },
    { mes: "2026-06", tipo: "papel", reserva: null, pago: 1.0759, recorrente: 1.0759, naoRecorrente: 0.00, origem: "regime caixa (CRIs/FIIs)", fonte: "Relatório gerencial out/26 (Fundos.NET id 1373276, pág. 12 DRE Gerencial): R$ 28,45 mi ÷ 26.441.650 cotas", conferido: true },
    { mes: "2026-07", tipo: "papel", reserva: null, pago: 1.0987, recorrente: 1.1234, naoRecorrente: 0.00, origem: "regime caixa (CRIs/FIIs)", fonte: "Relatório gerencial out/26 (Fundos.NET id 1373276, pág. 12 DRE Gerencial): R$ 29,71 mi ÷ 26.441.650 cotas", conferido: true },
    { mes: "2026-08", tipo: "papel", reserva: null, pago: 0.7373, recorrente: 0.7373, naoRecorrente: 0.00, origem: "regime caixa (CRIs/FIIs)", fonte: "Relatório gerencial out/26 (Fundos.NET id 1373276, pág. 12 DRE Gerencial): R$ 19,50 mi ÷ 26.441.650 cotas", conferido: true },
    { mes: "2026-09", tipo: "papel", reserva: null, pago: 0.6182, recorrente: 0.6229, naoRecorrente: 0.00, origem: "regime caixa (CRIs/FIIs)", fonte: "Relatório gerencial out/26 (Fundos.NET id 1373276, pág. 12 DRE Gerencial): R$ 16,47 mi ÷ 26.441.650 cotas", conferido: true },
    { mes: "2026-10", tipo: "papel", reserva: null, pago: 0.7636, recorrente: 0.7638, naoRecorrente: 0.00, origem: "regime caixa (CRIs/FIIs)",
      fonte: "Relatório gerencial out/26 (Fundos.NET id 1373276, publicado 09/11/2026, págs. 2 e 12 DRE Gerencial): lucro caixa R$ 20,20 mi (R$ 0,7638/cota) × distribuição R$ 20,20 mi (R$ 0,7636/cota); 12M R$ 283,31 mi caixa × R$ 282,40 mi distribuído; reserva não informada no RG", conferido: true }
  ]
};

/* Spec 019 (US2, T012) — Concentração máxima por devedor/grupo em FIIs de papel (% do PL). */
window.FEHMIR_FII_CONCENTRACAO = {
  "RECR11": {
    devedor: "Grupo Matarazzo (Hotel Rosewood 1/2 + Matarazzo Retail/Suítes)",
    pct: 12.7,
    data: "2026-10",
    fonte: "Relatório gerencial out/26 (Fundos.NET id 1373276, págs. 5, 7 e 20): 6 CRIs somam R$ 295,15 mi ÷ PL R$ 2.323,86 mi"
  }
};
