"""Puntuación, recomendación, calibración y datos de meta."""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import *  # noqa: F401,F403,E402
from base import setUpModule, tearDownModule  # noqa: F401,E402


class MetaSinRed(unittest.TestCase):
    def test_sin_red_se_usa_el_ultimo_meta_guardado(self):
        import json, os, tempfile, time
        from unittest import mock
        import meta
        d = tempfile.mkdtemp()
        json.dump({"ts": time.time() - 99 * 3600, "patch": "16.20", "current": "16.20", "tier": "gold_plus", "avg": {"top": 50},
                   "lanes": {"top": {"10": {"wr": 51.0, "pr": 1, "br": 1, "games": 500, "d": 0}}}}, open(os.path.join(d, "meta.json"), "w"))
        with mock.patch("meta.urllib.request.urlopen", side_effect=OSError("sin red")):
            m = meta.load(d, "16.21.1", "gold_plus")
            self.assertTrue(m["stale"])
            self.assertIn(10, m["lanes"]["top"])                       # claves convertidas a entero como siempre
            with self.assertRaises(RuntimeError):
                meta.load(tempfile.mkdtemp(), "16.21.1", "gold_plus")  # sin nada guardado sigue fallando con claridad


class MetaFormato(unittest.TestCase):
    def prueba(self, wr):
        import io, json
        from unittest import mock
        import meta
        cuerpo = json.dumps({"avgWr": 50, "cid": {str(i): {"wr": wr, "pr": 1, "br": 1, "games": 500, "lane": "top"} for i in range(1, 8)}}).encode()
        r = mock.MagicMock()
        r.__enter__.return_value.read.return_value = cuerpo
        with mock.patch("meta.urllib.request.urlopen", return_value=r):
            return meta._fetch("16.21", "top", "gold_plus")

    def test_tasas_en_porcentaje_se_aceptan_y_otras_escalas_se_rechazan(self):
        self.assertEqual(len(self.prueba(51.5)[0]), 7)
        with self.assertRaises(ValueError):
            self.prueba(0.515)                      # la web pasó a fracciones
        with self.assertRaises(ValueError):
            self.prueba(515)                        # o a décimas de punto


class MejoresContraRivales(unittest.TestCase):
    def test_objetivos_rival_de_linea_primero_y_el_resto_por_su_linea(self):
        import ui_sections
        champs = {1: {"pos": ["TOP"]}, 2: {"pos": ["UTILITY"]}, 3: {"pos": []}, 4: {"pos": ["MIDDLE"]}}
        cp = ui_sections.CounterPicks.__new__(ui_sections.CounterPicks)
        cp.ui = type("U", (), {"champs": champs})()
        r = {"role": "TOP", "lane_opp": 4, "enemies": [1, 2, 3, 4, 99]}
        self.assertEqual(cp.targets({"r": r}), [(4, "top", True), (1, "top", False), (2, "support", False)])
        r["lane_opp"] = 0   # sin rival de línea conocido: solo los demás
        self.assertEqual([t[0] for t in cp.targets({"r": r})], [1, 2, 4])
        self.assertEqual([t[2] for t in cp.targets({"r": r})], ["cand", False, False])   # el que suele jugar tu línea es un posible rival de línea


class ContrarrestosNombres(unittest.TestCase):
    def test_nombres_con_apostrofo_y_signo_y(self):
        import matchups as m
        self.assertEqual(m.norm("Cho&#39;Gath"), m.norm("Cho'Gath"))
        self.assertEqual(m.norm("Kai&#39;Sa"), "kaisa")
        self.assertEqual(m.norm("Nunu &amp; Willump"), m.norm("Nunu y Willump"))

    def test_el_selector_de_rival_tiene_su_constante_de_reintento(self):
        import ui_opp
        self.assertEqual(ui_opp.RETRY, 60)   # un salto de línea escrito dentro de un comentario la dejó sin definir y rompía el selector tras cualquier error de datos


class FuentesSinMartilleo(unittest.TestCase):
    def test_una_build_que_falla_no_se_vuelve_a_pedir_en_cada_repintado(self):
        import builds, time as _t
        llamadas = []
        orig = builds.load
        def falla(*a, **k):
            llamadas.append(1)
            raise RuntimeError("sin datos")
        builds.load = falla
        builds._state.clear()
        champ = {"icon": "Ahri", "name": "Ahri"}
        try:
            for _ in range(5):
                builds.request("x", champ, "middle")
                _t.sleep(0.15)
            self.assertEqual(len(llamadas), 1)
            self.assertEqual(builds.peek(("ahri", "middle", ""))[0], "error")
        finally:
            builds.load = orig
            builds._state.clear()


class ContrarrestosSinRed(unittest.TestCase):
    def test_sin_red_se_usa_lo_guardado_aunque_haya_caducado(self):
        import matchups, urllib.request, urllib.error, tempfile
        d = tempfile.mkdtemp()
        champ = {"icon": "Ahri", "name": "Ahri"}
        os.makedirs(os.path.join(d, "matchups"))
        import time
        guardar = lambda ts: json.dump({"ts": ts, "rows": [{"name": "Cho&#39;Gath", "wr": 51.0, "d1": 1.0, "d2": 1.0, "avg": 50.0, "games": 500}]},
                                       open(os.path.join(d, "matchups", "ahri_middle.json"), "w"))
        guardar(time.time() - 3 * 86400)
        orig = urllib.request.urlopen
        def sin_red(*a, **k):
            raise urllib.error.URLError("sin red")
        urllib.request.urlopen = sin_red
        try:
            rows = matchups.load(d, champ, "middle")
            self.assertEqual(rows[0]["games"], 500)
            self.assertTrue(rows[0]["stale"])                    # y se marca como respaldo
            guardar(time.time() - 30 * 86400)                    # de hace un mes: ya no vale ni de respaldo
            with self.assertRaises(RuntimeError):
                matchups.load(d, champ, "middle")
            os.remove(os.path.join(d, "matchups", "ahri_middle.json"))
            with self.assertRaises(RuntimeError) as cm:
                matchups.load(d, champ, "middle")
            self.assertIn("no responde", str(cm.exception))      # y no el engañoso «no tiene datos»
        finally:
            urllib.request.urlopen = orig


class ContrarrestosPocasPartidas(unittest.TestCase):
    def test_con_pocas_partidas_en_el_rango_por_defecto_se_prueba_todos_los_rangos(self):
        """09/12/2026: Urgot en top traía 1 fila (100 partidas) en el rango por defecto y 30 filas en «todos»: se quedaba con la fila suelta."""
        import matchups, tempfile
        poco = [{"name": "Aatrox", "wr": 52.0, "d1": 2.6, "d2": 0.6, "avg": 49.4, "games": 100}]
        mucho = [{"name": "Yorick", "wr": 43.0, "d1": -5.0, "d2": -5.0, "avg": 48.0, "games": 300}, {"name": "Garen", "wr": 49.0, "d1": 0.5, "d2": 0.5, "avg": 48.0, "games": 400}]
        pedidos = []
        def parse(_h):
            return list(poco if "tier=all" not in pedidos[-1] else mucho)
        class R:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def read(self): return b"x"
        def abre(req, timeout=0):
            pedidos.append(req.full_url)
            return R()
        champ = {"icon": "Urgot", "name": "Urgot"}
        with mock.patch("matchups.urllib.request.urlopen", side_effect=abre), mock.patch("matchups.parse", side_effect=parse):
            rows = matchups.load(tempfile.mkdtemp(), champ, "top")
        self.assertEqual(sorted(r["name"] for r in rows), ["Garen", "Yorick"])
        self.assertTrue(any("tier=all" in u for u in pedidos))


class CachesIncompletas(unittest.TestCase):
    def test_tendencias_con_una_linea_vacia_caducan_pronto(self):
        import trends, tempfile
        d = tempfile.mkdtemp()
        orig = trends._fetch
        trends._fetch = lambda patch, lane, region: {} if lane == "support" else {"1": {"g": 100, "pr": 5.0, "wr": 50.0}}
        try:
            data = trends.load(d, "26.23", True, "euw")
        finally:
            trends._fetch = orig
        self.assertTrue(data["partial"])
        saved = json.load(open(os.path.join(d, "trends.json"), encoding="utf-8"))
        saved["ts"] -= 3600          # hace una hora: una caché parcial ya no vale (una completa duraría medio día)
        json.dump(saved, open(os.path.join(d, "trends.json"), "w"))
        trends._fetch = lambda patch, lane, region: {"1": {"g": 100, "pr": 5.0, "wr": 50.0}}
        try:
            self.assertFalse(trends.load(d, "26.23", False, "euw")["partial"])      # se vuelve a pedir y ya viene completa
        finally:
            trends._fetch = orig


