"""Testes unitários de frescor de cotações e fallback Yahoo em varrer_mercado.py (Rodada 49)."""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from alertas import _dias_uteis_entre  # noqa: E402
from varrer_mercado import resolver_cotacao  # noqa: E402


def main() -> int:
    hoje_qua = dt.date(2026, 12, 9)  # quarta-feira

    # 1. d1 velho (07/12 = 2 dias úteis), mas meta.regularMarketTime do proprio diario já é 08/12 -> atualiza sem chamar fallback
    chamou = []
    def fb_nao_deve(_s):
        chamou.append(_s)
        return None
    diario_meta_ok = {"chart": {"result": [{"meta": {"regularMarketPrice": 12.95, "regularMarketTime": int(dt.datetime(2026, 12, 8, 21, 5, tzinfo=dt.timezone.utc).timestamp())}}]}}
    r1 = resolver_cotacao("ITSA4.SA", diario_meta_ok, {"c": [13.11], "d1": "2026-12-07"}, hoje_qua, buscador_yahoo=fb_nao_deve)
    assert r1["velho_antes"] is True and r1["p_velho"] is False, r1
    assert r1["preco"] == 12.95 and r1["data"] == "2026-12-08" and not chamou, r1

    # 2. d1 velho (04/12) + meta também velho (04/12) -> chama fallback Yahoo e recupera 08/12 (12.95)
    diario_velho = {"chart": {"result": [{"meta": {"regularMarketPrice": 13.39, "regularMarketTime": int(dt.datetime(2026, 12, 4, 21, 0, tzinfo=dt.timezone.utc).timestamp())}}]}}
    r2 = resolver_cotacao("ITSA4.SA", diario_velho, {"c": [13.39], "d1": "2026-12-04"}, hoje_qua, buscador_yahoo=lambda s: (12.95, dt.date(2026, 12, 8)))
    assert r2["velho_antes"] is True and r2["p_velho"] is False, r2
    assert r2["preco"] == 12.95 and r2["data"] == "2026-12-08", r2

    # 3. Tanto diario quanto fallback seguem velhos (04/12) -> marca p_velho=True
    r3 = resolver_cotacao("XXXX3.SA", diario_velho, {"c": [10.0], "d1": "2026-12-04"}, hoje_qua, buscador_yahoo=lambda s: (10.0, dt.date(2026, 12, 4)))
    assert r3["velho_antes"] is True and r3["p_velho"] is True and r3["data"] == "2026-12-04", r3

    # 4. Segunda-feira 07/12 com fechamento de sexta 04/12 -> atraso = 1 dia útil -> NÃO é velho
    hoje_seg = dt.date(2026, 12, 7)
    r4 = resolver_cotacao("PETR4.SA", diario_velho, {"c": [41.78], "d1": "2026-12-04"}, hoje_seg, buscador_yahoo=fb_nao_deve)
    assert r4["velho_antes"] is False and r4["p_velho"] is False and not chamou, r4

    # 5. Validação do dados/mercado.js gerado: todo ativo possui campo 'd' (ISO) e pVelho coerente com FEHMIR_MERCADO_META.gerado
    m_txt = (ROOT / "dados" / "mercado.js").read_text(encoding="utf-8")
    merc = json.loads(re.search(r"FEHMIR_MERCADO\s*=\s*(\[.*?\]);", m_txt, re.S).group(1))
    meta_m = re.search(r"FEHMIR_MERCADO_META\s*=\s*\{[^}]*\"gerado\"\s*:\s*\"(\d{4}-\d{2}-\d{2})", m_txt)
    ref_data = dt.date.fromisoformat(meta_m.group(1)) if meta_m else dt.date.today()
    assert len(merc) > 100, f"mercado.js pequeno demais: {len(merc)}"
    sem_d = [x.get("t") for x in merc if not x.get("d")]
    assert not sem_d, f"Ativos sem campo 'd' em dados/mercado.js: {sem_d[:10]}"
    velhos_calc = [x["t"] for x in merc if _dias_uteis_entre(dt.date.fromisoformat(x["d"]), ref_data) > 1]
    sem_flag = [t for t in velhos_calc if not next(x for x in merc if x["t"] == t).get("pVelho")]
    assert not sem_flag, f"Ativos velhos sem pVelho=True: {sem_flag[:10]}"

    print(f"OK varrer_mercado_test: 4/4 fixtures + validação de {len(merc)} ativos em dados/mercado.js (velhos={len(velhos_calc)}) passaram.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
