"""Historial por cuenta, línea que jugaste, jugadores de la partida, dúo, rivales, rango y resumen del año."""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import *  # noqa: F401,F403,E402
from base import setUpModule, tearDownModule  # noqa: F401,E402


class JugadoresDeLaPartida(unittest.TestCase):
    def sesion(self):
        def p(pu, cid, pos):
            return {"puuid": pu, "championId": cid, "selectedPosition": pos, "profileIconId": 1}
        return {"gameData": {
            "teamOne": [p("a2", 11, "JUNGLE"), p("a1", 10, "TOP"), p("me", 14, "UTILITY")],
            "teamTwo": [p("e2", 21, "MIDDLE"), p("e1", 20, "TOP"), p("e3", 22, "")],
            "playerChampionSelections": [{"puuid": "me", "spell1Id": 4, "spell2Id": 3}]}}

    def test_equipos_roles_y_orden(self):
        import players
        ros = players.game_roster(self.sesion(), "me")
        self.assertEqual([(x["team"], x["role"]) for x in ros],
                         [("ally", "TOP"), ("ally", "JUNGLE"), ("ally", "SUPPORT"), ("enemy", "TOP"), ("enemy", "MIDDLE"), ("enemy", "")])
        self.assertEqual([x["puuid"] for x in ros if x["me"]], ["me"])
        self.assertEqual(next(x for x in ros if x["me"])["spells"], [4, 3])

    def test_mi_equipo_puede_ser_el_dos(self):
        import players
        ros = players.game_roster(self.sesion(), "e1")
        self.assertEqual([x["cid"] for x in ros if x["team"] == "ally"], [20, 21, 22])

    def test_sin_datos_o_sin_mi_equipo(self):
        import players
        self.assertIsNone(players.game_roster({}, "me"))
        # un equipo llega con 3 pero la lista de selecciones trae a los diez (visto el 09/12): se completan con su cuenta
        uno = [{"puuid": f"a{i}", "championId": i, "selectedPosition": r} for i, r in ((1, "UTILITY"), (2, "TOP"), (3, "JUNGLE"))]
        dos = [{"puuid": f"r{i}", "championId": 10 + i, "selectedPosition": ""} for i in range(5)]
        sel = [{"puuid": p["puuid"], "championId": p["championId"], "spell1Id": 4, "spell2Id": 14} for p in uno + dos]
        sel += [{"puuid": "a4", "championId": 4, "spell1Id": 4, "spell2Id": 7}, {"puuid": "a5", "championId": 5, "spell1Id": 4, "spell2Id": 14}]
        ros = players.game_roster({"gameData": {"teamOne": uno, "teamTwo": dos, "playerChampionSelections": sel}}, "a1")
        aliados = [x for x in ros if x["team"] == "ally"]
        self.assertEqual((len(ros), sorted(x["puuid"] for x in aliados), [x["spells"] for x in aliados if x["puuid"] == "a4"]),
                         (10, ["a1", "a2", "a3", "a4", "a5"], [[4, 7]]))
        vivo = {"me_team": "ORDER", "players": [{"cid": x["cid"], "team": "ORDER" if x["team"] == "ally" else "CHAOS",
                                                 "pos": {4: "MIDDLE", 5: "BOTTOM", 1: "UTILITY", 2: "TOP", 3: "JUNGLE"}.get(x["cid"], "")} for x in ros]}
        con = players.complete_roster(ros, vivo)
        self.assertEqual({x["cid"]: x["role"] for x in con if x["team"] == "ally"}, {1: "SUPPORT", 2: "TOP", 3: "JUNGLE", 4: "MIDDLE", 5: "BOTTOM"})
        self.assertIsNone(players.complete_roster(con, vivo))
        # con huecos en los dos equipos no se sabe de quién es cada uno: no se reparte
        corto = players.game_roster({"gameData": {"teamOne": uno, "teamTwo": dos[:4], "playerChampionSelections": sel}}, "a1")
        self.assertEqual(len(corto), 7)
        self.assertIsNone(players.game_roster({"gameData": {"teamOne": [], "teamTwo": []}}, "me"))
        self.assertIsNone(players.game_roster(self.sesion(), "otro"))
        self.assertIsNone(players.game_roster(self.sesion(), ""))


class JugadoresDeLaPartidaCarga(unittest.TestCase):
    def test_la_lectura_avisa_una_sola_vez(self):
        import players
        orig = players.fetch_player
        players.fetch_player = lambda lcu, pu: {"puuid": pu, "name": pu}
        try:
            ros = [{"puuid": f"p{i}", "me": i == 0} for i in range(10)] + [{"puuid": "", "me": False}]
            avisos, prog = [], []
            players.fetch_roster(None, ros, avisos.append, lambda h, t: prog.append((h, t)))
        finally:
            players.fetch_player = orig
        self.assertEqual(len(avisos), 1)                  # el tablero se dibuja una vez, no por cada jugador
        self.assertEqual(len(avisos[0]), 10)              # incluido el propio
        self.assertEqual(prog[-1], (10, 10))