class FaseDePickAfinada(unittest.TestCase):
    """10/12/2026, tras la auditoría de un experto en draft: el cruce global entra en la puntuación y lo que no depende de ti pesa menos con campeones nuevos."""

    def setUp(self):
        d = lambda **k: {"tags": ["Mage"], "pos": ["MIDDLE"], "info": {"defense": 3, "attack": 2, "magic": 8}, "dmg": "MAGIC_DAMAGE", "attr": {"damage": 3, "control": 2, **k}}
        self.champs = {1: {**d(), "name": "Uno", "icon": "Uno"}, 2: {**d(), "name": "Dos", "icon": "Dos"}, 3: {**d(), "name": "Rival", "icon": "Rival"},
                       # una maga con «defensa» alta de Data Dragon que NO es tanque (Karma, Zoe…) y un tanque de verdad
                       4: {**d(), "name": "Maga", "icon": "Maga", "info": {"defense": 8, "attack": 2, "magic": 8}},
                       5: {"name": "Tanque", "icon": "Tanque", "tags": ["Tank"], "pos": ["TOP"], "info": {"defense": 9, "attack": 3, "magic": 3}, "dmg": "PHYSICAL_DAMAGE", "attr": {"damage": 2, "control": 2, "toughness": 3}},
                       6: {"name": "Ad1", "icon": "Ad1", "tags": ["Marksman"], "pos": ["BOTTOM"], "info": {"defense": 2, "attack": 9, "magic": 2}, "dmg": "PHYSICAL_DAMAGE", "attr": {"damage": 3, "control": 1}},
                       7: {"name": "Ad2", "icon": "Ad2", "tags": ["Fighter"], "pos": ["TOP"], "info": {"defense": 5, "attack": 8, "magic": 2}, "dmg": "PHYSICAL_DAMAGE", "attr": {"damage": 3, "control": 1}},
                       8: {"name": "Ad3", "icon": "Ad3", "tags": ["Assassin"], "pos": ["JUNGLE"], "info": {"defense": 3, "attack": 9, "magic": 2}, "dmg": "PHYSICAL_DAMAGE", "attr": {"damage": 3, "control": 1}}}
        self.conf = {"weights": dict(nucleo.PRESETS["equilibrado"]), "params": dict(core.params.DEFAULT_PARAMS), "meta_enabled": False}
        self.P = {"mastery": {}, "stats": {}, "rstats": {}, "season": {}, "matchups": {}, "opp": {}, "oppr": {}, "pairs": {}}

    def sc(self, cid, enemies=(), vsg=None, allies=(), lane_opp=0):
        return asesor.score(cid, self.champs, "MIDDLE", list(allies), list(enemies), lane_opp, 0, self.P, self.conf, 1, vsg)

    def test_un_buen_cruce_global_sube_y_uno_malo_baja(self):
        vsg = {1: {"cid": 1, "wr": 55.0, "delta": 4.0, "games": 3000}, 2: {"cid": 2, "wr": 45.0, "delta": -4.0, "games": 3000}}
        base = self.sc(1, lane_opp=3)[2]["counter"]
        buen, mal = self.sc(1, vsg=vsg, lane_opp=3), self.sc(2, vsg=vsg, lane_opp=3)
        self.assertEqual(base, 0.0)
        self.assertGreater(buen[2]["counter"], 1.0)
        self.assertLess(mal[2]["counter"], -1.0)
        self.assertTrue(any(w.startswith("buen cruce contra Rival") for w in buen[1]))
        self.assertTrue(any(w.startswith("mal cruce contra Rival") for w in mal[1]))
        self.assertEqual(asesor.why_kind(mal[1][-1]), "bad")

    def test_pocas_partidas_o_sin_rival_no_cuentan(self):
        pocos = {1: {"cid": 1, "wr": 70.0, "delta": 9.0, "games": 20}}
        self.assertLess(self.sc(1, vsg=pocos, lane_opp=3)[2]["counter"], 0.2)          # 20 partidas: casi nada
        grande = {1: {"cid": 1, "wr": 55.0, "delta": 4.0, "games": 3000}}
        self.assertEqual(self.sc(1, vsg=grande, lane_opp=0)[2]["counter"], 0.0)         # sin rival de línea no hay cruce

    def test_la_tabla_guardada_solo_lee_el_disco(self):
        import tempfile, matchups, json, os, time
        champs = {1: {"name": "Uno", "icon": "Uno"}, 2: {"name": "Dos", "icon": "Dos"}}
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(matchups.tabla_guardada(champs, 2, "middle", d))
            os.makedirs(os.path.join(d, "matchups"))
            rows = [{"name": "Uno", "wr": 47.0, "d1": -3.0, "d2": 0, "avg": 50.0, "games": 900}, {"name": "Raro", "wr": 50.0, "d1": 0, "d2": 0, "avg": 50.0, "games": 900}]
            def guardar(ts):
                with open(os.path.join(d, "matchups", "dos_middle.json"), "w") as f:
                    json.dump({"ts": ts, "patch": "x", "rows": rows}, f)
            guardar(time.time())
            t = matchups.tabla_guardada(champs, 2, "middle", d)
            self.assertEqual(list(t), [1])
            self.assertEqual((t[1]["wr"], t[1]["delta"], t[1]["games"]), (53.0, 3.0, 900))   # el rival gana 47: Uno gana 53, 3 puntos sobre su media
            guardar(time.time() - 10 * 86400)
            self.assertIsNone(matchups.tabla_guardada(champs, 2, "middle", d))              # más de una semana: ya no

    def test_la_fila_de_lolalytics_se_lee_desde_el_campeon_de_la_tabla(self):
        """Fila real de la página de contrarrestos de Caitlyn (Esmeralda+, parche 16.24, 10/12/2026): `wr` es lo que GANA CAITLYN contra Ezreal (la página directa Caitlyn-Ezreal decía
        51,76 %), la media de la fila (52,03 %) es lo que gana de media quien se enfrenta a Ezreal (que tiene 47,97 %). Visto desde Ezreal: gana 48,81 %, 0,84 por encima de su media."""
        import matchups
        champs = {1: {"name": "Ezreal", "icon": "Ezreal"}, 2: {"name": "Caitlyn", "icon": "Caitlyn"}}
        fila = {"name": "Ezreal", "wr": 51.19, "d1": -0.84, "d2": -1.63, "avg": 52.03, "games": 1600}
        x = matchups._filas(champs, [fila], 100)[0]
        self.assertEqual((x["cid"], x["wr"], x["delta"], x["cruce"], x["games"]), (1, 48.81, 0.84, 1.63, 1600))
        self.assertEqual(matchups._filas(champs, [{"name": "Ezreal", "games": 5000}, {"wr": 1}], 100), [])    # filas incompletas: se ignoran, no rompen

    def test_el_cruce_usa_el_efecto_sin_la_fuerza_del_rival(self):
        vsg = {1: {"cid": 1, "wr": 56.0, "delta": 6.0, "cruce": 0.0, "games": 3000}}     # contra un rival flojo todos ganan más de su media, pero este no cruza mejor que otros
        self.assertEqual(self.sc(1, vsg=vsg, lane_opp=3)[2]["counter"], 0.0)

    def test_tus_victorias_pesan_mas_cuantas_mas_partidas_las_respaldan(self):
        self.P["stats"] = {1: [10, 6], 2: [100, 60]}                      # el mismo 60 %, con 10 y con 100 partidas
        a, b = self.sc(1)[2]["winrate"], self.sc(2)[2]["winrate"]
        self.assertGreater(a, 0)
        self.assertGreater(b, a * 1.5)                                    # el de 100 partidas vale bastante más (suavizado y refuerzo por evidencia)
        self.P["stats"] = {1: [100, 42]}                                  # 42 % con 100 partidas: pierde claramente
        self.assertLess(self.sc(1)[2]["winrate"], -0.8)

    def test_aviso_de_mal_cruce_con_rival_de_linea_y_con_rivales_posibles(self):
        malo = {"cid": 1, "wr": 44.0, "delta": -5.0, "cruce": -4.0, "games": 1500}
        ok = {"cid": 1, "wr": 51.0, "delta": 1.0, "cruce": 1.0, "games": 1500}
        fuerte = {"cid": 1, "wr": 46.0, "delta": -3.0, "cruce": -0.2, "games": 5000}            # pierde, pero lo que pierde cualquiera contra ese rival (es fuerte)
        pocos = {"cid": 1, "wr": 40.0, "delta": -8.0, "cruce": -8.0, "games": 60}
        tablas = {3: (1.0, {1: malo}), 4: (0.4, {1: malo}), 5: (0.5, {1: ok}), 6: (0.9, {1: pocos}), 7: (0.7, {1: fuerte})}
        rs = asesor.riesgos_de_cruce(self.champs, 1, 3, False, tablas)
        self.assertEqual([(r["enemy"], r["nivel"]) for r in rs], [(3, "linea"), (4, "posible")])    # el cruce normal y el de 60 partidas no se avisan
        self.assertIn("tu rival de línea", asesor.texto_riesgo(self.champs, 1, rs[0]))
        self.assertIn("40 % de sus partidas", asesor.texto_riesgo(self.champs, 1, rs[1]))
        self.assertEqual(asesor.riesgos_de_cruce(self.champs, 1, 3, True, {3: (0.8, {1: malo})})[0]["nivel"], "probable")
        self.assertEqual(asesor.riesgos_de_cruce(self.champs, 2, 3, False, tablas), [])           # sin fila de ese campeón: nada

    def test_eleccion_flexible_exige_una_segunda_linea_que_se_juegue_de_verdad(self):
        champs = {**self.champs, 1: {**self.champs[1], "pos": ["MIDDLE", "TOP"]}}
        self.P["rstats"] = {(1, "MIDDLE"): (5, 3), (1, "TOP"): (4, 2)}               # lo has jugado en dos líneas
        old = asesor.META["data"]
        fila = lambda g: {"wr": 50.0, "pr": 5, "br": 1, "games": g, "d": 0}
        try:
            for top, esperado in ((100, False), (1000, True)):                    # 100 de 1.100 = 9 %: no es de verdad flexible; 1.000 de 2.000 = 50 %: sí
                asesor.META["data"] = {"lanes": {"middle": {1: fila(1000)}, "top": {1: fila(top)}}}
                why = asesor.score(1, champs, "MIDDLE", [], [], 0, 3, self.P, self.conf, 1)[1]
                self.assertEqual("elección flexible" in why, esperado, top)
        finally:
            asesor.META["data"] = old

    def test_el_rival_posible_necesita_una_probabilidad_minima(self):
        self.assertEqual(asesor.PROB_MIN, 0.15)
        old = asesor.META["data"]
        try:
            asesor.META["data"] = {"lanes": {"middle": {3: {"wr": 50.0, "pr": 5, "br": 1, "games": 100, "d": 0}}, "top": {3: {"wr": 50.0, "pr": 5, "br": 1, "games": 900, "d": 0}}}}
            self.assertAlmostEqual(asesor.prob_en_mi_linea(self.champs, 3, "MIDDLE"), 0.1)     # juega ahí el 10 %: por debajo del mínimo, no se cuenta
            self.assertLess(asesor.prob_en_mi_linea(self.champs, 3, "MIDDLE"), asesor.PROB_MIN)
            self.assertGreaterEqual(asesor.prob_en_mi_linea(self.champs, 3, "TOP"), asesor.PROB_MIN)
        finally:
            asesor.META["data"] = old

    def test_el_meta_de_pocas_partidas_se_contrae_mas(self):
        a, b = asesor.meta_adjust(55.0, 300), asesor.meta_adjust(55.0, 100000)
        self.assertLess(a, 52.5)                    # con 300 partidas queda bastante por debajo de su 55 % crudo
        self.assertGreater(b, 54.7)                 # con 100.000 casi no se toca
        self.assertEqual(asesor.meta_adjust(55.0, 0), 55.0)

    def test_un_mal_cruce_claro_pesa_mas_que_uno_proporcional(self):
        def counter(ef):
            return self.sc(1, vsg={1: {"cid": 1, "wr": 50 + ef, "delta": ef, "cruce": ef, "games": 3000}}, lane_opp=3)[2]["counter"]
        self.assertAlmostEqual(counter(-2), counter(-1) * 2, places=6)        # hasta −2 pp, proporcional
        self.assertLess(counter(-4), counter(-2) * 2 - 0.2)                   # con −4 pp, castigo extra
        self.assertLess(counter(-5), counter(-4))

    def test_la_primera_linea_cuenta_una_vez_aunque_haya_muchos_carries(self):
        import synergy
        champs = {1: {"name": "T", "tags": ["Tank"], "pos": ["TOP"], "attr": {"toughness": 3, "damage": 1}}}
        for i in range(2, 6):
            champs[i] = {"name": f"C{i}", "tags": ["Marksman"], "pos": ["BOTTOM"], "attr": {"damage": 3}}
        lean = lambda c: 0.0
        dos = synergy.synergy_for(champs, 1, [2, 3], {}, lean)["score"]
        cuatro = synergy.synergy_for(champs, 1, [2, 3, 4, 5], {}, lean)["score"]
        self.assertGreater(dos, 0)
        self.assertAlmostEqual(dos, cuatro, places=6)

    def test_peor_cruce_solo_con_lo_guardado(self):
        import matchups, tempfile, json, os
        d = tempfile.mkdtemp()
        self.assertIsNone(matchups.peor_cruce(self.champs, 1, "MIDDLE", d))            # nada guardado: nada
        os.makedirs(os.path.join(d, "matchups"))
        fila = lambda n, wr, g: {"name": n, "wr": wr, "d1": 0, "d2": 0, "avg": 50, "games": g}
        json.dump({"ts": 0, "rows": [fila("Rival", 43.0, 1000), fila("Dos", 41.0, 50), fila("Maga", 48.0, 900)]},
                  open(os.path.join(d, "matchups", "Uno_middle.json"), "w"))
        r = matchups.peor_cruce(self.champs, 1, "MIDDLE", d)
        self.assertEqual((r["cid"], r["wr"]), (3, 43.0))                                # «Dos» tiene solo 50 partidas: no cuenta
        self.assertIsNone(matchups.peor_cruce(self.champs, 1, "", d))

    def test_fuera_de_rol_pide_seis_partidas_por_defecto(self):
        self.assertEqual(core.params.DEFAULT_PARAMS["off_role_games"], 6)

    def test_con_el_rival_de_linea_sin_saber_los_posibles_restan_a_la_mitad(self):
        malo = {1: {"cid": 1, "wr": 44.0, "delta": -4.0, "cruce": -4.0, "games": 3000}}
        con_rival = self.sc(1, vsg=malo, lane_opp=3)[2]["counter"]
        sin_saber = asesor.score(1, self.champs, "MIDDLE", [], [], 0, 0, self.P, self.conf, 1, None, [(0.6, malo)])[2]["counter"]
        self.assertLess(sin_saber, 0)
        self.assertGreater(sin_saber, con_rival)                                              # pesa menos que cuando se sabe seguro (la mitad y por su probabilidad)

    def test_avisos_en_la_seleccion_completa(self):
        import copy
        from cliente_falso import ClienteFalso, SELECCION
        champs = core.load_champions()
        s = copy.deepcopy(SELECCION)
        P = core.load_player_data(ClienteFalso(), {})
        conf = nucleo.load_conf()
        base = asesor.advise(s, champs, P, conf)
        opp, mine = base["lane_opp"], base["cands"][0]["cid"]
        self.assertTrue(opp and base["vs_espera"] == [(opp, "TOP")])                          # falta bajar el cruce del rival de línea
        malo = {mine: {"cid": mine, "wr": 43.0, "delta": -6.0, "cruce": -5.0, "games": 2000}}
        viejo = asesor.cruce_global
        asesor.cruce_global = lambda ch, e, role: malo if e == opp else None
        try:
            r = asesor.advise(s, champs, P, conf)
        finally:
            asesor.cruce_global = viejo
        self.assertEqual(r["vs_espera"], [])
        c = next(c for c in r["cands"] if c["cid"] == mine)
        self.assertEqual([x["enemy"] for x in c["riesgos"]], [opp])
        self.assertLess(c["parts"]["counter"], 0)
        self.assertTrue(any(w.startswith("mal cruce") for w in c["why"]))

    def test_resistir_su_dano_exige_un_tanque_de_verdad_y_tres_rivales(self):
        riv = [6, 7, 8]
        self.assertNotIn("resiste su daño físico", self.sc(4, riv)[1])                        # defensa alta de Data Dragon, pero es una maga
        self.assertIn("resiste su daño físico", self.sc(5, riv)[1])
        self.assertNotIn("resiste su daño físico", self.sc(5, [6, 7])[1])                      # con dos rivales vistos todavía no

    def test_la_sinergia_pesa_menos_con_un_campeon_que_no_has_tocado(self):
        import copy
        from cliente_falso import ClienteFalso, SELECCION
        champs = core.load_champions()
        conf = nucleo.load_conf()
        conf["meta_enabled"] = False
        s = copy.deepcopy(SELECCION)
        P = core.load_player_data(ClienteFalso(), {})
        r0 = asesor.advise(s, champs, P, conf)
        c0 = max((c for c in r0["cands"] if c["parts"]["synergy"] > 0.05), key=lambda c: c["parts"]["synergy"], default=None)
        self.assertIsNotNone(c0, "el escenario de prueba debería traer algún campeón con sinergia positiva")
        sin = c0["parts"]["synergy"]
        P2 = copy.deepcopy(P)
        P2["mastery"][c0["cid"]] = max(P2["mastery"].values(), default=1) * 2     # el campeón que más dominas
        P2["season"][c0["cid"]] = [60, 33]
        c1 = next(c for c in asesor.advise(s, champs, P2, conf)["cands"] if c["cid"] == c0["cid"])
        self.assertGreaterEqual(c1["parts"]["synergy"], sin)                        # con él dominado la misma sinergia pesa lo mismo o más
        P3 = copy.deepcopy(P)
        for k in ("mastery", "season", "stats"):
            P3[k].pop(c0["cid"], None)
        P3["rstats"] = {k: v for k, v in P3["rstats"].items() if k[0] != c0["cid"]}
        c3 = next(c for c in asesor.advise(s, champs, P3, conf)["cands"] if c["cid"] == c0["cid"])
        self.assertLess(c3["parts"]["synergy"], c1["parts"]["synergy"])             # sin haberlo tocado, menos

    def test_un_apoyo_no_es_el_carry_de_nadie_en_la_sinergia(self):
        import synergy
        champs = {1: {"name": "Garen", "tags": ["Fighter", "Tank"], "pos": ["TOP"], "attr": {"toughness": 3, "damage": 2}},
                  2: {"name": "Lulu", "tags": ["Support", "Mage"], "pos": ["SUPPORT"], "attr": {"damage": 2, "utility": 3, "control": 2}},
                  3: {"name": "Ahri", "tags": ["Mage", "Assassin"], "pos": ["MIDDLE"], "attr": {"damage": 3, "control": 2}}}
        lean = lambda c: -1.0 if c["name"] in ("Lulu", "Ahri") else 1.0
        textos = lambda r: [t for _p, t in r]
        self.assertFalse([t for t in textos(synergy.pair(champs, 2, 1, lean, "SUPPORT", "TOP")) if "abre el combate" in t])   # Garen no «abre» para Lulu
        self.assertTrue([t for t in textos(synergy.pair(champs, 3, 1, lean, "MIDDLE", "TOP")) if "abre el combate" in t])     # sí para Ahri
        self.assertFalse([t for t in textos(synergy.pair(champs, 3, 2, lean, "MIDDLE", "SUPPORT")) if "mismo tipo de daño" in t])   # y Ahri no repite daño con Lulu

    def test_bans_con_pocas_partidas_no_enganan(self):
        champs = {i: {"name": f"C{i}"} for i in (1, 2, 3)}
        P = {"opp": {1: [1, 1], 2: [6, 4]}, "oppr": {("TOP", 1): [1, 1], ("TOP", 2): [6, 4]}}
        cerca = asesor.ban_near(champs, P, set(), "TOP")
        self.assertEqual([b[3] for b in cerca], [2, 1])                                          # 4 derrotas de 6 antes que 1 de 1


