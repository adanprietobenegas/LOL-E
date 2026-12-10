"""Tablero 5 contra 5, selector de rival y lo visto en partidas reales."""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import *  # noqa: F401,F403,E402
from base import setUpModule, tearDownModule  # noqa: F401,E402


class SelectorDeRival(unittest.TestCase):
    class Kit:
        champs = {157: {"name": "Yasuo"}, 23: {"name": "Tryndamere"}}

    def test_porcentaje_contra_cada_rival(self):
        import ui_opp
        filas = [{"name": "Yasuo", "wr": 49.6, "games": 500}, {"name": "Tryndamere", "wr": 42.0, "games": 10}]
        self.assertEqual(ui_opp.wr_vs(self.Kit, filas, 157), (49.6, 500))
        self.assertIsNone(ui_opp.wr_vs(self.Kit, filas, 23))        # menos de 20 partidas: sin datos
        self.assertIsNone(ui_opp.wr_vs(self.Kit, "cargando", 157))
        self.assertIsNone(ui_opp.wr_vs(self.Kit, filas, 999))


class TableroCincoContraCinco(unittest.TestCase):
    def test_rango_medio(self):
        import ui_vs
        oro4, plat1 = {"key": "GOLD", "div": "IV"}, {"key": "PLATINUM", "div": "I"}
        self.assertLess(ui_vs.rank_score(oro4), ui_vs.rank_score(plat1))
        self.assertEqual(ui_vs.score_rank((ui_vs.rank_score(oro4) + ui_vs.rank_score(plat1)) / 2)[0].split()[0] in ("Oro", "Platino"), True)
        self.assertEqual(ui_vs.score_rank(ui_vs.rank_score(plat1))[0], "Platino I")
        self.assertIsNone(ui_vs.rank_score(None))
        self.assertEqual(ui_vs.score_rank(ui_vs.rank_score({"key": "MASTER", "div": ""}))[0], "Maestro")   # las ligas altas no llevan división

    def test_etiquetas(self):
        import ui_vs
        x = {"cid": 5, "role": "TOP", "puuid": "p", "me": False}
        p = {"mastery": {5: 250000}, "stats": {"streak": 4, "otp": 5, "sr_n": 10}, "roles": ["JUNGLE"], "level": 200, "solo": {"key": "GOLD"}}
        textos = [t for t, _ in ui_vs.badges(p, x, set(), None)]
        self.assertIn("Maestría 250k", textos)
        self.assertIn("4 victorias seguidas", textos)
        self.assertIn("Fuera de su línea", textos)
        self.assertEqual(ui_vs.badges(None, x, {"p"}, None), [("Dúo contigo", "info")])
        nuevo = {"mastery": {99: 5000}, "stats": {}, "roles": [], "level": 200, "solo": {"key": "GOLD"}}
        self.assertIn("Primera vez con este campeón", [t for t, _ in ui_vs.badges(nuevo, x, set(), None)])
        sin_lista = {"mastery": {}, "stats": {}, "roles": [], "level": 200, "solo": {"key": "GOLD"}}
        self.assertEqual(ui_vs.badges(sin_lista, x, set(), None), [])            # sin maestrías leídas no se inventa «primera vez»
        con = {"mastery": {5: 30000}, "stats": {"champs": [{"c": 5, "n": 5, "w": 4, "kda": 3}]}, "roles": [], "level": 200, "solo": {"key": "GOLD"}}
        self.assertIn("Le va bien con él: 4V 1D", [t for t, _ in ui_vs.badges(con, x, set(), None)])
        con["stats"]["champs"][0].update(n=3, w=3)                               # con tres partidas no se dice nada
        self.assertEqual(ui_vs.badges(con, x, set(), None), [])
        self.assertIn(("Juntos 3V 2D", "good"), ui_vs.badges(None, x, set(), (5, 3)))

    def test_frase_resumen_del_analisis(self):
        import analysis
        its = [{"title": "Muertes evitables", "tone": "bad"}, {"title": "Visión baja", "tone": "bad"}, {"title": "Buen farmeo", "tone": "good"}]
        self.assertEqual(analysis.headline({"win": False}, its), "Derrota. Lo que más pesó: muertes evitables y visión baja. Lo mejor: buen farmeo.")
        self.assertEqual(analysis.headline({"win": True}, its), "Victoria. Lo mejor: buen farmeo. A mejorar: muertes evitables.")
        self.assertEqual(analysis.headline({"win": True}, its[:1]), "Victoria, aunque con cosas a mejorar: muertes evitables.")
        self.assertEqual(analysis.headline({"win": False}, []), "")


