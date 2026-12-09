"""Datos que se piden en segundo plano (`recurso.cargar`)."""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import *  # noqa: F401,F403,E402
from base import setUpModule, tearDownModule  # noqa: F401,E402

import threading  # noqa: E402
import recurso  # noqa: E402


class DatosEnSegundoPlano(unittest.TestCase):
    def esperar(self, hecho):
        self.assertTrue(hecho.wait(5), "el hilo no terminó")

    def test_pide_una_vez_y_guarda(self):
        estado, hecho, llamadas, suelta = {}, threading.Event(), [], threading.Event()
        f = lambda: suelta.wait(5) and llamadas.append(1) or [1, 2]
        self.assertEqual(recurso.cargar(estado, "k", f, aviso=hecho.set), "cargando")
        self.assertEqual(recurso.cargar(estado, "k", f), "cargando")           # mientras llega no se vuelve a pedir
        suelta.set()
        self.esperar(hecho)
        self.assertEqual(recurso.cargar(estado, "k", f), [1, 2])
        self.assertEqual(len(llamadas), 1)

    def test_un_error_se_guarda_y_se_reintenta_pasado_el_plazo(self):
        estado, hecho = {}, threading.Event()
        def malo():
            raise RuntimeError("sin red")
        recurso.cargar(estado, "k", malo, aviso=hecho.set)
        self.esperar(hecho)
        self.assertTrue(recurso.es_error(estado["k"]))
        self.assertEqual(estado["k"][1], "sin red")
        self.assertEqual(recurso.cargar(estado, "k", lambda: 5, reintento=60), estado["k"])   # aún no toca
        estado["k"] = ("error", "x", time.time() - 100)
        hecho2 = threading.Event()
        self.assertEqual(recurso.cargar(estado, "k", lambda: 5, aviso=hecho2.set, reintento=60), "cargando")
        self.esperar(hecho2)
        self.assertEqual(estado["k"], 5)

    def test_un_valor_bueno_puede_caducar(self):
        estado = {"k": {"at": 0}}
        hecho = threading.Event()
        self.assertEqual(recurso.cargar(estado, "k", lambda: {"at": 9}, aviso=hecho.set, caduca=lambda v: v["at"] < 5), "cargando")
        self.esperar(hecho)
        self.assertEqual(estado["k"], {"at": 9})
        self.assertEqual(recurso.cargar(estado, "k", lambda: {"at": 99}, caduca=lambda v: v["at"] < 5), {"at": 9})

    def test_repintar_borra_el_error_y_avisa_sola(self):
        estado, avisos, hecho = {}, [], threading.Event()
        def malo():
            raise RuntimeError("x")
        recurso.cargar(estado, "k", malo, aviso=lambda: (avisos.append(1), len(avisos) >= 2 and hecho.set()), reintento=-4.9, repintar=True)
        self.esperar(hecho)
        self.assertNotIn("k", estado)
        self.assertEqual(len(avisos), 2)
