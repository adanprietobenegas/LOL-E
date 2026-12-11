"""Análisis de la partida, patrones, mapa de muertes, análisis en segundo plano y consejos."""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import *  # noqa: F401,F403,E402
from base import setUpModule, tearDownModule  # noqa: F401,E402


class DondeMueres(unittest.TestCase):
    def test_zonas_del_mapa(self):
        import patrones
        self.assertEqual(patrones.zone(9800, 4400, 100), "río")        # foso del dragón; el centro de la línea central ya es «línea»
        self.assertEqual(patrones.zone(1000, 1000, 100), "base")
        self.assertEqual(patrones.zone(7400, 1200, 100), "línea")        # línea de abajo
        self.assertEqual(patrones.zone(11000, 6000, 100), "jungla rival")
        self.assertEqual(patrones.zone(4000, 6000, 100), "jungla propia")
        self.assertEqual(patrones.zone(11000, 6000, 200), "jungla propia")   # el equipo rojo lo ve al revés

    def partida(self, pos_x, n):
        mins = list(range(0, 21))
        pl = {"pid": 1, "team": 100, "role": "TOP", "pos": [[pos_x, 6000]] * 21}
        return {"queue": 420, "win": False, "me": 1, "team": 100, "minutes": mins, "players": {"1": pl},
                "kills": [{"t": 5 + i, "killer": 2, "victim": 1, "assists": []} for i in range(n)]}

    def test_mapa_y_frase(self):
        import patrones
        dm = patrones.death_map([self.partida(11000, 3) for _ in range(4)] + [self.partida(4000, 1)])
        self.assertEqual(dm, {"jungla rival": 12, "jungla propia": 1})
        self.assertIn("92 %", patrones.death_sentence(dm))
        self.assertIsNone(patrones.death_map([self.partida(11000, 3)]))                   # muy pocas muertes
        self.assertIsNone(patrones.death_sentence({"línea": 10, "jungla propia": 3}))      # morir en tu línea no es un patrón de posicionamiento


class MapaDeMuertes(unittest.TestCase):
    """«Dónde mueres» (`muertes.py`): punto exacto cuando se guardó, el del minuto si no, y todo girado a la vista del equipo azul."""

    def partida(self, team, kills, pos=None):
        pl = {"pid": 1, "team": team, "role": "TOP", "pos": [[7000, 7000]] * 41 if pos is None else pos}
        return {"queue": 420, "me": 1, "team": team, "minutes": list(range(41)), "players": {"1": pl}, "kills": kills}

    def test_punto_exacto_y_giro_del_equipo_rojo(self):
        import muertes
        azul = muertes.spots(self.partida(100, [{"t": 4.2, "victim": 1, "x": 3000, "y": 5000}]))
        rojo = muertes.spots(self.partida(200, [{"t": 4.2, "victim": 1, "x": 11800, "y": 9800}]))
        self.assertEqual((azul[0]["x"], azul[0]["y"], azul[0]["exact"]), (3000, 5000, True))
        self.assertEqual((rojo[0]["x"], rojo[0]["y"]), (muertes.MAP - 9800, muertes.MAP - 11800))   # visto desde el lado azul, reflejado sobre la diagonal del río
        self.assertEqual(rojo[0]["zone"], "jungla propia")   # arriba a la derecha es el territorio del equipo rojo

    def test_sin_punto_se_usa_el_minuto_y_se_dice(self):
        import muertes
        d = muertes.spots(self.partida(100, [{"t": 5.1, "victim": 1}], pos=[[11000, 6000]] * 41))
        self.assertEqual((d[0]["exact"], d[0]["zone"]), (False, "jungla rival"))
        self.assertEqual(muertes.spots(self.partida(100, [{"t": 5.1, "victim": 1}], pos=[])), [])    # sin nada con qué situarla, no se inventa
        self.assertEqual(muertes.spots(self.partida(100, [{"t": 5, "victim": 2, "x": 1, "y": 1}])), [])   # la muerte no es tuya

    def test_otras_colas_no_cuentan(self):
        import muertes
        a = self.partida(100, [{"t": 3, "victim": 1, "x": 3000, "y": 3000}])
        a["queue"] = 450   # ARAM
        self.assertEqual(muertes.spots(a), [])

    def test_frases_solo_con_muestra(self):
        import muertes
        ks = [{"t": 3 + i, "victim": 1, "x": 11000, "y": 6000} for i in range(3)]
        deaths = muertes.collect([self.partida(100, ks) for _ in range(4)])
        txt = " ".join(t for t, _c in muertes.lines(deaths))
        self.assertIn("12 de 12", txt)                                            # con menos de 20 muertes, cuentas y no porcentajes
        self.assertIn("jungla rival", txt)
        self.assertIn("río o en la jungla rival", txt)                            # un superior que muere en la jungla rival sí recibe el aviso
        self.assertEqual(muertes.lines(muertes.collect([self.partida(100, ks * 4)])), [])    # 12 muertes de una sola partida no son una muestra
        self.assertEqual(muertes.lines(deaths[:5]), [])                           # con 5 muertes, ni una palabra
        self.assertIsNone(muertes.summary(deaths, "tardía"))                       # ninguna después del 25
        self.assertEqual(muertes.phase_of(14.9), "temprana")
        self.assertEqual((muertes.phase_of(15), muertes.phase_of(25), muertes.phase_of(40)), ("media", "tardía", "tardía"))

    def test_las_lineas_no_se_confunden_con_el_rio(self):
        import patrones
        for x, y in ((12000, 1200), (13300, 1500), (1500, 13300), (7400, 7400)):    # esquinas de las líneas laterales y centro de la central: antes salían «río»
            self.assertEqual(patrones.zone(x, y, 100), "línea", (x, y))
        self.assertEqual(patrones.zone(9800, 4400, 100), "río")                    # el foso del dragón sí es río
        self.assertEqual(patrones.zone(5000, 10400, 100), "río")                   # y el del Barón
        self.assertEqual(patrones.zone(400, 400, 100), "base")
        self.assertEqual(patrones.zone(14400, 14400, 200), "base")

    def test_el_jungla_y_el_apoyo_no_reciben_el_aviso_de_rio(self):
        import muertes
        ks = [{"t": 3 + i, "victim": 1, "x": 11000, "y": 6000} for i in range(3)]
        for rol, esperado in (("JUNGLE", False), ("SUPPORT", False), ("MIDDLE", True)):
            partidas = []
            for _ in range(4):
                a = self.partida(100, ks)
                a["players"]["1"]["role"] = rol
                partidas.append(a)
            txt = " ".join(t for t, _c in muertes.lines(muertes.collect(partidas)))
            self.assertEqual("río o en la jungla rival" in txt, esperado, rol)

    def test_el_equipo_rojo_conserva_su_linea(self):
        import muertes
        # superior del equipo rojo (arriba, hacia la derecha) y superior del azul (a la izquierda, hacia arriba) deben verse en el mismo sitio
        azul = muertes.spots(self.partida(100, [{"t": 4, "victim": 1, "x": 1200, "y": 9000}]))[0]
        rojo = muertes.spots(self.partida(200, [{"t": 4, "victim": 1, "x": 9000 - 0, "y": 13600}]))[0]
        self.assertEqual((azul["zone"], rojo["zone"]), ("línea", "línea"))
        self.assertLess(rojo["x"], 3000)       # x pequeña = la banda izquierda: la línea superior

    def test_el_analisis_guarda_la_posicion_de_cada_muerte(self):
        import analysis
        detail = {"gameId": 1, "participants": [{"participantId": 1, "teamId": 100, "championId": 1, "stats": {"win": True}, "timeline": {}}],
                  "participantIdentities": [{"participantId": 1, "player": {"puuid": "p"}}], "queueId": 420, "gameDuration": 900}
        tl = {"frames": [{"timestamp": 0, "participantFrames": {"1": {}}, "events": [
            {"type": "CHAMPION_KILL", "timestamp": 61000, "killerId": 2, "victimId": 1, "position": {"x": 3100, "y": 4200}},
            {"type": "CHAMPION_KILL", "timestamp": 90000, "killerId": 2, "victimId": 1}]}]}
        a = analysis.compute(detail, tl, 1)
        self.assertEqual([(k.get("x"), k.get("y")) for k in a["kills"]], [(3100, 4200), (None, None)])