class QuienSoyEnLaPartida(unittest.TestCase):
    """Tu jugador se localiza por tu puuid; nunca «el primero de la lista» (así salió Sona en una partida jugada con Lillia)."""

    def detalle(self):
        parts = [{"participantId": i + 1, "teamId": 100 if i < 5 else 200, "championId": c,
                  "stats": {"win": i < 5, "kills": i, "deaths": 1, "assists": 2}, "timeline": {}}
                 for i, c in enumerate((37, 119, 25, 26, 876, 2, 111, 64, 43, 121))]
        ids = [{"participantId": i + 1, "player": {"puuid": f"pu{i + 1}"}} for i in range(10)]
        return {"gameId": 77, "gameDuration": 600, "queueId": 2400, "gameCreation": 5, "participants": parts, "participantIdentities": ids}

    def test_en_el_detalle_no_se_supone_el_primero(self):
        import history
        d = self.detalle()
        self.assertEqual(history.my_part(d, "pu5")["championId"], 876)      # Lillia, no Sona (37)
        self.assertIsNone(history.my_part(d, ""))                           # sin puuid y con diez jugadores: no se adivina
        self.assertIsNone(history.from_game(d, "desconocido"))
        self.assertEqual(history.from_game(d, "pu5")["c"], 876)

    def test_la_lista_de_un_solo_participante_sigue_valiendo(self):
        import history
        d = self.detalle()
        g = {**d, "participants": [d["participants"][4]], "participantIdentities": [d["participantIdentities"][4]]}
        self.assertEqual(history.from_game(g)["c"], 876)
        self.assertEqual(history.from_game(g, "otro puuid")["c"], 876)

    def test_el_analisis_no_adivina_y_corrige_los_guardados(self):
        import analysis, history
        d, tmp = self.detalle(), tempfile.mkdtemp()
        tl = {"frames": [{"timestamp": 0, "participantFrames": {}, "events": []}]}

        class Lcu:
            def __init__(self, puuid): self.puuid = puuid
            def get(self, path, timeout=0):
                if "current-summoner" in path: return {"puuid": self.puuid}
                return tl if "timelines" in path else d
        self.assertIsNone(analysis.load(Lcu(""), 77, "", tmp))                      # sin saber quién eres: no se analiza
        self.assertFalse(os.path.exists(os.path.join(tmp, "analysis", "77.json")))   # ni se guarda nada equivocado
        a = analysis.load(Lcu("pu5"), 77, "", tmp)                                   # el puuid se pide al cliente si falta
        self.assertEqual((a["me"], analysis.me(a)["champ"], a["sure"]), (5, 876, True))
        # un análisis guardado por una versión anterior con el jugador equivocado se corrige al abrirlo
        mal = analysis.compute(d, tl, 1)
        json.dump(mal, open(os.path.join(tmp, "analysis", "77.json"), "w", encoding="utf-8"))
        a = analysis.load(Lcu("pu5"), 77, "pu5", tmp)
        self.assertEqual((a["me"], a["team"], a["win"]), (5, 100, True))
        # y sin cliente, con el historial guardado (campeón, resultado y K/D/A)
        json.dump(analysis.compute(d, tl, 1), open(os.path.join(tmp, "analysis", "77.json"), "w", encoding="utf-8"))
        history.save(os.path.join(tmp, "history.json"), [history.from_game(d, "pu5")])

        class Cerrado:
            def get(self, *a, **k): raise ConnectionError()
        self.assertEqual(analysis.load(Cerrado(), 77, "", tmp)["me"], 5)


class HistorialPorCuenta(unittest.TestCase):
    """Dos cuentas en el mismo PC no mezclan partidas, y el historial antiguo (sin dueño) solo lo hereda quien demuestra que es suyo."""
    def setUp(self):
        import history
        self.h, self.tmp = history, tempfile.mkdtemp()
        self.antes, history.ACCOUNT = history.ACCOUNT, ""

    def tearDown(self):
        self.h.ACCOUNT = self.antes

    def viejo(self):
        json.dump({"100": {"id": "100", "t": 1, "c": 1, "w": True}}, open(os.path.join(self.tmp, "history.json"), "w"))
        json.dump({"100": {"c": 1, "w": True, "t": 1, "q": 420}}, open(os.path.join(self.tmp, "games.json"), "w"))

    def test_sin_cuenta_se_usan_los_archivos_de_siempre(self):
        self.assertTrue(self.h.hpath(self.tmp).endswith("history.json"))
        self.assertEqual(self.h.set_account(self.tmp, ""), "")
        self.assertEqual(self.h.ACCOUNT, "")

    def test_la_cuenta_que_reconoce_sus_partidas_hereda_el_historial(self):
        self.viejo()
        self.assertEqual(self.h.set_account(self.tmp, "A", [100, 200]), "migrated")
        self.assertIn("100", json.load(open(self.h.hpath(self.tmp))))
        self.assertTrue(os.path.exists(self.h.gpath(self.tmp)))
        self.assertTrue(os.path.exists(os.path.join(self.tmp, "history.json")))          # el antiguo queda como copia
        self.assertEqual(self.h.set_account(self.tmp, "A", [100]), "")                    # y no se repite
        self.assertEqual(self.h.set_account(self.tmp, "B", [100]), "new")                 # otra cuenta ya no lo hereda
        self.assertFalse(os.path.exists(self.h.hpath(self.tmp)))

    def test_una_cuenta_sin_partidas_en_comun_no_hereda(self):
        self.viejo()
        self.assertEqual(self.h.set_account(self.tmp, "B", [555]), "new")
        self.assertFalse(os.path.exists(self.h.hpath(self.tmp)))
        self.assertEqual(self.h.set_account(self.tmp, "A", [100]), "migrated")            # la dueña de verdad sí, aunque llegue después

    def test_una_sola_partida_en_comun_con_un_duo_no_hereda_el_historial(self):
        self.viejo()
        otras = [900 + i for i in range(19)]
        json.dump({str(i): {"id": str(i), "t": 1, "c": 1, "w": True} for i in [100, 200] + otras[:6]}, open(os.path.join(self.tmp, "history.json"), "w"))   # historial antiguo con varias partidas
        self.assertEqual(self.h.set_account(self.tmp, "B", [100] + [7000 + i for i in range(19)]), "new")         # 1 de 20 en común: compañera de dúo, no la dueña
        self.assertFalse(os.path.exists(self.h.hpath(self.tmp)))
        self.assertEqual(self.h.set_account(self.tmp, "A", [100, 200] + otras[:4]), "migrated")   # la dueña reconoce varias

    def test_sin_partidas_del_cliente_no_se_decide_todavia(self):
        self.viejo()
        self.assertEqual(self.h.set_account(self.tmp, "A", []), "")
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "history_owner.json")))
        self.assertEqual(self.h.set_account(self.tmp, "A", [100]), "migrated")

    def test_al_abrir_sin_cliente_se_recuerda_la_ultima_cuenta(self):
        self.h.set_account(self.tmp, "A", [1])
        self.h.ACCOUNT = ""
        self.assertEqual(self.h.load_account(self.tmp), "A")
        self.assertTrue(self.h.hpath(self.tmp).endswith("history_A.json"))

    def test_el_identificador_no_puede_salir_de_la_carpeta(self):
        self.h.set_account(self.tmp, "../..\\x:y", [1])
        self.assertEqual(os.path.dirname(self.h.hpath(self.tmp)), self.tmp)


