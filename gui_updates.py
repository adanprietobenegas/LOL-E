"""Buscar, descargar e instalar versiones nuevas, el aviso de parche y la petición del recuento anónimo de usos. Es un trozo de `GUI` (usa `self`)."""
import os, threading, time, tkinter.messagebox as messagebox
import nucleo
import parche
import stats
import updater
from lol_advisor import APP_NAME, APP_VERSION
from ui_kit import PAL, res



class ActualizacionesMixin:
    # ---------- actualizaciones ----------
    UPDATE_EVERY = 3600 * 1000         # se vuelve a mirar cada hora: quien deja LOL-E abierto también se actualiza (con 3 h hubo que reiniciarla a mano)

    BUSY = ("Matchmaking", "ReadyCheck", "ChampSelect", "GameStart", "InProgress", "Reconnect", "PreEndOfGame", "EndOfGame", "WaitingForStats")   # al acabar, LOL-E aún espera el cambio de PL y analiza la partida

    def busy(self):
        """¿Hay cola, selección, partida o cierre de partida en curso? Con eso no se instala nada: el instalador cierra la app."""
        return self.advisor == "select" or self.ctx.get("phase") in self.BUSY or (self.ctx.get("plan") or {}).get("state") in ("select", "game")

    installing = False

    def patch_check(self):
        """Mira si Riot ha publicado un parche nuevo (la lista de notas, ligera) y, si es así, deja un punto de aviso en «Parche» y precarga sus notas.
        La primera vez que se ejecuta solo apunta cuál es el último: no avisa de lo que ya existía. Con una partida en marcha espera."""
        if not parche.ACTIVO:
            return
        if self.running and not self.installing:
            if self.ctx.get("phase") in self.BUSY or self.advisor == "select":
                self.root.after(30 * 60 * 1000, self.patch_check)
                return

            def go():
                try:
                    import parche
                    vs = parche.versions(nucleo.CACHE, force=True)
                    if vs:
                        self.patch_view.versions = vs
                        seen = self.conf.get("parche_visto")
                        is_new = bool(seen and seen != vs[0])
                        if not seen:
                            self.q.put(("parche_seen", vs[0]))   # primera vez: solo se apunta cuál es el último, sin avisar
                        elif seen != vs[0]:
                            self.q.put(("parche_new",))
                            if self.__dict__.get("_patch_told") != vs[0]:
                                self._patch_told = vs[0]
                                tuyo = nucleo.publico(nucleo.parche_juego())
                                sigue = f" Tu juego sigue en el {tuyo} hasta que se actualice." if nucleo.juego_atrasado() and tuyo else ""
                                self.status(f"Hay un parche nuevo: {vs[0]}. Sus notas oficiales están en «Parche».{sigue}")
                        try:
                            fresh = parche.load(nucleo.CACHE, vs[0], latest=vs[0])   # precarga: al abrir la pantalla ya están
                            if isinstance(fresh, dict):
                                self.patch_view.notes[vs[0]] = fresh   # y si Riot corrigió las notas del parche actual, se ven sin reiniciar
                                if is_new and self.__dict__.get("_patch_told_mine") != vs[0]:
                                    names = self.patch_view.touched_mine(fresh)
                                    if names:   # lo que más le importa a quien juega: si el parche toca a sus campeones
                                        self._patch_told_mine = vs[0]
                                        self.status(f"Parche {vs[0]}: las notas afectan a {len(names)} de tus campeones ({', '.join(names[:4])}{'…' if len(names) > 4 else ''}). Míralo en «Parche».")
                        except Exception:
                            pass
                except Exception:
                    nucleo.log_exc("Comprobar parche nuevo")
            threading.Thread(target=go, daemon=True).start()
        self.root.after(3 * 3600 * 1000, self.patch_check)

    def _notas_de_tu_parche(self):
        """Las notas del parche que juegas (si Riot ya ha publicado otro, `patch_check` solo trae el nuevo)."""
        if not parche.ACTIVO:
            return
        try:
            tuyo = nucleo.publico(nucleo.parche_juego())
            vs = parche.versions(nucleo.CACHE)
            if tuyo in vs and tuyo != vs[0]:
                parche.load(nucleo.CACHE, tuyo, latest=vs[0])
                self.q.put(("parche",))
        except Exception:
            nucleo.soft_fail("Notas de tu parche")

    def patch_seen(self):
        """Se está mirando «Parche»: el aviso de parche nuevo ya está atendido."""
        vs = self.patch_view.versions
        if vs and self.conf.get("parche_visto") != vs[0]:
            self.conf["parche_visto"] = vs[0]
            nucleo.save_conf(self.conf)
        self.tab_seg.set_badge("Parche", False)

    # ---------- cuenta anónima de instalaciones (voluntaria; ver stats.py) ----------
    def maybe_ask_stats(self):
        """Pregunta una sola vez si quiere contar su instalación. Solo si hay servidor, nunca durante cola, selección ni partida, y «No, gracias» es lo destacado."""
        if not self.running or not stats.more_asks(self.conf):
            return
        if not stats.should_ask(self.conf):
            self.root.after(6 * 3600 * 1000, self.maybe_ask_stats)   # aún no ha pasado la semana desde la última vez
            return
        if self.busy() or getattr(self, "notes_win", None) is not None:
            self.root.after(5 * 60 * 1000, self.maybe_ask_stats)
            return
        import ui_stats
        self.conf["stats_asked"] = int(self.conf.get("stats_asked") or 0) + 1
        self.conf["stats_ask_t"] = time.time()
        nucleo.save_conf(self.conf)
        ui_stats.ConsentWindow(self, self.stats_answer, last=self.conf["stats_asked"] >= stats.MAX_ASKS)

    def stats_answer(self, res):
        """Respuesta de la ventana de permiso: «yes», «later» (ya está anotado cuándo; se vuelve a preguntar en una semana, hasta 3 veces) o «never»."""
        if res == "yes":
            self.stats_set(True)
        elif res == "never":
            self.stats_set(False)
        else:
            if stats.more_asks(self.conf):
                self.root.after(6 * 3600 * 1000, self.maybe_ask_stats)
            else:
                self.conf["stats_optin"] = False   # tercera vez sin aceptar: no se pregunta más (sigue disponible en Ajustes › Privacidad)
                nucleo.save_conf(self.conf)

    def stats_set(self, on):
        """Aplica la decisión del usuario (ventana de permiso o interruptor de Ajustes)."""
        if on:
            self.conf["stats_optin"] = True
            self.conf["stats_id"] = self.conf.get("stats_id") or stats.new_id()
            self.conf["stats_last"] = 0
            nucleo.save_conf(self.conf)
            threading.Thread(target=lambda: stats.ping(self.conf, APP_VERSION, save=nucleo.save_conf), daemon=True).start()
            self.status("Gracias: LOL-E avisará una vez al día, de forma anónima, de que está instalada.")
        else:
            old = {"stats_id": self.conf.get("stats_id") or ""}
            self.conf["stats_optin"], self.conf["stats_id"], self.conf["stats_last"] = False, "", 0
            nucleo.save_conf(self.conf)
            if old["stats_id"]:
                threading.Thread(target=lambda: stats.forget(old), daemon=True).start()   # el servidor borra el registro de esta instalación
            self.status("Hecho: no se enviará nada y se ha pedido borrar el registro de esta instalación.")

    def stats_tick(self):
        """Cada rato mira si toca avisar (una vez al día como mucho), fuera de cola, selección y partida."""
        try:
            if stats.enabled() and self.running and not self.busy() and stats.due(self.conf):
                threading.Thread(target=lambda: stats.ping(self.conf, APP_VERSION, save=nucleo.save_conf), daemon=True).start()
        except Exception:
            nucleo.log_exc("Aviso anónimo de instalación")
        self.root.after(30 * 60 * 1000, self.stats_tick)

    def report_failed_update(self):
        """Si la actualización anterior no llegó a completarse (el instalador falló con la app ya cerrada), se dice y se anota en el registro."""
        to = updater.check_pending(nucleo.CACHE, APP_VERSION)
        if to:
            nucleo.diag(f"La actualización a la {to} no se completó (se sigue en la {APP_VERSION})")
            self.status(f"La actualización a la {to} no se completó. Pulsa «Actualizar» para reintentarla; si sigue fallando, descarga LOL-E de nuevo desde GitHub.")

    def apply_update(self, path, forced=False):
        """Lanza el instalador ya descargado y comprobado. Si mientras se descargaba empezó una cola o una partida, espera (salvo si lo pidió el usuario con el botón).
        Si el instalador no se puede lanzar (antivirus, archivo borrado), la app sigue abierta y lo dice."""
        if not forced and self.busy():
            self.status("Actualización descargada: se instalará cuando acabe la partida o la cola.")
            if not getattr(self, "_apply_wait", None):   # un solo reintento pendiente: dos avisos de «descargada» no deben lanzar el instalador dos veces
                def again():
                    self._apply_wait = None
                    self.apply_update(path, forced)
                self._apply_wait = self.root.after(120000, again)
            return
        try:
            updater.mark_pending(nucleo.CACHE, path)
            updater.install(path)
        except Exception as e:
            try:
                os.remove(updater.pending_file(nucleo.CACHE))   # no se llegó a lanzar: ya se avisa aquí, no hace falta el aviso de «no se completó» al volver a abrir
            except OSError:
                pass
            self.installing = False
            self.update_btn.configure(state="normal", text=self.update_text())
            self.status(f"No se pudo lanzar el instalador ({type(e).__name__}). Pulsa «Actualizar» para reintentarlo; si sigue fallando, descarga LOL-E de nuevo desde GitHub.")
            nucleo.diag(f"Actualización: no se pudo lanzar {path}: {type(e).__name__} {e}")
            return
        self.root.after(800, self.close)   # el instalador reabre LOL-E al terminar
        self.close()

    def auto_check(self):
        if self.conf["auto_update"] and self.conf["update_url"] and not self.installing:
            self.check_updates(False)
        self.root.after(self.UPDATE_EVERY, self.auto_check)

    def auto_install(self, info):
        """Instala la versión nueva sin preguntar. Solo con la ventana en reposo: si hay cola, selección o partida, espera y vuelve a probar."""
        if self.installing or not self.running:
            return
        if self.busy():
            if not getattr(self, "_install_wait", None):   # un solo reintento pendiente (cada comprobación de 3 h añadía otra cadena)
                def again():
                    self._install_wait = None
                    self.auto_install(info)
                self._install_wait = self.root.after(120000, again)
            return
        self.installing = True
        self.status(f"Actualizando LOL-E a la versión {info['version']}…")

        def go():
            try:
                path = updater.download(info)
                self.q.put(("update_ready", path, False))
            except Exception as e:
                self.installing = False
                self.status(f"No se ha podido actualizar solo ({e}). Pulsa «Actualizar» cuando quieras.")
                self.update_fails = getattr(self, "update_fails", 0) + 1
                if self.update_fails <= 5:   # un fallo de red pasajero no deja la versión antigua hasta la próxima comprobación
                    self.q.put(("call", lambda: self.root.after(120000, lambda: self.auto_install(info))))   # Tk solo desde su hilo
        threading.Thread(target=go, daemon=True).start()

    def ver_note(self, text, color="dim", ms=8000):
        """Mensaje junto al número de versión (resultado de buscar actualizaciones); a los pocos segundos vuelve a ser solo «vX.Y.Z»."""
        lab = getattr(self, "ver_lbl", None)
        if lab is None:
            return
        try:
            lab.configure(text=f"v{APP_VERSION}" + (f"  ·  {text}" if text else ""), text_color=PAL[color])
            self._ver_seq = getattr(self, "_ver_seq", 0) + 1
            n = self._ver_seq
            if text and ms:
                self.root.after(ms, lambda: n == self._ver_seq and self.ver_note("", "dim"))
        except Exception:
            pass

    def check_updates(self, manual):
        if manual:
            if self.__dict__.get("_checking"):
                return
            self._checking = True
            self.ver_note("buscando…", "info", 0)
        def go():
            try:
                info = updater.check(self.conf["update_url"], APP_VERSION)
                self.q.put(("update", info, None, manual))
            except Exception as e:
                self.q.put(("update", None, str(e), manual))
        threading.Thread(target=go, daemon=True).start()
        if manual:
            self.status("Buscando actualizaciones…")

    def on_update(self, info, err, manual):
        if manual:
            self._checking = False
        if err:
            # también en la comprobación automática: antes fallaba en silencio y no se reintentaba hasta 3 horas después
            self.status(f"No se ha podido comprobar si hay actualizaciones: {err}")
            if manual:
                sin_red = any(x in str(err).lower() for x in ("urlopen", "getaddrinfo", "timed out", "connection", "winerror", "curl"))
                self.ver_note("sin conexión con el servidor de actualizaciones" if sin_red else "no se pudo comprobar (ver el pie de la ventana)", "warn")
            self.update_fails = getattr(self, "update_fails", 0) + 1
            if not manual and self.update_fails <= 5:
                self.root.after(120000, lambda: self.check_updates(False))
            return
        self.update_fails = 0
        if info is None:
            self.update_info = None   # puede que retiraran la versión nueva: el botón ya no tiene a qué llevar
            if not self.installing:
                self.update_btn.pack_forget()
                self.fit_version_label()
            if manual:
                self.status(f"Estás al día: la versión {APP_VERSION} es la más reciente.")
                self.ver_note("al día ✓", "good")
            return
        if manual:
            self.ver_note(f"hay una nueva: {info['version']}", "info")
        self.update_info = info
        self.show_update_button()
        self.status(f"Hay una versión nueva: {info['version']}")
        if self.conf.get("auto_install", True) and not manual:
            self.auto_install(info)

    def confirm_update(self):
        info = self.update_info
        if not info:
            return
        if self.installing:   # ya se está descargando o esperando a que acabe la cola/partida: una segunda descarga pisaría el archivo; antes el botón no decía nada y parecía roto
            self.status("La actualización ya está en marcha: se instalará en cuanto no haya cola, selección ni partida en curso.")
            self.ver_note("actualización en marcha…", "info")
            return
        notes = info.get("notes", "")
        aviso = "\n\nOJO: hay una cola, una selección o una partida en curso. LOL-E se cerrará durante unos segundos: mejor espera a que acabe." if self.busy() else ""
        if not messagebox.askyesno(APP_NAME, f"Hay una versión nueva de {APP_NAME}: {info['version']}.\n\n{notes}\n\n"
                                   "Se descargará el instalador, se comprobará su huella de seguridad y LOL-E se cerrará para "
                                   f"actualizarse. Tus datos y ajustes se conservan.{aviso}\n\n¿Actualizar ahora?"):
            return
        self.installing = True
        self.update_btn.configure(state="disabled", text="Descargando…")

        def go():
            try:
                path = updater.download(info, lambda f: self.status(f"Descargando la actualización… {f:.0%}"))
                self.q.put(("update_ready", path, True))
            except Exception as e:
                self.installing = False
                self.status(f"No se ha podido actualizar: {e}")
                self.q.put(("update_fail",))
        threading.Thread(target=go, daemon=True).start()

    # ---------- enlace, pie y volumen ----------
    def update_text(self):
        """El texto del botón de actualizar: completo si cabe y corto («↑ 1.36.8») en una ventana estrecha, para que no se quede sin sitio en la cabecera."""
        v = (self.update_info or {}).get("version", "")
        try:
            lw = self.root.winfo_width() / self.kit.scale_px()
        except Exception:
            lw = 999
        return (f"↑ {v}" if lw < 760 else f"Actualizar a {v}").strip()

    def show_update_button(self):
        """Pone el botón de actualizar en la cabecera con prioridad: antes que el indicador de conexión y el volumen, que son los que ceden sitio."""
        self.update_btn.configure(text=self.update_text())
        self.update_btn.pack(side="right", padx=(0, 12), before=self.link_lbl)
        self.fit_version_label()

    def fit_version_label(self):
        """El número de versión se esconde cuando hay una actualización y la ventana es muy estrecha: el botón ya dice la versión nueva y los dos se pisaban."""
        try:
            lw = self.root.winfo_width() / self.kit.scale_px()
            hide = bool(self.update_info) and self.update_btn.winfo_ismapped() and lw < 600
            if hide and self.ver_lbl.winfo_ismapped():
                self.ver_lbl.pack_forget()
            elif not hide and not self.ver_lbl.winfo_ismapped():
                self.ver_lbl.pack(side="left", padx=(8, 0), pady=(8, 0))
        except Exception:
            pass
