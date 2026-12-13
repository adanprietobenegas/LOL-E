"""La tarjeta de recomendaciones de la selección (`Recs`): pestañas, órdenes y el pintado de cada campeón sugerido. Es la parte más delicada de pintar (unos 700 ms)."""
import re
import asesor
import ayuda
import customtkinter as ctk
from PIL import Image
import nucleo
import recurso
import matchups
from ui_kit import PAL, ON_FILL, REC_VIEWS, col, hexc
from ui_controles import breakdown_rows, small_btn
from ui_section import Section
from ui_recs_listas import ListasDeRecomendaciones, CLASES


ORDENES = ["Afinidad", "Meta", "Sinergia", "Maestría"]


TABS = ["Resumen", "Contra rival", "Sinergias", "Meta y build"]


class Recs(ListasDeRecomendaciones, Section):
    """Recomendaciones: carrusel de tarjetas o lista, con filtros, orden y pestañas de información."""

    def __init__(self, ui, parent):
        super().__init__(ui, parent)
        self.sel, self.tab, self.r, self.dyn, self.hero, self.vis, self.width = 0, "Resumen", None, None, None, [], 520
        self.hero_lab, self.info_host, self.pages, self.cur_page, self.cells = None, None, {}, None, []
        self.menu_order = self.menu_class = None
        self.toggles = {}
        self.filter_built = False   # los controles de los filtros solo existen una vez construidos (un clic antes de eso no debe fallar)
        self.list_tab, self.info = "Afinidad", {}
        self.unfolded = None   # campeón con el que pediste ver las recomendaciones después de bloquearlo
        self.extra = 0         # filas de más que has pedido con «Ver más en la lista» (solo en esta selección)

    def key(self, ctx):
        r, cf = ctx["r"], self.ui.conf
        return (tuple((c["cid"], round(c["score"], 1), c["off_role"]) for c in r["cands"]), tuple(r["allies"]),
                tuple(r["enemies"]), tuple(r.get("bans") or ()), r["lane_opp"], cf["rec_view"], cf["compact"], cf["top_n"],
                bool(r["meta_info"]), r["mode"]["kind"], self.done_for(r), tuple(len(c.get("riesgos") or ()) for c in r["cands"]))

    def done_for(self, r):
        """El campeón bloqueado si las recomendaciones van plegadas (en la Grieta, ya elegido y sin haber pedido verlas), o None."""
        mine = r.get("mine") if r.get("mine_locked") and r["mode"]["kind"] == "sr" else None
        return mine if mine and mine != self.unfolded else None

    def build(self, ctx):
        ui = self.ui
        self.r, self.width, self.info = ctx["r"], ctx["width"], ctx.get("info") or {}
        compact = ui.conf["compact"]
        self.keep_cid = self.vis[self.sel]["cid"] if self.vis and 0 < self.sel < len(self.vis) else None
        if self.kind() == "other":
            self.dyn = None
            c = ui.card(self.box, "Recomendado para ti")
            if self.r["mode"].get("fallo"):
                ui.lbl(c, "No he podido calcular las recomendaciones de esta selección (fallo interno anotado en el registro). Se reintenta en la siguiente lectura.", 11, "dim", anchor="w", justify="left", wraplength=max(240, self.width - 110)).pack(anchor="w")
                return
            ui.lbl(c, f"Este modo ({self.r['mode']['group'] or 'sin identificar'}) no tiene recomendaciones.\nLOL-E está pensado para la "
                      "Grieta del Invocador y, con menos datos, para ARAM.", 11, "dim", anchor="w", justify="left", wraplength=max(240, self.width - 110)).pack(anchor="w")
            return
        done = self.done_for(self.r)
        if done:   # ya has bloqueado: no se ofrece «tu mejor opción» con otro campeón; un clic las devuelve (p. ej. para un intercambio)
            self.dyn = None
            c = ui.card(self.box)
            more = ui.lbl(c, "▸ Ver las recomendaciones (ya has elegido campeón)", 10, "info", True, anchor="w")
            more.pack(anchor="w")
            more.configure(cursor="hand2")

            def open_it(_e=None, ctx=ctx, cid=done):
                self.unfolded = cid
                self.refresh(ctx, True)
            more.bind("<Button-1>", open_it)
            return
        c = ui.card(self.box, hero=True)   # la tarjeta principal de la selección lleva borde de acento
        head = ui.frame(c)
        head.pack(fill="x", pady=(0, 8))
        ctk.CTkFrame(head, width=3, height=14, corner_radius=2, fg_color=ui.acc).pack(side="left", padx=(0, 8))
        ui.lbl(head, "Cambio de campeón (banquillo)" if self.kind() == "aram" else "Recomendado para ti", 14, "fg", True, True).pack(side="left")
        if not compact:
            ui.seg(head, list(REC_VIEWS.values()), REC_VIEWS.get(ui.conf["rec_view"], "Carrusel"),
                   self.set_view, width=280, height=26).pack(side="right")
            if self.kind() == "sr":
                self.filter_bar(c)
        self.dyn = ui.frame(c)
        self.dyn.pack(fill="x")
        for cand in self.r["cands"][:10]:
            ui.splash(cand["cid"])  # descarga el arte para que cambiar de tarjeta sea instantáneo
        self.hero = None
        self.render()

    def kind(self):
        return (self.r or {}).get("mode", {}).get("kind", "sr")

    def tabs(self):
        return TABS if self.kind() == "sr" else ["Resumen", "Build"]

    # ---- filtros ----
    def filter_bar(self, parent):
        ui, f = self.ui, self.ui.conf["filters"]
        # plegados por defecto: una línea con el botón y lo que hay activo; las dos filas de controles empujaban la recomendación hacia abajo
        folds = ui.conf.setdefault("folds", {})
        line = ui.frame(parent)
        line.pack(fill="x", pady=(0, 8))
        self.filter_btn = small_btn(ui, line, "", self.toggle_filters, 86)
        self.filter_btn.pack(side="left")
        self.filter_sum = ui.lbl(line, "", 10, "dim", anchor="w")
        self.filter_sum.pack(side="left", padx=(12, 0))
        bar = ui.frame(parent)
        self.filter_box, self.filter_line, self.filter_built = bar, line, False
        self.paint_filter_line()
        if folds.get("rec_filters"):
            self.build_filter_controls()
            bar.pack(fill="x", pady=(0, 12))

    def build_filter_controls(self):
        """Los controles (dos menús desplegables y los botones) solo se construyen cuando se van a ver: con los filtros plegados, que es lo
        habitual, cada repintado de la selección se ahorra ~200 ms (los menús de CustomTkinter son lo más caro de esta tarjeta)."""
        if self.filter_built:
            return
        self.filter_built = True
        ui, f, bar = self.ui, self.ui.conf["filters"], self.filter_box
        r1 = ui.frame(bar)
        r1.pack(fill="x")
        ui.lbl(r1, "Ordenar", 10, "dim").pack(side="left", padx=(0, 8))
        self.menu_order = ui.menu(r1, ORDENES, f["orden"], lambda v: self.set_filter("orden", v), 112)
        self.menu_order.pack(side="left")
        ui.lbl(r1, "Clase", 10, "dim").pack(side="left", padx=(16, 8))
        self.menu_class = ui.menu(r1, list(CLASES), f["clase"], lambda v: self.set_filter("clase", v), 112)
        self.menu_class.pack(side="left")
        r2 = ui.frame(bar)
        r2.pack(fill="x", pady=(8, 0))
        for text, key in (("Mi rol", "mi_rol"), ("Mis campeones", "mios"), ("Meta fuerte", "meta")):
            self.toggle(r2, text, key)
        small_btn(ui, r2, "Quitar filtros" if self.width < 500 else "Restablecer filtros", self.reset_filters, 104 if self.width < 500 else 140).pack(side="right")   # en estrecho (o al 130 %) el texto largo salía cortado

    def filter_summary(self):
        """Lo que está activo, en una línea: el orden y solo los filtros que recortan la lista."""
        f = self.ui.conf["filters"]
        parts = [f"orden: {f['orden'].lower()}"]
        if f["clase"] != "Todas":
            parts.append(f["clase"].lower())
        parts += [t for t, k in (("mi rol", "mi_rol"), ("mis campeones", "mios"), ("meta fuerte", "meta")) if f[k]]
        return "  ·  ".join(parts)

    def paint_filter_line(self):
        try:
            opened = bool(self.ui.conf.get("folds", {}).get("rec_filters"))
            self.filter_btn.configure(text=("▾  " if opened else "▸  ") + "Filtros")
            self.filter_sum.configure(text=self.filter_summary())
        except Exception:
            pass

    def toggle_filters(self):
        fb = getattr(self, "filter_box", None)
        if fb is None or not fb.winfo_exists():   # aún no se ha pintado la barra (o la tarjeta se está rehaciendo): nada que plegar
            return
        ui = self.ui
        folds = ui.conf.setdefault("folds", {})
        folds["rec_filters"] = not folds.get("rec_filters")
        nucleo.save_conf(ui.conf)
        if folds["rec_filters"]:
            self.build_filter_controls()
            self.filter_box.pack(fill="x", pady=(0, 12), after=self.filter_line)
        else:
            self.filter_box.pack_forget()
        self.paint_filter_line()

    def toggle(self, parent, text, key):
        ui = self.ui
        on = ui.conf["filters"][key]
        b = ctk.CTkButton(parent, text=text, height=26, width=10, corner_radius=13, font=ui.font(11), border_width=1,
                          border_color=PAL["border"], fg_color=ui.acc if on else PAL["card2"],
                          text_color=ON_FILL if on else PAL["fg"], hover_color=PAL["border"])
        b.configure(command=lambda: self.flip(b, key))
        b.pack(side="left", padx=(0, 8))
        if ayuda.glossary(text):
            ui.tip(b, ayuda.glossary(text))
        self.toggles[key] = b

    def flip(self, btn, key):
        ui = self.ui
        on = not ui.conf["filters"][key]
        ui.conf["filters"][key] = on
        btn.configure(fg_color=ui.acc if on else PAL["card2"], text_color=ON_FILL if on else PAL["fg"])
        self.filters_changed()

    def set_filter(self, key, v):
        self.ui.conf["filters"][key] = v
        self.filters_changed()

    def filters_changed(self):
        nucleo.save_conf(self.ui.conf)
        self.paint_filter_line()
        self.sel = 0
        self.render()

    def pool(self):
        """Candidatos que pasan los filtros de arriba (sin ordenar ni recortar)."""
        ui, f = self.ui, self.ui.conf["filters"]
        out = []
        for c in self.r["cands"]:
            if f["mi_rol"] and c["off_role"] and self.r["role"]:
                continue
            if f["mios"] and c["games"] < ui.conf["params"]["min_games_mine"]:
                continue
            if f["meta"] and not (c["meta"] and c["meta"]["wr"] >= ui.conf["params"]["meta_filter"]):
                continue
            tag = CLASES.get(f["clase"])
            if tag and tag not in c["tags"]:
                continue
            out.append(c)
        return out

    def visible(self):
        return self.ranked()[: self.shown_n()]

    def shown_n(self):
        """Cuántas recomendaciones salen como tarjeta o fila: 3 en compacto (o las que hayas fijado) más las que pidas ver."""
        return (3 if self.ui.conf["compact"] else self.ui.conf["top_n"]) + self.extra

    def ideas(self, limit=7):
        """Las siguientes de la lista, las que no caben como fila: se enseñan en pequeño."""
        return self.ranked()[self.shown_n(): self.shown_n() + limit]

    def ranked(self):
        """Todas las recomendaciones que pasan los filtros, en el orden elegido."""
        f = self.ui.conf["filters"]
        if self.kind() != "sr":
            return sorted(self.r["cands"], key=lambda c: -c["score"])
        out = self.pool()
        order = {"Afinidad": lambda c: -c["score"], "Meta": lambda c: -(c["meta"]["wr"] if c["meta"] else 0),
                 "Sinergia": lambda c: -c["syn"]["score"], "Maestría": lambda c: -c["mastery"]}[f["orden"]]
        out.sort(key=order)
        if f["orden"] == "Afinidad" and self.r.get("orden_ui"):   # los casi empatados siguen donde estaban (estabilidad.py)
            pos = {cid: i for i, cid in enumerate(self.r["orden_ui"])}
            out.sort(key=lambda c: pos.get(c["cid"], len(pos)))
        return out

    def situaciones(self):
        """«Según tu equipo»: alternativas SOLO cuando al equipo le falta algo de verdad (ninguna fuente de un tipo de daño, o ningún tanque).
        Con una sola fuente de daño mágico, por ejemplo, no se empuja a otro mago: el primero de la lista sigue siendo tu mejor opción."""
        ui = self.ui
        sit = self.r.get("situaciones") or []
        porcid = {c["cid"]: c for c in self.pool()}
        sit = [(s, [porcid[c] for c in s["cids"] if c in porcid]) for s in sit]
        sit = [(s, cs) for s, cs in sit if cs]
        if not sit:
            return
        box = ui.frame(self.dyn)
        box.pack(fill="x", pady=(10, 0))
        ui.lbl(box, "SEGÚN TU EQUIPO", 10, "dim", True, anchor="w").pack(anchor="w", pady=(0, 3))
        for s, cs in sit:
            ui.lbl(box, s["texto"], 10, "fg", anchor="w", justify="left", wraplength=max(240, self.width - 80)).pack(anchor="w")
            row = ui.frame(box)
            row.pack(anchor="w", pady=(3, 4))
            for c in cs:
                cell = ui.frame(row)
                cell.pack(side="left", anchor="n", padx=(0, 10))
                icon = ui.champ(cell, c["cid"], 34, False)
                icon.pack()
                full = nucleo.name(c["cid"], ui.champs)
                ui.lbl(cell, full if len(full) <= 11 else full[:10] + "…", 9, "fg", width=72).pack()
                ui.lbl(cell, self.pct_text(c), 10, ui.acc, True).pack()
                ui.tip(icon, full + ("\n" + " · ".join(c["why"][:3]) if c.get("why") else ""))
                if ui.conf["rec_view"] != "listas" or ui.conf["compact"]:
                    ui.clickable(cell, lambda c=c: self.ir_a(c))   # el carrusel (o la lista) salta a ese campeón; si no cabía entre los visibles, se amplían

    def ir_a(self, cand):
        """Salta a un campeón de «Según tu equipo»: si queda fuera de las recomendaciones que se ven, se muestran las que hagan falta hasta él."""
        ids = [c["cid"] for c in self.ranked()]
        if cand["cid"] not in ids:
            return
        i = ids.index(cand["cid"])
        if i >= self.shown_n():
            self.extra += i + 1 - self.shown_n()
        self.sel = i
        self.render(fade=True)

    def more_ideas(self):
        """«Más ideas»: las siguientes recomendaciones en una fila de retratos con su afinidad, y la opción de verlas como lista."""
        ui = self.ui
        rest = self.ideas(max(3, min(8, int((self.width - 70) // 78))))
        if not rest and not self.extra:
            return
        box = ui.frame(self.dyn)
        box.pack(fill="x", pady=(8, 0))
        if rest:
            ui.lbl(box, "MÁS IDEAS", 10, "dim", True, anchor="w").pack(anchor="w", pady=(0, 4))
            row = ui.frame(box)
            row.pack(anchor="w")
            for c in rest:
                cell = ui.frame(row)
                cell.pack(side="left", anchor="n", padx=(0, 8))
                icon = ui.champ(cell, c["cid"], 36, False)
                icon.pack()
                full = nucleo.name(c["cid"], ui.champs)
                ui.lbl(cell, full if len(full) <= 11 else full[:10] + "…", 9, "fg", width=72).pack()   # con nombre: un retrato solo no dice a quién propone
                ui.lbl(cell, self.pct_text(c), 10, ui.acc, True).pack()
                ui.tip(icon, nucleo.name(c["cid"], ui.champs) + ("\n" + " · ".join(c["why"][:3]) if c.get("why") else ""))
        links = ui.frame(box)
        links.pack(anchor="w", pady=(4, 0))

        def link(text, step):
            lab = ui.lbl(links, text, 10, "info", True)
            lab.pack(side="left", padx=(0, 16))
            lab.configure(cursor="hand2")
            lab.bind("<Button-1>", lambda _e=None: self.show_more(step))
        if rest:
            link("▸ Ver más en la lista", 5)
        if self.extra:
            link("▾ Ver menos", 0)

    def show_more(self, step):
        """+`step` filas (0: vuelve a las de siempre)."""
        self.extra = self.extra + step if step else 0
        if not self.extra:
            self.sel = 0
        self.render()

    def pct(self, c):
        return self.ui.pct(c["score"], self.r["pct_scale"])

    def pct_text(self, c):
        """La afinidad como texto. En ARAM solo sale de tu historial: sin partidas con el campeón no hay dato, y un «0» parecía una mala nota."""
        if self.kind() == "aram" and self.pct(c) == 0:
            return "—"
        return str(self.pct(c))

    def margen(self):
        """Cuánto separa a la opción mostrada de la mejor (o, si es la mejor, de la segunda): con 2 puntos o menos de diferencia es un empate técnico y la
        afinidad no ordena de verdad. '' si no hay con qué comparar (ARAM: la afinidad solo sale de tu historial)."""
        if len(self.vis) < 2 or self.kind() == "aram":
            return ""
        a, b = (self.vis[0], self.vis[1]) if not self.sel else (self.vis[0], self.vis[self.sel])
        d = self.pct(a) - self.pct(b)
        if d <= 2:
            return " · empate técnico: elige por comodidad" if not self.sel else " · casi igual que la mejor"
        return f" · +{d} sobre la 2.ª" if not self.sel else f" · {d} por debajo de la mejor"

    def eyebrow(self):
        if self.sel:
            return f"Opción {self.sel + 1} de {len(self.vis)}" + self.margen()
        if self.kind() == "aram":
            return "Tu campeón actual" if self.vis[0]["cid"] == (self.r or {}).get("mine") else "Mejor del banquillo para ti"
        return "Mejor opción para ti" + self.margen()

    # ---- navegación ----
    def set_view(self, v):
        self.ui.conf["rec_view"] = next((k for k, t in REC_VIEWS.items() if t == v), v.lower())
        nucleo.save_conf(self.ui.conf)
        self.render()

    def carousel_alive(self):
        return self.hero_lab is not None and self.hero_lab.winfo_exists()

    def pick(self, i):
        self.sel = i
        if self.carousel_alive() and not self.ui.conf["compact"] and self.ui.conf["rec_view"] == "carrusel":
            self.show_card(fade=True)  # solo cambia la tarjeta, no se reconstruye nada más
        else:
            self.render(fade=True)

    def go(self, d):
        if self.vis:
            self.pick((self.sel + d) % len(self.vis))

    def set_tab(self, v):
        self.tab = v
        if self.carousel_alive():
            self.show_page(self.vis[self.sel])

    # ---- dibujo del cuerpo (lo único que cambia al elegir tarjeta o pestaña) ----
    def render(self, fade=False):
        ui = self.ui
        if self.dyn is None or not self.dyn.winfo_exists():
            return
        fast = self.carousel_alive() and not ui.conf["compact"] and ui.conf["rec_view"] == "carrusel"
        self.vis = self.visible()
        keep, self.keep_cid = getattr(self, "keep_cid", None), None
        if keep is not None:  # la lista cambió de orden: sigues viendo el mismo campeón, no el que ocupa ahora esa posición
            ids = [c["cid"] for c in self.vis]
            if keep in ids:
                self.sel = ids.index(keep)
        if fast and self.vis:
            self.refilter(fade)  # el esqueleto (flechas, pestañas) se conserva: solo cambian franja y páginas
            return
        self.ui.clear(self.dyn)
        self.pages, self.cur_page, self.hero_lab, self.cells, self.list_hero = {}, None, None, [], None
        if ui.conf["rec_view"] == "listas" and not ui.conf["compact"] and self.kind() == "sr":
            self.lists_view()
            self.situaciones()
            return
        ui.root.after(90, self.fit_hero)
        if not self.vis and not self.r["cands"]:  # nada que comparar todavía (por ejemplo, un banquillo de ARAM aún vacío)
            ui.lbl(self.dyn, "Todavía no hay campeones para comparar. Aparecerán cuando el cliente los muestre.", 11, "dim").pack(anchor="w", pady=(4, 8))
            return
        if not self.vis:
            ui.lbl(self.dyn, "Ningún campeón cumple los filtros.", 11, "dim").pack(anchor="w", pady=(4, 8))
            ctk.CTkButton(self.dyn, text="Restablecer filtros", height=28, font=ui.font(11), fg_color=PAL["card2"], text_color=PAL["fg"],
                          hover_color=PAL["border"], command=self.reset_filters).pack(anchor="w")
            return
        self.sel = min(self.sel, len(self.vis) - 1)
        if ui.conf["compact"] or ui.conf["rec_view"] == "lista":
            self.list_view()
        else:
            self.carousel(fade)
        self.situaciones()

    def refilter(self, fade):
        for pg in self.pages.values():
            pg.destroy()
        self.pages, self.cur_page = {}, None
        self.strip_row.destroy()
        self.build_strip()
        self.sel = min(self.sel, len(self.vis) - 1)
        self.show_card(fade)

    def resized(self, width):
        """Cambio de ancho de la ventana: solo se rehace la imagen de la tarjeta principal."""
        self.width = width
        for pg_ in self.pages.values():
            pg_.destroy()
        self.pages, self.cur_page = {}, None  # el ancho cambió: las páginas de información se rehacen con la columna nueva
        if self.carousel_alive():
            self.hero_w = max(260, min(2400, width - 52 - 2 * (38 + 6)))
            self.hero = None
            self.show_card(False)
        elif self.vis:
            self.render()

    def reset_filters(self):
        ui = self.ui
        ui.conf["filters"].update({"orden": "Afinidad", "clase": "Todas", "mi_rol": True, "mios": False, "meta": False})
        nucleo.save_conf(ui.conf)
        for w, v in ((self.menu_order, "Afinidad"), (self.menu_class, "Todas")):
            if w is not None:
                w.set(v)
        for key, b in self.toggles.items():  # se actualizan en el sitio, sin reconstruir la barra
            on = ui.conf["filters"][key]
            b.configure(fg_color=ui.acc if on else PAL["card2"], text_color=ON_FILL if on else PAL["fg"])
        self.paint_filter_line()
        self.sel = 0
        self.render()

    def fit_hero(self):
        """El ancho de la imagen grande se ajusta al sitio que de verdad tiene (en una partida real se veía recortada a los lados)."""
        try:
            if self.dyn is None or not self.dyn.winfo_exists():
                return
            dw = self.dyn.winfo_width() / self.ui.scale_px()
            if dw < 120:
                return
            if self.carousel_alive():
                want = max(260, dw - 2 * (38 + 6) - 6)
                if abs(want - self.hero_w) > 6:
                    self.hero_w, self.hero = want, None
                    self.show_card(False)
            elif getattr(self, "list_hero", None):
                lab, cand, pct, w = self.list_hero
                want = max(260, dw - 6)
                if abs(want - w) > 6 and lab.winfo_exists():
                    pil = self.ui.hero_pil(cand["cid"], "Mejor opción para ti" + self.margen(), pct, want)
                    im = ctk.CTkImage(light_image=pil, dark_image=pil, size=(want, 150))
                    lab.configure(image=im)
                    lab.image = im
                    self.list_hero = (lab, cand, pct, want)
        except Exception:
            nucleo.log_exc("Ajuste de la imagen principal")


    # ---- vista «Listas»: muchos campeones de un vistazo, con varios criterios ----
    LISTS = ["Afinidad", "Meta", "Contra tu rival", "Ventaja vs rival", "Mis campeones"]
    COUNTERS = {}  # (rival, línea) -> filas | "cargando" | ("error", texto, momento)

    def counters(self):
        """Mejores campeones contra tu rival de línea (Lolalytics), descargados en segundo plano."""
        opp, lane = self.r["lane_opp"], matchups.LANES.get(self.r["role"])
        if not opp or not lane:
            return None
        ui = self.ui
        return recurso.cargar(Recs.COUNTERS, (opp, lane), lambda: matchups.best_against(ui.champs, opp, lane, nucleo.CACHE, min_games=50),
                              aviso=lambda: ui.notify("recs_data"), reintento=90)


    def set_list_tab(self, v):
        self.list_tab = v
        self.render()

    def set_list_n(self, v):
        self.ui.conf["list_n"] = int(v)
        nucleo.save_conf(self.ui.conf)
        self.render()

    def flip_owned(self):
        f = self.ui.conf["filters"]
        f["solo_mios"] = not f.get("solo_mios", False)
        nucleo.save_conf(self.ui.conf)
        self.render()

    def hero_label(self, parent, cand, pct, w, eyebrow):
        pil = self.ui.hero_pil(cand["cid"], eyebrow, pct, w)
        im = ctk.CTkImage(light_image=pil, dark_image=pil, size=(w, 150))
        lab = ctk.CTkLabel(parent, image=im, text="")
        lab.image = im
        return lab

    def carousel(self, fade):
        ui = self.ui
        if self.tab not in self.tabs():
            self.tab = "Resumen"
        aw = 38
        self.hero_w = max(260, min(2400, self.width - 52 - 2 * (aw + 6)))
        row = ui.frame(self.dyn)
        row.pack(fill="x")
        for txt, d, side in (("‹", -1, "left"), ("›", 1, "right")):
            ctk.CTkButton(row, text=txt, width=aw, height=150, corner_radius=12, font=ui.font(24, True), fg_color=PAL["card2"],
                          hover_color=PAL["border"], text_color=PAL["fg"], command=lambda d=d: self.go(d)).pack(side=side)
        self.hero_lab = ctk.CTkLabel(row, text="")
        ui.reg("recs.hero", self.hero_lab)
        self.hero_lab.pack(side="left", padx=8)
        self.tabs_seg = None
        self.build_strip()   # las otras opciones van justo bajo la imagen: debajo del desglose quedaban fuera de la primera pantalla
        tabs_seg = self.tabs_seg = ui.seg(self.dyn, self.tabs(), self.tab, self.set_tab)
        tabs_seg.pack(fill="x", pady=(12, 8))
        ui.reg("recs.pestanas", tabs_seg)
        self.aviso_host = ui.frame(self.dyn)   # «Ojo»: el cruce malo del campeón de esta tarjeta (vacío casi siempre); entre la franja y las pestañas
        self.info_host = ctk.CTkFrame(self.dyn, fg_color=PAL["card2"], corner_radius=12)
        self.info_host.pack(fill="x")
        self.hero = None
        self.show_card(fade=False)

    def show_card(self, fade):
        """Muestra la tarjeta elegida: fundido de la imagen, página de información en caché y franja actualizada."""
        ui, c = self.ui, self.vis[self.sel]
        pil = ui.hero_pil(c["cid"], self.eyebrow(), self.pct(c), self.hero_w)
        old, self.hero = self.hero, pil
        self.set_hero(self.hero_lab, old if fade and ui.anim_on() and old is not None and old.size == pil.size else None, pil)
        self.show_page(c)
        self.update_strip()
        self.pintar_aviso(c)
        self.queue_prebuild()

    def make_page(self, c, tab):
        page = self.ui.frame(self.info_host)
        body = self.ui.frame(page)
        extra = max(0, (self.width - 52 - 800) // 2)  # en pantallas grandes la información se queda en una columna central
        body.pack(fill="x", padx=16 + extra, pady=12)
        {"Resumen": self.tab_summary, "Contra rival": self.tab_matchup, "Sinergias": self.tab_synergy,
         "Meta y build": self.tab_meta, "Build": self.tab_meta}[tab](body, c)
        self.pages[(c["cid"], tab)] = page
        return page

    def show_page(self, c):
        """Cada página (campeón y pestaña) se construye una vez; después solo se muestra u oculta."""
        if self.cur_page is not None:
            self.cur_page.pack_forget()
        page = self.pages.get((c["cid"], self.tab)) or self.make_page(c, self.tab)
        page.pack(fill="x")
        self.cur_page = page

    def queue_prebuild(self):
        """Prepara en segundo plano, poco a poco, las páginas que seguramente vas a abrir."""
        cur = self.vis[self.sel]
        order = [(cur, t) for t in TABS]
        if len(self.vis) > 1:
            order += [(self.vis[(self.sel + o) % len(self.vis)], self.tab) for o in (1, -1, 2)]
        self.pre = [(c, t) for c, t in order if (c["cid"], t) not in self.pages]
        self.pre_id = getattr(self, "pre_id", 0) + 1
        self.ui.root.after(300, lambda i=self.pre_id: self.prebuild_step(i))

    def prebuild_step(self, token):
        if token != getattr(self, "pre_id", 0) or not self.pre or not self.carousel_alive():
            return
        c, t = self.pre.pop(0)
        if (c["cid"], t) not in self.pages:
            self.make_page(c, t)
        self.ui.root.after(70, lambda: self.prebuild_step(token))

    def set_hero(self, lab, old, new, step=0, n=6):
        """Cambio de tarjeta con fundido: mezcla la imagen anterior con la nueva en unos fotogramas."""
        try:
            if not lab.winfo_exists():
                return
            t = 1.0 if old is None else (step + 1) / n
            pil = new if old is None or t >= 1 else Image.blend(old, new, t)
            im = ctk.CTkImage(light_image=pil, dark_image=pil, size=new.size)
            lab.configure(image=im)
            lab.image = im
            if old is not None and step + 1 < n:
                self.ui.root.after(28, lambda: self.set_hero(lab, old, new, step + 1, n))
        except Exception:
            pass

    def pintar_aviso(self, c):
        """Si el campeón de la tarjeta pierde de verdad contra un rival visible (Lolalytics, miles de partidas), una línea en color de aviso; si no, no ocupa nada."""
        host, ui = getattr(self, "aviso_host", None), self.ui
        try:
            if host is None or not host.winfo_exists():
                return
            for w in host.winfo_children():
                w.destroy()
            rs = c.get("riesgos") or []
            seg = getattr(self, "tabs_seg", None)
            if not rs or seg is None or not seg.winfo_exists():
                host.pack_forget()
                return
            for rk in rs[:2]:
                ui.lbl(host, "Ojo: " + asesor.texto_riesgo(ui.champs, c["cid"], rk), 10, "warn", True, anchor="w", justify="left",
                       wraplength=max(240, self.width - 90)).pack(anchor="w", pady=(0, 2))
            host.pack(fill="x", pady=(8, 0), before=seg)
        except Exception:
            nucleo.log_exc("Aviso de mal cruce")

    def build_strip(self):
        """Previsualización inferior: un toque en cualquier campeón salta a su tarjeta."""
        ui = self.ui
        row = ui.frame(self.dyn)
        seg = getattr(self, "tabs_seg", None)
        if seg is not None and seg.winfo_exists() and seg.master is self.dyn:
            row.pack(fill="x", pady=(8, 0), before=seg)   # al cambiar de filtro se volvía a colocar al final, bajo el desglose
        else:
            row.pack(fill="x", pady=(8, 0))
        self.strip_row = row
        self.cells = []
        for i, c in enumerate(self.vis):
            row.columnconfigure(i, weight=1, uniform="thumb")
            cell = ctk.CTkFrame(row, fg_color="transparent", corner_radius=10, border_width=0, border_color=col(ui.acc))
            cell.grid(row=0, column=i, sticky="ew", padx=4)
            inner = ui.frame(cell)
            inner.pack(padx=4, pady=8)
            icon = ctk.CTkLabel(inner, text="", image=ui.icon(c["cid"], 40))
            icon.pack()
            per = (self.width - 60) / max(1, len(self.vis))   # hueco de cada miniatura
            if per >= 62:   # con sitio se pone el nombre: con 30 s de reloj, un retrato pequeño no se reconoce
                nm = nucleo.name(c["cid"], ui.champs)
                cut = max(5, int(per // 8))
                ui.lbl(inner, nm if len(nm) <= cut else nm[:cut - 1] + "…", 9, "fg").pack(pady=(2, 0))
            num = ui.lbl(inner, self.pct_text(c), 13, "dim", True, True)
            num.pack(pady=(2, 0))
            ui.clickable(cell, lambda i=i: self.pick(i))
            self.cells.append((cell, icon, num, c["cid"]))

    def update_strip(self):
        ui = self.ui
        for i, (cell, icon, num, cid) in enumerate(self.cells):
            on = i == self.sel
            cell.configure(fg_color=PAL["card2"] if on else "transparent", border_width=1 if on else 0)
            img = ui.icon(cid, 40, hexc(ui.acc, True) if on else None)
            if img is not None:
                icon.configure(image=img)
            num.configure(fg=ui.hexm(ui.acc if on else "dim"))

    # ---- pestañas ----
    def tab_summary(self, body, c):
        ui = self.ui
        row = ui.frame(body)
        row.pack(fill="x", pady=(0, 8))
        g, w, m = c["games"], c["wins"], c["mastery"]
        if m:
            ui.kpi(row, f"{m // 1000}k", "maestría")
        ui.kpi(row, f"{w} de {g}" if g else "—", "victorias")
        ui.kpi(row, f"{round(100 * w / g)} %" if g else "—", "% de victorias")
        # (la afinidad no se repite aquí: ya está en el anillo de la imagen y en la miniatura)
        bw = 170 if self.width < 560 else 300 if self.width < 900 else 400
        col = ui.frame(body)
        col.pack()  # sin «fill»: la columna queda centrada y el desglose no se pega al borde izquierdo
        why = [w for w in c["why"] if not re.match(r"^\d+/\d+ victorias( en ARAM)?$", w)]   # ya está arriba como «2 de 3»
        ui.chips(col, why or ["encaja con tu rol"], 3 if self.width < 900 else 4)
        parts, score, scale = c["parts"], c["score"], self.r["pct_scale"]

        def fill(host):
            breakdown_rows(ui, host, parts, score, scale, bw)
            ui.lbl(host, "La afinidad (0 a 100) es la suma de estos puntos sobre un máximo realista. Los pesos y su explicación están "
                         "en «Datos» (se abre desde Ajustes).", 10, "dim", anchor="w", wraplength=bw + 150, justify="left").pack(anchor="w", pady=(8, 0))
        more = ui.frame(body)
        more.pack(fill="x", pady=(8, 0))
        ui.fold(more, "Cómo se calcula la afinidad", fill, "puntos por apartado", "rec_breakdown", False)

    def vs_row(self, parent, enemy, g, w, size=30):
        ui = self.ui
        row = ui.frame(parent)
        row.pack(fill="x", pady=4)
        ui.champ(row, enemy, size, False).pack(side="left")
        mid = ui.frame(row)
        mid.pack(side="left", fill="x", expand=True, padx=12)
        top = ui.frame(mid)
        top.pack(fill="x")
        ui.lbl(top, nucleo.name(enemy, ui.champs), 12, "fg", True).pack(side="left")
        ok = w * 2 >= g
        ui.lbl(top, f"{w} de {g} victorias", 11, "good" if ok else "bad", True).pack(side="right")
        ui.bar(mid, [(w / g if g else 0, "good" if ok else "bad")], 5).pack(fill="x", pady=(4, 0))

    def tab_matchup(self, body, c):
        ui, r = self.ui, self.r
        lane, opp = c["lane"], r["lane_opp"]
        if opp:
            ui.lbl(body, f"TU RIVAL DE LÍNEA: {nucleo.name(opp, ui.champs).upper()}", 10, "dim", True).pack(anchor="w", pady=(0, 4))
            if lane and lane[1]:
                self.vs_row(body, opp, lane[1], lane[2], 40)
            else:
                ui.lbl(body, f"Aún no has jugado con {nucleo.name(c['cid'], ui.champs)} contra {nucleo.name(opp, ui.champs)}: no hay datos tuyos de este "
                             "enfrentamiento. Los de todos los jugadores están en la pestaña «Enfrentamiento».", 11, "dim", anchor="w", wraplength=max(220, min(400, self.width - 130)),
                       justify="left").pack(anchor="w")
        else:
            ui.lbl(body, "Tu rival de línea todavía no ha elegido campeón.", 11, "dim").pack(anchor="w")
        others = [v for v in c["vs"] if v[0] != opp and v[1]][:4]
        if others:
            ui.lbl(body, "CONTRA OTROS RIVALES YA ELEGIDOS", 10, "dim", True).pack(anchor="w", pady=(12, 2))
            for e, g, w in others:
                self.vs_row(body, e, g, w)
        elif not opp and not (lane and lane[1]):   # con rival de línea ya se ha dicho arriba que no hay datos: no se repite
            ui.lbl(body, "Tampoco tienes partidas con este campeón contra los rivales ya elegidos.", 10, "dim").pack(anchor="w", pady=(8, 0))


