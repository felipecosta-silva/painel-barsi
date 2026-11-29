/* Resultado recorrente dos FIIs que pagam mais do que geram — preenchido pelo Assistente a partir de relatório gerencial ou resumo de vídeo.
   Por mês e por cota: pago = rendimento distribuído; recorrente = aluguéis e juros menos despesas, sem lucro de venda de imóvel;
   naoRecorrente = o que veio de venda de imóvel, ganho de capital ou reserva; origem = de onde veio.
   Só entram fundos e meses com o dado lido em fonte datada. conferido: false = fonte secundária (vídeo), conferir no relatório no Fundos.NET. */
window.FEHMIR_FII_RESULTADO = {
  "GGRC11": [
    { mes: "2026-09", pago: 0.10, recorrente: 0.096, naoRecorrente: 0.004, origem: "reserva acumulada",
      fonte: "Vídeo Maicon Trindade (Investidor de Fábrica) de 16/11/2026 (03:38–03:50): gera R$ 0,096/cota e usa R$ 0,004 de reserva; vídeo Beca Alcântara de 16/11 usa dados de set/26 (PL ~R$ 4 bi). O número 'R$ 9,32 mi × R$ 10,58 mi' da imprensa (usado antes) é de quando o fundo era ~3,5× menor e foi descartado", conferido: false }
  ],
  "XPML11": [
    { mes: "2026-09", pago: 0.92, recorrente: 0.50, naoRecorrente: 0.42, origem: "reserva acumulada",
      fonte: "Vídeos de 16/11/2026: André (Mestre da Riqueza, 06:28) — receita operacional líquida R$ 32,3 mi contra R$ 59,1 mi distribuídos em set/26 (~64,2 mi cotas ⇒ R$ 0,50/cota); Eric Leonardo (05:05) — R$ 0,50 de caixa; reserva caiu de R$ 4,12 (jan) para R$ 0,95/cota (set)", conferido: false }
  ],
  "BTLG11": [
    { mes: "2026-09", pago: 0.81, recorrente: 0.78, naoRecorrente: 0.03, origem: "sem reserva acumulada (resultado acumulado R$ 0,00/cota; diferença sem lastro recorrente no mês)",
      fonte: "Relatório gerencial de set/26 (Fundos.NET id 1369174, publicado 04/11/2026, pág. 3): Resultado Fundo R$ 55,46 mi = R$ 0,78/cota (0,00 eventual) × Distribuição R$ 0,81/cota; Resultado acumulado R$ 268,95 mil = R$ 0,00/cota (reserva zerada); ainda não há relatório de out/26 publicado no Fundos.NET", conferido: true }
  ],
  "VISC11": [
    { mes: "2026-10", pago: 0.84, recorrente: 0.82, naoRecorrente: 0.02, origem: "não recorrente / reserva na média 2026 (média mensal recorrente 2026: R$ 0,90 − R$ 0,08 = R$ 0,82/cota; out/26 isolado 1,32 − 0,48 = 0,84; set/26 0,99 − 0,37 = 0,62; ago/26 0,76)",
      fonte: "Relatórios gerenciais ago–out/26 (Fundos.NET ids 1312320 pág. 6, 1342455 pág. 7, 1373305 pág. 11): média mensal recorrente 2026 de R$ 0,82/cota contra R$ 0,84 distribuído", conferido: true }
  ],
  "TRXF11": [
    { mes: "2026-10", pago: 0.93, recorrente: 0.63, naoRecorrente: 0.30, origem: "consumo de reserva acumulada (caiu de R$ 0,51 para R$ 0,04/cota em out/26; média 3m recorrente R$ 0,62)",
      fonte: "Relatório gerencial de out/26 (Fundos.NET id 1371440, pág. 13): Resultado Operacional R$ 60,54 mi = R$ 0,63/cota (média 3m R$ 0,62) × Distribuição R$ 0,93/cota; Rendimento Acumulado caiu de R$ 31,70 mi (R$ 0,51) para R$ 3,51 mi (R$ 0,04/cota)", conferido: true }
  ],
  "HGBS11": [
    { mes: "2026-10", pago: 0.17, recorrente: 0.123, naoRecorrente: 0.047, origem: "lucro de vendas acumulado (Jardim Sul 19%, I Fashion Outlet)",
      fonte: "Relatório gerencial de out/26 (Fundos.NET id 1388726): resultado operacional R$ 19,07 mi = R$ 0,123/cota (receita imobiliária 0,154 + outras 0,012 − despesas 0,042); resultado total 0,116; média 2026 do operacional R$ 0,143/cota; reserva R$ 0,071/cota após out; guidance de 0,17 só para 2026", conferido: true }
  ],
  "PMLL11": [
    { mes: "2026-10", pago: 1.00, recorrente: 0.77, naoRecorrente: 0.02, origem: "extraordinárias VISC11 (R$ 0,04) + Park Sul (R$ 0,03) líquidas de descasamento temporário (−R$ 0,05) = +R$ 0,02; restante (+R$ 0,21) via consumo de reserva acumulada",
      fonte: "Relatório gerencial de out/26 (Fundos.NET id 1390466, 20.108.428 cotas): receita total R$ 0,91/cota − despesas R$ 0,12/cota = resultado distribuível R$ 0,79/cota (−R$ 0,07 extraordinárias VISC11 0,04 + Park Sul 0,03; +R$ 0,05 descasamento temporário de caixa de shopping) ⇒ recorrente R$ 0,77/cota; reserva caiu de R$ 0,56 para R$ 0,18/cota; guidance R$ 1,00 mantido só no 2S26", conferido: true }
  ]
};
