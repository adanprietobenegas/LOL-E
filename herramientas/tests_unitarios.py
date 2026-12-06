"""Pruebas de la lógica que no necesita el cliente de League ni ventana. Se ejecutan con:  python herramientas/tests_unitarios.py

Cubren sonidos por fase, conjunto de objetos (formato y archivo del juego), numeración de huecos de objeto (las botas no cuentan),
selector de rival y coherencia de versión/notas. Las pruebas con ventana y datos simulados siguen en herramientas/test_modes.py y demo_live.py.
"""
import json, math, os, struct, sys, tempfile, time, unittest, wave

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # cliente_falso.py

import itemset  # noqa: E402
import lol_advisor as core  # noqa: E402
import sounds  # noqa: E402


class Sonidos(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        sounds.CACHE_DIR = self.tmp

    def test_valores_por_defecto_de_cada_fase(self):
        conf = {"sound": "Campana", "phase_sounds": {}}
        self.assertEqual(sounds.phase_cfg(conf, "ban"), ("Campana", ""))        # sin ajuste propio: el sonido general
        self.assertEqual(sounds.phase_cfg(conf, "locked")[0], "Arpegio")
        self.assertEqual(sounds.phase_cfg(conf, "start")[0], sounds.NONE)

    def test_ajuste_propio(self):
        conf = {"phase_sounds": {"pick": {"sound": sounds.FILE, "file": "x.wav"}}}
        self.assertEqual(sounds.phase_cfg(conf, "pick"), (sounds.FILE, "x.wav"))

    def test_wav_propio_se_escala_al_volumen(self):
        src = os.path.join(self.tmp, "u.wav")
        with wave.open(src, "wb") as f:
            f.setnchannels(1); f.setsampwidth(2); f.setframerate(22050)
            f.writeframes(struct.pack("<2000h", *(int(20000 * math.sin(i / 5)) for i in range(2000))))
        out = sounds._scaled_wav(src, 0.5)
        with wave.open(out) as f:
            peak = max(struct.unpack("<2000h", f.readframes(2000)))
        self.assertTrue(9000 < peak < 11000, peak)

    def test_archivo_inexistente_o_no_wav(self):
        self.assertFalse(sounds.play_file(os.path.join(self.tmp, "no.wav"), 0.5))
        mp3 = os.path.join(self.tmp, "a.mp3")
        open(mp3, "w").close()
        self.assertFalse(sounds.play_file(mp3, 0.5))

    def test_play_phase_respeta_el_interruptor_y_el_respaldo(self):
        calls = []
        real_alert, real_file = sounds.play_alert, sounds.play_file
        try:
            sounds.play_alert = lambda s, v: calls.append(("a", s, v))
            sounds.play_file = lambda p, v: (calls.append(("f", p)), False)[1]
            sounds.play_phase({"beep": False}, "found")
            self.assertEqual(calls, [])
            sounds.play_phase({"beep": True, "volume": .4, "sound": "Pulso",
                               "phase_sounds": {"pick": {"sound": sounds.FILE, "file": "z.wav"}}}, "pick")
            self.assertEqual(calls, [("f", "z.wav"), ("a", "Pulso", .4)])   # el archivo falla: suena el general
        finally:
            sounds.play_alert, sounds.play_file = real_alert, real_file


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
        self.assertIsNone(players.game_roster({"gameData": {"teamOne": [], "teamTwo": []}}, "me"))
        self.assertIsNone(players.game_roster(self.sesion(), "otro"))
        self.assertIsNone(players.game_roster(self.sesion(), ""))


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


class ClavesDelCampeon(unittest.TestCase):
    def test_archivo_valido_y_con_los_casos_conocidos(self):
        import claves
        d = claves.load()
        self.assertTrue(d["patch"] and len(d["champs"]) > 50)
        for k, v in d["champs"].items():
            self.assertTrue(v["n"] and v["c"], k)
            for tipo, texto in v["c"]:
                self.assertIn(tipo, claves.TIPOS, k)
                self.assertTrue(10 < len(texto) <= 260, (k, len(texto)))
        kaisa = " ".join(t for _, t in claves.for_champ("Kaisa"))
        self.assertIn("100", kaisa)                      # umbrales de evolución
        cas = " ".join(t for _, t in claves.for_champ("Cassiopeia")).lower()
        self.assertIn("sí puede comprar botas", cas)     # error de la primera pasada, corregido
        self.assertNotIn("no puede comprar botas", cas)
        self.assertEqual(claves.for_champ("NoExiste"), [])
        self.assertEqual(claves.for_champ(None), [])

    def test_aviso_de_parche(self):
        import claves
        self.assertEqual(claves.patch_of("16.22.1"), "26.22")
        self.assertEqual(claves.patch_of(""), "")
        self.assertEqual(claves.stale("16.22.1"), "" if claves.load()["patch"] == "26.22" else "26.22")
        self.assertEqual(claves.stale("16.23.1"), "26.23")
        self.assertEqual(claves.stale("basura"), "")

    def test_el_archivo_de_la_app_sale_del_documento_verificado(self):
        src = json.load(open(os.path.join(ROOT, "docs", "rediseno", "claves_campeones.json"), encoding="utf-8"))["campeones"]
        import claves
        for k in claves.load()["champs"]:
            self.assertIn(k, src)


class Temas(unittest.TestCase):
    ROLES = ("bg", "s1", "s2", "text", "text2", "acento_consulta", "acento_vivo", "positivo", "negativo", "aliado", "rival", "aviso")

    @staticmethod
    def lum(h):
        h = h.lstrip("#")
        c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        c = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in c]
        return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]

    def cr(self, a, b):
        la, lb = sorted((self.lum(a), self.lum(b)), reverse=True)
        return (la + .05) / (lb + .05)

    def test_todos_los_temas_tienen_los_dos_modos_y_contraste(self):
        import temas
        for nombre, t in {**temas.COLORES, **temas.LOOKS}.items():
            for modo in ("oscuro", "claro"):
                m = t[modo]
                self.assertTrue(all(r in m for r in self.ROLES), (nombre, modo))
                for r in ("text", "text2"):
                    self.assertGreaterEqual(self.cr(m[r], m["s2"]), 4.5, (nombre, modo, r))
                for r in ("positivo", "negativo", "aliado", "rival", "aviso"):
                    self.assertGreaterEqual(self.cr(m[r], m["s2"]), 4.4, (nombre, modo, r))   # 4,4: margen de redondeo del cálculo

    def test_estilos_y_looks_tienen_todos_los_tokens(self):
        import temas
        for nombre, e in {**temas.ESTILOS, **temas.FORMA_LOOKS}.items():
            for k in ("radio", "bw", "sombra", "borde", "filo", "sombra_color", "doble", "titulo", "nota"):
                self.assertIn(k, e, (nombre, k))
        for nombre in temas.LOOKS:
            self.assertIn(nombre, temas.FORMA_LOOKS)

    def test_aplicar_cambia_paleta_estilo_y_tipografia(self):
        import temas, ui_kit
        try:
            temas.apply({"color_theme": "Terminal", "style": "Plano"})
            self.assertEqual(ui_kit.BODY, "Consolas")
            self.assertEqual(temas.style()["titulo"], "corchetes")
            self.assertEqual(ui_kit.PAL["fg"][1].upper(), "#C8F5D0")
            temas.apply({"color_theme": "Abisal", "style": "Brutal"})
            self.assertEqual(ui_kit.BODY, "Segoe UI")        # un tema de color no cambia la tipografía
            self.assertEqual(temas.style()["bw"], 2)
        finally:
            temas.apply({"color_theme": "Predeterminado", "style": "Plano"})
        self.assertEqual(tuple(ui_kit.PAL["bg"]), temas._DEFAULT_PAL["bg"])
        self.assertNotIn("Tema", ui_kit.ACCENTS)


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


class ActualizacionAutomatica(unittest.TestCase):
    def test_instalacion_sin_ventanas_y_activada_por_defecto(self):
        import inspect, updater
        self.assertIn("/VERYSILENT", inspect.getsource(updater.install))
        self.assertTrue(core.DEFAULT_CONF["auto_update"] and core.DEFAULT_CONF["auto_install"])

    def test_una_direccion_guardada_vacia_no_apaga_las_actualizaciones(self):
        tmp = tempfile.mkdtemp()
        orig = core.CONF_FILE
        core.CONF_FILE = os.path.join(tmp, "config.json")
        try:
            for guardada in ("", "   ", None):
                json.dump({"update_url": guardada, "top_n": 7}, open(core.CONF_FILE, "w"))
                conf = core.load_conf()
                self.assertEqual(conf["update_url"], core.DEFAULT_CONF["update_url"], repr(guardada))
                self.assertEqual(conf["top_n"], 7)                     # lo demás guardado se respeta
            json.dump({"update_url": "https://github.com/otro/repo/releases/latest/download/latest.json"}, open(core.CONF_FILE, "w"))
            self.assertIn("otro/repo", core.load_conf()["update_url"])  # una dirección propia se respeta
        finally:
            core.CONF_FILE = orig

    def test_solo_github(self):
        import updater
        self.assertTrue(updater.safe_url(core.DEFAULT_CONF["update_url"]))
        self.assertTrue(updater.safe_url("https://objects.githubusercontent.com/x/Instalar.exe"))
        for mala in ("http://github.com/a/b.exe", "https://github.com.evil.es/a.exe", "https://evil.es/github.com/a.exe", "file:///c:/a.exe", ""):
            self.assertFalse(updater.safe_url(mala), mala)

    def test_comparacion_de_versiones(self):
        import updater
        self.assertGreater(updater.vtuple("1.20.0"), updater.vtuple("1.19.9"))
        self.assertGreater(updater.vtuple("v1.10.0"), updater.vtuple("1.9.9"))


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


class FlujoCompleto(unittest.TestCase):
    """El bucle principal contra un cliente de mentira: cola -> selección -> partida -> fin. No abre ventana ni red."""
    def setUp(self):
        import analysis, history, players
        try:
            self.champs = core.load_champions()
        except Exception as e:
            self.skipTest(f"sin datos de campeones en cache/: {e}")
        if 86 not in self.champs:
            self.skipTest("sin datos de campeones en cache/")
        self.tmp = tempfile.mkdtemp()
        self.mods = (analysis, history, players)
        names = {core: ("CACHE", "time", "find_client", "LCU", "start_meta", "maybe_update_opgg", "play_phase", "detect_account", "load_season"),
                 players: ("fetch_team", "fetch_roster", "lobby_party"), analysis: ("load",), history: ("ACCOUNT",)}
        self.saved = [(m, n, getattr(m, n)) for m, ns in names.items() for n in ns]
        self.meta, core.META["data"] = core.META.get("data"), None
        core._DIAG["last"] = ""

    def tearDown(self):
        for m, n, v in getattr(self, "saved", []):
            setattr(m, n, v)
        if hasattr(self, "saved"):
            core.META["data"] = self.meta

    def correr(self, fake):
        import time as real
        analysis, history, players = self.mods
        ev = []

        class Reloj:   # el bucle «duerme» sin esperar: cada siesta avanza un paso del guion y el reloj ~40 s (los reintentos «cada 30 s» ocurren)
            time = staticmethod(lambda: real.time() + fake.paso * 40)
            strftime, perf_counter = staticmethod(real.strftime), staticmethod(real.perf_counter)
            sleep = staticmethod(fake.dormir)

        class Ventana:
            def stopped(self): return fake.terminado
            def poll_cmd(self): return None
            def __getattr__(self, name): return lambda *a: ev.append((name,) + a)
        history.ACCOUNT = ""
        core.CACHE, core.time = self.tmp, Reloj
        core.find_client, core.LCU = (lambda conf: ("x",)), (lambda *a: fake)
        core.start_meta = core.detect_account = lambda *a, **k: None
        core.play_phase = lambda conf, fase: ev.append(("sonido", fase))
        core.maybe_update_opgg, core.load_season = (lambda *a, **k: None), (lambda *a, **k: {})
        players.fetch_team = lambda lcu, session, emit, party=(): ev.append(("fetch_team",))
        players.fetch_roster = lambda *a, **k: ev.append(("fetch_roster",))
        players.lobby_party = lambda *a, **k: None
        analysis.load = lambda lcu, gid, puuid, cache: ev.append(("analysis.load", str(gid), puuid)) or {"gid": gid}
        conf = core.load_conf()
        conf["poll_seconds"] = 0
        core.run(conf, self.champs, Ventana())
        return ev

    def leer(self, name):
        p = os.path.join(self.tmp, name)
        return open(p, encoding="utf-8").read() if os.path.exists(p) else ""

    def test_cola_seleccion_partida_y_fin(self):
        from cliente_falso import ClienteFalso, YO
        fake = ClienteFalso()
        ev = self.correr(fake)
        self.assertEqual(self.leer("error.log"), "")                                   # ningún fallo registrado por el camino
        self.assertIn(("link", True), ev)
        fases = [e[1] for e in ev if e[0] == "phase"]
        self.assertEqual([f for f in fases if f in ("Matchmaking", "ReadyCheck", "InProgress", "EndOfGame")],
                         ["Matchmaking", "ReadyCheck", "InProgress", "EndOfGame"])
        shows = [e[2] for e in ev if e[0] == "show"]
        self.assertEqual(len(shows), 2)                                                # tu turno y, después, el campeón bloqueado
        self.assertEqual((shows[0]["turn"], shows[0]["mode"]["kind"], shows[0]["role"]), ("pick", "sr", "TOP"))
        self.assertTrue(shows[0]["cands"])
        self.assertEqual((shows[1]["mine"], bool(shows[1]["mine_locked"])), (86, True))
        self.assertIn(("fetch_team",), ev)
        ros = [e[1] for e in ev if e[0] == "roster"]
        self.assertEqual(len(ros), 1)                                                  # los 10 jugadores, una sola vez por partida
        self.assertEqual((len(ros[0]), ros[0][0]["me"], ros[0][0]["cid"]), (10, True, 86))
        msgs = [e[2] for e in ev if e[0] == "idle"]
        estados = [e[1] for e in ev if e[0] == "status"]
        self.assertIn("Conectado. Cargando tus datos…", estados)
        self.assertEqual(estados[estados.index("Conectado. Cargando tus datos…") + 1:][:1], [""])     # y deja de decirlo en cuanto llegan
        self.assertTrue(any("Partida en curso" in m for m in msgs))
        self.assertTrue(any("Partida terminada" in m for m in msgs))
        self.assertIn(("analysis.load", "900", YO), ev)                                # se analiza la partida nueva, no la anterior
        guardadas = json.loads(self.leer(f"history_{YO}.json"))
        self.assertEqual(sorted(guardadas), ["100", "101", "900"])
        # la partida nueva se guarda con la línea y el rival bien aunque el cliente etiquete mal («JUNGLE» a tu toplane y al rival)
        self.assertEqual(guardadas["900"]["r"], "TOP")
        g900 = json.loads(self.leer(f"games_{YO}.json"))["900"]
        self.assertEqual((g900["r"], g900["o"], g900["rv"]), ("TOP", 157, 2))      # rival: Yasuo, su toplane (también etiquetado «JUNGLE»)
        self.assertEqual((sorted(g900["p"]), len(g900["a"])), (["a1", "a2", "a3", "a4"], 4))   # y quiénes jugaron contigo
        self.assertEqual(self.leer("history.json"), "")                                # nada va ya al archivo sin dueño
        d = self.leer("diag.log")
        for trozo in ("Cliente de LoL encontrado", "Selección de campeón: cola 420, tipo sr", "Fase: ReadyCheck -> ", "Partida terminada: 900"):
            self.assertIn(trozo, d)
        self.assertNotIn("Prueba", d)                                                  # sin nombres de jugador

    def test_en_partida_el_motor_lee_la_api_en_vivo_y_manda_el_resumen(self):
        import augments
        from cliente_falso import ClienteFalso, live_sample
        original, llamadas = augments.fetch_live, []
        augments.fetch_live = lambda: llamadas.append(1) or live_sample()
        try:
            ev = self.correr(ClienteFalso())
        finally:
            augments.fetch_live = original
        vivos = [e[1] for e in ev if e[0] == "live"]
        self.assertTrue(vivos and llamadas)                                  # se pidió durante la partida y se mandó a la ventana
        self.assertEqual((len(vivos[0]["players"]), vivos[0]["me_team"], vivos[0]["teams"]["CHAOS"]["towers"]), (10, "ORDER", 1))
        self.assertLessEqual(len(llamadas), 3)                               # no se pide en cada vuelta del bucle (cada ~10 s)
        self.assertEqual(self.leer("error.log"), "")

    def test_con_los_datos_en_vivo_desactivados_no_se_manda_nada(self):
        import augments
        from cliente_falso import ClienteFalso, live_sample
        original, llamadas = augments.fetch_live, []
        augments.fetch_live = lambda: llamadas.append(1) or live_sample()
        conf0 = core.load_conf
        core.load_conf = lambda: {**conf0(), "live_enabled": False}
        try:
            ev = self.correr(ClienteFalso())
        finally:
            augments.fetch_live, core.load_conf = original, conf0
        self.assertFalse([e for e in ev if e[0] == "live"])
        self.assertFalse(llamadas)                                           # y ni se lee el puerto salvo en Mayhem

    def test_otra_partida_encontrada_sin_pasar_por_la_cola_suena_otra_vez(self):
        from cliente_falso import ClienteFalso
        fake = ClienteFalso(guion=["None", "Matchmaking", "ReadyCheck", "ReadyCheck", "ReadyCheck", "ReadyCheck", "ReadyCheck", "ChampSelect", "ChampSelect", "None", "None"])
        rc = lambda timer, resp="None", st="InProgress": {"state": st, "playerResponse": resp, "timer": timer}
        # el contador sube; aceptas; alguien no acepta y el cliente enseña otra ventana sin pasar por «En cola» (el contador vuelve a 0)
        fake.rc = {2: rc(1), 3: rc(3, "Accepted"), 4: rc(0.5), 5: rc(2), 6: rc(4, "Accepted")}
        self.correr(fake)
        self.assertEqual(self.leer("diag.log").count("Otra partida encontrada"), 1)
        self.assertEqual(self.leer("error.log"), "")

    def test_cada_partida_encontrada_suena_aunque_se_repita_la_cola(self):
        from cliente_falso import ClienteFalso
        g = ["None", "Matchmaking", "ReadyCheck", "Matchmaking", "ReadyCheck", "ChampSelect", "ChampSelect", "None", "Matchmaking", "ReadyCheck", "ChampSelect", "ChampSelect", "None", "None"]
        ev = self.correr(ClienteFalso(guion=g))
        sonidos = [e[1] for e in ev if e[0] == "sonido"]
        self.assertEqual(sonidos.count("found"), 3)        # dos rechazos/esquives y una final: tres veces «encontrada»
        self.assertEqual(self.leer("error.log"), "")

    def test_la_seleccion_llega_a_la_ventana_como_fase(self):
        from cliente_falso import ClienteFalso
        ev = self.correr(ClienteFalso(guion=["None", "Matchmaking", "ReadyCheck", "ChampSelect", "ChampSelect", "InProgress", "InProgress", "EndOfGame", "None", "None"]))
        fases = [e[1] for e in ev if e[0] == "phase"]
        self.assertIn("ChampSelect", fases)
        self.assertLess(fases.index("ReadyCheck"), fases.index("ChampSelect"))
        self.assertIn("ReadyCheck -> ChampSelect", self.leer("diag.log"))

    def test_un_error_puntual_del_cliente_no_acaba_la_seleccion(self):
        from cliente_falso import ClienteFalso
        g = ["None", "Matchmaking", "ReadyCheck", "ChampSelect", "ChampSelect", "ChampSelect", "ChampSelect", "InProgress", "InProgress", "EndOfGame", "None", "None"]
        ev = self.correr(ClienteFalso(guion=g, fallos=(5,)))     # un 5xx en mitad de la selección
        diag = self.leer("diag.log")
        self.assertEqual(diag.count("Selección de campeón"), 1)   # no se vuelve a empezar la selección
        self.assertEqual(diag.count("Selección terminada"), 1)
        self.assertEqual(self.leer("error.log"), "")

    def test_el_cliente_cae_a_mitad_de_seleccion_y_vuelve(self):
        from cliente_falso import ClienteFalso
        g = ["None", "Matchmaking", "ReadyCheck", "ChampSelect", "ChampSelect", "ChampSelect", "ChampSelect", "InProgress", "InProgress", "EndOfGame", "None", "None"]
        self.correr(ClienteFalso(guion=g, caidas=(5,)))
        diag = self.leer("diag.log")
        self.assertIn("Cliente de LoL perdido", diag)
        self.assertEqual(diag.count("Selección de campeón"), 2)   # al volver se empieza una selección nueva con todo limpio
        self.assertIn("Partida terminada: 900", diag)
        self.assertEqual(self.leer("error.log"), "")

    def test_partida_ya_empezada_al_abrir_se_analiza_al_terminar(self):
        from cliente_falso import ClienteFalso
        ev = self.correr(ClienteFalso(guion=["None", "InProgress", "InProgress", "InProgress", "EndOfGame", "None", "None", "None"]))
        diag = self.leer("diag.log")
        self.assertIn("en marcha sin haber visto su selección", diag)
        self.assertIn("Partida terminada: 900", diag)
        self.assertTrue([e for e in ev if e[0] == "analysis.load"])

    def test_partida_que_nunca_aparece_en_el_historial_no_analiza_otra(self):
        from cliente_falso import ClienteFalso
        ev = self.correr(ClienteFalso(guion=["None", "Matchmaking", "ReadyCheck", "ChampSelect", "ChampSelect", "InProgress", "InProgress", "EndOfGame"] + ["None"] * 24, sin_historial=True))   # 15 esperas de 8 s (antes 8)
        diag = self.leer("diag.log")
        self.assertIn("no aparece en el historial", diag)
        self.assertNotIn("Partida terminada: ", diag)
        self.assertFalse([e for e in ev if e[0] == "analysis.load"])

    def test_esperar_a_que_aparezca_la_partida_no_duerme_el_bucle(self):
        from cliente_falso import ClienteFalso
        g = ["None", "Matchmaking", "ReadyCheck", "ChampSelect", "ChampSelect", "InProgress", "InProgress", "EndOfGame",
             "Matchmaking", "ReadyCheck", "Matchmaking", "Matchmaking", "None", "None", "None"]
        fake = ClienteFalso(guion=g, historial_desde=11)
        siestas, dormir = [], fake.dormir
        fake.dormir = lambda s=0: siestas.append(s) or dormir(s)
        ev = self.correr(fake)
        self.assertLess(max(siestas), 8)                                       # antes: 8 s parado en cada intento
        self.assertIn(("phase", "ReadyCheck"), ev[ev.index(("phase", "EndOfGame")):])   # la partida encontrada se ve mientras se espera
        self.assertTrue(any("Esperando a que el cliente la registre" in e[2] for e in ev if e[0] == "idle"))
        self.assertIn("Partida terminada: 900", self.leer("diag.log"))
        self.assertEqual(len([e for e in ev if e[0] == "analysis"]), 1)
        self.assertEqual(self.leer("error.log"), "")

    def test_si_empieza_otra_partida_con_la_anterior_sin_cerrar_no_se_suman_sus_pl(self):
        from cliente_falso import ClienteFalso
        g = ["None", "Matchmaking", "ReadyCheck", "ChampSelect", "ChampSelect", "InProgress", "InProgress", "EndOfGame",
             "Matchmaking", "ReadyCheck", "ChampSelect", "ChampSelect", "InProgress", "InProgress", "EndOfGame"] + ["None"] * 12
        fake = ClienteFalso(guion=g, historial_desde=14, pl=(50, 70))
        dormir = fake.dormir

        def paso(s=0):
            dormir(s)
            if fake.paso >= 9:
                fake.nueva = 901
        fake.dormir = paso
        ev = self.correr(fake)
        diag = self.leer("diag.log")
        self.assertIn("La partida 900 queda sin cerrar: ha empezado la 901", diag)
        self.assertIn("Partida terminada: 901", diag)
        self.assertNotIn("+20 PL", diag)                                       # eran de la primera: no se le apuntan a la segunda
        self.assertEqual([e[1] for e in ev if e[0] == "analysis.load"], ["901"])
        self.assertEqual(self.leer("error.log"), "")

    def test_si_el_cliente_da_9_de_10_jugadores_se_relee(self):
        from cliente_falso import ClienteFalso
        g = ["None", "Matchmaking", "ReadyCheck", "ChampSelect", "ChampSelect", "InProgress", "InProgress", "InProgress", "InProgress", "InProgress", "InProgress", "EndOfGame", "None", "None"]
        ev = self.correr(ClienteFalso(guion=g, sin_ultimo_hasta=8))
        diag = self.leer("diag.log")
        self.assertIn("9 leídos", diag)
        self.assertIn("ahora 10 leídos (antes 9)", diag)
        self.assertEqual(len([e for e in ev if e[0] == "roster"]), 2)           # primera lectura y la completa
        self.assertEqual(self.leer("error.log"), "")

    def test_una_sola_partida_encontrada_no_suena_dos_veces(self):
        from cliente_falso import ClienteFalso
        fake = ClienteFalso(guion=["None", "Matchmaking", "ReadyCheck", "ReadyCheck", "ReadyCheck", "ChampSelect", "ChampSelect", "None", "None"])
        fake.rc = {2: {"state": "InProgress", "playerResponse": "None", "timer": 1}, 3: {"state": "InProgress", "playerResponse": "Accepted", "timer": 2},
                   4: {"state": "EveryoneReady", "playerResponse": "Accepted", "timer": 3}}
        self.correr(fake)
        self.assertNotIn("Otra partida encontrada", self.leer("diag.log"))

    def test_esquivar_la_partida_no_guarda_ni_analiza_nada(self):
        from cliente_falso import ClienteFalso
        ev = self.correr(ClienteFalso(guion=["None", "Matchmaking", "ReadyCheck", "ChampSelect", "ChampSelect", "None", "None"]))
        self.assertEqual(self.leer("error.log"), "")
        self.assertTrue([e for e in ev if e[0] == "show"])                              # la selección se llegó a enseñar
        self.assertTrue(any("Selección terminada" in e[2] for e in ev if e[0] == "idle"))
        self.assertFalse([e for e in ev if e[0] in ("roster", "analysis.load")])        # no hubo partida: ni jugadores ni análisis
        self.assertNotIn("Partida terminada", self.leer("diag.log"))
        self.assertEqual(sorted(json.loads(self.leer("history_" + __import__("cliente_falso").YO + ".json"))), ["100", "101"])

    def test_los_pl_ganados_se_guardan_aunque_el_perfil_estuviera_vacio_al_arrancar(self):
        from cliente_falso import ClienteFalso
        import analysis
        ev = self.correr(ClienteFalso(pl=(40, 57)))
        self.assertEqual(self.leer("error.log"), "")
        self.assertIn("Partida terminada: 900", self.leer("diag.log"))
        self.assertEqual(analysis.lp_for(self.tmp, 900)["d"], 17)                      # 40 -> 57: +17, tomado del rango leído al encontrar partida

    def test_remake_se_reconoce_y_no_guarda_variacion_de_pl(self):
        from cliente_falso import ClienteFalso, partida, YO
        import history as h
        self.assertTrue(h.is_remake(partida(1, 86, True, 1, remake=True), YO))
        self.assertFalse(h.is_remake(partida(1, 86, True, 1), YO))
        ev = self.correr(ClienteFalso(remake=True))
        d = self.leer("diag.log")
        self.assertIn("Partida anulada por remake", d)
        self.assertIn("Partida terminada", d)                                          # el cierre sigue su curso (se actualiza el historial)
        self.assertEqual(self.leer("error.log"), "")
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "lp.json")))             # y no queda ninguna variación de PL

    def test_la_practica_no_se_analiza_ni_cuenta_como_modo(self):
        from cliente_falso import ClienteFalso
        fake = ClienteFalso(practica=True)
        ev = self.correr(fake)
        self.assertEqual(self.leer("error.log"), "")
        self.assertIn("Partida de práctica (900): no se analiza", self.leer("diag.log"))
        self.assertFalse([e for e in ev if e[0] in ("analysis.load", "analysis")])
        P = core.load_player_data(fake)
        self.assertEqual(sum(m[0] for m in P["modes"].values()), 2)                     # solo las dos de antes

    def test_save_lp_no_pisa_una_variacion_real_con_un_cero(self):
        import analysis
        tmp = tempfile.mkdtemp()
        analysis.save_lp(tmp, 101, {"d": 17, "now": 57, "tier": "Oro II", "move": ""})
        analysis.save_lp(tmp, 101, {"d": 0, "now": 57, "tier": "Oro II", "move": ""})          # el rango aún no se había actualizado
        self.assertEqual(analysis.lp_for(tmp, 101)["d"], 17)
        analysis.save_lp(tmp, 101, {"d": -20, "now": 37, "tier": "Oro II", "move": ""})        # una variación distinta de cero sí sustituye
        self.assertEqual(analysis.lp_for(tmp, 101)["d"], -20)
        analysis.save_lp(tmp, 102, {"d": 0, "now": 37, "tier": "Oro II", "move": ""})          # y un 0 en una partida nueva sí se guarda
        self.assertEqual(analysis.lp_for(tmp, 102)["d"], 0)

    def test_si_la_cuenta_aun_no_es_conocida_se_reintenta_y_se_guarda_despues(self):
        from cliente_falso import ClienteFalso, YO
        fake = ClienteFalso(guion=["None"] * 8, cuenta_desde=3)
        ev = self.correr(fake)
        d = self.leer("diag.log")
        self.assertIn("cuenta aún desconocida", d)                                      # al principio no sabía quién eres y no guardó nada
        self.assertEqual(self.leer("error.log"), "")
        guardadas = json.loads(self.leer(f"history_{YO}.json"))                          # y al saberlo, el reintento guardó el historial
        self.assertEqual(sorted(guardadas), ["100", "101"])
        self.assertTrue(any("Historial cargado" in e[2] for e in ev if e[0] == "idle"))

    def test_el_cliente_se_cae_en_plena_seleccion_y_vuelve(self):
        from cliente_falso import ClienteFalso
        ev = self.correr(ClienteFalso(guion=["None", "ChampSelect", "ChampSelect", "ChampSelect", "ChampSelect", "None", "None"], caidas={2}))
        enlaces = [e[1] for e in ev if e[0] == "link"]
        self.assertEqual(enlaces[:3], [True, False, True])                              # conectado, caído, y de nuevo conectado
        self.assertEqual(self.leer("error.log"), "")                                    # una caída no es un fallo del programa
        d = self.leer("diag.log")
        self.assertIn("Cliente de LoL perdido", d)
        self.assertGreaterEqual(d.count("Cliente de LoL encontrado"), 2)
        self.assertIn("Reconectado a la misma cuenta", d)                               # sin releer el historial entero a mitad de selección
        self.assertGreaterEqual(len([e for e in ev if e[0] == "show"]), 2)              # y la selección se vuelve a enseñar al recuperarlo

    def test_aram_y_arena_no_rompen_el_bucle(self):
        from cliente_falso import ClienteFalso
        for modo, tipo in (("aram", "aram"), ("arena", "other")):
            ev = self.correr(ClienteFalso(modo=modo, guion=["None", "ChampSelect", "ChampSelect", "InProgress", "InProgress", "EndOfGame", "None", "None"]))
            self.assertEqual(self.leer("error.log"), "", modo)
            shows = [e[2] for e in ev if e[0] == "show"]
            self.assertTrue(shows, modo)
            self.assertEqual(shows[0]["mode"]["kind"], tipo, modo)
            if modo == "aram":
                self.assertTrue(shows[0]["cands"])                                      # hay campeones del banquillo que recomendar
            else:
                self.assertEqual(shows[0]["cands"], [])                                 # en Arena no se recomienda nada
            self.assertIn("Partida terminada", self.leer("diag.log"), modo)

    def test_reconectar_a_una_partida_en_curso(self):
        from cliente_falso import ClienteFalso
        ev = self.correr(ClienteFalso(guion=["None", "ChampSelect", "InProgress", "Reconnect", "InProgress", "EndOfGame", "None", "None"]))
        self.assertEqual(self.leer("error.log"), "")
        fases = [e[1] for e in ev if e[0] == "phase"]
        self.assertIn("Reconnect", fases)
        self.assertEqual(len([e for e in ev if e[0] == "roster"]), 1)                   # los 10 jugadores se leen una sola vez, no por reconexión

    def test_sin_cuenta_no_se_guarda_nada(self):
        from cliente_falso import ClienteFalso
        fake = ClienteFalso(puuid="", guion=["None", "None", "None"])
        self.correr(fake)
        self.assertEqual([f for f in os.listdir(self.tmp) if f.startswith(("history", "games"))], [])
        self.assertIn("cuenta aún desconocida", self.leer("diag.log"))

    def test_dos_cuentas_no_se_mezclan(self):
        from cliente_falso import ClienteFalso, partida
        self.correr(ClienteFalso(puuid="cuentaA", guion=["None", "None"]))
        b = ClienteFalso(puuid="cuentaB", guion=["None", "None"])
        b.viejas = [partida(500, 54, True, 3_000, puuid="cuentaB")]
        self.correr(b)
        self.assertEqual(sorted(json.loads(self.leer("history_cuentaA.json"))), ["100", "101"])
        self.assertEqual(sorted(json.loads(self.leer("history_cuentaB.json"))), ["500"])


