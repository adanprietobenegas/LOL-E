"""El bucle principal contra el cliente falso, la selección y el cliente real."""
import os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from base import *  # noqa: F401,F403,E402
from base import setUpModule, tearDownModule  # noqa: F401,E402


class FlujoCompleto(unittest.TestCase):
    """El bucle principal contra un cliente de mentira: cola -> selección -> partida -> fin. No abre ventana ni red."""
    def setUp(self):
        import analysis, augments, history, motor, players
        self.champs = core.load_champions()
        self.assertIn(86, self.champs, "faltan campeones en tests/fixtures/champions.json")
        self.en_vivo = augments.fetch_live
        self.tmp = tempfile.mkdtemp()
        self.mods = (analysis, history, players)
        names = {nucleo: ("CACHE",), motor: ("time",), cliente_lcu: ("find_client", "LCU"), core: ("time", "start_meta", "maybe_update_opgg", "play_phase", "detect_account", "load_season"),
                 players: ("fetch_team", "fetch_roster", "lobby_party"), analysis: ("load",), history: ("ACCOUNT",), augments: ("fetch_live",)}
        self.saved = [(m, n, getattr(m, n)) for m, ns in names.items() for n in ns]
        self.meta, asesor.META["data"] = asesor.META.get("data"), None
        nucleo._DIAG["last"] = ""
        self.saved.append((motor.Motor, "pedir_cruce", motor.Motor.pedir_cruce))
        motor.Motor.pedir_cruce = lambda self, r: None   # los cruces se bajan de Lolalytics en hilos: con red o sin ella, cuando llegan avisan y añaden un «show» a la traza (a ratos, según la velocidad)

    def tearDown(self):
        for m, n, v in getattr(self, "saved", []):
            setattr(m, n, v)
        if hasattr(self, "saved"):
            asesor.META["data"] = self.meta

    def correr(self, fake):
        import time as real, augments, motor
        analysis, history, players = self.mods
        ev = []
        if augments.fetch_live is self.en_vivo:   # nunca se lee la partida que haya abierta de verdad en el equipo (cambiaba las trazas)
            augments.fetch_live = lambda: None

        class Reloj:   # el bucle «duerme» sin esperar: cada siesta avanza un paso del guion y el reloj ~40 s (los reintentos «cada 30 s» ocurren)
            time = staticmethod(lambda: real.time() + fake.paso * 40)
            strftime, perf_counter = staticmethod(real.strftime), staticmethod(real.perf_counter)
            sleep = staticmethod(fake.dormir)

        class Ventana:
            def stopped(self): return fake.terminado
            def poll_cmd(self): return None
            def __getattr__(self, name): return lambda *a: ev.append((name,) + a)
        history.ACCOUNT = ""
        nucleo.CACHE, core.time, motor.time = self.tmp, Reloj, Reloj
        cliente_lcu.find_client, cliente_lcu.LCU = (lambda conf: ("x",)), (lambda *a: fake)
        core.start_meta = core.detect_account = lambda *a, **k: None
        core.play_phase = lambda conf, fase: ev.append(("sonido", fase))
        core.maybe_update_opgg, core.load_season = (lambda *a, **k: None), (lambda *a, **k: {})
        players.fetch_team = lambda lcu, session, emit, party=(): ev.append(("fetch_team",))
        players.fetch_roster = lambda *a, **k: ev.append(("fetch_roster",))
        players.lobby_party = lambda *a, **k: None
        analysis.load = lambda lcu, gid, puuid, cache, **k: ev.append(("analysis.load", str(gid), puuid)) or {"gid": gid}
        conf = nucleo.load_conf()
        conf["poll_seconds"] = 0
        motor.run(conf, self.champs, Ventana())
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
        conf0 = nucleo.load_conf
        nucleo.load_conf = lambda: {**conf0(), "live_enabled": False}
        try:
            ev = self.correr(ClienteFalso())
        finally:
            augments.fetch_live, nucleo.load_conf = original, conf0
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
        self.assertEqual(self.leer("diag.log").count("Selección lista para pintar"), 1)   # los tiempos del arranque se anotan una vez por selección
        self.assertIn("desde la lectura anterior sin selección", self.leer("diag.log"))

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
        g = ["None", "Matchmaking", "ReadyCheck", "ChampSelect", "ChampSelect", "ChampSelect", "ChampSelect", "ChampSelect", "ChampSelect", "ChampSelect", "InProgress", "InProgress", "EndOfGame", "None", "None"]
        self.correr(ClienteFalso(guion=g, caidas=(5, 6, 7)))   # una caída de verdad: seguida (uno o dos tropiezos en la selección se aguantan)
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

    def test_el_analisis_se_ensena_sin_esperar_a_los_pl(self):
        from cliente_falso import ClienteFalso
        g = ["None", "Matchmaking", "ReadyCheck", "ChampSelect", "ChampSelect", "InProgress", "InProgress", "EndOfGame"] + ["None"] * 8
        fake = ClienteFalso(guion=g, pl=(50, 50))
        dormir = fake.dormir

        leidas, maestrias = [], "/lol-champion-mastery/v1/local-player/champion-mastery"

        def paso(s=0):
            dormir(s)
            if fake.paso == 11:
                leidas.append(fake.pedidas.count(maestrias))
                fake.pl = (50, 71)          # el rango se mueve unas vueltas después de acabar
        fake.dormir = paso
        ev = self.correr(fake)
        nombres = [e[0] for e in ev]
        self.assertEqual((nombres.count("analysis"), nombres.count("pl"), nombres.count("analysis.load")), (1, 1, 1))
        self.assertLess(nombres.index("analysis"), nombres.index("pl"))
        diag = self.leer("diag.log")
        self.assertLess(diag.index("Partida terminada: 900"), diag.index("+21 PL"))
        self.assertEqual(fake.pedidas.count(maestrias), leidas[0])      # las esperas por los PL no releen el historial entero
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
        ev = self.correr(ClienteFalso(guion=["None", "ChampSelect", "ChampSelect", "ChampSelect", "ChampSelect", "ChampSelect", "ChampSelect", "ChampSelect", "None", "None"], caidas={2, 3, 4}))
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
            self.assertIsNot(cliente_lcu.CTX, ctx)                             # el contexto sin verificar del cliente de LoL es otro
            self.assertEqual(cliente_lcu.CTX.verify_mode, ssl.CERT_NONE)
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


