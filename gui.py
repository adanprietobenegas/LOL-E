"""Ventana de LOL-E (CustomTkinter): armazón, eventos, panel de ajustes acoplado y volumen.

Las pantallas están formadas por secciones independientes (ui_sections.py) que solo se repintan cuando cambian
sus propios datos; las imágenes y utilidades comunes viven en ui_kit.py.
"""
import copy, gc, os, queue, shutil, sys, threading, time, tkinter as tk, tkinter.messagebox as messagebox
from concurrent.futures import ThreadPoolExecutor

import customtkinter as ctk
from PIL import Image

import lol_advisor as core
import asesor
import cliente_lcu
import modos
import nucleo
import observador
import pantallas
import parche
import plan_partida
import pistas as pistas_mod
import uso as uso_mod
import players
import stats
import updater
from lol_advisor import APP_NAME, APP_VERSION
from ui_history import HistoryView
from ui_pool import PoolView
from ui_rail import RailNav
from ui_help import HelpWindow
from ui_data import DataView
from ui_matchup import MatchupView
from ui_kit import REC_VIEWS, ACCENTS, DISPLAY, Kit, PAL, THEMES, calm, res
from ui_game import GameView
from ui_vistazo import Vistazo
from ui_uso import VentanaUso
from ui_patch import PatchView
from ui_ficha import FichaView, NavegacionDeFicha
from ui_draft import DraftCard
from ui_mayhem import AramBuild
from ui_random import RandomCard
from ui_sections import (PlanCard, FormCard, SelectRisers, PatchRisers, JumpBar, jump_buttons, CounterPicks, TourOffer,SummaryCard, AchievementsCard, BanIdeas, BansRow, Enemies, Lobby, ModesCard, PoolCard, ProfileCard, ProfileStrip, Recs, TurnCard, DuoCard, MyPick,
                         WaitCard)



MAX_W = 1240  # ancho máximo del contenido (se centra en pantallas más grandes)



def lower_priority():
    """LOL-E pasa a prioridad «por debajo de lo normal»: si Windows tiene que repartir CPU, el juego va primero. Sin efecto si falla."""
    try:
        import ctypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.SetPriorityClass.argtypes = (ctypes.c_void_p, ctypes.c_uint32)
        k.SetPriorityClass(k.GetCurrentProcess(), 0x00004000)   # BELOW_NORMAL_PRIORITY_CLASS
    except Exception:
        pass
from gui_dock import DockMixin
from gui_aspecto import AspectoMixin, ANCHO_MIN as ANCHO_MIN_ASPECTO
from gui_eventos import EventosMixin
from gui_updates import ActualizacionesMixin
from gui_sonido import SonidoMixin
from gui_vivo import PartidaVivaMixin