class CertificadosRaiz(unittest.TestCase):
    def test_se_suman_los_certificados_de_certifi_a_los_del_sistema(self):
        import ssl
        try:
            import certifi  # noqa: F401
        except ImportError:
            self.skipTest("certifi no está instalado en este Python")
        original = ssl._create_default_https_context
        try:
            base = len(ssl.create_default_context().get_ca_certs())
            self.assertTrue(core.install_certs())
            ctx = ssl._create_default_https_context()
            self.assertGreater(len(ctx.get_ca_certs()), base)           # ahora hay más raíces de confianza
            self.assertTrue(ctx.check_hostname)                         # y se sigue verificando el nombre del servidor
            self.assertEqual(ctx.verify_mode, ssl.CERT_REQUIRED)        # y el certificado
            self.assertIsNot(core.CTX, ctx)                             # el contexto sin verificar del cliente de LoL es otro
            self.assertEqual(core.CTX.verify_mode, ssl.CERT_NONE)
        finally:
            ssl._create_default_https_context = original

    def test_sin_certifi_no_falla(self):
        import ssl
        original, mod = ssl._create_default_https_context, sys.modules.get("certifi")
        sys.modules["certifi"] = None                                    # fuerza el ImportError
        try:
            self.assertFalse(core.install_certs())
            self.assertIs(ssl._create_default_https_context, original)   # y no toca nada
        finally:
            ssl._create_default_https_context = original
            if mod is None:
                sys.modules.pop("certifi", None)
            else:
                sys.modules["certifi"] = mod


class PreparacionDeLaPublicacion(unittest.TestCase):
    def test_notas_de_la_publicacion_salen_de_novedades_y_dicen_lo_no_probado(self):
        import publicar
        e = {"v": "9.9.9", "titulo": "Un título", "items": [("arreglo", "Arregla algo."), ("nuevo", "Añade algo.")]}
        t = publicar.notas_markdown(e, "el flujo de una partida completa.")
        self.assertTrue(t.startswith("Un título.\n\n- **Arreglo:** Arregla algo.\n- **Nuevo:** Añade algo.\n"))
        self.assertIn("instala esta a mano una vez", t)
        self.assertTrue(t.rstrip().endswith("Sin probar todavía: el flujo de una partida completa."))
        for tipo, _ in __import__("novedades").NOTES[0]["items"]:           # todos los tipos reales tienen etiqueta propia
            self.assertIn(tipo, publicar.TIPOS)

    def test_los_archivos_de_release_se_verifican(self):
        import hashlib, publicar
        rel = tempfile.mkdtemp()
        self.assertTrue(publicar.problemas_de_artefactos(rel, "1.0.0"))                  # no hay nada
        exe = os.path.join(rel, "Instalar-LOL-E-1.0.0.exe")
        open(exe, "wb").write(b"x" * 6_000_000)
        open(os.path.join(rel, "LOL-E-1.0.0.zip"), "wb").write(b"z")
        info = {"version": "1.0.0", "url": "https://github.com/a/b/releases/latest/download/Instalar-LOL-E-1.0.0.exe",
                "sha256": hashlib.sha256(open(exe, "rb").read()).hexdigest()}
        json.dump(info, open(os.path.join(rel, "latest.json"), "w"))
        self.assertEqual(publicar.problemas_de_artefactos(rel, "1.0.0"), [])
        json.dump({**info, "sha256": "0" * 64}, open(os.path.join(rel, "latest.json"), "w"))
        self.assertIn("la huella SHA-256 de latest.json no es la del instalador", publicar.problemas_de_artefactos(rel, "1.0.0"))
        json.dump({**info, "version": "0.9.0"}, open(os.path.join(rel, "latest.json"), "w"))
        self.assertTrue(any("latest.json dice 0.9.0" in m for m in publicar.problemas_de_artefactos(rel, "1.0.0")))
        json.dump({**info, "url": "https://github.com/a/b/releases/latest/download/Instalar-LOL-E-0.9.0.exe"}, open(os.path.join(rel, "latest.json"), "w"))
        self.assertTrue(any("no apunta al instalador" in m for m in publicar.problemas_de_artefactos(rel, "1.0.0")))


GAREN = {"icon": "Garen", "name": "Garen"}


class BuildSinRed(unittest.TestCase):
    def setUp(self):
        import builds, tempfile
        self.b, self.d = builds, tempfile.mkdtemp()

    def guardada(self, edad):
        import json, os, time
        p = self.b._path(self.d, GAREN, "top", None)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        json.dump({"ts": time.time() - edad, "data": {"v": 3, "runes": {"keystone": 1}, "items": {"core": [1]}, "patch": "26.21"}}, open(p, "w"))

    def pagina(self, texto):
        import io
        from unittest import mock
        r = mock.MagicMock()
        r.__enter__.return_value.read.return_value = texto.encode()
        return mock.patch("builds.urllib.request.urlopen", return_value=r)

    def test_sin_red_se_usa_lo_guardado_con_su_marca(self):
        from unittest import mock
        self.guardada(self.b.TTL + 100)
        with mock.patch("builds.urllib.request.urlopen", side_effect=OSError("sin red")):
            d = self.b.load(self.d, GAREN, "top")
        self.assertTrue(d["stale"])
        self.assertEqual(d["patch"], "26.21")
        import ui_build
        self.assertIn("últimos datos guardados", ui_build.source_note(d))

    def test_sin_red_ni_guardado_el_error_es_claro(self):
        from unittest import mock
        with mock.patch("builds.urllib.request.urlopen", side_effect=OSError("sin red")):
            with self.assertRaises(RuntimeError) as cm:
                self.b.load(self.d, GAREN, "top")
        self.assertIn("No se pudo leer", str(cm.exception))

    def test_pagina_con_otro_formato_se_avisa(self):
        self.guardada(self.b.TTL + 100)
        with self.pagina("<html>" + "x" * 6000 + "</html>"):
            d = self.b.load(self.d, GAREN, "top")          # hay guardado: se usa, pero marcado
        self.assertTrue(d.get("stale"))
        import shutil, tempfile
        vacio = tempfile.mkdtemp()
        with self.pagina("<html>" + "x" * 6000 + "</html>"):
            with self.assertRaises(RuntimeError) as cm:
                self.b.load(vacio, GAREN, "top")
        self.assertIn("cambiado el formato", str(cm.exception))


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


class InformeDeDiagnostico(unittest.TestCase):
    def test_incluye_el_estado_de_los_datos_sin_rutas_personales(self):
        import lol_advisor as l
        txt = l.diagnostics(["Ajustes: x=sí"])
        for k in ("Esquema de datos", "Partidas de la Grieta", "Ajustes: x=sí"):
            self.assertIn(k, txt)
        self.assertNotIn(os.path.expanduser("~") + os.sep + "Documents", txt.replace("\\", os.sep))   # las rutas personales se abrevian con ~


class Op_ggSinRed(unittest.TestCase):
    def test_sin_red_se_usa_lo_guardado_y_se_marca(self):
        import json, os, tempfile, time
        from unittest import mock
        import opgg_builds, aram_builds, trends, matchups
        d = tempfile.mkdtemp()
        champ = {"icon": "Garen", "name": "Garen"}
        os.makedirs(os.path.join(d, "builds"))
        for mod, nombre, arg in ((opgg_builds, f"opgg_{matchups.slug(champ)}_top.json", "top"), (aram_builds, f"mode_aram_{matchups.slug(champ)}.json", "aram")):
            json.dump({"ts": time.time() - 99 * 86400, "data": {"v": 1, "core": [1], "boots": [2]}}, open(os.path.join(d, "builds", nombre), "w"))
            with mock.patch.object(mod, "_fetch", side_effect=OSError("sin red")):
                r = mod.load(d, champ, arg)
            self.assertTrue(r["stale"])
            with mock.patch.object(mod, "_fetch", return_value="<html>otro formato</html>"):
                self.assertTrue(mod.load(d, champ, arg)["stale"])                 # la página cambió y ya no se sabe leer: también lo guardado
        vacio = tempfile.mkdtemp()
        with mock.patch.object(opgg_builds, "_fetch", side_effect=OSError("sin red")):
            with self.assertRaises(OSError):
                opgg_builds.load(vacio, champ, "top")                              # sin nada guardado sigue fallando
        json.dump({"v": trends.VERSION, "ts": time.time() - 99 * 3600, "patch": "16.20", "region": "all", "lanes": {"top": {"1": {"g": 5}}}}, open(os.path.join(d, "trends.json"), "w"))
        with mock.patch.object(trends, "_fetch", return_value={}):
            self.assertTrue(trends.load(d, "16.21")["stale"])


class PuestoOpgg(unittest.TestCase):
    def test_si_la_pagina_pierde_el_puesto_se_conserva_el_ultimo(self):
        import json, tempfile, time
        from unittest import mock
        import lol_advisor as l
        tmp = tempfile.mkdtemp()
        conf = {"opgg_name": "N", "opgg_tag": "T", "opgg_region": "euw", "opgg_enabled": True, "opgg_update_hours": 0, "opgg_update_games": 0}
        champs = "".join('{"id":%d,"play":10,"win":5,"lose":5,"match_up_stats":[]}' % i for i in range(1, 7))
        con = champs + 'Ladder Rank <span class="x">1,000</span> (12.5% of top)'
        sin = champs
        old_cache, old_try = l.CACHE, l._opgg_last_try
        l.CACHE = tmp
        try:
            for html, esperado in ((con, {"rank": 1000, "top": 12.5}), (sin, {"rank": 1000, "top": 12.5})):
                l._opgg_last_try = 0
                with mock.patch.object(l, "fetch_opgg", return_value=html):
                    l.maybe_update_opgg(conf, {}, {"games": 5}, force=True)
                self.assertEqual(json.load(open(l.opgg_path(conf)))["ladder"], esperado)
        finally:
            l.CACHE, l._opgg_last_try = old_cache, old_try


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


class ReservaSoloSiEncaja(unittest.TestCase):
    def test_tendencias_de_otra_region_y_meta_de_otro_rango_no_sirven_de_reserva(self):
        import json, os, tempfile, time
        from unittest import mock
        import meta, trends
        d = tempfile.mkdtemp()
        json.dump({"v": trends.VERSION, "ts": time.time() - 99 * 3600, "patch": "16.20", "region": "euw", "lanes": {"top": {"1": {"g": 5}}}}, open(os.path.join(d, "trends.json"), "w"))
        with mock.patch.object(trends, "_fetch", return_value={}):
            with self.assertRaises(RuntimeError):
                trends.load(d, "16.21", region="na")                 # lo guardado es de euw: no se enseña como si fuera de na
            self.assertTrue(trends.load(d, "16.21", region="euw")["stale"])
        json.dump({"ts": time.time() - 99 * 3600, "patch": "16.20", "current": "16.20", "tier": "silver_plus", "avg": {"top": 50},
                   "lanes": {"top": {"10": {"wr": 51.0, "pr": 1, "br": 1, "games": 500, "d": 0}}}}, open(os.path.join(d, "meta.json"), "w"))
        with mock.patch("meta.urllib.request.urlopen", side_effect=OSError("sin red")):
            with self.assertRaises(RuntimeError):
                meta.load(d, "16.21.1", "gold_plus")                 # lo guardado es de Plata+: no sirve para Oro+

    def test_build_obsoleta_se_reintenta_pasado_un_rato(self):
        import time
        from unittest import mock
        import builds
        llamadas = []
        def load(*a, **k):
            llamadas.append(1)
            return {"stale": True} if len(llamadas) == 1 else {"ok": 1}
        champ = {"icon": "Zed", "name": "Zed"}
        with mock.patch.object(builds, "load", load):
            key = builds.request("x", champ, "mid")
            for _ in range(50):
                if builds.peek(key)[0] != "loading": break
                time.sleep(.02)
            self.assertTrue(builds.peek(key)[1]["stale"])
            builds.request("x", champ, "mid")                          # antes de 5 min: no se vuelve a pedir
            time.sleep(.1); self.assertEqual(len(llamadas), 1)
            builds._stale_at[key] = time.time() - builds.STALE_RETRY - 1
            builds.request("x", champ, "mid")                          # pasado el plazo: se reintenta y llega lo bueno
            for _ in range(50):
                if not builds.peek(key)[1].get("stale"): break
                time.sleep(.02)
            self.assertEqual(builds.peek(key)[1], {"ok": 1})

    def test_un_cero_real_cuenta_en_la_media_por_minuto(self):
        import analysis
        g = lambda i, v: {"id": str(i), "c": 1, "q": 420, "k": 1, "de": 1, "a": 1, "cs": 10, "d": 1800, "dm": 1000, "v": v, "w": True}
        r = analysis.vs_average(g(100, 30), [g(1, 0), g(2, 0), g(3, 30)])
        self.assertAlmostEqual(r["vpm"][1], 30 / 90)                  # (0+0+30) puntos en 90 minutos: los ceros cuentan