class PatronesRepetidos(unittest.TestCase):
    def partida(self, win, muertes_pronto, cs_dif=0, oro_dif=0):
        mins = list(range(0, 21))
        pl = lambda pid, team, cs, gold: {"pid": pid, "team": team, "role": "MIDDLE", "k": 0, "d": 0, "a": 0, "dmg": 1, "gold": 1, "cs": 1, "lvl": 1,
                                         "cs_s": [cs * m / 20 for m in mins], "gold_s": [gold * m / 20 for m in mins],
                                         "xp_s": [0] * 21, "lvl_s": [1] * 21}
        return {"queue": 420, "win": win, "me": 1, "team": 100, "minutes": mins,
                "players": {"1": pl(1, 100, 200 + cs_dif * 2, 10000 + oro_dif * 20 / 15 * 0 + oro_dif * 4 / 3), "2": pl(2, 200, 200, 10000)},
                "kills": [{"t": 3 + i, "killer": 2, "victim": 1, "assists": []} for i in range(muertes_pronto)]}

    def test_patron_en_derrotas(self):
        import patrones
        g = [self.partida(False, 2) for _ in range(5)] + [self.partida(True, 0) for _ in range(4)] + [self.partida(False, 0)]
        p = patrones.find(g)
        self.assertEqual(p["clave"], "muertes_pronto")
        self.assertEqual((p["derrotas"], p["victorias"]), ((5, 6), (0, 4)))
        self.assertIn("5 de 6", patrones.sentence(p))

    def test_sin_muestra_o_sin_diferencia_no_dice_nada(self):
        import patrones
        self.assertIsNone(patrones.find([self.partida(False, 2) for _ in range(5)]))                              # solo 5 partidas
        mix = [self.partida(w, 2) for w in (False, True) * 5]
        self.assertIsNone(patrones.find(mix))                                                                      # igual en victorias que en derrotas
        self.assertIsNone(patrones.sentence(None))

    def test_objetivo_sale_del_patron(self):
        import patrones
        g = [self.partida(False, 2) for _ in range(5)] + [self.partida(True, 0) for _ in range(4)] + [self.partida(False, 0)]
        self.assertIn("minuto 15", patrones.goal(patrones.find(g)))
        self.assertIsNone(patrones.goal(None))

    def test_resultado_del_objetivo(self):
        import patrones
        p = {"clave": "muertes_pronto"}
        ok, txt = patrones.result(self.partida(True, 1), p)
        self.assertTrue(ok)
        self.assertTrue(txt.startswith("Objetivo cumplido"))
        self.assertFalse(patrones.result(self.partida(False, 3), p)[0])
        self.assertIn("Moriste 3 veces antes del 15", patrones.result(self.partida(False, 3), p)[1])         # y dice cuántas, para no tener que adivinarlo
        self.assertIn("Moriste 1 vez antes del 15", patrones.result(self.partida(True, 1), p)[1])
        self.assertIn("No moriste antes del 15", patrones.result(self.partida(True, 0), p)[1])
        self.assertIsNone(patrones.result(self.partida(True, 0), None))
        self.assertIsNone(patrones.result(dict(self.partida(True, 0), queue=450), p))

    def test_ignora_colas_sin_linea(self):
        import patrones
        g = [dict(self.partida(False, 2), queue=450) for _ in range(10)]
        self.assertIsNone(patrones.find(g))


class RevisionDeLasMejoras(unittest.TestCase):
    """Fallos que encontró la revisión previa a publicar."""
    def test_colas_de_la_grieta(self):
        import duo, rivals, lol_advisor as core
        import asesor
        import cliente_lcu
        import nucleo
        self.assertEqual(duo.SR, asesor.SR_QUEUES)
        self.assertEqual(rivals.SR, asesor.SR_QUEUES)

    def test_sin_companeros_guardados_no_cuenta_como_sin_el(self):
        import duo, history
        history.ACCOUNT = ""
        with tempfile.TemporaryDirectory() as tmp:
            games = {str(i): {"c": 1, "w": True, "q": 420, "p": ["d"], "a": [2]} for i in range(3)}
            games.update({str(10 + i): {"c": 1, "w": True, "q": 420} for i in range(9)})
            with open(history.gpath(tmp), "w", encoding="utf-8") as f:
                json.dump(games, f)
            self.assertIsNone(duo.stats(tmp, "d")["alone"])

    def test_error_de_runas_visible(self):
        from ui_build import rune_note
        self.assertEqual(rune_note([1], {"state": "done", "ok": False, "msg": "sin hueco"}, [2]), ("sin hueco", True))

    def test_lo_enviado_se_apunta_desde_el_envio(self):
        import runesend, threading
        hecho, res = threading.Event(), {}
        with mock.patch.object(runesend, "send", lambda *a: (True, "ok")):
            runesend.send_async({}, "x", {}, {}, res, sent=hecho.set)
            self.assertTrue(hecho.wait(2))

    def test_contra_solo_con_rival_de_linea(self):
        import ui_analysis
        with mock.patch("analysis.default_opp", lambda a: 6):
            self.assertEqual(ui_analysis.lane_rival({"queue": 420}, 6), 6)
            self.assertIsNone(ui_analysis.lane_rival({"queue": 420}, 7))
            self.assertIsNone(ui_analysis.lane_rival({"queue": 1700}, 6))
        with mock.patch("analysis.default_opp", lambda a: None):
            self.assertIsNone(ui_analysis.lane_rival({"queue": 420}, 6))

    def test_una_partida_que_falla_dos_veces_se_aparta(self):
        import backfill
        backfill.reset()
        backfill.set_idle(True)

        def load(*a, **k):
            raise ConnectionError("x")
        with mock.patch("backfill.pending", lambda c: [g for g in ["1"] if g not in backfill._gone]), mock.patch("analysis.load", load):
            backfill.run(None, "p", "x", lambda t: None, lambda s: True)
            self.assertNotIn("1", backfill._gone)
            backfill.run(None, "p", "x", lambda t: None, lambda s: True)
            self.assertIn("1", backfill._gone)
        backfill.reset()
        self.assertEqual(backfill._gone, set())
        backfill.set_idle(False)