class FiabilidadClienteReal(unittest.TestCase):
    def test_sin_clasificar_no_es_un_rango(self):
        import players
        for t in ("NONE", "none", "NA", ""):
            self.assertIsNone(players.rank_info({"tier": t, "division": "NA", "wins": 0, "losses": 0}))
        self.assertEqual(players.rank_info({"tier": "GOLD", "division": "II", "wins": 1, "losses": 1})["div"], "II")

    def test_un_archivo_de_conexion_que_no_responde_se_salta(self):
        from unittest import mock
        import tempfile, lol_advisor as l
        import asesor
        import cliente_lcu
        import nucleo
        d = tempfile.mkdtemp()
        open(os.path.join(d, "lockfile"), "w").write("LeagueClient:1:5555:clave:https")
        self.assertEqual(cliente_lcu.find_client({"lol_path": d}), (5555, "clave"))
        with mock.patch.object(cliente_lcu, "_PS_NEXT", 10 ** 12):   # sin plan B por PowerShell en la prueba
            found = cliente_lcu.find_client({"lol_path": d}, skip={(5555, "clave")})
        self.assertNotEqual(found, (5555, "clave"))

    def test_los_datos_de_meraki_caducados_no_hacen_esperar(self):
        from unittest import mock
        import tempfile, lol_advisor as l
        import asesor
        import cliente_lcu
        import nucleo
        d = tempfile.mkdtemp()
        old = nucleo.CACHE
        nucleo.CACHE = d
        try:
            nucleo.write_json(os.path.join(d, "meraki.json"), {"ts": 0, "data": {"1": {"pos": ["TOP"]}}})
            with mock.patch.object(l.threading, "Thread") as T:
                self.assertEqual(l.load_meraki(), {"1": {"pos": ["TOP"]}})
            self.assertTrue(T.called)   # se refresca aparte
        finally:
            nucleo.CACHE = old

    def test_rutas_con_apostrofo(self):
        import lol_advisor as l
        import asesor
        import cliente_lcu
        import nucleo
        b = chr(92)
        self.assertEqual(cliente_lcu.ps_quote("C:" + b + "O'Neil" + b + "x"), "C:" + b + "O''Neil" + b + "x")


class BaneosSinHistorial(unittest.TestCase):
    def test_amenazas_del_meta(self):
        import lol_advisor as l
        import asesor
        import cliente_lcu
        import nucleo
        champs = {i: {"name": f"C{i}"} for i in range(1, 7)}
        data = {"lanes": {"top": {1: {"wr": 55.0, "pr": 5.0, "games": 30000}, 2: {"wr": 60.0, "pr": 0.1, "games": 30000}, 3: {"wr": 53.0, "pr": 4.0, "games": 30000},
                                  4: {"wr": 49.0, "pr": 9.0, "games": 30000}, 5: {"wr": 52.0, "pr": 1.5, "games": 30000}, 6: {"wr": 54.0, "pr": 8.0, "games": 30000},
                                  7: {"wr": 58.0, "pr": 3.0, "games": 250}}}}
        champs[7] = {"name": "C7"}
        out = asesor.meta_threats(champs, data, "TOP", {6}, 3)
        self.assertEqual([c for _n, _w, c in out], [1, 3])                       # sin el elegido, sin los poco jugados y solo los que ganan más de lo que pierden; el 7 (58 % con 250 partidas) no cuela
        self.assertEqual(asesor.meta_threats(champs, None, "TOP", set()), [])
        self.assertEqual(asesor.meta_threats(champs, data, "", set()), [])


class LaSeleccionSeAbreSola(unittest.TestCase):
    def test_solo_al_empezar_la_seleccion(self):
        import gui
        from types import SimpleNamespace as NS
        nada = lambda *a: None
        w = NS(ctx={}, advisor="idle", page="historial", opp_choice=0, last_turn=None, kit=NS(anim=False), conf={"topmost_mode": "nunca"},
               new_cycle=nada, apply_opp=nada, update_plan=nada, infer_lane_opp=nada, apply_window=nada, apply_page=nada, tab_seg=mock.Mock(), datos_btn=mock.Mock())
        w.show_selection_tab = lambda: gui.GUI.show_selection_tab(w)
        gui.GUI._ev_show(w, ("show", {}, {}, 0))
        self.assertEqual(w.page, "asesor")
        w.tab_seg.set.assert_called_with("Asesor")
        w.page = "partida"   # te has ido a otra pestaña durante la selección: no se te devuelve
        gui.GUI._ev_show(w, ("show", {}, {}, 0))
        self.assertEqual(w.page, "partida")


class EstadosEntrePartidas(unittest.TestCase):
    """Estados que quedaban mal entre una partida y otra (se prueban los métodos de la ventana sin abrirla)."""
    def ventana(self, **ctx):
        from types import SimpleNamespace as NS
        pintar = NS(sig=1, tab="Plan", refresh=lambda *a: None)
        return NS(ctx=ctx, view="idle", page="partida", opp_choice=0, game_view=pintar, refresh_current=lambda *a: None, new_cycle=lambda *a: None,
                  make_ctx=lambda: ctx)

    def test_en_cola_sigue_a_la_vista_el_resumen_de_la_ultima(self):
        import gui
        from types import SimpleNamespace as NS

        def ciclo(flow, plan, tab="Análisis"):
            w = NS(ctx={"plan": plan}, view="idle", opp_choice=0, new_game_alerts=lambda: None, make_ctx=lambda: {}, recs=None,
                   game_view=NS(sig=1, tab=tab, auto_try=0, gid="7"))
            with mock.patch("os.remove"):
                gui.GUI.new_cycle(w, flow)
            return w.game_view.tab, w.game_view.gid, w.ctx["plan"]
        self.assertEqual(ciclo("Matchmaking", {"state": "done", "cid": 1}), ("Análisis", "7", None))   # buscando otra: el resumen sigue
        self.assertEqual(ciclo("ReadyCheck", None), ("Análisis", "7", None))                          # y al encontrarla
        self.assertEqual(ciclo("ChampSelect", None), ("Plan", "7", None))                             # empieza la selección: el plan
        self.assertEqual(ciclo("Matchmaking", None, tab="Plan")[0], "Plan")                           # sin partida anterior, como siempre
        self.assertEqual(ciclo("Matchmaking", {"state": "done", "cid": 1}, tab="Plan")[:2], ("Análisis", None))   # se abre solo: la última, no una antigua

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
        with mock.patch("nucleo.write_json"):
            gui.GUI.on_roster(w, ros)
        self.assertEqual((w.ctx["plan"]["cid"], w.ctx["plan"]["role"], w.ctx["plan"]["opp"]), (222, "BOTTOM", 51))
        w = self.ventana(plan={**old, "cid": 222, "role": "BOTTOM"}, phase="InProgress")   # la misma partida: el plan se conserva
        w.ctx["plan"]["locked"] = False
        with mock.patch("nucleo.write_json"):
            gui.GUI.on_roster(w, ros)
        self.assertFalse(w.ctx["plan"]["locked"])