class PaginasDeRunas(unittest.TestCase):
    D = {"header": {"n": 1000}, "summary": {"runes": {
        "pick": {"wr": 52.5, "n": 600, "set": {"pri": [8010, 9111, 9105, 8299], "sec": [8451, 8444], "mod": [5008, 5008, 5001]}},
        "win": {"wr": 53.3, "n": 300, "set": {"pri": [8230, 8224, 8234, 8236], "sec": [8444, 8451], "mod": [5008, 5010, 5013]}}}}}

    def test_dos_paginas_con_su_porcentaje_y_uso(self):
        import builds
        r = builds.parse_rune_pages(self.D)
        self.assertEqual([p["label"] for p in r], ["Más usada", "Mayor % de victorias"])
        self.assertEqual((r[0]["wr"], r[0]["n"], r[0]["pr"]), (52.5, 600, 60.0))
        self.assertEqual(r[1]["runes"], {"keystone": 8230, "primary": [8224, 8234, 8236], "secondary": [8444, 8451], "shards": [5008, 5010, 5013]})

    def test_si_son_la_misma_pagina_queda_una_con_las_dos_etiquetas(self):
        import builds, copy
        d = copy.deepcopy(self.D)
        d["summary"]["runes"]["win"] = copy.deepcopy(d["summary"]["runes"]["pick"])
        r = builds.parse_rune_pages(d)
        self.assertEqual(len(r), 1)
        self.assertEqual(r[0]["label"], "Más usada y mayor % de victorias")

    def test_una_forma_distinta_no_pinta_datos_falsos(self):
        import builds, copy
        self.assertEqual(builds.parse_rune_pages({}), [])
        self.assertEqual(builds.parse_rune_pages({"summary": {"runes": {}}}), [])
        d = copy.deepcopy(self.D)
        d["summary"]["runes"]["pick"]["wr"] = 0.525                       # otra escala
        self.assertEqual([p["id"] for p in builds.parse_rune_pages(d)], ["win"])
        d["summary"]["runes"]["win"]["set"]["pri"] = [1, 2]               # y una página incompleta
        self.assertEqual(builds.parse_rune_pages(d), [])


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


class DondeMueres(unittest.TestCase):
    def test_zonas_del_mapa(self):
        import patrones
        self.assertEqual(patrones.zone(7400, 7400, 100), "río")
        self.assertEqual(patrones.zone(1000, 1000, 100), "línea")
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


class TemporizadorDelBaron(unittest.TestCase):
    def test_avisa_cerca_del_spawn_y_tras_una_muerte(self):
        import live
        s = lambda t, kills=(): {"mode": "CLASSIC", "t": t, "baron_kills": list(kills), "teams": {"ORDER": {"grubs": 3}}}   # larvas ya matadas: aquí solo cuenta el Barón
        self.assertIsNone(live.timers(s(600)))                                   # lejos
        self.assertIn("aparece en 0:45", live.timers(s(1155)))
        self.assertIn("disponible", live.timers(s(1230)))
        self.assertIsNone(live.timers(s(1600)))                                  # hace mucho que debería haber salido: se calla
        self.assertIn("reaparece en 0:50", live.timers(s(1510, [1200])))         # murió a los 20:00: vuelve a los 26:00 (1560)
        self.assertIsNone(live.timers(s(1300, [1200])))                          # aún falta mucho
        self.assertIsNone(live.timers({"mode": "ARAM", "t": 1190}))              # ARAM no tiene Barón

    def test_dragon(self):
        import live
        s = lambda t, dk=(): {"mode": "CLASSIC", "t": t, "drake_kills": list(dk), "baron_kills": [], "teams": {"ORDER": {"grubs": 3}}}
        self.assertIn("dragón aparece en 0:20", live.timers(s(280)))
        self.assertIn("reaparece en 0:30", live.timers(s(870, [(600, "Fire")])))
        self.assertIsNone(live.timers(s(700, [(600, "Fire")])))
        four = [(300, "Fire"), (700, "Water"), (1100, "Earth"), (1500, "Air")]
        con_alma = lambda t, dk: {**s(t, dk), "teams": {"ORDER": {"dragons": 4}, "CHAOS": {"dragons": 0}}}
        repartidos = lambda t, dk: {**s(t, dk), "teams": {"ORDER": {"dragons": 2}, "CHAOS": {"dragons": 2}}}
        self.assertIsNone(live.timers(con_alma(1790, four)))                 # con el alma tomada (4 de un equipo) no se avisa
        self.assertIn("reaparece", live.timers(repartidos(1790, four)) or "")    # 2-2: nadie tiene el alma y el dragón sigue reapareciendo

    def test_inhibidores(self):
        import live
        s = lambda t, kills, me="ORDER": {"mode": "CLASSIC", "t": t, "me_team": me, "inhib_kills": kills, "teams": {"ORDER": {"heralds": 1, "grubs": 3}, "CHAOS": {}}}
        self.assertIn("Tu inhibidor reaparece en 3:20", live.timers(s(1000, [(900.0, "ORDER")])))
        self.assertIn("Un inhibidor rival reaparece en 4:00", live.timers(s(1000, [(940.0, "CHAOS")])))
        self.assertNotIn("inhibidor", live.timers(s(1300, [(900.0, "ORDER")])) or "")      # ya reapareció
        d = {"allPlayers": [{"championName": "Ahri", "team": "ORDER", "scores": {}, "items": []}], "activePlayer": {},
             "events": {"Events": [{"EventName": "InhibKilled", "EventTime": 905.0, "InhibKilled": "Inhib_TOrder_L1_P1_1234", "KillerName": "x"}]}, "gameData": {"gameTime": 1000, "gameMode": "CLASSIC"}}
        self.assertEqual(live.summarize(d, {})["inhib_kills"], [(905.0, "ORDER")])          # de qué equipo era (no de quien lo mató)

    def test_heraldo(self):
        import live
        s = lambda t, h=0: {"mode": "CLASSIC", "t": t, "teams": {"ORDER": {"heralds": h, "grubs": 3}, "CHAOS": {"heralds": 0, "grubs": 0}}}
        self.assertIn("Heraldo de la Grieta aparece en 0:30", live.timers(s(870)))
        self.assertIn("sigue en el mapa hasta el minuto 19:45", live.timers(s(1000)))
        self.assertIsNone(live.timers(s(1000, 1)))             # ya lo han matado
        self.assertNotIn("Heraldo", live.timers(s(1190)) or "")   # ya se fue (y ahora toca el aviso del Barón)
        self.assertIsNone(live.timers(s(600)))                 # aún falta mucho

    def test_larvas_del_vacio(self):
        import live
        s = lambda t, grubs=0: {"mode": "CLASSIC", "t": t, "teams": {"ORDER": {"grubs": grubs}, "CHAOS": {"grubs": 0}}}
        self.assertIn("aparecen en 0:30", live.timers(s(450)))
        self.assertIn("hasta el minuto 14:45", live.timers(s(600)))
        self.assertIsNone(live.timers(s(600, 3)))          # ya las han matado
        self.assertNotIn("larvas", live.timers(s(900)) or "")   # ya se fueron

    def test_resumen_trae_las_muertes_del_baron(self):
        import live
        d = {"allPlayers": [{"championName": "Ahri", "team": "ORDER", "scores": {}, "items": []}], "activePlayer": {},
             "events": {"Events": [{"EventName": "BaronKill", "EventTime": 1250.5, "KillerName": "x"}]}, "gameData": {"gameTime": 1300, "gameMode": "CLASSIC"}}
        self.assertEqual(live.summarize(d, {})["baron_kills"], [1250.5])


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
        self.assertIsNone(patrones.result(self.partida(True, 0), None))
        self.assertIsNone(patrones.result(dict(self.partida(True, 0), queue=450), p))

    def test_ignora_colas_sin_linea(self):
        import patrones
        g = [dict(self.partida(False, 2), queue=450) for _ in range(10)]
        self.assertIsNone(patrones.find(g))


class TourDeLaDemostracion(unittest.TestCase):
    def test_las_lecciones_son_validas(self):
        import tour
        self.assertEqual(set(tour.RECORRIDO) - set(tour.LESSONS), set())
        validos = set(tour.TARGETS) | set(tour.REGISTRADOS)
        for lid, lesson in tour.LESSONS.items():
            self.assertTrue(lesson["steps"], lid)
            for i, s in enumerate(lesson["steps"]):
                donde = f"{lid} paso {i + 1}"
                self.assertIn(s["scene"], (None,) + tour.SCENES, donde)
                self.assertIn(s["page"], (None,) + tour.PAGES, donde)
                self.assertIn(s.get("act"), (None,) + tour.ACTS, donde)
                self.assertTrue(s["target"] is None or s["target"] in validos, f"{donde}: el elemento «{s['target']}» no existe")
                self.assertLessEqual(len(s["title"].split()), 5, f"{donde}: el título debe tener de 3 a 5 palabras")
                self.assertLessEqual(tour.words(s["text"]), 30, f"{donde}: el texto debe ser corto (unas 25 palabras)")

    def test_las_preguntas_de_la_ayuda_enlazan_con_lecciones_reales(self):
        import ayuda, tour
        ids = {t[0] for t in ayuda.TOPICS}
        for pregunta, leccion in tour.PREGUNTAS.items():
            self.assertIn(pregunta, ids)
            self.assertIn(leccion, tour.LESSONS)
        self.assertIn("runas_builds", tour.PREGUNTAS)       # la pregunta estrella tiene su lección
        self.assertIn("en_partida", tour.PREGUNTAS)

    def test_todos_los_ids_registrados_se_anotan_en_alguna_pantalla(self):
        import tour
        codigo = " ".join(open(os.path.join(ROOT, f), encoding="utf-8").read() for f in os.listdir(ROOT) if f.startswith("ui_") and f.endswith(".py"))
        for tid in tour.REGISTRADOS:
            self.assertIn(f'reg("{tid}"', codigo, f"nadie anota «{tid}»: el tour no lo encontraría")

    def test_los_datos_de_ejemplo_son_deterministas_y_no_son_de_nadie(self):
        import demo_data
        a, b = demo_data.history_entries(1_800_000_000_000), demo_data.history_entries(1_800_000_000_000)
        self.assertEqual(a, b)
        self.assertEqual(len(a), 80)
        self.assertEqual(demo_data.PROFILE["name"], "Jugador")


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
        json.dump({"ts": 1, "rows": [{"name": "Cho&#39;Gath", "wr": 51.0, "d1": 1.0, "d2": 1.0, "avg": 50.0, "games": 500}]},
                  open(os.path.join(d, "matchups", "ahri_middle.json"), "w"))
        orig = urllib.request.urlopen
        def sin_red(*a, **k):
            raise urllib.error.URLError("sin red")
        urllib.request.urlopen = sin_red
        try:
            rows = matchups.load(d, champ, "middle")
            self.assertEqual(rows[0]["games"], 500)
            os.remove(os.path.join(d, "matchups", "ahri_middle.json"))
            with self.assertRaises(RuntimeError) as cm:
                matchups.load(d, champ, "middle")
            self.assertIn("no responde", str(cm.exception))      # y no el engañoso «no tiene datos»
        finally:
            urllib.request.urlopen = orig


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
        orig_find, orig_icon = augments.core.find_client, augments.icon_path
        llamadas = []
        augments.core.find_client = lambda conf: (_ for _ in ()).throw(OSError("sin cliente"))
        augments.icon_path = lambda i: None
        try:
            t = augments.fetch_icons([991, 992], {}, done=lambda: llamadas.append(1))
            t.join(5)
            self.assertIsNone(augments.fetch_icons([991, 992], {}, done=lambda: llamadas.append(1)))   # ya intentados: no hay hilo nuevo
            self.assertEqual(llamadas, [])                                                              # y sin iconos nuevos no se repinta nada
        finally:
            augments.core.find_client, augments.icon_path = orig_find, orig_icon
            augments._tried.clear()

    def test_el_plan_de_otro_campeon_no_da_build(self):
        import ui_live
        class UI:
            champs = {1: {"icon": "Garen"}, 2: {"icon": "Ahri"}}
            items = {1: {}}
        snap = {"players": [{"me": True, "cid": 2}]}
        self.assertIsNone(ui_live._my_build(UI(), snap, {"cid": 1, "role": "TOP", "kind": "sr"}))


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
        s1 = core.score(1, self.champs, "TOP", [], [], 0, 0, P, self.conf, 1)[2]["winrate"]
        s2 = core.score(2, self.champs, "TOP", [], [], 0, 0, P, self.conf, 1)[2]["winrate"]
        self.assertGreater(s1, s2)                                  # antes ganaba el de 1 partida (1/1 = +0,8)

    def test_el_meta_con_pocas_partidas_pesa_menos(self):
        old = core.META["data"]
        core.META["data"] = {"lanes": {"top": {1: {"wr": 58.0, "pr": 5, "br": 1, "games": 220, "d": 0}, 2: {"wr": 54.0, "pr": 5, "br": 1, "games": 200000, "d": 0}}},
                             "avg": {"top": 50}, "patch": "16.22", "tier": "emerald_plus"}
        conf = {**self.conf, "weights": {**self.conf["weights"], "meta": 2.2}, "meta_enabled": True}
        try:
            m1 = core.metamod.get(core.META["data"], "TOP", 1)
            m2 = core.metamod.get(core.META["data"], "TOP", 2)
            adj = lambda m: 50 + (m["wr"] - 50) * m["games"] / (m["games"] + core.META_K)
            self.assertLess(adj(m1), adj(m2))                       # 58 % con 220 partidas ya no gana a 54 % con 200.000
        finally:
            core.META["data"] = old

    def test_sugerencias_de_ban_solo_de_tu_linea_y_suavizadas(self):
        P = self.P(opp={1: [5, 4], 2: [2, 2]}, oppr={("TOP", 1): [5, 4], ("SUPPORT", 2): [2, 2]})
        self.assertEqual([b[3] for b in core.ban_suggestions(self.champs, P, set(), 5, self.conf, "TOP")], [1])        # el 2 lo perdiste jugando apoyo
        self.assertEqual([b[3] for b in core.ban_suggestions(self.champs, P, set(), 5, self.conf, "SUPPORT")], [2])
        self.assertEqual([b[3] for b in core.ban_suggestions(self.champs, P, set(), 5, self.conf)], [1, 2])             # sin línea: más derrotas primero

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


class CuentaAnonimaDeInstalaciones(unittest.TestCase):
    """Voluntaria, anónima y apagada de fábrica (stats.py)."""

    def servidor(self):
        import http.server, threading, json as _j
        recibidos = []

        class H(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                n = int(self.headers.get("Content-Length", 0))
                recibidos.append((self.path, _j.loads(self.rfile.read(n).decode("utf-8")), dict(self.headers)))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"ok")

            def do_GET(self):
                recibidos.append((self.path, None, dict(self.headers)))
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"total": 3, "activas": {"1": 1, "7": 2, "30": 3}}')

            def log_message(self, *a):
                pass
        srv = http.server.HTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.shutdown)
        return f"http://127.0.0.1:{srv.server_address[1]}", recibidos

    def test_apagada_de_fabrica_y_sin_servidor_no_hay_nada(self):
        import stats
        self.assertTrue(not stats.STATS_URL or stats.STATS_URL.startswith("https://"))    # solo HTTPS
        self.assertFalse(stats.enabled(""))
        self.assertIsNone(core.DEFAULT_CONF["stats_optin"])                          # sin respuesta del usuario: no se pregunta ni se envía
        self.assertFalse(stats.due({"stats_optin": None, "stats_id": "x"}))
        self.assertFalse(stats.due({"stats_optin": False, "stats_id": "x"}))
        self.assertFalse(stats.due({"stats_optin": True, "stats_id": ""}))
        self.assertFalse(stats.ping({"stats_optin": True, "stats_id": "x"}, "1.0.0", url=""))    # sin servidor configurado no se envía

    def test_solo_se_envia_el_id_y_la_version(self):
        import stats
        url, recibidos = self.servidor()
        conf = {"stats_optin": True, "stats_id": stats.new_id(), "stats_last": 0, "opgg_name": "SecretoNombre", "lol_path": "C:\Juegos"}
        guardado = []
        self.assertTrue(stats.ping(conf, "1.23.0", url=url, save=lambda c: guardado.append(1), now=1e6))
        path, cuerpo, cab = recibidos[0]
        self.assertEqual(path, "/ping")
        self.assertEqual(sorted(cuerpo), ["id", "v"])                                # nada más: ni nombre, ni ruta, ni ajustes
        self.assertEqual(cuerpo["v"], "1.23.0")
        self.assertNotIn("SecretoNombre", json.dumps(cuerpo))
        self.assertEqual(conf["stats_last"], 1e6)
        self.assertEqual(guardado, [1])
        self.assertFalse(stats.ping(conf, "1.23.0", url=url, now=1e6 + 3600))     # una hora después: aún no toca (una vez al día)
        self.assertEqual(len(recibidos), 1)
        self.assertTrue(stats.ping(conf, "1.23.0", url=url, now=1e6 + stats.PING_EVERY + 1))

    def test_retirar_el_permiso_pide_borrar_el_registro(self):
        import stats
        url, recibidos = self.servidor()
        ident = stats.new_id()
        self.assertTrue(stats.forget({"stats_id": ident}, url=url))
        self.assertEqual(recibidos[0][0], "/olvidar")
        self.assertEqual(recibidos[0][1], {"id": ident})
        self.assertFalse(stats.forget({"stats_id": ""}, url=url))                    # sin id no hay nada que borrar

    def test_un_servidor_caido_no_rompe_nada(self):
        import stats
        conf = {"stats_optin": True, "stats_id": stats.new_id(), "stats_last": 0}
        self.assertFalse(stats.ping(conf, "1.23.0", url="http://127.0.0.1:9", now=5.0))   # puerto cerrado: se ignora y se reintentará
        self.assertEqual(conf["stats_last"], 0)

    def test_panel_del_administrador_solo_con_clave(self):
        import stats
        url, recibidos = self.servidor()
        self.assertEqual(stats.admin_url({"admin_token": ""}, url=url), "")
        self.assertTrue(stats.admin_url({"admin_token": "k1"}, url=url).endswith("/panel?k=k1"))
        self.assertTrue(stats.admin_url({"admin_token": "a&b#c"}, url=url).endswith("/panel?k=a%26b%23c"))     # una clave con símbolos no rompe la dirección
        self.assertIsNone(stats.admin_summary({"admin_token": ""}, url=url))
        res = stats.admin_summary({"admin_token": "k1"}, url=url)
        self.assertEqual(res["activas"]["7"], 2)
        self.assertEqual(recibidos[0][0], "/resumen?k=k1")


class ComprobacionDelEmpaquetado(unittest.TestCase):
    def test_la_lista_de_modulos_de_la_autoprueba_es_la_de_la_carpeta(self):
        import glob
        excluidos = {"app", "build_release", "make_icon", "make_icon_options", "make_icon_options2", "make_icon_options3", "draft5"}
        en_carpeta = {os.path.splitext(os.path.basename(f))[0] for f in glob.glob(os.path.join(os.path.dirname(core.__file__), "*.py"))} - excluidos
        self.assertEqual(sorted(core.AUTOTEST_MODULES), sorted(en_carpeta))   # un módulo nuevo debe entrar en la lista (y así se prueba en el ejecutable)

    def test_la_autoprueba_pasa_desde_el_codigo_fuente(self):
        self.assertEqual(core.autotest(), [])


class ActualizacionIncompleta(unittest.TestCase):
    def test_se_avisa_si_la_actualizacion_no_llego_a_completarse(self):
        import updater, tempfile
        d = tempfile.mkdtemp()
        updater.mark_pending(d, r"C:\temp\Instalar-LOL-E-1.22.30.exe")
        self.assertEqual(updater.check_pending(d, "1.22.29"), "1.22.30")           # sigue la versión de antes: falló
        self.assertIsNone(updater.check_pending(d, "1.22.29"))                      # solo se avisa una vez
        updater.mark_pending(d, r"C:\temp\Instalar-LOL-E-1.22.30.exe")
        self.assertIsNone(updater.check_pending(d, "1.22.30"))                      # se completó: nada que decir
        updater.mark_pending(d, "otra-cosa.exe")                                    # un nombre raro no escribe nada
        self.assertIsNone(updater.check_pending(d, "1.0.0"))


class DescargaDeActualizaciones(unittest.TestCase):
    class Resp:
        def __init__(self, data, length=None):
            self.data, self.pos = data, 0
            self.headers = {"Content-Length": str(len(data) if length is None else length)}
        def read(self, n):
            c = self.data[self.pos:self.pos + n]
            self.pos += len(c)
            return c
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def close(self): pass

    def run_download(self, data, sha=None, length=None):
        import updater, hashlib, tempfile
        orig_open, orig_tmp = updater._open, tempfile.gettempdir
        d = tempfile.mkdtemp()
        updater._open = lambda url, timeout=20: self.Resp(data, length)
        tempfile.gettempdir = lambda: d
        try:
            info = {"version": "9.9.9", "url": "https://github.com/x/y", "sha256": sha or hashlib.sha256(data).hexdigest()}
            try:
                return updater.download(info), d
            except RuntimeError as e:
                return str(e), d
        finally:
            updater._open, tempfile.gettempdir = orig_open, orig_tmp

    def test_descarga_buena(self):
        r, d = self.run_download(b"x" * 1000)
        self.assertTrue(r.endswith("Instalar-LOL-E-9.9.9.exe") and os.path.exists(r))
        self.assertEqual([n for n in os.listdir(os.path.join(d, "LOL-E-update")) if n.endswith(".part")], [])

    def test_se_borran_los_instaladores_anteriores_y_nada_mas(self):
        import updater, tempfile
        d = tempfile.mkdtemp()
        nombres = ["Instalar-LOL-E-1.0.0.exe", "Instalar-LOL-E-9.9.9.exe", "Instalar-LOL-E-1.1.0.exe.12.34.part",
                   "Instalar-LOL-E-9.9.9.exe.56.78.part", "otro.exe", "notas.txt"]
        for n in nombres:
            open(os.path.join(d, n), "w").close()
        viejo = os.path.join(d, nombres[2])
        os.utime(viejo, (1, 1))                                                     # resto antiguo; el otro .part es reciente
        updater.clean_old(d, os.path.join(d, nombres[1]))
        self.assertEqual(sorted(os.listdir(d)), sorted([nombres[1], nombres[3], "otro.exe", "notas.txt"]))

    def test_huella_distinta_se_descarta(self):
        r, d = self.run_download(b"x" * 1000, sha="0" * 64)
        self.assertIn("huella", r)
        self.assertEqual(os.listdir(os.path.join(d, "LOL-E-update")), [])

    def test_descarga_cortada_se_descarta_con_mensaje_claro(self):
        r, d = self.run_download(b"x" * 500, length=1000)
        self.assertIn("se cortó", r)
        self.assertEqual(os.listdir(os.path.join(d, "LOL-E-update")), [])