class ResumenDeFinDePartida(unittest.TestCase):
    ADV = [{"title": "Ganaste el inicio", "tone": "good"}, {"title": "Objetivos épicos", "tone": "good"}, {"title": "Muertes caras", "tone": "bad", "detail": "Espera a tu equipo."},
           {"title": "Poca visión", "tone": "bad"}]

    def test_tres_filas(self):
        from ui_analysis import summary_rows
        rows = summary_rows({}, self.ADV, (True, "Objetivo cumplido: x."), "Tu objetivo: x.")
        self.assertEqual([(r[0], r[1]) for r in rows], [("LO MEJOR", "Ganaste el inicio · Objetivos épicos"), ("A MEJORAR", "Muertes caras"),
                                                        ("PARA LA SIGUIENTE", "Objetivo cumplido: x.")])
        self.assertEqual(summary_rows({}, [], None, "Tu objetivo: x."), [("PARA LA SIGUIENTE", "Tu objetivo: x.", "acc")])
        self.assertEqual(summary_rows({}, None, None, None), [])

    def test_columnas_de_la_ventana_ancha(self):
        from ui_analysis import summary_columns
        cols = summary_columns(self.ADV, (True, "Objetivo cumplido: llega al minuto 10."), "Tu objetivo: x.")
        self.assertEqual([c[:3] for c in cols], [("TU OBJETIVO", "Cumplido", "Llega al minuto 10."), ("A MEJORAR", "Muertes caras", "Espera a tu equipo.")])
        cols = summary_columns(self.ADV, None, "Tu objetivo: no mueras.")
        self.assertEqual(cols[0][:3], ("PARA LA SIGUIENTE", "Tu objetivo", "No mueras."))
        self.assertEqual([c[0] for c in summary_columns(self.ADV, None, None)], ["A MEJORAR", "LO MEJOR"])   # sin objetivo entra lo mejor
        self.assertEqual(summary_columns([], None, None), [])

    def test_la_vision_muy_baja_se_dice_en_a_mejorar(self):
        from ui_analysis import low_vision_note, summary_columns
        self.assertEqual(low_vision_note({"vpm": (0.4, 1.4)}), "Además, tu visión fue de 0,4 por minuto, menos de la mitad de tu media (1,4).")
        self.assertEqual(low_vision_note({"vpm": (0.9, 1.4)}), "")            # baja, pero no la mitad
        self.assertEqual(low_vision_note({"vpm": None}), "")
        self.assertEqual(low_vision_note(None), "")
        cols = summary_columns(self.ADV, None, None, extra="Además, tu visión fue de 0,4.")
        self.assertTrue(cols[0][2].endswith("Además, tu visión fue de 0,4."))

    def test_solo_en_la_partida_mas_reciente(self):
        from ui_analysis import AnalysisView
        gv = type("G", (), {"games": [{"id": "5"}, {"id": "4"}], "gid": "5"})()
        v = AnalysisView(None, None, gv)
        self.assertTrue(v.wants_summary())
        v.full.add("5")
        self.assertFalse(v.wants_summary())
        gv.gid = "4"
        self.assertFalse(v.wants_summary())


class AnalisisEnSegundoPlano(unittest.TestCase):
    def preparar(self, tmp):
        import history
        games = {str(i): {"id": str(i), "t": 1000 + i, "q": q, "c": 1, "w": True, "r": "TOP", "rm": rm}
                 for i, q, rm in ((1, 420, False), (2, 450, False), (3, 420, True), (4, 440, False), (5, 400, False))}
        with open(history.hpath(tmp), "w", encoding="utf-8") as f:
            json.dump(games, f)
        os.makedirs(os.path.join(tmp, "analysis"))
        open(os.path.join(tmp, "analysis", "5.json"), "w").write("{}")

    def test_pendientes_y_parada(self):
        import backfill
        with tempfile.TemporaryDirectory() as tmp:
            self.preparar(tmp)
            backfill._gone.clear()
            self.assertEqual(backfill.pending(tmp), ["4", "1"])   # sin ARAM, sin remake y sin las ya analizadas, la más reciente primero
            pedidas, dicho = [], []

            def load(lcu, gid, puuid, cache, refresh=False):
                pedidas.append(gid)
                if gid == 4:
                    return None            # el cliente ya no la guarda
                open(os.path.join(cache, "analysis", f"{gid}.json"), "w").write("{}")
                return {"ok": 1}
            with mock.patch("analysis.load", load):
                backfill.set_idle(False)
                self.assertEqual(backfill.run(None, "p", tmp, dicho.append, lambda s: True), 0)   # en cola o partida no se pide nada
                self.assertEqual(pedidas, [])
                self.assertFalse(backfill.start(None, "p", tmp))
                backfill.set_idle(True)
                self.assertEqual(backfill.run(None, "p", tmp, dicho.append, lambda s: False), 0)   # entra en cola tras la primera: se para
                self.assertEqual(pedidas, [4])
                self.assertEqual(backfill.run(None, "p", tmp, dicho.append, lambda s: True), 1)
                self.assertEqual(pedidas, [4, 1])   # la que el cliente no guarda no se vuelve a pedir
                self.assertEqual(backfill.pending(tmp), [])
                self.assertIn("1 partida (", dicho[-1])
            backfill.set_idle(False)
            backfill._gone.clear()


