"""El panel lateral de ajustes («dock») de la ventana: abrirlo, cerrarlo con animación y construirlo. Es un trozo de `GUI` (usa `self`)."""
import os, threading, time, tkinter as tk, tkinter.messagebox as messagebox
import customtkinter as ctk
import lol_advisor as core
import nucleo
import pantallas
import pistas as pistas_mod
import sounds
import stats
from lol_advisor import APP_NAME, APP_VERSION
from ui_kit import REC_VIEWS, ACCENTS, PAL, THEMES, calm, res

DOCK_W = 360   # ancho del panel lateral


class DockMixin:
    def toggle_dock(self):
        self.close_dock() if self.dock_open else self.open_dock()

    def dock_px(self):
        try:
            return int(self.dock._apply_widget_scaling(DOCK_W))
        except Exception:
            return int(DOCK_W * self.conf["scale"] * self.win_scale())

    def prebuild_dock(self):
        if self.dock is None and self.running:
            self.build_dock()

    def open_dock(self):
        if self.docking or self.dock_open:
            return
        if self.dock is None:
            self.build_dock()
        self.root.update_idletasks()
        W, H, X, Y = self.root.winfo_width(), self.root.winfo_height(), self.root.winfo_x(), self.root.winfo_y()
        vx, _vy, vw, _vh = self.virtual_screen()
        screen_w = vx + vw - 16   # el borde derecho de TODOS los monitores (el principal solo medía el primero)
        dw = self.dock_px()
        if self.root.state() == "zoomed" or W + dw > screen_w:
            self.slide_inside(W, dw, True)  # maximizada o sin sitio: la ventana no cambia, el contenido se estrecha
            return
        X1 = min(X, max(vx, screen_w - (W + dw)))
        self.dock_inside = False
        tk.Place.place_configure(self.main, x=0, y=0, relwidth=0, width=W, relheight=1.0)  # el contenido no se recoloca
        tk.Place.place_configure(self.dock, x=W, y=0, width=dw, relheight=1.0)
        self.dock.lift()
        self.dock_open, self.docking, self.dock_dw = True, True, dw
        self.dock_t0 = time.time()

        def done():
            tk.Place.place_configure(self.dock, relx=1.0, x=-dw, y=0, width=dw, relheight=1.0)
            self.layout_main(W + dw)
        self.animate_window(W, W + dw, H, X, X1, Y, 0, done)

    def slide_inside(self, W, dw, opening):
        """Panel dentro de la ventana actual (por ejemplo maximizada): entra deslizando y el contenido se estrecha una sola vez."""
        n = 9 if self.kit.anim_on() else 1
        if opening:
            dw = min(dw, max(300, W // 2))
            self.dock_dw, self.dock_inside, self.dock_open = dw, True, True
            tk.Place.place_configure(self.dock, relx=1.0, x=0, y=0, width=dw, relheight=1.0)
            self.dock.lift()
        else:
            dw = self.dock_dw
            self.dock_open = False
            self.layout_main()  # el contenido recupera su ancho
        self.docking = True
        self.dock_t0 = time.time()

        def step(i=0):
            t = 1 - (1 - (i + 1) / n) ** 3
            tk.Place.place_configure(self.dock, relx=1.0, x=-int(dw * (t if opening else 1 - t)), y=0, width=dw, relheight=1.0)
            if i + 1 < n:
                self.root.after(14, lambda: step(i + 1))
                return
            if opening:
                self.layout_main()
            else:
                tk.Place.place_forget(self.dock)
                self.dock_inside = False
            self.docking = False
            self.root.after(60, self.after_resize)
        step()

    def close_dock(self):
        if self.docking or not self.dock_open:
            return
        if self.dock_inside:
            self.slide_inside(self.root.winfo_width(), self.dock_dw, False)
            return
        W, H, X, Y = self.root.winfo_width(), self.root.winfo_height(), self.root.winfo_x(), self.root.winfo_y()
        dw = self.dock_dw
        tk.Place.place_configure(self.main, x=0, y=0, relwidth=0, width=W - dw, relheight=1.0)
        tk.Place.place_configure(self.dock, relx=0, x=W - dw, y=0, width=dw, relheight=1.0)
        self.dock_open, self.docking = False, True
        self.dock_t0 = time.time()

        def done():
            tk.Place.place_forget(self.dock)
            self.layout_main(W - dw)
        self.animate_window(W, W - dw, H, X, X, Y, 0, done)

    def animate_window(self, a, b, h, x0, x1, y, step, done, n=9):
        n = n if self.kit.anim_on() else 1
        t = 1 - (1 - (step + 1) / n) ** 3
        tk.Wm.geometry(self.root, f"{int(a + (b - a) * t)}x{h}+{int(x0 + (x1 - x0) * t)}+{y}")
        if step + 1 < n:
            self.root.after(14, lambda: self.animate_window(a, b, h, x0, x1, y, step + 1, done, n))
        else:
            done()
            self.docking = False
            self.last_w = self.root.winfo_width()

    def rebuild_ui(self, theme=None):
        """Tema, acento o tamaño nuevos: se rehace toda la interfaz (los widgets ligeros fijan su color al crearse)."""
        was_open = self.dock_open
        yview = 0.0
        try:
            yview = self.body._parent_canvas.yview()[0]
        except Exception:
            pass
        for w in (self.main, self.dock):
            if w is not None:
                w.destroy()
        self.dock, self.dock_open, self.docking, self.dock_inside, self.vol_sliders = None, False, False, False, []
        if theme:
            ctk.set_appearance_mode(theme)  # con la interfaz vieja ya destruida: no hay que recolorear miles de widgets
        self.kit.photos.clear()  # por si cambió la escala de la ventana
        self.root.configure(fg_color=PAL["bg"])
        self.view = None
        self.kit.anim = False
        self.build_shell()
        self.layout_main()
        self.build_views()
        self.show_view(self.effective_view())
        self.refresh_current()
        if was_open:
            self.build_dock()
        else:
            self.root.after(1500, self.prebuild_dock)  # los ajustes se preparan después, sin bloquear el cambio
        if was_open:
            self.root.update_idletasks()
            dw = self.dock_px()
            self.dock_dw, self.dock_open = dw, True
            tk.Place.place_configure(self.dock, relx=1.0, x=-dw, y=0, width=dw, relheight=1.0)
            self.dock.lift()
            self.layout_main()
            self.dock_inside = self.root.state() == "zoomed" or self.root.winfo_width() < dw * 2
        self.root.after(80, lambda: self.body._parent_canvas.yview_moveto(yview))
        self.root.after(200, self.after_resize)  # el ancho real solo se conoce una vez colocada la interfaz

    def refresh_dock(self):
        """Reconstruye el panel con el acento nuevo (sus controles se colorean al crearse)."""
        if self.dock is None:
            return
        old, was_open, dw = self.dock, self.dock_open, self.dock_dw
        self.build_dock()
        if was_open:
            tk.Place.place_configure(self.dock, relx=1.0, x=-dw, y=0, width=dw, relheight=1.0)
            self.dock.lift()
        old.destroy()
        self.vol_sliders = [s for s in self.vol_sliders if s.winfo_exists()]

    def build_dock(self):
        k, conf = self.kit, self.conf
        d = self.dock = ctk.CTkFrame(self.root, width=DOCK_W, corner_radius=0, fg_color=PAL["card"], border_width=1,
                                     border_color=PAL["border"])
        d.pack_propagate(False)
        head = k.frame(d)
        head.pack(fill="x", padx=24, pady=(16, 0))
        k.clbl(head, "Ajustes y datos", 20, "fg", True, True).pack(side="left")
        close = ctk.CTkButton(head, text="Cerrar", width=70, height=30, corner_radius=9, font=k.font(12), fg_color=PAL["card2"],
                              hover_color=PAL["card2"], text_color=PAL["fg"], command=self.close_dock)
        close.pack(side="right")
        k.smooth_btn(close, PAL["card2"], PAL["border"])
        k.clbl(d, "Los cambios se aplican al instante y se guardan solos.", 10, "dim", anchor="w", wraplength=self.note_w(),
               justify="left").pack(anchor="w", padx=24, pady=(2, 0))
        datos = ctk.CTkButton(d, text="Datos y fuentes de información  ›", height=34, corner_radius=10, font=k.font(12, True),
                              fg_color=PAL["card2"], hover_color=PAL["border"], text_color=PAL["fg"], anchor="w",
                              command=lambda: (self.close_dock(), self.set_page("Datos")))
        datos.pack(fill="x", padx=24, pady=(12, 0))
        finder = ctk.CTkEntry(d, placeholder_text="Buscar un ajuste…", height=32, font=k.font(12), fg_color=PAL["well"], border_color=PAL["edge"], text_color=PAL["fg"])
        finder.pack(fill="x", padx=24, pady=(8, 0))
        scroll = ctk.CTkScrollableFrame(d, fg_color="transparent", scrollbar_button_color=PAL["border"], scrollbar_button_hover_color=PAL["dim"])
        self.dock_scroll = scroll   # lo usan las capturas de prueba para paginar el panel
        try:
            scroll._scrollbar.configure(width=14)   # una barra que se vea y se pueda agarrar: la lista es larga
        except Exception:
            pass
        calm(getattr(scroll, "_scrollbar", None))
        scroll.pack(fill="both", expand=True, padx=8, pady=(4, 12))
        sc = scroll   # dónde van los controles: la sección abierta en cada momento (cada `section` cambia este destino)
        opened = dict(conf.get("ajustes_abiertos") or {"Apariencia": True, "Ventana y partida": True, "Acerca de": True})   # secciones desplegadas (se recuerdan); el resto, plegadas

        reg, flt = [], {"q": ""}   # las secciones, con los textos de lo que llevan (para el buscador), y lo que se está buscando
        none_lbl = k.clbl(scroll, "Ningún ajuste coincide con la búsqueda.", 11, "dim", anchor="w")

        def show(e):
            """Coloca (o esconde) una sección según la búsqueda: con texto, solo las que lo llevan y desplegadas; sin él, todas y como las dejaste."""
            q = flt["q"]
            hit = (not q) or q in e["title"].lower() or any(q in t.lower() for t in e["texts"])
            for w in (e["sep"], e["head"], e["grp"]):
                w.pack_forget()
            if not hit:
                return False
            e["sep"].pack(fill="x", padx=12, pady=(12, 0))
            e["head"].pack(anchor="w", padx=12, pady=(8, 4), fill="x")
            open_ = True if q else opened.get(e["title"])
            e["head"].configure(text=("▾  " if open_ else "▸  ") + e["title"].upper())
            if open_:
                e["grp"].pack(fill="x")
            return True

        def refilter(_e=None):
            flt["q"] = finder.get().strip().lower()
            none_lbl.pack_forget()
            shown = [show(e) for e in reg]
            if flt["q"] and not any(shown):
                none_lbl.pack(anchor="w", padx=16, pady=12)
            try:
                scroll._parent_canvas.yview_moveto(0)
            except Exception:
                pass
        finder.bind("<KeyRelease>", lambda _e: finder.after(150, refilter))
        self.dock_finder, self.dock_refilter = finder, refilter   # las capturas de prueba escriben en el buscador

        def section(text):
            """Una sección plegable: la lista de ajustes es larga, y así se ve el índice entero y se abre solo lo que se busca."""
            nonlocal sc
            e = {"title": text, "sep": ctk.CTkFrame(scroll, height=1, corner_radius=0, fg_color=PAL["border"]), "grp": k.frame(scroll),
                 "head": k.clbl(scroll, "", 11, k.acc, True, anchor="w"), "texts": []}
            reg.append(e)

            def toggle(_e=None):
                if flt["q"]:   # buscando: todo va desplegado, no se cambia lo guardado
                    return
                opened[text] = not opened.get(text)
                show(e)
                try:
                    conf["ajustes_abiertos"] = dict(opened)
                    nucleo.save_conf(conf)
                except Exception:
                    nucleo.log_exc("Guardar las secciones abiertas de Ajustes")
            e["head"].configure(cursor="hand2")
            e["head"].bind("<Button-1>", toggle)
            show(e)
            sc = e["grp"]

        def seen(text):
            """Apunta el texto de lo que lleva la sección actual, para que el buscador lo encuentre."""
            if reg:
                reg[-1]["texts"].append(text)

        def note(text):
            seen(text)
            k.clbl(sc, text, 10, "dim", wraplength=self.note_w(), justify="left", anchor="w").pack(anchor="w", padx=16, pady=(0, 4))

        def label(text):
            seen(text)
            k.clbl(sc, text, 11, "dim").pack(anchor="w", padx=12, pady=(8, 0))

        def seg(values, current, command):
            b = k.seg(sc, values, current, command)
            b.pack(fill="x", padx=12, pady=4)
            return b

        def switch(text, key, command=None):
            seen(text)
            var = ctk.BooleanVar(value=bool(conf[key]))
            ctk.CTkSwitch(sc, text=text, variable=var, font=k.font(12), progress_color=k.acc,
                          command=command or (lambda: self.set(key, var.get()))).pack(anchor="w", padx=12, pady=8)

        def button(text, cmd):
            seen(text)
            b = ctk.CTkButton(sc, text=text, font=k.font(12), fg_color=PAL["card2"], text_color=PAL["fg"], hover_color=PAL["card2"],
                              command=cmd)
            b.pack(fill="x", padx=12, pady=4)
            k.smooth_btn(b, PAL["card2"], PAL["border"])

        section("Apariencia")
        seg(list(THEMES), {v: k_ for k_, v in THEMES.items()}.get(conf["theme"], "Oscuro"),
            lambda v: self.set("theme", THEMES[v]))
        import temas
        label("Tema de color")
        self.rejilla_temas(sc, self.elegir_tema, apilado=True).pack(fill="x", padx=8, pady=2)
        cur_theme = conf.get("color_theme", temas.DEFAULT_THEME)
        if temas.is_look(cur_theme):
            note(f"«{cur_theme}»: " + temas.FORMA_LOOKS[cur_theme]["nota"] + " Es un look completo: trae su propia tipografía y estilo de tarjetas.")
        else:
            note("Paletas revisadas por contraste y daltonismo. Los looks (Terminal, Papel, Blueprint, Hextech, Arcade, Neón Tokio y Océano) cambian además la tipografía y la forma.")
            label("Estilo de las tarjetas")
            seg(temas.ESTILOS_NOMBRES, conf.get("style", temas.DEFAULT_STYLE), lambda v: self.set("style", v))
            note(temas.ESTILOS[conf.get("style", temas.DEFAULT_STYLE)]["nota"] + " Se combina con cualquier tema de color.")
        label("Color de acento")
        sw = k.frame(sc)
        sw.pack(anchor="w", padx=12, pady=(2, 0))
        for n, colr in ACCENTS.items():
            ctk.CTkButton(sw, text="", width=30, height=30, corner_radius=15, fg_color=colr, hover_color=colr, border_width=2,
                          border_color=PAL["border"], command=lambda n=n: self.set("accent", n)).pack(side="left", padx=4)
        label("Tamaño de la interfaz")
        cur = f"{round(conf['scale'] * 100)}%"
        seg(["90%", "100%", "115%", "130%"], cur if cur in ("90%", "100%", "115%", "130%") else "100%",
            lambda v: (ctk.set_widget_scaling(int(v[:-1]) / 100), self.set("scale", int(v[:-1]) / 100)))
        section("Ventana y partida")
        label("Barra lateral")
        rails = {"Automática": "auto", "Con nombres": "nombres", "Solo iconos": "iconos"}
        seg(list(rails), {v: k_ for k_, v in rails.items()}.get(conf.get("rail_mode", "auto"), "Automática"),
            lambda v: (self.set("rail_mode", rails[v], redraw=False), self.layout_main()))
        note("«Automática»: muestra los nombres si la ventana es ancha y solo iconos si es estrecha.")
        switch("Animaciones y transiciones", "animations")
        note("Desactívalas si prefieres cambios instantáneos o tu ordenador va justo.")
        label("Ventana siempre por encima de las demás")
        tops = {"Nunca": "nunca", "En la selección": "seleccion", "Siempre": "siempre"}
        seg(list(tops), {v: k_ for k_, v in tops.items()}.get(conf.get("topmost_mode", "seleccion"), "En la selección"),
            lambda v: self.set("topmost_mode", tops[v], redraw=False))
        note("«En la selección»: solo mientras eliges campeón; el resto del tiempo se comporta como cualquier ventana (Alt+Tab).")
        switch("Modo compacto (solo turno y lo recomendado)", "compact")
        switch("Datos en vivo durante la partida", "live_enabled")
        note("En «Partida», marcador, objetos y estado de los 10 jugadores. Lee la API local del propio juego (la de la tabla de puntuación); no toca la partida.")
        switch("Pistas la primera vez que veas cada cosa", "pistas")
        button("Abrir la vista rápida (segundo monitor)", lambda: self.vistazo.abrir())
        switch("Apuntar qué pantallas uso (solo en este PC)", "uso_local")
        button("Ver mi mapa de uso", lambda: self.ventana_uso.abrir())
        button("Volver a ver las pistas", lambda: (pistas_mod.reiniciar(self.conf), nucleo.save_conf(self.conf), self.status("Las pistas volverán a salir.")))

        section("Al abrir")
        starts = {"Última usada": "ultima", **{p.nombre: p.pagina for p in pantallas.activas() if p.pagina not in ("partida", "ficha")}}   # los nombres de la barra lateral
        label("Pantalla inicial")
        k.menu(sc, list(starts), {v: k_ for k_, v in starts.items()}.get(conf["start_tab"], "Última usada"),
               lambda v: self.set("start_tab", starts[v], redraw=False), 300).pack(anchor="w", padx=12, pady=2)

        section("Qué mostrar")
        switch("Tu equipo y el equipo rival", "show_teams")
        switch("Campeones baneados", "show_bans")

        section("Recomendaciones")
        label("Forma de verlas")
        seg(list(REC_VIEWS.values()), REC_VIEWS.get(conf["rec_view"], "Carrusel"),
            lambda v: self.set("rec_view", next((k for k, t in REC_VIEWS.items() if t == v), v.lower())))
        label("Cuántas mostrar")
        seg(["3", "4", "5", "6", "8"], str(conf["top_n"]), lambda v: self.set("top_n", int(v)))
        names = {v[0]: key for key, v in nucleo.PRESET_INFO.items()}
        label("Estilo")
        desc = k.clbl(sc, nucleo.PRESET_INFO[conf["preset"]][1], 11, "dim", wraplength=self.note_w(), justify="left")

        def pick(v):
            key = names[v]
            conf["weights"] = ({**nucleo.PRESETS["equilibrado"], **conf.get("custom_weights", {})} if key == "personalizado"
                               else dict(nucleo.PRESETS[key]))
            desc.configure(text=nucleo.PRESET_INFO[key][1])
            self.set("preset", key, True, redraw=False)
            self.data_view.sig = None  # la pantalla «Datos» recoge los pesos nuevos la próxima vez
        seg(list(names), nucleo.PRESET_INFO[conf["preset"]][0], pick)
        desc.pack(anchor="w", padx=16, pady=(2, 4))
        note("Los pesos, los umbrales y de dónde sale cada dato están en «Datos» (Ajustes › «Datos y fuentes de información»).")
        button("Abrir «Datos»", lambda: self.set_page("Datos"))

        section("Sonido")
        switch("Avisos sonoros", "beep")
        label("Volumen")
        self.add_volume_slider(sc, 300).pack(anchor="w", padx=12, pady=2)
        label("Sonido general")
        k.menu(sc, list(core.SOUNDS), conf["sound"],
               lambda v: (self.set("sound", v, redraw=False), core.play_alert(v, conf["volume"])), 300).pack(anchor="w", padx=12, pady=2)
        note("Lo usan las fases que no tengan sonido propio (baneo y elegir, mientras no los cambies).")
        section("Sonido de los avisos de la partida")
        note("Activa solo los que quieras. Los de objetivos suenan una vez, 30 segundos antes de que salga o reaparezca; necesitan los avisos sonoros y los datos en vivo. "
             "Pulsa ▶ para escucharlos.")
        for texto, clave, snd in (("Barón", "alert_baron", "baron"), ("Dragón", "alert_drake", "drake"), ("Larvas del Vacío", "alert_grubs", "pit"),
                                  ("Heraldo de la Grieta", "alert_herald", "pit"), ("Objeto completado", "done_alert", "done"), ("Puedes comprar el siguiente objeto", "buy_alert", "buy")):
            seen(texto)
            fila = ctk.CTkFrame(sc, fg_color="transparent")
            fila.pack(anchor="w", padx=12, pady=4)
            var = ctk.BooleanVar(value=bool(conf[clave]))
            ctk.CTkSwitch(fila, text=texto, variable=var, font=k.font(12), progress_color=k.acc, width=260,
                          command=lambda c=clave, v=var: self.set(c, v.get())).pack(side="left")
            ctk.CTkButton(fila, text="▶", width=34, font=k.font(12), fg_color=PAL["card2"], text_color=PAL["fg"], hover_color=PAL["card2"],
                          command=lambda s=snd: sounds.play_game(s, conf["volume"])).pack(side="left", padx=(8, 0))
        section("Sonido de cada fase")
        note("Elige un sonido para cada momento, «Sin sonido» para silenciarlo, o «Mi archivo…» para usar un .wav tuyo.")
        for ph, ph_name, ph_desc in core.PHASES:
            self._phase_sound_row(sc, k, ph, ph_name, ph_desc)
        section("Datos")
        note("Las fuentes se activan o desactivan en «Datos» (Ajustes › «Datos y fuentes de información»).")
        button("Actualizar estadísticas de op.gg", lambda: (self.cmds.put("opgg"), self.status("Actualizando op.gg…")))
        button("Actualizar el meta del parche", lambda: (self.cmds.put("meta"), self.status("Actualizando el meta…")))
        button("Abrir la carpeta de datos", lambda: os.startfile(nucleo.DATA_DIR) if os.path.isdir(nucleo.DATA_DIR) else None)
        button("Borrar la caché de imágenes y enfrentamientos", self.clear_cache)

        section("Actualizaciones")
        switch("Buscar actualizaciones al abrir y cada pocas horas", "auto_update")
        switch("Instalar las actualizaciones solas", "auto_install")
        note("Con esto activo no hay que hacer nada: al salir una versión nueva LOL-E la descarga, comprueba su huella y se reinicia solo. "
             "Nunca lo hace durante la cola, la selección ni la partida.")
        label("Dirección del archivo de versión")
        entry = ctk.CTkEntry(sc, font=k.font(11), placeholder_text="https://…/latest.json", fg_color=PAL["well"], border_color=PAL["edge"],
                             text_color=PAL["fg"])
        entry.insert(0, conf["update_url"])
        entry.pack(fill="x", padx=12, pady=2)
        entry.bind("<FocusOut>", lambda e: self.set("update_url", entry.get().strip(), redraw=False))
        entry.bind("<Return>", lambda e: self.set("update_url", entry.get().strip(), redraw=False))
        button("Buscar actualizaciones ahora", lambda: (self.set("update_url", entry.get().strip(), redraw=False), self.check_updates(True)))

        if stats.enabled():
            section("Privacidad")
            var_s = ctk.BooleanVar(value=conf.get("stats_optin") is True)
            ctk.CTkSwitch(sc, text="Contar mi instalación (anónimo)", variable=var_s, font=k.font(12), progress_color=k.acc,
                          command=lambda: self.stats_set(var_s.get())).pack(anchor="w", padx=12, pady=8)
            note("Voluntario y apagado de fábrica. Si lo activas, LOL-E envía una vez al día un número aleatorio y su versión, para que quien la mantiene sepa cuánta gente la usa "
                 "y desde qué zona aproximada. No se envían tu nombre, tu cuenta de LoL, tus partidas ni tus ajustes, y la dirección IP no se guarda. Al apagarlo se borra el registro.")
            button("Ver exactamente qué se envía", lambda: messagebox.showinfo(APP_NAME, "Esto es todo lo que se envía (una vez al día):\n\n"
                                                                                  + stats.describe({"stats_id": conf.get("stats_id") or "(un número aleatorio)"}, APP_VERSION)
                                                                                  + "\n\nEl servidor añade el país y la región de la conexión y descarta la dirección IP."))
            if (conf.get("admin_token") or "").strip():
                section("Administrador")
                adm = k.clbl(sc, "Leyendo el resumen…", 11, "dim", wraplength=self.note_w(), justify="left", anchor="w")
                adm.pack(anchor="w", padx=16, pady=(0, 4))

                def got(res):
                    try:
                        if adm.winfo_exists():
                            adm.configure(text=(f"Instalaciones: {res['total']} · activas hoy {res['activas']['1']}, en 7 días {res['activas']['7']}, en 30 días {res['activas']['30']}"
                                                if res else "No se pudo leer el panel (¿sin conexión o clave incorrecta?)."))
                    except Exception:
                        pass
                def fetch():
                    res = stats.admin_summary(conf)
                    self.q.put(("call", lambda: got(res)))   # la ventana se toca solo desde su hilo
                threading.Thread(target=fetch, daemon=True).start()
                button("Abrir el panel de uso (mapa)", lambda: __import__("webbrowser").open(stats.admin_url(conf)))

        section("Mantenimiento")
        button("Ver novedades", self.show_notes)
        note("Qué ha cambiado en cada versión.")
        button("Copiar informe de diagnóstico", self.copy_diagnostics)
        note("Para pedir ayuda: pulsa el botón, pega el texto en tu mensaje y cuenta en una frase qué esperabas ver y qué viste. Incluye versión, sistema, estado de los datos y últimos errores (sin tu nombre ni tus partidas).")
        button("Abrir el registro de errores", lambda: self.open_log())
        button("Elegir la carpeta de LoL", self.choose_lol_dir)
        note("Solo si LOL-E no encuentra el cliente: elige la carpeta donde instalaste League of Legends (la que tiene LeagueClient.exe).")
        button("Restablecer todos los ajustes", self.reset_settings)
        note("No borra tu historial ni tus datos; LOL-E se cierra para aplicarlo.")

        section("Acerca de")
        k.clbl(sc, f"{APP_NAME} {APP_VERSION}\nNo está respaldado por Riot Games ni refleja las opiniones de Riot Games "
                   "ni de nadie que participe oficialmente en League of Legends. Lee datos "
                   "de tu cliente y de la API local de la partida; solo escribe objetos, runas o hechizos en el cliente si tú lo pides, y nunca interviene en el juego.", 10, "dim", wraplength=self.note_w(), justify="left").pack(
            anchor="w", padx=16, pady=(0, 12))