class PuntuacionAjustada(unittest.TestCase):
    """Ajustes del motor (22/11/2026): muestras pequeñas pesan menos y las reglas usan la línea asignada."""

    def setUp(self):
        self.champs = {1: {"name": "Uno", "icon": "Uno", "tags": ["Fighter"], "pos": ["TOP"], "info": {"defense": 5}, "attr": {}},
                       2: {"name": "Dos", "icon": "Dos", "tags": ["Fighter"], "pos": ["TOP"], "info": {"defense": 5}, "attr": {}}}
        self.conf = {"weights": {"mastery": 0, "winrate": 4.0, "role": 0, "comp": 0, "counter": 0, "synergy": 0, "meta": 0}, "params": dict(core.params.DEFAULT_PARAMS)}

    def P(self, **kw):
        base = {"mastery": {}, "stats": {}, "rstats": {}, "season": {}, "matchups": {}, "opp": {}, "oppr": {}, "pairs": {}}
        base.update(kw)
        return base

    def test_una_partida_en_el_rol_no_anula_un_historial_grande(self):
        # el campeón 1: 150 partidas al 57 % en total y 1 de 1 en este rol; el 2: solo 1 de 1 en total y en este rol
        P = self.P(stats={1: [150, 85], 2: [1, 1]}, rstats={(1, "TOP"): [1, 1], (2, "TOP"): [1, 1]})
        s1 = asesor.score(1, self.champs, "TOP", [], [], 0, 0, P, self.conf, 1)[2]["winrate"]
        s2 = asesor.score(2, self.champs, "TOP", [], [], 0, 0, P, self.conf, 1)[2]["winrate"]
        self.assertGreater(s1, s2)                                  # antes ganaba el de 1 partida (1/1 = +0,8)

    def test_el_meta_con_pocas_partidas_pesa_menos(self):
        old = asesor.META["data"]
        asesor.META["data"] = {"lanes": {"top": {1: {"wr": 58.0, "pr": 5, "br": 1, "games": 220, "d": 0}, 2: {"wr": 54.0, "pr": 5, "br": 1, "games": 200000, "d": 0}}},
                             "avg": {"top": 50}, "patch": "16.22", "tier": "emerald_plus"}
        conf = {**self.conf, "weights": {**self.conf["weights"], "meta": 2.2}, "meta_enabled": True}
        try:
            m1 = core.metamod.get(asesor.META["data"], "TOP", 1)
            m2 = core.metamod.get(asesor.META["data"], "TOP", 2)
            adj = lambda m: 50 + (m["wr"] - 50) * m["games"] / (m["games"] + asesor.META_K)
            self.assertLess(adj(m1), adj(m2))                       # 58 % con 220 partidas ya no gana a 54 % con 200.000
        finally:
            asesor.META["data"] = old

    def test_sugerencias_de_ban_solo_de_tu_linea_y_suavizadas(self):
        P = self.P(opp={1: [5, 4], 2: [2, 2]}, oppr={("TOP", 1): [5, 4], ("SUPPORT", 2): [2, 2]})
        self.assertEqual([b[3] for b in asesor.ban_suggestions(self.champs, P, set(), 5, self.conf, "TOP")], [1])        # el 2 lo perdiste jugando apoyo
        self.assertEqual([b[3] for b in asesor.ban_suggestions(self.champs, P, set(), 5, self.conf, "SUPPORT")], [2])
        self.assertEqual([b[3] for b in asesor.ban_suggestions(self.champs, P, set(), 5, self.conf)], [1, 2])             # sin línea: más derrotas primero

    def test_la_sinergia_de_duo_usa_la_linea_asignada_del_aliado(self):
        import synergy
        champs = {1: {"name": "Tirador", "tags": ["Marksman"], "pos": ["BOTTOM"], "attr": {}},
                  2: {"name": "Zyra", "tags": ["Mage", "Support"], "pos": ["MIDDLE", "SUPPORT"], "attr": {"utility": 2, "control": 2}}}
        lean = lambda c: 0.0
        con_rol = synergy.pair(champs, 1, 2, lean, "BOTTOM", "MIDDLE")        # Zyra juega central: no hay dúo de línea
        sin_rol = synergy.pair(champs, 1, 2, lean, "BOTTOM", "")              # sin saberlo, vale como apoyo posible
        self.assertFalse([x for x in con_rol if "dúo" in x[1] or "protege" in x[1]])
        self.assertTrue([x for x in sin_rol if x[0] > 0])

    def test_el_motivo_de_sinergia_no_es_una_regla_negativa(self):
        import synergy
        champs = {1: {"name": "A", "tags": ["Fighter"], "pos": ["TOP"], "attr": {}}, 2: {"name": "B", "tags": ["Fighter"], "pos": ["MIDDLE"], "attr": {}}}
        lean = lambda c: 1.0
        r = synergy.synergy_for(champs, 1, [2], {(1, 2): (3, 3)}, lean)
        self.assertNotIn("mismo tipo de daño", r["items"][0]["text"] or "")

    def test_diferencia_de_sesion_con_muestra_pequena_es_ruido(self):
        import sesion
        self.assertFalse(sesion.clearly_higher((8, 6), (8, 4)))                 # 75 % contra 50 % con 8 partidas cada una
        self.assertTrue(sesion.clearly_higher((200, 130), (200, 100)))           # 65 % contra 50 % con 200