class RehacerAnalisis(unittest.TestCase):
    """Los análisis guardados antes de que se guardara el punto de cada muerte se rehacen en segundo plano, sin perder el guardado si el cliente ya no tiene la partida."""

    def guardar(self, tmp, gid, kills, **extra):
        os.makedirs(os.path.join(tmp, "analysis"), exist_ok=True)
        a = {"v": 5, "gid": gid, "me": 1, "team": 100, "sure": True, "owner": "p", "queue": 420, "kills": kills, "players": {"1": {"pid": 1, "team": 100}}, **extra}
        with open(os.path.join(tmp, "analysis", f"{gid}.json"), "w", encoding="utf-8") as f:
            json.dump(a, f)

    def test_se_reconoce_el_que_no_trae_el_punto(self):
        import analysis
        self.assertFalse(analysis.has_death_points({"me": 1, "kills": [{"victim": 1, "t": 3}]}))
        self.assertTrue(analysis.has_death_points({"me": 1, "kills": [{"victim": 1, "t": 3, "x": 5, "y": 6}]}))
        self.assertTrue(analysis.has_death_points({"me": 1, "kills": [{"victim": 2, "t": 3}]}))     # la muerte no es tuya
        self.assertTrue(analysis.has_death_points({"me": 1, "kills": []}))                          # sin muertes no hay nada que rehacer

    def test_stale_lista_solo_lo_que_hace_falta(self):
        import backfill, history
        with tempfile.TemporaryDirectory() as tmp:
            games = {str(i): {"id": str(i), "q": 420, "t": 1000 + i, "c": 1, "w": True} for i in (1, 2, 3, 4)}
            with open(history.hpath(tmp), "w", encoding="utf-8") as f:
                json.dump(games, f)
            self.guardar(tmp, 1, [{"victim": 1, "t": 3}])                                 # sin punto: se rehace
            self.guardar(tmp, 2, [{"victim": 1, "t": 3, "x": 1, "y": 2}])                 # ya lo trae
            self.guardar(tmp, 3, [{"victim": 1, "t": 3}], pos_tried=3)                    # ya se intentó tres veces y el cliente no la tiene
            backfill._gone.clear()
            self.assertEqual(backfill.stale(tmp), ["1"])
            self.assertEqual(backfill.pending(tmp), ["4"])                                # la 4 no tiene análisis: es nueva, no rehecha

    def test_rehacer_conserva_el_guardado_si_el_cliente_ya_no_la_tiene(self):
        import analysis
        with tempfile.TemporaryDirectory() as tmp:
            self.guardar(tmp, 7, [{"victim": 1, "t": 3}])

            class Cliente:
                def get(self, path, timeout=0):
                    return None            # el cliente ya no guarda ni el detalle ni la línea de tiempo
            a = analysis.load(Cliente(), 7, "p", tmp, refresh=True)
            self.assertEqual(a["kills"], [{"victim": 1, "t": 3}])                      # nada se pierde
            guardado = json.load(open(os.path.join(tmp, "analysis", "7.json"), encoding="utf-8"))
            self.assertEqual(guardado.get("pos_tried"), 1)                              # se anota el intento; al tercero se deja de pedir (un fallo pasajero no la condena)

    def test_rehacer_trae_los_puntos(self):
        import analysis
        with tempfile.TemporaryDirectory() as tmp:
            self.guardar(tmp, 8, [{"victim": 1, "t": 1.0}])
            detail = {"gameId": 8, "gameDuration": 900, "queueId": 420,
                      "participants": [{"participantId": 1, "teamId": 100, "championId": 1, "stats": {"win": True}, "timeline": {}}],
                      "participantIdentities": [{"participantId": 1, "player": {"puuid": "p"}}]}
            tl = {"frames": [{"timestamp": 0, "participantFrames": {"1": {}}, "events": [
                {"type": "CHAMPION_KILL", "timestamp": 61000, "killerId": 2, "victimId": 1, "position": {"x": 3100, "y": 4200}}]}]}

            class Cliente:
                def get(self, path, timeout=0):
                    return detail if "/games/" in path else tl
            a = analysis.load(Cliente(), 8, "p", tmp, refresh=True)
            self.assertEqual((a["kills"][0]["x"], a["kills"][0]["y"]), (3100, 4200))
            self.assertTrue(a["sure"] and a["owner"] == "p" and a["me"] == 1)
            self.assertTrue(analysis.has_death_points(json.load(open(os.path.join(tmp, "analysis", "8.json"), encoding="utf-8"))))


class TuPartidaFrenteATuMedia(unittest.TestCase):
    @staticmethod
    def g(i, c, k, de, a, cs=150, d=1800, q=420, w=True, **extra):
        return {"id": str(i), "c": c, "q": q, "k": k, "de": de, "a": a, "cs": cs, "d": d, "w": w, **extra}

    def test_con_ese_campeon_si_hay_partidas_suficientes(self):
        import analysis
        hoy = self.g(100, 147, 1, 6, 14, cs=30, d=1700)                                     # Seraphine, 15/6 de KDA 2,5
        previas = [self.g(i, 147, 2, 4, 6, cs=24, d=1800) for i in range(1, 5)] + [self.g(50, 86, 9, 1, 1, cs=300)]
        r = analysis.vs_average(hoy, previas + [hoy])
        self.assertEqual((r["scope"], r["n"], r["wins"]), ("champ", 4, (4, 4)))              # solo las 4 de Seraphine; la de Garen no cuenta
        self.assertAlmostEqual(r["kda"][0], 15 / 6)
        self.assertAlmostEqual(r["kda"][1], (4 * 8) / 16)                                    # (suma de K+A) / suma de muertes, no media de cocientes
        self.assertAlmostEqual(r["cspm"][0], 30 / (1700 / 60))
        lineas = analysis.average_lines(r, "Seraphine")
        self.assertEqual(lineas[0], ("KDA 2,5 frente a tu media de 2,0 con Seraphine (4 partidas).", "good"))    # +25 %
        self.assertEqual(lineas[1][1], "dim" if abs(r["cspm"][0] / r["cspm"][1] - 1) < .25 else lineas[1][1])

    def test_de_apoyo_no_se_compara_el_farmeo(self):
        import analysis
        hoy = self.g(100, 147, 1, 6, 14, cs=30, r="SUPPORT")
        r = analysis.vs_average(hoy, [self.g(i, 147, 2, 4, 6, cs=24, r="SUPPORT") for i in range(1, 5)])
        self.assertIsNone(r["cspm"])
        self.assertFalse(any("Farmeo" in text for text, _ in analysis.average_lines(r, "Seraphine")))

    def test_sin_partidas_con_ese_campeon_se_compara_con_el_modo(self):
        import analysis
        hoy = self.g(100, 147, 8, 2, 8)
        previas = [self.g(i, 86, 2, 4, 6) for i in range(1, 6)] + [self.g(20, 86, 9, 1, 1, q=450)]    # una de ARAM: otro modo
        r = analysis.vs_average(hoy, previas)
        self.assertEqual((r["scope"], r["n"]), ("mode", 5))
        self.assertIn("en este modo (5 partidas)", analysis.average_lines(r, "Seraphine")[0][0])

    def test_no_se_compara_sin_datos_o_con_registros_antiguos(self):
        import analysis
        hoy = self.g(100, 147, 8, 2, 8)
        self.assertIsNone(analysis.vs_average(hoy, [hoy]))                                   # nada con qué comparar
        self.assertIsNone(analysis.vs_average(hoy, [hoy, self.g(1, 86, 1, 1, 1), self.g(2, 86, 1, 1, 1)]))   # solo 2: poco
        self.assertIsNone(analysis.vs_average({"id": "1", "c": 1, "q": 420, "k": None}, []))   # un registro antiguo sin K/D/A
        self.assertEqual(analysis.average_lines(None, "X"), [])
        legacy = [{"id": str(i), "c": 147, "q": 420, "k": None} for i in range(9)]            # partidas guardadas sin K/D/A: no cuentan
        self.assertIsNone(analysis.vs_average(hoy, legacy))

    def test_dano_y_vision_por_minuto(self):
        import analysis
        hoy = self.g(100, 147, 8, 2, 8, d=1800, dm=30000, v=60)                              # 1000 de daño y 2 de visión por minuto
        previas = [self.g(i, 147, 2, 4, 6, d=1800, dm=18000, v=30) for i in range(1, 5)]    # 600 y 1
        r = analysis.vs_average(hoy, previas)
        self.assertAlmostEqual(r["dpm"][0], 1000); self.assertAlmostEqual(r["dpm"][1], 600)
        self.assertAlmostEqual(r["vpm"][0], 2); self.assertAlmostEqual(r["vpm"][1], 1)
        lineas = dict((t.split()[0], tono) for t, tono in analysis.average_lines(r, "Seraphine"))
        self.assertEqual((lineas["Daño"], lineas["Visión"]), ("good", "good"))
        self.assertIn("Daño a campeones 1000 por minuto frente a 600.", [t for t, _ in analysis.average_lines(r, "X")])
        arena = analysis.vs_average(self.g(100, 147, 8, 2, 8, q=1700, dm=30000, v=60), [self.g(i, 147, 2, 4, 6, q=1700, dm=18000, v=30) for i in range(1, 5)])
        self.assertIsNone(arena["vpm"])                                                      # la visión no se compara en Arena ni ARAM
        self.assertIsNotNone(arena["dpm"])
        self.assertIsNone(analysis.vs_average(self.g(100, 147, 8, 2, 8), previas)["dpm"])    # sin daño guardado en la partida: no se inventa

    def test_aram_no_compara_el_farmeo(self):
        import analysis
        hoy = self.g(100, 147, 8, 2, 8, q=450)
        r = analysis.vs_average(hoy, [self.g(i, 147, 2, 4, 6, q=450) for i in range(1, 5)])
        self.assertIsNone(r["cspm"])
        self.assertEqual(len(analysis.average_lines(r, "Seraphine")), 1)


