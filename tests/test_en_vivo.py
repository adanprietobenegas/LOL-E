"""La partida en vivo, los objetos y las compras."""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import *  # noqa: F401,F403,E402
from base import setUpModule, tearDownModule  # noqa: F401,E402


class ConjuntoDeObjetos(unittest.TestCase):
    def test_make_set_y_merge_conservan_los_ajenos(self):
        s = itemset.make_set("lole-238-middle", "LOL-E · Zed", 238, [("Inicio", [1055, 2003]), ("Vacío", [])])
        self.assertEqual(s["associatedChampions"], [238])
        self.assertEqual(len(s["blocks"]), 1)                      # los bloques vacíos no se envían
        self.assertEqual(s["blocks"][0]["items"][0], {"id": "1055", "count": 1})
        ajeno = {"uid": "otro", "title": "mío"}
        viejo = {"uid": "lole-238-middle", "title": "viejo"}
        out = itemset.merge([ajeno, viejo], s)
        self.assertIn(ajeno, out)
        self.assertEqual([x["title"] for x in out if x["uid"] == "lole-238-middle"], ["LOL-E · Zed"])

    def test_merge_limita_los_de_lole(self):
        existentes = [{"uid": f"lole-{i}-top", "title": str(i)} for i in range(30)]
        nuevo = itemset.make_set("lole-999-top", "n", 999, [("a", [1])])
        self.assertEqual(len([x for x in itemset.merge(existentes, nuevo) if x["uid"].startswith("lole-")]), itemset.KEEP)

    def test_archivo_del_juego_y_comprobacion_de_copia(self):
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, "Config"))
        conf = {"lol_path": d}
        path = itemset.write_game_file(conf, "MonkeyKing", "LOL-E Wukong", [("Inicio", [1055, 2003]), ("Vacío", [])])
        j = json.load(open(path, encoding="utf-8"))
        self.assertEqual((j["map"], j["mode"], j["type"]), ("SR", "any", "custom"))
        self.assertEqual(len(j["blocks"]), 1)
        self.assertFalse(itemset.client_copied(conf, "MonkeyKing", "lole-62-top", wait=0.3))
        with open(os.path.join(os.path.dirname(path), "RIOT_ItemSet_1.json"), "w") as f:
            f.write('{"uid":"lole-62-top"}')
        self.assertTrue(itemset.client_copied(conf, "MonkeyKing", "lole-62-top", wait=0.3))


class HuecosDeObjeto(unittest.TestCase):
    class Kit:
        items = {1: {"t": ["Boots"]}, 2: {"t": ["Damage"]}, 3: {"t": ["Damage"]}}

    def labels(self, it):
        import ui_build
        return ui_build.slot_labels(self.Kit, it)

    def test_botas_entre_los_principales(self):
        self.assertEqual(list(self.labels({"core": [2, 1, 3], "i4": [2], "i5": [2], "i6": [2]}).values()),
                         ["3.º objeto", "4.º objeto", "5.º objeto"])

    def test_sin_botas_en_los_principales(self):
        self.assertEqual(list(self.labels({"core": [2, 3, 2], "i4": [2], "i5": [2], "i6": [2]}).values()),
                         ["4.º objeto", "5.º objeto", "6.º objeto"])

    def test_botas_en_el_primer_hueco(self):
        r = self.labels({"core": [2, 3, 2], "i4": [1], "i5": [2], "i6": [2]})
        self.assertEqual(list(r.values()), ["Con las botas", "4.º objeto", "5.º objeto"])


class TemporizadorDelBaron(unittest.TestCase):
    def test_avisa_cerca_del_spawn_y_tras_una_muerte(self):
        import live
        s = lambda t, kills=(): {"mode": "CLASSIC", "t": t, "baron_kills": list(kills), "teams": {"ORDER": {"grubs": 3}}}   # larvas ya matadas: aquí solo cuenta el Barón
        self.assertIsNone(live.timers(s(600)))                                   # lejos
        self.assertIn("aparece en 45 s", live.timers(s(1155)))
        self.assertIn("disponible", live.timers(s(1230)))
        self.assertIsNone(live.timers(s(1600)))                                  # hace mucho que debería haber salido: se calla
        self.assertIn("reaparece en 50 s", live.timers(s(1510, [1200])))         # murió a los 20:00: vuelve a los 26:00 (1560)
        self.assertIsNone(live.timers(s(1300, [1200])))                          # aún falta mucho
        self.assertIsNone(live.timers({"mode": "ARAM", "t": 1190}))              # ARAM no tiene Barón

    def test_dragon(self):
        import live
        s = lambda t, dk=(): {"mode": "CLASSIC", "t": t, "drake_kills": list(dk), "baron_kills": [], "teams": {"ORDER": {"grubs": 3}}}
        self.assertIn("dragón aparece en 20 s", live.timers(s(280)))
        self.assertIn("reaparece en 30 s", live.timers(s(870, [(600, "Fire")])))
        self.assertIsNone(live.timers(s(700, [(600, "Fire")])))
        four = [(300, "Fire"), (700, "Water"), (1100, "Earth"), (1500, "Air")]
        con_alma = lambda t, dk: {**s(t, dk), "teams": {"ORDER": {"dragons": 4}, "CHAOS": {"dragons": 0}}}
        repartidos = lambda t, dk: {**s(t, dk), "teams": {"ORDER": {"dragons": 2}, "CHAOS": {"dragons": 2}}}
        self.assertIsNone(live.timers(con_alma(1790, four)))                 # con el alma tomada (4 de un equipo) no se avisa
        self.assertIn("reaparece", live.timers(repartidos(1790, four)) or "")    # 2-2: nadie tiene el alma y el dragón sigue reapareciendo

    def test_inhibidores(self):
        import live
        s = lambda t, kills, me="ORDER": {"mode": "CLASSIC", "t": t, "me_team": me, "inhib_kills": kills, "teams": {"ORDER": {"heralds": 1, "grubs": 3}, "CHAOS": {}}}
        self.assertIn("Tu inhibidor reaparece en 3:20 min", live.timers(s(1000, [(900.0, "ORDER")])))
        self.assertIn("Un inhibidor rival reaparece en 4:00 min", live.timers(s(1000, [(940.0, "CHAOS")])))
        self.assertNotIn("inhibidor", live.timers(s(1300, [(900.0, "ORDER")])) or "")      # ya reapareció
        d = {"allPlayers": [{"championName": "Ahri", "team": "ORDER", "scores": {}, "items": []}], "activePlayer": {},
             "events": {"Events": [{"EventName": "InhibKilled", "EventTime": 905.0, "InhibKilled": "Inhib_TOrder_L1_P1_1234", "KillerName": "x"}]}, "gameData": {"gameTime": 1000, "gameMode": "CLASSIC"}}
        self.assertEqual(live.summarize(d, {})["inhib_kills"], [(905.0, "ORDER")])          # de qué equipo era (no de quien lo mató)

    def test_heraldo(self):
        import live
        s = lambda t, h=0: {"mode": "CLASSIC", "t": t, "teams": {"ORDER": {"heralds": h, "grubs": 3}, "CHAOS": {"heralds": 0, "grubs": 0}}}
        self.assertIn("Heraldo de la Grieta aparece en 30 s", live.timers(s(870)))
        self.assertIn("sigue en el mapa hasta el minuto 19:45", live.timers(s(1000)))
        self.assertIsNone(live.timers(s(1000, 1)))             # ya lo han matado
        self.assertNotIn("Heraldo", live.timers(s(1190)) or "")   # ya se fue (y ahora toca el aviso del Barón)
        self.assertIsNone(live.timers(s(600)))                 # aún falta mucho

    def test_larvas_del_vacio(self):
        import live
        s = lambda t, grubs=0: {"mode": "CLASSIC", "t": t, "teams": {"ORDER": {"grubs": grubs}, "CHAOS": {"grubs": 0}}}
        self.assertIn("aparecen en 30 s", live.timers(s(450)))
        self.assertIn("hasta el minuto 14:45", live.timers(s(600)))
        self.assertIsNone(live.timers(s(600, 3)))          # ya las han matado
        self.assertNotIn("larvas", live.timers(s(900)) or "")   # ya se fueron

    def test_resumen_trae_las_muertes_del_baron(self):
        import live
        d = {"allPlayers": [{"championName": "Ahri", "team": "ORDER", "scores": {}, "items": []}], "activePlayer": {},
             "events": {"Events": [{"EventName": "BaronKill", "EventTime": 1250.5, "KillerName": "x"}]}, "gameData": {"gameTime": 1300, "gameMode": "CLASSIC"}}
        self.assertEqual(live.summarize(d, {})["baron_kills"], [1250.5])


class BloqueEnVivoRobusto(unittest.TestCase):
    def test_dos_jugadores_con_el_mismo_nombre_y_distinta_etiqueta(self):
        import live
        pl = lambda team, rid, name, champ: {"championName": champ, "team": team, "riotId": rid, "summonerName": rid, "riotIdGameName": name, "scores": {}, "items": []}
        d = {"allPlayers": [pl("ORDER", "Ahri#EUW", "Ahri", "Garen"), pl("CHAOS", "Ahri#1234", "Ahri", "Darius")],
             "activePlayer": {"riotId": "Ahri#1234", "summonerName": "Ahri#1234", "riotIdGameName": "Ahri"}, "gameData": {"gameTime": 100, "gameMode": "CLASSIC"}}
        r = live.summarize(d, {})
        self.assertEqual([p["me"] for p in r["players"]], [False, True])              # tú eres el de la etiqueta completa
        d["events"] = {"Events": [{"EventName": "DragonKill", "EventTime": 400.0, "KillerName": "Ahri#1234", "DragonType": "Fire"}]}
        r2 = live.summarize(d, {})
        self.assertEqual((r2["teams"]["CHAOS"]["dragons"], r2["teams"]["ORDER"]["dragons"]), (1, 0))   # el dragón es del de la etiqueta completa, no del otro «Ahri»
        d["activePlayer"] = {"riotIdGameName": "Ahri"}                                  # solo el nombre corto y dos jugadores lo llevan: no se sabe quién eres
        self.assertEqual([p["me"] for p in live.summarize(d, {})["players"]], [False, False])

    def test_iconos_que_no_existen_no_se_piden_en_bucle(self):
        import augments
        augments._tried.clear()
        orig_find, orig_icon = augments.cliente_lcu.find_client, augments.icon_path
        llamadas = []
        augments.cliente_lcu.find_client = lambda conf: (_ for _ in ()).throw(OSError("sin cliente"))
        augments.icon_path = lambda i: None
        try:
            t = augments.fetch_icons([991, 992], {}, done=lambda: llamadas.append(1))
            t.join(5)
            self.assertIsNone(augments.fetch_icons([991, 992], {}, done=lambda: llamadas.append(1)))   # ya intentados: no hay hilo nuevo
            self.assertEqual(llamadas, [])                                                              # y sin iconos nuevos no se repinta nada
        finally:
            augments.cliente_lcu.find_client, augments.icon_path = orig_find, orig_icon
            augments._tried.clear()

    def test_el_plan_de_otro_campeon_no_da_build(self):
        import ui_live
        class UI:
            champs = {1: {"icon": "Garen"}, 2: {"icon": "Ahri"}}
            items = {1: {}}
        snap = {"players": [{"me": True, "cid": 2}]}
        self.assertIsNone(ui_live._my_build(UI(), snap, {"cid": 1, "role": "TOP", "kind": "sr"}))


class VistoConLa134(unittest.TestCase):
    def test_la_practica_no_sale_ni_cuenta(self):
        import history
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "h.json")
            with open(p, "w", encoding="utf-8") as f:
                json.dump({"1": {"id": "1", "t": 2, "gm": "PRACTICETOOL", "q": 3140}, "2": {"id": "2", "t": 1, "gm": "CLASSIC", "q": 420}}, f)
            self.assertEqual([e["id"] for e in history.load_all(p, os.path.join(tmp, "no.json"))], ["2"])

    def test_sin_ver_los_objetos_del_rival_no_se_compara(self):
        import live
        ps = [{"team": "ORDER", "value": 500}, {"team": "CHAOS", "value": 400}, {"team": "CHAOS", "value": 0}]
        self.assertTrue(live.unseen(ps, "CHAOS"))
        self.assertFalse(live.unseen(ps, "ORDER"))
        p = {"level": 1, "value": 500, "k": 0, "d": 0, "a": 0}
        txt = live.duel_line(p, {**p, "value": 0})
        self.assertIn("objetos sin ver", txt)
        self.assertNotIn("delante", txt)

    def test_en_tu_turno_la_recomendacion_va_antes_que_el_duo(self):
        import gui
        orden = gui.GUI.ORDERS["myturn"]
        self.assertLess(orden.index("recs"), orden.index("duo"))
        self.assertEqual(sorted(orden), sorted(gui.GUI.ORDERS["pick"]))