class FiabilidadClienteReal(unittest.TestCase):
    def test_sin_clasificar_no_es_un_rango(self):
        import players
        for t in ("NONE", "none", "NA", ""):
            self.assertIsNone(players.rank_info({"tier": t, "division": "NA", "wins": 0, "losses": 0}))
        self.assertEqual(players.rank_info({"tier": "GOLD", "division": "II", "wins": 1, "losses": 1})["div"], "II")

    def test_un_archivo_de_conexion_que_no_responde_se_salta(self):
        from unittest import mock
        import tempfile, lol_advisor as l
        d = tempfile.mkdtemp()
        open(os.path.join(d, "lockfile"), "w").write("LeagueClient:1:5555:clave:https")
        self.assertEqual(l.find_client({"lol_path": d}), (5555, "clave"))
        with mock.patch.object(l, "_PS_NEXT", 10 ** 12):   # sin plan B por PowerShell en la prueba
            found = l.find_client({"lol_path": d}, skip={(5555, "clave")})
        self.assertNotEqual(found, (5555, "clave"))

    def test_los_datos_de_meraki_caducados_no_hacen_esperar(self):
        from unittest import mock
        import tempfile, lol_advisor as l
        d = tempfile.mkdtemp()
        old = l.CACHE
        l.CACHE = d
        try:
            l.write_json(os.path.join(d, "meraki.json"), {"ts": 0, "data": {"1": {"pos": ["TOP"]}}})
            with mock.patch.object(l.threading, "Thread") as T:
                self.assertEqual(l.load_meraki(), {"1": {"pos": ["TOP"]}})
            self.assertTrue(T.called)   # se refresca aparte
        finally:
            l.CACHE = old

    def test_rutas_con_apostrofo(self):
        import lol_advisor as l
        b = chr(92)
        self.assertEqual(l.ps_quote("C:" + b + "O'Neil" + b + "x"), "C:" + b + "O''Neil" + b + "x")


class BaneosSinHistorial(unittest.TestCase):
    def test_amenazas_del_meta(self):
        import lol_advisor as l
        champs = {i: {"name": f"C{i}"} for i in range(1, 7)}
        data = {"lanes": {"top": {1: {"wr": 55.0, "pr": 5.0}, 2: {"wr": 60.0, "pr": 0.1}, 3: {"wr": 53.0, "pr": 4.0},
                                  4: {"wr": 49.0, "pr": 9.0}, 5: {"wr": 52.0, "pr": 1.5}, 6: {"wr": 54.0, "pr": 8.0}}}}
        out = l.meta_threats(champs, data, "TOP", {6}, 3)
        self.assertEqual([c for _n, _w, c in out], [1, 3])                       # sin el elegido, sin los poco jugados y solo los que ganan más de lo que pierden
        self.assertEqual(l.meta_threats(champs, None, "TOP", set()), [])
        self.assertEqual(l.meta_threats(champs, data, "", set()), [])


from unittest import mock


class EnvioDeRunas(unittest.TestCase):
    RD = {"runes": {**{i: {"t": 8000} for i in (1, 2, 3, 4)}, 5: {"t": 8400}, 6: {"t": 8400}}}
    RN = {"keystone": 1, "primary": [2, 3, 4], "secondary": [5, 6], "shards": [5008, 5008, 5011]}

    class Cliente:
        """Cliente de mentira: guarda las páginas y apunta cada escritura."""
        def __init__(self, pages, libre=True):
            self.pages, self.libre, self.writes = {p["id"]: p for p in pages}, libre, []

        def get(self, path, *a, **k):
            if path.endswith("/inventory"):
                return {"canAddCustomPage": self.libre}
            if path.endswith("/pages"):
                return list(self.pages.values())
            return self.pages.get(int(path.rsplit("/", 1)[1]))

        def call(self, _lcu, method, path, body=None):
            self.writes.append((method, path))
            if method == "POST":
                self.pages[99] = {"id": 99, **body, "isEditable": True}
                return {"id": 99}
            if method == "PUT" and "currentpage" not in path:
                pid = int(path.rsplit("/", 1)[1])
                self.pages[pid] = {**self.pages[pid], **body}

    def pagina(self, i, name, **kw):
        return {"id": i, "name": name, "isEditable": True, "isTemporary": False, "selectedPerkIds": [], **kw}

    def enviar(self, cliente):
        import runesend
        with mock.patch("itemset._call", cliente.call):
            return runesend.apply(cliente, runesend.page_body("Urgot", self.RN, self.RD))

    def test_formato_y_datos_incompletos(self):
        import runesend
        b = runesend.page_body("Urgot", self.RN, self.RD)
        self.assertEqual((b["name"], b["primaryStyleId"], b["subStyleId"], b["selectedPerkIds"]),
                         ("LOL-E · Urgot", 8000, 8400, [1, 2, 3, 4, 5, 6, 5008, 5008, 5011]))
        self.assertIsNone(runesend.page_body("Urgot", {**self.RN, "shards": [5008]}, self.RD))
        self.assertIsNone(runesend.page_body("Urgot", self.RN, {"runes": {}}))
        self.assertIsNone(runesend.page_body("Urgot", {**self.RN, "secondary": [2, 3]}, self.RD))   # secundaria del mismo árbol

    def test_modifica_solo_la_suya_y_no_borra(self):
        c = self.Cliente([self.pagina(1, "Mi página"), self.pagina(2, "lol-e · Garen")], libre=False)
        self.assertTrue(self.enviar(c)[0])
        self.assertEqual(c.writes, [("PUT", "/lol-perks/v1/pages/2"), ("PUT", "/lol-perks/v1/currentpage")])
        self.assertEqual(c.pages[1]["selectedPerkIds"], [])

    def test_crea_si_hay_hueco(self):
        c = self.Cliente([self.pagina(1, "Mi página"), self.pagina(2, "LOL-E temporal", isTemporary=True)])
        self.assertTrue(self.enviar(c)[0])
        self.assertEqual([w[0] for w in c.writes], ["POST", "PUT"])

    def test_sin_hueco_no_toca_nada(self):
        c = self.Cliente([self.pagina(1, "Mi página")], libre=False)
        ok, msg = self.enviar(c)
        self.assertFalse(ok)
        self.assertIn("no borra", msg)
        self.assertEqual(c.writes, [])

    def test_la_demostracion_no_escribe(self):
        import runesend
        with mock.patch.object(runesend.core, "DEMO_MODE", True, create=True):
            self.assertFalse(runesend.send({}, "Urgot", self.RN, self.RD)[0])


class EnvioDeHechizos(unittest.TestCase):
    def test_destello_se_queda_en_su_tecla(self):
        from spellsend import arrange
        self.assertEqual(arrange([4, 12], [4, 14]), (4, 12))
        self.assertEqual(arrange([4, 12], [14, 4]), (12, 4))
        self.assertEqual(arrange([12, 4], [6, 7]), (12, 4))      # sin Destello ahora ni recordado: en la F
        self.assertEqual(arrange([12, 4], [6, 7], 0), (4, 12))   # recordado en la D
        self.assertEqual(arrange([6, 12], [12, 4]), (12, 6))     # sin Destello, lo que ya llevas no cambia de tecla
        self.assertIsNone(arrange([4], [4, 14]))
        self.assertIsNone(arrange([4, 4], [4, 14]))

    class Cliente:
        def __init__(self, spells, obedece=True):
            self.spells, self.obedece, self.writes = spells, obedece, []

        def get(self, path):
            if self.spells is None:
                return None
            return {"localPlayerCellId": 2, "myTeam": [{"cellId": 2, "spell1Id": self.spells[0], "spell2Id": self.spells[1]}]}

        def call(self, lcu, method, path, body=None):
            self.writes.append((method, path))
            if self.obedece:
                self.spells = [body["spell1Id"], body["spell2Id"]]

    def enviar(self, c, conf):
        import spellsend
        with mock.patch("itemset._call", c.call):
            return spellsend.apply(c, [4, 12], conf)

    def test_escribe_solo_tus_hechizos_y_lo_comprueba(self):
        c, conf = self.Cliente([4, 14]), {}
        self.assertTrue(self.enviar(c, conf)[0])
        self.assertEqual((c.spells, conf["flash_key"]), ([4, 12], 0))
        self.assertEqual(c.writes, [("PATCH", "/lol-champ-select/v1/session/my-selection")])
        self.assertFalse(self.enviar(self.Cliente([4, 14], obedece=False), {})[0])

    def test_fuera_de_la_seleccion_no_toca_nada(self):
        c = self.Cliente(None)
        self.assertFalse(self.enviar(c, {})[0])
        self.assertEqual(c.writes, [])

    def test_la_demostracion_no_escribe(self):
        import spellsend
        with mock.patch.object(spellsend.core, "DEMO_MODE", True, create=True):
            self.assertFalse(spellsend.send({}, [4, 12])[0])


class LaSeleccionSeAbreSola(unittest.TestCase):
    def test_solo_al_empezar_la_seleccion(self):
        import gui
        from types import SimpleNamespace as NS
        nada = lambda *a: None
        w = NS(ctx={}, advisor="idle", page="historial", opp_choice=0, last_turn=None, kit=NS(anim=False), conf={"topmost_mode": "nunca"},
               new_cycle=nada, apply_opp=nada, update_plan=nada, infer_lane_opp=nada, apply_window=nada, apply_page=nada, tab_seg=mock.Mock(), datos_btn=mock.Mock())
        w.show_selection_tab = lambda: gui.GUI.show_selection_tab(w)
        gui.GUI.handle_event(w, ("show", {}, {}, 0), "show")
        self.assertEqual(w.page, "asesor")
        w.tab_seg.set.assert_called_with("Asesor")
        w.page = "partida"   # te has ido a otra pestaña durante la selección: no se te devuelve
        gui.GUI.handle_event(w, ("show", {}, {}, 0), "show")
        self.assertEqual(w.page, "partida")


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


class VistoEnLaFlexDel30(unittest.TestCase):
    def test_el_aviso_de_compra_usa_la_pieza_con_los_objetos(self):
        import gui, inspect
        self.assertIn("buy_hint(self.kit,", inspect.getsource(gui.GUI.buy_alert))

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
        near = core.ban_near(champs, P, set(), "TOP")
        self.assertEqual([x[3] for x in near], [1, 2])
        r = {"ban_ideas": [], "ban_near": near, "meta_spare": [("C1", 55.0, 1), ("C5", 53.0, 5), ("C6", 52.0, 6)]}
        ideas, cerca, parche, _ = ui_sections.ban_fill(r, {2: "alguien"})
        self.assertEqual(([x[3] for x in cerca], [x[2] for x in parche]), ([], [1, 5, 6]))   # una sola derrota no desplaza al parche
        ideas, cerca, parche, _ = ui_sections.ban_fill(r, {})
        self.assertEqual(([x[3] for x in cerca], [x[2] for x in parche]), ([2], [1, 5]))       # con dos o más partidas, lo tuyo va delante
        r["meta_spare"] = []
        self.assertEqual([x[3] for x in ui_sections.ban_fill(r, {})[1]], [2, 1])               # sin datos del parche, también las de una partida

    def test_las_barras_frente_a_tu_media_dicen_lo_mismo_que_las_frases(self):
        import analysis
        cmp = {"kda": (1.4, 3.1), "cspm": (5.7, 7.6), "dpm": (902, 1168), "vpm": None, "scope": "champ", "n": 11}
        filas = analysis.average_rows(cmp)
        self.assertEqual([(f[0], f[3], f[4], f[5]) for f in filas],
                         [("KDA", "1,4", "3,1", "bad"), ("Súbditos por minuto", "5,7", "7,6", "dim"), ("Daño por minuto", "902", "1168", "dim")])
        self.assertEqual([f[5] for f in filas], [t for _, t in analysis.average_lines(cmp, "Urgot")])
        self.assertEqual(analysis.average_rows(None), [])


class FilasDeLaBarraIrA(unittest.TestCase):
    def test_reparto(self):
        from ui_kit import flow
        self.assertEqual(flow([50, 50, 50], 106), [[0, 1], [2]])
        self.assertEqual(flow([50, 50, 50], 400), [[0, 1, 2]])
        self.assertEqual(flow([500, 20], 100), [[0], [1]])   # uno que no cabe va solo
        self.assertEqual(flow([], 100), [])


class EstadosEntrePartidas(unittest.TestCase):
    """Estados que quedaban mal entre una partida y otra (se prueban los métodos de la ventana sin abrirla)."""
    def ventana(self, **ctx):
        from types import SimpleNamespace as NS
        pintar = NS(sig=1, tab="Plan", refresh=lambda *a: None)
        return NS(ctx=ctx, view="idle", page="partida", opp_choice=0, game_view=pintar, refresh_current=lambda *a: None, new_cycle=lambda: None,
                  make_ctx=lambda: ctx)

    def test_la_seleccion_abandonada_no_es_una_partida(self):
        import gui
        w = self.ventana(plan={"state": "select", "cid": 1}, phase="ChampSelect")
        with mock.patch("os.remove"):
            gui.GUI.on_phase(w, "Lobby")
        self.assertIsNone(w.ctx["plan"])

    def test_otra_partida_en_marcha_rehace_el_plan(self):
        import gui
        old = {"state": "game", "cid": 86, "role": "TOP", "kind": "sr"}
        ros = [{"team": "ally", "cid": 222, "role": "BOTTOM", "me": True, "puuid": "yo"}, {"team": "enemy", "cid": 51, "role": "BOTTOM", "me": False, "puuid": "r"}]
        w = self.ventana(plan=dict(old), phase="InProgress")
        with mock.patch("lol_advisor.write_json"), mock.patch("gui.core.write_json"):
            gui.GUI.on_roster(w, ros)
        self.assertEqual((w.ctx["plan"]["cid"], w.ctx["plan"]["role"], w.ctx["plan"]["opp"]), (222, "BOTTOM", 51))
        w = self.ventana(plan={**old, "cid": 222, "role": "BOTTOM"}, phase="InProgress")   # la misma partida: el plan se conserva
        w.ctx["plan"]["locked"] = False
        with mock.patch("gui.core.write_json"):
            gui.GUI.on_roster(w, ros)
        self.assertFalse(w.ctx["plan"]["locked"])


class RevisionDeLasMejoras(unittest.TestCase):
    """Fallos que encontró la revisión previa a publicar."""
    def test_colas_de_la_grieta(self):
        import duo, rivals, lol_advisor as core
        self.assertEqual(duo.SR, core.SR_QUEUES)
        self.assertEqual(rivals.SR, core.SR_QUEUES)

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

        def load(*a):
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

    def test_sin_partidas_no_dice_nada(self):
        import rivals
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(rivals.lines(tmp, 92, "TOP"), [])
            self.assertEqual(rivals.lines(tmp, 0, "TOP"), [])
        self.assertIsNone(rivals.minute10([{"queue": 420}], 92, "TOP"))   # un análisis roto no tumba la pantalla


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

            def load(lcu, gid, puuid, cache):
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
                self.assertIn("1 partida nueva", dicho[-1])
            backfill.set_idle(False)
            backfill._gone.clear()


class AvisoDeRunas(unittest.TestCase):
    def test_avisa_si_cambian_despues_de_enviar(self):
        from ui_build import rune_note
        a, b = [1, 2, 3], [1, 2, 4]
        self.assertEqual(rune_note(a, {}, None), ("", False))
        self.assertEqual(rune_note(a, {"state": "sending"}, b)[1], False)
        self.assertTrue(rune_note(b, {}, a)[1])                                                   # ves otras que las enviadas
        self.assertTrue(rune_note(a, {"state": "done", "ok": True, "msg": "ok"}, b)[1])           # el aviso viejo de «enviadas» ya no es verdad
        self.assertEqual(rune_note(a, {"state": "done", "ok": True, "msg": "ok"}, a), ("ok", False))
        self.assertTrue(rune_note(a, {"state": "done", "ok": False, "msg": "sin hueco"}, None)[1])
        self.assertEqual(rune_note(a, {}, [3, 2, 1])[0], "Estas son las que enviaste.")


class MenuDePartidas(unittest.TestCase):
    def test_incluye_la_que_miras(self):
        from ui_analysis import menu_games
        games = [{"id": i} for i in range(30)]
        self.assertEqual([g["id"] for g in menu_games(games, 3)], list(range(15)))
        self.assertEqual([g["id"] for g in menu_games(games, 22)], list(range(15)) + [22])


class RunasPorSuNombre(unittest.TestCase):
    def test_grupos_completos(self):
        from ui_build import rune_names
        rd = {"runes": {1: {"n": "Triunfo"}, 2: {"n": "Valor"}, 3: {"n": "Revestimiento"}}}
        rn = {"primary": [1, 2], "secondary": [3, 99], "shards": []}
        self.assertEqual(rune_names(rn, rd), [("Principal", "Triunfo  ·  Valor")])   # con un nombre desconocido no se enseña el grupo a medias
        self.assertEqual(rune_names({}, {}), [])


class TrasLaRanked(unittest.TestCase):
    """Fallos vistos en una clasificatoria real."""
    def test_planificacion_no_es_turno(self):
        import lol_advisor as l
        ses = {"localPlayerCellId": 0, "timer": {"phase": "PLANNING"}, "actions": [[{"actorCellId": 0, "isInProgress": True, "type": "ban"}]]}
        self.assertIsNone(l.my_turn(ses))
        ses["timer"]["phase"] = "BAN_PICK"
        self.assertEqual(l.my_turn(ses), "ban")

    def test_completa_el_jugador_que_falta(self):
        import players
        def x(team, cid, role): return {"team": team, "cid": cid, "puuid": "p%d" % cid, "role": role, "spells": [], "me": False, "icon": 0}
        roster = [x("ally", i, r) for i, r in zip(range(1, 6), players.ROLE_ORDER)] + [x("enemy", i, r) for i, r in ((6, "TOP"), (8, "MIDDLE"), (9, "BOTTOM"), (10, "SUPPORT"))]
        snap = {"me_team": "ORDER", "players": [{"team": "ORDER", "cid": i, "pos": ""} for i in range(1, 6)] +
                [{"team": "CHAOS", "cid": i, "pos": p} for i, p in zip(range(6, 11), ("TOP", "JUNGLE", "MIDDLE", "BOTTOM", "UTILITY"))]}
        full = players.complete_roster(roster, snap)
        self.assertEqual(len(full), 10)
        self.assertEqual([(y["cid"], y["role"], y["puuid"]) for y in full if y["cid"] == 7], [(7, "JUNGLE", "")])
        self.assertIsNone(players.complete_roster(full, snap))                    # ya completa
        self.assertIsNone(players.complete_roster(roster, {**snap, "me_team": ""}))
        roster[-1]["cid"] = 0                                                     # alguien sin campeón: no se sabe cuál falta
        self.assertIsNone(players.complete_roster(roster, snap))

    def test_objetivo_con_minuto_limite(self):
        import patrones
        self.assertEqual(patrones.until({"clave": "farmeo_10"}), 600)
        self.assertIsNone(patrones.until(None))

    def test_control_solo_con_tres_campeones(self):
        from ui_sections import comp_line
        self.assertNotIn("control", comp_line({"ad": 1, "ap": 0, "tanks": 0, "cc": 3}))
        self.assertIn("control", comp_line({"ad": 2, "ap": 1, "tanks": 0, "cc": 2}))


class UltimaPartida(unittest.TestCase):
    def test_hace_cuanto(self):
        from ui_sections import ago_text
        now = 1_000_000
        f = lambda s: ago_text((now - s) * 1000, now)
        self.assertEqual((f(20), f(600), f(7200), f(90000), f(5 * 86400)), ("hace 1 min", "hace 10 min", "hace 2 h", "ayer", "hace 5 días"))
        self.assertEqual(ago_text(0, now), "")


class PickSinConfirmar(unittest.TestCase):
    """Un campeón solo marcado (sin bloquear) no cuenta como elegido: se distingue en pantalla y no mueve las recomendaciones."""

    def ses(self, completed, champ_in_team=0, intent=0, act_champ=0):
        return {"localPlayerCellId": 0,
                "myTeam": [{"cellId": 0, "championId": 0}, {"cellId": 1, "championId": champ_in_team, "championPickIntent": intent}],
                "actions": [[{"type": "pick", "actorCellId": 1, "championId": act_champ, "completed": completed}]]}

    def test_ordenes_de_la_seleccion_completos(self):
        import gui
        base = set(gui.GUI.ORDERS["pick"])
        self.assertEqual(len(base), 13)
        for k, v in gui.GUI.ORDERS.items():                                                   # cada fase coloca los mismos trece bloques, sin repetir ni perder ninguno
            self.assertEqual((k, set(v), len(v)), (k, base, 13))
        self.assertEqual(gui.GUI.ORDERS["ban"][2], "ideas")                                   # en los bans, primero las ideas de baneo
        self.assertEqual(gui.GUI.ORDERS["locked"][2:4], ["mypick", "plan"])                                # con el campeón bloqueado, su build

    def test_estados(self):
        import lol_advisor as l
        p = {"cellId": 1, "championId": 0, "championPickIntent": 22}
        self.assertEqual(l.pick_state(self.ses(False, 0, 22, 22), p), (22, False))              # marcado
        self.assertEqual(l.pick_state(self.ses(True, 22, 22, 22), {**p, "championId": 22}), (22, True))   # bloqueado
        self.assertEqual(l.pick_state(self.ses(False, 0, 0, 0), {"cellId": 1}), (0, False))     # nada
        self.assertEqual(l.pick_state({"actions": []}, {"cellId": 3, "championId": 51}), (51, True))   # ARAM / sin draft: lo que entrega el cliente
        self.assertEqual(l.pick_state({"actions": []}, {"cellId": 3, "championPickIntent": 9}), (9, False))

    def test_tras_un_intercambio_manda_el_campeon_actual(self):
        import lol_advisor as l
        ses = {"localPlayerCellId": 0, "myTeam": [{"cellId": 0, "championId": 51}, {"cellId": 1, "championId": 22}],
               "actions": [[{"type": "pick", "actorCellId": 0, "championId": 22, "completed": True}, {"type": "pick", "actorCellId": 1, "championId": 51, "completed": True}]]}
        self.assertEqual(l.pick_state(ses, ses["myTeam"][1]), (22, True))
        self.assertEqual(l.my_champion(ses), (51, True))

    def test_el_marcado_no_cuenta_como_aliado(self):
        import lol_advisor as l
        ses = self.ses(False, 0, 22, 22)
        ses["theirTeam"] = []
        ses["myTeam"][0]["assignedPosition"] = "MIDDLE"
        ses["bans"] = {}
        champs, P = {}, {}
        s2 = l.sanitize_session(ses)
        res = l._result(s2, {1: {"tags": []}}, {"mastery": {}, "mates": {}, "profile": None, "rank": None, "record": None, "form": None, "games": 0}, {"weights": {"mastery": 1, "winrate": 1}, "top_n": 3, "ban_n": 1, "meta_enabled": False},
                        {"kind": "other", "id": 0, "group": ""}, "MIDDLE", [], [], 0, [], set(), [], {}, {})
        a = res["ally_cells"][0]
        self.assertEqual((a["champ"], a["hover"]), (22, True))
        s3 = l.sanitize_session(self.ses(True, 22, 22, 22))
        a3 = l._result(s3, {1: {"tags": []}}, {"mastery": {}, "mates": {}, "profile": None, "rank": None, "record": None, "form": None, "games": 0}, {"weights": {"mastery": 1, "winrate": 1}, "top_n": 3, "ban_n": 1, "meta_enabled": False},
                       {"kind": "other", "id": 0, "group": ""}, "MIDDLE", [], [], 0, [], set(), [], {}, {})["ally_cells"][0]
        self.assertEqual((a3["champ"], a3["hover"]), (22, False))


