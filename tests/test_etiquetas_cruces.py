"""La regla de etiquetas de los cruces: verde o rojo solo si la diferencia con el 50 % no puede ser ruido (intervalo del 95 % según las partidas)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import *  # noqa: F401,F403
from base import setUpModule, tearDownModule  # noqa: F401

import matchups


class MargenYVeredicto(unittest.TestCase):
    def test_el_margen_baja_con_las_partidas(self):
        self.assertAlmostEqual(matchups.margen(100), 9.8, places=1)
        self.assertAlmostEqual(matchups.margen(400), 4.9, places=1)
        self.assertAlmostEqual(matchups.margen(1000), 3.1, places=1)
        self.assertGreater(matchups.margen(100), matchups.margen(400))
        self.assertEqual(matchups.margen(0), 100.0, "sin partidas no se sabe nada")
        self.assertEqual(matchups.margen(None), 100.0)

    def test_los_cruces_de_urgot_de_la_tabla_de_platino(self):
        """League of Graphs, Urgot en top, Platino+ (parche 16.23): solo tres cruces se distinguen del 50 %."""
        casos = {"Volibear": (55.7, 564, "favorable"), "Gnar": (55.5, 454, "favorable"), "Sett": (45.4, 681, "desfavorable"),
                 "Darius": (52.1, 1095, "dudoso"), "Teemo": (52.9, 469, "dudoso"), "Illaoi": (45.1, 384, "dudoso"),
                 "Malphite": (47.9, 656, "dudoso"), "Yasuo": (54.9, 326, "dudoso")}
        for nombre, (wr, g, esperado) in casos.items():
            self.assertEqual(matchups.veredicto(wr, g), esperado, nombre)

    def test_es_simetrico_respecto_al_50(self):
        for wr, g in ((57.0, 300), (53.0, 800), (60.0, 80)):
            a = matchups.veredicto(wr, g)
            b = matchups.veredicto(100 - wr, g)
            self.assertEqual({a: b}, {"favorable": "desfavorable"} if a == "favorable" else {"dudoso": "dudoso"})

    def test_el_mismo_porcentaje_cambia_con_la_muestra(self):
        self.assertEqual(matchups.veredicto(54.0, 100), "dudoso")
        self.assertEqual(matchups.veredicto(54.0, 1000), "favorable")

    def test_los_colores(self):
        self.assertEqual(matchups.tono(55.7, 564), "good")
        self.assertEqual(matchups.tono(45.4, 681), "bad")
        self.assertEqual(matchups.tono(52.1, 1095), "dim")
        self.assertEqual(matchups.tono_ventaja(1.4, 1095), "dim")
        self.assertEqual(matchups.tono_ventaja(6.0, 1000), "good")
        self.assertEqual(matchups.tono_ventaja(-6.0, 1000), "bad")


class ValoresDeLosCrucesConSentido(unittest.TestCase):
    def test_una_columna_cambiada_no_pasa_por_buena(self):
        import matchups
        fila = lambda wr: {"name": "X", "wr": wr, "games": 1000}
        self.assertTrue(matchups.plausible([fila(50 + (i % 3 - 1)) for i in range(20)]))      # ronda el 50 %
        self.assertFalse(matchups.plausible([fila(62) for _ in range(20)]))                   # escala o columna distinta
        self.assertFalse(matchups.plausible([fila(38) for _ in range(20)]))
        self.assertTrue(matchups.plausible([fila(70) for _ in range(5)]))                     # pocas filas: no se juzga


if __name__ == "__main__":
    unittest.main()


class OrdenPrudente(unittest.TestCase):
    def test_una_muestra_pequena_no_gana_a_una_grande_solo_por_su_porcentaje(self):
        """09/12/2026: «Mejores campeones contra tus rivales» ordenaba por el porcentaje en bruto y un 70 % con 20 partidas salía el primero."""
        self.assertLess(matchups.prudente(70.0, 20), matchups.prudente(56.0, 3000))
        self.assertAlmostEqual(matchups.prudente(57.0, 100), 53.5, places=1)
        self.assertEqual(matchups.prudente(60.0, 0), 50.0)
        filas = [{"name": "Poco", "wr": 30.0, "d1": -20.0, "d2": 0, "avg": 50.0, "games": 20},       # el rival gana 30 %: el campeón «Poco» tiene un 70 %
                 {"name": "Mucho", "wr": 44.0, "d1": -6.0, "d2": 0, "avg": 50.0, "games": 3000}]
        champs = {1: {"name": "Poco"}, 2: {"name": "Mucho"}, 3: {"name": "Rival", "icon": "Rival"}}
        with mock.patch("matchups.load", return_value=filas):
            out = matchups.best_against(champs, 3, "top", "x", min_games=10)
        self.assertEqual([x["cid"] for x in out], [2, 1])
        self.assertEqual(out[1]["wr"], 70.0, "el porcentaje que se enseña sigue siendo el medido")
