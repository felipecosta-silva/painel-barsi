// Fixture do critério da spec 015 (janela de 6 meses; CDI do período 7,00%; Ibovespa 5,00%). Lida pelo CDP (placar.js)
// e pela conferência independente em Python (placar_conferencia.py). A decisão D é recente: fica "em andamento".
window.__FIX_PLACAR = {
 "hoje": "2026-12-31",
 "esperado": {"A": {"retorno": 0.15, "resultado": "acerto"}, "B": {"retorno": -0.10, "resultado": "acerto"}, "C": {"retorno": 0.233333, "resultado": "erro"},
              "avaliadas": 3, "acertos": 2, "taxa": 0.666667, "porTipo": {"comprar": [1, 1], "nao_comprar": [1, 1], "vender": [1, 0]}, "porClasse": {"acao": [3, 2]}, "emAndamento": 1},
 "decisoes": [
  {"id": "A", "data": "2026-01-05", "ticker": "FIXA3", "classe": "acao", "decisao": "comprar", "preco": 10.00, "teto": null, "compra": null, "motivo": "fixture A: compra", "dossie": "estudos/dossies/FIXA3.md", "fonte": "chat"},
  {"id": "B", "data": "2026-01-05", "ticker": "FIXB3", "classe": "acao", "decisao": "nao_comprar", "preco": 20.00, "teto": null, "compra": null, "motivo": "fixture B: não comprar", "dossie": "estudos/dossies/FIXB3.md", "fonte": "chat", "alternativa": "CDI"},
  {"id": "C", "data": "2026-01-05", "ticker": "FIXC3", "classe": "acao", "decisao": "vender", "preco": 30.00, "teto": null, "compra": null, "motivo": "fixture C: venda", "dossie": "estudos/dossies/FIXC3.md", "fonte": "chat"},
  {"id": "D", "data": "2026-10-01", "ticker": "FIXA3", "classe": "acao", "decisao": "comprar", "preco": 10.00, "teto": null, "compra": null, "motivo": "fixture D: recente", "dossie": "", "fonte": "chat"}
 ],
 "hist": {
  "FIXA3": {"d": ["2026-01-05", "2026-07-03", "2026-12-30"], "c": [10.00, 11.00, 12.00], "ev": [["2026-03-10", 0.50]]},
  "FIXB3": {"d": ["2026-01-05", "2026-07-03", "2026-12-30"], "c": [20.00, 18.00, 18.00], "ev": []},
  "FIXC3": {"d": ["2026-01-05", "2026-07-03", "2026-12-30"], "c": [30.00, 36.00, 36.00], "ev": [["2026-04-01", 1.00]]}
 },
 "bench": {
  "cdi": [["2026-01-05", 0], ["2026-07-03", 7.0], ["2026-12-30", 0]],
  "ibov": [["2026-01-05", 100], ["2026-07-03", 105], ["2026-12-30", 105]],
  "ifix": [["2026-01-05", 100], ["2026-07-03", 102], ["2026-12-30", 102]]
 }
};