class ApoyoPorSuObjetoDeMision(unittest.TestCase):
    """Un apoyo que farmea más que su tirador se confundía con el tirador (y recibía consejos de súbditos): manda el objeto de misión."""

    def test_el_apoyo_es_quien_lleva_el_objeto_de_mision(self):
        import analysis

        def part(pid, cs, item=0):
            return {"participantId": pid, "teamId": 100, "spell1Id": 4, "spell2Id": 7, "timeline": {"role": "NONE", "lane": "BOTTOM"},
                    "stats": {"totalMinionsKilled": cs, "neutralMinionsKilled": 0, "item0": item}}
        smite = {"participantId": 1, "teamId": 100, "spell1Id": 11, "spell2Id": 4, "timeline": {}, "stats": {"neutralMinionsKilled": 90, "item0": 0}}
        parts = [smite, part(2, 150), part(3, 160), part(4, 120), part(5, 60, 3869)]   # el 5 (poco farmeo pero con la misión) es el apoyo
        frames = []
        for _ in range(12):
            pos = {2: (1500, 12000), 3: (7400, 7400), 4: (13000, 2000), 5: (13000, 2000)}
            frames.append({"participantFrames": {str(k): {"position": {"x": v[0], "y": v[1]}} for k, v in pos.items()}})
        parts[3]["stats"]["totalMinionsKilled"] = 40   # con la regla antigua (menos súbditos) el 4 saldría de apoyo
        roles = analysis.infer_roles(parts, frames)
        self.assertEqual(roles[5], "SUPPORT")
        self.assertEqual(roles[4], "BOTTOM")

    def test_las_larvas_pesan_como_un_grupo(self):
        import analysis
        w = analysis.objective_weight
        tres_larvas = sum(w({"type": "HORDE"}) for _ in range(3))
        self.assertAlmostEqual(tres_larvas, 1.0)                                          # tres larvas = un objetivo, no tres
        self.assertGreater(w({"type": "BARON_NASHOR"}), w({"type": "DRAGON"}))            # el Barón pesa más que un dragón
        self.assertGreater(w({"type": "DRAGON"}) * 2 + w({"type": "BARON_NASHOR"}), tres_larvas)   # Barón y dos dragones no empatan con unas larvas

    def test_un_analisis_guardado_con_la_regla_antigua_se_corrige(self):
        import analysis
        a = {"players": {"4": {"team": 100, "role": "SUPPORT", "items": [1055, 0]}, "5": {"team": 100, "role": "BOTTOM", "items": [3869, 3020]},
                         "6": {"team": 200, "role": "BOTTOM", "items": [1055]}, "7": {"team": 200, "role": "SUPPORT", "items": [3865]}}}
        analysis.fix_support(a)
        self.assertEqual((a["players"]["4"]["role"], a["players"]["5"]["role"]), ("BOTTOM", "SUPPORT"))
        self.assertEqual((a["players"]["6"]["role"], a["players"]["7"]["role"]), ("BOTTOM", "SUPPORT"))   # ya estaba bien: no cambia
        self.assertEqual(analysis.fix_support({})["players" if False else "x"] if False else analysis.fix_support({}), {})


class OroSinGastar(unittest.TestCase):
    def mk(self, cg, role="MIDDLE", deaths=()):
        n = len(cg)
        p = {"pid": 1, "team": 100, "role": role, "champ": 1, "k": 1, "d": len(deaths), "a": 1, "dmg": 9000, "taken": 9000, "gold": 9000, "cs": 150, "jcs": 0, "vision": 20,
             "gold_s": [500 * i for i in range(n)], "xp_s": [0] * n, "cs_s": [0] * n, "lvl_s": [0] * n, "cg_s": cg, "items": [0] * 7, "win": True}
        q = dict(p, pid=2, team=200, role=role)
        return {"v": 5, "me": 1, "team": 100, "win": True, "queue": 420, "dur": 1500, "minutes": [float(i) for i in range(n)], "players": {"1": p, "2": q},
                "kills": [{"t": t, "killer": 2, "victim": 1, "assists": []} for t in deaths], "objectives": [], "towers": []}

    def titles(self, a):
        import analysis
        return [x["title"] for x in analysis.advice(a, 2, {})]

    def test_minutos_con_oro_sin_gastar(self):
        t = self.titles(self.mk([0, 0, 0, 0, 0, 1400, 1500, 1350, 1600, 200, 100]))
        self.assertTrue(any("sin gastar" in x for x in t))
        self.assertFalse(any("sin gastar" in x for x in self.titles(self.mk([0] * 11))))
        self.assertFalse(any("sin gastar" in x for x in self.titles(self.mk([1500] * 11, role="SUPPORT"))))

    def test_muertes_con_oro_encima(self):
        t = self.titles(self.mk([0, 0, 0, 0, 0, 1100, 200, 1200, 100, 0, 0], deaths=(5.5, 7.5)))
        self.assertTrue(any("1.000 de oro encima" in x for x in t))

    def test_partida_antigua_sin_dato_no_falla(self):
        a = self.mk([0] * 11)
        for p in a["players"].values():
            del p["cg_s"]
        self.assertFalse(any("sin gastar" in x for x in self.titles(a)))


