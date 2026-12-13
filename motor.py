"""El motor: lee el cliente de LoL en un hilo y avisa a la pantalla (ventana o consola).

`Motor.vuelta()` es un paso del bucle y devuelve cuántos segundos descansar. El orden de cada vuelta:
órdenes de la ventana → conexión → sala → ¿hay selección? Si no: fase, cierre de la partida anterior, partida en curso y tareas de espera.

La red de seguridad para tocarlo son las trazas de `tests/fixtures/trazas/` (`TrazaDelBucle`): por escenario, lo que se manda a la ventana
y lo que se apunta en `diag.log` tiene que salir idéntico.
"""
import json
import threading
import time
import urllib.error
from dataclasses import dataclass, field

import analysis
import asesor
import augments
import backfill
import cliente_lcu
import history
import live
import matchups
import lol_advisor as core
import nucleo
import observador
import players
import readycheck
import reclog

_RED = (urllib.error.URLError, ConnectionError, OSError)   # el cliente no contesta: se trata en `Motor.correr`
EN_PARTIDA = ("InProgress", "GameStart", "Reconnect")


class _Later(Exception):
    """El cierre de la partida se deja para otra vuelta del bucle."""


@dataclass
class Conexion:
    lcu: object = None
    stale: set = field(default_factory=set)   # conexiones que no responden (archivo viejo o cliente arrancando)
    stale_until: float = 0.0
    net_fails: int = 0                        # fallos de red seguidos
    lost_at: float = 0.0                      # cuándo se perdió el cliente
    reannounce: bool = False                  # tras perder el cliente la ventana olvida la fase: hay que volver a decirla aunque sea la misma


@dataclass
class Jugador:
    P: dict = None
    puuid: str = ""
    party: set = field(default_factory=set)
    hist_tries: int = 0
    next_hist: float = 0.0


REINTENTO_CRUCES = 60   # segundos hasta volver a pedir unos cruces que no llegaron


@dataclass
class Seleccion:
    last: str = None                          # huella de la última lectura (None: no hay selección en pantalla)
    prev_turn: str = None
    prev_locked: bool = False
    mode: dict = None
    prisa: object = None   # (turno, fase) del que ya sonó el «te quedas sin tiempo»
    cruces_pedidos: dict = field(default_factory=dict)   # (rival, línea) -> cuándo se pidieron los cruces globales en esta selección (si falla, se reintenta al cabo de un rato)
    nosession: int = 0                        # lecturas seguidas sin sesión (un fallo puntual del cliente no cuenta como «selección terminada»)


@dataclass
class Ciclo:
    """La partida que hay que cerrar: desde la selección hasta que se analiza."""
    played: bool = False       # ¿ha empezado de verdad una partida desde la última selección? (si no, se esquivó o se canceló: no hay nada que cerrar)
    reload_pending: bool = False
    rank_before: dict = None
    rank_next: dict = None     # rango leído al encontrar la SIGUIENTE partida mientras la anterior seguía sin cerrar
    cur_gid: int = None
    end_tries: int = 0
    retry_at: float = 0.0      # cuándo volver a intentar el cierre (sin dormir el bucle: la siguiente cola se sigue viendo)
    analizada: str = ""        # partida cuyo análisis ya se ha enseñado y a la que solo le faltan los PL
    sel_seen: bool = False     # ¿se vio la selección de la partida en curso? (si no, LOL-E o el cliente se abrieron con la partida ya empezada)

    def olvidar(self):
        self.rank_before, self.cur_gid, self.end_tries, self.played, self.sel_seen, self.analizada = None, None, 0, False, False, ""


@dataclass
class Roster:
    next: float = 0.0
    gid: int = None
    found: dict = field(default_factory=dict)   # perfiles ya leídos de la partida
    n: int = 0                                  # cuántos jugadores dio la primera lectura
    tries: int = 0                              # relecturas si faltaba alguno


@dataclass
class EnVivo:
    next_probe: float = 0.0
    mayhem: bool = False
    last_aug: object = None