class TrasLaRanked(unittest.TestCase):
    """Fallos vistos en una clasificatoria real."""
    def test_planificacion_no_es_turno(self):
        import lol_advisor as l
        import asesor
        import cliente_lcu
        import nucleo
        ses = {"localPlayerCellId": 0, "timer": {"phase": "PLANNING"}, "actions": [[{"actorCellId": 0, "isInProgress": True, "type": "ban"}]]}
        self.assertIsNone(asesor.my_turn(ses))
        ses["timer"]["phase"] = "BAN_PICK"
        self.assertEqual(asesor.my_turn(ses), "ban")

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
        import asesor
        import cliente_lcu
        import nucleo
        p = {"cellId": 1, "championId": 0, "championPickIntent": 22}
        self.assertEqual(asesor.pick_state(self.ses(False, 0, 22, 22), p), (22, False))              # marcado
        self.assertEqual(asesor.pick_state(self.ses(True, 22, 22, 22), {**p, "championId": 22}), (22, True))   # bloqueado
        self.assertEqual(asesor.pick_state(self.ses(False, 0, 0, 0), {"cellId": 1}), (0, False))     # nada
        self.assertEqual(asesor.pick_state({"actions": []}, {"cellId": 3, "championId": 51}), (51, True))   # ARAM / sin draft: lo que entrega el cliente
        self.assertEqual(asesor.pick_state({"actions": []}, {"cellId": 3, "championPickIntent": 9}), (9, False))

    def test_tras_un_intercambio_manda_el_campeon_actual(self):
        import lol_advisor as l
        import asesor
        import cliente_lcu
        import nucleo
        ses = {"localPlayerCellId": 0, "myTeam": [{"cellId": 0, "championId": 51}, {"cellId": 1, "championId": 22}],
               "actions": [[{"type": "pick", "actorCellId": 0, "championId": 22, "completed": True}, {"type": "pick", "actorCellId": 1, "championId": 51, "completed": True}]]}
        self.assertEqual(asesor.pick_state(ses, ses["myTeam"][1]), (22, True))
        self.assertEqual(asesor.my_champion(ses), (51, True))

    def test_el_marcado_no_cuenta_como_aliado(self):
        import lol_advisor as l
        import asesor
        import cliente_lcu
        import nucleo
        ses = self.ses(False, 0, 22, 22)
        ses["theirTeam"] = []
        ses["myTeam"][0]["assignedPosition"] = "MIDDLE"
        ses["bans"] = {}
        champs, P = {}, {}
        s2 = asesor.sanitize_session(ses)
        res = asesor._result(s2, {1: {"tags": []}}, {"mastery": {}, "mates": {}, "profile": None, "rank": None, "record": None, "form": None, "games": 0}, {"weights": {"mastery": 1, "winrate": 1}, "top_n": 3, "ban_n": 1, "meta_enabled": False},
                        {"kind": "other", "id": 0, "group": ""}, "MIDDLE", [], [], 0, [], set(), [], {}, {})
        a = res["ally_cells"][0]
        self.assertEqual((a["champ"], a["hover"]), (22, True))
        s3 = asesor.sanitize_session(self.ses(True, 22, 22, 22))
        a3 = asesor._result(s3, {1: {"tags": []}}, {"mastery": {}, "mates": {}, "profile": None, "rank": None, "record": None, "form": None, "games": 0}, {"weights": {"mastery": 1, "winrate": 1}, "top_n": 3, "ban_n": 1, "meta_enabled": False},
                       {"kind": "other", "id": 0, "group": ""}, "MIDDLE", [], [], 0, [], set(), [], {}, {})["ally_cells"][0]
        self.assertEqual((a3["champ"], a3["hover"]), (22, False))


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


class DanioMezcladoEnLasBarras(unittest.TestCase):
    def test_el_mezclado_se_cuenta_y_no_parece_sin_elegir(self):
        import asesor, ui_seleccion
        champs = {i: {"name": f"C{i}", "tags": [], "dmg": d, "info": {"attack": 5, "magic": 5}} for i, d in ((1, "PHYSICAL_DAMAGE"), (2, "MIXED_DAMAGE"))}
        st = asesor.comp_stats([1, 2], champs)
        self.assertEqual((st["ad"], st["ap"], st["mix"], ui_seleccion.elegidos(st)), (1, 0, 1, 2))
        self.assertIn("mezclado 1", ui_seleccion.comp_line(st))
        solo = asesor.comp_stats([2], champs)
        self.assertTrue(ui_seleccion.comp_line(solo))   # un equipo con un único campeón mezclado también se enseña


class RepertorioConEmpates(unittest.TestCase):
    def test_los_empates_salen_siempre_en_el_mismo_orden(self):
        import types, ui_pool
        champs = {1: {}, 2: {}, 3: {}}
        hist = [{"c": 1, "w": True, "t": 100, "q": 420}, {"c": 2, "w": True, "t": 300, "q": 420}, {"c": 3, "w": True, "t": 300, "q": 420}]
        for orden in ([1, 2, 3], [3, 2, 1], [2, 1, 3]):
            season = {c: [11, 7] for c in orden}   # mismas partidas y victorias; solo cambia el orden de entrada
            yo = types.SimpleNamespace(ctx={"info": {"season": season}}, hist=hist, scope=ui_pool.SCOPES[0], sort=ui_pool.SORTS[0], ui=types.SimpleNamespace(champs=champs))
            yo.scopes = lambda yo=yo: ui_pool.PoolPanel.scopes(yo)
            for sort in ui_pool.SORTS:
                yo.sort = sort
                self.assertEqual([r["cid"] for r in ui_pool.PoolPanel.rows(yo)][:2], [2, 3], f"{sort} con entrada {orden}")


