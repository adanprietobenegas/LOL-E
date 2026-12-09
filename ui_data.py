"""Pantalla «Datos»: de dónde sale todo y qué se puede ajustar."""
import os, time, tkinter as tk, tkinter.messagebox as messagebox

import customtkinter as ctk

import lol_advisor as core
import asesor
import nucleo
import params
from ui_controles import breakdown_rows, small_btn
from ui_kit import PAL


def padlock(parent, ui, locked, size=38):
    """Candado dibujado: cerrado (ámbar) cuando los ajustes avanzados están protegidos, abierto (verde) cuando se pueden editar."""
    sx = ui.scale_px()
    px = int(size * sx)
    cv = tk.Canvas(parent, width=px, height=px, bg=ui.bg(parent), highlightthickness=0, bd=0)
    colr = ui.hexm(PAL["warn"] if locked else PAL["good"])
    w = max(2, int(3 * sx))
    cv.create_rectangle(.20 * px, .46 * px, .80 * px, .90 * px, fill=colr, outline=colr)
    if locked:
        cv.create_arc(.30 * px, .10 * px, .70 * px, .62 * px, start=0, extent=180, style="arc", outline=colr, width=w)
        cv.create_line(.30 * px, .36 * px, .30 * px, .47 * px, fill=colr, width=w)
        cv.create_line(.70 * px, .36 * px, .70 * px, .47 * px, fill=colr, width=w)
    else:
        cv.create_arc(.30 * px, .02 * px, .70 * px, .54 * px, start=0, extent=180, style="arc", outline=colr, width=w)
        cv.create_line(.30 * px, .28 * px, .30 * px, .47 * px, fill=colr, width=w)
    key = ui.bg(parent)
    cv.create_oval(.45 * px, .60 * px, .55 * px, .70 * px, fill=key, outline=key)
    cv.create_rectangle(.485 * px, .66 * px, .515 * px, .80 * px, fill=key, outline=key)
    return cv