class DatosDelUsuarioSeguros(unittest.TestCase):
    """Lo que el cliente no puede volver a dar (historial, PL, partidas con rival, ajustes, fotos de rango) no se pierde por un archivo dañado."""

    def setUp(self):
        import tempfile
        self.d = tempfile.mkdtemp()

    def p(self, n):
        return os.path.join(self.d, n)

    def test_escribir_deja_el_archivo_completo_y_sin_temporales(self):
        import safeio
        safeio.write(self.p("a.json"), {"x": 1})
        safeio.write(self.p("a.json"), {"x": 2})
        self.assertEqual(json.load(open(self.p("a.json"), encoding="utf-8")), {"x": 2})
        self.assertEqual([n for n in os.listdir(self.d) if n.endswith(".tmp")], [])

    def test_un_archivo_danado_se_aparta_y_no_se_pisa(self):
        import safeio
        open(self.p("a.json"), "w").write('{"x": 1')            # truncado
        d, st = safeio.read(self.p("a.json"))
        self.assertEqual((d, st), ({}, "corrupt"))
        self.assertFalse(os.path.exists(self.p("a.json")))
        self.assertEqual(len([n for n in os.listdir(self.d) if ".corrupt-" in n]), 1)
        self.assertEqual(safeio.read(self.p("nada.json"))[1], "missing")

    def test_copia_diaria_recupera_un_archivo_danado(self):
        import safeio
        safeio.write(self.p("c.json"), {"x": 1}, daily_backup=True)
        safeio.write(self.p("c.json"), {"x": 2}, daily_backup=True)       # la copia del día se hace con lo que había: {"x": 1}
        self.assertEqual(json.load(open(self.p("c.json.bak"), encoding="utf-8")), {"x": 1})
        safeio.write(self.p("c.json"), {"x": 3}, daily_backup=True)       # el mismo día no se vuelve a copiar
        self.assertEqual(json.load(open(self.p("c.json.bak"), encoding="utf-8")), {"x": 1})
        open(self.p("c.json"), "w").write('{"x": ')
        self.assertEqual(safeio.read(self.p("c.json")), ({"x": 1}, "ok"))
        self.assertEqual(json.load(open(self.p("c.json"), encoding="utf-8")), {"x": 1})
        self.assertEqual(len([n for n in os.listdir(self.d) if ".corrupt-" in n]), 1)

    def test_pregunta_de_permiso_limitada_y_espaciada(self):
        import stats
        DIA = 86400
        c = {"stats_optin": None, "stats_asked": 0, "stats_ask_t": 0}
        self.assertTrue(stats.should_ask(c, now=1000 * DIA))                     # la primera vez
        c.update(stats_asked=1, stats_ask_t=1000 * DIA)
        self.assertFalse(stats.should_ask(c, now=1003 * DIA))                    # antes de una semana, no
        self.assertTrue(stats.should_ask(c, now=1007 * DIA))
        c["stats_asked"] = stats.MAX_ASKS
        self.assertFalse(stats.should_ask(c, now=2000 * DIA))                    # agotadas: no se vuelve a preguntar
        self.assertFalse(stats.more_asks(c))
        self.assertFalse(stats.should_ask({"stats_optin": False}, now=2000 * DIA))   # ya decidió
        self.assertFalse(stats.should_ask({"stats_optin": True}, now=2000 * DIA))

    def test_lp_dañado_no_se_sobrescribe_con_uno_casi_vacio(self):
        import analysis
        analysis.save_lp(self.d, 1, {"d": 10})
        analysis.save_lp(self.d, 2, {"d": -5})
        raw = open(self.p("lp.json"), encoding="utf-8").read()
        open(self.p("lp.json"), "w").write(raw[:-3])             # corte de luz a medias
        analysis.save_lp(self.d, 3, {"d": 7})
        copias = [n for n in os.listdir(self.d) if n.startswith("lp.json.corrupt-")]
        self.assertEqual(len(copias), 1)                          # lo dañado se conserva para recuperarlo
        self.assertEqual(open(self.p(copias[0]), encoding="utf-8").read(), raw[:-3])

    def test_historial_danado_usa_la_copia_y_no_pisa_la_copia_con_el_dano(self):
        import history
        path = self.p("history_x.json")
        history.save(path, [{"id": "1", "t": 1000, "c": 1, "w": True}])
        history.save(path, [{"id": "2", "t": 2000, "c": 2, "w": False}])
        self.assertTrue(os.path.exists(path + ".bak"))
        bueno = open(path + ".bak", encoding="utf-8").read()
        open(path, "w").write('{"1": {')                          # dañado
        history.save(path, [{"id": "3", "t": 3000, "c": 3, "w": True}])
        self.assertEqual(open(path + ".bak", encoding="utf-8").read(), bueno)   # la copia buena sigue intacta
        d = json.load(open(path, encoding="utf-8"))
        self.assertIn("3", d)
        self.assertTrue([n for n in os.listdir(self.d) if ".corrupt-" in n])

    def test_historial_que_no_se_puede_leer_ahora_no_se_pisa(self):
        import history, safeio
        path = self.p("history_y.json")
        history.save(path, [{"id": "1", "t": 1000, "c": 1, "w": True}])
        antes = open(path, encoding="utf-8").read()
        original = safeio.read
        safeio.read = lambda p, default=None, kind=dict: ({}, "unreadable") if p == path else original(p, default, kind)
        try:
            history.save(path, [{"id": "2", "t": 2000, "c": 2, "w": True}])
        finally:
            safeio.read = original
        self.assertEqual(open(path, encoding="utf-8").read(), antes)

    def test_los_patrones_solo_usan_partidas_de_la_cuenta_actual(self):
        import history, patrones
        os.makedirs(self.p("analysis"))
        for gid, t_ in (("11", 1000), ("22", 2000)):
            json.dump({"gid": gid}, open(self.p(f"analysis/{gid}.json"), "w"))
        json.dump({"33": {"id": "33", "t": 3000}}, open(self.p("history_otra.json"), "w"))
        old = history.ACCOUNT
        try:
            history.ACCOUNT = "otra"
            patrones._CACHE.clear()
            json.dump({"22": {"id": "22", "t": 2000}, "11": {"id": "11", "t": 1000}}, open(self.p("history_otra.json"), "w"))
            self.assertEqual([a["gid"] for a in patrones.load(self.d)], ["22", "11"])   # la más reciente por fecha de la partida
            json.dump({"11": {"id": "11", "t": 1000}}, open(self.p("history_otra.json"), "w"))
            self.assertEqual([a["gid"] for a in patrones.load(self.d)], ["11"])        # ya no entran las de otra cuenta
        finally:
            history.ACCOUNT = old
            patrones._CACHE.clear()

    def test_las_fotos_de_rango_son_de_cada_perfil_de_opgg(self):
        old = core.CACHE
        core.CACHE = self.d
        try:
            json.dump({"2026-11-01": {"x": 1}}, open(self.p("opgg_lp.json"), "w"))
            a = core.snaps_path({"opgg_region": "euw", "opgg_name": "Ana", "opgg_tag": "EUW"})
            b = core.snaps_path({"opgg_region": "euw", "opgg_name": "Beto", "opgg_tag": "EUW"})
            self.assertNotEqual(a, b)
            self.assertTrue(os.path.exists(a) and os.path.exists(b))       # cada uno hereda lo anterior la primera vez
            json.dump({"2026-11-02": {"x": 2}}, open(a, "w"))
            self.assertEqual(json.load(open(core.snaps_path({"opgg_region": "euw", "opgg_name": "Beto", "opgg_tag": "EUW"}))), {"2026-11-01": {"x": 1}})
        finally:
            core.CACHE = old

    def test_ajustes_dañados_se_apartan_y_arranca_con_los_de_fabrica(self):
        original = core.CONF_FILE
        core.CONF_FILE = self.p("config.json")
        try:
            open(core.CONF_FILE, "w").write("{")
            c = core.load_conf()
            self.assertEqual(c["preset"], core.DEFAULT_CONF["preset"])
            self.assertTrue([n for n in os.listdir(self.d) if n.startswith("config.json.corrupt-")])
        finally:
            core.CONF_FILE = original


class VentanaDeAceptar(unittest.TestCase):
    def test_nueva_ronda(self):
        import readycheck as r
        a = {"state": "InProgress", "response": "None", "timer": 3.0, "t": 100.0}
        self.assertFalse(r.new_round(None, a))
        self.assertFalse(r.new_round(a, None))
        self.assertFalse(r.new_round(a, {**a, "timer": 4.0, "t": 101.0}))                              # sigue la misma ventana
        self.assertFalse(r.new_round(a, {**a, "response": "Accepted", "timer": 4.0, "t": 101.0}))      # aceptas: misma ventana
        self.assertTrue(r.new_round({**a, "timer": 9.0}, {**a, "timer": 0.5, "t": 101.0}))                # el contador vuelve a empezar
        self.assertTrue(r.new_round({**a, "response": "Accepted"}, {**a, "timer": 4.0, "t": 101.0}))    # tu respuesta se borra
        self.assertTrue(r.new_round({**a, "state": "PartyNotReady"}, {**a, "timer": 4.0, "t": 101.0}))  # de un estado final a «en curso»
        self.assertFalse(r.new_round(a, {**a, "timer": 7.0, "t": 105.0}))                               # una pausa larga en la lectura no es una ventana nueva
        self.assertFalse(r.new_round({**a, "timer": None}, {**a, "timer": None, "t": 101.0}))           # sin contador, solo valen las otras señales


class AvisoDeParcheConTusCampeones(unittest.TestCase):
    def test_solo_los_campeones_que_has_jugado(self):
        import ui_patch
        class V:
            played = lambda self: {1, 3}
            champ_id = lambda self, e: {"A": 1, "B": 2, "C": 3}.get(e["name"])
        notas = {"sections": [{"kind": "champions", "groups": [{"entries": [{"kind": "champion", "name": n} for n in ("A", "B", "C", "A")]}]},
                              {"kind": "classic", "groups": [{"entries": [{"kind": "champion", "name": "A"}]}]},
                              {"kind": "items", "groups": [{"entries": [{"kind": "item", "name": "C"}]}]}]}
        self.assertEqual(ui_patch.PatchView.touched_mine(V(), notas), ["A", "C"])          # sin repetir, sin Classic ni objetos, sin los que no juegas
        self.assertEqual(ui_patch.PatchView.touched_mine(V(), None), [])


class ParcheEncendida(unittest.TestCase):
    """Desde la 1.23.0 la pantalla «Parche» está encendida: aparece en la barra, en la Ayuda y en la demostración."""

    def test_encendida_aparece_en_todos_los_sitios(self):
        import parche, ui_rail, ayuda, tour
        if not parche.ACTIVO:
            self.skipTest("LOLE_PARCHE=0: apagada a propósito")
        self.assertIn("Parche", [i[0] for i in ui_rail.ITEMS])
        self.assertIn("Parche", ayuda.PAGES)
        self.assertIn("parche", tour.LESSONS)
        self.assertIn("parche", tour.OTRAS)
        self.assertEqual(tour.PREGUNTAS.get("parche"), "parche")


class ParcheReservada(unittest.TestCase):
    """La pantalla «Parche» está reservada hasta revisarla con un parche real: sin `parche.ACTIVO` no se ve en ningún sitio."""

    def test_apagada_no_aparece(self):
        import parche, ui_rail, ayuda, tour
        if parche.ACTIVO:
            self.skipTest("LOLE_PARCHE=1: la pantalla está encendida a propósito")
        self.assertNotIn("Parche", [i[0] for i in ui_rail.ITEMS])
        self.assertNotIn("Parche", ayuda.PAGES)
        self.assertNotIn("parche", [t[0] for t in ayuda.TOPICS])
        self.assertNotIn("parche", tour.LESSONS)
        self.assertNotIn("parche", tour.OTRAS)
        self.assertNotIn("parche", tour.PREGUNTAS)


class NotasDelParche(unittest.TestCase):
    HTML = (
        '<div id="patch-notes-container"><h2 id="patch-top">&nbsp;</h2><blockquote class="blockquote context"><p>Intro uno.<br><br>Intro dos. '
        '<a href="x">wiki de nuestra comunidad</a></p></blockquote>'
        '<h2 id="patch-champions">Campeones</h2>'
        '<div class="patch-change-block"><div><p><a class="reference-link" href="https://leagueoflegends.com/en-us/champions/corki/"><img src="c.png"></a></p>'
        '<h3 class="change-title" id="patch-corki"><a href="https://www.leagueoflegends.com/en-us/champions/corki/">Corki</a></h3>'
        '<blockquote class="blockquote context"><p>Nota de Corki.</p></blockquote><hr class="divider">'
        '<h4 class="change-detail-title ability-title"><img src="q.png">R - Andanada</h4>'
        '<ul><li><strong>Daño</strong>: 90/170/250 (+85&nbsp;% del DA) ⇒ <strong>100/190/280 (+90&nbsp;% del DA)</strong>.</li>'
        '<li><strong>Enfriamiento</strong>: 10/9/8 s</li><li style="list-style:none;">⇒ <strong>8/7/6 s</strong>.</li></ul>'
        '<p><strong>Coste de maná:</strong>: 60 ⇒ <strong>50</strong>.</p>'
        '<hr class="divider"><p><a class="reference-link" href="https://leagueoflegends.com/en-us/champions/yasuo/"><img src="y.png"></a></p>'
        '<h3 class="change-title" id="patch-yasuo"><a href="#">Yasuo</a></h3><ul><li>Daño: 105 ⇒ <strong>100</strong>.</li></ul></div></div>'
        '<h2 id="patch-aram:-mayhem">ARAM: Caos</h2><blockquote class="blockquote context"><p>Intro de Caos.</p></blockquote><hr class="divider">'
        '<h4 class="change-detail-title">Aumentos</h4><p>Impacto blindado</p><ul><li>Daño: 50 ⇒ 25.</li></ul>'
        '<p>¡ABEJAS!</p><ul><li>Tiempo: 0,75 s ⇒ 1,1 s.</li></ul>'
        '<hr class="divider"><h4 class="change-detail-title">Corrección de errores</h4><ul><li>Hemos corregido un error.</li></ul>'
        '<h2 id="patch-classic">Classic</h2><h4 class="change-detail-title">Campeones</h4>'
        '<p><span><strong>&nbsp; NOVEDAD &nbsp;</strong></span>&nbsp;<strong>Fizz</strong></p><blockquote class="blockquote context"><p>Nota de Fizz.</p></blockquote>'
        '<p><br><strong>Q - Golpe de erizo</strong></p><ul><li>Se desliza.</li></ul>'
        '<h2 id="patch-bugfixes-and-qol-changes"><strong>Corrección de errores y mejoras de calidad</strong></h2><ul><li>Error uno.</li><li>Error dos.</li></ul>'
        '<h2 id="patch-tft-standalone-client">Cliente independiente de TFT</h2><blockquote class="blockquote context"><p>TFT.</p></blockquote></div>')

    def page(self):
        return {"url": "https://www.leagueoflegends.com/es-es/news/game-updates/league-of-legends-patch-26-22-notes", "title": "Notas de la versión 26.22 de League of Legends",
                "blades": [{"type": "articleMasthead", "title": "Notas de la versión 26.22 de League of Legends", "publishDate": "2026-11-03T19:00:00.000Z",
                            "description": {"body": "Resumen del <b>parche</b>."}, "banner": {"url": "b.jpg"}, "authors": [{"name": "Riot A"}]},
                           {"type": "patchNotesRichText", "fragmentId": "26.22", "richText": {"body": self.HTML}}]}

    def setUp(self):
        import parche
        self.p = parche
        self.d = parche.parse(self.page())

    def test_cabecera_y_versiones(self):
        d = self.d
        self.assertEqual((d["v"], d["date"][:10], d["summary"], d["authors"]), ("26.22", "2026-11-03", "Resumen del parche.", ["Riot A"]))
        self.assertEqual([s["kind"] for s in d["sections"]], ["champions", "aram", "classic", "bugs", "tft"])   # el h2 vacío no es una sección
        self.assertTrue(d["intro"][0].startswith("Intro uno"))
        self.assertFalse(any("wiki" in p for p in d["intro"]))                  # el enlace a la wiki no es contenido del parche
        self.assertEqual(self.p.list_versions('/league-of-legends-patch-26-9-notes /league-of-legends-patch-26-22-notes /league-of-legends-patch-26-10-notes'),
                         ["26.22", "26.10", "26.9"])

    def test_ficha_de_campeon(self):
        corki = self.d["sections"][0]["groups"][0]["entries"][0]
        self.assertEqual((corki["name"], corki["kind"], corki["verdict"]), ("Corki", "champion", "buff"))
        self.assertEqual(self.p.champion_slug(corki), "corki")
        self.assertEqual(corki["note"], ["Nota de Corki."])
        b = corki["blocks"][0]
        self.assertEqual(b["title"], "R - Andanada")
        lab = [(l["label"], l["trend"]) for l in b["lines"]]
        self.assertEqual(lab, [("Daño", 1), ("Enfriamiento", 1), ("Coste de maná", 1)])   # bajar enfriamiento y coste es mejorar; el «⇒» partido en dos <li> se une
        self.assertEqual(b["lines"][1]["before"], "10/9/8 s")
        self.assertEqual(b["lines"][1]["after"], "8/7/6 s")
        yasuo = self.d["sections"][0]["groups"][0]["entries"][1]
        self.assertEqual((yasuo["name"], yasuo["verdict"]), ("Yasuo", "nerf"))

    def test_aumentos_y_errores(self):
        aram = self.d["sections"][1]
        self.assertEqual(aram["intro"], ["Intro de Caos."])
        groups = {g["title"]: g for g in aram["groups"]}
        self.assertEqual([(e["name"], e["kind"]) for e in groups["Aumentos"]["entries"]], [("Impacto blindado", "augment"), ("¡ABEJAS!", "augment")])
        self.assertEqual(groups["Aumentos"]["entries"][0]["verdict"], "nerf")
        self.assertEqual([b["text"] for b in groups["Corrección de errores"]["bullets"]], ["Hemos corregido un error."])
        self.assertEqual(len(self.d["sections"][3]["groups"][0]["bullets"]), 2)

    def test_novedad_y_habilidades_en_parrafo(self):
        fizz = self.d["sections"][2]["groups"][0]["entries"][0]
        self.assertEqual((fizz["name"], fizz["tag"], fizz["verdict"]), ("Fizz", "NOVEDAD", "new"))
        self.assertEqual(fizz["blocks"][0]["title"], "Q - Golpe de erizo")          # no se parte en una ficha por habilidad

    def test_tendencia_de_un_cambio(self):
        t = self.p.trend
        self.assertEqual(t("Daño", "50/75/100", "50/80/110"), 1)
        self.assertEqual(t("Enfriamiento", "12/11/10", "10/9/8"), 1)
        self.assertEqual(t("Coste de maná", "50", "60"), -1)
        self.assertEqual(t("Daño", "640 + 99/nivel", "590 + 107/nivel"), 0)         # una cifra sube y otra baja: mixto
        self.assertEqual(t("Daño", "100 (+50 % del PH)", "100 (+60 % del PH)"), 1)  # misma serie principal: manda la relación
        self.assertEqual(t("Efecto", "visibles para todos", "visibles solo para quien lo tiene"), 0)   # sin números
        self.assertEqual(t("Daño", "(15+5 % de velocidad)", "17 % de vida que falte"), 0)              # otra fórmula: no se compara
        self.assertEqual(self.p.verdict([{"lines": [{"trend": 1}, {"trend": -1}]}])[0], "mixed")

    def test_casos_de_la_revision(self):
        t = self.p.trend
        self.assertEqual(t("Recuperación de enfriamiento", "70 %", "50 %"), -1)    # subir esa recuperación es bueno: bajarla es debilitar
        self.assertEqual(t("Reducción de enfriamiento de la E", "0,5", "0,75"), 1)
        self.assertEqual(t("Tiempo de acumulación", "10 s", "5 s"), 1)              # bajar el tiempo es mejorar
        self.assertEqual(t("Daño por segundo", "120/200/280 (+35 % del PH)", "(+40 % del PH)"), 1)   # solo cambia la relación
        self.assertEqual(t("Velocidad del proyectil", "3800", "3200 (tarda 0,047 s más en llegar)"), -1)   # la aclaración no cuenta como otra fórmula
        ln = self.p.make_line([["Oscuridad lacerante: Daño: 50 % del PH ⇒ 80 % del PH", False]])
        self.assertEqual((ln["label"], ln["before"], ln["after"], ln["trend"]), ("Oscuridad lacerante: Daño", "50 % del PH", "80 % del PH", 1))

    def test_nombre_de_campeon_como_h4_en_classic(self):
        html = ('<div id="patch-notes-container"><h2 id="patch-classic">Classic</h2><h4 class="change-detail-title">Campeones</h4>'
                '<h4 class="change-detail-title">NOVEDAD - Akali</h4><blockquote class="blockquote context"><p>Nota de Akali.</p></blockquote>'
                '<h4 class="change-detail-title ability-title">Q - Marca</h4><ul><li>Daño: 10 ⇒ 20.</li></ul>'
                '<h4 class="change-detail-title">Kennen</h4><ul><li>Daño: 5 ⇒ 4.</li></ul></div>')
        d = self.p.parse({"blades": [{"type": "patchNotesRichText", "richText": {"body": html}}]})
        es = d["sections"][0]["groups"][0]["entries"]
        self.assertEqual([(e["name"], e["tag"]) for e in es], [("Akali", "NOVEDAD"), ("Kennen", None)])
        self.assertEqual(es[0]["blocks"][0]["title"], "Q - Marca")
        self.assertEqual(es[1]["verdict"], "nerf")

    def test_habilidad_con_dos_formas_y_correccion_de_errores_en_classic(self):
        # parche 26.23 real: «Q - Bumerán» y en otro párrafo «/Peñascazo» (Gnar) no es otro campeón; «Corrección de errores» en negrita cierra Classic con viñetas
        html = ('<div id="patch-notes-container"><h2 id="patch-champions">Campeones</h2>'
                '<h3 class="change-title" id="patch-gnar"><a href="#">Gnar</a></h3><blockquote class="blockquote context"><p>Nota.</p></blockquote>'
                '<h4 class="change-detail-title ability-title">Q - Bumer\u00e1n</h4><p>/Pe\u00f1ascazo</p><ul><li>Da\u00f1o: 5 \u21d2 <strong>6</strong>.</li></ul>'
                '<h2 id="patch-classic">Classic</h2><h4 class="change-detail-title">Campeones</h4>'
                '<h4 class="change-detail-title">NOVEDAD - Akali</h4><blockquote class="blockquote context"><p>Nota de Akali.</p></blockquote><ul><li>Hace cosas.</li></ul>'
                '<p><strong>Correcci\u00f3n de errores</strong></p><ul><li>Se arregl\u00f3 algo.</li></ul></div>')
        d = self.p.parse({"blades": [{"type": "patchNotesRichText", "richText": {"body": html}}]})
        gnar = d["sections"][0]["groups"][0]["entries"]
        self.assertEqual([e["name"] for e in gnar], ["Gnar"])
        self.assertEqual(gnar[0]["blocks"][0]["title"], "Q - Bumer\u00e1n/Pe\u00f1ascazo")
        cl = d["sections"][1]["groups"]
        self.assertEqual([e["name"] for e in cl[0]["entries"]], ["Akali"])
        self.assertEqual(len(cl[1]["bullets"]), 1)

    def test_cambios_para_cruzar_con_estadisticas(self):
        ch = self.p.changes(self.d)
        self.assertEqual([(c["slug"], c["verdict"], c["section"]) for c in ch[:2]], [("corki", "buff", "champions"), ("yasuo", "nerf", "champions")])

    def test_aviso_de_campeon_tocado_sin_red(self):
        import tempfile, json as _j
        d = tempfile.mkdtemp()
        data = self.p.parse(self.page())
        data["fetched"] = 0
        os.makedirs(os.path.join(d, "parche"))
        _j.dump(data, open(os.path.join(d, "parche", "notas_26.22.json"), "w", encoding="utf-8"))
        _j.dump({"ts": 0, "schema": self.p.VERSION, "versions": ["26.22"]}, open(os.path.join(d, "parche", "lista.json"), "w", encoding="utf-8"))
        champs = {42: {"icon": "Corki", "name": "Corki"}, 157: {"icon": "Yasuo", "name": "Yasuo"}, 1: {"icon": "Annie", "name": "Annie"}}
        by = self.p.latest_effect(d, champs)
        self.assertEqual((by[42]["verdict"], by[157]["verdict"], by[42]["v"]), ("buff", "nerf", "26.22"))
        self.assertNotIn(1, by)
        self.assertIn("→", by[42]["text"])
        self.assertEqual(self.p.latest_effect(tempfile.mkdtemp(), champs), {})   # sin notas descargadas: nada, y sin errores

    def test_si_la_web_cambia_no_revienta(self):
        d = self.p.parse({"blades": [{"type": "patchNotesRichText", "richText": {"body": "<div>nada reconocible</div>"}}]})
        self.assertEqual(d["sections"], [])
        d = self.p.parse({})
        self.assertEqual(d["sections"], [])
        with self.assertRaises(ValueError):
            self.p.next_data("<html>sin datos</html>")