class RepertorioPorCola(unittest.TestCase):
    def test_un_filtro_por_cada_tipo_de_cola_y_solo_cuenta_esa_cola(self):
        """09/12/2026 (idea del usuario): separar Solo/Dúo de Flexible y del resto en el repertorio."""
        import types, ui_pool
        champs = {1: {}, 2: {}}
        hist = [{"c": 1, "w": True, "t": 1, "q": 420}, {"c": 1, "w": False, "t": 2, "q": 420}, {"c": 2, "w": True, "t": 3, "q": 440},
                {"c": 1, "w": True, "t": 4, "q": 450}]
        yo = types.SimpleNamespace(ctx={"info": {"season": {}}}, hist=hist, scope="Solo/Dúo", sort=ui_pool.SORTS[0], ui=types.SimpleNamespace(champs=champs))
        yo.scopes = lambda: ui_pool.PoolPanel.scopes(yo)
        self.assertEqual(yo.scopes(), ["Grieta (temporada)", "Solo/Dúo", "Flexible", "ARAM", "Todos los modos"])
        r = ui_pool.PoolPanel.rows(yo)
        self.assertEqual([(x["cid"], x["g"], x["w"]) for x in r], [(1, 2, 1)], "solo las dos de Solo/Dúo, con el campeón 1")
        yo.scope = "Flexible"
        self.assertEqual([(x["cid"], x["g"]) for x in ui_pool.PoolPanel.rows(yo)], [(2, 1)])
        yo.scope = "Todos los modos"
        self.assertEqual(sorted((x["cid"], x["g"]) for x in ui_pool.PoolPanel.rows(yo)), [(1, 3), (2, 1)])
        yo.scope = "Clash"          # un ámbito que ya no existe: vuelve a la temporada
        ui_pool.PoolPanel.rows(yo)
        self.assertEqual(yo.scope, "Grieta (temporada)")


class BarraDeTuEquipo(unittest.TestCase):
    def test_te_cuenta_cuando_ya_has_bloqueado(self):
        champs = {i: {"name": f"C{i}", "tags": [], "dmg": d, "info": {"attack": 5, "magic": 5}} for i, d in ((1, "PHYSICAL_DAMAGE"), (2, "MAGIC_DAMAGE"))}
        ses = {"localPlayerCellId": 0, "myTeam": [{"cellId": 0, "championId": 2}, {"cellId": 1, "championId": 1}], "theirTeam": [], "actions": []}
        P = {"mastery": {}, "mates": {}, "profile": None, "rank": None, "record": None, "form": None, "games": 0}
        conf = {"weights": {"mastery": 1, "winrate": 1}, "top_n": 3, "ban_n": 1, "meta_enabled": False}

        def barras(**cambios):
            r = asesor._result({**ses, **cambios}, champs, P, conf, {"kind": "other", "id": 0, "group": ""}, "MIDDLE", [1], [], 0, [], {1}, [], None,
                               asesor.comp_stats([1], champs))
            return (r["team_stats"]["ad"], r["team_stats"]["ap"]), (r["ally_stats"]["ad"], r["ally_stats"]["ap"])
        self.assertEqual(barras(), ((1, 1), (1, 0)))                       # bloqueado: sales en la barra; la recomendación sigue mirando solo a tus aliados
        marcando = [[{"actorCellId": 0, "type": "pick", "completed": False, "championId": 2}]]
        self.assertEqual(barras(actions=marcando), ((1, 0), (1, 0)))       # solo marcado: todavía no cuenta


class RepartoDeEventos(unittest.TestCase):
    def test_cada_tipo_de_evento_tiene_su_metodo_y_uno_desconocido_no_hace_nada(self):
        import gui
        tipos = ["show", "idle", "players", "call", "roster", "roster_prog", "roster_pl", "live", "live_aug", "status", "link", "assets", "splash", "analysis", "pl", "game_data",
                 "phase", "recs_data", "matchup", "history", "parche", "parche_new", "parche_seen", "update", "update_fail", "update_ready"]
        for t in tipos:
            self.assertTrue(callable(getattr(gui.GUI, "_ev_" + t, None)), t)
        vistos = []
        w = type("W", (), {"_ev_call": lambda self, ev: vistos.append(ev)})()
        gui.GUI.handle_event(w, ("call", 1), "call")
        gui.GUI.handle_event(w, ("raro",), "raro")           # no rompe
        self.assertEqual(vistos, [("call", 1)])

    def test_las_pantallas_salen_de_una_sola_lista(self):
        import gui
        self.assertEqual(set(gui.GUI.PAGE_VIEW.values()) | {"idle", "select"}, {"idle", "select", "matchup", "history", "pool", "data", "game", "patch", "ficha"})


class CtxDelCliente(unittest.TestCase):
    def test_el_contexto_del_cliente_no_depende_de_importar_lol_advisor(self):
        import subprocess
        out = subprocess.run([sys.executable, "-c", "import cliente_lcu, ssl; print(cliente_lcu.CTX.verify_mode == ssl.CERT_NONE, cliente_lcu.CTX.check_hostname)"],
                             cwd=ROOT, capture_output=True, text=True, timeout=60).stdout.split()
        self.assertEqual(out, ["True", "False"])


