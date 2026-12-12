"""El modo observador: apagado no escribe nada; encendido anota fases, pantallas y avisos sin datos personales; el informe lo resume."""
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "herramientas"))
import observador


class Observador(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.p = [mock.patch.object(observador, "CARPETA", self.tmp), mock.patch.dict(observador._ESTADO, {"archivo": None})]
        for p in self.p:
            p.start()

    def tearDown(self):
        for p in self.p:
            p.stop()

    def test_apagado_no_escribe_nada(self):
        with mock.patch.dict(os.environ, {"LOLE_OBSERVAR": "0"}):
            observador.evento(("phase", "ChampSelect"))
            observador.pantalla("Inicio")
        self.assertEqual(os.listdir(self.tmp), [])

    def test_encendido_anota_sin_datos_personales(self):
        import observar
        with mock.patch.dict(os.environ, {"LOLE_OBSERVAR": "1"}):
            observador.evento(("phase", "ChampSelect"))
            observador.evento(("status", "Conectado."))
            observador.evento(("status", "Hola Fulano#EUW"))
            observador.evento(("players", {"name": "Fulano", "puuid": "abc"}))
            observador.pantalla("Selección")
        ruta = os.path.join(self.tmp, os.listdir(self.tmp)[0])
        txt = open(ruta, encoding="utf-8").read()
        for secreto in ("Fulano", "abc", "EUW"):
            self.assertNotIn(secreto, txt)
        ev = observar.leer(ruta)
        self.assertEqual([e["tipo"] for e in ev], ["fase", "estado", "estado", "evento", "pantalla"])
        self.assertIn("ChampSelect", observar.informe(ev))
        self.assertIn("Selección", observar.informe(ev))

    def test_informe_sin_datos(self):
        import observar
        self.assertIn("Sin datos", observar.informe([]))

    def test_seleccion_y_clics_sin_datos_personales(self):
        import observar
        with mock.patch.dict(os.environ, {"LOLE_OBSERVAR": "1"}):
            observador._ULTIMA["seleccion"] = None
            r = {"top": [(9.0, 86, "x"), (8.0, 122, "y")], "mine": 122, "mine_locked": True, "role": "TOP", "mode": {"id": 420}, "ban_ideas": [(1, 2, 3, 157)]}
            observador.seleccion(r)
            observador.seleccion(r)                                     # igual: no se repite
            observador.clic("asesor", 1000, 800, 500, 400, "CTkButton", "Selección")
            observador.repintado("show", 0.9)
            observador.repintado("show", 0.01)                          # no se nota: no se anota
        ev = observar.leer(os.path.join(self.tmp, os.listdir(self.tmp)[0]))
        self.assertEqual([e["tipo"] for e in ev], ["seleccion", "clic", "repintado"])
        self.assertEqual(ev[0]["top"], [86, 122])
        self.assertEqual(ev[1]["zona"], [50, 50])
        txt = observar.informe(ev)
        self.assertIn("era de los recomendados", txt)
        self.assertIn("REPINTADOS LENTOS", txt)

    def test_avisos_compra_y_pulso_de_partida(self):
        import observar
        with mock.patch.dict(os.environ, {"LOLE_OBSERVAR": "1"}):
            observador._ULTIMA["compra"], observador._ULTIMA["partida"] = None, 0.0
            observador.aviso("Dragón", 278)
            val = ("Compra X", 3078, True, [(3053, 1), 3156], [], [(3004, 54.04, 1800)])
            observador.compra(val)
            observador.compra(val)                                      # igual: no se repite
            snap = {"t": 600, "mode": "CLASSIC", "gold": 2100, "players": [{"me": True, "name": "Fulano", "level": 9, "k": 2, "d": 1, "a": 3, "cs": 80, "items": [1, 2]}],
                    "teams": {"ORDER": {"kills": 5}}}
            observador.partida(snap)
            observador.partida(snap)                                    # menos de 30 s: no se repite
        ruta = os.path.join(self.tmp, os.listdir(self.tmp)[0])
        txt = open(ruta, encoding="utf-8").read()
        self.assertNotIn("Fulano", txt)
        ev = observar.leer(ruta)
        self.assertEqual([e["tipo"] for e in ev], ["aviso_sonoro", "compra", "partida"])
        self.assertEqual(ev[1]["alternativas"], [[3004, 54.0, 1800]])
        informe = observar.informe(ev)
        for frase in ("AVISOS SONOROS", "SIGUIENTE OBJETO", "Con alternativas", "PARTIDA", "oro sin gastar"):
            self.assertIn(frase, informe)