class EstiloYTarjeta(unittest.TestCase):
    def g(self, i, de=3, k=5, a=8, cs=150, d=1800, v=20, r="MIDDLE"):
        return {"id": str(i), "t": 1_800_000_000_000 - i * 86_400_000, "d": d, "c": 86, "w": True, "k": k, "de": de, "a": a, "cs": cs, "v": v, "r": r, "gm": "CLASSIC"}

    def test_estilos(self):
        import wrapped
        n = lambda **kw: wrapped.style([self.g(i, **kw) for i in range(12)])[0]
        self.assertEqual(n(de=15), "El kamikaze")                      # 15 muertes en 30 min = 0,5 por minuto
        self.assertEqual(n(de=2), "El superviviente")
        self.assertEqual(n(de=8, cs=240), "El granjero")               # 8 cs/min
        self.assertEqual(n(de=8, cs=100, v=60), "El vigía")            # 2 de visión por minuto
        self.assertEqual(n(de=8, cs=100, v=10, k=3, a=9), "El asistente")
        self.assertEqual(n(de=8, cs=100, v=10, k=5, a=8), "El todoterreno")
        self.assertIsNone(wrapped.style([self.g(i) for i in range(5)]))   # pocas partidas

    def test_tarjeta_de_partida(self):
        import wrapped, tempfile, os
        out = os.path.join(tempfile.mkdtemp(), "p.png")
        wrapped.render_game(dict(self.g(1), dm=23000), lambda c: "Ahri", lambda c: None, out, {"d": 21, "now": 45, "tier": "Oro II"}, ["KDA 3,1 frente a tu media de 2,4."])
        self.assertGreater(os.path.getsize(out), 5000)
        out2 = os.path.join(tempfile.mkdtemp(), "q.png")
        wrapped.render_game({"id": "9", "t": 1_800_000_000_000, "c": 1, "w": False, "rm": True, "k": None}, lambda c: "?", lambda c: None, out2)   # sin detalle ni PL: no falla
        self.assertTrue(os.path.exists(out2))


class ResumenDelAnio(unittest.TestCase):
    NOW = 1_800_000_000_000

    def g(self, i, dias, w, c=86, d=1800, k=5, de=3, a=7):
        return {"id": str(i), "t": self.NOW - int(dias * 86_400_000), "d": d, "c": c, "w": w, "k": k, "de": de, "a": a}

    def test_cifras(self):
        import wrapped
        games = [self.g(i, i, i % 3 != 0, c=86 if i % 2 else 122) for i in range(1, 13)]
        s = wrapped.compute(games, self.NOW, "all")
        self.assertEqual((s["n"], s["wins"], s["losses"]), (12, 8, 4))
        self.assertAlmostEqual(s["hours"], 12 * 1800 / 3600)
        self.assertEqual(s["kills"], 60)
        self.assertEqual(s["top"][0][1], 6)
        self.assertGreaterEqual(s["best_streak"][0], 2)
        self.assertTrue(wrapped.lines(s, lambda c: str(c)))

    def test_util_y_curiosidades_dicen_muestra_y_fecha(self):
        import wrapped
        games = [self.g(i, i, i % 5 != 0, c=86 if i % 2 else 122, d=1800 + i * 60) for i in range(1, 25)]   # rachas de 4 victorias
        s = wrapped.compute(games, self.NOW, "all")
        util, cur = wrapped.useful(s, lambda c: f"C{c}"), wrapped.curious(s, lambda c: f"C{c}")
        self.assertTrue(all({"title", "value", "detail", "tone"} <= set(r) for r in util + cur))
        mejor = next(r for r in util if r["title"] == "Tu mejor campeón")
        self.assertRegex(mejor["detail"], r"en \d+ partidas")                              # dice sobre cuántas partidas
        larga = next(r for r in cur if r["title"] == "Partida más larga")
        self.assertRegex(larga["detail"], r"\d\d/\d\d/\d{4}")                              # y cuándo fue
        racha = next(r for r in cur if r["title"] == "Mejor racha")
        self.assertIn(" al ", racha["detail"])                                              # con inicio y fin
        self.assertIn("Periodo", "Periodo " + wrapped.period(s))

    def test_pocas_partidas_o_fuera_del_anio(self):
        import wrapped
        games = [self.g(i, i, True) for i in range(1, 9)]
        self.assertIsNone(wrapped.compute(games, self.NOW, "all"))                         # solo 8
        viejas = [self.g(i, 700 + i, True) for i in range(1, 15)]
        self.assertIsNone(wrapped.compute(viejas, self.NOW, "year"))                       # de hace casi 2 años
        self.assertIsNotNone(wrapped.compute(viejas, self.NOW, "all"))

    def test_remakes_y_entradas_sin_detalle(self):
        import wrapped
        games = [self.g(i, i, True) for i in range(1, 12)] + [dict(self.g(99, 1, False), rm=True)]
        games.append({"id": "x", "t": self.NOW - 1000, "d": 0, "c": 86, "w": False, "k": None, "de": None, "a": None})
        s = wrapped.compute(games, self.NOW, "all")
        self.assertEqual(s["n"], 12)                                                      # sin el remake
        self.assertEqual(s["kda_n"], 11)                                                  # y la entrada sin detalle no cuenta para el KDA

    def test_imagen(self):
        import wrapped, tempfile, os
        games = [self.g(i, i, i % 2 == 0, c=[86, 122, 54][i % 3]) for i in range(1, 20)]
        s = wrapped.compute(games, self.NOW, "all")
        out = os.path.join(tempfile.mkdtemp(), "r.png")
        wrapped.render(s, lambda c: str(c), lambda c: None, out)
        self.assertGreater(os.path.getsize(out), 5000)