class SeleccionesRaras(unittest.TestCase):
    """Sesiones de selección con lo que cada modo trae (o NO trae): el motor no puede lanzar excepciones. Sustituye al viejo test_modes.py,
    que necesitaba el cliente real y una ventana. Caso real que lo originó: en Arena `advise` fallaba con AttributeError."""
    def setUp(self):
        self.champs = core.load_champions()
        from cliente_falso import ClienteFalso
        self.P = core.load_player_data(ClienteFalso(), {})
        self.conf = nucleo.load_conf()
        self.conf.pop("_opp", None)

    def ver(self, ses, mode):
        import copy
        r = asesor.advise(copy.deepcopy(ses), self.champs, self.P, self.conf, mode)
        self.assertIsInstance(r, dict)
        self.assertNotIn("error", r)
        return r

    def test_arena(self):
        ses = {"localPlayerCellId": 2, "myTeam": [{"cellId": 2, "championId": 0, "playerSubteamId": 1}, {"cellId": 3, "championId": 103, "playerSubteamId": 1}],
               "theirTeam": [], "timer": {"phase": "BAN_PICK"}, "actions": [[None]]}
        r = self.ver(asesor.sanitize_session(ses), {"id": 1750, "group": "Arena", "kind": "other"})
        self.assertEqual((r["mode"]["kind"], r["cands"]), ("other", []))

    def test_personalizada_de_la_grieta_sin_posiciones(self):
        ses = {"localPlayerCellId": 0, "myTeam": [{"cellId": i, "championId": c} for i, c in enumerate((0, 64, 103, 222, 89))],
               "theirTeam": [{"cellId": 5 + i, "championId": c} for i, c in enumerate((157, 23, 0, 0, 0))], "bans": {},
               "timer": {"phase": "BAN_PICK", "adjustedTimeLeftInPhase": 25000, "totalTimeInPhase": 30000}, "actions": []}
        for modo in ({"id": 0, "group": "Personalizada", "kind": "other"}, {"id": 0, "group": "", "kind": "sr"}):
            self.ver(asesor.sanitize_session(ses), modo)

    def test_aram_con_banquillo_vacio_o_con_huecos(self):
        casos = [{"localPlayerCellId": 0, "myTeam": [{"cellId": 0, "championId": 103}, {"cellId": 1, "championId": 64}], "theirTeam": [],
                  "benchChampions": [{"championId": 1}, {"championId": 51}], "timer": {"phase": "BAN_PICK"}, "actions": []},
                 {"localPlayerCellId": 0, "myTeam": [{"cellId": 0, "championId": None}], "theirTeam": None,
                  "benchChampions": [{"championId": None}, {}], "timer": None, "actions": None, "bans": None}]
        for ses in casos:
            self.ver(asesor.sanitize_session(ses), {"id": 450, "group": "ARAM", "kind": "aram"})

    def test_sesion_vacia_o_sin_nada(self):
        for ses in ({}, {"myTeam": None, "theirTeam": None}, {"localPlayerCellId": 7, "myTeam": [{"cellId": 0}]}):
            self.ver(asesor.sanitize_session(ses), {"id": 0, "group": "", "kind": "sr"})

    def test_un_campeon_que_aun_no_se_conoce(self):
        """Un campeón recién salido (Riot aún no ha publicado sus datos, o LOL-E no los ha releído): ni rival, ni aliado, ni tú, ni baneado pueden romper nada."""
        from cliente_falso import SELECCION
        import copy
        nuevo = 9999
        casos = []
        for quien in ("theirTeam", "myTeam"):
            s = copy.deepcopy(SELECCION)
            for p in s[quien]:
                p["championId"] = nuevo
            casos.append(s)
        s = copy.deepcopy(SELECCION)
        s["bans"] = {"myTeamBans": [nuevo], "theirTeamBans": [nuevo]}
        casos.append(s)
        for s in casos:
            self.ver(asesor.sanitize_session(s), {"id": 420, "group": "Solo/Dúo", "kind": "sr"})
        aram = {"localPlayerCellId": 0, "myTeam": [{"cellId": 0, "championId": nuevo}], "theirTeam": [], "benchChampions": [{"championId": nuevo}],
                "timer": {"phase": "BAN_PICK"}, "actions": []}
        self.ver(asesor.sanitize_session(aram), {"id": 450, "group": "ARAM", "kind": "aram"})
        # y quien lo lea a pelo (pantallas) tiene un nombre y datos neutros, sin que pase a «existir»
        self.assertEqual((self.champs[nuevo]["name"], asesor.lean(self.champs[nuevo]), nuevo in self.champs, self.champs.get(nuevo)), ("Campeón nuevo", 0, False, None))

    def test_grieta_normal_pone_tu_linea_y_candidatos(self):
        from cliente_falso import SELECCION
        r = self.ver(asesor.sanitize_session(SELECCION), {"id": 420, "group": "Solo/Dúo", "kind": "sr"})
        self.assertEqual((r["role"], r["turn"]), ("TOP", "pick"))
        self.assertTrue(r["cands"] and r["lane_opp"] == 157)


class PedirCrucesDelRival(unittest.TestCase):
    """`Motor.pedir_cruce`: baja los cruces del rival en segundo plano, avisa para recalcular y reintenta si fallan."""

    def montar(self):
        import types, motor
        yo = types.SimpleNamespace(sel=motor.Seleccion(), champs={7: {"name": "Rival", "icon": "Rival"}})
        return yo, lambda r: motor.Motor.pedir_cruce(yo, r)

    def test_baja_los_cruces_una_vez_y_avisa_para_recalcular(self):
        import matchups
        yo, pedir = self.montar()
        llamadas = []
        antes, viejo = matchups.load, asesor.META.pop("dirty", None)
        matchups.load = lambda cache, champ, lane: llamadas.append((champ["name"], lane)) or [1]
        try:
            for t in pedir({"vs_espera": [(7, "MIDDLE")]}):
                t.join(5)
            self.assertEqual(llamadas, [("Rival", "middle")])
            self.assertTrue(asesor.META.pop("dirty", False))                  # el bucle recalculará la selección
            self.assertIsNone(pedir({"vs_espera": [(7, "MIDDLE")]}))           # no se vuelve a pedir enseguida
            self.assertIsNone(pedir({"vs_espera": None}))
            self.assertIsNone(pedir({"vs_espera": [(999, "MIDDLE")]}))         # un campeón que no existe
        finally:
            matchups.load = antes
            if viejo:
                asesor.META["dirty"] = viejo

    def test_si_falla_no_avisa_y_se_reintenta_pasado_un_rato(self):
        import matchups, motor
        yo, pedir = self.montar()
        antes = matchups.load

        def falla(*a):
            raise RuntimeError("sin red")
        matchups.load = falla
        import types
        from unittest import mock
        propio = types.SimpleNamespace(META={})   # el aviso se mira en un META propio de `motor`: hilos del meta de otras pruebas, ya en marcha, escribían en el global y hacían fallar esto a ratos
        parche = mock.patch.object(motor, "asesor", propio)
        parche.start()
        try:
            for t in pedir({"vs_espera": [(7, "TOP")]}):
                t.join(5)
            self.assertFalse(propio.META.pop("dirty", False))                  # no hay datos nuevos: no recalcula en bucle
            self.assertIsNone(pedir({"vs_espera": [(7, "TOP")]}))              # aún no toca
            yo.sel.cruces_pedidos[(7, "TOP")] -= motor.REINTENTO_CRUCES + 1
            for t in pedir({"vs_espera": [(7, "TOP")]}) or []:                 # ya sí
                t.join(5)
            self.assertEqual(len(yo.sel.cruces_pedidos), 1)
        finally:
            parche.stop()
            matchups.load = antes