class Motor:
    def __init__(self, conf, champs, ui):
        self.conf, self.champs, self.ui = conf, champs, ui
        self.season = core.load_season(champs)
        self.cx, self.yo, self.sel, self.ciclo, self.roster, self.vivo = Conexion(), Jugador(), Seleccion(), Ciclo(), Roster(), EnVivo()
        self.last_flow, self.rc_prev = "_", None
        self.visto_sin = 0.0   # última vez que se miró la selección y no la había
        self.next_lobby, self.next_check, self.next_fill = 0.0, 0.0, 0.0   # sala, op.gg y repaso de partidas sin analizar
        self.next_meta = time.time() + 6 * 3600   # el meta y las tendencias se vuelven a mirar cada 6 h si la app sigue abierta, fuera de cola y de partida
        self.next_parche = 0.0
        self.force_opgg = False
        self._fallo_en_pie = False   # el pie enseña «Algo ha fallado…»: se retira en cuanto una vuelta sale bien
        self._last_log = {}   # firma de un fallo repetido -> cuándo se anotó por última vez (no se llena el registro con el mismo error cada 2 s)

    def avisar(self, que, *args):
        """Avisos que no todas las pantallas atienden (la consola solo pinta lo esencial)."""
        getattr(self.ui, que, lambda *a: None)(*args)

    # ---------- el bucle ----------

    def correr(self):
        self.ui.status("Abre el cliente de League of Legends…")
        while not self.ui.stopped():
            try:
                descanso = self.vuelta()
                if self._fallo_en_pie:   # la vuelta salió bien: el aviso de «algo ha fallado» ya no es verdad
                    self._fallo_en_pie = False
                    self.ui.status("")
                time.sleep(descanso)
            except KeyboardInterrupt:
                break
            except _RED as e:
                self.fallo_de_red(e)
            except Exception as e:   # un fallo puntual no debe tumbar el programa
                self.fallo_suelto(e)

    def vuelta(self):
        """Un paso: lee lo que haya y devuelve los segundos de descanso."""
        self.atender_ordenes()
        if self.cx.lcu is None and not self.conectar():
            return 3
        self.leer_sala()
        session = self.cx.lcu.get("/lol-champ-select/v1/session")
        self.cx.net_fails = 0
        session = asesor.sanitize_session(session) if session else session
        if session:
            self.sel.nosession = 0
            backfill.set_idle(False)
            return self.en_seleccion(session)
        return self.sin_seleccion()

    def atender_ordenes(self):
        """Lo que pide la ventana, y lo que llega de otros hilos (el meta)."""
        cx, yo, sel = self.cx, self.yo, self.sel
        cmd = self.ui.poll_cmd()
        if cmd == "recalc" and sel.last is not None:
            sel.last = "_force"   # fuerza recalcular con los ajustes nuevos
        elif cmd == "opgg":
            self.force_opgg = True
        elif cmd == "history" and cx.lcu is not None and yo.P is not None:
            yo.P = core.load_player_data(cx.lcu, self.season)   # vuelve a leer las partidas del cliente y las guarda
            self.avisar("history_updated")
        elif cmd == "meta":
            core.start_meta(self.conf, yo.P, self.ui, force=True)
        elif isinstance(cmd, tuple) and cmd[0] == "analysis" and cx.lcu is not None:
            try:
                self.avisar("analysis", str(cmd[1]), analysis.load(cx.lcu, cmd[1], yo.puuid, nucleo.CACHE))
            except _RED:
                self.avisar("analysis", str(cmd[1]), None)
            except Exception:
                nucleo.log_exc("Análisis de la partida")
                self.avisar("analysis", str(cmd[1]), None)
        if yo.P is not None:   # tu puuid se refresca tras cada lectura (si el cliente aún no lo daba al conectar, llega después)
            yo.puuid = (yo.P.get("profile") or {}).get("puuid") or yo.P.get("puuid") or yo.puuid
        if asesor.META.pop("dirty", False) and sel.last is not None:
            sel.last = "_force"   # llegó el meta: recalcular

    # ---------- conexión ----------

    def conectar(self):
        """Busca el cliente y carga tus datos. False: no está (o no contesta) y se reintenta."""
        cx, yo, conf, ui = self.cx, self.yo, self.conf, self.ui
        if time.time() >= cx.stale_until:
            cx.stale.clear()
        found = cliente_lcu.find_client(conf, cx.stale) if cx.stale else cliente_lcu.find_client(conf)
        if not found:
            return False
        probe = cliente_lcu.LCU(*found)
        try:
            probe.get("/riotclient/region-locale")   # un 404 vale; lo que no vale es que nadie escuche
        except _RED:
            if not cx.stale:
                nucleo.diag("El archivo de conexión del cliente no responde (arrancando o antiguo): se buscan otras vías")
            cx.stale.add(found)
            cx.stale_until = time.time() + 10
            return False
        cx.lcu = probe
        cx.net_fails = 0
        nucleo.diag("Cliente de LoL encontrado")
        backfill.reset()
        self.next_fill = time.time() + 30   # primero lo urgente (cuenta, historial, meta); el repaso de partidas viejas, después
        ui.status("Conectado. Cargando tus datos…")
        core.detect_account(cx.lcu, conf)
        self.season = core.load_season(self.champs, conf)
        ui.link(True)
        self.mirar_parche()
        again = bool(yo.P and yo.P.get("hist_ok") and yo.puuid and not self.ciclo.reload_pending and time.time() - cx.lost_at < 120
                     and (cx.lcu.get("/lol-summoner/v1/current-summoner") or {}).get("puuid") == yo.puuid)
        if again:   # un corte suelto (en plena selección, p. ej.): misma cuenta y ya cargada; releer el historial entero la dejaba sin consejos 10-20 s
            core.refresh_owned(cx.lcu, yo.P)
            nucleo.diag("Reconectado a la misma cuenta: se sigue con lo ya cargado")
        else:
            yo.P = core.load_player_data(cx.lcu, self.season)   # precarga (la primera vez descarga el historial)
        P = yo.P
        yo.puuid = (P.get("profile") or {}).get("puuid", "")
        nucleo.diag(f"Conectado: cuenta {(yo.puuid or P.get('puuid') or '?')[:8]}, historial {'leído' if P.get('hist_ok') else 'pendiente'}, "
                    f"{P.get('games', 0)} partidas de Grieta guardadas")
        ui.idle(asesor.player_info(P), "Conectado al cliente. Entra en una cola cuando quieras.")
        ui.status("" if P.get("hist_ok") else "Conectado. El historial aún no ha llegado; se vuelve a pedir solo.")   # «Cargando tus datos…» ya no es verdad
        self.avisar("history_updated")   # puede ser otra cuenta: el historial en pantalla se relee
        core.start_meta(conf, P, ui)
        return True

    def mirar_parche(self):
        """El parche del juego instalado manda sobre el último que Riot haya publicado."""
        try:
            v = self.cx.lcu.get("/lol-patch/v1/game-version")
        except Exception:
            return
        if isinstance(v, str) and core.ajustar_parche(v, self.champs):
            nucleo.diag(f"Parche del juego: {nucleo.PARCHE_CLIENTE} (último publicado: {nucleo.parche_publicado()})")
            self.avisar("parche_juego")

    def leer_sala(self):
        """Quién va contigo en la sala (dúo o grupo). Con la partida en marcha no hay sala que mirar (y lo ya leído se conserva): una petición menos cada 3 s al cliente mientras juegas."""
        if self.last_flow in EN_PARTIDA:
            return
        if time.time() >= self.next_lobby:
            self.next_lobby = time.time() + 3
            pp = players.lobby_party(self.cx.lcu, self.yo.puuid)
            if pp is not None:
                self.yo.party = pp

    def fallo_de_red(self, e):
        cx, sel = self.cx, self.sel
        if not isinstance(e, (urllib.error.URLError, ConnectionError, TimeoutError)) and (isinstance(e, PermissionError) or getattr(e, "errno", None) == 28):
            # un fallo de disco local (permisos, disco lleno) no es «cliente cerrado»: no se reinicia la selección ni se tira el enlace con el cliente
            if time.time() - self._last_log.get("disco", 0) > 60:
                self._last_log["disco"] = time.time()
                nucleo.log_exc("Bucle principal (disco local)")
                self.ui.status("No se puede escribir en la carpeta de datos de LOL-E (permisos o disco lleno). Se reintenta.")
            time.sleep(2)
            return
        cx.net_fails += 1
        if cx.lcu is not None and self.last_flow in ("ChampSelect", "GameStart", "InProgress", "Reconnect") and cx.net_fails < 3:   # en plena partida (o al bloquear, que el cliente va justo) un tropiezo no es «cliente cerrado»: reiniciaría la selección y reenviaría runas
            time.sleep(2)
            return
        backfill.set_idle(False)
        if cx.lcu is not None:
            nucleo.diag("Cliente de LoL perdido (cerrado o reiniciando)")
            cx.lost_at = time.time()
            cx.reannounce = True
        cx.lcu = None   # el cliente se cerró o reinició
        if sel.last is not None:   # a mitad de selección: al volver se trata como selección nueva (puede ser otra), con el sonido de turno una vez más como mucho
            sel.last = sel.prev_turn = sel.mode = None
            sel.prev_locked = False
            sel.cruces_pedidos.clear()
            sel.prisa = None
            self.ciclo.sel_seen = False   # si al volver la partida ya empezó, se cierra y analiza igual
        self.ui.link(False)
        self.ui.status("No encuentro el cliente de LoL. Ábrelo (el cliente, no solo el juego). Si va como administrador, abre LOL-E igual; si está en otra carpeta, indícala en Ajustes. Reintentando…")
        time.sleep(3)

    def fallo_suelto(self, e):
        firma = f"{type(e).__name__}:{e}"[:120]
        if time.time() - self._last_log.get(firma, 0) > 60:   # el mismo fallo que se repite cada 2 s no llena el registro
            self._last_log[firma] = time.time()
            nucleo.log_exc("Bucle principal")
            nucleo.diag(f"Fallo en el bucle: {type(e).__name__} {e}")
        self.ui.status(f"Algo ha fallado al leer el cliente ({type(e).__name__}); se reintenta. El detalle está en Ajustes › «Abrir el registro de errores».")
        self._fallo_en_pie = True
        time.sleep(2)

    # ---------- selección de campeón ----------

    def en_seleccion(self, session):
        cx, yo, sel, ciclo, conf, ui = self.cx, self.yo, self.sel, self.ciclo, self.conf, self.ui
        if self.last_flow != "ChampSelect" or cx.reannounce:   # con selección en curso no se lee la fase del cliente: se anota aquí (antes la ventana se quedaba en «Partida encontrada» toda la selección)
            nucleo.diag(f"Fase: {self.last_flow} -> ChampSelect")
            self.last_flow, self.rc_prev = "ChampSelect", None
            cx.reannounce = False
            self.avisar("phase", "ChampSelect")
        self.aviso_prisa(session)   # antes de la salida por «sin cambios»: el reloj corre aunque nada cambie
        key = json.dumps([session["myTeam"], session["theirTeam"], session["bans"],
                          session["timer"]["phase"], session.get("actions")], sort_keys=True)
        if key == sel.last:
            return conf["poll_seconds"]
        nueva = sel.last is None
        t0 = time.time()
        if nueva:
            ciclo.sel_seen = True
            if not ciclo.reload_pending:
                ciclo.played = False   # selección nueva (si aún se espera cerrar la partida anterior, esa sigue contando)
            ahora = (cx.lcu.get("/lol-summoner/v1/current-summoner") or {}).get("puuid") if yo.puuid else None
            if ahora and ahora != yo.puuid:   # cerraste sesión y entraste con otra cuenta sin cerrar el cliente: no se siguen usando los datos de la anterior
                nucleo.diag("Cambio de cuenta con el cliente abierto: se recargan los datos")
                core.detect_account(cx.lcu, conf)
                self.season = core.load_season(self.champs, conf)
                yo.P = core.load_player_data(cx.lcu, self.season)
                yo.puuid = (yo.P.get("profile") or {}).get("puuid", "") or ahora
                ui.idle(asesor.player_info(yo.P), "")
                self.avisar("history_updated")
            elif yo.P and yo.P.get("hist_ok") and yo.P.get("owned"):
                core.refresh_owned(cx.lcu, yo.P)   # rápido; el historial ya está (releerlo tardaba 12-24 s y se perdía la fase de bans)
            else:
                yo.P = core.load_player_data(cx.lcu, self.season)
            sel.mode = asesor.detect_mode(cx.lcu)   # la Grieta, ARAM u otro modo: cambia lo que tiene sentido mostrar
            nucleo.diag(f"Selección de campeón: cola {sel.mode['id']}, tipo {sel.mode['kind']}")
            core.note_queue(sel.mode["id"])
            if sel.mode["kind"] == "sr":
                threading.Thread(target=players.fetch_team, args=(cx.lcu, session, ui.players, tuple(yo.party)), daemon=True).start()
        sel.last = key
        nucleo.write_json(nucleo.ruta("last_session.json"), nucleo.scrub(session))   # para depurar, sin nombres ni identificadores de nadie
        r = asesor.advise(session, self.champs, yo.P, conf, sel.mode)
        r["party"] = list(yo.party)
        self.pedir_cruce(r)
        ui.show(session, r)
        if nueva:   # para saber dónde se van los segundos en blanco que se han visto al empezar: leer tarde, preparar o pintar (esto último lo anota la ventana)
            antes = f", {t0 - self.visto_sin:.1f} s desde la lectura anterior sin selección" if self.visto_sin else ""
            nucleo.diag(f"Selección lista para pintar: {time.time() - t0:.1f} s preparando los datos{antes}")
        if r["turn"] and r["turn"] != sel.prev_turn:
            core.play_phase(conf, "ban" if r["turn"] == "ban" else "pick")
        if r.get("mine_locked") and not sel.prev_locked:
            core.play_phase(conf, "locked")
            try:
                reclog.add(nucleo.CACHE, r)   # para saber más adelante si seguir la recomendación te sale mejor (solo local)
            except Exception:
                nucleo.log_exc("Registro de selecciones")
        sel.prev_turn, sel.prev_locked = r["turn"], bool(r.get("mine_locked"))
        return conf["poll_seconds"]

    PRISA_MS = 5000   # a cuántos milisegundos del final de tu turno suena el aviso (si lo has activado)

    def aviso_prisa(self, session):
        """Una sola vez por turno tuyo de banear o elegir: cuando quedan 5 s y aún no has actuado. Apagado de fábrica (ver `sounds.DEFAULTS`)."""
        try:
            turno = asesor.my_turn(session)
            tiempo = (session.get("timer") or {}).get("adjustedTimeLeftInPhase")
            if not turno or not isinstance(tiempo, (int, float)) or not 0 < tiempo <= self.PRISA_MS:
                return
            marca = (turno, session["timer"].get("phase"))
            if self.sel.prisa != marca:
                self.sel.prisa = marca
                core.play_phase(self.conf, "hurry")
        except Exception:
            nucleo.soft_fail("Aviso de poco tiempo")

    def pedir_cruce(self, r):
        """Con el rival de tu línea conocido y sus cruces aún sin bajar (Lolalytics), los pide en segundo plano; al llegar se recalcula la recomendación."""
        ahora, hilos = time.time(), []
        for w in r.get("vs_espera") or []:   # el rival de tu línea y los que podrían serlo: uno por cada cruce que falta
            if ahora - self.sel.cruces_pedidos.get(w, 0) < REINTENTO_CRUCES or w[0] not in self.champs or w[1] not in matchups.LANES:
                continue
            self.sel.cruces_pedidos[w] = ahora
            opp, role = w

            def bajar(opp=opp, role=role):
                try:
                    matchups.load(nucleo.CACHE, self.champs[opp], matchups.LANES[role])
                    asesor.META["dirty"] = True   # el mismo aviso que el meta nuevo: el bucle recalcula la selección
                except RuntimeError as e:   # lo esperable (Lolalytics sin respuesta o sin datos de ese cruce): una línea en el diagnóstico, no una traza en el registro de errores
                    nucleo.diag(f"Cruces del rival de línea: {e}")
                except Exception:
                    nucleo.soft_fail("Cruces del rival de línea")   # se volverá a pedir al cabo de REINTENTO_CRUCES s, en la siguiente lectura en que cambie la selección
            t = threading.Thread(target=bajar, daemon=True)
            t.start()
            hilos.append(t)
        return hilos or None

    # ---------- sin selección: cola, partida y lo que queda después ----------

    def sin_seleccion(self):
        self.visto_sin = time.time()
        sel, ciclo = self.sel, self.ciclo
        sel.nosession += 1
        if sel.last is not None and sel.nosession < 2:   # un fallo puntual del cliente (5xx) no es «selección terminada»: se confirma con una segunda lectura
            return self.conf["poll_seconds"]
        flow = self.leer_fase()
        in_game = flow in EN_PARTIDA   # con la partida en marcha no se toca nada: el PC es del juego
        backfill.set_idle(flow in ("None", "Lobby") and not ciclo.reload_pending)
        if in_game:
            ciclo.played, ciclo.retry_at = True, 0.0
        self.revisar_ventana_de_aceptar(flow)
        self.anunciar_fase(flow)
        if sel.last is not None:
            sel.last = sel.prev_turn = sel.mode = None
            sel.prev_locked = False
            sel.cruces_pedidos.clear()
            sel.prisa = None
            ciclo.reload_pending = True
            nucleo.diag("Selección terminada" + (": empieza la partida" if in_game else ""))
            self.ui.idle(asesor.player_info(self.yo.P), "Partida en curso. LOL-E espera a que acabe." if in_game else "Selección terminada. Esperando la siguiente…")
        if ciclo.reload_pending and not in_game and flow != "ChampSelect" and not ciclo.played:
            # la selección acabó y NO empezó ninguna partida (esquivada o cancelada). Antes se daba por terminada la partida ANTERIOR:
            # «Partida terminada», se reanalizaba y, si el rango no se había movido, se esperaba hasta 8 veces y se guardaba «0 PL» para ella
            ciclo.reload_pending = ciclo.sel_seen = False
            nucleo.diag("La selección acabó sin empezar partida (esquivada o cancelada): no se analiza nada")
        if ciclo.reload_pending and not in_game and flow != "ChampSelect" and ciclo.played and time.time() >= ciclo.retry_at:
            self.cerrar_partida()
        if in_game:
            self.en_partida()
            return 5
        self.tareas_de_espera(flow)
        return 1 if flow in ("Matchmaking", "ReadyCheck") else 2   # en cola y al aceptar, más rápido: una cola relámpago no se escapa

    def leer_fase(self):
        try:
            flow = self.cx.lcu.get("/lol-gameflow/v1/gameflow-phase")
        except _RED:
            raise
        except Exception:
            flow = None
        if flow is None:   # sin respuesta válida (el cliente real siempre contesta un texto, «None» incluido): la fase no se conoce, se conserva la anterior
            flow = self.last_flow if self.last_flow not in ("_", "ChampSelect") else "None"
        return flow

    def revisar_ventana_de_aceptar(self, flow):
        """Otra ventana de aceptar sin pasar por la cola (alguien no aceptó y el cliente encontró otra enseguida): vuelve a sonar."""
        if flow != "ReadyCheck":
            self.rc_prev = None
            return
        rc = readycheck.read(self.cx.lcu)
        if flow == self.last_flow and readycheck.new_round(self.rc_prev, rc):
            core.play_phase(self.conf, "found")
            nucleo.diag("Otra partida encontrada (la anterior no la aceptaron todos)")
        self.rc_prev = rc

    def anunciar_fase(self, flow):
        cx, ciclo = self.cx, self.ciclo
        if flow == self.last_flow:
            if cx.reannounce:
                cx.reannounce = False
                self.avisar("phase", flow)
            return
        if self.last_flow != "_":   # sonidos por fase (no al conectar con el cliente a medias)
            if flow == "ReadyCheck":
                core.play_phase(self.conf, "found")
            elif flow in ("GameStart", "InProgress") and self.last_flow not in EN_PARTIDA:
                core.play_phase(self.conf, "start")
        nucleo.diag(f"Fase: {self.last_flow} -> {flow}")
        if flow in ("PreEndOfGame", "EndOfGame"):
            observador.sonda_fin(self.cx.lcu)   # no hace nada salvo con LOLE_OBSERVAR=1
        self.last_flow = flow
        if flow in ("ReadyCheck", "ChampSelect", "GameStart", "InProgress") and (flow == "ReadyCheck" or not (ciclo.rank_before and any(ciclo.rank_before.values()))) \
                and not (ciclo.reload_pending and ciclo.rank_before):
            # el rango de ANTES de la partida, leído ahora y no del último volcado (que puede estar vacío o ser viejo); si el cliente aún no lo da
            # al encontrar partida, se reintenta en cada fase hasta que empiece
            snap_rank = core.rank_snapshot(cx.lcu)
            if snap_rank:
                ciclo.rank_before = snap_rank
                nucleo.diag("Rango antes de la partida: " + ", ".join(f"{k} {v['tier']} {v['div']} {v['lp']} PL" for k, v in snap_rank.items() if v))
        if flow == "ReadyCheck" and ciclo.reload_pending:   # (también si aún no se había empezado a esperar el cierre: sin esto la partida seguida medía desde un rango viejo)
            ciclo.rank_next = core.rank_snapshot(cx.lcu)
        self.avisar("phase", flow)
        cx.reannounce = False

    # ---------- cierre de la partida ----------

    def cerrar_partida(self):
        """Análisis y PL de la partida que acaba de terminar. El análisis se enseña en cuanto el cliente lista la partida; los PL, que tardan
        más en moverse, se apuntan en otra vuelta y se repinta donde salen. Si el cliente aún no la lista, también se vuelve a intentar."""
        cx, yo, ciclo, ui = self.cx, self.yo, self.ciclo, self.ui
        ciclo.reload_pending = False
        if ciclo.rank_before is None:
            ciclo.rank_before = {k: (yo.P.get("profile") or {}).get(k) for k in ("solo", "flex", "prem")}
        try:
            g = (cx.lcu.get("/lol-match-history/v1/products/lol/current-summoner/matches?begIndex=0&endIndex=1") or {})["games"]["games"][0]
            missing = bool(ciclo.cur_gid and str(g["gameId"]) != str(ciclo.cur_gid))
            if missing and ciclo.end_tries < 15:   # el historial de Arena tardó más de un minuto en listar la partida (03/12): dos minutos de margen
                # el cliente aún no lista la partida recién terminada: sin esto se analizaba la anterior
                if not ciclo.end_tries:
                    ui.idle(asesor.player_info(yo.P), "Partida terminada. Esperando a que el cliente la registre…")
                self._reintentar_cierre()
            gid = str(g["gameId"])
            a_la_vista = gid == ciclo.analizada   # su análisis ya se enseñó: esta vuelta es solo por los PL
            if a_la_vista:
                core.refrescar_rango(cx.lcu, yo.P)   # sin releer el historial entero, que tarda
            else:
                yo.P = core.load_player_data(cx.lcu, self.season)   # actualiza con la partida que acaba de pasar
                ui.idle(asesor.player_info(yo.P), "Partida terminada. Historial actualizado. Esperando la siguiente…")
                self.avisar("history_updated")
            if missing:
                nucleo.diag(f"La partida {ciclo.cur_gid} no aparece en el historial tras {ciclo.end_tries} esperas (modo sin historial o cliente lento): no se analiza ninguna")
                ciclo.olvidar()
                return
            if history.is_practice(g):
                nucleo.diag(f"Partida de práctica ({g['gameId']}): no se analiza")
                ciclo.olvidar()
                return
            faltan_pl = self.apuntar_pl(g)
            if not a_la_vista:
                nucleo.diag(f"Partida terminada: {g['gameId']} (cola {g.get('queueId')}), esperas {ciclo.end_tries}")
                result = analysis.load(cx.lcu, g["gameId"], yo.puuid, nucleo.CACHE)   # antes de dar la partida por cerrada: un corte aquí la retoma entera
                if not result:   # un fallo puntual del cliente (5xx, corte) dejaba la partida sin resumen para siempre (el relleno posterior no avisa a la ventana): una segunda vez
                    nucleo.diag(f"Sin análisis de la partida {g['gameId']} a la primera: se reintenta una vez")
                    time.sleep(3)
                    result = analysis.load(cx.lcu, g["gameId"], yo.puuid, nucleo.CACHE)
                ciclo.analizada = gid if result else ""
                self.avisar("analysis", gid, result)
            if faltan_pl:
                self._reintentar_cierre()
            ciclo.olvidar()
            if a_la_vista:
                ui.idle(asesor.player_info(yo.P), "Partida terminada. Historial actualizado. Esperando la siguiente…")
                self.avisar("pl", gid)
        except _Later:
            pass   # el bucle sigue: cola, partida encontrada y selección se atienden igual mientras tanto
        except _RED:
            ciclo.reload_pending = True   # el cliente se cayó a medias: al volver se retoma el cierre de esta partida
            raise
        except Exception:
            nucleo.log_exc("Análisis al terminar la partida")

    def _reintentar_cierre(self):
        ciclo = self.ciclo
        ciclo.end_tries += 1
        ciclo.reload_pending, ciclo.retry_at = True, time.time() + 8
        raise _Later

    def apuntar_pl(self, g):
        """Cuántos PL ha dado o quitado la partida (solo en las colas con rango). True si el rango aún no se ha movido y hay que volver a mirarlo."""
        yo, ciclo = self.yo, self.ciclo
        qkey = {420: "solo", 440: "flex", 710: "prem"}.get(g.get("queueId"))
        if qkey and not (ciclo.rank_before or {}).get(qkey):
            nucleo.diag(f"Sin el rango de antes de la partida ({qkey}): no se puede calcular la variación de PL")
        remake = history.is_remake(g, yo.puuid)
        if remake:
            nucleo.diag(f"Partida anulada por remake: {g['gameId']}. Los PL no se mueven: no se espera ni se guarda ninguna variación")
        if not (qkey and ciclo.rank_before and ciclo.rank_before.get(qkey) and not remake):
            return False
        dl = analysis.lp_delta(ciclo.rank_before[qkey], (yo.P.get("profile") or {}).get(qkey))
        if dl and dl["d"] == 0 and ciclo.end_tries < 15:   # el rango tarda en actualizarse (el servidor de Riot llegó a ir más de un minuto retrasado: 09/12/2026)
            return True
        if dl and dl["d"] == 0 and dl["n"] != 1:   # tras ganar o perder en ranked casi nunca son 0 PL: lo normal es que el rango no se haya movido aún, y un 0 guardado se enseñaría como «+0 PL»
            nucleo.diag(f"Variación de PL ({qkey}): el rango no se ha movido tras {ciclo.end_tries} esperas (Riot va retrasado): no se guarda un 0 (partidas contadas: {dl['n']})")
            return False
        if dl and dl["d"] == 0:   # el cliente ya contó esta partida (una más) y los PL siguen igual tras esperar: un 0 de verdad (p. ej. pérdida mitigada)
            nucleo.diag(f"Variación de PL ({qkey}): 0 PL con la partida ya contada tras {ciclo.end_tries} esperas: se guarda como 0 real")
        elif dl and dl.get("n", 1) not in (0, 1):   # el rango de antes es de otra partida (cola seguida con Riot retrasado) o de otra temporada: la cifra mezclaría varias
            nucleo.diag(f"Variación de PL ({qkey}): {dl['d']:+d} PL pero el cliente contó {dl['n']} partidas desde la foto de antes: no se guarda (mezcla varias)")
            return False
        if dl:
            analysis.save_lp(nucleo.CACHE, g["gameId"], dl)
            nucleo.diag(f"Variación de PL ({qkey}): {dl['d']:+d} PL, ahora {dl['tier']} {dl['now']} PL" + (f" ({dl['move']})" if dl["move"] else ""))
        else:
            nucleo.diag(f"Variación de PL ({qkey}): no se pudo calcular (antes {ciclo.rank_before.get(qkey)}, después {(yo.P.get('profile') or {}).get(qkey)})")
        return False

    # ---------- partida en curso ----------

    def en_partida(self):
        if time.time() >= self.roster.next:
            self.leer_jugadores()
        self.leer_en_vivo()
        self.seguir_partida()

    def leer_jugadores(self):
        """Pantalla de carga: quién juega la partida (los 10), con su rango y su forma; se lee una vez por partida."""
        cx, yo, ro = self.cx, self.yo, self.roster
        ro.next = time.time() + 3
        try:
            gfr = cx.lcu.get("/lol-gameflow/v1/session") or {}
            gid_r = (gfr.get("gameData") or {}).get("gameId")
            again = bool(gid_r and gid_r == ro.gid and ro.n < 10 and ro.tries < 10)   # el cliente dio 8 o 9 de 10 (visto en partidas reales): se relee unos segundos por si faltaban por llegar
            ros = players.game_roster(gfr, yo.puuid) if gid_r and (gid_r != ro.gid or again) else None
            if again:
                ro.tries += 1
                if not ros or len(ros) <= ro.n:
                    ros = None
                else:
                    nucleo.diag(f"Jugadores de la partida {gid_r}: ahora {len(ros)} leídos (antes {ro.n})")
            if gid_r and gid_r != ro.gid and not ros:
                nucleo.diag(f"Jugadores de la partida {gid_r}: aún sin datos del cliente o sin saber cuál es tu equipo (cuenta {'conocida' if yo.puuid else 'DESCONOCIDA'})")
            if ros:
                if gid_r != ro.gid:
                    ro.found, ro.tries = {}, 0
                ro.gid, ro.n = gid_r, len(ros)
                nucleo.diag(f"Jugadores de la partida {gid_r}: {len(ros)} leídos, {sum(1 for x in ros if not x['puuid'])} con perfil oculto, "
                            f"{sum(1 for x in ros if not x['cid'])} sin campeón, {sum(1 for x in ros if not x['role'])} sin línea")
                self.avisar("roster", ros)
                found = ro.found   # el hilo rellena el de ESTA partida, aunque luego empiece otra

                def llegan(d):
                    found.update(d)
                    self.avisar("roster_players", d)
                threading.Thread(target=players.fetch_roster, args=(cx.lcu, ros, llegan, getattr(self.ui, "roster_progress", None), dict(found)), daemon=True).start()
        except _RED:
            raise
        except Exception:
            nucleo.log_exc("Jugadores de la partida")

    def leer_en_vivo(self):
        """API de partida en vivo del juego: marcador, objetos y estado de los 10 jugadores (y, en Mayhem, tus mejoras)."""
        vivo, conf = self.vivo, self.conf
        try:
            if time.time() < vivo.next_probe:
                return
            live_on = conf.get("live_enabled", True)
            snap = augments.fetch_live() if (live_on or vivo.mayhem) else None
            vivo.next_probe = time.time() + ((10 if live_on else 20) if snap else 3)   # sin respuesta (pantalla de carga) se reintenta pronto
            if not snap:
                return
            if live_on:
                summary = live.summarize(snap, self.champs, getattr(getattr(self.ui, "kit", None), "items", None))
                if summary:
                    self.avisar("live", summary)
            if vivo.mayhem:   # se guarda lo que traiga para poder mejorarlo
                got = augments.live_probe(conf, snap)
                if got:
                    flat = augments.flat_live([v for _, v in got])
                    if flat != vivo.last_aug:   # solo si cambió: cada aviso repinta la pestaña entera
                        vivo.last_aug = flat
                        self.avisar("live_augments", flat)
        except Exception:
            nucleo.soft_fail("Leer los datos de la partida en vivo")

    def seguir_partida(self):
        """El id de la partida en curso: luego se espera a que el cliente la liste en el historial."""
        ciclo = self.ciclo
        try:
            gfs = (self.cx.lcu.get("/lol-gameflow/v1/session") or {}).get("gameData", {})
            new_gid = gfs.get("gameId")
            if new_gid and new_gid != ciclo.cur_gid and not ciclo.sel_seen and not ciclo.reload_pending and not gfs.get("isCustomGame") \
                    and not str((gfs.get("queue") or {}).get("gameMode") or "").upper().startswith("TFT"):
                ciclo.reload_pending, ciclo.end_tries = True, 5   # partida ya empezada al abrir LOL-E o al volver el cliente: se cierra y analiza igual (con pocas esperas)
                nucleo.diag(f"Partida {new_gid} en marcha sin haber visto su selección: se analizará al terminar")
            if new_gid and ciclo.cur_gid and new_gid != ciclo.cur_gid and ciclo.reload_pending:
                # empieza otra sin haber podido cerrar la anterior: su análisis lo hará el repaso en segundo plano, y los PL de esta
                # se miden desde el rango leído al encontrarla (con el de antes de la anterior saldría la suma de las dos)
                nucleo.diag(f"La partida {ciclo.cur_gid} queda sin cerrar: ha empezado la {new_gid}")
                ciclo.rank_before, ciclo.rank_next, ciclo.end_tries = ciclo.rank_next or {}, None, 0
            ciclo.cur_gid = new_gid or ciclo.cur_gid
            self.vivo.mayhem = (gfs.get("queue") or {}).get("id") in augments.MAYHEM_QUEUES
        except _RED:
            raise
        except Exception:
            nucleo.soft_fail("Leer la partida en curso")

    # ---------- lo que se hace esperando (nunca con la partida en marcha) ----------

    def tareas_de_espera(self, flow):
        cx, yo, conf, ui = self.cx, self.yo, self.conf, self.ui
        libre = flow in ("None", "Lobby")
        if yo.P.get("hist_ok") and yo.puuid and libre and not self.ciclo.reload_pending and time.time() >= self.next_fill:
            self.next_fill = time.time() + 300
            backfill.start(cx.lcu, yo.puuid, nucleo.CACHE, nucleo.diag, lambda _n: self.avisar("history_updated"))
        if libre and time.time() >= self.next_parche and core.faltan_datos_del_parche():   # tu juego va por delante de los datos publicados: se mira de nuevo
            self.next_parche = time.time() + 1800
            self.mirar_parche()
        if libre and time.time() >= self.next_meta:
            self.next_meta = time.time() + 6 * 3600
            core.start_meta(conf, yo.P, ui)
        if (not yo.P.get("hist_ok") or not yo.puuid or not yo.P.get("owned")) and time.time() >= yo.next_hist:
            # el historial, tu cuenta o tus campeones no llegaron (cliente aún iniciando sesión): reintentar; cada 30 s los primeros 6 minutos y luego cada 2 (una petición barata:
            # quien tarda en iniciar sesión, o se va a por un café con el cliente abierto, no se queda sin perfil hasta que empiece una selección)
            yo.next_hist, yo.hist_tries = time.time() + (30 if yo.hist_tries < 12 else 120), yo.hist_tries + 1
            if not conf.get("opgg_name"):
                core.detect_account(cx.lcu, conf)
                self.season = core.load_season(self.champs, conf)
            yo.P = core.load_player_data(cx.lcu, self.season)
            if yo.P.get("hist_ok") and yo.P.get("owned"):
                yo.hist_tries = 0
                ui.idle(asesor.player_info(yo.P), "Historial cargado.")
                self.avisar("history_updated")
        if time.time() >= self.next_check or self.force_opgg:   # fuera de selección: toca revisar op.gg
            self.next_check = time.time() + 300
            new = core.maybe_update_opgg(conf, self.champs, yo.P, self.force_opgg)
            self.force_opgg = False
            if core.OPGG_MSG:
                ui.status(core.OPGG_MSG)
            if new:
                self.season = new
                yo.P = core.load_player_data(cx.lcu, self.season)
                ui.idle(asesor.player_info(yo.P), "Estadísticas de op.gg actualizadas.")


def run(conf, champs, ui):
    Motor(conf, champs, ui).correr()
