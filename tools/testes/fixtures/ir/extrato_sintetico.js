// Casos sintéticos da spec 016 (lidos pelo CDP ir_automatico.js e pela conferência Python ir_conferencia.py).
window.__FIX_IR = {
 "nota": "Casos sintéticos da spec 016 (US1 4–6, US2, US3). Usados pelo CDP (ir_automatico.js) e pela conferência Python (ir_conferencia.py).",
 "casos": [
  {"nome": "(a) vendas de ações de R$ 25.000 com lucro de R$ 1.000 ⇒ IR R$ 150 (DARF 150 − IRRF 1,25)", "mes": "2026-03",
   "extrato": [
    {"data": "2026-03-02", "tipo": "Compra", "ticker": "AAAA3", "cat": "AÇÕES", "quant": 1000, "preco": 24.00, "taxa": 0},
    {"data": "2026-03-10", "tipo": "Venda", "ticker": "AAAA3", "cat": "AÇÕES", "quant": 1000, "preco": 25.00, "taxa": 0}],
   "esperado": {"ir": 150.00, "darf": 148.75, "isento": false, "prej_acoes": 0}},
  {"nome": "(b) lucro de FII R$ 500 com prejuízo acumulado de R$ 779,35 ⇒ IR R$ 0 e saldo 279,35", "mes": "2026-04", "prejuizoInicial": [0, 779.35],
   "extrato": [
    {"data": "2026-04-01", "tipo": "Compra", "ticker": "FIIX11", "cat": "FIIS", "quant": 100, "preco": 10.00, "taxa": 0},
    {"data": "2026-04-20", "tipo": "Venda", "ticker": "FIIX11", "cat": "FIIS", "quant": 100, "preco": 15.00, "taxa": 0}],
   "esperado": {"ir": 0, "darf": 0, "prej_fii": 279.35}},
  {"nome": "(c) prejuízo de FII não abate lucro tributável de ações no mesmo mês", "mes": "2026-05",
   "extrato": [
    {"data": "2026-05-04", "tipo": "Compra", "ticker": "AAAA3", "cat": "AÇÕES", "quant": 1000, "preco": 24.00, "taxa": 0},
    {"data": "2026-05-04", "tipo": "Compra", "ticker": "FIIY11", "cat": "FIIS", "quant": 10, "preco": 100.00, "taxa": 0},
    {"data": "2026-05-15", "tipo": "Venda", "ticker": "AAAA3", "cat": "AÇÕES", "quant": 1000, "preco": 25.00, "taxa": 0},
    {"data": "2026-05-15", "tipo": "Venda", "ticker": "FIIY11", "cat": "FIIS", "quant": 10, "preco": 70.00, "taxa": 0}],
   "esperado": {"ir": 150.00, "prej_fii": 300.00, "prej_acoes": 0}},
  {"nome": "(d1) IR de R$ 7,50 − IRRF 1,05 = R$ 6,45 < R$ 10 ⇒ DARF 0, acumula", "mes": "2026-06",
   "extrato": [
    {"data": "2026-06-01", "tipo": "Compra", "ticker": "BBBB3", "cat": "AÇÕES", "quant": 1000, "preco": 20.95, "taxa": 0},
    {"data": "2026-06-10", "tipo": "Venda", "ticker": "BBBB3", "cat": "AÇÕES", "quant": 1000, "preco": 21.00, "taxa": 0},
    {"data": "2026-07-01", "tipo": "Compra", "ticker": "BBBB3", "cat": "AÇÕES", "quant": 1000, "preco": 20.95, "taxa": 0},
    {"data": "2026-07-10", "tipo": "Venda", "ticker": "BBBB3", "cat": "AÇÕES", "quant": 1000, "preco": 21.00, "taxa": 0}],
   "esperado": {"ir": 7.50, "darf": 0, "acum": 6.45}},
  {"nome": "(d2) mês seguinte soma o acumulado: 6,45 + 6,45 = DARF R$ 12,90", "mes": "2026-07",
   "extrato": [
    {"data": "2026-06-01", "tipo": "Compra", "ticker": "BBBB3", "cat": "AÇÕES", "quant": 1000, "preco": 20.95, "taxa": 0},
    {"data": "2026-06-10", "tipo": "Venda", "ticker": "BBBB3", "cat": "AÇÕES", "quant": 1000, "preco": 21.00, "taxa": 0},
    {"data": "2026-07-01", "tipo": "Compra", "ticker": "BBBB3", "cat": "AÇÕES", "quant": 1000, "preco": 20.95, "taxa": 0},
    {"data": "2026-07-10", "tipo": "Venda", "ticker": "BBBB3", "cat": "AÇÕES", "quant": 1000, "preco": 21.00, "taxa": 0}],
   "esperado": {"darf": 12.90, "acum": 0}},
  {"nome": "(f) prejuízo de ações em mês isento compensa lucro tributável depois", "mes": "2026-09",
   "extrato": [
    {"data": "2026-08-03", "tipo": "Compra", "ticker": "CCCC3", "cat": "AÇÕES", "quant": 100, "preco": 30.00, "taxa": 0},
    {"data": "2026-08-20", "tipo": "Venda", "ticker": "CCCC3", "cat": "AÇÕES", "quant": 100, "preco": 26.00, "taxa": 0},
    {"data": "2026-09-01", "tipo": "Compra", "ticker": "AAAA3", "cat": "AÇÕES", "quant": 1000, "preco": 24.00, "taxa": 0},
    {"data": "2026-09-15", "tipo": "Venda", "ticker": "AAAA3", "cat": "AÇÕES", "quant": 1000, "preco": 25.00, "taxa": 0}],
   "esperado": {"ir": 90.00, "prej_acoes": 0}}
 ],
 "fase2": [
  {"data": "2026-08-01", "tipo": "Compra", "ticker": "BTC", "cat": "CRIPTO", "quant": 0.001, "preco": 300000.00, "taxa": 0},
  {"data": "2026-08-15", "tipo": "Venda", "ticker": "BTC", "cat": "CRIPTO", "quant": 0.001, "preco": 350000.00, "taxa": 0}
 ]
}
;