class EmblemaDeLinea(unittest.TestCase):
    def test_se_dibujan_enteros_y_distintos(self):
        import line_art
        colores = ((200, 170, 110), (166, 179, 195), (27, 44, 70), (46, 66, 90))
        vistos = set()
        for r in line_art.ROLES:
            for t in (0.0, 0.5, 1.0):
                im = line_art.emblem(r, 56, *colores, t=t)
                self.assertEqual((im.size, im.mode), ((56, 56), "RGBA"))
            vistos.add(im.tobytes())
        self.assertEqual(len(vistos), 5)


class BuildsParecidas(unittest.TestCase):
    """Varias builds casi iguales: un hueco (i4, i5, i6) admite varias opciones y la ventana de «siguiente objeto» no se queda en la que no vas a comprar."""
    ITEMS = {i: {"n": f"Objeto {i}", "g": 3000, "t": []} for i in (1, 2, 3, 10, 11, 12, 13, 14, 99, 3041)}
    BUILD = {"core": [1, 2, 3], "i4": [10, 11, 3041], "i5": [12, 10], "i6": [13, 14]}
    STATS = {"i4": [{"id": 3041, "wr": 80.0, "games": 900}, {"id": 10, "wr": 54.0, "games": 1000}, {"id": 11, "wr": 53.4, "games": 900}],
             "i5": [{"id": 12, "wr": 55.0, "games": 800}, {"id": 10, "wr": 54.0, "games": 700}],
             "i6": [{"id": 13, "wr": 52.0, "games": 500}, {"id": 14, "wr": 49.0, "games": 450}]}

    def plan(self, build=None, stats=None):
        import shopping
        return shopping.build_plan(build or self.BUILD, lambda i: False, lambda i: False, lambda i: i, self.STATS if stats is None else stats)

    def compra(self, inv, palette=(), **kw):
        import shopping
        order, slots = self.plan()
        return shopping.next_purchase(order, list(inv), 0, self.ITEMS, slots=slots, palette=palette, **kw)

    def test_el_orden_y_los_huecos(self):
        order, slots = self.plan()
        self.assertEqual(order, [1, 2, 3, 10, 12, 13])
        self.assertEqual([(s["slot"], s["first"]) for s in slots], [("i4", 10), ("i5", 12), ("i6", 13)])
        self.assertNotIn(3041, slots[0]["opts"])                                                # Mejai, vetado

    def test_si_la_mejor_opcion_ya_esta_en_otro_hueco_se_usa_la_siguiente(self):
        build = {"core": [1, 2, 3], "i4": [10, 11], "i5": [10, 12], "i6": [13]}
        order, slots = self.plan(build, {})
        self.assertEqual(order, [1, 2, 3, 10, 12, 13])                                          # antes el hueco 5 se perdía y la build quedaba corta

    def test_las_opciones_con_muy_pocas_partidas_se_descartan(self):
        import shopping
        stats = {"i4": [{"id": 10, "wr": 70.0, "games": 20}, {"id": 11, "wr": 54.0, "games": 900}]}
        opts, eq = shopping.slot_options({"i4": [10, 11]}, stats, "i4", lambda i: False, lambda i: False)
        self.assertEqual(opts, [11])

    def test_equivalentes_solo_si_se_parecen_y_tienen_muestra(self):
        _o, slots = self.plan()
        self.assertEqual([r[0] for r in slots[0]["eq"]], [10, 11])                              # 54,0 y 53,4: a menos de 1,5 puntos
        self.assertEqual([r[0] for r in slots[2]["eq"]], [13])                                  # 52,0 y 49,0: no
        stats = {"i4": [{"id": 10, "wr": 54.0, "games": 10000}, {"id": 11, "wr": 53.9, "games": 300}]}
        self.assertEqual([r[0] for r in self.plan(self.BUILD, stats)[1][0]["eq"]], [10])        # 300 de 10.000: casi nadie la compra

    def test_haber_terminado_otra_opcion_del_hueco_lo_da_por_cubierto(self):
        r = self.compra([1, 2, 3, 11])                                                          # compras la 2.ª opción del hueco 4
        self.assertEqual(r["id"], 12)                                                           # y la ventana pasa al hueco 5, no insiste con la 10
        self.assertEqual(self.compra([1, 2, 3])["id"], 10)

    def test_las_alternativas_equivalentes_se_ofrecen(self):
        r = self.compra([1, 2, 3])
        self.assertEqual([a[0] for a in r["alts"]], [11])
        self.assertEqual(r["alts"][0][1:], (53.4, 900))
        self.assertEqual(self.compra([1, 2, 3], pin=11)["alts"][0][0], 10)                       # si fijas la otra, sale la de la web
        self.assertEqual(self.compra([1])["alts"], [])                                           # un objeto del núcleo no tiene alternativas

    def test_un_objeto_habitual_ajeno_a_la_build_ocupa_el_hueco_del_nucleo(self):
        self.assertEqual(self.compra([1, 99], palette=[99])["id"], 3)                           # sustituiste el 2.º del núcleo: no se te pide
        self.assertIsNone(self.compra([1, 2, 3, 10, 12, 99], palette=[99]))                     # con el núcleo hecho, ocupa el último hueco: build completa

    def test_un_objeto_situacional_ocupa_el_ultimo_hueco(self):
        r = self.compra([99])                                                                    # no es de la build ni habitual: se queda el último hueco libre
        self.assertEqual(r["id"], 1)
        self.assertIsNone(self.compra([1, 2, 3, 10, 12, 99]))                                    # y con cinco hechos más ese, no queda nada que pedir

    def test_un_hueco_con_muestra_pequena_no_se_pierde(self):
        build = {"core": [1, 2, 3], "i4": [10, 11], "i5": [10, 12], "i6": [13]}
        stats = {"i4": [{"id": 10, "wr": 54.0, "games": 900}], "i5": [{"id": 12, "wr": 60.0, "games": 9}]}      # la del hueco 5 tiene solo 9 partidas y la otra ya está en el 4
        self.assertEqual(self.plan(build, stats)[0], [1, 2, 3, 10, 12, 13])

    def test_las_alternativas_no_son_objetos_de_otro_hueco_ni_se_duplican_en_despues(self):
        build = {"core": [1, 2, 3], "i4": [10, 11], "i5": [10, 12], "i6": [13]}
        stats = {"i4": [{"id": 10, "wr": 54.0, "games": 900}, {"id": 11, "wr": 53.8, "games": 880}], "i5": [{"id": 10, "wr": 55.0, "games": 800}, {"id": 12, "wr": 54.5, "games": 700}]}
        import shopping
        order, slots = self.plan(build, stats)                                                   # hueco 4 = 10; el 5 no puede repetir el 10: usa el 12
        self.assertEqual(order, [1, 2, 3, 10, 12, 13])
        r = shopping.next_purchase(order, [1, 2, 3], 0, self.ITEMS, slots=slots)
        self.assertEqual(r["id"], 10)
        self.assertEqual([a[0] for a in r["alts"]], [11])
        r = shopping.next_purchase(order, [1, 2, 3, 11], 0, self.ITEMS, slots=slots)              # con la otra opción del 4 hecha, el siguiente es el del hueco 5
        self.assertEqual(r["id"], 12)
        r = shopping.next_purchase(order, [1, 2, 3, 10], 0, self.ITEMS, slots=slots)              # con el 10 hecho, el objetivo es el del hueco 5 y NO se le ofrece el 11 (alternativa del 4)
        self.assertEqual(r["id"], 12)
        self.assertNotIn(11, [a[0] for a in r["alts"]])
        r = shopping.next_purchase(order, [1, 2, 3], 0, self.ITEMS, pin=11, slots=slots)
        self.assertEqual(r["id"], 11)
        self.assertIn(10, [a[0] for a in r["alts"]])
        self.assertNotIn(10, r["upcoming"])                                                      # la propuesta de la web sale en «O también», no también en «Después»

    def test_el_objeto_fijado_caduca_si_compras_otro_terminado(self):
        import ui_live
        ui_live.reset_choice()
        ui_live._choice({"t": 100}, {"cid": 7})
        ui_live.CHOICE["pin"] = 11
        inv = [1, 2]
        self.assertEqual(ui_live.pin_vigente(inv, self.ITEMS), 11)                               # primera consulta: se apunta cuántos llevas
        self.assertEqual(ui_live.pin_vigente(inv + [3], self.ITEMS), 0)                          # terminaste otro objeto: ya no vas a por el fijado
        ui_live.CHOICE["pin"] = 11
        self.assertEqual(ui_live.pin_vigente(inv, self.ITEMS), 11)
        ui_live.reset_choice()

    def test_sin_huecos_todo_funciona_como_antes(self):
        import shopping
        order, _s = self.plan()
        self.assertEqual(shopping.next_purchase(order, [1, 2, 3, 11], 0, self.ITEMS)["id"], 10)


class CambiarDeObjeto(unittest.TestCase):
    ITEMS = {1: {"n": "A", "g": 3000, "t": [], "from": [10, 11]}, 2: {"n": "B", "g": 3200, "t": [], "from": [20]}, 3: {"n": "C", "g": 2800, "t": [], "from": [30]},
             10: {"n": "a1", "g": 1000, "t": []}, 11: {"n": "a2", "g": 400, "t": []}, 20: {"n": "b1", "g": 1300, "t": []}, 30: {"n": "c1", "g": 900, "t": []}}

    def compra(self, inv=(), **kw):
        import shopping
        return shopping.next_purchase([1, 2], list(inv), 0, self.ITEMS, **kw)

    def test_en_orden_y_con_los_siguientes(self):
        r = self.compra()
        self.assertEqual((r["id"], r["why"], r["upcoming"]), (1, "", [2]))

    def test_saltar_y_elegir(self):
        self.assertEqual(self.compra(skip=[1])["id"], 2)
        r = self.compra(pin=2)
        self.assertEqual((r["id"], r["why"], r["upcoming"]), (2, "pin", [1]))
        self.assertIsNone(self.compra(skip=[1, 2]))
        self.assertEqual(self.compra([2], pin=2)["id"], 1)                 # lo elegido, ya comprado: vuelve al orden

    def test_si_compras_componentes_de_otro_se_sigue_ese(self):
        r = self.compra([20])
        self.assertEqual((r["id"], r["why"]), (2, "follow"))
        self.assertEqual(self.compra([30], options=[3])["id"], 3)          # también una alternativa fuera de la build
        self.assertEqual(self.compra([11, 20])["id"], 1)                   # llevando algo del primero, no se cambia solo
        self.assertEqual(self.compra([11])["id"], 1)

    def test_unas_botas_basicas_no_frenan_el_objeto_que_ya_construyes(self):
        import shopping
        cat = {**self.ITEMS, 1001: {"n": "Botas", "g": 300, "t": ["Boots"], "depth": 1, "into": [3009]}, 3009: {"n": "Botas de rapidez", "g": 1000, "t": ["Boots"], "depth": 2, "from": [1001]},
               50: {"n": "m1", "g": 900, "t": []}, 51: {"n": "m2", "g": 800, "t": []}, 4: {"n": "Mandato", "g": 2300, "t": [], "from": [50, 51]}}
        r = shopping.next_purchase([3009, 4], [1001, 50, 51], 0, cat, options=[4])
        self.assertEqual((r["id"], r["why"]), (4, "follow"))
        r = shopping.next_purchase([3009, 4], [1001], 0, cat, options=[4])        # sin nada del otro, siguen las botas
        self.assertEqual(r["id"], 3009)

    def test_la_mejora_de_mision_no_encabeza_el_orden(self):
        import shopping
        boots = lambda i: i == 3009
        quest = lambda i: i == 3869
        self.assertEqual(shopping.build_order({"core": [3869, 3009, 4005]}, boots, quest), [3009, 4005])
        self.assertEqual(shopping.build_order({"core": [3869, 3009, 4005]}, boots), [3869, 3009, 4005])

    def test_una_pieza_aparcada_no_manda_pero_se_recuerda(self):
        import shopping
        cat = {**self.ITEMS, 3076: {"n": "Chaleco", "g": 800, "t": [], "into": [3075]}, 40: {"n": "Cinturón", "g": 400, "t": []},
               3075: {"n": "Malla", "g": 2450, "t": [], "from": [3076, 40]}}
        r = shopping.next_purchase([1, 2], [3076], 0, cat, options=[3075])
        self.assertEqual((r["id"], r["why"], r["parked"]), (1, "", [(3075, 1650)]))
        r = shopping.next_purchase([1, 2], [3076, 40], 0, cat, options=[3075])    # has seguido con ella: ahora sí
        self.assertEqual((r["id"], r["why"], r["parked"]), (3075, "follow", []))
        r = shopping.next_purchase([1, 2], [3076], 0, cat, pin=3075)              # o la eliges tú
        self.assertEqual((r["id"], r["why"], r["parked"]), (3075, "pin", []))

    def test_la_eleccion_se_olvida_en_otra_partida(self):
        import ui_live
        ui_live.reset_choice()
        ui_live._choice({"t": 600}, {"cid": 86})["skip"].append(1)
        self.assertEqual(ui_live._choice({"t": 610}, {"cid": 86})["skip"], [1])
        self.assertEqual(ui_live._choice({"t": 20}, {"cid": 86})["skip"], [])
        ui_live.CHOICE["pin"] = 2
        self.assertEqual(ui_live._choice({"t": 30}, {"cid": 99})["pin"], 0)
        ui_live.reset_choice()


