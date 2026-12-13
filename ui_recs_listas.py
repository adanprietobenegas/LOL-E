"""Selección: las pestañas de listas de las recomendaciones (afinidad, sinergia y meta) y sus filas.
"""
import tkinter as tk
import customtkinter as ctk
import asesor
import matchups
import nucleo
from ui_build import build_panel
from ui_kit import PAL, ON_FILL, pct_es
from ui_controles import open_url, small_btn


CLASES = {"Todas": None, "Tanque": "Tank", "Luchador": "Fighter", "Asesino": "Assassin", "Mago": "Mage",
          "Tirador": "Marksman", "Soporte": "Support"}


class ListasDeRecomendaciones:
    def lists_view(self):
        ui, f, tk_ = self.ui, self.ui.conf["filters"], tk
        names = [n for n in self.LISTS if n in ("Afinidad", "Meta", "Mis campeones") or self.r["lane_opp"]]
        if self.r["lane_opp"]:
            names = ["Afinidad", "Meta", "Contra tu rival", "Ventaja vs rival", "Mis campeones"]
        if self.list_tab not in names:
            self.list_tab = names[0]
        ui.seg(self.dyn, names, self.list_tab, self.set_list_tab, height=28).pack(fill="x", pady=(0, 8))
        bar = ui.frame(self.dyn)
        bar.pack(fill="x", pady=(0, 8))
        ui.lbl(bar, "Mostrar", 10, "dim").pack(side="left", padx=(0, 8))
        n = ui.conf.get("list_n", 20)
        ui.seg(bar, ["12", "20", "30", "40"], str(n), self.set_list_n, width=190, height=26).pack(side="left")
        if self.list_tab in ("Contra tu rival", "Ventaja vs rival") and (self.info.get("owned") or []):
            on = f.get("solo_mios", False)
            b = ctk.CTkButton(bar, text="Solo los que tengo", height=26, width=10, corner_radius=13, font=ui.font(11), border_width=1,
                              border_color=PAL["border"], fg_color=ui.acc if on else PAL["card2"], text_color=ON_FILL if on else PAL["fg"],
                              hover_color=PAL["border"], command=self.flip_owned)
            b.pack(side="left", padx=(12, 0))
        items, why = self.list_items(self.list_tab)
        ui.lbl(self.dyn, why, 10, "dim", anchor="w", justify="left", wraplength=max(260, self.width - 110)).pack(anchor="w", pady=(0, 8))
        if not items:
            if items is not None:
                ui.lbl(self.dyn, "Ningún campeón cumple los filtros. Abre «Filtros» y quita alguno.", 11, "dim").pack(anchor="w", pady=4)
            return
        items = items[:n]
        cols = 1 if self.width < 620 else 2 if self.width < 980 else 3
        grid = tk_.Frame(self.dyn, bg=ui.bg(self.dyn))
        grid.pack(fill="x")
        for k in range(cols):
            grid.columnconfigure(k, weight=1, uniform="ls")
        card, fg, dim = ui.hexm(PAL["card2"]), ui.hexm(PAL["fg"]), ui.hexm(PAL["dim"])
        fb, f9, f14 = ui.tkf(12, True, False), ui.tkf(9, False, False), ui.tkf(14, True, True)
        for i, (cid, val, color, sub) in enumerate(items):
            cell = tk_.Frame(grid, bg=card)
            cell.grid(row=i // cols, column=i % cols, sticky="ew", padx=4, pady=4)
            ph = ui.champ_photo(cid, 34)
            ic = tk_.Label(cell, image=ph, bd=0, bg=card) if ph is not None else tk_.Frame(cell, width=34, height=34, bg=ui.hexm(PAL["card"]))
            ic.image = ph
            ic.pack(side="left", padx=(8, 8), pady=8)
            mid = tk_.Frame(cell, bg=card)
            mid.pack(side="left", fill="x", expand=True)
            tk_.Label(mid, text=f"{i + 1}.  {nucleo.name(cid, ui.champs)}", font=fb, fg=fg, bg=card, anchor="w").pack(anchor="w")
            tk_.Label(mid, text=sub, font=f9, fg=dim, bg=card, anchor="w").pack(anchor="w")
            tk_.Label(cell, text=val, font=f14, fg=ui.hexm(PAL[color]) if isinstance(color, str) and color in PAL else ui.hexm(color), bg=card).pack(side="right", padx=12)

    def list_view(self):
        ui, compact = self.ui, self.ui.conf["compact"]
        for i, c in enumerate(self.vis, 1):
            pct = self.pct(c)
            if i == 1:
                w = max(340, min(2400, self.width - 52))
                lab = self.hero_label(self.dyn, c, pct, w, "Mejor opción para ti" + self.margen())
                lab.pack(pady=(0, 8))
                self.list_hero = (lab, c, pct, w)
                if not compact:
                    ui.chips(self.dyn, c["why"] or ["encaja con tu rol"], 3 if self.width < 900 else 4)
                continue
            row = ctk.CTkFrame(self.dyn, fg_color=PAL["card2"], corner_radius=12)
            row.pack(fill="x", pady=4)
            inner = ui.frame(row)
            inner.pack(fill="x", padx=12, pady=12)
            if compact:
                inner.pack_configure(pady=8)   # filas bajas en compacto: así las «más ideas» quedan a la vista
            ui.champ(inner, c["cid"], 32 if compact else 40, False).pack(side="left")
            right = ui.frame(inner)   # antes que el centro: si no, las etiquetas se comían su sitio y «afinidad» salía cortada
            right.pack(side="right", anchor="n")
            ui.lbl(right, str(pct), 18 if compact else 22, ui.acc, True, True).pack(anchor="e")
            if not compact:
                ui.lbl(right, "afinidad", 10, "dim").pack(anchor="e")
            mid = ui.frame(inner)
            mid.pack(side="left", fill="x", expand=True, padx=12)
            ui.lbl(mid, f"{i}.  {nucleo.name(c['cid'], ui.champs)}", 14, "fg", True, True).pack(anchor="w")
            if not compact:
                ui.chips(mid, c["why"] or ["encaja con tu rol"], 1 if self.width < 660 else 3)
            if not compact:
                ui.clickable(row, lambda i=i: (self.set_view("carrusel"), self.pick(i - 1)))
        self.more_ideas()

    def list_items(self, which):
        """[(campeón, valor grande, color, texto pequeño)] y una explicación, según la lista elegida."""
        ui, f = self.ui, self.ui.conf["filters"]
        tag = CLASES.get(f["clase"])
        owned = set(self.info.get("owned") or [])
        only_mine = f.get("solo_mios", False)
        opp = self.r["lane_opp"]
        oname = nucleo.name(opp, ui.champs) if opp else ""
        if which == "Afinidad":
            rows = sorted(self.pool(), key=lambda c: -c["score"])
            pos = {cid: i for i, cid in enumerate(self.r.get("orden_ui") or [])}   # los casi empatados siguen donde estaban (estabilidad.py)
            if pos:
                rows.sort(key=lambda c: pos.get(c["cid"], len(pos)))
            return [(c["cid"], str(self.pct(c)), ui.acc, (c["why"] or ["encaja con tu rol"])[0]) for c in rows], \
                "Cuánto encaja cada campeón contigo ahora mismo (0 a 100): tu historial, tu rol, tu equipo, sinergias y meta."
        if which == "Meta":
            rows = sorted((c for c in self.pool() if c["meta"]), key=lambda c: -c["meta"]["wr"])
            return [(c["cid"], f"{c['meta']['wr']:.1f} %".replace(".", ","), "good" if c["meta"]["wr"] >= 50 else "bad",
                     f"{c['meta']['games']:,} partidas".replace(",", ".")) for c in rows], \
                "Porcentaje de victorias de cada campeón en tu línea este parche (Lolalytics), sin tener en cuenta a tu rival."
        if which == "Mis campeones":
            rows = sorted((c for c in self.pool() if c["games"]), key=lambda c: (-(c["wins"] + 1) / (c["games"] + 2), -c["games"]))
            return [(c["cid"], f"{c['wins']}/{c['games']}", "good" if c["wins"] * 2 >= c["games"] else "bad",
                     f"maestría {c['mastery'] // 1000}k" if c["mastery"] >= 1000 else "") for c in rows], \
                "Los que ya has jugado en esta línea, de más a menos victorias (con suavizado: 1 de 1 no cuenta como 100 %)."
        st = self.counters()
        if st is None:
            return None, "Tu rival de línea todavía no ha elegido campeón: esta lista aparece en cuanto lo haga."
        if st == "cargando":
            return None, f"Cargando los mejores campeones contra {oname}…"
        if isinstance(st, tuple):
            return None, f"No hay datos de enfrentamientos contra {oname}: {st[1]}"
        gone = set(self.r["bans"]) | set(self.r["allies"]) | set(self.r["enemies"])   # baneados o ya elegidos: no se pueden coger
        rows = [x for x in st if x["cid"] not in gone and (not tag or tag in ui.champs[x["cid"]]["tags"]) and (not only_mine or not owned or x["cid"] in owned)]
        if which == "Contra tu rival":
            return [(x["cid"], f"{x['wr']:.1f} %".replace(".", ","), "good" if x["wr"] >= 50 else "bad",
                     f"{x['games']:,} partidas".replace(",", ".")) for x in rows], \
                f"Porcentaje de victorias de cada campeón contra {oname} en tu línea (Lolalytics, todos los jugadores, no solo tú)."
        rows = sorted(rows, key=lambda x: -x["delta"])
        return [(x["cid"], f"{'+' if x['delta'] >= 0 else '−'}{abs(x['delta']):.1f}".replace(".", ","), "good" if x["delta"] >= 0 else "bad",
                 f"{x['wr']:.1f} % · {x['games']:,} partidas".replace(",", ".").replace(".", ",", 1)) for x in rows], \
            f"Puntos de victoria que gana cada campeón contra {oname} respecto a su media (Lolalytics). Mide ventaja del enfrentamiento; " \
            "las fuentes públicas no dan la diferencia de oro."

    def tab_synergy(self, body, c):
        ui = self.ui
        items = c["syn"]["items"]
        if not items:
            ui.lbl(body, "Aún no hay aliados elegidos. Las sinergias aparecerán según vayan eligiendo.", 11, "dim",
                   anchor="w", wraplength=max(220, min(400, self.width - 130)), justify="left").pack(anchor="w")
            return
        s = c["syn"]["score"]
        level, color = ("Alta", "good") if s >= .35 else ("Media", "info") if s >= 0 else ("Baja", "bad")
        head = ui.frame(body)
        head.pack(fill="x", pady=(0, 8))
        ui.lbl(head, "SINERGIA CON TU EQUIPO", 10, "dim", True).pack(side="left")
        ui.lbl(head, level, 14, color, True, True).pack(side="right")
        for it in sorted(items, key=lambda i: -i["score"]):
            row = ui.frame(body)
            row.pack(fill="x", pady=4)
            ui.champ(row, it["ally"], 34, False).pack(side="left")
            mid = ui.frame(row)
            mid.pack(side="left", fill="x", expand=True, padx=12)
            top = ui.frame(mid)
            top.pack(fill="x")
            ui.lbl(top, nucleo.name(it["ally"], ui.champs), 12, "fg", True).pack(side="left")
            if it["record"]:
                g, w = it["record"]
                ui.lbl(top, f"juntos: {w} de {g}", 10, "good" if w * 2 >= g else "bad", True).pack(side="right")
            txt = it["text"] or "Sin una sinergia destacable."
            ui.lbl(mid, txt, 10, "good" if it["score"] >= .3 else "bad" if it["score"] < 0 else "dim", anchor="w", wraplength=330,
                   justify="left").pack(anchor="w")

    def tab_meta(self, body, c):
        ui, mi, m = self.ui, self.r["meta_info"], c["meta"]
        small_btn(ui, body, "Ver ficha ›", lambda cid=c["cid"]: ui.abrir_ficha(cid), 100).pack(pady=(0, 8))
        if m and mi:
            row = ui.frame(body)
            row.pack(fill="x", pady=(0, 8))
            ui.kpi(row, f"{pct_es(m['wr'])} %", "victorias")
            ui.kpi(row, f"{pct_es(m['pr'])} %", "uso")
            ui.kpi(row, f"{pct_es(m['br'])} %", "baneos")
            ui.kpi(row, f"{m['games'] / 1000:.0f} k" if m["games"] >= 1000 else str(m["games"]), "partidas")
            d = m["wr"] - mi["avg"]
            ui.lbl(body, f"Parche {mi['patch']}{' (el ' + mi['current'] + ' aún no tiene datos suficientes)' if mi['stale'] else ''} · {mi['tier_name']} · media de la línea {pct_es(mi['avg'])} % "
                         f"({'+' if d >= 0 else '−'}{pct_es(abs(d))} puntos)", 10, "dim", anchor="w", wraplength=max(220, min(400, self.width - 130)),
                   justify="left").pack(anchor="w", pady=(0, 8))
        elif self.kind() == "sr":
            why = ("El meta del parche está desactivado: actívalo en «Datos» (se abre desde Ajustes)." if not ui.conf.get("meta_enabled", True)
                   else f"No se ha podido descargar el meta del parche: {asesor.META['error']}." if not asesor.META.get("data") and asesor.META.get("error")
                   else "El meta del parche aún se está descargando; aparecerá solo en unos segundos." if not asesor.META.get("data")
                   else "Este campeón casi no se juega en tu línea este parche: no hay datos de meta fiables.")
            ui.lbl(body, why, 10,
                   "dim", anchor="w", wraplength=max(220, min(400, self.width - 130)), justify="left").pack(anchor="w", pady=(0, 8))
        lane = {"TOP": "top", "JUNGLE": "jungle", "MIDDLE": "middle", "BOTTOM": "bottom", "SUPPORT": "support"}.get(self.r.get("role"))
        if self.kind() == "sr" and lane:
            build_panel(ui, body, c["cid"], lane, self.r.get("lane_opp") or None, min(self.width - 120, 720), self.r.get("enemy_stats")).pack(fill="x", pady=(2, 8))
        ui.lbl(body, "CONSEJOS SEGÚN LA COMPOSICIÓN", 10, "dim", True).pack(anchor="w", pady=(2, 2))
        for title, text in c["build"]:
            row = ui.frame(body)
            row.pack(fill="x", pady=4)
            ui.lbl(row, title.upper(), 9, ui.acc, True, width=96, anchor="w").pack(side="left", anchor="n")
            ui.lbl(row, text, 11, "fg", anchor="w", wraplength=300, justify="left").pack(side="left", fill="x", expand=True)
        ui.lbl(body, "Consejos orientativos según la composición actual. No sustituyen a la build recomendada del parche.", 9,
               "dim", anchor="w", wraplength=max(220, min(400, self.width - 130)), justify="left").pack(anchor="w", pady=(8, 0))
        champ = ui.champs[c["cid"]]
        links = ui.frame(body)
        links.pack(anchor="w", pady=(8, 0))
        small_btn(ui, links, "Builds de especialistas (OneTricks)",
                  lambda: open_url(f"https://www.onetricks.gg/es/champions/builds/{champ['icon']}"), 220).pack(side="left", padx=(0, 8))
        lane = matchups.LANES.get(self.r["role"])
        if lane:
            small_btn(ui, links, "Meta en Lolalytics", lambda: open_url(f"https://lolalytics.com/lol/{matchups.slug(champ)}/build/?lane={lane}"),
                      130).pack(side="left")