class NadieSeQuedaFueraDelTablero(unittest.TestCase):
    def reparto(self, roles):
        import ui_vs
        return ui_vs.lane_slots([({"role": r, "cid": i}, None) for i, r in enumerate(roles)])

    def test_cinco_lineas_normales(self):
        s = self.reparto(["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT"])
        self.assertEqual([s[k][0]["cid"] for k in ("TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT")], [0, 1, 2, 3, 4])

    def test_linea_repetida_o_vacia_no_esconde_a_nadie(self):
        for roles in (["TOP", "JUNGLE", "JUNGLE", "BOTTOM", "SUPPORT"], ["TOP", "", "MIDDLE", "BOTTOM", ""], ["", "", "", "", ""],
                      ["JUNGLE"] * 5, ["TOP", "JUNGLE", "MIDDLE", "BOTTOM", "SUPPORT", "TOP"]):
            s = self.reparto(roles)
            self.assertEqual(sorted(v[0]["cid"] for v in s.values()), list(range(len(roles))), roles)
        s = self.reparto(["TOP", "JUNGLE", "JUNGLE", "BOTTOM", "SUPPORT"])
        self.assertEqual((s["JUNGLE"][0]["cid"], s["MIDDLE"][0]["cid"]), (1, 2))   # el repetido ocupa la línea que quedaba libre


class VistoEnLaFlexDel30(unittest.TestCase):
    def test_el_aviso_de_compra_usa_la_pieza_con_los_objetos(self):
        import gui, inspect
        self.assertIn("buy_hint(self.kit,", inspect.getsource(gui.GUI.game_alerts))

    def test_la_penetracion_solo_si_es_tu_defensa(self):
        import live
        m = {"ad": 3000, "ap": 1000, "armor": 3000, "mr": 100}
        self.assertIn("penetración de armadura", live.reading(m, mine=1.0)[1])
        self.assertEqual(live.reading(m, mine=-1.0)[1], "Acumulan armadura: a tu daño mágico le afecta poco.")
        self.assertEqual(live.reading(m)[1], "Acumulan armadura.")

    def test_los_baneos_se_rellenan_con_tus_partidas_y_luego_el_parche(self):
        import ui_sections
        champs = {i: {"name": f"C{i}"} for i in range(1, 8)}
        P = {"oppr": {("TOP", 1): (1, 1), ("TOP", 2): (4, 2), ("TOP", 3): (3, 1), ("MIDDLE", 4): (1, 1)}}
        near = asesor.ban_near(champs, P, set(), "TOP")
        self.assertEqual([x[3] for x in near], [1, 2])
        r = {"ban_ideas": [], "ban_near": near, "meta_spare": [("C1", 55.0, 1), ("C5", 53.0, 5), ("C6", 52.0, 6)]}
        ideas, cerca, parche, _ = ui_sections.ban_fill(r, {2: "alguien"})
        self.assertEqual(([x[3] for x in cerca], [x[2] for x in parche]), ([], [1, 5, 6]))   # una sola derrota no desplaza al parche
        ideas, cerca, parche, _ = ui_sections.ban_fill(r, {})
        self.assertEqual(([x[3] for x in cerca], [x[2] for x in parche]), ([2], [1, 5]))       # con dos o más partidas, lo tuyo va delante
        r["meta_spare"] = []
        self.assertEqual([x[3] for x in ui_sections.ban_fill(r, {})[1]], [2, 1])               # sin datos del parche, también las de una partida
        r2 = {"ban_ideas": [], "ban_near": asesor.ban_near(champs, {"oppr": {("TOP", 5): (2, 1), ("TOP", 2): (4, 2)}}, set(), "TOP"), "meta_spare": [("C1", 55.0, 1), ("C6", 52.0, 6)]}
        self.assertEqual(([x[3] for x in ui_sections.ban_fill(r2, {})[1]], [x[2] for x in ui_sections.ban_fill(r2, {})[2]]), ([2], [1, 6]))   # «1 derrota de 2» no desplaza al parche

    def test_las_barras_frente_a_tu_media_dicen_lo_mismo_que_las_frases(self):
        import analysis
        cmp = {"kda": (1.4, 3.1), "cspm": (5.7, 7.6), "dpm": (902, 1168), "vpm": None, "scope": "champ", "n": 11}
        filas = analysis.average_rows(cmp)
        self.assertEqual([(f[0], f[3], f[4], f[5]) for f in filas],
                         [("KDA", "1,4", "3,1", "bad"), ("Súbditos por minuto", "5,7", "7,6", "dim"), ("Daño por minuto", "902", "1168", "dim")])
        self.assertEqual([f[5] for f in filas], [t for _, t in analysis.average_lines(cmp, "Urgot")])
        self.assertEqual(analysis.average_rows(None), [])