class SesionDeJuego(unittest.TestCase):
    H = 3600 * 1000
    NOW = 1_800_000_000_000

    def g(self, horas, w, d=1800):
        return {"t": self.NOW - int(horas * self.H), "d": d, "w": w}

    def test_sesion_en_curso_y_rachas(self):
        import sesion
        games = [self.g(30, True), self.g(5, True), self.g(3.5, False), self.g(2.5, False), self.g(1.5, False)]
        s = sesion.current(games, self.NOW)
        self.assertEqual((s["n"], s["w"], s["l"], s["loss_streak"]), (4, 1, 3, 3))     # la de hace 30 h es otra sesión
        self.assertIsNone(sesion.current(games, self.NOW + 6 * self.H))                 # ya pasaron más de 2 h: no hay sesión
        self.assertIsNone(sesion.current([], self.NOW))

    def test_remakes_no_cuentan(self):
        import sesion
        games = [self.g(3, False), dict(self.g(2, False), rm=True), self.g(1, True)]
        self.assertEqual(sesion.current(games, self.NOW)["n"], 2)

    def test_despues_de_perder(self):
        import sesion
        # sesión A: D D D V ; sesión B (otro día): V
        games = [self.g(100, False), self.g(99, False), self.g(98, False), self.g(97, True), self.g(5, True)]
        a = sesion.after_losses(games)
        self.assertEqual(a[0], (2, 1))      # la 1.ª de A (derrota) y la de B (victoria)
        self.assertEqual(a[1], (1, 0))      # la 2.ª de A venía de 1 derrota
        self.assertEqual(a[2], (2, 1))      # la 3.ª (D) y la 4.ª (V) venían de 2 o más

    def test_aviso_solo_con_muestra_y_diferencia(self):
        import sesion
        sess = {"n": 3, "w": 1, "l": 2, "loss_streak": 2, "win_streak": 0}
        self.assertIn("quizá", sesion.tilt_note(sess, {0: (30, 18), 2: (10, 3)}))
        self.assertNotIn("quizá", sesion.tilt_note(sess, {0: (30, 18), 2: (5, 1)}))     # pocas partidas: solo el hecho
        self.assertNotIn("quizá", sesion.tilt_note(sess, {0: (30, 15), 2: (12, 6)}))    # sin diferencia: sin consejo
        self.assertIsNone(sesion.tilt_note(dict(sess, loss_streak=1), {}))

    def test_mejor_franja(self):
        import sesion
        self.assertEqual(sesion.best_slot({"noche": (20, 14), "tarde": (20, 8), "mañana": (3, 3)})[0], "noche")
        self.assertIsNone(sesion.best_slot({"noche": (20, 11), "tarde": (20, 10)}))


class PuedesComprar(unittest.TestCase):
    CAT = {11: {"g": 500, "n": "Hoja A", "from": [], "t": []}, 12: {"g": 300, "n": "Gema B", "from": [], "t": []},
           21: {"g": 1500, "n": "Objeto C", "from": [11, 12], "t": []},            # montar C cuesta 700 más sus componentes
           31: {"g": 3000, "n": "Objeto D", "from": [21, 11], "t": []},            # montar D cuesta 1000 más C y otra Hoja A
           41: {"g": 900, "n": "Botas", "from": [], "t": ["Boots"]}, 51: {"g": 400, "n": "X", "from": [], "t": []},
           52: {"g": 400, "n": "Y", "from": [], "t": []}, 53: {"g": 400, "n": "Z", "from": [], "t": []}}

    def setUp(self):
        import shopping
        self.s = shopping

    def test_arbol_de_la_receta(self):
        self.assertEqual(self.s.recipe_tree(31, self.CAT), {21, 11, 12})
        self.assertEqual(self.s.recipe_tree(11, self.CAT), set())
        self.assertEqual(self.s.recipe_tree(999, self.CAT), set())

    def test_lo_que_te_falta_resta_los_componentes_que_ya_llevas(self):
        r = lambda i, inv: self.s.remaining_cost(i, self.CAT, inv)
        self.assertEqual(r(21, []), 1500)
        self.assertEqual(r(21, [11]), 700 + 300)                 # llevas la Hoja A: faltan el montaje y la Gema B
        self.assertEqual(r(21, [11, 12]), 700)                   # llevas los dos componentes: solo el montaje
        self.assertEqual(r(21, [21]), 0)                         # ya lo llevas
        self.assertEqual(r(31, [11]), 1000 + (700 + 300) + 500)  # una sola Hoja A cubre una sola vez: la otra se paga
        self.assertEqual(r(31, [11, 11, 12]), 1000 + 700)        # con dos Hojas A y la Gema B
        self.assertIsNone(r(999, []))                            # un objeto que no está en el catálogo: no se inventa un precio

    def test_orden_de_compra_de_la_build(self):
        build = {"core": [11, 41, 21], "i4": [31, 51], "i5": [52], "i6": [], "start": [1054]}
        botas = lambda i: i == 41
        self.assertEqual(self.s.build_order(build, botas), [11, 41, 21, 31, 52])        # principal, botas, resto, primera opción de cada hueco
        self.assertEqual(self.s.build_order({"core": [11, 21]}, botas), [11, 21])        # sin botas
        self.assertEqual(self.s.build_order({}, botas), [])

    def test_siguiente_compra(self):
        orden = [21, 41, 31]
        res = self.s.next_purchase(orden, [11], 2000, self.CAT)
        self.assertEqual((res["id"], res["remaining"], res["affordable"], res["missing"], res["partial"]), (21, 1000, True, 0, [11]))
        res = self.s.next_purchase(orden, [11], 600, self.CAT)
        self.assertEqual((res["affordable"], res["missing"]), (False, 400))
        self.assertEqual(self.s.describe(res, self.CAT), "Siguiente objeto de tu build: Objeto C. Te faltan 400 de oro (ya llevas Hoja A).")
        self.assertIn("ya puedes comprarlo (1000 de oro)", self.s.describe(self.s.next_purchase(orden, [11], 2000, self.CAT), self.CAT))
        self.assertEqual(self.s.next_purchase(orden, [21], 100, self.CAT)["id"], 41)      # C ya lo llevas: toca el calzado
        self.assertEqual(self.s.next_purchase(orden, [31], 100, self.CAT)["id"], 41)      # D contiene C: C cuenta como hecho, siguen las botas
        self.assertIsNone(self.s.next_purchase(orden, [31, 41], 100, self.CAT))           # todo comprado (o mejorado): nada que proponer
        self.assertIsNone(self.s.next_purchase([999], [], 100, self.CAT))                 # precio desconocido: no opina
        self.assertIsNone(self.s.next_purchase([], [11], 100, self.CAT))


class ObjetoContraLosRivales(unittest.TestCase):
    CAT = {1: {"g": 2800, "n": "Casco", "t": ["Armor"], "x": [], "into": []}, 2: {"g": 2800, "n": "Manto", "t": ["SpellBlock"], "x": [], "into": []},
           3: {"g": 3000, "n": "Lanza", "t": ["Damage"], "x": ["penarm"], "into": []}, 4: {"g": 3000, "n": "Bastón", "t": ["SpellDamage"], "x": ["penmag"], "into": []},
           5: {"g": 3000, "n": "Arco", "t": ["Damage"], "x": [], "into": []}, 6: {"g": 900, "n": "Botas", "t": ["Boots"], "x": [], "into": []},
           7: {"g": 500, "n": "Pieza", "t": ["Armor"], "x": [], "into": [1]}}

    def setUp(self):
        import shopping
        self.s = shopping

    def test_la_cantera_solo_tiene_objetos_completos(self):
        b = {"palette": [1, 6, 7, 3, 1], "stats": {"i4": [{"id": 2}, {"id": 999}]}}
        self.assertEqual(self.s.candidate_pool(self.CAT, b), [1, 3, 2])        # sin botas, sin piezas intermedias, sin repetidos ni desconocidos

    def test_penetracion_si_acumulan_una_defensa(self):
        pool = [1, 2, 3, 4, 5]
        r = self.s.counter_item({"ad": 3000, "ap": 3000, "armor": 4000, "mr": 1000}, pool, self.CAT, [])
        self.assertEqual(r["id"], 3)
        r = self.s.counter_item({"ad": 3000, "ap": 3000, "armor": 500, "mr": 4000}, pool, self.CAT, [])
        self.assertEqual(r["id"], 4)

    def test_defensa_contra_su_tipo_de_dano(self):
        pool = [1, 2, 5]
        self.assertEqual(self.s.counter_item({"ad": 7000, "ap": 1000, "armor": 0, "mr": 0}, pool, self.CAT, [])["id"], 1)
        self.assertEqual(self.s.counter_item({"ad": 1000, "ap": 7000, "armor": 0, "mr": 0}, pool, self.CAT, [])["id"], 2)

    def test_no_opina_sin_motivo(self):
        pool = [1, 2, 3, 4, 5]
        self.assertIsNone(self.s.counter_item({"ad": 500, "ap": 300, "armor": 100, "mr": 0}, pool, self.CAT, []))                  # muy poco oro: no significa nada
        self.assertIsNone(self.s.counter_item({"ad": 3000, "ap": 3000, "armor": 2000, "mr": 1500}, pool, self.CAT, []))            # equilibrado
        self.assertIsNone(self.s.counter_item({"ad": 7000, "ap": 1000, "armor": 0, "mr": 0}, [1], self.CAT, [1]))                  # ya llevas el único que sirve
        self.assertIsNone(self.s.counter_item({"ad": 7000, "ap": 1000, "armor": 0, "mr": 0}, [5], self.CAT, []))                   # nada en tu cantera sirve


class ObjetosQueSeTransforman(unittest.TestCase):
    """Muramana, Abrazo del serafín, El gran invierno… no se compran: aparecen al transformarse el que ya llevas (Lágrima de la diosa y su familia)."""
    CAT = {3070: {"g": 400, "n": "Lágrima", "from": [], "t": ["Mana"], "into": [3004]},
           3004: {"g": 2900, "n": "Manamune", "from": [3070, 3133, 1036], "t": ["Damage"]}, 3133: {"g": 1100, "n": "Martillo", "from": [], "t": []},
           1036: {"g": 350, "n": "Espada larga", "from": [], "t": []}, 3042: {"g": 2900, "n": "Muramana", "from": [], "t": ["Damage"]},
           3003: {"g": 2900, "n": "Bastón del arcángel", "from": [3070], "t": []}, 3040: {"g": 2900, "n": "Abrazo del serafín", "from": [], "t": []},
           51: {"g": 400, "n": "X", "from": [], "t": []},
           3867: {"g": 400, "n": "Botín", "from": [], "t": ["Lane", "GoldPer"]}, 3869: {"g": 400, "n": "Detracción", "from": [3867], "t": ["Lane", "GoldPer"]},
           1001: {"g": 300, "n": "Botas", "from": [], "t": ["Boots"], "depth": None}, 3009: {"g": 1000, "n": "Rapidez", "from": [1001], "t": ["Boots"], "depth": 2},
           3006: {"g": 1100, "n": "Grebas", "from": [1001], "t": ["Boots"], "depth": 2}}

    def setUp(self):
        import shopping
        self.s = shopping

    def sig(self, order, inv, gold=9999):
        r = self.s.next_purchase(order, inv, gold, self.CAT)
        return r and r["id"]

    def test_con_manamune_no_se_propone_comprar_muramana(self):
        self.assertIsNone(self.sig([3042], [3004]))
        self.assertEqual(self.sig([3042, 51], [3004]), 51)

    def test_con_muramana_no_se_propone_manamune(self):
        self.assertEqual(self.sig([3004, 51], [3042]), 51)
        self.assertEqual(self.sig([3003, 51], [3040]), 51)

    def test_con_la_lagrima_la_build_con_muramana_propone_su_forma_comprable(self):
        r = self.s.next_purchase([3042], [3070], 9999, self.CAT)
        self.assertEqual((r["id"], r["partial"]), (3004, [3070]))
        self.assertEqual(r["remaining"], 2900 - 400)

    def test_los_objetos_de_mision_no_se_proponen(self):
        self.assertEqual(self.sig([3869, 51], [3867]), 51)

    def test_con_botas_hechas_no_se_propone_otro_par(self):
        self.assertIsNone(self.sig([3006], [3009]))
        self.assertEqual(self.sig([3006], [1001]), 3006)

    def test_contra_los_rivales_no_se_repite_una_forma_que_ya_llevas(self):
        enemy = {"armor": 3000, "mr": 0, "ad": 3000, "ap": 0}
        cat = {**self.CAT, 3004: {**self.CAT[3004], "x": ["penarm"], "t": ["Damage"]}}
        self.assertIsNone(self.s.counter_item(enemy, [3004], cat, [3042]))

    def test_variantes_de_modo_cuentan_como_el_objeto_base(self):
        cat = {**self.CAT, 773004: {"g": 2100, "n": "Manamune", "from": [], "t": []}}
        self.assertEqual(self.s.norm(773004, cat), 3004)
        self.assertIsNone(self.sig([3042], [773004]) if False else self.s.next_purchase([3042], [773004], 9999, cat))
        self.assertEqual(self.s.norm(555555, cat), 555555)   # desconocido: tal cual

    def test_el_catalogo_real_cuadra_con_la_tabla(self):
        import json
        p = os.path.join(ROOT, "cache", "items.json")
        if not os.path.exists(p):
            self.skipTest("sin catálogo guardado")
        with open(p, encoding="utf-8") as f:
            it = {int(k): v for k, v in json.load(f)["items"].items()}
        for b, e in self.s.EVOLVES.items():
            self.assertIn(b, it, b)
            self.assertIn(e, it, e)
        for e in (3042, 3040, 3121, 2530):   # las formas evolucionadas no tienen receta: por eso la tabla
            self.assertEqual(it[e]["from"], [], e)