class QueAprender(unittest.TestCase):
    META = {"avg": {"top": 50.0, "jungle": 50.0, "middle": 50.0, "bottom": 50.0, "support": 50.0},
            "lanes": {"top": {10: {"wr": 52.0, "pr": 3.0, "games": 9000}, 11: {"wr": 54.0, "pr": 2.0, "games": 9000}, 12: {"wr": 49.0, "pr": 5.0, "games": 9000},
                              13: {"wr": 56.0, "pr": 0.2, "games": 9000}, 14: {"wr": 55.0, "pr": 4.0, "games": 100}, 1: {"wr": 53.0, "pr": 4.0, "games": 9000}},
                      "support": {20: {"wr": 53.0, "pr": 3.0, "games": 9000}}}}

    def partidas(self, rol, cids, q=420):
        return [{"c": c, "r": rol, "q": q, "w": i % 2 == 0, "rm": False} for i, c in enumerate(cids)]

    def test_aconseja_cuando_una_linea_depende_de_un_campeon(self):
        import learn
        g = self.partidas("TOP", [1] * 9 + [10] * 1)
        r = learn.advice(g, self.META, owned={10, 11, 12, 13, 14, 1}, mastery={10: 5000})
        self.assertEqual(len(r), 1)
        it = r[0]
        self.assertEqual((it["role"], it["n"], it["main"], it["main_g"]), ("TOP", 10, 1, 9))
        # 10 se jugó una vez (no cuenta como «jugado»), pero lo conoces (maestría) y va primero; 12 no supera la media; 13 es una rareza; 14 tiene poca muestra
        self.assertEqual([c for c, _ in it["cands"]], [10, 11])
        self.assertIn("9 de 10", learn.line(it, lambda c: f"C{c}"))

    def test_no_aconseja_sin_motivo(self):
        import learn
        repartido = self.partidas("TOP", [1, 10, 1, 10, 11, 1, 10, 11, 1, 10])                      # ninguno pasa del 70 %
        self.assertEqual(learn.advice(repartido, self.META, owned={1, 10, 11}), [])
        self.assertEqual(learn.advice(self.partidas("TOP", [1] * 5), self.META), [])               # pocas partidas
        self.assertEqual(learn.advice(self.partidas("TOP", [1] * 12, q=450), self.META), [])       # ARAM no tiene líneas
        self.assertEqual(learn.advice(self.partidas("TOP", [1] * 12), None), [])                   # sin meta no se inventa
        self.assertEqual(learn.advice(self.partidas("TOP", [1] * 12), self.META, owned={1}), [])   # nada que proponer que tengas

    def test_solo_campeones_que_posees_y_apoyo_del_cliente(self):
        import learn
        r = learn.advice(self.partidas("UTILITY", [5] * 10), self.META, owned={20})
        self.assertEqual((r[0]["role"], [c for c, _ in r[0]["cands"]]), ("SUPPORT", [20]))