class HistorialConElDuo(unittest.TestCase):
    def preparar(self, tmp):
        import history
        history.ACCOUNT = ""
        games = {}
        for i, (c, w, mates, champs) in enumerate([(6, True, ["d", "x"], [64, 1]), (6, True, ["x", "d"], [1, 64]), (86, False, ["d"], [32]), (6, True, ["d"], [64]),
                                                   (6, False, ["d", "y"], [32])] + [(6, i % 2 == 0, ["z"], [1]) for i in range(8)]):
            games[str(i)] = {"c": c, "w": w, "r": "TOP", "o": 1, "q": 420, "t": 1000 + i, "p": mates, "a": champs}
        games["99"] = {"c": 6, "w": True, "q": 450, "t": 1, "p": ["d"], "a": [64]}   # ARAM: no cuenta
        with open(history.gpath(tmp), "w", encoding="utf-8") as f:
            json.dump(games, f)

    def test_juntos_solo_y_mejor_pareja(self):
        import duo
        with tempfile.TemporaryDirectory() as tmp:
            self.preparar(tmp)
            s = duo.stats(tmp, "d")
            self.assertEqual((s["n"], s["wins"], s["alone"]), (5, 3, (4, 8)))
            self.assertEqual(s["combo"], (6, 64, 3, 3))   # la partida con listas que no casan no se usa para la pareja
            out = duo.lines(tmp, "d", "Ana", {6: "Urgot", 64: "Lee Sin"}.get)
            self.assertEqual(out, ["Con Ana: 3 victorias de 5 partidas juntos (60 %). Sin Ana: 4 de 8 (50 %).",
                                   "Lo que mejor os ha salido: tú con Urgot y Ana con Lee Sin (3 de 3)."])
            self.assertIsNone(duo.stats(tmp, "x"))     # solo 2 partidas juntos
            self.assertIsNone(duo.stats(tmp, ""))


class HistorialContraElRival(unittest.TestCase):
    def g(self, c, w, o=92, r="TOP", q=420, rm=False):
        return {"o": o, "r": r, "c": c, "w": w, "q": q, "rm": rm}

    def test_resultados(self):
        import rivals
        games = [self.g(6, True), self.g(6, False), self.g(86, False), self.g(6, True, o=1), self.g(6, True, r="MIDDLE"), self.g(6, True, rm=True),
                 self.g(6, True, q=450)]
        self.assertEqual(rivals.record(games, 92, "TOP", 6), "3 partidas, 1 victoria (con este campeón: 1 de 2)")
        self.assertEqual(rivals.record(games[:2], 92, "TOP", 6), "2 partidas, 1 victoria, todas con este campeón")
        self.assertEqual(rivals.record(games[:1], 92, "TOP", 6), "1 partida, 1 victoria, con este campeón")
        self.assertEqual(rivals.record(games[:1], 92, "TOP", 99), "1 partida, 1 victoria")
        self.assertIsNone(rivals.record(games, 500, "TOP", 6))

    def test_el_rival_sale_del_archivo_de_partidas(self):
        import history, rivals
        history.ACCOUNT = ""
        with tempfile.TemporaryDirectory() as tmp:
            hist = {str(i): {"id": str(i), "t": 1000 + i, "q": 420, "c": 6, "w": True, "r": "TOP", "rm": i == 2} for i in (1, 2)}   # sin rival, como en la app
            extra = {str(i): {"c": 6, "w": True, "r": "TOP", "o": 92, "q": 420, "t": 1000 + i} for i in (1, 2)}
            for path, data in ((history.hpath(tmp), hist), (history.gpath(tmp), extra)):
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(data, f)
            self.assertEqual(rivals.lines(tmp, 92, "TOP", 6, "Riven"), ["Tu historial contra Riven en esta línea: 1 partida, 1 victoria, con este campeón."])
            self.assertEqual(rivals.cuantas(tmp, 92, "TOP"), 1)          # < POCAS: la pantalla lo pinta tenue, por debajo del dato de miles de partidas
            self.assertLess(rivals.cuantas(tmp, 92, "TOP"), rivals.POCAS)
            self.assertEqual(rivals.cuantas(tmp, 500, "TOP"), 0)

    def test_un_apoyo_no_ve_los_subditos_en_el_minuto_10(self):
        import rivals
        from unittest import mock
        games = [{"id": 1, "o": 92, "r": "SUPPORT", "c": 6, "w": True, "q": 420}]
        with mock.patch.object(rivals, "saved_games", lambda c: games), mock.patch.object(rivals.patrones, "load", lambda c: [{"gid": 1}]), \
                mock.patch.object(rivals, "minute10", lambda a, o, r: (1, -281.0, 8.0)):
            apoyo = rivals.lines("x", 92, "SUPPORT", 6, "Rell")
        self.assertIn("de oro frente a él", apoyo[1])
        self.assertNotIn("súbditos", apoyo[1])

    def test_sin_partidas_no_dice_nada(self):
        import rivals
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(rivals.lines(tmp, 92, "TOP"), [])
            self.assertEqual(rivals.lines(tmp, 0, "TOP"), [])
        self.assertIsNone(rivals.minute10([{"queue": 420}], 92, "TOP"))   # un análisis roto no tumba la pantalla


