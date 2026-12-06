"""Testes automatizados para tools/fii_resultado.py (Rodada 34 / Spec 011)."""
import json
import pathlib
import shutil
import sys
import tempfile
import unittest
from unittest import mock

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "tools"))
import fii_resultado as fr  # noqa: E402

CACHE = RAIZ / "scratch" / "cvm_fii_cache"
DADOS_FII = RAIZ / "dados" / "fii_resultado.js"


def _conferidos_de(res_map):
    out = {}
    for tk, lst in res_map.items():
        for r in lst:
            if r.get("conferido") is True:
                out[(tk, r["mes"])] = r
    return out


class FiiResultadoTest(unittest.TestCase):
    def test_preserva_conferidos_e_concentracao_e_mxrf11(self):
        antes_res, antes_conc = fr.ler_existente(DADOS_FII)
        conf_antes = _conferidos_de(antes_res)
        self.assertGreaterEqual(len(conf_antes), 25)

        with tempfile.TemporaryDirectory() as tmp:
            tmp_js = pathlib.Path(tmp) / "fii_resultado.js"
            shutil.copy2(DADOS_FII, tmp_js)
            meta = fr.executar(saida=tmp_js, cache_dir=CACHE)
            depois_res, depois_conc = fr.ler_existente(tmp_js)
            conf_depois = _conferidos_de(depois_res)

            # 1. Nenhum registro conferido: true alterado ou perdido
            self.assertEqual(set(conf_antes.keys()), set(conf_depois.keys()))
            for chave, reg_a in conf_antes.items():
                self.assertEqual(reg_a, conf_depois[chave], f"Registro conferido alterado: {chave}")

            # 2. Concentração preservada
            self.assertEqual(antes_conc, depois_conc)

            # 3. MXRF11: só 2026-09 tem reserva 0.0212; anteriores = None
            mxrf = {r["mes"]: r for r in depois_res["MXRF11"]}
            self.assertEqual(mxrf["2026-09"]["reserva"], 0.0212)
            for mes in ["2025-10", "2025-11", "2025-12", "2026-01", "2026-02", "2026-03", "2026-04", "2026-05", "2026-06", "2026-07", "2026-08"]:
                self.assertIsNone(mxrf[mes]["reserva"], f"MXRF11 {mes} deveria ter reserva null")

            # 4. Cobertura expandida além dos ~8 manuais e política honesta CVM
            self.assertGreaterEqual(meta["total_fiis"], 50)
            self.assertIsInstance(meta["sem_cnpj"], list)
            robo_regs = [
                r for lst in depois_res.values() for r in lst
                if not r.get("conferido") and str(r.get("fonte") or "") in ("proventos (historico.js)",) or str(r.get("fonte") or "").startswith("CVM")
            ]
            self.assertGreater(len(robo_regs), 200)
            for r in robo_regs:
                self.assertFalse(r["conferido"])
                self.assertIsNone(r["recorrente"])
                self.assertIn(r["motivo"], (fr.MOTIVO_CVM, "sem provento no mês"))
                self.assertIn("rendDistribuirCvm", r)

    def test_pago_vem_dos_proventos_historico_e_suspensao(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_js = pathlib.Path(tmp) / "fii_resultado.js"
            # Base sem conferido:true bloqueando os meses de teste, para validar a saída do robô diretamente
            tmp_js.write_text(
                "window.FEHMIR_FII_RESULTADO = {};\nwindow.FEHMIR_FII_CONCENTRACAO = {};\n",
                encoding="utf-8",
            )
            meta = fr.executar(saida=tmp_js, cache_dir=CACHE)
            self.assertGreaterEqual(meta["total_fiis"], 50)
            res, _ = fr.ler_existente(tmp_js)

            # Fixture 1: XPML11 out/26 = 0.92; BTLG11 out/26 = 0.81 e jul/26 = 0.81; TRXF11 jul/26 = 1.5 e jun/26 = 0.93
            xpml = {r["mes"]: r for r in res["XPML11"]}
            self.assertEqual(xpml["2026-10"]["pago"], 0.92)
            self.assertEqual(xpml["2026-10"]["fonte"], "proventos (historico.js)")
            self.assertNotEqual(xpml["2026-10"]["pago"], xpml["2026-10"]["rendDistribuirCvm"])

            btlg = {r["mes"]: r for r in res["BTLG11"]}
            self.assertEqual(btlg["2026-10"]["pago"], 0.81)
            self.assertEqual(btlg["2026-07"]["pago"], 0.81)
            self.assertEqual(btlg["2026-10"]["fonte"], "proventos (historico.js)")

            trxf = {r["mes"]: r for r in res["TRXF11"]}
            self.assertEqual(trxf["2026-07"]["pago"], 1.5)
            self.assertEqual(trxf["2026-06"]["pago"], 0.93)

            # FII sem historico.js: pago = None (nunca Rendimentos_Distribuir)
            lvbi = {r["mes"]: r for r in res.get("LVBI11", [])}
            self.assertTrue(len(lvbi) > 0)
            self.assertIsNone(lvbi["2026-10"]["pago"])

            # Suspensão: ev ausente no mês M com vizinhos M-1 e M+1 existentes => pago = 0.0 + "sem provento no mês"
            regs_susp = fr.construir_registros_ticker(
                "00.000.000/0001-00",
                "tijolo",
                {"00.000.000/0001-00": ["2026-05-01", "2026-06-01", "2026-07-01"]},
                {("00.000.000/0001-00", dt): {"Quantidade_Cotas_Emitidas": "1000"} for dt in ["2026-05-01", "2026-06-01", "2026-07-01"]},
                {("00.000.000/0001-00", dt): {"Cotas_Emitidas": "1000"} for dt in ["2026-05-01", "2026-06-01", "2026-07-01"]},
                {("00.000.000/0001-00", dt): {"Rendimentos_Distribuir": "500"} for dt in ["2026-05-01", "2026-06-01", "2026-07-01"]},
                {},
                ev_por_mes_tk={"2026-05": 0.5, "2026-07": 0.5},
            )
            by_m = {r["mes"]: r for r in regs_susp}
            self.assertEqual(by_m["2026-06"]["pago"], 0.0)
            self.assertEqual(by_m["2026-06"]["motivo"], "sem provento no mês")
            self.assertEqual(by_m["2026-06"]["fonte"], "proventos (historico.js)")

    def test_falha_download_preserva_arquivo_anterior(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_js = pathlib.Path(tmp) / "fii_resultado.js"
            shutil.copy2(DADOS_FII, tmp_js)
            bytes_antes = tmp_js.read_bytes()
            with mock.patch.object(fr, "coletar_dados_cvm", side_effect=RuntimeError("rede indisponível")):
                with self.assertRaises(RuntimeError):
                    fr.executar(saida=tmp_js, cache_dir=CACHE)
            self.assertEqual(tmp_js.read_bytes(), bytes_antes)


if __name__ == "__main__":
    res = unittest.main(verbosity=2, exit=False)
    sys.exit(0 if res.result.wasSuccessful() else 1)
