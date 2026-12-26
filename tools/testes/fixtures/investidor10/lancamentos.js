// Fixture sintética da Spec 020 (fora de ordem propositalmente, com comentários // e casos extremos).
window.FEHMIR_LANC_ASSIST = [
  // 1) Compra antes do corte (2026-12-08)
  {
    id: "2026-12-07-ITSA4-C-1",
    data: "2026-12-07",
    tipo: "Compra",
    ticker: "itsa4",
    cat: "AÇÕES",
    quant: 2,
    preco: 13.30,
    taxa: 0.01,
    moeda: "BRL",
    nota: "antes do corte"
  },
  // 2) Compra exatamente no dia do corte (2026-12-08 -> fica fora)
  {
    id: "2026-12-08-TAEE11-C-1",
    data: "2026-12-08",
    tipo: "Compra",
    ticker: "TAEE11",
    cat: "AÇÕES",
    quant: 1,
    preco: 35.00,
    taxa: 0.01,
    moeda: "BRL",
    nota: "no dia do corte"
  },
  // 3) Segundo igual no mesmo dia (fora de ordem antes do -1)
  {
    id: "2026-12-15-BBSE3-C-2",
    data: "2026-12-15",
    tipo: "Compra",
    ticker: "BBSE3",
    cat: "AÇÕES",
    quant: 1,
    preco: 32.50,
    taxa: 0.02,
    moeda: "BRL",
    nota: "segunda compra igual"
  },
  // 4) Renda fixa depois do corte (nao_suportado)
  {
    id: "2026-12-18-TESOURO-IPCA-2032-C-1",
    data: "2026-12-18",
    tipo: "Compra",
    ticker: "TESOURO-IPCA-2032",
    cat: "RENDA FIXA",
    quant: 1,
    preco: 3158.00,
    taxa: 0.00,
    moeda: "BRL",
    taxaContratada: 7.63,
    vencimento: "2032-08-15"
  },
  // 5) Compra em USD fracionada (nao_suportado por categoria/moeda/fração)
  {
    id: "2026-12-16-SCHD-C-1",
    data: "2026-12-16",
    tipo: "Compra",
    ticker: "SCHD",
    cat: "ETFS",
    quant: 0.5,
    preco: 28.40,
    taxa: 0.00,
    moeda: "USD",
    cambio: 5.50
  },
  // 6) Cripto fracionada (nao_suportado)
  {
    id: "2026-12-17-BTC-C-1",
    data: "2026-12-17",
    tipo: "Compra",
    ticker: "BTC",
    cat: "CRIPTO",
    quant: 0.00016877,
    preco: 295076.14,
    taxa: 0.20,
    moeda: "BRL"
  },
  // 7) Ajuste depois do corte (ignorado)
  {
    id: "2026-12-12-LOGG3-V-1",
    data: "2026-12-12",
    tipo: "Venda",
    ticker: "LOGG3",
    cat: "AÇÕES",
    quant: 1,
    preco: 19.67,
    taxa: 0.01,
    moeda: "BRL",
    ajuste: true
  },
  // 8) Provento depois do corte (ignorado)
  {
    id: "2026-12-11-MXRF11-P-1",
    data: "2026-12-11",
    tipo: "Provento",
    ticker: "MXRF11",
    cat: "FIIS",
    quant: 50,
    preco: 0.10,
    taxa: 0.00,
    moeda: "BRL"
  },
  // 9) Remessa depois do corte (ignorado)
  {
    id: "2026-12-11-REMESSA-1",
    data: "2026-12-11",
    tipo: "Remessa",
    ticker: "REMESSA",
    cat: "CAIXA",
    quant: 1,
    preco: 300.00,
    taxa: 0.00,
    moeda: "BRL"
  },
  // 10) Já sincronizado no estado (com digital igual)
  {
    id: "2026-12-09-PSSA3-C-1",
    data: "2026-12-09",
    tipo: "Compra",
    ticker: "PSSA3",
    cat: "AÇÕES",
    quant: 1,
    preco: 42.00,
    taxa: 0.02,
    moeda: "BRL"
  },
  // 11) Já sincronizado no estado, mas com preço alterado depois no painel (42.00 -> 45.00)
  {
    id: "2026-12-10-TRXF11-V-1",
    data: "2026-12-10",
    tipo: "Venda",
    ticker: "TRXF11",
    cat: "FIIS",
    quant: 5,
    preco: 45.00,
    taxa: 0.09,
    moeda: "BRL"
  },
  // 12) Primeiro igual no mesmo dia
  {
    id: "2026-12-15-BBSE3-C-1",
    data: "2026-12-15",
    tipo: "Compra",
    ticker: "BBSE3",
    cat: "AÇÕES",
    quant: 1,
    preco: 32.50,
    taxa: 0.02,
    moeda: "BRL"
  },
  // 13) Venda válida pendente
  {
    id: "2026-12-14-GGRC11-V-1",
    data: "2026-12-14",
    tipo: "Venda",
    ticker: "GGRC11",
    cat: "FIIS",
    quant: 10,
    preco: 8.50,
    taxa: 0.03,
    moeda: "BRL"
  }
];