class AciertosDeEstilo(unittest.TestCase):
    def test_a_tu_favor_y_campeon_de_confianza(self):
        import form
        t = {"rows": [{"tone": "good", "label": "Visión por minuto", "change": 0.2}, {"tone": "bad", "label": "Muertes por partida", "change": 0.3},
                      {"tone": "good", "label": "Daño por minuto", "change": 0.4}]}
        self.assertEqual(form.strengths(t), "A tu favor: daño por minuto (▲ 40 %), visión por minuto (▲ 20 %).")
        self.assertEqual(form.strengths({"rows": [{"tone": "bad", "label": "x", "change": 0.2}]}), "")
        g = lambda c, w: {"q": 420, "c": c, "d": 1800, "w": w, "k": 1}
        juegos = [g(1, True)] * 14 + [g(1, False)] * 1 + [g(2, True)] * 6 + [g(2, False)] * 14
        self.assertEqual(form.champion_strength(juegos)[0], 1)
        self.assertIsNone(form.champion_strength([g(1, True)] * 6 + [g(2, False)] * 20))         # pocas partidas con el campeón
        self.assertIsNone(form.champion_strength([g(1, True)] * 6 + [g(1, False)] * 4 + [g(2, True)] * 5 + [g(2, False)] * 5))   # diferencia dentro del azar


class AciertosDeLaPartida(OroSinGastar):
    def adv(self, a):
        return self.titles(a)

    def test_sin_morir_antes_del_15(self):
        a = self.mk([0] * 25, deaths=(18.0,))
        a["dur"] = 1500
        self.assertIn("Sin morir antes del minuto 15", self.adv(a))
        a2 = self.mk([0] * 25, deaths=(8.0,))
        a2["dur"] = 1500
        self.assertNotIn("Sin morir antes del minuto 15", self.adv(a2))
        a3 = self.mk([0] * 25, deaths=(18.0,))
        a3["dur"] = 900                                     # partida corta
        self.assertNotIn("Sin morir antes del minuto 15", self.adv(a3))

    def test_remontada_y_ventaja_perdida_dependen_del_resultado(self):
        """«Remontada» solo si se ganó: en una derrota que se recortó es «Casi la remontáis»; y una ventaja que se estrecha en una victoria no es «Perdisteis…»."""
        def con(win, mio):
            a = self.mk([0] * 25)
            a["dur"] = 1500
            a["win"] = win
            a["players"]["1"]["gold_s"] = mio
            return self.adv(a)
        mio_remonta = [500 * i - (3000 if 8 <= i <= 12 else 0) for i in range(25)]   # -3.000 hacia el minuto 10 y de nuevo igualados
        self.assertIn("Remontada", con(True, mio_remonta))
        t = con(False, mio_remonta)
        self.assertNotIn("Remontada", t)
        self.assertIn("Casi la remontáis", t)
        mio_pierde = [500 * i + (3000 if i <= 12 else 0) for i in range(25)]         # +3.000 y se iguala
        self.assertIn("Perdisteis una ventaja", con(False, mio_pierde))
        t = con(True, mio_pierde)
        self.assertNotIn("Perdisteis una ventaja", t)
        self.assertIn("La ventaja se estrechó", t)

    def test_gastaste_el_oro_a_tiempo(self):
        a = self.mk([200] * 25)
        a["dur"] = 1500
        self.assertIn("Gastaste el oro a tiempo", self.adv(a))
        b = self.mk([200] * 5 + [1500] * 20)
        b["dur"] = 1500
        self.assertNotIn("Gastaste el oro a tiempo", self.adv(b))

    def test_ganks_tempranos_de_jungla(self):
        a = self.mk([0] * 25, role="JUNGLE")
        a["dur"] = 1500
        a["players"]["3"] = dict(a["players"]["2"], pid=3, team=100, role="MIDDLE")
        a["kills"] = [{"t": 5.0, "killer": 3, "victim": 2, "assists": [1]}, {"t": 7.0, "killer": 1, "victim": 2, "assists": []}]
        self.assertIn("Ganks tempranos que funcionaron", self.adv(a))
        a["kills"] = [{"t": 5.0, "killer": 3, "victim": 2, "assists": [1]}]
        self.assertNotIn("Ganks tempranos que funcionaron", self.adv(a))

    def test_experiencia_recuperacion_y_dano(self):
        a = self.mk([0] * 25)
        a["dur"] = 1500
        a["players"]["1"]["xp_s"] = [0] * 10 + [1000] * 15
        a["players"]["1"]["gold_s"] = [0] * 25
        a["players"]["2"]["gold_s"] = [0] * 25
        self.assertIn("Ventaja de experiencia en el minuto 10", self.adv(a))
        b = self.mk([0] * 25)
        b["dur"] = 1500
        b["players"]["1"]["gold_s"] = [-1000 if i < 12 else 500 for i in range(25)]
        b["players"]["2"]["gold_s"] = [0] * 25   # el rival (pid 2) tiene 0: -1000 en el 10, +500 en el 20
        self.assertIn("Recuperaste tu línea", self.adv(b))
        c = self.mk([0] * 25)
        c["dur"] = 1500
        c["players"]["1"].update(dmg=30000, gold=9000)
        for pid in ("3", "4", "5"):
            c["players"][pid] = dict(c["players"]["1"], pid=int(pid), dmg=10000, gold=9000, role="TOP")
        self.assertIn("Mucho daño para tu oro", self.adv(c))

    def test_puntos_fuertes_de_estilo(self):
        import patrones
        base = OroSinGastar().mk([0] * 15)
        def game(gold_me):
            a = __import__("copy").deepcopy(base)
            a["players"]["1"]["gold_s"] = [gold_me] * 15
            for p in a["players"].values():
                p["lvl"] = 10
            a["players"]["2"]["gold_s"] = [0] * 15
            return a
        buenas = [game(800) for _ in range(10)]
        self.assertTrue(any("inicios" in x for x in patrones.strengths(buenas)))
        self.assertTrue(any("Rara vez mueres" in x for x in patrones.strengths(buenas)))
        self.assertEqual(patrones.strengths(buenas[:9]), [])                            # poca muestra
        self.assertFalse(any("inicios" in x for x in patrones.strengths([game(0) for _ in range(10)])))

    def test_la_mejor_vision(self):
        a = self.mk([0] * 25)
        a["dur"] = 1500
        a["players"]["1"]["vision"] = 50
        self.assertIn("La mejor visión de la partida", self.adv(a))
        a["players"]["1"]["vision"] = 20
        self.assertNotIn("La mejor visión de la partida", self.adv(a))


    def test_farmeo_constante_solo_con_siete_por_minuto(self):
        def partida(por_min):
            a = self.mk([0] * 25)
            for p in a["players"].values():
                p["cs_s"] = [por_min * i for i in range(25)]
            return a
        self.assertIn("Farmeo constante", self.adv(partida(7)))        # 140 en el minuto 20
        self.assertNotIn("Farmeo constante", self.adv(partida(5)))     # 100

    def test_muertes_frente_al_rival(self):
        def partida(yo, rival):
            a = self.mk([0] * 25, deaths=(18.0,))
            a["players"]["1"]["d"], a["players"]["2"]["d"] = yo, rival
            return self.adv(a)
        self.assertIn("Moriste mucho menos que tu rival", partida(4, 7))
        self.assertNotIn("Moriste mucho menos que tu rival", partida(5, 7))      # solo 2 de diferencia
        self.assertIn("Moriste bastante más que tu rival", partida(10, 5))
        self.assertNotIn("Moriste bastante más que tu rival", partida(9, 5))     # solo 4 de diferencia
        self.assertNotIn("Moriste mucho menos que tu rival", partida(7, 4))

    def test_jungla_en_los_objetivos(self):
        def partida(n_total, n_mios):
            a = self.mk([0] * 25, role="JUNGLE")
            a["objectives"] = [{"t": 8 + i, "what": "dragón", "team": 100, "killer": 1 if i < n_mios else 3, "assists": []} for i in range(n_total)]
            return self.adv(a)
        self.assertIn("Siempre en los objetivos", partida(3, 3))
        self.assertNotIn("Siempre en los objetivos", partida(2, 2))              # con menos de 3 no cuenta
        self.assertNotIn("Siempre en los objetivos", partida(5, 3))              # 3 de 5 = 60 %: menos del 80 %

    def test_apoyo_que_juega_para_su_tirador(self):
        def partida(n_kills, n_asist):
            a = self.mk([0] * 25, role="SUPPORT")
            a["players"]["3"] = dict(a["players"]["1"], pid=3, role="BOTTOM")
            a["kills"] = [{"t": 5 + i, "killer": 3, "victim": 2, "assists": [1] if i < n_asist else []} for i in range(n_kills)]
            return self.adv(a)
        self.assertIn("Jugaste para tu tirador", partida(4, 4))
        self.assertNotIn("Jugaste para tu tirador", partida(3, 3))               # menos de 4 asesinatos
        self.assertNotIn("Jugaste para tu tirador", partida(10, 5))              # asististe al 50 %


    def test_participacion_con_bajas_de_torre_no_pasa_del_cien_por_ciento(self):
        import analysis
        a = self.mk([0] * 25)
        a["kills"] = [{"t": 5, "killer": 0, "victim": 2, "assists": [1]}, {"t": 6, "killer": 1, "victim": 2, "assists": []}]   # una la hace una torre y tú asistes
        self.assertEqual(analysis.bajas_del_equipo(a), 2)
        self.assertEqual(analysis.bajas_del_equipo(dict(a, kills=a["kills"] + [{"t": 7, "killer": 2, "victim": 1, "assists": []}])), 2)   # morir no suma

    def test_una_rehecha_de_aram_no_da_consejos(self):
        import analysis
        a = self.mk([0] * 25)
        a["queue"], a["dur"] = 450, 200
        self.assertEqual(analysis.advice(a, None), [])

    def test_mayhem_no_se_compara_con_el_aram_normal(self):
        import analysis
        hoy = TuPartidaFrenteATuMedia.g(100, 1, 5, 5, 5, q=2400)
        aram = [TuPartidaFrenteATuMedia.g(i, 1, 1, 5, 1, q=450) for i in range(1, 6)]
        self.assertIsNone(analysis.vs_average(hoy, aram))                        # solo hay ARAM normal: nada con qué comparar
        mayhem = [TuPartidaFrenteATuMedia.g(i, 1, 5, 5, 5, q=2400) for i in range(10, 14)]
        self.assertEqual(analysis.vs_average(hoy, aram + mayhem)["n"], 4)

    def test_un_analisis_de_version_mas_nueva_no_se_pisa(self):
        import analysis, tempfile, json, os
        d = tempfile.mkdtemp()
        p = os.path.join(d, "1.json")
        json.dump({"v": analysis.VERSION + 1, "x": "nuevo"}, open(p, "w"))
        analysis._write(p, {"v": analysis.VERSION, "x": "viejo"})
        self.assertEqual(json.load(open(p))["x"], "nuevo")
        analysis._write(p, {"v": analysis.VERSION + 1, "x": "igual"})            # la misma versión sí se actualiza
        self.assertEqual(json.load(open(p))["x"], "igual")
        analysis._write(os.path.join(d, "2.json"), {"v": analysis.VERSION})      # y un archivo nuevo se crea
        self.assertTrue(os.path.exists(os.path.join(d, "2.json")))