def _ventana_con_avisos(**conf):
    """La parte de la ventana que decide los avisos, sin ventana: ajustes, catálogo y el plan de compra."""
    import gui_vivo

    class Kit:
        items = {}

    class V(gui_vivo.PartidaVivaMixin):
        pass
    v = V()
    v.conf = {"beep": True, "buy_alert": True, "objective_alert": True, "done_alert": True, "volume": 0.5, **conf}
    v.ctx, v.kit = {"plan": {}}, Kit()
    return v


class AvisoDeCompra(unittest.TestCase):
    def test_suena_una_vez_por_objeto_y_solo_si_esta_activado(self):
        from unittest import mock
        import sounds, ui_live
        v = _ventana_con_avisos()
        veces = []
        pistas = iter([("a", 5, False), ("a", 5, True), ("a", 5, True), ("b", 7, True), None])
        with mock.patch.object(sounds, "play_game", lambda k, vol: veces.append((k, vol))), mock.patch.object(ui_live, "buy_hint", lambda *a: next(pistas)):
            for _ in range(5):
                v.game_alerts({})
            self.assertEqual(veces, [("buy", 0.5), ("buy", 0.5)])                     # objeto 5 una vez (al poder pagarlo) y objeto 7 otra
            v.conf["buy_alert"] = False
            pistas = iter([("c", 9, True)])
            v.game_alerts({})
            self.assertEqual(len(veces), 2)                                           # desactivado: silencio


class ObjetoDeSalida(unittest.TestCase):
    def test_al_empezar_se_propone_el_objeto_de_salida_y_no_suena_la_compra(self):
        import ui_live
        items = {1101: {"n": "Cachorro de Lobo"}, 2003: {"n": "Poción de vida"}, 3078: {"n": "Fuerza de trinidad"}}
        st = {"items": {"start": [1101, 2003]}}
        res = {"id": 3078, "upcoming": [1, 2, 3, 4, 5], "parked": []}
        h = ui_live.inicio_hint(st, [], {"t": 27}, items, res)
        self.assertIn("Cachorro de Lobo + Poción de vida", h[0])
        self.assertEqual(h[1:3], (1101, False))                                           # el icono es el de salida y nunca «ya puedes comprarlo»
        self.assertEqual(h[3], [3078, 1, 2, 3])                                           # después, lo de siempre
        self.assertIsNone(ui_live.inicio_hint(st, [1101], {"t": 27}, items, res))         # si ya llevas uno de salida, nada
        self.assertIsNone(ui_live.inicio_hint(st, [], {"t": 400}, items, res))            # pasado el inicio, tampoco
        self.assertIsNone(ui_live.inicio_hint({"items": {}}, [], {"t": 27}, items, res))  # sin objeto de salida en la build, nada


class AvisosUnoAUno(unittest.TestCase):
    def test_cada_objetivo_se_silencia_por_separado(self):
        import avisos, live
        from unittest import mock
        a = avisos.Avisos()
        due = [(("drake", 1), 20), (("herald", 1), 25)]
        with mock.patch.object(live, "objective_due", lambda snap: due):
            self.assertEqual(a.elegir({"t": 100}, None, None, ("herald", "done")), "herald")   # sin el dragón: solo suena el Heraldo
            self.assertEqual(a.elegir({"t": 101}, None, None, ("herald", "done")), None)       # y el dragón no se acumula
            self.assertEqual(a.elegir({"t": 102}, None, None, ("drake",)), "drake")            # al activarlo, suena
            b = avisos.Avisos()
            self.assertEqual(b.elegir({"t": 100}, None, None, ("objetivos",)), "drake")        # la forma antigua sigue valiendo: los cuatro

    def test_apagar_los_objetivos_antiguos_apaga_los_cuatro(self):
        import nucleo
        s = nucleo.migrate_conf({"conf_v": 2, "objective_alert": False})
        self.assertFalse(any(s[k] for k in ("alert_baron", "alert_drake", "alert_grubs", "alert_herald")))
        s = nucleo.migrate_conf({"conf_v": 2})
        self.assertNotIn("alert_baron", s)                                                     # sin apagar nada, valen los de fábrica (activados)


class UnSoloAvisoCadaVez(unittest.TestCase):
    """`winsound` corta el sonido anterior: en cada lectura suena como mucho uno, y lo que se aplaza sale en la siguiente."""
    ITEMS = {1001: {"n": "Botas", "g": 300, "t": ["Boots"], "into": [3006]},
             3006: {"n": "Grebas", "g": 1100, "t": ["Boots"], "depth": 2, "into": [3170]},
             1038: {"n": "Espadón", "g": 1300, "t": ["Damage"], "into": [3031]},
             3031: {"n": "Filo infinito", "g": 3500, "t": ["Damage"], "into": []},
             2526: {"n": "Diadema susurrante", "g": 2250, "t": ["Mana"], "into": [2530]},
             2003: {"n": "Poción", "g": 50, "t": ["Consumable"], "into": []},
             3865: {"n": "Atlas", "g": 400, "t": ["Lane", "GoldPer"], "into": []}}

    def snap(self, t, mios=()):
        return {"mode": "CLASSIC", "t": t, "teams": {}, "drake_kills": [], "baron_kills": [], "players": [{"me": True, "items": list(mios)}]}

    def test_que_cuenta_como_objeto_completado(self):
        import avisos
        si = [i for i in self.ITEMS if avisos.es_completo(i, self.ITEMS)]
        self.assertEqual(si, [3006, 3031, 2526])          # botas de nivel 2, el terminado y el que luego evoluciona solo
        self.assertFalse(avisos.es_completo(99999, self.ITEMS))

    def test_objetivo_antes_que_objeto_y_objeto_antes_que_compra(self):
        import avisos, live
        a = avisos.Avisos()
        t = live.DRAKE_SPAWN - 20
        self.assertIsNone(a.elegir(self.snap(t - 60), self.ITEMS))
        s = self.snap(t, [3031])
        self.assertEqual([a.elegir(s, self.ITEMS, 7) for _ in range(4)], ["drake", "done", "buy", None])

    def test_lo_que_ya_llevabas_al_abrir_no_se_anuncia(self):
        import avisos
        a = avisos.Avisos()
        self.assertIsNone(a.elegir(self.snap(900, [3031, 3006]), self.ITEMS))
        self.assertIsNone(a.elegir(self.snap(902, [3031, 3006, 2003, 3865, 1038]), self.ITEMS))   # ni pociones, ni el de la misión, ni piezas
        self.assertEqual(a.elegir(self.snap(904, [3031, 3006, 2526]), self.ITEMS), "done")
        self.assertIsNone(a.elegir(self.snap(906, [3031, 3006, 2526]), self.ITEMS))

    def test_con_el_aviso_apagado_no_se_acumula(self):
        import avisos
        a = avisos.Avisos()
        a.elegir(self.snap(900), self.ITEMS, activos=("objetivos",))
        self.assertIsNone(a.elegir(self.snap(902, [3031]), self.ITEMS, activos=("objetivos",)))
        self.assertIsNone(a.elegir(self.snap(904, [3031]), self.ITEMS))

    def test_cada_aviso_suena_distinto(self):
        import avisos, sounds
        usados = sorted(set(avisos.SONIDO.values()))
        self.assertEqual(usados, sorted(sounds.GAME_SOUNDS))
        self.assertEqual(sorted(sounds.GAME_VOLUME), sorted(sounds.GAME_SOUNDS))
        todos = list(sounds.GAME_SOUNDS.values()) + list(sounds.SOUNDS.values())
        self.assertEqual(len({str(n) for n in todos}), len(todos))                  # ni entre sí ni con los de la selección
        self.assertNotIn(avisos.SONIDO["buy"], [avisos.SONIDO[o] for o in avisos.PRIORIDAD])

    def test_se_apunta_en_el_registro_cual_sono(self):
        from unittest import mock
        import live, nucleo, sounds
        v = _ventana_con_avisos(buy_alert=False)
        lineas = []
        with mock.patch.object(sounds, "play_game") as p, mock.patch.object(nucleo, "diag", lineas.append):
            v.game_alerts(self.snap(live.DRAKE_SPAWN - 20))
        p.assert_called_once_with("drake", 0.5)
        self.assertEqual(lineas, ["Aviso sonoro: dragón (minuto 4:40)"])