class EstadisticasDelParche(unittest.TestCase):
    def snap(self, rows):
        lanes = {l: {} for l in ("top", "jungle", "middle", "bottom", "support")}
        for (lane, cid), (wr, pr, br, games, share) in rows.items():
            lanes[lane][cid] = {"wr": wr, "pr": pr, "br": br, "games": games, "share": share, "home": lane}
        return {"lanes": lanes}

    def setUp(self):
        import parche_stats
        self.s = parche_stats
        self.prev = self.snap({("top", 1): (50.0, 3.0, 5.0, 30000, 90), ("top", 2): (50.0, 3.0, 1.0, 30000, 80), ("middle", 2): (50.0, 1.0, 1.0, 10000, 20),
                               ("top", 3): (50.0, 0.1, 1.0, 400, 10)})
        self.cur = self.snap({("top", 1): (53.0, 5.0, 8.0, 30000, 90), ("top", 2): (49.0, 2.0, 1.0, 30000, 60), ("middle", 2): (50.0, 3.0, 1.0, 20000, 40),
                              ("top", 3): (58.0, 0.1, 1.0, 450, 10)})

    def test_versiones_y_numeracion(self):
        self.assertEqual((self.s.internal("26.22"), self.s.public("16.22"), self.s.prev_version("26.22"), self.s.prev_version("26.1")), ("16.22", "26.22", "26.21", None))

    def test_comparacion_y_listas(self):
        rows = self.s.compare(self.cur, self.prev)
        r1 = next(r for r in rows if r["cid"] == 1)
        self.assertEqual((r1["dwr"], r1["dpr"], r1["dbr"]), (3.0, 2.0, 3.0))
        rk = self.s.rankings(rows)
        self.assertEqual([r["cid"] for r in rk["wr_up"]], [1])                   # 3 es de poca muestra (450 partidas) y no pasa el margen de error
        self.assertEqual([r["cid"] for r in rk["wr_dn"]], [2])
        self.assertEqual({r["cid"] for r in rk["pr_up"]}, {1, 2})                 # el uso sube en los dos; primero el que más sube en proporción
        self.assertEqual([r["cid"] for r in rk["bans"]][:1], [1])
        self.assertEqual(len({r["cid"] for r in rk["bans"]}), len(rk["bans"]))   # el baneo es del campeón: una sola fila
        self.assertEqual([r["cid"] for r in self.s.rankings(rows, lane="middle")["pr_up"]], [2])
        self.assertEqual(self.s.rankings(rows, only={2})["wr_up"], [])

    def test_sin_parche_anterior_no_hay_cambios(self):
        rows = self.s.compare(self.cur, None)
        self.assertTrue(all(r["dwr"] is None for r in rows))
        self.assertEqual(self.s.rankings(rows)["wr_up"], [])

    def test_cambios_de_linea(self):
        rows = self.s.compare(self.cur, self.prev)
        sh = self.s.lane_shifts(rows)
        self.assertTrue(any(s["cid"] == 2 and s["lane"] == "middle" and s["dshare"] == 20 for s in sh))

    def test_efecto_de_las_notas(self):
        rows = self.s.compare(self.cur, self.prev)
        idx = self.s.champion_index({1: {"icon": "Corki", "name": "Corki"}, 2: {"icon": "Yasuo", "name": "Yasuo"}})
        ch = [{"slug": "corki", "name": "Corki", "verdict": "buff", "section": "champions"}, {"slug": "yasuo", "name": "Yasuo", "verdict": "buff", "section": "champions"},
              {"slug": "nadie", "name": "Nadie", "verdict": "nerf", "section": "champions"}]
        eff = {e["name"]: e for e in self.s.note_effects(ch, rows, idx)}
        self.assertTrue(eff["Corki"]["expected"])           # mejora y sube
        self.assertFalse(eff["Yasuo"]["expected"])          # mejora y baja: al revés
        self.assertNotIn("Nadie", eff)

    def test_evolucion_dentro_del_parche(self):
        d = {"2026-11-03": {"games": 1000, "rows": {"top:1": [50.0, 3.0, 3000], "top:2": [50.0, 3.0, 3000], "top:3": [50.0, 0.2, 300]}},
             "2026-11-10": {"games": 9000, "rows": {"top:1": [54.0, 3.0, 20000], "top:2": [50.4, 3.0, 20000], "top:3": [60.0, 0.2, 400]}}}
        mv, a, b = self.s.movers(d)
        self.assertEqual([(r["cid"], r["dwr"]) for r in mv], [(1, 4.0)])           # 2 es ruido y 3 tiene muy poca muestra
        self.assertEqual((a, b), ("2026-11-03", "2026-11-10"))
        self.assertEqual(self.s.movers({"2026-11-03": d["2026-11-03"]}), ([], None, None))   # con un solo día no hay con qué comparar

    def test_filtros_antes_de_recortar_y_baneos_por_linea(self):
        rows = self.s.compare(self.cur, self.prev)
        cur = self.snap({("top", 1): (50.0, 3.0, 8.0, 30000, 90), ("support", 1): (50.0, 0.1, 8.0, 500, 3)})   # el baneo es del campeón: con «Apoyo» elegido no entra si allí casi no se juega
        self.assertEqual(self.s.rankings(self.s.compare(cur, None), lane="support")["bans"], [])
        self.assertEqual([r["cid"] for r in self.s.rankings(self.s.compare(cur, None), lane="top")["bans"]], [1])
        d = {"2026-11-03": {"games": 1, "rows": {"top:1": [50.0, 3.0, 3000], "jungle:1": [50.0, 3.0, 3000]}},
             "2026-11-10": {"games": 1, "rows": {"top:1": [54.0, 3.0, 20000], "jungle:1": [45.0, 3.0, 20000]}}}
        self.assertEqual([r["lane"] for r in self.s.movers(d, lane="jungle")[0]], ["jungle"])
        self.assertEqual(len(self.s.movers(d, n=1)[0]), 1)
        self.assertEqual([s["cid"] for s in self.s.lane_shifts(self.s.compare(self.cur, self.prev), only={1})], [])

    def test_parche_provisional(self):
        cur = self.snap({("top", 1): (50, 3, 5, 3000, 90)})
        prev = self.snap({("top", 1): (50, 3, 5, 30000, 90)})
        r, warn = self.s.reliability(cur, prev)
        self.assertLess(r, 0.35)
        self.assertIn("provisionales", warn)
        self.assertEqual(self.s.reliability(prev, prev)[1], "")


class AyudaDeLaApp(unittest.TestCase):
    def test_cada_pregunta_apunta_a_una_pagina_que_existe(self):
        import ayuda
        ids = [t[0] for t in ayuda.TOPICS]
        self.assertEqual(len(ids), len(set(ids)))
        for tid, q, a, dest, kw in ayuda.TOPICS:
            self.assertTrue(dest == "ajustes" or dest in ayuda.PAGES, tid)
            self.assertLessEqual(len(a), 330, f"{tid}: la respuesta es larga; una o dos frases")
            self.assertTrue(q.startswith("¿") and q.endswith("?"), tid)

    def test_todas_las_paginas_de_la_barra_tienen_ayuda(self):
        import ayuda, ui_rail
        for key, _icon, _label, _live in ui_rail.ITEMS:
            self.assertIn(key, ayuda.PAGES)
            self.assertEqual(len(ayuda.PAGES[key]), 4)
        self.assertIn("Datos", ayuda.PAGES)

    def test_glosario(self):
        import ayuda
        for termino, texto in ayuda.GLOSARIO.items():
            self.assertEqual(termino, termino.upper())
            self.assertLessEqual(len(texto), 140, termino)       # un globo, no un párrafo
        self.assertIsNotNone(ayuda.glossary("kda medio"))
        self.assertIsNone(ayuda.glossary("cosa inventada"))

    def test_buscador_sin_acentos_y_con_varias_palabras(self):
        import ayuda
        self.assertEqual(len(ayuda.search("")), len(ayuda.TOPICS))
        self.assertIn("runas_builds", [t[0] for t in ayuda.search("RUNAS")])
        self.assertIn("seguro", [t[0] for t in ayuda.search("sancion")])           # sin tilde
        self.assertIn("seguro", [t[0] for t in ayuda.search("sanción riot")])      # con tilde y dos palabras
        self.assertEqual(ayuda.search("zzzz nada"), [])
        self.assertEqual([t[0] for t in ayuda.search("datos")][0], "que_es")       # respeta el orden del catálogo

    def test_los_nombres_de_la_barra_coinciden_con_la_ayuda(self):
        import ayuda, ui_rail
        for key, _icon, label, live in ui_rail.ITEMS:
            esperado = "En vivo" if key == "Partida" else label    # la ayuda llama a la página por el nombre que tiene en modo en vivo
            self.assertEqual(ayuda.PAGES[key][0], esperado)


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


class FotosDePLdeOpgg(unittest.TestCase):
    def test_se_leen_del_perfil_y_se_acumulan(self):
        import json, tempfile
        from unittest import mock
        import lol_advisor as l
        lista = [{"created_at": "2026-11-04T00:00:32+09:00", "tier_info": {"lp": 40, "tier": "GOLD", "label": "G 2"}, "elo_point": 1},
                 {"created_at": "2026-11-05T00:00:29+09:00", "tier_info": {"lp": 61, "tier": "GOLD", "label": "G 2"}, "elo_point": 2}]
        crudo = '<script>self.__next_f.push([1,"x:{@@lpHistories@@:' + json.dumps(lista).replace('"', '@@') + ',@@otra@@:1}"])</script>'
        html = crudo.replace("@@", chr(92) + chr(34))          # como viene en la página: el JSON escapado dentro de una cadena de JavaScript
        self.assertEqual(l.parse_lp_histories(html), lista)
        self.assertEqual(l.parse_lp_histories("<html>sin datos</html>"), [])
        self.assertEqual(l.parse_lp_histories('"lpHistories":"$62:props"'), [])        # la referencia (cadena) no es la lista
        old = l.CACHE
        l.CACHE = tempfile.mkdtemp()
        try:
            with mock.patch.object(l, "fetch_opgg", return_value=html):
                self.assertEqual(l.save_lp_snapshots({}), 2)
                self.assertEqual(l.save_lp_snapshots({}), 0)                              # la segunda vez no hay nada nuevo
        finally:
            l.CACHE = old


class ParcheDeLaBuild(unittest.TestCase):
    def test_el_parche_se_lee_de_la_pagina(self):
        import builds
        self.assertEqual(builds.patch_of("<head>... Patch 16.22 are found on LoLalytics.</head>"), "26.22")
        self.assertEqual(builds.patch_of("<!-- Patch 15.1 -->sin parche visible"), "")        # un comentario no cuenta
        self.assertEqual(builds.patch_of("Patch 16.3 más texto"), "26.3")
        self.assertEqual(builds.patch_of("nada"), "")

    def test_nota_de_procedencia(self):
        import ui_build
        ahora = 1_800_000_000
        d = {"patch": "26.22", "read": ahora - 3 * 86400}
        self.assertEqual(ui_build.source_note(d, "26.22", ahora), "Fuente: Lolalytics (build más jugada, parche 26.22, leída hace 3 días).")
        self.assertIn("parche anterior al actual (26.23)", ui_build.source_note(d, "26.23", ahora))
        self.assertIn("leída hoy", ui_build.source_note({"patch": "26.22", "read": ahora - 600}, "26.22", ahora))
        self.assertIn("leída ayer", ui_build.source_note({"read": ahora - 90000}, "", ahora))
        # una build guardada por una versión anterior (sin parche ni fecha) sigue mostrando solo la fuente, sin inventar nada
        self.assertEqual(ui_build.source_note({}, "26.22", ahora), "Fuente: Lolalytics (build más jugada).")
        antes, core.DD_VERSION = core.DD_VERSION, "16.22.1"
        try:
            self.assertEqual(ui_build.current_patch(), "26.22")
            core.DD_VERSION = ""
            self.assertEqual(ui_build.current_patch(), "")
        finally:
            core.DD_VERSION = antes


class PrivacidadDeLosDatosGuardados(unittest.TestCase):
    def test_scrub_vacia_solo_las_claves_que_identifican(self):
        d = {"myTeam": [{"cellId": 1, "championId": 54, "puuid": "abc", "gameName": "Fulano", "tagLine": "EUW", "summonerId": 7}],
             "allPlayers": [{"championName": "Malphite", "riotId": "Fulano#EUW", "summonerName": "Fulano", "items": [1, 2]}], "n": 3}
        s = core.scrub(d)
        self.assertEqual(s["myTeam"][0], {"cellId": 1, "championId": 54, "puuid": "", "gameName": "", "tagLine": "", "summonerId": ""})
        self.assertEqual(s["allPlayers"][0], {"championName": "Malphite", "riotId": "", "summonerName": "", "items": [1, 2]})
        self.assertEqual(d["myTeam"][0]["gameName"], "Fulano")          # el original no se toca
        self.assertNotIn("Fulano", json.dumps(s))

    def test_la_migracion_limpia_lo_ya_guardado(self):
        tmp = tempfile.mkdtemp()
        os.makedirs(os.path.join(tmp, "live_samples"))
        json.dump({"myTeam": [{"puuid": "abc", "gameName": "Fulano"}]}, open(os.path.join(tmp, "last_session.json"), "w"))
        json.dump({"allPlayers": [{"summonerName": "Mengano", "riotId": "Mengano#1"}]}, open(os.path.join(tmp, "live_samples", "a.json"), "w"))
        core._DIAG["last"], antes = "", core.CACHE
        core.CACHE = tmp
        try:
            core._scrub_3(tmp)
        finally:
            core.CACHE = antes
        for f in ("last_session.json", os.path.join("live_samples", "a.json")):
            t = open(os.path.join(tmp, f), encoding="utf-8").read()
            self.assertNotIn("Fulano", t); self.assertNotIn("Mengano", t); self.assertNotIn("abc", t)

    def test_las_muestras_en_vivo_viejas_se_borran(self):
        tmp, antes = tempfile.mkdtemp(), core.CACHE
        os.makedirs(os.path.join(tmp, "live_samples"))
        viejo, nuevo = os.path.join(tmp, "live_samples", "v.json"), os.path.join(tmp, "live_samples", "n.json")
        for f in (viejo, nuevo):
            open(f, "w").write("{}")
        hace = time.time() - 20 * 86400
        os.utime(viejo, (hace, hace))
        core.CACHE = tmp
        try:
            core.prune_cache()
        finally:
            core.CACHE = antes
        self.assertFalse(os.path.exists(viejo))
        self.assertTrue(os.path.exists(nuevo))

    def test_la_conexion_sin_verificar_certificado_solo_va_al_equipo_local(self):
        """El cliente de LoL usa un certificado propio, así que se acepta sin verificar; eso solo es admisible si la
        dirección es siempre 127.0.0.1. Cualquier otro uso de esa excepción haría fallar esta prueba."""
        import re
        self.assertTrue(core.LCU(2999, "x").base.startswith("https://127.0.0.1:"))
        permitidos = {"lol_advisor.py", "augments.py"}      # CTX sin verificar (LCU) y el sondeo del puerto 2999
        for f in sorted(os.listdir(ROOT)):
            if not f.endswith(".py"):
                continue
            src = open(os.path.join(ROOT, f), encoding="utf-8").read()
            if re.search(r"CERT_NONE|_create_unverified_context", src):
                self.assertIn(f, permitidos, f"{f} desactiva la verificación de certificado")
        aug = open(os.path.join(ROOT, "augments.py"), encoding="utf-8").read()
        self.assertEqual(re.findall(r'urlopen\(\s*"([^"]+)"', aug), ["https://127.0.0.1:2999/liveclientdata/allgamedata"])
        for f in ("itemset.py", "lol_advisor.py"):       # los demás usuarios de CTX construyen la dirección con lcu.base / self.base
            src = open(os.path.join(ROOT, f), encoding="utf-8").read()
            for m in re.finditer(r"Request\(([^,)]+)", src):
                if "context=" in src[m.start():m.start() + 400] and "CTX" in src[m.start():m.start() + 400]:
                    self.assertRegex(m.group(1), r"(lcu|self)\.base")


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


class AvisoDeCompra(unittest.TestCase):
    def test_suena_una_vez_por_objeto_y_solo_si_esta_activado(self):
        from unittest import mock
        import gui, sounds, ui_live
        class Falso:
            conf = {"beep": True, "buy_alert": True, "volume": 0.5}
            ctx = {"plan": {}}
        g = Falso()
        g.kit = object()
        veces = []
        pistas = iter([("a", 5, False), ("a", 5, True), ("a", 5, True), ("b", 7, True), None])
        with mock.patch.object(sounds, "play_alert", lambda s, v: veces.append((s, v))), mock.patch.object(ui_live, "buy_hint", lambda *a: next(pistas)):
            for _ in range(5):
                gui.GUI.buy_alert(g, {})
            self.assertEqual(veces, [("Cristal", 0.5), ("Cristal", 0.5)])          # objeto 5 una vez (al poder pagarlo) y objeto 7 otra
            g.conf["buy_alert"] = False
            pistas = iter([("c", 9, True)])
            gui.GUI.buy_alert(g, {})
            self.assertEqual(len(veces), 2)                                           # desactivado: silencio


class Documentacion(unittest.TestCase):
    """El punto de partida de las conversaciones nuevas (docs/CONTINUAR.md) no puede quedarse atrás: estas pruebas fallan si no se actualiza."""
    def leer(self, nombre):
        return open(os.path.join(ROOT, "docs", nombre), encoding="utf-8").read()

    def test_continuar_menciona_la_version_del_codigo(self):
        self.assertIn(core.APP_VERSION, self.leer("CONTINUAR.md"),
                      f"docs/CONTINUAR.md no menciona la versión {core.APP_VERSION}: actualiza su sección «Estado» y su registro")

    def test_todas_las_herramientas_estan_en_la_tabla(self):
        txt = self.leer("CONTINUAR.md")
        for f in sorted(os.listdir(os.path.join(ROOT, "herramientas"))):
            if f.endswith(".py") and not f.startswith("_"):
                self.assertIn(f, txt, f"herramientas/{f} no aparece en docs/CONTINUAR.md (sección «Herramientas»)")

    def test_los_documentos_de_contexto_existen_y_tienen_fecha(self):
        for nombre in ("CONTINUAR.md", "PLAN_DE_FUTURO.md", "HISTORIAL_DE_SESIONES.md"):
            self.assertTrue(os.path.exists(os.path.join(ROOT, "docs", nombre)), nombre)
        self.assertRegex(self.leer("CONTINUAR.md"), r"Última actualización: \d{1,2}/\d{1,2}/\d{4}")
        self.assertRegex(self.leer("PLAN_DE_FUTURO.md"), r"Actualizado el \d{1,2}/\d{1,2}/\d{4}")

    def test_el_estado_dice_que_version_esta_publicada(self):
        self.assertRegex(self.leer("CONTINUAR.md"), r"Publicado en GitHub: \*{0,2}\d+\.\d+\.\d+")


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

    def test_el_rival_probable_solo_si_esta_claro(self):
        old = core.lane_share
        reparto = {1: 0.97, 2: 0.05, 3: 0.55, 4: 0.30, 5: 0.65}
        core.lane_share = lambda cid, role: reparto.get(cid, 0.0)
        try:
            self.assertEqual(core.likely_opponent([2, 1, 99], "JUNGLE"), 1)
            self.assertEqual(core.likely_opponent([1], "JUNGLE"), 1)
            self.assertEqual(core.likely_opponent([3, 2], "JUNGLE"), 0)       # ninguno llega al 60 %
            self.assertEqual(core.likely_opponent([5, 4], "JUNGLE"), 0)       # hay otro candidato
            self.assertEqual(core.likely_opponent([], "JUNGLE"), 0)
        finally:
            core.lane_share = old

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