class MetaCedeConTusPartidas(unittest.TestCase):
    """10/12/2026 (experto en draft): con muchas partidas tuyas con un campeón, el meta (cómo le va a todos) pesa menos que lo que ya sabes de ti con él."""
    def test_el_meta_pesa_menos_con_muchas_partidas_propias(self):
        import copy
        from cliente_falso import ClienteFalso, SELECCION
        champs = core.load_champions()
        s = copy.deepcopy(SELECCION)
        P = core.load_player_data(ClienteFalso(), {})
        conf = nucleo.load_conf()
        conf["meta_enabled"] = True
        viejo = asesor.META["data"]
        asesor.META["data"] = {"lanes": {"top": {54: {"wr": 54.0, "pr": 5, "br": 1, "games": 60000, "d": 0}}}, "avg": {"top": 50}, "patch": "16.22", "tier": "emerald_plus"}
        try:
            for k in ("stats", "season"):
                P[k].pop(54, None)
            P["rstats"].pop((54, "TOP"), None)
            sin = next(c for c in asesor.advise(s, champs, P, conf)["cands"] if c["cid"] == 54)["parts"]["meta"]
            P["rstats"][(54, "TOP")] = (100, 40)
            con = next(c for c in asesor.advise(s, champs, P, conf)["cands"] if c["cid"] == 54)["parts"]["meta"]
        finally:
            asesor.META["data"] = viejo
        self.assertGreater(sin, 0)
        self.assertLess(con, sin * 0.75)        # con 100 partidas cede más de una cuarta parte (≈ 39 %)
        self.assertGreater(con, sin * 0.4)      # pero no desaparece


class RivalElegidoAMano(unittest.TestCase):
    """Elegir a mano el rival de línea cambia también las puntuaciones, no solo la build."""
    def setUp(self):
        self.champs = core.load_champions()
        from cliente_falso import ClienteFalso, SELECCION
        import copy
        self.s = copy.deepcopy(SELECCION)
        self.s["theirTeam"][1]["championId"] = 23          # el rival de la línea de arriba es Yasuo (157); Tryndamere (23) va de jungla
        self.P = core.load_player_data(ClienteFalso(), {})
        self.conf = nucleo.load_conf()
        self.conf.pop("_opp", None)

    def cand(self, r, cid):
        return next(c for c in r["cands"] if c["cid"] == cid)

    def test_el_rival_elegido_cambia_la_puntuacion_y_se_puede_soltar(self):
        self.P["matchups"][(54, 23)] = [8, 8]               # con Malphite siempre has ganado a Tryndamere
        base = asesor.advise(self.s, self.champs, self.P, self.conf)
        self.assertEqual((base["lane_opp"], base["lane_opp_auto"]), (157, 157))
        self.assertNotIn("contra Tryndamere", " ".join(self.cand(base, 54)["why"]))
        self.conf["_opp"] = 23
        r = asesor.advise(self.s, self.champs, self.P, self.conf)
        self.assertEqual((r["lane_opp"], r["lane_opp_auto"]), (23, 157))     # el automático se conserva aparte
        self.assertIn("contra Tryndamere: 8/8", " ".join(self.cand(r, 54)["why"]))
        self.assertGreater(self.cand(r, 54)["score"], self.cand(base, 54)["score"])
        self.conf["_opp"] = 0                                                # «Auto»: vuelve a lo de antes
        self.assertEqual(self.cand(asesor.advise(self.s, self.champs, self.P, self.conf), 54)["score"], self.cand(base, 54)["score"])

    def test_un_rival_que_ya_no_esta_se_ignora(self):
        self.conf["_opp"] = 999
        self.assertEqual(asesor.advise(self.s, self.champs, self.P, self.conf)["lane_opp"], 157)

    def test_la_eleccion_no_se_guarda_en_la_configuracion(self):
        tmp, orig = tempfile.mkdtemp(), nucleo.CONF_FILE
        nucleo.CONF_FILE, nucleo.DATA_DIR = os.path.join(tmp, "config.json"), tmp
        try:
            self.conf["_opp"] = 23
            nucleo.save_conf(self.conf)
            self.assertNotIn("_opp", json.load(open(nucleo.CONF_FILE)))
        finally:
            nucleo.CONF_FILE, nucleo.DATA_DIR = orig, os.path.dirname(orig)