class PuntuacionCalibrada(unittest.TestCase):
    """Calibración del 05/12/2026 (auditoría de pesos): muestras pequeñas, meta, tanque, daño y contraste con el rival."""

    def setUp(self):
        def champ(name, tags, dmg, damage=3, pos=("MIDDLE",)):
            return {"name": name, "icon": name, "tags": tags, "pos": list(pos), "dmg": dmg, "info": {"defense": 5, "attack": 5, "magic": 5}, "attr": {"damage": damage, "control": 2}}
        self.champs = {1: champ("Main", ["Mage"], "MAGIC_DAMAGE"), 2: champ("Nuevo", ["Mage"], "MAGIC_DAMAGE"), 3: champ("Tanque", ["Tank"], "PHYSICAL_DAMAGE", 2),
                       4: champ("Mago", ["Mage"], "MAGIC_DAMAGE"), 5: champ("Ad1", ["Marksman"], "PHYSICAL_DAMAGE"), 6: champ("Ad2", ["Fighter"], "PHYSICAL_DAMAGE"),
                       7: champ("Ad3", ["Assassin"], "PHYSICAL_DAMAGE"), 8: champ("Rival", ["Mage"], "MAGIC_DAMAGE")}
        self.w = {"mastery": 0, "winrate": 4.0, "role": 0, "comp": 2.5, "counter": 3.0, "synergy": 0, "meta": 0}
        self.conf = {"weights": self.w, "params": dict(core.params.DEFAULT_PARAMS)}

    def P(self, **kw):
        base = {"mastery": {}, "stats": {}, "rstats": {}, "season": {}, "matchups": {}, "opp": {}, "oppr": {}, "pairs": {}}
        base.update(kw)
        return base

    def sc(self, cid, P, allies=(), lane_opp=0):
        return asesor.score(cid, self.champs, "MIDDLE", list(allies), [], lane_opp, 0, P, self.conf, 1)

    def test_un_2_0_no_supera_a_un_main_con_150_partidas_al_60(self):
        P = self.P(stats={1: [150, 90], 2: [2, 2], 9: [150, 60]})      # tu media es el 50 %: el main gana un 60 % con 150 partidas
        self.assertGreater(self.sc(1, P)[2]["winrate"], self.sc(2, P)[2]["winrate"])

    def test_el_centro_es_tu_media(self):
        buena = self.P(stats={1: [200, 130]})    # ganas el 65 % en general: un campeón sin partidas parte algo por encima de 50 %, no de tu media entera
        self.assertGreater(self.sc(2, buena)[2]["winrate"], 0.0)
        self.assertLess(asesor.player_mean(buena), 0.58)
        self.assertGreater(asesor.player_mean(buena), 0.5)
        self.assertEqual(asesor.player_mean(self.P()), 0.5)

    def test_el_meta_de_un_campeon_raro_no_gana_al_de_muchas_partidas(self):
        self.assertLess(asesor.meta_adjust(56.0, 250), asesor.meta_adjust(54.0, 20000))
        self.assertGreater(asesor.meta_adjust(54.0, 20000), 52.5)               # con muchas partidas casi todo cuenta (antes ~51,6)
        self.assertEqual(asesor.meta_adjust(55.0, 0), 55.0)

    def test_lo_que_no_depende_de_ti_pesa_menos_con_un_campeon_que_no_conoces(self):
        """09/12/2026 (visto en una ranked): la composición, el meta y la flexibilidad no deben colocar a un campeón que no has tocado por delante de uno que dominas."""
        self.assertEqual(asesor.bonus_scale(1.0), 1.0)
        self.assertLess(asesor.bonus_scale(0.0), 0.5)
        P = self.P(mastery={1: 400000}, stats={1: [30, 20]})
        self.assertEqual(asesor.familiarity(P, 1, 400000), 1.0)
        self.assertEqual(asesor.familiarity(P, 2, 400000), 0.0)
        phys = [5, 6, 7]   # equipo cargado a físico: un mago aporta daño mágico
        self.assertLess(self.sc(2, P, phys)[2]["comp"], self.sc(2, self.P(mastery={2: 400000}, stats={2: [30, 20]}), phys)[2]["comp"])

    def test_la_flexibilidad_solo_cuenta_si_ya_lo_has_jugado_en_mas_de_una_linea(self):
        self.champs[2]["pos"] = ["MIDDLE", "TOP"]
        sin = asesor.score(2, self.champs, "MIDDLE", [], [], 0, 3, self.P(), self.conf, 1)
        con = asesor.score(2, self.champs, "MIDDLE", [], [], 0, 3, self.P(rstats={(2, "MIDDLE"): (5, 3), (2, "TOP"): (2, 1)}, stats={2: [7, 4]}), self.conf, 1)
        self.assertNotIn("elección flexible", sin[1])
        self.assertIn("elección flexible", con[1])

    def test_el_tanque_crece_con_los_aliados_sin_escalon(self):
        for k in (9, 10, 11):    # aliados sin sesgo de daño: así solo cuenta la regla del tanque
            self.champs[k] = {"name": f"N{k}", "icon": f"N{k}", "tags": ["Fighter"], "pos": ["MIDDLE"], "dmg": None, "info": {"defense": 5, "attack": 5, "magic": 5}, "attr": {"damage": 3, "control": 2}}
        a = [self.sc(3, self.P(), [9, 10, 11][:n])[2]["comp"] for n in (1, 2, 3)]
        self.assertEqual(a[0], 0.0)
        self.assertLess(a[1], a[2])
        self.assertGreater(a[1], 0.0)

    def test_una_sola_fuente_de_un_tipo_de_dano_ya_cubre_el_hueco(self):
        """09/12/2026 (idea del usuario): con un mago en el equipo, otro campeón de línea encaja igual (una Cuchilla negra o unas botas arreglan el resto);
        solo si NO hay ninguna fuente de ese tipo se empuja a quien la aporta."""
        for n in (1, 2):                                                   # con 1 o 2 aliados aún no se sabe qué le falta al equipo
            self.assertEqual(self.sc(4, self.P(), [5, 6, 7][:n])[2]["comp"], 0.0)
        tres = self.sc(4, self.P(), [5, 6, 7])[2]["comp"]                 # tres de físico y ninguno mágico: un mago encaja
        self.assertGreater(tres, 0.0)
        self.assertEqual(self.sc(4, self.P(), [5, 6, 7, 1])[2]["comp"], 0.0)   # con UN mago (el aliado 1) ya no se pide otro
        self.assertEqual(self.sc(5, self.P(), [5, 6, 7, 1][1:])[2]["comp"], 0.0)   # ni un físico más resta: hay una fuente mágica
        self.assertLess(tres, self.sc(4, self.P(), [6, 7, 3, 5])[2]["comp"])   # el hueco se nota más con cuatro aliados que con tres
        self.assertLess(self.sc(5, self.P(), [6, 7, 3])[2]["comp"], 0.0)       # sumar más de lo mismo resta, pero poco
        self.assertGreater(self.sc(5, self.P(), [6, 7, 3])[2]["comp"], -0.5)
        self.champs[5]["attr"]["damage"] = self.champs[6]["attr"]["damage"] = self.champs[7]["attr"]["damage"] = 1   # aliados de poco daño: no hay dos fuentes
        self.assertEqual(self.sc(4, self.P(), [5, 6, 7])[2]["comp"], 0.0)

    def test_las_situaciones_solo_salen_si_falta_algo_de_verdad(self):
        cands = [{"cid": c, "off_role": False} for c in (3, 4, 2, 1)] + [{"cid": 8, "off_role": True}]
        sit = {x["clave"]: x for x in asesor.situaciones(cands, [5, 6, 7], self.champs)}
        self.assertEqual(sit["dano_mag"]["cids"], [4, 2, 1])               # magos de tu línea, por tu orden (el de fuera de rol no entra)
        self.assertEqual(sit["tanque"]["cids"], [3])
        con_mago = {x["clave"] for x in asesor.situaciones(cands, [5, 6, 7, 1], self.champs)}
        self.assertNotIn("dano_mag", con_mago, "con UN mago en el equipo no se empuja a otro")
        self.assertEqual(asesor.situaciones(cands, [5, 6], self.champs), [], "con dos aliados aún no se sabe qué falta")
        self.assertEqual([x["clave"] for x in asesor.situaciones(cands, [5, 6, 3], self.champs)], ["dano_mag"], "con un tanque ya no falta frontal, pero sigue sin haber daño mágico")

    def test_la_situacion_de_rivales_sin_dano_magico(self):
        """09/12/2026: tres rivales físicos y ninguno mágico = la armadura rinde mucho; se sugieren tus candidatos que aguantan (defensa 7 o más)."""
        self.champs[3]["info"]["defense"] = 8
        cands = [{"cid": c, "off_role": False} for c in (3, 4, 2, 1)]
        sit = {x["clave"]: x for x in asesor.situaciones(cands, [], self.champs, enemies=[5, 6, 7])}
        self.assertEqual(sit["rivales_fisicos"]["cids"], [3])
        self.assertIn("por ahora", sit["rivales_fisicos"]["texto"], "faltan rivales por elegir: se avisa")
        self.assertNotIn("rivales_fisicos", {x["clave"] for x in asesor.situaciones(cands, [], self.champs, enemies=[5, 6])}, "con dos rivales no se sabe nada")
        self.assertNotIn("rivales_fisicos", {x["clave"] for x in asesor.situaciones(cands, [], self.champs, enemies=[5, 6, 7, 1])}, "con un mago rival ya hay daño mágico")
        sit = {x["clave"]: x for x in asesor.situaciones(cands, [], self.champs, enemies=[4, 2, 1])}   # tres magos y ningún físico: el caso contrario
        self.assertEqual(sit["rivales_magicos"]["cids"], [3])
        self.assertIn("resistencia mágica", sit["rivales_magicos"]["texto"])

    def test_con_pocos_datos_pesa_mas_lo_tuyo_y_menos_lo_demas(self):
        """09/12/2026 (idea del usuario): de primer pick, sin equipo ni rivales, mandan la maestría y el meta; con la selección avanzada, el equipo y el rival."""
        self.assertEqual(asesor.pocos_datos([], [], self.champs), 1.0)
        self.assertEqual(asesor.pocos_datos([5, 6, 7], [8, 1, 2], self.champs), 0.0)
        self.assertEqual(asesor.pocos_datos([5, 6, 7], [], self.champs), 0.5)
        self.assertEqual(asesor.pocos_datos([99], [], self.champs), 1.0, "un id que no es de campeón no cuenta")
        P = self.P(mastery={4: 300000})
        w = dict(self.w, mastery=3.0)
        self.conf["weights"] = w
        solo = asesor.score(4, self.champs, "MIDDLE", [], [], 0, 4, P, self.conf, 300000)[2]["mastery"]
        con_todo = asesor.score(4, self.champs, "MIDDLE", [5, 6, 7], [8, 1, 2], 0, 0, P, self.conf, 300000)[2]["mastery"]
        self.assertAlmostEqual(solo, 3.0 * 1.3, places=6)
        self.assertAlmostEqual(con_todo, 3.0, places=6)

    def test_el_hueco_de_dano(self):
        self.assertEqual(asesor.hueco_de_dano([5, 6], self.champs), ("", 0.0))
        self.assertEqual(asesor.hueco_de_dano([5, 6, 7, 1], self.champs), ("", 0.0))             # hay un mago
        tipo, fuerza = asesor.hueco_de_dano([5, 6, 7], self.champs)
        self.assertEqual(tipo, "mag")
        self.assertEqual(fuerza, 0.5)
        self.assertEqual(asesor.hueco_de_dano([1, 4, 8], self.champs)[0], "fis")                # tres magos y ningún físico: falta físico
        self.assertEqual(asesor.hueco_de_dano([1, 4, 8, 5], self.champs), ("", 0.0))             # con UNA fuente física ya no falta

    def test_una_partida_contra_el_rival_pesa_poco(self):
        P = self.P(stats={2: [50, 25]}, matchups={(2, 8): [1, 1]})
        c = self.sc(2, P, lane_opp=8)[2]["counter"]
        self.assertGreater(c, 0.0)
        self.assertLessEqual(c, 0.4 * self.w["counter"])
        P2 = self.P(stats={2: [50, 25]}, matchups={(2, 8): [10, 10]})
        self.assertGreater(self.sc(2, P2, lane_opp=8)[2]["counter"], c)

    def test_el_orden_de_los_preajustes_se_mantiene(self):
        pr = nucleo.PRESETS
        self.assertGreater(pr["comodo"]["mastery"], pr["equilibrado"]["mastery"])
        self.assertGreater(pr["equilibrado"]["mastery"], pr["adaptativo"]["mastery"])
        self.assertGreater(pr["adaptativo"]["comp"], pr["equilibrado"]["comp"])
        self.assertGreater(pr["adaptativo"]["counter"], pr["comodo"]["counter"])