class ComoSeDecidio(unittest.TestCase):
    """relato.py: el relato de la partida sale solo del análisis guardado y no inventa."""

    @staticmethod
    def partida(diff, win, kills=(), objs=(), towers=()):
        """Diez jugadores; `diff` es la diferencia de oro de equipo por minuto (se reparte entre los cinco míos)."""
        n = len(diff)
        ps = {}
        for pid in range(1, 11):
            mine = pid <= 5
            ps[str(pid)] = {"pid": pid, "team": 100 if mine else 200, "gold_s": [(d / 5 if mine else 0) + 1000 for d in diff]}
        return {"team": 100, "me": 1, "win": win, "minutes": [float(i) for i in range(n)], "players": ps,
                "kills": list(kills), "objectives": list(objs), "towers": list(towers)}

    def test_pelea_que_vuelca_el_oro(self):
        import relato
        diff = [0] * 10 + [500, 1000, 1500, 1000, -1000, -3000, -4500, -5000] + [-5000] * 6
        k = [{"t": 14.1 + i * 0.1, "killer": 6 + i % 5, "victim": 1 + i, "assists": []} for i in range(5)]
        a = self.partida(diff, False, kills=k)
        sw = relato.biggest_swing(a)
        self.assertIsNotNone(sw)
        self.assertLess(sw[3], sw[2])
        m = relato.moments(a)
        self.assertTrue(any("5 bajas" in x["text"] or "0 bajas vuestras contra 5" in x["text"] for x in m), m)
        self.assertEqual(m[0]["tone"], "bad")

    def test_sin_oro_por_minuto_no_inventa_vuelcos(self):
        import relato
        a = self.partida([0] * 20, True)
        for p in a["players"].values():
            p["gold_s"] = []
        self.assertIsNone(relato.gold_series(a))
        self.assertIsNone(relato.biggest_swing(a))
        self.assertEqual(relato.headline(a), "")

    def test_partida_igualada_no_dice_nada_de_vuelcos(self):
        import relato
        a = self.partida([0, 100, -200, 300, 100] * 6, True)
        self.assertIsNone(relato.biggest_swing(a))
        self.assertEqual(relato.moments(a), [])

    def test_frase_segun_ventaja_y_resultado(self):
        import relato
        subida = [0] * 5 + [1000, 2000, 3500, 4500] + [3000, 1500, -500, -2000, -3500, -4000] + [-4000] * 4
        self.assertIn("la ventaja se os escapó", relato.headline(self.partida(subida, False)))
        bajada = [-x for x in subida]
        self.assertIn("le disteis la vuelta", relato.headline(self.partida(bajada, True)))
        iguales = [0, 300, -300] * 8
        self.assertIn("igualada", relato.headline(self.partida(iguales, True)))

    def test_objetivos_epicos_y_primer_inhibidor(self):
        import relato
        a = self.partida([0] * 30, False,
                         objs=[{"t": 21.0, "type": "BARON_NASHOR", "what": "Barón", "team": 200, "killer": 6},
                               {"t": 8.0, "type": "DRAGON", "what": "dragón", "team": 200, "killer": 6}],
                         towers=[{"t": 12.0, "owner": 100, "kind": "TOWER_BUILDING"}, {"t": 25.0, "owner": 100, "kind": "INHIBITOR_BUILDING"}])
        textos = [x["text"] for x in relato.moments(a)]
        self.assertTrue(any("el rival se llevó el Barón" in t for t in textos), textos)
        self.assertFalse(any("dragón" in t for t in textos))   # un dragón normal no decide la partida
        self.assertTrue(any("primera torre" in t for t in textos))
        self.assertTrue(any("primer inhibidor" in t for t in textos))

    def test_no_pasa_de_cinco_momentos_y_sin_datos_no_rompe(self):
        import relato
        objs = [{"t": 20.0 + i, "type": "BARON_NASHOR", "what": "Barón", "team": 100, "killer": 1} for i in range(8)]
        a = self.partida([0] * 40, True, objs=objs, towers=[{"t": 5.0, "owner": 200, "kind": "TOWER_BUILDING"}])
        self.assertLessEqual(len(relato.moments(a)), relato.MAX_MOMENTS)
        self.assertEqual(relato.moments({}), [])
        self.assertEqual(relato.story({}), ("", []))

    def test_objetivo_sin_equipo_conocido_no_se_atribuye(self):
        import relato
        a = self.partida([0] * 30, True, objs=[{"t": 21.0, "type": "BARON_NASHOR", "what": "Barón", "team": None, "killer": 0}])
        self.assertEqual([x for x in relato.moments(a) if x["key"] == "objective"], [])

    def test_la_pelea_que_se_cuenta_va_en_el_sentido_del_vuelco(self):
        import relato
        diff = [0] * 10 + [-500, -1500, -3000, -4500, -5000] + [-5000] * 6
        # una pelea ganada por vosotros (4-1) y otra perdida (0-4) dentro del vuelco malo: se cuenta la perdida
        k = ([{"t": 11.0 + i * 0.1, "killer": 1 + i, "victim": 6 + i % 5, "assists": []} for i in range(4)] + [{"t": 11.5, "killer": 6, "victim": 1, "assists": []}]
             + [{"t": 12.5 + i * 0.1, "killer": 6 + i, "victim": 1 + i, "assists": []} for i in range(4)])
        m = relato.moments(self.partida(diff, False, kills=k))
        self.assertTrue(any("0 bajas vuestras contra 4" in x["text"] for x in m), m)
        self.assertFalse(any("4 bajas vuestras contra" in x["text"] for x in m), m)

    def test_baja_sin_asesino_campeon_no_cuenta(self):
        import relato
        k = [{"t": 10.0 + i * 0.1, "killer": 0, "victim": 1 + i, "assists": []} for i in range(5)]
        self.assertEqual(relato.fights(self.partida([0] * 15, True, kills=k)), [])