class PartidaEnVivo(unittest.TestCase):
    def setUp(self):
        self.champs = core.load_champions()
        import live
        from cliente_falso import live_sample
        self.live, self.d = live, live_sample()

    def test_resumen_de_una_muestra(self):
        r = self.live.summarize(self.d, self.champs)
        self.assertEqual((len(r["players"]), r["t"], r["mode"], r["gold"], r["me_team"]), (10, 916.0, "CLASSIC", 433, "ORDER"))
        self.assertTrue(all(p["cid"] for p in r["players"]), [p["name"] for p in r["players"] if not p["cid"]])   # los 10 campeones se reconocen
        yo = next(p for p in r["players"] if p["me"])
        self.assertEqual((self.champs[yo["cid"]]["name"], yo["team"], yo["level"], (yo["k"], yo["d"], yo["a"]), yo["cs"]), ("Garen", "ORDER", 13, (4, 2, 3), 121))
        self.assertEqual(yo["value"], 2700 + 1100 + 1300)                    # sin el consumible (pociones)
        self.assertEqual(yo["items"], [3068, 3047, 3036, 2003])               # en el orden de sus casillas
        self.assertEqual(sum(1 for p in r["players"] if p["me"]), 1)
        self.assertEqual([p["name"] for p in r["players"][:5]], ["Garen", "LeeSin", "Ahri", "Jinx", "Thresh"])   # por equipo y por línea
        self.assertTrue(all("names" not in p for p in r["players"]))          # nada de nombres en el resumen
        sy = next(p for p in r["players"] if p["name"] == "Syndra")
        self.assertEqual((sy["dead"], sy["respawn"]), (True, 17.5))

    def test_marcador_y_objetivos_por_equipo(self):
        t = self.live.summarize(self.d, self.champs)["teams"]
        self.assertEqual((t["ORDER"]["kills"], t["CHAOS"]["kills"]), (4 + 5 + 6 + 3 + 0, 6 + 9 + 4 + 5 + 1))
        self.assertEqual(t["ORDER"]["value"], (2700 + 1100 + 1300) + (3000 + 1100) + (3000 + 1100 + 850) + (3400 + 1100) + (2200 + 1000))
        self.assertEqual((t["ORDER"]["towers"], t["CHAOS"]["towers"]), (1, 1))   # cae una torre de cada equipo: la suma el equipo contrario (formato real «Turret_TChaos_…»)
        self.assertEqual((t["ORDER"]["inhibs"], t["CHAOS"]["inhibs"], t["ORDER"]["grubs"], t["CHAOS"]["grubs"]), (1, 0, 0, 1))   # inhibidor de CHAOS lo gana ORDER; la larva la mata CHAOS
        self.assertEqual((t["CHAOS"]["dragons"], t["ORDER"]["heralds"], t["ORDER"]["barons"]), (1, 1, 0))   # por el equipo de quien lo mata

    def test_lectura_de_los_objetos_rivales(self):
        db = {3031: {"t": ["CriticalStrike", "Damage"], "g": 3400}, 6655: {"t": ["SpellDamage", "Mana"], "g": 3000},
              3047: {"t": ["Armor", "Boots"], "g": 1100}, 3068: {"t": ["Health", "Armor"], "g": 2700}, 3190: {"t": ["Health", "SpellBlock", "Armor"], "g": 2200},
              2003: {"t": ["Consumable"], "g": 50}, 3340: {"t": ["Trinket"], "g": 0}}
        eq = [{"items": [3031, 3047, 2003]}, {"items": [3031, 3068]}, {"items": [6655, 3340]}]
        m = self.live.itemization(eq, db)
        self.assertEqual(m, {"ad": 6800, "ap": 3000, "armor": 3800, "mr": 0})        # sin consumibles ni baliza
        self.assertEqual(self.live.reading(m, mine=1.0), ["Daño del equipo rival, según sus objetos: 69 % físico · 31 % mágico.",
                                                "Acumulan armadura: la penetración de armadura rinde más que el daño bruto."])
        self.assertEqual(self.live.reading({"ad": 900, "ap": 500, "armor": 700, "mr": 100}), [])   # con poco oro no se opina
        self.assertIn("resistencia mágica", self.live.reading({"ad": 0, "ap": 0, "armor": 500, "mr": 3000})[0])
        self.assertIn("por igual", self.live.reading({"ad": 0, "ap": 0, "armor": 2000, "mr": 1500})[0])
        self.assertEqual(self.live.itemization([{"items": [999999]}], db), {"ad": 0, "ap": 0, "armor": 0, "mr": 0})   # objeto desconocido

    def test_el_oro_en_objetos_es_el_coste_completo_no_el_de_la_ultima_combinacion(self):
        llevo = [{"itemID": 3084, "price": 400, "count": 1}, {"itemID": 999999, "price": 300, "count": 1},
                 {"itemID": 2003, "price": 50, "count": 3, "consumable": True}]
        db = {3084: {"g": 3000}, 2003: {"g": 50}}
        self.assertEqual(self.live.item_value(llevo, db), 3300)                  # el desconocido se queda con lo que diga la API
        self.assertEqual(self.live.item_value(llevo), 700)                       # sin catálogo, lo único que hay
        d = {"allPlayers": [{"championName": "Nadie", "team": "ORDER", "items": llevo}]}
        r = self.live.summarize(d, {}, db)
        self.assertEqual((r["players"][0]["value"], r["teams"]["ORDER"]["value"]), (3300, 3300))

    def test_tu_rival_directo(self):
        r = self.live.summarize(self.d, self.champs)
        garen = next(p for p in r["players"] if p["me"])
        darius = next(p for p in r["players"] if p["name"] == "Darius")
        yo, rival = self.live.duel(r, darius["cid"])
        self.assertEqual((yo["name"], rival["name"]), ("Garen", "Darius"))
        self.assertIsNone(self.live.duel(r, garen["cid"]))                       # el propio campeón no es «tu rival» (es de tu equipo)
        self.assertIsNone(self.live.duel(r, 0))
        self.assertIsNone(self.live.duel({"players": []}, darius["cid"]))
        txt = self.live.duel_line(yo, rival, "Darius")
        self.assertEqual(txt, "Tu rival directo, Darius: nivel 13 (tú 13) · objetos 5,7k (tú 5,1k) · 6/3/2.")   # 600 de diferencia (10 %): no se opina
        self.assertIn("Tu rival va por delante en objetos.", self.live.duel_line({**yo, "value": 4000}, {**rival, "value": 5700}, "Darius"))
        parejo = self.live.duel_line({**yo, "value": 5000}, {**rival, "value": 5300}, "Darius")
        self.assertNotIn("por delante", parejo)                                   # 300 de diferencia: ruido
        self.assertIn("Tú vas por delante", self.live.duel_line({**yo, "value": 8000}, {**rival, "value": 5000}))

    def test_las_piezas_ya_gastadas_no_se_dan_por_tuyas(self):
        import shopping
        items = {1: {"n": "Pieza", "g": 900, "t": []}, 2: {"n": "Hecho", "g": 3000, "t": [], "from": [1]},
                 3: {"n": "Objetivo", "g": 2800, "t": [], "from": [1]}}
        r = shopping.next_purchase([3], [2], 0, items)
        self.assertEqual((r["partial"], r["missing"]), ([], 2800))
        self.assertEqual(shopping.next_purchase([3], [2, 1], 0, items)["partial"], [1])

    def test_los_diez_solos_al_cargar_y_vuelta_a_lo_vivo(self):
        import auto_view
        v = auto_view.AutoView()
        self.assertIsNone(v.step(0, False, None, False, False))
        self.assertEqual(v.step(1, True, None, False, False), "players")        # cargando
        self.assertIsNone(v.step(2, True, None, True, True))                     # con el ratón encima no se mueve
        self.assertEqual(v.step(60, True, 5, True, False), "players")
        self.assertEqual(v.step(80, True, 21, True, False), "top")
        self.assertIsNone(v.step(81, True, 22, True, False))                     # desplazada a mano: espera
        self.assertEqual(v.step(122, True, 63, True, False), "top")
        v.reset()
        v.step(0, True, 30, False, False)                                        # carga muy rápida: un mínimo a la vista
        self.assertEqual(v.step(5, True, 35, True, False), "players")
        self.assertEqual(v.step(13, True, 43, True, False), "top")
        v.reset()
        self.assertIsNone(v.step(0, True, 600, False, False))                    # abierta a media partida

    def test_no_se_propone_lo_que_el_juego_no_deja_tener_a_la_vez(self):
        import shopping
        items = {3135: {"n": "Bastón", "g": 3000, "t": []}, 3137: {"n": "Florescencia", "g": 3000, "t": []},
                 3057: {"n": "Brillo", "g": 900, "t": []}, 3100: {"n": "Liche", "g": 2900, "t": [], "from": [3057]},
                 1: {"n": "Otro", "g": 2000, "t": []}}
        self.assertEqual(shopping.next_purchase([3137, 1], [3135], 0, items)["id"], 1)
        self.assertIsNone(shopping.next_purchase([3137], [3135], 0, items, pin=3137))
        self.assertEqual(shopping.next_purchase([3100], [3057], 0, items)["id"], 3100)   # su propia pieza no lo impide
        enemigo = {"ad": 0, "ap": 0, "armor": 0, "mr": 5000}
        items[3137]["x"] = ["penmag"]
        self.assertIsNone(shopping.counter_item(enemigo, [3137], items, [3135]))

    def test_opgg_lee_los_dos_formatos_de_su_pagina(self):
        import opgg_builds
        img = lambda *ids: "".join(f'<img src="https://x/item/{i}.png"/>' for i in ids)
        nuevo = (f"<p>Starter items</p><p>{img(1055)}</p><p>74.47%</p><p>66,103 games</p><p>43.72%</p><p>Boots Table</p><p>{img(3020)}</p><p>87.42%</p><p>73,903 games</p>"
                 f"<p>44.52%</p><p>Builds Table</p><p>Core builds</p><p>{img(3146, 3100, 4645)}</p><p>17.67%</p><p>9,831 games</p><p>48.56%</p>"
                 f"<p>{img(3146, 4646, 3100)}</p><p>15.92%</p><p>8,855 games</p><p>51.33%</p>")
        d = opgg_builds.parse(nuevo)
        self.assertEqual([(r["items"], r["games"], r["wr"]) for r in d["core"]], [([3146, 3100, 4645], 9831, 48.56), ([3146, 4646, 3100], 8855, 51.33)])
        self.assertEqual(d["boots"][0]["id"], 3020)
        antiguo = nuevo.replace(" games</p>", "</p><p> </p><p>Games</p>")
        self.assertEqual(opgg_builds.parse(antiguo)["core"][0]["games"], 9831)

    def test_el_aleatorizador_respeta_las_reglas_del_juego(self):
        import random, randomizer as R, shopping
        slots = {1: [[10, 11, 12], [13, 14, 15], [16, 17, 18], [19, 20, 21]], 2: [[30, 31, 32], [33, 34, 35], [36, 37, 38], [39, 40, 41]],
                 3: [[50, 51], [52, 53, 54], [55, 56, 57], [58, 59, 60]]}
        for seed in range(60):
            p = R.roll_runes(slots, random.Random(seed))
            main, second = p["trees"]
            self.assertNotEqual(main, second)
            self.assertIn(p["keystone"], slots[main][0])
            self.assertEqual([r in slots[main][i + 1] for i, r in enumerate(p["primary"])], [True] * 3)
            filas = [next(i for i in (1, 2, 3) if r in slots[second][i]) for r in p["secondary"]]
            self.assertEqual(len(set(filas)), 2)                              # dos filas distintas del árbol secundario
            self.assertEqual([s in row for s, row in zip(p["shards"], R.SHARD_ROWS)], [True] * 3)
            sp = R.roll_spells(random.Random(seed), "JUNGLE")
            self.assertIn(R.SMITE, sp)
            sp = R.roll_spells(random.Random(seed), "TOP", keep_flash=False)
            self.assertEqual(len(set(sp)), 2)
            self.assertNotIn(R.SMITE, sp)
        self.assertEqual(R.roll_runes(slots, random.Random(7)), R.roll_runes(slots, random.Random(7)))      # misma semilla, mismo resultado
        it = {i: {"t": ["SpellDamage"], "g": 3000, "into": [], "from": []} for i in range(3001, 3012)}
        it.update({3100: {"t": ["Boots"], "g": 1100, "into": [], "from": []}, 3200: {"t": ["Consumable"], "g": 3000, "into": [], "from": []},
                   3300: {"t": ["SpellDamage"], "g": 3000, "into": [1], "from": []}, 7100: {"t": ["SpellDamage"], "g": 3000, "into": [], "from": []},
                   3400: {"t": ["Damage"], "g": 3000, "into": [], "from": []}})
        it[3500] = {"t": ["SpellDamage"], "g": 3000, "into": [], "from": [], "sr": False}    # de otro mapa o fuera de tienda: no sale
        legal = R.legal_items(it, "AP")
        self.assertEqual(legal, list(range(3001, 3012)))                      # ni consumibles, ni intermedios, ni mejoras de Ornn, ni otro tipo
        b = R.roll_items(it, random.Random(3), "AP")
        self.assertEqual(len(b["items"]), 5)
        self.assertEqual(len(set(b["items"])), 5)
        self.assertEqual(b["boots"], 3100)
        grupo = shopping.EXCLUSIVE[0]
        raro = {i: {"t": ["Damage"], "g": 3000, "into": [], "from": []} for i in grupo}
        raro.update({9: {"t": ["Damage"], "g": 3000, "into": [], "from": []}})
        for seed in range(30):
            self.assertLessEqual(len(set(R.roll_items(raro, random.Random(seed), "AD")["items"]) & set(grupo)), 1)   # nunca dos del mismo grupo excluyente
        champs = {1: {"name": "A", "tags": ["Mage"], "info": {"magic": 9, "attack": 2}}, 2: {"name": "B", "tags": ["Tank"], "info": {"magic": 3, "attack": 4}}}
        self.assertEqual((R.champion_kind(champs[1]), R.champion_kind(champs[2])), ("AP", "Tanque"))
        self.assertEqual(R.roll_champion(champs, random.Random(1), owned={2}), 2)
        self.assertEqual(R.roll_champion(champs, random.Random(1), tag="Mage"), 1)
        self.assertIsNone(R.roll_champion(champs, random.Random(1), owned={2}, tag="Mage"))

    def test_builds_que_suben_en_opgg(self):
        import opgg_builds as o, time
        viejo = {"ts": time.time() - 2 * 86400, "data": {"core": [{"items": [1, 2, 3], "pr": 20.0}, {"items": [4, 5, 6], "pr": 2.0}]}}
        nuevo = o.with_trend({"core": [{"items": [1, 2, 3], "pr": 18.0}, {"items": [6, 5, 4], "pr": 6.0}, {"items": [7, 8, 9], "pr": 3.0}]}, viejo)
        self.assertEqual(o.rising(nuevo, [4, 5, 6]), 4.0)      # mismo conjunto en otro orden
        self.assertIsNone(o.rising(nuevo, [1, 2, 3]))            # baja
        self.assertEqual(o.rising(nuevo, [7, 8, 9]), 3.0)       # nueva: cuenta desde cero
        self.assertIsNone(o.rising({"core": []}, [1]))
        reciente = {"ts": time.time() - 3600, "data": {"core": []}}
        self.assertNotIn("prev", o.with_trend({"core": []}, reciente))    # una foto de hace una hora no sirve para comparar

    def test_en_arena_no_se_inventan_jugadores(self):
        import players
        roster = [{"team": "ally" if i < 11 else "enemy", "cid": i + 1, "role": "", "me": i == 0} for i in range(22)]
        snap = {"me_team": "ORDER", "players": [{"team": "ORDER", "cid": i + 100, "pos": "NONE"} for i in range(18)]}
        self.assertIsNone(players.complete_roster(roster, snap))      # visto el 02/12: de 22 a 27 «jugadores» en una Arena

    def test_en_arena_tu_equipo_no_son_los_dieciseis(self):
        import lol_advisor as l
        import asesor
        import cliente_lcu
        import nucleo
        s = {"queueId": 1740, "localPlayerCellId": 3, "myTeam": [{"cellId": i, "championId": 0} for i in range(18)], "theirTeam": []}
        self.assertEqual([p["cellId"] for p in asesor.sanitize_session(s)["myTeam"]], [3, 4, 5])     # equipos de tres
        s5 = {"queueId": 420, "localPlayerCellId": 3, "myTeam": [{"cellId": i} for i in range(5)]}
        self.assertEqual(len(asesor.sanitize_session(s5)["myTeam"]), 5)       # una cola normal no se toca

    def test_peores_y_mejores_enfrentamientos(self):
        import matchups
        champs = {i: {"name": n} for i, n in ((1, "Fiora"), (2, "Ornn"), (3, "Teemo"), (4, "Garen"), (5, "Poco"))}
        rows = [{"name": "Fiora", "wr": 44.0, "games": 900}, {"name": "Ornn", "wr": 47.5, "games": 500}, {"name": "Teemo", "wr": 55.0, "games": 700},
                {"name": "Garen", "wr": 51.0, "games": 40}, {"name": "Poco", "wr": 49.0, "games": 300}, {"name": "Nadie", "wr": 30.0, "games": 900}]
        worst, best = matchups.extremes(champs, rows, 5, 100)
        self.assertEqual([x["cid"] for x in worst], [1, 2, 5])   # Garen con 40 partidas y el desconocido no cuentan
        self.assertEqual([x["cid"] for x in best], [3])
        self.assertEqual(len(matchups.extremes(champs, rows, 1, 100)[0]), 1)

    def test_tipo_de_build(self):
        import shopping
        it = {1: {"t": ["SpellDamage"]}, 2: {"t": ["Health", "SpellDamage"]}, 3: {"t": ["Damage"]}, 4: {"t": ["Armor"]}, 5: {"t": ["Boots"]}, 6: {"t": ["SpellBlock", "Health"]}}
        self.assertEqual(shopping.build_kind(it, [1, 2, 5]), "AP")
        self.assertEqual(shopping.build_kind(it, [3, 3]), "AD")
        self.assertEqual(shopping.build_kind(it, [4, 6]), "Tanque")
        self.assertEqual(shopping.build_kind(it, [1, 3]), "Mixta")
        self.assertIsNone(shopping.build_kind(it, [5, 99]))

    def test_tu_forma_reciente(self):
        import form
        mk = lambda v, de, cs, dm, w=False, d=1800, q=420: {"q": q, "d": d, "k": 3, "de": de, "v": v, "cs": cs, "dm": dm, "w": w}
        ultimas = [mk(15, 7, 150, 30000) for _ in range(10)]      # 0,5 de visión por minuto, 7 muertes, 1.000 de daño por minuto
        antes = [mk(40, 4, 170, 24000, True) for _ in range(12)]  # 1,3, 4 muertes, 800
        t = form.trends(ultimas + antes)
        filas = {r["key"]: r for r in t["rows"]}
        self.assertEqual((filas["v"]["tone"], filas["de"]["tone"], filas["dm"]["tone"]), ("bad", "bad", "good"))   # menos visión y más muertes, peor; más daño, mejor
        self.assertEqual(filas["cs"]["tone"], "dim")                                                              # un 12 %: ruido
        self.assertEqual((filas["v"]["now_txt"], filas["v"]["prev_txt"], filas["dm"]["now_txt"]), ("0,5", "1,3", "1.000"))
        self.assertEqual(t["wins"], (0, 10))
        self.assertEqual(form.headline(t), "Lo que más ha empeorado: muertes por partida, de 4,0 a 7,0 (+75 %).")   # entre lo malo, lo que más cambió
        self.assertEqual(form.next_goal(t), "Para la siguiente partida: no pases de 4,0 muertes (tu media anterior).")
        self.assertEqual(form.next_goal(form.trends(igual_ := [mk(40, 4, 170, 24000) for _ in range(10)] + antes)), "")
        self.assertEqual(form.next_goal(None), "")
        mkr = lambda r, **kw: {**mk(kw.get("v", 15), kw.get("de", 7), kw.get("cs", 150), kw.get("dm", 30000), kw.get("w", False)), "r": r}
        sup = [mkr("SUPPORT", v=15, cs=20) for _ in range(10)] + [mkr("SUPPORT", v=40, cs=60, w=True) for _ in range(12)]
        top = [mkr("TOP", v=40, cs=190) for _ in range(12)]
        ts = form.trends(sup + top, role="UTILITY")
        self.assertNotIn("cs", [r["key"] for r in ts["rows"]])                    # de apoyo no se habla de súbditos
        self.assertEqual(ts["n"], 10)
        self.assertEqual(form.trends(top, role="SUPPORT"), None)                  # sin partidas de esa línea, nada
        self.assertNotIn("cs", [r["key"] for r in form.trends(sup + top)["rows"]])   # sin línea, pero las recientes son todas de apoyo: sin súbditos
        mezcla = [mkr("TOP", v=15, cs=150) for _ in range(5)] + [mkr("SUPPORT", v=15, cs=20) for _ in range(5)] + [mkr("TOP", v=40, cs=190, w=True) for _ in range(12)]
        self.assertIn("cs", [r["key"] for r in form.trends(mezcla)["rows"]])          # mezcla de líneas: los súbditos salen, pero solo de las partidas que no son de apoyo
        self.assertEqual(next(r["now_txt"] for r in form.trends(mezcla)["rows"] if r["key"] == "cs"), "5,0")
        self.assertIsNone(form.trends(ultimas))                                  # sin partidas anteriores con las que comparar
        self.assertIsNone(form.trends(ultimas[:4] + antes))                      # muy pocas recientes
        corta = [mk(15, 7, 150, 30000, d=600)] * 10                              # menos de 15 minutos: no cuentan
        self.assertIsNone(form.trends(corta + antes))
        aram = [mk(15, 7, 150, 30000, q=450)] * 10                               # ARAM: no es la Grieta
        self.assertIsNone(form.trends(aram + antes))
        igual = [mk(40, 4, 170, 24000) for _ in range(10)]
        self.assertEqual(form.headline(form.trends(igual + antes)), "Sin cambios claros respecto a tus partidas anteriores.")
        self.assertEqual(form.headline(None), "")

    def test_aviso_de_objetivos_a_treinta_segundos(self):
        snap = lambda t, **kw: {"mode": "CLASSIC", "t": t, "teams": {"ORDER": {}, "CHAOS": {}}, **kw}
        claves = lambda s: [k for k, _ in self.live.objective_due(s)]
        self.assertEqual(claves(snap(280)), [("drake", 300)])                       # el dragón sale a los 5:00
        self.assertEqual(claves(snap(260)), [])                                     # aún faltan 40 s
        self.assertEqual(claves(snap(305)), [])                                     # ya salió
        self.assertEqual(claves(snap(1180)), [("baron", 1200)])                        # el Barón a los 20:00 (el Heraldo ya se fue)
        self.assertEqual(claves(snap(1180, baron_kills=[1200])), [])                # tras caer, no reaparece hasta 6 minutos después
        self.assertEqual(claves(snap(1200 + 360 - 20, baron_kills=[1200])), [("baron", 1560)])
        self.assertEqual(claves(snap(455)), [("grubs", 480)])
        self.assertEqual(claves(snap(875)), [("herald", 900)])
        self.assertEqual(claves({"mode": "ARAM", "t": 280}), [])                    # solo en la Grieta
        self.assertEqual(claves(None), [])

    def test_la_ventana_no_se_queda_atascada_si_el_panel_no_termina(self):
        import gui, time as _t
        from types import SimpleNamespace
        llamadas = []
        root = SimpleNamespace(after=lambda ms, f=None: llamadas.append(ms) or "id", after_cancel=lambda i: None)
        yo = SimpleNamespace(docking=True, dock_t0=_t.time() - 10, root=root, _gs=None, _rs=None, last_w=900, layout_main=lambda w=None: llamadas.append(("layout", w)),
                             save_geometry=lambda: None, after_resize=lambda: None)
        gui.GUI.on_resize(yo, SimpleNamespace(widget=root, width=1360))
        self.assertFalse(yo.docking)                         # una animación «en curso» desde hace 10 s se dio por muerta
        self.assertIn(("layout", 1360), llamadas)            # y el contenido se recolocó al ancho nuevo
        yo2 = SimpleNamespace(docking=True, dock_t0=_t.time(), root=root, _gs=None, _rs=None, last_w=900, layout_main=lambda w=None: llamadas.append(("layout2", w)),
                              save_geometry=lambda: None, after_resize=lambda: None)
        gui.GUI.on_resize(yo2, SimpleNamespace(widget=root, width=1360))
        self.assertTrue(yo2.docking)                         # una animación reciente sigue mandando
        self.assertNotIn(("layout2", 1360), llamadas)

    def test_texto_del_boton_de_actualizar_segun_el_ancho(self):
        import gui
        from types import SimpleNamespace
        mk = lambda w, v="1.36.9": SimpleNamespace(update_info={"version": v}, root=SimpleNamespace(winfo_width=lambda: w), kit=SimpleNamespace(scale_px=lambda: 1.0))
        self.assertEqual(gui.GUI.update_text(mk(1200)), "Actualizar a 1.36.9")
        self.assertEqual(gui.GUI.update_text(mk(700)), "↑ 1.36.9")                  # ventana estrecha: corto, para que no se quede sin sitio
        self.assertEqual(gui.GUI.update_text(SimpleNamespace(update_info=None, root=SimpleNamespace(winfo_width=lambda: 1200), kit=SimpleNamespace(scale_px=lambda: 1.0))), "Actualizar a")

    def test_la_media_es_de_tu_misma_linea(self):
        import analysis
        g = lambda i, c, r, dm=1000: {"id": str(i), "c": c, "q": 420, "r": r, "k": 3, "de": 4, "a": 5, "cs": 100, "d": 1800, "dm": dm, "v": 30, "w": False, "rm": False}
        esta = g(0, 267, "SUPPORT", dm=500)
        apoyos = [g(i, 99 + i, "SUPPORT", dm=600) for i in range(1, 7)]       # seis partidas de apoyo con otros campeones
        tiradores = [g(10 + i, 22, "BOTTOM", dm=1500) for i in range(1, 15)]
        c = analysis.vs_average(esta, [esta] + apoyos + tiradores)
        self.assertEqual((c["scope"], c["n"], c["role"]), ("role", 6, "SUPPORT"))        # contra apoyos, no contra la media de todo
        self.assertAlmostEqual(c["dpm"][1], 600 / 30)
        self.assertEqual(analysis.average_where(c, "Nami"), "como apoyo (6 partidas)")
        poco = analysis.vs_average(esta, [esta] + apoyos[:3] + tiradores)             # solo tres de apoyo: se queda el modo
        self.assertEqual(poco["scope"], "mode")
        self.assertEqual(analysis.average_where(poco, "Nami"), "en este modo (17 partidas)")

    def test_linea_de_la_sesion_con_los_pl(self):
        import sesion
        h = 3600 * 1000
        g = lambda i, t, w: {"id": str(i), "t": t, "d": 1800, "w": w, "rm": False}
        juegos = [g(1, 10 * h, False), g(2, 11 * h, False), g(3, 12 * h, True), g(4, 13 * h, False)]   # (t = 0 no cuenta como hora)
        s = sesion.current(juegos, 14 * h)
        pls = {"1": {"d": -20}, "2": {"d": -20}, "3": {"d": 20}, "4": {"d": -7}}
        self.assertEqual(sesion.summary_line(s, lambda i: pls.get(i)), "Esta sesión: 1V 3D · −27 PL")
        self.assertEqual(sesion.summary_line(s, lambda i: None if i == "2" else pls.get(i)), "Esta sesión: 1V 3D")     # falta un dato: sin total
        self.assertEqual(sesion.summary_line(sesion.current(juegos[:1], 11 * h), lambda i: None), "")                  # una sola partida
        self.assertEqual(sesion.summary_line(None, lambda i: None), "")

    def test_el_selector_de_linea_de_tu_forma(self):
        import ui_sections, ui_inicio
        from unittest import mock
        g = lambda r, w: {"q": 420, "d": 1800, "k": 3, "de": 4, "a": 5, "cs": 150, "dm": 20000, "v": 30, "c": 1, "w": w, "r": r}
        juegos = [g("SUPPORT", False) for _ in range(14)] + [g("SUPPORT", True) for _ in range(14)] + [g("TOP", True) for _ in range(30)] + [g("MIDDLE", True) for _ in range(5)]
        tarjeta = ui_sections.FormCard.__new__(ui_sections.FormCard)
        with mock.patch.object(ui_inicio, "history_cached", return_value=juegos):
            self.assertEqual(tarjeta.roles(), ["TOP", "SUPPORT"])             # el central, con solo 5 partidas, no se ofrece
            tarjeta.role = "JUNGLE"
            tarjeta.trends()
            self.assertIsNone(tarjeta.role)                                   # una línea sin datos se descarta sola
            tarjeta.role = "SUPPORT"
            self.assertEqual(tarjeta.trends()["n"], 10)

    def test_la_nota_de_rango_solo_dice_lo_que_da_el_cliente(self):
        import players
        base = {"tier": "EMERALD", "division": "IV", "leaguePoints": 0, "wins": 10, "losses": 9}
        self.assertEqual(players.rank_note(players.rank_info(base)), "Estás cerca del límite de la división (0 PL).")
        self.assertEqual(players.rank_note(players.rank_info({**base, "leaguePoints": 47})), "")                    # lejos del límite
        self.assertIn("Serie de ascenso", players.rank_note(players.rank_info({**base, "leaguePoints": 100, "miniSeriesProgress": "WLN"})))
        self.assertIn("aviso de descenso", players.rank_note(players.rank_info({**base, "leaguePoints": 50, "warnings": {"demotionWarning": 2}})))
        self.assertEqual(players.rank_note(players.rank_info({"tier": "MASTER", "leaguePoints": 3})), "")           # en los altos no hay división que bajar
        self.assertEqual(players.rank_note(None), "")

    def test_tu_historial_con_el_campeon(self):
        import form
        g = lambda c, w, r="SUPPORT", k=3, de=4, a=9: {"q": 420, "d": 1800, "k": k, "de": de, "a": a, "c": c, "w": w, "r": r}
        juegos = [g(267, True), g(267, True), g(267, False), g(99, True), g(267, False, r="TOP")]
        self.assertEqual(form.champion_record(juegos, 267, "SUPPORT")[:2], (2, 3))      # sin la de otra línea
        self.assertAlmostEqual(form.champion_record(juegos, 267, "SUPPORT")[2], (3 * 12) / (3 * 4))
        self.assertEqual(form.champion_record(juegos, 267)[:2], (2, 4))                 # sin línea: todas con él
        self.assertIsNone(form.champion_record(juegos[:2], 267))                        # menos de tres
        self.assertIsNone(form.champion_record(None, 267))

    def test_umbrales_de_oro_del_estado_de_la_partida(self):
        eq = lambda k, v, t: {"kills": k, "value": v, "towers": t}
        mk = lambda a, b, t=900: {"me_team": "ORDER", "teams": {"ORDER": a, "CHAOS": b}, "t": t,
                                  "players": [{"team": "CHAOS", "value": 1000}, {"team": "ORDER", "value": 1000}]}
        g = self.live.game_state
        self.assertEqual(g(mk(eq(0, 16000, 0), eq(0, 12000, 0)))[1], "good")      # +4.000 (14 %): vale por dos señales
        self.assertEqual(g(mk(eq(0, 8000, 0), eq(0, 5500, 0)))[1], "warn")        # +2.500 (18 %): por debajo de ORO_GRANDE, una sola
        self.assertEqual(g(mk(eq(0, 5000, 1), eq(0, 4500, 0)))[1], "warn")        # +500 de oro no cuenta (ORO_MIN) y una torre: nada más

    def test_dragon_disponible_y_inhibidores(self):
        live = self.live
        base = {"mode": "CLASSIC", "me_team": "ORDER"}
        self.assertIn("dragón debería estar disponible", live.timers({**base, "t": live.DRAKE_SPAWN + 60}))
        self.assertNotIn("dragón", live.timers({**base, "t": live.DRAKE_SPAWN + 200}) or "")
        ih = lambda n: {**base, "t": 200, "inhib_kills": [(100 + 10 * i, "ORDER" if i % 2 == 0 else "CHAOS") for i in range(n)]}
        self.assertEqual(live.timers(ih(2)).count("nhibidor"), 2)
        self.assertEqual(live.timers(ih(3)).count("nhibidor"), 2)                  # como mucho los dos que antes reaparecen
        self.assertIn("Tu inhibidor", live.timers(ih(1)))

    def test_como_va_la_partida_de_un_vistazo(self):
        eq = lambda k, v, t: {"kills": k, "value": v, "towers": t}
        mk = lambda a, b, vistos=True: {"me_team": "ORDER", "teams": {"ORDER": a, "CHAOS": b},
                                        "players": [{"team": "CHAOS", "value": 1000 if vistos else 0}, {"team": "ORDER", "value": 1000}]}
        g = self.live.game_state
        self.assertEqual(g(mk(eq(20, 30000, 3), eq(10, 24000, 1))), ("Vais por delante", "good"))
        self.assertEqual(g(mk(eq(10, 24000, 1), eq(20, 30000, 3))), ("Vais por detrás", "bad"))
        self.assertEqual(g(mk(eq(10, 24000, 1), eq(11, 24300, 1))), ("Igualada", "warn"))
        self.assertEqual(g(mk(eq(20, 30000, 0), eq(10, 24000, 0)))[1], "good")       # oro y bajas, sin torres
        self.assertEqual(g(mk(eq(20, 30000, 0), eq(10, 24000, 2)))[1], "warn")       # dos a favor y una en contra: pesa una sola
        self.assertEqual(g(mk(eq(3, 2000, 0), eq(2, 1500, 0)))[1], "warn")           # muy pronto: sin datos con peso
        self.assertEqual(g(mk(eq(20, 30000, 3), eq(10, 24000, 1), vistos=False))[1], "good")   # sin ver los objetos rivales, el oro no cuenta; bajas y torres sí
        obj = lambda d, h, g_, br=0: {"kills": 10, "value": 24000, "towers": 1, "dragons": d, "heralds": h, "grubs": g_, "barons": br}
        self.assertEqual(g(mk(obj(0, 0, 0), {**obj(3, 1, 3), "towers": 2}))[1], "bad")        # torres y objetivos en contra, oro y bajas iguales: ya no es «igualada»
        self.assertEqual(g(mk(obj(1, 0, 0), obj(2, 0, 0)))[1], "warn")                       # un dragón de diferencia es ruido
        self.assertEqual(g(mk({**obj(0, 0, 0), "towers": 2}, obj(0, 0, 0, 1)))[1], "warn")   # un Barón en contra (2) compensa una torre a favor
        pronto = lambda a, b, t: {**mk(a, b), "t": t}
        self.assertEqual(g(pronto(eq(8, 10600, 0), eq(7, 10000, 0), 480))[1], "warn")                                      # +600 de oro, una baja: nada
        self.assertEqual(g(pronto({**eq(7, 10000, 1)}, {**eq(5, 10000, 0)}, 600))[1], "warn")                              # 7-5 (16,7 %) y una torre pronto: ni bajas ni torre
        self.assertEqual(g(pronto({**eq(10, 12000, 2)}, {**eq(5, 10000, 0)}, 600))[1], "good")                             # 5 bajas, 2 torres y +2.000 de oro: sí
        self.assertEqual(g(pronto(eq(17, 29200, 1), eq(15, 21900, 1), 872))[1], "good")                                     # +7.300 de oro con 17-15 en bajas: por delante (visto en real, minuto 14)
        self.assertEqual(g(pronto(eq(17, 21900, 1), eq(15, 29200, 1), 872))[1], "bad")
        self.assertEqual(g(pronto(eq(8, 15000, 0), eq(8, 13000, 0), 872))[1], "warn")                                      # +2.000 de oro sin más: no basta
        self.assertIsNone(g({"teams": {}}))
        self.assertIsNone(g(None))

    def test_ventana_y_volver_a_base(self):
        pl = lambda *r: [{"team": "CHAOS", "dead": d, "respawn": s, "pos": p} for d, s, p in r]
        snap = lambda players, t=600: {"mode": "CLASSIC", "me_team": "ORDER", "t": t, "players": players, "teams": {}}
        w = self.live.window_note
        self.assertIn("3 rivales muertos", w(snap(pl((True, 34, "TOP"), (True, 20, "MIDDLE"), (True, 14, "BOTTOM")))))
        self.assertIn("el primero revive en 14 s", w(snap(pl((True, 34, "TOP"), (True, 20, "MIDDLE"), (True, 14, "BOTTOM")))))        # cuenta hasta que revive el primero, no el último
        self.assertEqual(w(snap(pl((True, 34, "TOP"), (True, 20, "MIDDLE"), (True, 6, "BOTTOM")))), "")                                 # el primero revive enseguida
        aliados = [{"team": "ORDER", "dead": True, "respawn": 25, "pos": "TOP"}, {"team": "ORDER", "dead": True, "respawn": 20, "pos": "MIDDLE"}]
        self.assertEqual(w(snap(pl((True, 30, "TOP"), (True, 20, "MIDDLE")) + aliados)), "")                                              # 2-2: ni ventaja
        self.assertIn("su jungla", w(snap(pl((True, 30, "JUNGLE"), (True, 20, "MIDDLE")))))
        self.assertEqual(w(snap(pl((True, 30, "TOP"), (False, 0, "MIDDLE")))), "")          # solo uno
        self.assertEqual(w(snap(pl((True, 10, "TOP"), (True, 9, "MIDDLE")))), "")           # reaparecen enseguida
        self.assertEqual(w({"mode": "ARAM", "me_team": "ORDER", "players": []}), "")
        r = self.live.recall_note
        base = {"mode": "CLASSIC", "t": 1200 - 80, "teams": {}}
        self.assertIn("1:20", r(base, True))                                                  # el Barón a los 20:00
        self.assertEqual(r(base, False), "")                                                  # sin oro para la compra, nada
        self.assertEqual(r({**base, "t": 1200 - 20}, True), "")                               # ya no da tiempo
        self.assertEqual(r({**base, "t": 100}, True), "")                                     # ningún objetivo cerca

    def test_curva_segun_la_duracion(self):
        import form
        g = lambda d, w: {"q": 420, "c": 7, "r": "MIDDLE", "d": d, "w": w, "k": 3, "de": 3, "a": 3}
        cortas = [g(1300, True)] * 8 + [g(1400, False)] * 2
        largas = [g(2000, False)] * 8 + [g(2100, True)] * 2
        self.assertIn("cerrando antes de 25", form.length_note(cortas + largas, 7, "MIDDLE"))
        self.assertIn("partidas largas", form.length_note([dict(x, w=not x["w"]) for x in cortas + largas], 7, "MIDDLE"))
        self.assertEqual(form.length_note(cortas + largas, 8, "MIDDLE"), "")             # otro campeón
        self.assertEqual(form.length_note((cortas + largas)[:12], 7, "MIDDLE"), "")      # poca muestra
        self.assertEqual(form.length_note([g(1300, True), g(2000, True)] * 10, 7), "")   # sin diferencia

    def test_aviso_de_la_definitiva(self):
        n = self.live.level_note
        self.assertIn("nivel 6) y tú no", n({"level": 5}, {"level": 6}, 7.0, "TOP"))
        self.assertIn("Tienes la definitiva (nivel 6)", n({"level": 6}, {"level": 5}, 7.0, "MIDDLE"))
        self.assertEqual(n({"level": 6}, {"level": 6}, 7.0, "TOP"), "")              # los dos la tienen
        self.assertEqual(n({"level": 4}, {"level": 5}, 7.0, "TOP"), "")              # ninguno la tiene
        self.assertIn("nivel 11", n({"level": 10}, {"level": 12}, 14.0, "BOTTOM"))   # el último hito que él pasó y tú no
        self.assertEqual(n({"level": 5}, {"level": 6}, 7.0, "SUPPORT"), "")          # de apoyo no hay duelo de línea
        self.assertEqual(n({"level": 5}, {"level": 6}, 7.0, "JUNGLE"), "")
        self.assertEqual(n({"level": 5}, {"level": 6}, 30.0, "TOP"), "")             # tarde: ya no es la línea
        self.assertEqual(n(None, {"level": 6}, 7.0, "TOP"), "")

    def test_aviso_de_vision_baja(self):
        self.assertIn("Visión baja (0,2 por minuto)", self.live.vision_note({"ward": 2.0}, 10.0, "TOP"))
        self.assertEqual(self.live.vision_note({"ward": 6.0}, 10.0, "TOP"), "")            # 0,6 por minuto: bien
        self.assertIn("0,5 por minuto", self.live.vision_note({"ward": 5.0}, 10.0, "UTILITY"))   # de apoyo se exige más
        self.assertEqual(self.live.vision_note({"ward": 0.0}, 5.0, "TOP"), "")               # demasiado pronto
        self.assertEqual(self.live.vision_note({"ward": 0.0}, 31.0, "TOP"), "")              # ya tarde
        self.assertEqual(self.live.vision_note(None, 10.0, "TOP"), "")

    def test_aviso_del_objetivo_de_subditos(self):
        yo, rival = {"cs": 40}, {"cs": 60}
        self.assertIn("20 súbditos por detrás", self.live.cs_goal_note(yo, rival, 7.5, "TOP"))
        self.assertEqual(self.live.cs_goal_note(yo, rival, 3.0, "TOP"), "")             # demasiado pronto
        self.assertEqual(self.live.cs_goal_note(yo, rival, 11.0, "TOP"), "")            # ya pasó el minuto 10
        self.assertEqual(self.live.cs_goal_note(yo, rival, 7.5, "SUPPORT"), "")         # de apoyo no se farmea
        self.assertEqual(self.live.cs_goal_note({"cs": 55}, rival, 7.5, "TOP"), "")     # 5 de diferencia: ruido
        self.assertEqual(self.live.cs_goal_note(None, rival, 7.5, "TOP"), "")

    def test_los_rivales_que_van_fed(self):
        mk = lambda t, k, d, a, v=0: {"team": t, "k": k, "d": d, "a": a, "value": v}
        gente = [mk("CHAOS", 9, 1, 3, 5000), mk("CHAOS", 5, 2, 0), mk("CHAOS", 4, 0, 1, 7000), mk("CHAOS", 3, 0, 0), mk("ORDER", 12, 0, 4)]
        top = self.live.threats(gente, "CHAOS")
        self.assertEqual([(p["k"], p["d"]) for p in top], [(9, 1), (4, 0)])      # 5/2 no llega a +3; 3/0 a 4 bajas; los tuyos no cuentan
        self.assertEqual(self.live.threats(gente, "CHAOS", limit=1)[0]["k"], 9)
        self.assertEqual(self.live.threats([mk("CHAOS", 2, 0, 5)], "CHAOS"), [])

    def test_suben_este_parche_en_inicio(self):
        import tempfile, parche_stats as ps
        def snap(wr, games=40000):
            lane = {c: {"wr": wr[c], "pr": 8.0, "br": 2.0, "games": games, "share": 90.0, "home": ln} for c, ln in ((1, "top"), (2, "top"))}
            return {"schema": ps.VERSION, "ts": 0, "final": True, "lanes": {"top": lane, "jungle": {}, "middle": {}, "bottom": {}, "support": {}}}
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(ps.risers(d, "26.23", "emerald_plus"))                       # sin nada guardado: no inventa
            for v, wr in (("26.22", {1: 49.0, 2: 50.0}), ("26.23", {1: 52.5, 2: 50.1})):
                ps._write(ps._path(d, f"stats_{ps.internal(v)}_emerald_plus.json"), {**snap(wr), "lanes": {k: {str(c): x for c, x in lane.items()} for k, lane in snap(wr)["lanes"].items()}})
            rows, warn = ps.risers(d, "26.23", "emerald_plus", "top", 5)
            self.assertEqual([r["cid"] for r in rows], [1])                                # 2 sube 0,1: dentro del margen de error

    def test_cifras_de_las_barras_en_vivo(self):
        self.assertEqual(self.live.damage_split({"ad": 6900, "ap": 3100}), (69, 31))
        self.assertIsNone(self.live.damage_split({"ad": 900, "ap": 500}))                      # con poco oro no hay barra
        self.assertEqual(self.live.duel_note({"value": 5000}, {"value": 5300}), "")             # ruido
        self.assertEqual(self.live.duel_note({"value": 1000}, {"value": 1700}), "")             # 700 de oro: quién compró el último componente
        self.assertEqual(self.live.duel_note({"value": 5000}, {"value": 0}), "")                # rival sin ver
        self.assertEqual(self.live.duel_note({"value": 8000}, {"value": 5000}), "Tú vas por delante en objetos.")
        self.assertTrue(self.live.duel_note_good(self.live.duel_note({"value": 8000}, {"value": 5000})))       # verde: es buena noticia
        self.assertFalse(self.live.duel_note_good(self.live.duel_note({"value": 5000}, {"value": 8000})))      # rojo: va por delante él
        self.assertFalse(self.live.duel_note_good(""))

    def test_datos_incompletos_no_rompen(self):
        self.assertIsNone(self.live.summarize({}, self.champs))
        self.assertIsNone(self.live.summarize({"allPlayers": []}, self.champs))
        r = self.live.summarize({"allPlayers": [{"championName": "Nadie", "team": "ORDER"}]}, self.champs)
        self.assertEqual((r["players"][0]["cid"], r["players"][0]["items"], r["players"][0]["value"], r["me_team"], r["t"]), (0, [], 0, "", 0.0))
        self.assertEqual((self.live.clock(872.4), self.live.clock(-5), self.live.money(12345)), ("14:32", "0:00", "12,3k"))
        self.assertEqual((self.live.after(45), self.live.after(94), self.live.after(-3)), ("45 s", "1:34 min", "0 s"))   # lo que falta se dice como duración, no como hora de partida