class GUI(NavegacionDeFicha, AspectoMixin, DockMixin, EventosMixin, ActualizacionesMixin, SonidoMixin, PartidaVivaMixin):
    def __init__(self, conf, champs):
        self.conf, self.champs = conf, champs
        self.q, self.cmds = queue.Queue(), queue.Queue()
        self.running, self.view, self.status_text, self.last_w = True, None, "", 0
        self.ctx = {"info": None, "msg": "Abre el cliente de League of Legends para empezar.", "linked": False, "r": None,
                    "session": None, "got": 0, "players": {}, "width": 520}
        start = conf.get("start_tab", "ultima")
        self.advisor, self.page, self.update_info = "idle", (conf.get("tab", "asesor") if start == "ultima" else start), None
        self.dock_inside = False
        self.dock, self.dock_open, self.docking, self.dock_dw = None, False, False, 0
        self.vol_sliders, self._rs, self._vt = [], None, None
        for f in ("ChakraPetch-Bold.ttf", "ChakraPetch-SemiBold.ttf", "ChakraPetch-Medium.ttf"):
            try:
                ctk.FontManager.load_font(res("fonts", f))
            except Exception:
                pass
        import temas
        temas.apply(conf)   # paleta y estilo guardados: antes de crear ningún widget
        ctk.set_appearance_mode(conf["theme"])
        ctk.set_widget_scaling(conf["scale"])
        self.root = ctk.CTk(fg_color=PAL["bg"])
        self.root.title(APP_NAME)
        self.initial_geometry()
        try:   # el mínimo se escala con Windows: en una pantalla pequeña o con escala alta no puede superar la altura útil (el pie, con los avisos, quedaría fuera)
            alto = int((self.root.winfo_screenheight() - 90) / max(0.5, float(conf["scale"])))
            ancho = int((self.root.winfo_screenwidth() - 20) / max(0.5, float(conf["scale"])))
            self.root.minsize(min(460, ancho), min(560, max(360, alto)))
        except Exception:
            self.root.minsize(460, 560)
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        if observador.activo():
            self.root.bind_all("<ButtonRelease-1>", self.observar_clic, add="+")
        try:
            self.root.iconbitmap(res("icon.ico"))
        except Exception:
            pass
        self.root.bind("<Escape>", self.on_escape)
        self.root.report_callback_exception = lambda t, v, tb: nucleo.log_exc("Error en la ventana", (t, v, tb))
        for i, nm in enumerate([p.clave for p in pantallas.activas() if p.pagina != "ficha"], 1):  # Ctrl+1…7 cambian de pestaña (en el orden de la lista de pantallas)
            self.root.bind(f"<Control-Key-{i}>", lambda e, n=nm: self.set_page(n))
        self.root.bind("<F1>", lambda e: self.open_help())
        self.root.bind("<Left>", lambda e: self.key_go(-1))
        self.root.bind("<Right>", lambda e: self.key_go(1))
        self.root.bind("<Configure>", self.on_resize)
        self.root.bind("<Map>", self.on_map)
        lower_priority()
        self.kit = Kit(self.root, conf, champs, lambda ev: self.q.put((ev,)))
        self.kit.goto_history, self.kit.goto_matchup = self.goto_history, self.goto_matchup
        self.kit.launch_demo = self.launch_demo
        self.kit.open_analysis = self.open_analysis
        self.kit.abrir_ficha = self.abrir_ficha
        self.kit.set_opp, self.kit.opp_now = self.set_opp, lambda: self.opp_choice
        self.apply_window()
        self.build_shell()
        self.layout_main(self.root.winfo_width())
        self.build_views()
        self.show_view(self.effective_view())
        self.refresh_current()
        threading.Thread(target=self._prefetch, daemon=True).start()
        threading.Thread(target=self._load_items, daemon=True).start()
        plan = plan_partida.cargar(champs)
        if plan:
            self.ctx["plan"] = plan
        gc.disable()                      # (ver gc_tick)
        self.root.after(5000, self.gc_tick)
        self.late_events = {}
        self.root.after(200, self.poll)
        self.vistazo = Vistazo(self)
        self.uso = uso_mod.Uso(nucleo.ruta("uso.json"), lambda: bool(self.conf.get("uso_local", True)) and "--demo" not in sys.argv)
        self.ventana_uso = VentanaUso(self)
        self.pistas = None if "--demo" in sys.argv else pistas_mod.Pistas(self, nucleo.save_conf)
        self.root.after(500, self.tick)
        self.root.after(1500, self.ensure_normal)
        self.root.after(2500, self.prebuild_dock)  # el panel de ajustes se prepara con la ventana en reposo
        self.root.after(5000, self.auto_check)
        self.root.after(9000, self.patch_check)
        if not os.environ.get("LOLE_GEOMETRY"):   # la primera lectura de tus análisis (hasta 80 archivos) se hace fuera del hilo de la ventana, para que no la congele al abrir el Plan
            import patrones
            self.root.after(1200, lambda: threading.Thread(target=lambda: patrones.current(nucleo.CACHE), daemon=True).start())
        if not os.environ.get("LOLE_GEOMETRY"):  # en las pruebas no se abre
            self.root.after(3500, self.show_notes_once)
            self.root.after(6000, self.report_failed_update)
            self.root.after(45000, self.maybe_ask_stats)
            self.root.after(90000, self.stats_tick)

    # ---------- interfaz con el motor (otro hilo: solo usa colas) ----------
    def stopped(self):
        return not self.running

    def show(self, session, r):
        self.q.put(("show", session, r, time.time()))

    def idle(self, info, msg):
        self.q.put(("idle", info, msg))

    def goto_history(self, champ_name):
        """Salta a «Historial» con el buscador puesto en un campeón."""
        h = self.history_view
        h.q, h.mode, h.res, h.line, h.limit, h.shown, h.sig = champ_name, "Todos", "Todas", "Todas", None, 20, None
        self.set_page("Historial")

    def goto_matchup(self, cid):
        """Salta a «Enfrentamiento» con ese campeón como rival."""
        self.set_page("Enfrentamiento")
        self.root.after(80, lambda: self.matchup_view.select(cid))

    def history_updated(self):
        self.q.put(("history",))

    def parche_juego(self):
        self.q.put(("parche_juego",))

    def status(self, text):
        self.q.put(("status", text))

    def link(self, ok):
        self.q.put(("link", ok))

    def players(self, data):
        self.q.put(("players", data))

    def roster(self, ros):
        self.q.put(("roster", ros))

    def roster_players(self, data):
        self.q.put(("roster_pl", data))

    def roster_progress(self, done, total):
        self.q.put(("roster_prog", done, total))

    def poll_cmd(self):
        try:
            return self.cmds.get_nowait()
        except queue.Empty:
            return None

    def close(self):
        self.running = False
        try:
            self.uso.guardar()
        except Exception:
            pass
        self.root.destroy()

    # ---------- tamaño y posición, en píxeles reales (sirve con cualquier escala de Windows) ----------
    def win_scale(self):
        try:
            return ctk.ScalingTracker.get_window_scaling(self.root)
        except Exception:
            return 1.0

    def virtual_screen(self):
        """(x, y, ancho, alto) del escritorio completo, con todos los monitores (el secundario puede tener coordenadas negativas)."""
        try:
            import ctypes
            u = ctypes.windll.user32
            return u.GetSystemMetrics(76), u.GetSystemMetrics(77), u.GetSystemMetrics(78), u.GetSystemMetrics(79)
        except Exception:
            return 0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight()

    def saved_geometry(self):
        """Tamaño y posición de la última vez (o de la variable LOLE_GEOMETRY de las pruebas), solo si caen dentro de algún monitor."""
        import re
        geo = os.environ.get("LOLE_GEOMETRY") or self.conf.get("win_geo") or ""
        nums = re.findall(r"-?\d+", geo)
        if len(nums) != 4:
            return None
        w, h, x, y = (int(n) for n in nums)
        vx, vy, vw, vh = self.virtual_screen()
        if w < 400 or h < 400 or not (vx - 50 < x + 150 < vx + vw) or not (vy - 10 < y + 40 < vy + vh - 60):
            return None
        return w, h, x, y

    def initial_geometry(self):
        saved = self.saved_geometry()
        if saved:
            w, h, x, y = saved
            tk.Wm.geometry(self.root, f"{w}x{h}+{x}+{y}")
            return
        s = self.win_scale()
        sh = self.root.winfo_screenheight()
        w, h = int(560 * s), min(int(900 * s), sh - int(100 * s))
        tk.Wm.geometry(self.root, f"{w}x{h}+{int(30 * s)}+{int(10 * s)}")

    def save_geometry(self):
        """Guarda dónde está la ventana para abrirla en el mismo sitio (no se guarda si es normal que esté maximizada o durante las pruebas)."""
        self._gs = None
        if os.environ.get("LOLE_GEOMETRY"):
            return
        try:
            if self.root.state() == "normal":
                self.conf["win_geo"] = tk.Wm.geometry(self.root)   # píxeles reales: `root.geometry()` de CustomTkinter los divide por la escala
                nucleo.save_conf(self.conf)
        except Exception:
            pass

    PHASE_ES = {"Matchmaking": "En cola", "ReadyCheck": "Partida encontrada", "ChampSelect": "En selección", "GameStart": "Empieza la partida",
                "InProgress": "Partida en curso", "Reconnect": "Reconectando"}

    def open_help(self):
        """La ayuda de la pantalla actual y las preguntas frecuentes (F1)."""
        if not hasattr(self, "help_win"):
            self.help_win = HelpWindow(self)
        self.help_win.open(self.tab_names.get(self.page))

    def open_analysis(self, gid):
        """Desde Inicio: abre el análisis de esa partida."""
        self.game_view.tab = "Análisis"
        self.set_page("Partida")
        self.game_view.pick_game(gid)

    def launch_demo(self, lessons=None):
        """Abre la demostración en otra ventana (otro proceso, con datos inventados). `lessons`: ids de lecciones para empezar directamente por ellas."""
        import subprocess
        cmd = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, os.path.join(os.path.dirname(os.path.abspath(core.__file__)), "app.py")]
        cmd.append("--demo")
        if lessons:
            cmd.append("--leccion=" + ",".join(lessons))
        try:
            subprocess.Popen(cmd, close_fds=True, **{k: v for k, v in cliente_lcu.quiet().items() if k != "stdin"})
        except Exception as e:
            nucleo.log_exc("Abrir la demostración")
            self.status(f"No se ha podido abrir la demostración ({type(e).__name__}).")

    def help_go(self, dest):
        """«Enséñamelo»: lleva a la pantalla de una pregunta de la ayuda (o abre Ajustes)."""
        self.root.deiconify()
        if dest == "ajustes":
            if not self.dock_open:
                self.open_dock()
        else:
            self.set_page(dest)
        self.root.lift()
        if hasattr(self, "help_win") and self.help_win.alive():
            self.help_win.refresh_page(self.tab_names.get(self.page))

    band_back = False   # el botón de la franja lleva a la selección (aún sin campeón: no hay plan que ver)

    def band_click(self):
        self.set_page("Asesor" if self.page == "partida" or self.band_back else "Partida")

    def en_reposo(self):
        """Sin cola, selección ni partida: el único momento en que se puede enseñar una pista sin tapar nada que importe."""
        if time.time() - (self.ctx.get("live_at") or 0) < 90:   # hay lecturas recientes de una partida (aunque el cliente se haya desconectado)
            return False
        return self.advisor != "select" and self.ctx.get("phase") not in self.PHASE_ES

    def update_band(self):
        """Estado del modo en vivo: tiñe la barra lateral y muestra (o esconde) la banda de arriba con la fase, el campeón y el botón de ir y volver."""
        phase = self.ctx.get("phase")
        live = self.advisor == "select" or phase in self.PHASE_ES
        selecting = self.advisor == "select" and phase not in ("GameStart", "InProgress", "Reconnect")
        self.tab_seg.set_live(live, selecting)
        plan = self.ctx.get("plan") or {}
        champ = nucleo.name(plan["cid"], self.champs) if plan.get("cid") in self.champs else ""
        label = self.PHASE_ES.get(phase) or ("En selección" if self.advisor == "select" else "")
        clock, state = "", ""
        try:   # el reloj de la banda: el tiempo de tu turno en la selección, o el de la partida (de la última lectura en directo, avanzado con el reloj local)
            if self.advisor == "select" and self.ctx.get("session"):
                secs, inf = asesor.timer_left(self.ctx["session"], self.ctx["got"])
                clock = "" if inf else f"{int(secs) // 60}:{int(secs) % 60:02d}"
            elif phase in ("InProgress", "GameStart", "Reconnect") and self.ctx.get("live") and self.ctx.get("live_at"):
                age = time.time() - self.ctx["live_at"]
                if age <= 30:   # sin lecturas hace rato (cliente caído o juego cerrado) no se sigue contando como si estuviera vivo; y no se adelanta más de una lectura
                    t = int(self.ctx["live"]["t"])   # la misma hora que la tira de «En vivo» (antes se adelantaba hasta 12 s y los dos relojes no coincidían)
                    clock = f"{t // 60}:{t % 60:02d}"
                    import live as live_mod
                    st = live_mod.game_state(self.ctx["live"]) if self.ctx["live"].get("mode") != "CHERRY" else None   # (Arena no tiene torres ni objetivos) cómo va la partida, también desde otras pantallas
                    state = st[0] if st and self.root.winfo_width() / self.kit.scale_px() >= 820 else ""   # en ventana estrecha no cabe junto al botón
        except Exception:
            clock, state = "", ""
        # el botón solo si lleva a algo: en cola aún no hay partida que ver, y en la selección sin campeón marcado no hay plan
        self.band_back = selecting and not champ and self.page not in ("partida", "asesor")
        nowhere = self.page != "partida" and (phase in ("Matchmaking", "ReadyCheck") or (selecting and not champ)) and not self.band_back
        sig = (live, label, champ, self.page == "partida", clock, nowhere, self.band_back, state)
        if sig == self.band_sig:
            return
        self.band_sig = sig
        if not live:
            self.band.pack_forget()
            return
        show_clock = clock and not (self.page == "partida" and phase in ("InProgress", "GameStart", "Reconnect"))   # en «En vivo» la tira ya trae el reloj (y la banda iba hasta 12 s por delante): uno solo
        self.band_txt.configure(text=f"●  {label}" + (f"  ·  {clock}" if show_clock else "") + (f"  ·  {champ}" if champ else "") + (f"  ·  {state}" if state else ""))
        if nowhere:
            self.band_btn.pack_forget()
        elif not self.band_btn.winfo_manager():
            self.band_btn.pack(**self.band_btn_pack)
        if self.band_back:
            self.band_btn.configure(text="Ir a la selección")
        elif self.page == "partida":
            self.band_btn.configure(text="Volver a la selección" if selecting else "Ir a Inicio")
        else:
            self.band_btn.configure(text="Ver mi plan" if selecting else "Ver mi partida")
        if not self.band.winfo_ismapped():
            self.band.pack(fill="x", padx=16, pady=(8, 0), before=self.mid)

    def hidden(self):
        """La ventana está minimizada u oculta: repintarla no la ve nadie."""
        try:
            return self.root.state() in ("iconic", "withdrawn")
        except Exception:
            return False

    def on_map(self, e):
        """La ventana vuelve a verse: si llegaron datos en vivo mientras estaba minimizada, se pintan ahora."""
        if e.widget is self.root and getattr(self, "_live_pending", False):
            self._live_pending = False
            if self.view == "game":
                self.root.after(50, lambda: self.game_view.refresh(self.make_ctx(), True))

    def ensure_normal(self):
        """Si Windows dejó la ventana maximizada sin que lo pidas, la devolvemos a su tamaño."""
        try:
            if self.root.state() == "zoomed":
                self.root.state("normal")
                self.initial_geometry()
        except Exception:
            pass

    # ---------- bucle de la ventana ----------
    def poll(self):
        if not self.running:
            return
        evs = []
        try:
            while True:
                evs.append(self.q.get_nowait())
        except queue.Empty:
            pass
        for ev in evs:
            kind = ev[0]
            observador.evento(ev)   # no hace nada salvo con LOLE_OBSERVAR=1
            if kind == "show":
                self.pending_show = ev  # de varios cambios seguidos solo cuenta el último
                continue
            if kind == "assets":
                if not self.assets_pending:
                    self.assets_since = time.time()
                self.assets_pending = True   # cada imagen descargada avisaba y repintaba TODO (1-2 s): ahora una ráfaga de imágenes cuenta como un solo repintado
                continue
            if kind in ("players", "recs_data", "splash"):   # llegan de uno en uno (un aviso por jugador o por consulta): solo cuenta el último y se aplica de vez en cuando
                self.late_events[kind] = ev
                continue
            if kind == "idle":
                self.pending_show = None
                self.late_events.clear()   # jugadores, recomendaciones o arte aparcados de la selección anterior: no se aplican tras el «idle»
            try:
                self.handle_event(ev, kind)
            except Exception as e:  # un dato raro no debe dejar la ventana sin actualizarse
                self.event_failed(kind, e)
        if self.late_events and time.time() - self.last_late_t >= 0.6:
            pending, self.late_events = self.late_events, {}
            self.last_late_t = time.time()
            for k_, ev_ in pending.items():
                try:
                    self.handle_event(ev_, k_)
                except Exception as e:
                    self.event_failed(k_, e)
        busy_fetch = getattr(getattr(self, "kit", None), "inflight", 0) > 0 and time.time() - self.assets_since < 4   # mientras bajan imágenes se espera (hasta 4 s)
        if self.assets_pending and not busy_fetch and time.time() - self.last_assets_t >= 0.8:   # como mucho un repintado por imágenes cada 0,8 s (y tras dejar pasar la ráfaga)
            self.assets_pending = False
            self.last_assets_t = time.time()
            try:
                self.handle_event(("assets",), "assets")
            except Exception as e:
                self.event_failed("assets", e)
        if self.pending_show is not None and time.time() - self.last_show_t >= 0.6:  # como mucho ~1,5 repintados por segundo
            ev, self.pending_show = self.pending_show, None
            self.last_show_t = time.time()
            try:
                self.handle_event(ev, "show")
            except Exception as e:
                self.event_failed("show", e)
            try:
                self.watch_auto_runes(ev[2])
            except Exception:
                nucleo.log_exc("Envío automático de runas")
        self.root.after(150, self.poll)

    def watch_auto_runes(self, r, tries=0):
        """Envío automático (runas y objetos) sin depender de lo que se esté mirando (otra pestaña o la ventana minimizada): espera a la build y la envía."""
        lanes = MyPick.LANES
        cid, lane = r.get("mine"), lanes.get(r.get("role"))
        if tries == 0:
            self._runes_for = r
        if (self._runes_for is not r or not (self.conf.get("auto_runes") or self.conf.get("auto_itemset")) or not r.get("mine_locked") or r["mode"]["kind"] != "sr"
                or cid not in self.champs or not lane or self.advisor != "select"):
            return
        import builds, ui_build
        enemy = r.get("lane_opp") or None
        key = builds.request(nucleo.CACHE, self.champs[cid], lane, self.champs[enemy] if enemy else None)
        state = builds.peek(key)
        if state[0] == "ok" and (self.kit.runedata or {}).get("runes"):
            ui_build.auto_send(self.kit, self.root, self.champs, cid, state[1], (cid, lane, enemy))
            if self.conf.get("auto_itemset"):
                blocks = ui_build.build_blocks(self.kit, state[1], cid, lane, r.get("enemy_stats"))
                ui_build.auto_items(self.kit, self.root, self.champs, state[1], cid, enemy, lane, blocks)
        elif state[0] != "error" and tries < 60:   # aún cargando la build o las runas
            self.root.after(500, lambda: self.watch_auto_runes(r, tries + 1))

    def event_failed(self, kind, e):
        """Un fallo al pintar: se guarda en el registro (antes solo pasaba por el pie y se perdía) y se dice dónde mirarlo."""
        nucleo.log_exc(f"Evento de la ventana «{kind}»")
        self.status(f"No se pudo actualizar esta pantalla ({type(e).__name__}). Se reintenta con el siguiente cambio; "
                    "el detalle está en Ajustes › «Abrir el registro de errores».")

    pending_show, last_show_t, last_turn = None, 0.0, None
    assets_pending, last_assets_t, assets_since = False, 0.0, 0.0
    last_late_t = 0.0

    def analysis(self, gid, data):
        self.q.put(("analysis", gid, data))

    def pl(self, gid):
        self.q.put(("pl", gid))

    def phase(self, flow):
        self.q.put(("phase", flow))

    def update_plan(self, r):
        """Guarda el campeón que has marcado o bloqueado y su contexto: la pestaña «Partida» lo enseña después."""
        self.ctx["plan"] = plan_partida.al_leer_seleccion(self.ctx.get("plan"), r, self.champs)

    def fix_opp_live(self, snap):
        """Una vez por partida: si tu rival de línea real no es el del plan (elegido a mano en la selección o deducido), manda el real. Después puedes
        volver a elegir otro a mano."""
        plan = self.ctx.get("plan")
        if self._opp_checked or not plan_partida.admite_rival_real(plan):
            return
        import live
        real = live.lane_rival(snap)
        if not real or real not in self.champs:
            return
        self._opp_checked = True
        before = plan_partida.con_rival_real(plan, real)
        self.opp_choice = 0
        if before == real:
            return
        nucleo.diag("Rival de línea según la partida: " + nucleo.name(real, self.champs) + (f" (antes {nucleo.name(before, self.champs)})" if before else ""))
        plan_partida.guardar(plan)
        if self.view == "game":
            self.game_view.sig = None
            if not self.hidden():
                self.game_view.refresh(self.make_ctx(), True)

    def new_cycle(self, flow="ChampSelect"):
        """Empieza una cola nueva (buscando, partida encontrada o selección): la pestaña «Partida» olvida lo de la anterior (plan, marcador en vivo, mejoras de
        Mayhem, jugadores, pestaña Análisis). Antes cada cosa se reiniciaba en un sitio distinto y, según cómo acabara la partida, quedaba algo suelto.
        Si ya hay un plan de ESTA selección o partida en curso no se toca."""
        c = self.ctx
        if str(c.get("msg") or "").startswith(("Partida terminada", "Selección terminada", "Partida en curso")):
            c["msg"] = ""   # el aviso de la partida anterior no se queda bajo «Partida encontrada» en Inicio
        self._opp_checked = False
        MyPick.opened.clear()   # las builds abiertas a mano son de la selección anterior
        if getattr(self, "recs", None) is not None:
            self.recs.unfolded = None   # y las recomendaciones vuelven a plegarse al bloquear
            self.recs.extra = 0
            self.recs.sel, self.recs.keep_cid = 0, None   # empiezan por la mejor opción, no por la tarjeta que mirabas antes (la lista no se vacía: aún puede repintarse)
        import ui_build, ui_live, ui_mayhem
        ui_live.reset_choice()   # lo que elegiste o saltaste en la tienda era de la partida anterior
        ui_build.OPEN_RUNES.clear()
        ui_build._RUNE_SENT.clear()   # «Runas enviadas» de la selección anterior no vale para esta
        ui_build._RUNE_LAST.clear()
        ui_build._VS.clear()
        ui_build._RUNE_AUTO.clear()   # y el envío automático vuelve a valer: en el cliente puede haber otra página puesta
        ui_mayhem.OPEN_MORE.clear()
        if plan_partida.en_marcha(c.get("plan")):
            return
        # Buscando partida, «En vivo» sigue enseñando el resumen de la que acabas de jugar; al empezar la selección pasa al plan
        resumen = flow != "ChampSelect" and ((c.get("plan") or {}).get("state") == "done" or self.game_view.tab == "Análisis")
        c["plan"] = None
        for k in ("live", "live_at", "live_aug", "roster"):
            c[k] = None
        c["roster_pl"] = {}
        self.new_game_alerts()
        self.opp_choice = 0
        gv = self.game_view
        if resumen and gv.tab != "Análisis":
            gv.gid = None   # se abre solo: la última, no la que miraste a mano otro día
        gv.tab, gv.sig, gv.auto_try = ("Análisis" if resumen else "Plan"), None, 0
        plan_partida.borrar()
        if self.view == "game":
            gv.refresh(self.make_ctx(), True)

    def on_phase(self, flow):
        plan = self.ctx.get("plan")
        if plan_partida.seleccion_abandonada(plan, flow):
            plan = self.ctx["plan"] = None
            plan_partida.borrar()
            self.game_view.sig = None
            if self.view == "game":
                self.game_view.refresh(self.make_ctx(), True)
        else:
            plan_partida.cerrar_si_hay_otra_cola(plan, flow)
        if flow in plan_partida.EN_COLA and self.ctx.get("phase") not in plan_partida.EN_COLA:
            self.new_cycle(flow)
            plan = self.ctx.get("plan")
        self.ctx["phase"] = flow
        if self.view == "idle":
            self.refresh_current()
        if not plan:
            return
        change = plan_partida.avanzar(plan, flow)
        if change == "empieza":
            self.game_view.tab = "Plan"   # al empezar la partida se ve el plan, no el análisis de la anterior
            self.game_view.sig = None
            if self.page in ("asesor", "ficha"):  # empieza la partida: la ventana enseña tu plan en vez de volver al inicio (o a la ficha que mirabas)
                self.page = "partida"
                self.tab_seg.set("Partida")
                self.apply_page()
            elif self.view == "game":
                self.game_view.refresh(self.make_ctx(), True)
            self.scroll_top_soon()   # el desplazamiento de la selección (bajaste a los enfrentamientos) no se arrastra a la partida
        elif change == "termina" and self.view == "game":
            self.game_view.refresh_later()

    def scroll_top_soon(self):
        """Sube el cuerpo de la ventana al principio, dos veces (al repintar y cuando ya está todo colocado): al empezar la partida se ve su arriba."""
        def go():
            try:
                self.body._parent_canvas.yview_moveto(0)
            except Exception:
                pass
        for ms in (250, 1500):
            self.root.after(ms, go)

    def add_missing_players(self, full):
        """El juego en vivo completa a quien el cliente no entregó: se actualizan el plan y el tablero sin perder los perfiles leídos ni cambiar de pantalla."""
        known, page = self.ctx.get("roster_pl") or {}, self.page
        nucleo.diag(f"Jugadores completados con la partida en vivo: {len(full)} (se tenían {len(self.ctx.get('roster') or [])})")
        if self.ctx.get("plan") or self.view == "game":
            self.ctx["roster_pl"] = known
            self.on_roster(full, known)
        else:
            self.ctx["roster"] = full
        self.page = page

    def on_roster(self, ros, known=None):
        """Pantalla de carga: ya se sabe quién juega cada línea. Se guardan los 10 jugadores y, con ellos, el plan se afina:
        los rivales reales, su línea y tu rival directo (sin adivinar)."""
        self.ctx["roster"], self.ctx["roster_pl"] = ros, dict(known or {})
        plan = self.ctx.get("plan")
        had_plan = bool(plan)
        mine = next((x for x in ros if x["me"]), None)
        if mine and mine["cid"] and self.ctx.get("phase") in plan_partida.EN_JUEGO and (not plan or plan.get("cid") != mine["cid"]):
            # el plan guardado es de una partida anterior: se rehace con lo que juegas ahora
            plan = self.ctx["plan"] = plan_partida.desde_jugadores(mine, ((self.ctx.get("r") or {}).get("mode")) or {}, (self.ctx.get("live") or {}).get("mode") or "")
        if plan and plan_partida.es_grieta(plan):
            self.opp_choice = plan_partida.con_jugadores(plan, ros, self.opp_choice)
            plan_partida.guardar(plan)
        if not had_plan and self.page in ("asesor", "ficha") and self.view in ("idle", "ficha", None):   # sin campeón marcado: igualmente se enseña la partida
            self.page = "partida"
            self.tab_seg.set("Partida")
            self.game_view.tab = "Plan"
            self.apply_page()
        elif self.view == "game":
            self.game_view.sig = None
            self.game_view.refresh(self.make_ctx(), True)

    def show_selection_tab(self):
        self.page = "asesor"
        self.tab_seg.set("Asesor")
        try:
            self.datos_btn.configure(border_color=PAL["edge"])
        except Exception:
            pass




























    def tick(self):
        if not self.running:
            return
        try:   # tiempo por pantalla y momento, solo en tu PC (uso.py)
            vis = not self.hidden() and self.root.focus_displayof() is not None
            self.uso.tick(time.time(), self.page, self.ctx.get("phase"), vis)
        except Exception:
            nucleo.log_exc("Mapa de uso")
        try:   # primera vez que ves cada cosa con tus datos: una pista pequeña (no en la demostración, que ya tiene su tour)
            if self.pistas is not None:
                self.pistas.tick(time.time())
        except Exception:
            nucleo.log_exc("Pistas de la primera vez")
        try:   # la barra lateral y la banda se tiñen de ámbar mientras hay cola, selección o partida
            self.update_band()
        except Exception:
            nucleo.log_exc("Banda del modo en vivo")
        try:
            if self.view == "select" and self.ctx["session"]:
                self.turn.tick(self.ctx)
        except Exception:
            nucleo.log_exc("Turno de la selección")   # un fallo aquí no debe cortar el repintado periódico
        try:
            self.game_view.auto_tick(time.time())
        except Exception:
            nucleo.log_exc("Pantalla en partida automática")
        self.root.after(500, self.tick)

    # ---- el recolector de basura, solo en el hilo de la ventana ----
    # Los objetos de Tkinter (fuentes, variables, imágenes) llaman a Tk al destruirse. Si el recolector de basura de Python los
    # destruye desde OTRO hilo mientras la ventana está esperando a ese hilo (p. ej. dentro de Thread.start(), que espera a que el hilo
    # nuevo arranque), Tk deja al hilo esperando a la ventana y la ventana al hilo: interbloqueo y ventana congelada para siempre.
    # Se vio de forma reproducible en el recorrido de pantallas al pedir una build de Mayhem (pila: Font.__del__ dentro del arranque de
    # un hilo). Por eso el recolector automático se apaga y se ejecuta aquí, en el hilo principal.
    def gc_tick(self):
        if not self.running:
            return
        self._gc_n = getattr(self, "_gc_n", 0) + 1
        try:
            gc.collect(2 if self._gc_n % 12 == 0 else 1)   # cada 5 s la generación joven; cada minuto, todo
        except Exception:
            pass
        self.root.after(5000, self.gc_tick)

    def _prefetch(self):
        d = nucleo.ruta("icons")
        os.makedirs(d, exist_ok=True)
        got = []

        def get(c):
            p = os.path.join(d, f"{c.get('icon', '')}.png")
            if c.get("icon") and nucleo.DD_VERSION and not os.path.exists(p):
                try:
                    import urllib.request
                    tmp = f"{p}.{threading.get_ident()}.tmp"   # nombre propio: dos descargas del mismo icono a la vez no se pisan el archivo (en Windows el segundo cambio de nombre falla)
                    urllib.request.urlretrieve(
                        f"https://ddragon.leagueoflegends.com/cdn/{nucleo.DD_VERSION}/img/champion/{c['icon']}.png", tmp)
                    os.replace(tmp, p)
                    got.append(1)
                except Exception:
                    pass
        with ThreadPoolExecutor(8) as ex:
            list(ex.map(get, self.champs.values()))
        if got:
            self.q.put(("assets",))

    def _load_items(self):
        """Objetos del juego (Data Dragon) y los iconos que aparecen en tu historial."""
        try:
            import history, items
            if not nucleo.DD_VERSION:
                return
            self.kit.items = items.load(nucleo.CACHE, nucleo.DD_VERSION)
            try:
                import runes
                self.kit.runedata = runes.load(nucleo.CACHE, nucleo.DD_VERSION)
            except Exception:
                pass
            used = {i for e in history.load_all(history.hpath(nucleo.CACHE), history.gpath(nucleo.CACHE))[:150]
                    for i in (e.get("it") or []) if i}
            d = nucleo.ruta("items")
            os.makedirs(d, exist_ok=True)
            import urllib.request

            def get(i):
                p = os.path.join(d, f"{i}.png")
                if not os.path.exists(p):
                    try:
                        tmp = f"{p}.{threading.get_ident()}.tmp"
                        urllib.request.urlretrieve(items.icon_url(nucleo.DD_VERSION, i), tmp)
                        os.replace(tmp, p)
                        return 1
                    except Exception:
                        return 0
                return 0
            with ThreadPoolExecutor(8) as ex:
                got = sum(ex.map(get, used))
            if got or self.kit.items:
                self.q.put(("assets",))
        except Exception:
            pass

















    def leave_select(self):
        """El cliente se cerró a mitad de selección: se deja de mostrar como si siguiera."""
        self.advisor = "idle"
        plan_partida.cerrar_seleccion(self.ctx.get("plan"))
        self.apply_window()
        self.apply_page()
        self.update_band()

    def apply_window(self):
        """«Siempre visible» solo cuando lo pides: nunca, durante la selección de campeón (por defecto) o siempre."""
        mode = self.conf.get("topmost_mode", "seleccion")
        top = mode == "siempre" or (mode == "seleccion" and self.advisor == "select")
        try:
            self.root.attributes("-topmost", bool(top))
        except Exception:
            pass

    # ---------- estructura fija: cabecera, cuerpo con scroll, pie ----------
    def build_shell(self):
        k = self.kit
        self.main = ctk.CTkFrame(self.root, fg_color="transparent", corner_radius=0)
        tk.Place.place_configure(self.main, x=0, y=0, relwidth=1.0, relheight=1.0)  # ancho propio: no depende de la ventana
        bar = k.frame(self.main)
        bar.pack(fill="x", padx=16, pady=(16, 2))
        try:
            im = Image.open(res("icon.png")).convert("RGBA").resize((64, 64), Image.LANCZOS)
            self.logo = ctk.CTkImage(light_image=im, dark_image=im, size=(32, 32))
            ctk.CTkLabel(bar, image=self.logo, text="").pack(side="left", padx=(0, 12))
        except Exception:
            pass
        k.clbl(bar, APP_NAME, 22, "fg", True, True).pack(side="left")
        self.ver_lbl = k.clbl(bar, f"v{APP_VERSION}", 10, "dim")
        self.ver_lbl.pack(side="left", padx=(8, 0), pady=(8, 0))
        k.clickable(self.ver_lbl, lambda: self.check_updates(True))   # pulsar la versión busca actualizaciones sin cerrar nada
        k.tip(self.ver_lbl, "Pulsa para buscar actualizaciones")
        ajustes = ctk.CTkButton(bar, text="Ajustes", width=88, height=32, corner_radius=10, font=k.font(12), border_width=1,
                                border_color=PAL["edge"], fg_color=PAL["card"], hover_color=PAL["card"], text_color=PAL["fg"],
                                command=self.toggle_dock)
        ajustes.pack(side="right")
        k.smooth_btn(ajustes, PAL["card"], PAL["card2"])
        # «Datos» (fuentes, cálculo de la afinidad, umbrales y glosario) es consulta de referencia, no una pestaña de uso diario: botón junto a Ajustes
        self.datos_btn = ctk.CTkButton(bar, text="Datos", width=74, height=32, corner_radius=10, font=k.font(12), border_width=1,
                                       border_color=k.acc if self.page == "datos" else PAL["edge"], fg_color=PAL["card"], hover_color=PAL["card"],
                                       text_color=PAL["fg"], command=lambda: self.set_page("Datos"))
        # (ya no está en la cabecera: «Datos» se abre desde el panel de Ajustes; el botón existe solo para que `set_page` pueda marcarlo)
        ayuda_btn = ctk.CTkButton(bar, text="?", width=32, height=32, corner_radius=16, font=k.font(14, True), border_width=1, border_color=PAL["edge"],
                                  fg_color=PAL["card"], hover_color=PAL["card2"], text_color=PAL["fg"], command=self.open_help)
        ayuda_btn.pack(side="right", padx=(0, 8))
        self.aspecto_btn = self.make_aspecto_btn(bar)   # ◐: temas de color a mano (a la izquierda de «?»)
        self.aspecto_btn.pack(side="right", padx=(0, 8))
        self.ayuda_btn, self.ajustes_btn = ayuda_btn, ajustes   # los usa el tour de la demostración para señalarlos
        k.tip(ayuda_btn, "Ayuda: qué es cada pantalla y preguntas frecuentes (F1)")
        self.link_lbl = k.clbl(bar, "", 11, "warn", True)
        self.link_lbl.pack(side="right", padx=(12, 12))
        vol = k.frame(bar)
        vol.pack(side="right")
        self.mute_btn = ctk.CTkButton(vol, text=self.vol_icon(), width=30, height=28, corner_radius=8, fg_color="transparent",
                                      hover_color=PAL["card2"], text_color=PAL["fg"], font=k.font(15), command=self.toggle_mute)
        self.mute_btn.pack(side="left")
        self.add_volume_slider(vol, 70).pack(side="left")
        self.update_btn = ctk.CTkButton(bar, text="", height=28, corner_radius=14, font=k.font(11, True), fg_color=k.acc,
                                        text_color=PAL["bg"], hover_color=k.acc, command=self.confirm_update)
        self.tab_names = {p.pagina: p.clave for p in pantallas.activas()}
        tabs = {p.pagina: p.clave for p in pantallas.activas() if p.icono}   # las de la barra («Datos» se abre desde Ajustes)
        # banda del modo en vivo: solo con cola, selección o partida (el prototipo v3); lleva el estado y un botón para ir y volver entre la partida y la consulta
        self.band = ctk.CTkFrame(self.main, fg_color=("#fbead0", "#2e2210"), corner_radius=10, border_width=1, border_color=PAL["warn"])
        self.band_txt = k.clbl(self.band, "", 12, "warn", True)
        self.band_txt.pack(side="left", padx=(12, 8), pady=8)
        self.band_btn = ctk.CTkButton(self.band, text="", width=150, height=26, corner_radius=8, font=k.font(11, True), fg_color="transparent", border_width=1,
                                      border_color=PAL["warn"], text_color=PAL["warn"], hover_color=PAL["card2"], command=self.band_click)
        self.band_btn_pack = {"side": "right", "padx": 10, "pady": 5}
        self.band_btn.pack(**self.band_btn_pack)
        self.band_sig = None
        self.mid = k.frame(self.main)   # la barra lateral a la izquierda y el cuerpo a su lado
        self.mid.pack(fill="both", expand=True)
        self.tab_seg = RailNav(k, self.mid, self.set_page, tabs.get(self.page, ""))
        self.tab_seg.frame.pack(side="left", fill="y", padx=(12, 0), pady=(12, 12))
        self.right = k.frame(self.mid)   # a la derecha del carril: la barra «Ir a» (fija, solo en la selección) y debajo el cuerpo con desplazamiento
        self.right.pack(side="left", fill="both", expand=True)
        self.head_host = k.frame(self.right)   # cabecera de sección: título grande y una línea que dice para qué sirve
        self.head_title = k.clbl(self.head_host, "", 20, "fg", True, True, anchor="w", height=26)
        self.head_title.pack(anchor="w", padx=(12, 0), pady=(0, 0))
        self.head_sub = k.clbl(self.head_host, "", 11, "dim", anchor="w")
        self.head_sub.pack(anchor="w", padx=(12, 0), pady=(0, 2))
        self.head_shown = False
        self.jump_host = k.frame(self.right)
        self.body = ctk.CTkScrollableFrame(self.right, fg_color="transparent", corner_radius=0, scrollbar_button_color=PAL["edge"],
                                           scrollbar_button_hover_color=PAL["border"])
        self.body.pack(side="top", fill="both", expand=True, padx=(8, 12), pady=(8, 0))
        calm(getattr(self.body, "_scrollbar", None))   # la barra recalculaba toda la ventana en cada cambio de alto del contenido
        self.footer = k.clbl(self.main, "", 10, "dim", anchor="w")
        self.footer.pack(fill="x", padx=24, pady=(2, 12))
        self._footer_w = 0

        def ajustar_pie(e):   # los avisos largos («No encuentro el cliente… indícala en Ajustes») se cortaban justo donde decían qué hacer: ahora saltan de línea
            if abs(e.width - self._footer_w) > 12:
                self._footer_w = e.width
                self.footer.configure(wraplength=max(220, e.width - 60))
        self.main.bind("<Configure>", ajustar_pie, add="+")
        self.update_link()

    RECENT_GAME = 4500   # segundos desde que empezó una partida para que «Tu última partida» pase delante del perfil (dura ~25 min: acabó hace menos de ~50)

    def order_idle(self):
        """Tras jugar, «Tu última partida» va justo debajo de la oferta del tour y delante del perfil: es lo que se quiere ver al volver a Inicio. Pasada una hora, el orden normal."""
        try:
            now = time.time()
            if now - getattr(self, "_idle_chk", 0) < 20 and hasattr(self, "_idle_recent"):
                return
            self._idle_chk = now
            last = self.idle_secs[2].last_game()
            recent = bool(last and now - (last[0].get("t") or 0) / 1000 < self.RECENT_GAME)
            if recent == getattr(self, "_idle_recent", None):
                return
            self._idle_recent = recent
            secs = list(self.idle_secs)
            if recent:
                secs[1], secs[2] = secs[2], secs[1]
            for sec in secs:
                sec.box.pack_forget()
            for sec in secs:
                sec.box.pack(fill="x")
        except Exception:
            nucleo.log_exc("Orden de Inicio")

    def build_views(self):
        k = self.kit
        self.idle_view, self.select_view = k.frame(self.body), k.frame(self.body)
        self.idle_secs = [TourOffer(k, self.idle_view), ProfileCard(k, self.idle_view), WaitCard(k, self.idle_view), FormCard(k, self.idle_view), PatchRisers(k, self.idle_view, self), RandomCard(k, self.idle_view, self), SummaryCard(k, self.idle_view)]
        # (la fila de rango y racha ya no se muestra en la selección: ahí no ayuda a decidir)
        self.turn = TurnCard(k, self.select_view)
        self.draft = DraftCard(k, self.select_view)   # el orden de creación es el orden en pantalla
        self.__dict__.pop("_idle_recent", None)   # las secciones de Inicio son nuevas: hay que volver a ordenarlas
        self._order_kind = None   # secciones nuevas (al cambiar tema o tamaño): hay que volver a colocarlas
        self.jump = JumpBar(k, self.jump_host, self)
        self.game_jump = k.frame(self.jump_host)   # la barra «Ir a» de «Tu partida» durante la partida (la pinta GameView)
        duo_card = DuoCard(k, self.select_view)   # antes de tu campeón: es lo que se mira para elegirlo
        mypick = MyPick(k, self.select_view)
        ideas = BanIdeas(k, self.select_view)
        self.aram_build = AramBuild(k, self.select_view)   # la build de tu campeón va antes que la lista del banquillo
        self.recs = Recs(k, self.select_view)
        self.lobby = Lobby(k, self.select_view)
        self.enemies = Enemies(k, self.select_view)
        self.counter_picks = CounterPicks(k, self.select_view)   # los mejores campeones contra cada rival, aparte de la afinidad
        self.jump.targets = [("Tu build", self.aram_build), ("Tu dúo", duo_card), ("Tu campeón", mypick), ("Recomendaciones", self.recs), ("Contra rivales", self.counter_picks), ("Tu equipo", self.lobby), ("Rivales", self.enemies)]
        bans = BansRow(k, self.select_view)
        plan_card = PlanCard(k, self.select_view)   # tu plan, ya con el campeón bloqueado
        risers = SelectRisers(k, self.select_view, self)   # quién sube en victorias este parche en tu línea
        self.sec = {"turn": self.turn, "draft": self.draft, "duo": duo_card, "mypick": mypick, "ideas": ideas, "aram": self.aram_build, "recs": self.recs,
                    "counter": self.counter_picks, "risers": risers, "plan": plan_card, "lobby": self.lobby, "enemies": self.enemies, "bans": bans}
        self.select_secs = [self.turn, self.draft, duo_card, mypick, ideas, self.aram_build, self.recs, self.counter_picks, risers, plan_card, self.lobby, self.enemies, bans, self.jump]   # la barra «Ir a» se repinta la última
        self.matchup_view = MatchupView(k, self.body, self)
        self.history_view = HistoryView(k, self.body, self)
        self.pool_view = PoolView(k, self.body, self)
        self.data_view = DataView(k, self.body, self)
        self.game_view = GameView(k, self.body, self)
        self.patch_view = PatchView(k, self.body, self)
        ficha = getattr(self, "ficha_view", None)
        self.ficha_view = FichaView(k, self.body, self)
        if ficha is not None:   # al cambiar de tema las vistas se rehacen: se conserva el campeón que mirabas
            self.ficha_view.abrir(ficha.cid, ficha.lane, ficha.volver, ficha.scroll)

    def make_ctx(self):
        # el ancho se da en unidades lógicas (el de diseño): con la escala de Windows o el tamaño de interfaz al 125 %, 150 %…, los
        # píxeles reales son más y todo lo que se mide contra este ancho (umbrales, textos, imágenes, lienzos) se desajustaba
        self.ctx["width"] = max(self.body.winfo_width() / self.kit.scale_px(), 400)
        return self.ctx

    def show_view(self, name):
        if self.view == name:
            return
        boxes = self.view_boxes()
        for v in boxes.values():
            v.pack_forget()
        boxes[name].pack(fill="x")
        self.view = name
        self.page_header()
        try:   # la barra «Ir a» solo existe en la selección
            self.ficha_view.barra.pack_forget()
            if name == "ficha":   # «‹ Volver» a la vista aunque te desplaces hacia abajo
                self.jump.box.pack_forget()
                self.game_jump.pack_forget()
                self.ficha_view.barra.pack(fill="x")
                self.jump_host.pack(side="top", fill="x", padx=(8, 12), pady=(8, 0), before=self.body._parent_frame)
            elif name in ("select", "game"):
                self.jump.box.pack_forget()
                self.game_jump.pack_forget()
                (self.jump.box if name == "select" else self.game_jump).pack(fill="x")
                self.jump_host.pack(side="top", fill="x", padx=(8, 12), pady=(8, 0), before=self.body._parent_frame)   # el marco que de verdad se coloca (CTkScrollableFrame lo oculta tras .pack)
            else:
                self.jump_host.pack_forget()
        except Exception:
            nucleo.log_exc("Barra Ir a")
        try:
            self.body._parent_canvas.yview_moveto(0)
        except Exception:
            pass

    PAGE_VIEW = pantallas.VISTA_DE_PAGINA

    def view_boxes(self):
        """Todas las pantallas, por nombre: Inicio, la selección y las de `pantallas.TODAS`."""
        return {"idle": self.idle_view, "select": self.select_view, **{v: getattr(self, v + "_view").box for v in pantallas.VISTAS}}

    def effective_view(self):
        return self.PAGE_VIEW.get(self.page, self.advisor)

    def apply_page(self):
        prev = self.view
        self.show_view(self.effective_view())
        self.refresh_current()
        if prev is not None and prev != self.view and self.view != "select" and self.kit.anim_on():   # al empezar la selección corre prisa: sin cortinilla
            self.wipe()

    PAGE_HEADS = pantallas.CABECERAS

    def page_header(self):
        """Título grande y subtítulo sobre la pantalla (solo en las pantallas de consulta; en selección y partida el tiempo importa y la cabecera ya es el estado)."""
        try:
            head = self.PAGE_HEADS.get(self.view)
            if head:
                self.head_title.configure(text=head[0])
                self.head_sub.configure(text=head[1])
                if not self.head_shown:
                    self.head_host.pack(side="top", fill="x", padx=(8, 12), pady=(8, 0), before=self.body._parent_frame)
                    self.head_shown = True
            elif self.head_shown:
                self.head_host.pack_forget()
                self.head_shown = False
        except Exception:
            nucleo.log_exc("Cabecera de pantalla")

    def wipe(self, n=8):
        """Transición entre pantallas: una cortina del color del fondo se retira de arriba abajo y descubre el contenido."""
        try:
            cur = tk.Frame(self.body, bg=self.kit.bg(self.body))
            tk.Place.place_configure(cur, relx=0, rely=1.0, relwidth=1.0, relheight=1.0, anchor="sw")
            cur.lift()

            def step(i=0):
                if not cur.winfo_exists():
                    return
                h = 1 - (i + 1) / n
                if h <= 0.02:
                    cur.destroy()
                    return
                tk.Place.place_configure(cur, relheight=h)
                self.root.after(16, lambda: step(i + 1))
            self.root.after(10, step)
        except Exception:
            pass

    def observar_clic(self, e):
        """Solo con LOLE_OBSERVAR=1: dónde se hace clic (pantalla, zona de la ventana y clase del control; el texto, solo si es una pestaña)."""
        try:
            w = e.widget
            if isinstance(w, str):   # Tk da a veces solo el nombre del widget
                w = self.root.nametowidget(w)
            texto = ""
            try:
                texto = w.cget("text")
            except Exception:
                pass
            observador.clic(getattr(self, "page", ""), max(1, self.root.winfo_width()), max(1, self.root.winfo_height()),
                            e.x_root - self.root.winfo_rootx(), e.y_root - self.root.winfo_rooty(), type(w).__name__,
                            texto if texto in self.tab_names.values() else "")
        except Exception:
            pass

    def set_page(self, name):
        observador.pantalla(name)
        self.page = {v: k for k, v in self.tab_names.items()}[name]
        want = "" if self.page == "datos" else self.ficha_view.volver if self.page == "ficha" else name   # en «Datos» ninguna pestaña queda marcada
        if self.tab_seg.get() != want:
            self.tab_seg.set(want)
        try:
            self.datos_btn.configure(border_color=self.kit.acc if self.page == "datos" else PAL["edge"])
        except Exception:
            pass
        self.conf["tab"] = self.page if self.page != "ficha" else {v: k for k, v in self.tab_names.items()}.get(self.ficha_view.volver, "asesor")   # la ficha no se reabre sola sin campeón
        nucleo.save_conf(self.conf)
        self.apply_page()

    def refresh_current(self, force=False):
        ctx = self.make_ctx()
        if self.view in pantallas.VISTAS:
            getattr(self, self.view + "_view").refresh(ctx, force)
            if self.view == "patch":
                self.patch_seen()
        elif self.view == "select" and ctx["r"]:
            self.refresh_select(ctx, force)
        elif self.view == "idle":
            self.order_idle()
            for s in self.idle_secs:
                s.refresh(ctx, force)
        self.update_footer()

    ORDERS = {   # orden de los bloques de la selección según lo que hay que hacer ahora
        "ban": ["turn", "draft", "ideas", "duo", "aram", "recs", "counter", "risers", "plan", "mypick", "lobby", "enemies", "bans"],
        "pick": ["turn", "draft", "aram", "counter", "risers", "recs", "duo", "plan", "mypick", "ideas", "lobby", "enemies", "bans"],
        "myturn": ["turn", "recs", "draft", "aram", "counter", "risers", "duo", "plan", "mypick", "ideas", "lobby", "enemies", "bans"],
        "locked": ["turn", "draft", "mypick", "plan", "duo", "aram", "recs", "counter", "risers", "lobby", "enemies", "bans", "ideas"],
    }

    def order_select(self, ctx):
        """En la fase de bans primero las ideas de baneo; eligiendo (sin bloquear), las recomendaciones; con el campeón bloqueado, su build. Solo recoloca al cambiar de fase."""
        try:
            r, ses = ctx["r"], ctx["session"]
            ban = r.get("turn") == "ban" or (ses or {}).get("timer", {}).get("phase") == "PLANNING"
            kind = "ban" if ban else "locked" if r.get("mine_locked") else "myturn" if r.get("turn") == "pick" else "pick"
            if kind == getattr(self, "_order_kind", None):
                return False
            self._order_kind = kind
            names = self.ORDERS[kind]
            for n in names:
                self.sec[n].box.pack_forget()
            for n in names:
                self.sec[n].box.pack(fill="x")
            return True
        except Exception:
            nucleo.log_exc("Orden de la selección")
        return False

    def refresh_select(self, ctx, force=False):
        """Repinta la selección sección a sección, dejando respirar a la ventana entre una y otra: con LoL en marcha el ordenador va
        justo y hacerlo todo de golpe bloqueaba la ventana ~1,5 s. Si llega un cambio nuevo a mitad, se abandona el anterior."""
        self._sel_tok = getattr(self, "_sel_tok", 0) + 1
        tok = self._sel_tok
        cv = self.body._parent_canvas
        try:  # el desplazamiento se conserva en píxeles: al añadirse tarjetas arriba, lo que mirabas no se va de sitio
            total = max(1, (cv.bbox("all") or (0, 0, 0, 1))[3])
            off = cv.yview()[0] * total
        except Exception:
            off = 0
        if self.order_select(ctx):
            off = 0   # los bloques han cambiado de sitio: se mira desde arriba, no a un sitio sin relación
        # en el orden en que se ven en esta fase: lo de arriba sale antes y nada se empuja hacia abajo al aparecer («Ir a», la última)
        orden = self.ORDERS.get(getattr(self, "_order_kind", None))
        secs = [self.sec[n] for n in orden] + [self.jump] if orden else list(self.select_secs)
        anim = self.kit.anim

        ph = getattr(self, "_sel_ph", None)   # primera pintura de una selección: hasta que sale la primera tarjeta la pantalla estaba vacía unos segundos
        try:
            if ph is None and self.select_view.winfo_reqheight() < 60:
                ph = self._sel_ph = self.kit.lbl(self.select_view, "Preparando la selección…", 13, "dim")
                ph.pack(anchor="w", padx=16, pady=16)
        except Exception:
            ph = None

        def drop_ph():
            p = getattr(self, "_sel_ph", None)
            self._sel_ph = None
            try:
                if p is not None:
                    p.destroy()
            except Exception:
                pass

        def step(i=0):
            if tok != self._sel_tok or not self.running:
                return
            self.kit.anim = anim
            if i < len(secs):
                try:
                    secs[i].refresh(ctx, force)
                except Exception:
                    nucleo.log_exc(f"Sección {type(secs[i]).__name__}")
                if i >= 1:
                    drop_ph()   # ya hay una tarjeta a la vista
                    medir = getattr(self, "_sel_medir", None)
                    if medir and medir["primera"] is None:
                        medir["primera"] = time.monotonic() - medir["desde"]
                self.kit.anim = False
                self.root.after(1, lambda: step(i + 1))
                return
            self.kit.anim = False
            drop_ph()
            try:
                self.root.update_idletasks()
                new_total = max(1, (cv.bbox("all") or (0, 0, 0, 1))[3])
                cv.yview_moveto(min(1.0, off / new_total))
            except Exception:
                pass
            self.anotar_pintado()
        medir = getattr(self, "_sel_medir", None)
        if medir:
            medir["intentos"] += 1
        step()

    def anotar_pintado(self):
        """Una línea en diag.log con lo que ha tardado en verse la primera selección entera; `intentos` > 1: llegaron cambios a media pintura."""
        medir, self._sel_medir = getattr(self, "_sel_medir", None), None
        if medir:
            nucleo.diag(f"Selección pintada: primera tarjeta a los {medir['primera'] or 0:.1f} s, entera a los {time.monotonic() - medir['desde']:.1f} s"
                        f" ({medir['intentos']} intento(s))")

    def paint_game_jump(self, anchors, width):
        """Atajos «Ir a» de «Tu partida» (solo durante la partida): `anchors` es [(nombre, marca)] en el orden en que están en pantalla."""
        box = self.game_jump
        self.kit.clear(box)
        if len(anchors) < 2:
            box.configure(height=1)   # un contenedor vacío conserva su tamaño: se colapsa a mano
            return
        jump_buttons(self.kit, box, [(n, lambda m=mark: self.go_to(m)) for n, mark in anchors], width)

    def go_to(self, widget):
        """Desplaza el cuerpo hasta dejar `widget` en lo alto de la ventana."""
        try:
            cv = self.body._parent_canvas
            self.root.update_idletasks()
            total = max(1, (cv.bbox("all") or (0, 0, 0, 1))[3])
            y = widget.winfo_rooty() - cv.winfo_rooty() + cv.canvasy(0)
            cv.yview_moveto(max(0.0, min(1.0, (y - 8) / total)))
        except Exception:
            nucleo.log_exc("Ir a un bloque de la partida")

    def key_go(self, d):
        if self.view == "select" and self.conf["rec_view"] == "carrusel" and not self.conf["compact"]:
            self.recs.go(d)

    # ---------- cambios de tamaño: solo se rehace lo que depende del ancho ----------
    def layout_main(self, W=None):
        """El contenido se centra y no pasa de un ancho máximo: en pantallas grandes la información queda junta, no en los extremos."""
        try:
            W = W or self.root.winfo_width()
            dw = self.dock_dw if self.dock_open else 0
            avail = max(300, W - dw)
            mw = int(self.main._apply_widget_scaling(MAX_W))
            w = min(avail, mw)
            tk.Place.place_configure(self.main, x=(avail - w) // 2, y=0, relwidth=0, width=w, relheight=1.0)
            mode = self.conf.get("rail_mode", "auto")   # «auto»: con la ventana ancha la barra lateral enseña también los nombres
            self.tab_seg.set_expanded(mode == "nombres" or (mode == "auto" and w / self.kit.scale_px() >= 900))
        except Exception:
            pass

    def on_resize(self, e):
        if self.docking and time.time() - getattr(self, "dock_t0", 0) > 2.5:   # la animación del panel dura menos de un segundo: si sigue «en curso», se quedó colgada
            self.docking = False
        if e.widget is self.root and not self.docking:
            self.layout_main(e.width)
            if getattr(self, "_gs", None):
                self.root.after_cancel(self._gs)
            self._gs = self.root.after(1500, self.save_geometry)  # al dejar de moverla o cambiarle el tamaño
        if e.widget is self.root and not self.docking and abs(e.width - self.last_w) > 24:
            self.last_w = e.width
            if self._rs:
                self.root.after_cancel(self._rs)
            self._rs = self.root.after(180, self.after_resize)

    def after_resize(self):
        self._rs = None
        try:   # el panel de ajustes marcado como abierto pero sin verse: el contenido no puede seguir reservándole sitio
            if self.dock_open and not self.docking and not self.hidden() and (self.dock is None or not self.dock.winfo_ismapped()):
                self.dock_open = False
                self.dock_inside = False
        except Exception:
            pass
        self.layout_main()
        self.update_link()
        self.root.update_idletasks()  # el ancho del cuerpo debe ser el ya colocado, no el anterior
        if self.view == "select" and self.ctx["r"]:
            self.kit.anim = False
            self.recs.resized(self.make_ctx()["width"])
            try:
                self.jump.refresh(self.ctx)   # al estrechar o ensanchar la ventana la barra «Ir a» pasa a una o dos filas
            except Exception:
                nucleo.log_exc("Barra Ir a")
        elif self.view in ("matchup", "history", "pool", "data", "idle", "game", "ficha"):
            self.refresh_current()




    def update_link(self):
        ok = self.ctx["linked"]
        try:   # el botón de actualizar acorta o alarga su texto al cambiar el ancho de la ventana
            if self.update_info and not self.installing and self.update_btn.winfo_ismapped() and str(self.update_btn.cget("state")) == "normal":
                self.update_btn.configure(text=self.update_text())
        except Exception:
            pass
        self.fit_version_label()
        try:   # ventana estrecha o interfaz al 115–130 %: el texto largo no cabía en la cabecera y salía cortado
            lw = self.root.winfo_width() / self.kit.scale_px()
        except Exception:
            lw = 999
        small = lw < 540
        if lw < ANCHO_MIN_ASPECTO:   # sin sitio en la cabecera: el cambio de aspecto sigue en Ajustes
            self.aspecto_btn.pack_forget()
        elif not self.aspecto_btn.winfo_ismapped():
            self.aspecto_btn.pack(side="right", padx=(0, 8), after=self.ayuda_btn)
        txt = ("●  Conectado" if small else "●  Conectado a LoL") if ok else ("●  Sin cliente" if small else "●  Esperando al cliente")
        self.link_lbl.configure(text="●" if lw < 460 else txt,   # muy estrecho: solo el punto de color (verde conectado, ámbar sin cliente)
                                text_color=PAL["good"] if ok else PAL["warn"])

    def update_footer(self):
        meta = nucleo.read_json(core.opgg_path(self.conf), {})
        age = f"op.gg · actualizado hace {(time.time() - meta['ts']) / 3600:.0f} h" if meta.get("ts") else ""
        st = self.status_text or ""
        if age and st.startswith("op.gg actualizado: "):   # el mensaje de la última carga y la edad decían lo mismo dos veces: se juntan (y la edad no se queda vieja)
            age, st = f"{age} ({st[len('op.gg actualizado: '):]})", ""
        self.footer.configure(text="     ".join(x for x in (st, age) if x))






    # ---------- ajustes acoplados: la ventana se ensancha y ves el resultado en vivo ----------
    def set(self, key, value, recalc=False, redraw=True):
        self.conf[key] = value
        nucleo.save_conf(self.conf)
        self.apply_window()
        if key in ("accent", "theme", "scale", "color_theme", "style"):
            if key in ("color_theme", "style"):
                import temas
                if key == "color_theme":
                    self.conf["accent"] = temas.accent_for(value)   # cada tema trae su acento; luego se puede cambiar a mano
                    nucleo.save_conf(self.conf)
                temas.apply(self.conf)
            if key in ("color_theme", "style"):
                self.kit.fonts.clear()   # la tipografía puede cambiar con el tema (los looks traen la suya)
            if key == "scale":
                self.kit.fonts = {k_: v for k_, v in self.kit.fonts.items() if k_[0] != "tk"}
            self.kit.epoch += 1  # las secciones se reconstruyen con los colores y tamaños nuevos
            self.rebuild_ui(value if key == "theme" else None)
            return
        if recalc:
            self.cmds.put("recalc")
        if redraw:
            self.kit.anim = False
            self.refresh_current()























    def show_notes(self):
        """Ventana de novedades (la misma que sale al abrir una versión nueva)."""
        import novedades
        if getattr(self, "notes_win", None) is not None:
            try:
                if self.notes_win.w.winfo_exists():
                    self.notes_win.w.lift()
                    return
            except Exception:
                pass
        def done():
            self.notes_win = None
            self.conf["notes_seen"] = novedades.NOTES[0]["v"]
            nucleo.save_conf(self.conf)
        self.notes_win = novedades.NotesWindow(self, done)

    def show_notes_once(self):
        import novedades
        if novedades.unseen(self.conf):
            self.show_notes()

    def note_w(self):
        """Ancho para las notas del panel de ajustes: el del panel menos sus márgenes (antes era fijo y cortaba textos)."""
        try:
            if self.dock_dw <= 0:
                return 270
            return max(220, int(self.dock_dw / self.kit.scale_px()) - 90)
        except Exception:
            return 270

    def copy_diagnostics(self):
        extra = [f"Interfaz: escala {self.conf['scale']}, tema {self.conf['theme']}, ventana {self.root.winfo_width()}x{self.root.winfo_height()}, "
                 f"Windows {self.win_scale():.2f}x",
                 "Ajustes: " + ", ".join(f"{k}={'sí' if self.conf.get(k, d) else 'no'}" for k, d in
                                          (("live_enabled", True), ("buy_alert", True), ("done_alert", True), ("alert_baron", True), ("alert_drake", True), ("alert_grubs", True), ("alert_herald", True), ("meta_enabled", True), ("auto_update", True), ("auto_install", True), ("animations", True), ("beep", True)))]
        txt = core.diagnostics(extra)
        self.root.clipboard_clear()
        self.root.clipboard_append(txt)
        self.status("Informe copiado: pégalo donde pidas ayuda.")

    def choose_lol_dir(self):
        """Carpeta de LoL a mano, para instalaciones fuera de la ruta normal. Solo se guarda si parece de verdad la carpeta de League of Legends."""
        from tkinter import filedialog
        d = filedialog.askdirectory(title="Elige la carpeta de League of Legends (la que tiene LeagueClient.exe)", mustexist=True)
        if not d:
            return
        d = os.path.normpath(d)
        if not any(os.path.exists(os.path.join(d, n)) for n in ("LeagueClient.exe", "lockfile", "Game")):
            messagebox.showwarning(APP_NAME, "Esa carpeta no parece la de League of Legends (no tiene LeagueClient.exe). No se ha cambiado nada.")
            return
        self.conf["lol_path"] = d
        nucleo.save_conf(self.conf)
        self.status("Carpeta de LoL guardada. LOL-E la usará al buscar el cliente.")

    def open_log(self):
        p = nucleo.ruta("error.log")
        if os.path.exists(p):
            os.startfile(p)
        else:
            self.status("No hay errores registrados.")

    def clear_cache(self):
        if not messagebox.askyesno(APP_NAME, "Se borrarán las imágenes descargadas (arte, emblemas, iconos de invocador), los "
                                   "enfrentamientos guardados y el meta. Se volverán a descargar cuando hagan falta. "
                                   "Tu historial no se toca.\n\n¿Borrar?"):
            return
        for sub in ("splash", "matchups", "emblems", "profileicons", "sounds"):
            shutil.rmtree(nucleo.ruta(sub), ignore_errors=True)
        try:
            os.remove(nucleo.ruta("meta.json"))
        except OSError:
            pass
        self.kit.icons.clear()
        self.kit.heroes.clear()
        self.status("Caché borrada. Se descargará de nuevo al hacer falta.")

    def reset_settings(self):
        if not messagebox.askyesno(APP_NAME, "Se restablecerán la apariencia, la vista, los filtros, el sonido y el estilo de "
                                   "recomendación. No se borra tu historial. LOL-E se cerrará para aplicar los cambios: "
                                   "vuelve a abrirlo.\n\n¿Restablecer?"):
            return
        keep = ("lol_path", "update_url", "opgg_region", "opgg_name", "opgg_tag")
        for key, val in nucleo.DEFAULT_CONF.items():
            if key not in keep:
                self.conf[key] = copy.deepcopy(val)
        self.conf["weights"] = dict(nucleo.PRESETS["equilibrado"])
        nucleo.save_conf(self.conf)
        self.close()