class MenuDePartidas(unittest.TestCase):
    def test_incluye_la_que_miras(self):
        from ui_analysis import menu_games
        games = [{"id": i} for i in range(30)]
        self.assertEqual([g["id"] for g in menu_games(games, 3)], list(range(15)))
        self.assertEqual([g["id"] for g in menu_games(games, 22)], list(range(15)) + [22])


class VistoEnLaPartidaDel29(unittest.TestCase):
    """Arreglos de la clasificatoria en dúo observada el 29/11/2026."""

    def test_no_se_propone_banear_lo_que_juega_tu_duo_y_se_dice(self):
        import ui_sections as s
        r = {"ban_ideas": [("Yone", 1, 3, 777)], "meta_bans": [("Kayle", 53.0, 10), ("Singed", 52.9, 27)],
             "meta_spare": [("Kayle", 53.0, 10), ("Singed", 52.9, 27), ("Garen", 52.0, 86), ("Teemo", 51.0, 17), ("Jax", 50.5, 24)]}
        ideas, threats, skipped = s.ban_lists(r, {777: "Andr3s", 27: "Andr3s"})
        self.assertEqual((ideas, [x[0] for x in threats]), ([], ["Kayle", "Garen", "Teemo"]))   # se rellena hasta tres
        self.assertEqual(s.skipped_text(skipped), "No te propongo Yone ni Singed: los juega Andr3s.")
        ideas, threats, skipped = s.ban_lists(r, {})
        self.assertEqual((len(ideas), [x[0] for x in threats], s.skipped_text(skipped)), (1, ["Kayle", "Singed"], ""))

    def test_tipo_de_grupo(self):
        import duo
        self.assertEqual([duo.party_kind(n) for n in range(6)], ["solo", "duo", "trio", "group", "full", "full"])
        self.assertEqual(duo.party_title(4), "TU EQUIPO ES UN GRUPO")
        self.assertEqual(duo.party_title(0), "")

    def test_filas_del_grupo_ordenadas_por_partidas_juntos(self):
        import duo
        orig = duo.stats
        try:
            duo.stats = lambda cache, pu: {"a": None, "b": {"n": 9}, "c": {"n": 4}}[pu]
            self.assertEqual([r["puuid"] for r in duo.party_rows("x", ["a", "c", "b"])], ["b", "c", "a"])
        finally:
            duo.stats = orig

    def test_la_tarjeta_del_duo_solo_con_una_persona(self):
        import ui_sections as s
        m = lambda party, enemies=(): s.DuoCard.mates(None, {"r": {"mode": {"kind": "sr"}, "party": party, "enemy_cells": [{"puuid": e} for e in enemies]}})
        self.assertEqual(m(["a"]), ["a"])
        self.assertEqual(m(["a", "b"]), ["a", "b"])                             # Flexible de 3: dos compañeros
        self.assertEqual(len(m(["a", "b", "c", "d"])), 4)                         # equipo entero en grupo
        self.assertEqual(m([]), [])
        self.assertEqual(m(["a", "b"], ["b"]), ["a"])                           # quien está en el otro equipo (personalizada) no cuenta

    def test_el_rival_real_sale_de_la_linea_en_vivo(self):
        import live
        snap = {"players": [{"me": True, "team": "CHAOS", "pos": "TOP", "cid": 6}, {"me": False, "team": "ORDER", "pos": "MIDDLE", "cid": 777},
                            {"me": False, "team": "ORDER", "pos": "TOP", "cid": 245}]}
        self.assertEqual(live.lane_rival(snap), 245)
        snap["players"][1]["pos"] = "TOP"
        self.assertEqual(live.lane_rival(snap), 0)                                # dos en la línea: no se adivina
        self.assertEqual(live.lane_rival({"players": [{"me": True, "team": "ORDER", "pos": "", "cid": 1}]}), 0)

    def test_al_cambiar_de_division_no_se_repite_el_rango(self):
        import analysis
        lp = {"d": 22, "now": 17, "tier": "Esmeralda IV", "move": "Platino I → Esmeralda IV"}
        self.assertEqual(analysis.rank_text(lp), "Platino I → Esmeralda IV · 17 PL")
        self.assertEqual(analysis.rank_text({**lp, "move": ""}, "ahora "), "ahora Esmeralda IV · 17 PL")

    def test_el_objetivo_de_subditos_no_sale_de_apoyo_ni_de_jungla(self):
        import patrones
        p = {"clave": "farmeo_10"}
        self.assertIsNone(patrones.goal(p, "SUPPORT"))
        self.assertIsNone(patrones.goal(p, "JUNGLE"))
        self.assertIn("súbditos", patrones.goal(p, "TOP"))
        self.assertIn("súbditos", patrones.goal(p))
        self.assertTrue(patrones.goal({"clave": "oro_15"}, "SUPPORT"))

    def test_el_boton_de_arriba_envia_la_pagina_que_se_ve(self):
        import runesend, ui_build
        old = runesend.page_body
        runesend.page_body = lambda name, rn, rd: None if rn == "mala" else {}
        key = (1, "top", None)
        d = {"rune_pages": [{"label": "Más usada", "runes": "a"}, {"label": "Mayor % de victorias", "runes": "b"}]}
        try:
            champs = {1: {"name": "X"}}
            self.assertEqual(ui_build.current_page(champs, 1, d, {}, key)["runes"], "a")
            ui_build._RUNE_PICK[key] = "Mayor % de victorias"
            self.assertEqual(ui_build.current_page(champs, 1, d, {}, key)["runes"], "b")
            self.assertIsNone(ui_build.current_page(champs, 1, {"runes": "mala"}, {}, key))
            self.assertIsNone(ui_build.current_page(champs, 1, {}, {}, key))
        finally:
            runesend.page_body = old
            ui_build._RUNE_PICK.pop(key, None)

    def test_se_pueden_ver_mas_recomendaciones(self):
        import ui_sections as s
        recs = s.Recs.__new__(s.Recs)
        recs.ui = type("U", (), {"conf": {"compact": True, "top_n": 5, "filters": {}}})()
        recs.r = {"mode": {"kind": "aram"}, "cands": [{"cid": i, "score": 100 - i} for i in range(20)]}
        recs.extra, recs.render = 0, lambda *a: None
        recs.sel = 4
        self.assertEqual([c["cid"] for c in recs.visible()], [0, 1, 2])
        self.assertEqual([c["cid"] for c in recs.ideas(4)], [3, 4, 5, 6])
        recs.show_more(5)
        self.assertEqual((len(recs.visible()), recs.ideas(2)[0]["cid"]), (8, 8))
        recs.show_more(0)
        self.assertEqual((len(recs.visible()), recs.sel), (3, 0))

    def test_segun_tu_equipo_solo_pinta_lo_que_puedes_elegir(self):
        """09/12/2026: el bloque no sale sin situaciones y solo enseña campeones que pasan tus filtros (los que están en la lista visible)."""
        import ui_sections as s
        recs = s.Recs.__new__(s.Recs)
        recs.ui = mock.MagicMock()
        recs.ui.acc = "#fff"
        recs.dyn, recs.width = object(), 900
        recs.pct_text = lambda c: "50"
        recs.r = {"situaciones": []}
        recs.pool = lambda: [{"cid": 1, "why": []}, {"cid": 2, "why": ["cubre la falta de daño mágico"]}]
        recs.situaciones()
        recs.ui.frame.assert_not_called()
        recs.r = {"situaciones": [{"clave": "dano_mag", "texto": "A tu equipo apenas le queda daño mágico", "cids": [9]}]}
        recs.situaciones()
        recs.ui.frame.assert_not_called()                 # el 9 no pasa tus filtros: no se enseña
        recs.r = {"situaciones": [{"clave": "dano_mag", "texto": "A tu equipo apenas le queda daño mágico", "cids": [9, 2]}]}
        recs.situaciones()
        self.assertEqual(recs.ui.champ.call_count, 1)
        self.assertEqual(recs.ui.champ.call_args[0][1], 2)

    def test_ir_a_un_campeon_de_segun_tu_equipo_amplia_lo_visible(self):
        import ui_sections as s
        recs = s.Recs.__new__(s.Recs)
        recs.ui = type("U", (), {"conf": {"compact": True, "top_n": 5, "filters": {}}})()
        recs.r = {"mode": {"kind": "aram"}, "cands": [{"cid": i, "score": 100 - i} for i in range(20)]}
        recs.extra, recs.sel, repintado = 0, 0, []
        recs.render = lambda fade=False: repintado.append(fade)
        recs.ir_a({"cid": 1})                  # ya se ve: solo se mueve la selección
        self.assertEqual((recs.sel, recs.extra), (1, 0))
        recs.ir_a({"cid": 6})                  # fuera de los 3 visibles: se enseñan hasta él
        self.assertEqual((recs.sel, len(recs.visible())), (6, 7))
        recs.ir_a({"cid": 999})                # no está entre tus recomendaciones: no hace nada
        self.assertEqual(recs.sel, 6)
        self.assertEqual(len(repintado), 2)

    def test_el_rival_probable_solo_si_esta_claro(self):
        old = asesor.lane_share
        reparto = {1: 0.97, 2: 0.05, 3: 0.55, 4: 0.30, 5: 0.65}
        asesor.lane_share = lambda cid, role: reparto.get(cid, 0.0)
        try:
            self.assertEqual(asesor.likely_opponent([2, 1, 99], "JUNGLE"), 1)
            self.assertEqual(asesor.likely_opponent([1], "JUNGLE"), 1)
            self.assertEqual(asesor.likely_opponent([3, 2], "JUNGLE"), 0)       # ninguno llega al 60 %
            self.assertEqual(asesor.likely_opponent([5, 4], "JUNGLE"), 0)       # hay otro candidato
            self.assertEqual(asesor.likely_opponent([], "JUNGLE"), 0)
        finally:
            asesor.lane_share = old

    def test_el_objetivo_sale_de_tu_linea_y_tu_campeon(self):
        import patrones

        def partida(role, champ, win, cs, vis, n):
            serie = lambda v: [v] * 21
            yo = {"pid": 1, "champ": champ, "team": 100, "role": role, "cs_s": serie(cs[0]), "gold_s": serie(1000), "xp_s": serie(1), "lvl_s": serie(1),
                  "cs": 0, "gold": 0, "lvl": 1, "vision": vis[0]}
            el = {**yo, "pid": 2, "champ": 99, "team": 200, "cs_s": serie(cs[1]), "vision": vis[1]}
            return {"gid": n, "queue": 420, "me": 1, "team": 100, "win": win, "players": {"1": yo, "2": el}, "kills": [], "minutes": [float(i) for i in range(21)]}
        jungla = [partida("JUNGLE", 5, False, (40, 70), (10, 10), i) for i in range(6)] + [partida("JUNGLE", 5, True, (70, 60), (10, 10), 10 + i) for i in range(6)]
        apoyo = [partida("SUPPORT", 7, False, (10, 10), (20, 60), 30 + i) for i in range(6)] + [partida("SUPPORT", 7, True, (10, 10), (60, 60), 40 + i) for i in range(6)]
        arriba = [partida("TOP", 8, False, (40, 70), (10, 10), 50 + i) for i in range(6)] + [partida("TOP", 8, True, (70, 60), (10, 10), 60 + i) for i in range(6)]
        todo = jungla + apoyo + arriba
        j, a, t = (patrones.find_for(todo, r) for r in ("JUNGLE", "SUPPORT", "TOP"))
        self.assertEqual((j["clave"], a["clave"], t["clave"]), ("jungla_10", "vision_apoyo", "farmeo_10"))
        self.assertTrue(patrones.goal(j, "JUNGLE").startswith("Tu objetivo de jungla: "))
        self.assertTrue(patrones.goal(a, "SUPPORT").startswith("Tu objetivo de apoyo: "))
        c = patrones.find_for(todo, "TOP", 8)
        self.assertTrue(patrones.goal(c, "TOP", "Urgot").startswith("Tu objetivo con Urgot: "))
        self.assertIsNone(patrones.goal(j, "TOP"))                                # un objetivo de jungla no sale en superior
        pocas = patrones.find_for(arriba, "MIDDLE")                               # sin partidas de central: las de tus otras líneas
        self.assertEqual((pocas["clave"], pocas["ambito"]), ("farmeo_10", "lineas"))
        self.assertIsNone(patrones.find_for(arriba, "JUNGLE"))                    # lo de superior no se le pone al jungla
        self.assertIn("jungla rival", patrones.goal({"clave": "oro_15"}, "JUNGLE"))
        self.assertIsNotNone(patrones.result(jungla[0], j))

    def test_la_guia_de_jungla_no_habla_de_subditos_ni_de_torre(self):
        import guide
        filas = [("Nivel 1", "Llegas con ventaja física al primer cruce de súbditos.", "good"),
                 ("Velocidad", "él decide más fácilmente si pelea; no te alejes de tu torre sin visión.", "bad")]
        jungla = " ".join(f[1] for f in guide.for_lane(filas, "jungle"))
        self.assertNotIn("súbditos", jungla)
        self.assertNotIn("torre", jungla)
        self.assertEqual(guide.for_lane(filas, "top"), filas)

    def test_el_nombre_del_duo_se_sabe_desde_la_sala(self):
        import players
        pedidos = []

        class Cliente:
            def get(self, ruta, **_k):
                pedidos.append(ruta)
                if "lobby" in ruta:
                    return {"members": [{"puuid": "yo"}, {"puuid": "duo-x"}]}
                return {"gameName": "Andr3s"}
        try:
            self.assertEqual(players.lobby_party(Cliente(), "yo"), {"duo-x"})
            players.lobby_party(Cliente(), "yo")
            self.assertEqual(players.NAMES["duo-x"], "Andr3s")
            self.assertEqual(sum("summoners" in p for p in pedidos), 1)           # una sola vez
        finally:
            players.NAMES.pop("duo-x", None)