class BotasQueSeCompran(unittest.TestCase):
    """Se enseñan y se proponen las botas que se compran (nivel 2); la mejora de misión (nivel 3 o más) solo donde toca."""
    IT = {1001: {"n": "Botas", "g": 300, "t": ["Boots"], "depth": None, "into": [3009, 3010], "from": []},
          3009: {"n": "Botas de rapidez", "g": 1000, "t": ["Boots"], "depth": 2, "into": [3170], "from": [1001]},
          3170: {"n": "Marcha veloz", "g": 1000, "t": ["Boots"], "depth": 3, "into": [], "from": [3009]},
          3010: {"n": "Suelas", "g": 900, "t": ["Boots"], "depth": 2, "into": [3013], "from": [1001]},
          3013: {"n": "Almas", "g": 900, "t": ["Boots"], "depth": 3, "into": [3176], "from": [3010]},
          3176: {"n": "Avance eterno", "g": 900, "t": ["Boots"], "depth": 4, "into": [], "from": [3013]},
          3100: {"n": "Objeto", "g": 3000, "t": ["Damage"], "depth": 3, "into": [], "from": []}}

    def test_la_mejora_se_cambia_por_las_que_se_compran(self):
        import shopping
        self.assertEqual(shopping.base_boots(3170, self.IT), 3009)
        self.assertEqual(shopping.base_boots(3176, self.IT), 3010)      # dos niveles por encima
        self.assertEqual(shopping.base_boots(3009, self.IT), 3009)
        self.assertEqual(shopping.base_boots(3100, self.IT), 3100)      # no son botas: no se toca
        self.assertEqual(shopping.base_boots(999, self.IT), 999)

    def test_el_orden_de_compra_propone_las_que_se_compran(self):
        import shopping
        b = {"core": [3100, 3170], "i4": [], "i5": [], "i6": []}
        isb = lambda i: "Boots" in self.IT.get(i, {}).get("t", [])
        orden = shopping.build_order(b, isb, base=lambda i: shopping.base_boots(i, self.IT))
        self.assertIn(3009, orden)
        self.assertNotIn(3170, orden)

    def test_el_aleatorizador_solo_sortea_botas_de_nivel_2(self):
        import randomizer
        self.assertEqual(randomizer.legal_items(self.IT, boots=True), [3009, 3010])

    def test_la_mejora_solo_se_enseña_en_la_linea_de_su_mision(self):
        import types, ui_build
        ui = types.SimpleNamespace(items=self.IT)
        self.assertEqual(ui_build.upgrade_of(ui, "middle", 3009), 3170)
        self.assertIsNone(ui_build.upgrade_of(ui, "bottom", 3009))
        self.assertEqual(ui_build.shop_boots(ui, [3170, 3009, 3010]), [3009, 3010])