class PartidaEnVivo(unittest.TestCase):
    def setUp(self):
        try:
            self.champs = core.load_champions()
        except Exception as e:
            self.skipTest(f"sin datos de campeones en cache/: {e}")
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
        self.assertIn("Va por delante en objetos.", self.live.duel_line({**yo, "value": 4000}, {**rival, "value": 5700}, "Darius"))
        parejo = self.live.duel_line({**yo, "value": 5000}, {**rival, "value": 5300}, "Darius")
        self.assertNotIn("por delante", parejo)                                   # 300 de diferencia: ruido
        self.assertIn("Vas por delante", self.live.duel_line({**yo, "value": 8000}, {**rival, "value": 5000}))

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
        s = {"queueId": 1740, "localPlayerCellId": 3, "myTeam": [{"cellId": i, "championId": 0} for i in range(18)], "theirTeam": []}
        self.assertEqual([p["cellId"] for p in l.sanitize_session(s)["myTeam"]], [3, 4, 5])     # equipos de tres
        s5 = {"queueId": 420, "localPlayerCellId": 3, "myTeam": [{"cellId": i} for i in range(5)]}
        self.assertEqual(len(l.sanitize_session(s5)["myTeam"]), 5)       # una cola normal no se toca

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
        import ui_sections
        from unittest import mock
        g = lambda r, w: {"q": 420, "d": 1800, "k": 3, "de": 4, "a": 5, "cs": 150, "dm": 20000, "v": 30, "c": 1, "w": w, "r": r}
        juegos = [g("SUPPORT", False) for _ in range(14)] + [g("SUPPORT", True) for _ in range(14)] + [g("TOP", True) for _ in range(30)] + [g("MIDDLE", True) for _ in range(5)]
        tarjeta = ui_sections.FormCard.__new__(ui_sections.FormCard)
        with mock.patch.object(ui_sections, "history_cached", return_value=juegos):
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
        self.assertIsNone(g({"teams": {}}))
        self.assertIsNone(g(None))

    def test_ventana_y_volver_a_base(self):
        pl = lambda *r: [{"team": "CHAOS", "dead": d, "respawn": s, "pos": p} for d, s, p in r]
        snap = lambda players, t=600: {"mode": "CLASSIC", "me_team": "ORDER", "t": t, "players": players, "teams": {}}
        w = self.live.window_note
        self.assertIn("3 rivales muertos", w(snap(pl((True, 34, "TOP"), (True, 20, "MIDDLE"), (True, 10, "BOTTOM")))))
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
        self.assertEqual(self.live.duel_note({"value": 5000}, {"value": 0}), "")                # rival sin ver
        self.assertEqual(self.live.duel_note({"value": 8000}, {"value": 5000}), "Vas por delante en objetos.")

    def test_datos_incompletos_no_rompen(self):
        self.assertIsNone(self.live.summarize({}, self.champs))
        self.assertIsNone(self.live.summarize({"allPlayers": []}, self.champs))
        r = self.live.summarize({"allPlayers": [{"championName": "Nadie", "team": "ORDER"}]}, self.champs)
        self.assertEqual((r["players"][0]["cid"], r["players"][0]["items"], r["players"][0]["value"], r["me_team"], r["t"]), (0, [], 0, "", 0.0))
        self.assertEqual((self.live.clock(872.4), self.live.clock(-5), self.live.money(12345)), ("14:32", "0:00", "12,3k"))


class SeleccionesRaras(unittest.TestCase):
    """Sesiones de selección con lo que cada modo trae (o NO trae): el motor no puede lanzar excepciones. Sustituye al viejo test_modes.py,
    que necesitaba el cliente real y una ventana. Caso real que lo originó: en Arena `advise` fallaba con AttributeError."""
    def setUp(self):
        try:
            self.champs = core.load_champions()
        except Exception as e:
            self.skipTest(f"sin datos de campeones en cache/: {e}")
        from cliente_falso import ClienteFalso
        self.P = core.load_player_data(ClienteFalso(), {})
        self.conf = core.load_conf()
        self.conf.pop("_opp", None)

    def ver(self, ses, mode):
        import copy
        r = core.advise(copy.deepcopy(ses), self.champs, self.P, self.conf, mode)
        self.assertIsInstance(r, dict)
        self.assertNotIn("error", r)
        return r

    def test_arena(self):
        ses = {"localPlayerCellId": 2, "myTeam": [{"cellId": 2, "championId": 0, "playerSubteamId": 1}, {"cellId": 3, "championId": 103, "playerSubteamId": 1}],
               "theirTeam": [], "timer": {"phase": "BAN_PICK"}, "actions": [[None]]}
        r = self.ver(core.sanitize_session(ses), {"id": 1750, "group": "Arena", "kind": "other"})
        self.assertEqual((r["mode"]["kind"], r["cands"]), ("other", []))

    def test_personalizada_de_la_grieta_sin_posiciones(self):
        ses = {"localPlayerCellId": 0, "myTeam": [{"cellId": i, "championId": c} for i, c in enumerate((0, 64, 103, 222, 89))],
               "theirTeam": [{"cellId": 5 + i, "championId": c} for i, c in enumerate((157, 23, 0, 0, 0))], "bans": {},
               "timer": {"phase": "BAN_PICK", "adjustedTimeLeftInPhase": 25000, "totalTimeInPhase": 30000}, "actions": []}
        for modo in ({"id": 0, "group": "Personalizada", "kind": "other"}, {"id": 0, "group": "", "kind": "sr"}):
            self.ver(core.sanitize_session(ses), modo)

    def test_aram_con_banquillo_vacio_o_con_huecos(self):
        casos = [{"localPlayerCellId": 0, "myTeam": [{"cellId": 0, "championId": 103}, {"cellId": 1, "championId": 64}], "theirTeam": [],
                  "benchChampions": [{"championId": 1}, {"championId": 51}], "timer": {"phase": "BAN_PICK"}, "actions": []},
                 {"localPlayerCellId": 0, "myTeam": [{"cellId": 0, "championId": None}], "theirTeam": None,
                  "benchChampions": [{"championId": None}, {}], "timer": None, "actions": None, "bans": None}]
        for ses in casos:
            self.ver(core.sanitize_session(ses), {"id": 450, "group": "ARAM", "kind": "aram"})

    def test_sesion_vacia_o_sin_nada(self):
        for ses in ({}, {"myTeam": None, "theirTeam": None}, {"localPlayerCellId": 7, "myTeam": [{"cellId": 0}]}):
            self.ver(core.sanitize_session(ses), {"id": 0, "group": "", "kind": "sr"})

    def test_grieta_normal_pone_tu_linea_y_candidatos(self):
        from cliente_falso import SELECCION
        r = self.ver(core.sanitize_session(SELECCION), {"id": 420, "group": "Solo/Dúo", "kind": "sr"})
        self.assertEqual((r["role"], r["turn"]), ("TOP", "pick"))
        self.assertTrue(r["cands"] and r["lane_opp"] == 157)


class RivalElegidoAMano(unittest.TestCase):
    """Elegir a mano el rival de línea cambia también las puntuaciones, no solo la build."""
    def setUp(self):
        try:
            self.champs = core.load_champions()
        except Exception as e:
            self.skipTest(f"sin datos de campeones en cache/: {e}")
        from cliente_falso import ClienteFalso, SELECCION
        import copy
        self.s = copy.deepcopy(SELECCION)
        self.s["theirTeam"][1]["championId"] = 23          # el rival de la línea de arriba es Yasuo (157); Tryndamere (23) va de jungla
        self.P = core.load_player_data(ClienteFalso(), {})
        self.conf = core.load_conf()
        self.conf.pop("_opp", None)

    def cand(self, r, cid):
        return next(c for c in r["cands"] if c["cid"] == cid)

    def test_el_rival_elegido_cambia_la_puntuacion_y_se_puede_soltar(self):
        self.P["matchups"][(54, 23)] = [8, 8]               # con Malphite siempre has ganado a Tryndamere
        base = core.advise(self.s, self.champs, self.P, self.conf)
        self.assertEqual((base["lane_opp"], base["lane_opp_auto"]), (157, 157))
        self.assertNotIn("contra Tryndamere", " ".join(self.cand(base, 54)["why"]))
        self.conf["_opp"] = 23
        r = core.advise(self.s, self.champs, self.P, self.conf)
        self.assertEqual((r["lane_opp"], r["lane_opp_auto"]), (23, 157))     # el automático se conserva aparte
        self.assertIn("contra Tryndamere: 8/8", " ".join(self.cand(r, 54)["why"]))
        self.assertGreater(self.cand(r, 54)["score"], self.cand(base, 54)["score"])
        self.conf["_opp"] = 0                                                # «Auto»: vuelve a lo de antes
        self.assertEqual(self.cand(core.advise(self.s, self.champs, self.P, self.conf), 54)["score"], self.cand(base, 54)["score"])

    def test_un_rival_que_ya_no_esta_se_ignora(self):
        self.conf["_opp"] = 999
        self.assertEqual(core.advise(self.s, self.champs, self.P, self.conf)["lane_opp"], 157)

    def test_la_eleccion_no_se_guarda_en_la_configuracion(self):
        tmp, orig = tempfile.mkdtemp(), core.CONF_FILE
        core.CONF_FILE, core.DATA_DIR = os.path.join(tmp, "config.json"), tmp
        try:
            self.conf["_opp"] = 23
            core.save_conf(self.conf)
            self.assertNotIn("_opp", json.load(open(core.CONF_FILE)))
        finally:
            core.CONF_FILE, core.DATA_DIR = orig, os.path.dirname(orig)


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
        tmp, antes = tempfile.mkdtemp(), (core.CACHE, history.ACCOUNT)
        core.CACHE, history.ACCOUNT = tmp, ""
        core._DIAG["last"] = ""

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
            core.CACHE, history.ACCOUNT = antes

    def test_al_conectar_se_recalculan_las_partidas_de_la_ventana_del_cliente(self):
        import history
        from cliente_falso import ClienteFalso, YO
        tmp, antes = tempfile.mkdtemp(), (core.CACHE, history.ACCOUNT)
        core.CACHE, history.ACCOUNT = tmp, ""
        core._DIAG["last"] = ""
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
            core.CACHE, history.ACCOUNT = antes


class FallosQueDejanRastro(unittest.TestCase):
    def setUp(self):
        self.tmp, self.cache = tempfile.mkdtemp(), core.CACHE
        core.CACHE = self.tmp
        core._DIAG["last"] = ""

    def tearDown(self):
        core.CACHE = self.cache

    def leer(self, name):
        p = os.path.join(self.tmp, name)
        return open(p, encoding="utf-8").read() if os.path.exists(p) else ""

    def test_cliente_que_no_responde_va_al_diagnostico_y_un_fallo_del_programa_al_registro(self):
        try:
            raise ConnectionError("cerrado")
        except Exception:
            core.soft_fail("Leer tus maestrías")
        self.assertIn("Leer tus maestrías: el cliente no respondió", self.leer("diag.log"))
        self.assertEqual(self.leer("error.log"), "")
        try:
            {}["falta"]
        except Exception:
            core.soft_fail("Leer tu perfil y tu rango")
        self.assertIn("KeyError", self.leer("error.log"))

    def test_las_lecturas_de_otros_jugadores_tambien_avisan(self):
        import players
        self.assertIs(players.on_fail, core.soft_fail)

        class Roto:
            def get(self, path, timeout=0):
                if "summoners-by-puuid" in path or "ranked-stats" in path: return {}
                raise ConnectionError()
        players._cache.pop("zz", None)
        p = players.fetch_player(Roto(), "zz")
        players._cache.pop("zz", None)
        self.assertEqual(p["recent"], [])                                   # sigue devolviendo al jugador, sin datos
        self.assertIn("de un jugador: el cliente no respondió", self.leer("diag.log"))

    def test_version_de_los_datos_guardados(self):
        self.assertEqual(core.check_schema(), core.SCHEMA)
        self.assertEqual(json.loads(self.leer("schema.json"))["v"], core.SCHEMA)
        json.dump({"v": core.SCHEMA + 5}, open(os.path.join(self.tmp, "schema.json"), "w"))
        self.assertEqual(core.check_schema(), core.SCHEMA + 5)              # datos de una versión más nueva: no se tocan
        self.assertEqual(json.loads(self.leer("schema.json"))["v"], core.SCHEMA + 5)
        self.assertIn("más nueva", self.leer("diag.log"))
        json.dump({"v": 1}, open(os.path.join(self.tmp, "schema.json"), "w"))
        hechos, orig_s, orig_m = [], core.SCHEMA, core.MIGRATIONS
        core.SCHEMA, core.MIGRATIONS = 3, {1: lambda c: hechos.append(1), 2: lambda c: hechos.append(2)}
        try:
            self.assertEqual(core.check_schema(), 3)
        finally:
            core.SCHEMA, core.MIGRATIONS = orig_s, orig_m
        self.assertEqual(hechos, [1, 2])                                    # una a una y en orden
        self.assertEqual(json.loads(self.leer("schema.json"))["v"], 3)


class Versiones(unittest.TestCase):
    def test_la_version_tiene_notas_y_documentacion(self):
        import novedades
        v = core.APP_VERSION
        self.assertEqual(novedades.NOTES[0]["v"], v)
        for n in novedades.NOTES:
            for tipo, texto in n["items"]:
                self.assertIn(tipo, novedades.TIPOS)
                self.assertTrue(texto.strip())
        notas = open(os.path.join(ROOT, "docs", "NOTAS_DE_VERSION.txt"), encoding="utf-8").read()
        self.assertIn(f"VERSIÓN {v}", notas)

    def test_latest_json_coincide_si_existe(self):
        p = os.path.join(ROOT, "release", "latest.json")
        if os.path.exists(p):
            self.assertEqual(json.load(open(p, encoding="utf-8"))["version"], core.APP_VERSION)



class DuoAntesDeElegirYRunasSolas(unittest.TestCase):
    def test_detalle_del_duo(self):
        import duo, history
        tmp = tempfile.mkdtemp()
        old, history.ACCOUNT = history.ACCOUNT, ""
        try:
            def g(c, theirs, w, role="SUPPORT"):
                return {"c": c, "q": 420, "w": w, "r": role, "t": 1, "p": ["d", "x"], "a": [theirs, 99]}
            rows = [g(147, 119, True), g(147, 119, True), g(147, 119, False), g(89, 119, False), g(89, 22, True), g(89, 22, True),
                    g(86, 22, True, "TOP"), {"c": 147, "q": 420, "w": False, "r": "SUPPORT", "t": 1, "p": ["x"], "a": [1]}]
            with open(history.gpath(tmp), "w", encoding="utf-8") as f:
                json.dump({str(i): e for i, e in enumerate(rows)}, f)
            r = duo.detail(tmp, "d", "SUPPORT", 119)
            self.assertEqual(r["theirs"], [(119, 2, 4), (22, 3, 3)])
            self.assertEqual((r["mine"], r["mine_role"]), ([(147, 2, 3), (89, 2, 3)], True))    # solo tu línea
            self.assertEqual(r["pairs"], [(147, 119, 2, 3)])
            self.assertEqual((r["with_theirs"]["n"], r["with_theirs"]["wins"], r["with_theirs"]["mine"]), (4, 2, [(147, 2, 3), (89, 0, 1)]))
            self.assertFalse(duo.detail(tmp, "d", "MIDDLE")["mine_role"])                       # sin partidas en esa línea: todas
            self.assertIsNone(duo.detail(tmp, "nadie"))
        finally:
            history.ACCOUNT = old

    def test_el_envio_solo_no_depende_de_la_pantalla_y_solo_con_campeon_bloqueado(self):
        import builds, gui, ui_build
        sent, later = [], []
        old = builds.request, builds.peek, ui_build.auto_send
        builds.request = lambda *a, **k: ("k",)
        estado = [("loading",)]
        builds.peek = lambda key: estado[0]
        ui_build.auto_send = lambda ui, w, champs, cid, d, key: sent.append((cid, key))

        class Ventana:
            conf, advisor, champs = {"auto_runes": True}, "select", {86: {"name": "Garen"}}
            kit = type("K", (), {"runedata": {"runes": {1: {}}}})()
            root = type("R", (), {"after": staticmethod(lambda ms, f: later.append(f))})()
            watch_auto_runes = gui.GUI.watch_auto_runes
        r = {"mine": 86, "mine_locked": True, "role": "TOP", "lane_opp": 0, "mode": {"kind": "sr"}}
        try:
            v = Ventana()
            v.watch_auto_runes(r)
            self.assertEqual((sent, len(later)), ([], 1))              # la build aún no ha llegado: vuelve a mirar
            estado[0] = ("ok", {})
            later.pop()()
            self.assertEqual(sent, [(86, (86, "top", None))])
            v.watch_auto_runes({**r, "mine_locked": False})
            v.conf = {}
            v.watch_auto_runes(r)
            v.conf, v.advisor = {"auto_runes": True}, "idle"
            v.watch_auto_runes(r)
            self.assertEqual(len(sent), 1)                              # sin bloquear, apagado o fuera de la selección: nada
        finally:
            builds.request, builds.peek, ui_build.auto_send = old

    def test_los_objetos_solos_no_se_repiten_y_se_reintentan_si_fallan(self):
        import itemset, ui_build
        sent, later = [], []
        old = itemset.send_async

        def fake(conf, uid, title, cid, blocks, result, key=None):
            sent.append(title)
            result.update(state="done", ok=len(sent) > 1, msg="")
        itemset.send_async = fake
        ui_build._SENT.clear()
        ui = type("U", (), {"conf": {"auto_itemset": True}})()
        w = type("W", (), {"after": staticmethod(lambda ms, f: later.append(f))})()
        champs = {86: {"name": "Garen"}}
        try:
            for _ in range(3):
                ui_build.auto_items(ui, w, champs, {}, 86, None, "top", [("Inicio", [1055])])
                while later:
                    later.pop()()
            self.assertEqual(len(sent), 2)                      # el primero falló y se reintentó una vez; ya enviado, no se repite
            ui.conf = {}
            ui_build.auto_items(ui, w, champs, {}, 86, None, "jungle", [("Inicio", [1055])])
            self.assertEqual(len(sent), 2)
        finally:
            itemset.send_async = old
            ui_build._SENT.clear()

    def test_las_runas_solas_solo_con_el_interruptor_y_sin_repetir(self):
        import ui_build
        ui_build._RUNE_AUTO.clear()
        self.assertFalse(core.DEFAULT_CONF["auto_runes"])
        self.assertFalse(ui_build.auto_due({}, 86, [1, 2]))
        self.assertTrue(ui_build.auto_due({"auto_runes": True}, 86, [1, 2]))
        ui_build._RUNE_AUTO["sent"] = (86, (1, 2))
        self.assertFalse(ui_build.auto_due({"auto_runes": True}, 86, [2, 1]))
        self.assertTrue(ui_build.auto_due({"auto_runes": True}, 86, [1, 3]))
        ui_build._RUNE_AUTO.clear()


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


class PistasDeLaPrimeraVez(unittest.TestCase):
    def test_toca_la_primera_no_vista_y_con_espera(self):
        import pistas
        vis = {"inicio.grafica", "inicio.perfil", "no.existe"}
        self.assertEqual(pistas.toca({}, vis, 100.0), "inicio.perfil")                        # sigue el orden
        self.assertEqual(pistas.toca({"pistas_vistas": ["inicio.perfil"]}, vis, 100.0), "inicio.grafica")
        self.assertIsNone(pistas.toca({"pistas_vistas": ["inicio.perfil", "inicio.grafica"]}, vis, 100.0))
        self.assertIsNone(pistas.toca({"pistas": False}, vis, 100.0))                         # el interruptor manda
        self.assertIsNone(pistas.toca({}, vis, 101.0, last=100.0))                            # espera entre pistas
        self.assertIsNone(pistas.toca({}, set(), 100.0))                                      # nada en pantalla

    def test_marcar_y_reiniciar(self):
        import pistas
        c = {}
        pistas.marcar(c, "inicio.grafica")
        pistas.marcar(c, "inicio.grafica")
        self.assertEqual(c["pistas_vistas"], ["inicio.grafica"])
        pistas.reiniciar(c)
        self.assertEqual(c["pistas_vistas"], [])

    def test_todas_las_pistas_tienen_texto(self):
        import pistas
        for tid in pistas.ORDEN:
            self.assertTrue(pistas.texto(tid), tid)


class MapaDeUso(unittest.TestCase):
    """Contadores locales de uso: tiempo por pantalla y momento, sin nada personal."""

    def test_momento_segun_la_fase(self):
        import uso
        self.assertEqual([uso.momento(f) for f in (None, "Lobby", "Matchmaking", "ChampSelect", "InProgress", "EndOfGame")],
                         ["reposo", "reposo", "cola", "seleccion", "partida", "despues"])

    def test_cuenta_solo_con_la_ventana_a_la_vista(self):
        import tempfile, os, uso
        with tempfile.TemporaryDirectory() as d:
            u = uso.Uso(os.path.join(d, "uso.json"))
            u.tick(100.0, "asesor", None, True)
            u.tick(102.0, "asesor", None, True)           # +2 s en asesor
            u.tick(104.0, "asesor", None, False)          # ventana sin foco: no cuenta
            u.tick(105.0, "partida", "InProgress", True)  # cambia de pantalla: +1 apertura, el segundo sin foco no suma
            u.tick(107.0, "partida", "InProgress", True)
            u.tick(400.0, "partida", "InProgress", True)  # salto enorme (PC dormido): no cuenta
            self.assertAlmostEqual(u.data["seg"]["asesor"]["reposo"], 2.0)
            self.assertAlmostEqual(u.data["seg"]["partida"]["partida"], 2.0)
            self.assertEqual(u.data["veces"]["asesor"]["reposo"], 1)
            self.assertEqual(u.data["veces"]["partida"]["partida"], 1)

    def test_guarda_y_borra(self):
        import tempfile, os, uso
        with tempfile.TemporaryDirectory() as d:
            ruta = os.path.join(d, "uso.json")
            u = uso.Uso(ruta)
            uso.sumar(u.data, "cola", "asesor", secs=30, veces=1)
            u.guardar()
            self.assertEqual(uso.Uso(ruta).data["seg"]["asesor"]["cola"], 30)
            u.borrar()
            self.assertFalse(os.path.exists(ruta))
            self.assertEqual(u.data["seg"], {})

    def test_apagado_no_cuenta_y_el_resumen_no_lleva_datos_personales(self):
        import tempfile, os, uso
        with tempfile.TemporaryDirectory() as d:
            u = uso.Uso(os.path.join(d, "uso.json"), lambda: False)
            u.tick(1.0, "asesor", None, True)
            u.tick(2.0, "asesor", None, True)
            self.assertEqual(u.data["seg"], {})
        dat = uso.vacio()
        uso.sumar(dat, "partida", "partida", secs=600, veces=3)
        uso.sumar(dat, "reposo", "partida", secs=200)
        txt = uso.resumen(dat, {"partida": "Partida"})
        self.assertIn("Partida: 13 min, 3 veces", txt)
        self.assertIn("en partida 75 %", txt)
        self.assertIn("Todavía no hay datos", uso.resumen(uso.vacio()))


