"""PL tras la partida (09/12/2026): el servidor de Riot tarda en mover el rango; un 0 no se guarda como si fuera real."""
import os
import sys
import unittest
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import analysis  # noqa: E402
import live  # noqa: E402
import motor  # noqa: E402


def rango(lp, div="IV"):
    return {"key": "EMERALD", "tier": "Esmeralda", "div": div, "lp": lp}


class ApuntarPl(unittest.TestCase):
    def llamar(self, ahora, tries):
        stub = SimpleNamespace(yo=SimpleNamespace(puuid="x", P={"profile": {"solo": ahora}}),
                               ciclo=SimpleNamespace(rank_before={"solo": rango(20)}, end_tries=tries))
        with mock.patch.object(analysis, "save_lp") as guardar, mock.patch.object(motor.nucleo, "diag"):
            volver = motor.Motor.apuntar_pl(stub, {"queueId": 420, "gameId": 1})
        return volver, guardar

    def test_con_el_rango_sin_mover_se_vuelve_a_mirar(self):
        volver, guardar = self.llamar(rango(20), 3)
        self.assertTrue(volver)
        guardar.assert_not_called()

    def test_agotadas_las_esperas_no_se_guarda_un_cero(self):
        volver, guardar = self.llamar(rango(20), 15)
        self.assertFalse(volver)
        guardar.assert_not_called()

    def test_con_el_rango_movido_se_guarda_la_variacion(self):
        volver, guardar = self.llamar(rango(0), 1)
        self.assertFalse(volver)
        self.assertEqual(guardar.call_args[0][2]["d"], -20)


class CeroRealYPartidasMezcladas(unittest.TestCase):
    """12/12/2026: derrota con «+0 PL» (pérdida mitigada). El contador de partidas del cliente distingue «aún no se ha movido» de un 0 real."""
    def llamar(self, antes, ahora, tries):
        stub = SimpleNamespace(yo=SimpleNamespace(puuid="x", P={"profile": {"solo": ahora}}),
                               ciclo=SimpleNamespace(rank_before={"solo": antes}, end_tries=tries))
        with mock.patch.object(analysis, "save_lp") as guardar, mock.patch.object(motor.nucleo, "diag"):
            volver = motor.Motor.apuntar_pl(stub, {"queueId": 420, "gameId": 1})
        return volver, guardar

    def test_cero_con_la_partida_contada_se_guarda_tras_esperar(self):
        antes, ahora = {**rango(20), "w": 10, "l": 10}, {**rango(20), "w": 10, "l": 11}
        volver, guardar = self.llamar(antes, ahora, 3)
        self.assertTrue(volver)                       # antes de agotar las esperas se sigue mirando (los PL pueden ir más lentos que el contador)
        volver, guardar = self.llamar(antes, ahora, 15)
        self.assertFalse(volver)
        self.assertEqual(guardar.call_args[0][2]["d"], 0)

    def test_cero_sin_partida_contada_no_se_guarda(self):
        antes = {**rango(20), "w": 10, "l": 10}
        volver, guardar = self.llamar(antes, dict(antes), 15)
        guardar.assert_not_called()

    def test_si_el_cliente_conto_dos_partidas_no_se_guarda_la_suma(self):
        antes, ahora = {**rango(40), "w": 10, "l": 10}, {**rango(20), "w": 10, "l": 12}
        volver, guardar = self.llamar(antes, ahora, 1)
        self.assertFalse(volver)
        guardar.assert_not_called()


class SinRepetirElObjetivo(unittest.TestCase):
    def test_el_heraldo_no_sale_dos_veces(self):
        recall = "El Heraldo sale en 57 s y ya te llega para tu siguiente compra: si vuelves a base ahora, llegas con ella."
        timers = "El dragón reaparece en 5 s (estimado). El Heraldo de la Grieta aparece en 57 s (estimado)."
        self.assertEqual(live.sin_repetir(recall, timers), "El dragón reaparece en 5 s (estimado).")

    def test_sin_consejo_de_volver_a_base_no_cambia_nada(self):
        t = "El Heraldo de la Grieta aparece en 57 s (estimado)."
        self.assertEqual(live.sin_repetir("", t), t)
        self.assertIsNone(live.sin_repetir("El Heraldo sale en 5 s y ya te llega", None))

    def test_si_solo_quedaba_esa_frase_no_queda_nada(self):
        self.assertIsNone(live.sin_repetir("El Barón sale en 50 s y ya", "El Barón debería estar disponible (estimado)."))


if __name__ == "__main__":
    unittest.main()


class PlAproximado(unittest.TestCase):
    def test_bajar_de_division_se_marca_aproximado(self):
        d = analysis.lp_delta({**rango(0, "IV"), "tier": "Esmeralda"}, {"key": "EMERALD", "tier": "Esmeralda", "div": "III", "lp": 75})
        self.assertFalse(d["aprox"])                    # subir de división arrastra los PL: cifra exacta
        baja = analysis.lp_delta({"key": "EMERALD", "tier": "Esmeralda", "div": "III", "lp": 0}, rango(75))
        self.assertTrue(baja["aprox"])
        self.assertTrue(analysis.pl_text(baja).startswith("≈ −"))

    def test_sin_cambio_de_division_es_exacto(self):
        d = analysis.lp_delta(rango(40), rango(19))
        self.assertFalse(d["aprox"])
        self.assertEqual(analysis.pl_text(d), "−21 PL")