class GloboDeObjetos(unittest.TestCase):
    """Todos los objetos enseñan el mismo globo: oro, estadísticas y qué hacen sus pasivas y activas."""
    SANGRIA = ("<mainText><stats><attention>40</attention> de daño de ataque<br><attention>550</attention> de vida</stats><br><br><passive>Tiranía</passive><br>Obtienes un 2.5% de tu "
               "<healing>vida adicional</healing> en forma de <scaleAD>daño de ataque</scaleAD>. Otra frase que no cabe.<br><br><passive>Retribución</passive><br>"
               "Obtienes hasta un 10% de daño.</mainText>")

    def test_resumen_de_la_descripcion_oficial(self):
        import items
        stats, ef = items.summary(self.SANGRIA)
        self.assertEqual(stats, ["40 de daño de ataque", "550 de vida"])
        self.assertEqual([n for n, _b in ef], ["Tiranía", "Retribución"])
        self.assertEqual(ef[0][1], "Obtienes un 2.5% de tu vida adicional en forma de daño de ataque.")      # la primera frase, sin etiquetas

    def test_sin_pasivas_ni_estadisticas_no_rompe(self):
        import items
        self.assertEqual(items.summary(""), ([], []))
        self.assertEqual(items.summary("<mainText><stats></stats><br><br><active>Utilizar</active><br>Restaura 120 de vida.</mainText>"), ([], [("Utilizar", "Restaura 120 de vida.")]))
        stats, ef = items.summary("<mainText>Un objeto sin etiquetas especiales.</mainText>")
        self.assertEqual(ef, [("", "Un objeto sin etiquetas especiales.")])

    def test_el_globo_es_igual_con_o_sin_frase_corta(self):
        import items, itemtext
        s, p = items.summary(self.SANGRIA)
        con = {1: {"n": "Sangría", "g": 3300, "t": [], "d": "", "s": s, "p": p}, 2: {"n": "Sangría", "g": 3300, "t": [], "d": "Una frase corta antigua.", "s": s, "p": p}}
        self.assertEqual(itemtext.tip(con, 1), itemtext.tip(con, 2))          # la frase corta ya no decide qué se ve
        tip = itemtext.tip(con, 1).split(chr(10))
        self.assertEqual(tip[0], "Sangría  ·  3300 de oro")
        self.assertEqual(tip[1], "40 de daño de ataque  ·  550 de vida")
        self.assertTrue(tip[2].startswith("Tiranía: "))
        self.assertEqual(itemtext.tip(con, 99), "")

    def test_datos_antiguos_sin_resumen_usan_la_frase_que_haya(self):
        import itemtext
        viejo = {1: {"n": "X", "g": 1000, "t": [], "d": "Frase antigua."}}
        self.assertIn("Frase antigua.", itemtext.tip(viejo, 1))

    def test_las_notas_de_botas_jungla_y_apoyo(self):
        import itemtext
        it = {1: {"n": "Botas", "g": 1000, "t": ["Boots"], "depth": 2, "into": [2], "s": [], "p": []}, 2: {"n": "Mejora", "g": 1000, "t": ["Boots"], "depth": 3, "into": []},
              3: {"n": "Atlas", "g": 400, "t": ["Lane", "GoldPer"]}}
        self.assertIn("mejoran a Mejora", itemtext.tip(it, 1))
        self.assertNotIn("nivel 2", itemtext.tip(it, 2))
        self.assertIn("Objeto de apoyo", itemtext.tip(it, 3))


