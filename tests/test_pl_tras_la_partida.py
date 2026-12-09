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