class RegistroDeSelecciones(unittest.TestCase):
    """Registro local de elecciones frente a recomendaciones y su resultado."""

    def r(self, mine=2, locked=True, kind="sr", role="MIDDLE"):
        cands = [{"cid": c, "score": 9 - c, "off_role": False, "parts": {"mastery": 1.0}} for c in (1, 2, 3, 4, 5, 6)]
        return {"mode": {"kind": kind, "id": 440}, "mine_locked": locked, "mine": mine, "role": role, "cands": cands}

    def test_solo_se_apunta_con_campeon_bloqueado_en_la_grieta(self):
        import reclog
        self.assertIsNone(reclog.entry(self.r(locked=False), 1))
        self.assertIsNone(reclog.entry(self.r(kind="aram"), 1))
        self.assertIsNone(reclog.entry(self.r(role=""), 1))
        e = reclog.entry(self.r(mine=2), 1000)
        self.assertEqual((e["rank"], e["cid"], len(e["top"])), (2, 2, 5))
        self.assertEqual(reclog.entry(self.r(mine=99), 1)["rank"], None)       # elegiste algo que no estaba entre las recomendaciones
        self.assertEqual(sorted(e["topparts"]), sorted(str(c) for c, _ in e["top"]))       # el desglose de las cinco primeras, para poder calibrar con ellas

    def test_no_duplica_y_guarda_la_ultima_vista(self):
        import reclog, tempfile
        d = tempfile.mkdtemp()
        reclog.add(d, self.r(mine=2), 1000)
        reclog.add(d, self.r(mine=2), 2000)          # el cliente refresca: misma elección
        reclog.add(d, self.r(mine=3), 3000)
        self.assertEqual([e["cid"] for e in reclog.load(d)], [2, 3])

    def test_el_resultado_sale_del_historial_y_cada_partida_se_usa_una_vez(self):
        import reclog
        data = [{"t": 1_000_000, "cid": 2, "rank": 1, "q": 440}, {"t": 1_100_000, "cid": 2, "rank": 3, "q": 440}, {"t": 9_000_000, "cid": 7, "rank": None, "q": 440}]
        games = [{"id": "a", "c": 2, "t": 1_050_000, "w": True}, {"id": "b", "c": 2, "t": 1_150_000, "w": False}, {"id": "x", "c": 9, "t": 1_050_000, "w": True}]
        self.assertEqual(reclog.resolve(data, games), 2)
        self.assertEqual([e.get("w") for e in data], [True, False, None])
        self.assertEqual(reclog.resolve(data, games), 0)                       # no se vuelve a asignar

    def test_la_frase_solo_con_muestra_y_sin_exagerar(self):
        import reclog
        def lote(rank, n, wins):
            return [{"rank": rank, "w": i < wins} for i in range(n)]
        self.assertIsNone(reclog.sentence(lote(1, 5, 3)))                      # muy pocas
        s = reclog.sentence(lote(1, 8, 6) + lote(None, 6, 2))
        self.assertIn("75 %", s)
        self.assertIn("Seguirlas te sale mejor", s)
        s2 = reclog.sentence(lote(1, 8, 4) + lote(None, 6, 3))
        self.assertIn("no se nota diferencia", s2)
        s3 = reclog.sentence(lote(2, 8, 2) + lote(None, 6, 5))
        self.assertIn("propias elecciones", s3)