class AvisosEnLaSegundaPartida(unittest.TestCase):
    """Con LOL-E abierta dos partidas seguidas, los avisos de objetivo deben sonar en las dos (las claves se repiten: el primer dragón sale siempre a la misma hora)."""
    def ventana(self):
        return _ventana_con_avisos(buy_alert=False, done_alert=False)

    def snap(self, t):
        return {"mode": "CLASSIC", "t": t, "teams": {}, "drake_kills": [], "baron_kills": []}

    def sonidos(self, v, tiempos):
        import sounds
        from unittest import mock
        with mock.patch.object(sounds, "play_game") as p:
            for t in tiempos:
                v.game_alerts(self.snap(t))
        return p.call_count

    def test_tras_partida_nueva_vuelve_a_sonar(self):
        import live
        v, t = self.ventana(), live.DRAKE_SPAWN - 20
        self.assertEqual(self.sonidos(v, [t, t + 10]), 1)          # una sola vez por objetivo
        self.assertEqual(self.sonidos(v, [t + 15]), 0)
        v.new_game_alerts()
        self.assertEqual(self.sonidos(v, [t]), 1)

    def test_si_el_reloj_retrocede_es_otra_partida(self):
        import live
        v, t = self.ventana(), live.DRAKE_SPAWN - 20
        self.assertEqual(self.sonidos(v, [t, 1500]), 1)            # primera partida, hasta el minuto 25
        self.assertEqual(self.sonidos(v, [40, t]), 1)              # otra partida sin aviso de fin de la anterior


class PiezaQueYaPuedesComprar(unittest.TestCase):
    """Con oro parado y sin llegar al objeto entero, se propone la pieza de su receta más cara que sí puedes pagar."""
    ITEMS = {100: {"n": "Gran objeto", "g": 3000, "t": [], "from": [101, 102]}, 101: {"n": "Pieza grande", "g": 1100, "t": [], "from": [103], "into": [100]},
             102: {"n": "Pieza media", "g": 900, "t": [], "from": [103], "into": [100]}, 103: {"n": "Daga", "g": 300, "t": [], "into": [101, 102]}}

    def test_la_mas_cara_que_llegas_a_pagar(self):
        import shopping
        self.assertEqual(shopping.piece_to_buy(100, [], 1500, self.ITEMS), (101, 1100))
        self.assertEqual(shopping.piece_to_buy(100, [], 1000, self.ITEMS), (102, 900))
        self.assertIsNone(shopping.piece_to_buy(100, [], 400, self.ITEMS))                    # ni una pieza que merezca el aviso
        self.assertEqual(shopping.piece_to_buy(100, [101], 1500, self.ITEMS), (102, 900))      # la que ya llevas no se repite

    def test_un_subcomponente_de_lo_que_ya_llevas_no_se_propone(self):
        import shopping
        items = {4: {"n": "G", "g": 3000, "t": [], "from": [2, 3]}, 2: {"n": "Phage", "g": 1100, "t": [], "from": [1], "into": [4]},
                 3: {"n": "Sheen", "g": 700, "t": [], "into": [4]}, 1: {"n": "Rubí", "g": 600, "t": [], "into": [2]}}
        self.assertIsNone(shopping.piece_to_buy(4, [2, 3], 650, items))   # el Rubí ya está dentro del Phage

    def test_next_purchase_y_frase(self):
        import shopping
        r = shopping.next_purchase([100], [], 1500, self.ITEMS)
        self.assertFalse(r["affordable"])
        self.assertEqual(r["piece"], (101, 1100))
        self.assertIn("Pieza grande", shopping.describe(r, self.ITEMS))
        r = shopping.next_purchase([100], [], 3500, self.ITEMS)
        self.assertTrue(r["affordable"])
        self.assertIsNone(r["piece"])                                                          # si llega para el entero, no se habla de piezas