class SoloDatosRealesDeRango(unittest.TestCase):
    NOW = 1_800_000_000_000

    def g(self, i, dias, w, q=420, rm=False):
        return {"id": str(i), "t": self.NOW - int(dias * 86_400_000), "q": q, "c": 86, "w": w, "rm": rm}

    def test_la_serie_no_inventa_puntos(self):
        import lpseries as ls
        lp = {"3": {"d": 20, "now": 50, "tier": "Oro II"}}
        games = [self.g(1, 5, True), self.g(2, 4, False), self.g(3, 3, True)]
        self.assertEqual([(p["id"], p["src"]) for p in ls.series(lp, games, {}, "solo")], [("3", "game")])
        self.assertFalse(hasattr(ls, "estimate"))

    def test_resultados_reales_del_historial(self):
        import lpseries as ls
        games = [self.g(1, 5, True), self.g(2, 4, False), self.g(3, 3, True, rm=True), self.g(4, 2, True, q=440), self.g(5, 1, True, q=400)]
        r = ls.ranked_results(games, "solo")
        self.assertEqual((r["n"], r["wins"], r["last"], r["since"]), (2, 1, [True, False], games[0]["t"]))
        self.assertEqual(ls.ranked_results(games, "flex")["n"], 1)
        self.assertIsNone(ls.ranked_results([], "solo"))


class SerieDeRango(unittest.TestCase):
    NOW = 1_800_000_000_000      # un «ahora» fijo en ms

    def partida(self, i, dias, q=420, c=86, w=True, rm=False):
        return {"id": str(i), "t": self.NOW - int(dias * 86_400_000), "q": q, "c": c, "w": w, "rm": rm}

    def test_valor_y_nombre_de_la_escala(self):
        import lpseries as ls
        self.assertEqual(ls.value_of("GOLD", "II", 40), 3 * 400 + 2 * 100 + 40)
        self.assertEqual(ls.parse_tier_text("Platino III"), ("PLATINUM", "III"))
        self.assertEqual(ls.parse_tier_text("Maestro"), ("MASTER", ""))
        self.assertEqual(ls.parse_tier_text("Cosa rara"), (None, ""))
        self.assertEqual(ls.label_of(3 * 400 + 2 * 100), "Oro II")
        self.assertEqual(ls.label_of(2800 + 300), "Maestro+")

    def test_puntos_de_partida_por_cola_y_sin_remakes(self):
        import lpseries as ls
        lp = {"1": {"d": 18, "now": 58, "tier": "Oro II"}, "2": {"d": -15, "now": 43, "tier": "Oro II"}, "3": {"d": 20, "now": 70, "tier": "Oro III"},
              "4": {"d": 9, "now": 10, "tier": "Oro II"}, "5": {"d": 5, "now": 5, "tier": "Oro II"}, "6": {"d": 1, "now": 1}}
        games = [self.partida(1, 3), self.partida(2, 2, w=False), self.partida(3, 1, q=440), self.partida(4, 1, rm=True), self.partida(5, 0.5, q=450),
                 self.partida(6, 0.2)]
        solo = ls.game_points(lp, games, "solo")
        self.assertEqual([(p["d"], p["v"], p["w"]) for p in solo], [(18, 1458, True), (-15, 1443, False)])   # sin remake, sin ARAM, sin rango ilegible
        self.assertEqual([p["d"] for p in ls.game_points(lp, games, "flex")], [20])
        self.assertEqual(ls.summary(solo), (3, 2, 1, 1))

    def test_fotos_de_opgg_solo_en_dias_sin_partida(self):
        import lpseries as ls
        hist = [{"created_at": "2026-11-04T00:00:32+09:00", "tier_info": {"lp": 1956, "tier": "CHALLENGER", "label": "C 1"}},
                {"created_at": "2026-11-05T00:00:29+09:00", "tier_info": {"lp": 50, "tier": "PLATINUM", "label": "P 3"}},
                {"created_at": "2026-11-06T00:00:29+09:00", "tier_info": {"lp": 1, "tier": "RARO", "label": "R 1"}},
                {"created_at": "mal", "tier_info": {}}]
        snaps = ls.parse_snapshots(hist)
        import datetime as _dt
        loc = lambda iso: _dt.datetime.fromisoformat(iso).astimezone().strftime("%Y-%m-%d")      # la fecha es la LOCAL de la foto (no la de Corea)
        d4, d5 = loc("2026-11-04T00:00:32+09:00"), loc("2026-11-05T00:00:29+09:00")
        self.assertEqual(sorted(snaps), sorted([d4, d5]))                                # lo que no se entiende se ignora
        self.assertEqual((snaps[d5]["key"], snaps[d5]["div"]), ("PLATINUM", "III"))
        dias = ls.day_points(snaps, taken_days={d4})
        self.assertEqual([p["tier"] for p in dias], ["Platino III"])                      # el día 4 ya tiene partida propia: no se duplica
        d = tempfile.mkdtemp()
        path = os.path.join(d, "opgg_lp.json")
        self.assertEqual(ls.save_snapshots(path, snaps), 2)
        self.assertEqual(ls.save_snapshots(path, {**snaps, "2026-11-06": snaps[d5]}), 1)   # solo cuenta lo nuevo: la historia se acumula
        self.assertEqual(len(ls.load_snapshots(path)), 3)

    def test_tramos(self):
        import lpseries as ls
        pts = [{"t": self.NOW - dias * 86_400_000, "v": 1000 + dias, "src": "game", "d": 1, "w": True} for dias in (120, 60, 20, 5, 1)]
        self.assertEqual(len(ls.select(pts, "all", self.NOW)), 5)
        self.assertEqual(len(ls.select(pts, "7", self.NOW)), 2)
        self.assertEqual(len(ls.select(pts, "30", self.NOW)), 3)
        self.assertEqual(len(ls.select(pts, "90", self.NOW)), 4)
        many = [{"t": i, "v": 1000, "src": "game", "d": 1, "w": True} for i in range(50)]
        self.assertEqual(len(ls.select(many, "n20", self.NOW)), 20)
        self.assertEqual(ls.select([], "30", self.NOW), [])

    def test_bandas_de_division(self):
        import lpseries as ls
        self.assertEqual(ls.bands(1150, 1450), [(1200, "Oro IV"), (1300, "Oro III"), (1400, "Oro II")])
        self.assertEqual(ls.bands(2750, 3000), [(2800, "Maestro+")])