class ContratoDelCliente(unittest.TestCase):
    """El cliente falso cumple el contrato con el cliente real (`contratos.py`), y el contrato detecta lo que debe."""
    def test_el_cliente_falso_cumple_el_contrato(self):
        import contratos
        from cliente_falso import ClienteFalso, ARAM_SELECCION, SELECCION
        self.assertEqual(contratos.comprobar(contratos.CONTRATOS["/lol-champ-select/v1/session"], SELECCION), [])
        self.assertEqual(contratos.comprobar(contratos.CONTRATOS["/lol-champ-select/v1/session"], ARAM_SELECCION), [])
        for modo in ("sr", "aram", "arena"):
            c = ClienteFalso(modo=modo, pl=(10, 30))
            for paso in range(len(c.guion)):
                c.paso = paso
                for ruta in ("/lol-gameflow/v1/gameflow-phase", "/lol-gameflow/v1/session", "/lol-champ-select/v1/session", "/lol-summoner/v1/current-summoner",
                             "/lol-match-history/v1/products/lol/current-summoner/matches", "/lol-champion-mastery/v1/local-player/champion-mastery",
                             "/lol-champions/v1/owned-champions-minimal", "/lol-ranked/v1/current-ranked-stats"):
                    datos = c.get(ruta)
                    if datos is not None:
                        self.assertEqual(contratos.comprobar_ruta(ruta, datos), [], f"{modo} paso {paso} {ruta}")

    def test_detecta_un_campo_que_falta_o_cambia_de_tipo(self):
        import contratos, copy
        from cliente_falso import SELECCION
        s = copy.deepcopy(SELECCION)
        del s["timer"]["phase"]
        s["myTeam"][1]["championId"] = "64"
        s["bans"]["myTeamBans"] = [238, "x"]
        malos = contratos.comprobar_ruta("/lol-champ-select/v1/session", s)
        self.assertEqual(sorted(malos), ["$.bans.myTeamBans[1]: se esperaba int y llegó str", "$.myTeam[1].championId: se esperaba int y llegó str", "$.timer.phase: falta"])

    def test_opcionales_y_comodin(self):
        import contratos
        esq = {"a?": int, "b": {"*": {"x": int}}}
        self.assertEqual(contratos.comprobar(esq, {"b": {"k": {"x": 1}, "j": {"x": 2}}}), [])
        self.assertEqual(contratos.comprobar(esq, {"a": None, "b": {}}), [])
        self.assertEqual(contratos.comprobar(esq, {"b": {"k": {"x": True}}}), ["$.b.k.x: se esperaba int y llegó bool"])
        self.assertEqual(contratos.comprobar_ruta("/lol-no-existe/v1/x", 5), [])