class ObjetivoDeLaSemana(unittest.TestCase):
    """Una sola cosa durante siete días, elegida por el usuario; LOL-E solo cuenta."""
    DIA = 86400000

    def partida(self, muertes, queue=420, dur=1800):
        return {"queue": queue, "dur": dur, "win": True, "me": 1, "team": 100, "minutes": [], "players": {"1": {"role": "MIDDLE", "team": 100}},
                "kills": [{"t": 3 + i, "killer": 2, "victim": 1, "assists": []} for i in range(muertes)]}

    def test_cuenta_solo_las_partidas_de_esa_semana(self):
        import patrones
        week = {"clave": "muertes_pronto", "desde": 10 * self.DIA}
        games = [(9 * self.DIA, self.partida(0)),                      # antes de empezar
                 (11 * self.DIA, self.partida(0)), (12 * self.DIA, self.partida(3)), (13 * self.DIA, self.partida(1)),
                 (13 * self.DIA, self.partida(0, queue=450)),          # ARAM no cuenta
                 (13 * self.DIA, self.partida(0, dur=200)),            # un remake tampoco
                 (18 * self.DIA, self.partida(0))]                     # ya fuera de la semana
        p = patrones.week_progress(week, games, now_ms=14 * self.DIA)
        self.assertEqual((p["ok"], p["n"], p["dias"], p["over"]), (2, 3, 3, False))
        self.assertEqual(patrones.week_text(p), "Cumplido en 2 de 3 partidas · quedan 3 días.")
        fin = patrones.week_progress(week, games, now_ms=17 * self.DIA)
        self.assertEqual((fin["dias"], fin["over"], patrones.week_text(fin)), (0, True, "La semana ha terminado. Cumplido en 2 de 3 partidas."))
        self.assertEqual(patrones.week_text(patrones.week_progress(week, [], now_ms=16 * self.DIA)), "Aún no has jugado ninguna partida que cuente · queda 1 día.")

    def test_la_tarjeta_no_sale_sin_partidas_y_recuerda_lo_elegido(self):
        import tempfile, patrones
        with tempfile.TemporaryDirectory() as d:
            patrones.reset(d)
            self.assertIsNone(patrones.week_state(d))                        # sin partidas ni objetivo: no hay tarjeta
            patrones.choose_week(d, "oro_15")
            patrones.reset(d)
            e = patrones.week_state(d)
            self.assertEqual((e["week"]["clave"], e["progress"]["n"], e["progress"]["marcas"]), ("oro_15", 0, []))

    def test_lo_elegido_manda_sobre_el_patron_mientras_dura_y_si_vale_para_tu_linea(self):
        import tempfile, time, patrones
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(patrones.weekly(d))
            patrones.choose_week(d, "farmeo_10")
            self.assertEqual(patrones.weekly(d)["clave"], "farmeo_10")
            p = patrones.current_for(d, "TOP")
            self.assertEqual(patrones.goal(p, "TOP", "Urgot"), "Tu objetivo de la semana: " + patrones.GOAL["farmeo_10"])
            self.assertIsNone(patrones.current_for(d, "SUPPORT"))            # el farmeo no es de apoyo: vuelve lo de siempre (aquí, nada)
            patrones.choose_week(d, "farmeo_10", int(time.time() * 1000) - patrones.WEEK_MS - 1)
            self.assertIsNone(patrones.current_for(d, "TOP"))                # semana terminada
            patrones.choose_week(d, None)
            self.assertIsNone(patrones.weekly(d))

