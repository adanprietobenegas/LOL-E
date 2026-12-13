"""Los eventos que el hilo del bucle manda a la ventana (`handle_event` y un método `_ev_<tipo>` por cada uno). Es un trozo de `GUI` (usa `self`)."""
import threading
import estabilidad
import time
import nucleo
import observador
import patrones
import players



class EventosMixin:
    def handle_event(self, ev, kind):
        """Reparte un evento del hilo del bucle a su método `_ev_<tipo>` (un tipo desconocido no hace nada)."""
        fn = getattr(self, "_ev_" + str(kind), None)
        if fn is not None:
            t0 = time.perf_counter()
            fn(ev)
            dt = time.perf_counter() - t0
            observador.repintado(kind, dt)
            if dt > 0.4:   # medir dónde se va el tiempo de la ventana (visto: el resumen tardó ~20 s en una partida real y no sabíamos qué evento era)
                nucleo.diag(f"Evento «{kind}» tardó {dt:.1f} s en la ventana")

    def _ev_show(self, ev):
        _, session, r, got = ev
        self.ctx.update(session=session, r=r, got=got)
        first = self.advisor != "select"
        self.advisor = "select"
        if first:
            self.new_cycle()   # selección nueva: lo de la partida anterior ya no vale (rival elegido a mano, jugadores, marcador, plan…)
            self.opp_choice = 0
            self.ctx["roster"], self.ctx["roster_pl"] = None, {}
            self._sel_medir = {"desde": time.monotonic(), "primera": None, "intentos": 0}
            self._orden_recs = []
        try:
            r["orden_ui"] = self._orden_recs = estabilidad.estabilizar(r, getattr(self, "_orden_recs", []))   # los casi empatados no se cambian de sitio a cada gesto de otros
        except Exception:
            nucleo.log_exc("Estabilizar recomendados")
        observador.seleccion(r)
        self.apply_opp(r)
        self.update_plan(r)
        self.infer_lane_opp()
        if first and self.page != "asesor":   # empieza la selección: se abre sola aunque estés en otra pestaña (después puedes ir donde quieras)
            self.show_selection_tab()
        self.apply_window()
        if first and self.conf.get("topmost_mode", "seleccion") != "nunca":
            try:
                if self.root.state() == "iconic":
                    self.root.deiconify()  # empieza la selección: la ventana vuelve para que la veas
            except Exception:
                pass
        turn = r.get("turn")
        self.kit.anim = first or turn != self.last_turn  # solo se anima al empezar o al cambiar tu turno: no en cada gesto de otros
        self.last_turn = turn
        self.apply_page()
        self.kit.anim = False

    def _ev_idle(self, ev):
        self.ctx.update(info=ev[1], msg=ev[2], players={})
        reconectando = (ev[2] or "").startswith("Conectado") and self.ctx.get("phase") in ("InProgress", "GameStart", "Reconnect")   # el cliente volvió en plena partida: el marcador y los avisos de compra siguen valiendo
        if ev[2] and "Partida en curso" not in ev[2] and not reconectando:
            self.ctx["live"] = None   # fuera de la partida el marcador en vivo ya no vale
            self.new_game_alerts()
        self.advisor = "idle"
        self._sel_medir = None
        self.apply_window()  # fuera de la selección se comporta como cualquier otra ventana (Alt+Tab)
        # el repintado entero (0,7-1,2 s al acabar la partida) va en un segundo paso: la ventana responde ya y la pantalla se rehace a continuación
        try:
            self.root.after(30, self._pintar_idle)
        except Exception:
            self._pintar_idle()

    def _pintar_idle(self):
        if self.advisor != "idle":   # empezó otra selección entre medias: la pinta su propio evento
            return
        self.kit.anim = True
        self.apply_page()
        self.kit.anim = False

    def _ev_players(self, ev):
        self.ctx["players"] = ev[1]
        if self.view == "select":
            self.infer_lane_opp()
            cx = self.make_ctx()
            for sec in (self.turn, self.lobby, self.enemies, self.draft):
                sec.refresh(cx)

    def _ev_call(self, ev):
        ev[1]()

    def _ev_roster(self, ev):
        self.on_roster(ev[1])

    def _ev_roster_prog(self, ev):
        lab = getattr(self.game_view, "roster_lbl", None)
        try:
            if lab is not None and lab.winfo_exists():
                lab.configure(text=f"Leyendo perfiles… {ev[1]} de {ev[2]}")
        except Exception:
            pass

    def _ev_roster_pl(self, ev):
        self.ctx["roster_pl"] = ev[1]
        if self.view == "game":
            self.game_view.refresh_later()

    def _ev_live(self, ev):
        self.note_unknown_items(ev[1])
        self.ctx["live"] = ev[1]
        observador.partida(ev[1])
        self.ctx["live_at"] = time.time()
        self.fix_opp_live(ev[1])
        self.game_alerts(ev[1])
        full = players.complete_roster(self.ctx.get("roster"), ev[1])
        if full:
            self.add_missing_players(full)
        if self.view == "game" and (self.ctx.get("plan") or {}).get("state") != "done":
            if self.hidden():   # ventana minimizada: no se repinta nada (el PC es del juego); al volver se pinta de una vez
                self._live_pending = True
            else:
                self.game_view.on_live(self.make_ctx())

    def _ev_live_aug(self, ev):
        self.ctx["live_aug"] = ev[1]
        if self.view == "game":
            self.game_view.refresh_later()

    def _ev_status(self, ev):
        self.status_text = ev[1]
        self.update_footer()

    def _ev_link(self, ev):
        self.ctx["linked"] = ev[1]
        self.update_link()
        if ev[1]:   # análisis pedidos sin cliente (p. ej. desde «Tu última partida»): se vuelven a pedir ahora
            gv = self.game_view
            waiting = [k_ for k_, v_ in gv.data.items() if v_ in ("cargando", "no")]
            for k_ in waiting:
                del gv.data[k_]
            if waiting:
                gv.sig = None
        if not ev[1]:
            self.ctx["phase"], self.band_sig = None, None   # sin cliente no hay cola ni partida que anunciar
        if not ev[1] and self.advisor == "select":
            self.leave_select()
        if self.view == "idle":
            self.refresh_current()

    def _ev_assets(self, ev):
        self.kit.epoch += 1  # llegaron imágenes: lo que las usa se repinta una vez
        self.refresh_current()

    def _ev_splash(self, ev):
        if not (self.view == 'select'):
            return
        self.recs.render()

    def _ev_analysis(self, ev):
        patrones.reset(nucleo.CACHE)   # hay una partida analizada más: el objetivo y la cuenta de la semana se recalculan ya
        if self.view == "idle":
            self.refresh_current()   # la tarjeta «Tu última partida» puede estar esperando los PL
        pl = self.ctx.get("plan")
        if ev[2] and pl and pl.get("state") == "done" and self.page == "partida" and self.game_view.tab != "Análisis":
            self.game_view.tab, self.game_view.gid = "Análisis", ev[1]   # acabó la partida: se enseña su análisis solo
        self.game_view.on_data(ev[1], ev[2])

    def _ev_pl(self, ev):
        """Han llegado los PL de la partida cuyo análisis ya se veía: se repinta donde salen, sin cambiar de pantalla ni de pestaña."""
        if self.view == "idle":
            self.refresh_current()
        elif self.view == "game" and self.game_view.gid == ev[1]:
            self.game_view.refresh_later()

    def _ev_game_data(self, ev):
        self.game_view.on_vs()

    def _ev_phase(self, ev):
        self.on_phase(ev[1])

    def _ev_recs_data(self, ev):
        if not (self.view == 'select'):
            return
        self.recs.render()
        self.counter_picks.refresh(self.make_ctx())

    def _ev_matchup(self, ev):
        if not (self.view == 'matchup'):
            return
        self.matchup_view.update(self.make_ctx())

    def _ev_history(self, ev):
        self.history_view.data_changed()
        self.pool_view.data_changed()

    def _ev_parche(self, ev):
        self.patch_view.data_changed()

    def _ev_parche_juego(self, ev):
        """El cliente ha dicho su parche y no era el que se daba por actual: objetos, runas y notas de ese parche, y repintar."""
        import augments
        augments.catalog.fresh = False   # las mejoras nuevas se vuelven a pedir al cliente
        threading.Thread(target=self._load_items, daemon=True).start()
        threading.Thread(target=self._notas_de_tu_parche, daemon=True).start()
        self.kit.epoch += 1
        self.patch_view.data_changed()
        self.refresh_current()

    def _ev_parche_new(self, ev):
        self.tab_seg.set_badge("Parche", True)

    def _ev_parche_seen(self, ev):
        self.conf["parche_visto"] = ev[1]
        nucleo.save_conf(self.conf)

    def _ev_update(self, ev):
        self.on_update(ev[1], ev[2], ev[3])

    def _ev_update_fail(self, ev):
        self.update_btn.configure(state="normal", text=self.update_text())

    def _ev_update_ready(self, ev):
        self.apply_update(ev[1], ev[2] if len(ev) > 2 else False)