class TrazaDelBucle(unittest.TestCase):
    """Red para refactorizar `motor.Motor`: por escenario, lo que el bucle manda a la ventana (qué eventos y, de los sencillos, con qué datos) y lo que apunta en
    `diag.log` debe ser idéntico a lo guardado en `tests/fixtures/trazas/`. Si un cambio es a propósito: `LOLE_ACTUALIZAR_TRAZAS=1 python herramientas/tests_unitarios.py TrazaDelBucle`
    y revisar la diferencia con git."""
    setUp, tearDown, correr, leer = FlujoCompleto.setUp, FlujoCompleto.tearDown, FlujoCompleto.correr, FlujoCompleto.leer
    DIR = os.path.join(FIXTURES, "trazas")
    SENCILLOS = {"phase", "status", "idle", "link", "sonido", "analysis.load", "fetch_team", "fetch_roster"}   # de estos se guardan los argumentos; del resto, solo el nombre y su forma
    ESCENARIOS = {"grieta": {}, "aram": {"modo": "aram"}, "arena": {"modo": "arena"}, "caida_del_cliente": {"caidas": (3,)}, "remake": {"remake": True}, "rango": {"pl": (10, 33)}}

    @staticmethod
    def forma(x, nivel=0):
        if isinstance(x, dict):
            return {k: TrazaDelBucle.forma(v, nivel + 1) for k, v in sorted(x.items())} if nivel < 1 else f"dict({len(x)})"
        if isinstance(x, (list, tuple)):
            return f"{type(x).__name__}({len(x)})"
        if isinstance(x, float):
            return "float"
        return x if isinstance(x, (str, int, bool)) or x is None else type(x).__name__

    def traza(self, ev):
        out = []
        for e in ev:
            if e[0] in self.SENCILLOS:
                out.append([e[0]] + [self.forma(a) for a in e[1:]])
            else:
                out.append([e[0], [type(a).__name__ for a in e[1:]]])
        return out

    def test_trazas_iguales_a_las_guardadas(self):
        """Corre en un intérprete aparte: otras pruebas dejan hilos y parches vivos que ensuciarían la traza."""
        if os.environ.get("LOLE_TRAZA_AISLADA") == "1":
            return self.comparar()
        import subprocess
        r = subprocess.run([sys.executable, os.path.join(ROOT, "herramientas", "tests_unitarios.py"), "TrazaDelBucle.test_trazas_iguales_a_las_guardadas"],
                           cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", env={**os.environ, "LOLE_TRAZA_AISLADA": "1", "PYTHONIOENCODING": "utf-8"})
        self.assertEqual(r.returncode, 0, (r.stdout + r.stderr)[-3000:])

    def comparar(self):
        import re
        from cliente_falso import ClienteFalso
        actualizar = os.environ.get("LOLE_ACTUALIZAR_TRAZAS") == "1"
        for i, (nombre, kw) in enumerate(self.ESCENARIOS.items()):
            if i:   # cada escenario parte de una carpeta y unos parches limpios
                self.tearDown()
                self.setUp()
            with self.subTest(escenario=nombre):
                with mock.patch("backfill.start", return_value=False):   # el análisis de fondo corre en otro hilo: no es determinista y tiene sus propias pruebas
                    ev = self.correr(ClienteFalso(**kw))
                diag = [re.sub(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d  ", "", l) for l in self.leer("diag.log").splitlines()]
                diag = [re.sub(r"\d+(\.\d+)? ?s", "N s", l) for l in diag]
                actual = {"eventos": self.traza(ev), "diag": diag}
                ruta = os.path.join(self.DIR, nombre + ".json")
                if actualizar:
                    os.makedirs(self.DIR, exist_ok=True)
                    with open(ruta, "w", encoding="utf-8", newline="\n") as f:
                        json.dump(actual, f, ensure_ascii=False, indent=1)
                        f.write("\n")
                    continue
                with open(ruta, encoding="utf-8") as f:
                    esperado = json.load(f)
                self.assertEqual(actual["diag"], esperado["diag"], f"{nombre}: diag.log distinto")
                self.assertEqual(actual["eventos"], esperado["eventos"], f"{nombre}: eventos a la ventana distintos")


class EscrituraAlCliente(unittest.TestCase):
    """Las reglas del usuario, en un solo sitio (`cliente_lcu.escribir`): LOL-E nunca borra (ni páginas de runas), nunca juega por el usuario y la demostración no escribe."""
    class Falso:
        base, auth = "https://127.0.0.1:1", "x"

    def con_urlopen(self, resp=b"{}"):
        from unittest import mock
        r = mock.MagicMock()
        r.__enter__.return_value.read.return_value = resp
        return mock.patch("urllib.request.urlopen", return_value=r)

    def test_lo_permitido_llega_al_cliente(self):
        for metodo, ruta in (("PUT", "/lol-item-sets/v1/item-sets/123/sets"), ("PUT", "/lol-perks/v1/pages/77"), ("POST", "/lol-perks/v1/pages"),
                             ("PUT", "/lol-perks/v1/currentpage"), ("PATCH", "/lol-champ-select/v1/session/my-selection")):
            with self.con_urlopen() as u:
                cuerpo = {"spell1Id": 4, "spell2Id": 14} if metodo == "PATCH" else {"a": 1}
                self.assertEqual(cliente_lcu.escribir(self.Falso(), metodo, ruta, cuerpo), {}, (metodo, ruta))
                self.assertEqual(u.call_args[0][0].get_method(), metodo)

    def test_en_la_seleccion_solo_se_cambian_hechizos_nunca_el_campeon(self):
        ruta = "/lol-champ-select/v1/session/my-selection"
        for cuerpo in ({"championId": 86}, {"spell1Id": 4, "championId": 86}, {"wardSkinId": 1}, None, [4, 14]):
            with self.con_urlopen() as u:
                with self.assertRaises(PermissionError, msg=cuerpo):
                    cliente_lcu.escribir(self.Falso(), "PATCH", ruta, cuerpo)
                u.assert_not_called()

    def test_si_no_se_pueden_leer_tus_conjuntos_de_objetos_no_se_escribe(self):
        import itemset
        from unittest import mock
        class Cliente:
            def get(self, path, *a, **k):
                return {"summonerId": 5} if "current-summoner" in path else None          # el cliente falla al dar la lista (500 transitorio)
        llamadas = []
        with mock.patch("cliente_lcu.find_client", lambda conf: (1, "x")), mock.patch("cliente_lcu.LCU", lambda *a: Cliente()), \
             mock.patch("itemset._call", lambda *a, **k: llamadas.append(a)):
            ok, msg = itemset.send({}, "u", "LOL-E · Garen", 86, [("Build", [3078])])
        self.assertFalse(ok)
        self.assertEqual(llamadas, [])                                                       # no se sustituye tu lista por solo este conjunto

    def test_nunca_se_borra_ni_se_juega_por_el_usuario(self):
        for metodo, ruta in (("DELETE", "/lol-perks/v1/pages/77"), ("DELETE", "/lol-item-sets/v1/item-sets/123/sets"), ("delete", "/lol-perks/v1/pages"),
                             ("POST", "/lol-matchmaking/v1/ready-check/accept"), ("POST", "/lol-champ-select/v1/session/actions/1/complete"),
                             ("PATCH", "/lol-champ-select/v1/session/actions/1"), ("PUT", "/lol-champ-select/v1/session/actions/1"),
                             ("POST", "/lol-lobby/v2/lobby/matchmaking/search"), ("PUT", "/lol-perks/v1/pages/77/../../x")):
            with self.con_urlopen() as u:
                with self.assertRaises(PermissionError, msg=(metodo, ruta)):
                    cliente_lcu.escribir(self.Falso(), metodo, ruta, {})
                u.assert_not_called()

    def test_la_demostracion_no_escribe(self):
        cliente_lcu.SOLO_LECTURA = True
        try:
            with self.con_urlopen() as u:
                with self.assertRaises(PermissionError):
                    cliente_lcu.escribir(self.Falso(), "PUT", "/lol-perks/v1/currentpage", 5)
                u.assert_not_called()
        finally:
            cliente_lcu.SOLO_LECTURA = False

    def test_nadie_mas_escribe_en_el_cliente(self):
        """Ningún módulo (salvo `cliente_lcu`) construye una petición con método propio contra el cliente, ni usa DELETE. `stats` envía a su propio servidor, y solo si el usuario lo aceptó."""
        import glob
        for f in glob.glob(os.path.join(ROOT, "*.py")):
            nombre = os.path.basename(f)
            with open(f, encoding="utf-8") as fh:
                t = fh.read()
            if nombre not in ("cliente_lcu.py", "stats.py"):
                self.assertNotIn("method=", t, f"{nombre} no debe hacer peticiones con método propio: usa cliente_lcu.escribir")
            self.assertNotIn('"DELETE"', t.replace('"WM_DELETE_WINDOW"', ""), f"{nombre}: LOL-E no borra nada del cliente")


class RachaDelPerfil(unittest.TestCase):
    def test_cuenta_las_derrotas_seguidas_de_verdad(self):
        import ui_inicio
        r = ui_inicio.racha_derrotas
        self.assertEqual(r([True, True, False, False, False]), "Racha: 3 derrotas seguidas (de tus últimas 5)")
        self.assertIn("4 derrotas", r([True, False, False, False, False]))                 # antes decía siempre 3
        self.assertIn("5+ derrotas", r([False] * 5))                                       # llenan las 5: «5 o más»
        self.assertEqual(r([False, False, True, False, False]), "")                        # dos seguidas: nada
        self.assertEqual(r(None), "")


class AvisoDePocoTiempo(unittest.TestCase):
    def test_suena_una_vez_por_turno_y_solo_en_el_tuyo(self):
        import types
        from unittest import mock
        import motor
        import lol_advisor as core
        m = motor.Motor.__new__(motor.Motor)
        m.sel, m.conf = types.SimpleNamespace(prisa=None), {}
        veces = []
        ses = lambda t, en_curso=True: {"localPlayerCellId": 0, "timer": {"phase": "BAN_PICK", "adjustedTimeLeftInPhase": t},
                                        "actions": [[{"actorCellId": 0, "type": "pick", "isInProgress": en_curso, "completed": False}]]}
        with mock.patch.object(motor.core, "play_phase", lambda c, f: veces.append(f)):
            m.aviso_prisa(ses(12000))                    # aún queda tiempo
            m.aviso_prisa(ses(4800))
            m.aviso_prisa(ses(3000))                     # ya sonó en este turno
            self.assertEqual(veces, ["hurry"])
            m.aviso_prisa(ses(3000, en_curso=False))     # no es tu turno
            m.aviso_prisa({"localPlayerCellId": 0, "timer": {}, "actions": []})
            self.assertEqual(veces, ["hurry"])
            m.sel.prisa = None                           # selección nueva
            m.aviso_prisa(ses(2000))
            self.assertEqual(veces, ["hurry", "hurry"])

    def test_apagado_de_fabrica(self):
        import sounds
        self.assertEqual(sounds.phase_cfg({}, "hurry")[0], sounds.NONE)