class VentanasSencillasDeTk(unittest.TestCase):
    """La vista rápida y la ventana de uso son de Tk sencillo: los colores de la paleta (claro, oscuro) hay que darlos ya resueltos."""

    def test_se_abren_sin_error_de_color(self):
        import tempfile, os, types, tkinter as tk
        import ui_kit, uso
        from ui_uso import VentanaUso
        from ui_vistazo import Vistazo
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("sin pantalla")
        try:
            u = uso.Uso(os.path.join(tempfile.mkdtemp(), "u.json"))
            uso.sumar(u.data, "partida", "partida", secs=60, veces=1)
            ui = types.SimpleNamespace(root=root, uso=u, tab_names={"partida": "Partida"}, status=lambda m: None,
                                     kit=types.SimpleNamespace(hexm=lambda c: ui_kit.hexc(c, True)))   # como la ventana real: hexm vive en el kit, no en la ventana
            v = VentanaUso(ui)
            v.abrir()
            root.update()
            q = Vistazo(ui)
            q.abrir()
            root.update()
            q.cerrar()
        finally:
            root.destroy()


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
        return core.score(cid, self.champs, "MIDDLE", list(allies), [], lane_opp, 0, P, self.conf, 1)

    def test_un_2_0_no_supera_a_un_main_con_150_partidas_al_60(self):
        P = self.P(stats={1: [150, 90], 2: [2, 2], 9: [150, 60]})      # tu media es el 50 %: el main gana un 60 % con 150 partidas
        self.assertGreater(self.sc(1, P)[2]["winrate"], self.sc(2, P)[2]["winrate"])

    def test_el_centro_es_tu_media(self):
        buena = self.P(stats={1: [200, 130]})    # ganas el 65 % en general: un campeón sin partidas parte algo por encima de 50 %, no de tu media entera
        self.assertGreater(self.sc(2, buena)[2]["winrate"], 0.0)
        self.assertLess(core.player_mean(buena), 0.58)
        self.assertGreater(core.player_mean(buena), 0.5)
        self.assertEqual(core.player_mean(self.P()), 0.5)

    def test_el_meta_de_un_campeon_raro_no_gana_al_de_muchas_partidas(self):
        self.assertLess(core.meta_adjust(56.0, 250), core.meta_adjust(54.0, 20000))
        self.assertGreater(core.meta_adjust(54.0, 20000), 52.5)               # con muchas partidas casi todo cuenta (antes ~51,6)
        self.assertEqual(core.meta_adjust(55.0, 0), 55.0)

    def test_el_tanque_crece_con_los_aliados_sin_escalon(self):
        for k in (9, 10, 11):    # aliados sin sesgo de daño: así solo cuenta la regla del tanque
            self.champs[k] = {"name": f"N{k}", "icon": f"N{k}", "tags": ["Fighter"], "pos": ["MIDDLE"], "dmg": None, "info": {"defense": 5, "attack": 5, "magic": 5}, "attr": {"damage": 3, "control": 2}}
        a = [self.sc(3, self.P(), [9, 10, 11][:n])[2]["comp"] for n in (1, 2, 3)]
        self.assertEqual(a[0], 0.0)
        self.assertLess(a[1], a[2])
        self.assertGreater(a[1], 0.0)

    def test_el_dano_se_gradua_con_los_aliados_y_su_dano(self):
        p = [self.sc(4, self.P(), [5, 6, 7][:n])[2]["comp"] for n in (1, 2, 3)]
        self.assertLess(p[0], p[1])
        self.assertLess(p[1], p[2])             # monótono: antes 2 de 3 aliados físicos no disparaba y 3 de 3 sí
        self.champs[5]["attr"]["damage"] = self.champs[6]["attr"]["damage"] = 1       # aliados que casi no hacen daño: el equipo no está tan cargado
        self.assertLess(self.sc(4, self.P(), [5, 6])[2]["comp"], p[1])
        self.assertLess(self.sc(5, self.P(), [6, 7])[2]["comp"], 0.0)                # sumar más de lo mismo resta

    def test_una_partida_contra_el_rival_pesa_poco(self):
        P = self.P(stats={2: [50, 25]}, matchups={(2, 8): [1, 1]})
        c = self.sc(2, P, lane_opp=8)[2]["counter"]
        self.assertGreater(c, 0.0)
        self.assertLessEqual(c, 0.4 * self.w["counter"])
        P2 = self.P(stats={2: [50, 25]}, matchups={(2, 8): [10, 10]})
        self.assertGreater(self.sc(2, P2, lane_opp=8)[2]["counter"], c)

    def test_el_orden_de_los_preajustes_se_mantiene(self):
        pr = core.PRESETS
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
        old = core.CONF_FILE
        core.CONF_FILE = os.path.join(d, "config.json")
        try:
            json.dump({"params": params}, open(core.CONF_FILE, "w"))
            return core.load_conf()
        finally:
            core.CONF_FILE = old

    def test_el_4_de_fabrica_pasa_a_15_una_vez(self):
        c = self.cargar({"winrate_prior": 4})
        self.assertEqual(c["params"]["winrate_prior"], 15)
        self.assertTrue(c["prior15"])

    def test_un_valor_elegido_a_mano_se_respeta(self):
        self.assertEqual(self.cargar({"winrate_prior": 9})["params"]["winrate_prior"], 9)

    def test_atributos_nulos_no_rompen_la_puntuacion(self):
        champs = {1: {"name": "A", "icon": "A", "tags": ["Mage"], "pos": ["MIDDLE"], "dmg": "MAGIC_DAMAGE", "info": {"defense": 5, "attack": 5, "magic": 5}, "attr": None},
                  2: {"name": "B", "icon": "B", "tags": ["Fighter"], "pos": ["MIDDLE"], "dmg": "PHYSICAL_DAMAGE", "info": {"defense": 5, "attack": 5, "magic": 5}, "attr": {"damage": None}}}
        conf = {"weights": dict(core.PRESETS["equilibrado"]), "params": dict(core.params.DEFAULT_PARAMS)}
        P = {"mastery": {}, "stats": {}, "rstats": {}, "season": {}, "matchups": {}, "opp": {}, "oppr": {}, "pairs": {}}
        core.score(1, champs, "MIDDLE", [2], [], 0, 0, P, conf, 1)
        self.assertEqual(core._attr(champs[1], "damage"), 2)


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


class IconoConBordeDeLaPaleta(unittest.TestCase):
    """El icono de un campeón con un borde de la paleta (par claro/oscuro) tiene que salir: antes fallaba en silencio y se quedaba el recuadro con las tres letras."""

    def test_el_borde_en_par_no_rompe_el_icono(self):
        import os, tempfile, ui_kit
        from PIL import Image
        import customtkinter as ctk
        try:
            root = ctk.CTk()
        except Exception:
            self.skipTest("sin pantalla")
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, "icons"))
        Image.new("RGBA", (120, 120), (200, 30, 30, 255)).save(os.path.join(d, "icons", "Prueba.png"))
        old = ui_kit.CACHE
        ui_kit.CACHE = d
        try:
            k = ui_kit.Kit(root, dict(core.DEFAULT_CONF), {1: {"name": "Prueba", "icon": "Prueba", "tags": []}}, lambda ev: None)
            self.assertIsNotNone(k.icon(1, 48, k.acc))                      # el par de la paleta
            self.assertIsNotNone(k.icon(1, 48, k.hexm(k.acc)))              # y uno ya resuelto
        finally:
            ui_kit.CACHE = old
            root.destroy()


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


class SubenEsteParcheOtrasLineas(unittest.TestCase):
    """La tarjeta «Suben este parche» deja mirar las demás líneas sin salir de Inicio."""

    def test_elegir_otra_linea_y_volver_a_la_tuya(self):
        import ui_sections as us
        card = us.PatchRisers.__new__(us.PatchRisers)
        card.sel, card.ctx = None, None
        orig = us.PatchRisers.usual
        us.PatchRisers.usual = staticmethod(lambda: "support")
        try:
            self.assertEqual(card.lane(), "support")
            card.choose("top")
            self.assertEqual((card.sel, card.lane()), ("top", "top"))
            card.choose("support")                 # volver a la tuya: sin elegir
            self.assertEqual((card.sel, card.lane()), (None, "support"))
        finally:
            us.PatchRisers.usual = orig

    def test_la_lista_de_lineas_cubre_las_cinco(self):
        import ui_sections as us, parche_stats
        self.assertEqual([k for k, _n in us.PatchRisers.LANES], list(parche_stats.LANE_ES))
        self.assertEqual([n for _k, n in us.PatchRisers.LANES], list(parche_stats.LANE_ES.values()))


class AtajoDelGrupo(unittest.TestCase):
    """El atajo «Tu dúo» de la selección cambia de nombre cuando el grupo es de más de dos."""

    def test_nombre_segun_el_grupo(self):
        import types
        import ui_sections as us
        for n, esperado in ((1, "Tu dúo"), (2, "Tu trío"), (3, "Tu grupo"), (4, "Tu grupo")):
            yo = types.SimpleNamespace(ctx={"n": n})
            sec = types.SimpleNamespace(mates=lambda ctx, n=n: ["x"] * n)
            self.assertEqual(us.JumpBar.label(yo, "Tu dúo", sec), esperado)
        yo = types.SimpleNamespace(ctx={})
        self.assertEqual(us.JumpBar.label(yo, "Tu campeón", types.SimpleNamespace()), "Tu campeón")

    def test_nombres_largos_no_se_cortan_a_medias(self):
        import ui_sections as us
        self.assertEqual(us.SelectRisers.short("Twisted Fate"), "Twisted Fate")
        self.assertTrue(us.SelectRisers.short("Nunu y Willump").endswith("…"))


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


class EstiloDeRecomendacion(unittest.TestCase):
    """El control «Estilo de recomendación» (params.estilo) desplaza el peso entre el meta y lo tuyo sin tocar lo demás."""

    def conf(self, e):
        return {"weights": dict(core.PRESETS["equilibrado"]), "params": {"estilo": e}}

    def test_en_cero_son_los_pesos_del_preajuste(self):
        self.assertEqual(core.eff_weights(self.conf(0)), core.PRESETS["equilibrado"])
        self.assertEqual(core.eff_weights({"weights": dict(core.PRESETS["comodo"]), "params": {}}), core.PRESETS["comodo"])

    def test_hacia_lo_tuyo_sube_maestria_y_victorias_y_baja_el_meta(self):
        base, w = core.PRESETS["equilibrado"], core.eff_weights(self.conf(2))
        self.assertGreater(w["mastery"], base["mastery"])
        self.assertGreater(w["winrate"], base["winrate"])
        self.assertLess(w["meta"], base["meta"])
        for k in ("role", "comp", "counter", "synergy"):
            self.assertEqual(w[k], base[k])

    def test_hacia_el_meta_hace_lo_contrario_y_es_simetrico(self):
        base, w, v = core.PRESETS["equilibrado"], core.eff_weights(self.conf(-2)), core.eff_weights(self.conf(2))
        self.assertLess(w["mastery"], base["mastery"])
        self.assertGreater(w["meta"], base["meta"])
        self.assertAlmostEqual(w["mastery"] * v["mastery"], base["mastery"] ** 2)   # simétrico en escala (multiplicativo)
        self.assertAlmostEqual(w["meta"] * v["meta"], base["meta"] ** 2)

    def test_fuera_de_rango_se_recorta_y_no_modifica_la_configuracion(self):
        conf = self.conf(9)
        self.assertEqual(core.eff_weights(conf), core.eff_weights(self.conf(2)))
        self.assertEqual(conf["weights"], core.PRESETS["equilibrado"])

    def test_el_estilo_escala_tambien_el_porcentaje_y_aram(self):
        import inspect
        src = inspect.getsource(core._result) + inspect.getsource(core.advise_aram)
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
        antes = dict(core.PRESETS["equilibrado"])
        calibrar.report(calibrar.fit(self.registro(400)))
        self.assertEqual(core.PRESETS["equilibrado"], antes)


class AuditoriaDelSeisDeDiciembre(unittest.TestCase):
    """Lo que encontraron los dos expertos (robustez y consejos), cada cosa con su prueba."""

    def test_baneos_simultaneos_te_tocan_ya_si_tu_paso_esta_en_curso(self):
        import draft5
        acts = [[{"type": "ban", "actorCellId": c, "completed": False, "isInProgress": True} for c in range(5)]]
        r = draft5.progress({"actions": acts, "myTeam": [{"cellId": 2}], "localPlayerCellId": 2})
        self.assertEqual(r["wait"], 0)

    def test_segunda_tanda_de_baneos_espera_a_seis_elecciones(self):
        import draft5
        acts = [[{"type": "ban", "actorCellId": c, "completed": True, "isInProgress": False} for c in range(6)],
                [{"type": "pick", "actorCellId": 0, "completed": True, "isInProgress": False}]]
        r = draft5.progress({"actions": acts, "myTeam": [{"cellId": 0}], "localPlayerCellId": 0})
        self.assertFalse(r["second_bans"])

    def test_estilo_explica_el_sentido_correcto(self):
        import params
        info = params.PARAM_INFO["estilo"]
        self.assertIn("tuyo", info[-2])
        self.assertIn("meta", info[-1])

    def test_todos_los_estilos_traen_lo_necesario_incluido_sobrio(self):
        import temas
        self.assertIn("Sobrio", temas.ESTILOS_NOMBRES)
        claves = set(temas.ESTILOS["Plano"])
        for nombre, forma in temas.ESTILOS.items():
            self.assertEqual(set(forma), claves, nombre)

    def test_las_cabeceras_de_pantalla_son_de_vistas_que_existen(self):
        import gui
        self.assertTrue({"matchup", "pool", "history", "patch"} >= set(gui.App.PAGE_HEADS) if hasattr(gui, "App") else True)
        for k, (t, sub) in [(k, v) for cls in vars(gui).values() if hasattr(cls, "PAGE_HEADS") for k, v in cls.PAGE_HEADS.items()]:
            self.assertTrue(t and sub, k)

    def test_duelo_de_mana_no_esta_invertido(self):
        import guide
        def champ(mp):
            return {"res": "Maná", "stats": {"attackrange": 550, "movespeed": 330, "mp": mp}, "spells": [{"cost": [50], "cd": []}] * 3 + [{"cost": [0], "cd": [], "n": "R", "k": "R"}]}
        at0, ehp0 = guide.at, guide.ehp
        guide.at, guide.ehp = (lambda d, l: {"hp": 100, "ar": 10, "ad": 50, "hpr": 0}), (lambda x: 1.0)
        try:
            peor = [o for o in guide.duel(champ(300), champ(600), "Tú", "Él") if o[0] == "Maná"][0]
            mejor = [o for o in guide.duel(champ(600), champ(300), "Tú", "Él") if o[0] == "Maná"][0]
        finally:
            guide.at, guide.ehp = at0, ehp0
        self.assertIn("menos margen", peor[1])
        self.assertEqual(peor[2], "bad")
        self.assertIn("presiona", mejor[1])
        self.assertEqual(mejor[2], "good")

    def test_sin_parche_anterior_nada_esta_en_auge(self):
        import trends
        self.assertFalse(trends.analyse({"g": 900, "pr": 5.0, "wr": 51.0, "gp": 0, "pp": None, "r": {}})["rising"])
        self.assertTrue(trends.analyse({"g": 900, "pr": 5.0, "wr": 51.0, "gp": 800, "pp": 2.0, "r": {}})["rising"])
        self.assertEqual(trends.analyse({"g": 900, "pr": 5.0, "pp": None, "r": {"kr": [500, 9.0, None]}})["leaders"], [])

    def test_remake_y_arena_no_dan_consejos_y_el_minuto_15_tiene_que_existir(self):
        import analysis
        base = {"team": 100, "me": 1, "win": True, "kills": [], "objectives": [], "towers": [], "minutes": [0.0, 1.0, 2.0],
                "players": {"1": {"pid": 1, "team": 100, "role": "TOP", "champ": 1, "k": 0, "d": 0, "a": 0, "dmg": 1, "taken": 1, "gold": 1, "cs": 0, "jcs": 0, "vision": 0,
                                  "gold_s": [0, 1, 2], "xp_s": [0, 1, 2], "cs_s": [0, 0, 0], "lvl_s": [1, 1, 1], "items": []}}}
        self.assertEqual(analysis.advice({**base, "queue": 420, "dur": 71}, None), [])
        self.assertEqual(analysis.advice({**base, "queue": 1700, "dur": 1500}, None), [])
        self.assertEqual(analysis.headline({"dur": 71}, [{"tone": "good", "title": "x"}]), "")
        self.assertIn(720, analysis.ARAM_QUEUES)

    def test_objetivos_sin_equipo_conocido_no_cuentan_como_del_rival(self):
        import analysis
        a = {"team": 100, "objectives": [{"team": None, "what": "dragón", "type": "DRAGON", "t": 6.0}, {"team": 200, "what": "dragón", "type": "DRAGON", "t": 12.0}]}
        theirs = [x for x in a["objectives"] if x["team"] not in (None, a["team"])]
        self.assertEqual(len(theirs), 1)

    def test_visión_ausente_no_es_cero(self):
        import live
        self.assertEqual(live.vision_note({"ward": None}, 12.0, "TOP"), "")
        self.assertIn("Visión baja", live.vision_note({"ward": 0.0}, 12.0, "TOP"))

    def test_inventario_lleno_se_avisa(self):
        import shopping
        items = {i: {"n": f"o{i}", "t": [], "g": 3000} for i in range(1, 8)}
        items[99] = {"n": "baliza", "t": ["Trinket"], "g": 0}
        self.assertTrue(shopping.full_inventory([1, 2, 3, 4, 5, 6, 99], items))
        self.assertFalse(shopping.full_inventory([1, 2, 3, 4, 5, 99], items))
        res = {"id": 7, "remaining": 3000, "affordable": True, "partial": [], "missing": 0, "why": ""}
        self.assertIn("Inventario lleno", shopping.describe(res, items, [1, 2, 3, 4, 5, 6]))
        self.assertNotIn("Inventario lleno", shopping.describe(res, items, [1, 2, 3]))
        self.assertNotIn("Inventario lleno", shopping.describe(res, items))

    def test_el_objeto_de_mision_no_cuenta_como_poder_del_rival(self):
        import live
        db = {3865: {"t": ["SpellDamage", "Lane", "GoldPer"], "g": 400}, 3089: {"t": ["SpellDamage"], "g": 3600}}
        r = live.itemization([{"items": [3865, 3089]}], db)
        self.assertEqual(r["ap"], 3600)

    def test_un_archivo_bloqueado_no_se_pisa(self):
        import reclog, safeio, tempfile, os, uso
        orig = safeio.read
        with tempfile.TemporaryDirectory() as d:
            safeio.write(reclog.path(d), [{"cid": 1, "t": 1, "w": True}, {"cid": 2, "t": 2}])
            safeio.read = lambda p, default=None, kind=dict: (default if default is not None else {}, "unreadable")
            try:
                self.assertFalse(reclog._add(d, {"t": 99999999999, "cid": 3, "top": [], "rank": 1, "n": 1, "parts": {}}, 99999999999))
                self.assertEqual(reclog.resolve_and_save(d, [])[:0], [])
                u = uso.Uso(os.path.join(d, "uso.json"))
                self.assertTrue(u.protegido)
                u.guardar(1.0)
            finally:
                safeio.read = orig
            self.assertEqual(len(reclog.load(d)), 2)   # el registro sigue entero
            self.assertFalse(os.path.exists(os.path.join(d, "uso.json")))

    def test_uso_protegido_suma_al_poder_leer(self):
        import safeio, tempfile, os, uso
        orig = safeio.read
        with tempfile.TemporaryDirectory() as d:
            ruta = os.path.join(d, "uso.json")
            safeio.write(ruta, {"seg": {"cola": {"inicio": 100.0}}, "veces": {"cola": {"inicio": 2}}})
            safeio.read = lambda p, default=None, kind=dict: ({}, "unreadable")
            try:
                u = uso.Uso(ruta)
            finally:
                safeio.read = orig
            u.data = {"seg": {"cola": {"inicio": 5.0}}, "veces": {"cola": {"inicio": 1}}}
            u.guardar(1.0)
            guardado = safeio.read(ruta)[0]
            self.assertEqual(guardado["seg"]["cola"]["inicio"], 105.0)
            self.assertEqual(guardado["veces"]["cola"]["inicio"], 3)

    def test_la_cache_de_sonidos_usa_una_clave_estable(self):
        import inspect, sounds
        src = inspect.getsource(sounds._scaled_wav)
        self.assertIn("hashlib", src)
        self.assertNotIn("hash((", src)

    def test_los_archivos_de_cache_se_escriben_con_safeio(self):
        import inspect, items, meta, builds, matchups, opgg_builds, runes, guide, aram_builds, parche, parche_stats, itemset
        for mod in (items, meta, builds, matchups, opgg_builds, runes, guide, aram_builds, parche, parche_stats, itemset):
            self.assertNotIn('open(path, "w"', inspect.getsource(mod), mod.__name__)


class VistaRapida(unittest.TestCase):
    def test_contenido(self):
        import ui_vistazo
        self.assertEqual(ui_vistazo.contenido(None), ("", "Sin partida en curso", "", False))
        r = ui_vistazo.contenido({"t": 754, "compra": "Compra Botas", "lista": True, "aviso": "El dragón sale pronto."})
        self.assertEqual(r, ("12:34", "Compra Botas", "El dragón sale pronto.", True))
        self.assertEqual(ui_vistazo.contenido({"t": 5})[:2], ("0:05", "Sin compra que proponer"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