class LineaQueJugaste(unittest.TestCase):
    """Caso real: Renekton aparecía como «jungla» en el historial. El cliente etiquetó JUNGLE a los dos jugadores de un equipo
    (Renekton y Master Yi) y a ninguno como TOP; solo Master Yi llevaba Aplastar."""
    @staticmethod
    def p(champ, lane, role, s1, s2, item, team=200):
        return {"participantId": champ, "teamId": team, "championId": champ, "spell1Id": s1, "spell2Id": s2,
                "stats": {"roleBoundItem": item, "win": True}, "timeline": {"lane": lane, "role": role}}

    def test_el_toplane_etiquetado_como_jungla_no_es_jungla(self):
        import history
        reneketon = self.p(58, "JUNGLE", "NONE", 4, 14, 1220)
        yi = self.p(11, "JUNGLE", "NONE", 11, 4, 1209)
        self.assertEqual(history.role_of(reneketon), "TOP")
        self.assertEqual(history.role_of(yi), "JUNGLE")

    def test_sin_pistas_no_se_adivina(self):
        import history
        self.assertEqual(history.role_of(self.p(1, "JUNGLE", "NONE", 4, 14, 0)), "")        # sin Aplastar ni objeto de rol
        self.assertEqual(history.role_of(self.p(1, "JUNGLE", "NONE", 4, 14, 1206)), "MIDDLE")  # el objeto de rol manda sobre la etiqueta
        self.assertEqual(history.role_of(self.p(1, "NONE", "NONE", 4, 14, 0)), "")
        self.assertEqual(history.role_of({}), "")

    def test_el_resto_de_lineas_siguen_igual(self):
        import history
        self.assertEqual(history.role_of(self.p(1, "TOP", "SOLO", 4, 12, 1220)), "TOP")
        self.assertEqual(history.role_of(self.p(1, "MIDDLE", "SOLO", 4, 14, 1206)), "MIDDLE")
        self.assertEqual(history.role_of(self.p(1, "BOTTOM", "CARRY", 4, 7, 3006)), "BOTTOM")
        self.assertEqual(history.role_of(self.p(1, "BOTTOM", "SUPPORT", 4, 3, 2055)), "SUPPORT")
        self.assertEqual(history.role_of(self.p(1, "MIDDLE", "SUPPORT", 4, 3, 1208)), "SUPPORT")   # apoyo que el cliente puso en mid
        self.assertEqual(history.role_of(self.p(1, "JUNGLE", "NONE", 11, 4, 0)), "JUNGLE")         # jungla sin objeto de rol

    def test_una_partida_real_donde_el_cliente_se_equivoca_en_4_de_10(self):
        """Partida real (campeones y datos del cliente, sin nombres): etiquetas del cliente con Jax «jungla», Fizz «top», Nami «bot» y
        Jhin «mid». Los objetos de rol y Aplastar reparten bien los cinco puestos de cada equipo."""
        import history

        def j(pid, team, champ, lane, role, item, smite=False):
            return {"participantId": pid, "teamId": team, "championId": champ, "spell1Id": 11 if smite else 4, "spell2Id": 7,
                    "stats": {"roleBoundItem": item}, "timeline": {"lane": lane, "role": role}}
        mio = [j(1, 100, 15, "BOTTOM", "CARRY", 3006), j(2, 100, 147, "BOTTOM", "SUPPORT", 2055), j(3, 100, 24, "JUNGLE", "NONE", 1220),
               j(4, 100, 98, "JUNGLE", "NONE", 1209, True), j(5, 100, 105, "TOP", "SOLO", 1206)]
        rival = [j(6, 200, 267, "BOTTOM", "SOLO", 2055), j(7, 200, 238, "JUNGLE", "NONE", 1209, True), j(8, 200, 101, "MIDDLE", "DUO", 1206),
                 j(9, 200, 202, "MIDDLE", "DUO", 3009), j(10, 200, 48, "TOP", "SOLO", 1220)]
        self.assertEqual(history.team_roles(mio), {1: "BOTTOM", 2: "SUPPORT", 3: "TOP", 4: "JUNGLE", 5: "MIDDLE"})
        self.assertEqual(history.team_roles(rival), {6: "SUPPORT", 7: "JUNGLE", 8: "MIDDLE", 9: "BOTTOM", 10: "TOP"})   # Jhin: botas + etiqueta MIDDLE
        self.assertEqual(history.role_of(rival[3]), "BOTTOM")
        self.assertEqual(history.role_of(self.p(1, "NONE", "SUPPORT", 4, 7, 3006)), "")           # botas con etiqueta NONE: no se interpreta
        d = {"participants": mio + rival}
        self.assertEqual(core.find_opponent(mio[1], d), 267)    # tu apoyo (Seraphine) contra su apoyo (Nami): antes salía «nadie»
        self.assertEqual(core.find_opponent(mio[0], d), 202)    # tu tirador contra su tirador (Jhin)
        self.assertEqual(core.find_opponent(mio[2], d), 48)     # tu toplane (Jax, «jungla» para el cliente) contra Trundle
        self.assertEqual(core.find_opponent(mio[4], d), 101)    # tu mid (Fizz, «top» para el cliente) contra Xerath

    def test_partidas_con_linea_none_se_reconocen_por_el_objeto_o_aplastar(self):
        import history
        self.assertEqual(history.role_of(self.p(1, "NONE", "SUPPORT", 4, 7, 1220)), "TOP")              # Fiora
        self.assertEqual(history.role_of(self.p(1, "NONE", "SUPPORT", 4, 7, 1206)), "MIDDLE")           # Hwei
        self.assertEqual(history.role_of(self.p(1, "NONE", "DUO", 4, 7, 1221)), "TOP")                  # Illaoi
        self.assertEqual(history.role_of(self.p(1, "NONE", "SUPPORT", 11, 4, 0)), "JUNGLE")             # Jarvan IV con Aplastar
        for item in (1202, 1001, 1200):                                                                 # objetos sin significado conocido
            self.assertEqual(history.role_of(self.p(1, "NONE", "SUPPORT", 4, 7, item)), "")

    def test_team_roles_no_inventa_si_falta_informacion(self):
        import history

        def j(pid, lane, item, smite=False):
            return {"participantId": pid, "teamId": 100, "championId": pid, "spell1Id": 11 if smite else 4, "spell2Id": 7,
                    "stats": {"roleBoundItem": item}, "timeline": {"lane": lane, "role": "NONE"}}
        r = history.team_roles([j(1, "TOP", 1220), j(2, "NONE", 0), j(3, "NONE", 0)])     # dos sin pistas y dos líneas libres
        self.assertEqual((r[1], r[2], r[3]), ("TOP", "", ""))
        self.assertEqual(history.team_roles([]), {})

    def test_el_rival_de_linea_ya_no_es_el_jungla(self):
        d = {"participants": [self.p(58, "JUNGLE", "NONE", 4, 14, 1220, 200), self.p(11, "JUNGLE", "NONE", 11, 4, 1209, 200),
                              self.p(86, "TOP", "SOLO", 4, 12, 1220, 100), self.p(64, "JUNGLE", "NONE", 11, 4, 1209, 100)]}
        me = d["participants"][0]
        self.assertEqual(core.find_opponent(me, d), 86)                 # el toplane rival (antes salía Master Yi / nadie)
        self.assertEqual(core.find_opponent(d["participants"][1], d), 64)   # y el jungla, su jungla

    def test_partidas_guardadas_con_la_regla_vieja_se_corrigen(self):
        import history
        tmp = tempfile.mkdtemp()
        gv = {"1": {"c": 58, "w": True, "r": "JUNGLE", "o": 11, "q": 420, "t": 1, "a": [], "p": []},
              "2": {"c": 1, "w": True, "r": "TOP", "o": 5, "q": 420, "t": 2, "a": [], "p": []},
              "3": {"c": 64, "w": True, "r": "JUNGLE", "o": 9, "q": 420, "t": 3, "a": [], "p": [], "rv": history.ROLE_V}}
        hv = {"1": {"id": "1", "c": 58, "r": "JUNGLE", "q": 420}, "2": {"id": "2", "c": 9, "r": "JUNGLE", "q": 450}}
        for f, d in (("games_x.json", gv), ("history_x.json", hv), ("history.json", hv)):
            json.dump(d, open(os.path.join(tmp, f), "w"))
        json.dump({"v": 1}, open(os.path.join(tmp, "history_owner.json"), "w"))
        json.dump({"1": 1}, open(os.path.join(tmp, "history_x.json.bak"), "w"))
        core._roles_1(tmp)
        g = json.load(open(os.path.join(tmp, "games_x.json")))
        self.assertEqual((g["1"]["r"], g["1"]["o"]), ("", 0))              # jungla sin comprobar: sin línea ni rival
        self.assertEqual((g["2"]["r"], g["2"]["o"]), ("TOP", 5))           # lo demás, intacto
        self.assertEqual((g["3"]["r"], g["3"]["o"]), ("JUNGLE", 9))        # lo ya comprobado con la regla nueva, intacto
        for f in ("history_x.json", "history.json"):
            self.assertEqual(json.load(open(os.path.join(tmp, f)))["1"]["r"], "")
        self.assertEqual(json.load(open(os.path.join(tmp, "history_owner.json"))), {"v": 1})

    def test_las_partidas_que_el_cliente_ya_no_lista_se_recalculan_con_su_detalle(self):
        import history
        tmp, antes = tempfile.mkdtemp(), (nucleo.CACHE, history.ACCOUNT)
        nucleo.CACHE, history.ACCOUNT = tmp, ""
        nucleo._DIAG["last"] = ""

        def detalle(gid, champ, s1, s2, item):
            yo = {"participantId": 1, "teamId": 100, "championId": champ, "spell1Id": s1, "spell2Id": s2,
                  "stats": {"win": True, "roleBoundItem": item, "kills": 1, "deaths": 1, "assists": 1}, "timeline": {"lane": "JUNGLE", "role": "NONE"}}
            rival = {"participantId": 2, "teamId": 200, "championId": 86, "spell1Id": 4, "spell2Id": 12,
                     "stats": {"win": False, "roleBoundItem": 1220}, "timeline": {"lane": "TOP", "role": "SOLO"}}
            return {"gameId": gid, "gameCreation": gid, "gameDuration": 1500, "queueId": 420, "participants": [yo, rival],
                    "participantIdentities": [{"participantId": 1, "player": {"puuid": "yo"}}, {"participantId": 2, "player": {"puuid": "otro"}}]}
        detalles = {"1": detalle(1, 58, 4, 14, 1220), "2": detalle(2, 11, 11, 4, 1209)}      # 1: toplane etiquetado como jungla; 2: jungla de verdad

        class Lcu:
            def __init__(self): self.pedidas = []
            def get(self, path, timeout=0):
                gid = path.rsplit("/", 1)[-1]
                self.pedidas.append(gid)
                if gid == "3": raise ConnectionError("cerrado")
                return detalles.get(gid)                                                     # el 4 ya no existe: None
        try:
            gc = {"1": {"c": 58, "w": True, "r": "", "o": 0, "q": 420, "t": 1, "a": [], "p": []},
                  "2": {"c": 11, "w": True, "r": "", "o": 0, "q": 420, "t": 2, "a": [], "p": []},
                  "4": {"c": 9, "w": True, "r": "JUNGLE", "o": 3, "q": 420, "t": 4, "a": [], "p": []},
                  "5": {"c": 5, "w": True, "r": "TOP", "o": 7, "q": 420, "t": 5, "a": [], "p": [], "rv": history.ROLE_V},   # ya al día: no se pide
                  "6": {"c": 5, "w": True, "r": "", "o": 0, "q": 450, "t": 6, "a": [], "p": []}}                          # ARAM: no cuenta
            lcu = Lcu()
            self.assertTrue(core._refresh_old_games(lcu, "yo", gc))
            self.assertEqual(lcu.pedidas, ["4", "2", "1"])                  # de la más reciente a la más antigua; el 5 y el 6 no se piden
            self.assertEqual((gc["1"]["r"], gc["1"]["o"], gc["1"]["rv"]), ("TOP", 86, history.ROLE_V))
            self.assertEqual((gc["2"]["r"], gc["2"]["rv"]), ("JUNGLE", history.ROLE_V))
            self.assertEqual(gc["4"]["r"], "JUNGLE")                        # sin detalle: se deja como está...
            self.assertEqual(gc["4"]["rv"], history.ROLE_V)                 # ...y no se vuelve a pedir
            self.assertEqual(gc["6"].get("rv"), None)
            self.assertFalse(core._refresh_old_games(lcu, "yo", gc))        # ya no queda nada pendiente
            self.assertEqual(lcu.pedidas, ["4", "2", "1"])
            hist = json.load(open(os.path.join(tmp, "history.json")))
            self.assertEqual((hist["1"]["r"], hist["2"]["r"]), ("TOP", "JUNGLE"))
            # si el cliente se cierra a mitad, se para sin marcar las que faltan
            gc2 = {"7": {"c": 1, "w": True, "r": "", "o": 0, "q": 420, "t": 7, "a": [], "p": []},
                   "3": {"c": 1, "w": True, "r": "", "o": 0, "q": 420, "t": 3, "a": [], "p": []}}
            core._refresh_old_games(Lcu(), "yo", gc2)
            self.assertEqual(gc2["3"].get("rv"), None)
        finally:
            nucleo.CACHE, history.ACCOUNT = antes

    def test_al_conectar_se_recalculan_las_partidas_de_la_ventana_del_cliente(self):
        import history
        from cliente_falso import ClienteFalso, YO
        tmp, antes = tempfile.mkdtemp(), (nucleo.CACHE, history.ACCOUNT)
        nucleo.CACHE, history.ACCOUNT = tmp, ""
        nucleo._DIAG["last"] = ""
        try:
            def juego(gid, champ, lane, s1, s2, item, queue=420):
                return {"gameId": gid, "gameCreation": gid, "gameDuration": 1500, "queueId": queue, "gameMode": "CLASSIC",
                        "gameType": "MATCHED_GAME", "participantIdentities": [{"participantId": 1, "player": {"puuid": YO}}],
                        "participants": [{"participantId": 1, "teamId": 100, "championId": champ, "spell1Id": s1, "spell2Id": s2,
                                          "stats": {"win": True, "kills": 1, "deaths": 1, "assists": 1, "roleBoundItem": item},
                                          "timeline": {"lane": lane, "role": "NONE"}}]}
            fake = ClienteFalso()
            fake.viejas = [juego(11, 58, "JUNGLE", 4, 14, 1220), juego(12, 11, "JUNGLE", 11, 4, 1209)]
            antiguo = {"11": {"c": 58, "w": True, "r": "JUNGLE", "o": 7, "q": 420, "t": 11, "a": [], "p": []},
                       "12": {"c": 11, "w": True, "r": "JUNGLE", "o": 7, "q": 420, "t": 12, "a": [], "p": []}}
            json.dump(antiguo, open(os.path.join(tmp, f"games_{YO}.json"), "w"))
            P = core.load_player_data(fake, {})
            g = json.load(open(os.path.join(tmp, f"games_{YO}.json")))
            self.assertEqual((g["11"]["r"], g["11"]["rv"]), ("TOP", history.ROLE_V))     # Renekton: toplane
            self.assertEqual((g["12"]["r"], g["12"]["rv"]), ("JUNGLE", history.ROLE_V))  # el que sí lleva Aplastar
            self.assertEqual(P["rstats"].get((58, "TOP")), [1, 1])
            self.assertNotIn((58, "JUNGLE"), P["rstats"])
            self.assertEqual(P["rstats"].get((11, "JUNGLE")), [1, 1])
            self.assertIn("pasa de «JUNGLE» a «TOP»", open(os.path.join(tmp, "diag.log"), encoding="utf-8").read())
            hist = json.load(open(os.path.join(tmp, f"history_{YO}.json")))
            self.assertEqual(hist["11"]["r"], "TOP")
        finally:
            nucleo.CACHE, history.ACCOUNT = antes