class DataView:
    """Transparencia: de dónde sale cada dato, cómo se calcula la afinidad y qué se puede cambiar (con lo que implica)."""

    def __init__(self, ui, parent, gui):
        self.ui, self.gui = ui, gui
        self.box = ui.frame(parent)
        self.sig = None
        self.sliders, self.labels, self.preset_seg, self._t = {}, {}, None, {}
        self.locked, self.lock_hosts = True, []   # los números avanzados empiezan siempre bloqueados

    def refresh(self, ctx, force=False):
        width = ctx["width"]
        sig = (self.ui.epoch, bool(ctx.get("r")), min(width, 1000) // 120)
        if sig == self.sig and not force:
            return
        self.sig = sig
        self.ui.clear(self.box)
        self.wl = max(240, min(760, width - 110))  # los textos se ajustan al ancho disponible
        self.col = self.ui.frame(self.box)
        self.col.pack(fill="x", padx=max(0, (width - 52 - 900) // 2))  # en pantallas grandes, una columna central
        self.sliders, self.labels, self.lock_hosts = {}, {}, []
        ui = self.ui
        self.sources_card()
        self.formula_card(ctx)
        self.params_card()
        self.glossary_card()

    # ---- fuentes ----
    def status_of(self, sid):
        cf, ui = self.ui.conf, self.ui
        d = asesor.META["data"]
        if sid == "opgg":
            meta = nucleo.read_json(core.opgg_path(cf), {})
            return (cf["opgg_enabled"], f"actualizado hace {(time.time() - meta['ts']) / 3600:.0f} h" if meta.get("ts") else "sin datos todavía")
        if sid == "meta":
            return (cf["meta_enabled"], f"parche {core.metamod.public_patch(d['patch'])}{' (el ' + core.metamod.public_patch(d['current']) + ' aún sin datos)' if d.get('current', d['patch']) != d['patch'] else ''}"
                    f" · {core.metamod.TIER_NAMES.get(d['tier'], d['tier'])}" if d else
                    (asesor.META["error"] or "sin cargar todavía"))
        if sid == "matchups":
            n = len(os.listdir(nucleo.ruta("matchups"))) if os.path.isdir(nucleo.ruta("matchups")) else 0
            return (cf["matchups_enabled"], f"{n} {'rival guardado' if n == 1 else 'rivales guardados'}")
        if sid == "ddragon":
            return (True, f"parche {nucleo.publico(nucleo.parche_juego())}" if nucleo.parche_juego() else "")
        return (True, "")

    def sources_card(self):
        ui = self.ui
        act = sum(1 for src in params.SOURCES if self.status_of(src[0])[0])
        ui.fold(self.col, "De dónde sale la información", self.sources_fill, f"{act} de {len(params.SOURCES)} fuentes activas", "dat_src", True)

    def sources_fill(self, c):
        ui = self.ui
        ui.lbl(c, "Todo lo personal se lee de tu cliente y se queda en tu ordenador. Las fuentes de internet son públicas y solo se "
                  "descargan datos generales o tu perfil público de op.gg.", 10, "dim", anchor="w", justify="left", wraplength=self.wl).pack(
            anchor="w", pady=(0, 8))
        toggles = {"opgg": "opgg_enabled", "meta": "meta_enabled", "matchups": "matchups_enabled"}
        for sid, name, gives, uses, optional in params.SOURCES:
            on, state = self.status_of(sid)
            row = ctk.CTkFrame(c, fg_color=PAL["card2"], corner_radius=10)
            row.pack(fill="x", pady=4)
            inner = ui.frame(row)
            inner.pack(fill="x", padx=12, pady=8)
            head = ui.frame(inner)
            head.pack(fill="x")
            ui.lbl(head, name, 13, "fg", True, True).pack(side="left")
            ui.chip(head, "Activa" if on else "Desactivada", "good" if on else "dim").pack(side="right")
            if state:
                ui.lbl(head, state + "   ", 10, "dim").pack(side="right")
            ui.lbl(inner, "Qué da: " + gives, 10, "dim", anchor="w", justify="left", wraplength=self.wl).pack(anchor="w", pady=(4, 0))
            ui.lbl(inner, "Para qué se usa: " + uses, 10, "fg", anchor="w", justify="left", wraplength=self.wl).pack(anchor="w")
            if optional:
                key = toggles[sid]
                var = ctk.BooleanVar(value=bool(ui.conf[key]))
                ctk.CTkSwitch(inner, text="Usar esta fuente", variable=var, font=ui.font(11), progress_color=ui.acc,
                              command=lambda key=key, var=var, sid=sid: self.toggle_source(key, var.get(), sid)).pack(anchor="w", pady=(8, 0))

    def toggle_source(self, key, on, sid):
        self.gui.set(key, on, recalc=True)
        if on and sid == "meta":
            self.gui.cmds.put("meta")
        if on and sid == "opgg":
            self.gui.cmds.put("opgg")
        self.sig = None
        self.refresh(self.gui.make_ctx())

    # ---- bloqueo de los números avanzados ----
    def style_slider(self, s):
        ui = self.ui
        if self.locked:
            s.configure(state="disabled", progress_color=ui.hexm(PAL["border"]), button_color=ui.hexm(PAL["border"]),
                        button_hover_color=ui.hexm(PAL["border"]))
        else:
            s.configure(state="normal", progress_color=ui.acc, button_color=ui.acc, button_hover_color=ui.acc)

    def lock_strip(self, parent):
        host = ctk.CTkFrame(parent, fg_color=PAL["card2"], corner_radius=12)
        host.pack(fill="x", pady=(0, 12))
        self.lock_hosts.append(host)
        self.paint_lock(host)

    def paint_lock(self, host):
        ui = self.ui
        self.ui.clear(host)
        narrow = self.wl < 420
        inner = ui.frame(host)
        inner.pack(fill="x", padx=12, pady=12)
        padlock(inner, ui, self.locked).pack(side="left", padx=(0, 12))
        txt = ui.frame(inner)
        txt.pack(side="left", fill="x", expand=True)
        ui.lbl(txt, "Ajustes avanzados bloqueados" if self.locked else "Edición desbloqueada", 12, "warn" if self.locked else "good",
               True, anchor="w").pack(anchor="w")
        msg = ("Estos números cambian cómo se ordenan tus recomendaciones. Si no tienes experiencia o no sabes qué estás haciendo, lo "
               "recomendable es dejarlos como están. Así evitas moverlos sin querer al desplazarte."
               if self.locked else
               "Cualquier cambio altera tus recomendaciones. Puedes volver a los valores por defecto cuando quieras.")
        ui.lbl(txt, msg, 10, "dim", anchor="w", justify="left", wraplength=max(200, self.wl - (110 if narrow else 230))).pack(anchor="w")
        btns = ui.frame(host if narrow else inner)
        if narrow:
            btns.pack(fill="x", padx=12, pady=(0, 12))
        else:
            btns.pack(side="right", padx=(12, 0))
        for text, cmd, pad in (("Desbloquear" if self.locked else "Bloquear", self.toggle_lock, (0, 4)), ("Restablecer todo", self.reset_all, 0)):
            b = ctk.CTkButton(btns, text=text, height=26, width=110, corner_radius=8, font=ui.font(10), fg_color=PAL["border"],
                              text_color=PAL["fg"], hover_color=PAL["border"], command=cmd)
            ui.smooth_btn(b, PAL["border"], PAL["card"])
            b.pack(side="left" if narrow else "top", padx=(0, 8) if narrow else 0, pady=0 if narrow else pad)

    def toggle_lock(self):
        if self.locked and not messagebox.askyesno(
                "LOL-E", "Vas a poder cambiar los pesos y umbrales con los que se calculan las recomendaciones.\n\n"
                         "Si no sabes bien qué haces, lo mejor es dejarlos como están. Siempre podrás restablecerlos.\n\n"
                         "¿Desbloquear la edición?"):
            return
        self.locked = not self.locked
        for s in self.sliders.values():
            self.style_slider(s)
        self.lock_hosts = [h for h in self.lock_hosts if h.winfo_exists()]
        for h in self.lock_hosts:
            self.paint_lock(h)

    def reset_all(self):
        if not messagebox.askyesno("LOL-E", "Se restablecerán el estilo «Equilibrado», sus pesos y todos los umbrales a los valores por "
                                            "defecto.\n\n¿Restablecer?"):
            return
        self.pick_preset(nucleo.PRESET_INFO["equilibrado"][0])
        self.reset_params(confirm=False)

    # ---- formula ----
    def formula_card(self, ctx):
        ui = self.ui
        ui.fold(self.col, "Cómo se calcula la afinidad", lambda c: self.formula_fill(c, ctx), "estilo: " + nucleo.PRESET_INFO[ui.conf["preset"]][0], "dat_formula", False)

    def formula_fill(self, c, ctx):
        ui = self.ui
        self.lock_strip(c)
        ui.lbl(c, "Cada recomendación suma puntos de varios factores. Cada factor se multiplica por su peso; la afinidad (0 a 100) es la suma "
                  "dividida por un máximo realista. Mueve un peso y verás al instante cómo cambia el orden.", 10, "dim", anchor="w",
               justify="left", wraplength=self.wl).pack(anchor="w", pady=(0, 8))
        top = ui.frame(c)
        top.pack(fill="x", pady=(0, 8))
        ui.lbl(top, "Estilo", 11, "dim").pack(side="left", padx=(0, 8))
        names = {v[0]: k for k, v in nucleo.PRESET_INFO.items()}
        self.names = names
        self.preset_seg = ui.seg(top, list(names), nucleo.PRESET_INFO[ui.conf["preset"]][0], self.pick_preset, height=26)
        self.preset_seg.pack(side="left", fill="x", expand=True)
        self.preset_desc = ui.lbl(c, nucleo.PRESET_INFO[ui.conf["preset"]][1], 10, "dim", anchor="w", wraplength=self.wl, justify="left")
        self.preset_desc.pack(anchor="w", pady=(0, 8))
        for key, (label, what, up, down) in params.WEIGHT_INFO.items():
            self.slider_row(c, key, label, what, up, down, ui.conf["weights"].get(key, 0.0), 0.0, 6.0, 0.1, True)
        small_btn(ui, c, "Volver al estilo «Equilibrado»", lambda: self.pick_preset("Equilibrado"), 200).pack(anchor="w", pady=(8, 0))
        r = ctx.get("r")
        if r and r.get("cands"):
            self.breakdown(c, r)

    def slider_row(self, parent, key, label, what, up, down, value, lo, hi, step, is_weight, fmt="{:.1f}"):
        ui = self.ui
        row = ui.frame(parent)
        row.pack(fill="x", pady=(8, 0))
        head = ui.frame(row)
        head.pack(fill="x")
        ui.lbl(head, label, 12, "fg", True).pack(side="left")
        val = ui.lbl(head, fmt.format(value), 12, ui.acc, True, True)
        val.pack(side="right")
        n = max(1, int(round((hi - lo) / step)))
        s = ctk.CTkSlider(row, from_=lo, to=hi, number_of_steps=n, height=14, progress_color=ui.acc, button_color=ui.acc,
                          button_hover_color=ui.acc, command=lambda v, key=key: self.on_slide(key, v, is_weight, fmt))
        s.set(value)
        self.style_slider(s)
        s.pack(fill="x", pady=(4, 2))
        ui.lbl(row, what, 10, "dim", anchor="w", justify="left", wraplength=self.wl).pack(anchor="w")
        ui.lbl(row, f"Subirlo: {up}", 10, "good", anchor="w", justify="left", wraplength=self.wl).pack(anchor="w")
        ui.lbl(row, f"Bajarlo: {down}", 10, "info", anchor="w", justify="left", wraplength=self.wl).pack(anchor="w")
        self.sliders[(is_weight, key)], self.labels[(is_weight, key)] = s, (val, fmt)

    def on_slide(self, key, v, is_weight, fmt):
        val, f = self.labels[(is_weight, key)]
        v = round(float(v), 2)
        val.configure(text=f.format(v))
        if (is_weight, key) in self._t:
            self.ui.root.after_cancel(self._t[(is_weight, key)])
        self._t[(is_weight, key)] = self.ui.root.after(450, lambda: self.apply(key, v, is_weight))

    def apply(self, key, v, is_weight):
        cf = self.ui.conf
        if is_weight:
            cf["custom_weights"] = {**cf["weights"], key: v}
            cf["preset"] = "personalizado"
            cf["weights"] = {**nucleo.PRESETS["equilibrado"], **cf["custom_weights"]}
            if self.preset_seg is not None:
                self.preset_seg.set(nucleo.PRESET_INFO["personalizado"][0])
                self.preset_desc.configure(text=nucleo.PRESET_INFO["personalizado"][1])
        else:
            cf["params"] = {**cf["params"], key: v}
        nucleo.save_conf(cf)
        self.gui.cmds.put("recalc")

    def pick_preset(self, name):
        cf = self.ui.conf
        key = self.names[name]
        cf["preset"] = key
        cf["weights"] = {**nucleo.PRESETS["equilibrado"], **cf.get("custom_weights", {})} if key == "personalizado" else dict(nucleo.PRESETS[key])
        nucleo.save_conf(cf)
        self.preset_seg.set(name)
        self.preset_desc.configure(text=nucleo.PRESET_INFO[key][1])
        for (is_w, k), s in self.sliders.items():
            if is_w:
                s.set(cf["weights"].get(k, 0.0))
                self.labels[(is_w, k)][0].configure(text=self.labels[(is_w, k)][1].format(cf["weights"].get(k, 0.0)))
        self.gui.cmds.put("recalc")

    def breakdown(self, parent, r):
        ui = self.ui
        c = r["cands"][0]
        ui.lbl(parent, f"EJEMPLO EN VIVO: {ui.champs[c['cid']]['name'].upper()} (la primera recomendación ahora mismo)", 10, "dim", True).pack(
            anchor="w", pady=(16, 4))
        breakdown_rows(ui, parent, c["parts"], c["score"], r["pct_scale"])

    # ---- umbrales ----
    def params_card(self):
        ui = self.ui
        ui.fold(self.col, "Umbrales y reglas", self.params_fill, "números avanzados (con candado)", "dat_params", False)

    def params_fill(self, c):
        ui = self.ui
        self.lock_strip(c)
        ui.lbl(c, "Números que deciden cuándo una regla se activa. Cada uno explica qué cambia si lo mueves.", 10, "dim", anchor="w",
               justify="left", wraplength=self.wl).pack(anchor="w")
        for key, (label, default, lo, hi, step, what, up, down) in params.PARAM_INFO.items():
            fmt = "{:.1f}" if isinstance(step, float) and step < 1 else "{:.0f}"
            self.slider_row(c, key, label, what, up, down, ui.conf["params"].get(key, default), lo, hi, step, False, fmt)
        small_btn(ui, c, "Restablecer umbrales", self.reset_params, 150).pack(anchor="w", pady=(8, 0))

    def reset_params(self, confirm=True):
        self.ui.conf["params"] = dict(params.DEFAULT_PARAMS)
        nucleo.save_conf(self.ui.conf)
        for (is_w, k), s in self.sliders.items():
            if not is_w:
                s.set(params.DEFAULT_PARAMS[k])
                self.labels[(is_w, k)][0].configure(text=self.labels[(is_w, k)][1].format(params.DEFAULT_PARAMS[k]))
        self.gui.cmds.put("recalc")

    def glossary_card(self):
        ui = self.ui
        ui.fold(self.col, "Glosario", self.glossary_fill, "qué significa cada término", "dat_gloss", False)

    def glossary_fill(self, c):
        ui = self.ui
        for term, text in (
                ("Afinidad", "Número de 0 a 100: cuánto encaja un campeón contigo ahora mismo. No es una probabilidad de ganar."),
                ("Maestría", "Puntos de maestría de tu cuenta con ese campeón (el cliente de LoL)."),
                ("Meta", "Rendimiento del campeón en el parche, de todos los jugadores de tu rango o superior (Lolalytics)."),
                ("Sinergia", "Cómo encaja con los campeones ya elegidos por tus compañeros, según reglas de composición y vuestro historial."),
                ("Fuera de rol", "Campeón que no se suele jugar en tu línea y que tú no has jugado ahí las veces necesarias."),
                ("Enfrentamiento", "Resultado de un campeón contra otro concreto en la misma línea."),
                ("Estos datos no son oficiales", "LOL-E no es de Riot Games. Las estadísticas de terceros pueden cambiar o fallar.")):
            ui.lbl(c, term, 11, "fg", True, anchor="w").pack(anchor="w", pady=(8, 0))
            ui.lbl(c, text, 10, "dim", anchor="w", justify="left", wraplength=self.wl).pack(anchor="w")
