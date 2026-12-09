"""Guías de campeón y de cruces escritas a mano (`guias.py`, `assets/guias/`): el formato, la ficha piloto de Urgot y que nunca se inventa."""
import copy
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import *  # noqa: F401,F403
from base import setUpModule, tearDownModule  # noqa: F401


class FormatoDeLasFichas(unittest.TestCase):
    def setUp(self):
        import guias
        self.g = guias
        self.urgot = guias.for_champ("Urgot")

    def test_todas_las_fichas_del_repositorio_son_validas(self):
        carpeta = self.g._carpeta()
        archivos = [n for n in os.listdir(carpeta) if n.endswith(".json")]
        self.assertTrue(archivos)
        for n in archivos:
            with open(os.path.join(carpeta, n), encoding="utf-8") as f:
                ficha = json.load(f)
            self.assertEqual(self.g.problemas(ficha), [], n)
            self.assertEqual(ficha["champ"] + ".json", n, "el archivo se llama como el id de Data Dragon")

    def test_la_ficha_piloto_de_urgot(self):
        u = self.urgot
        self.assertEqual(u["champ"], "Urgot")
        self.assertIn("Urgot", self.g.campeones())
        self.assertTrue(self.g.es_borrador(u), "hasta que la valide quien juega a Urgot, se enseña como borrador")
        self.assertNotIn("valoracion", u, "las puntuaciones son opinión: sin firma de quien juega a Urgot no se ponen")
        self.assertNotIn("cruces", u, "la dureza de un cruce es opinión: sin firma no se pone (las victorias medidas ya salen de las estadísticas)")

    def test_los_objetos_existen_en_el_catalogo_de_datadragon(self):
        """Los ids de objetos son de Data Dragon: si uno se escribe mal, se vería un hueco."""
        ruta = os.path.join(os.path.dirname(self.g.__file__), "cache", "items.json")
        if not os.path.exists(ruta):
            self.skipTest("sin catálogo de objetos en esta copia")
        items = json.load(open(ruta, encoding="utf-8"))["items"]
        for grupo in self.g.GRUPOS_OBJETOS:
            for o in self.urgot["objetos"][grupo]:
                self.assertIn(str(o["id"]), items, o)

    def test_las_runas_existen_y_la_pagina_es_coherente(self):
        """Los ids de runas y fragmentos son los del cliente: con uno mal escrito el icono saldría vacío."""
        import runes
        base = self.urgot["runas"]["base"]
        ruta = os.path.join(os.path.dirname(self.g.__file__), "cache", "runes.json")
        if not os.path.exists(ruta):
            self.skipTest("sin catálogo de runas en esta copia")
        datos = json.load(open(ruta, encoding="utf-8"))
        runas = datos["runes"]
        usadas = base["principal"] + base["secundaria"] + [i for v in self.urgot["runas"]["variantes"] for i in v["quita"] + v["pone"]]
        for rid in usadas:
            self.assertIn(str(rid), runas, rid)
        arbol = lambda rid: runas[str(rid)]["t"]
        self.assertEqual({arbol(i) for i in base["principal"]}, {arbol(base["principal"][0])}, "las cuatro del árbol principal son del mismo árbol")
        self.assertEqual(len({arbol(i) for i in base["secundaria"]}), 1)
        self.assertNotEqual(arbol(base["secundaria"][0]), arbol(base["principal"][0]), "el secundario es otro árbol")
        self.assertIn(base["principal"][0], datos["slots"][str(arbol(base["principal"][0]))][0], "la primera es una piedra angular")
        for sid in base["fragmentos"]:
            self.assertIn(sid, runes.SHARDS)

    def test_cada_variante_cambia_runas_del_mismo_nivel(self):
        runas = self.urgot["runas"]
        for v in runas["variantes"]:
            self.assertEqual(len(v["quita"]), len(v["pone"]))
            for q in v["quita"]:
                self.assertIn(q, runas["base"]["principal"] + runas["base"]["secundaria"], "solo se quita lo que la página lleva")

    def con_opinion(self):
        """Una ficha de PRUEBA con puntuaciones y un cruce, para el formato (la de Urgot no los lleva)."""
        f = copy.deepcopy(self.urgot)
        f["valoracion"] = {"dificultad": 5, "viabilidad": 5, "linea": 5, "peleas": 5, "nota": "Prueba."}
        f["cruces"] = {"Aatrox": {"dureza": "dura", "resumen": "Prueba.", "consejos": ["a", "b", "c", "d", "e"],
                                  "plan": [{"niveles": "1-3", "texto": "Prueba."}]}}
        return f

    def test_los_cruces_son_ids_de_campeon_y_no_se_inventan(self):
        self.assertEqual(self.g.problemas(self.con_opinion()), [])
        self.assertIsNone(self.g.cruce("Urgot", "Aatrox"))        # Urgot no lleva cruces de opinión
        self.assertIsNone(self.g.cruce("Urgot", "Ahri"))          # sin ficha de ese cruce: nada
        self.assertIsNone(self.g.cruce("Ahri", "Urgot"))          # sin ficha del campeón: nada
        self.assertIsNone(self.g.for_champ("../Urgot"))           # el id va a una ruta: no se sale de la carpeta
        self.assertIsNone(self.g.for_champ(""))
        self.assertIsNone(self.g.for_champ(None))

    def test_el_validador_detecta_lo_que_falta(self):
        malo = self.con_opinion()
        malo["valoracion"]["dificultad"] = 11
        malo["cruces"]["Aatrox"]["consejos"] = ["uno solo"]
        malo["cruces"]["Aatrox"]["dureza"] = "imposible"
        malo["objetos"]["nucleo"] = []
        malo["estado"] = "revisada"
        texto = " | ".join(self.g.problemas(malo))
        for esperado in ("dificultad", "consejos", "dureza", "objetos.nucleo", "estado"):
            self.assertIn(esperado, texto)
        self.assertEqual(self.g.problemas({}) != [], True)
        self.assertEqual(self.g.problemas(None), ["la ficha no es un objeto"])

    def test_caducan_con_el_parche(self):
        self.assertEqual(self.g.stale(self.urgot, "16.24.1"), "")      # mismo parche
        self.assertEqual(self.g.stale(self.urgot, "16.25.1"), "26.25")  # parche posterior
        self.assertEqual(self.g.stale(self.urgot, "16.23.1"), "")      # anterior
        self.assertEqual(self.g.stale(None, "16.25.1"), "")

    def test_no_copia_la_guia_de_referencia(self):
        """La guía de Mobafire es de su autor: de ella solo se tomó el formato. Ninguna frase larga suya puede estar en las fichas."""
        texto = json.dumps(self.urgot, ensure_ascii=False).lower()
        for frase in ("urgod", "i am goliath", "goliathgames", "mobafire"):
            self.assertNotIn(frase, texto)


if __name__ == "__main__":
    unittest.main()