class MigracionDelPrior(unittest.TestCase):
    """El suavizado de victorias de fábrica pasó de 4 a 15: quien tenía el 4 guardado sin tocarlo recibe el nuevo, y quien eligió otro valor lo conserva."""

    def cargar(self, params):
        import tempfile, json, os
        d = tempfile.mkdtemp()
        old = nucleo.CONF_FILE
        nucleo.CONF_FILE = os.path.join(d, "config.json")
        try:
            json.dump({"params": params}, open(nucleo.CONF_FILE, "w"))
            return nucleo.load_conf()
        finally:
            nucleo.CONF_FILE = old

    def test_el_4_de_fabrica_pasa_a_15_una_vez(self):
        c = self.cargar({"winrate_prior": 4})
        self.assertEqual(c["params"]["winrate_prior"], 15)
        self.assertTrue(c["prior15"])

    def test_un_valor_elegido_a_mano_se_respeta(self):
        self.assertEqual(self.cargar({"winrate_prior": 9})["params"]["winrate_prior"], 9)

    def test_atributos_nulos_no_rompen_la_puntuacion(self):
        champs = {1: {"name": "A", "icon": "A", "tags": ["Mage"], "pos": ["MIDDLE"], "dmg": "MAGIC_DAMAGE", "info": {"defense": 5, "attack": 5, "magic": 5}, "attr": None},
                  2: {"name": "B", "icon": "B", "tags": ["Fighter"], "pos": ["MIDDLE"], "dmg": "PHYSICAL_DAMAGE", "info": {"defense": 5, "attack": 5, "magic": 5}, "attr": {"damage": None}}}
        conf = {"weights": dict(nucleo.PRESETS["equilibrado"]), "params": dict(core.params.DEFAULT_PARAMS)}
        P = {"mastery": {}, "stats": {}, "rstats": {}, "season": {}, "matchups": {}, "opp": {}, "oppr": {}, "pairs": {}}
        asesor.score(1, champs, "MIDDLE", [2], [], 0, 0, P, conf, 1)
        self.assertEqual(asesor._attr(champs[1], "damage"), 2)


class EstiloDeRecomendacion(unittest.TestCase):
    """El control «Estilo de recomendación» (params.estilo) desplaza el peso entre el meta y lo tuyo sin tocar lo demás."""

    def conf(self, e):
        return {"weights": dict(nucleo.PRESETS["equilibrado"]), "params": {"estilo": e}}

    def test_en_cero_son_los_pesos_del_preajuste(self):
        self.assertEqual(asesor.eff_weights(self.conf(0)), nucleo.PRESETS["equilibrado"])
        self.assertEqual(asesor.eff_weights({"weights": dict(nucleo.PRESETS["comodo"]), "params": {}}), nucleo.PRESETS["comodo"])

    def test_hacia_lo_tuyo_sube_maestria_y_victorias_y_baja_el_meta(self):
        base, w = nucleo.PRESETS["equilibrado"], asesor.eff_weights(self.conf(2))
        self.assertGreater(w["mastery"], base["mastery"])
        self.assertGreater(w["winrate"], base["winrate"])
        self.assertLess(w["meta"], base["meta"])
        for k in ("role", "comp", "counter", "synergy"):
            self.assertEqual(w[k], base[k])

    def test_hacia_el_meta_hace_lo_contrario_y_es_simetrico(self):
        base, w, v = nucleo.PRESETS["equilibrado"], asesor.eff_weights(self.conf(-2)), asesor.eff_weights(self.conf(2))
        self.assertLess(w["mastery"], base["mastery"])
        self.assertGreater(w["meta"], base["meta"])
        self.assertAlmostEqual(w["mastery"] * v["mastery"], base["mastery"] ** 2)   # simétrico en escala (multiplicativo)
        self.assertAlmostEqual(w["meta"] * v["meta"], base["meta"] ** 2)

    def test_fuera_de_rango_se_recorta_y_no_modifica_la_configuracion(self):
        conf = self.conf(9)
        self.assertEqual(asesor.eff_weights(conf), asesor.eff_weights(self.conf(2)))
        self.assertEqual(conf["weights"], nucleo.PRESETS["equilibrado"])

    def test_el_estilo_escala_tambien_el_porcentaje_y_aram(self):
        import inspect
        src = inspect.getsource(asesor._result) + inspect.getsource(asesor.advise_aram)
        self.assertEqual(src.count("eff_weights(conf)"), 2)
        self.assertNotIn('conf["weights"]', src)

    def test_aparece_en_los_ajustes_con_su_explicacion(self):
        import params
        label, default, lo, hi, step, what, up, down = params.PARAM_INFO["estilo"]
        self.assertEqual((default, lo, hi), (0, -2, 2))
        self.assertTrue(up and down and what)


class CalibrarConTusSelecciones(unittest.TestCase):
    """calibrar.py: lee el registro local y sugiere multiplicadores solo con muestra suficiente; nunca cambia nada."""

    @staticmethod
    def registro(n, semilla=7, peso_verdadero=None):
        import math
        import random
        rng = random.Random(semilla)
        peso_verdadero = peso_verdadero or {"mastery": 0.9, "meta": 0.0}
        out = []
        for _ in range(n):
            parts = {"mastery": rng.uniform(0, 3), "winrate": rng.uniform(-1, 1), "role": rng.choice([0, 3]), "comp": rng.uniform(-0.5, 1),
                     "counter": rng.uniform(-1, 1), "synergy": rng.uniform(0, 1), "meta": rng.uniform(-2, 2)}
            z = -0.4 + sum(peso_verdadero.get(k, 0.0) * v for k, v in parts.items())
            p = 1 / (1 + math.exp(-z))
            out.append({"cid": 1, "parts": parts, "w": rng.random() < p})
        return out

    def test_con_poca_muestra_no_sugiere_nada(self):
        import calibrar
        r = calibrar.fit(self.registro(120))
        self.assertFalse(r["ok"])
        self.assertIn("hacen falta", r["why"])
        self.assertIn("hacen falta", calibrar.report(r))

    def test_detecta_el_factor_que_predice_y_el_que_no(self):
        import calibrar
        r = calibrar.fit(self.registro(1500))
        self.assertTrue(r["ok"] and r["informative"])
        self.assertGreater(r["mult"]["mastery"], 1.0)   # la maestría predice las victorias
        self.assertLess(r["mult"]["meta"], r["mult"]["mastery"])   # el meta no aporta nada en este registro
        for v in r["mult"].values():
            self.assertTrue(calibrar.CLAMP[0] <= v <= calibrar.CLAMP[1])

    def test_sin_efecto_real_se_queda_cerca_de_uno(self):
        import calibrar
        r = calibrar.fit(self.registro(800, peso_verdadero={"mastery": 0.0}))
        if r["informative"]:
            for v in r["mult"].values():
                self.assertTrue(0.25 <= v <= 4.0)
        else:
            self.assertTrue(all(v == 1.0 for v in r["mult"].values()))

    def test_sin_senal_los_multiplicadores_no_se_inventan(self):
        import calibrar
        r = calibrar.fit(self.registro(600, peso_verdadero={"mastery": 0.0, "meta": 0.0}, semilla=3))
        if r["informative"]:
            self.assertTrue(any(not v for v in r["signal"].values()))   # lo que no se distingue del ruido se queda en 1,0
        else:
            self.assertTrue(all(v == 1.0 for v in r["mult"].values()))
        self.assertIn("Asociación, no causa", calibrar.report(calibrar.fit(self.registro(1500))))

    def test_resultados_iguales_o_sin_variacion_no_rompen(self):
        import calibrar
        todo_gana = [{"cid": 1, "parts": {"mastery": i % 3, "meta": 0.0}, "w": True} for i in range(400)]
        self.assertFalse(calibrar.fit(todo_gana)["ok"])
        plano = [{"cid": 1, "parts": {"mastery": 1.0}, "w": i % 2 == 0} for i in range(400)]
        r = calibrar.fit(plano)
        self.assertFalse(r["ok"])
        self.assertFalse(calibrar.fit([])["ok"])
        self.assertFalse(calibrar.fit([{"cid": 1, "w": True}] * 500)["ok"])   # sin desglose: no cuenta

    def test_no_toca_los_pesos_de_la_aplicacion(self):
        import calibrar
        antes = dict(nucleo.PRESETS["equilibrado"])
        calibrar.report(calibrar.fit(self.registro(400)))
        self.assertEqual(nucleo.PRESETS["equilibrado"], antes)


class ContraLosRivales(unittest.TestCase):
    """«Mejores contra tus rivales» pone a cada rival en la línea donde más se juega este parche (se perdió al mudar `META` a `asesor`)."""

    def test_usa_el_meta_para_la_linea_de_cada_rival(self):
        import types, ui_seleccion
        champs = {157: {"name": "A", "pos": ["MIDDLE", "TOP"]}, 23: {"name": "B", "pos": ["TOP", "MIDDLE"]}}
        yo = types.SimpleNamespace(ui=types.SimpleNamespace(champs=champs), LANE_OF=ui_seleccion.CounterPicks.LANE_OF)
        ctx = {"r": {"role": "TOP", "lane_opp": 0, "enemies": [157, 23]}}
        with mock.patch.dict(asesor.META, {"data": {"hay": 1}}),                 mock.patch.object(core.metamod, "lane_shares", lambda md, cid: {"MIDDLE": .8, "TOP": .2} if cid == 157 else {"TOP": .9}):
            filas = ui_seleccion.CounterPicks.targets(yo, ctx)
        self.assertEqual(filas, [(157, "middle", False), (23, "top", "cand")])


class DanioMedido(unittest.TestCase):
    """El tipo de daño sale de lo que cada campeón hace de media (assets/danio.json), no de la estadística adaptativa."""
    PAGINA = "<h3>Kayle Stats</h3><div>Physical Damage:</div><div>5,995</div><span>60 / 110</span><div>Magic Damage:</div><!--x--><div>16,492</div><div>True Damage:</div><div>446</div>"

    def test_lee_las_tres_cifras_o_ninguna(self):
        import danio
        self.assertEqual(danio.parse(self.PAGINA), [5995, 16492, 446])
        self.assertIsNone(danio.parse(self.PAGINA.replace("True Damage:", "Otra cosa:")))
        self.assertIsNone(danio.parse("<p>sin datos</p>"))

    def test_lo_medido_manda_y_lo_no_medido_se_queda(self):
        import danio
        champs = {10: {"dmg": "PHYSICAL_DAMAGE"}, 1: {"dmg": "PHYSICAL_DAMAGE"}, 2: {"dmg": "MAGIC_DAMAGE"}}
        with mock.patch.dict(danio._cache, {"d": {"champs": {"10": [5995, 16492, 446], "1": [5000, 5500, 0]}}}):
            danio.aplicar(champs)
        self.assertEqual([champs[i]["dmg"] for i in (10, 1, 2)], ["MAGIC_DAMAGE", "MIXED_DAMAGE", "MAGIC_DAMAGE"])
        self.assertEqual([asesor.lean({**champs[i], "info": {"attack": 9, "magic": 1}}) for i in (10, 1)], [-1.0, 0.0])

    def test_el_archivo_que_se_publica_cubre_a_los_campeones(self):
        import danio
        d = danio.load()
        self.assertGreaterEqual(len(d["champs"]), 160)
        self.assertTrue(d["patch"] and d["verificado"])
        self.assertEqual(danio.tipo(*d["champs"]["10"][:2]), "MAGIC_DAMAGE")   # Kayle, el caso que lo destapó
        self.assertEqual(danio.tipo(*d["champs"]["122"][:2]), "PHYSICAL_DAMAGE")   # Darius
        self.assertEqual(danio.tipo(*d["champs"]["99"][:2]), "MAGIC_DAMAGE")   # Lux

class MetaContraidoDeFormaMonotona(unittest.TestCase):
    def test_mas_partidas_nunca_pesan_menos(self):
        prev = 0
        for n in sorted(set(range(200, 40000, 97)) | {999, 1000, 4999, 5000, 19999, 20000}):
            w = n / (n + asesor.meta_k(n))
            self.assertGreaterEqual(w + 1e-12, prev, n)
            prev = max(prev, w)
        self.assertEqual(asesor.meta_k(100000), 400)

